import asyncio
import json
from time import perf_counter
from uuid import uuid4

import httpx
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text

from server.config import ROOT, Settings, database_url
from server.contracts import Command
from server.inference import StreamError, decode, public_text
from server.main import create_app
from server.sessions import identity, issue, revoke
from server.store import Store

FIXTURES = json.loads((ROOT / "examples/stream-cases.json").read_text(encoding="utf8"))[
    "cases"
]


class ByteStream(httpx.AsyncByteStream):
    def __init__(self, data):
        self.data = data

    async def __aiter__(self):
        for b in self.data:
            yield bytes([b])


@pytest.mark.asyncio
@pytest.mark.parametrize("case", FIXTURES, ids=lambda c: c["id"])
async def test_stream(case):
    wire = ": keep-alive\r\n\r\n" + "".join(
        "data: " + json.dumps(row, ensure_ascii=False) + "\r\n\r\n"
        for row in case["input"]
    )
    if case["received_done"]:
        wire += "data: [DONE]\r\n\r\n"
    response = httpx.Response(200, stream=ByteStream(wire.encode()))
    drafts, metrics = [], {}
    result = decode(
        response, drafts.append, metrics, perf_counter(), codec=case["codec"]
    )
    expected = case["expected"]
    if expected["can_commit"]:
        assert await result == expected["public_text"]
    else:
        with pytest.raises(StreamError, match=expected["error"]):
            await result
    assert not any("private-test-marker" in d or "<|" in d for d in drafts)
    assert "private-test-marker" not in str(metrics)
    assert expected.get("metrics", {}).items() <= metrics.items()


def test_inline_boundaries_and_public_comparisons():
    for malformed in (
        "<channel|>",
        "<|channel>unknown\n",
        "<|channel>thought\n<analysis><channel|>",
        "<thi<|channel>thought\n<channel|>nk>",
        "Dạ.<chan",
    ):
        with pytest.raises(StreamError, match="unclosed_channel"):
            public_text(malformed, codec="gemma4_template")
    text = "<|channel>thought\r\n<channel|>1 < 2 < 3."
    assert public_text(text, codec="gemma4_template") == "1 < 2 < 3."


@pytest.mark.parametrize("end", ["stall", "disconnect", "malformed"])
async def test_accounting_tail_cannot_replace_failure(end):
    class Failed(httpx.AsyncByteStream):
        async def __aiter__(self):
            yield b'data: {"choices":[{"finish_reason":"content_filter"}]}\n\n'
            yield b'data: {"usage":{"total_tokens":15}}\n\n'
            if end == "stall":
                await asyncio.sleep(10)
            elif end == "disconnect":
                raise httpx.ReadError("closed")
            else:
                yield b"data: {\n\n"

    response = httpx.Response(200, stream=Failed())
    metrics = {}
    with pytest.raises(StreamError, match="content_filter"):
        await asyncio.wait_for(
            decode(response, pytest.fail, metrics, perf_counter()), 2
        )
    assert metrics["total_tokens"] == 15 and "cost_usd" not in metrics


async def test_untrusted_usage_and_diagnostics_stay_out_of_metrics():
    event = {
        "provider": "invalid\nname",
        "model": {"name": "private"},
        "usage": {
            "total_tokens": -1,
            "prompt_tokens": True,
            "completion_tokens": 1.5,
            "prompt_tokens_details": "invalid",
            "completion_tokens_details": {"reasoning_tokens": -2},
            "cost": False,
        },
        "choices": [{"delta": {"content": "Dạ."}, "finish_reason": "stop"}],
    }
    response = httpx.Response(
        200,
        text=f"data: {json.dumps(event)}\n\ndata: [DONE]\n\n",
        headers={"x-request-id": "test-123"},
    )
    metrics = {}
    assert await decode(response, lambda _: None, metrics, perf_counter()) == "Dạ."
    assert metrics.pop("first_text_ms") >= 0
    assert metrics == {
        "request_id": "test-123",
        "finish_reason": "stop",
        "reasoning_seen": False,
    }


@pytest.fixture(scope="module")
def url():
    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.attributes["database_url"] = database_url(test=True)
    command.upgrade(cfg, "head")
    return cfg.attributes["database_url"]


def message(text="Chào chị", revision=0, **kwargs):
    return dict(
        text=text, expected_revision=revision, client_turn_id=str(uuid4()), **kwargs
    )


@pytest.fixture
async def chat(url):
    calls = []

    async def fake(settings, messages, publish, metrics):
        calls.append(messages)
        publish("partial")
        if messages[-1]["content"] == "Wait":
            metrics.update(total_tokens=4, cost_usd=0.0001)
            await asyncio.sleep(15)
        if messages[-1]["content"] == "Fail":
            case = next(c for c in FIXTURES if c["id"] == "no_answer")
            wire = "".join(f"data: {json.dumps(e)}\n\n" for e in case["input"])
            response = httpx.Response(200, text=wire + "data: [DONE]\n\n")
            return await decode(
                response, publish, metrics, perf_counter(), codec=case["codec"]
            )
        return "Ừ, chị đây."

    app = create_app(Settings("test-token"), url, fake)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://testserver"
        ) as client,
    ):
        await client.get("/api/profiles")
        cid = (await client.post("/api/conversations")).json()["id"]
        yield client, f"/api/conversations/{cid}", calls


@pytest.mark.asyncio
async def test_chat_history_and_replay(chat):
    client, path, calls = chat
    data = message()
    submit = await client.post(path + "/turns", json=data)
    assert submit.status_code == 202, submit.text
    receipt = submit.json()
    tid = receipt["turn_id"]
    events = (await client.get(receipt["events_url"])).text
    assert '"status":"completed"' in events
    assert (await client.post(path + "/turns", json=data)).json() == {
        **receipt,
        "status": "completed",
    }
    assert (
        await client.post(path + "/turns", json={**data, "text": "Changed"})
    ).status_code == 409
    assert (await client.post(path + "/turns", json=message())).status_code == 409
    again = await client.post(path + "/turns", json=message("Chị khỏe không?", 1))
    await client.get(again.json()["events_url"])
    assert len(calls) == 2 and len(calls[-1]) == 3
    trace = (await client.get(f"/api/turns/{tid}/trace")).json()
    assert len(trace["stages"]) == 6 and "test-token" not in str(trace)
    assert all(s["status"] == "completed" for s in trace["stages"])
    saved = (await client.get(path)).json()
    assert saved["revision"] == 2 and len(saved["messages"]) == 4
    assert saved["messages"][1]["content"] == "Ừ, chị đây."
    client.cookies.clear()
    await client.get("/api/profiles")
    for route in (path, receipt["events_url"], f"/api/turns/{tid}/trace"):
        assert (await client.get(route)).status_code == 404
    assert (await client.post(f"/api/turns/{tid}/cancel")).status_code == 404


async def test_route_is_pinned_and_invalid_overrides_are_unsent(chat):
    client, path, calls = chat
    profiles = (await client.get("/api/profiles")).json()
    assert "test-token" not in str(profiles)
    for option in (
        {"reasoning": "max"},
        {"profile_id": "missing"},
        {"max_tokens": 5},
        {"base_url": "https://example.com/v1"},
        {"reasoning_budget": 128},
    ):
        assert (
            await client.post(path + "/turns", json=message(**option))
        ).status_code == 422
    assert calls == []
    assert (await client.get(path)).json()["messages"] == []
    data = message(reasoning="on", max_tokens=1024)
    rec = (await client.post(path + "/turns", json=data)).json()
    await client.get(rec["events_url"])
    assert (
        await client.post(path + "/turns", json={**data, "reasoning": "off"})
    ).status_code == 409
    other = (await client.post(path + "/turns", json=message(revision=1))).json()
    await client.get(other["events_url"])
    for turn, enabled, limit in ((rec, True, 1024), (other, False, 512)):
        trace = (await client.get("/api/turns/" + turn["turn_id"] + "/trace")).json()
        assert trace["profile"]["thinking"] == enabled
        assert trace["stages"][2]["details"]["max_tokens"] == limit
        assert trace["stages"][2]["details"]["request_options"] == {
            "chat_template_kwargs": {"enable_thinking": enabled}
        }
    assert len(calls) == 2


@pytest.mark.asyncio
async def test_concurrent_cancel_and_retry(chat):
    client, path, calls = chat
    first, second = await asyncio.gather(
        *(client.post(path + "/turns", json=message("Wait")) for _ in range(2))
    )
    assert sorted([first.status_code, second.status_code]) == [202, 409]
    receipt = next(r.json() for r in (first, second) if r.status_code == 202)
    tid = receipt["turn_id"]
    for _ in range(100):
        if calls:
            break
        await asyncio.sleep(0.01)
    assert (await client.get(path)).json()["active_turn_id"] == tid
    for _ in range(2):
        assert (await client.post(f"/api/turns/{tid}/cancel")).json()[
            "status"
        ] == "cancelled"
    failed = await client.post(path + "/turns", json=message("Fail"))
    events = await client.get(failed.json()["events_url"])
    assert "private-test-marker" not in events.text
    for turn_id, tokens, cost in [
        (tid, 4, 0.0001),
        (failed.json()["turn_id"], 21, 0.001),
    ]:
        trace = (await client.get(f"/api/turns/{turn_id}/trace")).json()
        assert "private-test-marker" not in str(trace)
        details = [s["details"] for s in trace["stages"] if "cost_usd" in s["details"]]
        assert len(details) == 1 and details[0] == trace["stages"][3]["details"]
        assert details[0]["total_tokens"] == tokens and details[0]["cost_usd"] == cost
    before = (await client.get(path)).json()
    assert before["revision"] == 0
    assert [m["status"] for m in before["messages"]] == ["cancelled", "failed"]
    retry = await client.post(
        path + "/turns", json=message(retry_of=failed.json()["turn_id"])
    )
    await client.get(retry.json()["events_url"])
    assert len(calls) == 3 and len(calls[-1]) == 1
    assert (await client.get(path)).json()["revision"] == 1


def test_cancel_after_generation_cannot_repeat_billing_in_validation(url):
    store = Store(create_engine(url))
    try:
        with store.engine.begin() as conn:
            owner = identity(issue(conn))
        cid = store.create(owner)["id"]
        tid, _, _ = store.reserve(
            owner, cid, Command(**message()), Settings("test").profile
        )
        metrics = {"total_tokens": 42, "cost_usd": 0.003}
        for details in ({}, {}, metrics):
            assert store.advance(tid, details)
        assert (
            store.end(owner, tid, "cancelled", "user_cancelled", metrics) == "cancelled"
        )
        trace = store.trace(owner, tid)
        assert trace["stages"][3]["details"] == metrics
        assert trace["stages"][4]["details"] == {"error": "user_cancelled"}
        assert [s["stage"] for s in trace["stages"] if "cost_usd" in s["details"]] == [
            "generate"
        ]
    finally:
        store.engine.dispose()


def test_recover_orphan(url):
    store = Store(create_engine(url))
    with store.engine.begin() as conn:
        owner = identity(issue(conn))
    cid = store.create(owner)["id"]
    tid, _, _ = store.reserve(
        owner, cid, Command(**message()), Settings("test").profile
    )
    store.engine.dispose()
    recovered = Store(create_engine(url))
    recovered.startup()
    try:
        trace = recovered.trace(owner, tid)
        assert trace["status"] == "interrupted"
        assert trace["error"] == "service_restart"
        assert len(trace["stages"]) == 6
        assert recovered.history(owner, cid)["active_turn_id"] is None
    finally:
        recovered.shutdown()


async def test_revoked_browser_cannot_commit_chat(url):
    engine = create_engine(url)
    ended = asyncio.Event()

    async def interrupt(settings, messages, publish, metrics):
        with engine.begin() as conn:
            assert revoke(conn, owner)
        ended.set()
        return "Câu này chưa được gửi."

    app = create_app(Settings("fixture"), url, interrupt)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://testserver"
        ) as client,
    ):
        await client.get("/api/profiles")
        owner = identity(client.cookies.get("worldsim_session"))
        cid = (await client.post("/api/conversations")).json()["id"]
        path = f"/api/conversations/{cid}"
        receipt = (await client.post(path + "/turns", json=message())).json()
        await asyncio.wait_for(ended.wait(), timeout=4)
        assert (await client.get(receipt["events_url"])).status_code == 401
        assert (await client.get(path)).status_code == 401
        assert (await client.post(path + "/turns", json=message())).status_code == 401
        for _ in range(100):
            with engine.begin() as conn:
                error = conn.scalar(
                    text("SELECT error FROM turns WHERE id=:tid"),
                    {"tid": receipt["turn_id"]},
                )
            if error:
                break
            await asyncio.sleep(0.02)
        assert error == "session_revoked"
        with engine.begin() as conn:
            assert not conn.scalar(
                text(
                    "SELECT count(*) FROM messages WHERE conversation_id=:cid AND role='assistant'"
                ),
                {"cid": cid},
            )
    engine.dispose()

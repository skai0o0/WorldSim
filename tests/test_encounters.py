import asyncio
import json
from contextlib import asynccontextmanager
from uuid import uuid4

import httpx
import pytest
from alembic import command
from alembic.config import Config
from fastapi import HTTPException
from sqlalchemy import create_engine, text

from server.config import ROOT, Settings, database_url
from server.encounters.api import apply_step, reserve
from server.encounters.contracts import StartEncounter
from server.encounters.dialogue import advance, make_frame, parse
from server.inference import StreamError
from server.life.engine import Day
from server.life.package import GateDelay, Package
from server.life.state import ENGINE, digest, initial, replay
from server.life.templates import alley, studio
from server.main import create_app
from server.scene.contracts import SceneCommand
from server.scene.seed import HUY, MAI, SAU, VY
from server.sessions import identity, revoke
from server.store import Store

ASK = '"Ngày mai ai trực vậy?"'
WAIT = " **Tôi đợi 3 giây.**"


def snapshot(p, minute):
    return replay(initial(p), Day(p, initial(p)).run(), minute)


def frame(p, state, minute, actor=VY, listener=HUY):
    cmd = StartEncounter(
        id=uuid4(),
        day=1,
        minute=minute,
        actor=actor,
        listener=listener,
        state_hash=digest(state),
        expected_revision=1,
    )
    return make_frame(
        {"package": p.model_dump(), "engine": ENGINE, "revision": 1}, state, cmd
    )


def say(f, value, writer=lambda p: (p["lines"][0], {}), state=None):
    state = {"elapsed": 0} if state is None else state
    result = []
    for step in parse(value):
        event = advance(f, state, step, writer)
        result.append(event)
        if event["status"] == "blocked":
            break
    return result


def test_only_listener_evidence_at_the_selected_minute():
    p = alley()
    before = frame(p, snapshot(p, 735), 735)
    after = frame(p, snapshot(p, 736), 736)
    assert before["evidence"]["roster"]["name"] == "Mai"
    assert after["evidence"]["roster"]["name"] == "anh"
    assert after["address"][HUY]["address_term"] == "em"
    assert after["address"][VY]["address_term"] == "anh"
    reply = say(after, ASK + WAIT + " “Sao biết vậy?”" + WAIT)
    assert reply[1]["speech"]["words"].endswith("lượt anh.")
    assert reply[3]["decision"] == "board_source"
    payload = reply[1]["writer"]["packet"]
    assert payload["time"].endswith("12:16:02+07:00")
    assert payload["evidence"]["minute"] == 736
    assert "memory" not in payload and "ties" not in payload
    unseen = snapshot(p, 736)
    unseen["people"][MAI]["memory"].append({"secret": "private appointment"})
    assert say(frame(p, unseen, 736), ASK + WAIT) == reply[:2]
    # A visitor may hear the question, so the reply must be withheld.
    unseen["people"][SAU].update(place="rice_shop", activity="rest")
    restricted = frame(p, unseen, 736)
    assert "roster" not in restricted["evidence"]
    assert say(restricted, ASK)[0]["decision"] == "no_evidence"


def test_gate_does_not_upgrade_a_report_to_a_witness():
    p = alley()
    p.gate = GateDelay(site="rice_shop", day=1, opens=496, relay="named")
    s = snapshot(p, 541)
    for speaker, other, kind, phrase in [
        (HUY, VY, "gate_locked", "thấy tận mắt"),
        (VY, HUY, "gate_report", "nghe kể lại"),
    ]:
        f = frame(p, s, 541, other, speaker)
        reply = say(
            f, '"Sáng nay cửa có khóa không?"' + WAIT + ' "Sao biết vậy?"' + WAIT
        )
        assert reply[1]["writer"]["packet"]["evidence"]["kind"] == kind
        assert phrase in reply[3]["speech"]["words"]
        assert "roster" not in str(reply[1]["writer"]["packet"])
        assert say(f, '"Hôm qua cửa có khóa không?"')[0]["status"] == "quiet"


def test_no_counter_id_dependency():
    p = studio()
    s = snapshot(p, 736)
    f = frame(p, s, 736, "singer", "musician")
    result = say(f, '"Đang làm gì vậy?"' + WAIT)
    assert result[-1]["speech"]["actor"] == "musician"
    assert result[-1]["writer"]["packet"]["to"] == f["names"]["singer"]
    assert say(f, "*Vy đợi 2 giây.*")[0]["status"] == "blocked"


def test_only_current_speaking_form_reaches_the_writer():
    data = alley().model_dump()
    for bond in data["bonds"]:
        if (bond["actor"], bond["target"]) == (HUY, VY):
            bond["forms"] = {
                "company": {"own": "tôi", "other": "cô"},
                "message": {"own": "tớ", "other": "cậu"},
            }
    p = Package.model_validate(data)
    f = frame(p, snapshot(p, 736), 736)
    result = say(f, '"Chào anh."' + WAIT)[-1]
    packet = result["writer"]["packet"]
    assert (packet["self_term"], packet["address_term"], packet["usage"]) == (
        "tôi",
        "cô",
        "company",
    )
    assert result["speech"]["words"] == "Chào cô."
    assert "cậu" not in str(packet) and "tớ" not in str(packet)
    assert f["address"][VY]["self_term"] == "em"


def test_wait_cannot_jump_past_a_boundary_or_destroy_a_bid():
    p = alley()
    f = frame(p, snapshot(p, 736), 736)
    state = {"elapsed": 57}
    result = say(f, ASK + WAIT, state=state)
    assert result[-1]["reason"] == "minute_boundary"
    assert state["elapsed"] == 57 and state["pending"]["due"] == 59
    completion = say(f, "*Đợi 2 giây.*", state=state)
    assert completion[0]["speech"]["at"] == 59 and "pending" not in state


def test_scope_interruptions_and_publication():
    p = alley()
    f = frame(p, snapshot(p, 736), 736)
    for private in [
        '*Tôi nghĩ "Chào anh."*',
        "Chào anh",
        '"Chào anh',
        "*Tôi rời quán.*",
    ]:
        assert say(f, private)[0]["reason"] == "unsupported"
    assert say(f, '"Chị Mai ơi, đang làm gì vậy?"')[0]["reason"] == "check_listener"
    reply = say(
        f, '"Anh Huy ơi, đang làm gì vậy?" *Đợi 1 giây.* "Đừng trả lời nha."' + WAIT
    )
    assert reply[0]["status"] == "scheduled" and reply[2]["superseded"]
    assert reply[2]["decision"] == "space_requested" and reply[-1]["status"] == "wait"
    assert say(f, '"Tiền lương tháng này sao rồi?"')[0]["decision"] == "private"
    assert say(f, ASK, state={"elapsed": 58})[0]["reason"] == "minute_boundary"
    invalid = say(f, ASK + WAIT, lambda p: ("forbidden draft", {}))[-1]
    assert invalid["writer"]["source"] == "approved_line" and "forbidden" not in str(
        invalid
    )

    def offline(_):
        raise StreamError("timeout")

    failed = say(f, ASK + WAIT, offline)[-1]
    assert failed["status"] == "failed" and "speech" not in failed
    f["available"] = False
    assert say(f, ASK)[0]["decision"] == "occupied"
    with pytest.raises(HTTPException, match="out_of_range"):
        frame(p, snapshot(p, 535), 535)


@pytest.fixture(scope="module")
def url():
    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.attributes["database_url"] = database_url(test=True)
    command.upgrade(cfg, "head")
    return cfg.attributes["database_url"]


def turn(rev, words):
    return {"expected_revision": rev, "text": words, "id": str(uuid4())}


@pytest.fixture
async def conversation(url):
    async with open_conversation(url) as context:
        yield context


@asynccontextmanager
async def open_conversation(url):
    calls = []
    hold = asyncio.Event()
    hold.set()
    entered = asyncio.Event()

    async def generate(route, messages, callback, metrics):
        packet = json.loads(messages[-1]["content"])
        calls.append(packet)
        entered.set()
        await asyncio.wait_for(hold.wait(), 5)
        return packet["lines"][0]

    app = create_app(Settings("test"), url, generate)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://testserver"
        ) as client,
    ):
        await client.get("/api/profiles")
        wid = str(uuid4())
        world = "/api/worlds/" + wid
        assert (
            await client.post(
                "/api/worlds",
                json={"id": wid, "package": alley().model_dump(mode="json")},
            )
        ).status_code == 201
        assert (
            await client.post(
                world + "/runs",
                json={"id": str(uuid4()), "expected_revision": 0, "days": 1},
            )
        ).status_code == 200
        at = (await client.get(world + "?day=1&minute=736")).json()
        origin = {
            "expected_revision": 1,
            "id": str(uuid4()),
            "actor": VY,
            "listener": HUY,
            "day": 1,
            "minute": 736,
            "state_hash": at["state_hash"],
        }
        res = await client.post(world + "/encounters", json=origin)
        assert res.status_code == 201, res.text
        yield (
            client,
            world,
            origin,
            "/api/encounters/" + origin["id"],
            calls,
            hold,
            entered,
        )


async def test_pinned_fork_replay_and_visibility(conversation):
    c, world, origin, path, calls, _, _ = conversation
    start = world + "/encounters"
    base = (await c.get(world)).json()
    assert (await c.get(start)).json()[0]["id"] == origin["id"]
    for patch, status in [
        ({"state_hash": "0" * 64}, 409),
        ({"actor": HUY}, 422),
        ({"minute": 1440}, 422),
        ({"listener": SAU}, 422),
    ]:
        res = await c.post(start, json={**origin, "id": str(uuid4()), **patch})
        assert res.status_code == status, res.text
    assert (await c.post(start, json={**origin, "listener": MAI})).status_code == 409
    cmd = turn(0, ASK + WAIT + ' *Tôi rời quán.* "Câu chưa nói."')
    answer = await c.post(path + "/turns", json=cmd)
    assert answer.status_code == 200, answer.text
    data = answer.json()
    assert data["revision"] == 2 and data["elapsed"] == 3
    latest = data["turns"][0]
    assert (
        latest["status"] == "blocked"
        and latest["cursor"] == 2
        and len(latest["plan"]) == 4
    )
    assert latest["steps"][1]["writer"]["source"] == "local_model"
    assert (await c.post(path + "/turns", json=cmd)).json() == data
    assert (await c.post(path + "/turns", json={**cmd, "text": ASK})).status_code == 409
    assert (await c.post(path + "/turns", json=turn(0, ASK))).status_code == 409
    assert (await c.get(path)).json() == data and len(calls) == 1
    heard = (await c.get(path + "/observations/" + MAI)).json()
    assert [e["at"] for e in heard] == [0, 2]
    assert "writer" not in str(heard) and "Câu chưa nói" not in str(heard)
    assert (await c.get(path + "/observations/" + SAU)).json() == []
    assert (await c.get(world)).json() == base
    assert (
        await c.post(
            world + "/runs",
            json={"expected_revision": 1, "id": str(uuid4()), "days": 1},
        )
    ).status_code == 200
    assert (await c.post(start, json=origin)).json() == data
    assert (await c.post(start, json={**origin, "id": str(uuid4())})).status_code == 409
    assert (await c.get(world + "/replay")).json()["inference_calls"] == 0
    assert len(calls) == 1
    c.cookies.clear()
    await c.get("/api/profiles")
    for endpoint in [path, start, path + "/observations/" + MAI]:
        assert (await c.get(endpoint)).status_code == 404
    assert (await c.post(path + "/turns", json=turn(2, ASK))).status_code == 404


async def test_no_publication_after_revocation(conversation, url):
    c, _, origin, path, calls, hold, entered = conversation
    hold.clear()
    cmd = turn(0, ASK + WAIT)
    active = asyncio.create_task(c.post(path + "/turns", json=cmd))
    await asyncio.wait_for(entered.wait(), 3)
    retry = (await c.post(path + "/turns", json=cmd)).json()
    assert retry["revision"] == 1 and retry["due"] == 2 and len(calls) == 1
    assert (await c.post(path + "/turns", json=turn(1, WAIT))).status_code == 409
    engine = create_engine(url)
    with engine.begin() as conn:
        assert revoke(conn, identity(c.cookies["worldsim_session"]))
    hold.set()
    assert (await active).status_code == 401
    with engine.connect() as conn:
        rev, state = conn.execute(
            text("SELECT revision,state FROM encounters WHERE id=:id"),
            {"id": origin["id"]},
        ).one()
        assert rev == 1 and state["elapsed"] == 0 and state["pending"]["due"] == 2
    engine.dispose()


async def test_process_restart_keeps_only_the_committed_prefix(url):
    engine = create_engine(url)
    cmd = SceneCommand.model_validate(turn(0, ASK + WAIT))
    async with open_conversation(url) as (c, _, origin, _, calls, _, _):
        user = identity(c.cookies["worldsim_session"])
        eid = origin["id"]
        with engine.begin() as conn:
            assert reserve(conn, user, eid, cmd)
        assert apply_step(
            engine, user, eid, cmd.id, lambda _: pytest.fail("unexpected generation")
        )
        assert not calls
    store = Store(engine)
    store.startup()
    try:
        with engine.begin() as conn:
            assert not reserve(conn, user, eid, cmd)
            saved = conn.execute(
                text(
                    "SELECT cursor,status,reason,steps FROM encounter_turns WHERE encounter_id=:eid"
                ),
                {"eid": eid},
            ).one()
            assert (saved.cursor, saved.status, saved.reason) == (
                1,
                "interrupted",
                "service_restart",
            )
            assert len(saved.steps) == 1 and saved.steps[0]["speech"]["actor"] == VY
        assert not apply_step(
            engine, user, eid, cmd.id, lambda _: pytest.fail("automatic retry")
        )
    finally:
        store.shutdown()

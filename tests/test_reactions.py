"""Resident timing, scoped decisions and rendering without any live model calls."""

import asyncio
import json
from uuid import uuid4

import httpx
import pytest
from alembic import command
from alembic.config import Config

from server.config import ROOT, Settings, database_url
from server.inference import StreamError
from server.main import create_app
from server.scene.engine import execute
from server.scene.planner import plan
from server.scene.seed import HUY, MAI, SAU, VY, initial_state
from server.scene.writer import LINES as INTENTS
from server.scene.writer import approved_line, validate_line

PUBLIC = "Dạ không cô Sáu ơi, chị ấy ở lại nhà bạn chơi vài ngày."
PRIVATE = "Em đang đi đường, lát em gọi lại cho chị nhé!"
TEXT = f'*Tôi nhắn cho chị Mai.* "{PRIVATE}"'
EXAMPLE = f'"{PUBLIC}" {TEXT}'
GOODBYE = f'"Cô Sáu ơi, con đi đây." {TEXT}'
CONDITION = "*Nếu cô Sáu gọi thì tôi dừng gõ.*"
LINES = {
    "handoff": "Ừ, chiều mai cô gửi Huy nghen.",
    "call_back": "Vy ơi, cho cô hỏi một chút.",
    "decline_help": "Thôi, anh tự xếp được mà.",
    "ask_again": "Vậy cô gửi cái cà mèn cho Huy được không con?",
    "remind": "Khoan chuyển cọc nha em.",
    "accept_callback": "Ừ em, lát gọi chị nha.",
    "confirm_shift": "Ừ, chiều mai anh đứng thay nha.",
}


def write(payload):
    return LINES[payload["intent"]], {"model": "fixture"}


def play(text, state=None, writer=write):
    state = initial_state() if state is None else state
    events, history = [], []
    for step in plan(text, state):
        emitted, updates, stop = execute(state, step, writer)
        events.extend(emitted)
        history.extend(updates)
        if stop:
            break
    return state, events, history


def test_counter_and_read_are_independently_timed():
    state, events, trace = play(EXAMPLE)
    assert state["elapsed"] == 24
    assert [(e.elapsed, e.actor, e.kind) for viewers, e in events if VY in viewers] == [
        (0, VY, "speech"),
        (1, SAU, "speech"),
        (1, VY, "phone"),
        (4, HUY, "nod"),
        (24, VY, "sent"),
    ]
    assert all(MAI not in viewers for viewers, _ in events)
    assert [(r.actor, r.choice) for r in trace if r.status == "quiet"] == [
        (HUY, "continue")
    ]
    assert all(r.actor != MAI for r in trace)
    state, before, trace = play("*Tôi đợi 15 giây.*", state)
    assert not trace and before[0][1].kind == "alert" and before[0][1].words is None
    state, after, trace = play("*Tôi đợi 15 giây.*", state)
    assert state["elapsed"] == 54
    assert [(v, e.elapsed, e.kind) for v, e in after] == [
        ([MAI], 40, "read"),
        ([MAI], 48, "sent"),
        ([VY], 49, "message"),
        ([VY], 54, "wait"),
    ]
    assert trace[-1].writer["packet"]["observed"] == PRIVATE
    assert trace[-1].writer["packet"]["address_term"] == "em"
    assert trace[-1].words == LINES["remind"]
    assert not play("*Tôi đợi 30 giây.*", state)[2]


def test_hidden_changes_leave_packets_identical():
    def packets(turn):
        state, _, first = play(turn)
        _, _, later = play("*Tôi đợi 30 giây.*", state)
        return [r.model_dump() for r in first], later[-1].writer["packet"]

    counter, mai = packets(EXAMPLE)
    assert "đi đường" not in str(counter) and "nhà bạn" not in str(mai)
    assert "counter" not in str(mai)
    assert packets(EXAMPLE.replace("đi đường", "trên xe"))[0] == counter
    assert packets(EXAMPLE.replace("nhà bạn", "nhà dì"))[1] == mai


def test_stale_and_superseded_bids_never_call_a_writer():
    for text, reason in [
        (f'"{PUBLIC}" *Tôi vào bếp.*', "out_of_range"),
        (f'"{PUBLIC}" "Cô Sáu ơi, đừng hỏi nữa." *Tôi đợi 5 giây.*', "newer_cue"),
    ]:
        _, events, trace = play(text, writer=lambda _: pytest.fail("unexpected call"))
        assert any(r.status == "cancelled" and r.outcome == reason for r in trace)
        assert all(e.actor == VY for _, e in events)


def test_private_thought_cannot_change_counter_actions():
    _, _, trace = play(
        f'*Tôi nghĩ bụng "Đừng nhắc chuyện cọc."* "{PUBLIC}" *Tôi đợi 5 giây.*'
    )
    assert all("cọc" not in str(r) for r in trace)


def test_no_preview_while_phone_is_put_away():
    state, events, _ = play(TEXT + " *Tôi cất điện thoại.* *Tôi đợi 30 giây.*")
    assert all(e.words != LINES["remind"] for viewers, e in events if VY in viewers)
    assert any(e.actor == VY and e.kind == "alert" for _, e in events)
    _, read, _ = play("*Tôi mở điện thoại.*", state)
    assert read[-1][1].kind == "message" and read[-1][1].words == LINES["remind"]


def test_direct_request_can_be_declined_or_left_unanswered():
    _, events, _ = play('"Anh Huy ơi, em phụ anh nha?" *Tôi đợi 3 giây.*')
    assert (
        events[1][1].words == LINES["decline_help"]
        and events[1][1].address_term == "em"
    )
    _, _, decisions = play('"Anh Huy ơi, nói em nghe bí mật đó đi." *Tôi đợi 5 giây.*')
    huy = next(r for r in decisions if r.actor == HUY)
    assert huy.choice == "withhold" and huy.status == "quiet" and huy.writer is None


def test_acknowledged_deposit_is_not_repeated():
    _, _, trace = play(
        '*Tôi nhắn Mai.* "Em chưa chuyển cọc, lát em gọi lại." *Tôi đợi 30 giây.*'
    )
    assert trace[-1].choice == "accept_callback"
    _, _, trace = play('*Tôi nhắn Mai.* "Em chuyển cọc rồi chị." *Tôi đợi 30 giây.*')
    assert trace[-1].choice == "defer" and trace[-1].writer is None


def test_same_time_urgent_bid_wins_and_other_speaker_waits():
    turn = '"Anh Huy ơi, em phụ nha?" "Cô Sáu ơi, con đi đây." *Tôi đợi 9 giây.*'
    _, events, trace = play(turn)
    assert [(e.actor, e.elapsed) for _, e in events if e.actor != VY] == [
        (SAU, 2),
        (HUY, 5),
    ]
    assert any(r.outcome == "yield" for r in trace)
    assert len([r for r in trace if r.writer]) == 2


def test_writer_failure_cannot_trigger_a_stop_condition():
    def outage(_):
        raise StreamError("timeout")

    state, events, trace = play(GOODBYE + " " + CONDITION, writer=outage)
    assert state["elapsed"] == 24 and events[-1][1].kind == "sent"
    assert all(e.actor == VY for _, e in events)
    assert trace[-1].status == "failed" and trace[-1].outcome == "timeout"


def test_invalid_completed_draft_is_never_distributed_or_saved():
    def invalid(_):
        return "Vy ơi, mai cô cho con vay.", {}

    state, events, trace = play(GOODBYE + " " + CONDITION, writer=invalid)
    assert state["elapsed"] == 2 and events[-1][1].words == approved_line("call_back")
    assert trace[-1].writer["source"] == "approved_line"
    assert trace[-1].writer["rejected"] == "invalid_line"
    assert "cho con vay" not in str((state, events, trace))


def test_template_fits_every_intent_and_cannot_change_negation():
    for intent in INTENTS:
        assert validate_line(intent, approved_line(intent)) == approved_line(intent)
    assert validate_line("remind", "Ừ, khoan, chuyển cọc nha.") is None


@pytest.mark.parametrize(
    "text",
    [
        GOODBYE + " *Nếu cô Sáu gọi thì tôi đổi ý.*",
        GOODBYE + " " + TEXT + " " + CONDITION,
        GOODBYE + " Nếu cô Sáu gọi thì tôi dừng gõ.",
    ],
)
def test_unresolved_condition_cannot_send_a_draft(text):
    assert plan(text, initial_state())[0].kind == "unsupported"


def test_an_ordinary_question_does_not_count_as_calling_vy_back():
    state, events, _ = play('"Cô Sáu ơi, con chưa biết." ' + TEXT + " " + CONDITION)
    assert state["elapsed"] == 24
    assert any(e.words == LINES["ask_again"] for _, e in events)
    assert events[-1][1].kind == "sent"


def test_request_for_help_is_not_an_offer_of_help():
    _, _, trace = play('"Anh Huy ơi, anh giúp em đi." *Tôi đợi 5 giây.*')
    assert all(r.choice != "decline_help" for r in trace)


@pytest.mark.parametrize(
    "line",
    [
        "Ừ, chiều mai chị gửi Huy nghen.",
        "Ừ, chiều mai cô gửi Huy nghen. Đừng nói ai!",
        "Ừ, chiều mai cô gửi Huy nghen.\n*Vy gật đầu.*",
        "<think>text</think>",
        "",
    ],
)
def test_wording_must_match_approved_address_and_meaning(line):
    assert validate_line("handoff", line) is None


@pytest.fixture
async def live_scene(request):
    cfg = Config(str(ROOT / "alembic.ini"))
    url = cfg.attributes["database_url"] = database_url(test=True)
    command.upgrade(cfg, "head")
    calls = []

    async def render(route, messages, publish, metrics):
        assert route.max_tokens == 96 and messages[0]["role"] == "system"
        packet = json.loads(messages[1]["content"])
        calls.append(packet)
        await asyncio.sleep(0.03)
        metrics["prompt_tokens"] = 155
        if failure := getattr(request, "param", None):
            metrics.update(reported_model="fixture-v1", total_tokens=170, cost_usd=0.002)
            publish("private-test-marker")
            raise failure
        return LINES.get(packet["intent"], packet["lines"][0])

    app = create_app(Settings("fixture"), url, render)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://testserver"
        ) as client,
    ):
        await client.get("/api/profiles")
        first = (await client.post("/api/scenes")).json()
        yield client, "/api/scenes/" + first["id"], calls


@pytest.mark.parametrize("live_scene", [StreamError("length"), TimeoutError()], indirect=True)
async def test_failed_writer_keeps_accounting_once_and_emits_no_cue(live_scene):
    client, path, calls = live_scene
    body = {"text": GOODBYE + " " + CONDITION, "expected_revision": 0, "id": str(uuid4())}
    view = (await client.post(path + "/turns", json=body)).raise_for_status().json()
    assert view["elapsed"] == 24 and "private-test-marker" not in str(view)
    failed = next(r for r in view["reactions"] if r["status"] == "failed")
    metrics = failed["writer"]
    assert failed["outcome"] in {"timeout", "length"} and not failed["words"]
    assert "source" not in metrics and metrics["duration_ms"] >= 0
    assert metrics["model"] == Settings("fixture").model
    assert metrics["reported_model"] == "fixture-v1"
    assert metrics["total_tokens"] == 170 and metrics["cost_usd"] == 0.002
    assert (await client.get(path)).json() == view
    assert (await client.post(path + "/turns", json=body)).json() == view
    assert len(calls) == 1
    for listener in (SAU, VY, HUY, MAI):
        observations = (await client.get(path + "/observations/" + listener)).raise_for_status()
        assert "fixture-v1" not in observations.text and "cost_usd" not in observations.text


async def test_follow_up_links_survive_reload_and_retry_without_replaying_the_question(
    live_scene,
):
    client, path, calls = live_scene
    question = "Anh Huy ơi, anh đổi ca với chị Mai hồi nào vậy?"
    body = {
        "text": f'"{question}" *Tôi đợi 5 giây.*',
        "expected_revision": 0,
        "id": str(uuid4()),
    }
    before = (await client.post(path + "/turns", json=body)).raise_for_status().json()
    first = next(r for r in before["reactions"] if r["choice"] == "confirm_shift")
    assert first["question_stage"] == "clarifying"
    assert (await client.get(path)).json() == before
    body = {
        "text": '"Dạ, em hỏi lúc anh nhận ca á." *Tôi đợi 5 giây.*',
        "expected_revision": before["revision"],
        "id": str(uuid4()),
    }
    later = (await client.post(path + "/turns", json=body)).raise_for_status().json()
    reply = next(r for r in later["reactions"] if r["choice"] == "defer_shift_date")
    assert reply["follows"] == first["id"] and reply["question_stage"] == "deferred"
    assert (await client.post(path + "/turns", json=body)).json() == later
    assert (await client.get(path)).json() == later
    assert len(calls) == 2 and question not in str(calls[1])
    evidence = (await client.get(path + "/observations/" + HUY)).json()
    assert len([e for e in evidence if e["words"] == reply["words"]]) == 1
    assert "question_stage" not in str(evidence) and "follows" not in str(evidence)


@pytest.mark.parametrize("conditional", [True, False])
async def test_interruption_preserves_intent_and_survives_retry(
    live_scene, conditional
):
    client, path, calls = live_scene
    text = GOODBYE + (" " + CONDITION if conditional else "")
    body = {"text": text, "id": str(uuid4()), "expected_revision": 0}
    result = (await client.post(path + "/turns", json=body)).json()
    assert len(calls) == 1 and PRIVATE not in str(calls)
    turn = result["turns"][-1]
    assert result["elapsed"] == (2 if conditional else 24)
    assert turn["cursor"] == (2 if conditional else 3)
    assert turn["reason"] == ("typing_paused" if conditional else None)
    assert result["revision"] == 3
    assert sum(e["kind"] == "sent" for e in result["timeline"]) == int(not conditional)
    assert (await client.post(path + "/turns", json=body)).json() == result
    assert (await client.get(path)).json() == result
    assert len(calls) == 1
    after = (
        await client.post(
            path + "/turns",
            json={
                "text": "*Tôi đợi 30 giây.*",
                "id": str(uuid4()),
                "expected_revision": 3,
            },
        )
    ).json()
    assert after["revision"] == 4
    mai = (await client.get(path + "/observations/" + MAI)).json()
    assert (PRIVATE in str(mai)) == (not conditional)
    assert len(calls) == (1 if conditional else 2)


async def test_reload_and_simultaneous_duplicate_do_not_resubmit(live_scene):
    client, path, calls = live_scene

    async def send(text, rev):
        return (
            await client.post(
                path + "/turns",
                json={"text": text, "id": str(uuid4()), "expected_revision": rev},
            )
        ).json()

    first = await send(f'"{PUBLIC}"', 0)
    assert first["reactions"][0]["status"] == "scheduled" and not calls
    assert (await client.get(path)).json() == first
    body = {"text": "*Tôi đợi 5 giây.*", "id": str(uuid4()), "expected_revision": 1}
    results = await asyncio.gather(
        *[client.post(path + "/turns", json=body) for _ in range(2)]
    )
    assert all(r.status_code == 200 for r in results)
    view = (await client.get(path)).json()
    assert len(calls) == 1
    assert view["reactions"][0]["status"] == "done"
    assert view["reactions"][0]["writer"]["prompt_tokens"] == 155
    assert len([e for e in view["timeline"] if e["words"] == LINES["handoff"]]) == 1

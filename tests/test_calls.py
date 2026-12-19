"""Live call routing with synthetic wording. No test hands control of Vy to a model."""

from uuid import uuid4

import httpx
import pytest
from alembic import command
from alembic.config import Config

from server.config import ROOT, Settings, database_url
from server.main import create_app
from server.scene.engine import Blocked, execute
from server.scene.planner import plan
from server.scene.seed import HUY, MAI, SAU, VY, initial_state
from server.scene.writer import approved_line

DIAL = "*Tôi gọi lại cho chị Mai.*"
CHECK = '"A lô, chị nghe rõ không?"'
DEPOSIT = '"Chị ơi, em chuyển tiền đặt cọc năm triệu ở số 23 nhé?"'
LOAN = '"Chị Mai, hôm qua chị hứa cho em mượn năm triệu mà. Chị quên rồi hả?"'
NEED = '"Em cần tiền chiều nay chị ạ."'
WAIT = "*Tôi đợi 3 giây.*"
INBOX = "*Tôi nhắn chị Mai.*"
READ = "*Tôi đợi 30 giây.*"


def play(state, text):
    events, packets, history = [], [], []

    def write(packet):
        packets.append(packet)
        return approved_line(packet["intent"]), {}

    reason = None
    for step in plan(text, state):
        try:
            changes, choices, reason = execute(state, step, write)
        except Blocked as err:
            reason = str(err)
            break
        history.extend(choices)
        events.extend(changes)
        if reason:
            break
    return events, packets, history, reason


def seen(events, viewer):
    return [e for audience, e in events if viewer in audience]


@pytest.mark.parametrize(
    "action",
    [
        "Tôi gọi cho chị Mai và anh Huy.",
        "Tôi gọi cho chị Mai, An.",
        "Tôi nhắn tin cho chị Mai và cô Sáu.",
        "Tôi nói với cô Sáu, anh Huy và chị Mai.",
    ],
)
def test_recipient_list_blocks_before_any_contact(action):
    state = initial_state()
    value = f'*{action}* "Chuyện riêng."'
    steps = plan(value, state)
    assert steps[0].kind == "clarify" and steps[0].basis == "recipient_list"
    events, packets, history, stop = play(state, value)
    assert stop == "ambiguous_target" and not events and not packets and not history
    assert state == initial_state()


def test_recipient_list_preserves_distinct_steps():
    state = initial_state()
    events, _, _, stop = play(state, "*Tôi đợi 2 giây rồi gọi chị Mai và Huy.*")
    assert stop == "ambiguous_target" and state["elapsed"] == 2
    assert not seen(events, MAI)
    events, _, _, stop = play(state, "*Tôi gọi chị Mai và đợi 3 giây.*")
    assert not stop and state["elapsed"] == 9
    assert len([e for e in seen(events, MAI) if e.kind == "ring"]) == 1


@pytest.mark.parametrize("speaker", [False, True])
def test_two_sides_of_a_voice_call_and_no_contact_leak(speaker):
    state = initial_state()
    events, packets, _, stop = play(
        state, DIAL + CHECK + ("*Tôi bật loa ngoài.*" if speaker else "") + WAIT
    )
    assert not stop and state["elapsed"] == 7
    assert packets[0]["channel"] == "voice_call"
    assert "counter" not in str(packets)
    assert seen(events, MAI)[-1].self_term == "chị"
    assert seen(events, VY)[-2].address_term == "em"
    for actor in [HUY, SAU]:
        observations = seen(events, actor)
        assert all(
            e.target is None and e.actor != MAI and e.address_term is None
            for e in observations
        )
        assert [e.kind for e in observations] == ["phone", "overheard"] + (
            ["speaker_audio"] if speaker else []
        )
        assert observations[1].words == CHECK.strip('"')
        if speaker:
            assert (
                observations[-1].actor is None and observations[-1].device_owner == VY
            )
        assert (approved_line("check_audio") in str(observations)) == speaker


def test_moving_out_of_range_and_turning_off_the_speaker():
    state = initial_state()
    events, packets, _, stop = play(
        state, DIAL + "*Tôi bật loa ngoài.*" + CHECK + "*Tôi vào bếp.*" + DEPOSIT + WAIT
    )
    assert not stop and len(packets) == 2
    assert not any(e.kind == "speaker_audio" for e in seen(events, HUY))
    assert "năm triệu" not in str(seen(events, SAU))
    events, _, _, stop = play(
        state, "*Tôi quay lại quầy.*" + CHECK + "*Tôi tắt loa ngoài.*" + WAIT
    )
    assert not stop and state["call_mode"] == "handset"
    assert not any(e.kind == "speaker_audio" for e in seen(events, HUY))


def test_recheck_audience_before_writing_sensitive_words():
    state = initial_state()
    events, packets, history, stop = play(
        state, DIAL + DEPOSIT + "*Tôi bật loa ngoài.*" + WAIT
    )
    assert not stop and not packets
    assert history[-1].outcome == "speaker_privacy" and history[-1].writer is None
    assert all(e.actor != MAI or not e.words for _, e in events)
    events, packets, _, stop = play(state, "*Tôi tắt loa ngoài.*" + DEPOSIT + WAIT)
    assert not stop and packets[0]["intent"] == "remind"
    assert "khoan" not in str(seen(events, HUY)).casefold()
    assert "khoan" in seen(events, VY)[-2].words.casefold()


def test_partial_audio_has_only_the_perceived_fragment():
    heard = []
    for amount in ["năm triệu", "bảy trăm nghìn"]:
        text = DEPOSIT.replace("năm triệu", amount)
        events, packets, _, stop = play(
            initial_state("noisy_counter"), DIAL + text + WAIT
        )
        assert not stop and amount in packets[0]["observed"]
        heard.append(seen(events, HUY))
        assert seen(events, SAU)[-1].words == "đặt cọc"
        assert heard[-1][-1].target is None
    assert heard[0] == heard[1]


@pytest.mark.parametrize(
    "step,reason",
    [
        ("*Tôi bật loa ngoài.*", "no_call"),
        (DIAL + DIAL, "call_active"),
        (DIAL + INBOX + LOAN, "call_active"),
        (DIAL + "*Tôi cất điện thoại.*", "call_active"),
        ("*Tôi cất điện thoại.*" + DIAL, "phone_unavailable"),
        (DIAL + '"Anh Huy ơi, giúp em với!"', "ambiguous_target"),
    ],
)
def test_blocked_channel_never_sends(step, reason):
    events, packets, _, stop = play(initial_state(), step)
    assert stop == reason and not packets and not any(e.words for _, e in events)


def test_hangup_power_loss_and_rapid_redial_drop_stale_replies():
    _, packets, history, stop = play(
        initial_state(), DIAL + DEPOSIT + "*Tôi cúp máy.*" + DIAL + WAIT
    )
    assert not stop and not packets
    assert any(r.outcome == "disconnected" for r in history)
    state = initial_state("battery")
    _, packets, history, _ = play(state, "*Tôi đợi 18 giây.*" + DIAL + CHECK + WAIT)
    assert (
        state["call_mode"] == "off"
        and not packets
        and history[-1].outcome == "disconnected"
    )
    _, _, _, stop = play(state, DIAL)
    assert stop == "power_loss"


def test_missed_calls_are_indistinguishable_and_messages_wait_for_attention():
    logs = []
    for variant in ["sleeping", "overtime"]:
        state = initial_state(variant)
        events, packets, _, stop = play(state, INBOX + DEPOSIT + READ + DIAL + CHECK)
        assert stop == "no_answer" and not packets
        assert all(not e.words for e in seen(events, MAI))
        assert (
            not seen(events, MAI)
            if variant == "sleeping"
            else seen(events, MAI)[0].kind == "ring"
        )
        logs.append(seen(events, VY))
        assert CHECK.strip('"') not in str(events)
        events, packets, _, stop = play(state, "*Tôi đợi 80 giây.*")
        assert not stop and len(packets) == 1
        assert [e.kind for e in seen(events, MAI)] == ["missed", "read", "sent"]
        assert [e.kind for e in seen(events, VY)] == ["message", "wait"]
        assert seen(events, MAI)[1].elapsed == 121
    assert logs[0] == logs[1]


def test_a_notification_and_a_call_have_separate_audiences():
    state = initial_state()
    events, packets, _, stop = play(state, INBOX + DEPOSIT + DIAL + CHECK + READ)
    assert not stop and [p["intent"] for p in packets] == ["check_audio"]
    assert "năm triệu" not in str(seen(events, HUY))
    assert "năm triệu" not in str(seen(events, MAI))
    events, packets, _, stop = play(state, "*Tôi cúp máy.*" + READ)
    assert not stop and packets[0]["channel"] == "direct_message"
    assert [e.kind for e in seen(events, MAI)] == ["hang_up", "read", "sent"]
    assert not seen(events, HUY)


def test_withdrawal_cancels_a_pending_answer_and_can_be_lifted():
    state = initial_state()
    _, packets, trace, stop = play(
        state, DIAL + DEPOSIT + '"Chị đừng trả lời nữa."' + WAIT
    )
    assert not stop and not packets and any(r.outcome == "newer_cue" for r in trace)
    _, packets, trace, _ = play(state, DEPOSIT + WAIT)
    assert not packets and trace[-1].reason == "space_requested"
    _, packets, _, _ = play(state, '"Chị trả lời em được rồi."' + DEPOSIT + WAIT)
    assert len(packets) == 1
    assert state["residents"][MAI]["trust"] == 82


@pytest.mark.parametrize(
    "variant,can_help", [("standard", False), ("assistance", True)]
)
def test_deferred_truth_and_a_fresh_offer(variant, can_help):
    state = initial_state(variant)
    events, packets, _, stop = play(
        state, INBOX + LOAN + READ + INBOX + LOAN + READ + INBOX + NEED + READ
    )
    assert not stop
    assert [p["intent"] for p in packets] == ["ask_when"] + (
        ["offer_today"] if can_help else []
    )
    assert all("năm triệu" not in str(seen(events, i)) for i in (HUY, SAU))
    terms = state["loan_events"]
    assert [r["amount"] for r in terms] == [5_000_000, 5_000_000] + (
        [2_000_000] if can_help else []
    )
    assert all(
        r["kind"] == "reported_promise" and r["actor"] == VY and r["about_day"] == -1
        for r in terms[:2]
    )
    if can_help:
        assert terms[-1]["actor"] == MAI and terms[-1]["about_day"] == 0
        assert terms[-1]["kind"] == "present_offer" and "năm triệu" not in str(
            packets[-1]
        )
    assert "debt" not in state and "transfer" not in state


@pytest.mark.parametrize(
    "line",
    [
        '"Hôm qua chị không hứa cho em mượn năm triệu."',
        '"Hôm qua chị hứa cho em mượn năm triệu?"',
        '"Hôm qua chị hứa cho em mượn năm triệu?!"',
        '"Hôm qua chị hứa cho em mượn năm triệu hay ba triệu?"',
        '"Cô bảo hôm qua chị hứa cho em mượn năm triệu."',
    ],
)
def test_no_false_structured_claims(line):
    state = initial_state("assistance")
    _, packets, _, _ = play(state, INBOX + line + READ + INBOX + NEED + READ)
    assert not packets
    assert not state.get("loan_events")


async def test_call_across_reloads_and_duplicate_posts():
    cfg = Config(str(ROOT / "alembic.ini"))
    url = cfg.attributes["database_url"] = database_url(test=True)
    command.upgrade(cfg, "head")

    async def fake(*args):
        return approved_line("check_audio")

    app = create_app(Settings("fixture"), url, fake)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://testserver"
        ) as client,
    ):
        await client.get("/api/profiles")
        path = "/api/scenes/" + (await client.post("/api/scenes")).json()["id"]
        cmd = {
            "id": str(uuid4()),
            "text": DIAL + CHECK + "*Tôi bật loa ngoài.*",
            "expected_revision": 0,
        }
        before = (await client.post(path + "/turns", json=cmd)).json()
        assert before["call_mode"] == "speaker"
        assert (await client.get(path)).json() == before
        assert (await client.post(path + "/turns", json=cmd)).json() == before
        wait = {
            "id": str(uuid4()),
            "text": WAIT,
            "expected_revision": before["revision"],
        }
        after = (await client.post(path + "/turns", json=wait)).json()
        assert (await client.post(path + "/turns", json=wait)).json() == after
        hearing = (await client.get(path + "/observations/" + HUY)).json()
        assert len([e for e in hearing if e["kind"] == "speaker_audio"]) == 1

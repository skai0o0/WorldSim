import pytest

from server.scene.engine import execute
from server.scene.planner import plan
from server.scene.seed import HUY, MAI, SAU, VY, initial_state
from server.scene.writer import approved_line

ENTRY = '"Cô Sáu ơi, chị Mai dặn… khoan chuyển."'
CONDITION = "*Nếu thấy anh Huy bước ra thì tôi ngừng nói.*"
OUTGOING = '"Cô Sáu ơi, con đi đây." *Tôi nhắn chị Mai.* "Lát em gọi lại cho chị nhé!"'


def act(state, text):
    steps = plan(text, state)
    emitted = []
    trace = []
    for step in steps:
        events, react, pause = execute(
            state, step, lambda p: (approved_line(p["intent"]), {})
        )
        emitted.extend(events)
        trace.extend(react)
        if pause:
            return emitted, trace, pause
    return emitted, trace, None


@pytest.mark.parametrize(
    ("scenario", "condition", "stops"),
    [
        ("entry", "", False),
        ("entry", CONDITION, True),
        ("obscured_entry", CONDITION, False),
    ],
)
def test_arrival_during_speech(scenario, condition, stops):
    state = initial_state(scenario)
    events, trace, reason = act(state, ENTRY + " " + condition)
    assert (reason == "speech_paused") == stops
    assert state["elapsed"] == 1 and state["residents"][HUY]["zone"] == "counter_staff"
    heard = [e.words for audience, e in events if HUY in audience and e.words]
    assert heard == ([] if stops else ["khoan chuyển."])
    assert "chị Mai" not in str([r for r in trace if r.actor == HUY])
    assert (
        next(e.words for audience, e in events if SAU in audience and e.words)
        == "Cô Sáu ơi, chị Mai dặn…"
    )
    assert any(e.kind == "move" and VY in a for a, e in events) == (scenario == "entry")


def test_masked_call_does_not_cancel_typing():
    state = initial_state("blender")
    events, trace, reason = act(state, OUTGOING + " *Nếu cô Sáu gọi thì tôi dừng gõ.*")
    assert not reason and state["elapsed"] == 24
    assert any(r.outcome == "masked" for r in trace)
    assert all(VY not in a for a, e in events if e.actor == SAU)
    assert any(e.actor == SAU and HUY in a for a, e in events)
    assert len([e for _, e in events if e.kind == "sent"]) == 1


def test_masked_call_does_not_choose_the_next_listener():
    state = initial_state("blender")
    act(
        state,
        '"Cô Sáu ơi, con đi đây." *Tôi nói với anh Huy.* "Em đi đây." *Tôi đợi 3 giây.*',
    )
    assert state["last_listener"] == HUY
    assert plan('"Lát em quay lại."', state)[0].target == HUY


def test_address_choice_is_private_and_directional():
    state = initial_state()
    events, _, _ = act(
        state,
        '*Tôi xưng cháu với cô Sáu.* "Dạ, cháu nghe." *Tôi nói với anh Huy.* "Em nghe rồi."',
    )
    assert events[0][0] == [VY]
    assert events[1][1].self_term == "cháu" and events[1][1].target == SAU
    assert events[2][1].self_term == "em" and events[2][1].target == HUY
    assert state["residents"][SAU]["self_term"] == "cô"
    events, _, _ = act(state, '*Tôi nói với cô Sáu.* "Vâng ạ."')
    assert events[-1][1].self_term is None
    other, _, _ = act(initial_state(), '*Tôi nói với cô Sáu.* "Vâng ạ."')
    assert events[-1][1] == other[-1][1]
    assert plan("*Tôi xưng cháu với anh Huy.*", state)[0].kind == "unsupported"


def test_outfit_requires_free_hands_and_survives_movement():
    from server.scene.engine import Blocked

    state = initial_state()
    with pytest.raises(Blocked, match="hands_busy"):
        act(state, "*Tôi tháo tạp dề.*")
    events, _, _ = act(
        state,
        '*Tôi cất điện thoại.* *Tôi tháo tạp dề.* "Cô Sáu ơi, con đây." *Tôi vào bếp.*',
    )
    previous = next(e for _, e in events if e.kind == "speech")
    assert previous.outfit == state["residents"][VY]["outfit"] == "Áo thun kem"
    assert MAI not in [i for audience, _ in events for i in audience]
    with pytest.raises(Blocked, match="no_hook"):
        act(state, "*Tôi đeo lại tạp dề.*")
    act(state, "*Tôi quay lại quầy.* *Tôi đeo lại tạp dề.*")
    assert state["residents"][VY]["outfit"] == "Áo thun kem, tạp dề xanh rêu"
    assert previous.outfit == "Áo thun kem"


@pytest.mark.parametrize("when", [23, 24, 25])
def test_power_ties(when):
    state = initial_state("battery")
    state["pending"][0]["at"] = when
    events, _, reason = act(state, OUTGOING + " *Tôi đợi 40 giây.*")
    assert (reason == "power_loss") == (when <= 24)
    assert events[0][1].words == "Cô Sáu ơi, con đi đây."
    assert any(e.kind == "sent" for _, e in events) == (when > 24)
    assert any(e.kind == "read" and MAI in a for a, e in events) == (when > 24)
    assert not any(e.kind == "message" for _, e in events)

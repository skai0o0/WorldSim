"""Exercise actual counter plans, with a deterministic substitute for generation."""

import pytest

from server.inference import StreamError
from server.scene.engine import execute
from server.scene.planner import plan
from server.scene.seed import HUY, MAI, SAU, VY, initial_state
from server.scene.writer import validate_line

SWAP = "Anh Huy ơi, anh đổi ca với chị Mai hồi nào vậy?"
SHIFT = "Anh Huy, chiều mai anh đứng thay phải không?"
DATE = "Dạ, em hỏi lúc anh nhận ca á."
ASK = "Cô Sáu ơi, con chưa rõ."
ALLOW = "Dạ được cô."
REFUSE = "Cô đừng gửi Huy nha cô."
HELP = "Anh Huy ơi, em phụ anh một tay nha?"


def select(packet):
    return packet["lines"][0], {}


def fail(_):
    raise StreamError("timeout")


def run(state, command, writer=select):
    trace = []
    for step in plan(command, state):
        _, changes, pause = execute(state, step, writer)
        assert not pause
        trace.extend(changes)
    return trace


def say(state, text, writer=select, wait=5):
    command = f'"{text}"'
    if wait:
        command += f" *Tôi đợi {wait} giây.*"
    changes = run(state, command, writer)
    return next(
        r for r in reversed(changes) if r.cue.target == r.actor and r.cue.words == text
    )


def test_huy_distinguishes_the_shift_from_its_unestablished_history():
    state = initial_state()
    start = say(state, SWAP)
    assert (
        start.question_stage == "clarifying" and "chiều mai" in start.words.casefold()
    )
    assert start.words.endswith("?") and start.writer["phrasing"] == "swap_detail"
    assert validate_line(start.choice, "Anh nhận ca hôm qua.", SWAP) is None
    reply = say(state, DATE)
    assert reply.follows == start.id and reply.question_stage == "deferred"
    assert reply.choice == "defer_shift_date" and "coi lại" in reply.words
    packet = reply.writer["packet"]
    assert SWAP not in str(packet) and packet["observed"] == DATE
    assert validate_line(reply.choice, start.words, DATE) is None
    back = say(state, "Hồi nào vậy anh?")
    assert back.choice == "resume_packing" and back.follows == start.id
    assert state["residents"][HUY]["gaze"] == "Chồng hộp"
    quiet = say(state, "Hồi nào vậy anh?", lambda _: pytest.fail("duplicate"))
    assert quiet.status == "quiet" and quiet.reason == "date_unverified"
    close = say(state, "Thôi, khỏi coi lại nha anh.")
    assert close.follows == start.id and close.question_stage == "closed"
    assert "shift_question" not in state["follow_up"][HUY]
    assert "shift_question" not in state["follow_up"][SAU]
    assert say(state, "Hồi nào vậy anh?").choice == "wait"


def test_can_narrow_a_question_to_the_known_shift():
    state = initial_state()
    known = say(state, SHIFT)
    which = say(state, "Hồi nào vậy anh?")
    assert which.follows == known.id and which.choice == "ask_shift_detail"
    narrowed = say(state, "Em hỏi ca nào thôi anh.")
    assert narrowed.follows == which.id and narrowed.question_stage == "closed"
    assert (
        narrowed.choice == "confirm_shift" and "chiều mai" in narrowed.words.casefold()
    )
    assert "shift_question" not in state["follow_up"][HUY]


def test_another_topic_preserves_the_issue_but_breaks_ellipsis():
    state = initial_state()
    first = say(state, SWAP)
    say(state, ASK)
    assert say(state, "Anh Huy ơi, hồi nào vậy anh?").choice == "wait"
    reply = say(state, "Còn vụ đổi ca, em hỏi bữa anh nhận á.")
    assert reply.choice == "defer_shift_date" and reply.follows == first.id
    assert ASK not in str(reply.writer["packet"])


def test_repeated_offers_and_shift_checks_differ_from_a_new_request():
    state = initial_state()
    known = say(state, SHIFT)
    second = say(state, SHIFT)
    assert second.status == "quiet" and second.follows == known.id
    repeat = say(state, "Anh nói lại đi.")
    assert repeat.reason == "repeat_requested" and repeat.follows == known.id
    first = say(state, HELP)
    duplicate = say(state, HELP)
    assert duplicate.status == "quiet" and duplicate.follows == first.id
    new = say(state, "Em phụ anh xếp mấy cái nắp nha?")
    assert new.choice == "decline_help" and "nắp" in new.words


def test_only_a_committed_reply_can_suppress_a_repeat_or_redirect_work():
    state = initial_state()
    assert say(state, SHIFT, fail).status == "failed"
    assert say(state, SHIFT).status == "done"
    assert say(state, SWAP, fail).question_stage == "open"
    date = say(state, DATE, fail)
    assert date.status == "failed" and date.question_stage == "open"
    assert say(state, DATE).choice == "defer_shift_date"
    say(state, "Hồi nào vậy anh?", wait=0)
    state["residents"][HUY]["activity"] = "Dọn quầy"
    cancelled = run(state, "*Tôi đợi 4 giây.*", lambda _: pytest.fail("stale work"))
    assert cancelled[-1].outcome == "activity_changed"
    assert "redirected" not in state["follow_up"][HUY]["shift_question"]


def test_a_short_permission_needs_the_actual_question():
    state = initial_state()
    assert say(state, ALLOW).status == "quiet"
    question = say(state, ASK)
    allowed = say(state, ALLOW)
    assert allowed.reason == "handoff_permitted" and allowed.follows == question.id
    assert "chiều mai" in allowed.words
    assert say(state, ALLOW).status == "quiet"
    paused = say(state, REFUSE)
    assert paused.choice == "pause_handoff"
    assert "handoff" not in state["follow_up"][SAU]
    assert say(state, "Chị con ở nhà bạn.").reason == "handoff_on_hold"


@pytest.mark.parametrize(
    "break_kind",
    ["masked", "cancelled", "failed", "departed", "late", "other", "question"],
)
def test_stale_or_ambiguous_permission_never_triggers_a_handoff(break_kind):
    state = initial_state("blender" if break_kind == "masked" else "standard")
    first = say(
        state,
        ASK,
        fail if break_kind == "failed" else select,
        wait=0 if break_kind == "cancelled" else 5,
    )
    if break_kind == "masked":
        assert first.outcome == "masked"
    if break_kind == "departed":
        run(state, "*Tôi vào bếp.* *Tôi ra quầy.*")
    if break_kind == "late":
        run(state, "*Tôi đợi 1 phút.*")
    if break_kind == "other":
        say(state, SHIFT)
    reply = say(state, "Dạ được cô?" if break_kind == "question" else ALLOW)
    assert reply.status == "quiet" and reply.follows is None
    assert "handoff" not in state["follow_up"][SAU]


@pytest.mark.parametrize(
    "negative",
    [
        REFUSE,
        "Dạ, đừng gửi Huy nha cô.",
        "Dạ không cô.",
        "Cô khoan gửi cho anh Huy.",
        "Gửi Huy không tiện đâu cô.",
    ],
)
def test_refusal_persists_until_a_clear_change(negative):
    state = initial_state()
    question = say(state, ASK)
    refused = say(state, negative)
    assert refused.reason == "handoff_refused" and refused.follows == question.id
    for words in (
        "Chị con ở nhà bạn.",
        ALLOW,
        "Cô cứ gửi Huy đi hả?",
        "Con đâu có nói cô cứ gửi Huy đi.",
    ):
        assert say(state, words).status == "quiet"
    assert say(state, "Giờ cô cứ gửi Huy đi cô.").choice == "handoff"


@pytest.mark.parametrize(
    ("reply", "expected"),
    [
        ("Dạ không cô, chị con nói cứ để đó.", "handoff_refused"),
        ("Dạ không cô, khoan gửi nha cô.", "handoff_refused"),
        ("Cô đừng gửi nha, chị con không ở nhà.", "handoff_refused"),
        ("Cô cứ gửi Huy đi, à thôi, đừng gửi nữa.", "handoff_refused"),
        ("Chị con ở nhà bạn.", "handoff_pending"),
        ("Cô đừng có gửi anh Huy.", "handoff_refused"),
    ],
)
def test_absence_or_a_self_correction_cannot_grant_permission(reply, expected):
    state = initial_state()
    say(state, ASK)
    response = say(state, reply, lambda _: pytest.fail("unexpected handoff"))
    assert response.status == "quiet" and response.reason == expected
    assert "handoff" not in state["follow_up"][SAU]


@pytest.mark.parametrize(
    ("reply", "expected"),
    [
        ("Ý em hỏi bữa anh nhận tiền cọc á.", "no_clear_answer"),
        ("Anh không cần coi lại chuyện tiền cọc.", "no_clear_answer"),
        ("Em không hỏi bữa anh nhận ca đâu.", "swap_dropped"),
        ("Không, ý em là anh trực ca nào?", "shift_only"),
    ],
)
def test_an_explicit_object_overrides_the_current_question(reply, expected):
    state = initial_state()
    first = say(state, SWAP)
    reaction = say(state, reply)
    assert reaction.reason == expected
    if expected == "no_clear_answer":
        assert reaction.follows is None
        assert state["follow_up"][HUY]["shift_question"]["origin"] == first.id
    else:
        assert reaction.question_stage == "closed" and reaction.follows == first.id


def test_mai_can_accept_a_changed_callback_without_leaking_the_previous_message():
    state = initial_state()

    def send(text, writer=select):
        trace = run(state, f'*Tôi nhắn chị Mai.* "{text}" *Tôi đợi 30 giây.*', writer)
        assert all(r.actor == MAI and r.target == VY for r in trace)
        return trace[-1]

    first = "Em chưa chuyển cọc. Lát em gọi chị nha."
    change = "Tối em gọi chị nha."
    assert send(first).choice == "accept_callback"
    assert send(first).status == "quiet"
    assert send(change, fail).status == "failed"
    assert state["follow_up"][MAI]["callback_window"] == "soon"
    changed = send(change)
    assert changed.reason == "callback_changed" and "tối" in changed.words
    assert first not in str(changed.writer)
    assert send(change).status == "quiet"
    assert send("Chị đừng nhắn em.").reason == "space_requested"
    assert send(first).reason == "space_requested"

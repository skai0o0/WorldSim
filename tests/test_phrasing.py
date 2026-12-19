"""Exercise the actual plan, perceived cue, choice, publication and repair together."""

from itertools import product

import pytest

from scripts.reader_trial import read_scenes
from server.scene.engine import execute
from server.scene.phrasing import LINES, phrasing
from server.scene.planner import plan
from server.scene.reactions import choose
from server.scene.seed import HUY, MAI, SAU, VY, initial_state, words
from server.scene.writer import approved_line, validate_line

ACTIONS = {MAI: "nhắn chị Mai", HUY: "nói với anh Huy", SAU: "nói với cô Sáu"}


def speak(actor, body, draft=None):
    state = initial_state()
    command = f'*Tôi {ACTIONS[actor]}.* "{body}" *Tôi đợi 30 giây.*'
    packets = []
    history = []

    def write(payload):
        packets.append(payload)
        return draft if draft is not None else payload["lines"][0], {}

    for step in plan(command, state):
        _, updates, pause = execute(state, step, write)
        assert not pause
        history.extend(updates)
    done = [r for r in history if r.actor == actor and r.writer]
    assert len(done) == len(packets) == 1
    assert packets[0]["observed"] == body
    assert done[0].status == "done"
    return done[0]


def test_reviewed_cues_use_the_same_constraints_in_all_paths():
    scenes = read_scenes()
    assert len(scenes) == 60
    variants = set()
    for case in scenes:
        intent, cue = case["intent"], case["cue"]
        actor = LINES[intent][0]
        reaction = speak(actor, cue)
        assert reaction.choice == intent
        assert reaction.writer["source"] == "local_model"
        rule = phrasing(intent, cue)
        payload = reaction.writer["packet"]
        assert reaction.writer["selected"] is True
        assert reaction.writer["phrasing"] == rule.name
        assert not {"groups", "phrasing", "question"}.intersection(payload)
        assert "Ho Chi Minh City" in payload["voice"]
        variants.add(rule.name)
        combinations = list(product(*rule.groups))
        assert (
            len(set(payload["lines"]))
            == len(payload["lines"])
            == min(4, len(combinations))
        )
        for candidate in payload["lines"]:
            assert validate_line(intent, candidate, cue) == candidate
            assert candidate.endswith("?" if rule.question else ".")
        for parts in combinations:
            line = " ".join(parts) + ("?" if rule.question else ".")
            assert validate_line(intent, line, cue) == line
            assert "thế" not in line.casefold().split()
            tokens = line.casefold().replace(",", "").rstrip(".?").split()
            assert tokens.count("con") <= 1 and tokens.count("em") <= 1
            if intent == "remind":
                assert not line.startswith("Ừ") and "khoan" in line.casefold()
        fallback = speak(actor, cue, "Chị hứa cho em năm triệu.")
        assert fallback.writer["source"] == "approved_line"
        assert fallback.words == approved_line(intent, cue)
        assert fallback.writer["packet"] == payload
    assert {"evening", "quiet_shop", "after_work", "lids", "ask_briefly"} <= variants


@pytest.mark.parametrize(
    ("draft", "reason"),
    [
        ("Cô gửi Huy được hông con.", "punctuation"),
        ("Cô gửi Huy được hông con?\n*Vy gật đầu.*", "format"),
        ('"Cô gửi Huy được hông con?', "format"),
        ("Thế cô gửi Huy được hông con?", "wording"),
    ],
)
def test_fallback_reports_only_the_reason(draft, reason):
    cue = "Con chưa rõ cô ơi."
    reaction = speak(SAU, cue, draft)
    assert reaction.writer["rejection_reason"] == reason
    assert reaction.writer["source"] == "approved_line"
    assert reaction.writer["rejected"] == "invalid_line"
    assert "selected" not in reaction.writer
    assert draft not in str(reaction.model_dump())
    assert reaction.words == approved_line("ask_again", cue)


def test_selection_is_separate_from_permission():
    cue = "Con chưa rõ cô ơi."
    line = "Cô gửi Huy, được hông con?"
    reaction = speak(SAU, cue, line)
    assert reaction.words == line and reaction.writer["source"] == "local_model"
    assert reaction.writer["selected"] is False
    assert "rejection_reason" not in reaction.writer


def test_sentence_boundary_cannot_also_take_a_comma():
    cue = "Cô tính đem qua hả cô?"
    valid = "Ừ, cô tính đem qua. Cô gửi Huy được hông con?"
    assert validate_line("ask_again", "“" + valid + "”", cue) == valid
    assert validate_line("ask_again", valid.replace(".", ".,"), cue) is None


@pytest.mark.parametrize("ending", ["hông con?", "không con?"])
def test_mixed_opener_cannot_reach_the_room(ending):
    cue = "Thế thì con chưa rõ cô ơi."
    mixed = "Thế cô gửi cái cà mèn cho Huy được " + ending
    reaction = speak(SAU, cue, mixed)
    assert reaction.writer["source"] == "approved_line"
    assert reaction.writer["packet"]["observed"] == cue
    assert mixed not in str(reaction.model_dump())
    assert reaction.words.startswith("Cô gửi")
    valid = "Vậy cô gửi Huy cái cà mèn được " + ending
    assert validate_line("ask_again", valid, "Con chưa biết nữa.") == valid


@pytest.mark.parametrize(
    ("cue", "expected"),
    [
        ("Em chưa chuyển cọc. Tối nay em gọi chị được không?", "tối"),
        ("Em chưa chuyển cọc. Vắng khách rồi em gọi chị nha.", "vắng khách"),
        ("Chưa chuyển cọc. Hết giờ bán em gọi lại nha.", "bán xong"),
        ("Em chưa chuyển cọc, tan ca em gọi lại.", "tan ca"),
        ("Em chưa chuyển cọc. Tối chị về hả? Xíu em gọi nha.", "xíu nữa"),
    ],
)
def test_call_time_is_bound_to_the_observed_offer(cue, expected):
    reaction = speak(MAI, cue, "Ừ em, rảnh gọi chị nha.")
    assert reaction.choice == "accept_callback" and expected in reaction.words
    assert reaction.writer["source"] == "approved_line"
    if expected != "lát":
        assert validate_line("accept_callback", "Ừ em, lát gọi chị nha.", cue) is None


@pytest.mark.parametrize("kind", ["call_speech", "read"])
def test_questions_do_not_establish_a_payment_or_an_agreement_to_wait(kind):
    for cue in (
        "Mình cọc luôn được không chị?",
        "Chị về không? Em định chuyển tiền cọc.",
        "Người ta hối chuyển tiền cọc nữa rồi.",
    ):
        memory = {}
        assert choose(MAI, words(kind, 0, VY, MAI, cue), memory)[0] == "remind"
        assert "holding" not in memory and "reported_paid" not in memory
    for cue in ("Em chưa chuyển cọc. Tối em không gọi được.", "Em chuyển cọc rồi chị."):
        assert choose(MAI, words(kind, 0, VY, MAI, cue), {})[0] == "defer"


def test_context_specific_alternatives_do_not_cross_over():
    cases = [
        (
            "handoff",
            "Sáng mai chị con có việc rồi.",
            "Vậy cũng được, chiều mai cô gửi Huy nghen.",
        ),
        ("confirm_shift", "Mai ai đứng thay?", "Ừ em, chiều mai anh đứng thay mà."),
        ("decline_help", "Em phụ xếp mấy cái nắp.", "Khỏi em ơi, để anh xếp cho."),
        ("remind", "Mình cọc luôn ha?", "Ừ, tiền cọc em khoan chuyển nha."),
        ("call_back", "Con phải đi rồi, trễ chuyến mất.", "Vy ơi, khoan đi con!"),
    ]
    for intent, cue, rejected in cases:
        assert validate_line(intent, rejected, cue) is None


def test_report_of_payment_is_independent_of_a_later_question():
    paid = words("read", 0, VY, MAI, "Em chuyển cọc rồi chị. Tối chị về không?")
    assert choose(MAI, paid, {})[:2] == ("defer", "payment_reported")
    question = words("read", 0, VY, MAI, "Em chuyển cọc rồi?")
    memory = {}
    choose(MAI, question, memory)
    assert "reported_paid" not in memory

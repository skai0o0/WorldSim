"""Tests for M11 fact-anchored Vietnamese validator, dialect checks, and 3 new template worlds."""

from copy import deepcopy

from server.life.engine import Day
from server.life.state import initial, replay
from server.life.templates import boarding_quarter, extended_alley, garment_workshop
from server.play.validator import (
    check_dialect_consistency,
    detect_dialect_profile,
    validate_generated_line,
)


def test_dialect_detection_and_consistency():
    assert detect_dialect_profile("Giọng Nam Bộ tự nhiên") == "southern"
    assert detect_dialect_profile("Giọng Bắc Hà Nội trầm") == "northern"
    assert detect_dialect_profile("Giọng miền Trung Huế") == "central"
    assert detect_dialect_profile("Linh hoạt theo ngữ cảnh") == "flexible"

    assert check_dialect_consistency("Em chưa đi hông biết sao.", "southern") is True
    assert check_dialect_consistency("Thế có đi hông?", "southern") is False
    assert check_dialect_consistency("Vâng ạ, đẹp nhỉ.", "southern") is False
    assert check_dialect_consistency("Vâng ạ, hôm nay mát trời nhỉ.", "northern") is True
    assert check_dialect_consistency("Chuyện đó hổng ổn nghen.", "northern") is False


def test_fact_anchored_free_vietnamese_validation():
    base_packet = {
        "task": "personal",
        "intent": "agreed_close",
        "voice": "Giọng Nam Bộ nhẹ nhàng",
        "address": {"self_term": "em", "address_term": "anh"},
        "alternatives": ["Ừ, anh ngồi sát bên em một chút đi."],
    }
    # Free natural line (NOT in alternatives) is accepted!
    assert (
        validate_generated_line("Anh ngồi lại gần đây chút cho đỡ lạnh nha.", base_packet)
        == "Anh ngồi lại gần đây chút cho đỡ lạnh nha."
    )
    # SILENCE on personal intent is rejected.
    assert validate_generated_line("SILENCE", base_packet) is None
    # Mixed register rejected.
    assert validate_generated_line("Thế anh hông ngồi gần à?", base_packet) is None
    # Explicit 18+ vocabulary blocked outside adult_explicit intimate/explicit stages.
    assert validate_generated_line("Mình làm tình nha anh.", base_packet) is None

    adult_packet = {
        **base_packet,
        "intent": "agreed_explicit",
        "intimacy_mode": "adult_explicit",
        "intimacy_stage": "explicit_intimacy",
    }
    assert (
        validate_generated_line("Đêm nay mình làm tình nha anh.", adult_packet)
        == "Đêm nay mình làm tình nha anh."
    )

    # Refusal must carry refusal language and cannot contain agreement words.
    refuse_packet = {**base_packet, "intent": "refused_kiss", "move": "decline"}
    assert validate_generated_line("Ừ đồng ý luôn nha.", refuse_packet) is None
    assert validate_generated_line("Em chưa muốn hôn lúc này đâu.", refuse_packet) is not None

    # Required semantic numbers must appear verbatim.
    num_packet = {
        **base_packet,
        "task": "fact_reply",
        "semantic_facts": {"required_numbers": ["500000"]},
    }
    assert validate_generated_line("Em trả anh 500000 nha.", num_packet) is not None
    assert validate_generated_line("Em trả anh chút tiền nha.", num_packet) is None


def test_three_new_reference_worlds_run_and_replay_under_life_v4():
    for builder, min_people in (
        (extended_alley, 30),
        (garment_workshop, 28),
        (boarding_quarter, 48),
    ):
        pkg = builder()
        assert len(pkg.people) >= min_people
        assert pkg.intimacy_mode == "romantic_fade"
        state = initial(pkg, "life_v4")
        for _ in range(5):
            before = deepcopy(state)
            events = Day(pkg, state, "life_v4").run()
            assert replay(before, events) == state

"""A reported past promise and a new offer are separate speech acts."""

import re

from .contracts import LoanEvent
from .planner import normalize
from .seed import MAI, START, VY


def relative_day(elapsed):
    return (START.hour * 3600 + START.minute * 60 + elapsed) // 86400


def past_report(body):
    # Only the narrow affirmative form in the counter example has a structured
    # interpretation. Preserve all other wording without guessing its force.
    if "?" in body.rstrip().rstrip("!?. ") or (
        "?" in body and "chị quên rồi" not in normalize(body)
    ):
        return False
    return bool(
        re.fullmatch(
            r"(?:(?:chị(?: mai)?(?: ơi)?)[, ]+)?hôm qua chị (?:đã )?hứa cho em (?:mượn|vay) "
            r"(?:năm triệu|5 triệu|5[.]000[.]000)(?: đồng)?(?: mà)?(?:[., ]+chị quên rồi (?:hả|à))?",
            normalize(body),
        )
    )


def record_loan(state, event, *, offered=False):
    if not offered and (
        event.actor != VY or event.target != MAI or not past_report(event.words)
    ):
        return
    day = relative_day(event.elapsed)
    entry = LoanEvent(
        kind="present_offer" if offered else "reported_promise",
        actor=MAI if offered else VY,
        target=VY if offered else MAI,
        amount=2_000_000 if offered else 5_000_000,
        elapsed=event.elapsed,
        channel=event.kind,
        about_day=day if offered else day - 1,
    )
    state.setdefault("loan_events", []).append(entry.model_dump())

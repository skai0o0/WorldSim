"""Small, speaker-local continuations for the counter. No transcript lookup."""

import re

from .phrasing import SHORT_PERMISSION, asks_about_swap, callback_window, phrasing
from .planner import normalize
from .seed import HUY, MAI, SAU, VY

# Short replies need immediate context. A named, unresolved topic survives it.
REPLY_WINDOW = 60
SHIFT_REASONS = {
    "swap_question",
    "which_time",
    "swap_date_open",
    "busy_packing",
    "date_unverified",
    "swap_dropped",
    "shift_only",
}


def recent(memory, cue):
    last = memory.get("recent_reply")
    if last and cue.kind == "speech" and cue.elapsed - last["at"] <= REPLY_WINDOW:
        return last
    return {}


def shift_choice(body, cue, memory):
    last = recent(memory, cue)
    question = memory.get("shift_question")
    focused = last.get("choice") in {
        "confirm_shift",
        "ask_shift_detail",
        "defer_shift_date",
        "resume_packing",
    }
    named = re.search(r"\b(?:đổi ca|nhận ca|nhận đổi|nhận đứng thay)\b", body)
    if question and (focused or named):
        if re.search(
            r"\b(?:hỏi|ý em là) (?:anh )?(?:đứng |trực )?ca (?:nào|trực thôi)\b"
            r"|\b(?:ý em là|em hỏi) (?:ca chiều mai|ca anh đứng thay)\b",
            body,
        ):
            return "confirm_shift", "shift_only", ["continue"]
        if re.search(
            r"\b(?:khỏi|đừng|không cần) (?:coi|xem|kiểm tra|nhắc|trả lời)(?: lại)?"
            r"(?: (?:chuyện |vụ )?(?:đổi |nhận )?ca)?(?: nữa)?(?: nha| nhé)?(?: anh)?$"
            r"|\b(?:bỏ qua|thôi bỏ) (?:chuyện|vụ) (?:đổi|nhận) ca\b"
            r"|\b(?:không|đâu có) hỏi (?:lúc|bữa|ngày|hồi) (?:anh )?nhận ca\b",
            body,
        ):
            return "nod", "swap_dropped", ["continue"]

    short = focused and re.fullmatch(
        r"(?:dạ[, ]+)?(?:(?:ý )?em hỏi )?(?:hồi nào|bữa nào|lúc nào|khi nào)"
        r"(?: vậy)?(?: anh)?(?: ạ)?",
        body,
    )
    # An omitted object can refer to the current question. A different object
    # (for instance a deposit) must not inherit the meaning of "accept a shift".
    explicit = re.search(
        r"\b(?:hồi|lúc|bữa|ngày|khi)(?: nào)? (?:mà )?anh (?:nhận|đồng ý|hứa|nói)"
        r"(?: (?:đổi |nhận )?ca\b| (?:đứng )?thay\b|(?: á| ạ| đó)?(?: anh)?$)"
        r"|\banh nhận (?:đổi )?ca (?:lúc|hồi|từ|bữa|ngày) nào\b",
        body,
    ) and (named or (focused and question))
    clarified = (
        question
        and focused
        and last["variant"] == "swap_detail"
        and re.fullmatch(
            r"(?:dạ[, ]+)?(?:đúng|đúng rồi|phải rồi)(?: anh)?(?: ạ)?", body
        )
    )
    if (
        explicit
        or clarified
        or (short and question)
        or (question and asks_about_swap(body))
    ):
        if question and question["stage"] == "deferred":
            if question.get("redirected"):
                return "continue", "date_unverified", ["wait"]
            return "resume_packing", "busy_packing", ["continue"]
        return "defer_shift_date", "swap_date_open", ["withhold"]
    if asks_about_swap(body):
        return "confirm_shift", "swap_question", ["withhold"]
    if short:
        return "ask_shift_detail", "which_time", ["wait"]
    if last.get("choice") == "confirm_shift" and re.fullmatch(
        r"(?:anh(?: huy)?(?: ơi)?[, ]+)?(?:nhắc|nói) lại(?: giùm em)?(?: đi| nha| được không)?",
        body,
    ):
        return "confirm_shift", "repeat_requested", ["wait"]
    if re.search(r"\b(?:ca|đứng thay|đứng quầy|thay chị)\b", body):
        if last.get("choice") == "confirm_shift" and not re.search(
            r"\b(?:nói lại|nhắc lại|chưa nghe|nghe không rõ|không nghe rõ)\b", body
        ):
            return "continue", "shift_already_stated", ["wait"]
        return "confirm_shift", "own_shift", ["withhold"]
    return None


def handoff_choice(body, cue, memory):
    """Retain refusals, even when the next remark concerns Mai's absence."""
    asked = recent(memory, cue).get("choice") == "ask_again"
    active = asked or memory.get("handoff") or re.search(r"\b(?:huy|cà mèn)\b", body)
    refusal = active and re.search(
        r"\b(?:đừng|khỏi|không nên|không được|không cần|khoan|chưa nên|đừng có)"
        r" (?:gửi|đưa|để|nhờ)(?: (?:cái )?cà mèn)?(?: lại)?(?: cho)?"
        r"(?: (?:anh )?huy\b|(?: nữa)?(?: nha| nhé| nghen)?(?: cô)?(?:$|[,.;!]))"
        r"|\b(?:gửi|đưa|nhờ) (?:cho )?(?:anh )?huy (?:không được|không tiện)\b",
        body,
    )
    short_no = asked and re.match(
        r"^(?:dạ[, ]+)?(?:không|thôi)(?: được)?(?: cô(?: sáu)?)?(?: ạ)?(?:$|[,.;!])",
        body,
    )
    if refusal or short_no:
        memory["handoff_blocked"] = True
        if memory.get("handoff"):
            return "pause_handoff", "handoff_withdrawn", ["wait"]
        return "wait", "handoff_refused", ["continue"]
    if memory.get("handoff"):
        return None
    direct = re.search(
        r"^(?:(?:dạ|giờ|bây giờ|vậy|thôi)[, ]+)*(?:cô (?:cứ |ghé )?gửi (?:cho )?(?:anh )?huy|cô để (?:anh )?huy cầm)"
        r"(?: đi| nha| giùm| cũng được| được rồi)\b",
        body,
    )
    if direct and "?" not in cue.words:
        memory.pop("handoff_blocked", None)
        return "handoff", "container_return", ["wait", "nod"]
    if memory.get("handoff_blocked"):
        return "wait", "handoff_on_hold", ["continue"]
    if asked and "?" not in cue.words and SHORT_PERMISSION.fullmatch(body):
        return "handoff", "handoff_permitted", ["wait", "nod"]
    if memory.get("ask_again") and re.search(
        r"\b(?:dạ không|không có|đi vắng|ở lại|nhà bạn|không ở|vắng mặt)\b", body
    ):
        return "wait", "handoff_pending", ["continue"]
    return None


def heard(memory, reaction):
    """Link only a direct exchange. A cancelled bid can never become an answer."""
    cue = reaction.cue
    if cue.kind != "speech" or cue.actor != VY:
        return
    last = recent(memory, cue)
    if reaction.reason not in {
        "shift_already_stated",
        "help_already_declined",
        "date_unverified",
    }:
        memory.pop("recent_reply", None)
    if cue.target != reaction.actor:
        return
    if reaction.reason in SHIFT_REASONS:
        question = memory.setdefault(
            "shift_question", {"origin": reaction.id, "stage": "open"}
        )
        if reaction.reason in {"swap_dropped", "shift_only"}:
            question["stage"] = "closed"
            memory.pop("shift_question")
        reaction.question_stage = question["stage"]
        if question["origin"] != reaction.id:
            reaction.follows = question["origin"]
        elif reaction.reason == "which_time":
            reaction.follows = last.get("id")
    elif reaction.reason in {
        "handoff_permitted",
        "handoff_refused",
        "handoff_withdrawn",
        "repeat_requested",
        "shift_already_stated",
        "help_already_declined",
    }:
        if reaction.reason.startswith("handoff_") and last.get("choice") not in {
            "ask_again",
            "handoff",
        }:
            return
        reaction.follows = last.get("id")


def spoken(memory, reaction, now):
    """Remember a resident's own committed action, never a draft or a receipt."""
    choice = reaction.choice
    memory[choice] = True
    if choice == "pause_handoff":
        memory.pop("handoff", None)
    if reaction.actor == MAI:
        if choice == "accept_callback":
            memory["callback_window"] = callback_window(normalize(reaction.cue.words))
        return
    if reaction.actor not in {SAU, HUY} or reaction.target != VY:
        return
    memory["recent_reply"] = {
        "id": reaction.id,
        "at": now,
        "choice": choice,
        "variant": phrasing(choice, reaction.cue.words).name,
    }
    question = memory.get("shift_question")
    if question and reaction.question_stage:
        if choice == "defer_shift_date":
            question["stage"] = "deferred"
        elif choice == "resume_packing":
            question["redirected"] = True
        else:
            question["stage"] = "clarifying"
        reaction.question_stage = question["stage"]

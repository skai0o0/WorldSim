"""Bounded resident choices based on one observation and personal follow-up state."""

import re

from .contracts import Reaction
from .dialogue import handoff_choice, heard, recent, shift_choice
from .loans import past_report, relative_day
from .phrasing import callback_window, phrasing
from .planner import normalize
from .seed import HUY, MAI, SAU, VY

DELAYS = {
    "call_back": 2,
    "handoff": 1,
    "pause_handoff": 1,
    "ask_again": 2,
    "confirm_shift": 2,
    "ask_shift_detail": 2,
    "defer_shift_date": 2,
    "resume_packing": 2,
    "decline_help": 2,
    "nod": 3,
    "remind": 8,
    "accept_callback": 8,
    "check_audio": 2,
    "ask_when": 8,
    "offer_today": 8,
}
PRIVATE = {"remind", "accept_callback", "check_audio", "ask_when", "offer_today"}


def choose(actor, cue, memory):
    """Return the action, its short rule label, and the other available choices."""
    body = normalize(cue.words)
    if actor == MAI:
        if re.search(r"\b(?:đừng|khỏi|không cần) (?:nhắn|trả lời|gọi)", body):
            memory["space"] = True
            return "defer", "space_requested", ["acknowledge"]
        if re.fullmatch(
            r"(?:chị(?: mai)?(?: ơi)?[, ]+)?(?:nhắn|gọi|trả lời)(?: lại)?(?: cho)? em (?:được rồi|đi|nhé|nha)",
            body,
        ):
            memory.pop("space", None)
            return "defer", "space_lifted", ["acknowledge"]
        if memory.get("space"):
            return "defer", "space_requested", ["wait"]
        if past_report(cue.words):
            memory["loan_report"] = True
            if memory.get("ask_when") or memory.get("offer_today"):
                return "defer", "already_asked", ["wait"]
            return "ask_when", "reported_promise", ["defer"]
        if memory.get("loan_report") and re.fullmatch(
            r"(?:chị(?: mai)?(?: ơi)?[, ]+)?(?:hôm nay )?em cần (?:tiền )?(?:ngay |trong |vào )?(?:hôm nay|chiều nay|bây giờ)(?: chị ạ| chị| ạ)?",
            body,
        ):
            if (
                memory.get("available_to_lend") == 2_000_000
                and not memory.get("offer_today")
                and relative_day(cue.elapsed + DELAYS["offer_today"]) == 0
                and relative_day(
                    cue.sent_at if cue.sent_at is not None else cue.elapsed
                )
                == 0
            ):
                return "offer_today", "available_today", ["defer"]
            return "defer", "no_new_offer", ["wait"]
        if cue.kind == "call_speech" and re.fullmatch(
            r"(?:a ?lô|alo|chị(?: mai)? ơi)(?:[, ]+(?:chị )?nghe (?:rõ |thấy |em )?(?:không|không chị|hông))?",
            body,
        ):
            return "check_audio", "audio_check", ["wait"]
        if "cọc" in body:
            # Scope negation to the transfer. A question ending in "không"
            # or a question about coming home does not acknowledge a hold.
            if re.search(
                r"\b(?:(?:khoan|chưa|không|tạm ngưng|chưa có) (?:chuyển|đưa|đặt|cọc)"
                r"|cọc (?:thì )?(?:em )?(?:đợi|chờ|để đó)"
                r"|(?:đợi|chờ) (?:thêm |chị )?(?:rồi |mới )?chuyển)\b",
                body,
            ):
                memory["holding"] = True
            elif any(
                re.fullmatch(
                    r"(?:(?:chị|chị ơi)[ ,]+)?(?:em (?:đã )?)?(?:chuyển|đưa) (?:tiền )?(?:đặt )?cọc (?:xong )?rồi(?: chị| nha chị| nha| đó)?",
                    normalize(clause),
                )
                for clause in re.split(r"(?<=[.!?;…])", cue.words)
                if not clause.endswith("?")
            ):
                memory["reported_paid"] = True
        if memory.get("reported_paid"):
            return "defer", "payment_reported", ["acknowledge"]
        callback = callback_window(body)
        if memory.get("holding") or memory.get("remind"):
            if callback and memory.get("callback_window") not in (None, callback):
                return "accept_callback", "callback_changed", ["defer"]
            if callback and not memory.get("accept_callback"):
                return "accept_callback", "callback_offered", ["defer"]
            return "defer", "no_reminder_needed", ["acknowledge"]
        if callback or "cọc" in body or "chuyển tiền" in body:
            return "remind", "deposit_open", ["defer"]
        return "defer", "no_clear_answer", ["acknowledge"]

    if actor == HUY and cue.actor == SAU:
        return "nod", "handoff_accepted", ["continue"]
    if cue.target != actor:
        return "continue", "not_addressed", ["wait"]
    if re.search(r"\b(?:khỏi|đừng|không cần) (?:nói|trả lời|hỏi)", body):
        return "withhold", "space_requested", ["wait"]
    if actor == HUY:
        if re.search(r"\b(?:phỏng vấn|bí mật|chuyện riêng|giữ kín)\b", body):
            return "withhold", "privacy", ["wait"]
        if re.search(
            r"\bem (?:có thể |qua |ra |vào )?(?:phụ|giúp|làm giùm|xếp giùm)\b", body
        ) or re.search(r"\banh cần em (?:phụ|giúp)\b", body):
            last = recent(memory, cue)
            if (
                last.get("choice") == "decline_help"
                and last["variant"] == phrasing("decline_help", cue.words).name
            ):
                return "continue", "help_already_declined", ["wait"]
            return "decline_help", "working", ["nod", "continue"]
        if shift := shift_choice(body, cue, memory):
            return shift
    if actor == SAU and (handoff := handoff_choice(body, cue, memory)):
        return handoff
    if actor == SAU and not memory.get("handoff"):
        if not memory.get("call_back") and re.search(
            r"\b(?:(?<!chị )con (?:đi đây|về đây|xin phép|phải đi)|chào cô|tạm biệt)\b",
            body,
        ):
            return "call_back", "leaving_soon", ["wait", "continue"]
        if re.search(r"\b(?:không biết|chưa biết|chưa rõ|không rõ|chưa chắc)\b", body):
            if not memory.get("ask_again"):
                return "ask_again", "handoff_unclear", ["wait"]
        elif re.search(
            r"\b(?:dạ không|không có|đi vắng|ở lại|nhà bạn|không ở|vắng mặt)\b",
            body,
        ):
            return "handoff", "container_return", ["wait", "nod"]
    if re.search(r"\b(?:cảm ơn|cám ơn|chào)\b", body):
        return "nod", "greeting", ["continue"]
    return "wait", "no_clear_answer", ["continue"]


def consider(state, viewers, cue, history, *, handoff=False):
    if cue.actor == VY and cue.kind == "speech":
        candidates = (SAU, HUY)
    elif cue.actor == VY and cue.kind in {"read", "call_speech"}:
        candidates = (MAI,)
    elif handoff:
        candidates = (HUY,)
    else:
        return
    for actor in candidates:
        if actor not in viewers:
            continue
        memory = state.setdefault("follow_up", {}).setdefault(actor, {})
        choice, reason, other = choose(actor, cue, memory)
        delay = DELAYS.get(choice)
        if cue.kind == "call_speech" and delay:
            delay = 2
        state["next_reaction"] = rid = state.get("next_reaction", 0) + 1
        reaction = Reaction(
            id=rid,
            actor=actor,
            target=cue.actor,
            cue=cue,
            choice=choice,
            options=[choice, *other],
            reason=reason,
            status="scheduled" if delay else "quiet",
            due=cue.elapsed + delay if delay else None,
        )
        heard(memory, reaction)
        # Only a newer direct cue from this contact can displace an unanswered one.
        if cue.target == actor:
            for item in list(state["pending"]):
                if item["kind"] != "reaction":
                    continue
                older = Reaction.model_validate(item["reaction"])
                if older.actor == actor and older.target == cue.actor:
                    older.status = "cancelled"
                    older.outcome = "newer_cue"
                    older.resolved_at = cue.elapsed
                    history.append(older)
                    state["pending"].remove(item)
        history.append(reaction)
        if delay:
            queue_reaction(state, reaction)


def queue_reaction(state, reaction):
    state["pending"].append(
        {
            "kind": "reaction",
            "at": reaction.due,
            "reaction": reaction.model_dump(exclude_none=True),
        }
    )


def order(item):
    # Evidence before bids, then urgency, direct address and seniority.
    if item["kind"] == "power_loss":
        return (item["at"], -1)
    if item["kind"] != "reaction":
        return (item["at"], 0)
    r = item["reaction"]
    return (
        item["at"],
        1,
        r["choice"] != "call_back",
        r["cue"]["target"] != r["actor"],
        r["cue"]["elapsed"],
        r["id"],
    )

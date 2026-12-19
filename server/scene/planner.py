"""A bounded GM for the counter. Build the entire plan before producing evidence."""

import re
import unicodedata

from .contracts import Step
from .seed import HUY, MAI, SAU

TOKEN = re.compile(r'"([^"]+)"|“([^”]+)”|(\*{1,2})([^*]+)\3')
JOIN = re.compile(
    r"(\s*(?:,|;|\brồi\b|\bsau đó\b|\btiếp theo\b|\bvà\b)\s*)", re.IGNORECASE
)
PHONE = (
    r"(?:(?:rút|lấy|mở|cầm) (?:chiếc |cái )?(?:điện thoại|máy)(?: ra| lên)?(?: để)? ?)?"
)
TARGETS = {"cô sáu": SAU, "cô": SAU, "huy": HUY, "anh huy": HUY, "anh": HUY}
STOP_TYPING = re.compile(
    r"nếu cô sáu (?:gọi|gọi tôi|gọi vy|gọi lại),? "
    r"(?:thì )?(?:tôi |vy |mình )?(?:dừng|ngừng) (?:gõ|nhắn|soạn tin)(?: lại)?"
)
PLACES = {
    "bếp": "kitchen",
    "nhà bếp": "kitchen",
    "quầy": "counter_staff",
    "quầy cơm": "counter_staff",
    "ngoài": "outside",
    "ngoài quán": "outside",
}


def normalize(value):
    value = unicodedata.normalize("NFC", value)
    return " ".join(value.casefold().strip(" .,;:!?").split())


def tokens(value):
    # Extra prose is never silently skipped. Actions may contain quoted inner speech.
    pos = 0
    for match in TOKEN.finditer(value):
        gap = value[pos : match.start()].strip(" \t\r\n,.;:")
        if gap:
            yield "bare", gap
        end = match.end()
        closing = "*" if match[4] is not None else value[end - 1]
        adjacent = TOKEN.match(value, end) if value.startswith(closing, end) else None
        if value.startswith(closing, end) and (
            adjacent is None
            or not (adjacent[1] or adjacent[2] or adjacent[4]).strip()
            or (adjacent[4] and adjacent[4].lstrip().startswith(('"', "“")))
            or (adjacent[1] and adjacent[1].lstrip().startswith("*"))
        ):
            # A stray closing marker belongs to this unit. Do not dial or speak
            # a valid-looking prefix before discovering the malformed ending.
            yield "malformed", value[match.start() : end + 1]
            pos = end + 1
            continue
        if match[4] is not None:
            yield "action", match[4].strip()
        else:
            yield "words", (match[1] or match[2]).strip()
        pos = match.end()
    tail = value[pos:].strip(" \t\r\n,.;:")
    if tail:
        yield "bare", tail


def action(source):
    text = re.sub(r"^(?:(?:tôi|mình|vy) )?", "", normalize(source))
    if re.fullmatch(r"gửi (?:tin |bản )nháp(?: cho chị mai)?", text):
        return Step(kind="send", source=source, target=MAI, basis="saved_draft")
    if re.fullmatch(r"(?:xóa|xoá|bỏ) (?:tin |bản )nháp", text):
        return Step(kind="discard_draft", source=source)
    if re.search(r"\bmai[ .,:;!?]*$", source) and re.search(
        r"\b(?:gọi(?: điện)?(?: lại)?|nhắn(?: tin)?|tin nhắn|soạn tin|soạn nháp) mai$",
        text,
    ):
        return Step(kind="clarify", source=source, basis="recipient_or_time")
    if re.fullmatch(r"gọi(?: điện)?(?: lại)?(?: cho)? (?:chị mai|mai|chị)", text):
        return Step(kind="dial", source=source, target=MAI, seconds=4)
    if re.fullmatch(r"(?:bật|mở) loa ngoài", text):
        return Step(kind="speaker_on", source=source)
    if text == "tắt loa ngoài":
        return Step(kind="speaker_off", source=source)
    if text in {"cúp máy", "gác máy", "ngắt cuộc gọi", "kết thúc cuộc gọi"}:
        return Step(kind="hang_up", source=source)
    if re.fullmatch(r"(?:tháo|cởi|gỡ) (?:chiếc |cái )?tạp dề(?: ra)?", text):
        return Step(kind="remove_apron", source=source, seconds=3)
    if re.fullmatch(
        r"(?:mặc|đeo|buộc) (?:lại )?(?:chiếc |cái )?tạp dề(?: vào| lại)?", text
    ):
        return Step(kind="wear_apron", source=source, seconds=4)
    if m := re.fullmatch(
        r"(?:đổi sang )?xưng (cháu|con|tôi|em) với (cô sáu|anh huy)", text
    ):
        actor = TARGETS[m[2]]
        if m[1] in (("cháu", "con") if actor == SAU else ("tôi", "em")):
            return Step(
                kind="set_address",
                source=source,
                target=actor,
                body=m[1],
                basis="counter_speech",
            )
    if re.fullmatch(
        r"(?:lấy|tìm|cầm|nhặt) (?:chiếc |cái )?chìa (?:khóa|khoá)(?: xe| cửa)?", text
    ):
        return Step(kind="take_key", source=source)
    if m := re.fullmatch(
        r"(?:chờ|đợi|đứng đợi)(?: thêm)? (\d{1,4}|một|nửa) (giây|phút)", text
    ):
        number = {"một": 1, "nửa": 0.5}.get(m[1])
        seconds = int((number if number else int(m[1])) * (60 if m[2] == "phút" else 1))
        if 1 <= seconds <= 3600:
            return Step(kind="wait", source=source, seconds=seconds)
    if text in {"rời quán", "ra khỏi quán", "đi ra khỏi quán"}:
        return Step(kind="move", source=source, zone="outside", seconds=5)
    if (
        m := re.fullmatch(
            r"(?:(?:đi|bước|chạy) )?(?:vào|ra|trở lại|quay lại|về|đến) (.+)", text
        )
    ) and m[1] in PLACES:
        return Step(kind="move", source=source, zone=PLACES[m[1]], seconds=5)
    if re.fullmatch(r"(?:cất|bỏ) (?:điện thoại|máy)(?: vào túi)?", text):
        return Step(kind="put_away", source=source, seconds=1)
    if re.fullmatch(
        PHONE
        + r"(?:nhắn(?: tin)?|gửi tin nhắn|soạn (?:tin(?: nhắn)?|nháp)|trả lời tin nhắn)(?: cho| tới| với| của)? (?:chị mai|mai|chị)",
        text,
    ):
        return Step(
            kind="phone",
            source=source,
            target=MAI,
            seconds=1,
            basis="compose" if "soạn " in text else "private_thread",
        )
    if text and re.fullmatch(PHONE, text):
        return Step(kind="phone", source=source, seconds=1)
    if (
        m := re.fullmatch(
            r"(?:quay (?:qua|sang)|nhìn|nói|đáp|trả lời)(?: với| về phía)? (.+?)(?: và nói| nói)?",
            text,
        )
    ) and m[1] in TARGETS:
        return Step(
            kind="say", source=source, target=TARGETS[m[1]], basis="explicit_listener"
        )
    return Step(kind="unsupported", source=source)


def action_steps(source):
    """Resolve a possible recipient list before scheduling even the first ring."""
    text = re.sub(r"\s+và nói[.: ]*$", "", source, flags=re.IGNORECASE)
    parts = JOIN.split(text)
    steps = []
    for i in range(0, len(parts), 2):
        part = parts[i]
        if not normalize(part):
            continue
        step = action(part)
        if (
            steps
            and steps[-1].kind in {"phone", "dial", "say", "send"}
            and steps[-1].target
            and step.kind == "unsupported"
            and parts[i - 1].strip().casefold() in {",", "và"}
        ):
            # A name after "và" or a comma can extend the same audience.
            # A recognized verb starts its own step, e.g. "và đợi 3 giây".
            previous = steps.pop()
            steps.append(
                Step(
                    kind="clarify",
                    source=previous.source + parts[i - 1] + part,
                    basis="recipient_list",
                )
            )
        else:
            steps.append(step)
    return steps or [action(source)]


def recipient(body, last):
    t = normalize(body)
    # A kinship word inside a report is not evidence of who can hear it.
    # Disambiguate competing calls before falling back to a previous speaker.
    if re.search(r"\bchị(?: mai)? ơi\b", t):
        return None, "channel_uncertain"
    if re.search(r"\b(?:anh huy|anh) ơi\b", t) and re.search(r"\bcô(?: sáu)? ơi\b", t):
        return None, "two_questions"
    if re.search(r"^(?:dạ[ ,]+)?(?:anh huy|anh ơi)\b|\banh huy ơi\b", t):
        return HUY, "vocative"
    if re.search(
        r"^(?:dạ[ ,]+)?cô(?: sáu)?\b|\bcô sáu ơi\b|\bcô ơi\b|^dạ\b.*\bcô\b|^(?:dạ[ ,]+)?(?:con|cháu)\b",
        t,
    ):
        return SAU, "vocative"
    if re.search(r"^(?:chị(?: mai)? ơi|chị mai[, ]|em .*(?:cho chị|nhé chị))", t):
        return None, "channel_uncertain"
    if t in {
        "dạ",
        "dạ được",
        "được",
        "ừ",
        "vâng",
        "dạ vâng",
        "dạ được ạ",
        "được ạ",
        "ok",
        "dạ không",
    }:
        return None, "two_questions"
    if last:
        return last, "previous_listener"
    if re.search(r"(?:sáng mai|chị ấy|chị con|chị cháu)", t):
        return SAU, "counter_question"
    return None, "two_questions"


def plan(value, state):
    result = []
    next_target = None
    last = state["last_listener"]
    private = state.get("private_thread", False)
    calling = state.get("call_mode", "off") != "off"
    conditions = []
    stop_on_entry = False
    for kind, source in tokens(value):
        if kind == "malformed":
            result.append(
                Step(kind="unsupported", source=source, basis="malformed_markers")
            )
            continue
        if kind == "action":
            if re.fullmatch(
                r"nếu (?:tôi )?thấy (?:anh )?huy (?:bước |đi )?ra(?: quầy)?,? (?:thì )?(?:tôi )?(?:dừng|ngừng) nói",
                normalize(source),
            ):
                if stop_on_entry:
                    return [Step(kind="unsupported", source=source)]
                stop_on_entry = True
                continue
            if normalize(source).startswith(("tôi nghĩ ", "mình nghĩ ", "tôi tự nhủ ")):
                result.append(Step(kind="thought", source=source))
                continue
            if (
                re.fullmatch(
                    r"(?:(?:tôi|mình|vy) )?(?:chưa|khoan|không) gửi(?: tin(?: nhắn)?)?(?: nữa| vội)?",
                    normalize(source),
                )
                and result
                and result[-1].kind in {"send", "draft"}
            ):
                previous = result[-1]
                if previous.basis == "saved_draft":
                    return [Step(kind="unsupported", source=source)]
                previous.kind = "draft"
                previous.basis = "withheld"
                continue
            if STOP_TYPING.fullmatch(normalize(source)):
                conditions.append(source)
                continue
        if kind != "words" and re.search(r"\bnếu\b", normalize(source)):
            # An unsupported condition can constrain an earlier send. Never guess.
            return [Step(kind="unsupported", source=source)]
        if kind == "action":
            for step in action_steps(source):
                if (
                    step.kind == "unsupported"
                    and re.search(
                        r"\b(?:chưa|không|khoan|đừng|khỏi)\b.*\bgửi\b",
                        normalize(step.source),
                    )
                    and any(s.kind == "send" for s in result)
                ):
                    # An unclear withdrawal may constrain an earlier dispatch.
                    return [Step(kind="unsupported", source=source)]
                if (
                    step.kind == "phone"
                    and step.target
                    and result
                    and result[-1].kind == "phone"
                    and not result[-1].target
                ):
                    result.pop()
                if step.kind == "say":
                    next_target = step
                    continue
                if next_target and next_target.kind == "say":
                    result.append(Step(kind="unsupported", source=next_target.source))
                next_target = step if step.kind == "phone" and step.target else None
                if next_target:
                    private = True
                    last = None
                if step.kind == "put_away":
                    private = False
                if step.kind == "send":
                    private = True
                    last = None
                if step.kind in {"dial", "hang_up"}:
                    calling = step.kind == "dial"
                    private = False
                    last = None
                if step.kind == "set_address":
                    last = step.target
                    private = False
                if step.kind == "move":
                    last = None
                result.append(step)
            continue
        if kind == "bare" or not source:
            ambiguous = normalize(source) in {"dạ được", "dạ", "được", "vâng", "ừ"}
            result.append(
                Step(
                    kind="clarify" if ambiguous else "unsupported",
                    source=source,
                    body=source if ambiguous else None,
                    basis="missing_markers",
                )
            )
            continue
        if result and result[-1].basis == "saved_draft" and not next_target:
            # A new quote could replace the saved wording. Hold both versions.
            result[-1] = Step(
                kind="clarify",
                source=result[-1].source,
                basis="draft_or_quote",
                body=source,
            )
            continue
        if next_target:
            target, basis = next_target.target, next_target.basis
        elif calling:
            if re.search(r"\b(?:anh huy|anh|cô sáu|cô) ơi\b", normalize(source)):
                target, basis = None, "channel_uncertain"
            else:
                target, basis = MAI, "voice_call"
        elif private:
            # Waiting, thinking and a turn boundary do not resolve the channel.
            target, basis = None, "channel_uncertain"
        else:
            target, basis = recipient(source, last)
        if target == MAI and basis == "voice_call":
            step = Step(
                kind="call_speech",
                source=source,
                body=source,
                target=target,
                basis=basis,
            )
        elif target == MAI:
            private = True
            last = None
            step = Step(
                kind="draft" if basis == "compose" else "send",
                source=source,
                body=source,
                target=MAI,
                seconds=23,
                basis=basis,
            )
        elif target:
            private = False
            step = Step(
                kind="say", source=source, body=source, target=target, basis=basis
            )
            last = target
        else:
            step = Step(kind="clarify", source=source, body=source, basis=basis)
        result.append(step)
        next_target = None
    if next_target and next_target.kind == "say":
        result.append(Step(kind="unsupported", source=next_target.source))
    if conditions:
        # A condition is part of the proposed send, even when written after its text.
        sends = [s for s in result if s.kind in {"send", "draft"} and s.body]
        if len(sends) != 1 or len(conditions) != 1:
            return [Step(kind="unsupported", source=conditions[0])]
        sends[0].stop_if_called_by = SAU
    # A marked pause between phrases is a real opportunity to see a new arrival.
    # Keep the unsaid suffix in the owner plan. No observer gets the full source.
    if stop_on_entry or state.get("variant") in ("entry", "obscured_entry"):
        expanded = []
        split_count = 0
        for s in result:
            if s.kind == "say" and s.body:
                chunks = re.split(r"(?<=…)\s*|(?<=\.\.\.)\s*", s.body)
                chunks = [c for c in chunks if c.strip()]
                if len(chunks) > 1:
                    split_count += 1
                    for i, chunk in enumerate(chunks):
                        expanded.append(
                            s.model_copy(
                                update={
                                    "body": chunk,
                                    "source": chunk,
                                    "seconds": 1 if i else 0,
                                    "stop_if_seen": HUY
                                    if i and stop_on_entry
                                    else None,
                                }
                            )
                        )
                    continue
            expanded.append(s)
        if stop_on_entry and split_count != 1:
            return [Step(kind="unsupported", source=value)]
        result = expanded
    return result or [Step(kind="unsupported", source=value)]

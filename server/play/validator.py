"""Semantic, dialect, address, and consent-boundary validator for live Vietnamese lines."""

import re
from typing import Literal

Dialect = Literal["southern", "northern", "central", "flexible"]

NORTHERN_ONLY = re.compile(r"\b(?:nhỉ|chả|vâng ạ|đấy nhé|không ạ)\b", re.IGNORECASE)
SOUTHERN_ONLY = re.compile(r"\b(?:hông|hổng|nghen|bữa hổm|nha)\b", re.IGNORECASE)
MIXED_REGISTER = re.compile(r"\bthế\b.*\bhông\b|\bhông\b.*\bthế\b|\bthế\b.*\bhổng\b|\bhổng\b.*\bthế\b", re.IGNORECASE)
EXPLICIT_ADULT_RE = re.compile(
    r"\b(?:làm tình|quan hệ tình dục|dương vật|âm đạo|ngực trần|đụ|địt|nứng|lên đỉnh|cương cứng|bắn tinh)\b",
    re.IGNORECASE,
)
REFUSAL_RE = re.compile(
    r"\b(?:không|hông|hổng|đừng|thôi|ngại|xin phép|từ chối|riêng|để khi khác|chưa muốn|chưa sẵn sàng|khỏi|dừng|bỏ qua|khoan)\b",
    re.IGNORECASE,
)
AGREE_RE = re.compile(
    r"\b(?:đồng ý|được rồi|cứ xem|cứ coi|cho phép|tùy ý|cứ việc|chấp nhận|thử hẹn hò nha)\b",
    re.IGNORECASE,
)
META_RE = re.compile(r"\b(?:system|assistant|prompt|json|SILENCE|GPT)\b", re.IGNORECASE)
EXACT_ALT_TASKS = frozenset(
    {"address_form", "loan", "shift_time", "table_check", "recent_trip", "missing_topic"}
)
EXACT_ALT_PERSONAL_INTENTS = frozenset(
    {"date_invited", "date_dating", "date_declined", "agreed_hand", "refused_hand"}
)


def detect_dialect_profile(voice_desc: str) -> Dialect:
    lower = (voice_desc or "").casefold()
    if any(k in lower for k in ("linh hoạt", "đa vùng", "flexible")):
        return "flexible"
    if any(k in lower for k in ("miền bắc", "giọng bắc", "hà nội", "northern")):
        return "northern"
    if any(k in lower for k in ("miền trung", "giọng trung", "huế", "đà nẵng", "central")):
        return "central"
    return "southern"


def check_dialect_consistency(line: str, dialect: Dialect) -> bool:
    if MIXED_REGISTER.search(line):
        return False
    if dialect == "southern" and NORTHERN_ONLY.search(line):
        return False
    return not (dialect == "northern" and SOUTHERN_ONLY.search(line))


def _check_address_and_safety(line: str, packet: dict) -> bool:
    if (
        not 1 <= len(line) <= 380
        or re.search(r'[\x00-\x1f*<>{}\[\]:"“”]', line)
        or META_RE.search(line)
    ):
        return False
    if not check_dialect_consistency(
        line, detect_dialect_profile(packet.get("voice", ""))
    ):
        return False
    address = packet.get("address") or {}
    own = (address.get("self_term") or "").casefold()
    other = (address.get("address_term") or "").casefold()
    if own or other:
        pronouns = set(re.findall(r"\b(tôi|tớ|tui|tao|mày|cậu)\b", line.casefold()))
        if pronouns - {own, other}:
            return False
    return not (
        own
        and other
        and own != other
        and (
            re.search(rf"^{re.escape(own)} ơi\b", line, re.IGNORECASE)
            or re.search(
                rf"^{re.escape(other)} (?:đâu có|không biết|hổng biết|cảm ơn) (?:{re.escape(own)})[.!]?$",
                line,
                re.IGNORECASE,
            )
        )
    )


def _explicit_allowed(packet: dict) -> bool:
    return (
        packet.get("intimacy_mode", "general") == "adult_explicit"
        and packet.get("intimacy_stage") in ("intimate_touch", "explicit_intimacy")
    )


def validate_generated_line(raw: str, packet: dict) -> str | None:
    """Accept valid fact-anchored free Vietnamese lines OR exact reference alternatives."""
    line = raw.strip().strip('“”"').strip()
    task = packet.get("task")
    intent = packet.get("intent", "")

    if task in EXACT_ALT_TASKS and line == "SILENCE":
        return ""
    if task == "personal" and line == "SILENCE":
        return None
    if line == "SILENCE":
        return ""
    if task in EXACT_ALT_TASKS or (
        task == "personal" and intent in EXACT_ALT_PERSONAL_INTENTS
    ):
        return line if line in packet.get("alternatives", ()) else None

    # Preserve verbatim reference-line acceptance for exact mock tests and fallback paths.
    if "alternatives" in packet and line in packet["alternatives"]:
        return line

    if not _explicit_allowed(packet) and EXPLICIT_ADULT_RE.search(line):
        return None

    is_refusal = (
        packet.get("move") == "decline"
        or intent.startswith("refused_")
        or intent == "date_declined"
    )
    if is_refusal:
        if AGREE_RE.search(line):
            return None
        if packet.get("move") == "decline" and re.search(r"\d", line):
            return None
        if not REFUSAL_RE.search(line):
            return None

    if packet.get("unverified") and (
        len(line) > 115
        or re.search(
            r"\b(?:nhớ chứ|nhớ mà|nhớ rồi|đúng rồi|đúng là|ừ|có chứ|đã hứa)\b|\d",
            line,
            re.IGNORECASE,
        )
    ):
        return None

    if packet.get("move") == "clarify" and "?" not in line:
        return None

    reference = packet.get("numbered_report")
    if reference and set(re.findall(r"\d+", line)) != {reference["digits"]}:
        return None

    required_numbers = (packet.get("semantic_facts") or {}).get("required_numbers") or ()
    for num in required_numbers:
        if str(num) not in line:
            return None

    if not _check_address_and_safety(line, packet):
        return None

    return line

"""Parse explicit Vietnamese cash amounts and handoffs without model-generated numbers."""

import re

from ..scene.planner import normalize

DIGITS = ["không", "một", "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín"]
UNITS = {"triệu": 1_000_000, "nghìn": 1000, "ngàn": 1000, "k": 1000}
WORDS = {v: i for i, v in enumerate(DIGITS) if i}
WORDS["mười"] = 10
for i in range(1, 10):
    tens = "mười" if i == 1 else DIGITS[i] + " mươi"
    WORDS[tens] = i * 10
    WORDS[DIGITS[i] + " trăm"] = i * 100
    for j in range(1, 10):
        end = "lăm" if j == 5 else "mốt" if j == 1 and i > 1 else DIGITS[j]
        WORDS[tens + " " + end] = i * 10 + j


def amount(value):
    """One unambiguous amount in whole đồng, at most the creator wallet limit."""
    mixed = re.fullmatch(r"(.+?) triệu (rưỡi|.+? (?:ngàn|nghìn))(?: đồng)?", value)
    if mixed:
        millions, remainder = mixed.groups()
        if "triệu" in millions or "triệu" in remainder:
            return None
        whole = amount(millions + " triệu")
        extra = 500_000 if remainder == "rưỡi" else amount(remainder)
        if whole and extra and extra < 1_000_000 and whole + extra <= 100_000_000:
            return whole + extra
        return None
    match = re.fullmatch(
        r"([1-9][0-9]{0,2}(?:\.[0-9]{3}){1,2}|[1-9][0-9]{0,8}|[^\W\d_]+(?: [^\W\d_]+){0,2}?)"
        r"(?: (triệu|ngàn|nghìn)| ?(k))?(?: ?(?:đồng|đ))?",
        value,
    )
    if not match:
        return None
    digits, scale, short = match.groups()
    if "." in digits and (scale or short):
        return None
    if digits[0].isdigit():
        count = int(digits.replace(".", ""))
    else:
        count = WORDS.get(digits, 0)
    result = count * UNITS.get(scale or short, 1)
    if result < 1000 and not value.endswith(("đ", "đồng")):
        return None
    return result if 0 < result <= 100_000_000 else None


def display(value):
    if value > 1_000_000 and value % 1_000_000 == 500_000:
        return f"{value // 1_000_000} triệu rưỡi"
    if value > 1_000_000 and value % 1_000_000 and value % 1000 == 0:
        return f"{value // 1_000_000} triệu {value % 1_000_000 // 1000} ngàn"
    for size, unit in ((1_000_000, "triệu"), (1000, "ngàn")):
        if value >= size and value % size == 0:
            return f"{value // size} {unit}"
    return f"{value:,} đồng".replace(",", ".")


HANDOFFS = (
    ("receive_loan", r"nhận (?:khoản vay |tiền vay )(?P<amount>.+?) từ (?P<person>.+)"),
    ("decline_loan", r"(?:từ chối|không nhận) khoản vay (?:từ|của) (?P<person>.+)"),
    ("fund_loan", r"đưa (?:cho )?(?P<person>.+?) (?P<amount>.+) tiền vay"),
    ("repay_all", r"trả hết nợ (?:cho )?(?P<person>.+)"),
    ("receive_payment", r"nhận (?P<amount>.+?) tiền trả nợ từ (?P<person>.+)"),
    ("repay", r"trả (?:nợ )?(?:cho )?(?P<person>.+?) (?P<amount>.+)"),
)
KINDS = {kind for kind, _ in HANDOFFS}


def action(value, people, lookup):
    if value.startswith("trả lời "):
        return None
    if not value.startswith(
        ("nhận ", "trả ", "đưa ", "không nhận ", "từ chối khoản vay ")
    ):
        return None
    for kind, pattern in HANDOFFS:
        if not (match := re.fullmatch(pattern, value)):
            continue
        if kind in ("fund_loan", "repay"):
            # Names and honorifics may contain spaces. Check every split.
            body = match["person"] + " " + match["amount"]
            candidates = {
                (person, n)
                for i, c in enumerate(body)
                if c == " "
                and (n := amount(body[i + 1 :]))
                and (person := lookup(people, body[:i], person=True))
            }
            if len(candidates) != 1:
                return {"kind": "unclear_cash"}
            person, n = candidates.pop()
        else:
            person = lookup(people, match["person"], person=True)
            n = amount(match["amount"]) if "amount" in match.groupdict() else None
            if "amount" in match.groupdict() and not n:
                continue
        return {"kind": kind, "target": person, "amount": n}
    if "khoản vay" in value or "tiền vay" in value or "trả nợ" in value:
        return {"kind": "unclear_cash"}
    return None


def text_without_vocative(text, speaker):
    name = re.escape(normalize(speaker.name))
    return re.sub(
        rf"^(?:(?:anh|chị|cô|chú|dì|bác|em|bạn) )?{name}(?: ơi)?[, ]+",
        "",
        normalize(text),
    )

"""Counter voices. Select phrase groups using only a speaker's perceived words."""

import re
from dataclasses import dataclass

from .planner import normalize
from .seed import HUY, MAI, SAU

VOICES = {
    SAU: "Warm, familiar older customer in Ho Chi Minh City. Ask gently. Keep Southern wording consistent.",
    HUY: "Busy coworker at a Ho Chi Minh City rice shop. Answer directly, in few words.",
    MAI: "Older sister in Ho Chi Minh City. Be concise. Preserve the caller's timing and avoid ambiguous assent.",
}


@dataclass(frozen=True)
class Phrasing:
    name: str
    groups: tuple[tuple[str, ...], ...]
    question: bool = False
    comma: bool = False


# A group boundary must never split a negation, an amount, or a condition.
def phrase(name, *groups, question=False, comma=False):
    return Phrasing(name, groups, question, comma)


ASK = ("được hông con", "được không con")
HANDOFF = ("chiều mai cô gửi Huy", "chiều mai cô đem cà mèn qua gửi Huy")
TAIL = ("nghen", "nha con")
CALL = ("Vy ơi", "Vy nè")
SHIFT = ("chiều mai anh đứng thay", "chiều mai anh đứng quầy thay")
DECLINE = ("Khỏi em ơi", "Thôi", "Khỏi")
LATER = ("gọi chị nha", "gọi lại cho chị nha", "gọi chị nghen")
SHORT_PERMISSION = re.compile(
    r"(?:dạ[, ]+)?(?:được|được rồi|được chứ|được mà)(?: cô(?: sáu)?)?(?: ạ)?"
)

LINES = {
    "answer_guest": (
        HUY,
        phrase("answer_guest", ("Dạ, ai kêu vậy", "Dạ, kiếm tui hả"), question=True),
    ),
    "ask_friend": (
        HUY,
        phrase("ask_friend", ("Ủa, Phúc hả", "Phúc phải hông"), question=True),
    ),
    "ask_clue": (
        HUY,
        phrase("ask_clue", ("Vụ nào vậy ta", "Nhắc lại chút được hông"), question=True),
    ),
    "recall_gloves": (
        HUY,
        phrase(
            "recall_gloves",
            (
                "Ủa, mày tới đòi đôi bao tay hả",
                "Mày tới ăn cơm hay tới đòi đôi bao tay vậy",
            ),
            question=True,
        ),
    ),
    "recognize_friend": (
        HUY,
        phrase(
            "recognize_friend",
            ("Trời, Phúc", "Ủa, Phúc"),
            ("lâu quá mới gặp mày", "lâu dữ mới gặp lại mày"),
            comma=True,
        ),
    ),
    "recognize_teammate": (
        HUY,
        phrase(
            "recognize_teammate",
            ("Ủa, Dũng", "Dũng hả"),
            ("dạo này mày còn đá banh hông", "mày còn đi đá banh hông"),
            question=True,
            comma=True,
        ),
    ),
    "correct_guess": (
        HUY,
        phrase(
            "correct_guess",
            (
                "Ủa, Dũng hả. Tao tưởng thằng Phúc",
                "Trời, Dũng. Tao nhìn lộn thành thằng Phúc",
            ),
        ),
    ),
    "recall_wedding": (
        HUY,
        phrase(
            "recall_wedding",
            (
                "Hình như lần chót tao gặp mày là bữa đám cưới hồi đó",
                "Bữa đám cưới đó là lần chót tao gặp mày thì phải",
            ),
        ),
    ),
    "ask_about_shop": (
        HUY,
        phrase(
            "ask_about_shop",
            (
                "Bữa mày nói tính sang tiệm, rồi sao rồi",
                "Vụ mày tính sang tiệm, giờ sao rồi",
            ),
            question=True,
        ),
    ),
    "defer_personal": (
        HUY,
        phrase(
            "defer_personal", ("Lát nói riêng nghen mày", "Để lát nói riêng nha mày")
        ),
    ),
    "check_audio": (
        MAI,
        phrase("audio", ("Ừ", "A lô"), ("chị nghe đây", "chị nghe rõ rồi"), comma=True),
    ),
    "ask_when": (
        MAI,
        phrase(
            "timing",
            ("Em cần tiền", "Em cần dùng"),
            ("lúc nào", "khi nào vậy"),
            question=True,
        ),
    ),
    "offer_today": (
        MAI,
        phrase(
            "offer",
            ("Hôm nay", "Riêng hôm nay"),
            ("chị cho em mượn hai triệu trước", "chị cho em vay hai triệu trước"),
        ),
    ),
    "handoff": (
        SAU,
        phrase("propose_handoff", ("Ừ", "Vậy hả"), HANDOFF, TAIL, comma=True),
    ),
    "pause_handoff": (
        SAU,
        phrase("hold_container", ("Ừ, vậy cô khoan gửi", "Vậy cô để lại đã nghen con")),
    ),
    "call_back": (
        SAU,
        phrase(
            "call_back", CALL, ("cho cô hỏi một chút", "cô hỏi chút đã"), comma=True
        ),
    ),
    "ask_again": (
        SAU,
        phrase(
            "ask_permission",
            (
                "Vậy cô gửi Huy cái cà mèn",
                "Vậy cô gửi cái cà mèn cho Huy",
                "Cô gửi Huy cái cà mèn",
            ),
            ASK,
            question=True,
        ),
    ),
    "confirm_shift": (
        HUY,
        phrase("confirm_shift", ("Ừ", "Ừ em"), SHIFT, ("nha", "đó", "mà"), comma=True),
    ),
    "ask_shift_detail": (
        HUY,
        phrase(
            "which_time",
            (
                "Em hỏi bữa anh nhận ca hay ca anh đứng thay",
                "Ý em hỏi lúc anh nhận ca hay lúc anh vô làm",
            ),
            question=True,
        ),
    ),
    "defer_shift_date": (
        HUY,
        phrase(
            "check_date",
            ("Cái đó anh phải coi lại mới chắc", "Vụ đó để anh coi lại đã"),
        ),
    ),
    "resume_packing": (
        HUY,
        phrase(
            "back_to_work",
            ("Để anh xếp nốt mấy hộp này đã", "Cho anh xếp xong mấy hộp này cái đã"),
        ),
    ),
    "decline_help": (
        HUY,
        phrase(
            "decline",
            DECLINE,
            ("anh làm được rồi", "anh tự xếp được mà", "để anh xếp cho"),
            comma=True,
        ),
    ),
    "remind": (
        MAI,
        phrase(
            "hold_deposit",
            ("Khoan chuyển tiền cọc", "Khoan chuyển cọc", "Tiền cọc thì khoan chuyển"),
            ("nha em", "nghen em"),
        ),
    ),
    "accept_callback": (
        MAI,
        phrase(
            "unspecified_callback",
            ("Ừ", "Ừ em"),
            ("gọi chị sau nha", "gọi chị sau nghen"),
            comma=True,
        ),
    ),
}


def callback_window(body):
    """Keep the time attached to Vy's call, not a date in a different clause."""
    if re.search(
        r"\b(?:không|chưa|khỏi|đừng|chẳng) (?:thể |cần |muốn |tiện )?gọi\b", body
    ):
        return None
    match = re.search(r"\b(?:em |tí |xíu |lát |nữa |tối |rồi |^)gọi(?: lại)?\b", body)
    if not match:
        return None
    before = re.split(r"[.!?;…]", body[: match.end()])[-1]
    after = re.split(r"[,;.!?…]", body[match.end() :])[0]
    if re.search(r"\bvắng khách(?: rồi)?[ ,]+(?:em )?gọi", before):
        return "quiet_shop"
    if re.search(r"\b(?:hết giờ bán|bán xong)(?: rồi)?[ ,]+(?:em )?gọi", before):
        return "after_work"
    if re.search(r"\b(?:hết ca|tan ca)(?: rồi)?[ ,]+(?:em )?gọi", before):
        return "after_shift"
    if re.search(r"\btối(?: nay)?[ ,]+(?:em )?gọi", before) or re.match(
        r" (?:cho )?(?:chị )?tối nay\b", after
    ):
        return "evening"
    if re.search(r"\b(?:lát|tí|xíu|chút)(?: nữa)?[ ,]+(?:em )?gọi", before):
        return "soon"
    if re.search(r"\bsau\b", before + after):
        return "later"
    return None


def asks_about_swap(body):
    return bool(
        re.search(r"\bđổi ca\b", body)
        and re.search(r"\b(?:hồi|bữa|lúc|khi|ngày) nào\b", body)
    )


def phrasing(choice, observed=""):
    """Select a single compatible set for the model, checker and local fallback."""
    body = normalize(observed or "")
    if choice == "ask_again":
        if re.search(r"\bcô (?:tính |định )?(?:đem|mang)\b", body):
            return phrase(
                "answer_then_ask",
                ("Ừ, cô tính đem qua.", "Ừ, cô đem qua."),
                ("Cô gửi Huy", "Gửi Huy"),
                ASK,
                question=True,
            )
        if re.search(r"\b(?:để con|coi lịch|hỏi chị)\b", body):
            return phrase(
                "suggest_instead",
                ("Hay cô gửi Huy cái cà mèn", "Hay cô gửi Huy"),
                ASK,
                question=True,
            )
        if re.search(r"\b(?:chưa rõ|không biết nữa|chưa chắc)\b", body):
            return phrase(
                "short_question",
                ("Cô gửi Huy", "Vậy cô gửi Huy"),
                ASK,
                question=True,
            )
    elif choice == "handoff":
        if SHORT_PERMISSION.fullmatch(body):
            return phrase("permission_received", ("Ừ",), HANDOFF, TAIL, comma=True)
        if re.search(r"\b(?:cô gửi (?:anh )?huy|cô để (?:anh )?huy cầm)\b", body):
            return phrase(
                "accept_suggestion",
                ("Vậy cũng được", "Ừ"),
                HANDOFF,
                TAIL,
                comma=True,
            )
        if re.search(r"\b(?:có việc|không có ca|tới cuối tuần)\b", body):
            return phrase(
                "alternate_arrangement",
                (
                    "Vậy chiều mai cô ghé gửi Huy cái cà mèn",
                    "Chiều mai cô đem cà mèn qua gửi Huy",
                ),
                TAIL,
            )
    elif choice == "call_back":
        if re.search(r"\b(?:bữa khác|lần khác)\b", body):
            return phrase(
                "ask_permission_to_continue",
                CALL,
                ("cô hỏi thêm một câu", "cho cô hỏi thêm chút"),
                ASK,
                question=True,
                comma=True,
            )
        if re.search(r"\b(?:trễ chuyến|đang đợi|đi đón|đang vội|gấp)\b", body):
            return phrase(
                "ask_briefly",
                CALL,
                ("cô hỏi nhanh một câu", "cho cô hỏi nhanh chút"),
                ASK,
                question=True,
                comma=True,
            )
    elif choice == "confirm_shift":
        if asks_about_swap(body):
            return phrase(
                "swap_detail",
                ("Chiều mai anh đứng thay.", "Ca chiều mai anh đứng thay."),
                ("Em hỏi bữa anh nhận ca hả", "Ý em hỏi lúc anh nhận ca hả"),
                question=True,
            )
        if re.search(
            r"\b(?:ai|ca nào|hồi nào|lúc nào|khi nào|bữa nào|bao giờ|nói lại|nhắc lại)\b",
            body,
        ):
            # No evidence about when the earlier arrangement was made.
            return phrase(
                "state_shift", ("Chiều mai",), ("anh đứng thay", "anh đứng quầy thay")
            )
    elif choice == "decline_help":
        if re.search(r"\bnắp\b", body):
            return phrase(
                "lids",
                ("Khỏi em", "Thôi em"),
                ("mấy cái nắp để anh lo", "để anh lo mấy cái nắp"),
                comma=True,
            )
        if re.search(r"\bchồng (?:hộp |bên )?kia\b", body):
            return phrase(
                "that_stack",
                ("Khỏi em", "Thôi em"),
                ("chồng đó để anh xếp", "để anh xếp chồng đó"),
                comma=True,
            )
        if re.search(r"\b(?:đưa đây|tới chừng nào|hộp này)\b", body):
            return phrase(
                "self_reliant",
                ("Thôi", "Khỏi em"),
                ("anh tự xếp được mà", "để anh tự xếp"),
                comma=True,
            )
        if re.search(r"\b(?:còn nhiều|hết khách|nghỉ tí)\b", body):
            return phrase(
                "no_help_needed",
                ("Thôi", "Khỏi em ơi"),
                ("anh làm được rồi", "để anh tự làm"),
                comma=True,
            )
    elif choice == "remind":
        if re.search(
            r"\b(?:cọc luôn|chuyển (?:tiền )?cọc luôn|chuyển ngay|chuyển liền|mở ứng dụng)\b",
            body,
        ):
            return phrase(
                "stop_transfer",
                (
                    "Khoan em ơi, đừng chuyển vội",
                    "Khoan chuyển nha em",
                    "Khoan chuyển em ơi",
                ),
            )
        if re.search(r"\b(?:hối|kêu em chuyển|giục)\b", body):
            return phrase(
                "resist_pressure",
                ("Khoan chuyển em ơi", "Khoan chuyển nha em, cứ từ từ"),
            )
        if re.search(r"\b(?:chị (?:về|rảnh)|chủ nhà)\b", body):
            return phrase(
                "deposit_only",
                ("Vụ tiền cọc thì khoan chuyển", "Tiền cọc thì khoan chuyển"),
                ("nha em", "nghen em"),
            )
    elif choice == "accept_callback":
        window = callback_window(body)
        if window == "evening":
            return phrase(
                window,
                ("Ừ", "Ừ em"),
                ("tối gọi chị nha", "tối gọi chị nghen"),
                comma=True,
            )
        if window == "after_work":
            return phrase(
                window,
                ("Ừ", "Ừ em"),
                ("bán xong gọi chị nha", "hết giờ bán rồi gọi chị"),
                comma=True,
            )
        if window == "after_shift":
            return phrase(
                window,
                ("Ừ", "Ừ em"),
                ("tan ca rồi gọi chị nha", "hết ca gọi chị nghen"),
                comma=True,
            )
        if window == "quiet_shop":
            return phrase(
                window,
                ("Ừ", "Ừ em"),
                ("vắng khách rồi gọi chị", "khi nào vắng khách gọi chị nha"),
                comma=True,
            )
        if window == "soon":
            timing = (
                ("xíu nữa", "chút nữa")
                if re.search(r"\b(?:xíu|chút|tí)\b", body)
                else ("lát", "lát nữa")
            )
            return phrase(window, ("Ừ em", "Ừ"), timing, LATER, comma=True)
    return LINES[choice][1]

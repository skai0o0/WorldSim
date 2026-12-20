"""Interpret participant intentions before applying any changes."""

import re

from ..scene.planner import normalize, tokens
from . import money

ADDRESS = r"(?:(?:anh|chị|cô|chú|dì|bác|em|bạn) )?"
PREFIX = r"^(?:sau đó |rồi )?(?:(?:tôi|mình|em|con) )?"
PHONE = r"(?:(?:rút|lấy|mở|cầm) (?:chiếc |cái )?(?:điện thoại|máy)(?: ra| lên)?(?: để)?[, ]*)?"
MODES = {
    "nhắn": "message",
    "nhắn tin": "message",
    "gửi tin": "message",
    "nói nhỏ": "whisper",
    "thì thầm": "whisper",
    "nói": "room",
    "soạn tin": "draft",
    "soạn nháp": "draft",
    "viết nháp": "draft",
}


def lookup(entries, text, *, person=False):
    choices = {p.id for p in entries if text == normalize(p.name)}
    if not choices and person:
        choices = {
            p.id
            for p in entries
            if re.fullmatch(ADDRESS + re.escape(normalize(p.name)), text)
        }
    return next(iter(choices)) if len(choices) == 1 else None


def action(source, package):
    value = re.sub(PREFIX, "", normalize(source))
    people = package.people
    if re.fullmatch(r"(?:nghĩ(?: thầm)?|tự nhủ)(?:[ :,]+.+)?", value):
        return {"kind": "thought"}
    if re.fullmatch(r"(?:buông tay|thả tay|rút tay)(?: ra| lại)?", value):
        return {"kind": "release"}
    if re.fullmatch(r"(?:dừng lại|buông ra|lùi lại|đẩy nhẹ ra)(?: đi)?", value):
        return {"kind": "stop_intimacy"}
    for kind, pattern in (
        ("speaker_on", r"(?:bật|mở) loa ngoài"),
        ("speaker_off", r"(?:tắt loa ngoài|chuyển (?:về|sang) loa trong)"),
        ("hang_up", r"(?:cúp máy|gác máy|ngắt máy|(?:kết thúc|ngắt) cuộc gọi)"),
        ("pick_up", r"(?:bắt máy|nhấc máy|nhận cuộc gọi|nghe máy)"),
        ("dismiss", r"(?:từ chối|bỏ qua) cuộc gọi"),
        ("discard_unsaid", r"(?:bỏ|xóa) câu chưa nói"),
    ):
        if re.fullmatch(pattern, value):
            return {"kind": kind}
    if m := re.fullmatch(
        PHONE + r"(?:gọi(?: điện(?: thoại)?)?|điện)(?: lại)?(?: cho| tới)? (.+)", value
    ):
        if value == "gọi mai" and source.rstrip(" .!?").endswith("mai"):
            return {"kind": "ambiguous"}
        target = lookup(people, m[1], person=True)
        return {"kind": "dial", "target": target} if target else {"kind": "ambiguous"}
    for kind, pattern in (
        ("ask_date", r"(?:ngỏ ý|đề nghị|ngỏ lời) hẹn hò với (.+)"),
        ("ask_date", r"(?:rủ|mời) (.+?) (?:đi )?hẹn hò"),
        ("await_date", r"(?:đợi|chờ) (.+?) trả lời chuyện hẹn hò"),
        ("withdraw_date", r"rút lại lời (?:ngỏ|mời) hẹn hò với (.+)"),
        ("accept_date", r"(?:nhận lời|đồng ý) hẹn hò với (.+)"),
        ("decline_date", r"từ chối (?:hẹn hò với|lời hẹn hò của) (.+)"),
        ("end_date", r"(?:chia tay|dừng hẹn hò) với (.+)"),
        ("ask_hand", r"(?:xin phép nắm tay|hỏi xin nắm tay) (.+)"),
        ("hold_hand", r"nắm tay (.+)"),
        ("release", r"(?:buông|thả) tay (.+?)(?: ra)?"),
        ("ask_close", r"(?:tựa vào vai|ngồi sát bên|khoác vai) (.+)"),
        ("ask_embrace", r"(?:ôm|ôm nhẹ|ôm lấy) (.+)"),
        ("ask_kiss", r"(?:hôn|xin phép hôn) (.+)"),
        ("ask_intimate", r"(?:âu yếm|vuốt ve) (.+)"),
        ("ask_explicit", r"(?:gần gũi(?: thân mật)?|qua đêm)(?: với| cùng)? (.+)"),
        (
            "visit",
            r"rủ (.+?) (?:ngồi chơi|ngồi nói chuyện|trò chuyện)(?: một lát| 10 phút)?",
        ),
        ("ask_friend", r"(?:ngỏ ý|đề nghị) (?:làm|kết) bạn với (.+)"),
        ("accept_friend", r"(?:nhận lời|đồng ý) (?:làm|kết) bạn với (.+)"),
        ("decline_friend", r"từ chối (?:lời kết bạn của|làm bạn với) (.+)"),
        ("end_friend", r"(?:dừng|chấm dứt) tình bạn với (.+)"),
    ):
        if m := re.fullmatch(pattern, value):
            return {"kind": kind, "target": lookup(people, m[1], person=True)}
    if m := re.fullmatch(
        r"(?:quay|nhìn|ngó|ngoảnh)(?: mặt)? (?:sang|về phía|vào) (.+)", value
    ):
        target = lookup(people, m[1], person=True)
        if target:
            return {"kind": "face", "target": target}
    if m := re.fullmatch(
        PHONE
        + r"(nhắn tin|nhắn|gửi tin|soạn tin|soạn nháp|viết nháp|nói nhỏ|thì thầm|nói)(?: cho| với| tới)? (.+)",
        value,
    ):
        return {
            "kind": "mode",
            "channel": MODES[m[1]],
            "target": lookup(people, m[2], person=True),
        }
    if cash := money.action(value, people, lookup):
        return cash
    if re.fullmatch(PHONE, value) and value:
        return {"kind": "phone"}
    if m := re.fullmatch(
        r"(?:đi bộ|đi|bước|qua|sang|tới|đến|về|ra|vào)(?: tới| đến| sang| qua| chỗ| vào| ra)? (.+)",
        value,
    ):
        place = lookup(package.places, m[1])
        if not place and any(
            normalize(z.name) == m[1] for site in package.places for z in site.zones
        ):
            return {"kind": "move_zone", "destination": m[1]}
        return {"kind": "walk", "place": place}
    if m := re.fullmatch(
        r"(?:chờ|đợi) (\d{1,4}) phút[, ]+nếu (.+?) "
        r"(rời đi|đi khỏi đây|ra về|đến đây|tới đây|quay lại|trở lại) thì dừng(?: lại)?",
        value,
    ):
        return {
            "kind": "wait",
            "minutes": int(m[1]),
            "stop": lookup(people, m[2], person=True),
            "cue": "home"
            if m[3] == "ra về"
            else "leave"
            if m[3] in ("rời đi", "đi khỏi đây")
            else "arrive",
        }
    if m := re.fullmatch(
        r"(chờ|đợi|nghỉ|ngủ)(?: thêm)? (\d{1,4}) (phút|giờ|tiếng)", value
    ):
        return {
            "kind": {"nghỉ": "rest", "ngủ": "sleep"}.get(m[1], "wait"),
            "minutes": int(m[2]) * (1 if m[3] == "phút" else 60),
        }
    if m := re.fullmatch(
        r"(?:mời|mua cho|bao) (.+?) (?:một phần cơm|ăn cơm|ăn trưa|một suất cơm)", value
    ):
        return {"kind": "treat", "target": lookup(people, m[1], person=True)}
    for kind, pattern in (
        ("sit", r"ngồi(?: xuống)?"),
        ("stand", r"đứng (?:dậy|lên)"),
        (
            "take_drink",
            r"(?:cầm|lấy|nhấc) (?:cái )?(?:ly|cốc) nước(?: trên bàn)?(?: lên)?(?: rồi| và)? uống",
        ),
        ("take", r"(?:cầm|lấy|nhấc) (?:cái )?(?:ly|cốc) nước(?: trên bàn)?(?: lên)?"),
        (
            "take_empty",
            r"(?:cầm|lấy|nhấc) (?:cái )?(?:ly|cốc) (?:rỗng|không)(?: trên bàn)?(?: lên)?",
        ),
        ("pour", r"(?:rót|châm)(?: thêm)? nước(?: từ bình)?(?: vào (?:ly|cốc))?"),
        ("drink", r"uống(?: một ngụm| ly)? nước"),
        (
            "put",
            r"(?:đặt|để) (?:ly|cốc)(?: nước| rỗng)? (?:xuống|lên bàn|lại|xuống bàn)",
        ),
        ("eat", r"(?:mua |ăn |mua và ăn )(?:một phần |một suất )?cơm|ăn trưa"),
        ("look", r"(?:nhìn|ngó|quan sát)(?: xung)? quanh"),
        ("work", r"(?:làm việc|làm)(?: tới| đến)? hết ca"),
        ("send", r"gửi (?:bản |tin )?nháp"),
        ("gesture", r"(?:mỉm cười|cười|gật đầu|lắc đầu|khoanh tay|vẫy tay|thở dài)"),
    ):
        if re.fullmatch(pattern, value):
            return {"kind": kind}
    for kind, pattern in (
        ("examine", r"(?:xem kỹ|xem|quan sát) (.+)"),
        ("pick_item", r"(?:nhấc|cầm|lấy) (.+?)(?: trên bàn)?(?: lên)?"),
        ("put_item", r"(?:đặt|để) (.+?) (?:xuống|lên bàn|lại|xuống bàn)"),
    ):
        if (m := re.fullmatch(pattern, value)) and any(
            site.zones for site in package.places
        ):
            return {"kind": kind, "item": m[1]}
    if m := re.fullmatch(r"(khóa|khoá|chốt|mở khóa|mở chốt) cửa(?: (.+))?", value):
        unlocking = m[1].startswith("mở")
        return {
            "kind": "toggle_lock",
            "zone_name": m[2].strip() if m[2] else None,
            "lock": not unlocking,
        }
    if (m := re.fullmatch(r"(?:đọc|mở đọc) (.+)", value)) and any(
        obj.readable_text
        for site in package.places
        for z in site.zones
        for obj in z.objects
    ):
        return {"kind": "read_object", "item": m[1]}
    if (m := re.fullmatch(r"(?:mặc|khoác|đội) (.+)", value)) and any(
        obj.wearable
        for site in package.places
        for z in site.zones
        for obj in z.objects
    ):
        return {"kind": "wear_item", "item": m[1]}
    if (m := re.fullmatch(r"(?:đưa|tặng|trao) (.+?) cho (.+)", value)) and any(
        obj.portable
        for site in package.places
        for z in site.zones
        for obj in z.objects
    ):
        target = lookup(people, m[2], person=True)
        if target:
            return {"kind": "give_item", "item": m[1], "target": target}
    for site in package.places:
        for z in site.zones:
            for obj in z.objects:
                for aff in obj.affordances:
                    triggers = [aff.label, *aff.aliases]
                    if any(normalize(t) == value for t in triggers if t):
                        return {
                            "kind": "use_affordance",
                            "object_id": obj.id,
                            "affordance_id": aff.id,
                        }
    return {"kind": "unknown"}


def vocative(raw):
    match = re.match(
        r"^(?:dạ(?: không)?[, ]+)?([^,!?]{1,45}?) ơi\b",
        re.sub(r"^trời(?: đất)? ơi\b[,!. ]*", "", normalize(raw)),
    )
    return match[1] if match else None


def plan(command, package, line=None):
    channel, target = command.channel, command.target
    if line and channel == "room" and not target:
        channel, target = "call", line["target"]
    if channel == "call" and line and not target:
        target = line["target"]
    if channel == "call" and line and target != line["target"]:
        return [{"kind": "ambiguous", "raw": command.text}]
    steps = []
    for kind, raw in tokens(command.text):
        step = {"kind": "invalid"}
        if raw and kind == "words":
            addressee = target
            cue = {}
            # A vocative can resolve an open audience. A mere mention cannot.
            if channel != "draft" and (address := vocative(raw)):
                named = lookup(package.people, address, person=True)
                if named and target and target != named:
                    steps.append({"kind": "ambiguous", "raw": raw})
                    continue
                if named:
                    addressee = named
                    cue["named"] = True
                elif channel == "room":
                    cue["vocative"] = address
                elif not target:
                    steps.append({"kind": "ambiguous", "raw": raw})
                    continue
            if (
                channel == "room"
                and not addressee
                and not cue.get("vocative")
                and steps
                and steps[-1]["kind"] == "face"
            ):
                addressee = steps[-1]["target"]
            step = {"kind": channel, "target": addressee, **cue}
        elif raw and kind == "action":
            step = action(raw, package)
            if step["kind"] == "mode":
                channel, target = step["channel"], step["target"]
            elif step["kind"] == "dial":
                channel, target = "call", step["target"]
            elif step["kind"] == "pick_up":
                channel, target = "call", line["target"] if line else None
            elif step["kind"] in ("hang_up", "dismiss"):
                channel, target = "room", None
        steps.append(dict(raw=raw, **step))
    return steps if 0 < len(steps) <= 16 else [{"kind": "invalid", "raw": command.text}]

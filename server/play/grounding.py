"""Two-tier grounding for free-form Vietnamese actions against creator-defined worlds."""

import re

from ..scene.planner import normalize

SIMPLE = {
    "sit": r"ngồi",
    "stand": r"đứng dậy|đứng lên",
    "smile": r"cười",
    "nod": r"gật",
    "shake": r"lắc đầu",
    "wave": r"vẫy|vẫy tay",
    "look": r"quanh|xung quanh|đảo mắt|quan sát",
    "drink": r"uống|nhấp|hớp",
    "take": r"cầm|nhấc|lấy",
    "put": r"đặt|để xuống",
}
EXPRESSIVE = re.compile(
    r"\b(?:tựa lưng|dựa lưng|khoanh tay|thở dài|cúi đầu|ngước nhìn|duỗi vai|nhắm mắt|xoa tay|chống cằm|ngả lưng|khẽ thở)\b"
)
BLOCKED = re.compile(
    r'["“”*?!]|\b(?:chưa|chẳng|không|hông|đừng|nếu|định|sẽ|muốn|mong|ước|nghĩ|nhắn|soạn|bảo|nói|hỏi|thầm|giả vờ|bắt|kéo|ép|gọi|đòi|dặn|tưởng|mơ|hay là|phải|nhờ|nhưng|có thể)\b'
)
LOCK_RE = re.compile(r"\b(?:khóa|khoá|chốt|gài chốt|mở khóa|mở chốt)\b")
WEAR_RE = re.compile(r"\b(?:mặc|khoác|đội|mang)\b")
GIVE_RE = re.compile(r"\b(?:đưa|tặng|trao|chuyển tay)\b")
READ_RE = re.compile(r"\b(?:đọc|xem kỹ|lật xem|mở xem)\b")
UNLISTED_DRINK_RE = re.compile(r"\b(?:bia|rượu|thuốc|trà|cà phê|sữa)\b")


def _all_furnishings(package, *, state=None, actor=None):
    items = []
    current_place = None
    current_zone = None
    if state and actor:
        person_state = state.get("people", {}).get(actor, {})
        current_place = person_state.get("place")
        current_zone = state.get("zone")
    for site in package.places:
        for zone in site.zones:
            in_scope = (
                current_place is None
                or (
                    site.id == current_place
                    and (current_zone is None or zone.id == current_zone)
                )
            )
            for obj in zone.objects:
                if in_scope:
                    items.append((site, zone, obj))
    if not items and current_place is not None:
        # Keep held item accessible even across zones.
        held = state.get("held_item")
        if held:
            for site in package.places:
                for zone in site.zones:
                    for obj in zone.objects:
                        if obj.id == held.get("id"):
                            items.append((site, zone, obj))
    return items


def _package_has_item_term(package, value):
    for site in package.places:
        for zone in site.zones:
            for obj in zone.objects:
                names = [obj.name]
                for aff in obj.affordances:
                    names.append(aff.label)
                    names.extend(aff.aliases)
                for text in names:
                    n = normalize(text)
                    if n and n in value:
                        return True
    return False


def starts_with_other_person(phrase, package, actor=None):
    value = re.sub(
        r"^(?:(?:anh|chị|cô|chú|dì|bác|em|bạn) )", "", normalize(phrase)
    )
    for person in package.people:
        if actor and person.id == actor:
            continue
        if value.startswith(normalize(person.name) + " "):
            return True
    return False


def _match_people(value, package, actor=None):
    return {
        p.id
        for p in package.people
        if p.id != actor and re.search(rf"\b{re.escape(normalize(p.name))}$", value)
    }


def _match_affordances(value, package, state=None, actor=None):
    options = {}
    descriptions = {}
    for _, _, obj in _all_furnishings(package, state=state, actor=actor):
        obj_norm = normalize(obj.name)
        for aff in obj.affordances:
            triggers = [aff.label, *aff.aliases]
            hit = any(normalize(t) in value for t in triggers if t)
            if not hit and obj_norm and obj_norm in value:
                words = [
                    w
                    for w in normalize(aff.label).split()
                    if len(w) >= 3
                ]
                hit = any(re.search(rf"\b{re.escape(w)}\b", value) for w in words)
            if hit:
                key = f"aff_{obj.id}_{aff.id}"[:48]
                options[key] = {
                    "kind": "use_affordance",
                    "object_id": obj.id,
                    "affordance_id": aff.id,
                }
                descriptions[key] = f"{aff.label} ({obj.name})"
    return options, descriptions


def build_options(fragment, package, *, state=None, actor=None):
    value = normalize(fragment)
    if not value or BLOCKED.search(value) or len(value) > 160:
        return {}, {}
    if re.search(r"\bđọc\b", value) and not any(
        obj.readable_text for _, _, obj in _all_furnishings(package, state=state, actor=actor)
    ):
        return {}, {}
    if starts_with_other_person(fragment, package, actor=actor):
        return {}, {}
    result = {}
    descriptions = {}
    has_custom_item = _package_has_item_term(package, value)

    # Custom creator affordances first so creator items supersede drink-block checks.
    aff_opts, aff_desc = _match_affordances(value, package, state=state, actor=actor)
    result.update(aff_opts)
    descriptions.update(aff_desc)

    for kind, words in SIMPLE.items():
        if re.search(rf"\b(?:{words})\b", value):
            if kind in ("take", "drink", "put"):
                if not re.search(r"\b(?:ly|cốc|nước)\b", value):
                    continue
                if UNLISTED_DRINK_RE.search(value) and not has_custom_item:
                    continue
            result[kind] = {"kind": kind}

    if re.search(r"\b(?:nhìn|quay|ngó|hướng|ngoảnh|liếc)\b", value):
        targets = _match_people(value, package, actor=actor)
        if len(targets) == 1:
            result["face"] = {"kind": "face", "target": next(iter(targets))}

    if re.search(r"\b(?:đi|bước|qua|tới|ghé|ra|sang|về|đến)\b", value):
        places = {
            p.id
            for p in package.places
            if re.search(rf"\b{re.escape(normalize(p.name))}$", value)
        }
        if len(places) == 1:
            result["walk"] = {"kind": "walk", "place": next(iter(places))}

    if LOCK_RE.search(value) and any(
        z.lockable for s in package.places for z in s.zones
    ):
        unlocking = bool(re.search(r"\bmở (?:khóa|khoá|chốt)\b", value))
        key = "unlock" if unlocking else "lock"
        result[key] = {"kind": "toggle_lock", "zone_name": None, "lock": not unlocking}
        descriptions[key] = "mở khóa cửa phòng hiện tại" if unlocking else "khóa cửa phòng hiện tại"

    for _, _, obj in _all_furnishings(package, state=state, actor=actor):
        obj_norm = normalize(obj.name)
        if not obj_norm or obj_norm not in value:
            continue
        if obj.wearable and WEAR_RE.search(value):
            key = f"wear_{obj.id}"[:48]
            result[key] = {"kind": "wear_item", "item": obj.name}
            descriptions[key] = f"mặc/khoác {obj.name}"
        if obj.readable_text and READ_RE.search(value):
            key = f"read_{obj.id}"[:48]
            result[key] = {"kind": "read_object", "item": obj.name}
            descriptions[key] = f"đọc {obj.name}"
        if obj.portable and GIVE_RE.search(value):
            targets = _match_people(value, package, actor=actor)
            if len(targets) == 1:
                key = f"give_{obj.id}"[:48]
                result[key] = {
                    "kind": "give_item",
                    "item": obj.name,
                    "target": next(iter(targets)),
                }
                descriptions[key] = f"đưa {obj.name}"

    if not result and EXPRESSIVE.search(value):
        clean_raw = re.sub(
            r"^(?:tôi|mình|em|con)\s+", "", fragment.strip(), flags=re.IGNORECASE
        ).rstrip(". ")
        if clean_raw:
            result["expressive_act"] = {
                "kind": "expressive_act",
                "text": clean_raw + ".",
            }
            descriptions["expressive_act"] = "cử chỉ thể chất nhẹ của riêng người nói"

    return result, descriptions


def split_action_fragments(steps, package, *, state=None, actor=None):
    """Split unknown first-person actions and strip trailing third-party assertions."""
    parts = []
    stripped = False
    for index, step in enumerate(steps):
        if step["kind"] != "unknown" and not (
            step["kind"] == "walk" and not step.get("place")
        ):
            continue
        raw = step["raw"]
        if BLOCKED.search(normalize(raw)) or not re.match(
            r"^(?:tôi|mình|em|con)\s", normalize(raw)
        ):
            continue
        pieces = [
            p
            for p in re.split(
                r"\s*(?:,|\brồi\b|\bsau đó\b|\bvà\b)\s*", raw, flags=re.IGNORECASE
            )
            if p.strip()
        ]
        actor_pieces = []
        for pos, phrase in enumerate(pieces):
            if pos > 0 and actor_pieces and starts_with_other_person(phrase, package, actor=actor):
                stripped = True
                continue
            actor_pieces.append(phrase)
        for phrase in actor_pieces:
            choices, descriptions = build_options(
                phrase, package, state=state, actor=actor
            )
            parts.append((index, phrase, choices, descriptions))
    if len(parts) > 12 or not any(p[2] for p in parts):
        return [], False
    return parts, stripped

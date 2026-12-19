"""Directional address choices in a playable save. No edits to authored identities."""

import re
import unicodedata

from ..scene.planner import normalize
from .plan import vocative

TITLE = r"anh|chị|cô|chú|dì|bác|em|con|bạn|cháu|tui|tớ|cậu|tôi|mình|tao|mày"
PARTICLE = (
    r"(?: nha| nhé| nghen| ha| đi| với| thôi| được không| được hông| vậy| vậy ạ| ạ)?"
)
REQUEST = re.compile(
    rf"^(?:(?P<title>{TITLE}) )?(?:(?P<stop>đừng|thôi đừng|khỏi) |cứ |hãy )?"
    rf"(?:(?:gọi|kêu) (?P<me>{TITLE})(?: là| bằng)?|xưng(?: là)?) "
    rf"(?P<value>.+?)(?: nữa)?{PARTICLE}$",
    re.IGNORECASE,
)
PREFIX = re.compile(
    r"^(?:dạ |từ giờ trở đi |từ giờ |từ nay |sau này |bây giờ |giờ |vậy )+",
    re.IGNORECASE,
)
PRIVACY = re.compile(
    r"^(?:chỉ )?(?:lúc|khi) (?:chỉ có )?(?:hai đứa|hai người|có hai đứa mình|nói riêng|nhắn tin|nói chuyện riêng)(?: mình)? ",
    re.IGNORECASE,
)
LOCAL = re.compile(r"^(?:ở đây|ở chỗ này|ở quán|lúc ở quán|khi ở quán) ", re.IGNORECASE)
FIELD = "address_term"
SELF = "self_term"


def parse(raw):
    """Only a direct, single utterance can change usage. Keep capitalization of names."""
    text = " ".join(unicodedata.normalize("NFC", raw).strip(" .,!?…").split())
    if vocative(text):
        text = re.split(r"\sơi\b[, ]*", text, 1, flags=re.IGNORECASE)[-1]
    if any(c in text for c in '".!?*;:“”'):
        return None
    text = PREFIX.sub("", text.replace(",", ""))
    limited = PRIVACY.match(text)
    here = LOCAL.match(text)
    if limited or here:
        text = PREFIX.sub("", text[(limited or here).end() :])
    match = REQUEST.fullmatch(text)
    if not match:
        return None
    value = match["value"]
    field = FIELD if match["me"] else SELF
    scope = "general"
    if limited:
        scope = "message" if "nhắn tin" in limited[0].casefold() else "private"
    elif here:
        scope = "place"
    name = normalize(value)
    if name in ("gì", "sao", "thế nào", "là gì", "bằng gì", "như thế nào"):
        kind = "ask"
    elif (
        not re.fullmatch(r"[^\W\d_]{1,12}(?: [^\W\d_]{1,12}){0,2}", value)
        or len(value) > 26
    ) or name in (
        "lại",
        "đi",
        "liền",
        "điện",
        "điện thoại",
        "giùm",
        "dậy",
        "ngay",
        "ra đây",
        "về",
        "lại sau",
        "nữa",
    ):
        return None
    elif match["stop"]:
        kind = "withdraw"
    elif (
        re.fullmatch(TITLE, name)
        or name
        in (
            "út",
            "bé",
            "bảy",
            "tư",
            "ba",
            "hai",
            "năm",
            "sáu",
            "tám",
            "chín",
            "mười",
        )
        or all(word[0].isupper() for word in value.split())
        and field == FIELD
    ):
        kind = "request"
    elif " là " in text.casefold() or " bằng " in text.casefold():
        kind = "unclear"
    else:
        return None
    return {
        "kind": kind,
        "title": normalize(match["title"] or ""),
        "author": normalize(match["me"] or ""),
        "field": field,
        "value": value if kind in ("request", "withdraw") else None,
        "scope": scope,
    }


def preferences(world, speaker):
    return world.state.get("address_preferences", {}).get(speaker, [])


def resolve(world, speaker, target, base, *, private, remote, channel):
    if target != world.actor:
        return base
    rules = preferences(world, speaker)
    if not rules:
        return base
    current = base.copy()
    for scope in ("general", "place", "private", "message"):
        for rule in rules:
            if rule["scope"] != scope or rule["kind"] != "request":
                continue
            if scope == "private" and not private:
                continue
            if scope == "message" and channel != "message":
                continue
            if scope == "place" and (remote or world.me["place"] != rule["site"]):
                continue
            current[rule["field"]] = rule["value"]
            current["usage"] = scope
    for rule in rules:
        field = rule["field"]
        if rule["kind"] == "withdraw" and normalize(current[field]) == normalize(
            rule["value"]
        ):
            person = target if field == FIELD else speaker
            current[field] = world.people[person].name
            current["usage"] = "corrected"
    return current


def active(world, choice):
    return world.terms(
        choice["speaker"],
        choice["listener"],
        choice["channel"] in ("call", "message"),
        private=not choice.get("public", choice["channel"] == "room"),
        channel=choice["channel"],
    )


def permits(world, choice, line):
    """Check direct address locally without putting other scopes into a prompt."""
    speaker = choice["speaker"]
    if choice["listener"] != world.actor or not preferences(world, speaker):
        return True
    form = active(world, choice)
    base = world.base_terms(
        speaker, world.actor, choice["channel"] in ("message", "call")
    )
    unused = {normalize(rule["value"]) for rule in preferences(world, speaker)}
    unused.update((normalize(base[FIELD]), normalize(base[SELF])))
    unused.difference_update((normalize(form[FIELD]), normalize(form[SELF])))
    for term in unused:
        # Natural omission and third-person mentions are still possible.
        if re.search(
            rf"(?:^|[,.!?] +){re.escape(term)} (?:ơi\b|à[,.!?]|muốn\b|cần\b|có muốn\b|đang tính\b|nói nghe\b)",
            normalize(line) + " ",
        ):
            return False
    return True


def history(world, choice, events):
    """Omit unrelated or expired forms before cue selection."""
    if choice["listener"] != world.actor:
        return events
    rules = preferences(world, choice["speaker"])
    if not rules:
        return events
    form = active(world, choice)
    hidden = {normalize(rule["value"]) for rule in rules}
    hidden.difference_update([normalize(form[FIELD]), normalize(form[SELF])])
    names = [
        re.compile(rf"\b{re.escape(name)}\b", re.IGNORECASE)
        for name in hidden
        if not re.fullmatch(TITLE, name)
    ]
    return [
        event
        for event in events
        if not any(name.search(event["text"]) for name in names)
        and not (event["source"] == world.actor and parse(event["text"]))
    ]


def remember(world, speaker, item):
    previous = preferences(world, speaker)

    def replaced(old):
        if old["field"] != item["field"]:
            return False
        if item["kind"] == "withdraw" or old["kind"] == "withdraw":
            return normalize(old["value"]) == normalize(item["value"])
        return old["scope"] == item["scope"] and old.get("site") == item.get("site")

    updated = [old for old in previous if not replaced(old)]
    updated.append({**item, "at": world.state["at"]})
    world.state.setdefault("address_preferences", {})[speaker] = updated
    # An older, already read proposal can still be waiting for a reply.
    # Never let it restore a form after a more recent correction.
    pending = world.due.get(speaker, {}).get("form")
    if pending and pending["kind"] == "request" and pending["field"] == item["field"]:
        pending.update(kind="unclear", value=None)


def notice(world, speaker, raw, channel):
    """A correction becomes knowable at hearing or reading, never at draft time."""
    item = parse(raw)
    if not item or not speaker or speaker == world.actor:
        return None
    title = item.pop("title")
    author = item.pop("author")
    remote = channel in ("message", "call")
    reverse = world.base_terms(world.actor, speaker, remote)
    if author and author not in {normalize(reverse[SELF]), "tôi", "tui", "mình", "tớ"}:
        return None
    if title and title not in {
        normalize(reverse[FIELD]),
        normalize(world.people[speaker].name).split()[0],
    }:
        return None
    current = world.terms(
        speaker, world.actor, remote, private=channel != "room", channel=channel
    )
    item.update(channel=channel, at=world.state["at"])
    if item["scope"] == "place":
        if channel != "room" or (
            "quán" in normalize(raw)
            and "quán" not in normalize(world.sites[world.me["place"]].name)
        ):
            item.update(kind="unclear", value=None)
        else:
            item["site"] = world.me["place"]
    elif channel != "room" and item["scope"] != "message":
        item["scope"] = "private"
    field, value = item["field"], item["value"]
    if item["kind"] == "request":
        opposite = SELF if field == FIELD else FIELD
        if normalize(value) == normalize(current[opposite]) or any(
            normalize(value) == normalize(p.name) and p.id != world.actor
            for p in world.people.values()
        ):
            item.update(kind="unclear", value=None)
    if item["kind"] == "withdraw":
        # Stop an actual usage even if the speaker stays quiet or the writer fails.
        known = [current[field], world.base_terms(speaker, world.actor, remote)[field]]
        known += [
            p["value"] for p in preferences(world, speaker) if p["field"] == field
        ]
        pending = world.due.get(speaker, {}).get("form")
        if pending and pending["field"] == field and pending["kind"] == "request":
            known.append(pending["value"])
        if normalize(value) in {normalize(v) for v in known}:
            item["scope"] = "general"
            item.pop("site", None)
            remember(world, speaker, item)
    return item


def wording(packet, item, move):
    form = packet["address"]
    own = form[SELF]
    start = own[0].upper() + own[1:]
    target = form[FIELD]
    value = item["value"]
    field = item["field"]
    if move == "decline":
        lines = [
            "Thôi, để bữa khác nói chuyện đó nha.",
            "Giờ nói chuyện khác được không?",
        ]
    elif move == "clarify" or item["kind"] == "unclear":
        lines = (
            ["Vậy gọi sao cho tiện?", "Muốn được gọi sao vậy?"]
            if field == FIELD
            else ["Vậy xưng sao cho tiện?", "Xưng sao cho phải vậy?"]
        )
    elif item["kind"] == "withdraw":
        lines = [
            "Ừ, không gọi vậy nữa." if field == FIELD else "Ừ, không xưng vậy nữa.",
            "Ừ, nhớ rồi.",
        ]
    elif item["kind"] == "ask":
        if field == SELF:
            lines = [f"Xưng {own} mà.", f"Thì xưng {own} nè."]
        elif re.fullmatch(TITLE, target.casefold()):
            lines = [
                f"{start} vẫn gọi {target} như hồi giờ mà.",
                f"Thì vẫn là {target} thôi.",
            ]
        else:
            lines = [
                f"{start} gọi là {target}.",
                f"{target} nè.",
                f"{target}, sao vậy?",
            ]
    elif item["scope"] == "message":
        lines = ["Ừ, chỉ lúc nhắn tin thôi nha.", "Được, nhắn tin thì dùng cách đó."]
    elif item["channel"] in ("call", "room") and item["scope"] == "private":
        lines = ["Ừ, lúc nói riêng thì được.", "Ừ, để lúc nói riêng nha."]
    elif field == SELF and item["scope"] == "private":
        lines = [
            f"Ừ, lúc nói riêng thì xưng {value} nha.",
            f"Vậy lúc nói riêng xưng {value} nghen.",
        ]
    elif field == SELF and item["scope"] == "place":
        lines = [f"Ừ, ở đây xưng {value} nha.", f"Vậy ở đây xưng {value} nghen."]
    elif field == SELF:
        lines = [f"Ừ, vậy xưng {value} nha.", f"Vậy xưng {value} nghen."]
    elif item["scope"] == "private":
        lines = [
            f"Ừ, lúc nói riêng thì gọi {value} nha.",
            f"Vậy lúc nói riêng {own} gọi là {value}.",
        ]
    elif item["scope"] == "place":
        lines = [f"Ừ, ở đây {own} gọi là {value} nha.", f"Vậy ở đây gọi {value} nghen."]
    else:
        lines = [f"Ừ, {value} ơi.", f"Vậy {own} gọi là {value} nha."]
    return {
        **{
            key: packet[key]
            for key in ("resident", "voice", "listener", "channel", "address")
        },
        "task": "address_form",
        "move": move,
        "alternatives": lines,
    }


def settle(world, choice, trace, move, line, failure):
    item = choice["form"]
    if item["kind"] == "withdraw":
        result = "withdrawn"
    elif failure:
        result = "failed"
    elif not line:
        result = "silent"
    elif move != "reply":
        result = move
    elif item["kind"] == "request":
        remember(world, choice["speaker"], item)
        result = "accepted"
    else:
        result = "reported" if item["kind"] == "ask" else "clarify"
    trace["form"] = {**item, "result": result, "speaker": choice["speaker"]}
    trace["address"] = active(world, choice)

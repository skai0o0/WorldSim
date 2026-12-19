"""A bounded speaking order for questions addressed to more than one resident."""

import re

from ..memory import terms
from .development import traits
from .plan import lookup

GROUP = {"mọi người", "cả nhà", "mấy anh chị", "các bạn", "cả quán"}
PLURAL = r"(?:mọi người|cả nhà|mấy anh chị|các bạn|cả quán|mỗi người|từng người|hai người|hai anh chị|ai)"
TODAY = r"(?:(?:bữa|hôm|sáng|trưa|chiều|tối) nay|nay)"
WHEN = r"(?:(?:lúc )?mấy giờ|lúc nào|giờ nào)"
BEGIN = r"(?:vô ca|vào ca|vô làm|vào làm|bắt đầu ca|bắt đầu làm)"
END = r"(?:tan ca|hết ca|tan làm|kết thúc ca)"
ENDING = r"(?: vậy| nha| ha| vậy ạ| ạ| hả| thế)?"
LIMIT = 4
MAX_LINES = 3


def shift_edge(words, opening=None):
    """Recognize a question about each respondent's own hours, never a reported shift."""
    if opening:
        words = re.sub(
            rf"^(?:trời(?: đất)? ơi )?(?:dạ(?: không)? )?{re.escape(terms(opening).strip())} ơi ",
            "",
            words,
        )
    words = re.sub(rf"^(?:(?:{PLURAL}(?: ơi)?|{TODAY}) ){{0,4}}", "", words)
    words = re.sub(rf" {TODAY}$", "", words)
    if not re.fullmatch(
        rf"(?:{WHEN} (?:{PLURAL} )?(?:{BEGIN}|{END})|(?:{BEGIN}|{END}) (?:lúc )?{WHEN}"
        rf"|làm (?:từ|tới|đến) {WHEN}){ENDING}",
        words,
    ):
        return None
    return "start" if re.search(rf"\b(?:{BEGIN}|làm từ)\b", words) else "finish"


def invitation(world, step, people, previous):
    text = terms(step["raw"]).strip()
    opening = step.get("vocative")
    named = bool(opening and re.search(r"\b(?:với|và)\b", opening))
    edge = shift_edge(text, opening)
    follow = re.fullmatch(
        rf"(?:vậy )?còn (?:giờ )?({BEGIN}|{END})(?: thì sao| thì mấy giờ| thì thế nào)?{ENDING}",
        text,
    )
    if (
        follow
        and not step.get("target")
        and world.state.get("room_turn", {}).get("members")
    ):
        if not previous or not previous.get("edge"):
            return {"basis": "conflict", "target": None}
        edge = "start" if re.fullmatch(BEGIN, follow[1]) else "finish"
        return {
            "basis": "group_followup",
            "target": None,
            "members": previous["members"],
            "edge": edge,
            "mode": "each",
            "prior_at": previous["at"],
        }
    if named:
        names = re.split(r" (?:với|và) ", opening)
        members = [lookup(world.people.values(), name, person=True) for name in names]
        if (
            None in members
            or len(set(members)) != len(members)
            or world.actor in members
        ):
            return {"basis": "conflict", "target": None}
        if not set(members).issubset(people):
            return {"basis": "out_of_range", "target": None}
    elif opening and opening not in GROUP:
        return None
    elif opening in GROUP or re.match(
        rf"^(?:{TODAY} )?(?:{WHEN} )?(?:mọi người|cả nhà|mấy anh chị|các bạn|cả quán|mỗi người|từng người)\b",
        text,
    ):
        members = [p for p in people if p != world.actor]
    else:
        return None
    if step.get("target"):
        return {"basis": "conflict", "target": None}
    # One useful response suffices for "anyone?" and shared objects. A plural
    # question about individual experiences leaves room for different answers.
    individual = edge or re.search(r"\b(?:mỗi người|từng người|mỗi đứa)\b", text)
    if (
        not named
        and not individual
        and (re.search(r"\bcó ai\b", text) or "?" not in step["raw"])
    ):
        return None
    shared = re.search(
        r"\b(?:ai biết|có ai|trên bàn|ly nước|cốc nước|ở đây còn|mấy giờ rồi|chỉ giùm|rót|châm)\b",
        text,
    )
    mode = "each" if individual or (not shared and "?" in step["raw"]) else "one"
    return {
        "basis": "named_group" if named else "group",
        "target": None,
        "members": members,
        "mode": mode,
        "edge": edge,
    }


def seconds(text):
    # Approximate spoken Vietnamese syllables. All replies must fit this minute.
    return max(1, (len(text.split()) + 3) // 4)


def blocked(world, person):
    resident = world.residents[person]
    if not world.available(person) or resident["energy"] < 5:
        return "occupied"
    if world.disposition(person, world.actor)[0] == "guarded":
        return "keeping_distance"
    return None


def schedule(world, address, text, audience, trace):
    start = seconds(text)
    order = []
    for index, person in enumerate(address["members"]):
        reason = blocked(world, person)
        if reason:
            trace["bids"].append({"id": person, "basis": reason})
            continue
        resident = world.residents[person]
        delay = 1 + (100 - traits(world, person)["initiative"]) // 30
        delay += {"meal": 4, "work": 1}.get(resident["activity"], 0)
        # Rotate equal openings in broad invitations. Explicit names keep their order on ties.
        rank = (
            index
            if address["basis"] == "named_group"
            else (index - world.state["at"]) % len(address["members"])
        )
        order.append((start + delay, rank, person))
    for ready, _, person in sorted(order):
        trace["bids"].append({"id": person, "basis": "waiting", "ready": ready})
    trace.update(
        audience=audience,
        channel="room",
        listener=world.actor,
        decision="silence",
        memories=0,
        considered=[],
    )
    return {"discussion": True, "text": text, "start": start, "audience": audience}


def overheard(world, speaker, audience):
    """Use only already published words in the current step heard by this person."""
    return [
        {"speaker": world.people[event["source"]].name, "text": event["text"]}
        for event, viewers in world.receipts
        if event["kind"] == "room"
        and event["source"] != world.actor
        and speaker in viewers
        and set(audience).issubset(viewers)
    ][-2:]


def run(world, request, trace, respond):
    address = trace["addressing"]
    cursor = request["start"]
    replies = 0
    settled = False
    for bid in trace["bids"]:
        if bid["basis"] != "waiting":
            continue
        speaker = bid["id"]
        audience = world.present(world.me["place"])
        start = max(cursor, bid["ready"])
        if settled:
            bid["basis"] = "answered"
            continue
        if start >= 59 or len(trace["considered"]) >= LIMIT or replies >= MAX_LINES:
            bid["basis"] = "expired"
            continue
        if audience != request["audience"] or speaker not in audience:
            bid["basis"] = "changed"
            continue
        if reason := blocked(world, speaker):
            bid["basis"] = reason
            continue
        earlier = overheard(world, speaker, audience)
        choice = {
            "speaker": speaker,
            "listener": world.actor,
            "channel": "room",
            "initiative": False,
            "public": True,
            "addressed": True,
            "alternate": None,
            "text": request["text"],
            "audience": audience,
            "second": start,
            "earlier": earlier,
            "group": address["mode"],
            "edge": address.get("edge"),
        }
        local = {"calls": [], "bids": []}
        failure = respond(choice, local)
        if local.get("loan"):
            trace["loan"] = local["loan"]
            if local["loan"]["kind"] == "public":
                address["mode"] = "one"
        trace["calls"].extend({**c, "resident": speaker} for c in local["calls"])
        trace["considered"].extend(local["considered"])
        result = local["decision"]
        bid.update(basis=result, second=start, heard=len(earlier))
        bid["checks"] = local["checks"]
        if failure:
            trace["decision"] = "failure"
            for pending in trace["bids"]:
                if pending["basis"] == "waiting":
                    pending["basis"] = "interrupted"
            return failure
        if result == "action":
            settled = True
            if "surface" in local:
                trace["surface"] = local["surface"]
            trace["decision"] = result
            trace["speaker"] = speaker
        if result != "reply":
            continue
        replies += 1
        line = world.receipts[-1][0]
        cursor = start + seconds(line["text"]) + 1
        trace.update(speaker=speaker, decision=result, address=local["address"])
        trace["memories"] += local["memories"]
        trace["last_move"] = local["considered"][-1]["move"]
        if address["mode"] == "one" and trace["last_move"] == "reply":
            settled = True
    return None

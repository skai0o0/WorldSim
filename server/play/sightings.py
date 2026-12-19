"""What an addressee may say about a recent, ordinary trip at work."""

import re

from ..memory import terms
from ..store import run
from . import space
from .plan import lookup


def question(world, choice):
    if choice["channel"] not in ("room", "whisper") or not choice["addressed"]:
        return None
    speaker = choice["speaker"]
    if world.residents[speaker]["place"] not in world.zones:
        return None
    text = terms(choice["text"]).strip().split(" ơi ", 1)[-1]
    temporal = r"(?:hồi nãy|lúc nãy|nãy|khi nãy|mới|vừa|vừa mới)"
    match = re.fullmatch(
        rf"(?:(?P<before>{temporal}) )?(?:(?P<subject>[\w ]{{1,60}}?) )?"
        rf"(?:(?P<after>{temporal}) )?đi đâu(?: về)?(?: vậy| đó| thế| vậy ạ| ạ| hả| vậy anh| vậy chị)?",
        text,
    )
    if not match or not (match["before"] or match["after"] or "đi đâu về" in text):
        return None
    subject = match["subject"]
    own = world.terms(speaker, choice["listener"], False)["self_term"]
    if not subject or subject == terms(own).strip():
        return speaker
    return lookup(world.people.values(), subject, person=True)


def recall(conn, sid, world, choice):
    """Project one public action or local sighting, never another person's itinerary."""
    target = question(world, choice)
    if not target or target == world.actor:
        return None
    speaker = choice["speaker"]
    listener = choice["listener"]
    own = target == speaker
    unknown = {"kind": "unclear" if own else "unknown"}
    # Only share routine details with a known listener. Other observers never
    # receive the subject's reason, destination, or failure to find a drink.
    if set(choice["audience"]) != {speaker, listener}:
        return unknown
    tie = world.residents[speaker]["ties"].get(listener)
    if not tie or tie["trust"] <= tie["friction"]:
        return unknown
    if not own and any(
        target not in world.residents[i]["ties"] for i in (speaker, listener)
    ):
        return unknown
    site = world.residents[speaker]["place"]
    area = space.zone(world, speaker)
    if world.zones[site][area].access != "public":
        return unknown
    rows = (
        run(
            conn,
            """SELECT event FROM play_memories
        WHERE session_id=:sid AND viewer=:speaker AND event->>'source'=:target
          AND event->>'place'=:site AND CAST(event->>'at' AS INTEGER) >= :since
          AND event->>'kind' IN ('drink','no_drink','enter_zone','leave_zone','depart','enter_site')
        ORDER BY revision DESC,ordinal DESC LIMIT 32""",
            sid=sid,
            speaker=speaker,
            target=target,
            site=site,
            since=world.state["at"] - 15,
        )
        .scalars()
        .all()
    )
    if not rows:
        return unknown
    if own:
        # A return to this area must follow the actual attempt in the same outing.
        if rows[0]["kind"] != "enter_zone" or rows[0]["zone"] != area:
            return unknown
        for event in rows[1:]:
            if event["kind"] in ("depart", "enter_site") or event["zone"] == area:
                break
            if world.zones[site][event["zone"]].access != "public":
                break
            if event["kind"] in ("drink", "no_drink"):
                return {"kind": event["kind"], "at": event["at"]}
    elif len(rows) >= 2:
        left, arrived = rows[:2]
        if (
            left["kind"] == "leave_zone"
            and arrived["kind"] == "enter_zone"
            and left["zone"] == arrived["zone"] == area
            and 0 <= left["at"] - arrived["at"] <= 2
        ):
            # Use a familiar third-person term only when the witness and listener
            # already address this person the same way in the default local voice.
            common = all(
                world.residents[i]["ties"][target]["other"].casefold() == "anh"
                for i in (speaker, listener)
            )
            return {
                "kind": "passing",
                "at": arrived["at"],
                "reference": "ảnh "
                if common and not world.spec.voices.get(speaker)
                else "",
            }
    return unknown


def wording(packet, evidence, move):
    own = packet["address"]["self_term"]
    start = own[0].upper() + own[1:]
    kind = evidence["kind"]
    if move == "decline":
        lines = [f"{start} không tiện nói.", "Thôi, chuyện đó để khi khác nha."]
    elif move == "clarify" or kind == "unclear":
        lines = ["Hồi nào vậy?", "Lúc nào vậy?"]
    elif kind == "drink":
        lines = [
            f"{start} đi uống nước.",
            f"Nãy {own} đi uống miếng nước.",
            "Đi uống nước chút thôi.",
        ]
    elif kind == "no_drink":
        lines = [
            f"{start} đi lấy nước mà chưa uống được.",
            f"Nãy {own} đi kiếm nước, chưa uống được.",
        ]
    elif kind == "passing":
        subject = evidence["reference"]
        lines = [
            f"{start} chỉ thấy {subject}đi ngang đây thôi.",
            f"Nãy {own} thấy {subject}đi ngang đây, chứ đi đâu thì {own} không biết.",
        ]
    else:
        lines = [f"{start} cũng không rõ nữa.", "Đi đâu thì không rõ."]
    return {
        **{
            key: packet[key]
            for key in ("resident", "voice", "listener", "address", "channel", "heard")
        },
        "task": "recent_trip",
        "alternatives": lines,
    }

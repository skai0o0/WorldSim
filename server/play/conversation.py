"""Resolve short turns from the current room and the question each resident heard."""

import re

from ..memory import terms
from ..scene.planner import normalize
from ..store import run
from . import addressing, discussion, space
from .plan import lookup, vocative

WINDOW = 5
TITLES = {"anh", "chị", "cô", "chú", "dì", "bác", "em", "bạn", "ông", "bà", "con"}
NEXT = re.compile(
    r"^(?:vậy |thế |rồi )?(?:còn ([\w ]{1,44}?)(?: thì sao| sao| thì thế nào| thì sao ạ)?|([\w ]{1,44}?) thì sao(?: ạ)?)$"
)
CONTINUE = re.compile(
    r"^(?:vậy|ủa|à|rồi sao|sao vậy|tại sao|vì sao|sao nữa|dạ|ừ|thiệt hả|"
    r"ý là|ý gì|hồi nào|khi nào|lúc nào|mấy giờ|ở đâu|bao lâu|bao nhiêu|cái nào|chừng nào)\b"
)
DIRECT = re.compile(
    r"^(?:vậy |thế |rồi )?(?:(?:hôm|bữa|sáng|trưa|chiều|tối) nay |nay )?"
    r"(?:(?:mấy giờ|lúc mấy giờ|khi nào|chừng nào) )?"
    r"(anh|chị|cô|chú|dì|bác|em|bạn|ông|bà|con) "
    r"(?:mấy giờ|lúc mấy giờ|làm tới|làm đến|làm từ|vô ca|vào ca|tan ca|vô làm|tan làm|hết ca)\b"
)


def current(world, people):
    previous = world.state.get("room_turn")
    if (
        previous
        and 0 <= world.state["at"] - previous["at"] <= WINDOW
        and previous["place"] == world.me["place"]
        and previous["zone"] == space.zone(world, world.actor)
        and previous["audience"] == people
    ):
        return previous
    return None


def aliases(world, person, remote=False):
    forms = world.terms(world.actor, person, remote)
    title = normalize(world.people[person].name).split()[0]
    return {normalize(forms["address_term"])} | ({title} if title in TITLES else set())


def matches_recipient(world, target, raw, *, remote):
    """A private channel cannot silently change recipients to fit an opening address."""
    address = vocative(raw)
    if not address:
        return True
    named = lookup(world.people.values(), address, person=True)
    if named:
        return named == target
    return address in aliases(world, target, remote)


def resolve(world, step):
    """Return a proposed listener, the basis and any unresolved alternatives."""
    people = world.present(world.me["place"])
    nearby = [p for p in people if p != world.actor]
    selected = step.get("target")
    last = current(world, people)
    if invite := discussion.invitation(world, step, people, last):
        return invite
    previous = last["speaker"] if last else None
    facing = world.state.get("facing")
    if (
        facing not in nearby
        or world.state.get("attention_until", -1) <= world.state["at"]
    ):
        facing = None
    text = terms(step["raw"]).strip()
    vocative = step.get("vocative")
    if not selected and (
        vocative in discussion.GROUP
        or re.match(r"^(?:mọi người|cả nhà|ai|có ai|mấy anh chị)\b", text)
    ):
        return {"basis": "floor", "target": None}
    follow = NEXT.fullmatch(text) if not vocative else None
    reference = (follow[1] or follow[2]) if follow else vocative
    form = addressing.parse(step["raw"])
    if form and not reference and not selected:
        reference = form["title"]
    if not reference and (direct := DIRECT.match(text)):
        reference = direct[1]
    named = lookup(world.people.values(), reference, person=True) if follow else None
    if (
        reference == "mai"
        and named
        and not re.search(r"(?i:\bcòn)\s+Mai\b", step["raw"])
    ):
        # "mai" can be tomorrow. A title or a noninitial capital disambiguates the name.
        return {"basis": "day_or_person", "target": None}
    candidates = [p for p in nearby if reference and reference in aliases(world, p)]
    if named:
        candidates = [named] if named in nearby else []
    if selected:
        # A selected addressee can be asked about a third person. A conflicting
        # direct address, on the other hand, requires correction before speaking.
        if vocative and selected not in candidates and vocative not in discussion.GROUP:
            return {"basis": "conflict", "target": None}
        target = selected
        basis = (
            "confirmed"
            if step.get("clarified")
            else "name"
            if step.get("named")
            else "selected"
        )
    elif candidates:
        if len(candidates) == 1:
            target, basis = candidates[0], "name" if named else "address"
        elif facing in candidates:
            target, basis = facing, "gaze"
        elif previous in candidates:
            target, basis = previous, "recent"
        else:
            return {"basis": "ambiguous", "target": None, "choices": candidates}
    elif vocative or (follow and reference in TITLES) or (form and reference):
        return {"basis": "conflict", "target": None}
    elif form:
        if facing or previous:
            return {
                "target": facing or previous,
                "basis": "gaze" if facing else "recent",
            }
        return (
            {"basis": "ambiguous", "target": None, "choices": nearby}
            if nearby
            else {"basis": "conflict", "target": None}
        )
    elif facing and CONTINUE.match(text):
        target, basis = facing, "gaze"
    elif previous and (
        CONTINUE.match(text)
        or any(
            text.startswith(a + " ")
            and not any(
                text.startswith(
                    (
                        normalize(world.people[p].name) + " ",
                        a + " " + normalize(world.people[p].name) + " ",
                    )
                )
                for p in nearby
                if p != previous
            )
            for a in aliases(world, previous)
        )
    ):
        target, basis = previous, "recent"
    else:
        return {"basis": "floor", "target": None}
    result = {"target": target, "basis": basis}
    if follow and target in candidates:
        result["repeat"] = True
        if last and last.get("question"):
            result["question"] = last["question"]
            if last.get("edge"):
                result["edge"] = last["edge"]
    return result


def shared_question(conn, sid, world, choice):
    """A pointer never authorizes recall. Verify the original public utterance."""
    revision = choice.get("question")
    if not revision:
        return None
    event = run(
        conn,
        """SELECT event FROM play_memories
           WHERE session_id=:sid AND revision=:revision AND viewer=:speaker
           AND audience @> CAST(:audience AS text[]) AND event->>'kind'='room'
           AND event->>'source'=:actor LIMIT 1""",
        sid=sid,
        revision=revision,
        speaker=choice["speaker"],
        audience=choice["audience"],
        actor=world.actor,
    ).scalar()
    if (
        not event
        or len(event["text"]) > 360
        or world.state["at"] - event["at"] > WINDOW
    ):
        return None
    if event.get("addressees"):
        event["edge"] = world.state["room_turn"].get("edge")
    return event


def finish(world, step, trace):
    """Only an actual reply can keep the room floor open across commands."""
    kind = step["kind"]
    if kind in (
        "gesture",
        "smile",
        "stand",
        "sit",
        "look",
        "thought",
        "face",
        "mode",
        "draft",
    ):
        return
    if kind == "wait" and not trace.get("speaker"):
        return
    world.state.pop("room_turn", None)
    if kind != "room" or trace.get("decision") != "reply" or trace["channel"] != "room":
        return
    address = trace.get("addressing", {})
    subject = address.get("question")
    if not address.get("repeat") and (
        "?" in step["raw"]
        or re.search(
            r"\b(?:mấy giờ|bao nhiêu|lúc nào|chừng nào|khi nào|ở đâu|gì|thế nào|không|hông)$",
            normalize(step["raw"]),
        )
        or address.get("edge")
        or trace["considered"][-1].get("resolution") == "schedule"
    ):
        subject = trace["revision"]
    last_move = trace.get("last_move") or trace["considered"][-1]["move"]
    if trace.get("loan") or trace.get("form") or last_move != "reply":
        subject = None
    world.state["room_turn"] = {
        "speaker": trace["speaker"],
        "at": trace["started_at"],
        "audience": sorted(trace["audience"]),
        "place": world.me["place"],
        "zone": space.zone(world, world.actor),
        "question": subject,
        "members": address.get("members"),
        "edge": address.get("edge") if subject else None,
    }


def clarify(packet):
    other = packet["address"]["address_term"]
    start = other[0].upper() + other[1:]
    return {
        **{
            k: packet[k]
            for k in ("resident", "listener", "address", "channel", "voice", "heard")
        },
        "task": "missing_topic",
        "move": "clarify",
        "alternatives": [
            f"{start} hỏi chuyện gì vậy?",
            "Chuyện gì vậy?",
            f"{start} hỏi gì đó?",
        ],
    }


def choices(world, last):
    if not last or last["reason"] != "listener_needed" or last["status"] != "paused":
        return []
    step = last["plan"][last["cursor"]]
    return resolve(world, step).get("choices", [])

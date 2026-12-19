"""Bounded, in-person dialogue. A preview remains immutable after the fork."""

import re
import unicodedata
from datetime import datetime, time, timedelta, timezone

from fastapi import HTTPException

from ..inference import StreamError
from ..life.engine import Day
from ..life.package import Package
from ..life.state import describe, digest
from ..scene.planner import action, normalize, tokens

# Creator-provided text is display data. Only short words can be spoken by the writer.
LABEL = re.compile(r"[^\W\d_]+(?:[ -][^\W\d_]+){0,5}")
ACTIVITIES = {
    "work": "đang làm việc",
    "meal": "đang ăn cơm",
    "rest": "đang nghỉ chút",
    "study": "đang học",
    "savings": "đang ghi sổ",
    "craft": "đang làm dở chút việc",
}
SENSITIVE = re.compile(
    r"\b(?:lương|nợ|tiền|cọc|bí mật|riêng|phỏng vấn|tình cảm|tại sao|vì sao|lý do)\b"
)


def eligible(person):
    return person["place"] is not None and person["activity"] not in {
        "sleep",
        "walk",
        "waiting",
    }


def make_frame(world, snapshot, command):
    """Materialize only this room, the address pair and usable listener evidence."""
    if (
        world["revision"] != command.expected_revision
        or digest(snapshot) != command.state_hash
    ):
        raise HTTPException(409, "stale_revision")
    return room_frame(world, snapshot, command)


def room_frame(world, snapshot, command):
    """Use the original clock anchor and the occupants at this particular instant."""
    people = snapshot["people"]
    actor, listener = command.actor, command.listener
    if actor == listener or actor not in people or listener not in people:
        raise HTTPException(422, "invalid_pair")
    place = people[actor]["place"]
    room = occupants(people, place)
    if actor not in room or listener not in room:
        raise HTTPException(422, "out_of_range")
    if actor not in people[listener]["ties"] or listener not in people[actor]["ties"]:
        raise HTTPException(422, "missing_address")
    package = Package.model_validate(world["package"])
    context = Day(package, snapshot, world["engine"])
    terms = {
        actor: context.address(actor, listener),
        listener: context.address(listener, actor),
    }
    if any(
        not LABEL.fullmatch(t[k])
        for t in terms.values()
        for k in ("self_term", "address_term")
    ):
        raise HTTPException(422, "invalid_terms")
    p = people[listener]
    tie = p["ties"][actor]
    evidence = {}
    # Source metadata is selected only from the listener's own observations.
    gate = next(
        (
            r
            for r in reversed(p["memory"])
            if r["day"] == command.day
            and r.get("site") == place
            and r["kind"] in {"gate_locked", "gate_report"}
        ),
        None,
    )
    if gate:
        evidence["gate"] = {
            "kind": gate["kind"],
            "number": gate["number"],
            "day": gate["day"],
            "minute": gate["minute"],
        }
    belief = p["belief"]
    if belief:
        src = belief["source"]
        audience = package.audience(place)
        visible = audience != "closed" and all(
            context.people[pid].work == place
            and (audience == "staff" or context.people[pid].manager)
            for pid in room
        )
        if visible and src["due"] == command.day + 1:
            subject = belief["value"]
            label = context.people[subject].name
            if subject == listener:
                label = terms[listener]["self_term"]
            elif subject == actor:
                label = terms[listener]["address_term"]
            if LABEL.fullmatch(label):
                evidence["roster"] = {
                    "name": label,
                    "kind": "board",
                    "number": src["number"],
                    "day": src["day"],
                    "minute": src["minute"],
                }
    clock = datetime.combine(
        package.start_date, time(), tzinfo=timezone(timedelta(hours=7))
    )
    start = clock + timedelta(days=command.day - 1, minutes=command.minute)
    return {
        "actor": actor,
        "listener": listener,
        "place": place,
        "audience": room,
        "start": start.isoformat(),
        "address": terms,
        "evidence": evidence,
        "names": {pid: context.people[pid].name for pid in (actor, listener)},
        "body": appearance(p),
        "participant": appearance(people[actor]),
        "available": p["activity"] != "appointment" and tie["trust"] > tie["friction"],
    }


def appearance(person):
    return {
        "activity": person["activity"],
        "outfit": person["outfit"],
        **describe(person),
    }


def occupants(people, place):
    return sorted(
        pid for pid, p in people.items() if p["place"] == place and eligible(p)
    )


def parse(text):
    result = []
    for kind, raw in tokens(text):
        if kind == "words" and raw:
            result.append({"kind": "say", "body": raw})
        elif (
            kind == "action"
            and re.match(r"^(?:(?:tôi|mình) )?(?:chờ|đợi|đứng đợi) ", normalize(raw))
            and (step := action(raw))
            and step.kind == "wait"
        ):
            result.append({"kind": "wait", "seconds": step.seconds})
        else:
            result.append({"kind": "unsupported", "source": raw})
    if not result or len(result) > 24:
        raise HTTPException(422, "invalid_plan")
    return result


def conflicting_listener(frame, words):
    # A vocative may override the apparent recipient. Never reroute it silently.
    text = normalize(words)
    match = re.match(r"^(?:dạ[, ]+)?([\w -]+?) ơi\b", text)
    if not match:
        return False
    name = normalize(frame["names"][frame["listener"]])
    term = normalize(frame["address"][frame["actor"]]["address_term"])
    return match[1] not in {name, term, f"{term} {name}"}


def choose(frame, state, words):
    text = normalize(words)
    if re.search(r"\b(?:đừng|khỏi|không cần) (?:nói|trả lời|hỏi)", text):
        return "space_requested"
    if not frame["available"]:
        return "occupied"
    if SENSITIVE.search(text):
        return "private"
    if re.fullmatch(
        r"(?:ủa[, ]+)?(?:sao biết|nghe ai nói|ai nói vậy|thấy tận mắt)(?: vậy| hả)?",
        text,
    ):
        return {"gate": "gate_source", "roster": "board_source"}.get(
            state.get("topic"), "unclear"
        )
    if re.search(r"\b(?:hôm qua|hôm kia|tuần trước|ngày mốt)\b", text):
        return "unclear"
    if re.search(r"\b(?:cửa|cổng|mở trễ|mở muộn)\b", text):
        if not re.search(r"\b(?:khóa|khoá|mở trễ|mở muộn|chưa mở)\b", text):
            return "unclear"
        return "gate" if "gate" in frame["evidence"] else "no_evidence"
    if re.search(r"\b(?:ca|trực|đứng thay)\b", text):
        if not re.search(r"\b(?:ngày mai|mai ai|mai đến lượt)\b", text):
            return "unclear"
        return "roster" if "roster" in frame["evidence"] else "no_evidence"
    if re.search(r"\b(?:đang làm gì|làm gì vậy|đang làm chi|đang làm gì đó)\b", text):
        return "activity" if frame["body"]["activity"] in ACTIVITIES else "occupied"
    if re.search(
        r"\b(?:có mệt|mệt không|mệt hông|đói không|đói hông|khỏe không|khỏe hông)\b",
        text,
    ):
        return "condition"
    if re.search(r"\b(?:cảm ơn|cám ơn)\b", text):
        return "acknowledge"
    if re.search(r"\b(?:chào|xin chào)\b", text):
        return "greet"
    return "unclear"


QUIET = {
    "private",
    "unclear",
    "occupied",
    "space_requested",
    "no_evidence",
    "already_spoken",
}


def alternatives(frame, choice):
    terms = frame["address"][frame["listener"]]
    own, other = terms["self_term"], terms["address_term"]
    first = own[0].upper() + own[1:]
    if choice == "greet":
        return [f"Chào {other}.", f"Chào {other} nha."]
    if choice == "acknowledge":
        return ["Có gì đâu.", "Có gì đâu mà."]
    if choice == "activity":
        activity = ACTIVITIES[frame["body"]["activity"]]
        return [f"{first} {activity} nè.", f"{first} {activity}."]
    if choice == "condition":
        status = {"Mệt": "hơi mệt", "Đói": "hơi đói", "Bình thường": "vẫn ổn"}[
            frame["body"]["condition"]
        ]
        return [f"{first} {status}.", f"{first} {status} nè."]
    if choice in {"gate", "gate_source"}:
        direct = frame["evidence"]["gate"]["kind"] == "gate_locked"
        if choice == "gate_source":
            return (
                [f"{first} thấy tận mắt.", f"Lúc đó {own} có mặt mà."]
                if direct
                else [f"{first} nghe kể lại thôi.", "Nghe người ta kể lại thôi."]
            )
        return (
            [f"Lúc {own} tới, cửa còn khóa.", f"Hồi {own} tới thì cửa vẫn khóa."]
            if direct
            else [
                f"{first} nghe nói lúc đầu cửa còn khóa.",
                "Nghe kể lúc đầu cửa chưa mở.",
            ]
        )
    if choice == "roster":
        name = frame["evidence"]["roster"]["name"]
        return [
            f"Theo lịch thì ngày mai tới lượt {name}.",
            f"Trên lịch ghi ngày mai tới lượt {name}.",
        ]
    if choice == "board_source":
        return [f"{first} coi trên lịch.", f"{first} thấy trên bảng phân ca."]
    raise ValueError("Unsupported choice")


def utterance(frame, speaker, words, at):
    participant = frame["actor"]
    other = frame["listener"] if speaker == participant else participant
    terms = frame["address"][speaker] if speaker != participant else {}
    return {
        "actor": speaker,
        "target": other,
        "words": words,
        "at": at,
        "place": frame["place"],
        "self_term": terms.get("self_term"),
        "address_term": terms.get("address_term"),
    }


def packet(frame, bid):
    who = frame["listener"]
    topic = {"board_source": "roster", "gate_source": "gate"}.get(
        bid["choice"], bid["choice"]
    )
    return {
        "speaker": frame["names"][who],
        "to": frame["names"][frame["actor"]],
        "channel": "speech",
        "time": (
            datetime.fromisoformat(frame["start"]) + timedelta(seconds=bid["due"])
        ).isoformat(),
        "state": {**frame["body"], "place": frame["place"]},
        **frame["address"][who],
        "observed": bid["cue"],
        "intent": bid["choice"],
        **(
            {"evidence": frame["evidence"][topic]} if topic in frame["evidence"] else {}
        ),
        "lines": alternatives(frame, bid["choice"]),
    }


def expire_context(state, at):
    if at - state.get("last_at", 0) > 60:
        state.pop("topic", None)
        state.pop("last", None)


def advance(frame, state, step, writer, *, changes=None):
    """Run one step on a private state copy. No database connection during inference."""
    at = state["elapsed"]
    if step["kind"] == "unsupported":
        return {"status": "blocked", "reason": "unsupported", "elapsed": at}
    if step["kind"] == "say":
        text = step["body"]
        if conflicting_listener(frame, text):
            return {"status": "blocked", "reason": "check_listener", "elapsed": at}
        event = utterance(frame, frame["actor"], text, at)
        expire_context(state, at)
        choice = choose(frame, state, text)
        superseded = state.pop("pending", None) is not None
        if state.get("last") == choice and not re.search(
            r"\b(?:nói lại|nhắc lại)\b", normalize(text)
        ):
            choice = "already_spoken"
        if choice in QUIET:
            state.pop("topic", None)
            return {
                "status": "quiet",
                "elapsed": at,
                "speech": event,
                "audience": frame["audience"],
                "decision": choice,
                "superseded": superseded,
            }
        state["pending"] = {"cue": text, "choice": choice, "due": at + 2}
        return {
            "status": "scheduled",
            "elapsed": at,
            "speech": event,
            "audience": frame["audience"],
            "decision": choice,
            "due": at + 2,
            "superseded": superseded,
        }
    end = at + step["seconds"]
    if changes is None and end // 60 != at // 60:
        raise ValueError("missing_wait_projection")
    presence = []
    result = {"status": "wait"}
    for change in changes or ():
        # Changes at exactly the due instant take precedence over speech.
        if (bid := state.get("pending")) and bid["due"] < change.at:
            result = publish(frame, state, writer)
        previous = frame
        frame = change.frame
        state["current"] = frame
        before, after = set(previous["audience"]), set(frame["audience"])
        if before != after:
            presence.append(
                {
                    "at": change.at,
                    "joined": sorted(after - before),
                    "left": sorted(before - after),
                }
            )
        if change.branch is not None:
            state["branch"] = change.branch
            state.pop("meal", None)
        if change.stop:
            end = change.at - int(change.stop in {"actor_required", "day_end"})
            state["ended"] = change.stop
            result["unspent"] = at + step["seconds"] - end
            if state.pop("pending", None):
                result["superseded"] = True
            break
        # New information permits an updated answer. A source from the old
        # observation must never become the source of the new one.
        topic = state.get("topic")
        if topic and (
            previous["evidence"].get(topic) != frame["evidence"].get(topic)
            or (
                topic in {"activity", "condition"} and previous["body"] != frame["body"]
            )
        ):
            state.pop("topic")
            state.pop("last", None)
        if change.branch and change.branch["question"]:
            end = change.at
            break
    if (bid := state.get("pending")) and bid["due"] <= end:
        result = publish(frame, state, writer)
    if state.get("branch", {}).get("question"):
        result["unspent"] = at + step["seconds"] - end
    state["elapsed"] = end
    # A pending follow-up was linked at the cue. An intermediate wait cannot
    # expire that link. Delivery still rechecks the room and the evidence.
    if "pending" not in state:
        expire_context(state, end)
    return {**result, "elapsed": end, "presence": presence}


def publish(frame, state, writer):
    bid = state.pop("pending")
    decision = choose(frame, state, bid["cue"])
    state.pop("topic", None)
    if decision != bid["choice"] or decision in QUIET:
        return {
            "status": "quiet",
            "decision": decision,
            "due": bid["due"],
            "superseded": True,
        }
    choice = bid["choice"]
    payload = packet(frame, bid)
    meta = {"packet": payload}
    outcome = {"writer": meta, "decision": choice, "due": bid["due"]}
    try:
        draft, metrics = writer(payload)
    except StreamError as error:
        return {**outcome, "status": "failed", "reason": str(error)}
    meta.update(metrics)
    allowed = alternatives(frame, choice)
    line = unicodedata.normalize("NFC", draft).strip()
    if line not in allowed:
        meta.update(source="approved_line", rejected="invalid_line")
        line = allowed[0]
    else:
        meta["source"] = "local_model"
    if line not in alternatives(frame, choice):
        raise ValueError("Invalid fallback")
    state.update(last=choice, topic=choice, last_at=bid["due"])
    return {
        **outcome,
        "status": "spoken",
        "audience": frame["audience"],
        "speech": utterance(frame, frame["listener"], line, bid["due"]),
    }

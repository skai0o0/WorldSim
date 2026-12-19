"""Process the due portion of the local scene's queue. No wall-clock reads."""

from ..inference import StreamError
from . import calls
from .contracts import Evidence, Reaction
from .dialogue import spoken
from .loans import record_loan
from .reactions import PRIVATE, consider, order, queue_reaction
from .seed import COUNTER, HUY, MAI, SAU, VY, words
from .writer import approved_line, check_line, prepare_writer, validate_line


def at_counter(state):
    return [
        pid
        for pid, resident in state["residents"].items()
        if resident["zone"] in COUNTER
    ]


def show_inbox(state, events):
    if state["phone"] and state.get("powered", True) and not calls.connected(state):
        for body in state.pop("inbox", []):
            state["private_thread"] = True
            events.append(([VY], words("message", state["elapsed"], MAI, VY, body)))


def perform(state, item, events, history, writer):
    now = state["elapsed"]
    reaction = Reaction.model_validate(item["reaction"])
    actor, listener = reaction.actor, reaction.target
    person = state["residents"][actor]
    choice = reaction.choice
    history.append(reaction)
    reaction.resolved_at = now
    room = at_counter(state)
    voice = reaction.cue.kind == "call_speech"
    if voice:
        if not calls.connected(state):
            reaction.status, reaction.outcome = "cancelled", "disconnected"
            return
        if (
            choice != "check_audio"
            and state["call_mode"] == "speaker"
            and calls.nearby(state)
        ):
            # Publication check only. No information about Vy's audience enters Mai's packet.
            reaction.status, reaction.outcome = "cancelled", "speaker_privacy"
            return
    elif actor == MAI and calls.connected(state):
        reaction.status, reaction.outcome = "cancelled", "on_call"
        return
    if choice not in PRIVATE and (actor not in room or listener not in room):
        reaction.status, reaction.outcome = "cancelled", "out_of_range"
        return
    if now > reaction.cue.elapsed + 12:
        reaction.status, reaction.outcome = "cancelled", "expired"
        return
    if choice == "resume_packing" and person["activity"] != "Xếp hộp cơm":
        reaction.status, reaction.outcome = "cancelled", "activity_changed"
        return
    if choice == "nod":
        events.append(
            (
                room,
                Evidence(
                    kind="nod",
                    actor=actor,
                    target=listener,
                    zone=person["zone"],
                    elapsed=now,
                ),
            )
        )
        person["gaze"] = state["residents"][listener]["name"]
        reaction.status, reaction.outcome = "done", "nod"
        return
    if choice not in PRIVATE and state.get("floor_until", 0) > now:
        reaction.due = state["floor_until"]
        reaction.resolved_at = None
        reaction.outcome = "yield"
        queue_reaction(state, reaction)
        return

    reaction.writer = prepare_writer(person, choice, reaction.cue, now)
    if not (body := write_line(reaction, writer)):
        return
    spoken(state["follow_up"][actor], reaction, now)
    if voice:
        reaction.outcome = "call_speech"
        cue = calls.audio(state, events, actor, body)
        if choice == "offer_today":
            record_loan(state, cue, offered=True)
        return
    if choice in PRIVATE:
        reaction.outcome = "sent"
        person.update(
            activity="Vừa nhắn cho Vy", gaze="Màn hình", hands="Cầm điện thoại"
        )
        sent = words("sent", now, MAI, VY, body)
        if choice == "offer_today":
            record_loan(state, sent, offered=True)
        events.append(([MAI], sent))
        state["pending"].append({"kind": "inbound", "at": now + 1, "body": body})
        return
    reaction.outcome = "speech"
    state["floor_until"] = now + 3
    person["gaze"] = "Chồng hộp" if choice == "resume_packing" else "Vy"
    cue = words("speech", now, actor, listener, body, person["zone"])
    if state.get("variant") == "blender" and actor == SAU and 1 <= now <= 4:
        room = [p for p in room if p != VY]
        reaction.outcome = "masked"
        events.append(([VY], Evidence(kind="noise", actor=VY, elapsed=now)))
    if VY in room:
        state["last_listener"] = actor
    # Only an uninterrupted, audible question can anchor a short reply.
    for observer in room:
        if observer != actor or VY not in room:
            state["follow_up"].get(observer, {}).pop("recent_reply", None)
    events.append((room, cue))
    if actor == SAU and choice == "handoff":
        consider(state, room, cue, history, handoff=True)
    if choice == "call_back" and listener in room:
        return actor


def write_line(reaction, writer):
    """Validate a complete local draft before distributing any part of it."""
    choice = reaction.choice
    payload = reaction.writer["packet"]
    try:
        if writer is None:
            raise StreamError("local_unavailable")
        draft, metrics = writer(payload)
    except StreamError as error:
        reaction.writer.update(error.metrics)
        reaction.status, reaction.outcome = "failed", str(error)
        return
    reaction.writer.update(metrics)
    body, rejection = check_line(choice, draft, reaction.cue.words)
    if body:
        reaction.writer.update(source="local_model", selected=body in payload["lines"])
    else:
        reaction.writer.update(
            source="approved_line", rejected="invalid_line", rejection_reason=rejection
        )
        fallback = approved_line(choice, reaction.cue.words)
        body = validate_line(choice, fallback, reaction.cue.words)
    if not body:
        reaction.status, reaction.outcome = "failed", "invalid_line"
        return
    reaction.words = body
    reaction.status = "done"
    return body


def advance(state, step, events, history, writer):
    """Return early only if an explicit participant condition is actually perceived."""
    end = state["elapsed"] + step.seconds
    queue = state["pending"]
    mai = state["residents"][MAI]
    while queue:
        queue.sort(key=order)
        if queue[0]["at"] > end:
            break
        item = queue.pop(0)
        state["elapsed"] = now = item["at"]
        if item["kind"] == "power_loss":
            state["powered"] = False
            if calls.connected(state):
                calls.end_call(state, events, history, lost=True)
            if state["phone"]:
                events.append(
                    ([VY], Evidence(kind="power_loss", actor=VY, elapsed=now))
                )
                state["residents"][VY].update(
                    activity="Điện thoại đã tắt", gaze="Màn hình tắt"
                )
            if step.kind in {"draft", "send", "dial"}:
                return "power_loss"
        elif item["kind"] == "entry":
            state["residents"][HUY].update(
                zone="counter_staff", activity="Xếp hộp cơm", gaze="Chồng hộp"
            )
            room = at_counter(state)
            if state.get("variant") == "obscured_entry":
                room = [p for p in room if p != VY]
            events.append(
                (
                    room,
                    Evidence(kind="move", actor=HUY, zone="counter_staff", elapsed=now),
                )
            )
            if step.stop_if_seen == HUY and VY in room:
                return "speech_paused"
        elif item["kind"] == "available":
            state.pop("unavailable", None)
            mai.update(
                activity="Xem điện thoại",
                hands="Cầm điện thoại",
                gaze="Màn hình",
                posture="Ngồi",
            )
            for missed in state.pop("missed", []):
                events.append(
                    (
                        [MAI],
                        Evidence(
                            kind="missed",
                            actor=VY,
                            target=MAI,
                            elapsed=now,
                            duration=now - missed,
                        ),
                    )
                )
            calls.release_inbox(state)
        elif item["kind"] == "alert":
            if state.get("unavailable") or calls.connected(state):
                continue
            mai["activity"] = "Có thông báo trên điện thoại"
            events.append(([MAI], Evidence(kind="alert", actor=MAI, elapsed=now)))
        elif item["kind"] == "read":
            if state.get("unavailable") or calls.connected(state):
                state.setdefault("deferred_reads", []).append(item)
                continue
            mai.update(
                activity="Xem điện thoại", hands="Cầm điện thoại", gaze="Màn hình"
            )
            cue = words("read", now, VY, MAI, item["body"])
            cue.sent_at = item.get("sent_at")
            events.append(([MAI], cue))
            consider(state, [MAI], cue, history)
        elif item["kind"] == "inbound":
            state.setdefault("inbox", []).append(item["body"])
            if not state["phone"] and state.get("powered", True):
                events.append(([VY], Evidence(kind="alert", actor=VY, elapsed=now)))
            show_inbox(state, events)
        elif item["kind"] == "reaction":
            speaker = perform(state, item, events, history, writer)
            if speaker and speaker == step.stop_if_called_by:
                return "typing_paused"
        else:
            raise ValueError("Unknown scheduled event")
    state["elapsed"] = end
    return False

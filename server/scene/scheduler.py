"""Process the due portion of the local scene's queue. No wall-clock reads."""

from ..inference import StreamError
from .contracts import Evidence, Reaction
from .reactions import PRIVATE, consider, order, queue_reaction
from .seed import COUNTER, HUY, MAI, SAU, VY, words
from .writer import approved_line, packet, validate_line


def at_counter(state):
    return [
        pid
        for pid, resident in state["residents"].items()
        if resident["zone"] in COUNTER
    ]


def show_inbox(state, events):
    if state["phone"] and state.get("powered", True):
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
    if choice not in PRIVATE and (actor not in room or listener not in room):
        reaction.status, reaction.outcome = "cancelled", "out_of_range"
        return
    if now > reaction.cue.elapsed + 12:
        reaction.status, reaction.outcome = "cancelled", "expired"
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

    payload = packet(person, choice, reaction.cue, now)
    reaction.writer = {"packet": payload}
    try:
        if writer is None:
            raise StreamError("local_unavailable")
        draft, metrics = writer(payload)
    except StreamError as error:
        reaction.status, reaction.outcome = "failed", str(error)
        return
    reaction.writer.update(metrics)
    body = validate_line(choice, draft)
    if body:
        reaction.writer["source"] = "local_model"
    else:
        # A completed but unsafe draft is discarded. Never retry the model or
        # turn a transport failure into a resident action.
        reaction.writer.update(source="approved_line", rejected="invalid_line")
        body = validate_line(choice, approved_line(choice))
    if not body:
        reaction.status, reaction.outcome = "failed", "invalid_line"
        return
    reaction.words = body
    reaction.status = "done"
    state["follow_up"][actor][choice] = True
    if choice in PRIVATE:
        reaction.outcome = "sent"
        person.update(
            activity="Vừa nhắn cho Vy", gaze="Màn hình", hands="Cầm điện thoại"
        )
        events.append(([MAI], words("sent", now, MAI, VY, body)))
        state["pending"].append({"kind": "inbound", "at": now + 1, "body": body})
        return
    reaction.outcome = "speech"
    state["floor_until"] = now + 3
    person["gaze"] = "Vy"
    cue = words("speech", now, actor, listener, body, person["zone"])
    if state.get("variant") == "blender" and actor == SAU and 1 <= now <= 4:
        room = [p for p in room if p != VY]
        reaction.outcome = "masked"
        events.append(([VY], Evidence(kind="noise", actor=VY, elapsed=now)))
    if VY in room:
        state["last_listener"] = actor
    events.append((room, cue))
    if actor == SAU and choice == "handoff":
        consider(state, room, cue, history, handoff=True)
    if choice == "call_back" and listener in room:
        return actor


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
            if state["phone"]:
                events.append(
                    ([VY], Evidence(kind="power_loss", actor=VY, elapsed=now))
                )
            if step.kind == "send":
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
        elif item["kind"] == "alert":
            mai["activity"] = "Có thông báo trên điện thoại"
            events.append(([MAI], Evidence(kind="alert", actor=MAI, elapsed=now)))
        elif item["kind"] == "read":
            mai.update(
                activity="Xem điện thoại", hands="Cầm điện thoại", gaze="Màn hình"
            )
            cue = words("read", now, VY, MAI, item["body"])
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

"""Project a bounded wait from the frozen day without borrowing the participant's actions."""

from dataclasses import dataclass
from itertools import groupby

from fastapi import HTTPException

from ..life.api import checked_journal, checkpoint, get_world
from ..life.state import digest, reduce_event, replay
from .contracts import StartEncounter
from .dialogue import appearance, occupants, room_frame


@dataclass(frozen=True)
class Change:
    at: int
    frame: dict
    stop: str | None = None


def requires_choice(event, actor):
    # Board observations, payment for completed work and incoming phone signals are passive.
    # Any unfamiliar event initiated by this role needs fresh player input.
    if event["actor"] == actor and event["kind"] not in {
        "roster",
        "corrected",
        "wages",
        "alert",
        "deliver",
    }:
        return True
    fields = event["changes"].get(actor, {})
    return bool({"place", "destination", "outfit", "activity"} & fields.keys())


def changes_during_wait(conn, user, row, step):
    elapsed = row["state"]["elapsed"]
    if step["kind"] != "wait" or elapsed // 60 == (elapsed + step["seconds"]) // 60:
        return []
    world = get_world(conn, user, row["world_id"])
    origin = StartEncounter.model_validate(row["origin"])
    if origin.expected_revision > world["revision"]:
        raise HTTPException(409, "stale_revision")
    previous = checkpoint(conn, row["world_id"], origin.day - 1)
    journal = checked_journal(conn, row["world_id"], origin.day)
    events = journal["events"]
    state = replay(previous, events, origin.minute)
    if digest(state) != origin.state_hash:
        raise HTTPException(409, "corrupt_checkpoint")
    frame = row["state"].get("current", row["frame"])
    return project(
        world, origin, state, frame, events, elapsed, elapsed + step["seconds"]
    )


def project(world, origin, state, frame, events, elapsed, end):
    """Only a speech-relevant change or a stop can leave the projection."""
    result = []
    start_minute = origin.minute + elapsed // 60
    last_minute = origin.minute + end // 60
    later = (e for e in events if origin.minute < e["minute"] <= last_minute)
    for minute, group in groupby(later, key=lambda e: e["minute"]):
        batch = list(group)
        at = (minute - origin.minute) * 60
        if minute > start_minute:
            if minute >= 1440:
                return [*result, Change(at, frame, "day_end")]
            if any(requires_choice(e, origin.actor) for e in batch):
                return [*result, Change(at, frame, "actor_required")]
        for event in batch:
            reduce_event(state, event)
        if minute <= start_minute:
            continue
        here = occupants(state["people"], frame["place"])
        if origin.listener not in here:
            final = {
                **frame,
                "audience": here,
                "participant": appearance(state["people"][origin.actor]),
            }
            return [*result, Change(at, final, "listener_left")]
        try:
            new = room_frame(world, state, origin)
        except HTTPException as exc:
            if exc.detail != "invalid_terms":
                raise
            return [*result, Change(at, {**frame, "audience": here}, "invalid_terms")]
        if new != frame:
            result.append(Change(at, new))
            frame = new
    return result

"""Project a bounded wait from the frozen day without borrowing the participant's actions."""

from dataclasses import dataclass
from itertools import groupby

from fastapi import HTTPException

from ..life.api import checked_journal, checkpoint, get_world
from ..life.state import digest, reduce_event, replay
from .contracts import StartEncounter
from .dialogue import appearance, occupants, room_frame
from .meals import LUNCH, MEAL_EVENTS, branch_day, first_order


@dataclass(frozen=True)
class Change:
    at: int
    frame: dict
    stop: str | None = None
    meal: dict | None = None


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


def checked_source(conn, user, row):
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
    return world, previous, events, origin, state


def changes_during_wait(conn, user, row, step):
    elapsed = row["state"]["elapsed"]
    if step["kind"] != "wait" or elapsed // 60 == (elapsed + step["seconds"]) // 60:
        return []
    world, previous, events, origin, state = checked_source(conn, user, row)
    meal = row["state"].get("meal")
    if meal:
        end = min(1440, origin.minute + (elapsed + step["seconds"]) // 60)
        day = branch_day(world, previous, events, origin.actor, meal, end)
        if day.question:
            raise HTTPException(409, "choice_required")
        events = day.events
    frame = row["state"].get("current", row["frame"])
    return project(
        world,
        origin,
        state,
        frame,
        events,
        elapsed,
        elapsed + step["seconds"],
        meal is not None,
    )


def project(world, origin, state, frame, events, elapsed, end, decided=False):
    """Only a speech-relevant change or a stop can leave the projection."""
    result = []
    start_minute = origin.minute + elapsed // 60
    last_minute = origin.minute + end // 60
    later = (e for e in events if origin.minute < e["minute"] <= last_minute)
    for minute, group in groupby(later, key=lambda e: e["minute"]):
        batch = list(group)
        order = None
        at = (minute - origin.minute) * 60
        if minute > start_minute:
            if minute >= 1440:
                return [*result, Change(at, frame, "day_end")]
            # Collect the participant's order before settling any of the diners.
            if minute == LUNCH and any(
                e["actor"] == origin.actor and e["kind"] in {"buy", "no_meal"}
                for e in batch
            ):
                order = next(i for i, e in enumerate(batch) if e["kind"] in MEAL_EVENTS)
                first = batch[order]["seq"] - 1
                batch = batch[:order]
            if any(
                requires_choice(e, origin.actor)
                for e in batch
                if not (decided and minute == LUNCH + 15 and e["kind"] == "resume")
            ):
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
        if order is not None:
            return [
                *result,
                Change(at, new, meal=first_order(world, state, origin.actor, first)),
            ]
        if new != frame:
            result.append(Change(at, new))
            frame = new
    return result

"""Project a bounded wait from the frozen day without borrowing the participant's actions."""

from collections import defaultdict
from dataclasses import dataclass, replace

from fastapi import HTTPException

from ..life.api import checked_journal, checkpoint, get_world
from ..life.state import digest, reduce_event, replay
from .contracts import StartEncounter
from .decisions import LUNCH, branch_day, ledger, snapshot
from .dialogue import appearance, occupants, room_frame


@dataclass(frozen=True)
class Change:
    at: int
    frame: dict
    stop: str | None = None
    branch: dict | None = None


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
    saved = ledger(row["state"])
    end = origin.minute + (elapsed + step["seconds"]) // 60
    start = origin.minute + elapsed // 60
    frame = row["state"].get("current", row["frame"])
    exchange = world["package"].get("exchange")
    shift_day = exchange and origin.day == exchange["day"] - 1 and end >= 720
    if not saved and not shift_day and not start < LUNCH <= end:
        return project(world, origin, state, frame, events, start, end)

    day = branch_day(world, previous, events, origin, saved, min(end, 1439))
    changes = project(world, origin, state, frame, day.events, start, end, day)
    index = saved.get("index", sum(e["minute"] <= start for e in events))
    # A stop earlier in this wait must never expose a later question or receipt.
    if changes and changes[-1].stop:
        stop = changes[-1]
        cutoff = (
            origin.minute
            + stop.at // 60
            - int(stop.stop in {"actor_required", "day_end"})
        )
        day.events = [e for e in day.events if e["minute"] <= cutoff]
        day.question = None
        day.order = None
    if not changes:
        changes.append(Change((end - origin.minute) * 60, frame))
    changes[-1] = replace(changes[-1], branch=snapshot(day, saved, index))
    return changes


def project(world, origin, state, frame, events, start_minute, last_minute, day=None):
    """Only a speech-relevant change or a stop can leave the projection."""
    result = []
    groups = defaultdict(list)
    for event in events:
        if origin.minute < event["minute"] <= last_minute:
            groups[event["minute"]].append(event)
    question_at = day.minute if day and day.question else None
    if question_at is not None:
        groups.setdefault(question_at, [])
    elif last_minute >= 1440:
        groups.setdefault(1440, [])
    for minute, batch in sorted(groups.items()):
        at = (minute - origin.minute) * 60
        if minute > start_minute:
            if minute >= 1440:
                return [*result, Change(at, frame, "day_end")]
            if any(
                requires_choice(e, origin.actor)
                for e in batch
                if not (
                    day
                    and (
                        e["seq"] in day.authorized
                        or (
                            day.order and minute == LUNCH + 15 and e["kind"] == "resume"
                        )
                    )
                )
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
        if new != frame or minute == question_at:
            result.append(Change(at, new))
            frame = new
    return result

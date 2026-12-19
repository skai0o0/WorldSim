"""A short conversation inside one scheduled decision, with a separate speech clock."""

from fastapi import HTTPException

from ..life.state import digest, reduce_event
from .decisions import ledger
from .dialogue import advance, eligible, occupants, parse, room_frame
from .schedule import CLOSE


def location(saved):
    view = saved["view"]
    return {
        "day": view["day"],
        "minute": view["minute"],
        "index": len(saved["commands"]),
    }


def restore_pause(row, source):
    """Use the committed partial minute, even if the parent contains a later day."""
    world, _, events, origin, snapshot = source
    state = row["state"]
    saved = state["schedule"]
    branch = ledger(state)
    last = origin.minute + state["elapsed"] // 60
    meeting = events[: branch["index"]] + branch["events"] if branch else events
    for event in meeting:
        if origin.minute < event["minute"] <= last:
            reduce_event(snapshot, event)
    for event in saved["events"]:
        reduce_event(snapshot, event)
    view = saved["view"]
    if snapshot["day"] != view["day"] or (
        "state_hash" in saved and digest(snapshot) != saved["state_hash"]
    ):
        raise HTTPException(409, "decision_changed")
    return (
        world,
        snapshot,
        origin.model_copy(update={"day": view["day"], "minute": view["minute"]}),
    )


def contact_list(saved, restored):
    world, snapshot, current = restored
    people = snapshot["people"]
    person = people[current.actor]
    if (
        not saved["view"]["question"]
        or not eligible(person)
        or (current.minute >= CLOSE and current.day > saved["commands"][0]["day"])
    ):
        return {"contacts": {}, "audience": []}
    room = occupants(people, person["place"])
    contacts = {}
    for listener in room:
        if (
            listener not in person["ties"]
            or current.actor not in people[listener]["ties"]
        ):
            continue
        try:
            frame = room_frame(
                world, snapshot, current.model_copy(update={"listener": listener})
            )
        except HTTPException as exc:
            if exc.detail != "invalid_terms":
                raise
            continue
        contacts[listener] = frame["address"]
    return {"contacts": contacts, "audience": room}


def current_frame(row, source, listener):
    saved = row["state"]["schedule"]
    restored = restore_pause(row, source)
    world, snapshot, current = restored
    if listener not in contact_list(saved, restored)["contacts"]:
        raise HTTPException(422, "out_of_range")
    return room_frame(
        world,
        snapshot,
        current.model_copy(update={"listener": listener}),
        heard=saved.get("reports", {}).get(listener, {}),
    )


def plan_speech(row, source, cmd):
    if not (saved := row["state"].get("schedule")):
        raise HTTPException(409, "schedule_unavailable")
    current_frame(row, source, cmd.listener)
    talk = saved.get("talk", {})
    if talk.get("pending") and cmd.listener != talk["listener"]:
        raise HTTPException(409, "reply_pending")
    steps = parse(cmd.text)
    steps[0]["pause"] = {**location(saved), "listener": cmd.listener}
    return steps


def remember_attendance(saved, frame, result):
    """Keep a bystander's report of a published statement, never the witness's receipt."""
    topic = result.get("decision")
    if result["status"] != "spoken" or topic not in {"arrival", "checkout"}:
        return
    speech = result["speech"]
    for observer in result["audience"]:
        if observer in (speech["actor"], speech["target"]):
            continue
        reports = saved.setdefault("reports", {}).setdefault(observer, {})
        reports[topic] = {
            "speaker": speech["actor"],
            "target": speech["target"],
            "place": frame["place"],
            "audience": result["audience"],
            "day": saved["view"]["day"],
            "minute": saved["view"]["minute"],
            "second": speech["at"],
            "seen": frame["evidence"][topic]["kind"] != "cover_missing",
        }


def speak(saved, frame, pause, step, writer):
    if pause != {**location(saved), "listener": frame["listener"]}:
        raise HTTPException(409, "stale_revision")
    at = saved["view"].get("second", 0)
    talk = saved.get("talk", {})
    if talk.get("listener") != frame["listener"]:
        talk = {"listener": frame["listener"], "elapsed": at}
    if talk["elapsed"] != at:
        raise HTTPException(409, "decision_changed")
    if (step["kind"] == "say" and at + 2 >= 60) or (
        step["kind"] == "wait" and at + step["seconds"] >= 60
    ):
        return {"status": "blocked", "reason": "pause_limit", "elapsed": at}
    result = advance(frame, talk, step, writer)
    if result["status"] != "blocked":
        remember_attendance(saved, frame, result)
        saved["talk"] = talk
        saved["view"]["second"] = talk["elapsed"]
    return result

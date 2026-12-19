"""Owner-bound conversation forks. All writes use the participant's registered session."""

from copy import deepcopy
from datetime import datetime, timedelta
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request
from psycopg.types.json import Jsonb

from ..life.api import get_world, restore
from ..scene.contracts import SceneCommand
from ..scene.writer import LocalWriter
from ..sessions import require
from ..store import one, run
from .contracts import (
    Choice,
    Encounter,
    EncounterRef,
    MealObservation,
    ScheduleCommand,
    ScheduleLine,
    ScheduleRecord,
    ScheduleSpeech,
    ShiftObservation,
    Spoken,
    StartEncounter,
)
from .decisions import (
    ACTIONS,
    bind_plan,
    choices,
    decide,
    ledger,
)
from .decisions import observations as meal_observations
from .dialogue import advance, make_frame
from .pause import contact_list, current_frame, plan_speech, restore_pause, speak
from .schedule import advance_schedule, available, records, schedule_view
from .shifts import observations as shift_observations
from .timeline import changes_during_wait, checked_source


def branch(conn, user, eid, *, lock=False):
    require(conn, user, writing=lock)
    return one(
        conn,
        "SELECT * FROM encounters WHERE id=:eid AND owner=:owner"
        + (" FOR UPDATE" if lock else ""),
        eid=eid,
        owner=user,
    )


def summary(row):
    origin = row["origin"]
    schedule = row["state"].get("schedule", {}).get("view", {})
    return {
        "id": row["id"],
        "world_id": row["world_id"],
        "created_at": row["created_at"],
        "actor": origin["actor"],
        "listener": origin["listener"],
        "day": origin["day"],
        "minute": origin["minute"],
        "revision": row["revision"],
        "elapsed": row["state"]["elapsed"],
        "schedule_day": schedule.get("day"),
        "schedule_minute": schedule.get("minute"),
        "schedule_second": schedule.get("second"),
    }


def view(conn, user, eid):
    row = branch(conn, user, eid)
    turns = (
        run(
            conn,
            """SELECT id,command,plan,cursor,status,reason,steps FROM encounter_turns
        WHERE encounter_id=:eid ORDER BY created_at,id""",
            eid=eid,
        )
        .mappings()
        .all()
    )
    frame = row["state"].get("current", row["frame"])
    origin = row["origin"]
    room_turns, pause_turns = [], []
    for stored in turns:
        turn = dict(stored)
        pause = turn["plan"][0].pop("pause", None)
        if pause:
            turn["pause"] = pause
            pause_turns.append(turn)
        else:
            room_turns.append(turn)
        for step in turn["steps"]:
            if not pause and "speech" in step:
                step.setdefault("audience", row["frame"]["audience"])
    contacts = {}
    if schedule := row["state"].get("schedule"):
        contacts = contact_list(
            schedule, restore_pause(row, checked_source(conn, user, row))
        )
    saved = ledger(row["state"])
    question = saved.get("question") or {}
    options = choices(row["state"])
    return Encounter(
        **summary(row),
        cards={
            frame[role]: frame[key]
            for role, key in (("actor", "participant"), ("listener", "body"))
            if key in frame and frame[role] in frame["audience"]
        },
        place=frame["place"],
        audience=frame["audience"],
        address=frame["address"],
        state_hash=origin["state_hash"],
        source_revision=origin["expected_revision"],
        clock=datetime.fromisoformat(frame["start"])
        + timedelta(seconds=row["state"]["elapsed"]),
        due=(row["state"].get("pending") or {}).get("due"),
        ended=row["state"].get("ended"),
        choice=Choice(
            kind=question.get("kind", "continuation"),
            other=question.get("other"),
            commands={key: f"*{ACTIONS[key]}*" for key in options},
            price=saved.get("price") if question.get("kind") == "order" else None,
            due=question.get("due"),
            worker=question.get("worker"),
            reason=question.get("reason"),
        )
        if options
        else None,
        remainder=row["state"].get("remainder", []),
        meal_cash=saved.get("cash"),
        can_continue=available(row)
        and not any(t["status"] == "running" for t in turns),
        schedule=schedule_view(row["state"], origin["actor"], contacts, pause_turns),
        turns=room_turns,
    )


def create(conn, user, wid, cmd):
    world = get_world(conn, user, wid, lock=True)
    origin = cmd.model_dump(mode="json")
    prior = run(
        conn,
        "SELECT world_id,origin FROM encounters WHERE id=:eid AND owner=:owner",
        eid=cmd.id,
        owner=user,
    ).first()
    if prior:
        if prior.world_id != wid or prior.origin != origin:
            raise HTTPException(409, "key_reused")
        return view(conn, user, cmd.id)
    if world["revision"] != cmd.expected_revision:
        raise HTTPException(409, "stale_revision")
    state, _, _ = restore(conn, world, cmd.day, cmd.minute)
    frame = make_frame(world, state, cmd)
    created = run(
        conn,
        """INSERT INTO encounters(id,world_id,owner,origin,frame,state)
        VALUES(:eid,:wid,:owner,:origin,:frame,:state) ON CONFLICT(id) DO NOTHING RETURNING id""",
        eid=cmd.id,
        wid=wid,
        owner=user,
        origin=Jsonb(origin),
        frame=Jsonb(frame),
        state=Jsonb({"elapsed": 0}),
    ).first()
    if not created:
        raise HTTPException(409, "key_reused")
    return view(conn, user, cmd.id)


def reserve(conn, user, eid, cmd):
    row = branch(conn, user, eid, lock=True)
    listener = getattr(cmd, "listener", None)
    prior = run(
        conn,
        """SELECT command,base_revision,plan FROM encounter_turns
        WHERE encounter_id=:eid AND id=:tid""",
        eid=eid,
        tid=cmd.id,
    ).first()
    if prior:
        if (
            prior.command,
            prior.base_revision,
            prior.plan[0].get("pause", {}).get("listener"),
        ) != (cmd.text, cmd.expected_revision, listener):
            raise HTTPException(409, "key_reused")
        return False
    if row["revision"] != cmd.expected_revision:
        raise HTTPException(409, "stale_revision")
    if row["state"].get("ended") and listener is None:
        raise HTTPException(409, "encounter_ended")
    if run(
        conn,
        "SELECT 1 FROM encounter_turns WHERE encounter_id=:eid AND status='running'",
        eid=eid,
    ).first():
        raise HTTPException(409, "turn_active")
    if listener is not None:
        if any(
            c["id"] == str(cmd.id)
            for c in row["state"].get("schedule", {}).get("commands", [])
        ):
            raise HTTPException(409, "key_reused")
        plan = plan_speech(row, checked_source(conn, user, row), cmd)
    else:
        plan = bind_plan(row["state"], cmd.text)
    run(
        conn,
        """INSERT INTO encounter_turns(encounter_id,id,base_revision,command,plan,status)
        VALUES(:eid,:tid,:rev,:cmd,:plan,'running')""",
        eid=eid,
        tid=cmd.id,
        rev=cmd.expected_revision,
        cmd=cmd.text,
        plan=Jsonb(plan),
    )
    return True


def apply_step(engine, user, eid, tid, writer):
    with engine.begin() as conn:
        row = branch(conn, user, eid)
        turn = one(
            conn,
            "SELECT * FROM encounter_turns WHERE encounter_id=:eid AND id=:tid",
            eid=eid,
            tid=tid,
        )
        if turn["status"] != "running":
            return False
        cursor = turn["cursor"]
        revision = turn["base_revision"] + cursor
        if revision != row["revision"]:
            raise HTTPException(409, "stale_revision")
        step = turn["plan"][cursor]
        pause = turn["plan"][0].get("pause")
        if pause:
            frame = current_frame(
                row, checked_source(conn, user, row), pause["listener"]
            )
        elif step["kind"] == "decision":
            world, previous, events, origin, _ = checked_source(conn, user, row)
        else:
            changes = changes_during_wait(conn, user, row, step)
    state = deepcopy(row["state"])
    if pause:
        event = speak(state["schedule"], frame, pause, step, writer)
    elif step["kind"] == "decision":
        event = decide(world, previous, events, origin, state, step["option"])
    else:
        frame = state.get("current", row["frame"])
        event = advance(frame, state, step, writer, changes=changes)
    previous_count = len(ledger(row["state"]).get("events", []))
    added = ledger(state).get("events", [])[previous_count:]
    event["notices"] = list(shift_observations(added, row["origin"]["actor"]))
    blocked = event["status"] == "blocked"
    stopped = None if pause else state.get("ended")
    if not pause and step["kind"] != "decision" and not blocked:
        if ledger(state).get("question"):
            stopped = "choice_required"
        if stopped == "choice_required" or "remainder" in state:
            tail = turn["plan"][cursor + 1 :]
            if event.get("unspent"):
                tail = [{"kind": "wait", "seconds": event["unspent"]}, *tail]
            if tail and not state.get("ended"):
                state["remainder"] = tail
            else:
                state.pop("remainder", None)
    status = (
        "blocked"
        if blocked or stopped
        else "completed"
        if cursor + 1 == len(turn["plan"])
        else "running"
    )
    with engine.begin() as conn:
        current = branch(conn, user, eid, lock=True)
        if (
            current["revision"] != revision
            or current["origin"] != row["origin"]
            or current["frame"] != row["frame"]
            or current["state"] != row["state"]
        ):
            raise HTTPException(409, "stale_revision")
        if (
            pause
            and current_frame(
                current, checked_source(conn, user, current), pause["listener"]
            )
            != frame
        ):
            raise HTTPException(409, "decision_changed")
        if not blocked:
            event["revision"] = revision + 1
            run(
                conn,
                "UPDATE encounters SET revision=revision+1,state=:state WHERE id=:eid",
                state=Jsonb(state),
                eid=eid,
            )
        result = run(
            conn,
            """UPDATE encounter_turns SET status=:status,reason=:reason,
            steps=:steps,cursor=:next WHERE encounter_id=:eid AND id=:tid AND cursor=:cursor
            AND status='running' RETURNING id""",
            eid=eid,
            tid=tid,
            cursor=cursor,
            next=cursor + int(not blocked and not event.get("unspent")),
            status=status,
            reason=event.get("reason") if blocked else stopped,
            steps=Jsonb(turn["steps"] if blocked else [*turn["steps"], event]),
        ).first()
        if not result:
            raise HTTPException(409, "stale_revision")
    return status == "running"


def encounter_router(engine, owner, settings, generator):
    router = APIRouter(prefix="/api", tags=["encounters"])

    def read(user, eid):
        with engine.begin() as conn:
            run(conn, "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
            return view(conn, user, eid)

    @router.post("/worlds/{wid}/encounters", status_code=201)
    def start(wid: UUID, command: StartEncounter, request: Request) -> Encounter:
        with engine.begin() as conn:
            return create(conn, owner(request), wid, command)

    @router.get("/worlds/{wid}/encounters")
    def list_encounters(wid: UUID, request: Request) -> list[EncounterRef]:
        user = owner(request)
        with engine.begin() as conn:
            get_world(conn, user, wid)
            rows = run(
                conn,
                """SELECT id,world_id,origin,
                   jsonb_build_object('elapsed', state->'elapsed',
                   'schedule',jsonb_build_object('view',COALESCE(state#>'{schedule,view}', '{}'::jsonb))) AS state,
                   created_at,revision FROM encounters
                WHERE owner=:owner AND world_id=:wid ORDER BY created_at DESC,id""",
                owner=user,
                wid=wid,
            ).mappings()
            return [summary(row) for row in rows]

    @router.get("/encounters/{eid}")
    def get_encounter(eid: UUID, request: Request) -> Encounter:
        return read(owner(request), eid)

    @router.get("/encounters/{eid}/observations/{person}")
    def observations(eid: UUID, person: str, request: Request) -> list[Spoken]:
        user = owner(request)
        with engine.begin() as conn:
            row = branch(conn, user, eid)
            return [
                step["speech"]
                for steps in run(
                    conn,
                    """SELECT steps FROM encounter_turns WHERE encounter_id=:eid
                       AND plan#>'{0,pause}' IS NULL ORDER BY created_at,id""",
                    eid=eid,
                ).scalars()
                for step in steps
                if step.get("speech")
                and person in step.get("audience", row["frame"]["audience"])
            ]

    @router.get("/encounters/{eid}/meals/{person}")
    def meal_receipts(
        eid: UUID, person: str, request: Request
    ) -> list[MealObservation]:
        with engine.begin() as conn:
            row = branch(conn, owner(request), eid)
            events = ledger(row["state"]).get("events", [])
            return meal_observations(events, person)

    @router.get("/encounters/{eid}/shifts/{person}", response_model_exclude_none=True)
    def shift_receipts(
        eid: UUID, person: str, request: Request
    ) -> list[ShiftObservation]:
        with engine.begin() as conn:
            row = branch(conn, owner(request), eid)
            events = ledger(row["state"]).get("events", [])
            return list(shift_observations(events, person))

    @router.get("/encounters/{eid}/schedule/{person}", response_model_exclude_none=True)
    def personal_records(
        eid: UUID, person: str, request: Request
    ) -> list[ScheduleRecord]:
        with engine.begin() as conn:
            row = branch(conn, owner(request), eid)
            return list(records(row["state"].get("schedule", {}), person))

    @router.get("/encounters/{eid}/schedule/speech/{person}")
    def heard_at_pauses(eid: UUID, person: str, request: Request) -> list[ScheduleLine]:
        with engine.begin() as conn:
            branch(conn, owner(request), eid)
            rows = run(
                conn,
                """SELECT plan#>'{0,pause}' AS pause,steps FROM encounter_turns
                        WHERE encounter_id=:eid AND plan#>'{0,pause}' IS NOT NULL
                        ORDER BY created_at,id""",
                eid=eid,
            )
            return [
                {
                    **step["speech"],
                    "day": row.pause["day"],
                    "minute": row.pause["minute"],
                }
                for row in rows
                for step in row.steps
                if step.get("speech") and person in step["audience"]
            ]

    @router.post("/encounters/{eid}/schedule")
    def continue_schedule(
        eid: UUID, command: ScheduleCommand, request: Request
    ) -> Encounter:
        user = owner(request)
        # A bounded local queue needs no inference. Commit action, outcomes and pause together.
        with engine.begin() as conn:
            row = branch(conn, user, eid, lock=True)
            state = row["state"]
            for old in state.get("schedule", {}).get("commands", []):
                if old["id"] == str(command.id):
                    if (old["action"], old["expected_revision"]) != (
                        command.action,
                        command.expected_revision,
                    ):
                        raise HTTPException(409, "key_reused")
                    return view(conn, user, eid)
            if row["revision"] != command.expected_revision:
                raise HTTPException(409, "stale_revision")
            if run(
                conn,
                """SELECT 1 FROM encounter_turns WHERE encounter_id=:eid
                   AND (id=:tid OR status='running')""",
                eid=eid,
                tid=command.id,
            ).first():
                raise HTTPException(409, "turn_active")
            source = checked_source(conn, user, row)
            saved = advance_schedule(row, source, command)
            run(
                conn,
                """UPDATE encounters SET revision=revision+1, state=:state
                         WHERE id=:eid AND revision=:rev""",
                eid=eid,
                rev=row["revision"],
                state=Jsonb({**state, "ended": "schedule", "schedule": saved}),
            )
            return view(conn, user, eid)

    def execute(eid, command, request):
        user = owner(request)
        with engine.begin() as conn:
            fresh = reserve(conn, user, eid, command)
        if fresh:
            writer = LocalWriter(settings, generator)
            try:
                while apply_step(engine, user, eid, command.id, writer):
                    pass
            except Exception:
                with engine.begin() as conn:
                    branch(conn, user, eid, lock=True)
                    run(
                        conn,
                        """UPDATE encounter_turns SET status='interrupted',reason='interrupted'
                        WHERE encounter_id=:eid AND id=:tid AND status='running'""",
                        eid=eid,
                        tid=command.id,
                    )
                raise
        return read(user, eid)

    @router.post("/encounters/{eid}/turns")
    def play(eid: UUID, command: SceneCommand, request: Request) -> Encounter:
        return execute(eid, command, request)

    @router.post("/encounters/{eid}/schedule/speech")
    def chat_at_pause(
        eid: UUID, command: ScheduleSpeech, request: Request
    ) -> Encounter:
        return execute(eid, command, request)

    return router

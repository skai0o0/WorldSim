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
from .contracts import Encounter, EncounterRef, Spoken, StartEncounter
from .dialogue import advance, make_frame, parse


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
    frame = row["frame"]
    origin = row["origin"]
    return Encounter(
        **summary(row),
        place=frame["place"],
        audience=frame["audience"],
        address=frame["address"],
        state_hash=origin["state_hash"],
        source_revision=origin["expected_revision"],
        clock=datetime.fromisoformat(frame["start"])
        + timedelta(seconds=row["state"]["elapsed"]),
        due=(row["state"].get("pending") or {}).get("due"),
        turns=turns,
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
    prior = run(
        conn,
        """SELECT command,base_revision FROM encounter_turns
        WHERE encounter_id=:eid AND id=:tid""",
        eid=eid,
        tid=cmd.id,
    ).first()
    if prior:
        if (prior.command, prior.base_revision) != (cmd.text, cmd.expected_revision):
            raise HTTPException(409, "key_reused")
        return False
    if row["revision"] != cmd.expected_revision:
        raise HTTPException(409, "stale_revision")
    if run(
        conn,
        "SELECT 1 FROM encounter_turns WHERE encounter_id=:eid AND status='running'",
        eid=eid,
    ).first():
        raise HTTPException(409, "turn_active")
    plan = parse(cmd.text)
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
    state = deepcopy(row["state"])
    event = advance(row["frame"], state, turn["plan"][cursor], writer)
    blocked = event["status"] == "blocked"
    status = (
        "blocked"
        if blocked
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
            next=cursor + int(not blocked),
            status=status,
            reason=event.get("reason") if blocked else None,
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
                """SELECT id,world_id,origin,state,created_at,revision FROM encounters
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
            if person not in row["frame"]["audience"]:
                return []
            return [
                step["speech"]
                for steps in run(
                    conn,
                    "SELECT steps FROM encounter_turns WHERE encounter_id=:eid ORDER BY created_at,id",
                    eid=eid,
                ).scalars()
                for step in steps
                if step.get("speech")
            ]

    @router.post("/encounters/{eid}/turns")
    def play(eid: UUID, command: SceneCommand, request: Request) -> Encounter:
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

    return router

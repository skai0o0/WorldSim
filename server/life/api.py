"""Owner-only preview API. Reading a projection cannot start an autonomous run."""

from datetime import datetime, time, timedelta, timezone
from time import perf_counter
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Request
from psycopg.types.json import Jsonb

from ..sessions import require
from ..store import one, run
from .access import gate_news
from .contracts import Run, Verification, World, WorldView
from .engine import Day
from .package import Advance, CreateWorld, Package
from .state import (
    ENGINE,
    SUPPORTED,
    assess_report,
    describe,
    digest,
    initial,
    packet,
    replay,
)
from .templates import alley, studio

SUMMARY = """SELECT id, created_at, parent, parent_revision, package->>'name' AS name,
             version, engine, revision FROM worlds WHERE owner=:owner"""


def get_world(conn, owner, wid, lock=False):
    require(conn, owner, writing=lock)
    row = one(
        conn,
        """SELECT id,created_at,parent,parent_revision,package,version,engine,revision
               FROM worlds WHERE owner=:owner AND id=:wid"""
        + (" FOR UPDATE" if lock else ""),
        owner=owner,
        wid=wid,
    )
    if row["engine"] not in SUPPORTED or digest(row["package"]) != row["version"]:
        raise HTTPException(409, "version_mismatch")
    row["name"] = row["package"]["name"]
    return row


def store_day(conn, wid, day, state, events, command=None):
    run(
        conn,
        """INSERT INTO world_days(world_id,day,run_id,snapshot,events,state_hash,journal_hash)
                VALUES (:wid,:day,:command,:snapshot,:events,:state_hash,:journal_hash)""",
        wid=wid,
        day=day,
        command=command,
        snapshot=Jsonb(state),
        events=Jsonb(events),
        state_hash=digest(state),
        journal_hash=digest(events),
    )


def checkpoint(conn, wid, day):
    row = one(
        conn,
        "SELECT snapshot,state_hash FROM world_days WHERE world_id=:wid AND day=:day",
        wid=wid,
        day=day,
    )
    if row["snapshot"]["day"] != day or digest(row["snapshot"]) != row["state_hash"]:
        raise HTTPException(409, "corrupt_checkpoint")
    return row["snapshot"]


def checked_journal(conn, wid, day):
    row = one(
        conn,
        """SELECT events,state_hash,journal_hash FROM world_days
                   WHERE world_id=:wid AND day=:day""",
        wid=wid,
        day=day,
    )
    if digest(row["events"]) != row["journal_hash"]:
        raise HTTPException(409, "corrupt_journal")
    return row


def restore(conn, world, day, minute):
    wid = world["id"]
    if day is None:
        day = world["revision"]
    if day > world["revision"]:
        raise HTTPException(404, "not_found")
    if day == 0:
        return checkpoint(conn, wid, 0), [], 0
    previous = checkpoint(conn, wid, day - 1)
    row = checked_journal(conn, wid, day)
    state = replay(previous, row["events"], minute)
    if minute == 1440 and digest(state) != row["state_hash"]:
        raise HTTPException(409, "corrupt_checkpoint")
    return state, [e for e in row["events"] if e["minute"] <= minute], minute


def verify(conn, world, start):
    if start > world["revision"]:
        raise HTTPException(422, "future_snapshot")
    wid = world["id"]
    state = checkpoint(conn, wid, start)
    hashes = [digest(state)]
    count = 0
    for row in run(
        conn,
        """SELECT day,events,snapshot,state_hash,journal_hash FROM world_days
                           WHERE world_id=:wid AND day>:day AND day<=:last ORDER BY day""",
        wid=wid,
        day=start,
        last=world["revision"],
    ).mappings():
        if row.day != state["day"] + 1 or digest(row.events) != row.journal_hash:
            raise HTTPException(409, "corrupt_journal")
        state = replay(state, row.events)
        count += len(row.events)
        hashes.append(digest(state))
        if (
            row.day != state["day"]
            or row.snapshot != state
            or row.state_hash != hashes[-1]
        ):
            raise HTTPException(409, "corrupt_checkpoint")
    if state["day"] != world["revision"]:
        raise HTTPException(409, "missing_checkpoint")
    return Verification(
        start=start,
        end=state["day"],
        events=count,
        checkpoints=hashes,
        inference_calls=0,
    )


def advance(conn, world, cmd):
    wid = world["id"]
    old = (
        run(
            conn,
            """SELECT id,base_revision,days,elapsed_ms FROM world_runs
                       WHERE world_id=:wid AND id=:id""",
            wid=wid,
            id=cmd.id,
        )
        .mappings()
        .first()
    )
    if old:
        if (old.base_revision, old.days) != (cmd.expected_revision, cmd.days):
            raise HTTPException(409, "key_reused")
        return old
    if cmd.expected_revision != world["revision"]:
        raise HTTPException(409, "stale_revision")
    last = world["revision"] + cmd.days
    if last > 30:
        raise HTTPException(422, "run_limit")
    start = perf_counter()
    package = Package.model_validate(world["package"])
    state = checkpoint(conn, wid, world["revision"])
    run(
        conn,
        """INSERT INTO world_runs(world_id,id,base_revision,days,elapsed_ms)
            VALUES (:wid,:id,:base,:days,0)""",
        wid=wid,
        id=cmd.id,
        base=world["revision"],
        days=cmd.days,
    )
    # Local rules only. An exception or a process crash rolls back the entire command.
    for day in range(world["revision"] + 1, last + 1):
        try:
            events = Day(package, state, world["engine"]).run()
        except ValueError as error:
            raise HTTPException(409, f"day_{day}_{error}") from None
        store_day(conn, wid, day, state, events, cmd.id)
    run(conn, "UPDATE worlds SET revision=:last WHERE id=:wid", wid=wid, last=last)
    return one(
        conn,
        """UPDATE world_runs SET elapsed_ms=:elapsed WHERE world_id=:wid AND id=:id
                         RETURNING id,base_revision,days,elapsed_ms""",
        elapsed=round((perf_counter() - start) * 1000),
        wid=wid,
        id=cmd.id,
    )


def life_router(engine, owner):
    router = APIRouter(prefix="/api/worlds", tags=["worlds"])

    @router.get("/templates")
    def templates(request: Request) -> list[Package]:
        with engine.begin() as conn:
            require(conn, owner(request))
        return [alley(), studio(), alley(True)]

    @router.get("")
    def list_worlds(request: Request) -> list[World]:
        with engine.begin() as conn:
            require(conn, owner(request))
            return (
                run(conn, SUMMARY + " ORDER BY created_at DESC", owner=owner(request))
                .mappings()
                .all()
            )

    @router.post("", status_code=201)
    def create_world(request: Request, command: CreateWorld) -> World:
        user = owner(request)
        data = command.package.model_dump(mode="json")
        if data["gate"] is None:
            # Keep package hashes and command retries compatible with existing worlds.
            del data["gate"]
        version = digest(data)
        with engine.begin() as conn:
            require(conn, user, writing=True)
            if command.parent:
                parent = get_world(conn, user, command.parent, lock=True)
            created = run(
                conn,
                """INSERT INTO worlds(id,owner,parent,parent_revision,package,version,engine)
                       VALUES (:id,:owner,:parent,:base,:package,:version,:engine)
                       ON CONFLICT(id) DO NOTHING RETURNING id""",
                id=command.id,
                owner=user,
                parent=command.parent,
                base=command.parent_revision,
                package=Jsonb(data),
                version=version,
                engine=ENGINE,
            ).first()
            if created:
                if command.parent and parent["revision"] != command.parent_revision:
                    raise HTTPException(409, "stale_revision")
                store_day(conn, command.id, 0, initial(command.package), [])
            row = one(conn, SUMMARY + " AND id=:id", owner=user, id=command.id)
            if (row["version"], row["parent"], row["parent_revision"]) != (
                version,
                command.parent,
                command.parent_revision,
            ):
                raise HTTPException(409, "key_reused")
            return row

    @router.get("/{wid}")
    def view_world(
        request: Request,
        wid: UUID,
        day: int | None = Query(None, ge=0, le=30),
        minute: int = Query(1440, ge=0, le=1440),
    ) -> WorldView:
        with engine.begin() as conn:
            run(conn, "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
            world = get_world(conn, owner(request), wid)
            state, events, minute = restore(conn, world, day, minute)
            runs = (
                run(
                    conn,
                    """SELECT id,base_revision,days,elapsed_ms FROM world_runs
                           WHERE world_id=:wid ORDER BY base_revision""",
                    wid=wid,
                )
                .mappings()
                .all()
            )
        clock = datetime.combine(
            Package.model_validate(world["package"]).start_date,
            time(),
            tzinfo=timezone(timedelta(hours=7)),
        ) + timedelta(days=max(0, state["day"] - 1), minutes=minute)
        return dict(
            **world,
            day=state["day"],
            minute=minute,
            clock=clock,
            events=events,
            runs=runs,
            cards={i: {**r, **describe(r)} for i, r in state["people"].items()},
            personal={
                i: {**r, "gate_news": gate_news(r, state["day"])}
                for i, r in state["people"].items()
            },
            meals=state["meals"],
            exchange=state["exchange"],
            report=assess_report(state),
            state_hash=digest(state),
        )

    @router.get("/{wid}/packets/{actor}")
    def resident_packet(
        request: Request,
        wid: UUID,
        actor: str,
        day: int | None = Query(None, ge=0, le=30),
        minute: int = Query(1440, ge=0, le=1440),
    ) -> dict:
        with engine.begin() as conn:
            world = get_world(conn, owner(request), wid)
            state, _, minute = restore(conn, world, day, minute)
        if actor not in state["people"]:
            raise HTTPException(404, "not_found")
        return packet(Package.model_validate(world["package"]), state, actor, minute)

    @router.post("/{wid}/runs")
    def run_world(request: Request, wid: UUID, command: Advance) -> Run:
        with engine.begin() as conn:
            return advance(
                conn, get_world(conn, owner(request), wid, lock=True), command
            )

    @router.get("/{wid}/replay")
    def replay_world(
        request: Request, wid: UUID, start: int = Query(0, ge=0, le=30)
    ) -> Verification:
        with engine.begin() as conn:
            return verify(conn, get_world(conn, owner(request), wid), start)

    return router

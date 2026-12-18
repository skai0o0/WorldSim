"""Persist every executed step and its projections in the same transaction."""

from datetime import timedelta
from uuid import uuid4

from fastapi import HTTPException
from psycopg.types.json import Jsonb

from ..store import one, run
from .contracts import Step
from .engine import Blocked, execute
from .planner import plan
from .seed import HUY, MAI, SAU, START, VY, initial_state, opening


def distribute(conn, sid, revision, events):
    for ordinal, (audience, event) in enumerate(events):
        for viewer in audience:
            run(
                conn,
                """INSERT INTO scene_observations(scene_id,revision,ordinal,viewer,evidence)
                VALUES(:sid,:revision,:ordinal,:viewer,:body)""",
                sid=sid,
                revision=revision,
                ordinal=ordinal,
                viewer=viewer,
                body=Jsonb(event.model_dump(exclude_none=True)),
            )


def branch(conn, owner, sid, lock=False):
    return one(
        conn,
        """SELECT id,actor,revision,state,created_at FROM scenes
        WHERE id=:sid AND owner=:owner AND actor='resident_02'"""
        + (" FOR UPDATE" if lock else ""),
        sid=sid,
        owner=owner,
    )


def evidence(conn, sid, viewer):
    return (
        run(
            conn,
            """SELECT evidence FROM scene_observations
        WHERE scene_id=:sid AND viewer=:viewer ORDER BY revision,ordinal""",
            sid=sid,
            viewer=viewer,
        )
        .scalars()
        .all()
    )


class SceneStore:
    def __init__(self, engine):
        self.engine = engine

    def create(self, owner):
        sid = uuid4()
        with self.engine.begin() as conn:
            run(
                conn,
                """INSERT INTO scenes(id,owner,actor,state)
                VALUES (:id,:owner,:actor,:state)""",
                id=sid,
                owner=owner,
                actor=VY,
                state=Jsonb(initial_state()),
            )
            distribute(conn, sid, 0, opening())
        return self.view(owner, sid)

    def branches(self, owner):
        with self.engine.begin() as conn:
            return (
                run(
                    conn,
                    """SELECT id,revision,created_at FROM scenes
                WHERE owner=:owner ORDER BY created_at DESC""",
                    owner=owner,
                )
                .mappings()
                .all()
            )

    def observations(self, owner, sid, viewer):
        with self.engine.begin() as conn:
            branch(conn, owner, sid)
            return evidence(conn, sid, viewer)

    def view(self, owner, sid):
        with self.engine.begin() as conn:
            run(conn, "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
            result = branch(conn, owner, sid)
            state = result.pop("state")
            turns = (
                run(
                    conn,
                    """SELECT id,command,plan,cursor,status,reason FROM scene_turns
                WHERE scene_id=:sid ORDER BY created_at,id""",
                    sid=sid,
                )
                .mappings()
                .all()
            )
            by_id = {t.id: dict(t, applied=[]) for t in turns}
            reactions = {}
            for step in run(
                conn,
                """SELECT turn_id,step_index,revision,elapsed,reactions FROM scene_steps
                WHERE scene_id=:sid ORDER BY revision""",
                sid=sid,
            ).mappings():
                by_id[step.turn_id]["applied"].append(step)
                for change in step.reactions:
                    if change.get("resolved_at") is not None:
                        change["resolved_revision"] = step.revision
                    reactions[change["id"]] = change
            return {
                **result,
                "clock": START + timedelta(seconds=state["elapsed"]),
                "elapsed": state["elapsed"],
                "setting": state["setting"],
                "tension": state["tension"],
                "residents": [state["residents"][pid] for pid in (VY, SAU, HUY, MAI)],
                "turns": list(by_id.values()),
                "reactions": list(reactions.values()),
                "timeline": evidence(conn, sid, VY),
            }

    def reserve(self, owner, sid, command):
        with self.engine.begin() as conn:
            scene = branch(conn, owner, sid, lock=True)
            prior = run(
                conn,
                """SELECT command,base_revision FROM scene_turns
                WHERE scene_id=:sid AND id=:tid""",
                sid=sid,
                tid=command.id,
            ).first()
            if prior:
                if (
                    prior.command != command.text
                    or prior.base_revision != command.expected_revision
                ):
                    raise HTTPException(409, "key_reused")
                return False
            if scene["revision"] != command.expected_revision:
                raise HTTPException(409, "stale_revision")
            if run(
                conn,
                "SELECT 1 FROM scene_turns WHERE scene_id=:sid AND status='running'",
                sid=sid,
            ).first():
                raise HTTPException(409, "turn_active")
            steps = plan(command.text, scene["state"])
            if len(steps) > 24:
                raise HTTPException(422, "too_many_steps")
            run(
                conn,
                """INSERT INTO scene_turns(scene_id,id,base_revision,command,plan,status)
                VALUES(:sid,:tid,:rev,:cmd,:steps,'running')""",
                sid=sid,
                tid=command.id,
                rev=scene["revision"],
                cmd=command.text,
                steps=Jsonb([s.model_dump(exclude_none=True) for s in steps]),
            )
            return True

    def apply(self, owner, sid, tid, writer=None):
        # The turn reservation excludes other commands. Release the connection before
        # rendering, then verify ownership, revision and cursor again at commit.
        with self.engine.begin() as conn:
            scene = branch(conn, owner, sid)
            turn = one(
                conn,
                "SELECT * FROM scene_turns WHERE scene_id=:sid AND id=:tid",
                sid=sid,
                tid=tid,
            )
            if turn["status"] != "running":
                return False
            index = turn["cursor"]
            state = scene["state"]
            step = Step.model_validate(turn["plan"][index])
        try:
            if turn["base_revision"] + index != scene["revision"]:
                raise Blocked("stale_revision")
            events, changes, pause = execute(state, step, writer)
        except Blocked as error:
            status = "clarify" if str(error) == "ambiguous_target" else "blocked"
            with self.engine.begin() as conn:
                run(
                    conn,
                    """UPDATE scene_turns SET status=:status,reason=:reason
                    WHERE scene_id=:sid AND id=:tid AND status='running' AND cursor=:idx""",
                    idx=index,
                    status=status,
                    reason=str(error),
                    sid=sid,
                    tid=tid,
                )
                return False
        with self.engine.begin() as conn:
            current = branch(conn, owner, sid, lock=True)
            live = one(
                conn,
                """SELECT cursor,status FROM scene_turns WHERE scene_id=:sid
                AND id=:tid FOR UPDATE""",
                sid=sid,
                tid=tid,
            )
            if live["status"] != "running" or live["cursor"] != index:
                return False
            if current["revision"] != scene["revision"]:
                raise HTTPException(409, "stale_revision")
            revision = scene["revision"] + 1
            run(
                conn,
                """INSERT INTO scene_steps(scene_id,turn_id,step_index,revision,elapsed,reactions)
                VALUES(:sid,:tid,:idx,:rev,:elapsed,:reactions)""",
                reactions=Jsonb([r.model_dump(exclude_none=True) for r in changes]),
                sid=sid,
                tid=tid,
                idx=index,
                rev=revision,
                elapsed=state["elapsed"],
            )
            distribute(conn, sid, revision, events)
            run(
                conn,
                "UPDATE scenes SET state=:state,revision=:rev WHERE id=:sid",
                state=Jsonb(state),
                rev=revision,
                sid=sid,
            )
            more = not pause and index + 1 < len(turn["plan"])
            run(
                conn,
                """UPDATE scene_turns SET cursor=:cursor,status=:status,reason=:reason
                WHERE scene_id=:sid AND id=:tid""",
                cursor=index if pause else index + 1,
                reason=pause,
                status="blocked" if pause else "running" if more else "completed",
                sid=sid,
                tid=tid,
            )
            return more

    def submit(self, owner, sid, command, writer=None):
        if self.reserve(owner, sid, command):
            try:
                while self.apply(owner, sid, command.id, writer):
                    pass
            except Exception:
                with self.engine.begin() as conn:
                    run(
                        conn,
                        """UPDATE scene_turns SET status='interrupted',reason='step_error'
                        WHERE scene_id=:sid AND id=:tid AND status='running'""",
                        sid=sid,
                        tid=command.id,
                    )
                raise
        return self.view(owner, sid)

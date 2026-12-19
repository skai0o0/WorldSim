"""One short transaction per operation. No connection is held during generation."""

from hashlib import sha256
from uuid import uuid4

from fastapi import HTTPException
from psycopg.types.json import Jsonb
from sqlalchemy import text

from .sessions import active, require

STAGES = ("accept", "context", "route", "generate", "validate", "commit")


def run(conn, sql, **args):
    return conn.execute(text(sql), args)


def one(conn, sql, **args):
    row = run(conn, sql, **args).mappings().first()
    if row is None:
        raise HTTPException(404, "not_found")
    return dict(row)


def add_stage(conn, tid, seq, details=None, status="running"):
    run(
        conn,
        """INSERT INTO turn_stages (turn_id, seq, stage, status, details, started_at, ended_at)
        VALUES (:id,:seq,:stage,:status,:details,
                CASE WHEN :seq=1 THEN transaction_timestamp() ELSE clock_timestamp() END,
                CASE WHEN :status='running' THEN NULL ELSE clock_timestamp() END)""",
        id=tid,
        seq=seq,
        stage=STAGES[seq - 1],
        status=status,
        details=Jsonb(details or {}),
    )


def close_stage(conn, tid, status, details, metrics=None):
    # An interrupt can race the transition to validation. Bill only the generation stage.
    return run(
        conn,
        """UPDATE turn_stages SET status=:status, ended_at=clock_timestamp(),
        details=details || :details || CASE WHEN stage='generate' THEN :metrics ELSE '{}'::jsonb END
        WHERE turn_id=:id AND status='running' RETURNING seq""",
        id=tid,
        status=status,
        details=Jsonb(details),
        metrics=Jsonb(metrics or {}),
    ).scalar_one()


def add_message(conn, cid, tid, role, content):
    mid = uuid4()
    run(
        conn,
        """INSERT INTO messages (id, conversation_id, turn_id, position, role, content)
        SELECT :mid, :cid, :tid, COALESCE(MAX(position),0)+1, :role, :content
        FROM messages WHERE conversation_id=:cid""",
        mid=mid,
        cid=cid,
        tid=tid,
        role=role,
        content=content,
    )
    return mid


def terminate(conn, tid, status, error, metrics=None):
    seq = close_stage(conn, tid, status, {"error": error}, metrics)
    for n in range(seq + 1, 7):
        add_stage(conn, tid, n, {"reason": error}, "skipped")
    run(
        conn,
        """UPDATE turns SET status=:status, error=:error, ended_at=clock_timestamp()
        WHERE id=:id""",
        id=tid,
        status=status,
        error=error,
    )
    return status


class Store:
    def __init__(self, engine):
        self.engine = engine

    def startup(self):
        self.lock = self.engine.connect()
        if not run(self.lock, "SELECT pg_try_advisory_lock(782745119)").scalar():
            self.lock.close()
            raise RuntimeError("Another WorldSim worker owns this database")
        self.lock.commit()
        with self.engine.begin() as c:
            run(
                c,
                """UPDATE play_commands SET status='interrupted',reason='service_restart'
                   WHERE status='running'""",
            )
            run(
                c,
                """UPDATE scene_turns SET status='interrupted',reason='service_restart'
                WHERE status='running'""",
            )
            run(
                c,
                """UPDATE encounter_turns SET status='interrupted',reason='service_restart'
                WHERE status='running'""",
            )
            for tid in run(c, "SELECT id FROM turns WHERE status='running' FOR UPDATE").scalars():
                terminate(c, tid, "interrupted", "service_restart")

    def shutdown(self):
        self.lock.close()
        self.engine.dispose()

    def authorized(self, owner):
        with self.engine.begin() as c:
            return active(c, owner)

    def create(self, owner):
        with self.engine.begin() as c:
            require(c, owner, writing=True)
            return one(
                c,
                """INSERT INTO conversations(id,owner) VALUES (:id,:owner)
                RETURNING id,title,revision,updated_at""",
                id=uuid4(),
                owner=owner,
            )

    def chats(self, owner):
        with self.engine.begin() as c:
            require(c, owner)
            return (
                run(
                    c,
                    """SELECT id,title,revision,updated_at FROM conversations
                WHERE owner=:owner ORDER BY updated_at DESC""",
                    owner=owner,
                )
                .mappings()
                .all()
            )

    def history(self, owner, cid):
        with self.engine.begin() as c:
            run(c, "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
            require(c, owner)
            result = one(
                c,
                """SELECT id,title,revision,updated_at FROM conversations
                WHERE id=:cid AND owner=:owner""",
                cid=cid,
                owner=owner,
            )
            rows = (
                run(
                    c,
                    """SELECT m.id,m.role,m.content,m.created_at,m.turn_id,t.status,t.error,
                    t.profile->>'model' AS model
                FROM messages m JOIN turns t ON t.id=m.turn_id
                WHERE m.conversation_id=:cid ORDER BY m.position""",
                    cid=cid,
                )
                .mappings()
                .all()
            )
            return dict(
                **result,
                messages=rows,
                active_turn_id=next((r.turn_id for r in rows if r.status == "running"), None),
            )

    def reserve(self, owner, cid, command, profile):
        # Keep the original M0 fingerprint for requests without overrides.
        omitted = {
            k
            for k in ("reasoning", "reasoning_budget", "max_tokens")
            if getattr(command, k) is None
        }
        if command.profile_id == "owner_chat":
            omitted.add("profile_id")
        fingerprint = sha256(command.model_dump_json(exclude=omitted).encode()).hexdigest()
        with self.engine.begin() as c:
            require(c, owner, writing=True)
            chat = one(
                c,
                "SELECT revision FROM conversations WHERE id=:id AND owner=:owner FOR UPDATE",
                id=cid,
                owner=owner,
            )
            old = run(
                c,
                """SELECT id,status,fingerprint FROM turns
                WHERE conversation_id=:id AND client_turn_id=:key""",
                id=cid,
                key=command.client_turn_id,
            ).first()
            if old:
                if old.fingerprint != fingerprint:
                    raise HTTPException(409, "key_reused")
                return old.id, old.status, False
            if chat["revision"] != command.expected_revision:
                raise HTTPException(409, "stale_revision")
            if run(
                c, "SELECT 1 FROM turns WHERE conversation_id=:id AND status='running'", id=cid
            ).first():
                raise HTTPException(409, "turn_active")
            if command.retry_of:
                one(
                    c,
                    """SELECT id FROM turns WHERE id=:tid AND conversation_id=:cid
                    AND status IN ('failed','interrupted','cancelled')""",
                    tid=command.retry_of,
                    cid=cid,
                )
            if not profile["configured"]:
                raise HTTPException(503, "missing_key")
            tid = uuid4()
            run(
                c,
                """INSERT INTO turns (id,conversation_id,client_turn_id,base_revision,
                    fingerprint,profile,status,retry_of)
                VALUES (:id,:cid,:key,:revision,:fp,:profile,'running',:retry)""",
                id=tid,
                cid=cid,
                key=command.client_turn_id,
                revision=command.expected_revision,
                fp=fingerprint,
                profile=Jsonb(profile),
                retry=command.retry_of,
            )
            mid = add_message(c, cid, tid, "user", command.text)
            run(
                c,
                """UPDATE conversations SET updated_at=clock_timestamp(),
                title=COALESCE(NULLIF(title,''),:title) WHERE id=:id""",
                title=" ".join(command.text.split())[:70],
                id=cid,
            )
            add_stage(
                c, tid, 1, {"message_id": str(mid), "revision": chat["revision"]}, "completed"
            )
            add_stage(c, tid, 2)
            return tid, "running", True

    def context(self, owner, cid, tid):
        with self.engine.begin() as c:
            require(c, owner)
            rows = run(
                c,
                """SELECT m.id,m.role,m.content,count(*) OVER () AS total
                FROM messages m JOIN turns t ON m.turn_id=t.id
                JOIN conversations c ON c.id=m.conversation_id
                WHERE c.owner=:owner AND m.conversation_id=:cid AND (t.status='completed' OR m.turn_id=:tid)
                ORDER BY m.position DESC LIMIT 25""",
                owner=owner,
                cid=cid,
                tid=tid,
            ).all()
            # Current input followed by complete pairs, newest first.
            keep = rows[:1]
            size = len(keep[0].content)
            for i in range(1, len(rows) - 1, 2):
                size += len(rows[i].content) + len(rows[i + 1].content)
                if size > 16000:
                    break
                keep.extend(rows[i : i + 2])
            keep.reverse()
            return (
                [{"role": r.role, "content": r.content} for r in keep],
                {
                    "message_ids": [str(r.id) for r in keep],
                    "omitted_count": rows[0].total - len(keep),
                    "template": "chat_v1",
                    "characters": sum(len(r.content) for r in keep),
                },
            )

    def advance(self, tid, details):
        with self.engine.begin() as c:
            row = one(c, "SELECT status FROM turns WHERE id=:id FOR UPDATE", id=tid)
            if row["status"] != "running":
                return False
            seq = close_stage(c, tid, "completed", details)
            add_stage(c, tid, seq + 1)
            return True

    def commit(self, owner, cid, tid, answer):
        with self.engine.begin() as c:
            authorized = active(c, owner, writing=True)
            chat = one(
                c,
                "SELECT revision FROM conversations WHERE id=:id AND owner=:owner FOR UPDATE",
                id=cid,
                owner=owner,
            )
            turn = one(
                c,
                """SELECT status,base_revision FROM turns
                WHERE id=:tid AND conversation_id=:cid FOR UPDATE""",
                tid=tid,
                cid=cid,
            )
            if turn["status"] != "running":
                return turn["status"]
            if not authorized:
                return terminate(c, tid, "interrupted", "session_revoked")
            if chat["revision"] != turn["base_revision"]:
                return terminate(c, tid, "failed", "stale_revision")
            mid = add_message(c, cid, tid, "assistant", answer)
            run(
                c,
                """UPDATE conversations SET revision=revision+1,updated_at=clock_timestamp()
                WHERE id=:id""",
                id=cid,
            )
            run(
                c,
                "UPDATE turns SET status='completed',ended_at=clock_timestamp() WHERE id=:id",
                id=tid,
            )
            close_stage(
                c, tid, "completed", {"message_id": str(mid), "revision": chat["revision"] + 1}
            )
            return "completed"

    def end(self, owner, tid, status, reason, metrics=None):
        with self.engine.begin() as c:
            if status == "cancelled":
                require(c, owner, writing=True)
            row = one(
                c,
                """SELECT t.status FROM turns t JOIN conversations c ON c.id=t.conversation_id
                WHERE t.id=:id AND c.owner=:owner FOR UPDATE OF t""",
                id=tid,
                owner=owner,
            )
            if row["status"] != "running":
                return row["status"]
            return terminate(c, tid, status, reason, metrics)

    def trace(self, owner, tid):
        with self.engine.begin() as c:
            run(c, "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
            require(c, owner)
            row = one(
                c,
                """SELECT t.id AS turn_id,t.status,t.error,t.base_revision,t.profile,
                CAST(EXTRACT(EPOCH FROM t.ended_at-t.created_at)*1000 AS bigint) AS duration_ms
                FROM turns t JOIN conversations c ON c.id=t.conversation_id
                WHERE t.id=:id AND c.owner=:owner""",
                id=tid,
                owner=owner,
            )
            row["stages"] = (
                run(
                    c,
                    """SELECT seq,stage,status,details,
                CAST(EXTRACT(EPOCH FROM ended_at-started_at)*1000 AS bigint) AS duration_ms
                FROM turn_stages WHERE turn_id=:id ORDER BY seq""",
                    id=tid,
                )
                .mappings()
                .all()
            )
            return row

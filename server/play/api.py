"""One durable writer per branch, with a fresh ownership check after inference."""

from functools import partial
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request
from psycopg.types.json import Jsonb
from sqlalchemy import text

from ..context_compiler import (
    DECISION_TOKEN_LIMIT,
    WRITER_TOKEN_LIMIT,
    compile_memories,
    enforce_token_budget,
    order_for_kv_cache,
)
from ..life.psychology import evaluate_secret_guard, grant_secret
from ..sessions import require
from ..store import one, run
from . import (
    addressing,
    cognition,
    consent_gate,
    conversation,
    development,
    discussion,
    intimacy,
    knowledge,
    loans,
    phone,
    sightings,
    space,
)
from .actions import Halt, apply
from .clock import World, fresh
from .cognition import choose, evaluate, prepare
from .contracts import (
    IntimacyModeUpdate,
    PlayCommand,
    PlayEvent,
    PlaySave,
    PlayStart,
    PlayView,
)
from .courtship import publish, valid_setup
from .dialogue import (
    build_packet,
    candidates,
    needs_evidence,
    numbered_report,
    personal_packet,
    recall,
    shift_packet,
    shift_question,
    supporting,
    water_packet,
    water_question,
    write,
)
from .interpret import interpret
from .plan import plan


def session(conn, user, sid, *, lock=False):
    require(conn, user, writing=lock)
    return one(
        conn,
        "SELECT * FROM play_sessions WHERE id=:sid AND owner=:user"
        + (" FOR UPDATE" if lock else ""),
        sid=sid,
        user=user,
    )


def observations(conn, sid, viewer):
    return list(
        reversed(
            run(
                conn,
                """SELECT event FROM play_memories
        WHERE session_id=:sid AND viewer=:viewer ORDER BY revision DESC,ordinal DESC LIMIT 180""",
                sid=sid,
                viewer=viewer,
            )
            .scalars()
            .all()
        )
    )


def view(conn, user, sid):
    row = session(conn, user, sid, lock=True)
    spec = PlayStart.model_validate(row["spec"])
    world = World(spec, row["state"])
    last = (
        run(
            conn,
            """SELECT * FROM play_commands WHERE session_id=:sid
        ORDER BY created_at DESC LIMIT 1""",
            sid=sid,
        )
        .mappings()
        .first()
    )
    log = (
        run(
            conn,
            """SELECT trace FROM play_log WHERE session_id=:sid AND command_id=:cid
        ORDER BY revision""",
            sid=sid,
            cid=last["id"] if last else None,
        )
        .scalars()
        .all()
    )
    if last and not log and last["plan"] and last["plan"][0].get("planner"):
        log = [
            {
                "step": "interpret",
                "at": world.state["at"],
                "calls": [last["plan"][0]["planner"]],
                "scheduled_events": 0,
                "observations": 0,
            }
        ]
    draft = world.state["draft"]
    return PlayView(
        id=sid,
        name=spec.package.name,
        actor=spec.actor,
        actor_name=world.people[spec.actor].name,
        revision=row["revision"],
        updated_at=row["updated_at"],
        clock=world.clock,
        elapsed=world.state["at"],
        package=spec.package,
        rulings=spec.package.rulings(),
        setting=spec.setting,
        notes=spec.notes,
        voices=spec.voices,
        boundaries=spec.boundaries,
        memories=spec.memories,
        friendship_rule=spec.friendship_rule,
        dating_rule=spec.dating_rule,
        hand_request=world.state.get("hand_request"),
        intimacy=world.state.get("intimacy"),
        intimacy_mode=consent_gate.effective_intimacy_mode(spec, row["state"]),
        age_verified=consent_gate.is_age_verified(conn, user),
        phone_call=phone.current(world),
        unspoken=phone.unspoken(world),
        private_circle=spec.private_circle,
        residents=list(world.cards()),
        meals=world.state["meals"],
        water=space.supply(world),
        loans=[loans.book(world)[person] for person in sorted(loans.book(world))],
        paths=space.paths(world),
        table=space.table(world, world.actor),
        glass=world.state["glass"],
        feed=observations(conn, sid, spec.actor),
        command_id=last["id"] if last else None,
        status=last["status"] if last else "ready",
        reason=last["reason"] if last else None,
        remaining=[s["raw"] for s in last["plan"][last["cursor"] :]] if last else [],
        listener_choices=conversation.choices(world, last),
        trace=log,
        draft=draft["text"] if draft else None,
        draft_target=draft["target"] if draft else None,
    )


def record(conn, sid, revision, world):
    rows = []
    for n, (event, audience) in enumerate(world.receipts):
        # The reader may refer to a message when talking privately with its sender.
        # A bystander can discuss speaker playback with the phone holder, but
        # the anonymous voice is never resolved to a person by the model.
        known = world.actor if event["kind"] == "speaker_voice" else event["source"]
        listeners = sorted(set(audience) | {known})
        for viewer in audience:
            rows.append(
                {
                    "sid": sid,
                    "rev": revision,
                    "n": n,
                    "viewer": viewer,
                    "audience": listeners,
                    "event": Jsonb(event),
                }
            )
    if rows:
        conn.execute(
            text("""INSERT INTO play_memories(session_id,revision,ordinal,viewer,audience,event)
            VALUES(:sid,:rev,:n,:viewer,:audience,:event)"""),
            rows,
        )
    knowledge.record_episodes(conn, sid, revision, world)
    knowledge.sync_beliefs(conn, sid, world)


def finish(conn, sid, cid, status, reason, cursor):
    run(
        conn,
        """UPDATE play_commands SET status=:status,reason=:reason,cursor=:cursor
        WHERE session_id=:sid AND id=:cid AND status='running'""",
        sid=sid,
        cid=cid,
        status=status,
        reason=reason,
        cursor=cursor,
    )


def react(engine, user, sid, rev, world, choice, trace, settings, generator):
    trace["considered"] = []
    while choice:
        with engine.begin() as conn:
            if session(conn, user, sid)["revision"] != rev:
                raise HTTPException(409, "stale_revision")
            pause_requested = cognition.pause_requested(world, choice)
            shared = conversation.shared_question(conn, sid, world, choice)
            missing_topic = choice.get("repeat") and not shared
            form = choice.get("form")
            loan = None if form else loans.topic(conn, sid, world, choice)
            trip = (
                None
                if loan or pause_requested or form
                else sightings.recall(conn, sid, world, choice)
            )
            short_memories = (
                []
                if trip
                or form
                or loan
                or pause_requested
                or choice.get("repeat")
                or choice.get("edge")
                else recall(conn, sid, world, choice)
            )
            compiler_stats = {}
            if shared and needs_evidence(shared["text"], []):
                # A shared question can cue the new speaker's own public episodes.
                # The previous answer is never evidence of their experience.
                memories = candidates(world, {**choice, "text": shared["text"]}, [])
            elif (
                trip
                or form
                or loan
                or pause_requested
                or choice.get("repeat")
                or choice.get("edge")
            ):
                memories = short_memories
            else:
                memories, compiler_stats = compile_memories(
                    conn, sid, world, choice, short_memories
                )
        secret_guard = evaluate_secret_guard(world, choice)
        packet = prepare(world, choice, memories)
        if secret_guard and secret_guard["protected"]:
            packet["secret_boundary"] = {
                "topic_protected": True,
                "stakes": secret_guard["stakes"],
            }
        packet = order_for_kv_cache(packet, stage="decision")
        packet, dec_budget = enforce_token_budget(
            packet, limit=DECISION_TOKEN_LIMIT, list_key="episodes"
        )
        if dec_budget["dropped_items"] > 0:
            kept_eps = packet["episodes"]
            memories = [memories[e["id"] - 1] for e in kept_eps]
            packet["episodes"] = [
                {**e, "id": i} for i, e in enumerate(kept_eps, 1)
            ]
        trace["compiler"] = {**compiler_stats, "decision": dec_budget}
        if form:
            packet["form"] = {k: form[k] for k in ("kind", "field", "value", "scope")}
            packet["address"] = addressing.active(world, choice)
        if choice.get("group"):
            packet["group"] = choice["group"]
            if choice["earlier"]:
                packet["earlier_answers"] = choice["earlier"]
        if shared:
            packet["shared_question"] = shared["text"]
            trace["addressing"]["heard_at"] = shared["at"]
        elif missing_topic:
            packet["missing_topic"] = True
            trace["addressing"].pop("question", None)
        if loan:
            packet["loan"] = loan
            trace["loan"] = {
                **loan,
                "transfer": 0,
                "source": choice["listener"],
                "at": choice.get("said_at", world.state["at"]),
                "channel": choice["channel"],
            }
        if trip:
            packet["recent_trip"] = trip["kind"]
        schedule = shift_question(world, choice, shared)
        water = water_question(world, choice)
        if space.requested(choice):
            table = space.table(world, choice["speaker"])
            water = {
                "full": table.water,
                "empty": table.empty,
                "refills": table.refills,
            }
            packet["can_refill"] = space.can_refill(world, choice)
        if water:
            packet["table_now"] = water
        if schedule:
            packet["today_shift"] = schedule
        packet["numbered_report"] = numbered_report(
            choice["text"], memories, packet["listener"]
        )
        decision, failure, calls = choose(settings, generator, packet, session_id=sid)
        trace["calls"].extend(calls)
        entry = {
            "speaker": choice["speaker"],
            "listener": choice["listener"],
            "eligible": len(memories),
        }
        trace["considered"].append(entry)
        trace.update(
            intent=packet["intent"],
            checks=[
                "owner",
                "revision",
                {"message": "read", "call": "connection"}.get(
                    choice["channel"], "presence"
                ),
                "address",
                "disclosure",
            ],
            speaker=choice["speaker"],
            listener=choice["listener"],
            channel=choice["channel"],
            memories=0,
            audience=choice["audience"],
            address=addressing.active(world, choice),
        )
        if failure:
            if form:
                addressing.settle(world, choice, trace, None, None, failure)
            trace["decision"] = "failure"
            return failure
        entry["proposed"] = decision.move
        if form and form["kind"] == "unclear" and decision.move == "reply":
            decision = decision.model_copy(update={"move": "clarify"})
        if (
            secret_guard
            and secret_guard["protected"]
            and secret_guard["must_deflect"]
            and decision.move == "reply"
        ):
            decision = decision.model_copy(update={"move": "decline", "memory": 0})
            entry["resolution"] = "secret_protected"
            development.experience(world, choice["speaker"], "kept_secret")
        if missing_topic and decision.move == "reply":
            decision = decision.model_copy(update={"move": "clarify", "memory": 0})
            entry["resolution"] = "missing_topic"
        if pause_requested:
            entry["resolution"] = "requested_pause"
            decision = decision.model_copy(
                update={"move": "quiet", "reaction": "neutral"}
            )
        if decision.move == "clarify" and (
            packet["numbered_report"] or ((shared or choice.get("group")) and schedule)
        ):
            # An exact report or a shared question about known hours needs no guess.
            # Refusal and silence remain available.
            decision = decision.model_copy(update={"move": "reply"})
            entry["resolution"] = "known_reference"
        decision, effect = evaluate(world, choice, decision)
        evidence, chosen = supporting(memories, decision)
        if (
            decision.move in ("reply", "clarify")
            and not form
            and not loan
            and not packet["numbered_report"]
            and needs_evidence(shared["text"] if shared else choice["text"], evidence)
        ):
            decision = decision.model_copy(update={"move": "clarify"})
            entry["resolution"] = "unverified"
            evidence, chosen = [], None
        entry.update(
            move=decision.move,
            reaction=decision.reaction,
            effect=effect,
            recalled={
                "minute": chosen["minute"],
                "channel": chosen["channel"],
                "source": chosen["source"],
            }
            if chosen
            else None,
        )
        trace["memories"] = len(evidence)
        if decision.move == "refill":
            trace["checks"].extend(["reach", "vessel", "supply"])
            if not space.refill(world, choice, trace):
                trace["decision"] = "failure"
                return "decision_invalid"
            entry["recalled"] = None
            trace["memories"] = 0
            trace["decision"] = "action"
            return None
        if decision.move == "quiet":
            if form:
                addressing.settle(world, choice, trace, decision.move, None, None)
            trace["decision"] = "silence"
            if not choice["alternate"]:
                return None
            speaker, listener = choice["alternate"]
            choice = {
                **choice,
                "speaker": speaker,
                "listener": listener,
                "alternate": None,
            }
            continue
        with engine.begin() as conn:
            if session(conn, user, sid)["revision"] != rev:
                raise HTTPException(409, "stale_revision")
        writing = build_packet(world, choice, evidence, decision, chosen)
        if choice.get("group") and decision.move == "reply":
            writing["group"] = choice["group"]
            writing["earlier_answers"] = choice["earlier"]
        if shared and decision.move == "reply":
            writing["shared_question"] = shared["text"]
        if missing_topic and decision.move == "clarify":
            writing = conversation.clarify(writing)
        if (schedule or water) and decision.move == "reply":
            writing = (
                shift_packet(writing, schedule)
                if schedule
                else water_packet(writing, water)
            )
            entry["resolution"] = "schedule" if schedule else "table"
            trace["checks"].append(entry["resolution"])
            entry["recalled"] = None
            trace["memories"] = 0
        if shared and decision.move == "reply":
            entry["eligible"] += 1
            trace["memories"] += 1
            if not entry["recalled"]:
                entry["recalled"] = {
                    "minute": shared["at"],
                    "channel": "shared_question",
                    "source": packet["listener"],
                }
        if form:
            writing = addressing.wording(writing, form, decision.move)
            entry["resolution"] = "address_form"
            trace["checks"].append("address_scope")
        elif loan:
            writing = loans.wording(writing, loan, decision.move)
            entry["resolution"] = "loan"
            trace["checks"].append("loan")
            if decision.move == "reply" and "seen_at" in loan:
                trace["memories"] = entry["eligible"] = 1
                entry["recalled"] = {
                    "minute": loan["seen_at"],
                    "channel": "sighting",
                    "source": packet["resident"],
                }
        elif trip:
            writing = sightings.wording(writing, trip, decision.move)
            entry["resolution"] = "recent_trip"
            trace["checks"].append("sighting")
            if decision.move == "reply" and "at" in trip:
                trace["memories"] = entry["eligible"] = 1
                entry["recalled"] = {
                    "minute": trip["at"],
                    "channel": "sighting"
                    if trip["kind"] == "passing"
                    else "experience",
                    "source": packet["resident"],
                }
        elif decision.move == "decline" or entry.get("resolution") == "unverified":
            writing = {
                k: writing[k]
                for k in (
                    "resident",
                    "voice",
                    "listener",
                    "address",
                    "channel",
                    "move",
                    "intent",
                    "observations",
                )
            }
            writing.update(
                heard=choice["text"] if decision.move == "decline" else "",
                unverified=entry.get("resolution") == "unverified",
            )
        writing["numbered_report"] = (
            packet["numbered_report"] if decision.move == "reply" else None
        )
        if (
            secret_guard
            and not secret_guard["protected"]
            and decision.move == "reply"
        ):
            writing["secret_context"] = secret_guard["summary"]
        writing = order_for_kv_cache(writing, stage="writer")
        writing, writer_budget = enforce_token_budget(
            writing,
            limit=WRITER_TOKEN_LIMIT,
            list_key="observations",
            preserve_indices={0},
        )
        trace.setdefault("compiler", {})["writer"] = writer_budget
        guard = None if form else partial(addressing.permits, world, choice)
        line, failure, calls = write(settings, generator, writing, guard)
        if (
            line
            and secret_guard
            and not secret_guard["protected"]
            and secret_guard.get("newly_shared")
            and decision.move == "reply"
        ):
            secret_obj = next(
                (s for s in world.spec.secrets if s.id == secret_guard["secret_id"]),
                None,
            )
            if secret_obj:
                grant_secret(world, secret_obj, choice["listener"])
                development.experience(world, choice["speaker"], "confided")
        trace["calls"].extend(calls)
        trace["decision"] = "failure" if failure else "reply" if line else "silence"
        if form:
            addressing.settle(world, choice, trace, decision.move, line, failure)
        if (
            line
            and decision.move in ("agree_loan", "counter_loan")
            and not loans.agree(world, choice, loan, trace, decision.move)
        ):
            trace["decision"] = "failure"
            return "decision_invalid"
        if line and choice["channel"] == "call":
            phone.say(world, choice["speaker"], line, trace)
        elif line:
            if choice.get("group") and choice["second"] + discussion.seconds(line) > 60:
                trace["decision"] = "expired"
                return None
            world.emit(
                choice["channel"],
                choice["speaker"],
                line,
                choice["listener"],
                audience=choice["audience"],
                second=choice.get("second"),
            )
        return failure


def execute(engine, user, sid, command, steps, settings, generator):
    for index, step in enumerate(steps):
        rev = command.expected_revision + index
        trace = {"step": step["kind"], "bids": [], "calls": [], "revision": rev + 1}
        if step.get("planner"):
            trace["calls"].append(step["planner"])
        with engine.begin() as conn:
            row = session(conn, user, sid)
            if row["revision"] != rev:
                raise HTTPException(409, "stale_revision")
            world = World(PlayStart.model_validate(row["spec"]), row["state"])
            trace["started_at"] = world.state["at"]
            try:
                choice, pause = apply(world, step, trace)
            except Halt as exc:
                session(conn, user, sid, lock=True)
                finish(
                    conn,
                    sid,
                    command.id,
                    "failed" if str(exc) == "interpretation_failed" else "paused",
                    str(exc),
                    index,
                )
                return
        failure = None
        if world.personal:
            speaker, listener, intent = world.personal
            packet = personal_packet(world, speaker, listener, intent)
            pending_int = world.state.get("pending_intimacy") or {}
            eff_mode = consent_gate.effective_intimacy_mode(world.spec, world.state)
            packet["intimacy_mode"] = eff_mode
            if pending_int.get("stage"):
                packet["intimacy_stage"] = pending_int["stage"]
            if eff_mode == "adult_explicit" and pending_int.get("stage") in (
                "intimate_touch",
                "explicit_intimacy",
            ):
                packet["sensitivity"] = "adult_private"
            trace.update(
                speaker=speaker,
                listener=listener,
                intent=intent,
                channel="whisper",
                audience=sorted((speaker, listener)),
                address=packet["address"],
                memories=0,
                checks=[
                    "owner",
                    "revision",
                    "presence",
                    "boundary",
                    "address",
                    "disclosure",
                    "wording",
                ],
            )
            line, failure, calls = write(settings, generator, packet)
            trace["calls"].extend(calls)
            trace["decision"] = "failure" if failure else "reply"
            if line:
                publish(world, line)
            elif failure:
                world.state.pop("pending_intimacy", None)
        elif choice and choice.get("discussion"):
            failure = discussion.run(
                world,
                choice,
                trace,
                partial(
                    react,
                    engine,
                    user,
                    sid,
                    rev,
                    world,
                    settings=settings,
                    generator=generator,
                ),
            )
        elif choice:
            failure = react(
                engine, user, sid, rev, world, choice, trace, settings, generator
            )
            if trace.get("loan", {}).get("agreement") and index + 1 < len(steps):
                # Let the participant read the exact terms before any handoff.
                pause = "loan_pending"
        conversation.finish(world, step, trace)
        if step["kind"] in ("room", "whisper", "message", "send", "call"):
            phone.check(world)
            world.advance(1)
            if world.line_pause:
                pause = world.line_pause
        if pause in ("unanswered", "call_ended") and index + 1 < len(steps):
            phone.retain(world, steps[index + 1])
        trace.update(
            at=world.state["at"],
            scheduled_events=world.ticks,
            observations=len(world.receipts),
        )
        if world.social_log:
            trace["social"] = world.social_log
        if world.indoor_log:
            trace["indoor"] = world.indoor_log
        status = (
            "failed"
            if failure
            else "paused"
            if pause
            else "done"
            if index + 1 == len(steps)
            else "running"
        )
        with engine.begin() as conn:
            current = session(conn, user, sid, lock=True)
            pending = one(
                conn,
                "SELECT status,cursor FROM play_commands WHERE session_id=:sid AND id=:cid FOR UPDATE",
                sid=sid,
                cid=command.id,
            )
            if (
                current["revision"] != rev
                or pending["cursor"] != index
                or pending["status"] != "running"
                or current["actor"] != world.actor
            ):
                raise HTTPException(409, "stale_revision")
            run(
                conn,
                """UPDATE play_sessions SET state=:state,revision=:rev,updated_at=clock_timestamp() WHERE id=:sid""",
                sid=sid,
                state=Jsonb(world.snapshot()),
                rev=rev + 1,
            )
            record(conn, sid, rev + 1, world)
            run(
                conn,
                """INSERT INTO play_log(session_id,command_id,revision,trace)
                        VALUES(:sid,:cid,:rev,:trace)""",
                sid=sid,
                cid=command.id,
                rev=rev + 1,
                trace=Jsonb(trace),
            )
            finish(conn, sid, command.id, status, failure or pause, index + 1)
        if status != "running":
            return


def play_router(engine, owner, settings, generator):
    router = APIRouter(prefix="/api/play", tags=["play"])

    @router.get("")
    def saves(request: Request) -> list[PlaySave]:
        user = owner(request)
        with engine.begin() as conn:
            require(conn, user)
            return (
                run(
                    conn,
                    """SELECT id,actor,spec->'package'->>'name' AS name,updated_at,revision,
                    (SELECT p->>'name' FROM jsonb_array_elements(spec->'package'->'people') p WHERE p->>'id'=actor) AS actor_name
                FROM play_sessions WHERE owner=:user ORDER BY updated_at DESC""",
                    user=user,
                )
                .mappings()
                .all()
            )

    @router.post("")
    def start(request: Request, spec: PlayStart) -> PlayView:
        user = owner(request)
        people = {p.id for p in spec.package.people}
        consent_gate.assert_adults_only(spec.package)
        requested_mode = spec.intimacy_mode or spec.package.intimacy_mode or "general"
        if (
            spec.actor not in people
            or not valid_setup(spec)
            or spec.place not in {s.id for s in spec.package.places}
            or (
                spec.voices.keys()
                | spec.notes.keys()
                | spec.boundaries.keys()
                | spec.temperaments.keys()
                | set(spec.private_circle)
            )
            - people
            or any(
                m.owner not in people or m.contact not in people or m.owner == m.contact
                for m in spec.memories
            )
            or any(sum(m.owner == i for m in spec.memories) > 12 for i in people)
            or spec.goals.keys() - people
            or any(
                g.target_person and g.target_person not in people
                for glist in spec.goals.values()
                for g in glist
            )
            or any(
                s.owner not in people or (set(s.holders) - people)
                for s in spec.secrets
            )
            or spec.water.keys() - {s.id for s in spec.package.places}
            or any(s.zones and spec.water.get(s.id, 0) for s in spec.package.places)
            or any(
                len(v) > 400
                for v in [
                    *spec.voices.values(),
                    *spec.notes.values(),
                    *spec.boundaries.values(),
                ]
            )
        ):
            raise HTTPException(422, "invalid_setup")
        gate = spec.package.gate
        if (
            gate
            and gate.day == 1
            and gate.site == spec.place
            and spec.minute < gate.opens
        ):
            raise HTTPException(422, "closed")
        world = fresh(spec)
        payload = spec.model_dump(mode="json")
        with engine.begin() as conn:
            require(conn, user, writing=True)
            consent_gate.require_mode_access(conn, user, requested_mode)
            inserted = run(
                conn,
                """INSERT INTO play_sessions(id,owner,actor,spec,state)
                VALUES(:id,:user,:actor,:spec,:state) ON CONFLICT(id) DO NOTHING RETURNING id""",
                user=user,
                id=spec.id,
                actor=spec.actor,
                spec=Jsonb(payload),
                state=Jsonb(world.snapshot()),
            ).scalar()
            if inserted:
                record(conn, spec.id, 0, world)
            elif PlayStart.model_validate(session(conn, user, spec.id)["spec"]) != spec:
                raise HTTPException(409, "different_request")
            return view(conn, user, spec.id)

    @router.get("/{sid}")
    def load(request: Request, sid: UUID) -> PlayView:
        with engine.begin() as conn:
            return view(conn, owner(request), sid)

    @router.post("/{sid}/intimacy-mode")
    def update_intimacy_mode(
        request: Request, sid: UUID, body: IntimacyModeUpdate
    ) -> PlayView:
        user = owner(request)
        with engine.begin() as conn:
            row = session(conn, user, sid, lock=True)
            spec = PlayStart.model_validate(row["spec"])
            ceiling = consent_gate.creator_ceiling(spec)
            if ceiling == "general" and body.mode != "general":
                raise HTTPException(422, "policy_ceiling")
            consent_gate.require_mode_access(conn, user, body.mode)
            state = dict(row["state"])
            state["intimacy_mode"] = body.mode
            if body.mode == "general" and intimacy.active(World(spec, state)):
                state.pop("intimacy", None)
            run(
                conn,
                "UPDATE play_sessions SET state=:state, revision=revision+1, updated_at=clock_timestamp() WHERE id=:sid",
                sid=sid,
                state=Jsonb(state),
            )
            return view(conn, user, sid)

    @router.get("/{sid}/memories/{viewer}")
    def inspect(request: Request, sid: UUID, viewer: str) -> list[PlayEvent]:
        with engine.begin() as conn:
            row = session(conn, owner(request), sid, lock=True)
            if viewer not in row["state"]["people"]:
                raise HTTPException(404, "not_found")
            return observations(conn, sid, viewer)

    @router.post("/{sid}/commands")
    def submit(request: Request, sid: UUID, command: PlayCommand) -> PlayView:
        user = owner(request)
        payload = command.model_dump(mode="json")
        with engine.begin() as conn:
            row = session(conn, user, sid, lock=True)
            previous = run(
                conn,
                "SELECT request FROM play_commands WHERE session_id=:sid AND id=:cid",
                sid=sid,
                cid=command.id,
            ).scalar()
            if previous:
                if previous != payload:
                    raise HTTPException(409, "different_request")
                return view(conn, user, sid)
            if row["revision"] != command.expected_revision:
                raise HTTPException(409, "stale_revision")
            if run(
                conn,
                "SELECT 1 FROM play_commands WHERE session_id=:sid AND status='running'",
                sid=sid,
            ).scalar():
                raise HTTPException(409, "turn_active")
            spec = PlayStart.model_validate(row["spec"])
            if command.continue_from:
                last = (
                    run(
                        conn,
                        """SELECT * FROM play_commands WHERE session_id=:sid
                       ORDER BY created_at DESC LIMIT 1""",
                        sid=sid,
                    )
                    .mappings()
                    .first()
                )
                if (
                    not last
                    or last["id"] != command.continue_from
                    or command.channel != "room"
                    or command.target
                    not in conversation.choices(World(spec, row["state"]), last)
                ):
                    raise HTTPException(409, "stale_choice")
                steps = last["plan"][last["cursor"] :]
                if command.text != '"' + steps[0]["raw"] + '"':
                    raise HTTPException(409, "different_request")
                steps[0].pop("planner", None)
                steps[0].update(target=command.target, clarified=True)
            else:
                steps = plan(command, spec.package, row["state"].get("phone_call"))
            run(
                conn,
                """INSERT INTO play_commands(session_id,id,request,plan)
                VALUES(:sid,:cid,:request,:plan)""",
                sid=sid,
                cid=command.id,
                request=Jsonb(payload),
                plan=Jsonb(steps),
            )
        try:
            if not command.continue_from:
                steps = interpret(
                    steps,
                    spec.package,
                    settings,
                    generator,
                    state=row["state"],
                    actor=spec.actor,
                )
            if steps[0].get("planner"):
                with engine.begin() as conn:
                    current = session(conn, user, sid, lock=True)
                    if current["revision"] != command.expected_revision:
                        raise HTTPException(409, "stale_revision")
                    if not run(
                        conn,
                        """UPDATE play_commands SET plan=:plan
                                     WHERE session_id=:sid AND id=:cid AND status='running' AND cursor=0""",
                        plan=Jsonb(steps),
                        sid=sid,
                        cid=command.id,
                    ).rowcount:
                        raise HTTPException(409, "stale_revision")
            execute(engine, user, sid, command, steps, settings, generator)
        except Exception:
            with engine.begin() as conn:
                run(
                    conn,
                    """UPDATE play_commands SET status='interrupted',reason='interrupted'
                    WHERE session_id=:sid AND id=:cid AND status='running'""",
                    sid=sid,
                    cid=command.id,
                )
            raise
        with engine.begin() as conn:
            return view(conn, user, sid)

    return router

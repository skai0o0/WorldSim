"""Explicit, bounded continuation of a participant's own day and the following day."""

from fastapi import HTTPException

from ..life.state import digest
from .decisions import OPTIONS, BranchDay, Pending, choices, ledger
from .dialogue import appearance

CLOSE = 21 * 60
PERSONAL = {
    "depart",
    "clock_in",
    "return_home",
    "wake",
    "sleep",
    "rest",
    "study",
    "savings",
    "craft",
    "appointment",
    "stay_home",
    "turn_back",
}


def available(row):
    state, origin = row["state"], row["origin"]
    return (
        not state.get("schedule")
        and not state.get("pending")
        and not choices(state)
        and origin["day"] < 30
        and 720 <= origin["minute"] + state["elapsed"] // 60 < 1440
        and state.get("ended") in (None, "actor_required", "listener_left")
    )


class ScheduleDay(BranchDay):
    """Reuse the authenticated meeting prefix. Only later choices belong to this run."""

    def __init__(self, world, previous, origin, saved, cutoff, remaining):
        super().__init__(world, previous, origin, saved.get("answers", []))
        if self.day != origin.day:
            self.start_minute = -1
        self.cutoff = cutoff
        self.remaining = remaining
        self.absent = False
        self.unread = False

    def active(self, actor):
        return actor == self.actor and self.minute > self.cutoff

    def ask(self, kind, other=None, *, actions=None, **details):
        if self.minute <= self.cutoff:
            answer = super().ask(kind, other, **details)
        else:
            question = {
                "day": self.day,
                "minute": self.minute,
                "kind": kind,
                "other": other,
                "actions": list(actions or OPTIONS[kind]),
                **details,
            }
            if not self.remaining:
                raise Pending(question)
            step = self.remaining.pop(0)
            answer = step["action"]
            if step["question"] != question or answer not in question["actions"]:
                raise HTTPException(409, "decision_changed")
        if kind == "inbox" and answer == "unread":
            self.unread = True
        return answer

    def pending_message(self, actor):
        # An explicitly unopened message remains on the device overnight.
        if actor == self.actor and self.unread:
            return None
        return super().pending_message(actor)

    def read(self, actor, sender, intent):
        # A reminder falling at bedtime cannot wake or read for the participant.
        if self.active(actor) and self.residents[actor]["activity"] == "sleep":
            self.unread = True
            return
        super().read(actor, sender, intent)

    def evening_plan(self, actor):
        plan, basis = super().evening_plan(actor)
        if not self.active(actor):
            return plan, basis
        options = ["rest"] if plan == "rest" else ["rest", plan]
        return self.ask("evening", actions=options), "participant"

    def sleep(self, actor):
        if self.active(actor):
            self.ask("night", actions=["sleep"])
        super().sleep(actor)

    def appointment(self, actor):
        if (
            self.active(actor)
            and self.ask("appointment", actions=["attend", "skip_appointment"])
            != "attend"
        ):
            return
        super().appointment(actor)

    def share_gate_news(self, actor, listener):
        return (
            not self.active(actor)
            or self.ask("gate_report", listener, actions=["tell", "quiet"]) == "tell"
        )

    def thank(self, manager, actor):
        if self.active(manager):
            if actor not in self.residents[manager]["ties"]:
                return
            # Witnessing attendance is independent of the manager's response.
            self.record(
                "attendance",
                manager,
                target=actor,
                seen={manager: self.observe(manager, "present", actor, "sight")},
            )
            if self.ask("thanks", actor, actions=["thank", "quiet"]) == "thank":
                self.record(
                    "thanks",
                    manager,
                    target=actor,
                    basis="participant",
                    seen={
                        actor: self.observe(
                            actor,
                            "thanks",
                            manager,
                            "speech",
                            **self.address(manager, actor),
                        )
                    },
                )
            return
        super().thank(manager, actor)

    def leave(self, actor, destination):
        if self.active(actor):
            person = self.people[actor]
            if destination == person.home:
                self.record("off_duty", actor, changes={actor: {"activity": "rest"}})
                self.ask("return", actions=["go_home"], site=destination)
            else:
                shift = self.shifts[actor]
                answer = self.ask(
                    "commute",
                    shift.id if actor != shift.id else None,
                    actions=["go_work", "stay_home"],
                    site=destination,
                    start=shift.start,
                    finish=shift.finish,
                )
                if answer == "stay_home":
                    self.absent = True
                    self.record("stay_home", actor, basis="participant")
                    return
        super().leave(actor, destination)

    def wait_outside(self, actor, destination):
        super().wait_outside(actor, destination)
        if not self.active(actor):
            return
        if (
            self.ask("locked", actions=["wait_gate", "turn_back"], site=destination)
            == "turn_back"
        ):
            self.absent = True
            home = self.people[actor].home
            self.record(
                "turn_back",
                actor,
                basis="participant",
                changes={actor: {"activity": "walk", "destination": home}},
            )
            travel = self.sites[home].walk + self.sites[destination].walk
            self.schedule(self.minute + travel, 1, actor, self.arrive, home)

    def arrive(self, actor, destination):
        if (
            self.active(actor)
            and self.absent
            and destination == self.people[actor].work
        ):
            return
        super().arrive(actor, destination)

    def finish(self, actor):
        if not self.active(actor) or not self.absent:
            return super().finish(actor)
        x = self.exchange
        if (
            x
            and self.day == x.day
            and x.cover == actor
            and self.state["exchange"] == "confirmed"
        ):
            receipt = self.observe(actor, "missed", actor, target=x.worker, due=x.day)
            self.record(
                "missed",
                actor,
                target=x.worker,
                basis="attendance",
                seen={actor: receipt},
                world={"exchange": "missed"},
                changes={
                    actor: {"commitment": {"status": "missed", "source": receipt}}
                },
            )
        # No work, wages, manager thanks or inferred motive.

    def wake(self, actor):
        super().wake(actor)
        x = self.exchange
        if (
            x
            and actor == x.cover
            and self.day == x.day
            and self.state["exchange"] == "confirmed"
        ):
            self.schedule(self.people[x.worker].start, 5, x.manager, self.check_desk)

    def check_desk(self, manager):
        if not self.active(self.actor) or not self.on_duty(manager):
            return
        x = self.exchange
        kind = "cover_present" if self.state["slot"] == x.cover else "cover_missing"
        self.record(
            "check_desk",
            manager,
            target=x.cover,
            seen={
                manager: self.observe(
                    manager, kind, manager, "sight", target=x.cover, due=x.day
                )
            },
        )


def records(saved, person):
    """Project only this person's evidence or their own physical actions."""
    # Pauses can last several seconds inside one queue minute.
    offsets = {
        step["event_index"]: step
        for step in saved.get("commands", [])
        if "event_index" in step
    }
    stamp = None
    for index, event in enumerate(saved.get("events", [])):
        stamp = offsets.get(index, stamp)
        receipt = event["seen"].get(person)
        own = event["actor"] == person
        if not receipt and not (own and event["kind"] in PERSONAL):
            continue
        fields = event["changes"].get(person, {})
        yield {
            "day": event["day"],
            "minute": event["minute"],
            "second": stamp["second"]
            if stamp
            and (stamp["day"], stamp["minute"]) == (event["day"], event["minute"])
            else 0,
            "kind": receipt["kind"] if receipt else event["kind"],
            "site": fields.get("place") or fields.get("destination"),
            "receipt": receipt,
            "worked": fields.get("worked") if event["kind"] == "wages" else None,
        }


def advance_schedule(row, source, command):
    world, previous, events, origin, _ = source
    state = row["state"]
    prior = state.get("schedule")
    question = prior["view"]["question"] if prior else None
    if prior:
        if prior.get("talk", {}).get("pending"):
            raise HTTPException(409, "reply_pending")
        if not question or command.action not in question["actions"]:
            raise HTTPException(409, "choice_required")
    elif command.action != "start" or not available(row):
        raise HTTPException(409, "schedule_unavailable")
    cutoff = origin.minute + state["elapsed"] // 60
    step = {
        **command.model_dump(mode="json"),
        "question": question,
        "day": question["day"] if question else origin.day,
        "minute": question["minute"] if question else cutoff,
        "other": question.get("other") if question else None,
        "second": prior["view"].get("second", 0) if prior else state["elapsed"] % 60,
        "event_index": len(prior["events"]) if prior else 0,
    }
    commands = [*(prior["commands"] if prior else []), step]
    remaining = commands[1:]
    saved = ledger(state)
    prefix = (
        events[: saved["index"]] + saved["events"]
        if saved
        else [e for e in events if e["minute"] <= cutoff]
    )
    journal = []
    pending = None
    for offset in (0, 1):
        day = ScheduleDay(
            world,
            previous,
            origin,
            saved if offset == 0 else {},
            cutoff if offset == 0 else -1,
            remaining,
        )
        try:
            day.run(until=1440 if offset == 0 else CLOSE)
        except Pending as signal:
            pending = signal.question
        if offset == 0:
            original = [e for e in day.events if e["minute"] <= cutoff]
            if day.cursor != len(day.answers) or digest(original) != digest(prefix):
                raise HTTPException(409, "decision_changed")
            journal.extend(day.events[len(original) :])
        else:
            journal.extend(day.events)
        if pending:
            break
        previous = day.state

    committed = prior["events"] if prior else []
    if remaining or digest(journal[: len(committed)]) != digest(committed):
        raise HTTPException(409, "decision_changed")
    person = day.residents[origin.actor]
    minute = day.minute if pending else CLOSE
    view = {
        "day": day.day,
        "minute": minute,
        "second": step["second"]
        if (day.day, minute) == (step["day"], step["minute"])
        else 0,
        "question": pending,
        "body": appearance(person),
        "place": person["place"],
        "destination": person["destination"],
        "cash": person["cash"],
        "energy": person["energy"],
        "hunger": person["hunger"],
        "unread": bool(person["message"]),
        "commitment": (person["commitment"] or {}).get("status"),
    }
    return {
        "commands": commands,
        "events": journal,
        "view": view,
        "state_hash": digest(day.state),
        "reports": prior.get("reports", {})
        if prior and (day.day, minute) == (step["day"], step["minute"])
        else {},
    }


def schedule_view(state, actor, contacts, turns):
    if not (saved := state.get("schedule")):
        return None
    talk = saved.get("talk", {})
    return {
        **saved["view"],
        **contacts,
        "turns": turns,
        "listener": talk.get("listener"),
        "due": (talk.get("pending") or {}).get("due"),
        "actions": saved["commands"],
        "records": list(records(saved, actor)),
    }

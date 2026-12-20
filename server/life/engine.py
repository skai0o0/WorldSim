"""A single bounded local day. Queue order is independent of execution speed."""

import heapq
from collections import defaultdict
from datetime import timedelta

from .access import Access
from .psychology import adjust_needs, choose_leisure_activity
from .social import Social
from .state import ENGINE, SUPPORTED, digest, reduce_event


class Day(Social, Access):
    def __init__(self, package, state, engine=ENGINE):
        if engine not in SUPPORTED:
            raise ValueError("unknown_engine")
        self.engine = engine
        self.package = package
        self.people = package.effective_people()
        self.forms = {(b.actor, b.target): b.forms for b in package.bonds if b.forms}
        self.sites = {s.id: s for s in package.places}
        self.state = state
        self.residents = state["people"]
        self.day = state["day"] + 1
        self.weekday = (package.start_date + timedelta(days=self.day - 1)).weekday()
        self.events = []
        self.queue = []
        self.minute = 0
        self.shifts = {}
        self.delayed = {}
        gate = package.gate
        self.gate = (
            gate
            if engine in ("life_v3", "life_v4") and gate and gate.day == self.day
            else None
        )
        self.exchange = package.exchange
        self.orders = {}

    def schedule(self, minute, phase, actor, callback, *args):
        if not self.minute <= minute < 1440:
            raise ValueError("event_outside_day")
        heapq.heappush(self.queue, (minute, phase, actor, callback.__name__, args))

    def record(
        self,
        kind,
        actor=None,
        *,
        target=None,
        basis="",
        options=(),
        changes=None,
        world=None,
        seen=None,
    ):
        if len(self.events) >= 64 * len(self.people):
            raise ValueError("event_limit")
        event = {
            "day": self.day,
            "seq": len(self.events) + 1,
            "minute": self.minute,
            "kind": kind,
            "actor": actor,
            "target": target,
            "basis": basis,
            "options": list(options),
            "changes": changes or {},
            "world": world or {},
            "seen": seen or {},
        }
        reduce_event(self.state, event)
        self.events.append(event)

    def observe(self, owner, kind, source, channel="personal", **details):
        return dict(
            number=self.residents[owner]["observations"] + 1,
            day=self.day,
            minute=self.minute,
            kind=kind,
            source=source,
            channel=channel,
            **details,
        )

    def change_tie(self, owner, toward, receipt, **deltas):
        ties = self.residents[owner]["ties"]
        old = ties[toward]
        values = {k: min(100, max(0, old[k] + v)) for k, v in deltas.items()}
        return {**ties, toward: {**old, **values, "source": receipt}}

    def run(self, *, until=1440):
        self.record(
            "open_day",
            world={
                "day": self.day,
                "meals": {s.id: s.meals for s in self.sites.values()},
            },
        )
        for p in self.people.values():
            if self.engine == "life_v4":
                travel = self.sites[p.home].walk + self.sites[p.work].walk
                sh_start, sh_finish = p.effective_hours()
                wake_at = (
                    p.wake_minute
                    if p.wake_minute is not None
                    else min(390, max(180, sh_start - travel - 15))
                )
                sleep_at = (
                    p.sleep_minute
                    if p.sleep_minute is not None
                    else max(1350, min(1435, sh_finish + travel + 10))
                )
                personal_at = (
                    min(1260, sleep_at - 20)
                    if sh_finish <= 1220
                    else max(wake_at + 20, sh_start - travel - 30)
                )
                self.schedule(wake_at, 0, p.id, self.wake)
                if wake_at < personal_at < sleep_at:
                    self.schedule(personal_at, 5, p.id, self.personal_time)
                self.schedule(sleep_at, 0, p.id, self.sleep)
            else:
                self.schedule(390, 0, p.id, self.wake)
                self.schedule(1260, 5, p.id, self.personal_time)
                self.schedule(1350, 0, p.id, self.sleep)
        if self.package.report and self.day == 1:
            report = self.package.report
            self.schedule(
                405, 0, report.speaker, self.send, report.listener, "loan_report"
            )
        x = self.exchange
        if x and self.day == x.day - 1:
            self.schedule(720, 1, x.worker, self.send, x.cover, "cover_request")
        self.schedule(760, 3, "", self.lunch)
        while self.queue and self.queue[0][0] <= until:
            self.minute, _, actor, method, args = heapq.heappop(self.queue)
            getattr(self, method)(actor, *args)
        if until < 1440:
            return self.events
        self.minute = 1440
        if any(
            r["place"] != self.people[i].home
            or r["activity"] != "sleep"
            or self.pending_message(i)
            for i, r in self.residents.items()
        ):
            raise ValueError("unfinished_day")
        self.record("pause")
        return self.events

    def pending_message(self, actor):
        return self.residents[actor]["message"]

    def wake(self, actor):
        p, r = self.people[actor], self.residents[actor]
        x = self.exchange
        shift = p if p.day_off != self.weekday else None
        if x and self.day == x.day and self.state["exchange"] == "confirmed":
            if actor == x.worker:
                shift = None
                self.schedule(self.people[x.worker].start, 4, actor, self.appointment)
            elif actor == x.cover:
                shift = self.people[x.worker]
        if shift:
            self.shifts[actor] = shift
            travel = self.sites[p.home].walk + self.sites[p.work].walk
            sh_start, sh_finish = (
                shift.effective_hours()
                if self.engine == "life_v4"
                else (shift.start, shift.finish)
            )
            self.schedule(sh_start - travel, 0, actor, self.leave, p.work)
            self.schedule(sh_finish, 0, actor, self.finish)
        elif self.engine == "life_v4":
            self._schedule_day_off_outing(actor)
        self.record(
            "wake",
            actor,
            basis="duty" if shift else "free",
            changes={
                actor: {
                    "activity": "rest",
                    "energy": min(100, r["energy"] + 62),
                    "hunger": 35,
                    "worked": 0,
                }
            },
        )

    def _schedule_day_off_outing(self, actor):
        p, r = self.people[actor], self.residents[actor]
        if r.get("social", 55) >= 50 or r["energy"] < 45:
            return
        candidates = [s.id for s in self.package.places if s.id != p.home]
        if not candidates:
            return
        idx = int(digest([self.package.seed, self.day, actor, "outing"])[:8], 16) % len(
            candidates
        )
        dest = candidates[idx]
        if self.minute < 600:
            self.schedule(600, 0, actor, self.leave, dest)
            self.schedule(960, 0, actor, self.leave, p.home)

    def leave(self, actor, destination):
        p, r = self.people[actor], self.residents[actor]
        if self.engine != "life_v4" and r["place"] != (
            p.home if destination == p.work else p.work
        ):
            raise ValueError("invalid_departure")
        if r["place"] is None:
            raise ValueError("invalid_departure")
        travel = self.sites[r["place"]].walk + self.sites[destination].walk
        self.record(
            "depart",
            actor,
            basis="commute",
            changes={
                actor: {
                    "activity": "walk",
                    "place": None,
                    "destination": destination,
                    "outfit": p.outfit,
                    "energy": max(0, r["energy"] - 4),
                }
            },
        )
        self.schedule(self.minute + travel, 1, actor, self.arrive, destination)

    def arrive(self, actor, destination):
        p, r = self.people[actor], self.residents[actor]
        if r["destination"] != destination or r["place"] is not None:
            raise ValueError("invalid_arrival")
        work = destination == p.work
        if work and self.gate and destination == self.gate.site:
            if self.minute < self.gate.opens:
                self.wait_outside(actor, destination)
                return
            if actor in self.delayed:
                self.record(
                    "gate_open",
                    actor,
                    seen={
                        actor: self.observe(actor, "gate_open", actor, site=destination)
                    },
                )
            elif self.gate.relay != "off":
                self.schedule(self.minute + 1, 4, actor, self.hear_about_gate)
        outfit = p.outfit + " · " + p.uniform if work else p.outfit
        self.record(
            "clock_in" if work else "return_home",
            actor,
            changes={
                actor: {
                    "place": destination,
                    "destination": None,
                    "activity": "work" if work else "rest",
                    "outfit": outfit,
                }
            },
        )
        x = self.exchange
        if not work or not x or p.work != self.people[x.worker].work:
            return
        if self.day == x.day - 1:
            self.schedule(self.minute, 2, actor, self.read_board)
        if (
            self.day == x.day
            and self.state["exchange"] == "confirmed"
            and actor == x.cover
        ):
            self.schedule(self.minute, 3, actor, self.start_cover)

    def finish(self, actor):
        p, r = self.people[actor], self.residents[actor]
        shift = self.shifts[actor]
        sh_start, sh_finish = (
            shift.effective_hours()
            if self.engine == "life_v4"
            else (shift.start, shift.finish)
        )
        if (
            r["place"] != p.work
            or r["activity"] != "work"
            or self.minute != sh_finish
        ):
            raise ValueError("invalid_attendance")
        minutes = sh_finish - sh_start - r["worked"] - self.delayed.get(actor, 0)
        extra = {}
        if self.engine == "life_v4":
            coworkers = any(
                i != actor and other["place"] == p.work
                for i, other in self.residents.items()
            )
            extra = {
                "stress": min(100, r.get("stress", 20) + max(2, minutes // 120)),
                "social": min(
                    100,
                    max(0, r.get("social", 55) + (3 if coworkers else -2)),
                ),
            }
        changes = {
            actor: {
                "cash": r["cash"] + p.wage,
                "energy": max(0, r["energy"] - minutes // 11),
                "worked": minutes,
                "hunger": min(100, r["hunger"] + minutes // 14),
                **extra,
            }
        }
        receipt = self.observe(actor, "wages", actor, amount=p.wage)
        self.record(
            "wages", actor, basis="attendance", changes=changes, seen={actor: receipt}
        )
        x = self.exchange
        if x and self.day == x.day and actor == x.cover and self.state["slot"] == actor:
            complete = self.observe(actor, "kept", actor, target=x.worker)
            self.record(
                "kept",
                actor,
                target=x.worker,
                basis="attendance",
                changes={actor: {"commitment": {"status": "kept", "source": complete}}},
                seen={actor: complete},
                world={"exchange": "kept", "slot": None},
            )
            if self.on_duty(x.manager):
                self.thank(x.manager, actor)
        self.leave(actor, p.home)

    def on_duty(self, actor):
        return (
            self.residents[actor]["place"] == self.people[actor].work
            and self.residents[actor]["activity"] == "work"
            and actor in self.shifts
            and self.minute < self.shifts[actor].finish
        )

    def collect_orders(self, diners):
        """Autonomous diners order by default. An encounter can pause here."""

    def lunch(self, _):
        # Collect intentions before settling scarce portions. No access to stock at choice time.
        diners = defaultdict(list)
        leaving = {
            actor
            for minute, _, actor, method, _ in self.queue
            if minute <= self.minute + 15
            and method in ("leave", "finish", "appointment")
        }
        for actor, r in self.residents.items():
            if (
                actor not in leaving
                and r["place"]
                and r["activity"] in ("work", "rest")
                and r["hunger"] >= 30
            ):
                diners[r["place"]].append(actor)
        self.collect_orders(diners)
        for place in sorted(diners):
            order = sorted(
                diners[place],
                key=lambda a: digest([self.package.seed, self.day, place, a]),
            )
            for actor in order:
                self.buy(actor, place)
            missing = [a for a in order if self.residents[a]["activity"] != "meal"]
            if self.engine == "life_v1":
                for actor in missing:
                    self.offer_share(actor, order)
                continue
            # A diner notices familiar people without a portion. Only their own
            # recent experiences can change whom they approach first.
            for helper in order:
                person = self.residents[helper]
                if (
                    person["activity"] != "meal"
                    or helper not in self.orders
                    or person["hunger"] != 5
                ):
                    continue
                remembered = {
                    e["source"]: e
                    for e in person["memory"]
                    if e["kind"] == "shared"
                    and e.get("role") == "received"
                    and 0 < self.day - e["day"] < 5
                }
                declined = {
                    e["source"]
                    for e in person["memory"]
                    if e["kind"] == "decline" and self.day - e["day"] <= 1
                }
                candidates = [
                    i for i in missing if i in person["ties"] and i not in declined
                ]
                for actor in sorted(candidates, key=lambda i: i not in remembered):
                    if self.offer_share(actor, [helper], remembered.get(actor)):
                        missing.remove(actor)
                        break

    def buy(self, actor, place):
        r = self.residents[actor]
        price = self.package.meal_price
        if r["place"] != place:
            return
        remaining = self.state["meals"][place]
        if r["cash"] < price or not remaining:
            reason = "no_funds" if r["cash"] < price else "sold_out"
            self.miss_meal(actor, place, reason)
            return
        self.orders[actor] = r["activity"]
        self.record(
            "buy",
            actor,
            basis="hungry",
            options=["buy", "wait"],
            changes={
                actor: {
                    "activity": "meal",
                    "cash": r["cash"] - price,
                    "hunger": 5,
                    "energy": min(100, r["energy"] + 6),
                }
            },
            world={"meals": {**self.state["meals"], place: remaining - 1}},
            seen={actor: self.observe(actor, "buy", place, amount=price)},
        )
        self.schedule(self.minute + 15, 0, actor, self.resume)

    def miss_meal(self, actor, place, reason):
        r = self.residents[actor]
        extra = (
            {"stress": min(100, r.get("stress", 20) + 8)}
            if self.engine == "life_v4"
            else {}
        )
        self.record(
            "no_meal",
            actor,
            basis=reason,
            options=["buy", "wait"],
            changes={
                actor: {
                    "hunger": r["hunger"] + 32,
                    "energy": max(0, r["energy"] - 18),
                    **extra,
                }
            },
            seen={actor: self.observe(actor, reason, place)},
        )

    def willing_to_share(self, helper, actor):
        return self.residents[helper]["ties"][actor]["friction"] <= 20

    def same_area(self, a, b):
        """The daily preview treats each site as a single space."""
        return self.residents[a]["place"] == self.residents[b]["place"]

    def willing_to_accept(self, actor, helper):
        r = self.residents[actor]
        return r["hunger"] >= 55 and r["ties"][helper]["friction"] <= 20

    def offer_share(self, actor, order, memory=None):
        recipient = self.residents[actor]
        for helper in order:
            other = self.residents[helper]
            if (
                actor not in other["ties"]
                or helper not in recipient["ties"]
                or not self.same_area(helper, actor)
                or other["activity"] != "meal"
                or other["hunger"] != 5
                or other["energy"] < 45
            ):
                continue
            cue = self.observe(helper, "without_lunch", actor, "sight")
            if memory:
                cue["recalled"] = memory["number"]
            if not self.willing_to_share(helper, actor):
                self.record(
                    "withhold",
                    helper,
                    target=actor,
                    basis="distance",
                    options=["share", "withhold"],
                    seen={helper: cue},
                )
                continue
            # Both people choose. Hunger is private to the recipient.
            offer = self.observe(actor, "offer", helper, "sight")
            if (helper, actor) in self.forms:
                terms = self.address(helper, actor)
                if "usage" in terms:
                    offer.update(terms, channel="quiet")
                    cue.update(terms)
            self.record(
                "offer",
                helper,
                target=actor,
                basis="reciprocity" if memory else "spare_food",
                options=["share", "withhold"],
                seen={
                    helper: cue,
                    actor: offer,
                },
            )
            if not self.willing_to_accept(actor, helper):
                self.record(
                    "decline",
                    actor,
                    target=helper,
                    options=["accept", "decline"],
                    seen={helper: self.observe(helper, "decline", actor, "sight")},
                )
                return True
            self.orders[actor] = recipient["activity"]
            receipt = self.observe(actor, "shared", helper, "sight")
            giver = self.observe(helper, "shared", actor, "sight")
            if self.engine != "life_v1":
                receipt["role"] = "received"
                giver["role"] = "gave"
            ties = self.change_tie(actor, helper, receipt, closeness=1)
            extra_actor = (
                {
                    "stress": max(0, recipient.get("stress", 20) - 5),
                    "social": min(100, recipient.get("social", 55) + 8),
                }
                if self.engine == "life_v4"
                else {}
            )
            extra_helper = (
                {"social": min(100, other.get("social", 55) + 6)}
                if self.engine == "life_v4"
                else {}
            )
            self.record(
                "shared",
                actor,
                target=helper,
                basis="hungry",
                options=["accept", "decline"],
                changes={
                    actor: {
                        "activity": "meal",
                        "hunger": 30,
                        "ties": ties,
                        "energy": min(100, recipient["energy"] + 12),
                        **extra_actor,
                    },
                    helper: {"hunger": 30, **extra_helper},
                },
                seen={
                    actor: receipt,
                    helper: giver,
                },
            )
            self.schedule(self.minute + 15, 0, actor, self.resume)
            return True
        return False

    def resume(self, actor):
        r = self.residents[actor]
        if r["activity"] != "meal":
            return
        previous = self.orders.pop(actor)
        self.record(
            "resume",
            actor,
            changes={
                actor: {
                    "activity": previous,
                    "worked": r["worked"] + (15 if previous == "work" else 0),
                }
            },
        )

    def evening_plan(self, actor):
        p, r = self.people[actor], self.residents[actor]
        if self.engine == "life_v4":
            return choose_leisure_activity(p, r, self.package.meal_price)
        pursuit = p.pursuit
        if r["place"] != p.home or r["energy"] < 30 or r["hunger"] >= 85:
            pursuit, reason = "rest", "fatigue"
        elif pursuit == "savings" and r["cash"] < self.package.meal_price + 20000:
            pursuit, reason = "rest", "reserve"
        else:
            reason = "goal"
        return pursuit, reason

    def personal_time(self, actor):
        p, r = self.people[actor], self.residents[actor]
        options = [p.pursuit, "rest"]
        pursuit, reason = self.evening_plan(actor)
        amount = 20000 if pursuit == "savings" else 0
        self.record(
            pursuit,
            actor,
            basis=reason,
            options=options,
            changes={
                actor: {
                    "activity": pursuit,
                    "cash": r["cash"] - amount,
                    "energy": min(100, r["energy"] + 12)
                    if pursuit == "rest"
                    else r["energy"] - 12,
                    "progress": r["progress"]
                    + (amount if amount else int(pursuit != "rest")),
                }
            },
        )

    def sleep(self, actor):
        r = self.residents[actor]
        extra = {}
        if self.engine == "life_v4":
            probe = {"stress": r.get("stress", 20), "social": r.get("social", 55)}
            adjust_needs(probe, stress_delta=-10, social_delta=-3)
            extra = probe
        self.record(
            "sleep",
            actor,
            changes={
                actor: {
                    "activity": "sleep",
                    "energy": max(0, r["energy"] - 12),
                    **extra,
                }
            },
        )

    def appointment(self, actor):
        self.record(
            "appointment",
            actor,
            basis="free",
            changes={actor: {"activity": "appointment"}},
        )
        self.schedule(self.minute + 60, 1, actor, self.return_to_rest)

    def return_to_rest(self, actor):
        self.record("resume", actor, changes={actor: {"activity": "rest"}})

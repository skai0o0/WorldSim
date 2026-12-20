"""Resume the neighborhood queue between player commands. The player has no NPC callback."""

import heapq
from datetime import datetime, time, timedelta, timezone

from ..life.engine import Day
from ..life.state import describe, initial
from . import (
    addressing,
    courtship,
    development,
    loans,
    phone,
    relationships,
    routines,
    rumors,
    space,
)
from .contracts import PlayerCard, PlayEvent

VISIBLE = {
    "clock_in": "tới nhận ca.",
    "return_home": "về tới nhà.",
    "depart": "đi khỏi đây.",
    "buy": "lấy một phần cơm.",
    "sleep": "đi ngủ.",
    "wake": "thức dậy.",
    "study": "mở sách ra học.",
    "craft": "tiếp tục làm đồ thủ công.",
    "shared": "chia phần ăn.",
}


def fresh(spec):
    state = initial(spec.package)
    state.update(
        at=0,
        inbox=[],
        draft=None,
        last_initiative=-60,
        water=spec.water.copy(),
        glass=None,
    )
    state["people"][spec.actor].update(
        place=None, activity="rest", energy=94, hunger=35
    )
    world = World(spec, state)
    world.advance(spec.minute)
    world.me.update(place=spec.place)
    area = space.label(world, spec.actor)
    site = world.sites[spec.place].name
    world.emit("enter", spec.actor, f"Đang ở {site}" + (f" · {area}." if area else "."))
    return world


class World(Day):
    def __init__(self, spec, state):
        self.spec, self.actor = spec, spec.actor
        self.receipts = []
        self.social_log = []
        self.indoor_log = []
        self.journeys = state.setdefault("journeys", {})
        self.personal = None
        self.line_pause = None
        self.dialing = False
        self.due = state.setdefault("pending_threads", {})
        self.ticks = 0
        state.setdefault("water", {})
        state.setdefault("glass", None)
        package = spec.package
        x, report = package.exchange, package.report
        if x and self.actor in (x.cover, x.worker, x.manager):
            package = package.model_copy(update={"exchange": None})
        if report and self.actor in (report.speaker, report.listener):
            package = package.model_copy(update={"report": None})
        schedule = state.pop("schedule", None)
        if schedule is not None:
            state["day"] -= 1
        super().__init__(package, state)
        space.initialize(self)
        development.initialize(self)
        courtship.initialize(self)
        self.me = self.residents[self.actor]
        if schedule is None:
            self.run(until=0)
        else:
            state["day"] = self.day
            self.minute = state["at"] % 1440
            self.shifts = {i: self.people[v] for i, v in schedule["shifts"].items()}
            self.delayed = schedule["delayed"]
            self.orders = schedule["orders"]
            self.events = schedule["sources"]
            self.queue = [
                (m, n, a, k, tuple(args)) for m, n, a, k, args in schedule["queue"]
            ]
            heapq.heapify(self.queue)
        if self.minute < 1230 and not any(
            k == "evening" for _, _, _, k, _ in self.queue
        ):
            self.schedule(1230, 4, "", self.evening)

    def evening(self, _):
        relationships.evening(self)

    def line_timeout(self, _, started_at, phase):
        phone.expire(self, started_at, phase)

    def reconsider_call(self, _, other, missed_at):
        phone.reconsider(self, other, missed_at)

    def expire_offer(self, _, a, b, at):
        courtship.expire_offer(self, a, b, at)

    def expire_contact(self, _, at):
        courtship.expire_contact(self, at)

    def finish_visit(self, actor, other):
        for resident in (actor, other):
            if (
                resident != self.actor
                and self.residents[resident]["activity"] == "visit"
            ):
                self.residents[resident]["activity"] = "rest"
        if relationships.together(self, actor, other):
            relationships.contact(self, actor, other, "company")
            rumors.maybe_relay_rumor(self, actor, other)
            if not courtship.after_visit(self, other, actor):
                relationships.consider(self, other, actor)

    def willing_to_share(self, helper, actor):
        generosity = development.traits(self, helper)["generosity"]
        tie = self.residents[helper]["ties"][actor]
        return super().willing_to_share(helper, actor) and (
            generosity + tie["closeness"] // 3 >= 40
        )

    def evening_plan(self, actor):
        choice, reason = super().evening_plan(actor)
        if choice != "rest":
            focus = development.traits(self, actor)["focus"]
            if self.residents[actor]["energy"] + focus // 3 < 46:
                return "rest", "fatigue"
        return choice, reason

    def snapshot(self):
        return {
            **self.state,
            "schedule": {
                "queue": self.queue,
                "shifts": {k: v.id for k, v in self.shifts.items()},
                "delayed": self.delayed,
                "orders": self.orders,
                "sources": [e for e in self.events if e["kind"] == "send"],
            },
        }

    @property
    def clock(self):
        return datetime.combine(
            self.package.start_date, time(), timezone(timedelta(hours=7))
        ) + timedelta(minutes=self.state["at"])

    def schedule(self, minute, phase, actor, callback, *args):
        if actor != self.actor:
            if callback == self.leave and args[0] == self.people[actor].work:
                minute -= routines.home_walk(self, actor)
            super().schedule(minute, phase, actor, callback, *args)

    def leave(self, actor, destination):
        if not routines.exit_site(self, actor, destination):
            self.street_departure(actor, destination)

    def street_departure(self, actor, destination):
        super().leave(actor, destination)

    def on_duty(self, actor):
        # Crossing the shop after clocking in counts toward attendance.
        if self.journeys.get(actor, {}).get("purpose") == "inbound":
            return self.residents[actor]["place"] == self.people[actor].work
        return super().on_duty(actor)

    def indoor_step(self, actor):
        routines.step(self, actor)

    def water_break(self, actor, attempts):
        routines.consider(self, actor, attempts)

    def drink_water(self, actor):
        routines.drink(self, actor)

    def collect_orders(self, diners):
        for ids in diners.values():
            if self.actor in ids:
                ids.remove(self.actor)

    def same_area(self, a, b):
        return super().same_area(a, b) and space.zone(self, a) == space.zone(self, b)

    def present(self, place, observer=None):
        area = space.zone(self, observer or self.actor, place)
        return sorted(
            i
            for i, r in self.residents.items()
            if place
            and r["place"] == place
            and r["activity"] != "sleep"
            and space.zone(self, i) == area
        )

    def emit(
        self,
        kind,
        source,
        text,
        target=None,
        *,
        audience=None,
        place=None,
        second=None,
        addressees=None,
    ):
        remote = kind in (
            "message",
            "sent",
            "read",
            "draft",
            "thought",
            "call",
            "missed",
            "dial",
            "ringing",
            "connected",
            "unanswered",
            "callback",
            "hang_up",
            "line_ended",
            "dismiss",
            "speaker_on",
            "speaker_off",
        )
        if not remote:
            place = place or self.residents[source]["place"]
        if audience is None:
            audience = self.present(place, source)
        event = PlayEvent(
            at=self.state["at"],
            second=second,
            addressees=addressees,
            kind=kind,
            source=source,
            target=target,
            place=place,
            zone=space.zone(self, source or self.actor, place) if place else None,
            text=text,
        )
        self.receipts.append((event.model_dump(), sorted(set(audience))))
        rumors.maybe_capture_public_event(self, event.model_dump(), sorted(set(audience)))
        return event

    def record(self, kind, actor=None, **kwargs):
        self.ticks += 1
        place = self.residents[actor]["place"] if actor else None
        super().record(kind, actor, **kwargs)
        development.routine(self, kind, actor, kwargs)
        if kind in ("clock_in", "return_home"):
            routines.enter(self, actor, self.sites[self.residents[actor]["place"]])
            if kind == "clock_in":
                routines.schedule_water(self, actor)
        if kind == "shared":
            relationships.contact(self, actor, kwargs["target"], "shared")
        if kind in VISIBLE:
            self.emit(
                "depart"
                if kind == "depart"
                else "enter_site"
                if kind in ("clock_in", "return_home")
                else "activity",
                actor,
                VISIBLE[kind],
                place=place,
            )

    def advance(self, minutes, watch=None, *, cue="leave", interrupt=False):
        start = self.state["at"]
        end = start + minutes
        stopped = False
        cues = {
            "leave": {"depart", "leave_zone"},
            "home": {"depart"},
            "arrive": {"enter_site", "enter_zone"},
        }[cue]
        while True:
            offset = (self.day - 1) * 1440
            while self.queue and offset + self.queue[0][0] <= end:
                self.minute, _, actor, method, args = heapq.heappop(self.queue)
                self.state["at"] = offset + self.minute
                start_receipt = len(self.receipts)
                getattr(self, method)(actor, *args)
                phone.check(self)
                self.check_mail()
                if interrupt and self.line_pause:
                    end = self.state["at"]
                    break
                if watch and any(
                    e["source"] == watch
                    and e["kind"] in cues
                    and (
                        cue != "home"
                        or self.shifts.get(watch)
                        and self.minute >= self.shifts[watch].finish
                    )
                    and self.actor in audience
                    for e, audience in self.receipts[start_receipt:]
                ):
                    end = self.state["at"]
                    stopped = True
                    break
            if end < offset + 1440:
                break
            self.state["at"] = offset + 1440
            development.finish_day(self)
            receipts, ticks, history = self.receipts, self.ticks, self.social_log
            indoor = self.indoor_log
            self.__init__(self.spec, self.state)
            self.indoor_log = indoor
            self.receipts, self.ticks = receipts, self.ticks + ticks
            self.social_log = history
        self.minute = end % 1440
        self.state["at"] = end
        loans.expire(self)
        if self.me["place"] or self.me["destination"]:
            self.me["hunger"] = min(100, self.me["hunger"] + end // 12 - start // 12)
            cost = end // 20 - start // 20
            self.me["energy"] = max(0, self.me["energy"] - cost)
        self.check_mail()
        return stopped

    def available(self, actor):
        return self.residents[actor]["activity"] not in (
            "walk",
            "sleep",
            "appointment",
            "waiting",
            "visit",
            "water_break",
        )

    def check_mail(self):
        phone.attention(self)
        for message in self.state["inbox"][:]:
            target = message["target"]
            if phone.current(self) and phone.current(self)["target"] == target:
                continue
            if self.available(target):
                self.state["inbox"].remove(message)
                self.emit(
                    "read", self.actor, message["text"], target, audience=[target]
                )
                # Keep all reads as evidence, with one pending decision per conversation.
                self.due[target] = {
                    "since": self.due.get(target, {}).get("since", self.state["at"]),
                    "said_at": message.get("said_at", self.state["at"]),
                    "text": message["text"],
                    "form": addressing.notice(self, target, message["text"], "message"),
                }

    def terms(self, speaker, target, remote, *, private=None, channel=None):
        return addressing.resolve(
            self,
            speaker,
            target,
            self.base_terms(speaker, target, remote),
            private=remote if private is None else private,
            remote=remote,
            channel=channel or ("message" if remote else "room"),
        )

    def base_terms(self, speaker, target, remote):
        if target in self.residents[speaker]["ties"]:
            return self.address(speaker, target, message=remote)
        name = self.people[speaker].name.split()[0].lower()
        other = self.people[target].name.split()[0].lower()
        if (
            name in ("chị", "anh")
            and self.people[speaker].age > self.people[target].age
        ):
            return {"self_term": name, "address_term": "em"}
        if (
            other in ("chị", "anh")
            and self.people[target].age > self.people[speaker].age
        ):
            return {"self_term": "em", "address_term": other}
        if (
            name in ("cô", "chú", "bác", "dì")
            and self.people[speaker].age - self.people[target].age >= 16
        ):
            return {"self_term": name, "address_term": "con"}
        if (
            other in ("cô", "chú", "bác", "dì")
            and self.people[target].age - self.people[speaker].age >= 16
        ):
            return {"self_term": "con", "address_term": other}
        return {"self_term": "tôi", "address_term": self.people[target].name}

    def appearance(self, actor):
        r = self.residents[actor]
        if r["activity"] == "visit":
            return describe({**r, "activity": "rest"})
        body = describe(r)
        line = phone.current(self)
        if (
            line
            and line["phase"] == "connected"
            and actor in (self.actor, line["target"])
        ):
            body["hands"] = "Cầm điện thoại"
        hand = self.state.get("hand_request")
        if (
            hand
            and hand["status"] == "holding"
            and actor in (self.actor, hand["target"])
        ):
            other = self.actor if actor != self.actor else hand["target"]
            body["hands"] = "Nắm tay " + self.people[other].name
        cur_int = self.state.get("intimacy")
        if cur_int and actor in (self.actor, cur_int["partner"]):
            other = self.actor if actor != self.actor else cur_int["partner"]
            label = {
                "close_touch": "Ngồi sát bên ",
                "embrace_kiss": "Đang ôm ",
                "intimate_touch": "Đang gần gũi với ",
                "explicit_intimacy": "Đang gần gũi với ",
                "afterglow": "Ở bên cạnh ",
            }.get(cur_int["stage"], "Ở cạnh ")
            body["posture"] = label + self.people[other].name
        if actor == self.actor:
            if item := space.held(self):
                body["hands"] = (
                    ("Cầm điện thoại · " if line else "") + "Cầm " + item["name"]
                )
            if self.state.get("posture") and self.me["activity"] == "rest":
                body["posture"] = self.state["posture"]
            facing = self.state.get("facing")
            if (
                facing
                and self.state["attention_until"] > self.state["at"]
                and facing in self.present(self.me["place"])
            ):
                body["gaze"] = self.people[facing].name
            if self.state.get("gesture_until", -1) > self.state["at"]:
                body.update(self.state["gesture"])
            if self.state["glass"]:
                body["hands"] = ("Cầm điện thoại · " if line else "") + (
                    "Cầm ly nước" if self.state["glass"] == "full" else "Cầm ly rỗng"
                )
        return body

    def disposition(self, actor, other):
        recent = self.state.get("impressions", {}).get(actor, {}).get(other)
        if recent and recent["until"] > self.state["at"]:
            return recent["mood"], recent["until"]
        return "neutral", None

    def address_view(self, speaker):
        if speaker == self.actor:
            return None
        remote = not relationships.together(self, speaker, self.actor)
        channel = "message" if remote else "room"
        private = remote
        line = phone.current(self)
        if line and line["phase"] == "connected" and line["target"] == speaker:
            channel = "call"
            remote = True
            private = not line["speaker"] and not any(phone.listeners(self, speaker))
        return {
            **self.terms(speaker, self.actor, remote, private=private, channel=channel),
            "channel": channel,
            "rules": addressing.preferences(self, speaker),
        }

    def cards(self):
        for i, p in self.people.items():
            r = self.residents[i]
            mood, until = self.disposition(i, self.actor)
            forms = self.address_view(i)
            tie = r["ties"].get(self.actor)
            if tie and forms:
                tie = {**tie, "own": forms["self_term"], "other": forms["address_term"]}
            yield PlayerCard(
                id=i,
                zone=space.zone(self, i),
                next_zone=next(iter(self.journeys.get(i, {}).get("steps", [])), None),
                name=p.name,
                age=p.age,
                job=p.job,
                **self.appearance(i),
                relationship=tie,
                address=forms,
                connections=list(relationships.connections(self, i)),
                development=r.get("growth"),
                progress=r["progress"],
                disposition=mood,
                until=until,
                stress=r.get("stress", 20),
                social=r.get("social", 55),
                **{
                    k: r[k]
                    for k in (
                        "place",
                        "destination",
                        "activity",
                        "energy",
                        "hunger",
                        "outfit",
                        "cash",
                    )
                },
            )

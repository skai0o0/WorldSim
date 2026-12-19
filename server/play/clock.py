"""Resume the neighborhood queue between player commands. The player has no NPC callback."""

import heapq
from datetime import datetime, time, timedelta, timezone

from ..life.engine import Day
from ..life.state import describe, initial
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
    world.emit("enter", spec.actor, f"Đang ở {world.sites[spec.place].name}.")
    return world


class World(Day):
    def __init__(self, spec, state):
        self.spec, self.actor = spec, spec.actor
        self.receipts = []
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
            super().schedule(minute, phase, actor, callback, *args)

    def collect_orders(self, diners):
        for ids in diners.values():
            if self.actor in ids:
                ids.remove(self.actor)

    def present(self, place):
        return sorted(
            i
            for i, r in self.residents.items()
            if place and r["place"] == place and r["activity"] != "sleep"
        )

    def emit(self, kind, source, text, target=None, *, audience=None, place=None):
        remote = kind in ("message", "sent", "read", "draft", "thought")
        if not remote:
            place = place or self.residents[source]["place"]
        if audience is None:
            audience = self.present(place)
        event = PlayEvent(
            at=self.state["at"],
            kind=kind,
            source=source,
            target=target,
            place=place,
            text=text,
        )
        self.receipts.append((event.model_dump(), sorted(set(audience))))
        return event

    def record(self, kind, actor=None, **kwargs):
        self.ticks += 1
        place = self.residents[actor]["place"] if actor else None
        super().record(kind, actor, **kwargs)
        if kind in VISIBLE:
            self.emit(
                "depart" if kind == "depart" else "activity",
                actor,
                VISIBLE[kind],
                place=place,
            )

    def advance(self, minutes, stop_on_departure=None):
        start = self.state["at"]
        end = start + minutes
        stopped = False
        while True:
            offset = (self.day - 1) * 1440
            while self.queue and offset + self.queue[0][0] <= end:
                self.minute, _, actor, method, args = heapq.heappop(self.queue)
                self.state["at"] = offset + self.minute
                start_receipt = len(self.receipts)
                getattr(self, method)(actor, *args)
                self.check_mail()
                if stop_on_departure and any(
                    e["source"] == stop_on_departure
                    and e["kind"] == "depart"
                    and self.actor in audience
                    for e, audience in self.receipts[start_receipt:]
                ):
                    end = self.state["at"]
                    stopped = True
                    break
            if end < offset + 1440:
                break
            self.state["at"] = offset + 1440
            receipts, ticks = self.receipts, self.ticks
            self.__init__(self.spec, self.state)
            self.receipts, self.ticks = receipts, self.ticks + ticks
        self.minute = end % 1440
        self.state["at"] = end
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
        )

    def check_mail(self):
        for message in self.state["inbox"][:]:
            target = message["target"]
            if self.available(target):
                self.state["inbox"].remove(message)
                self.emit(
                    "read", self.actor, message["text"], target, audience=[target]
                )
                # Keep all reads as evidence, with one pending decision per conversation.
                self.due[target] = {
                    "since": self.due.get(target, {}).get("since", self.state["at"]),
                    "text": message["text"],
                }

    def terms(self, speaker, target, remote):
        if target in self.residents[speaker]["ties"]:
            return self.address(speaker, target, message=remote)
        name = self.people[speaker].name.split()[0].lower()
        other = self.people[target].name.split()[0].lower()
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
        body = describe(self.residents[actor])
        if actor == self.actor:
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
                body["hands"] = (
                    "Cầm ly nước" if self.state["glass"] == "full" else "Cầm ly rỗng"
                )
        return body

    def disposition(self, actor, other):
        recent = self.state.get("impressions", {}).get(actor, {}).get(other)
        if recent and recent["until"] > self.state["at"]:
            return recent["mood"], recent["until"]
        return "neutral", None

    def cards(self):
        for i, p in self.people.items():
            r = self.residents[i]
            mood, until = self.disposition(i, self.actor)
            yield PlayerCard(
                id=i,
                name=p.name,
                age=p.age,
                job=p.job,
                **self.appearance(i),
                relationship=r["ties"].get(self.actor),
                disposition=mood,
                until=until,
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

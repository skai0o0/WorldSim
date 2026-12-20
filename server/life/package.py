"""Compile a finite, data-only world. No user-supplied code or recursive triggers."""

from datetime import date
from itertools import pairwise
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .rules import AccessRule, Affordance, NormRule, validate_world_rules

Key = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]{0,39}$")]
Label = Annotated[str, Field(min_length=1, max_length=80, pattern=r"^[^\x00-\x1f]+$")]
Seed = Annotated[int, Field(ge=0, le=2**31 - 1, strict=True)]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Furnishing(Record):
    id: Key
    name: Label
    description: str = Field(default="", max_length=180)
    portable: bool = False
    initial_state: str = Field(
        default="", max_length=40, exclude_if=lambda v: not v
    )
    charges: int | None = Field(
        default=None, ge=0, le=500, strict=True, exclude_if=lambda v: v is None
    )
    readable_text: str = Field(
        default="", max_length=400, exclude_if=lambda v: not v
    )
    wearable: bool = Field(
        default=False, strict=True, exclude_if=lambda v: not v
    )
    affordances: list[Affordance] = Field(
        default_factory=list, max_length=12, exclude_if=lambda v: not v
    )


class Zone(Record):
    id: Key
    name: Label
    links: list[Key] = Field(default_factory=list, max_length=11)
    access: Literal["public", "staff", "home", "listed", "closed"] = "public"
    allowed: list[Key] = Field(default_factory=list, max_length=64)
    stations: list[Key] = Field(default_factory=list, max_length=64)
    water: int = Field(default=0, ge=0, le=100, strict=True)
    refills: int = Field(default=0, ge=0, le=100, strict=True)
    water_point: bool = Field(
        default=False, strict=True, exclude_if=lambda value: not value
    )
    objects: list[Furnishing] = Field(default_factory=list, max_length=12)
    privacy: Literal["public", "semi_private", "private"] = Field(
        default="public", exclude_if=lambda v: v == "public"
    )
    lockable: bool = Field(
        default=False, strict=True, exclude_if=lambda v: not v
    )
    locked: bool = Field(
        default=False, strict=True, exclude_if=lambda v: not v
    )


class Place(Record):
    id: Key
    name: Label
    meals: int = Field(ge=0, le=100, strict=True)
    # Distance in walking minutes from the common junction.
    walk: int = Field(ge=1, le=30, strict=True)
    # Optional resident-play layout. Empty layouts preserve older package digests.
    zones: list[Zone] = Field(
        default_factory=list, max_length=16, exclude_if=lambda zones: not zones
    )

    def validate_layout(self, people, places):
        if not self.zones:
            return
        if self.zones[0].access != "public" or self.zones[0].locked:
            raise ValueError("entry_access")
        keys = {z.id for z in self.zones}
        labels = {z.name.casefold() for z in self.zones}
        if (
            len(keys) != len(self.zones)
            or len(labels) != len(self.zones)
            or labels & places
            or any(
                any(c in n for c in '*"“”') or n.endswith((".", "!", "?"))
                for n in labels
            )
        ):
            raise ValueError("invalid_zone")
        assigned = set()
        objects = set()
        names = set()
        for z in self.zones:
            if (
                set(z.links) - keys
                or z.id in z.links
                or len(set(z.links)) != len(z.links)
            ):
                raise ValueError("invalid_link")
            if (
                (set(z.stations) | set(z.allowed)) - people.keys()
                or len(set(z.stations)) != len(z.stations)
                or set(z.stations) & assigned
            ):
                raise ValueError("invalid_station")
            if z.locked and not z.lockable:
                raise ValueError("invalid_zone_lock")
            assigned.update(z.stations)
            for obj in z.objects:
                if len({aff.id for aff in obj.affordances}) != len(obj.affordances):
                    raise ValueError("duplicate_affordance")
                name = obj.name.casefold()
                if (
                    obj.id in objects
                    or name in names
                    or name
                    in (
                        "ly",
                        "cốc",
                        "ly nước",
                        "cốc nước",
                        "ly rỗng",
                        "cốc rỗng",
                        "bình nước",
                        "điện thoại",
                    )
                    or any(c in name for c in '*"“”')
                    or name.endswith((".", "!", "?"))
                ):
                    raise ValueError("invalid_furnishing")
                objects.add(obj.id)
                names.add(name)
        if set(self.reached(keys)) != keys:
            raise ValueError("disconnected_zones")

    def reached(self, allowed, start=None):
        """Undirected shortest routes. The authored order resolves equal paths."""
        origin = start or self.zones[0].id
        paths = {origin: []}
        by_id = {z.id: z for z in self.zones}
        todo = [origin]
        while todo:
            here = todo.pop(0)
            for z in self.zones:
                if z.id in paths or z.id not in allowed:
                    continue
                if z.id in by_id[here].links or here in z.links:
                    paths[z.id] = [*paths[here], z.id]
                    todo.append(z.id)
        return paths


ShiftStart = Annotated[int, Field(ge=480, le=960, strict=True)]
ShiftEnd = Annotated[int, Field(ge=600, le=1200, strict=True)]
Weekday = Annotated[int, Field(ge=0, le=6, strict=True)]
Balance = Annotated[int, Field(ge=0, le=100_000_000, strict=True)]
Wage = Annotated[int, Field(ge=0, le=5_000_000, strict=True)]


class LifeProfile(Record):
    id: Key
    name: Label
    age: int = Field(ge=18, le=105, strict=True)
    home: Key
    work: Key
    job: Label
    goal: Label
    pursuit: Literal["savings", "study", "craft"]
    outfit: Label
    uniform: Label
    start: ShiftStart
    finish: ShiftEnd
    day_off: Weekday
    cash: Balance
    wage: Wage
    manager: bool = Field(strict=True)
    extended_shift: tuple[int, int] | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    wake_minute: int | None = Field(
        default=None, ge=180, le=780, strict=True, exclude_if=lambda v: v is None
    )
    sleep_minute: int | None = Field(
        default=None, ge=1140, le=1435, strict=True, exclude_if=lambda v: v is None
    )

    def effective_hours(self) -> tuple[int, int]:
        return self.extended_shift or (self.start, self.finish)


class ProfileEffects(Record):
    """The complete set of fields a creator can override at branch creation."""

    start: ShiftStart | None = None
    finish: ShiftEnd | None = None
    day_off: Weekday | None = None
    wage: Wage | None = None
    cash: Balance | None = None
    outfit: Label | None = None
    uniform: Label | None = None

    @model_validator(mode="after")
    def nonempty(self) -> Self:
        if not self.model_dump(exclude_none=True):
            raise ValueError("empty_profile_rule")
        return self


class ProfileRule(Record):
    id: Key
    name: Label
    priority: int = Field(ge=0, le=100, strict=True)
    work: Key | None = None
    home: Key | None = None
    resident: Key | None = None
    role: Literal["all", "staff", "manager"] = "all"
    effects: ProfileEffects

    def matches(self, person: LifeProfile) -> bool:
        return (
            self.work in (None, person.work)
            and self.home in (None, person.home)
            and self.resident in (None, person.id)
            and self.role in ("all", "manager" if person.manager else "staff")
        )


class FieldRuling(Record):
    field: Literal["start", "finish", "day_off", "wage", "cash", "outfit", "uniform"]
    original: str | int
    value: str | int
    priority: int
    winners: list[Key]
    overridden: list[Key]


def resolve_rules(people, rules) -> dict[str, list[FieldRuling]]:
    """Match unmodified profiles. Resolve each field independently of input order."""
    if not rules:
        return {}
    ordered = sorted(rules, key=lambda r: (-r.priority, r.id))
    definitions = [
        (rule, rule.effects.model_dump(exclude_none=True)) for rule in ordered
    ]
    changes = {}
    for person in people:
        fields = {}
        for rule, effects in definitions:
            if rule.matches(person):
                for key, value in effects.items():
                    fields.setdefault(key, []).append((rule, value))
        if not fields:
            continue
        changes[person.id] = []
        for key, assignments in sorted(fields.items()):
            top, value = assignments[0]
            for (a, x), (b, y) in pairwise(assignments):
                if a.priority == b.priority and x != y:
                    raise ValueError(
                        f"conflicting_profile_rules {person.id} {key} {a.id} {b.id}"
                    )
            changes[person.id].append(
                FieldRuling(
                    field=key,
                    original=getattr(person, key),
                    value=value,
                    priority=top.priority,
                    winners=[
                        r.id for r, _ in assignments if r.priority == top.priority
                    ],
                    overridden=[
                        r.id for r, _ in assignments if r.priority != top.priority
                    ],
                )
            )
    return changes


class Address(Record):
    own: Label
    other: Label


class Bond(Address):
    actor: Key
    target: Key
    kind: Literal["family", "friend", "colleague", "neighbor"]
    forms: dict[Literal["home", "company", "message"], Address] = Field(
        default_factory=dict, exclude_if=lambda forms: not forms
    )


class Exchange(Record):
    worker: Key
    cover: Key
    manager: Key
    day: int = Field(ge=2, le=30, strict=True)
    reason: Label


class Report(Record):
    speaker: Key
    listener: Key
    amount: int = Field(ge=1, le=100_000_000, strict=True)


class PriorMessage(Record):
    """A private, already read message established before day one."""

    author: Key
    recipient: Key
    amount: int = Field(ge=1, le=100_000_000, strict=True)
    minute: int = Field(ge=0, le=1439, strict=True)
    terms: Literal["consider", "promise"]


class BoardRule(Record):
    # The only allowed effect is a projected roster. No free-form payload.
    site: Key
    audience: Literal["staff", "managers", "closed"]
    priority: int = Field(ge=0, le=100, strict=True)


class GateDelay(Record):
    site: Key
    day: int = Field(ge=1, le=30, strict=True)
    opens: int = Field(ge=481, le=540, strict=True)
    relay: Literal["off", "named", "unnamed"]


class Package(Record):
    name: Label
    start_date: date
    seed: Seed
    places: list[Place] = Field(min_length=2, max_length=24)
    people: list[LifeProfile] = Field(min_length=2, max_length=64)
    bonds: list[Bond] = Field(max_length=2048)
    boards: list[BoardRule] = Field(max_length=96)
    meal_price: int = Field(ge=1000, le=500_000, strict=True)
    exchange: Exchange | None = None
    report: Report | None = None
    prior_message: PriorMessage | None = None
    gate: GateDelay | None = None
    profile_rules: list[ProfileRule] = Field(
        default_factory=list, max_length=96, exclude_if=lambda rules: not rules
    )
    access_rules: list[AccessRule] = Field(
        default_factory=list, max_length=96, exclude_if=lambda rules: not rules
    )
    norm_rules: list[NormRule] = Field(
        default_factory=list, max_length=96, exclude_if=lambda rules: not rules
    )
    intimacy_mode: Literal["general", "romantic_fade", "adult_explicit"] = Field(
        default="general", exclude_if=lambda v: v == "general"
    )

    def rulings(self):
        return resolve_rules(self.people, self.profile_rules)

    def effective_people(self):
        rulings = self.rulings()
        return {
            p.id: p.model_copy(update={r.field: r.value for r in rulings[p.id]})
            if p.id in rulings
            else p
            for p in self.people
        }

    @model_validator(mode="after")
    def references(self) -> Self:
        if not 1900 <= self.start_date.year <= 9900:
            raise ValueError("date_range")
        people = {p.id: p for p in self.people}
        sites = {p.id for p in self.places}
        if len(sites) != len(self.places) or len(people) != len(self.people):
            raise ValueError("duplicate_id")
        labels = {site.name.casefold() for site in self.places}
        for site in self.places:
            site.validate_layout(people, labels)
        for p in self.people:
            if {p.work, p.home} - sites or p.home == p.work:
                raise ValueError(f"invalid_commute {p.id}")
            if p.finish - p.start < 120:
                raise ValueError(f"invalid_hours {p.id}")
            if p.extended_shift is not None:
                es, ef = p.extended_shift
                if not (240 <= es < ef <= 1410) or ef - es < 120:
                    raise ValueError(f"invalid_extended_hours {p.id}")
        if len({r.id for r in self.profile_rules}) != len(self.profile_rules):
            raise ValueError("duplicate_profile_rule")
        for rule in self.profile_rules:
            if (rule.work and rule.work not in sites) or (
                rule.home and rule.home not in sites
            ):
                raise ValueError("unknown_rule_place")
            if rule.resident and rule.resident not in people:
                raise ValueError("unknown_rule_person")
            if rule.home and rule.home == rule.work:
                raise ValueError("impossible_rule_scope")
        people = self.effective_people()
        for p in people.values():
            if p.finish - p.start < 120:
                raise ValueError(f"invalid_rule_hours {p.id}")
        if self.gate and self.gate.site not in {p.work for p in self.people}:
            raise ValueError("invalid_gate_site")
        for r in self.boards:
            if r.site not in sites:
                raise ValueError(f"unknown_site {r.site}")
        if len({(r.site, r.priority) for r in self.boards}) != len(self.boards):
            raise ValueError("conflicting_board_rules")
        pairs = set()
        for b in self.bonds:
            pair = b.actor, b.target
            if set(pair) - people.keys() or b.actor == b.target or pair in pairs:
                raise ValueError(f"invalid_bond {b.actor} {b.target}")
            pairs.add(pair)
        if x := self.exchange:
            ids = {x.worker, x.cover, x.manager}
            if len(ids) != 3 or ids - people.keys():
                raise ValueError("invalid_exchange")
            worker, manager = people[x.worker], people[x.manager]
            if not manager.manager or any(people[i].work != worker.work for i in ids):
                raise ValueError("invalid_manager_or_team")
            if (x.worker, x.cover) not in pairs or (x.cover, x.worker) not in pairs:
                raise ValueError("missing_exchange_address")
            if (self.start_date.weekday() + x.day - 1) % 7 == worker.day_off:
                raise ValueError("no_shift_to_cover")
        if (r := self.report) and (r.speaker, r.listener) not in pairs:
            raise ValueError("missing_report_address")
        if (m := self.prior_message) and (m.author, m.recipient) not in pairs:
            raise ValueError("missing_message_address")
        validate_world_rules(
            self.places, people, self.access_rules, self.norm_rules
        )
        return self

    def audience(self, site):
        active = [r for r in self.boards if r.site == site]
        return max(active, key=lambda r: r.priority).audience if active else "closed"


class CreateWorld(Record):
    id: UUID
    package: Package
    trial_id: UUID | None = None
    parent: UUID | None = None
    parent_revision: int | None = Field(None, ge=0, strict=True)
    engine: Literal["life_v3", "life_v4"] = Field(
        default="life_v3", exclude_if=lambda v: v == "life_v3"
    )

    @model_validator(mode="after")
    def ancestry(self) -> Self:
        if (self.parent is None) != (self.parent_revision is None):
            raise ValueError("missing_parent_revision")
        if self.trial_id and self.parent:
            raise ValueError("trial_requires_new_world")
        if self.trial_id and not self.package.bonds:
            raise ValueError("trial_missing_address")
        return self


class Advance(Record):
    id: UUID
    expected_revision: int = Field(ge=0, le=90, strict=True)
    days: int = Field(ge=1, le=90, strict=True)

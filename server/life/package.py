"""Compile a finite, data-only world. No user-supplied code or recursive triggers."""

from datetime import date
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

Key = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]{0,39}$")]
Label = Annotated[str, Field(min_length=1, max_length=80, pattern=r"^[^\x00-\x1f]+$")]
Seed = Annotated[int, Field(ge=0, le=2**31 - 1, strict=True)]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Place(Record):
    id: Key
    name: Label
    meals: int = Field(ge=0, le=100, strict=True)
    # Distance in walking minutes from the common junction.
    walk: int = Field(ge=1, le=30, strict=True)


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
    start: int = Field(ge=480, le=960, strict=True)
    finish: int = Field(ge=600, le=1200, strict=True)
    day_off: int = Field(ge=0, le=6, strict=True)
    cash: int = Field(ge=0, le=100_000_000, strict=True)
    wage: int = Field(ge=0, le=5_000_000, strict=True)
    manager: bool = Field(strict=True)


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
    places: list[Place] = Field(min_length=2, max_length=12)
    people: list[LifeProfile] = Field(min_length=2, max_length=32)
    bonds: list[Bond] = Field(max_length=256)
    boards: list[BoardRule] = Field(max_length=48)
    meal_price: int = Field(ge=1000, le=500_000, strict=True)
    exchange: Exchange | None = None
    report: Report | None = None
    prior_message: PriorMessage | None = None
    gate: GateDelay | None = None

    @model_validator(mode="after")
    def references(self) -> Self:
        if not 1900 <= self.start_date.year <= 9900:
            raise ValueError("date_range")
        people = {p.id: p for p in self.people}
        sites = {p.id for p in self.places}
        if len(sites) != len(self.places) or len(people) != len(self.people):
            raise ValueError("duplicate_id")
        for p in self.people:
            if {p.work, p.home} - sites or p.home == p.work:
                raise ValueError(f"invalid_commute {p.id}")
            if p.finish - p.start < 120:
                raise ValueError(f"invalid_hours {p.id}")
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
    expected_revision: int = Field(ge=0, le=30, strict=True)
    days: int = Field(ge=1, le=30, strict=True)

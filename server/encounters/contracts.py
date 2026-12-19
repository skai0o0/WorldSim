"""Wire data for a private branch anchored to a simulated day."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from ..life.contracts import Appearance
from ..life.package import Key, Record
from ..scene.contracts import SceneCommand


class StartEncounter(Record):
    id: UUID
    actor: Key
    listener: Key
    day: int = Field(ge=1, le=30, strict=True)
    minute: int = Field(ge=0, le=1439, strict=True)
    state_hash: str = Field(pattern=r"^[a-f0-9]{64}$")
    expected_revision: int = Field(ge=1, le=30, strict=True)


class EncounterRef(BaseModel):
    id: UUID
    world_id: UUID
    actor: str
    listener: str
    day: int
    minute: int
    created_at: datetime
    revision: int
    elapsed: int
    schedule_day: int | None = None
    schedule_minute: int | None = None
    schedule_second: int | None = None


class ScheduleSpeech(SceneCommand):
    listener: Key


class Pause(BaseModel):
    day: int
    minute: int
    listener: str
    index: int


class ScheduleCommand(Record):
    id: UUID
    expected_revision: int = Field(ge=0, strict=True)
    action: Key


class ScheduleQuestion(BaseModel):
    kind: str
    actions: list[str]
    other: str | None = None
    start: int | None = None
    finish: int | None = None
    site: str | None = None
    due: int | None = None
    worker: str | None = None
    reason: str | None = None


class ScheduleRecord(BaseModel):
    day: int
    minute: int
    second: int = 0
    kind: str
    site: str | None = None
    receipt: dict | None = None
    worked: int | None = None


class ScheduleAction(BaseModel):
    day: int
    minute: int
    second: int = 0
    action: str
    other: str | None = None


class ScheduleView(BaseModel):
    day: int
    minute: int
    second: int = 0
    audience: list[str]
    contacts: dict[str, dict[str, dict[str, str]]]
    listener: str | None
    due: int | None
    turns: list["EncounterTurn"]
    question: ScheduleQuestion | None
    body: Appearance
    place: str | None
    destination: str | None
    commitment: str | None
    cash: int
    energy: int
    hunger: int
    unread: bool
    actions: list[ScheduleAction]
    records: list[ScheduleRecord]


class Spoken(BaseModel):
    actor: str
    target: str
    at: int
    place: str
    words: str
    self_term: str | None
    address_term: str | None


class ScheduleLine(Spoken):
    day: int
    minute: int


class Presence(BaseModel):
    at: int
    joined: list[str]
    left: list[str]


class MealObservation(BaseModel):
    kind: str
    other: str | None
    minute: int
    source: str
    channel: str
    number: int
    amount: int | None


class ShiftObservation(BaseModel):
    kind: str
    source: str
    channel: str
    minute: int
    number: int
    target: str | None = None
    due: int | None = None
    sent: int | None = None
    reason: str | None = None
    worker: str | None = None
    cover: str | None = None
    value: str | None = None
    self_term: str | None = None
    address_term: str | None = None


class Choice(BaseModel):
    kind: Literal[
        "order",
        "offer",
        "receive",
        "continuation",
        "inbox",
        "cover_reply",
        "cover_busy",
        "request",
        "submission",
        "review",
    ]
    other: str | None
    commands: dict[str, str]
    price: int | None
    due: int | None = None
    worker: str | None = None
    reason: str | None = None


class EncounterStep(BaseModel):
    revision: int
    elapsed: int
    speech: Spoken | None = None
    decision: str | None = None
    status: str
    due: int | None = None
    superseded: bool = False
    writer: dict | None = None
    reason: str | None = None
    audience: list[str] = Field(default_factory=list)
    presence: list[Presence] = Field(default_factory=list)
    unspent: int = Field(default=0, ge=0)
    option: str | None = None
    outcomes: list[MealObservation] = Field(default_factory=list)
    notices: list[ShiftObservation] = Field(default_factory=list)
    cash_change: int | None = None


class EncounterTurn(BaseModel):
    id: UUID
    pause: Pause | None = None
    command: str
    status: Literal["running", "completed", "blocked", "interrupted"]
    reason: str | None
    plan: list[dict]
    cursor: int
    steps: list[EncounterStep]


class Encounter(EncounterRef):
    clock: datetime
    cards: dict[str, Appearance]
    source_revision: int
    state_hash: str
    place: str
    audience: list[str]
    address: dict[str, dict[str, str]]
    turns: list[EncounterTurn]
    due: int | None
    ended: str | None
    choice: Choice | None
    remainder: list[dict]
    meal_cash: int | None
    can_continue: bool
    schedule: ScheduleView | None

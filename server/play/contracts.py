from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field

from ..life.package import FieldRuling, Furnishing, Key, Package, Record
from ..life.psychology import ActiveGoal, SecretRecord


class PlayMemory(Record):
    """A named resident remembers an episode before the first day."""

    owner: Key
    contact: Key
    days_ago: int = Field(ge=1, le=36500, strict=True)
    disclosure: Literal["pair", "open"] = "pair"
    text: str = Field(min_length=1, max_length=240)


Score = Annotated[int, Field(ge=0, le=100, strict=True)]


class Temperament(Record):
    initiative: Score = 50
    generosity: Score = 50
    patience: Score = 50
    focus: Score = 50
    discretion: Score = 50


class FriendshipRule(Record):
    closeness: Score = 50
    trust: Score = 55
    max_friction: Score = 10
    days_together: int = Field(ge=1, le=30, strict=True, default=5)
    cooldown_days: int = Field(ge=1, le=30, strict=True, default=3)


class RomanticInterest(Record):
    owner: Key
    toward: Key
    attraction: Score
    approach: Literal["open", "reserved", "unavailable"] = "open"
    hand_holding: Literal["ask", "avoid"] = "avoid"
    intimacy_ceiling: Literal["hand", "kiss", "intimate"] = "hand"
    privacy_preference: Literal["any_quiet", "private_room", "private_locked"] = (
        "private_room"
    )
    requires_dating: bool = True


class IntimacyState(BaseModel):
    partner: str
    place: str
    zone: str | None = None
    stage: Literal[
        "close_touch", "embrace_kiss", "intimate_touch", "explicit_intimacy", "afterglow"
    ]
    status: Literal["agreed", "active"]
    started_at: int
    expires_at: int


class IntimacyModeUpdate(Record):
    mode: Literal["general", "romantic_fade", "adult_explicit"]


class AgeVerifyRequest(Record):
    confirmed_adult: bool


class DatingRule(Record):
    attraction: Score = 55
    closeness: Score = 50
    trust: Score = 55
    max_friction: Score = 8
    days_together: int = Field(ge=1, le=30, strict=True, default=4)


class Courtship(BaseModel):
    status: Literal["invited", "dating", "declined", "withdrawn", "ended", "expired"]
    initiator: str
    changed_by: str | None
    at: int
    expires_at: int | None = None


class HandRequest(BaseModel):
    target: str
    place: str
    status: Literal["agreed", "holding"]
    expires_at: int


class PhoneCall(BaseModel):
    phase: Literal["ringing", "connected"]
    target: str
    speaker: bool
    started_at: int
    expires_at: int


class DailyChange(BaseModel):
    day: int
    causes: list[str]
    rate: int
    changes: dict[str, int]


class Development(BaseModel):
    traits: Temperament
    history: list[DailyChange]
    today: list[str]


class Connection(BaseModel):
    target: str
    kind: str
    trust: Score
    closeness: Score
    friction: Score
    attraction: Score | None
    affection: Score | None
    courtship: Courtship | None
    self_term: str
    address_term: str
    days_together: int
    friendship: str
    initiator: str | None
    changed_at: int | None
    source: str | None


class PlayStart(Record):
    id: UUID
    package: Package
    actor: Key
    minute: int = Field(ge=0, lt=1440, strict=True)
    place: Key
    setting: str = Field(default="", max_length=450)
    voices: dict[Key, str] = Field(default_factory=dict, max_length=64)
    notes: dict[Key, str] = Field(default_factory=dict, max_length=64)
    boundaries: dict[Key, str] = Field(default_factory=dict, max_length=64)
    memories: list[PlayMemory] = Field(default_factory=list, max_length=256)
    temperaments: dict[Key, Temperament] = Field(default_factory=dict, max_length=64)
    friendship_rule: FriendshipRule = Field(default_factory=FriendshipRule)
    interests: list[RomanticInterest] = Field(default_factory=list, max_length=512)
    dating_rule: DatingRule = Field(default_factory=DatingRule)
    private_circle: list[Key] = Field(default_factory=list, max_length=64)
    water: dict[Key, Annotated[int, Field(strict=True, ge=0, le=100)]] = Field(
        default_factory=dict, max_length=24
    )
    goals: dict[Key, list[ActiveGoal]] = Field(
        default_factory=dict, max_length=64, exclude_if=lambda v: not v
    )
    secrets: list[SecretRecord] = Field(
        default_factory=list, max_length=64, exclude_if=lambda v: not v
    )
    intimacy_mode: Literal["general", "romantic_fade", "adult_explicit"] | None = Field(
        default=None, exclude_if=lambda v: v is None
    )


class PlayCommand(Record):
    id: UUID
    expected_revision: int = Field(ge=0, strict=True)
    text: str = Field(min_length=1, max_length=2000)
    channel: Literal["room", "message", "whisper", "call"] = "room"
    target: Key | None = None
    continue_from: UUID | None = Field(default=None, exclude_if=lambda v: v is None)


class PlaySave(BaseModel):
    id: UUID
    name: str
    actor: str
    actor_name: str
    updated_at: datetime
    revision: int


class PlayEvent(BaseModel):
    at: int
    second: int | None = Field(default=None, ge=0, le=59)
    addressees: list[Key] | None = None
    kind: str
    source: str
    target: str | None = None
    place: str | None = None
    zone: str | None = None
    text: str


class AddressUsage(BaseModel):
    kind: Literal["request", "withdraw"]
    field: Literal["self_term", "address_term"]
    value: str
    scope: Literal["general", "private", "message", "place"]
    channel: Literal["room", "whisper", "message", "call"]
    site: str | None = None
    at: int


class AddressView(BaseModel):
    self_term: str
    address_term: str
    channel: Literal["room", "message", "call"]
    rules: list[AddressUsage]


class PlayerCard(BaseModel):
    id: str
    name: str
    age: int
    job: str
    place: str | None
    zone: str | None
    next_zone: str | None = None
    destination: str | None
    activity: str
    posture: str
    expression: str
    gaze: str
    hands: str
    outfit: str
    condition: str
    energy: int
    hunger: int
    stress: int = 20
    social: int = 55
    cash: int
    relationship: dict | None = None
    address: AddressView | None = None
    connections: list[Connection]
    development: Development | None
    progress: int
    disposition: str
    until: int | None


class TableView(BaseModel):
    water: int
    empty: int
    refills: int
    objects: list[Furnishing]
    held: Furnishing | None


class Loan(BaseModel):
    lender: Key
    borrower: Key
    status: Literal["offered", "active", "repaid", "declined", "expired"]
    principal: int
    outstanding: int
    offered_at: int
    channel: str
    updated_at: int
    expires_at: int | None = None
    tender: int = 0
    tender_until: int | None = None


class PlayView(PlaySave):
    clock: datetime
    elapsed: int
    package: Package
    rulings: dict[str, list[FieldRuling]]
    setting: str
    residents: list[PlayerCard]
    meals: dict[str, int]
    water: dict[str, int]
    loans: list[Loan]
    table: TableView | None
    paths: dict[str, list[str]]
    glass: Literal["full", "empty"] | None
    feed: list[PlayEvent]
    command_id: UUID | None
    status: str
    reason: str | None
    remaining: list[str]
    listener_choices: list[Key]
    trace: list[dict]
    draft: str | None = None
    draft_target: str | None = None
    notes: dict[str, str]
    voices: dict[str, str]
    boundaries: dict[str, str]
    memories: list[PlayMemory]
    friendship_rule: FriendshipRule
    dating_rule: DatingRule
    hand_request: HandRequest | None
    intimacy: IntimacyState | None = None
    intimacy_mode: Literal["general", "romantic_fade", "adult_explicit"] = "general"
    age_verified: bool = False
    phone_call: PhoneCall | None
    unspoken: str | None
    private_circle: list[str]

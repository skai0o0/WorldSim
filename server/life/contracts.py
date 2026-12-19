from datetime import datetime
from uuid import UUID

from pydantic import BaseModel

from .package import FieldRuling, Package, Record


class StartTrial(Record):
    id: UUID


class CreatorProgress(StartTrial):
    elapsed_ms: int
    world_id: UUID | None
    version: str | None
    revision: int | None
    state_hash: str | None


class World(BaseModel):
    id: UUID
    created_at: datetime
    version: str
    engine: str
    name: str
    revision: int
    parent: UUID | None
    parent_revision: int | None


class Run(BaseModel):
    id: UUID
    base_revision: int
    days: int
    elapsed_ms: int


class Tie(BaseModel):
    kind: str
    own: str
    other: str
    trust: int
    closeness: int
    friction: int
    attraction: int | None
    source: dict | None


class Belief(BaseModel):
    value: str
    source: dict
    previous: dict | None


class Appearance(BaseModel):
    activity: str
    outfit: str
    posture: str
    gaze: str
    hands: str
    expression: str
    condition: str


class Card(Appearance):
    place: str | None
    destination: str | None
    ties: dict[str, Tie]


class GateNews(BaseModel):
    site: str
    reports: int
    named_origins: list[str]
    repeated: int
    unattributed: int


class Personal(BaseModel):
    gate_news: GateNews | None = None
    energy: int
    hunger: int
    cash: int
    progress: int
    belief: Belief | None
    commitment: dict | None
    observations: int
    memory: list[dict]


class Entry(BaseModel):
    day: int
    seq: int
    minute: int
    kind: str
    actor: str | None
    target: str | None
    basis: str
    options: list[str]
    changes: dict[str, dict]
    world: dict
    seen: dict[str, dict]


class WorldView(World):
    package: Package
    rulings: dict[str, list[FieldRuling]]
    day: int
    minute: int
    clock: datetime
    cards: dict[str, Card]
    personal: dict[str, Personal]
    meals: dict[str, int]
    exchange: str
    report: dict | None
    events: list[Entry]
    runs: list[Run]
    state_hash: str


class Verification(BaseModel):
    start: int
    end: int
    events: int
    checkpoints: list[str]
    inference_calls: int

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field

from ..life.package import Key, Package, Record


class PlayMemory(Record):
    """A named resident remembers an episode before the first day."""

    owner: Key
    contact: Key
    days_ago: int = Field(ge=1, le=36500, strict=True)
    disclosure: Literal["pair", "open"] = "pair"
    text: str = Field(min_length=1, max_length=240)


class PlayStart(Record):
    id: UUID
    package: Package
    actor: Key
    minute: int = Field(ge=0, lt=1440, strict=True)
    place: Key
    setting: str = Field(default="", max_length=450)
    voices: dict[Key, str] = Field(default_factory=dict, max_length=32)
    notes: dict[Key, str] = Field(default_factory=dict, max_length=32)
    boundaries: dict[Key, str] = Field(default_factory=dict, max_length=32)
    memories: list[PlayMemory] = Field(default_factory=list, max_length=96)
    water: dict[Key, Annotated[int, Field(strict=True, ge=0, le=100)]] = Field(
        default_factory=dict, max_length=12
    )


class PlayCommand(Record):
    id: UUID
    expected_revision: int = Field(ge=0, strict=True)
    text: str = Field(min_length=1, max_length=2000)
    channel: Literal["room", "message", "whisper"] = "room"
    target: Key | None = None


class PlaySave(BaseModel):
    id: UUID
    name: str
    actor: str
    actor_name: str
    updated_at: datetime
    revision: int


class PlayEvent(BaseModel):
    at: int
    kind: str
    source: str
    target: str | None = None
    place: str | None = None
    text: str


class PlayerCard(BaseModel):
    id: str
    name: str
    age: int
    job: str
    place: str | None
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
    cash: int
    relationship: dict | None = None
    disposition: str
    until: int | None


class PlayView(PlaySave):
    clock: datetime
    elapsed: int
    package: Package
    setting: str
    residents: list[PlayerCard]
    meals: dict[str, int]
    water: dict[str, int]
    glass: Literal["full", "empty"] | None
    feed: list[PlayEvent]
    command_id: UUID | None
    status: str
    reason: str | None
    remaining: list[str]
    trace: list[dict]
    draft: str | None = None
    draft_target: str | None = None
    notes: dict[str, str]
    voices: dict[str, str]
    boundaries: dict[str, str]
    memories: list[PlayMemory]

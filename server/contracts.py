from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class Command(BaseModel):
    model_config = ConfigDict(extra="forbid")
    client_turn_id: UUID
    text: str = Field(max_length=6000)
    expected_revision: int = Field(ge=0)
    retry_of: UUID | None = None
    profile_id: str = Field(default="owner_chat", pattern=r"^[a-z][a-z0-9_]{0,63}$")
    reasoning: str | None = Field(default=None, max_length=16)
    reasoning_budget: int | None = Field(default=None, ge=1, le=4032, strict=True)
    max_tokens: int | None = Field(default=None, ge=64, le=4096, strict=True)

    @field_validator("text")
    @classmethod
    def clean(cls, value: str):
        if not value.strip() or "\0" in value:
            raise ValueError("Message must be nonempty plain text")
        return value.strip()


class Profile(BaseModel):
    id: str
    model: str
    endpoint: str
    location: str
    configured: bool
    max_tokens: int
    thinking: bool | None
    # M0 snapshots predate configurable inference.
    codec: str = "gemma4_template"
    reasoning: str = "off"
    budget: int | None = None
    modes: list[str] = Field(default_factory=lambda: ["off"])


class Chat(BaseModel):
    id: UUID
    title: str
    updated_at: datetime
    revision: int


class Message(BaseModel):
    id: UUID
    turn_id: UUID
    role: Literal["assistant", "user"]
    content: str
    created_at: datetime
    status: str
    error: str | None
    model: str


class History(Chat):
    messages: list[Message]
    active_turn_id: UUID | None


class Receipt(BaseModel):
    turn_id: UUID
    status: str
    events_url: str


class Stage(BaseModel):
    seq: int
    stage: str
    status: str
    duration_ms: int | None
    details: dict[str, Any]


class Trace(BaseModel):
    turn_id: UUID
    status: str
    error: str | None
    base_revision: int
    profile: Profile
    stages: list[Stage]
    duration_ms: int | None


class Snapshot(BaseModel):
    status: str
    draft: str
    offset: int
    stage: int

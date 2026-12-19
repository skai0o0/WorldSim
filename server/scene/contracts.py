from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

Person = Literal[
    "resident_01",
    "resident_02",
    "resident_03",
    "customer_01",
    "resident_12",
    "resident_15",
]
Zone = Literal["counter_staff", "counter_customer", "kitchen", "outside", "remote"]
Variant = Literal[
    "standard",
    "entry",
    "obscured_entry",
    "blender",
    "battery",
    "noisy_counter",
    "sleeping",
    "overtime",
    "assistance",
    "reunion",
    "teammate",
]


class SceneCommand(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: UUID
    expected_revision: int = Field(ge=0, strict=True)
    text: str = Field(min_length=1, max_length=3000)

    @field_validator("text")
    @classmethod
    def plain_text(cls, value):
        if not value.strip() or "\0" in value:
            raise ValueError("Expected a scene command")
        return value.strip()


class Step(BaseModel):
    kind: Literal[
        "say",
        "phone",
        "draft",
        "discard_draft",
        "send",
        "dial",
        "call_speech",
        "speaker_on",
        "speaker_off",
        "hang_up",
        "wait",
        "move",
        "take_key",
        "put_away",
        "set_address",
        "remove_apron",
        "wear_apron",
        "unmask",
        "thought",
        "clarify",
        "unsupported",
    ]
    source: str
    target: Person | None = None
    zone: Zone | None = None
    seconds: int = 0
    body: str | None = None
    basis: str | None = None
    stop_if_called_by: Person | None = None
    stop_if_seen: Person | None = None


class Evidence(BaseModel):
    kind: str
    elapsed: int
    actor: Person | None = None
    device_owner: Person | None = None
    sent_at: int | None = None
    target: Person | None = None
    words: str | None = None
    self_term: str | None = None
    address_term: str | None = None
    zone: Zone | None = None
    duration: int | None = None
    outfit: str | None = None


class RecallTrace(BaseModel):
    recognition: Literal["unknown", "tentative", "recognized", "corrected"]
    cues: list[str]
    context_at: int | None = None
    memories: list[str]
    audience: list[Person]
    rechecked: bool = False


class Reaction(BaseModel):
    id: int
    follows: int | None = None
    question_stage: Literal["open", "clarifying", "deferred", "closed"] | None = None
    actor: Person
    target: Person
    cue: Evidence
    options: list[str]
    choice: str
    reason: str
    status: Literal["quiet", "scheduled", "done", "cancelled", "failed"]
    due: int | None = None
    resolved_at: int | None = None
    resolved_revision: int | None = None
    outcome: str | None = None
    words: str | None = None
    writer: dict[str, object] | None = None
    recall: RecallTrace | None = None


class Resident(BaseModel):
    id: Person
    name: str
    zone: Zone
    outfit: str
    posture: str
    activity: str
    gaze: str
    expression: str
    hands: str
    condition: str
    relationship: str
    speech_terms: dict[Person, str] | None = None
    self_term: str | None = None
    address_term: str | None = None
    closeness: int | None = None
    trust: int | None = None
    friction: int | None = None


class Applied(BaseModel):
    step_index: int
    revision: int
    elapsed: int


class Turn(BaseModel):
    id: UUID
    command: str
    plan: list[Step]
    cursor: int
    status: str
    reason: str | None
    applied: list[Applied]


class Branch(BaseModel):
    id: UUID
    created_at: datetime
    revision: int
    variant: Variant


class LoanEvent(BaseModel):
    kind: Literal["reported_promise", "present_offer"]
    actor: Person
    target: Person
    amount: int
    elapsed: int
    channel: Literal["sent", "call_speech"]
    about_day: int


class Scene(Branch):
    clock: datetime
    elapsed: int
    actor: Person
    tension: int
    setting: str
    residents: list[Resident]
    timeline: list[Evidence]
    turns: list[Turn]
    reactions: list[Reaction]
    call_mode: Literal["off", "handset", "speaker"]
    draft_text: str | None = None
    loan_events: list[LoanEvent]

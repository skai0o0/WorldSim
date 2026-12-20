"""Server-side OpenRouter choice adapter. This path is never part of a chat turn."""

import os
from dataclasses import dataclass, field
from typing import Literal

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .config import HOSTED
from .profiles import catalog

ROOT = HOSTED["openrouter"][0]


class DecisionError(Exception):
    pass


@dataclass(frozen=True)
class DecisionProfile:
    id: str
    model: str
    endpoint: str = "openrouter"
    key: str = field(default="", repr=False)
    allow_adult: bool = False
    verified: bool = False

    @property
    def public(self) -> dict[str, object]:
        return {
            "id": self.id,
            "model": self.model,
            "endpoint": self.endpoint,
            "protocol": "decisions",
            "configured": bool(self.key),
            "allow_adult": self.allow_adult,
            "verified": self.verified,
        }


class Choice(BaseModel):
    model_config = ConfigDict(extra="forbid")
    type: Literal["choice"] = "choice"
    instructions: str = Field(min_length=1)
    criteria: dict[str, str] = Field(min_length=2, max_length=5)


class DecisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    model: str
    state: dict[str, object] | str
    questions: dict[str, Choice] = Field(min_length=1)


Probability = float


class Answer(BaseModel):
    model_config = ConfigDict(strict=True, allow_inf_nan=False)
    type: Literal["choice"]
    choice: str
    confidence: Probability | None = Field(None, ge=0, le=1)
    probabilities: dict[str, Probability] | None = None


class Usage(BaseModel):
    model_config = ConfigDict(strict=True, allow_inf_nan=False)
    input_tokens: int | None = Field(None, ge=0)
    output_tokens: int | None = Field(None, ge=0)
    cost: float | None = Field(None, ge=0)


class Result(BaseModel):
    answers: dict[str, Answer]
    usage: Usage = Field(default_factory=Usage)

    def action(self, name):
        selected = self.answers[name].choice
        return None if selected == "uncertain" else selected


def validate_response(request: DecisionRequest, payload, require_probabilities=False):
    try:
        result = Result.model_validate(payload)
    except ValidationError:
        raise DecisionError("invalid_answer") from None
    if result.answers.keys() != request.questions.keys():
        raise DecisionError("question_mismatch")
    for name, answer in result.answers.items():
        allowed = request.questions[name].criteria
        if answer.choice not in allowed:
            raise DecisionError("unknown_choice")
        scores = answer.probabilities
        if scores is None:
            if require_probabilities:
                raise DecisionError("missing_probabilities")
            continue
        if (
            scores.keys() != allowed.keys()
            or any(not 0 <= s <= 1 for s in scores.values())
            or abs(sum(scores.values()) - 1) > 0.001
        ):
            raise DecisionError("invalid_probabilities")
    return result


async def decide(
    request: DecisionRequest,
    *,
    require_probabilities=False,
    transport=None,
    verified_models: set[str] | frozenset[str] | None = None,
    api_key: str | None = None,
):
    key = api_key if api_key is not None else os.getenv("OPENROUTER_API_KEY")
    if os.getenv("WORLDSIM_ENABLE_HOSTED") != "1" or not key:
        raise DecisionError("hosted_disabled")
    try:
        async with httpx.AsyncClient(
            timeout=15, follow_redirects=False, trust_env=False, transport=transport
        ) as client:
            if verified_models is not None:
                if request.model not in verified_models:
                    raise DecisionError("model_unavailable")
            else:
                models = await catalog(client, ROOT + "/models?output_modalities=decisions", key)
                if request.model not in models:
                    raise DecisionError("model_unavailable")
            response = await client.post(
                ROOT + "/decisions",
                headers={"Authorization": "Bearer " + key},
                json=request.model_dump(mode="json"),
            )
            if response.status_code == 400:
                raise DecisionError("unsupported_request")
            response.raise_for_status()
            return validate_response(request, response.json(), require_probabilities)
    except (httpx.HTTPError, ValueError, TypeError, KeyError):
        raise DecisionError("decision_unavailable") from None

"""Resident needs (stress, social), active goals, and audience-guarded secrets."""

from typing import Literal

from pydantic import Field

from ..memory import terms
from .rules import Key, Label, RuleRecord


class ActiveGoal(RuleRecord):
    id: Key
    kind: Literal[
        "save_money",
        "study_progress",
        "craft_progress",
        "protect_secret",
        "mend_tie",
        "spend_time",
    ]
    target_value: int = Field(default=1, ge=1, le=100_000_000, strict=True)
    target_person: Key | None = Field(default=None, exclude_if=lambda v: v is None)
    deadline_day: int | None = Field(
        default=None, ge=1, le=365, strict=True, exclude_if=lambda v: v is None
    )
    priority: int = Field(default=50, ge=0, le=100, strict=True)


class SecretRecord(RuleRecord):
    id: Key
    owner: Key
    holders: list[Key] = Field(min_length=1, max_length=16)
    topic_tags: list[Label] = Field(min_length=1, max_length=12)
    summary: str = Field(min_length=1, max_length=240)
    stakes: Literal["personal", "work", "relationship"] = Field(
        default="personal", exclude_if=lambda v: v == "personal"
    )


def clamp_score(value: int) -> int:
    return max(0, min(100, int(value)))


def adjust_needs(
    person: dict, *, stress_delta: int = 0, social_delta: int = 0
) -> None:
    if stress_delta:
        person["stress"] = clamp_score(person.get("stress", 20) + stress_delta)
    if social_delta:
        person["social"] = clamp_score(person.get("social", 55) + social_delta)


def holders_of(world, secret: SecretRecord) -> set[str]:
    dynamic = world.state.get("secret_holders", {}).get(secret.id)
    if dynamic is not None:
        return set(dynamic)
    return set(secret.holders)


def grant_secret(world, secret: SecretRecord, listener: str) -> None:
    holders = holders_of(world, secret)
    holders.add(listener)
    world.state.setdefault("secret_holders", {})[secret.id] = sorted(holders)


def evaluate_secret_guard(world, choice: dict) -> dict | None:
    """Protect held secrets from unauthorized audiences without leaking summary into prompts."""
    secrets = getattr(world.spec, "secrets", ())
    if not secrets:
        return None
    speaker = choice["speaker"]
    listener = choice["listener"]
    text_norm = terms(choice.get("text", ""))
    audience = set(choice.get("audience", ()))
    is_public = choice.get("public", choice["channel"] == "room")
    from ..play import development

    for secret in secrets:
        holders = holders_of(world, secret)
        if speaker not in holders:
            continue
        if not any(terms(tag) in text_norm for tag in secret.topic_tags if tag):
            continue
        # Authorized if every listener in this audience already holds the secret.
        if audience and audience <= holders:
            return {
                "protected": False,
                "secret_id": secret.id,
                "stakes": secret.stakes,
                "summary": secret.summary,
                "newly_shared": False,
            }
        # Private one-on-one confiding check (low discretion + very high trust/closeness).
        tie = world.residents[speaker]["ties"].get(listener) or {}
        discretion = development.traits(world, speaker).get("discretion", 50)
        can_confide = (
            not is_public
            and len(audience) == 2
            and choice["channel"] in ("whisper", "message", "call")
            and secret.stakes == "personal"
            and discretion < 30
            and tie.get("trust", 0) >= 80
            and tie.get("closeness", 0) >= 75
        )
        if can_confide:
            return {
                "protected": False,
                "secret_id": secret.id,
                "stakes": secret.stakes,
                "summary": secret.summary,
                "newly_shared": True,
            }
        return {
            "protected": True,
            "secret_id": secret.id,
            "stakes": secret.stakes,
            "must_deflect": discretion >= 45 or len(audience) > 2 or is_public,
        }
    return None


def choose_leisure_activity(profile, person: dict, meal_price: int, goals=()) -> tuple[str, str]:
    """Select an evening pursuit using needs (energy, hunger, stress, social) and active goals."""
    energy = person["energy"]
    hunger = person["hunger"]
    stress = person.get("stress", 20)
    if person["place"] != profile.home or energy < 30 or hunger >= 85 or stress >= 80:
        return "rest", "fatigue"
    ordered_goals = sorted(goals, key=lambda g: -g.priority)
    for goal in ordered_goals:
        if goal.kind == "save_money" and person["cash"] >= meal_price + 20000:
            return "savings", "goal"
        if goal.kind == "study_progress" and energy >= 35:
            return "study", "goal"
        if goal.kind == "craft_progress" and energy >= 35:
            return "craft", "goal"
    pursuit = profile.pursuit
    if pursuit == "savings" and person["cash"] < meal_price + 20000:
        return "rest", "reserve"
    return pursuit, "goal"

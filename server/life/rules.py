"""Declarative, data-only creator rules and object affordances. No executable code."""

from itertools import pairwise
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

Key = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]{0,39}$")]
Label = Annotated[str, Field(min_length=1, max_length=80, pattern=r"^[^\x00-\x1f]+$")]


class RuleRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class StateDelta(RuleRecord):
    energy: int = Field(default=0, ge=-50, le=50, strict=True)
    hunger: int = Field(default=0, ge=-80, le=80, strict=True)
    stress: int = Field(default=0, ge=-50, le=50, strict=True)
    minutes: int = Field(default=0, ge=0, le=240, strict=True)
    next_state: Label | None = Field(default=None, exclude_if=lambda v: v is None)
    consume_charge: bool = Field(
        default=False, strict=True, exclude_if=lambda v: not v
    )
    posture: Literal["Ngồi", "Đứng"] | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    expression: Label | None = Field(default=None, exclude_if=lambda v: v is None)


class Affordance(RuleRecord):
    id: Key
    label: Label
    aliases: list[Label] = Field(
        default_factory=list, max_length=8, exclude_if=lambda v: not v
    )
    requires_role: Literal["any", "staff", "manager", "home"] = Field(
        default="any", exclude_if=lambda v: v == "any"
    )
    requires_state: Label | None = Field(default=None, exclude_if=lambda v: v is None)
    requires_privacy: Literal["any", "semi_private", "private"] = Field(
        default="any", exclude_if=lambda v: v == "any"
    )
    requires_free_hands: bool = Field(
        default=False, strict=True, exclude_if=lambda v: not v
    )
    cost: int = Field(
        default=0, ge=0, le=5_000_000, strict=True, exclude_if=lambda v: not v
    )
    visibility: Literal["zone", "self"] = Field(
        default="zone", exclude_if=lambda v: v == "zone"
    )
    effect: StateDelta = Field(default_factory=StateDelta)
    actor_text: Label
    witness_text: Label | None = Field(default=None, exclude_if=lambda v: v is None)


class AccessRule(RuleRecord):
    id: Key
    name: Label
    priority: int = Field(ge=0, le=100, strict=True)
    site: Key
    zone: Key | None = Field(default=None, exclude_if=lambda v: v is None)
    access: Literal["public", "staff", "manager", "home", "listed", "closed"]
    allowed: list[Key] = Field(
        default_factory=list, max_length=64, exclude_if=lambda v: not v
    )
    hours: tuple[int, int] | None = Field(default=None, exclude_if=lambda v: v is None)

    @model_validator(mode="after")
    def valid_hours(self) -> Self:
        if self.hours is not None:
            start, end = self.hours
            if not (0 <= start < end <= 1440):
                raise ValueError("invalid_access_hours")
        return self


class NormRule(RuleRecord):
    id: Key
    name: Label
    priority: int = Field(ge=0, le=100, strict=True)
    site: Key | None = Field(default=None, exclude_if=lambda v: v is None)
    zone: Key | None = Field(default=None, exclude_if=lambda v: v is None)
    forbid: list[Key] = Field(min_length=1, max_length=16)
    exempt_role: Literal["none", "staff", "manager", "home"] = Field(
        default="none", exclude_if=lambda v: v == "none"
    )
    reason: Key = Field(default="rule_blocked", exclude_if=lambda v: v == "rule_blocked")


def _hours_overlap(a: tuple[int, int] | None, b: tuple[int, int] | None) -> bool:
    if a is None or b is None:
        return True
    return max(a[0], b[0]) < min(a[1], b[1])


def _scopes_overlap(
    site_a: str | None, zone_a: str | None, site_b: str | None, zone_b: str | None
) -> bool:
    if site_a is not None and site_b is not None and site_a != site_b:
        return False
    return not (zone_a is not None and zone_b is not None and zone_a != zone_b)


def validate_world_rules(places, people, access_rules, norm_rules) -> None:
    sites = {p.id: p for p in places}
    if len({r.id for r in access_rules}) != len(access_rules):
        raise ValueError("duplicate_access_rule")
    if len({r.id for r in norm_rules}) != len(norm_rules):
        raise ValueError("duplicate_norm_rule")

    for rule in access_rules:
        if rule.site not in sites:
            raise ValueError("unknown_rule_site")
        if rule.zone and rule.zone not in {z.id for z in sites[rule.site].zones}:
            raise ValueError("unknown_rule_zone")
        if set(rule.allowed) - people.keys():
            raise ValueError("unknown_rule_person")

    for a, b in pairwise(sorted(access_rules, key=lambda r: (-r.priority, r.id))):
        if (
            a.priority == b.priority
            and _scopes_overlap(a.site, a.zone, b.site, b.zone)
            and _hours_overlap(a.hours, b.hours)
            and (a.access != b.access or set(a.allowed) != set(b.allowed))
        ):
            raise ValueError(f"conflicting_access_rules {a.id} {b.id}")

    for rule in norm_rules:
        if rule.site and rule.site not in sites:
            raise ValueError("unknown_rule_site")
        if rule.zone:
            if not rule.site:
                raise ValueError("norm_zone_requires_site")
            if rule.zone not in {z.id for z in sites[rule.site].zones}:
                raise ValueError("unknown_rule_zone")

    for a, b in pairwise(sorted(norm_rules, key=lambda r: (-r.priority, r.id))):
        if (
            a.priority == b.priority
            and _scopes_overlap(a.site, a.zone, b.site, b.zone)
            and (
                a.exempt_role != b.exempt_role
                or a.reason != b.reason
                or set(a.forbid) != set(b.forbid)
            )
            and (set(a.forbid) & set(b.forbid))
        ):
            raise ValueError(f"conflicting_norm_rules {a.id} {b.id}")


def role_matches(role: str, person, site_id: str) -> bool:
    return {
        "any": True,
        "none": False,
        "staff": person.work == site_id,
        "manager": person.manager and person.work == site_id,
        "home": person.home == site_id,
    }[role]


def effective_zone_access(person, site, zone, minute: int, access_rules) -> bool:
    candidates = [
        rule
        for rule in access_rules
        if rule.site == site.id
        and (rule.zone is None or rule.zone == zone.id)
        and (rule.hours is None or rule.hours[0] <= minute < rule.hours[1])
    ]
    if candidates:
        # Prefer higher priority; break ties by zone-specific rule over site-wide rule.
        winner = max(candidates, key=lambda r: (r.priority, r.zone is not None, r.id))
        access, allowed = winner.access, winner.allowed
    else:
        access, allowed = zone.access, zone.allowed
    return {
        "public": True,
        "staff": person.work == site.id,
        "manager": person.manager and person.work == site.id,
        "home": person.home == site.id,
        "listed": person.id in allowed,
        "closed": False,
    }[access]


def check_norm_rule(
    person, site_id: str | None, zone_id: str | None, action_keys: set[str], norm_rules
) -> str | None:
    if not norm_rules or not site_id or not action_keys:
        return None
    matching = [
        rule
        for rule in norm_rules
        if (rule.site is None or rule.site == site_id)
        and (rule.zone is None or rule.zone == zone_id)
        and (action_keys & set(rule.forbid))
    ]
    if not matching:
        return None
    winner = max(
        matching,
        key=lambda r: (r.priority, r.zone is not None, r.site is not None, r.id),
    )
    if role_matches(winner.exempt_role, person, site_id):
        return None
    return winner.reason

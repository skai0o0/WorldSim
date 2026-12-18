"""Offline paired decision comparison using redacted attempt logs and a frozen rubric."""

import json
import math
import re
from collections import Counter
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

Key = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]{0,63}$")]
Hash = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
Model = Annotated[str, Field(pattern=r"^[A-Za-z0-9:._/-]{1,140}$")]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class Case(Record):
    case_id: Key
    topic: Key
    split: Literal["development", "calibration", "holdout"]
    packet_hash: Hash
    acceptable: list[Key] = Field(min_length=1)
    options: list[Key] | None = Field(default=None, min_length=2)


class Call(Record):
    requested: Model
    reported: Model | None
    status: Literal["ok", "invalid", "abstain", "outage"]
    cost_usd: float | None = Field(ge=0)
    billing: Literal["provider", "invoice", "unknown"]


class Outcome(Record):
    case_id: Key
    packet_hash: Hash
    action: Key | None
    ms: int = Field(ge=0)
    calls: list[Call] = Field(min_length=1)


class Arm(Record):
    policy: Literal["all_qwen", "routed"]
    evidence: Literal["fixture", "measured"]
    # Same evaluation settings, including the Qwen configuration for escalations.
    settings_hash: Hash
    rows: list[Outcome] = Field(min_length=1)


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON field")
        result[key] = value
    return result


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)


def index(rows):
    result = {r.case_id: r for r in rows}
    if not result or len(result) != len(rows):
        raise ValueError("Empty or duplicate case list")
    return result


def totals(rows, successes):
    calls = [call for row in rows for call in row.calls]
    prices = [Decimal(str(c.cost_usd)) for c in calls if c.cost_usd is not None]
    spend = sum(prices) if len(prices) == len(calls) else None
    return {
        "accepted": successes,
        "unresolved": sum(r.action is None for r in rows),
        "p95_ms": sorted(r.ms for r in rows)[math.ceil(0.95 * len(rows)) - 1],
        "attempts": len(calls),
        "extra_calls": len(calls) - len(rows),
        "status": dict(Counter(c.status for c in calls)),
        "reported": dict(Counter(c.reported or "unknown" for c in calls)),
        "billed": len(prices),
        "cost_usd": str(spend) if spend is not None else None,
        "usd_per_thousand_accepted": str(spend * 1000 / successes)
        if successes and spend is not None
        else None,
    }


def upper_loss(lost, n):
    # Upper endpoint of a Wilson interval on baseline-only successes.
    # Ignoring routed-only gains gives a conservative diagnostic for the paired loss.
    z = 1.96
    rate = lost / n
    return (
        rate
        + z * z / (2 * n)
        + z * math.sqrt(rate * (1 - rate) / n + z * z / (4 * n * n))
    ) / (1 + z * z / n)


def is_qwen(model):
    # Match the model component, not the organization or a partial word.
    return bool(
        re.match(r"^qwen(?:\d|[-_.:]|$)", model.rsplit("/", 1)[-1], re.IGNORECASE)
    )


def compare(cases, direct, routed):
    ref, a, b = index(cases), index(direct.rows), index(routed.rows)
    if direct.policy != "all_qwen" or routed.policy != "routed":
        raise ValueError("Expected baseline followed by routed arm")
    if ref.keys() != a.keys() or ref.keys() != b.keys():
        raise ValueError("Different case sets")
    if len({r.packet_hash for r in cases}) != len(ref):
        raise ValueError("Repeated packet in the paired sample")
    if (
        direct.settings_hash != routed.settings_hash
        or direct.evidence != routed.evidence
    ):
        raise ValueError("Different evaluation settings")
    for key, case in ref.items():
        if (
            len(set(case.acceptable)) != len(case.acceptable)
            or "uncertain" in case.acceptable
        ):
            raise ValueError("Invalid acceptable actions")
        if case.options is not None and (
            len(set(case.options)) != len(case.options)
            or "uncertain" in case.options
            or not set(case.acceptable) <= set(case.options)
        ):
            raise ValueError("Invalid action set")
        for row in (a[key], b[key]):
            if row.packet_hash != case.packet_hash:
                raise ValueError("Mismatched authorized packet")
            if (row.calls[-1].status == "ok") != (row.action is not None):
                raise ValueError("The final attempt and action disagree")
            if row.action == "uncertain" or (
                row.action is not None
                and case.options is not None
                and row.action not in case.options
            ):
                raise ValueError("Action outside the offered choices")
            if any((c.cost_usd is None) != (c.billing == "unknown") for c in row.calls):
                raise ValueError("Missing price or billing provenance")
    base = [call for row in a.values() for call in row.calls]
    models = {c.reported for c in base if c.reported}
    requested = {c.requested for c in base}
    if not all(is_qwen(name) for name in models | requested):
        raise ValueError("Baseline requires Qwen")
    if len(models) > 1 or len(requested) > 1:
        raise ValueError("Mixed Qwen baselines")
    for row in b.values():
        for call in row.calls:
            if is_qwen(call.requested) and call.requested not in requested:
                raise ValueError("Different requested Qwen model")
            if (
                call.reported
                and (is_qwen(call.reported) or call.requested in requested)
                and call.reported not in models
                and models
            ):
                raise ValueError("Different reported Qwen model")

    def measure(ids):
        left = {k for k in ids if a[k].action in ref[k].acceptable}
        right = {k for k in ids if b[k].action in ref[k].acceptable}
        n = len(ids)
        direct_stats = totals([a[k] for k in ids], len(left))
        routed_stats = totals([b[k] for k in ids], len(right))
        p, q = direct_stats["cost_usd"], routed_stats["cost_usd"]
        priced = p is not None and q is not None and Decimal(p) > 0
        return {
            "n": n,
            "all_qwen": direct_stats,
            "routed": routed_stats,
            "lost": len(left - right),
            "gained": len(right - left),
            "loss_points": round(100 * (len(left) - len(right)) / n, 4),
            "loss_upper_points": round(100 * upper_loss(len(left - right), n), 4),
            "fivefold_observed": Decimal(q) * 5 <= Decimal(p) if priced else None,
            "within_three_points_observed": 100 * (len(left) - len(right)) <= 3 * n,
        }

    splits = {
        s: measure([k for k, r in ref.items() if r.split == s])
        for s in sorted({r.split for r in cases})
    }
    holdout = splits.get("holdout")
    result = "unverified"
    gaps = []
    if direct.evidence != "measured":
        gaps.append("fixture")
    if not holdout:
        gaps.append("missing_holdout")
    else:
        if holdout["fivefold_observed"] is None:
            gaps.append("missing_prices_or_zero_baseline")
        if any("unknown" in holdout[arm]["reported"] for arm in ("all_qwen", "routed")):
            gaps.append("missing_model")
        if not holdout["all_qwen"]["accepted"]:
            gaps.append("no_accepted_baseline")
        # A different alias for the same server is not a routing experiment.
        if not any(
            call.reported
            and call.reported not in models
            and call.requested not in requested
            for key, case in ref.items()
            if case.split == "holdout"
            for call in b[key].calls
        ):
            gaps.append("no_distinct_routed_model")
    if holdout and not gaps:
        if (
            not holdout["fivefold_observed"]
            or not holdout["within_three_points_observed"]
        ):
            result = "missed"
        elif (
            not holdout["routed"]["accepted"]
            or upper_loss(holdout["lost"], holdout["n"]) > 0.03
        ):
            result = "inconclusive"
        else:
            result = "review_measurements"
    return {
        "holdout": result,
        "gaps": gaps,
        "evidence": direct.evidence,
        "splits": splits,
        "topics": {
            t: measure([k for k, r in ref.items() if r.topic == t])
            for t in sorted({r.topic for r in cases})
        },
        "holdout_topics": {
            t: measure(
                [k for k, r in ref.items() if r.split == "holdout" and r.topic == t]
            )
            for t in sorted({r.topic for r in cases if r.split == "holdout"})
        },
    }


def from_files(rubric, baseline, routed):
    return compare(
        TypeAdapter(list[Case]).validate_python(read_json(rubric)),
        Arm.model_validate(read_json(baseline)),
        Arm.model_validate(read_json(routed)),
    )

"""Summarize existing local evidence. No network, new inference or publication."""

import argparse
import json
import math
from collections import Counter
from pathlib import Path
from typing import Literal

from pydantic import Field, ValidationError

from scripts.compare_routes import Hash, Key, Model, Record, from_files, read_json
from scripts.decision_trial import digest
from scripts.live_trial import CASES, language_cases, summary
from scripts.paired_trial import ROUND
from scripts.paired_trial import review as review_paired
from scripts.reader_trial import ROUNDS, score_files
from server.config import ROOT


class Preview(Record):
    version: Hash
    engine: Key
    people: int = Field(ge=2, le=32)
    places: int = Field(ge=2, le=12)
    bonds: int = Field(ge=0, le=256)
    days: int = Field(ge=0, le=30)
    checkpoints: int = Field(ge=0, le=31)
    final_hash: Hash | None


class Session(Record):
    protocol: Literal["creator_v1"]
    elapsed_seconds: int = Field(ge=0)
    recoveries: int | None = Field(default=None, ge=0)
    role: Literal["team", "independent"]
    assistance: Literal["none", "engineering"]
    note: str = Field(max_length=1000)
    world: Preview | None


def creator(data):
    session = Session.model_validate(data)
    world = session.world
    if world and (
        world.checkpoints != (world.days + 1 if world.final_hash else 0)
        or world.final_hash
        and not world.days
    ):
        raise ValueError("Inconsistent creator replay")
    if session.assistance == "engineering" and not session.note.strip():
        raise ValueError("Missing assistance notes")
    if session.role == "team":
        status = "internal_check"
    elif session.assistance == "engineering":
        status = "needed_help"
    elif not world or not world.final_hash or not world.bonds:
        status = "incomplete"
    elif session.recoveries:
        status = "verify_single_session_and_independence"
    else:
        status = "verify_independence_and_setting"
    return {
        "status": status,
        "elapsed_seconds": session.elapsed_seconds,
        "recoveries": session.recoveries,
        "has_note": bool(session.note.strip()),
        "days": world.days if world else 0,
    }


class CounterTurn(Record):
    status: Literal["local_model", "approved_line", "outage"]
    ms: int = Field(ge=0)
    intent: Key
    requested_model: Model
    reported_model: Model | None = None
    inference_ms: int | None = Field(ge=0)
    selected: bool | None
    rejection_reason: Literal["format", "punctuation", "wording"] | None
    prompt_tokens: int | None = Field(ge=0)
    completion_tokens: int | None = Field(ge=0)
    total_tokens: int | None = Field(default=None, ge=0)
    cost_usd: float | None = Field(default=None, ge=0)


def counter_summary(rows):
    if not isinstance(rows, list) or len(rows) != 200:
        raise ValueError("Expected 200 counter commands")
    turns = [CounterTurn.model_validate(r) for r in rows]
    for i, turn in enumerate(turns):
        if turn.intent != CASES[i % len(CASES)][1]:
            raise ValueError("Unexpected counter scenario order")
        if (
            (turn.status == "local_model") != (turn.selected is not None)
            or (turn.status == "approved_line") != (turn.rejection_reason is not None)
            or (turn.status == "outage") != (turn.inference_ms is None)
            or (turn.inference_ms or 0) > turn.ms
        ):
            raise ValueError("Inconsistent counter result")
    if len({t.requested_model for t in turns}) != 1:
        raise ValueError("Mixed counter configurations")
    result = summary([t.model_dump(exclude_none=True) for t in turns])
    complete = [t for t in turns if t.inference_ms is not None]
    result.update(
        requested_model=turns[0].requested_model,
        by_intent=dict(Counter(t.intent for t in turns)),
        selected=sum(t.selected is True for t in turns),
        fallback_reasons=dict(
            Counter(t.rejection_reason for t in turns if t.rejection_reason)
        ),
        timed_replies=len(complete),
        within_latency_target=len(complete) == 200 and result["p95_ms"] < 4000,
    )
    if complete:
        rank = math.ceil(len(complete) * 0.95) - 1
        result["inference_p95_ms"] = sorted(t.inference_ms for t in complete)[rank]
        result["other_p95_ms"] = sorted(t.ms - t.inference_ms for t in complete)[rank]
    return result


def measurements(folder):
    reports = {}
    for name, n in (
        ("turn", 200),
        ("structured", 500),
        ("assessment", 500),
        ("language", 240),
    ):
        path = folder / f"{name}-trial.json"
        if not path.exists():
            reports[name] = None
            continue
        rows = read_json(path)
        if len(rows) != n:
            raise ValueError("Unexpected measurement count")
        if name == "language":
            cases = language_cases()
            if sorted((r["case_id"], r["split"]) for r in rows) != sorted(
                (c["case_id"], c["split"]) for c in cases
            ):
                raise ValueError("Different language corpus")
        report = summary(rows)
        if name == "turn":
            report["within_latency_target"] = (
                report["p95_ms"] < 4000 and "outage" not in report["counts"]
            )
        elif name in ("assessment", "structured"):
            report["valid"] = sum(
                r["status"] in ("correct", "semantic_error") for r in rows
            )
            report["within_structure_target"] = report["valid"] >= 490
        else:
            report["correct_by_split"] = {
                s: sum(r["status"] == "correct" and r["split"] == s for r in rows)
                for s in ("development", "calibration", "holdout")
            }
        reports[name] = report
    return reports


def report(
    folder,
    readers=None,
    session=None,
    routes=None,
    adjudication=None,
    reader_round="original",
    counter=None,
    paired=None,
):
    if adjudication and not readers:
        raise ValueError("Adjudication requires the original responses")
    if routes and paired:
        raise ValueError("Choose one routing experiment")
    results = {
        "measurements": measurements(folder),
        "readers": {"status": "awaiting_returns"},
        "creator": {"status": "awaiting_return"},
        "routing": {"holdout": "unverified"},
    }
    if counter is not None:
        results["measurements"]["counter_repeat"] = counter_summary(read_json(counter))
    if readers:
        scored = score_files(
            folder / ROUNDS[reader_round], readers, adjudication=adjudication
        )
        pending = scored["needs_review"] and "adjudicated" not in scored
        results["readers"] = {
            "status": "adjudicate" if pending else "verify_independence",
            **scored,
        }
    if session:
        results["creator"] = creator(read_json(session))
    results["readers"]["round"] = reader_round
    if routes:
        results["routing"] = from_files(*routes)
        if digest(read_json(routes[0])) != ROUND:
            results["routing"]["gaps"].append("different_rubric")
            results["routing"]["holdout"] = "unverified"
    if paired:
        results["routing"] = review_paired(paired)
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--readers", nargs=3, type=Path)
    parser.add_argument("--round", choices=ROUNDS, default="original")
    parser.add_argument("--adjudication", type=Path)
    parser.add_argument("--creator", type=Path)
    parser.add_argument("--counter", type=Path)
    routing = parser.add_mutually_exclusive_group()
    routing.add_argument("--paired", type=Path)
    routing.add_argument(
        "--routes", nargs=3, type=Path, metavar=("RUBRIC", "BASELINE", "ROUTED")
    )
    args = parser.parse_args()
    try:
        data = report(
            ROOT / ".local",
            args.readers,
            args.creator,
            args.routes,
            args.adjudication,
            args.round,
            args.counter,
            args.paired,
        )
    except (ValueError, KeyError, TypeError, AttributeError, OSError, ValidationError):
        parser.error(
            "Invalid or missing trial file. Check the alpha protocol and input paths."
        )
    print(json.dumps(data, indent=2, allow_nan=False))

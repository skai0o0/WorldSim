"""Summarize existing local evidence. No network, new inference or publication."""

import argparse
import json
from pathlib import Path
from typing import Literal

from pydantic import Field, ValidationError

from scripts.compare_routes import Hash, Key, Record, from_files, read_json
from scripts.live_trial import language_cases, summary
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
    else:
        status = "verify_independence_and_setting"
    return {
        "status": status,
        "elapsed_seconds": session.elapsed_seconds,
        "has_note": bool(session.note.strip()),
        "days": world.days if world else 0,
    }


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
):
    if adjudication and not readers:
        raise ValueError("Adjudication requires the original responses")
    results = {
        "measurements": measurements(folder),
        "readers": {"status": "awaiting_returns"},
        "creator": {"status": "awaiting_return"},
        "routing": {"holdout": "unverified"},
    }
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
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--readers", nargs=3, type=Path)
    parser.add_argument("--round", choices=ROUNDS, default="original")
    parser.add_argument("--adjudication", type=Path)
    parser.add_argument("--creator", type=Path)
    parser.add_argument(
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
        )
    except (ValueError, KeyError, TypeError, AttributeError, OSError, ValidationError):
        parser.error(
            "Invalid or missing trial file. Check the alpha protocol and input paths."
        )
    print(json.dumps(data, indent=2, allow_nan=False))

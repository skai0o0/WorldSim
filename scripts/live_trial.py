"""Sequential local-only measurements. Run from the project root with -m scripts.live_trial."""

import argparse
import asyncio
import csv
import json
import math
import os
from collections import Counter
from dataclasses import replace
from getpass import getpass
from time import perf_counter
from uuid import uuid4

import httpx
from alembic import command
from alembic.config import Config

from server.assessment import assess
from server.config import LOCAL, ROOT, Settings, database_url
from server.inference import StreamError, generate
from server.main import create_app
from server.scene.writer import validate_line

CASES = [
    ('"Dạ không cô Sáu ơi, chị ấy ở lại nhà bạn chơi vài ngày."', "handoff", 5),
    ('"Cô Sáu ơi, con chưa biết nữa."', "ask_again", 5),
    ('"Cô Sáu ơi, con về đây."', "call_back", 4),
    ('"Anh Huy ơi, mai anh đứng thay chị Mai hả?"', "confirm_shift", 4),
    ('"Anh Huy ơi, em phụ anh nha?"', "decline_help", 4),
    ('*Tôi nhắn cho chị Mai.* "Chị ơi, em chuyển cọc nha?"', "remind", 30),
    (
        '*Tôi nhắn cho chị Mai.* "Em chưa chuyển cọc, lát em gọi chị."',
        "accept_callback",
        30,
    ),
]


def structured_case(i):
    # Generated transport and semantic controls, separate from human evaluation.
    n = 1 + i // 5
    positive = n % 2 == 0
    cue, claim = [
        (
            f"Vy {'đã đọc' if positive else 'chưa đọc'} tin số {n}.",
            f"Vy đã đọc tin số {n}.",
        ),
        (
            f"Huy {'có mặt' if positive else 'vắng mặt'} ở quầy lúc {n % 12 + 7} giờ.",
            "Huy có mặt ở quầy lúc đó.",
        ),
        (
            f"Mai {'đã' if positive else 'chưa'} gửi {n} nghìn đồng.",
            f"Mai đã gửi {n} nghìn đồng.",
        ),
        (
            f"Người cầm chìa khóa số {n} là {'Vy' if positive else 'Lan'}.",
            "Vy đang cầm chìa khóa này.",
        ),
        (
            f"Ca số {n} bắt đầu lúc {n % 10 + 8} giờ.",
            f"Ca này bắt đầu lúc {n % 10 + (8 if positive else 9)} giờ.",
        ),
    ][i % 5]
    return [
        {
            "role": "system",
            "content": 'Decide if the claim follows from the Vietnamese evidence. Return only a JSON object with exactly one Boolean field "supported".',
        },
        {
            "role": "user",
            "content": json.dumps(
                {"evidence": cue, "claim": claim}, ensure_ascii=False
            ),
        },
    ], positive


def summary(rows):
    counts = Counter(r["status"] for r in rows)
    times = sorted(r["ms"] for r in rows)
    return {
        "n": len(rows),
        "counts": dict(counts),
        "p50_ms": times[math.ceil(len(times) * 0.5) - 1],
        "p95_ms": times[math.ceil(len(times) * 0.95) - 1],
        "max_ms": max(times),
        "models": sorted(
            {r["reported_model"] for r in rows if r.get("reported_model")}
        ),
        "tokens_reported": sum("total_tokens" in r for r in rows),
        "known_tokens": sum(r.get("total_tokens", 0) for r in rows),
        "cost_reports": sum("cost_usd" in r for r in rows),
        "cost_usd": sum(r.get("cost_usd", 0) for r in rows)
        if all("cost_usd" in r for r in rows)
        else None,
    }


def record(rows, status, start, metrics, **details):
    rows.append(
        {
            "status": status,
            "ms": round((perf_counter() - start) * 1000),
            **details,
            **{
                k: metrics[k]
                for k in ("reported_model", "total_tokens", "cost_usd")
                if k in metrics
            },
        }
    )
    if len(rows) % 50 == 0:
        print(summary(rows), flush=True)
    if len(rows) >= 3 and all(r["status"] == "outage" for r in rows[-3:]):
        raise RuntimeError("Loopback unavailable")


async def retest(settings, probe):
    rows = []
    for i in range(10 if probe else 500):
        messages, expected = structured_case(i)
        metrics = {}
        if probe:
            baseline = await generate(
                replace(settings, max_tokens=64), messages, lambda _: None, {}
            )
            print(
                "Original shape",
                "fenced"
                if baseline.startswith(chr(96) * 3)
                else "object"
                if baseline.startswith("{")
                else "other",
            )
        start = perf_counter()
        try:
            actual = await assess(
                settings, **json.loads(messages[1]["content"]), metrics=metrics
            )
            status = "correct" if actual == expected else "semantic_error"
        except ValueError:
            status = "schema_error"
        except StreamError:
            status = "outage"
        record(rows, status, start, metrics, group=i % 5)
    print("Assessment", summary(rows))
    if not probe:
        (ROOT / ".local").mkdir(exist_ok=True)
        (ROOT / ".local" / "assessment-trial.json").write_text(
            json.dumps(rows), encoding="utf-8"
        )


def language_cases():
    rows = []
    for path in sorted((ROOT / "examples/evaluation").glob("*.tsv")):
        with path.open(encoding="utf-8", newline="") as handle:
            rows.extend(csv.DictReader(handle, delimiter="\t", quoting=csv.QUOTE_NONE))
    return rows


async def language_trial(settings):
    cases = language_cases()
    rows = []
    for split in ("development", "calibration", "holdout"):
        for case in cases:
            if case["split"] != split:
                continue
            metrics = {}
            start = perf_counter()
            try:
                actual = await assess(
                    settings, case["evidence"], case["claim"], metrics
                )
                status = (
                    "correct"
                    if actual == (case["supported"] == "true")
                    else "semantic_error"
                )
            except ValueError:
                status = "schema_error"
            except StreamError:
                status = "outage"
            record(rows, status, start, metrics, case_id=case["case_id"], split=split)
        print(split, summary([r for r in rows if r["split"] == split]), flush=True)
    (ROOT / ".local").mkdir(exist_ok=True)
    (ROOT / ".local" / "language-trial.json").write_text(
        json.dumps(rows), encoding="utf-8"
    )


async def trial():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--mode",
        choices=["baseline", "counter", "probe", "assessment", "language"],
        default="baseline",
    )
    mode = parser.parse_args().mode
    settings = Settings.load()
    if settings.base != LOCAL or os.getenv("WORLDSIM_ENABLE_HOSTED", "0") != "0":
        raise RuntimeError("Use only the local development endpoint")
    if not settings.key:
        settings = replace(settings, key=getpass("WorldSim inference key: "))
    if not settings.key:
        raise RuntimeError("Missing local key")
    if mode == "language":
        return await language_trial(settings)
    if mode not in {"baseline", "counter"}:
        return await retest(settings, mode == "probe")
    target = ROOT / ".local"
    target.mkdir(exist_ok=True)
    repeat = mode == "counter"
    destination = target / (
        "counter-" + uuid4().hex + ".json" if repeat else "turn-trial.json"
    )
    url = database_url(test=True)
    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.attributes["database_url"] = url
    command.upgrade(cfg, "head")
    app = create_app(settings, url)
    turns, structured = [], []
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://testserver"
        ) as client,
    ):
        await client.get("/api/profiles")
        for i in range(200):
            line, expected, seconds = CASES[i % len(CASES)]
            scene = (await client.post("/api/scenes")).json()
            body = {
                "id": str(uuid4()),
                "expected_revision": 0,
                "text": f"{line} *Tôi đợi {seconds} giây.*",
            }
            start = perf_counter()
            view = (
                (await client.post("/api/scenes/" + scene["id"] + "/turns", json=body))
                .raise_for_status()
                .json()
            )
            writes = [r for r in view["reactions"] if r["writer"]]
            if len(writes) != 1 or writes[0]["choice"] != expected:
                raise RuntimeError(f"Unexpected route in case {i % len(CASES)}")
            r = writes[0]
            metrics = r["writer"]
            status = metrics.get("source", "outage")
            if status != "outage" and not validate_line(
                expected, r["words"], r["cue"]["words"]
            ):
                raise RuntimeError("Rejected text became visible")
            record(
                turns,
                status,
                start,
                metrics,
                intent=expected,
                requested_model=settings.model,
                inference_ms=metrics.get("duration_ms"),
                selected=metrics.get("selected"),
                rejection_reason=metrics.get("rejection_reason"),
                prompt_tokens=metrics.get("prompt_tokens"),
                completion_tokens=metrics.get("completion_tokens"),
            )
    with destination.open("x" if repeat else "w", encoding="utf-8") as output:
        json.dump(turns, output)
    if repeat:
        print("Counter run", destination.name, flush=True)
        return
    for i in range(500):
        messages, expected = structured_case(i)
        metrics = {}
        start = perf_counter()
        try:
            answer = await generate(
                replace(settings, max_tokens=64), messages, lambda _: None, metrics
            )
            data = json.loads(answer)
            if (
                type(data) is not dict
                or set(data) != {"supported"}
                or type(data["supported"]) is not bool
            ):
                status = "schema_error"
            else:
                status = (
                    "correct" if data["supported"] == expected else "semantic_error"
                )
        except StreamError:
            status = "outage"
        except ValueError:
            status = "schema_error"
        record(structured, status, start, metrics, group=i % 5)
    (target / "structured-trial.json").write_text(
        json.dumps(structured), encoding="utf-8"
    )
    print("Validated turns", summary(turns))
    print("Structured responses", summary(structured))


if __name__ == "__main__":
    asyncio.run(trial())

"""Prepare or replay one paired decision experiment without network or world access."""

import argparse
import json
from collections import Counter
from copy import deepcopy
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Literal
from uuid import uuid4

from pydantic import Field, ValidationError

from scripts.compare_routes import (
    Arm,
    Call,
    Hash,
    Key,
    Outcome,
    compare,
    read_json,
    unique,
)
from scripts.decision_trial import OUTPUT, corpus, digest, freeze, parse_choice
from server.config import HOSTED, Settings
from server.decisions import DecisionError, DecisionRequest, Usage, validate_response
from server.profiles import wire_fields

# Binding the labels as well as the packet order prevents selecting a convenient subset.
ROUND = "68bb11f503dcf7b50e993f725e22f9877a955b3aa05ecd4aab2c376c8921e332"
QWEN = "qwen/qwen4-35b-a3b"
DECISION = "typesafe/jev-1.14"
POLICIES = ("all_qwen", "routed")


@dataclass(frozen=True)
class Request:
    protocol: str
    body: dict

    @property
    def fingerprint(self):
        # Object keys are sorted by digest. The ordering of the criteria also matters.
        order = (
            list(self.body["questions"]["next_action"]["criteria"])
            if self.protocol == "decisions"
            else []
        )
        return digest([self.protocol, self.body, order])


def requests(packet):
    route = Settings(
        key="",
        base=HOSTED["openrouter"][0],
        endpoint="openrouter",
        model=QWEN,
        codec="openrouter",
        modes=("low",),
        reasoning="low",
        max_tokens=512,
    )
    chat = Request(
        "chat",
        {
            "model": route.model,
            "messages": packet.chat(),
            "stream": True,
            "max_tokens": route.max_tokens,
            **wire_fields(route),
        },
    )
    decision = Request("decisions", packet.decision(DECISION).model_dump(mode="json"))
    return chat, decision


def plan(pairs):
    if digest([case.model_dump() for case, _ in pairs]) != ROUND:
        raise ValueError("Unexpected paired rubric")
    entries = []
    for index, (case, packet) in enumerate(pairs):
        if digest(packet.payload()) != case.packet_hash:
            raise ValueError("Changed paired packet")
        chat, decision = requests(packet)
        entries.append(
            {
                "packet_hash": case.packet_hash,
                "first": POLICIES[index % 2],
                "chat": chat.fingerprint,
                "decisions": decision.fingerprint,
            }
        )
    return {
        "protocol": "paired_v1",
        "round": ROUND,
        "endpoint": "openrouter",
        "concurrency": 1,
        "sampling": "provider_defaults",
        "retry_limit": 0,
        "escalation": "qwen_once_on_abstention",
        "entries": entries,
    }


def prepare(pairs, root):
    spec = plan(pairs)
    folder = freeze(pairs, root) / digest(spec)
    folder.mkdir(exist_ok=True)
    bodies = {
        req.fingerprint: req.body for _, packet in pairs for req in requests(packet)
    }
    for name, data in (("plan.json", spec), ("requests.json", bodies)):
        path = folder / name
        content = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
        if path.exists():
            if path.read_text(encoding="utf-8") != content:
                raise ValueError("Different paired request archive")
        else:
            with path.open("x", encoding="utf-8") as file:
                file.write(content)
    return folder


class Attempt(Call):
    run_id: str = Field(pattern=r"^[a-f0-9]{32}$")
    evidence: Literal["fixture", "measured"]
    settings_hash: Hash
    packet_hash: Hash
    request_hash: Hash
    policy: Literal["all_qwen", "routed"]
    ms: int = Field(ge=0)
    action: Key | None


def check_model(requested, reported):
    full = requested.casefold()
    if reported is not None and reported.casefold() not in {
        full,
        full.rsplit("/", 1)[-1],
    }:
        raise ValueError("Mismatched model version")


def evaluate(pairs, take):
    """Consume exactly one redacted attempt per authorized call in the frozen order."""
    spec = plan(pairs)
    settings = digest(spec)
    rows = {policy: [] for policy in POLICIES}
    runs = set()
    reported = {"decisions": set(), "chat": set()}
    escalations = Counter()
    for (case, packet), entry in zip(pairs, spec["entries"], strict=True):
        order = POLICIES if entry["first"] == POLICIES[0] else POLICIES[::-1]
        chat, decision = requests(packet)
        for policy in order:
            calls = []
            elapsed = 0
            request = chat if policy == "all_qwen" else decision
            while True:
                attempt = take(policy, case.packet_hash, request)
                runs.add((attempt.run_id, attempt.evidence))
                if (
                    len(runs) != 1
                    or attempt.settings_hash != settings
                    or attempt.policy != policy
                    or attempt.packet_hash != case.packet_hash
                    or attempt.request_hash != request.fingerprint
                    or attempt.requested != request.body["model"]
                ):
                    raise ValueError("Mixed run or unexpected paired attempt")
                if (attempt.status == "ok") != (attempt.action is not None) or (
                    attempt.action is not None and attempt.action not in case.options
                ):
                    raise ValueError("Invalid paired action")
                if attempt.reported:
                    check_model(attempt.requested, attempt.reported)
                    names = reported[request.protocol]
                    names.add(attempt.reported)
                    if len(names) > 1:
                        raise ValueError("Mixed model versions")
                calls.append(
                    Call.model_validate(
                        attempt.model_dump(include=set(Call.model_fields))
                    )
                )
                elapsed += attempt.ms
                if request.protocol != "decisions" or attempt.status != "abstain":
                    break
                escalations[case.split] += 1
                request = chat
            rows[policy].append(
                Outcome(
                    case_id=case.case_id,
                    packet_hash=case.packet_hash,
                    calls=calls,
                    ms=elapsed,
                    action=attempt.action,
                )
            )
    _, evidence = runs.pop()
    arms = [
        Arm(policy=policy, settings_hash=settings, rows=rows[policy], evidence=evidence)
        for policy in POLICIES
    ]
    result = compare([c for c, _ in pairs], *arms)
    result.update(
        protocol=spec["protocol"],
        round=ROUND,
        settings_hash=settings,
        escalations=dict(escalations),
    )
    return result


def review(path):
    with path.open(encoding="utf-8-sig") as source:

        def take(*_):
            line = next(source, None)
            if line is None:
                raise ValueError("Incomplete paired log")
            return Attempt.model_validate(json.loads(line, object_pairs_hook=unique))

        result = evaluate(corpus(), take)
        if next(source, None) is not None:
            raise ValueError("Extra paired attempt")
    return result


@dataclass(frozen=True)
class Receipt:
    """A completed public chat answer or Decisions response JSON. None means outage."""

    answer: str | None = field(repr=False)
    ms: int
    reported: str | None = None
    cost_usd: float | None = None
    billing: Literal["provider", "invoice", "unknown"] = "unknown"


def decision_metadata(receipt, data):
    if not isinstance(data, dict):
        return receipt
    model = data.get("model")
    if model is not None and (
        not isinstance(model, str) or receipt.reported not in (None, model)
    ):
        raise ValueError("Conflicting response model")
    try:
        cost = Usage.model_validate(data.get("usage", {})).cost
    except ValidationError:
        cost = None
    if cost is not None:
        if receipt.cost_usd not in (None, cost):
            raise ValueError("Conflicting response price")
        receipt = replace(receipt, billing="provider", cost_usd=cost)
    return replace(receipt, reported=model if model is not None else receipt.reported)


def classify(request, receipt):
    if receipt.answer is None:
        return receipt, "outage", None
    try:
        if request.protocol == "chat":
            choice = parse_choice(receipt.answer)
        else:
            data = json.loads(receipt.answer, object_pairs_hook=unique)
    except ValueError:
        return receipt, "invalid", None
    if request.protocol == "decisions":
        receipt = decision_metadata(receipt, data)
        try:
            result = validate_response(
                DecisionRequest.model_validate(request.body),
                data,
            )
            choice = result.answers["next_action"].choice
        except DecisionError:
            return receipt, "invalid", None
    return (
        (receipt, "abstain", None) if choice == "uncertain" else (receipt, "ok", choice)
    )


def capture(pairs, folder, receive, *, evidence):
    """The supplied collector sees only the protocol and a copy of the request body."""
    if evidence not in ("measured", "fixture"):
        raise ValueError("Unknown paired evidence type")
    run = uuid4().hex
    path = folder / f"{evidence}-{run}.jsonl"
    settings = digest(plan(pairs))
    with path.open("x", encoding="utf-8") as log:

        def take(policy, packet_hash, request):
            body = deepcopy(request.body)
            receipt = receive(request.protocol, body)
            if Request(request.protocol, body).fingerprint != request.fingerprint:
                raise ValueError("Collector changed the request")
            receipt, status, action = classify(request, receipt)
            check_model(request.body["model"], receipt.reported)
            attempt = Attempt(
                run_id=run,
                evidence=evidence,
                settings_hash=settings,
                packet_hash=packet_hash,
                request_hash=request.fingerprint,
                policy=policy,
                requested=request.body["model"],
                reported=receipt.reported,
                action=action,
                status=status,
                ms=receipt.ms,
                billing=receipt.billing,
                cost_usd=receipt.cost_usd,
            )
            log.write(attempt.model_dump_json() + "\n")
            log.flush()
            return attempt

        expected = evaluate(pairs, take)
    if review(path) != expected:
        raise ValueError("Replayed trial differs from capture")
    return path


def rehearse(pairs, folder):
    """Exercise both answer contracts with synthetic outcomes and no real charges."""
    n = 0

    def receive(protocol, body):
        nonlocal n
        if protocol == "chat":
            return Receipt('{"choice":"a"}', 0, body["model"])
        # No labels or case text influence the synthetic answer.
        n += 1
        selected = ("a", "uncertain", "b", "unknown", "c", None)[n % 6]
        if selected is None:
            return Receipt(None, 0)
        answer = {"type": "choice", "choice": selected}
        return Receipt(
            json.dumps({"answers": {"next_action": answer}}), 0, body["model"]
        )

    return capture(pairs, folder, receive, evidence="fixture")


async def _live_decision_call(client, api_key, model, body):
    from time import perf_counter

    from server.config import HOSTED

    started = perf_counter()
    response = await client.post(
        HOSTED["openrouter"][0] + "/decisions",
        headers={"Authorization": "Bearer " + api_key},
        json={**body, "model": model},
    )
    ms = round((perf_counter() - started) * 1000)
    if response.status_code != 200:
        return Receipt(None, ms)
    data = response.json()
    receipt = Receipt(json.dumps(data, ensure_ascii=False), ms, data.get("model"))
    return decision_metadata(receipt, data)


async def _live_logic_call(route, body):
    from time import perf_counter

    from server.inference import StreamError, generate

    metrics = {}
    started = perf_counter()
    try:
        answer = await generate(
            replace(route, max_tokens=body.get("max_tokens", 256)),
            body["messages"],
            lambda _: None,
            metrics,
        )
    except StreamError:
        return Receipt(None, round((perf_counter() - started) * 1000))
    ms = round((perf_counter() - started) * 1000)
    cost = metrics.get("cost_usd")
    return Receipt(
        answer,
        ms,
        reported=metrics.get("reported_model"),
        cost_usd=cost,
        billing="provider" if cost is not None else "unknown",
    )


def run_live(pairs, folder, *, decision_models, logic_base_url, logic_model, limit=0):
    """Run live paired benchmark against configured OpenRouter Decisions + self-hosted logic."""
    import asyncio
    import os

    import httpx

    from server.config import MODEL

    if os.getenv("WORLDSIM_ENABLE_HOSTED") != "1":
        raise ValueError("Set WORLDSIM_ENABLE_HOSTED=1 to call live OpenRouter Decisions")
    or_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    logic_key = os.getenv("WORLDSIM_INFERENCE_API_KEY", "").strip()
    if not or_key or not logic_key:
        raise ValueError("Missing OPENROUTER_API_KEY or WORLDSIM_INFERENCE_API_KEY")
    if logic_base_url:
        os.environ["WORLDSIM_INFERENCE_BASE_URL"] = logic_base_url.rstrip("/")
    route = Settings(
        key=logic_key,
        base=(logic_base_url or os.getenv("WORLDSIM_INFERENCE_BASE_URL", "")).rstrip("/"),
        model=logic_model or os.getenv("WORLDSIM_INFERENCE_MODEL") or MODEL,
        id="trial_logic",
        endpoint="owner_inference",
        codec=os.getenv("WORLDSIM_INFERENCE_CODEC", "gemma4_template"),
    )
    selected = pairs[:limit] if limit else pairs
    results = {}

    async def execute_model(decision_model):
        rows = []
        async with httpx.AsyncClient(timeout=30, trust_env=False, follow_redirects=False) as client:
            for case, packet in selected:
                chat_req, dec_req = requests(packet)
                dec_receipt = await _live_decision_call(client, or_key, decision_model, dec_req.body)
                dec_body = {**dec_req.body, "model": decision_model}
                dec_receipt, dec_status, dec_action = classify(
                    Request("decisions", dec_body), dec_receipt
                )
                logic_receipt = await _live_logic_call(route, chat_req.body)
                logic_receipt, logic_status, logic_action = classify(chat_req, logic_receipt)
                rows.append(
                    {
                        "case_id": case.case_id,
                        "split": case.split,
                        "decision_model": decision_model,
                        "decision_reported": dec_receipt.reported,
                        "decision_status": dec_status,
                        "decision_action": dec_action,
                        "decision_ms": dec_receipt.ms,
                        "decision_cost_usd": dec_receipt.cost_usd,
                        "logic_model": route.model,
                        "logic_reported": logic_receipt.reported,
                        "logic_status": logic_status,
                        "logic_action": logic_action,
                        "logic_ms": logic_receipt.ms,
                        "logic_cost_usd": logic_receipt.cost_usd,
                    }
                )
        return rows

    for model in decision_models:
        model_rows = asyncio.run(execute_model(model))
        out = folder / f"live-{model.replace('/', '_')}-{uuid4().hex[:8]}.jsonl"
        with out.open("x", encoding="utf-8") as handle:
            for row in model_rows:
                handle.write(json.dumps(row, ensure_ascii=False) + "\n")
        results[model] = str(out)
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("prepare", "rehearse", "review", "live"))
    parser.add_argument("--log", type=Path)
    parser.add_argument("--decision-models", default="")
    parser.add_argument("--logic-model", default="")
    parser.add_argument("--logic-base-url", default="")
    parser.add_argument("--limit", type=int, default=0)
    args = parser.parse_args()
    try:
        if args.mode == "review":
            if not args.log:
                parser.error("Supply --log for review")
            print(json.dumps(review(args.log), indent=2, allow_nan=False))
        elif args.mode == "live":
            models = [m.strip() for m in args.decision_models.split(",") if m.strip()]
            if not models:
                parser.error("Supply --decision-models (comma-separated OpenRouter IDs)")
            pairs = corpus()
            folder = prepare(pairs, OUTPUT)
            written = run_live(
                pairs,
                folder,
                decision_models=models,
                logic_base_url=args.logic_base_url,
                logic_model=args.logic_model,
                limit=args.limit,
            )
            print(json.dumps(written, indent=2))
        else:
            if args.log:
                parser.error("--log is for review only")
            pairs = corpus()
            folder = prepare(pairs, OUTPUT)
            print("Round", ROUND, "settings", folder.name)
            print("Requests", len(read_json(folder / "requests.json")))
            if args.mode == "rehearse":
                path = rehearse(pairs, folder)
                print("Local fixture", path.name)
                report = review(path)
                print(
                    "Holdout", report["holdout"], "escalations", report["escalations"]
                )
    except (ValueError, KeyError, TypeError, OSError, ValidationError):
        parser.error("Invalid paired trial or missing file. Check the alpha protocol.")

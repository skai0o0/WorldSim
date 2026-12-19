"""Only synthetic transports. No call reaches a hosted API."""

import json
from collections import Counter
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

from scripts import paired_trial as paired
from scripts.alpha_review import report
from scripts.compare_routes import read_json
from scripts.decision_trial import corpus, digest


@pytest.fixture
def workspace():
    with TemporaryDirectory() as folder:
        yield Path(folder)


def test_prepared_bodies_share_only_the_frozen_packet(workspace):
    pairs = corpus()
    folder = paired.prepare(pairs, workspace)
    spec = read_json(folder / "plan.json")
    bodies = read_json(folder / "requests.json")
    assert digest(spec) == folder.name
    assert len(bodies) == 336
    assert Counter(r["first"] for r in spec["entries"]) == {
        "all_qwen": 84,
        "routed": 84,
    }
    for (case, packet), row in zip(pairs, spec["entries"], strict=True):
        chat, decision = bodies[row["chat"]], bodies[row["decisions"]]
        assert row["packet_hash"] == case.packet_hash
        assert set(decision) == {"state", "model", "questions"}
        question = decision["questions"]["next_action"]
        user = json.loads(chat["messages"][1]["content"])
        assert user["state"] == decision["state"] == packet.payload()["state"]
        assert user["choices"] == [list(kv) for kv in question["criteria"].items()]
        assert chat["provider"] == {
            "require_parameters": True,
            "allow_fallbacks": False,
        }
        assert chat["reasoning"] == {"effort": "low"}
        assert "acceptable" not in str(user) and case.case_id not in str(chat)
        assert case.case_id not in str(decision)
    changed = deepcopy(decision)
    criteria = question["criteria"]
    changed["questions"]["next_action"]["criteria"] = dict(reversed(criteria.items()))
    assert paired.Request("decisions", changed).fingerprint != row["decisions"]
    with pytest.raises(ValueError, match="rubric"):
        paired.plan(pairs[:-1])
    with pytest.raises(ValueError, match="packet"):
        paired.plan([(pairs[0][0], replace(pairs[0][1], role="different")), *pairs[1:]])
    (folder / "requests.json").write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="archive"):
        paired.prepare(pairs, workspace)


@pytest.fixture(scope="module")
def rehearsal():
    pairs = corpus()
    with TemporaryDirectory() as folder:
        yield paired.rehearse(pairs, paired.prepare(pairs, Path(folder)))


def test_rehearsal_replays_every_attempt_without_crediting_synthetic_results(rehearsal):
    result = report(rehearsal.parent, paired=rehearsal)["routing"]
    assert result["holdout"] == "unverified"
    assert set(result["gaps"]) == {
        "fixture",
        "missing_prices_or_zero_baseline",
        "missing_model",
    }
    assert sum(result["escalations"].values()) == 28
    assert result["escalations"]["holdout"] == 22
    holdout = result["splits"]["holdout"]
    assert holdout["n"] == 132
    assert holdout["all_qwen"]["attempts"] == 132
    assert holdout["routed"]["attempts"] == 154
    assert holdout["routed"]["unresolved"] == 44
    assert holdout["routed"]["status"] == {
        "ok": 88,
        "abstain": 22,
        "invalid": 22,
        "outage": 22,
    }
    assert holdout["fivefold_observed"] is None
    with pytest.raises(ValueError, match="one routing"):
        report(rehearsal.parent, routes=[rehearsal] * 3, paired=rehearsal)


@pytest.mark.parametrize(
    "change",
    [
        "partial",
        "trailing",
        "switch",
        "lost_charge",
        "fake_retry",
        "duplicate_field",
        "settings_hash",
        "packet_hash",
        "request_hash",
        "run_id",
        "bad_alias",
        "action",
        "evidence",
        "billing",
        "private",
        "abstention",
    ],
)
def test_reject_corrupt_attempt_sequences(rehearsal, workspace, change):
    rows = [
        json.loads(line) for line in rehearsal.read_text(encoding="utf-8").splitlines()
    ]
    assert rows[1]["status"] == "abstain"
    if change == "partial":
        rows.pop()
    elif change == "trailing":
        rows.append(rows[-1])
    elif change == "switch":
        rows[0], rows[1] = rows[1], rows[0]
    elif change == "lost_charge":
        del rows[1]
    elif change == "fake_retry":
        rows.insert(1, rows[0])
    elif change.endswith("_hash"):
        rows[1][change] = "0" * 64
    elif change == "run_id":
        rows[1][change] = "0" * 32
    elif change == "bad_alias":
        rows[2]["reported"] = "qwen/qwen-other"
    elif change == "action":
        rows[2][change] = "d"
    elif change == "abstention":
        rows[1]["action"] = "a"
    elif change == "evidence":
        rows[1][change] = "measured"
    elif change == "billing":
        rows[0][change] = "invoice"
    elif change == "private":
        rows[1]["answer"] = "private draft"
    lines = [json.dumps(r) for r in rows]
    if change == "duplicate_field":
        lines[1] = '{"ms":1,' + lines[1][1:]
    path = workspace / "bad.jsonl"
    path.write_text("\n".join(lines), encoding="utf-8")
    with pytest.raises(ValueError):
        paired.review(path)


def test_capture_preserves_both_bills_and_latency_after_abstention(workspace):
    pairs = corpus()
    chat_bodies = []

    def receive(protocol, body):
        if protocol == "chat":
            chat_bodies.append(body)
            return paired.Receipt(
                '{"choice":"a"}', 310, "Qwen4-35B-A3B", 0.01, "invoice"
            )
        return paired.Receipt(
            json.dumps(
                {
                    "model": paired.DECISION,
                    "usage": {"cost": 0.001},
                    "answers": {
                        "next_action": {"type": "choice", "choice": "uncertain"}
                    },
                    "hidden": "unpublished private answer",
                }
            ),
            90,
        )

    path = paired.capture(pairs, workspace, receive, evidence="fixture")
    assert chat_bodies[::2] == chat_bodies[1::2]
    assert len(chat_bodies) == 336
    log = path.read_text(encoding="utf-8")
    assert (
        "private answer" not in log and "messages" not in log and "case_id" not in log
    )
    assert "acceptable" not in log and pairs[0][1].evidence not in log
    holdout = paired.review(path)["splits"]["holdout"]
    assert holdout["all_qwen"]["cost_usd"] == "1.32"
    assert holdout["routed"]["cost_usd"] == "1.452"
    assert holdout["routed"]["p95_ms"] == 400
    assert holdout["routed"]["attempts"] == 264
    assert not holdout["fivefold_observed"]


def test_invalid_answer_never_becomes_an_escalation_or_loses_a_known_price():
    chat, decision = paired.requests(corpus()[0][1])
    malformed = paired.Receipt('{"answers":{},"usage":{"cost":0.021}}', 20)
    receipt, status, action = paired.classify(decision, malformed)
    assert (status, action) == ("invalid", None)
    assert receipt.cost_usd == 0.021 and receipt.billing == "provider"
    with pytest.raises(ValueError, match="price"):
        paired.classify(decision, replace(malformed, cost_usd=0.0))
    for raw in ('{"choice":"a","choice":"b"}', "draft", '{"choice":"d"}'):
        assert paired.classify(chat, paired.Receipt(raw, 1))[1:] == ("invalid", None)
    assert paired.classify(chat, paired.Receipt('{"choice":"uncertain"}', 1))[1:] == (
        "abstain",
        None,
    )
    assert paired.classify(decision, paired.Receipt(None, 1))[1:] == ("outage", None)


def test_interruption_preserves_a_partial_unscoreable_log(workspace):
    def stopped(protocol, body):
        if protocol == "decisions":
            raise RuntimeError("interrupted")
        return paired.Receipt("unpublished text", 20)

    with pytest.raises(RuntimeError):
        paired.capture(corpus(), workspace, stopped, evidence="fixture")
    (path,) = workspace.glob("*.jsonl")
    logged = read_json(path)
    assert logged["status"] == "invalid" and logged["reported"] is None
    assert "unpublished" not in str(logged)
    with pytest.raises(ValueError, match="Incomplete"):
        paired.review(path)

    def changed(protocol, body):
        body["temperature"] = 0
        return paired.Receipt(None, 0)

    with pytest.raises(ValueError, match="changed"):
        paired.capture(corpus(), workspace, changed, evidence="fixture")

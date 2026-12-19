import json
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

from scripts.alpha_review import counter_summary, creator, report
from scripts.compare_routes import Arm, Case, compare, read_json
from scripts.live_trial import CASES


def counter_turns():
    return [
        {
            "status": "local_model",
            "intent": CASES[i % len(CASES)][1],
            "requested_model": "local/fixture",
            "reported_model": "fixture",
            "ms": 1000 + i,
            "inference_ms": 900 + i,
            "selected": True,
            "rejection_reason": None,
            "prompt_tokens": 150,
            "completion_tokens": 20,
            "total_tokens": 170,
        }
        for i in range(200)
    ]


def test_counter_repeat_separates_latency_and_preserves_unknown_cost():
    rows = counter_turns()
    rows[1].update(status="approved_line", selected=None, rejection_reason="wording")
    result = counter_summary(rows)
    assert result["within_latency_target"] and result["p95_ms"] == 1189
    assert result["inference_p95_ms"] == 1089 and result["other_p95_ms"] == 100
    assert result["fallback_reasons"] == {"wording": 1}
    assert result["selected"] == 199 and result["cost_usd"] is None
    rows[2].update(status="outage", inference_ms=None, selected=None, ms=10_000)
    result = counter_summary(rows)
    assert result["timed_replies"] == 199 and not result["within_latency_target"]
    assert result["max_ms"] == 10_000
    measured = deepcopy(rows)
    measured[2].update(inference_ms=9800, cost_usd=0.0002)
    timed = counter_summary(measured)
    assert timed["cost_reports"] == 1 and timed["cost_usd"] is None
    assert timed["timed_replies"] == 199 and not timed["within_latency_target"]
    assert timed["inference_p95_ms"] == result["inference_p95_ms"]
    for row in rows[:11]:
        row.update(ms=4000)
    assert counter_summary(rows)["p95_ms"] == 4000


@pytest.mark.parametrize(
    "change",
    [
        {"requested_model": "other"},
        {"inference_ms": 2000},
        {"intent": "other"},
        {"selected": None},
        {"status": "outage"},
        {"cost_usd": -1},
        {"rejection_reason": "format"},
        {"ms": False},
        {"draft": "private"},
    ],
)
def test_counter_repeat_rejects_inconsistent_evidence(change):
    rows = counter_turns()
    with pytest.raises(ValueError):
        counter_summary(rows[:-1])
    rows[2].update(change)
    with pytest.raises(ValueError):
        counter_summary(rows)


def trial(n=3, evidence="fixture"):
    data = []
    for i in range(n):
        data.append(
            {
                "case_id": f"case_{i}",
                "topic": "address",
                "split": "holdout",
                "packet_hash": f"{i:064x}",
                "acceptable": ["wait", "decline"],
            }
        )

    def arm(name, model, price):
        return Arm.model_validate(
            {
                "policy": name,
                "settings_hash": "a" * 64,
                "evidence": evidence,
                "rows": [
                    {
                        "case_id": row["case_id"],
                        "packet_hash": row["packet_hash"],
                        "action": "wait",
                        "ms": 100,
                        "calls": [
                            {
                                "requested": model,
                                "reported": model,
                                "status": "ok",
                                "cost_usd": price,
                                "billing": "invoice",
                            }
                        ],
                    }
                    for row in data
                ],
            }
        )

    return (
        [Case.model_validate(r) for r in data],
        arm("all_qwen", "qwen-test", 0.01),
        arm("routed", "decision-test", 0.002),
    )


def test_no_evidence_and_stale_inputs():
    with TemporaryDirectory() as folder:
        root = Path(folder)
        missing = report(root)
        assert missing["routing"]["holdout"] == "unverified"
        assert missing["readers"]["status"] == "awaiting_returns"
        assert missing["creator"]["status"] == "awaiting_return"
        path = root / "turn-trial.json"
        path.write_text('{"cost":0,"cost":1}', encoding="utf-8")
        with pytest.raises(ValueError, match="Duplicate"):
            read_json(path)
        path.write_text("[]", encoding="utf-8")
        with pytest.raises(ValueError, match="measurement"):
            report(root)


def test_cost_is_paired_and_includes_failed_calls():
    cases, direct, routed = trial()
    routed.rows.reverse()
    routed.rows[0].action = "decline"
    result = compare(cases, direct, routed)
    assert result["holdout"] == "unverified"
    assert result["splits"]["holdout"]["fivefold_observed"]
    first = routed.rows[0]
    retry = deepcopy(first.calls[0])
    retry.status = "outage"
    first.calls.insert(0, retry)
    routed.rows[1].action = None
    routed.rows[1].calls[-1].status = "abstain"
    stats = compare(cases, direct, routed)["splits"]["holdout"]
    assert stats["lost"] == 1 and not stats["within_three_points_observed"]
    assert stats["routed"]["unresolved"] == 1
    assert stats["routed"]["extra_calls"] == 1 and not stats["fivefold_observed"]
    assert stats["routed"]["cost_usd"] == "0.008"
    retry.billing = "unknown"
    retry.cost_usd = None
    stats = compare(cases, direct, routed)["splits"]["holdout"]
    assert stats["routed"]["cost_usd"] is None and stats["fivefold_observed"] is None


def test_review_never_treats_missing_evidence_as_equivalence():
    # Exercise the measured-data path using in-memory examples only.
    cases, direct, routed = trial(60, "measured")
    result = compare(cases, direct, routed)
    assert result["holdout"] == "inconclusive"
    routed.rows[0].calls[0].reported = None
    assert compare(cases, direct, routed)["holdout"] == "unverified"
    cases, direct, routed = trial(200, "measured")
    assert compare(cases, direct, routed)["holdout"] == "review_measurements"
    routed.rows[0].calls[0].cost_usd = 0.02
    assert compare(cases, direct, routed)["holdout"] == "missed"


def test_alpha_review_keeps_an_unrelated_sample_descriptive():
    cases, direct, routed = trial(200, "measured")
    with TemporaryDirectory() as folder:
        root = Path(folder)
        paths = [
            root / name for name in ("rubric.json", "baseline.json", "routed.json")
        ]
        paths[0].write_text(
            json.dumps([c.model_dump() for c in cases]), encoding="utf-8"
        )
        paths[1].write_text(direct.model_dump_json(), encoding="utf-8")
        paths[2].write_text(routed.model_dump_json(), encoding="utf-8")
        result = report(root, routes=paths)["routing"]
    assert result["holdout"] == "unverified" and result["gaps"] == ["different_rubric"]
    assert result["splits"]["holdout"]["n"] == 200


def test_duplicate_packets_cannot_inflate_holdout_size():
    cases, direct, routed = trial(200, "measured")
    for group in (cases, direct.rows, routed.rows):
        group[-1].packet_hash = group[0].packet_hash
    with pytest.raises(ValueError, match="Repeated packet"):
        compare(cases, direct, routed)


def test_model_aliases_and_outages_are_not_successful_trials():
    cases, direct, routed = trial(200, "measured")
    cases[0].split = "development"
    for row in routed.rows[1:]:
        row.calls[0].reported = "qwen-test"
    result = compare(cases, direct, routed)
    assert result["holdout"] == "unverified"
    assert result["gaps"] == ["no_distinct_routed_model"]
    for row in direct.rows + routed.rows:
        row.action = None
        row.calls[0].status = "outage"
    result = compare(cases, direct, routed)
    assert result["holdout"] == "unverified"
    assert "no_accepted_baseline" in result["gaps"]
    assert result["holdout_topics"]["address"]["n"] == 199
    assert result["topics"]["address"]["n"] == 200
    assert result["splits"]["holdout"]["all_qwen"]["attempts"] == 199


def test_invalid_actions_and_baseline_substrings_are_rejected():
    cases, direct, routed = trial()
    cases[0].options = ["wait", "decline"]
    routed.rows[0].action = "unoffered"
    with pytest.raises(ValueError, match="offered"):
        compare(cases, direct, routed)
    routed.rows[0].action = "wait"
    for row in direct.rows:
        row.calls[0].reported = "qwen/gemma-test"
    with pytest.raises(ValueError, match="requires Qwen"):
        compare(cases, direct, routed)


def test_qwen_fallback_is_counted_with_the_first_attempt():
    cases, direct, routed = trial(200, "measured")
    for row in direct.rows:
        row.calls[0].requested = "qwen/qwen4-35b-a3b"
        row.calls[0].reported = "Qwen4-35B-A3B"
    row = routed.rows[0]
    row.calls[0].status = "abstain"
    row.calls.extend(direct.rows[0].calls)
    result = compare(cases, direct, routed)
    assert result["holdout"] == "missed"
    assert result["splits"]["holdout"]["routed"]["attempts"] == 201
    assert result["splits"]["holdout"]["routed"]["accepted"] == 200


@pytest.mark.parametrize(
    "change",
    ["duplicate", "missing", "changed", "setting", "price", "model", "failure"],
)
def test_refuse_invalid_pairing(change):
    cases, direct, routed = trial()
    first = routed.rows[0]
    if change == "duplicate":
        routed.rows.append(first)
    elif change == "missing":
        direct.rows.pop()
    elif change == "changed":
        first.packet_hash = "b" * 64
    elif change == "setting":
        routed.settings_hash = "c" * 64
    elif change == "price":
        first.calls[0].cost_usd = None
    elif change == "model":
        direct.rows[0].calls[0].reported = "gemma"
    else:
        first.calls[0].status = "outage"
    with pytest.raises(ValueError):
        compare(cases, direct, routed)


def test_creator_keeps_feedback_private_and_records_help():
    data = {
        "protocol": "creator_v1",
        "elapsed_seconds": 240,
        "role": "team",
        "assistance": "none",
        "note": "Chi tiết riêng",
        "world": {
            "version": "a" * 64,
            "engine": "life_v2",
            "people": 3,
            "places": 2,
            "bonds": 2,
            "days": 2,
            "checkpoints": 3,
            "final_hash": "b" * 64,
        },
    }
    assert creator(data)["status"] == "internal_check"
    data["role"] = "independent"
    assert creator(data)["status"] == "verify_independence_and_setting"
    assert creator(data)["recoveries"] is None
    assert (
        creator({**data, "recoveries": 0})["status"]
        == "verify_independence_and_setting"
    )
    recovered = creator({**data, "recoveries": 2})
    assert recovered["status"] == "verify_single_session_and_independence"
    assert recovered["recoveries"] == 2
    with pytest.raises(ValueError):
        creator({**data, "recoveries": -1})
    assert data["note"] not in str(creator(data))
    data["assistance"] = "engineering"
    assert creator(data)["status"] == "needed_help"
    data["world"]["checkpoints"] = 0
    with pytest.raises(ValueError):
        creator(data)
    data.update(world=None, assistance="none")
    assert creator(data)["status"] == "incomplete"

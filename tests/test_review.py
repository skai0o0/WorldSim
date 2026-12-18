from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

from scripts.alpha_review import creator, report
from scripts.compare_routes import Arm, Case, compare, read_json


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
    assert data["note"] not in str(creator(data))
    data["assistance"] = "engineering"
    assert creator(data)["status"] == "needed_help"
    data["world"]["checkpoints"] = 0
    with pytest.raises(ValueError):
        creator(data)
    data.update(world=None, assistance="none")
    assert creator(data)["status"] == "incomplete"

import json
from collections import Counter, defaultdict
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

from scripts import decision_trial as trial
from scripts.compare_routes import from_files
from server.config import PUBLIC, Settings
from server.decisions import validate_response
from server.inference import StreamError


def test_frozen_decision_corpus_keeps_rubrics_out_of_both_protocols():
    pairs = trial.corpus()
    assert len(pairs) == len({c.packet_hash for c, _ in pairs}) == 168
    assert sum(len(c.acceptable) > 1 for c, _ in pairs) == 45
    with TemporaryDirectory() as root:
        folder = trial.freeze(pairs, Path(root))
        assert (
            folder.name
            == "68bb11f503dcf7b50e993f725e22f9877a955b3aa05ecd4aab2c376c8921e332"
        )
        assert folder == trial.freeze(pairs, Path(root))
        packets = json.loads((folder / "packets.json").read_text(encoding="utf-8"))
        assert set(packets) == {c.packet_hash for c, _ in pairs}
        for case, p in pairs:
            data = packets[case.packet_hash]
            assert trial.digest(data) == case.packet_hash
            req = p.decision("fixture")
            question = req.questions["next_action"]
            assert question.instructions == data["instructions"]
            assert list(question.criteria.items()) == [
                tuple(pair) for pair in data["choices"]
            ]
            system, user = p.chat()
            assert system["content"] == question.instructions + " " + trial.FORMAT
            body = json.loads(user["content"])
            assert body == {"state": req.state, "choices": data["choices"]}
            assert req.state == {"role": p.role, "evidence": p.evidence}
            assert case.case_id not in str(body) and case.split not in str(body)
            assert set(case.acceptable) < set(case.options)
        (folder / "rubric.json").write_text("[]", encoding="utf-8")
        with pytest.raises(ValueError, match="differs"):
            trial.freeze(pairs, Path(root))


def test_order_is_controlled_and_uncertain_never_becomes_an_action():
    pairs = trial.corpus()
    hashes = defaultdict(set)
    options = {c.case_id: p.actions for c, p in pairs}
    for case, p in trial.orders(pairs):
        assert case.split != "holdout"
        assert dict(p.actions) == dict(options[case.case_id])
        hashes[case.case_id].add(trial.digest(p.payload()))
        answer = validate_response(
            p.decision("fixture"),
            {"answers": {"next_action": {"type": "choice", "choice": "uncertain"}}},
        )
        assert answer.action("next_action") is None
    assert len(hashes) == 36 and all(len(values) == 6 for values in hashes.values())


def test_frozen_packets_reach_paired_review_without_promoting_fixtures():
    pairs = trial.corpus()
    with TemporaryDirectory() as root:
        folder = trial.freeze(pairs, Path(root))
        paths = []
        for policy, model in (("all_qwen", "qwen-test"), ("routed", "decision-test")):
            rows = []
            for case, p in pairs:
                request = p.decision(model)
                result = validate_response(
                    request,
                    {"answers": {"next_action": {"type": "choice", "choice": "a"}}},
                )
                rows.append(
                    {
                        "case_id": case.case_id,
                        "packet_hash": trial.digest(p.payload()),
                        "action": result.action("next_action")
                        if policy == "routed"
                        else trial.parse_choice('{"choice":"a"}'),
                        "ms": 1,
                        "calls": [
                            {
                                "requested": model,
                                "reported": model,
                                "status": "ok",
                                "cost_usd": None,
                                "billing": "unknown",
                            }
                        ],
                    }
                )
            path = folder / f"{policy}.json"
            path.write_text(
                json.dumps(
                    {
                        "policy": policy,
                        "settings_hash": "b" * 64,
                        "evidence": "fixture",
                        "rows": rows,
                    }
                ),
                encoding="utf-8",
            )
            paths.append(path)
        summary = from_files(folder / "rubric.json", *paths)
        assert summary["holdout"] == "unverified"
        assert summary["gaps"] == ["fixture", "missing_prices_or_zero_baseline"]
        assert summary["splits"]["holdout"]["n"] == 132
        assert all(group["n"] == 22 for group in summary["holdout_topics"].values())
        assert summary["splits"]["holdout"]["fivefold_observed"] is None


@pytest.mark.parametrize(
    "invalid",
    [
        '{"choice":"a","thought":"hidden"}',
        '{"choice":"b","choice":"a"}',
        '{"choice":"d"}',
        '{"choice":["c"]}',
        "a",
        '{"choice":true}',
    ],
)
def test_chat_choice_requires_a_single_permitted_id(invalid):
    assert trial.parse_choice('{"choice":"a"}') == "a"
    with pytest.raises(ValueError):
        trial.parse_choice(invalid)


def test_pilot_scores_by_case_and_rejects_replayed_or_partial_logs():
    pairs = trial.corpus()
    rows = []
    for case, p in trial.orders(pairs):
        rows.append(
            {
                "case_id": case.case_id,
                "packet_hash": trial.digest(p.payload()),
                "choice": case.acceptable[0],
                "status": "ok",
                "ms": 700,
            }
        )
    rows[1]["choice"] = next(k for k in "abc" if k not in pairs[0][0].acceptable)
    rows[2].update(choice="uncertain", status="abstain")
    rows[3].update(choice=None, status="invalid")
    report = trial.pilot_report(pairs, rows[::-1])
    assert report["original_cases"] == 36 and report["primary_accepted"] == 36
    assert report["accepted_all_orders"] == 35
    assert report["different_actions"] == report["mixed_acceptability"] == 1
    assert report["attempts"]["n"] == 216 and report["attempts"]["cost_usd"] is None
    with pytest.raises(ValueError, match="Unexpected"):
        trial.pilot_report(pairs, rows + [rows[0]])
    with pytest.raises(ValueError, match="Incomplete"):
        trial.pilot_report(pairs, rows[:-1])
    rows[-1]["contract"] = "explicit"
    with pytest.raises(ValueError, match="mixed pilot contracts"):
        trial.pilot_report(pairs, rows)


async def test_pilot_stays_on_loopback_and_drops_drafts(monkeypatch):
    settings = Settings("private-test-value")
    pairs = trial.corpus()[:1]
    received = []

    async def fake(settings, messages, publish, metrics):
        received.append(messages)
        if len(received) == 1:
            raise StreamError("upstream_disconnected")
        return (
            "invalid-private-draft" if len(received) == 2 else '{"choice":"uncertain"}'
        )

    monkeypatch.setattr(trial, "generate", fake)
    with TemporaryDirectory() as root:
        folder = Path(root)
        monkeypatch.setenv("WORLDSIM_ENABLE_HOSTED", "1")
        with pytest.raises(ValueError, match="loopback"):
            await trial.pilot(settings, pairs, folder)
        monkeypatch.setenv("WORLDSIM_ENABLE_HOSTED", "0")
        with pytest.raises(ValueError, match="loopback"):
            await trial.pilot(replace(settings, base=PUBLIC), pairs, folder)
        assert not received
        result = await trial.pilot(settings, pairs, folder)
        assert result["attempts"]["counts"] == Counter(outage=1, invalid=1, abstain=4)
        [path] = folder.glob("pilot-*.jsonl")
        text = path.read_text(encoding="utf-8")
        for forbidden in (settings.key, "invalid-private-draft", pairs[0][1].evidence):
            assert forbidden not in text

import json
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

from scripts.alpha_review import report
from scripts.reader_forms import render
from scripts.reader_trial import (
    FIELDS,
    HOLDOUT_ID,
    MEANINGS,
    ROUNDS,
    TASKS,
    archived_round,
    form_data,
    materials,
    read_scenes,
    refresh,
    round_data,
    score,
    score_files,
    voice_sample,
    write_forms,
)
from server.config import Settings
from server.inference import StreamError
from server.scene.planner import normalize


def sample():
    rows = [
        {
            "kind": "scene",
            "case": str(i),
            "line": "Lời thử",
            "intent": r["intent"],
            "context": r["cue"],
            "source": "fixture",
        }
        for i, r in enumerate(read_scenes())
    ]
    rows.extend(
        {
            "kind": "voice",
            "case": str(i + 60),
            "line": "Lời thử",
            "intent": task,
            "context": "Thử giọng",
            "answer": i % 3,
            "source": "fixture",
        }
        for i, task in enumerate(TASKS)
    )
    keys = {}
    returns = []
    for reader in range(1, 4):
        public, key = form_data(rows, reader)
        keys[str(reader)] = key
        assert len(public) == 84 and not any(
            set(r) & {"source", "case", "answer"} for r in public
        )
        answers = {}
        for item, r in key.items():
            answers[item] = (
                {"voice": r["answer"]}
                if r["kind"] == "voice"
                else dict.fromkeys(FIELDS, 4)
            )
            if reader == 1 and r["case"] == "12":
                answers[item]["natural"] = 1
        returns.append({"reader": reader, "local": reader != 3, "answers": answers})
    assert len({k["item_01"]["case"] for k in keys.values()}) == 3
    return rows, keys, returns


def test_blinded_forms_and_scoring():
    _, keys, returns = sample()
    result = score(keys, returns)
    assert result["natural_and_role"] == 60 and result["voice_correct"] == 72
    assert result["needs_review"] == ["12"]
    incomplete = deepcopy(returns)
    incomplete[0]["answers"].pop("item_01")
    with pytest.raises(ValueError):
        score(keys, incomplete)
    with pytest.raises(ValueError):
        score(keys, returns[:2])
    returns[0]["local"] = False
    with pytest.raises(ValueError):
        score(keys, returns)


def test_held_out_prompts_are_frozen_distinct_and_balanced(monkeypatch):
    scenes, voices = materials("holdout")
    assert len(scenes) == 60 and len(voices) == 24
    assert set(MEANINGS) == {s["intent"] for s in scenes}
    assert all(8 <= sum(s["intent"] == k for s in scenes) <= 9 for k in MEANINGS)
    old = {normalize(r["cue"]) for r in read_scenes()} | {normalize(t) for t in TASKS}
    fresh = {normalize(r["cue"]) for r in scenes} | {normalize(t) for t in voices}
    assert len(fresh) == 84 and not old.intersection(fresh)
    monkeypatch.setattr("scripts.reader_trial.read_scenes", lambda _: scenes[::-1])
    with pytest.raises(ValueError, match="modified"):
        materials("holdout")


def test_rounds_are_isolated_and_cannot_mix_returns(trial_root):
    old = trial_root / ROUNDS["original"]
    new = trial_root / ROUNDS["holdout"]
    rows, _, old_returns = archive(old)
    scenes, tasks = materials("holdout")
    for idx, case in enumerate(scenes):
        rows[idx].update(
            case=f"scene_{idx:02}",
            intent=MEANINGS[case["intent"]],
            context="Vy nói “" + case["cue"] + "”",
        )
    for idx, task in enumerate(tasks):
        rows[len(scenes) + idx].update(case=f"voice_{idx:02}", intent=task)
    for r in rows:
        r.update(set_id=HOLDOUT_ID, usage={"reported_model": "fixture-only"})
    write_forms(rows, new)
    forms, keys, legacy = archived_round(new)
    assert not legacy
    assert keys != archived_round(old)[1]
    assert HOLDOUT_ID not in str(forms) and "fixture-only" not in str(forms)
    with pytest.raises(ValueError, match="matching"):
        score_files(new, old_returns)
    responses = []
    for reader in range(1, 4):
        form = forms[str(reader)]
        answers = {
            i["id"]: {"voice": 1} if i["kind"] == "voice" else dict.fromkeys(FIELDS, 4)
            for i in form["items"]
        }
        path = new / f"return-{reader}.json"
        save(
            path,
            {
                "reader": reader,
                "local": True,
                "protocol": "reader_v2",
                "form_id": form["form_id"],
                "answers": answers,
            },
        )
        responses.append(path)
    result = report(trial_root, readers=responses, reader_round="holdout")
    assert result["readers"]["round"] == "holdout"
    assert result["readers"]["status"] == "verify_independence"
    with pytest.raises(ValueError, match="matching"):
        score_files(old, responses)
    before = {p: p.read_bytes() for p in new.iterdir()}
    with pytest.raises(FileExistsError):
        write_forms(rows, new)
    assert all(p.read_bytes() == b for p, b in before.items())
    rows[1].pop("set_id")
    save(new / "audit.json", rows)
    with pytest.raises(ValueError, match="set mismatch"):
        archived_round(new)
    rows[1]["set_id"] = HOLDOUT_ID
    rows[1]["context"] = rows[0]["context"]
    save(new / "audit.json", rows)
    with pytest.raises(ValueError, match="holdout scene"):
        archived_round(new)


async def test_voice_comparison_checks_anonymity_without_retaining_drafts(monkeypatch):
    drafts = iter(
        ["<think>draft</think>", "Chị dọn giùm bàn này nha.", "Lau bàn này giùm nha."]
    )

    async def fake(route, messages, publish, metrics):
        assert messages[1]["content"] == TASKS[2]
        assert "Chị dọn" not in str(messages)
        metrics.update(prompt_tokens=22, reported_model="fixture")
        return next(drafts)

    monkeypatch.setattr("scripts.reader_trial.generate", fake)
    sample_row = await voice_sample(Settings("fixture"), 2, TASKS[2])
    assert sample_row["line"] == "Lau bàn này giùm nha."
    assert sample_row["answer"] == 2
    assert [a.get("rejected") for a in sample_row["attempts"]] == [
        "format",
        "address",
        None,
    ]
    assert "Chị dọn" not in str(sample_row) and "<think>" not in str(sample_row)
    assert sum(a["prompt_tokens"] for a in sample_row["attempts"]) == 66


@pytest.mark.parametrize("outage", [True, False])
async def test_no_transport_retry_or_unbounded_comparison_attempts(monkeypatch, outage):
    calls = []

    async def fake(*args):
        calls.append(1)
        if outage:
            raise StreamError("timeout")
        return "Chị lau bàn giùm em."

    monkeypatch.setattr("scripts.reader_trial.generate", fake)
    with pytest.raises(StreamError if outage else ValueError):
        await voice_sample(Settings("fixture"), 2, TASKS[2])
    assert len(calls) == (1 if outage else 3)


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def archive(folder, legacy=False):
    folder.mkdir()
    rows, keys, returns = sample()
    forms, _ = round_data(rows)
    save(folder / "audit.json", rows)
    save(folder / "keys.json", keys)
    paths = []
    for response in returns:
        reader = response["reader"]
        form = dict(forms[str(reader)])
        if legacy:
            form.pop("form_id")
        else:
            response.update(protocol="reader_v2", form_id=form["form_id"])
        (folder / f"reader-{reader}.html").write_text(render(form), encoding="utf-8")
        paths.append(folder / f"reader-{reader}.json")
        save(paths[-1], response)
    return rows, returns, paths


@pytest.fixture
def trial_root():
    with TemporaryDirectory() as folder:
        yield Path(folder)


def test_refresh_keeps_legacy_pages_and_fails_on_drift(trial_root):
    folder = trial_root / "reader-review"
    rows, responses, paths = archive(folder, legacy=True)
    original = {p: p.read_bytes() for p in folder.iterdir()}
    refresh(folder)
    refresh(folder)
    assert all(p.read_bytes() == content for p, content in original.items())
    assert len(list((folder / "resumable").glob("*.html"))) == 3
    assert score_files(folder, paths)["unbound_readers"] == [1, 2, 3]
    forms, _ = round_data(rows)
    save(
        paths[1],
        dict(responses[1], protocol="reader_v2", form_id=forms["2"]["form_id"]),
    )
    assert score_files(folder, paths)["unbound_readers"] == [1, 3]
    rows[4]["line"] = "Nội dung khác"
    save(folder / "audit.json", rows)
    with pytest.raises(ValueError, match="Original form"):
        refresh(folder)
    with pytest.raises(ValueError):
        score_files(folder, paths)


def test_final_forms_are_bound_and_drafts_cannot_be_scored(trial_root):
    folder = trial_root / "reader-review"
    _, responses, paths = archive(folder)
    assert score_files(folder, paths)["unbound_readers"] == []
    for replacement in (
        dict(responses[0], protocol="reader_draft_v1"),
        dict(responses[0], form_id=responses[1]["form_id"]),
        dict(responses[0], cursor=0),
        {k: v for k, v in responses[0].items() if k not in ("protocol", "form_id")},
    ):
        save(paths[0], replacement)
        with pytest.raises(ValueError):
            score_files(folder, paths)
    save(paths[0], responses[0])
    save(folder / "keys.json", {})
    with pytest.raises(ValueError, match="answer key"):
        refresh(folder)
    assert not (folder / "resumable").exists()


def test_adjudication_requires_exact_fields_and_reasons_and_keeps_original(trial_root):
    folder = trial_root / "reader-review"
    _, responses, paths = archive(folder)
    answer = next(a for a in responses[0]["answers"].values() if a.get("natural") == 1)
    answer.update(notes="Riêng tư </script>", fidelity=2)
    save(paths[0], responses[0])
    initial = score_files(folder, paths, review_form_requested=True)
    assert initial["review_index"]["12"]["fields"] == ["natural", "fidelity"]
    assert report(trial_root, paths)["readers"]["status"] == "adjudicate"
    with pytest.raises(FileExistsError):
        score_files(folder, paths, review_form_requested=True)
    html = (folder / "adjudication.html").read_text(encoding="utf-8")
    public = json.JSONDecoder().raw_decode(html.split("const data=")[1])[0]
    assert "Riêng tư </script>" not in html
    assert not any(
        k in json.dumps(public) for k in ("reader", "source", "local", "case")
    )
    assert len(public["items"]) == 2
    result = {
        "protocol": "adjudication_v1",
        "review_id": public["review_id"],
        "answers": {
            item["id"]: {"rating": 3, "notes": "Lý do riêng."}
            for item in public["items"]
        },
    }
    path = folder / "adjudication.json"
    save(path, result)
    scored = report(trial_root, list(reversed(paths)), adjudication=path)["readers"]
    assert scored["status"] == "verify_independence"
    assert scored["natural_and_role"] == scored["intent"] == 60
    assert (
        scored["adjudicated"]["natural_and_role"]
        == scored["adjudicated"]["intent"]
        == 59
    )
    assert scored["review_index"] == initial["review_index"]
    assert "Riêng tư" not in str(scored) and "Lý do riêng" not in str(scored)
    with pytest.raises(ValueError):
        report(trial_root, adjudication=path)
    for invalid in (
        None,
        dict(result, protocol="adjudication_draft_v1"),
        dict(result, answers={}),
        dict(result, answers=dict(result["answers"], extra={})),
        dict(
            result,
            answers=dict(
                result["answers"], review_001={"rating": True, "notes": "Lý do."}
            ),
        ),
        dict(
            result,
            answers=dict(result["answers"], review_001={"rating": 4, "notes": "  "}),
        ),
    ):
        save(path, invalid)
        with pytest.raises(ValueError):
            report(trial_root, paths, adjudication=path)
    save(path, result)
    responses[2]["answers"]["item_84"]["notes"] = "Đã sửa."
    save(paths[2], responses[2])
    with pytest.raises(ValueError, match="exact returns"):
        report(trial_root, paths, adjudication=path)

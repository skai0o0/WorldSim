from copy import deepcopy

import pytest

from scripts.reader_trial import FIELDS, TASKS, form_data, read_scenes, score


def test_blinded_forms_and_scoring():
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

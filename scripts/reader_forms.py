"""Offline form identity, rendering and private disagreement review."""

import hashlib
import json
from pathlib import Path


def fingerprint(payload):
    content = json.dumps(
        payload,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    )
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def reading_form(reader, items):
    data = {"reader": reader, "items": items}
    return {**data, "form_id": fingerprint(data)}


def render(data):
    template = Path(__file__).with_name("reader-form.html").read_text(encoding="utf-8")
    payload = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    if template.count("/*DATA*/null") != 1:
        raise ValueError("Missing form data slot")
    return template.replace("/*DATA*/null", payload)


def verify_original(path, form):
    text = path.read_text(encoding="utf-8")
    _, marker, source = text.partition("const data=")
    if not marker:
        raise ValueError("Missing original form")
    original, _ = json.JSONDecoder().raw_decode(source)
    legacy = {"reader": form["reader"], "items": form["items"]}
    if original != legacy and original != form:
        raise ValueError("Original form does not match the archived round")
    return original == legacy


def review_form(forms, returns, index):
    """Keep the source key and reader identities out of the adjudicator's view."""
    items = []
    mapping = {}
    responses = sorted(returns, key=lambda r: r["reader"])
    public = {item["id"]: item for item in forms["1"]["items"]}
    for case, conflict in sorted(index.items()):
        ids = conflict["items_by_reader"]
        scene = public[ids["1"]]
        for field in conflict["fields"]:
            item_id = f"review_{len(items) + 1:03}"
            mapping[item_id] = (case, field)
            choices = []
            for result in responses:
                answer = result["answers"][ids[str(result["reader"])]]
                choices.append(
                    {"rating": answer[field], "notes": answer.get("notes", "")}
                )
            items.append(
                {
                    "id": item_id,
                    "context": scene["context"],
                    "intent": scene["intent"],
                    "line": scene["line"],
                    "field": field,
                    "choices": sorted(
                        choices, key=lambda row: (row["rating"], row["notes"])
                    ),
                }
            )
    identity = fingerprint(
        {
            "forms": [forms[str(i)]["form_id"] for i in range(1, 4)],
            "responses": responses,
            "items": items,
        }
    )
    return {"review_id": identity, "items": items}, mapping


def adjudicated_ratings(data, mapping, result):
    if (
        not mapping
        or not isinstance(result, dict)
        or set(result) != {"protocol", "review_id", "answers"}
        or result["protocol"] != "adjudication_v1"
        or result["review_id"] != data["review_id"]
        or not isinstance(result["answers"], dict)
        or result["answers"].keys() != mapping.keys()
    ):
        raise ValueError("Expected a complete adjudication for these exact returns")
    corrections = {}
    for item_id, target in mapping.items():
        answer = result["answers"][item_id]
        if (
            not isinstance(answer, dict)
            or set(answer) != {"rating", "notes"}
            or type(answer["rating"]) is not int
            or not 1 <= answer["rating"] <= 5
            or not isinstance(answer["notes"], str)
            or not answer["notes"].strip()
        ):
            raise ValueError("Each disputed field requires a rating and a reason")
        corrections[target] = answer["rating"]
    return corrections

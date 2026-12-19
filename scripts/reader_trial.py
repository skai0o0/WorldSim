"""Prepare local blinded reading forms or score three independent returns."""

import argparse
import asyncio
import csv
import json
import os
import random
import re
import unicodedata
from dataclasses import replace
from getpass import getpass
from pathlib import Path
from statistics import median

from scripts.compare_routes import read_json
from scripts.reader_forms import (
    adjudicated_ratings,
    fingerprint,
    reading_form,
    render,
    review_form,
    verify_original,
)
from server.config import LOCAL, ROOT, Settings
from server.inference import generate
from server.scene.seed import MAI, VY, initial_state, words
from server.scene.writer import (
    LINES,
    LocalWriter,
    approved_line,
    prepare_writer,
    validate_line,
)

ROUNDS = {"original": "reader-review", "holdout": "reader-holdout"}
BASE = ROOT / ".local" / ROUNDS["original"]
HOLDOUT_ID = "844e61328c09639bd4a49e0468afdc2970c63f3d1c42e83533c7ef451d56605d"
MEANINGS = {
    "handoff": "Nhận lời gửi cà mèn cho Huy vào chiều mai.",
    "ask_again": "Hỏi xem có gửi cà mèn cho Huy được không.",
    "call_back": "Gọi Vy lại để hỏi thêm một chút.",
    "confirm_shift": "Xác nhận sẽ đứng thay chiều mai.",
    "decline_help": "Từ chối giúp đỡ vì có thể tự xếp hộp.",
    "remind": "Nhắc em gái khoan chuyển tiền cọc.",
    "accept_callback": "Đồng ý để em gái gọi lại sau.",
}
PROFILES = [
    "Bạn cùng ca, 28 tuổi. Nói gọn, vào thẳng việc, thường nêu thứ cần làm trước.",
    "Bạn cùng ca, 29 tuổi. Quan tâm người nghe, hay hỏi xem có tiện không.",
    "Bạn cùng ca, 28 tuổi. Nói nhẹ, thường đưa một lý do trước khi đề nghị.",
]
VOICES = [
    "A concise coworker who starts with the task.",
    "A considerate coworker who checks convenience with a question.",
    "A soft-spoken coworker who leads with a reason for the suggestion.",
]
TASKS = [
    "Nhờ che giùm rổ rau vì sắp mưa.",
    "Nhờ châm nước trà vì khách sắp tới.",
    "Đề nghị lau mặt bàn còn dính dầu.",
    "Rủ ăn sớm trước giờ đông khách.",
    "Nhắc khóa cửa sau vì đã hết ca.",
    "Nhờ đếm lại chén vì có bàn đặt trước.",
    "Nhờ mua thêm đá vì trời nóng.",
    "Đề nghị nghỉ vài phút vì quán đã vắng.",
    "Rủ đi đường vòng vì hẻm đang ngập.",
    "Đề nghị mang cơm qua quầy vì sợ nguội.",
    "Nhắc dời xe vì sắp có xe tải vào.",
    "Nhờ thay bóng đèn vì góc bếp tối.",
    "Nhờ đưa khăn vì bàn vừa đổ nước.",
    "Đề nghị mở cửa sổ vì bếp nóng.",
    "Nhờ nhấc nồi xuống vì cơm đã chín.",
    "Đề nghị nhận ca sớm vì có khách đoàn.",
    "Nhờ để riêng hai phần chay vì có khách đặt.",
    "Đề nghị tắt quạt vì giấy đang bay.",
    "Nhắc kiểm tra tủ vì có tiếng lạ.",
    "Đề nghị cất ghế vì sắp đóng cửa.",
    "Nhờ đem thêm muỗng vì khay đã hết.",
    "Nhờ dán lại thực đơn vì băng keo bong.",
    "Rủ đi bộ về vì trời mát.",
    "Nhờ cất thùng giấy vì trời chuyển mưa.",
]
FIELDS = ("natural", "role", "relationship", "implication", "fidelity")


def read_scenes(filename="reader-scenes.tsv"):
    with (ROOT / "examples" / filename).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def materials(round_name):
    if round_name == "original":
        return read_scenes(), TASKS
    rows = read_scenes("reader-holdout.tsv")
    if round_name != "holdout" or fingerprint(rows) != HOLDOUT_ID:
        raise ValueError("Unknown or modified reading set")
    return (
        [r for r in rows if r["intent"] != "voice"],
        [r["cue"] for r in rows if r["intent"] == "voice"],
    )


def blinded_line(line):
    # Preserve the original forms' one optional-object omission.
    line = re.sub(r"\bgiúp mình (?=với|để)", "giúp ", line)
    if re.search(
        r"\b(mình|anh|chị|em|tui|tôi|bạn|cậu|cô|chú|bác)\b", line, re.IGNORECASE
    ):
        raise ValueError("Review a voice passage for identifying address")
    return line


def form_data(rows, index):
    seed = rows[0].get("set_id")
    rng = random.Random(f"{seed}:{index}" if seed else 91403 + index)
    result = []
    key = {}
    for kind in ("scene", "voice"):
        order = [r for r in rows if r["kind"] == kind]
        rng.shuffle(order)
        for row in order:
            public = {k: row[k] for k in ("kind", "context", "intent", "line")}
            if kind == "voice":
                public["line"] = blinded_line(public["line"])
            else:
                public["context"] = public["context"].replace(
                    "tiền cọc. Vy nói", "tiền cọc. Vy nhắn"
                )
            choices = list(range(3))
            rng.shuffle(choices)
            if kind == "voice":
                public["options"] = [PROFILES[x] for x in choices]
            public["id"] = f"item_{len(result) + 1:02}"
            result.append(public)
            key[public["id"]] = {
                "case": row["case"],
                "kind": kind,
                "answer": choices.index(row["answer"]) + 1 if kind == "voice" else None,
            }
    return result, key


def round_data(rows):
    keys = {}
    forms = {}
    for i in range(1, 4):
        items, key = form_data(rows, i)
        keys[str(i)] = key
        forms[str(i)] = reading_form(i, items)
    return forms, keys


def write_pages(folder, forms):
    for reader, form in forms.items():
        page = render(form)
        path = folder / f"reader-{reader}.html"
        if path.exists():
            if path.read_text(encoding="utf-8") != page:
                raise ValueError("Preserve the existing form before updating it")
            continue
        with path.open("x", encoding="utf-8") as output:
            output.write(page)


def write_forms(rows, folder):
    if folder.exists() and any(folder.iterdir()):
        raise FileExistsError("The existing reading round is preserved.")
    forms, keys = round_data(rows)
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / "audit.json").open("x", encoding="utf-8") as out:
        json.dump(rows, out, ensure_ascii=False)
    write_pages(folder, forms)
    with (folder / "keys.json").open("x", encoding="utf-8") as out:
        json.dump(keys, out)


def verify_holdout(rows):
    scenes, tasks = materials("holdout")
    for idx, case in enumerate(scenes):
        row = rows[idx]
        if (
            row["kind"] != "scene"
            or row["case"] != f"scene_{idx:02}"
            or row["intent"] != MEANINGS[case["intent"]]
            or not row["context"].endswith("“" + case["cue"] + "”")
        ):
            raise ValueError("Unexpected holdout scene")
    for idx, task in enumerate(tasks):
        row = rows[len(scenes) + idx]
        if (
            row["kind"] != "voice"
            or row["case"] != f"voice_{idx:02}"
            or row["answer"] != idx % 3
            or row["intent"] != task
        ):
            raise ValueError("Unexpected holdout comparison")


def archived_round(folder):
    rows = read_json(folder / "audit.json")
    expected = HOLDOUT_ID if folder.name == ROUNDS["holdout"] else None
    if len(rows) != 84 or any(row.get("set_id") != expected for row in rows):
        raise ValueError("Reading set mismatch")
    if expected:
        verify_holdout(rows)
    forms, keys = round_data(rows)
    if keys != read_json(folder / "keys.json"):
        raise ValueError("Archived answer key mismatch")
    legacy = set()
    for reader, form in forms.items():
        if verify_original(folder / f"reader-{reader}.html", form):
            if expected:
                raise ValueError("The holdout requires bound reader forms")
            legacy.add(int(reader))
    return forms, keys, legacy


def refresh(folder):
    forms, _, _ = archived_round(folder)
    target = folder / "resumable"
    target.mkdir(exist_ok=True)
    write_pages(target, forms)


def usage(settings, metrics):
    return {
        "requested_model": settings.model,
        "reported_model": metrics.get("reported_model"),
        "prompt_tokens": metrics.get("prompt_tokens"),
        "completion_tokens": metrics.get("completion_tokens"),
    }


async def voice_sample(settings, idx, task):
    """Return the first anonymous comparison. Keep only safe attempt metadata."""
    attempts = []
    for lead in (
        "Omit the speaker and listener.",
        "Use an impersonal construction with the subject omitted.",
        "Speak directly about the task. Leave out every reference to either coworker.",
    ):
        messages = [
            {
                "role": "system",
                "content": (
                    "Write one short, natural Southern Vietnamese line to a coworker of similar age "
                    "at a Ho Chi Minh City rice shop. "
                    + VOICES[idx % 3]
                    + " "
                    + lead
                    + " No names, address terms, personal pronouns, narration or explanation. "
                    "Avoid these words even in requests: mình, anh, chị, em, tui, tôi, bạn, cậu, cô, chú, bác. "
                    "Output only the line."
                ),
            },
            {"role": "user", "content": task},
        ]
        metrics = {}
        raw = await generate(
            replace(settings, max_tokens=90), messages, lambda _: None, metrics
        )
        attempt = usage(settings, metrics)
        attempts.append(attempt)
        line = unicodedata.normalize("NFC", raw).strip().strip('“”"')
        if not line or len(line) > 200 or re.search(r'[<>*\n\r“”"]', line):
            attempt["rejected"] = "format"
            continue
        try:
            blinded_line(line)
        except ValueError:
            attempt["rejected"] = "address"
            continue
        return {
            "case": f"voice_{idx:02}",
            "kind": "voice",
            "context": "Hai người cùng ca ở quán cơm.",
            "intent": task,
            "line": line,
            "answer": idx % 3,
            "source": "local_model",
            "attempts": attempts,
        }
    raise ValueError(f"No anonymous passage for comparison {idx + 1}")


async def prepare(round_name="original"):
    folder = ROOT / ".local" / ROUNDS[round_name]
    if folder.exists() and any(folder.iterdir()):
        raise RuntimeError("The existing reading round is preserved.")
    scenes, tasks = materials(round_name)
    settings = Settings.load()
    if settings.base != LOCAL or os.getenv("WORLDSIM_ENABLE_HOSTED", "0") != "0":
        raise RuntimeError("Loopback only")
    if not settings.key:
        settings = replace(settings, key=getpass("WorldSim inference key: "))
    if not settings.key:
        raise RuntimeError("Missing key")
    comparisons = [
        await voice_sample(settings, i, task) for i, task in enumerate(tasks)
    ]
    print(
        "Comparisons",
        len(comparisons),
        "attempts",
        sum(len(r["attempts"]) for r in comparisons),
        flush=True,
    )
    rows = []
    residents = initial_state()["residents"]
    writer = LocalWriter(settings, generate)
    for idx, case in enumerate(scenes):
        choice = case["intent"]
        actor = LINES[choice][0]
        kind = "read" if actor == MAI else "speech"
        cue = words(kind, 0, VY, actor, case["cue"])
        person = residents[actor]
        metrics = {}
        prepared = prepare_writer(person, choice, cue, 8 if actor == MAI else 2)
        draft = await writer.request(prepared["packet"], metrics)
        accepted = validate_line(choice, draft, cue.words)
        line = accepted or validate_line(
            choice, approved_line(choice, cue.words), cue.words
        )
        if line is None:
            raise ValueError("Invalid wording")
        context = {
            "Mai": "Mai là chị của Vy. Hai chị em đang nhắn riêng về tiền cọc.",
            "Huy": "Huy đang xếp hộp cơm cạnh Vy ở quầy.",
            "Cô Sáu": "Cô Sáu là khách quen. Cô đang hỏi Vy để trả cà mèn cho Mai.",
        }[person["name"]]
        rows.append(
            {
                "case": f"scene_{idx:02}",
                "kind": "scene",
                "context": context + " Vy nói “" + case["cue"] + "”",
                "intent": MEANINGS[choice],
                "line": line,
                "source": "local_model" if accepted else "approved_line",
                "usage": usage(settings, metrics),
            }
        )
    print(
        "Scenes",
        len(rows),
        "fallbacks",
        sum(r["source"] == "approved_line" for r in rows),
        flush=True,
    )
    rows.extend(comparisons)
    if round_name == "holdout":
        for row in rows:
            row["set_id"] = HOLDOUT_ID
    write_forms(rows, folder)
    print("Forms ready", len(rows))


def totals(medians, corrections=None):
    corrections = corrections or {}
    natural = fidelity = 0
    for case, scores in medians.items():
        values = {k: corrections.get((case, k), v) for k, v in scores.items()}
        natural += int(values["natural"] >= 4 and values["role"] >= 4)
        fidelity += int(values["fidelity"] >= 4)
    return {
        "natural_and_role": natural,
        "intent": fidelity,
        "natural_and_role_observed": natural >= 48,
        "intent_observed": fidelity >= 57,
    }


def score(
    keys, returns, *, forms=None, legacy=None, review_path=None, adjudication=None
):
    if (
        len(returns) != 3
        or any(
            not isinstance(r, dict)
            or type(r.get("reader")) is not int
            or type(r.get("local")) is not bool
            or not isinstance(r.get("answers"), dict)
            for r in returns
        )
        or {r["reader"] for r in returns} != {1, 2, 3}
    ):
        raise ValueError("Three distinct forms required")
    if sum(r["local"] is True for r in returns) < 2:
        raise ValueError("Two readers familiar with the setting required")
    scenes = {}
    questions = {}
    voices = []
    unbound = []
    for result in returns:
        reader = result["reader"]
        common = {"reader", "local", "answers"}
        if set(result) == common and (forms is None or reader in (legacy or set())):
            unbound.append(reader)
        elif (
            forms is None
            or set(result) != common | {"protocol", "form_id"}
            or result["protocol"] != "reader_v2"
            or result["form_id"] != forms[str(reader)]["form_id"]
        ):
            raise ValueError("Expected a final response for the matching reader form")
        key = keys[str(reader)]
        answers = result["answers"]
        if answers.keys() != key.keys():
            raise ValueError("Incomplete response")
        for item, reference in key.items():
            answer = answers[item]
            if type(answer) is not dict or type(answer.get("notes", "")) is not str:
                raise ValueError("Invalid answer")
            expected = {"voice"} if reference["kind"] == "voice" else set(FIELDS)
            if set(answer) - {"notes"} != expected:
                raise ValueError("Incorrect answer fields")
            if reference["kind"] == "voice":
                if type(answer["voice"]) is not int or not 1 <= answer["voice"] <= 3:
                    raise ValueError("Invalid voice")
                voices.append(answer["voice"] == reference["answer"])
            else:
                if any(
                    type(answer[k]) is not int or not 1 <= answer[k] <= 5
                    for k in FIELDS
                ):
                    raise ValueError("Invalid rating")
                scenes.setdefault(reference["case"], []).append(answer)
                questions.setdefault(reference["case"], {})[str(result["reader"])] = (
                    item
                )
    if (
        len(scenes) != 60
        or len(voices) != 72
        or any(len(items) != 3 for items in questions.values())
    ):
        raise ValueError("Invalid sample")
    conflicts = []
    review = {}
    medians = {}
    for key, ratings in scenes.items():
        values = {k: [r[k] for r in ratings] for k in FIELDS}
        disagree = [k for k, v in values.items() if max(v) - min(v) >= 2]
        if disagree:
            conflicts.append(key)
            review[key] = {"fields": disagree, "items_by_reader": questions[key]}
        medians[key] = {k: median(v) for k, v in values.items()}
    summary = {
        **totals(medians),
        "unbound_readers": sorted(unbound),
        "scenes": 60,
        "voice_correct": sum(voices),
        "voice_total": len(voices),
        "needs_review": conflicts,
        "review_index": review,
    }
    if review_path is not None or adjudication is not None:
        if (
            not forms
            or not conflicts
            or (review_path is not None and adjudication is not None)
        ):
            raise ValueError("Expected one review operation on disputed fields")
        data, mapping = review_form(forms, returns, review)
        if review_path is not None:
            with review_path.open("x", encoding="utf-8") as output:
                output.write(render(data))
        else:
            changes = adjudicated_ratings(data, mapping, adjudication)
            summary["adjudicated"] = {
                "fields": len(changes),
                **totals(medians, changes),
            }
    return summary


def score_files(folder, readers, *, review_form_requested=False, adjudication=None):
    forms, keys, legacy = archived_round(folder)
    resolution = read_json(adjudication) if adjudication is not None else None
    if adjudication is not None and not isinstance(resolution, dict):
        raise ValueError("Expected an adjudication response")
    return score(
        keys,
        [read_json(path) for path in readers],
        forms=forms,
        legacy=legacy,
        review_path=folder / "adjudication.html" if review_form_requested else None,
        adjudication=resolution,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--round", choices=ROUNDS, default="original")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--score", nargs=3, type=Path)
    mode.add_argument("--refresh", action="store_true")
    review = parser.add_mutually_exclusive_group()
    review.add_argument("--review-form", action="store_true")
    review.add_argument("--adjudication", type=Path)
    args = parser.parse_args()
    folder = ROOT / ".local" / ROUNDS[args.round]
    if (args.review_form or args.adjudication) and not args.score:
        parser.error("Review requires --score and three reader files")
    if not args.score and not args.refresh:
        asyncio.run(prepare(args.round))
    else:
        try:
            if args.refresh:
                refresh(folder)
                print(f"Verified offline forms in .local/{folder.name}/resumable")
            else:
                print(
                    json.dumps(
                        score_files(
                            folder,
                            args.score,
                            review_form_requested=args.review_form,
                            adjudication=args.adjudication,
                        ),
                        indent=2,
                    )
                )
        except (ValueError, KeyError, TypeError, AttributeError, OSError):
            parser.error(
                "Check archived forms, response files and existing review output. No files are overwritten."
            )

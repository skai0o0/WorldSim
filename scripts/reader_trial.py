"""Prepare local blinded reading forms or score three independent returns."""

import argparse
import asyncio
import csv
import json
import os
import random
import re
from dataclasses import replace
from getpass import getpass
from statistics import median

from server.config import LOCAL, ROOT, Settings
from server.inference import generate
from server.scene.seed import MAI, VY, initial_state, words
from server.scene.writer import LINES, LocalWriter, approved_line, packet, validate_line

BASE = ROOT / ".local" / "reader-review"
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


def read_scenes():
    with (ROOT / "examples" / "reader-scenes.tsv").open(
        encoding="utf-8", newline=""
    ) as f:
        return list(csv.DictReader(f, delimiter="\t"))


def form_data(rows, index):
    rng = random.Random(91403 + index)
    result = []
    key = {}
    for kind in ("scene", "voice"):
        order = [r for r in rows if r["kind"] == kind]
        rng.shuffle(order)
        for row in order:
            public = {k: row[k] for k in ("kind", "context", "intent", "line")}
            if kind == "voice":
                # Drop the optional object of a request in anonymized comparisons only.
                public["line"] = re.sub(
                    r"\bgiúp mình (?=với|để)", "giúp ", public["line"]
                )
                if re.search(
                    r"\b(mình|anh|chị|em|tui|tôi|bạn|cậu|cô|chú|bác)\b",
                    public["line"],
                    re.IGNORECASE,
                ):
                    raise ValueError("Review a voice passage for identifying address")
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


def write_forms(rows):
    base = (ROOT / "scripts" / "reader-form.html").read_text(encoding="utf-8")
    keys = {}
    for i in range(1, 4):
        items, key = form_data(rows, i)
        keys[str(i)] = key
        payload = json.dumps({"reader": i, "items": items}, ensure_ascii=False).replace(
            "<", "\\u003c"
        )
        (BASE / f"reader-{i}.html").write_text(
            base.replace("/*DATA*/null", payload), encoding="utf-8"
        )
    (BASE / "keys.json").write_text(json.dumps(keys), encoding="utf-8")


async def prepare():
    if (BASE / "keys.json").exists():
        raise RuntimeError(
            "Existing review is preserved. Archive it before opening another round."
        )
    settings = Settings.load()
    if settings.base != LOCAL or os.getenv("WORLDSIM_ENABLE_HOSTED", "0") != "0":
        raise RuntimeError("Loopback only")
    if not settings.key:
        settings = replace(settings, key=getpass("WorldSim inference key: "))
    if not settings.key:
        raise RuntimeError("Missing key")
    rows = []
    BASE.mkdir(parents=True, exist_ok=True)
    residents = initial_state()["residents"]
    writer = LocalWriter(settings, generate)
    for idx, case in enumerate(read_scenes()):
        choice = case["intent"]
        actor = LINES[choice][0]
        kind = "read" if actor == MAI else "speech"
        cue = words(kind, 0, VY, actor, case["cue"])
        person = residents[actor]
        metrics = {}
        draft = await writer.request(
            packet(person, choice, cue, 8 if actor == MAI else 2), metrics
        )
        accepted = validate_line(choice, draft)
        line = accepted or validate_line(choice, approved_line(choice))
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
            }
        )
    print(
        "Scenes",
        len(rows),
        "fallbacks",
        sum(r["source"] == "approved_line" for r in rows),
        flush=True,
    )
    for idx, task in enumerate(TASKS):
        messages = [
            {
                "role": "system",
                "content": "Write one very short, natural spoken Vietnamese line at a neighborhood rice shop. "
                + VOICES[idx % 3]
                + " No name, title, personal pronoun, quote marks, narration, or explanation. Address a coworker of similar age.",
            },
            {"role": "user", "content": task},
        ]
        line = await generate(
            replace(settings, max_tokens=90), messages, lambda _: None, {}
        )
        if len(line) > 200 or re.search(r"[<>*\n]", line):
            raise ValueError("Unexpected voice output")
        rows.append(
            {
                "case": f"voice_{idx:02}",
                "kind": "voice",
                "context": "Hai người cùng ca ở quán cơm.",
                "intent": task,
                "line": line.strip('“”"'),
                "answer": idx % 3,
                "source": "local_model",
            }
        )
    (BASE / "audit.json").write_text(
        json.dumps(rows, ensure_ascii=False), encoding="utf-8"
    )
    write_forms(rows)
    print("Forms ready", len(rows))


def score(keys, returns):
    if (
        len(returns) != 3
        or any(
            type(r["reader"]) is not int or type(r["local"]) is not bool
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
    for result in returns:
        key = keys[str(result["reader"])]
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
    natural = fidelity = 0
    for key, ratings in scenes.items():
        values = {k: [r[k] for r in ratings] for k in FIELDS}
        disagree = [k for k, v in values.items() if max(v) - min(v) >= 2]
        if disagree:
            conflicts.append(key)
            review[key] = {"fields": disagree, "items_by_reader": questions[key]}
        natural += int(median(values["natural"]) >= 4 and median(values["role"]) >= 4)
        fidelity += int(median(values["fidelity"]) >= 4)
    return {
        "natural_and_role": natural,
        "intent": fidelity,
        "scenes": 60,
        "voice_correct": sum(voices),
        "voice_total": len(voices),
        "needs_review": conflicts,
        "review_index": review,
        "natural_and_role_observed": natural >= 48,
        "intent_observed": fidelity >= 57,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--score", nargs=3)
    args = parser.parse_args()
    if args.score:
        from pathlib import Path

        print(
            score(
                json.loads((BASE / "keys.json").read_text(encoding="utf-8")),
                [json.loads(Path(p).read_text(encoding="utf-8")) for p in args.score],
            )
        )
    else:
        asyncio.run(prepare())

"""Conversation continuity in a shared area with scoped question receipts."""

from uuid import uuid4

import pytest

from server.life.templates import MANAGER
from server.play.contracts import PlayMemory
from server.scene.seed import HUY, MAI, VY
from tests.test_play import begin, heard_by, interior, path, setup, submit

pytest_plugins = ["tests.test_play"]
SHIFT = '"Anh Huy ơi, bữa nay anh mấy giờ tan ca?"'
MAI_TOO = '"Còn chị Mai thì sao?"'
ROLE = '"Chị ơi, hôm nay chị làm tới mấy giờ?"'


async def test_unsent_draft_cannot_change_another_residents_public_followup(local):
    client, calls = local
    packets = []
    for draft in (None, "Đợi ở cổng sau.", "Đợi ngoài sân."):
        v = await begin(client)
        v = await submit(client, v, SHIFT)
        if draft:
            v = await submit(client, v, f'*Tôi soạn nháp cho anh Huy.* "{draft}"')
        v = await submit(client, v, MAI_TOO)
        assert v["trace"][0]["addressing"]["question"] == 1 and v["draft"] == draft
        packets.append((calls.decisions[-1], calls[-1]))
    assert packets[0] == packets[1] == packets[2]


async def test_day_and_name_need_different_evidence(local):
    client, calls = local
    v = await begin(client)
    v = await submit(client, v, SHIFT)
    for words in ('"Còn mai?"', '"Mai thì sao?"'):
        v = await submit(client, v, words)
        assert v["reason"] == "day_or_person" and v["revision"] == 1
    assert len(calls) == 1
    v = await submit(client, v, '"Còn Mai thì sao?"')
    assert v["trace"][0]["speaker"] == MAI
    assert "7 giờ tối" in v["feed"][-1]["text"]


async def test_private_addresses_cannot_override_the_chosen_recipient_even_at_send(
    local,
):
    client, calls = local
    v = await begin(client)
    for channel in ("whisper", "message"):
        v = await submit(client, v, ROLE, channel=channel, target=HUY)
        assert v["reason"] == "recipient" and v["revision"] == 0
    v = await submit(
        client, v, '*Tôi soạn nháp cho anh Huy.* "Chị Mai ơi, em đợi ở cửa."'
    )
    v = await submit(client, v, "*Tôi gửi bản nháp.*")
    assert v["reason"] == "recipient" and v["draft"] and not calls
    for person in (HUY, MAI):
        assert not any(
            "đợi ở cửa" in e["text"] for e in await heard_by(client, v, person)
        )


async def test_arrival_between_two_sentences_denies_the_incoming_speaker_the_question(
    local,
):
    client, calls = local
    v = await begin(client, setup(minute=719))
    v = await submit(client, v, SHIFT + " " + MAI_TOO)
    assert v["status"] == "done" and v["trace"][1]["speaker"] == MAI
    assert MAI not in v["trace"][0]["audience"] and MAI in v["trace"][1]["audience"]
    assert (
        calls.decisions[-1]["missing_topic"]
        and "today_shift" not in calls.decisions[-1]
    )
    assert calls[-1]["task"] == "missing_topic" and "shared_question" not in calls[-1]
    assert SHIFT[1:-1] not in str(await heard_by(client, v, MAI))


async def test_short_shift_question_without_punctuation_and_an_exclamation(local):
    client, calls = local
    v = await begin(client)
    v = await submit(client, v, '"Mấy giờ anh tan ca" "Còn chị Mai"')
    assert [t["speaker"] for t in v["trace"]] == [HUY, MAI]
    assert "7 giờ tối" in v["feed"][-1]["text"]
    assert v["trace"][-1]["considered"][0]["recalled"]["channel"] == "shared_question"
    assert not any("em ơi" in line for line in calls[-1]["alternatives"])
    v = await submit(client, v, '"Trời ơi, anh Huy ơi, mưa lớn quá!"')
    assert v["trace"][0]["speaker"] == HUY
    v = await submit(client, v, '"Trời ơi, mưa lớn quá!"')
    assert v["status"] == "done" and v["trace"][0]["addressing"]["basis"] == "floor"


@pytest.mark.parametrize("disclosure", ["open", "pair"])
async def test_second_speaker_only_has_access_to_their_own_shareable_memories(
    local, disclosure
):
    client, calls = local
    spec = setup()
    spec.memories = [
        PlayMemory(
            owner=HUY,
            contact=VY,
            days_ago=4,
            text="Huy trú mưa ở quán.",
            disclosure="open",
        ),
        PlayMemory(
            owner=MAI,
            contact=VY,
            days_ago=4,
            text="Mai ghé nhà dì lúc mưa.",
            disclosure=disclosure,
        ),
    ]
    v = await begin(client, spec)
    decision = {"move": "reply", "reaction": "neutral", "memory": 1}
    calls.planned.extend([decision, {**decision, "memory": int(disclosure == "open")}])
    v = await submit(client, v, '"Anh Huy ơi, anh nhớ bữa mưa lớn không?" ' + MAI_TOO)
    assert v["status"] == "done"
    assert "Huy trú mưa" not in str(calls.decisions[-1])
    assert ("ghé nhà dì" in str(calls.decisions[-1])) == (disclosure == "open")
    assert ("ghé nhà dì" in str(calls[-1])) == (disclosure == "open")
    assert calls[-1]["move"] == ("reply" if disclosure == "open" else "clarify")


async def test_current_gaze_disambiguates_a_title_without_swapping_the_address_pair(
    local,
):
    client, calls = local
    v = await begin(client)
    v = await submit(client, v, "*Tôi quay sang chị Lan.* *Tôi gật đầu.* " + ROLE)
    assert v["trace"][-1]["addressing"] == {"basis": "gaze", "target": MANAGER}
    assert calls[-1]["address"] == {"self_term": "chị", "address_term": "em"}
    assert "8 giờ tối" in v["feed"][-1]["text"]


async def test_follows_a_shared_question_but_uses_each_persons_own_schedule(local):
    client, calls = local
    v = await begin(client)
    v = await submit(client, v, SHIFT)
    assert v["trace"][0]["speaker"] == HUY and "3 giờ chiều" in v["feed"][-1]["text"]
    v = await submit(client, v, MAI_TOO)
    trace = v["trace"][0]
    assert trace["speaker"] == MAI and trace["addressing"]["question"] == 1
    assert trace["addressing"]["heard_at"] == 725
    assert calls.decisions[-1]["shared_question"] == SHIFT[1:-1]
    assert calls.decisions[-1]["today_shift"]["time"] == "7 giờ tối"
    assert "7 giờ tối" in v["feed"][-1]["text"]
    v = await submit(client, v, '"Vậy mấy giờ vô ca?"')
    assert v["trace"][0]["addressing"]["basis"] == "recent"
    assert "12 giờ trưa" in v["feed"][-1]["text"]
    v = await submit(client, v, '"Còn anh Huy?"')
    assert v["trace"][0]["addressing"]["question"] == 3
    assert v["trace"][0]["speaker"] == HUY and "8 giờ sáng" in v["feed"][-1]["text"]
    v = await submit(client, v, '"Anh ơi, hôm nay anh làm tới mấy giờ?"')
    assert v["trace"][0]["speaker"] == HUY and "3 giờ chiều" in v["feed"][-1]["text"]
    assert v["trace"][0]["addressing"]["basis"] == "address"


async def test_unrelated_open_questions_and_explicit_third_person_references(local):
    client, calls = local
    v = await begin(client)
    v = await submit(client, v, SHIFT)
    v = await submit(client, v, '"Chị Mai thường làm gì?"', target=HUY)
    assert v["trace"][0]["speaker"] == HUY
    v = await submit(client, v, MAI_TOO, target=HUY)
    assert v["trace"][0]["speaker"] == HUY
    assert "shared_question" not in calls.decisions[-1]
    v = await submit(client, v, '"Mọi người ơi, có ai ở đây không?"')
    assert v["trace"][0]["addressing"]["basis"] == "floor"
    assert not calls.decisions[-1]["addressed"]
    v = await submit(client, v, SHIFT, channel="whisper", target=MAI)
    assert v["reason"] == "recipient"
    assert not any(e["kind"] == "whisper" for e in await heard_by(client, v, MAI))


async def test_generic_question_retains_words_without_forwarding_someone_elses_answer(
    local,
):
    client, calls = local
    v = await begin(client)
    first = '"Anh Huy ơi, cuối tuần rảnh anh thích làm gì?"'
    v = await submit(client, v, first + " " + MAI_TOO)
    assert [t["speaker"] for t in v["trace"]] == [HUY, MAI]
    assert calls[-1]["shared_question"] == first[1:-1]
    assert calls[-1]["heard"] == MAI_TOO[1:-1]
    assert not calls[-1]["observations"] and not calls.decisions[-1]["episodes"]
    assert "Còn tùy bữa nữa." not in str(calls[-1])
    assert first[1:-1] not in str(v["trace"])
    v = await submit(client, v, '"Còn anh Huy?"')
    assert calls[-1]["shared_question"] == first[1:-1]


async def test_whispers_and_messages_never_supply_the_next_public_topic(local):
    client, calls = local
    packets = []
    for channel, secret in (("whisper", "tấm ảnh"), ("message", "phiếu hẹn")):
        v = await begin(client)
        v = await submit(client, v, SHIFT)
        v = await submit(
            client, v, f'"Anh còn giữ {secret} không?"', target=HUY, channel=channel
        )
        v = await submit(client, v, MAI_TOO)
        assert v["trace"][0]["speaker"] == MAI
        assert v["trace"][0]["considered"][0]["move"] == "clarify"
        assert (
            calls.decisions[-1]["missing_topic"] and "shared_question" not in calls[-1]
        )
        assert secret not in str(calls[-1])
        assert not any(secret in e["text"] for e in await heard_by(client, v, MAI))
        packets.append((calls.decisions[-1], calls[-1]))
    assert packets[0] == packets[1]


async def test_pause_survives_reload_and_resumes_only_unspoken_steps(local):
    client, calls = local
    v = await begin(client)
    v = await submit(client, v, "*Tôi đứng lên.* " + ROLE + " *Tôi ngồi xuống.*")
    assert v["status"] == "paused" and v["reason"] == "listener_needed"
    assert v["elapsed"] == 725 and v["revision"] == 1 and not calls
    assert set(v["listener_choices"]) == {MAI, MANAGER}
    assert v["remaining"] == [ROLE[1:-1], "Tôi ngồi xuống."]
    assert not any(e["text"] == ROLE[1:-1] for e in await heard_by(client, v, HUY))
    data = {
        "id": str(uuid4()),
        "expected_revision": 1,
        "continue_from": v["command_id"],
        "text": ROLE,
        "target": MAI,
    }
    for invalid in (
        {"target": HUY},
        {"continue_from": str(uuid4())},
        {"text": '"Xin chào"'},
    ):
        result = await client.post(path(v) + "/commands", json={**data, **invalid})
        assert result.status_code == 409
    assert not calls
    v = await submit(client, v, ROLE, target=MAI, continue_from=v["command_id"])
    assert v["revision"] == 3 and not v["remaining"] and v["elapsed"] == 726
    assert v["trace"][0]["addressing"]["basis"] == "confirmed"
    assert [s["step"] for s in v["trace"]] == ["room", "sit"]
    assert "7 giờ tối" in v["feed"][-2]["text"]
    assert [e["text"] for e in v["feed"] if e["source"] == VY].count(ROLE[1:-1]) == 1
    v = await submit(client, v, ROLE)
    assert v["trace"][0]["addressing"]["basis"] == "recent"
    v = await submit(client, v, "*Tôi chờ 6 phút.* " + ROLE)
    assert v["reason"] == "listener_needed"


async def test_stale_clarification_cannot_replace_a_newer_question_even_at_same_revision(
    local,
):
    client, calls = local
    v = await begin(client)
    v = await submit(client, v, ROLE)
    old = v["command_id"]
    v = await submit(client, v, '"Chị ơi, em hỏi chút được không?"')
    assert v["reason"] == "listener_needed" and v["revision"] == 0
    result = await client.post(
        path(v) + "/commands",
        json={
            "id": str(uuid4()),
            "continue_from": old,
            "target": MAI,
            "text": ROLE,
            "expected_revision": 0,
        },
    )
    assert result.status_code == 409 and not calls


async def test_no_continuation_after_movement_delay_or_silent_choice(local):
    client, calls = local
    for next_action in (
        "*Tôi chờ 6 phút.*",
        "*Tôi đi tới Dãy trọ.* *Tôi về Quán cơm.*",
    ):
        v = await begin(client)
        v = await submit(client, v, SHIFT)
        v = await submit(client, v, next_action)
        assert v["status"] == "done"
        v = await submit(client, v, MAI_TOO)
        assert calls.decisions[-1]["missing_topic"]
    calls.planned.append({"move": "quiet", "reaction": "neutral", "memory": 0})
    v = await submit(client, v, SHIFT)
    assert v["trace"][0]["decision"] == "silence"
    v = await submit(client, v, MAI_TOO)
    assert calls.decisions[-1]["missing_topic"]
    v = await begin(client, interior())
    v = await submit(client, v, "*Tôi đi đến Bàn sát cửa.* " + SHIFT)
    v = await submit(client, v, "*Tôi đi tới Cửa quán.*")
    assert all(e["text"] != SHIFT[1:-1] for e in await heard_by(client, v, MAI))

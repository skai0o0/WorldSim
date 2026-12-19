"""A group invitation has one audience and independent, bounded opportunities to reply."""

import pytest

from server.life.templates import MANAGER, alley
from server.play import discussion
from server.play.clock import fresh
from server.play.contracts import PlayMemory, Temperament
from server.scene.seed import HUY, MAI, SAU, VY
from tests.test_play import (
    DRINK,
    GO_WINDOW,
    begin,
    decision,
    heard_by,
    interior,
    setup,
    submit,
)

pytest_plugins = ["tests.test_play"]
END = '"Mọi người ơi, bữa nay mỗi người mấy giờ tan ca?"'
START = '"Còn giờ vô ca thì sao?"'
PAIR = '"Anh Huy với chị Mai ơi, hai người mấy giờ tan ca?"'
PLANS = '"Anh Huy với chị Mai ơi, dạo này hai người đang tính làm gì?"'
TABLE = '"Mọi người ơi, trên bàn còn mấy ly nước?"'


def lines(v):
    return [e for e in v["feed"] if e["kind"] == "room" and e["at"] == v["elapsed"] - 1]


@pytest.mark.parametrize(
    ("quiet", "total", "spoken"), [(0, 3, 3), (3, 4, 1), (4, 4, 0)]
)
def test_large_room_bounds_inference_and_rechecks_availability(quiet, total, spoken):
    world = fresh(setup(alley(True)))
    for resident in world.residents.values():
        resident.update(place=world.me["place"], activity="rest", energy=60)
    audience = world.present(world.me["place"])
    address = discussion.invitation(world, {"raw": END[1:-1]}, audience, None)
    trace = {"addressing": address, "bids": [], "calls": []}
    request = discussion.schedule(world, address, END, audience, trace)
    first = trace["bids"][0]
    world.residents[first["id"]]["energy"] = 0

    def respond(choice, local):
        local.update(considered=[{"move": "reply"}], checks=[], memories=0, address={})
        if len(trace["considered"]) < quiet:
            local["decision"] = "silence"
        else:
            local["decision"] = "reply"
            world.emit(
                "room", choice["speaker"], "Tới chiều.", world.actor, audience=audience
            )

    discussion.run(world, request, trace, respond)
    assert first["basis"] == "occupied" and len(trace["considered"]) == total
    assert sum(b["basis"] == "reply" for b in trace["bids"]) == spoken
    assert trace["bids"][-1]["basis"] == "expired"


async def test_group_followup_expires_with_time_or_an_arrival(local):
    client, calls = local
    for minute in (719, 725):
        v = await submit(client, await begin(client, setup(minute=minute)), END)
        if minute == 725:
            v = await submit(client, v, "*Tôi chờ 6 phút.*")
        before = len(calls.decisions)
        v = await submit(client, v, START)
        assert v["reason"] == "recipient" and len(calls.decisions) == before


async def test_each_resident_reports_their_own_shift_and_hears_only_prior_lines(local):
    client, calls = local
    spec = setup()
    spec.temperaments = {
        HUY: Temperament(initiative=99),
        MAI: Temperament(initiative=1),
    }
    v = await begin(client, spec)
    for index, (text, times) in enumerate(
        [
            (END, {HUY: "3 giờ chiều", MAI: "7 giờ tối", MANAGER: "8 giờ tối"}),
            (START, {HUY: "8 giờ sáng", MAI: "12 giờ trưa", MANAGER: "8 giờ sáng"}),
        ]
    ):
        v = await submit(client, v, text)
        assert v["status"] == "done" and v["elapsed"] == 726 + index
        trace = v["trace"][0]
        assert trace["addressing"]["basis"] == ("group_followup" if index else "group")
        q, *answers = lines(v)
        assert set(q["addressees"]) == set(times) and q["second"] == 0
        assert len(answers) == 3 and {e["source"] for e in answers} == set(times)
        assert answers[0]["source"] == HUY
        assert len(trace["calls"]) == 6
        assert [b["heard"] for b in trace["bids"]] == [0, 1, 2]
        end = 0
        for i, (event, packet) in enumerate(
            zip(answers, calls.decisions[-3:], strict=True)
        ):
            assert end < event["second"] < 60
            end = event["second"] + (len(event["text"].split()) + 3) // 4
            assert end <= 60
            speaker = event["source"]
            assert packet["today_shift"]["time"] == times[speaker]
            assert times[speaker] in event["text"]
            assert [e["text"] for e in packet.get("earlier_answers", [])] == [
                e["text"] for e in answers[:i]
            ]
            assert [c["resident"] for c in trace["calls"][2 * i : 2 * i + 2]] == [
                speaker
            ] * 2
        assert len(calls) == len(calls.decisions) == 3 * (index + 1)
    assert END[1:-1] not in str(await heard_by(client, v, SAU))


async def test_pair_selects_the_floor_but_an_observer_can_answer_if_asked_later(local):
    client, calls = local
    v = await submit(client, await begin(client), PAIR)
    assert v["status"] == "done"
    question, *answers = lines(v)
    assert question["addressees"] == [HUY, MAI]
    assert {a["source"] for a in answers} == {HUY, MAI}
    assert MANAGER in v["trace"][0]["audience"]
    assert PAIR[1:-1] in str(await heard_by(client, v, MANAGER))
    v = await submit(client, v, '"Còn chị Lan?"')
    assert calls.decisions[-1]["shared_question"] == PAIR[1:-1]
    assert lines(v)[-1]["source"] == MANAGER and "8 giờ tối" in lines(v)[-1]["text"]


async def test_no_delivery_for_unavailable_or_contradictory_group(local):
    client, calls = local
    v = await begin(client)
    for text, kwargs, reason in [
        ('"Chị Mai với cô Sáu ơi, hai người mấy giờ tan ca?"', {}, "out_of_range"),
        (PAIR, {"target": MAI}, "recipient"),
        (PAIR, {"target": MAI, "channel": "whisper"}, "recipient"),
        ('"Anh Huy với anh Huy ơi, mấy giờ tan ca?"', {}, "recipient"),
    ]:
        v = await submit(client, v, text, **kwargs)
        assert v["reason"] == reason and v["revision"] == 0
    assert not calls.decisions and not calls


async def test_one_public_answer_is_enough_even_when_first_person_is_quiet(local):
    client, calls = local
    spec = setup()
    spec.water = {"rice_shop": 2}
    calls.planned = [decision("quiet"), decision()]
    v = await submit(client, await begin(client, spec), TABLE)
    assert [b["basis"] for b in v["trace"][0]["bids"]] == [
        "silence",
        "reply",
        "answered",
    ]
    assert len(calls.decisions) == 2 and len(calls) == 1
    assert len(lines(v)) == 2 and "2 ly" in lines(v)[1]["text"]
    assert not calls.decisions[1].get("earlier_answers")


async def test_no_reply_takes_one_minute_and_leaves_the_next_step_intact(local):
    client, calls = local
    calls.planned = [decision("quiet")] * 3
    v = await submit(client, await begin(client), END + " *Tôi mỉm cười.*")
    assert v["revision"] == 2 and v["trace"][0]["at"] == 726 and v["status"] == "done"
    assert not calls and len(calls.decisions) == 3
    assert all(b["basis"] == "silence" for b in v["trace"][0]["bids"])


async def test_asking_everyone_for_water_consumes_just_one_refill(local):
    client, calls = local
    spec = interior()
    spec.package.places[0].zones[-1].stations.append(MANAGER)
    v = await begin(client, spec)
    v = await submit(client, v, GO_WINDOW + DRINK + "*Tôi đặt ly xuống.*")
    calls.planned = [decision("refill")]
    v = await submit(client, v, '"Mọi người ơi, rót giùm em ly nước nha?"')
    t = v["trace"][0]
    assert [b["basis"] for b in t["bids"]] == ["action", "answered"]
    assert t["surface"]["after"] == {"empty": 0, "water": 1, "refills": 0}
    assert MAI not in t["surface"]["witnesses"] and not calls
    assert [e["second"] for e in v["feed"] if e["kind"] == "refill"] == [
        t["bids"][0]["second"]
    ]


async def test_group_claim_does_not_create_a_debt_or_repeat_private_finances(local):
    client, calls = local
    v = await submit(
        client,
        await begin(client),
        '"Mọi người ơi, hôm qua chị Mai hứa cho em mượn 5 triệu đúng không?"',
    )
    assert [b["basis"] for b in v["trace"][0]["bids"]] == [
        "reply",
        "answered",
        "answered",
    ]
    loan = v["trace"][0]["loan"]
    assert (
        loan["transfer"] == 0 and loan["kind"] == "public" and "agreement" not in loan
    )
    assert len(calls) == 1 and "riêng" in lines(v)[-1]["text"]


async def test_question_can_put_the_time_before_the_group_and_survive_a_rejected_draft(
    local,
):
    client, calls = local
    calls.discussion_lines = ['Vy: "Sai rồi!"']
    v = await submit(client, await begin(client), '"Bữa nay mấy giờ mọi người tan ca?"')
    assert len(lines(v)) == 4 and len(calls) == 4
    assert v["trace"][0]["calls"][1]["result"] == "rejected"
    assert all(p["today_shift"]["edge"] == "finish" for p in calls.decisions)
    assert not any("Sai rồi" in str(item) for item in [v, calls, calls.decisions])


async def test_unpublished_draft_and_hidden_memories_never_reach_next_resident(local):
    client, calls = local
    packets = []
    for hidden in ("Tủ đồ ở bến xe.", "Hẹn gặp ở bến đò."):
        spec = setup()
        spec.temperaments = {
            HUY: Temperament(initiative=99),
            MAI: Temperament(initiative=1),
        }
        spec.memories = [
            PlayMemory(
                owner=HUY, contact=VY, days_ago=4, text=hidden, disclosure="pair"
            )
        ]
        calls.discussion_lines = ["SILENCE", "Chị tính đổi chỗ làm."]
        v = await submit(client, await begin(client, spec), PLANS)
        assert [b["basis"] for b in v["trace"][0]["bids"]] == ["silence", "reply"]
        assert [e["source"] for e in lines(v)] == [VY, MAI]
        packets.append((calls.decisions[-1], calls[-1]))
        assert not calls[-1]["earlier_answers"]
        assert hidden not in str(packets[-1])
    assert packets[0] == packets[1]


async def test_writer_outage_keeps_first_line_and_pauses_remaining_steps(local):
    client, calls = local
    calls.discussion_lines = ["Tính sửa cái kệ.", None]
    v = await submit(
        client,
        await begin(client),
        '"Mọi người ơi, mỗi người đang tính làm gì vậy?" *Tôi mỉm cười.*',
    )
    assert v["status"] == "failed" and v["revision"] == 1 and v["remaining"]
    assert [b["basis"] for b in v["trace"][0]["bids"]] == [
        "reply",
        "failure",
        "interrupted",
    ]
    assert len(lines(v)) == 2 and lines(v)[1]["text"] == "Tính sửa cái kệ."
    assert (
        len(calls) == 2
        and calls[1]["earlier_answers"][0]["text"] == lines(v)[1]["text"]
    )

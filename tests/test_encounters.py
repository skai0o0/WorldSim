import asyncio
import json
from contextlib import asynccontextmanager
from uuid import uuid4

import httpx
import pytest
from alembic import command
from alembic.config import Config
from fastapi import HTTPException
from sqlalchemy import create_engine, text

from server.config import ROOT, Settings, database_url
from server.encounters.api import apply_step, reserve
from server.encounters.contracts import StartEncounter
from server.encounters.dialogue import advance, make_frame, parse, room_frame
from server.encounters.pause import remember_attendance
from server.encounters.timeline import Change
from server.inference import StreamError
from server.life.engine import Day
from server.life.package import GateDelay, Package
from server.life.state import ENGINE, digest, initial, replay
from server.life.templates import MANAGER, alley, studio
from server.main import create_app
from server.scene.contracts import SceneCommand
from server.scene.seed import HUY, MAI, SAU, VY
from server.sessions import identity, revoke
from server.store import Store

ASK = '"Ngày mai ai trực vậy?"'
WAIT = " **Tôi đợi 3 giây.**"


def snapshot(p, minute):
    return replay(initial(p), Day(p, initial(p)).run(), minute)


def frame(p, state, minute, actor=VY, listener=HUY):
    cmd = StartEncounter(
        id=uuid4(),
        day=1,
        minute=minute,
        actor=actor,
        listener=listener,
        state_hash=digest(state),
        expected_revision=1,
    )
    return make_frame(
        {"package": p.model_dump(), "engine": ENGINE, "revision": 1}, state, cmd
    )


def say(f, value, writer=lambda p: (p["lines"][0], {}), state=None):
    state = {"elapsed": 0} if state is None else state
    result = []
    for step in parse(value):
        event = advance(f, state, step, writer)
        result.append(event)
        if event["status"] == "blocked":
            break
    return result


def test_only_listener_evidence_at_the_selected_minute():
    p = alley()
    before = frame(p, snapshot(p, 735), 735)
    after = frame(p, snapshot(p, 736), 736)
    assert before["evidence"]["roster"]["name"] == "Mai"
    assert after["evidence"]["roster"]["name"] == "anh"
    assert after["address"][HUY]["address_term"] == "em"
    assert after["address"][VY]["address_term"] == "anh"
    reply = say(after, ASK + WAIT + " “Sao biết vậy?”" + WAIT)
    assert reply[1]["speech"]["words"].endswith("lượt anh.")
    assert reply[3]["decision"] == "board_source"
    payload = reply[1]["writer"]["packet"]
    assert payload["time"].endswith("12:16:02+07:00")
    assert payload["evidence"]["minute"] == 736
    assert "memory" not in payload and "ties" not in payload
    unseen = snapshot(p, 736)
    unseen["people"][MAI]["memory"].append({"secret": "private appointment"})
    assert say(frame(p, unseen, 736), ASK + WAIT) == reply[:2]
    # A visitor may hear the question, so the reply must be withheld.
    unseen["people"][SAU].update(place="rice_shop", activity="rest")
    restricted = frame(p, unseen, 736)
    assert "roster" not in restricted["evidence"]
    assert say(restricted, ASK)[0]["decision"] == "no_evidence"


def test_gate_does_not_upgrade_a_report_to_a_witness():
    p = alley()
    p.gate = GateDelay(site="rice_shop", day=1, opens=496, relay="named")
    s = snapshot(p, 541)
    for speaker, other, kind, phrase in [
        (HUY, VY, "gate_locked", "thấy tận mắt"),
        (VY, HUY, "gate_report", "nghe kể lại"),
    ]:
        f = frame(p, s, 541, other, speaker)
        reply = say(
            f, '"Sáng nay cửa có khóa không?"' + WAIT + ' "Sao biết vậy?"' + WAIT
        )
        assert reply[1]["writer"]["packet"]["evidence"]["kind"] == kind
        assert phrase in reply[3]["speech"]["words"]
        assert "roster" not in str(reply[1]["writer"]["packet"])
        assert say(f, '"Hôm qua cửa có khóa không?"')[0]["status"] == "quiet"


def test_a_missed_sighting_stays_a_report_and_cannot_reach_newcomers():
    package = alley()
    world = {"package": package.model_dump(), "engine": ENGINE}
    state = snapshot(package, 736)
    state["people"][MANAGER]["memory"].append(
        {
            "day": 1,
            "minute": 720,
            "kind": "cover_missing",
            "number": 270,
            "target": HUY,
            "channel": "sight",
        }
    )
    manager = frame(package, state, 736, HUY, MANAGER)
    saved = {"view": {"day": 1, "minute": 736}}
    prompt = '"Đầu ca chị có thấy em hông?"' + WAIT

    def outage(packet):
        raise StreamError("unavailable")

    failed = say(manager, prompt, outage)[-1]
    assert failed["status"] == "failed"
    remember_attendance(saved, manager, failed)
    assert "reports" not in saved
    answer = say(manager, prompt, lambda _: ("Sai lời.", {}))[-1]
    assert answer["writer"]["source"] == "approved_line"
    assert "chưa thấy em" in answer["speech"]["words"]
    remember_attendance(saved, manager, answer)
    assert set(saved["reports"]) == {VY, MAI}
    heard = saved["reports"][VY]
    command = StartEncounter(
        id=uuid4(),
        day=1,
        minute=736,
        actor=HUY,
        listener=VY,
        state_hash=digest(state),
        expected_revision=1,
    )

    def ask():
        listener = room_frame(world, state, command, heard=heard)
        return say(listener, '"Đầu ca em có thấy anh hông?"' + WAIT)

    relay = ask()[-1]
    assert relay["decision"] == "arrival_report"
    assert "nghe chị Lan nói đầu ca chưa thấy anh" in relay["speech"]["words"]
    assert relay["writer"]["packet"]["evidence"]["kind"] == "reported_not_seen"
    assert "cover_missing" not in str(relay)
    remember_attendance(saved, manager, relay)
    assert saved["reports"][MAI]["arrival"]["speaker"] == MANAGER
    heard["arrival"]["audience"].remove(MAI)
    assert ask()[0]["decision"] == "no_evidence"
    heard["arrival"]["audience"].append(MAI)
    heard["arrival"]["minute"] = 735
    assert ask()[0]["decision"] == "no_evidence"
    heard["arrival"]["minute"] = 736
    state["people"][VY]["memory"].append(
        {
            "day": 1,
            "minute": 720,
            "kind": "cover_present",
            "number": 271,
            "target": HUY,
            "channel": "sight",
        }
    )
    direct = ask()[-1]
    assert direct["decision"] == "arrival"
    assert "nghe" not in direct["speech"]["words"] and "Lan" not in str(direct)


def test_no_counter_id_dependency():
    p = studio()
    s = snapshot(p, 736)
    f = frame(p, s, 736, "singer", "musician")
    result = say(f, '"Đang làm gì vậy?"' + WAIT)
    assert result[-1]["speech"]["actor"] == "musician"
    assert result[-1]["writer"]["packet"]["to"] == f["names"]["singer"]
    assert say(f, "*Vy đợi 2 giây.*")[0]["status"] == "blocked"


def test_only_current_speaking_form_reaches_the_writer():
    data = alley().model_dump()
    for bond in data["bonds"]:
        if (bond["actor"], bond["target"]) == (HUY, VY):
            bond["forms"] = {
                "company": {"own": "tôi", "other": "cô"},
                "message": {"own": "tớ", "other": "cậu"},
            }
    p = Package.model_validate(data)
    f = frame(p, snapshot(p, 736), 736)
    result = say(f, '"Chào anh."' + WAIT)[-1]
    packet = result["writer"]["packet"]
    assert (packet["self_term"], packet["address_term"], packet["usage"]) == (
        "tôi",
        "cô",
        "company",
    )
    assert result["speech"]["words"] == "Chào cô."
    assert "cậu" not in str(packet) and "tớ" not in str(packet)
    assert f["address"][VY]["self_term"] == "em"


def test_wait_needs_a_checked_projection_and_preserves_earlier_replies():
    p = alley()
    f = frame(p, snapshot(p, 736), 736)
    state = {"elapsed": 57}
    with pytest.raises(ValueError, match="missing_wait_projection"):
        say(f, ASK + WAIT, state=state)
    assert state["elapsed"] == 57 and state["pending"]["due"] == 59
    completion = say(f, "*Đợi 2 giây.*", state=state)
    assert completion[0]["speech"]["at"] == 59 and "pending" not in state


def test_splitting_a_wait_preserves_the_authorized_follow_up():
    p = alley()
    f = frame(p, snapshot(p, 736), 736)

    def run(delays):
        state = {"elapsed": 0}
        say(f, ASK + " *Đợi 2 giây.*", state=state)
        advance(f, state, parse("*Đợi 1 phút.*")[0], None, changes=[])
        say(f, '"Sao biết vậy?"', state=state)
        steps = say(f, delays, state=state)
        return steps[-1], state

    single = run("*Đợi 2 giây.*")
    assert single[0]["decision"] == "board_source"
    assert single == run("*Đợi 1 giây.* *Đợi 1 giây.*")


def test_scope_interruptions_and_publication():
    p = alley()
    f = frame(p, snapshot(p, 736), 736)
    for private in [
        '*Tôi nghĩ "Chào anh."*',
        "Chào anh",
        '"Chào anh',
        "*Tôi rời quán.*",
    ]:
        assert say(f, private)[0]["reason"] == "unsupported"
    assert say(f, '"Chị Mai ơi, đang làm gì vậy?"')[0]["reason"] == "check_listener"
    reply = say(
        f, '"Anh Huy ơi, đang làm gì vậy?" *Đợi 1 giây.* "Đừng trả lời nha."' + WAIT
    )
    assert reply[0]["status"] == "scheduled" and reply[2]["superseded"]
    assert reply[2]["decision"] == "space_requested" and reply[-1]["status"] == "wait"
    assert say(f, '"Tiền lương tháng này sao rồi?"')[0]["decision"] == "private"
    assert say(f, ASK, state={"elapsed": 58})[0]["due"] == 60
    invalid = say(f, ASK + WAIT, lambda p: ("forbidden draft", {}))[-1]
    assert invalid["writer"]["source"] == "approved_line" and "forbidden" not in str(
        invalid
    )

    def offline(_):
        raise StreamError("timeout", metrics={"total_tokens": 22, "duration_ms": 10000})

    failed = say(f, ASK + WAIT, offline)[-1]
    assert failed["status"] == "failed" and "speech" not in failed
    assert failed["writer"]["total_tokens"] == 22 and "source" not in failed["writer"]
    f["available"] = False
    assert say(f, ASK)[0]["decision"] == "occupied"
    with pytest.raises(HTTPException, match="out_of_range"):
        frame(p, snapshot(p, 535), 535)


@pytest.fixture(scope="module")
def url():
    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.attributes["database_url"] = database_url(test=True)
    command.upgrade(cfg, "head")
    return cfg.attributes["database_url"]


def turn(rev, words):
    return {"expected_revision": rev, "text": words, "id": str(uuid4())}


@pytest.fixture
async def conversation(url):
    async with open_conversation(url) as context:
        yield context


@asynccontextmanager
async def open_conversation(
    url, minute=736, package=None, actor=VY, listener=HUY, day=1
):
    calls = []
    hold = asyncio.Event()
    hold.set()
    entered = asyncio.Event()

    async def generate(route, messages, callback, metrics):
        packet = json.loads(messages[-1]["content"])
        calls.append(packet)
        entered.set()
        await asyncio.wait_for(hold.wait(), 5)
        return packet["lines"][0]

    app = create_app(Settings("test"), url, generate)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://testserver"
        ) as client,
    ):
        await client.get("/api/profiles")
        wid = str(uuid4())
        world = "/api/worlds/" + wid
        assert (
            await client.post(
                "/api/worlds",
                json={
                    "id": wid,
                    "package": (package or alley()).model_dump(mode="json"),
                },
            )
        ).status_code == 201
        assert (
            await client.post(
                world + "/runs",
                json={"id": str(uuid4()), "expected_revision": 0, "days": day},
            )
        ).status_code == 200
        at = (await client.get(world + f"?day={day}&minute={minute}")).json()
        origin = {
            "expected_revision": day,
            "id": str(uuid4()),
            "actor": actor,
            "listener": listener,
            "day": day,
            "minute": minute,
            "state_hash": at["state_hash"],
        }
        res = await client.post(world + "/encounters", json=origin)
        assert res.status_code == 201, res.text
        yield (
            client,
            world,
            origin,
            "/api/encounters/" + origin["id"],
            calls,
            hold,
            entered,
        )


async def play(client, path, rev, command):
    res = await client.post(path + "/turns", json=turn(rev, command))
    assert res.status_code == 200, res.text
    return res.json()


async def test_newcomer_hears_reply_but_never_the_question(url):
    async with open_conversation(url, 719) as (c, world, _, path, calls, _, _):
        before = (await c.get(world)).json()
        pending = await play(c, path, 0, "*Đợi 58 giây.* " + ASK)
        assert MAI not in pending["audience"] and pending["due"] == 60
        assert not calls and not (await c.get(path + "/observations/" + MAI)).json()
        response = await play(c, path, 2, "*Đợi 1 phút.*")
        assert response["clock"].endswith("12:00:58+07:00")
        assert MAI in response["audience"]
        step = response["turns"][-1]["steps"][0]
        assert step["presence"] == [{"at": 60, "joined": [MAI], "left": []}]
        heard = (await c.get(path + "/observations/" + MAI)).json()
        assert len(heard) == 1 and heard[0]["actor"] == HUY and heard[0]["at"] == 60
        assert "audience" not in heard[0] and "presence" not in heard[0]
        assert len(calls) == 1 and calls[0]["time"].endswith("12:00:00+07:00")
        assert (await c.get(path)).json() == response
        assert (await c.get(world)).json() == before


async def test_historical_utterances_use_the_original_audience(url):
    async with open_conversation(url, 719) as (c, _, origin, path, calls, _, _):
        await play(c, path, 0, '"Chào anh."')
        engine = create_engine(url)
        # Reproduce the original row shape, before audience lists and role cards.
        with engine.begin() as conn:
            conn.execute(
                text("UPDATE encounters SET frame=frame - 'participant' WHERE id=:id"),
                {"id": origin["id"]},
            )
            conn.execute(
                text(
                    "UPDATE encounter_turns SET steps=steps #- '{0,audience}' WHERE encounter_id=:id"
                ),
                {"id": origin["id"]},
            )
        engine.dispose()
        reply = await play(c, path, 1, "*Tôi đợi 1 phút.*")
        assert len(calls) == 1 and MAI in reply["audience"]
        assert MAI not in reply["turns"][0]["steps"][0]["audience"]
        assert (await c.get(path + "/observations/" + MAI)).json() == []
        assert len((await c.get(path + "/observations/" + HUY)).json()) == 2


async def test_later_departure_does_not_erase_an_observation(url):
    async with open_conversation(url, 899, actor=VY, listener=MAI) as (
        c,
        _,
        _,
        path,
        calls,
        _,
        _,
    ):
        data = await play(
            c, path, 0, '"Chào chị." *Đợi 2 phút.* "Đang làm gì vậy?" *Đợi 2 giây.*'
        )
        assert HUY not in data["audience"]
        heard = (await c.get(path + "/observations/" + HUY)).json()
        assert [s["at"] for s in heard] == [0, 2]
        assert len(calls) == 2
        first = data["turns"][0]["steps"][1]
        assert first["presence"] == [{"at": 60, "joined": [], "left": [HUY]}]
        assert HUY in first["audience"]
        assert HUY not in data["turns"][0]["steps"][3]["audience"]


@pytest.mark.parametrize("offset,expected", [(57, "Mai"), (58, "anh"), (59, "anh")])
async def test_roster_checked_at_speech_not_the_end_of_wait(url, offset, expected):
    async with open_conversation(url, 735) as (c, world, _, path, calls, _, _):
        # Advancing the preview must not invalidate a sealed earlier day.
        assert (
            await c.post(
                world + "/runs",
                json={"id": str(uuid4()), "expected_revision": 1, "days": 1},
            )
        ).status_code == 200
        data = await play(
            c, path, 0, f"*Đợi {offset} giây.* " + ASK + " *Đợi 10 giây.*"
        )
        assert data["elapsed"] == offset + 10
        assert calls[0]["evidence"]["name"] == expected
        assert calls[0]["evidence"]["minute"] == (736 if expected == "anh" else 480)
        assert data["turns"][0]["steps"][-1]["speech"]["at"] == offset + 2
        if offset == 57:
            await play(c, path, 3, ASK + WAIT)
            assert calls[1]["evidence"]["name"] == "anh"
        else:
            await play(c, path, 3, '"Sao biết vậy?"' + WAIT)
            assert calls[1]["intent"] == "board_source"


async def test_witness_blocks_restricted_answer_before_model_call(url):
    data = alley().model_dump()
    for person in data["people"]:
        if person["id"] == SAU:
            person.update(
                home="rice_shop", work="rooms", start=480, finish=708, day_off=6
            )
    package = Package.model_validate(data)
    async with open_conversation(url, 719, package) as (c, _, _, path, calls, _, _):
        answer = await play(c, path, 0, "*Đợi 59 giây.* " + ASK + WAIT)
        assert SAU in answer["audience"]
        cue, result = answer["turns"][0]["steps"][-2:]
        assert cue["status"] == "scheduled" and SAU not in cue["audience"]
        assert result["status"] == "quiet" and result["decision"] == "no_evidence"
        assert result["superseded"] and not calls
        assert not (await c.get(path + "/observations/" + SAU)).json()


async def test_stop_on_departure_keeps_pending_tail_private(url):
    async with open_conversation(url, 899) as (c, _, _, path, calls, _, _):
        cmd = turn(0, '*Đợi 58 giây.* "Chào anh." *Đợi 1 phút.* "Câu chưa nói."')
        data = (await c.post(path + "/turns", json=cmd)).json()
        assert data["elapsed"] == 60 and data["ended"] == "listener_left"
        assert HUY not in data["audience"] and not calls and data["due"] is None
        final = data["turns"][0]
        assert final["cursor"] == 2 and final["status"] == "blocked"
        assert final["steps"][-1]["unspent"] == 58
        assert final["steps"][-1]["superseded"]
        assert (await c.post(path + "/turns", json=cmd)).json() == data
        assert (await c.post(path + "/turns", json=turn(3, ASK))).status_code == 409
        heard = (await c.get(path + "/observations/" + HUY)).json()
        assert [s["words"] for s in heard] == ["Chào anh."]


async def test_stop_before_player_action_with_earlier_reply(url):
    async with open_conversation(url, 759) as (c, _, _, path, calls, _, _):
        response = await play(c, path, 0, '"Đang làm gì vậy?" *Đợi 2 phút.* "Em nhận."')
        assert len(calls) == 1 and calls[0]["state"]["activity"] == "work"
        assert response["choice"]["kind"] == "order" and response["elapsed"] == 60
        assert response["ended"] is None
        assert response["turns"][0]["steps"][1]["unspent"] == 60
        assert response["remainder"] == [
            {"kind": "wait", "seconds": 60},
            {"kind": "say", "body": "Em nhận."},
        ]
        assert response["turns"][0]["cursor"] == 1
        heard = (await c.get(path + "/observations/" + HUY)).json()
        assert [s["at"] for s in heard] == [0, 2] and "Em nhận" not in str(heard)


async def select(c, path, data, option):
    return await play(c, path, data["revision"], data["choice"]["commands"][option])


@pytest.mark.parametrize("decision", ["accept", "decline"])
async def test_only_an_explicit_decision_can_settle_the_meal(url, decision):
    async with open_conversation(url, 759) as (c, world, _, path, calls, _, _):
        original = (await c.get(world)).json()
        data = await play(
            c, path, 0, '"Chào anh." *Đợi 2 phút.* "Đang làm gì vậy?" *Đợi 3 giây.*'
        )
        assert data["meal_cash"] == 85000 and data["choice"]["price"] == 25000
        assert data["choice"]["commands"].keys() == {"buy", "skip"}
        assert len(calls) == 1 and data["elapsed"] == 60
        assert "sold_out" not in str(data) and "invited" not in str(data)
        assert (await c.get(path + "/meals/" + VY)).json() == []
        for invalid in [
            '"Tôi mua một phần cơm."',
            "*Tôi nhận phần cơm.*",
            '*Tôi không mua cơm.* "Nói luôn."',
            "*Đợi 1 phút.*",
        ]:
            assert (
                await c.post(path + "/turns", json=turn(2, invalid))
            ).status_code == 409
        assert (await c.get(path)).json() == data
        cmd = turn(2, data["choice"]["commands"]["buy"])
        asked = (await c.post(path + "/turns", json=cmd)).json()
        assert (await c.post(path + "/turns", json=cmd)).json() == asked
        assert asked["choice"]["kind"] == "receive" and asked["choice"]["other"] == HUY
        assert asked["meal_cash"] == 85000 and asked["cards"][VY]["activity"] == "work"
        assert [x["kind"] for x in asked["turns"][-1]["steps"][0]["outcomes"]] == [
            "sold_out",
            "invited",
        ]
        assert (
            await c.post(
                path + "/turns", json=turn(2, asked["choice"]["commands"][decision])
            )
        ).status_code == 409
        assert (await c.get(path)).json() == asked
        settled = await select(c, path, asked, decision)
        assert (
            settled["elapsed"] == 60
            and settled["choice"]["kind"] == "continuation"
            and len(calls) == 1
        )
        assert settled["cards"][VY]["activity"] == (
            "meal" if decision == "accept" else "work"
        )
        assert settled["meal_cash"] == 85000
        mine = (await c.get(path + "/meals/" + VY)).json()
        theirs = (await c.get(path + "/meals/" + HUY)).json()
        assert mine[-1]["kind"] == ("received" if decision == "accept" else "declined")
        assert theirs[-1]["kind"] == ("gave" if decision == "accept" else "refused")
        assert all(row["kind"] != "sold_out" for row in theirs)
        assert len((await c.get(path + "/observations/" + HUY)).json()) == 2
        continuation = turn(4, settled["choice"]["commands"]["resume"])
        result = (await c.post(path + "/turns", json=continuation)).json()
        assert (
            result["choice"] is None
            and result["remainder"] == []
            and result["elapsed"] == 123
        )
        assert len(calls) == 2 and calls[-1]["state"]["activity"] == "meal"
        assert all(
            x not in str(calls[-1])
            for x in ("85000", "sold_out", "choice", "remainder", "invited")
        )
        assert (
            await c.post(path + "/turns", json=continuation)
        ).json() == result and len(calls) == 2
        resumed = await play(c, path, result["revision"], "*Đợi 14 phút.*")
        assert resumed["cards"][VY]["activity"] == "work" and resumed["ended"] is None
        assert (await c.get(world)).json() == original
        assert (await c.get(path)).json() == resumed
        assert len(calls) == 2


async def test_offer_is_optional_and_orders_do_not_get_charged_twice(url):
    async with open_conversation(url, 759, actor=HUY, listener=VY) as (
        c,
        world,
        _,
        path,
        calls,
        _,
        _,
    ):
        pending = await play(c, path, 0, "*Đợi 1 phút.*")
        order = turn(1, pending["choice"]["commands"]["buy"])
        ordered = (await c.post(path + "/turns", json=order)).json()
        assert ordered["choice"]["kind"] == "offer" and ordered["choice"]["other"] == VY
        assert (
            ordered["meal_cash"] == 60000
            and ordered["turns"][-1]["steps"][0]["cash_change"] == -25000
        )
        kept = await select(c, path, ordered, "keep")
        assert kept["choice"]["other"] == MAI
        shared = await select(c, path, kept, "share")
        assert shared["choice"] is None and shared["meal_cash"] == 60000
        assert (
            await c.post(path + "/turns", json=order)
        ).json() == shared and not calls
        vy_heard = (await c.get(path + "/meals/" + VY)).json()
        assert [x["kind"] for x in vy_heard] == ["sold_out"]
        assert "kept" not in str(vy_heard) and "60000" not in str(vy_heard)
        assert (await c.get(path + "/meals/" + MAI)).json()[-1]["kind"] == "received"
        assert shared["cards"][VY]["activity"] == "work"
        result = await play(
            c,
            path,
            shared["revision"],
            '*Đợi 1 phút.* "Đang làm gì vậy?" *Đợi 3 giây.*',
        )
        assert (
            calls[0]["state"]["activity"] == "work"
            and result["cards"][VY]["activity"] == "work"
        )
        assert (await c.get(world + "?day=1&minute=761")).json()["cards"][VY][
            "activity"
        ] == "meal"
        c.cookies.clear()
        await c.get("/api/profiles")
        assert (await c.get(path + "/meals/" + VY)).status_code == 404


async def test_skip_and_discard_never_publish_the_tail(url):
    async with open_conversation(url, 759) as (c, _, _, path, calls, _, _):
        data = await play(c, path, 0, '*Đợi 3 phút.* "Em nhận."')
        invited = await select(c, path, data, "skip")
        assert invited["meal_cash"] == 85000 and invited["choice"]["kind"] == "receive"
        rejected = await select(c, path, invited, "decline")
        dropped = await select(c, path, rejected, "discard")
        assert (
            dropped["elapsed"] == 60
            and dropped["choice"] is None
            and dropped["remainder"] == []
        )
        assert dropped["cards"][VY]["activity"] == "work"
        assert (await c.get(path + "/observations/" + HUY)).json() == [] and not calls
        assert [r["kind"] for r in (await c.get(path + "/meals/" + VY)).json()] == [
            "skipped",
            "invited",
            "declined",
        ]


@pytest.mark.parametrize("market", [False, True])
async def test_reconstruct_choice_from_the_selected_package_and_day(url, market):
    package = alley(large=True) if market else studio()
    actor, other, day = (
        ("resident_09", "resident_10", 30) if market else ("singer", "musician", 1)
    )
    async with open_conversation(url, 759, package, actor, other, day) as (
        c,
        world,
        _,
        path,
        calls,
        _,
        _,
    ):
        before = (await c.get(world + "/replay")).json()
        data = await play(c, path, 0, "*Đợi 20 phút.*")
        assert data["day"] == day and data["choice"]["price"] == package.meal_price
        settled = await select(c, path, data, "buy")
        if market:
            assert settled["choice"]["other"] == other
            settled = await select(c, path, settled, "accept")
            assert settled["meal_cash"] == data["meal_cash"]
        else:
            assert settled["meal_cash"] == data["meal_cash"] - 20000
        assert settled["cards"][actor]["activity"] == "meal"
        result = await select(c, path, settled, "resume")
        assert (
            result["elapsed"] == 1200 and result["cards"][actor]["activity"] != "meal"
        )
        assert not calls and not result["ended"]
        if market:
            assert not result["can_continue"]
            limit = schedule_command(result, "start")
            assert (await c.post(path + "/schedule", json=limit)).status_code == 409
        else:
            resumed = await advance_day(c, path, result, "start")
            tomorrow = await until_pause(c, path, resumed)
            assert tomorrow["schedule"]["day"] == 2
            assert tomorrow["schedule"]["minute"] == 1260
            assert not calls
        assert (await c.get(world + "/replay")).json() == before


async def test_insufficient_funds_do_not_create_lunch_or_a_debt(url):
    p = alley()
    p.meal_price = 100000
    async with open_conversation(url, 759, p) as (c, _, _, path, calls, _, _):
        data = await play(c, path, 0, "*Đợi 1 phút.*")
        assert data["choice"]["price"] == 100000
        settled = await select(c, path, data, "buy")
        assert settled["meal_cash"] == 85000
        assert settled["cards"][VY]["activity"] == "work"
        assert settled["choice"] is None and not calls
        assert [x["kind"] for x in (await c.get(path + "/meals/" + VY)).json()] == [
            "no_funds"
        ]


async def test_explicit_skip_reallocates_a_real_portion(url):
    async with open_conversation(url, 759, actor=HUY, listener=VY) as (
        c,
        world,
        _,
        path,
        calls,
        _,
        _,
    ):
        original = (await c.get(world + "?day=1&minute=761")).json()
        order = await play(c, path, 0, "*Đợi 1 phút.*")
        offered = await select(c, path, order, "skip")
        assert offered["meal_cash"] == 85000
        assert offered["choice"]["kind"] == "receive"
        result = await select(c, path, offered, "decline")
        assert result["cards"][HUY]["activity"] == "work"
        receipts = (await c.get(path + "/meals/" + VY)).json()
        assert [(r["kind"], r["other"]) for r in receipts] == [
            ("buy", None),
            ("offered", MAI),
            ("gave", MAI),
        ]
        assert receipts[0]["amount"] == 25000
        mai = (await c.get(path + "/meals/" + MAI)).json()
        assert [(r["kind"], r["other"]) for r in mai] == [
            ("sold_out", None),
            ("invited", VY),
            ("received", VY),
        ]
        assert result["meal_cash"] == 85000
        assert [r["kind"] for r in (await c.get(path + "/meals/" + HUY)).json()] == [
            "skipped",
            "invited",
            "declined",
        ]
        assert original["cards"][HUY]["activity"] == "meal"
        assert (
            await c.get(world + "?day=1&minute=761")
        ).json() == original and not calls


async def shift_log(c, path, person):
    result = await c.get(path + "/shifts/" + person)
    assert result.status_code == 200
    return result.json()


@pytest.mark.parametrize(
    "choice", ["accept_cover", "decline_cover", "no_reply", "unread"]
)
async def test_private_request_changes_the_board_only_after_review(url, choice):
    async with open_conversation(url, 720, actor=HUY, listener=VY) as (
        c,
        world,
        _,
        path,
        calls,
        _,
        _,
    ):
        before = (await c.get(world + "?day=1&minute=741")).json()
        pending = await play(c, path, 0, "*Đợi 20 phút.* " + ASK + WAIT)
        assert pending["elapsed"] == 300 and pending["choice"]["kind"] == "inbox"
        assert pending["choice"]["other"] is None
        assert (
            pending["meal_cash"] is None and pending["remainder"][0]["seconds"] == 900
        )
        assert alley().exchange.reason not in str(pending)
        assert not calls and (await c.get(path)).json() == pending
        (signal,) = await shift_log(c, path, HUY)
        assert (signal["minute"], signal["source"], signal["channel"]) == (
            721,
            "phone",
            "sound",
        )
        assert not {"reason", "target", "sent", "due"} & signal.keys()
        for invalid in [
            '"Tôi đọc tin nhắn."',
            "*Tôi nhắn đồng ý làm thay.*",
            "*Tôi đọc tin nhắn.* " + ASK,
        ]:
            assert (
                await c.post(path + "/turns", json=turn(1, invalid))
            ).status_code == 409
        if choice != "unread":
            cmd = turn(1, pending["choice"]["commands"]["open"])
            pending = (await c.post(path + "/turns", json=cmd)).json()
            assert (await c.post(path + "/turns", json=cmd)).json() == pending
            assert pending["choice"]["kind"] == "cover_reply"
            assert pending["choice"]["other"] == MAI
            msg = (await shift_log(c, path, HUY))[-1]
            assert (msg["minute"], msg["sent"], msg["source"], msg["reason"]) == (
                725,
                720,
                MAI,
                alley().exchange.reason,
            )
            assert msg["channel"] == "read" and msg["address_term"] and msg["self_term"]
            assert not await shift_log(c, path, MAI)
        ready = await select(c, path, pending, choice)
        assert ready["choice"]["kind"] == "continuation" and ready["elapsed"] == 300
        assert not calls and not await shift_log(c, path, VY)
        final = await select(c, path, ready, "resume")
        assert final["elapsed"] == 1203 and not final["ended"] and not final["choice"]
        assert len(calls) == 1 and alley().exchange.reason not in str(calls)
        yes = choice == "accept_cover"
        assert calls[0]["evidence"]["minute"] == (736 if yes else 540)
        for person in (VY, MANAGER):
            rows = await shift_log(c, path, person)
            assert bool(rows) == yes and alley().exchange.reason not in str(rows)
        worker = await shift_log(c, path, MAI)
        assert [(r["kind"], r["minute"]) for r in worker if r["channel"] == "read"] == (
            [(choice, 731)] if choice in {"accept_cover", "decline_cover"} else []
        )
        own = await shift_log(c, path, HUY)
        assert [r["minute"] for r in own if r["channel"] == "notice"] == (
            [733] if yes else []
        )
        assert [r["minute"] for r in own if r["channel"] == "board"] == (
            [736] if yes else []
        )
        assert (choice == "unread") == (alley().exchange.reason not in str(final))
        assert not any(r["channel"] == "read" and r["source"] == HUY for r in own)
        assert (await c.get(world + "?day=1&minute=741")).json() == before
        assert (await c.get(path)).json() == final


async def test_delayed_read_moves_review_and_preserves_lunch_queue(url):
    async with open_conversation(url, 724, actor=HUY, listener=VY) as (
        c,
        _,
        _,
        path,
        calls,
        _,
        _,
    ):
        first = await play(c, path, 0, "*Đợi 15 phút.* " + ASK + WAIT)
        deferred = await select(c, path, first, "later")
        assert deferred["elapsed"] == 60
        again = await select(c, path, deferred, "resume")
        assert again["elapsed"] == 360 and again["choice"]["kind"] == "inbox"
        assert not await shift_log(c, path, HUY)
        opened = await select(c, path, again, "open")
        accepted = await select(c, path, opened, "accept_cover")
        early = await select(c, path, accepted, "resume")
        assert calls[0]["evidence"]["minute"] == 540
        assert [r["minute"] for r in await shift_log(c, path, HUY)] == [730, 731, 738]
        assert not await shift_log(c, path, VY)
        late = await play(c, path, early["revision"], "*Đợi 2 phút.* " + ASK + WAIT)
        assert calls[1]["evidence"]["minute"] == 741
        order = await play(c, path, late["revision"], "*Đợi 20 phút.*")
        assert order["choice"]["kind"] == "order" and order["meal_cash"] == 85000
        offer = await select(c, path, order, "buy")
        assert offer["choice"]["kind"] == "offer" and offer["meal_cash"] == 60000
        kept = await select(c, path, offer, "keep")
        assert kept["choice"]["other"] == MAI
        kept = await select(c, path, kept, "keep")
        end = await select(c, path, kept, "resume")
        assert end["cards"][HUY]["activity"] == "meal"
        assert [r["minute"] for r in await shift_log(c, path, HUY)] == [
            730,
            731,
            738,
            741,
        ]
        assert [r["kind"] for r in (await c.get(path + "/meals/" + HUY)).json()] == [
            "buy",
            "kept",
            "kept",
        ]


async def test_existing_shift_excludes_cover_and_preserves_silence(url):
    p = alley()
    next(r for r in p.people if r.id == HUY).day_off = 6
    async with open_conversation(url, 724, p, HUY, VY) as (c, _, _, path, calls, _, _):
        blind = await play(c, path, 0, "*Đợi 1 phút.*")
        busy = await select(c, path, blind, "open")
        assert busy["choice"]["kind"] == "cover_busy"
        assert set(busy["choice"]["commands"]) == {"decline_cover", "no_reply"}
        invalid = turn(busy["revision"], "*Tôi nhắn đồng ý làm thay.*")
        assert (await c.post(path + "/turns", json=invalid)).status_code == 409
        done = await select(c, path, busy, "no_reply")
        assert not done["choice"] and not calls


@pytest.mark.parametrize("option", ["confirm", "deny"])
async def test_manager_only_gets_the_proposal(url, option):
    async with open_conversation(url, 732, actor=MANAGER, listener=HUY) as (
        c,
        _,
        _,
        path,
        calls,
        _,
        _,
    ):
        review = await play(c, path, 0, "*Đợi 5 phút.*")
        assert review["choice"]["kind"] == "review"
        assert (review["choice"]["worker"], review["choice"]["other"]) == (MAI, HUY)
        approved = await select(c, path, review, option)
        final = await select(c, path, approved, "resume")
        assert alley().exchange.reason not in str(final) and not calls
        assert bool(await shift_log(c, path, VY)) == (option == "confirm")
        assert (await shift_log(c, path, HUY))[0]["kind"] == (
            "confirmed" if option == "confirm" else "unconfirmed"
        )


@pytest.mark.parametrize("submit", [True, False])
async def test_sender_chooses_request_and_opens_answer_separately(url, submit):
    p = alley()
    next(r for r in p.people if r.id == MAI).start = 600
    async with open_conversation(url, 719, p, MAI, VY) as (c, _, _, path, calls, _, _):
        draft = await play(c, path, 0, "*Đợi 20 phút.*")
        assert draft["choice"]["kind"] == "request"
        assert draft["choice"]["reason"] == p.exchange.reason
        assert not await shift_log(c, path, HUY)
        sent = await select(
            c, path, draft, "send_request" if submit else "skip_request"
        )
        waiting = await select(c, path, sent, "resume")
        if not submit:
            assert not waiting["choice"] and not await shift_log(c, path, HUY)
            return
        assert waiting["choice"]["kind"] == "inbox" and waiting["elapsed"] == 720
        assert [n["channel"] for n in await shift_log(c, path, MAI)] == [
            "sent",
            "sound",
        ]
        ignored = await select(c, path, waiting, "unread")
        finished = await select(c, path, ignored, "resume")
        assert not finished["choice"] and not calls
        assert not await shift_log(c, path, MANAGER) and not await shift_log(
            c, path, VY
        )


@pytest.mark.parametrize("decision", ["submit", "withhold"])
async def test_worker_opening_an_acceptance_does_not_submit_it(url, decision):
    async with open_conversation(url, 726, actor=MAI, listener=VY) as (
        c,
        _,
        _,
        path,
        calls,
        _,
        _,
    ):
        pending = await play(c, path, 0, "*Đợi 15 phút.*")
        read = await select(c, path, pending, "open")
        assert read["choice"]["kind"] == "submission" and read["choice"]["other"] == HUY
        assert read["elapsed"] == 300 and not await shift_log(c, path, MANAGER)
        assert (await c.get(path)).json() == read
        action = await select(c, path, read, decision)
        assert not await shift_log(c, path, MANAGER)
        done = await select(c, path, action, "resume")
        assert not done["choice"] and not calls
        assert [r["minute"] for r in await shift_log(c, path, MANAGER)] == (
            [733, 736] if decision == "submit" else []
        )
        assert bool(await shift_log(c, path, VY)) == (decision == "submit")


async def test_hidden_request_reason_is_irrelevant_to_the_listener_and_manager(url):
    results = []
    for reason in ["Có hẹn phỏng vấn", "Đưa em đi thi"]:
        p = alley()
        p.exchange.reason = reason
        async with open_conversation(url, 720, p, HUY, VY) as (
            c,
            _,
            _,
            path,
            calls,
            _,
            _,
        ):
            pending = await play(c, path, 0, "*Đợi 20 phút.* " + ASK + WAIT)
            assert reason not in str(pending)
            before = await shift_log(c, path, HUY)
            read = await select(c, path, pending, "open")
            assert reason in str(read)
            sent = await select(c, path, read, "accept_cover")
            await select(c, path, sent, "resume")
            assert len(calls) == 1
            results.append(
                (
                    pending["choice"],
                    before,
                    calls,
                    await shift_log(c, path, VY),
                    await shift_log(c, path, MANAGER),
                )
            )
    assert results[0] == results[1]


async def test_earlier_departure_cuts_off_private_notification_and_question(url):
    p = alley()
    next(r for r in p.people if r.id == VY).finish = 720
    async with open_conversation(url, 719, p, HUY, VY) as (c, _, _, path, calls, _, _):
        stop = await play(c, path, 0, "*Đợi 20 phút.* " + ASK + WAIT)
        assert stop["ended"] == "listener_left" and stop["elapsed"] == 60
        assert not stop["choice"] and not calls
        assert not await shift_log(c, path, HUY) and p.exchange.reason not in str(stop)


async def test_preexisting_autonomous_intent_cannot_send_for_the_participant(url):
    async with open_conversation(url, 725, actor=HUY, listener=VY) as (
        c,
        _,
        _,
        path,
        calls,
        _,
        _,
    ):
        pending = await play(c, path, 0, "*Đợi 15 phút.*")
        assert pending["elapsed"] == 60 and pending["choice"]["kind"] == "cover_reply"
        assert pending["choice"]["reason"] == alley().exchange.reason
        assert not await shift_log(c, path, MAI)
        skipped = await select(c, path, pending, "no_reply")
        result = await select(c, path, skipped, "resume")
        assert not result["choice"] and not calls
        assert not await shift_log(c, path, MAI) and not await shift_log(c, path, VY)


async def test_phone_and_order_at_the_same_minute_keep_the_original_tail(url):
    async with open_conversation(url, 724, actor=HUY, listener=VY) as (
        c,
        _,
        _,
        path,
        calls,
        _,
        _,
    ):
        pending = await play(c, path, 0, '*Đợi 37 phút.* "Chờ chút nha."')
        for minute in range(725, 760, 5):
            assert pending["choice"]["kind"] == "inbox"
            assert pending["elapsed"] == (minute - 724) * 60
            waiting = await select(c, path, pending, "later")
            pending = await select(c, path, waiting, "resume")
        assert pending["choice"]["kind"] == "inbox" and pending["elapsed"] == 2160
        read = await select(c, path, pending, "open")
        assert read["choice"]["kind"] == "cover_reply"
        order = await select(c, path, read, "no_reply")
        assert order["choice"]["kind"] == "order" and order["elapsed"] == 2160
        assert order["remainder"] == [
            {"kind": "wait", "seconds": 60},
            {"kind": "say", "body": "Chờ chút nha."},
        ]
        assert not calls and not await shift_log(c, path, MAI)
        assert not (await c.get(path + "/observations/" + VY)).json()


async def test_legacy_lunch_branch_recovers_an_unanswered_invitation(url):
    async with open_conversation(url, 759) as (c, _, origin, path, calls, _, _):
        order = await play(c, path, 0, "*Đợi 2 phút.*")
        offer = await select(c, path, order, "buy")
        assert offer["choice"]["kind"] == "receive"
        engine = create_engine(url)
        with engine.begin() as conn:
            conn.execute(
                text("""
                UPDATE encounters SET state = (state - 'branch') ||
                  jsonb_build_object('meal', (state->'branch') - 'minute')
                WHERE id=:id
            """),
                {"id": origin["id"]},
            )
        engine.dispose()
        restored = (await c.get(path)).json()
        assert restored == offer
        answered = await select(c, path, restored, "accept")
        final = await select(c, path, answered, "resume")
        assert final["meal_cash"] == 85000 and final["elapsed"] == 120
        assert final["cards"][VY]["activity"] == "meal" and not calls


def schedule_command(data, action):
    return {"id": str(uuid4()), "expected_revision": data["revision"], "action": action}


async def advance_day(c, path, data, action):
    result = await c.post(path + "/schedule", json=schedule_command(data, action))
    assert result.status_code == 200, result.text
    return result.json()


async def until_pause(c, path, data, kind=None, day=2):
    for _ in range(25):
        schedule = data["schedule"]
        prompt = schedule["question"]
        if schedule["day"] == day and (prompt or {}).get("kind") == kind:
            return data
        assert prompt
        data = await advance_day(c, path, data, prompt["actions"][0])
    pytest.fail("The bounded schedule failed to reach a pause")


async def say_at_pause(c, path, view, listener, words):
    result = await c.post(
        path + "/schedule/speech",
        json={**turn(view["revision"], words), "listener": listener},
    )
    assert result.status_code == 200, result.text
    return result.json()


async def test_next_day_rooms_use_each_listeners_sources_and_keep_the_pending_choice(
    url,
):
    async with open_conversation(url, 739, actor=HUY, listener=VY) as (
        c,
        world,
        _,
        path,
        calls,
        _,
        _,
    ):
        parent = (await c.get(world)).json()
        initial = await play(c, path, 0, '"Chào em."' + WAIT)
        first = await advance_day(c, path, initial, "start")
        at_work = await until_pause(c, path, first, "order")
        noon = at_work["schedule"]
        assert noon["day"] == 2 and noon["minute"] == 760 and noon["second"] == 0
        assert set(noon["contacts"]) == {VY, MANAGER} and MAI not in noon["audience"]
        endpoint = path + "/schedule/speech"
        hidden = {**turn(at_work["revision"], '"Chào em."'), "listener": MAI}
        assert (await c.post(endpoint, json=hidden)).status_code == 422
        assert (await c.post(endpoint, json={**hidden, "actor": VY})).status_code == 422
        assert (
            await c.post(
                endpoint,
                json={**hidden, "listener": MANAGER, "text": "“Mai ơi, có ở đó hông?”"},
            )
        ).json()["schedule"]["turns"][-1]["reason"] == "check_listener"
        today = await say_at_pause(
            c, path, at_work, VY, '"Bữa nay ai trực vậy?"' + WAIT
        )
        assert calls[-1]["intent"] == "today"
        assert (
            calls[-1]["evidence"]["day"] == 1 and calls[-1]["evidence"]["minute"] == 736
        )
        assert calls[-1]["evidence"]["name"] == "anh"
        assert calls[-1]["time"].startswith("2026-07-07T12:40:02")
        source = await say_at_pause(c, path, today, VY, '"Sao biết vậy?"' + WAIT)
        assert calls[-1]["intent"] == "today_source"
        declined = await say_at_pause(
            c, path, source, VY, '"Đầu ca em có thấy anh hông?"' + WAIT
        )
        assert (
            declined["schedule"]["turns"][-1]["steps"][0]["decision"] == "no_evidence"
        )
        assert len(calls) == 3
        cue = {
            **turn(declined["revision"], "“Đầu ca chị có thấy em hông?”"),
            "listener": MANAGER,
        }
        pending = (await c.post(endpoint, json=cue)).json()
        assert pending["schedule"]["due"] == 11
        assert (await c.get(path)).json() == pending
        assert pending["schedule"]["question"] == noon["question"]
        assert (await c.post(endpoint, json={**cue, "listener": VY})).status_code == 409
        assert (
            await c.post(path + "/schedule", json=schedule_command(pending, "buy"))
        ).status_code == 409
        assert (
            await c.post(
                endpoint, json={**turn(pending["revision"], WAIT), "listener": VY}
            )
        ).status_code == 409
        reply = await say_at_pause(c, path, pending, MANAGER, WAIT)
        assert (
            calls[-1]["intent"] == "arrival"
            and calls[-1]["evidence"]["kind"] == "cover_present"
        )
        assert calls[-1]["evidence"]["minute"] == 720
        assert calls[-1]["self_term"] == "chị" and calls[-1]["address_term"] == "em"
        assert reply["schedule"]["second"] == 12 and not reply["schedule"]["due"]
        assert (await c.post(endpoint, json=cue)).json() == reply
        assert len(calls) == 4
        assert (await c.get(endpoint + "/" + MAI)).json() == []
        heard = (await c.get(endpoint + "/" + VY)).json()
        assert heard[-1]["actor"] == MANAGER and heard[-1]["at"] == 11
        assert heard[-1]["minute"] == 760 and heard[-1]["day"] == 2
        assert len((await c.get(path + "/observations/" + VY)).json()) == 2
        assert reply["turns"] == initial["turns"]
        assert "phỏng vấn" not in str(calls) and "meal_price" not in str(calls)
        bought = await advance_day(c, path, reply, "buy")
        assert bought["schedule"]["question"]["kind"] == "offer"
        assert bought["schedule"]["second"] == 12
        assert bought["schedule"]["actions"][-1]["second"] == 12
        receipts = (await c.get(path + "/schedule/" + HUY)).json()
        assert [
            o["second"] for o in receipts if o["kind"] == "buy" and o["day"] == 2
        ] == [12]
        departure = await until_pause(c, path, bought, "return")
        assert departure["schedule"]["minute"] == 1140
        assert (
            departure["schedule"]["second"] == 0
            and VY not in departure["schedule"]["audience"]
        )
        checkout = await say_at_pause(
            c, path, departure, MANAGER, '"Cuối ca chị có thấy em hông?"' + WAIT
        )
        assert (
            calls[-1]["intent"] == "checkout"
            and calls[-1]["evidence"]["minute"] == 1140
        )
        assert (await c.get(endpoint + "/" + VY)).json() == heard
        assert checkout["schedule"]["cash"] == 305000
        assert (await c.get(world)).json() == parent
        assert (await c.get(path)).json() == checkout


async def test_only_an_audible_reply_supplies_attributed_evidence_during_lunch(url):
    async with open_conversation(url, 739, actor=HUY, listener=VY) as (
        c,
        _,
        _,
        path,
        calls,
        _,
        _,
    ):
        start = await advance_day(c, path, (await c.get(path)).json(), "start")
        lunch = await until_pause(c, path, start, "order")
        question = '"Đầu ca em có thấy anh hông?"' + WAIT
        alleged = await say_at_pause(
            c, path, lunch, VY, '"Chị Lan nói đầu ca có thấy anh." ' + question
        )
        assert not calls
        actual = await say_at_pause(
            c, path, alleged, MANAGER, '"Đầu ca chị có thấy em hông?"' + WAIT
        )
        assert calls[-1]["intent"] == "arrival"
        paid = await advance_day(c, path, actual, "buy")
        assert paid["schedule"]["question"]["kind"] == "offer"
        again = (await c.get(path)).json()
        reported = await say_at_pause(c, path, again, VY, question)
        assert calls[-1]["intent"] == "arrival_report"
        evidence = calls[-1]["evidence"]
        assert evidence == {
            "source": "Chị Lan",
            "kind": "reported_seen",
            "channel": "speech",
            "day": 2,
            "minute": 760,
            "second": 5,
        }
        assert all("nghe chị Lan nói" in line for line in calls[-1]["lines"])
        verified = await say_at_pause(
            c, path, reported, VY, '"Thấy tận mắt hả?"' + WAIT
        )
        assert calls[-1]["intent"] == "arrival_report_source"
        assert calls[-1]["evidence"] == evidence
        assert all("nghe chị Lan nói" in line for line in calls[-1]["lines"])
        assert verified["schedule"]["cash"] == paid["schedule"]["cash"]
        assert len(calls) == 3
        assert (await c.get(path + "/schedule/speech/" + MAI)).json() == []
        assert "cover_present" not in (await c.get(path + "/schedule/" + VY)).text


async def test_pause_uses_the_changed_roster_without_borrowing_the_parent_or_private_reason(
    url,
):
    results = []
    for reason in ["Có hẹn phỏng vấn", "Đưa em đi thi"]:
        data = alley().model_dump()
        data["exchange"]["reason"] = reason
        for bond in data["bonds"]:
            if (bond["actor"], bond["target"]) == (VY, MAI):
                bond["forms"] = {
                    "company": {"own": "em", "other": "chị Mai"},
                    "message": {"own": "tớ", "other": "cậu"},
                }
        package = Package.model_validate(data)
        async with open_conversation(url, 726, package, MAI, VY) as (
            c,
            world,
            _,
            path,
            calls,
            _,
            _,
        ):
            prompt = await play(c, path, 0, "*Đợi 15 phút.*")
            read = await select(c, path, prompt, "open")
            withheld = await select(c, path, read, "withhold")
            meeting = await select(c, path, withheld, "resume")
            assert (await c.get(world)).json()["exchange"] == "confirmed"
            first = await advance_day(c, path, meeting, "start")
            lunch = await until_pause(c, path, first, "order")
            assert lunch["schedule"]["contacts"][VY][VY]["usage"] == "company"
            answer = await say_at_pause(
                c, path, lunch, VY, '"Hôm nay ai trực vậy?"' + WAIT
            )
            assert calls[0]["evidence"]["name"] == "chị Mai"
            assert calls[0]["evidence"]["minute"] == 540
            assert calls[0]["usage"] == "company" and "cậu" not in str(calls)
            assert reason not in str(calls)
            refused = await say_at_pause(
                c, path, answer, VY, '"Chị có hẹn phỏng vấn hả?"' + WAIT
            )
            assert (
                len(calls) == 1
                and refused["schedule"]["turns"][-1]["steps"][0]["decision"]
                == "private"
            )
            results.append(calls)
    assert results[0] == results[1]


async def test_restricted_board_and_unanswered_draft_at_schedule_pause(url):
    package = alley()
    package.boards[0].audience = "managers"
    async with open_conversation(url, 739, package, HUY, VY) as (
        c,
        _,
        _,
        path,
        calls,
        _,
        _,
    ):
        start = await advance_day(c, path, (await c.get(path)).json(), "start")
        lunch = await until_pause(c, path, start, "order")
        untouched = await say_at_pause(
            c, path, lunch, MANAGER, '*Tôi soạn tin cho Mai: "Bữa nay ai trực vậy?"*'
        )
        assert untouched["schedule"]["turns"][-1]["reason"] == "unsupported"
        assert untouched["schedule"]["records"] == lunch["schedule"]["records"]
        assert (await c.get(path + "/schedule/speech/" + VY)).json() == []
        for q in ('"Bữa nay ai trực vậy?"', '"Đầu ca chị có thấy em hông?"'):
            lunch = await say_at_pause(c, path, lunch, MANAGER, q + WAIT)
            assert (
                lunch["schedule"]["turns"][-1]["steps"][0]["decision"] == "no_evidence"
            )
        assert not calls
        inside = (await c.get(path + "/schedule/speech/" + VY)).json()
        assert len(inside) == 2
        c.cookies.clear()
        await c.get("/api/profiles")
        assert (await c.get(path + "/schedule/speech/" + VY)).status_code == 404
        assert (
            await c.post(
                path + "/schedule/speech",
                json={**turn(lunch["revision"], WAIT), "listener": MANAGER},
            )
        ).status_code == 404


async def test_pause_boundary_does_not_consume_private_tail_or_order(url):
    async with open_conversation(url, 739, actor=HUY, listener=VY) as (
        c,
        _,
        _,
        path,
        calls,
        _,
        _,
    ):
        first = await advance_day(c, path, (await c.get(path)).json(), "start")
        blocked = await say_at_pause(
            c, path, first, VY, '"Chào em." *Đợi 1 phút.* "Chưa nói đâu."'
        )
        plan = blocked["schedule"]["turns"][0]
        assert plan["cursor"] == 1 and plan["reason"] == "pause_limit"
        assert blocked["schedule"]["due"] == 2 and not calls
        quiet = await say_at_pause(
            c, path, blocked, VY, '"Khỏi trả lời nha." *Đợi 59 giây.*'
        )
        assert quiet["schedule"]["due"] is None and quiet["schedule"]["second"] == 59
        final = await say_at_pause(c, path, quiet, VY, '"Chào em."')
        assert final["schedule"]["turns"][-1]["reason"] == "pause_limit"
        heard = (await c.get(path + "/schedule/speech/" + MAI)).json()
        assert [r["words"] for r in heard] == ["Chào em.", "Khỏi trả lời nha."]
        assert final["schedule"]["cash"] == 85000
        bought = await advance_day(c, path, final, "buy")
        assert bought["schedule"]["cash"] == 60000 and not calls


async def test_schedule_speech_rechecks_ownership_after_generation(url):
    async with open_conversation(url, 739, actor=HUY, listener=VY) as (
        c,
        _,
        origin,
        path,
        calls,
        hold,
        entered,
    ):
        first = await advance_day(c, path, (await c.get(path)).json(), "start")
        hold.clear()
        command = {**turn(first["revision"], '"Chào em."' + WAIT), "listener": VY}
        endpoint = path + "/schedule/speech"
        pending = asyncio.create_task(c.post(endpoint, json=command))
        await asyncio.wait_for(entered.wait(), 3)
        duplicate = (await c.post(endpoint, json=command)).json()
        assert duplicate["schedule"]["turns"][-1]["status"] == "running"
        assert duplicate["schedule"]["due"] == 2
        assert (
            await c.post(path + "/schedule", json=schedule_command(duplicate, "buy"))
        ).status_code == 409
        engine = create_engine(url)
        with engine.begin() as conn:
            assert revoke(conn, identity(c.cookies["worldsim_session"]))
        hold.set()
        assert (await pending).status_code == 401 and len(calls) == 1
        with engine.connect() as conn:
            rev, state = conn.execute(
                text("SELECT revision,state FROM encounters WHERE id=:id"),
                {"id": origin["id"]},
            ).one()
            assert (
                rev == duplicate["revision"]
                and state["schedule"]["talk"]["pending"]["due"] == 2
            )
        engine.dispose()


@pytest.mark.parametrize("attend", [True, False])
async def test_branch_commitment_survives_the_night_and_requires_attendance(
    url, attend
):
    async with open_conversation(url, 724, actor=HUY, listener=VY) as (
        c,
        world,
        _,
        path,
        calls,
        _,
        _,
    ):
        parent = (await c.get(world)).json()
        blind = await play(c, path, 0, "*Đợi 15 phút.*")
        assert not blind["can_continue"]
        assert (
            await c.post(path + "/schedule", json=schedule_command(blind, "start"))
        ).status_code == 409
        opened = await select(c, path, blind, "open")
        accepted = await select(c, path, opened, "accept_cover")
        decided = await select(c, path, accepted, "resume")
        assert decided["can_continue"] and decided["elapsed"] == 900
        start = schedule_command(decided, "start")
        first = (await c.post(path + "/schedule", json=start)).json()
        assert first["ended"] == "schedule" and not first["can_continue"]
        assert first["schedule"]["question"]["kind"] == "order"
        assert first["schedule"]["commitment"] == "confirmed"
        assert (await c.post(path + "/schedule", json=start)).json() == first
        assert (
            await c.post(path + "/schedule", json={**start, "action": "skip"})
        ).status_code == 409
        assert (
            await c.post(path + "/schedule", json=schedule_command(first, "go_work"))
        ).status_code == 409
        assert (
            await c.post(path + "/turns", json=turn(first["revision"], ASK))
        ).status_code == 409
        commute = await until_pause(c, path, first, "commute")
        point = commute["schedule"]
        assert (point["day"], point["minute"], point["cash"]) == (2, 708, 195000)
        assert (point["question"]["start"], point["question"]["finish"]) == (720, 1140)
        assert point["question"]["other"] == MAI
        assert (await c.get(path)).json() == commute
        assert (await c.get(world + "/encounters")).json()[0]["schedule_day"] == 2
        assert (
            await c.post(path + "/schedule", json=schedule_command(first, "buy"))
        ).status_code == 409
        next_step = await advance_day(
            c, path, commute, "go_work" if attend else "stay_home"
        )
        if attend:
            assert next_step["schedule"]["commitment"] == "working"
            assert next_step["schedule"]["body"]["activity"] == "work"
        final = await until_pause(c, path, next_step)
        result = final["schedule"]
        assert (
            result["day"] == 2 and result["minute"] == 1260 and not result["question"]
        )
        assert result["commitment"] == ("kept" if attend else "missed")
        rows = [r for r in result["records"] if r["day"] == 2]
        assert [r["worked"] for r in rows if r["kind"] == "wages"] == (
            [405] if attend else []
        )
        assert [r["minute"] for r in rows if r["kind"] == "kept"] == (
            [1140] if attend else []
        )
        assert any(r["kind"] == "missed" for r in rows) != attend
        manager = (await c.get(path + "/schedule/" + MANAGER)).json()
        assert [r["kind"] for r in manager if r["kind"].startswith("cover_")] == (
            ["cover_present"] if attend else ["cover_missing"]
        )
        assert any(r["kind"] == "present" for r in manager) == attend
        assert alley().exchange.reason not in str(manager)
        coworker = (await c.get(path + "/schedule/" + VY)).json()
        assert not {r["kind"] for r in coworker} & {
            "cover_present",
            "cover_missing",
            "kept",
            "missed",
        }
        assert (await c.get(world)).json() == parent
        assert not calls and (await c.get(path)).json() == final
        assert (
            await c.post(path + "/schedule", json=schedule_command(final, "start"))
        ).status_code == 409


@pytest.mark.parametrize("action", ["unread", "decline_cover"])
async def test_schedule_does_not_borrow_the_preview_confirmation(url, action):
    async with open_conversation(url, 724, actor=HUY, listener=VY) as (
        c,
        _,
        _,
        path,
        calls,
        _,
        _,
    ):
        pending = await play(c, path, 0, "*Đợi 15 phút.*")
        if action != "unread":
            pending = await select(c, path, pending, "open")
        reply = await select(c, path, pending, action)
        meeting = await select(c, path, reply, "resume")
        first = await advance_day(c, path, meeting, "start")
        result = (await until_pause(c, path, first))["schedule"]
        assert result["unread"] == (action == "unread")
        assert result["commitment"] is None and not calls
        assert not any(a["action"] == "go_work" for a in result["actions"])
        assert not any(
            r["kind"] in {"wages", "cover_started", "missed"} and r["day"] == 2
            for r in result["records"]
        )
        if action == "unread":
            assert alley().exchange.reason not in str(result)


@pytest.mark.parametrize("choice", ["wait_gate", "turn_back"])
async def test_schedule_gate_is_unknown_until_arrival(url, choice):
    p = alley()
    next(r for r in p.people if r.id == MAI).start = 480
    p.gate = GateDelay(site="rice_shop", day=2, opens=496, relay="named")
    async with open_conversation(url, 739, p, HUY, VY) as (c, _, _, path, calls, _, _):
        first = await advance_day(c, path, (await c.get(path)).json(), "start")
        commute = await until_pause(c, path, first, "commute")
        assert "gate" not in str(commute["schedule"])
        arrived = await advance_day(c, path, commute, "go_work")
        snapshot = arrived["schedule"]
        assert snapshot["question"]["kind"] == "locked"
        assert snapshot["minute"] == 480 and snapshot["body"]["activity"] == "waiting"
        assert snapshot["commitment"] == "confirmed"
        assert "gate_open" not in str(snapshot)
        answer = await advance_day(c, path, arrived, choice)
        if choice == "wait_gate":
            assert answer["schedule"]["question"]["kind"] == "gate_report"
            answer = await advance_day(c, path, answer, "quiet")
        final = (await until_pause(c, path, answer))["schedule"]
        assert final["commitment"] == ("kept" if choice == "wait_gate" else "missed")
        assert [
            r["worked"]
            for r in final["records"]
            if r["kind"] == "wages" and r["day"] == 2
        ] == ([629] if choice == "wait_gate" else [])
        assert "gate_shared" not in str(final["records"]) and not calls


async def test_schedule_pending_speech_must_be_resolved_and_no_lunch_repeats(url):
    async with open_conversation(url, 759) as (c, _, _, path, calls, _, _):
        cue = await play(c, path, 0, ASK)
        assert cue["due"] == 2 and not cue["can_continue"]
        assert (
            await c.post(path + "/schedule", json=schedule_command(cue, "start"))
        ).status_code == 409
        order = await play(c, path, cue["revision"], "*Đợi 1 phút.*")
        offer = await select(c, path, order, "buy")
        meal = await select(c, path, offer, "accept")
        result = await advance_day(c, path, meal, "start")
        assert result["schedule"]["question"]["kind"] == "return"
        assert not any(r["kind"] == "buy" for r in result["schedule"]["records"])
        assert result["schedule"]["cash"] == 220000
        assert len(calls) == 1


async def test_manager_controls_thanks_without_learning_the_private_reason(url):
    async with open_conversation(url, 739, actor=MANAGER, listener=HUY) as (
        c,
        _,
        _,
        path,
        calls,
        _,
        _,
    ):
        first = await advance_day(c, path, (await c.get(path)).json(), "start")
        pending = await until_pause(c, path, first, "thanks")
        assert pending["schedule"]["question"]["other"] == HUY
        assert alley().exchange.reason not in str(pending)
        before = (await c.get(path + "/schedule/" + HUY)).json()
        assert "kept" in {r["kind"] for r in before}
        quiet = await advance_day(c, path, pending, "quiet")
        await until_pause(c, path, quiet)
        after = (await c.get(path + "/schedule/" + HUY)).json()
        assert "thanks" not in {r["kind"] for r in after}
        assert not calls


async def test_personal_day_is_bound_to_its_session_and_verified_prefix(url):
    async with open_conversation(url, 739, actor=HUY, listener=VY) as (
        c,
        _,
        origin,
        path,
        calls,
        _,
        _,
    ):
        active = await advance_day(c, path, (await c.get(path)).json(), "start")
        paid = await advance_day(c, path, active, "buy")
        assert paid["schedule"]["cash"] == 60000
        cmd = schedule_command(paid, "share")
        engine = create_engine(url)
        with engine.begin() as conn:
            conn.execute(
                text("""
                UPDATE encounters SET state=jsonb_set(state,'{schedule,events,0,kind}',to_jsonb('altered'::text))
                WHERE id=:id
            """),
                {"id": origin["id"]},
            )
        refused = await c.post(path + "/schedule", json=cmd)
        assert (
            refused.status_code == 409
            and refused.json()["detail"] == "decision_changed"
        )
        with engine.connect() as conn:
            assert (
                conn.scalar(
                    text("SELECT revision FROM encounters WHERE id=:id"),
                    {"id": origin["id"]},
                )
                == paid["revision"]
            )
        engine.dispose()
        c.cookies.clear()
        await c.get("/api/profiles")
        assert (await c.post(path + "/schedule", json=cmd)).status_code == 404
        assert (await c.get(path + "/schedule/" + HUY)).status_code == 404 and not calls


async def test_other_scheduled_actions_still_require_control(url):
    async with open_conversation(url, 899, actor=HUY, listener=VY) as (
        c,
        _,
        _,
        path,
        calls,
        _,
        _,
    ):
        stopped = await play(c, path, 0, "*Đợi 2 phút.*")
        assert stopped["ended"] == "actor_required" and stopped["elapsed"] == 59
        assert not stopped["choice"] and not calls


def test_address_and_activity_are_selected_at_the_due_second():
    p = alley()
    f = frame(p, snapshot(p, 736), 736)
    state = {"elapsed": 59}
    say(f, '"Đang làm gì vậy?"', state=state)
    changed = {
        **f,
        "address": {
            **f["address"],
            HUY: {"self_term": "tôi", "address_term": "cô", "usage": "company"},
        },
        "body": {**f["body"], "activity": "meal"},
    }
    reply = advance(
        f,
        state,
        parse(WAIT)[0],
        lambda packet: (packet["lines"][0], {}),
        changes=[Change(60, changed)],
    )
    assert reply["speech"]["words"] == "Tôi đang ăn cơm nè."
    assert reply["speech"]["address_term"] == "cô"
    assert reply["writer"]["packet"]["usage"] == "company"


@pytest.mark.parametrize("conflict,expected,offers", [(False, 436, 7), (True, 429, 8)])
async def test_choosing_a_role_does_not_bias_the_autonomous_week(
    url, conflict, expected, offers
):
    raw = alley().model_dump(mode="json")
    if conflict:
        next(p for p in raw["people"] if p["id"] == HUY)["day_off"] = 6
    async with open_conversation(url, package=Package.model_validate(raw)) as (
        c,
        first,
        origin,
        path,
        calls,
        _,
        _,
    ):
        # Compare all events, including their actors, recipients, options, observations
        # and effects. A checkpoint comparison alone would miss transient behavior.
        runs = [(first, path)]
        for actor in (HUY, None):
            wid = str(uuid4())
            world = "/api/worlds/" + wid
            assert (
                await c.post("/api/worlds", json={"id": wid, "package": raw})
            ).status_code == 201
            assert (
                await c.post(
                    world + "/runs",
                    json={"id": str(uuid4()), "expected_revision": 0, "days": 1},
                )
            ).status_code == 200
            fork = None
            if actor:
                src = {**origin, "id": str(uuid4()), "actor": actor, "listener": VY}
                assert (
                    await c.post(world + "/encounters", json=src)
                ).status_code == 201
                fork = "/api/encounters/" + src["id"]
            runs.append((world, fork))
        weeks = []
        for world, fork in runs:
            result = await c.post(
                world + "/runs",
                json={"id": str(uuid4()), "expected_revision": 1, "days": 6},
            )
            assert result.status_code == 200
            logs = []
            for day in range(1, 8):
                data = (await c.get(world + f"?day={day}&minute=1440")).json()
                logs.extend(data["events"])
            assert len(logs) == expected
            kinds = [e["kind"] for e in logs]
            assert (
                kinds.count("offer") == offers
                and kinds.count("clock_in") == kinds.count("wages") == 36
            )
            assert kinds.count("decline_cover" if conflict else "accept_cover") == 1
            check = (await c.get(world + "/replay")).json()
            assert check["events"] == expected and check["inference_calls"] == 0
            weeks.append((logs, check["checkpoints"]))
            if fork:
                dormant = (await c.get(fork)).json()
                assert (
                    dormant["revision"] == dormant["elapsed"] == 0
                    and dormant["turns"] == []
                )
        assert weeks[0] == weeks[1] == weeks[2] and not calls


async def test_pinned_fork_replay_and_visibility(conversation):
    c, world, origin, path, calls, _, _ = conversation
    start = world + "/encounters"
    base = (await c.get(world)).json()
    assert (await c.get(start)).json()[0]["id"] == origin["id"]
    for patch, status in [
        ({"state_hash": "0" * 64}, 409),
        ({"actor": HUY}, 422),
        ({"minute": 1440}, 422),
        ({"listener": SAU}, 422),
    ]:
        res = await c.post(start, json={**origin, "id": str(uuid4()), **patch})
        assert res.status_code == status, res.text
    assert (await c.post(start, json={**origin, "listener": MAI})).status_code == 409
    cmd = turn(0, ASK + WAIT + ' *Tôi rời quán.* "Câu chưa nói."')
    answer = await c.post(path + "/turns", json=cmd)
    assert answer.status_code == 200, answer.text
    data = answer.json()
    assert data["revision"] == 2 and data["elapsed"] == 3
    latest = data["turns"][0]
    assert (
        latest["status"] == "blocked"
        and latest["cursor"] == 2
        and len(latest["plan"]) == 4
    )
    assert latest["steps"][1]["writer"]["source"] == "local_model"
    assert (await c.post(path + "/turns", json=cmd)).json() == data
    assert (await c.post(path + "/turns", json={**cmd, "text": ASK})).status_code == 409
    assert (await c.post(path + "/turns", json=turn(0, ASK))).status_code == 409
    assert (await c.get(path)).json() == data and len(calls) == 1
    heard = (await c.get(path + "/observations/" + MAI)).json()
    assert [e["at"] for e in heard] == [0, 2]
    assert "writer" not in str(heard) and "Câu chưa nói" not in str(heard)
    assert (await c.get(path + "/observations/" + SAU)).json() == []
    assert (await c.get(world)).json() == base
    assert (
        await c.post(
            world + "/runs",
            json={"expected_revision": 1, "id": str(uuid4()), "days": 1},
        )
    ).status_code == 200
    assert (await c.post(start, json=origin)).json() == data
    assert (await c.post(start, json={**origin, "id": str(uuid4())})).status_code == 409
    assert (await c.get(world + "/replay")).json()["inference_calls"] == 0
    assert len(calls) == 1
    c.cookies.clear()
    await c.get("/api/profiles")
    for endpoint in [path, start, path + "/observations/" + MAI]:
        assert (await c.get(endpoint)).status_code == 404
    assert (await c.post(path + "/turns", json=turn(2, ASK))).status_code == 404


async def test_no_publication_after_revocation(conversation, url):
    c, _, origin, path, calls, hold, entered = conversation
    hold.clear()
    cmd = turn(0, ASK + WAIT)
    active = asyncio.create_task(c.post(path + "/turns", json=cmd))
    await asyncio.wait_for(entered.wait(), 3)
    retry = (await c.post(path + "/turns", json=cmd)).json()
    assert retry["revision"] == 1 and retry["due"] == 2 and len(calls) == 1
    blocked = await c.post(path + "/schedule", json=schedule_command(retry, "start"))
    assert blocked.status_code == 409 and blocked.json()["detail"] == "turn_active"
    assert (await c.post(path + "/turns", json=turn(1, WAIT))).status_code == 409
    engine = create_engine(url)
    with engine.begin() as conn:
        assert revoke(conn, identity(c.cookies["worldsim_session"]))
    hold.set()
    assert (await active).status_code == 401
    with engine.connect() as conn:
        rev, state = conn.execute(
            text("SELECT revision,state FROM encounters WHERE id=:id"),
            {"id": origin["id"]},
        ).one()
        assert rev == 1 and state["elapsed"] == 0 and state["pending"]["due"] == 2
    engine.dispose()


async def test_process_restart_keeps_only_the_committed_prefix(url):
    engine = create_engine(url)
    cmd = SceneCommand.model_validate(turn(0, ASK + WAIT))
    async with open_conversation(url) as (c, _, origin, _, calls, _, _):
        user = identity(c.cookies["worldsim_session"])
        eid = origin["id"]
        with engine.begin() as conn:
            assert reserve(conn, user, eid, cmd)
        assert apply_step(
            engine, user, eid, cmd.id, lambda _: pytest.fail("unexpected generation")
        )
        assert not calls
    store = Store(engine)
    store.startup()
    try:
        with engine.begin() as conn:
            assert not reserve(conn, user, eid, cmd)
            saved = conn.execute(
                text(
                    "SELECT cursor,status,reason,steps FROM encounter_turns WHERE encounter_id=:eid"
                ),
                {"eid": eid},
            ).one()
            assert (saved.cursor, saved.status, saved.reason) == (
                1,
                "interrupted",
                "service_restart",
            )
            assert len(saved.steps) == 1 and saved.steps[0]["speech"]["actor"] == VY
        assert not apply_step(
            engine, user, eid, cmd.id, lambda _: pytest.fail("automatic retry")
        )
    finally:
        store.shutdown()

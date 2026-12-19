"""Check a single participant branch across changing days and audiences."""

import json
from uuid import uuid4

import httpx
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text

from server.config import ROOT, Settings, database_url
from server.inference import StreamError
from server.life.templates import alley, studio
from server.main import create_app
from server.play.clock import World, fresh
from server.play.contracts import FriendshipRule, PlayCommand, PlayMemory, PlayStart
from server.play.dialogue import numbered_report, validate
from server.play.plan import plan
from server.scene.seed import HUY, MAI, SAU, VY
from server.sessions import identity, revoke


def setup(package=None, actor=VY, minute=725):
    pkg = package or alley()
    return PlayStart(
        id=uuid4(),
        package=pkg,
        actor=actor,
        place=pkg.places[0].id,
        minute=minute,
        notes={actor: "Sổ riêng màu xanh"},
    )


def test_numbered_recall_is_scoped_and_preserves_uncertainty():
    query = "Hồi nãy em nói phòng số mấy?"
    report = {
        "source": "Linh",
        "channel": "read",
        "text": "Mình hẹn ở phòng số 204 nha.",
    }
    assert numbered_report(query, [report], "An") is None
    assert (
        numbered_report(query, [{**report, "text": "Hình như phòng số 82"}], "Linh")
        is None
    )
    assert (
        numbered_report(query, [report, {**report, "text": "Phòng số 82."}], "Linh")
        is None
    )
    packet = {
        "numbered_report": numbered_report(query, [report], "Linh"),
        "address": {"self_term": "chị", "address_term": "em"},
    }
    assert validate("Phòng số 240.", packet) is None
    assert validate("SILENCE", packet) == ""
    assert validate("Em nói phòng số 204.", packet) == "Em nói phòng số 204."


def test_no_player_callback_across_all_roles_and_resume():
    for pkg in (alley(), studio(), alley(True)):
        for p in pkg.people:
            spec = setup(pkg, p.id)
            world = fresh(spec)
            for _ in range(3):
                assert all(e[2] != p.id for e in world.queue)
                world = World(spec, json.loads(json.dumps(world.snapshot())))
                world.advance(1440)
                assert world.me["place"] == spec.place
                assert world.me["activity"] == "rest"
                assert world.me["cash"] == p.cash
                assert world.me["outfit"] == p.outfit
            assert world.state["day"] == 4


@pytest.mark.parametrize("words", ['"Hello"*Chờ 5 phút*', "“Chào chị”**Đợi 5 phút**"])
def test_input_and_order(words):
    def kinds(text):
        return [
            s["kind"]
            for s in plan(
                PlayCommand(id=uuid4(), expected_revision=0, text=text), alley()
            )
        ]

    assert kinds(words) == ["room", "wait"]
    assert kinds("Dạ, chị Mai") == ["invalid"]
    assert kinds('*Tôi nghĩ thầm "Đang ở đâu?"*') == ["thought"]
    assert kinds(
        '"Dạ không cô Sáu ơi, chị ấy ở lại nhà bạn chơi vài ngày." *Sau đó tôi rút điện thoại ra nhắn cho Chị Mai.* "Em đang đi đường."'
    ) == ["room", "mode", "message"]


class WriterCalls(list):
    def __init__(self):
        super().__init__()
        self.decisions = []
        self.planned = []
        self.plans = []
        self.interpretations = []
        self.personal = []
        self.personal_lines = []
        self.loan_lines = []
        self.voice_lines = []
        self.discussion_lines = []


@pytest.fixture
async def local(monkeypatch):
    monkeypatch.delenv("WORLDSIM_PLAY_DECISION_MODEL", raising=False)
    cfg = Config(str(ROOT / "alembic.ini"))
    url = cfg.attributes["database_url"] = database_url(test=True)
    command.upgrade(cfg, "head")
    calls = WriterCalls()

    async def generate(route, messages, publish, metrics):
        packet = json.loads(messages[-1]["content"])
        if packet.get("task") == "personal":
            calls.personal.append(packet)
            if calls.personal_lines:
                text = calls.personal_lines.pop(0)
                if text is None:
                    raise StreamError("timeout")
                return text
            return packet["alternatives"][0]
        if packet.get("task") == "interpret":
            calls.interpretations.append(packet)
            return json.dumps({"actions": calls.plans.pop(0)})
        if packet.get("task") == "appraise":
            calls.decisions.append(packet)
            if calls.planned:
                return json.dumps(calls.planned.pop(0))
            return json.dumps({"move": "reply", "reaction": "neutral", "memory": 0})
        calls.append(packet)
        if packet.get("channel") == "room" and calls.discussion_lines:
            line = calls.discussion_lines.pop(0)
            if line is None:
                raise StreamError("timeout")
            return line
        if packet.get("task") == "loan":
            if calls.loan_lines:
                line = calls.loan_lines.pop(0)
                if line is None:
                    raise StreamError("timeout")
                return line
            return packet["alternatives"][0]
        if packet["channel"] == "call" and calls.voice_lines:
            return calls.voice_lines.pop(0)
        if packet.get("task") in (
            "shift_time",
            "address_form",
            "table_check",
            "recent_trip",
            "missing_topic",
        ):
            return packet["alternatives"][0]
        if "thu hồi phiên" in packet["heard"]:
            engine = create_engine(url)
            with engine.begin() as conn:
                assert revoke(conn, identity(client.cookies["worldsim_session"]))
            engine.dispose()
        if "lỗi mạng" in packet["heard"]:
            raise StreamError("timeout")
        if "lỗi lời" in packet["heard"]:
            return 'Vy: "Đồng ý"'
        if "im lặng" in packet["heard"]:
            return "SILENCE"
        if packet.get("move") == "decline":
            return "Thôi, chị không muốn nói chuyện đó."
        if packet.get("move") == "clarify":
            return "Bữa nào vậy em?"
        return "Còn tùy bữa nữa."

    app = create_app(Settings("fixture"), url, generate)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://testserver"
        ) as client,
    ):
        await client.get("/api/profiles")
        yield client, calls


async def begin(client, spec=None):
    request = (spec or setup()).model_dump(mode="json")
    result = (await client.post("/api/play", json=request)).raise_for_status().json()
    assert (await client.post("/api/play", json=request)).json() == result
    return result


def path(v):
    return "/api/play/" + v["id"]


async def submit(client, v, text, **kwargs):
    cmd = {
        "text": text,
        "id": str(uuid4()),
        "expected_revision": v["revision"],
        **kwargs,
    }
    url = path(v) + "/commands"
    out = (await client.post(url, json=cmd)).raise_for_status().json()
    assert (await client.post(url, json=cmd)).json() == out
    assert (await client.get(path(v))).json() == out
    return out


DIAL = "*Tôi gọi điện cho chị Mai.*"
SPEAKER = "*Tôi bật loa ngoài.*"
HANG_UP = "*Tôi cúp máy.*"


async def heard_by(client, v, who):
    return (await client.get(path(v) + "/memories/" + who)).raise_for_status().json()


async def test_call_partitions_each_side_and_speakerphone_without_identity(local):
    client, calls = local
    outsiders = []
    for hidden in ("Gặp ở bến cũ nha.", "Chờ chị ở bưu điện."):
        calls.voice_lines = [hidden, "Giờ chị nghe rõ rồi."]
        v = await begin(client, setup(minute=660))
        v = await submit(client, v, DIAL + ' "A lô, nghe em không?"')
        assert v["status"] == "done" and v["elapsed"] == 662
        assert (
            v["phone_call"]["phase"] == "connected" and not v["phone_call"]["speaker"]
        )
        assert calls[-1]["channel"] == "call" and calls[-1]["visible_listener"] is None
        assert calls[-1]["address"] == {"self_term": "chị", "address_term": "em"}
        assert "Huy" not in calls[-1]["audience"] and "Cô Sáu" in calls[-1]["audience"]
        assert v["feed"][-1]["text"] == hidden and v["feed"][-1]["place"] is None
        assert v["residents"][0]["hands"] == "Cầm điện thoại"
        v = await submit(client, v, SPEAKER + " “Giờ nghe rõ chưa?”")
        report = v["trace"][-1]["hearing"]
        assert report[0]["speaker"] == VY and report[0]["playback"] == []
        assert report[1]["speaker"] == MAI and HUY in report[1]["playback"]
        assert SAU in report[1]["nearby"] and SAU not in report[0]["nearby"]
        here, there = await heard_by(client, v, HUY), await heard_by(client, v, SAU)
        assert hidden not in str(here) and hidden in str(there)
        assert "nghe em không" not in str(there)
        assert [e["text"] for e in here if e["kind"] == "phone_side"] == [
            "A lô, nghe em không?",
            "Giờ nghe rõ chưa?",
        ]
        assert all(
            not e["target"]
            for e in here
            if e["kind"] in ("phone_side", "speaker_voice")
        )
        assert [
            (e["source"], e["text"]) for e in here if e["kind"] == "speaker_voice"
        ] == [("", "Giờ chị nghe rõ rồi.")]
        assert set(calls[-1]["audience"]) == {"Vy", "Cô Sáu"}
        v = await submit(client, v, HANG_UP + ' "Anh Huy ơi, anh nghe gì vậy?"')
        assert v["status"] == "done" and v["phone_call"] is None
        assert calls[-1]["resident"] == "Huy" and hidden not in str(calls[-1])
        assert any(
            e["source"] == "Giọng qua loa" and e["text"] == "Giờ chị nghe rõ rồi."
            for e in calls[-1]["observations"]
        )
        outsiders.append((here, calls.decisions[-1], calls[-1]))
    assert outsiders[0] == outsiders[1]


async def test_call_rechecks_private_retrieval_at_both_ends(local):
    client, calls = local
    # At this hour Minh is alone at work. Mai is still in a shared room.
    for target, name, private in (
        ("resident_05", "Minh", True),
        (MAI, "chị Mai", False),
    ):
        spec = setup(minute=660)
        secret = "Giấy hẹn trong túi vải."
        spec.memories.append(
            PlayMemory(owner=target, contact=VY, days_ago=9, text=secret)
        )
        v = await begin(client, spec)
        v = await submit(client, v, "*Tôi gọi điện cho " + name + ".*")
        assert v["phone_call"]["target"] == target
        for action, allowed in (
            ("", private),
            (SPEAKER, False),
            ("*Tôi tắt loa ngoài.*", private),
        ):
            v = await submit(
                client, v, action + '"Giấy hẹn đâu rồi?"', channel="call", target=target
            )
            assert (secret in str(calls.decisions[-1]["episodes"])) == allowed
            assert calls[-1]["visible_listener"] is None
        v = await submit(client, v, HANG_UP)
        assert v["phone_call"] is None


async def test_missed_call_returns_once_and_never_speaks_for_player(local):
    client, calls = local
    for response in ("*Tôi bắt máy.*", "*Tôi từ chối cuộc gọi.*", "*Tôi chờ 10 phút.*"):
        spec = setup(minute=709).model_copy(update={"place": "market"})
        v = await begin(client, spec)
        v = await submit(client, v, DIAL + '"Câu chưa nói."')
        assert v["reason"] == "unanswered" and v["remaining"] == ["Câu chưa nói."]
        assert v["elapsed"] == 710 and v["phone_call"] is None
        assert "Câu chưa nói" not in str(await heard_by(client, v, MAI))
        assert not any(e["kind"] == "missed" for e in await heard_by(client, v, MAI))
        v = await submit(client, v, '*Tôi chờ 40 phút.* "Câu sau khi chờ."')
        assert v["phone_call"]["phase"] == "ringing"
        assert v["elapsed"] == 720 and v["reason"] == "incoming_call"
        notices = [e for e in await heard_by(client, v, MAI) if e["kind"] == "missed"]
        assert (
            len(notices) == 1
            and notices[0]["at"] == 720
            and "11:50" in notices[0]["text"]
        )
        assert v["trace"][0]["unspent_minutes"] == 30
        assert v["remaining"] == ["Câu sau khi chờ."]
        assert v["phone_call"]["target"] == MAI
        invalid = await submit(client, v, '"A lô?"')
        assert (
            invalid["reason"] == "not_connected"
            and invalid["revision"] == v["revision"]
        )
        v = await submit(client, invalid, response)
        if "bắt máy" in response:
            assert v["phone_call"]["phase"] == "connected"
            assert v["unspoken"] == "Câu chưa nói."
            v = await submit(client, v, "*Tôi chờ 3 phút.*")
            assert v["phone_call"]["phase"] == "connected"
            assert "Câu chưa nói" not in str(await heard_by(client, v, MAI))
            v = await submit(client, v, "*Tôi bỏ câu chưa nói.*")
            assert v["unspoken"] is None
            v = await submit(client, v, HANG_UP)
        elif "chờ" in response:
            assert v["elapsed"] == 722 and v["reason"] == "call_ended"
        assert v["phone_call"] is None
        assert sum(e["kind"] == "ringing" for e in v["feed"]) == 1
        assert not calls and not calls.decisions


async def test_unsaid_quote_requires_same_contact_and_explicit_submission(local):
    client, calls = local
    v = await begin(client, setup(minute=705))
    v = await submit(
        client, v, DIAL + '*Chờ 5 phút.* “Nhớ mua giùm em cuốn "Gió" nha.”'
    )
    assert v["reason"] == "call_ended" and not v["unspoken"]
    v = await submit(client, v, '*Tôi gọi điện cho Minh.* "Chào anh."')
    assert not v["unspoken"] and "Gió" not in str(calls[-1])
    v = await submit(client, v, HANG_UP + "*Tôi chờ 10 phút.*" + DIAL)
    assert v["unspoken"] == 'Nhớ mua giùm em cuốn "Gió" nha.'
    v = await submit(client, v, '"Chị nghe rõ không?"')
    assert "Gió" not in str(calls[-1]) and "Gió" not in str(calls.decisions[-1])
    v = await submit(client, v, "“" + v["unspoken"] + "”", channel="call", target=MAI)
    assert v["unspoken"] is None
    assert sum("Gió" in e["text"] for e in await heard_by(client, v, MAI)) == 1


async def test_call_stops_at_departure_and_does_not_reroute_queued_words(local):
    client, calls = local
    v = await begin(client, setup(minute=705))
    v = await submit(
        client, v, DIAL + SPEAKER + '*Tôi chờ 10 phút.* "Đừng nói câu này."'
    )
    assert v["reason"] == "call_ended" and v["phone_call"] is None
    assert v["elapsed"] == 708 and v["remaining"] == ["Đừng nói câu này."]
    assert "Đừng nói câu này" not in str(v["feed"])
    v = await submit(client, v, '"Tin riêng."', channel="call", target=MAI)
    assert v["reason"] == "not_connected" and not calls.decisions
    v = await begin(client, setup(minute=700))
    v = await submit(client, v, DIAL + SPEAKER + HANG_UP + DIAL)
    assert v["phone_call"] and not v["phone_call"]["speaker"]
    for cmd in (
        '"Anh Huy ơi, nghe không?"',
        '*Tôi nhắn cho Huy.* "A lô?"',
        "*Tôi đi đến Chợ đầu hẻm.*",
        DIAL,
    ):
        before = v["revision"]
        v = await submit(client, v, cmd)
        assert v["revision"] == before and v["reason"] in ("recipient", "line_busy")
    v = await submit(client, v, '"lỗi mạng" "Chưa tới lượt."')
    assert v["status"] == "failed" and v["reason"] == "local_unavailable"
    assert v["remaining"] == ["Chưa tới lượt."] and v["feed"][-1]["source"] == VY


async def test_ambiguous_dial_and_old_deadlines(local):
    client, calls = local
    v = await begin(client, setup(minute=650))
    for cmd in (
        "*Tôi gọi mai.*",
        "*Tôi gọi cho chị Mai và anh Huy.*",
        "*Tôi gọi cho Vy.*",
    ):
        v = await submit(client, v, cmd)
        assert v["reason"] == "recipient" and v["revision"] == 0 and not v["phone_call"]
    v = await submit(
        client, v, DIAL + "*Tôi chờ 4 phút.*" + HANG_UP + DIAL + "*Tôi chờ 10 phút.*"
    )
    assert v["phone_call"]["started_at"] == 656 and v["elapsed"] == 666
    v = await submit(client, v, "*Tôi chờ 10 phút.*")
    assert v["elapsed"] == 671 and not v["phone_call"] and v["reason"] == "call_ended"
    assert not calls.decisions


async def test_voice_shift_answer_uses_current_duty_or_yields(local):
    client, calls = local
    v = await begin(client, setup(minute=700))
    calls.voice_lines = ["Chắc 1 giờ chị mới vô ca.", "Chị vô ca lúc 12 giờ trưa."]
    v = await submit(client, v, DIAL + '"Chị Mai ơi, trưa nay mấy giờ chị vô ca?"')
    assert v["feed"][-1]["text"] == "Chị vô ca lúc 12 giờ trưa."
    assert "Chắc 1 giờ" not in str(v)
    assert calls.decisions[-1]["today_shift"] == {
        "edge": "start",
        "time": "12 giờ trưa",
    }
    assert calls[-1]["task"] == "shift_time" and "observations" not in calls[-1]
    assert v["trace"][-1]["calls"][-2]["result"] == "rejected"
    v = await submit(client, v, '"Hôm nay chị tan ca mấy giờ vậy?"')
    assert v["feed"][-1]["text"] == "Chị tan ca lúc 7 giờ tối."
    for question in (
        "Mai chị tan ca mấy giờ?",
        "Anh Huy mấy giờ vô ca?",
        "Hôm qua mấy giờ chị tan ca?",
    ):
        v = await submit(client, v, '"' + question + '"')
        assert "today_shift" not in calls.decisions[-1]
    calls.planned.append({"move": "quiet", "memory": 0, "reaction": "neutral"})
    v = await submit(client, v, '"Mấy giờ chị vô ca?"')
    assert v["trace"][-1]["decision"] == "silence" and v["feed"][-1]["source"] == VY


async def test_changed_shift_and_day_off_are_not_template_times(local):
    client, _ = local
    for day_off in (False, True):
        spec = setup(minute=660)
        actor = next(p for p in spec.package.people if p.id == MAI)
        if day_off:
            actor.day_off = spec.package.start_date.weekday()
        else:
            actor.start = 795
        v = await begin(client, spec)
        v = await submit(client, v, DIAL + '"Mấy giờ chị vào ca?"')
        assert v["feed"][-1]["text"] == (
            "Hôm nay chị không có ca." if day_off else "Chị vô ca lúc 1 giờ 15 trưa."
        )


async def test_direct_message_respects_a_requested_pause_for_one_turn(local):
    client, calls = local
    v = await begin(client)
    for line in (
        "Chị không cần trả lời tin này đâu, cứ im lặng cho em bình tĩnh lại nha.",
        "Đừng nhắn lại nữa.",
        "Chị khỏi trả lời tin nhắn này nhé.",
    ):
        v = await submit(client, v, f'"{line}"', target=MAI, channel="message")
        trace = v["trace"][0]
        assert trace["decision"] == "silence" and trace["memories"] == 0
        assert trace["considered"][0]["proposed"] == "reply"
        assert trace["considered"][0]["resolution"] == "requested_pause"
        assert not calls and [c["stage"] for c in trace["calls"]] == ["decision"]
    for line in (
        "Chị đừng im lặng nha.",
        "Chị không cần trả lời hả?",
        "Chị rảnh chưa?",
    ):
        v = await submit(client, v, f'"{line}"', target=MAI, channel="message")
        assert v["trace"][0]["considered"][0]["move"] == "reply"
        assert calls[-1]["heard"] == line


def interior(minute=725, actor=VY):
    from server.life.package import Furnishing, Zone

    spec = setup(minute=minute, actor=actor)
    spec.package.places[0].zones = [
        Zone(id="door", name="Cửa quán", links=["store", "aisle"]),
        Zone(
            id="store",
            name="Kho riêng",
            access="listed",
            allowed=[MAI],
            links=["window"],
            water=3,
            stations=[MAI],
            objects=[
                Furnishing(
                    id="case",
                    name="Hộp thư",
                    description="Lịch gặp riêng chiều thứ bảy.",
                )
            ],
        ),
        Zone(id="aisle", name="Lối giữa", links=["window"]),
        Zone(
            id="window",
            name="Bàn sát cửa",
            water=1,
            refills=1,
            stations=[HUY],
            objects=[
                Furnishing(
                    id="menu",
                    name="Thực đơn",
                    description="Có món canh chua.",
                    portable=True,
                ),
                Furnishing(id="lamp", name="Đèn bàn"),
            ],
        ),
    ]
    return spec


GO_WINDOW = "*Tôi qua Bàn sát cửa.*"
GO_BACK = "*Tôi về Cửa quán.*"
DRINK = "*Tôi cầm ly nước trên bàn lên uống.*"


def break_site(minute=725, actor=VY, water=1, refills=1):
    from server.life.package import Zone

    spec = interior(minute=minute, actor=actor)
    spec.package.places[0].zones.append(
        Zone(
            id="station",
            name="Kệ nước",
            water_point=True,
            links=["aisle"],
            water=water,
            refills=refills,
        )
    )
    return spec


WAIT_LEAVE = "*Tôi chờ 15 phút, nếu anh Huy rời đi thì dừng.*"
WAIT_RETURN = "*Tôi chờ 15 phút, nếu anh Huy quay lại thì dừng.*"


async def test_staff_break_stops_only_on_witnessed_legs_and_preserves_tail(local):
    client, calls = local
    v = await begin(client, break_site())
    v = await submit(client, v, GO_WINDOW + WAIT_LEAVE + '"Câu chưa nói."')
    assert v["elapsed"] == 730 and v["reason"] == "condition"
    assert (
        v["remaining"] == ["Câu chưa nói."] and v["trace"][-1]["unspent_minutes"] == 12
    )
    assert (
        v["residents"][2]["next_zone"] == "aisle" and v["residents"][2]["zone"] is None
    )
    v = await submit(client, v, '"Anh Huy ơi, em gửi anh nè."')
    assert v["reason"] == "out_of_range" and not calls
    v = await submit(client, v, WAIT_RETURN)
    assert v["elapsed"] == 735 and v["reason"] == "condition"
    assert v["trace"][0]["cue"] == "arrive"
    assert (
        v["residents"][2]["activity"] == "work"
        and v["residents"][2]["zone"] == "window"
    )
    changes = v["trace"][0]["indoor"]
    assert [(e["kind"], e["zone"]) for e in changes] == [
        ("arrive", "aisle"),
        ("leave", "aisle"),
        ("arrive", "station"),
        ("drink", "station"),
        ("leave", "station"),
        ("arrive", "aisle"),
        ("leave", "aisle"),
        ("arrive", "window"),
    ]
    assert changes[3]["after"] == {"water": 0, "empty": 1, "refills": 1}
    assert changes[3]["witnesses"] == [HUY] and not v["trace"][0]["calls"]
    assert [(e["kind"], e["zone"]) for e in v["feed"] if e["source"] == HUY] == [
        ("leave_zone", "window"),
        ("enter_zone", "window"),
    ]
    assert not any(
        e["source"] == HUY and e["at"] >= 730 for e in await heard_by(client, v, MAI)
    )
    assert v["table"]["water"] == 1
    v = await submit(client, v, '"Anh Huy ơi, em đứng đây."')
    assert calls[-1]["visible_table"]["zone"] == "Bàn sát cửa"
    assert "Kệ nước" not in str(calls[-1]) and "rồi để ly lại" not in str(calls[-1])


ASK_TRIP = '"Anh Huy ơi, nãy anh đi đâu vậy?"'
ASK_SIGHTING = '"Chị Mai ơi, nãy anh Huy đi đâu vậy?"'


async def test_recent_trip_is_scoped_to_the_answering_resident(local):
    client, calls = local
    witnesses = []
    for drink in (True, False):
        spec = break_site(water=int(drink))
        site = spec.package.places[0]
        site.zones[1].stations = []
        site.zones[2].stations = [MAI]
        v = await begin(client, spec)
        v = await submit(client, v, GO_WINDOW + WAIT_LEAVE)
        v = await submit(client, v, WAIT_RETURN)
        v = await submit(client, v, ASK_TRIP)
        assert calls.decisions[-1]["recent_trip"] == ("drink" if drink else "no_drink")
        assert calls[-1]["task"] == "recent_trip"
        assert ("chưa uống được" in v["feed"][-1]["text"]) != drink
        assert "Kệ nước" not in str(calls[-1])
        assert v["trace"][0]["considered"][0]["recalled"]["channel"] == "experience"
        v = await submit(client, v, "*Tôi ra Lối giữa.*" + ASK_SIGHTING)
        assert v["trace"][-1]["considered"][0]["recalled"]["channel"] == "sighting"
        assert calls.decisions[-1]["recent_trip"] == "passing"
        assert "ảnh đi ngang" in v["feed"][-1]["text"]
        witnesses.append((calls.decisions[-1], calls[-1]))
    assert witnesses[0] == witnesses[1]
    assert "uống" not in str(witnesses) and "Kệ nước" not in str(witnesses)


async def test_recent_routine_cannot_verify_a_guess_or_force_disclosure(local):
    client, calls = local
    spec = break_site()
    v = await begin(client, spec)
    v = await submit(client, v, GO_WINDOW + ASK_TRIP)
    assert calls.decisions[-1]["recent_trip"] == "unclear"
    assert not v["trace"][-1]["memories"] and "uống" not in str(calls[-1])
    v = await submit(client, v, WAIT_LEAVE)
    v = await submit(client, v, WAIT_RETURN)
    calls.planned.extend(
        {"move": move, "reaction": "neutral", "memory": 0}
        for move in ("quiet", "decline", "clarify")
    )
    count = len(calls)
    v = await submit(client, v, ASK_TRIP)
    assert v["trace"][0]["decision"] == "silence" and len(calls) == count
    for _ in range(2):
        v = await submit(client, v, ASK_TRIP)
        assert not v["trace"][0]["memories"] and "uống" not in str(calls[-1])
    v = await submit(client, v, "*Tôi nghỉ 20 phút.*" + ASK_TRIP)
    assert calls.decisions[-1]["recent_trip"] == "unclear"
    assert "uống" not in str(calls[-1])
    v = await submit(client, v, '"Anh Huy ơi, mai anh đi đâu vậy?"')
    assert "recent_trip" not in calls.decisions[-1]


async def test_private_area_is_never_a_public_trip_report(local):
    client, calls = local
    spec = break_site(minute=735)
    spec.package.places[0].zones[-1].access = "staff"
    v = await begin(client, spec)
    v = await submit(client, v, GO_WINDOW + ASK_TRIP)
    assert calls.decisions[-1]["recent_trip"] == "unclear"
    assert "Kệ nước" not in str(calls[-1]) and "uống" not in str(calls[-1])


async def test_staff_do_not_know_if_the_last_glass_has_been_taken(local):
    client, _ = local
    routes = []
    for take in ("never", "before", "after"):
        v = await begin(client, break_site())
        v = await submit(client, v, "*Tôi tới Kệ nước.*")
        if take == "before":
            v = await submit(client, v, "*Tôi cầm ly nước lên.*")
        v = await submit(client, v, "*Tôi chờ 5 phút, nếu anh Huy tới đây thì dừng.*")
        assert v["elapsed"] == 732 and v["reason"] == "condition"
        assert v["residents"][2]["activity"] == "water_break"
        routes.append(v["trace"][0]["indoor"])
        if take == "after":
            v = await submit(client, v, "*Tôi cầm ly nước lên.*")
        taken = take != "never"
        v = await submit(client, v, "*Tôi chờ 1 phút.*")
        result = v["trace"][0]["indoor"][0]
        assert result["kind"] == ("empty" if taken else "drink")
        assert result["witnesses"] == ([HUY] if taken else [VY, HUY])
        assert v["table"]["empty"] == (0 if taken else 1)
        assert v["table"]["water"] == 0 and v["table"]["refills"] == 1
        assert v["glass"] == ("full" if taken else None)
        assert not any(e["kind"] == "no_drink" for e in v["feed"])
        assert any(e["kind"] == "drink" for e in v["feed"]) != taken
    assert routes[0] == routes[1] == routes[2]


async def test_in_transit_hearing_previous_and_next_zone_are_excluded(local):
    client, calls = local
    v = await begin(client, break_site(minute=729))
    v = await submit(client, v, "*Tôi tới Lối giữa.*")
    v = await submit(client, v, '"Anh Huy ơi, em thấy anh rồi."')
    assert v["reason"] == "out_of_range"
    v = await submit(client, v, "*Chờ 1 phút.*")
    v = await submit(client, v, '"Anh Huy ơi, em thấy anh rồi."')
    assert v["trace"][0]["bids"][0]["basis"] == "occupied" and not calls
    assert v["elapsed"] == 732 and v["residents"][2]["zone"] == "station"
    v = await submit(client, v, '"Mình đứng chờ ở đây."')
    assert v["elapsed"] == 733 and not calls
    heard = [e["text"] for e in await heard_by(client, v, HUY) if e["kind"] == "room"]
    assert heard == ["Anh Huy ơi, em thấy anh rồi."]
    v = await submit(client, v, "*Tôi chờ 5 phút, nếu anh Huy ra về thì dừng.*")
    assert v["elapsed"] == 738 and v["reason"] is None


def test_entrance_walk_shift_attendance_and_home_trip_survive_reload():
    from server.life.package import Zone
    from server.play import space

    spec = break_site(minute=466)
    spec.package.places[1].zones = [
        Zone(id="yard", name="Sân", links=["room"]),
        Zone(id="room", name="Phòng", stations=[HUY]),
    ]
    world = fresh(spec)
    for t, area, activity in [
        (467, None, "walk"),
        (468, None, "walk"),
        (480, "door", "walk"),
        (481, "aisle", "walk"),
        (482, "window", "work"),
        (900, None, "walk"),
        (901, "aisle", "walk"),
        (902, None, "walk"),
        (914, "yard", "walk"),
        (915, "room", "rest"),
    ]:
        world.advance(t - world.state["at"])
        world = World(spec, json.loads(json.dumps(world.snapshot())))
        assert (space.zone(world, HUY), world.residents[HUY]["activity"]) == (
            area,
            activity,
        )
    assert (
        world.residents[HUY]["cash"]
        == spec.package.people[2].cash
        + spec.package.people[2].wage
        - spec.package.meal_price
    )
    assert not world.journeys
    assert not any(row[2] == VY for row in world.queue)


def test_break_permissions_priority_competition_and_midnight():
    from server.play import space

    for access in ("closed", "staff"):
        spec = break_site(minute=729)
        site = spec.package.places[0]
        site.zones[-1].access = access
        world = fresh(spec)
        world.indoor_log.clear()
        world.advance(24)
        table = space.stock(world, "rice_shop", "station")
        if access == "closed":
            assert table == {"water": 1, "empty": 0, "refills": 1}
            assert all(e["kind"] == "unreachable" for e in world.indoor_log)
        else:
            assert table == {"water": 0, "empty": 1, "refills": 0}
            assert [e["actor"] for e in world.indoor_log if e["kind"] == "drink"] == [
                HUY,
                "resident_04",
            ]
        world.advance(1440)
        assert space.stock(world, "rice_shop", "station") == table
        assert all(e["actor"] != VY for e in world.indoor_log)
        assert not world.journeys
    spec = break_site(minute=729, actor=HUY)
    world = fresh(spec)
    world.advance(6)
    assert (
        not world.journeys and space.stock(world, "rice_shop", "station")["water"] == 1
    )
    assert world.me["activity"] == "rest"


async def test_staff_defer_break_during_active_call(local):
    client, _ = local
    v = await begin(client, break_site(minute=729))
    v = await submit(client, v, "*Tôi gọi điện cho anh Huy.*")
    assert v["reason"] == "unanswered" and not v["phone_call"]
    v = await begin(client, break_site(minute=728))
    v = await submit(client, v, "*Tôi gọi điện cho anh Huy.*")
    assert v["phone_call"]["phase"] == "connected"
    v = await submit(client, v, "*Chờ 1 phút.*")
    assert v["elapsed"] == 730 and v["phone_call"]
    assert v["trace"][0]["indoor"][0]["kind"] == "defer"
    v = await submit(client, v, HANG_UP + GO_WINDOW + WAIT_LEAVE)
    assert v["elapsed"] == 735 and v["reason"] == "condition"
    assert v["residents"][2]["next_zone"] == "aisle"


async def test_site_graph_controls_presence_paths_and_voice(local):
    client, calls = local
    v = await begin(client, interior())
    assert v["table"]["water"] == 0 and v["water"]["rice_shop"] == 4
    assert v["paths"] == {"door": [], "aisle": ["aisle"], "window": ["aisle", "window"]}
    assert [p["zone"] for p in v["residents"][:3]] == ["store", "door", "window"]
    v = await submit(client, v, DRINK)
    assert v["reason"] == "no_water" and not v["glass"]
    v = await submit(client, v, '*Tôi vào Kho riêng.* "Câu chưa nói."')
    assert v["reason"] == "zone_restricted" and not v["revision"] and not calls
    v = await submit(client, v, '"Anh Huy ơi, em đứng đây."')
    assert v["reason"] == "out_of_range" and not calls
    v = await submit(client, v, GO_WINDOW + ' "Anh Huy ơi, em đứng đây."')
    assert v["trace"][0]["route"]["zones"] == ["door", "aisle", "window"]
    assert v["elapsed"] == 728 and v["residents"][1]["zone"] == "window"
    assert calls[-1]["audience"] == ["Vy"]
    assert calls[-1]["visible_table"]["water_glasses"] == 1
    assert calls[-1]["visible_table"]["zone"] == "Bàn sát cửa"
    assert "Hộp thư" not in str(calls[-1]) and "Kho riêng" not in str(calls[-1])
    assert all("em đứng đây" not in e["text"] for e in await heard_by(client, v, MAI))
    v = await submit(client, v, DIAL + ' "Chị nghe rõ hông?"')
    assert calls[-1]["visible_table"]["zone"] == "Kho riêng"
    assert not calls[-1]["visible_listener"]
    assert HUY not in v["trace"][-1]["hearing"][-1]["nearby"]
    v = await submit(client, v, SPEAKER + '"Chị nghe em nói không?"')
    assert HUY in v["trace"][-1]["hearing"][-1]["playback"]
    v = await submit(client, v, HANG_UP + "*Tôi đi đến Chợ đầu hẻm.*")
    assert v["trace"][-1]["route"]["zones"] == ["window", "aisle", "door"]
    assert v["elapsed"] == 742 and v["residents"][1]["zone"] is None
    v = await submit(client, v, "*Tôi về Quán cơm.*")
    assert v["residents"][1]["zone"] == "door" and v["table"]["water"] == 0


async def test_table_moves_conserve_real_items_and_control_inspection(local):
    client, calls = local
    v = await begin(client, interior())
    v = await submit(client, v, GO_WINDOW + ' "Anh Huy ơi, trên bàn còn mấy ly nước?"')
    assert v["trace"][-1]["considered"][0]["resolution"] == "table"
    assert "1 ly nước" in v["feed"][-1]["text"]
    v = await submit(client, v, DRINK + " *Tôi đặt ly xuống.*")
    assert v["table"]["empty"] == 1 and v["table"]["water"] == 0
    v = await submit(client, v, "*Tôi cầm ly rỗng.* *Tôi rót thêm nước vào ly.*")
    assert v["glass"] == "full" and v["table"]["empty"] == v["table"]["refills"] == 0
    v = await submit(client, v, '*Tôi uống nước.* *Tôi rót nước vào ly.* "Chưa nói."')
    assert (
        v["reason"] == "no_pitcher"
        and v["glass"] == "empty"
        and len(v["remaining"]) == 2
    )
    v = await submit(client, v, GO_BACK + "*Tôi đặt ly xuống.*")
    assert v["table"]["empty"] == 1 and v["water"]["rice_shop"] == 3
    v = await submit(client, v, GO_WINDOW + "*Tôi cầm đèn bàn lên.*")
    assert v["reason"] == "fixed_object" and not v["table"]["held"]
    for wording in ("*Tôi xem thực đơn.*", "*Tôi xem kỹ thực đơn.*"):
        v = await submit(client, v, wording)
        assert "canh chua" in v["feed"][-1]["text"]
    assert "canh chua" not in str(await heard_by(client, v, HUY))
    v = await submit(client, v, "*Tôi cầm thực đơn lên.*")
    assert v["table"]["held"]["id"] == "menu" and len(v["table"]["objects"]) == 1
    v = await submit(client, v, "*Tôi đi đến Chợ đầu hẻm.*")
    assert v["reason"] == "hands"
    v = await submit(client, v, GO_BACK + "*Tôi đặt thực đơn lên bàn.*")
    assert v["table"]["objects"][0]["id"] == "menu"
    v = await submit(client, v, GO_WINDOW + "*Tôi cầm thực đơn.*")
    assert v["reason"] == "object_missing" and not v["table"]["held"]
    v = await submit(client, v, "“Anh Huy ơi, trên bàn còn ly nước nào không?”")
    assert "hết nước" in v["feed"][-1]["text"]
    assert calls.decisions[-1]["table_now"] == {"full": 0, "empty": 0, "refills": 0}


async def test_departure_condition_only_triggers_in_same_zone(local):
    client, _ = local
    wait = "*Tôi chờ 5 phút, nếu anh Huy rời đi thì dừng.*"
    for near in (False, True):
        v = await begin(client, interior(minute=896))
        if near:
            v = await submit(client, v, GO_WINDOW)
        v = await submit(client, v, wait)
        assert v["reason"] == ("condition" if near else None)
        assert v["elapsed"] == (900 if near else 901)
        assert (
            any(e["kind"] == "depart" and e["source"] == HUY for e in v["feed"]) == near
        )


async def test_layout_compilation_rejects_invalid_data_and_enforces_priorities(local):
    client, _ = local
    for mutation in (
        {"id": "door"},
        {"links": ["ghost"]},
        {"name": "Cửa quán"},
        {"stations": ["ghost"]},
        {"stations": [HUY]},
    ):
        request = interior().model_dump(mode="json")
        request["package"]["places"][0]["zones"][1].update(mutation)
        assert (await client.post("/api/play", json=request)).status_code == 422
    for restricted in ("staff", "home", "listed", "closed"):
        spec = interior()
        room = spec.package.places[0].zones[1]
        room.access = restricted
        room.allowed = [VY, MAI]
        v = await begin(client, spec)
        access = restricted in ("listed", "staff")
        assert ("store" in v["paths"]) == access
        assert v["residents"][0]["zone"] == ("store" if access else "door")
        assert v["paths"]["window"] == (
            ["store", "window"] if access else ["aisle", "window"]
        )
    v = await begin(client, interior(actor=MAI))
    assert v["paths"]["window"] == ["store", "window"]


async def test_whispered_request_drives_separate_visible_refill(local):
    client, calls = local
    spec = interior()
    spec.package.places[0].zones[-1].stations.append("resident_04")
    v = await begin(client, spec)
    v = await submit(client, v, GO_WINDOW + DRINK + "*Tôi đặt ly xuống.*")
    prompt = '"Anh Huy ơi, rót giùm em ly nước nha?"'
    calls.planned.append({"move": "quiet", "reaction": "neutral", "memory": 0})
    quiet = await submit(client, v, prompt, channel="whisper", target=HUY)
    assert quiet["table"] == v["table"] and quiet["trace"][0]["decision"] == "silence"
    calls.planned.append({"move": "refill", "reaction": "neutral", "memory": 0})
    done = await submit(client, quiet, prompt, channel="whisper", target=HUY)
    assert calls.decisions[-1]["can_refill"] and not calls
    assert (
        done["table"]["water"] == 1
        and done["table"]["empty"] == done["table"]["refills"] == 0
    )
    assert done["glass"] is None and done["trace"][0]["decision"] == "action"
    assert done["trace"][0]["audience"] == sorted((VY, HUY))
    assert "resident_04" in done["trace"][0]["surface"]["witnesses"]
    seen = await heard_by(client, done, "resident_04")
    assert "giùm em" not in str(seen)
    assert [(e["source"], e["target"]) for e in seen if e["kind"] == "refill"] == [
        (HUY, None)
    ]
    assert not any(e["kind"] == "refill" for e in await heard_by(client, done, MAI))
    calls.planned.extend([{"move": "refill", "reaction": "neutral", "memory": 0}] * 2)
    invalid = await submit(client, done, prompt, channel="whisper", target=HUY)
    assert not calls.decisions[-1]["can_refill"]
    assert invalid["reason"] == "decision_invalid" and invalid["table"] == done["table"]


async def test_requests_need_reachable_supplies_and_an_explicit_choice(local):
    from server.play.cognition import request_for

    client, calls = local
    v = await begin(client, interior())
    v = await submit(client, v, GO_WINDOW + DRINK)
    ask = '"Anh Huy ơi, rót nước giùm em với."'
    v = await submit(client, v, ask)
    assert not calls.decisions[-1]["can_refill"] and v["glass"] == "empty"
    assert not v["table"]["empty"]
    v = await submit(client, v, "*Tôi đặt ly xuống.*")
    for other in (
        '"Anh Huy ơi, đừng rót nước giùm em."',
        '"Anh Huy ơi, bữa trước anh rót nước giùm em."',
    ):
        v = await submit(client, v, other)
        assert "can_refill" not in calls.decisions[-1]
    v = await submit(client, v, ask, channel="message", target=HUY)
    assert "can_refill" not in calls.decisions[-1] and v["table"]["empty"] == 1
    assert (
        "refill"
        not in request_for("fixture", calls.decisions[-1]).questions["move"].criteria
    )
    calls.planned.append({"move": "decline", "reaction": "neutral", "memory": 0})
    v = await submit(client, v, ask)
    assert v["table"]["empty"] == 1 and v["table"]["refills"] == 1
    assert calls.decisions[-1]["can_refill"]
    assert (
        "refill"
        in request_for("fixture", calls.decisions[-1]).questions["move"].criteria
    )


async def test_own_world_address_claim_and_privacy(local):
    client, calls = local
    observed = []
    for detail in ("bí mật thứ nhất", "bí mật thứ hai"):
        v = await begin(client)
        v = await submit(
            client,
            v,
            '*Tôi nghĩ thầm "không muốn kể".* *Tôi soạn nháp cho chị Mai.* "'
            + detail
            + '"',
        )
        assert not calls and v["draft"] == detail
        v = await submit(client, v, "*Tôi gửi bản nháp.*")
        assert calls[-1]["heard"] == detail
        assert calls[-1]["address"] == {"self_term": "chị", "address_term": "em"}
        assert "Sổ riêng" not in str(calls[-1])
        assert not v["draft"]
        v = await submit(
            client, v, '"Chị Mai ơi, hôm qua chị hứa cho em mượn năm triệu."'
        )
        assert not calls[-1]["observations"]
        assert all(p["cash"] == 85000 for p in v["residents"])
        v = await submit(client, v, '"Anh Huy ơi, chị Mai đi đâu vậy?"')
        assert calls[-1]["resident"] == "Huy"
        assert calls[-1]["address"]["self_term"] == "anh"
        assert detail not in str(calls[-1])
        observed.append(calls[-1])
        seen = (await client.get(path(v) + "/memories/" + HUY)).json()
        assert not any(detail in e["text"] for e in seen)
        v = await submit(
            client, v, '"Chị còn nhớ hông?"', channel="message", target=MAI
        )
        assert detail in str(calls[-1]["observations"])
        calls.clear()
    assert observed[0] == observed[1]


async def test_blocked_tail_buying_resume_and_ownership(local):
    client, calls = local
    v = await begin(client)
    out = await submit(
        client,
        v,
        '*Tôi mời chị Mai ăn cơm.* *Tôi đi đến Chợ đầu hẻm.* "Chị Mai ơi, đi chưa?" *Tôi chờ 5 phút.*',
    )
    assert not calls
    assert out["reason"] == "out_of_range" and len(out["remaining"]) == 2
    assert out["revision"] == 2 and out["elapsed"] == 734
    assert out["meals"]["rice_shop"] == 1
    assert out["residents"][0]["relationship"]["trust"] == 61
    assert out["residents"][1]["cash"] == 60000
    stale = {"id": str(uuid4()), "expected_revision": 0, "text": '"Nghe hông?"'}
    assert (await client.post(path(v) + "/commands", json=stale)).status_code == 409
    assert (
        await client.post(path(v) + "/commands", json={**stale, "actor": HUY})
    ).status_code == 422
    out = await submit(client, out, "*Tôi chờ 24 giờ.*")
    assert out["elapsed"] == 2174
    assert out["residents"][1]["place"] == "market"
    client.cookies.clear()
    await client.get("/api/profiles")
    assert (await client.get(path(v))).status_code == 404
    assert (await client.get(path(v) + "/memories/" + MAI)).status_code == 404
    assert (await client.get("/api/play")).json() == []


async def test_delayed_attention_and_no_automatic_player_work(local):
    client, calls = local
    v = await begin(client, setup(minute=360))
    v = await submit(client, v, '"Mai dậy chưa?"', channel="message", target=MAI)
    assert not calls and v["feed"][-1]["kind"] == "sent"
    assert (await client.get(path(v) + "/memories/" + MAI)).json() == []
    v = await submit(client, v, "*Tôi chờ 31 phút.*")
    assert calls[-1]["heard"] == "Mai dậy chưa?"
    assert not any(e["kind"] == "read" for e in v["feed"])
    v = await submit(client, v, "*Tôi nghỉ 150 phút.* *Tôi làm việc hết ca.*")
    assert v["elapsed"] == 1080 and v["residents"][1]["cash"] > 85000
    later = await submit(client, v, "*Tôi làm việc hết ca.*")
    assert later["reason"] == "shift" and later["revision"] == v["revision"]


async def test_differentiate_silence_and_outage(local):
    client, calls = local
    v = await begin(client)
    for words, outcome in (
        ("im lặng", "silence"),
        ("lỗi mạng", "failure"),
        ("lỗi lời", "failure"),
    ):
        v = await submit(client, v, '"' + words + '"', target=MAI)
        assert v["trace"][0]["decision"] == outcome
        assert v["feed"][-1]["source"] == VY
        assert "Đồng ý" not in str(v)
    assert len(calls) == 4
    v = await submit(client, v, '"Cô Sáu ơi, con về rồi."')
    assert v["reason"] == "out_of_range"
    v = await submit(client, v, '*Tôi về Dãy trọ.* "Cô Sáu ơi, con về rồi."')
    assert v["trace"][-1]["speaker"] == SAU
    assert calls[-1]["address"] == {"self_term": "cô", "address_term": "con"}


async def test_pending_message_survives_wake_at_end_of_turn_and_reload(local):
    client, calls = local
    v = await begin(client, setup(minute=389))
    v = await submit(client, v, '"Chị ngủ ngon không?"', channel="message", target=MAI)
    assert v["elapsed"] == 390 and not calls.decisions
    v = await submit(client, v, '*Tôi soạn nháp cho anh Huy.* "Em tới rồi."')
    assert not calls.decisions
    v = await submit(client, v, "*Tôi chờ 1 phút.*")
    assert len(calls) == 1 and calls[0]["heard"] == "Chị ngủ ngon không?"
    assert v["feed"][-1]["source"] == MAI and v["feed"][-1]["kind"] == "message"
    v = await submit(client, v, "*Tôi chờ 1 phút.*")
    assert len(calls.decisions) == 1 and not any(e["kind"] == "read" for e in v["feed"])


async def test_simultaneous_readers_keep_separate_pending_decisions(local):
    client, calls = local
    v = await begin(client, setup(minute=360))
    for target, words in [(MAI, "Chị ơi"), (MAI, "Chị dậy chưa?"), (HUY, "Anh ơi")]:
        v = await submit(client, v, f'"{words}"', channel="message", target=target)
    assert not calls
    for minutes in (28, 1, 1):
        v = await submit(client, v, f"*Tôi chờ {minutes} phút.*")
    assert [(p["resident"], p["heard"]) for p in calls] == [
        ("Mai", "Chị dậy chưa?"),
        ("Huy", "Anh ơi"),
    ]
    assert "Chị dậy chưa?" not in str(calls[-1])


async def test_water_requires_a_real_glass_and_condition_requires_perception(local):
    client, calls = local
    v = await begin(client, setup(minute=898))
    blocked = await submit(
        client, v, '*Tôi cầm ly nước trên bàn lên uống.* "Ngon ghê!"'
    )
    assert blocked["reason"] == "no_water" and blocked["revision"] == 0
    wait = '*Tôi chờ 20 phút, nếu anh Huy rời đi thì dừng.* "Chào anh."'
    stop = await submit(client, blocked, wait)
    assert stop["elapsed"] == 900 and stop["reason"] == "condition"
    assert stop["remaining"] == ["Chào anh."] and not calls
    away = await begin(client, setup(minute=898).model_copy(update={"place": "market"}))
    later = await submit(client, away, wait)
    assert later["reason"] is None and later["elapsed"] == 919
    spec = setup().model_copy(update={"water": {"rice_shop": 1}})
    v = await begin(client, spec)
    v = await submit(
        client,
        v,
        '*Tôi cầm ly nước trên bàn lên uống.* "Chị Mai ơi, có nước nữa không?"',
    )
    assert v["glass"] == "empty" and not v["water"]["rice_shop"]
    assert calls[-1]["visible_listener"]["hands"] == "Cầm ly rỗng"
    v = await submit(
        client, v, '*Tôi đặt ly xuống.* *Tôi mỉm cười.* "Chị Mai ơi, em về nha."'
    )
    assert not v["glass"] and v["residents"][1]["expression"] == "Mỉm cười"


async def test_late_opening_and_idle_conversation(local):
    client, calls = local
    from server.life.package import GateDelay

    spec = setup(minute=470).model_copy(update={"place": "rooms"})
    spec.package.gate = GateDelay(site="rice_shop", day=1, opens=500, relay="off")
    v = await begin(client, spec)
    v = await submit(client, v, '*Tôi đi đến Quán cơm.* "Chào cả nhà!"')
    assert v["reason"] == "closed" and v["elapsed"] == 482
    assert v["residents"][1]["place"] is None and not calls
    v = await submit(client, v, "*Tôi chờ 20 phút.* *Tôi vào Quán cơm.*")
    assert v["residents"][1]["place"] == "rice_shop"
    other = await begin(client, setup(actor=SAU))
    out = await submit(client, other, "*Tôi chờ 10 phút.*")
    assert out["trace"][0]["listener"] != SAU
    assert calls[-1]["intent"] == "open"


@pytest.mark.parametrize(
    ("question", "second_writer"),
    [
        ('"Chị Mai ơi, thu hồi phiên."', False),
        ('"Mọi người ơi, mỗi người tính làm gì sau khi thu hồi phiên?"', True),
    ],
)
async def test_revoked_owner_cannot_write_model_result(local, question, second_writer):
    client, calls = local
    v = await begin(client)
    if second_writer:
        calls.discussion_lines = ["Chắc về nhà."]
    cmd = {
        "id": str(uuid4()),
        "expected_revision": 0,
        "text": question,
    }
    response = await client.post(path(v) + "/commands", json=cmd)
    assert response.status_code == 401 and len(calls) == (2 if second_writer else 1)
    engine = create_engine(database_url(test=True))
    with engine.connect() as conn:
        assert (
            conn.scalar(
                text(
                    "SELECT count(*) FROM play_memories WHERE session_id=:id AND revision>0"
                ),
                {"id": v["id"]},
            )
            == 0
        )
        assert (
            conn.scalar(
                text("SELECT revision FROM play_sessions WHERE id=:id"), {"id": v["id"]}
            )
            == 0
        )
        assert (
            conn.scalar(
                text("SELECT status FROM play_commands WHERE id=:id"), {"id": cmd["id"]}
            )
            == "interrupted"
        )
    engine.dispose()


def decision(move="reply", reaction="neutral", memory=0):
    return {"move": move, "reaction": reaction, "memory": memory}


async def test_residents_can_yield_without_publishing_or_losing_a_turn(local):
    client, calls = local
    v = await begin(client)
    calls.planned = [decision("quiet"), decision()]
    v = await submit(client, v, '"Có ai rảnh chút hông?"')
    trace = v["trace"][0]
    assert [c["stage"] for c in trace["calls"]] == ["decision", "decision", "writer"]
    assert [x["speaker"] for x in trace["considered"]] == [MAI, HUY]
    assert len(calls) == 1 and calls[0]["resident"] == "Huy"
    calls.planned = [decision("quiet")]
    v = await submit(client, v, '"Chị Mai ơi, nghe em nói thôi nha."')
    assert len(calls) == 1 and v["trace"][0]["decision"] == "silence"
    assert v["feed"][-1]["source"] == VY
    calls.planned = [decision(memory=16), decision("publish")]
    v = await submit(client, v, '"Chị Mai ơi, đi chưa?"')
    assert v["reason"] == "decision_invalid" and len(calls) == 1
    assert [c["issue"] for c in v["trace"][0]["calls"]] == [
        "missing_episode",
        "invalid_format",
    ]


async def test_authorized_memories_and_actor_only_boundaries(local):
    client, calls = local
    visible = []
    for name in ("tấm bảng gỗ", "lá chuối"):
        spec = setup()
        spec.memories = [
            PlayMemory(
                owner=MAI, contact=VY, days_ago=30, text="Hôm mưa chỉ có " + name
            ),
            PlayMemory(owner=MAI, contact=HUY, days_ago=4, text="Bí mật riêng của Huy"),
            PlayMemory(owner=HUY, contact=VY, days_ago=2, text="Tin của Huy"),
        ]
        spec.boundaries = {MAI: "Giữ kín việc sửa xe", HUY: "Không bàn chuyện ở nhà"}
        v = await begin(client, spec)
        v = await submit(client, v, '"Chị Mai ơi, bữa đó mình lấy gì che đầu?"')
        assert calls.decisions[-1]["episodes"] == []
        assert not calls[-1]["observations"] and "sửa xe" not in str(calls[-1])
        assert calls[-1]["unverified"] and calls[-1]["move"] == "clarify"
        assert validate("Nhớ chứ, hôm đó sao quên được?", calls[-1]) is None
        assert "sửa xe" in str(calls.decisions[-1])
        visible.append((calls.decisions[-1], calls[-1]))
        calls.planned = [decision(memory=3)]
        v = await submit(
            client, v, '"Bữa mắc mưa ấy chị."', target=MAI, channel="whisper"
        )
        assert name in calls[-1]["recalled"]["text"]
        assert name not in str(v["trace"])
        assert "Bí mật riêng" not in str(calls.decisions[-1])
        assert "Tin của Huy" not in str(calls.decisions[-1])
        assert v["trace"][0]["considered"][0]["recalled"]["minute"] == -30 * 1440
    assert visible[0] == visible[1]


async def test_pressure_has_bounded_directional_effects_and_a_cooldown(local):
    client, calls = local
    v = await begin(client)
    for move in ("decline", "quiet"):
        calls.planned = [decision(reaction="pressure")]
        v = await submit(
            client, v, '"Chị Mai ơi, đưa em xem ngay, không được từ chối!"'
        )
        assert v["trace"][0]["considered"][0]["move"] == move
        assert v["residents"][0]["disposition"] == "guarded"
        assert v["residents"][0]["relationship"]["friction"] == 4
        assert v["residents"][0]["relationship"]["trust"] == 60
        assert v["residents"][2]["relationship"]["friction"] == 0
    assert len(calls) == 1 and calls[0]["move"] == "decline"
    assert "đưa em xem" in calls[0]["heard"] and "boundary" not in calls[0]
    assert validate("Được rồi, cứ xem đi, đừng kể ai.", calls[0]) is None
    v = await submit(client, v, "*Tôi nghỉ 120 phút.*")
    assert v["residents"][0]["disposition"] == "neutral"
    calls.planned = [decision(reaction="repair")]
    v = await submit(client, v, '"Chị Mai ơi, hồi nãy em quá lời. Em xin lỗi chị."')
    assert v["residents"][0]["relationship"]["friction"] == 3
    assert v["residents"][0]["relationship"]["attraction"] is None


async def test_explicit_decision_route_does_not_switch_providers(local, monkeypatch):
    from server.decisions import validate_response

    client, calls = local
    v = await begin(client)
    monkeypatch.setenv("WORLDSIM_PLAY_DECISION_MODEL", "offline-test")
    monkeypatch.setenv("WORLDSIM_ENABLE_HOSTED", "0")
    v = await submit(client, v, '"Chị Mai ơi, xong chưa?"')
    assert v["reason"] == "decision_unavailable" and not calls and not calls.decisions

    async def offline(request):
        assert request.model == "offline-test"
        assert "recall_0" in request.questions
        assert "Sổ riêng" not in str(request.state)
        replies = {"move": "reply", "reaction": "neutral", "recall_0": "e1"}
        return validate_response(
            request,
            {
                "answers": {
                    k: {"type": "choice", "choice": a} for k, a in replies.items()
                },
                "usage": {"input_tokens": 85},
            },
        )

    monkeypatch.setattr("server.play.cognition.decide", offline)
    v = await submit(client, v, '"Chị Mai ơi, nhớ câu em vừa nói không?"')
    assert v["status"] == "done"
    assert v["trace"][0]["calls"][0]["input_tokens"] == 85
    assert not calls.decisions and calls[-1]["recalled"]["text"].endswith("xong chưa?")


async def test_interpreter_binds_named_actor_and_preserves_blocked_suffix(local):
    client, calls = local
    v = await begin(client)
    calls.plans = [["stand", "face"], ["sit", "face"]]
    v = await submit(
        client,
        v,
        '*Tôi từ từ đứng dậy rồi ngoảnh mặt nhìn về phía anh Huy.* "Trưa nay bán sao rồi anh?"',
    )
    assert len(calls.interpretations) == 1
    assert calls.interpretations[0]["fragments"][1]["labels"] == ["face", "unknown"]
    assert "Trưa nay" not in str(calls.interpretations[0])
    assert v["trace"][0]["calls"][0]["stage"] == "interpreter"
    assert calls[-1]["resident"] == "Huy"
    assert calls[-1]["visible_listener"]["gaze"] == "Huy"
    assert calls[-1]["visible_listener"]["posture"] == "Đứng"
    assert v["residents"][1]["gaze"] == "Huy"
    v = await submit(
        client,
        v,
        '*Tôi từ từ ngồi xuống rồi ngoảnh mặt nhìn về phía cô Sáu.* "Bữa nay bán được không cô?"',
    )
    assert v["revision"] == 4 and v["reason"] == "out_of_range"
    assert len(v["remaining"]) == 2 and len(calls) == 1
    assert v["residents"][1]["posture"] == "Ngồi"
    assert len(calls.interpretations) == 2


async def test_no_invented_effects_from_interpreter(local):
    client, calls = local
    v = await begin(client)
    calls.plans = [["work"]]
    v = await submit(client, v, '*Tôi chầm chậm đứng dậy.* "Nói được rồi."')
    assert not calls and v["revision"] == 0 and v["reason"] == "interpretation_failed"
    assert v["trace"][0]["calls"][0]["result"] == "invalid"
    for words in (
        "*Tôi không đứng dậy.*",
        "*Tôi nhờ Huy ngồi xuống.*",
        "*Tôi vẫy tay nếu Mai quay lại.*",
        "*Tôi nhấp một ly rượu.*",
    ):
        v = await submit(client, v, words)
        assert v["revision"] == 0 and v["reason"] == "unsupported"
    assert len(calls.interpretations) == 1


async def test_unrecognized_fragment_retains_rest_of_intention(local):
    client, calls = local
    v = await begin(client)
    calls.plans = [["stand", "unknown", "sit"]]
    v = await submit(
        client,
        v,
        '*Tôi từ từ đứng dậy rồi bay lên trời rồi ngồi xuống.* "Xong rồi."',
    )
    assert v["reason"] == "unsupported" and v["residents"][1]["posture"] == "Đứng"
    assert v["remaining"] == ["bay lên trời", "ngồi xuống.", "Xong rồi."]
    assert not calls.decisions


def house(**kwargs):
    kwargs.setdefault("friendship_rule", FriendshipRule(closeness=44, days_together=2))
    return setup(minute=1200).model_copy(update={"place": "rooms", **kwargs})


def link(v, a, b):
    person = next(r for r in v["residents"] if r["id"] == a)
    return next(t for t in person["connections"] if t["target"] == b)


VISIT = "*Tôi rủ anh Huy ngồi chơi một lát.*"
TOMORROW = "*Tôi nghỉ 1430 phút.*"


async def test_two_sided_friendship_preserves_agency_roles_and_privacy(local):
    client, calls = local
    v = await begin(client, house())
    v = await submit(client, v, VISIT)
    assert v["elapsed"] == 1210 and link(v, HUY, VY)["friendship"] == "none"
    assert link(v, HUY, VY)["closeness"] == 42
    assert link(v, VY, HUY)["closeness"] == 40
    v = await submit(client, v, VISIT)
    assert v["elapsed"] == 1210 and link(v, HUY, VY)["days_together"] == 1
    v = await submit(client, v, TOMORROW + " " + VISIT)
    assert link(v, HUY, VY)["friendship"] == "offered"
    assert link(v, VY, HUY)["initiator"] == HUY
    assert v["trace"][-1]["calls"] == [] and not calls.decisions
    # No quote or intervening thought is a decision by the participant.
    v = await submit(client, v, '*Tôi nghĩ thầm "Ừ".*')
    assert link(v, VY, HUY)["friendship"] == "offered"
    v = await submit(client, v, "*Tôi nhận lời làm bạn với anh Huy.*")
    for a, b in ((VY, HUY), (HUY, VY)):
        tie = link(v, a, b)
        assert tie["kind"] == "colleague" and tie["friendship"] == "accepted"
        assert tie["attraction"] is None
    assert not any(
        e["kind"] == "friendship"
        for e in (await client.get(path(v) + "/memories/" + MAI)).json()
    )
    v = await submit(client, v, '"Anh Huy ơi, ăn gì chưa?"')
    assert "friendship" not in calls[-1]["relationship"]
    v = await submit(client, v, '"Anh rảnh hông?"', target=HUY, channel="whisper")
    assert calls[-1]["relationship"]["friendship"] == "accepted"
    assert calls.decisions[-1]["relationship"]["initiated_by"] == "self"
    assert "growth" not in str(calls[-1])
    v = await submit(client, v, "*Tôi dừng tình bạn với Huy.*")
    assert link(v, HUY, VY)["friendship"] == "ended"
    v = await submit(client, v, "*Tôi nhận lời làm bạn với Huy.*")
    assert v["reason"] == "no_invite"


async def test_personal_refusal_no_new_attempt_without_initiative(local):
    client, calls = local
    v = await begin(client, house())
    v = await submit(client, v, VISIT + " " + TOMORROW + " " + VISIT)
    v = await submit(client, v, "*Tôi từ chối lời kết bạn của anh Huy.*")
    assert link(v, HUY, VY)["closeness"] == 41 and link(v, VY, HUY)["closeness"] == 40
    v = await submit(client, v, "*Tôi ngỏ ý làm bạn với Huy.*")
    assert v["reason"] == "give_space"
    v = await submit(client, v, (TOMORROW + " " + VISIT + " ") * 4)
    assert (
        link(v, HUY, VY)["friendship"] == "declined"
        and link(v, HUY, VY)["closeness"] >= 44
    )
    v = await submit(client, v, "*Tôi ngỏ ý làm bạn với Huy.*")
    assert (
        link(v, HUY, VY)["friendship"] == "accepted"
        and link(v, HUY, VY)["initiator"] == VY
    )
    assert not calls.decisions


async def test_personal_boundary_and_creator_thresholds_are_binding(local):
    from server.play.contracts import Temperament

    client, calls = local
    spec = house(
        private_circle=[HUY],
        friendship_rule=FriendshipRule(closeness=40, days_together=1),
    )
    v = await begin(client, spec)
    v = await submit(client, v, VISIT)
    assert link(v, HUY, VY)["friendship"] == "none"
    v = await submit(client, v, "*Tôi ngỏ ý làm bạn với Huy.*")
    assert link(v, HUY, VY)["friendship"] == "declined"
    assert v["trace"][0]["social"][-1]["actor"] == HUY
    assert not calls
    v = await begin(
        client,
        house(
            friendship_rule=spec.friendship_rule,
            temperaments={HUY: Temperament(initiative=30)},
        ),
    )
    v = await submit(client, v, VISIT)
    assert link(v, HUY, VY)["friendship"] == "none"
    v = await submit(client, v, "*Tôi ngỏ ý làm bạn với Huy.*")
    assert link(v, HUY, VY)["friendship"] == "accepted"
    v = await begin(client, house(friendship_rule=spec.friendship_rule))
    v = await submit(client, v, VISIT)
    assert link(v, HUY, VY)["friendship"] == "offered"
    away = await submit(
        client, v, "*Tôi đi đến Quán cơm.* *Tôi nhận lời làm bạn với Huy.*"
    )
    assert (
        away["reason"] == "out_of_range"
        and link(away, HUY, VY)["friendship"] == "offered"
    )
    for patch in (
        {"temperaments": {"ghost": {}}},
        {"private_circle": ["ghost"]},
        {"friendship_rule": {"days_together": 0}},
        {"temperaments": {MAI: {"focus": 101}}},
    ):
        request = {**setup().model_dump(mode="json"), **patch}
        assert (await client.post("/api/play", json=request)).status_code == 422


def test_autonomous_network_daily_changes_and_resume():
    from copy import deepcopy

    spec = house()
    world = fresh(spec)
    other = World(spec, deepcopy(world.snapshot()))
    # Resume exactly inside an autonomous ten-minute conversation.
    other.advance(35)
    assert any(r["activity"] == "visit" for r in other.residents.values())
    other = World(spec, json.loads(json.dumps(other.snapshot())))
    other.advance(1440 - 35)
    world.advance(1440)
    assert world.snapshot() == other.snapshot()
    assert all(
        not p["growth"]["history"][0]["changes"]
        for a, p in world.residents.items()
        if a != VY
    )
    for _ in range(9):
        world.advance(1440)
        other = World(spec, json.loads(json.dumps(other.snapshot())))
        other.advance(1440)
        assert world.snapshot() == other.snapshot()
    assert all(VY not in key for key in world.state["friendships"])
    assert any(v["status"] == "accepted" for v in world.state["friendships"].values())
    assert "growth" not in world.me
    assert world.residents[HUY]["growth"]["traits"]["focus"] > 50
    assert len(world.residents[HUY]["growth"]["history"]) == 7
    assert any(e["kind"] == "development" for e in world.social_log)


def test_day_carry_caps_and_personal_decisions():
    from server.play.contracts import Temperament
    from server.play.development import experience, finish_day

    spec = house(temperaments={HUY: Temperament(generosity=1, focus=20)})
    w = fresh(spec)
    assert not w.willing_to_share(HUY, MAI)
    r = w.residents[HUY]
    r.update(energy=35, hunger=40)
    assert w.evening_plan(HUY) == ("rest", "fatigue")
    g = r["growth"]
    g["today"] = []
    for _ in range(90):
        experience(w, HUY, "pressure")
        experience(w, HUY, "pressure")
        experience(w, HUY, "practice")
        assert g["today"] == ["pressure", "practice"]
        finish_day(w)
        w.day += 1
    assert g["traits"]["patience"] == 32 and g["traits"]["focus"] == 38
    assert w.evening_plan(HUY) == ("craft", "goal")
    assert g["traits"]["initiative"] == 32


def test_failed_bid_needs_recovery_and_a_new_meeting():
    from server.play import relationships as social

    spec = house(private_circle=[MAI])
    world = fresh(spec)
    tie = world.residents[HUY]["ties"][MAI]
    tie.update(closeness=44, days_together=2)
    social.consider(world, HUY, MAI)
    assert social.bond(world, HUY, MAI)["status"] == "declined"
    assert tie["closeness"] == 41
    tie["closeness"] = 44
    social.consider(world, HUY, MAI)
    assert len([e for e in world.social_log if e["kind"] == "offered"]) == 1
    world.day += 3
    world.state["at"] += 3 * 1440
    tie["closeness"] = 43
    social.consider(world, HUY, MAI)
    assert len([e for e in world.social_log if e["kind"] == "offered"]) == 1
    social.contact(world, HUY, MAI, "company")
    social.consider(world, HUY, MAI)
    assert len([e for e in world.social_log if e["kind"] == "offered"]) == 2


def test_default_month_keeps_the_participant_out_of_background_friendships():
    spec = house(friendship_rule=FriendshipRule())
    w = fresh(spec)
    for day in range(1, 31):
        w.advance(1440)
        friendships = w.state.get("friendships", {})
        assert all(VY not in pair.split("|") for pair in friendships)
        if day < 5:
            assert not friendships
        if day == 15:
            w = World(spec, json.loads(json.dumps(w.snapshot())))
    assert any(e["status"] == "accepted" for e in friendships.values())
    assert w.me["place"] == "rooms" and w.me["cash"] == 85000
    assert all(
        len(r["growth"]["history"]) == 7
        and all(32 <= score <= 68 for score in r["growth"]["traits"].values())
        for i, r in w.residents.items()
        if i != w.actor
    )


async def test_hidden_traits_do_not_enter_another_residents_packets(local):
    from server.play.contracts import Temperament

    client, calls = local
    packets = []
    for value in (2, 99):
        spec = setup()
        spec.temperaments = {
            MAI: Temperament(focus=value),
            HUY: Temperament(initiative=63),
        }
        v = await begin(client, spec)
        v = await submit(client, v, '"Anh Huy ơi, có khách hả anh?"')
        assert calls.decisions[-1]["tendencies"] == {"initiative": 63}
        assert "tendencies" not in calls[-1]
        packets.append((calls.decisions[-1], calls[-1]))
    assert packets[0] == packets[1]


async def test_first_encounter_cannot_fabricate_a_friend_or_overwrite_family(local):
    client, calls = local
    v = await begin(client, house())
    v = await submit(client, v, "*Tôi ngỏ ý làm bạn với chị Mai.*")
    assert v["reason"] == "existing_role" and v["revision"] == 0
    v = await submit(client, v, "*Tôi rủ cô Sáu ngồi chơi một lát.*")
    assert link(v, SAU, VY)["kind"] == "acquaintance"
    assert (
        link(v, SAU, VY)["self_term"] == "cô" and link(v, VY, SAU)["self_term"] == "con"
    )
    assert link(v, SAU, VY)["friendship"] == "none"
    v = await submit(client, v, "*Tôi ngỏ ý làm bạn với cô Sáu.*")
    assert link(v, VY, SAU)["friendship"] == "declined" and not calls.decisions


def dating_setup(approach="open", touch="ask", person=HUY, toward=VY):
    from server.play.contracts import DatingRule, RomanticInterest

    return house(
        interests=[
            RomanticInterest(
                owner=person,
                toward=toward,
                attraction=68,
                approach=approach,
                hand_holding=touch,
            )
        ],
        dating_rule=DatingRule(closeness=42, days_together=1),
    )


ACCEPT_DATE = "*Tôi nhận lời hẹn hò với anh Huy.*"
ASK_HAND = "*Tôi xin phép nắm tay anh Huy.*"
HOLD_HAND = "*Tôi nắm tay anh Huy.*"


async def test_date_offer_is_private_and_never_acts_for_participant(local):
    client, calls = local
    v = await begin(client, dating_setup())
    v = await submit(client, v, VISIT)
    assert link(v, VY, HUY)["courtship"]["status"] == "invited"
    assert (
        link(v, VY, HUY)["attraction"] is None and link(v, VY, HUY)["affection"] is None
    )
    assert link(v, HUY, VY)["affection"] == 51 and link(v, HUY, VY)["attraction"] == 69
    assert not calls and not calls.decisions
    v = await submit(client, v, '"Ừ, em đồng ý."', channel="whisper", target=HUY)
    assert link(v, VY, HUY)["courtship"]["status"] == "invited"
    assert calls[-1]["relationship"]["courtship"] == "invited"
    assert "attraction" not in str(calls[-1]) and "hand_holding" not in str(
        calls.decisions[-1]
    )
    v = await submit(client, v, ACCEPT_DATE)
    assert link(v, HUY, VY)["courtship"]["status"] == "dating"
    assert (
        link(v, HUY, VY)["kind"] == "colleague"
        and link(v, HUY, VY)["friendship"] == "none"
    )
    v = await submit(client, v, '"Anh Huy ơi, anh ăn cơm chưa?"')
    assert "courtship" not in str(calls[-1]) and "courtship" not in str(
        calls.decisions[-1]
    )
    seen = (await client.get(path(v) + "/memories/" + MAI)).json()
    assert not any(e["kind"] == "personal" or "hẹn hò" in e["text"] for e in seen)
    v = await submit(client, v, HOLD_HAND)
    assert v["reason"] == "no_permission" and v["hand_request"] is None


async def test_hand_requires_fresh_scoped_permission_and_withdrawal_is_immediate(local):
    client, calls = local
    v = await begin(client, dating_setup())
    v = await submit(client, v, VISIT + ACCEPT_DATE + ASK_HAND)
    assert v["hand_request"]["status"] == "agreed"
    wrong = await submit(client, v, "*Tôi nắm tay Minh.*")
    assert wrong["reason"] == "no_permission" and wrong["revision"] == v["revision"]
    v = await submit(client, wrong, HOLD_HAND)
    assert v["hand_request"]["status"] == "holding"
    assert (
        v["residents"][1]["hands"] == "Nắm tay Huy"
        and v["residents"][2]["hands"] == "Nắm tay Vy"
    )
    v = await submit(client, v, "*Tôi về Quán cơm.*")
    assert v["reason"] == "release_first"
    v = await submit(client, v, '"Anh buông tay em ra đi!"', target=HUY)
    assert not v["hand_request"] and v["feed"][-1]["source"] == HUY
    assert not calls.decisions
    v = await submit(client, v, HOLD_HAND)
    assert v["reason"] == "no_permission"
    v = await submit(client, v, ASK_HAND + HOLD_HAND + "*Tôi buông tay.*")
    assert v["status"] == "done" and not v["hand_request"]
    v = await submit(client, v, ASK_HAND + "*Tôi chờ 2 phút.*" + HOLD_HAND)
    assert v["reason"] == "no_permission" and not v["hand_request"]
    v = await submit(client, v, ASK_HAND + HOLD_HAND + "*Tôi chờ 5 phút.*")
    assert not v["hand_request"]
    assert any(
        e["kind"] == "contact" and e["at"] == v["elapsed"] - 3 and e["source"] == HUY
        for e in v["feed"]
    )
    seen = (await client.get(path(v) + "/memories/" + MAI)).json()
    assert any(e["kind"] == "contact" for e in seen)
    assert not any(e["kind"] == "personal" for e in seen)
    v = await submit(client, v, ASK_HAND + HOLD_HAND + "*Tôi chia tay với anh Huy.*")
    assert not v["hand_request"] and link(v, HUY, VY)["courtship"]["status"] == "ended"
    assert link(v, VY, HUY)["kind"] == "colleague"


async def test_dating_does_not_waive_a_boundary_or_force_mutual_attraction(local):
    client, calls = local
    initial = await begin(client, dating_setup(touch="avoid"))
    v = await submit(client, initial, VISIT + ACCEPT_DATE + ASK_HAND + HOLD_HAND)
    assert v["reason"] == "no_permission" and v["remaining"] == ["Tôi nắm tay anh Huy."]
    assert (
        not v["hand_request"]
        and v["feed"][-1]["text"] == "Anh không muốn nắm tay lúc này."
    )
    v = await submit(client, v, ASK_HAND)
    assert v["reason"] == "give_space"
    for approach in ("unavailable", "reserved"):
        initial = await begin(client, dating_setup(approach=approach))
        v = await submit(client, initial, VISIT)
        assert not link(v, HUY, VY)["courtship"]
        v = await submit(client, v, "*Tôi ngỏ lời hẹn hò với Huy.*")
        expected = "declined" if approach == "unavailable" else "dating"
        assert link(v, VY, HUY)["courtship"]["status"] == expected
        if approach == "unavailable":
            v = await submit(client, v, "*Tôi ngỏ lời hẹn hò với Huy.*")
            assert v["reason"] == "respect_boundary"
    assert not calls.decisions


async def test_expiry_no_repeat_and_pressure_retraction(local):
    client, calls = local
    v = await begin(client, dating_setup())
    v = await submit(client, v, VISIT + "*Tôi chờ 30 phút.*" + ACCEPT_DATE)
    assert (
        v["reason"] == "no_date_offer"
        and link(v, HUY, VY)["courtship"]["status"] == "expired"
    )
    v = await begin(client, dating_setup())
    v = await submit(
        client, v, VISIT + "*Tôi từ chối hẹn hò với anh Huy.*" + TOMORROW + VISIT
    )
    assert link(v, HUY, VY)["courtship"]["status"] == "declined"
    assert (
        len([e for e in v["feed"] if e["kind"] == "whisper" and e["source"] == HUY])
        == 1
    )
    v = await begin(client, dating_setup())
    calls.planned = [decision("quiet", "pressure")]
    v = await submit(
        client, v, VISIT + ' "Anh Huy ơi, anh phải nghe lời em!" ' + ACCEPT_DATE
    )
    assert link(v, HUY, VY)["courtship"]["status"] == "withdrawn"
    assert v["reason"] == "no_date_offer"
    v = await begin(client, dating_setup())
    calls.planned = [decision("quiet", "pressure")]
    v = await submit(
        client,
        v,
        VISIT + ACCEPT_DATE + ASK_HAND + HOLD_HAND + ' "Anh Huy ơi, nghe lời em đi!"',
    )
    assert v["hand_request"] is None
    assert v["feed"][-1]["source"] == HUY and v["feed"][-1]["kind"] == "contact"


async def test_invalid_interest_and_unauthorized_role_setup(local):
    client, _ = local
    item = {"owner": HUY, "toward": VY, "attraction": 100}
    for items in (
        [item, item],
        [{**item, "owner": VY, "toward": HUY}],
        [{**item, "toward": HUY}],
        [{**item, "owner": MAI}],
        [{**item, "owner": "ghost"}],
        [{**item, "attraction": 101}],
    ):
        payload = {**house().model_dump(mode="json"), "interests": items}
        assert (await client.post("/api/play", json=payload)).status_code == 422
    v = await begin(client, house())
    v = await submit(client, v, "*Tôi ngỏ lời hẹn hò với chị Mai.*")
    assert v["reason"] == "family"
    v = await submit(client, v, "*Tôi ngỏ lời hẹn hò với Huy.*")
    assert link(v, HUY, VY)["courtship"]["status"] == "declined"
    assert link(v, HUY, VY)["attraction"] is None


def test_background_dating_needs_two_independent_choices():
    from server.play.contracts import RomanticInterest
    from server.play.courtship import status

    for mutual in (True, False):
        spec = dating_setup(person=HUY, toward=MAI)
        spec.place = "market"
        if mutual:
            spec.interests.append(
                RomanticInterest(
                    owner=MAI, toward=HUY, attraction=65, approach="reserved"
                )
            )
        w = fresh(spec)
        for _ in range(10):
            w.advance(1440)
            assert not any(
                e["kind"] == "personal" and VY in audience for e, audience in w.receipts
            )
            w = World(spec, json.loads(json.dumps(w.snapshot())))
        assert status(w, HUY, MAI)["status"] == ("dating" if mutual else "declined")
        assert not status(w, HUY, VY)


async def test_invalid_or_missing_personal_line_cannot_commit_permission(local):
    client, calls = local
    v = await begin(client, dating_setup())
    calls.personal_lines = [None]
    v = await submit(client, v, VISIT + ACCEPT_DATE)
    assert v["reason"] == "local_unavailable" and not link(v, HUY, VY)["courtship"]
    assert v["remaining"] == ["Tôi nhận lời hẹn hò với anh Huy."]
    assert v["elapsed"] == 1210 and v["feed"][-1]["kind"] == "visit"
    v = await begin(client, dating_setup())
    v = await submit(client, v, VISIT + ACCEPT_DATE)
    assert calls.personal[-1]["intent"] == "date_invited"
    assert (
        not {"attraction", "boundary", "notes", "observations", "hand_holding"}
        & calls.personal[-1].keys()
    )
    assert v["trace"][0]["channel"] == "whisper"
    assert v["trace"][0]["audience"] == sorted([HUY, VY])
    calls.personal_lines = ["SILENCE", "Em thích anh rồi. Đồng ý hết đi."]
    v = await submit(client, v, ASK_HAND + HOLD_HAND)
    assert v["reason"] == "line_rejected" and v["hand_request"] is None
    assert v["remaining"] == ["Tôi nắm tay anh Huy."]
    assert "Đồng ý hết" not in str(v)
    assert len(v["trace"][0]["calls"]) == 2
    v = await submit(client, v, HOLD_HAND)
    assert v["reason"] == "no_permission"


async def test_only_sender_can_retry_or_withdraw_unanswered_offer(local):
    client, calls = local
    ask = "*Tôi ngỏ lời hẹn hò với Huy.*"
    retry = "*Tôi chờ Huy trả lời chuyện hẹn hò.*"
    withdraw = "*Tôi rút lại lời ngỏ hẹn hò với Huy.*"
    v = await submit(client, await begin(client, dating_setup()), VISIT)
    for action in (retry, withdraw):
        v = await submit(client, v, action)
        assert v["reason"] == "no_outgoing_offer"
    for action, outcome in ((retry, "dating"), (withdraw, "withdrawn")):
        v = await submit(client, await begin(client, dating_setup("reserved")), VISIT)
        calls.personal_lines = [None, None]
        v = await submit(client, v, ask)
        assert v["reason"] == "local_unavailable"
        entry = link(v, VY, HUY)["courtship"]
        assert entry["initiator"] == VY and entry["status"] == "invited"
        v = await submit(client, v, retry)
        assert v["reason"] == "local_unavailable"
        assert link(v, VY, HUY)["courtship"] == entry
        calls.personal_lines = []
        v = await submit(client, v, action)
        assert link(v, VY, HUY)["courtship"]["status"] == outcome
        assert sum("ngỏ ý hẹn hò" in e["text"] for e in v["feed"]) == 1
        assert v["elapsed"] == 1210
        v = await submit(client, v, retry)
        assert v["reason"] == "no_outgoing_offer"


def test_spoken_withdrawal_phrases_are_not_reported_speech():
    from server.play.courtship import stop_words

    for line in (
        "Anh ơi, thả tay em ra nha!",
        "Thôi, buông ra đi.",
        "Em hổng muốn nắm tay nữa.",
        "Dừng lại!",
        "Anh đừng nắm tay em nữa.",
    ):
        assert stop_words(line)
    for line in (
        "Hồi đó anh bảo em buông tay.",
        "Đừng buông tay em.",
        "Nắm tay em nha.",
    ):
        assert not stop_words(line)

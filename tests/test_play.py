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
from server.play.contracts import PlayCommand, PlayMemory, PlayStart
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


@pytest.fixture
async def local(monkeypatch):
    monkeypatch.delenv("WORLDSIM_PLAY_DECISION_MODEL", raising=False)
    cfg = Config(str(ROOT / "alembic.ini"))
    url = cfg.attributes["database_url"] = database_url(test=True)
    command.upgrade(cfg, "head")
    calls = WriterCalls()

    async def generate(route, messages, publish, metrics):
        packet = json.loads(messages[-1]["content"])
        if packet.get("task") == "interpret":
            calls.interpretations.append(packet)
            return json.dumps({"actions": calls.plans.pop(0)})
        if packet.get("task") == "appraise":
            calls.decisions.append(packet)
            if calls.planned:
                return json.dumps(calls.planned.pop(0))
            return json.dumps({"move": "reply", "reaction": "neutral", "memory": 0})
        calls.append(packet)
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


async def test_revoked_owner_cannot_write_model_result(local):
    client, calls = local
    v = await begin(client)
    cmd = {
        "id": str(uuid4()),
        "expected_revision": 0,
        "text": '"Chị Mai ơi, thu hồi phiên."',
    }
    response = await client.post(path(v) + "/commands", json=cmd)
    assert response.status_code == 401 and len(calls) == 1
    engine = create_engine(database_url(test=True))
    with engine.connect() as conn:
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
    assert len(v["trace"][0]["calls"]) == 2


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

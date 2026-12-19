from uuid import uuid4

import httpx
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text

from server.config import ROOT, Settings, database_url
from server.main import create_app
from server.scene.contracts import SceneCommand
from server.scene.planner import plan
from server.scene.seed import HUY, MAI, SAU, VY, initial_state
from server.scene.store import SceneStore
from server.sessions import identity, issue, revoke
from server.store import Store

SPOKEN = "Dạ không cô Sáu ơi, chị ấy ở lại nhà bạn chơi vài ngày."
PRIVATE = "Em đang đi đường, lát em gọi lại cho chị nhé! Cô Sáu vừa hỏi thăm chị, nào chị về nhớ ghé ủng hộ cô nha!"
EXAMPLE = f'"{SPOKEN}" *Sau đó tôi rút điện thoại ra nhắn cho Chị Mai.* "{PRIVATE}"'


@pytest.fixture(scope="module")
def url():
    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.attributes["database_url"] = database_url(test=True)
    command.upgrade(cfg, "head")
    return cfg.attributes["database_url"]


@pytest.fixture
async def scene(url):
    app = create_app(Settings(""), url)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://testserver"
        ) as client,
    ):
        assert (await client.post("/api/scenes")).status_code == 401
        await client.get("/api/profiles")
        first = (await client.post("/api/scenes")).json()
        assert first["actor"] == VY and len(first["timeline"]) == 4
        yield client, "/api/scenes/" + first["id"]


def make(text, revision=0):
    return {"id": str(uuid4()), "expected_revision": revision, "text": text}


async def send(client, path, body):
    response = await client.post(path + "/turns", json=body)
    assert response.status_code == 200, response.text
    return response.json()


async def seen(client, path, person):
    return (await client.get(path + "/observations/" + person)).json()


async def test_private_and_public(scene):
    client, path = scene
    key = make(EXAMPLE)
    view = await send(client, path, key)
    assert view["elapsed"] == 24 and view["revision"] == 3
    assert view["clock"] == "2026-07-08T16:06:24+07:00"
    assert view["turns"][-1]["status"] == "completed"
    assert [s["kind"] for s in view["turns"][0]["plan"]] == ["say", "phone", "send"]
    assert [r["zone"] for r in view["residents"] if r["id"] == VY] == ["counter_staff"]
    assert await send(client, path, key) == view
    for listener in (SAU, HUY):
        observations = await seen(client, path, listener)
        reply = next(
            e for e in observations if e["actor"] == HUY and e["target"] == SAU
        )
        assert (reply["self_term"], reply["address_term"]) == ("con", "cô")
        assert observations[-2]["words"] == SPOKEN and observations[-2]["target"] == SAU
        assert observations[-2]["address_term"] == "cô"
        assert (
            observations[-1]["target"] is None and observations[-1]["kind"] == "phone"
        )
        assert PRIVATE not in str(observations) and "chuyển cọc" not in str(
            observations
        )
    assert len(await seen(client, path, MAI)) == 1
    assert (await client.get(path)).json() == view
    await send(client, path, make("*Tôi chờ 1 giây.*", 3))
    alert = (await seen(client, path, MAI))[-1]
    assert alert["kind"] == "alert" and alert["words"] is None
    after = await send(client, path, make("*Tôi đợi 29 giây.*", 4))
    assert after["elapsed"] == 54
    observations = await seen(client, path, MAI)
    assert observations[-1]["elapsed"] == 40 and observations[-1]["words"] == PRIVATE
    assert observations[-1]["address_term"] == "chị"
    assert SPOKEN not in str(observations) and "counter_staff" not in str(observations)
    assert not any(e["kind"] in ("alert", "read") for e in after["timeline"])


async def test_stop_and_replay(scene):
    client, path = scene
    key = make(EXAMPLE + " *Tôi lấy chìa khóa rồi đi ra ngoài.*")
    view = await send(client, path, key)
    turn = view["turns"][-1]
    assert turn["reason"] == "missing_key" and turn["cursor"] == 3
    assert turn["plan"][4]["kind"] == "move"
    assert view["revision"] == 3 and len(turn["applied"]) == 3
    assert (await send(client, path, key))["timeline"] == view["timeline"]
    assert (await client.post(path + "/turns", json=make(EXAMPLE))).status_code == 409
    assert (
        await client.post(path + "/turns", json={**key, "text": "changed"})
    ).status_code == 409
    assert (
        await client.post(path + "/turns", json={**key, "actor": MAI})
    ).status_code == 422
    client.cookies.clear()
    await client.get("/api/profiles")
    assert (await client.get(path)).status_code == 404
    assert (await client.get(path + "/observations/" + MAI)).status_code == 404
    assert (await client.post(path + "/turns", json=key)).status_code == 404


async def test_group_call_holds_before_dial_and_survives_retry(scene):
    client, path = scene
    key = make('*Tôi đợi 2 giây rồi gọi chị Mai và anh Huy.* "Anh chị có rảnh không?"')
    before = {i: await seen(client, path, i) for i in (MAI, HUY, SAU)}
    held = await send(client, path, key)
    assert held["call_mode"] == "off" and held["elapsed"] == 2
    turn = held["turns"][-1]
    assert turn["status"] == "clarify" and turn["cursor"] == 1
    assert turn["plan"][1]["basis"] == "recipient_list"
    assert turn["plan"][2]["body"] == "Anh chị có rảnh không?"
    assert (await client.get(path)).json() == held
    assert await send(client, path, key) == held
    assert before == {i: await seen(client, path, i) for i in before}


async def test_ambiguous_and_location(scene):
    client, path = scene
    for value in ('"Dạ được"', "Dạ được"):
        data = await send(client, path, make(value))
        assert data["turns"][-1]["status"] == "clarify"
        assert len(data["timeline"]) == 4 and data["revision"] == 0
    result = await send(client, path, make('*Tôi nói với cô Sáu.* "Dạ được"'))
    assert result["timeline"][-1]["target"] == SAU
    second = await send(
        client,
        path,
        make('*Tôi đi vào bếp.* "Cô Sáu ơi, con đây." *Tôi đợi 30 giây.*', 1),
    )
    assert next(r for r in second["residents"] if r["id"] == VY)["zone"] == "kitchen"
    assert second["elapsed"] == 5 and second["turns"][-1]["reason"] == "out_of_range"
    assert "con đây" not in str(await seen(client, path, HUY))
    assert (await client.post("/api/scenes")).json()["revision"] == 0
    assert (await client.get(path)).json()["revision"] == 2


def test_interrupted_sequence(url):
    engine = create_engine(url)
    store = SceneStore(engine)
    with engine.begin() as conn:
        owner = identity(issue(conn))
    sid = store.create(owner)["id"]
    cmd = SceneCommand(**make(EXAMPLE))
    assert store.reserve(owner, sid, cmd)
    assert store.apply(owner, sid, cmd.id)
    service = Store(engine)
    service.startup()
    try:
        view = store.submit(owner, sid, cmd)
        assert view["revision"] == 1 and view["turns"][-1]["status"] == "interrupted"
        assert view["timeline"][-1]["words"] == SPOKEN
        assert len(store.observations(owner, sid, MAI)) == 1
    finally:
        service.shutdown()


@pytest.mark.parametrize(
    ("value", "kinds"),
    [
        ('*Tôi nghĩ bụng "Để lát gọi chị."*', ["thought"]),
        ('*Tôi nhắn Mai.* "Lát em gọi chị."', ["phone", "send"]),
        ("**Tôi nhắn cho chị Mai.** “Chị ăn cơm chưa?”", ["phone", "send"]),
        ('*Tôi không nhắn Mai.* "Chuyện riêng"', ["unsupported", "clarify"]),
        ("*Tôi gọi Mai.*", ["dial"]),
        ("*Tôi gọi cả nhóm.*", ["unsupported"]),
        ('"Cô Sáu ơi, con đi vào bếp."', ["say"]),
        ('*Tôi nói với anh Huy.* "Chào anh."', ["say"]),
        ("*Tôi đợi 30 giây.*", ["wait"]),
    ],
)
def test_plan(value, kinds):
    assert [s.kind for s in plan(value, initial_state())] == kinds


@pytest.mark.parametrize(
    "command",
    [
        "*Tôi gọi chị Mai.**",
        "*Tôi gọi chị Mai.** *Tôi đợi 3 giây.*",
        '*Tôi gọi chị Mai.** "Chị ơi." *Tôi đợi 3 giây.*',
        "**Tôi gọi chị Mai.*",
        '"Cô Sáu ơi, con về.""',
        "“Cô Sáu ơi, con về.””",
        "*Tôi gọi mai.*",
        '*Tôi nhắn mai.* "Em đang ở quầy."',
        '*Tôi rút điện thoại ra nhắn mai.* "Em đang ở quầy."',
    ],
)
async def test_no_effect_from_malformed_action_or_ambiguous_time(scene, command):
    client, path = scene
    initial = (await client.get(path)).json()
    response = await send(client, path, make(command))
    assert response["turns"][-1]["status"] in ("blocked", "clarify")
    assert response["revision"] == response["elapsed"] == 0
    assert response["timeline"] == initial["timeline"]
    assert response["call_mode"] == "off"
    assert len(await seen(client, path, MAI)) == 1


async def test_bad_closing_quote_keeps_previous_steps_without_sending(scene):
    client, path = scene
    command = make('*Tôi đợi 5 giây.* *Tôi nhắn chị Mai.* "Chị nghe em nói đã.""')
    view = await send(client, path, command)
    turn = view["turns"][-1]
    assert view["elapsed"] == 6 and turn["cursor"] == 2
    assert turn["plan"][2]["basis"] == "malformed_markers"
    assert await send(client, path, command) == view
    assert len(await seen(client, path, MAI)) == 1
    assert not any(e["kind"] == "sent" for e in view["timeline"])


@pytest.mark.parametrize(
    "template",
    [
        "**Tôi soạn tin nhắn cho chị Mai.** “{}”",
        '*Tôi rút điện thoại ra soạn tin cho chị Mai.* "{}"',
        '*Tôi nhắn chị Mai.* "{}" *Tôi chưa gửi.*',
    ],
)
async def test_private_draft_survives_wait_and_only_dispatches_once(scene, template):
    client, path = scene
    body = "Hôm qua chị hứa cho em mượn năm triệu mà."
    draft = make(template.format(body))
    initial = await seen(client, path, MAI)
    view = await send(client, path, draft)
    assert view["elapsed"] == 24 and view["draft_text"] == body
    assert view["turns"][-1]["status"] == "completed"
    assert await send(client, path, draft) == view
    waited = await send(client, path, make("*Tôi đợi 30 giây.*", 2))
    assert waited["elapsed"] == 54 and waited["draft_text"] == body
    assert waited["loan_events"] == waited["reactions"] == []
    assert (await client.get(path)).json() == waited
    assert await seen(client, path, MAI) == initial
    for viewer in (VY, SAU, HUY, MAI):
        assert body not in str(await seen(client, path, viewer))
    for viewer in (SAU, HUY):
        assert (await seen(client, path, viewer))[-1]["kind"] == "phone"
    post = make("*Tôi gửi bản nháp cho chị Mai.*", 3)
    sent = await send(client, path, post)
    assert await send(client, path, post) == sent
    assert sent["draft_text"] is None
    assert sent["timeline"][-1]["words"] == body and sent["elapsed"] == 54
    assert len(sent["loan_events"]) == 1
    assert sent["loan_events"][0]["kind"] == "reported_promise"
    assert await seen(client, path, MAI) == initial
    repeat = await send(client, path, make("*Tôi gửi bản nháp.*", 4))
    assert repeat["revision"] == 4 and repeat["turns"][-1]["reason"] == "no_draft"
    later = await send(client, path, make("*Tôi đợi 16 giây.*", 4))
    inbox = (await seen(client, path, MAI))[len(initial) :]
    assert [e["kind"] for e in inbox] == ["alert", "read"]
    assert inbox[-1]["words"] == body and inbox[-1]["sent_at"] == 54
    assert not any(e["kind"] == "read" for e in later["timeline"])


async def test_remove_draft_requires_device_and_cannot_dispatch(scene):
    client, path = scene
    value = '*Tôi soạn nháp cho chị Mai.* "Chị ơi." *Tôi cất máy.* *Tôi gửi bản nháp.*'
    view = await send(client, path, make(value))
    assert view["turns"][-1]["reason"] == "phone_unavailable"
    assert view["draft_text"] == "Chị ơi."
    view = await send(client, path, make("*Tôi lấy điện thoại.* *Tôi bỏ bản nháp.*", 3))
    assert (
        view["draft_text"] is None and view["timeline"][-1]["kind"] == "discard_draft"
    )
    again = await send(client, path, make("*Tôi gửi bản nháp.*", 5))
    assert again["turns"][-1]["reason"] == "no_draft"
    assert len(await seen(client, path, MAI)) == 1


async def test_replacement_quote_is_not_authorization_to_send_stored_draft(scene):
    client, path = scene
    draft = await send(client, path, make('*Tôi soạn tin cho chị Mai.* "Tin cũ."'))
    for attempt in (
        '*Tôi gửi bản nháp.* "Nội dung mới."',
        "*Tôi gửi bản nháp cho chị Mai và anh Huy.*",
        "*Tôi gửi bản nháp.* *Tôi chưa gửi.*",
    ):
        held = await send(client, path, make(attempt, 2))
        assert held["draft_text"] == "Tin cũ." and held["timeline"] == draft["timeline"]
        assert held["revision"] == 2 and len(await seen(client, path, MAI)) == 1


async def test_extra_quote_after_private_text_cannot_leak_to_counter(scene):
    client, path = scene
    data = await send(
        client, path, make(EXAMPLE + ' "Cô Sáu có hỏi về khoản tiền không chị?"')
    )
    assert data["turns"][-1]["status"] == "clarify"
    assert data["turns"][-1]["cursor"] == 3
    for resident in (SAU, HUY):
        assert "khoản tiền" not in str(await seen(client, path, resident))


async def test_legacy_channel_is_recovered_from_personal_observations(scene, url):
    client, path = scene
    original = await send(client, path, make(EXAMPLE))
    engine = create_engine(url)
    with engine.begin() as conn:
        conn.execute(
            text("UPDATE scenes SET state=state-'private_thread' WHERE id=:sid"),
            {"sid": original["id"]},
        )
    engine.dispose()
    assert (await client.get(path)).json() == original
    await send(client, path, make("*Tôi đợi 3 giây.*", 3))
    after = await send(
        client, path, make('"Cô Sáu biết chuyện tiền cọc không chị?"', 4)
    )
    assert after["turns"][-1]["status"] == "clarify"
    assert after["revision"] == 4
    assert not any("chuyện tiền cọc" in (e["words"] or "") for e in after["timeline"])


@pytest.mark.parametrize("break_at", ["wait", "thought", "reopen", "draft"])
async def test_private_channel_survives_intervening_steps(scene, break_at):
    client, path = scene
    extra = '"Cô Sáu có hỏi chuyện đặt cọc không chị?"'
    if break_at == "reopen":
        first = await send(client, path, make(EXAMPLE))
        assert (await client.get(path)).json() == first
        command = make(extra, first["revision"])
    elif break_at == "draft":
        command = make("*Tôi nhắn cho chị Mai.* *Tôi chờ 2 giây.* " + extra)
    else:
        pause = (
            '*Tôi nghĩ bụng "Còn một chuyện".*'
            if break_at == "thought"
            else "*Tôi chờ 2 giây.*"
        )
        command = make(f"{EXAMPLE} {pause} {extra}")
    view = await send(client, path, command)
    turn = view["turns"][-1]
    assert turn["status"] == "clarify"
    assert turn["plan"][turn["cursor"]]["basis"] == "channel_uncertain"
    assert await send(client, path, command) == view
    for who in (SAU, HUY, MAI):
        assert "chuyện đặt cọc" not in str(await seen(client, path, who))
    explicit = make('*Tôi nói với anh Huy.* "Em nghe rồi."', view["revision"])
    public = await send(client, path, explicit)
    assert public["timeline"][-1]["target"] == HUY


def test_multiple_vocatives_or_remote_sibling_stay_unsaid():
    for phrase in (
        '"Chị Mai ơi, con em sốt."',
        '"Cô Sáu ơi, anh Huy ơi, nghe con nói."',
    ):
        assert plan(phrase, initial_state())[0].kind == "clarify"
    assert plan('"Anh Huy ơi, cô Sáu hỏi em."', initial_state())[0].target == HUY
    assert plan(EXAMPLE, initial_state())[0].target == SAU


async def test_move_back_and_private_thought(scene):
    client, path = scene
    value = '*Tôi vào bếp.* *Tôi nghĩ bụng "Giữ kín chuyện này."* *Tôi quay lại quầy.* *Tôi nói với anh Huy.* "Anh cần em phụ không?"'
    view = await send(client, path, make(value))
    assert view["turns"][-1]["status"] == "completed"
    heard = await seen(client, path, SAU)
    assert [e["kind"] for e in heard[-3:]] == ["left", "move", "speech"]
    assert "Giữ kín" not in str(heard)
    assert heard[-1]["target"] == HUY and heard[-1]["address_term"] == "anh"


async def test_revoked_session_during_writing(url):
    engine = create_engine(url)

    async def interrupt(settings, messages, publish, metrics):
        with engine.begin() as conn:
            assert revoke(conn, owner)
        return "Ừ, chiều mai cô gửi Huy nghen."

    app = create_app(Settings("fixture"), url, interrupt)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://testserver"
        ) as client,
    ):
        client.cookies.set(
            "worldsim_session", "unregistered", domain="testserver.local"
        )
        assert (await client.post("/api/scenes")).status_code == 401
        await client.get("/api/profiles")
        owner = identity(client.cookies.get("worldsim_session"))
        sid = (await client.post("/api/scenes")).json()["id"]
        path = "/api/scenes/" + sid
        cmd = make(EXAMPLE)
        assert (await client.post(path + "/turns", json=cmd)).status_code == 401
        for resource in (
            path,
            path + "/observations/" + MAI,
            "/api/worlds",
            "/api/conversations",
            "/api/scenes",
        ):
            assert (await client.get(resource)).status_code == 401
        assert (await client.post(path + "/turns", json=cmd)).status_code == 401
        with engine.begin() as conn:
            assert (
                conn.scalar(
                    text("SELECT revision FROM scenes WHERE id=:sid"), {"sid": sid}
                )
                == 1
            )
            assert (
                conn.scalar(
                    text("SELECT status FROM scene_turns WHERE id=:id"),
                    {"id": cmd["id"]},
                )
                == "interrupted"
            )
            assert not conn.scalar(
                text(
                    "SELECT count(*) FROM scene_observations WHERE scene_id=:sid AND revision>1"
                ),
                {"sid": sid},
            )
        await client.get("/api/profiles")
        assert identity(client.cookies.get("worldsim_session")) != owner
        assert (await client.get(path)).status_code == 404
        assert (await client.get("/api/scenes")).json() == []
    engine.dispose()

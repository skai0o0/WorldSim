"""Tests for M6 multi-model TaskRouter, remote self-hosting, and Decision API rotation."""

import json
from uuid import uuid4

import httpx
import pytest
from alembic import command
from alembic.config import Config

from server.config import LOCAL, MODEL, ROOT, Settings
from server.decisions import DecisionError, DecisionProfile, DecisionRequest, decide
from server.main import create_app
from server.profiles import load_all_routes, load_routes
from server.routing import RoutePolicy, TaskRouter, route_usable


def test_remote_self_hosted_url_requires_explicit_env(monkeypatch):
    monkeypatch.delenv("WORLDSIM_INFERENCE_BASE_URL", raising=False)
    monkeypatch.delenv("WORLDSIM_OWNER_ALLOWED_URLS", raising=False)
    with pytest.raises(ValueError, match="Unapproved owner inference address"):
        Settings("secret-owner-key", base="https://my-gemma.example.com/v1")

    monkeypatch.setenv("WORLDSIM_INFERENCE_BASE_URL", "https://my-gemma.example.com/v1/")
    remote = Settings("secret-owner-key", base="https://my-gemma.example.com/v1")
    assert remote.allows_adult is True
    assert remote.profile["location"] == "remote"
    assert "secret-owner-key" not in str(remote.profile) + repr(remote)


async def test_load_all_routes_caches_decision_catalog_and_keeps_chat_separate(
    monkeypatch,
):
    local_dir = ROOT / ".local"
    local_dir.mkdir(exist_ok=True)
    profiles_file = local_dir / f"test-profiles-{uuid4().hex[:8]}.json"
    profiles_file.write_text(
        json.dumps(
            [
                {
                    "id": "logic_qwen",
                    "endpoint": "custom",
                    "model": "qwen/qwen4-35b-a3b",
                    "codec": "qwen4_template",
                    "base_url": "https://qwen.example.com/v1",
                    "key_env": "WORLDSIM_CUSTOM_QWEN_KEY",
                    "tasks": ["logic"],
                    "allow_adult": True,
                },
                {
                    "id": "decision_jev",
                    "endpoint": "openrouter",
                    "model": "typesafe/jev-1.14",
                    "protocol": "decisions",
                    "tasks": ["decision"],
                    "allow_adult": False,
                },
                {
                    "id": "decision_ms",
                    "endpoint": "openrouter",
                    "model": "microsoft/microsoft-decision-1.1",
                    "protocol": "decisions",
                    "tasks": ["decision"],
                    "allow_adult": False,
                },
                {
                    "id": "decision_missing",
                    "endpoint": "openrouter",
                    "model": "vendor/unlisted-model",
                    "protocol": "decisions",
                },
            ]
        ),
        encoding="utf-8",
    )
    try:
        monkeypatch.setenv("WORLDSIM_PROFILES_FILE", str(profiles_file))
        monkeypatch.setenv("WORLDSIM_CUSTOM_QWEN_KEY", "qwen-secret")
        monkeypatch.setenv("OPENROUTER_API_KEY", "or-secret")
        monkeypatch.setenv("WORLDSIM_ENABLE_HOSTED", "1")
        monkeypatch.delenv("WORLDSIM_DECISION_MODELS", raising=False)

        seen_urls = []

        def handler(req):
            seen_urls.append(str(req.url))
            if req.url.host == "127.0.0.1":
                return httpx.Response(200, json={"data": [{"id": MODEL}]})
            assert (
                str(req.url)
                == "https://openrouter.ai/api/v1/models?output_modalities=decisions"
            )
            return httpx.Response(
                200,
                json={
                    "data": [
                        {"id": "typesafe/jev-1.14"},
                        {"id": "microsoft/microsoft-decision-1.1"},
                    ]
                },
            )

        transport = httpx.MockTransport(handler)
        chat_routes, decision_routes = await load_all_routes(
            Settings("owner-key"), transport
        )
        assert set(chat_routes) == {"owner_chat", "logic_qwen"}
        assert set(decision_routes) == {"decision_jev", "decision_ms"}
        assert (
            seen_urls.count(
                "https://openrouter.ai/api/v1/models?output_modalities=decisions"
            )
            == 1
        )

        # load_routes stays chat-only
        chat_only = await load_routes(Settings("owner-key"), transport)
        assert "decision_jev" not in chat_only
    finally:
        profiles_file.unlink(missing_ok=True)


async def test_decide_uses_cached_verified_models_without_extra_get(monkeypatch):
    monkeypatch.setenv("WORLDSIM_ENABLE_HOSTED", "1")
    req = DecisionRequest.model_validate_json(
        (ROOT / "examples/decision-request.json").read_bytes()
    )
    seen = []

    def handler(http_req):
        seen.append(http_req.method)
        assert http_req.headers["Authorization"] == "Bearer explicit-key"
        return httpx.Response(
            200,
            json={
                "answers": {"next_action": {"type": "choice", "choice": "defer_reply"}},
                "usage": {"input_tokens": 20, "cost": 0.0001},
            },
        )

    result = await decide(
        req,
        transport=httpx.MockTransport(handler),
        verified_models=frozenset({req.model}),
        api_key="explicit-key",
    )
    assert seen == ["POST"]
    assert result.action("next_action") == "defer_reply"

    with pytest.raises(DecisionError, match="model_unavailable"):
        await decide(
            req,
            transport=httpx.MockTransport(handler),
            verified_models=frozenset({"other/model"}),
            api_key="explicit-key",
        )


def test_task_router_rotation_ab_session_and_adult_guardrail(monkeypatch):
    monkeypatch.setenv("WORLDSIM_ENABLE_HOSTED", "1")
    monkeypatch.delenv("WORLDSIM_PLAY_DECISION_MODEL", raising=False)

    writer = Settings("w-key", base=LOCAL, id="owner_writer", allow_adult=True)
    logic = Settings("l-key", base=LOCAL, id="owner_logic", allow_adult=True)
    jev = DecisionProfile("decision_jev", "typesafe/jev-1.14", key="k", verified=True)
    ms = DecisionProfile(
        "decision_ms", "microsoft/microsoft-decision-1.1", key="k", verified=True
    )

    router = TaskRouter(
        writer,
        chat_routes={"owner_writer": writer, "owner_logic": logic},
        decision_routes={"decision_jev": jev, "decision_ms": ms},
        policy=RoutePolicy(
            writer_profile="owner_writer",
            logic_profile="owner_logic",
            decision_profiles=("decision_jev", "decision_ms"),
            decision_strategy="round_robin",
            adult_decision_profile="owner_logic",
            explicit_decisions=True,
        ),
    )

    first = router.resolve_decision(session_id="s1")
    second = router.resolve_decision(session_id="s1")
    third = router.resolve_decision(session_id="s1")
    assert [first["model"], second["model"], third["model"]] == [
        "typesafe/jev-1.14",
        "microsoft/microsoft-decision-1.1",
        "typesafe/jev-1.14",
    ]

    # Adult private turns MUST stay on allow_adult=True self-hosted route.
    adult = router.resolve_decision(session_id="s1", sensitivity="adult_private")
    assert adult["mode"] == "structured_chat"
    assert adult["route"].id == "owner_logic"
    assert adult["policy"] == "adult_private"

    # AB session pins consistently per session ID.
    ab = TaskRouter(
        writer,
        chat_routes={"owner_writer": writer, "owner_logic": logic},
        decision_routes={"decision_jev": jev, "decision_ms": ms},
        policy=RoutePolicy(
            writer_profile="owner_writer",
            logic_profile="owner_logic",
            decision_profiles=("decision_jev", "decision_ms"),
            decision_strategy="ab_session",
            adult_decision_profile="owner_logic",
            explicit_decisions=True,
        ),
    )
    sid = uuid4()
    assert ab.resolve_decision(session_id=sid)["model"] == ab.resolve_decision(
        session_id=sid
    )["model"]

    # Non-adult route rejects adult_private sensitivity without fallback.
    hosted_only = Settings(
        "h-key",
        base="https://openrouter.ai/api/v1",
        endpoint="openrouter",
        codec="openrouter",
        id="hosted_chat",
        allow_adult=False,
    )
    assert route_usable(hosted_only, sensitivity="adult_private") == (
        False,
        "adult_route_unavailable",
    )
    strict = TaskRouter(
        hosted_only,
        chat_routes={"hosted_chat": hosted_only},
        policy=RoutePolicy(
            writer_profile="hosted_chat",
            logic_profile="hosted_chat",
            adult_decision_profile="hosted_chat",
        ),
    )
    assert strict.resolve_chat("writer", sensitivity="adult_private") == (
        None,
        "adult_route_unavailable",
    )
    assert strict.resolve_decision(sensitivity="adult_private") == {
        "mode": "unavailable",
        "error": "adult_route_unavailable",
    }

    # Missing explicit decision profile fails cleanly with no fallback.
    missing = TaskRouter(
        writer,
        chat_routes={"owner_writer": writer},
        decision_routes={"decision_jev": jev},
        policy=RoutePolicy(
            writer_profile="owner_writer",
            logic_profile="owner_writer",
            decision_profiles=("decision_jev", "decision_missing"),
            decision_strategy="round_robin",
            explicit_decisions=True,
        ),
    )
    assert missing.resolve_decision() == {
        "mode": "unavailable",
        "error": "decision_unavailable",
    }


async def test_routing_endpoint_redacts_keys(monkeypatch):
    from server.config import database_url

    cfg = Config(str(ROOT / "alembic.ini"))
    url = cfg.attributes["database_url"] = database_url(test=True)
    command.upgrade(cfg, "head")
    monkeypatch.setenv("WORLDSIM_INFERENCE_BASE_URL", "https://remote-gemma.example.com/v1")
    owner = Settings("super-secret-owner", base="https://remote-gemma.example.com/v1")
    dec = DecisionProfile(
        "decision_jev", "typesafe/jev-1.14", key="super-secret-or", verified=True
    )
    router = TaskRouter(
        owner,
        chat_routes={owner.id: owner},
        decision_routes={"decision_jev": dec},
        policy=RoutePolicy(
            writer_profile=owner.id,
            logic_profile=owner.id,
            decision_profiles=("decision_jev",),
            decision_strategy="pinned",
            adult_decision_profile=owner.id,
        ),
    )
    app = create_app(owner, url, task_router=router)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        assert (await client.get("/api/routing")).status_code == 401
        await client.get("/api/profiles")
        res = await client.get("/api/routing")
        assert res.status_code == 200
        body = res.json()
        assert body["writer_profile"] == owner.id
        assert body["decision_profiles"][0]["model"] == "typesafe/jev-1.14"
        assert "super-secret" not in res.text

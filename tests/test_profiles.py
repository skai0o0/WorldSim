import json
from dataclasses import replace
from time import perf_counter
from uuid import uuid4

import httpx
import pytest
from fastapi import HTTPException

from server.config import LOCAL, MODEL, ROOT, Settings
from server.contracts import Command
from server.decisions import DecisionError, DecisionRequest, decide, validate_response
from server.inference import decode
from server.profiles import controls, load_routes, select_route, wire_fields


def request(**options):
    return Command(client_turn_id=uuid4(), text="Hello", expected_revision=0, **options)


def test_select_and_filter():
    route = Settings("private-key")
    profiles = {route.id: route}
    assert wire_fields(route) == {"chat_template_kwargs": {"enable_thinking": False}}
    selection = select_route(profiles, request(reasoning="on", max_tokens=1024))
    assert wire_fields(selection) == {"chat_template_kwargs": {"enable_thinking": True}}
    assert selection.profile["max_tokens"] == 1024 and route.max_tokens == 512
    assert "private-key" not in str(selection.profile) + repr(selection)
    for options in ({"reasoning": "high"}, {"reasoning_budget": 20}, {"profile_id": "openrouter"}):
        with pytest.raises(HTTPException) as error:
            select_route(profiles, request(**options))
        assert error.value.status_code == 422
    for base in (
        "http://example.org/v1",
        "https://name:password@example.org",
        "https://other.example/v1",
    ):
        with pytest.raises(ValueError):
            Settings("key", base=base)
    with pytest.raises(ValueError):
        Settings("key", endpoint="custom", base="http://example.org/v1")


@pytest.fixture
def bindings(monkeypatch):
    path = ROOT / "tests/fixtures/profiles.json"
    monkeypatch.setenv("WORLDSIM_PROFILES_FILE", str(path))
    for env in (
        "OPENROUTER_API_KEY",
        "VENICE_API_KEY",
        "GEMINI_API_KEY",
        "WORLDSIM_CUSTOM_TEST_KEY",
    ):
        monkeypatch.setenv(env, "fake-key-" + env)
    monkeypatch.delenv("WORLDSIM_ENABLE_HOSTED", raising=False)


def mock_catalog(req):
    if req.url.host == "127.0.0.1":
        assert str(req.url) == LOCAL + "/models"
        assert req.headers["Authorization"] == "Bearer fake-owner"
        items = [{"id": MODEL}, {"id": "hauhaucs/gemma-4-26b-a4b-uncensored"}]
    elif req.url.host == "openrouter.ai":
        assert req.headers["Authorization"] == "Bearer fake-key-OPENROUTER_API_KEY"
        items = [
            {
                "id": "test-or",
                "reasoning": {
                    "mandatory": True,
                    "supports_max_tokens": True,
                    "supported_efforts": ["high", "low", "none"],
                },
            }
        ]
    else:
        assert str(req.url) == "https://api.venice.ai/api/v1/models?type=text"
        assert req.headers["Authorization"] == "Bearer fake-key-VENICE_API_KEY"
        items = [
            {
                "id": "test-ve",
                "model_spec": {
                    "capabilities": {
                        "supportsReasoningEffort": True,
                        "reasoningEffortOptions": ["low", "none"],
                    }
                },
            }
        ]
    return httpx.Response(200, json={"data": items})


async def test_development_does_not_contact_hosted_providers(bindings):
    seen = []

    def handler(req):
        seen.append(req.url.host)
        return mock_catalog(req)

    routes = await load_routes(Settings("fake-owner"), httpx.MockTransport(handler))
    assert seen == ["127.0.0.1"]
    assert all(r.endpoint in ("owner_inference", "custom") for r in routes.values())
    assert sum(r.endpoint == "owner_inference" for r in routes.values()) == 2
    assert routes["qwen4_template"].base == "https://example.org/custom/v1"
    assert wire_fields(replace(routes["qwen4_template"], reasoning="xhigh")) == {
        "chat_template_kwargs": {"reasoning_effort": "xhigh", "preserve_thinking": False}
    }
    assert wire_fields(replace(routes["deepseek_native"], reasoning="off")) == {
        "thinking": {"type": "disabled"}
    }
    assert wire_fields(replace(routes["deepseek_native"], reasoning="max")) == {
        "thinking": {"type": "enabled"},
        "reasoning_effort": "max",
    }
    assert wire_fields(routes["compatible"]) == {}


async def test_provider_fields_and_validation(bindings, monkeypatch):
    monkeypatch.setenv("WORLDSIM_ENABLE_HOSTED", "1")
    routes = await load_routes(Settings("fake-owner"), httpx.MockTransport(mock_catalog))
    route = routes["or_test"]
    assert "off" not in route.modes
    assert wire_fields(replace(route, reasoning="low"))["reasoning"] == {"effort": "low"}
    assert wire_fields(replace(route, reasoning="budget", budget=350)) == {
        "provider": {"allow_fallbacks": False, "require_parameters": True},
        "reasoning": {"max_tokens": 350},
    }
    assert wire_fields(replace(routes["ve_test"], reasoning="off")) == {
        "reasoning": {"enabled": False}
    }
    assert wire_fields(replace(routes["gemini"], reasoning="low")) == {"reasoning_effort": "low"}
    assert controls("openrouter", {}) == ("default",)
    with pytest.raises(HTTPException):
        select_route(
            routes, request(profile_id="or_test", reasoning="budget", reasoning_budget=500)
        )
    with pytest.raises(HTTPException):
        select_route(routes, request(profile_id="or_test", reasoning="off"))


async def test_catalog_outage_keeps_owner_pin(monkeypatch):
    monkeypatch.delenv("WORLDSIM_PROFILES_FILE", raising=False)
    route = Settings("fake")
    assert await load_routes(route, httpx.MockTransport(lambda _: httpx.Response(503))) == {
        route.id: route
    }


async def test_usage_stream():
    events = [
        {"choices": [{"delta": {"content": "OK", "reasoning": "secret"}, "finish_reason": "stop"}]},
        {
            "choices": [],
            "usage": {
                "prompt_tokens": 8,
                "completion_tokens": 6,
                "total_tokens": 14,
                "completion_tokens_details": {"reasoning_tokens": 4},
                "prompt_tokens_details": {"cached_tokens": 3},
                "cost": 0.002,
            },
        },
    ]
    text = "".join("data: " + json.dumps(e) + "\n\n" for e in events) + "data: [DONE]\n\n"
    metrics = {}
    drafts = []
    result = await decode(httpx.Response(200, text=text), drafts.append, metrics, perf_counter())
    assert result == "OK" and drafts == ["OK"]
    assert metrics["cost_usd"] == 0.002 and metrics["cached_tokens"] == 3
    assert metrics["total_tokens"] == 14 and "secret" not in str(metrics)


DECISION = DecisionRequest.model_validate_json(
    (ROOT / "examples/decision-request.json").read_bytes()
)


async def test_structured_decision_is_separate(monkeypatch):
    seen = []

    def handler(req):
        seen.append(req.method)
        assert req.headers["Authorization"] == "Bearer fake-key"
        if req.method == "GET":
            assert req.url.query == b"output_modalities=decisions"
            return httpx.Response(200, json={"data": [{"id": DECISION.model}]})
        assert str(req.url) == "https://openrouter.ai/api/v1/decisions"
        assert set(json.loads(req.content)) == {"state", "questions", "model"}
        return httpx.Response(
            200,
            json={
                "answers": {"next_action": {"type": "choice", "choice": "defer_reply"}},
                "usage": {"cost": 0.00001},
            },
        )

    monkeypatch.delenv("WORLDSIM_ENABLE_HOSTED", raising=False)
    monkeypatch.setenv("OPENROUTER_API_KEY", "fake-key")
    transport = httpx.MockTransport(handler)
    with pytest.raises(DecisionError, match="hosted_disabled"):
        await decide(DECISION, transport=transport)
    assert seen == []
    monkeypatch.setenv("WORLDSIM_ENABLE_HOSTED", "1")
    result = await decide(DECISION, transport=transport)
    assert result.action("next_action") == "defer_reply"
    assert result.usage.cost == 0.00001 and seen == ["GET", "POST"]
    answer = {"answers": {"next_action": {"type": "choice", "choice": "uncertain"}}}
    assert validate_response(DECISION, answer).action("next_action") is None
    with pytest.raises(DecisionError, match="missing_probabilities"):
        validate_response(DECISION, answer, True)


@pytest.mark.parametrize(
    "invalid",
    [
        {},
        {"next_action": {"type": "score", "choice": "defer_reply"}},
        {"next_action": {"type": "choice", "choice": "invented"}},
        {"next_action": {"type": "choice", "choice": "defer_reply", "confidence": 1.2}},
        {
            "next_action": {
                "type": "choice",
                "choice": "defer_reply",
                "probabilities": {"defer_reply": 1},
            }
        },
    ],
)
def test_reject_bad_decisions(invalid):
    with pytest.raises(DecisionError):
        validate_response(DECISION, {"answers": invalid})

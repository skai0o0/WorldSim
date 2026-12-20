"""Resolve server-approved routes and translate reasoning settings to wire fields."""

import logging
import os
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from typing import Literal

import httpx
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

from .config import HOSTED, MODEL, ROOT, TEMPLATES, Settings

logger = logging.getLogger(__name__)
EFFORTS = ("minimal", "low", "medium", "high", "xhigh", "max")


class Binding(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(pattern=r"^[a-z][a-z0-9_]{0,63}$")
    endpoint: Literal["custom", "openrouter", "venice", "google_ai_studio"]
    model: str = Field(pattern=r"^[A-Za-z0-9_./:-]{1,140}$")
    base_url: str | None = None
    key_env: str | None = Field(default=None, pattern=r"^WORLDSIM_CUSTOM_[A-Z0-9_]*KEY$")
    codec: Literal["gemma4_template", "qwen4_template", "deepseek_native", "compatible"] = (
        "compatible"
    )
    gemini_efforts: list[Literal["off", "minimal", "low", "medium", "high"]] = Field(
        default_factory=list
    )
    protocol: Literal["chat", "decisions"] = "chat"
    tasks: list[Literal["chat", "writer", "logic", "decision"]] = Field(default_factory=list)
    allow_adult: bool | None = None


def controls(endpoint, item):
    modes = ["default"]
    if endpoint == "openrouter":
        spec = item.get("reasoning") or {}
        if not spec:
            return tuple(modes)
        efforts = spec.get("supported_efforts", [])
        if efforts is None:
            efforts = (*EFFORTS, "none")
        if not spec.get("mandatory") and ("none" in efforts or "default_enabled" in spec):
            modes.append("off")
        if "default_enabled" in spec:
            modes.append("on")
        if spec.get("supports_max_tokens"):
            modes.append("budget")
    elif endpoint == "venice":
        caps = item.get("model_spec", {}).get("capabilities", {})
        if not caps.get("supportsReasoningEffort"):
            return tuple(modes)
        efforts = caps.get("reasoningEffortOptions") or []
        if "none" in efforts:
            modes.append("off")
    else:
        return tuple(modes)
    return tuple(modes + [value for value in EFFORTS if value in efforts])


def wire_fields(route):
    mode, codec = route.reasoning, route.codec
    if codec == "openrouter":
        result = {"provider": {"require_parameters": True, "allow_fallbacks": False}}
        if mode == "budget":
            result["reasoning"] = {"max_tokens": route.budget}
        elif mode in ("on", "off"):
            result["reasoning"] = {"enabled": mode == "on"}
        elif mode != "default":
            result["reasoning"] = {"effort": mode}
        return result
    if mode == "default":
        return {}
    if codec == "venice":
        return {"reasoning": {"enabled": False} if mode == "off" else {"effort": mode}}
    if codec == "gemini_openai":
        return {"reasoning_effort": "none" if mode == "off" else mode}
    if codec == "gemma4_template":
        return {"chat_template_kwargs": {"enable_thinking": mode == "on"}}
    if codec == "qwen4_template":
        return {"chat_template_kwargs": {"reasoning_effort": mode, "preserve_thinking": False}}
    if codec == "deepseek_native":
        if mode == "off":
            return {"thinking": {"type": "disabled"}}
        return {"thinking": {"type": "enabled"}, "reasoning_effort": mode}
    raise ValueError("Unknown inference codec")


def select_route(routes, command):
    route = routes.get(command.profile_id)
    if route is None:
        raise HTTPException(422, "unknown_profile")
    if not route.key:
        raise HTTPException(503, "missing_key")
    try:
        return replace(
            route,
            reasoning=command.reasoning if command.reasoning is not None else route.reasoning,
            max_tokens=command.max_tokens or route.max_tokens,
            budget=command.reasoning_budget,
        )
    except ValueError:
        raise HTTPException(422, "unsupported_reasoning") from None


async def catalog(client, url, key):
    response = await client.get(url, headers={"Authorization": "Bearer " + key})
    response.raise_for_status()
    items = response.json()["data"]
    return {
        item["id"]: item
        for item in items
        if isinstance(item, dict) and isinstance(item.get("id"), str)
    }


def _decision_bindings(existing: list[Binding]) -> list[Binding]:
    declared_models = {b.model for b in existing if b.protocol == "decisions"}
    used_ids = {b.id for b in existing}
    synthesized = []
    for raw in os.getenv("WORLDSIM_DECISION_MODELS", "").split(","):
        model = raw.strip()
        if not model or model in declared_models:
            continue
        candidate_id = "decision_" + sha256(model.encode()).hexdigest()[:10]
        if candidate_id in used_ids:
            continue
        synthesized.append(
            Binding(
                id=candidate_id,
                endpoint="openrouter",
                model=model,
                protocol="decisions",
                tasks=["decision"],
            )
        )
        declared_models.add(model)
        used_ids.add(candidate_id)
    return synthesized


async def load_all_routes(owner: Settings, transport=None):
    """Never trust a URL, API key or provider JSON supplied by the browser."""
    from .decisions import DecisionProfile

    routes = {owner.id: owner}
    decision_routes: dict[str, DecisionProfile] = {}
    filename = os.getenv("WORLDSIM_PROFILES_FILE")
    extra: list[Binding] = []
    if filename:
        path = ROOT / Path(filename)
        extra = TypeAdapter(list[Binding]).validate_json(path.read_bytes())
    extra = [*extra, *_decision_bindings(extra)]
    allow_hosted = os.getenv("WORLDSIM_ENABLE_HOSTED") == "1"
    async with httpx.AsyncClient(
        transport=transport, timeout=4, trust_env=False, follow_redirects=False
    ) as client:
        if owner.key:
            try:
                items = await catalog(client, owner.base + "/models", owner.key)
                # A configured model can remain usable even on servers without discovery.
                for model in sorted(items):
                    if model == owner.model or model not in {
                        MODEL,
                        "hauhaucs/gemma-4-26b-a4b-uncensored",
                    }:
                        continue
                    key = "local_" + sha256(model.encode()).hexdigest()[:12]
                    routes[key] = Settings(owner.key, owner.base, model, id=key)
            except (httpx.HTTPError, KeyError, TypeError, ValueError):
                logger.warning("Owner catalog unavailable. Using the pinned model only.")
        catalogs = {}
        decision_catalog = None
        for entry in extra:
            if entry.id in routes or entry.id in decision_routes:
                raise ValueError("Duplicate inference profile")
            tasks = tuple(entry.tasks) if entry.tasks else ("chat", "writer", "logic", "decision")
            if entry.protocol == "decisions":
                if not allow_hosted:
                    continue
                if entry.endpoint != "openrouter" or entry.base_url or entry.key_env or entry.codec != "compatible":
                    raise ValueError("Decision profiles require OpenRouter without custom overrides")
                base, key_name, _ = HOSTED["openrouter"]
                key = os.getenv(key_name, "").strip()
                if not key:
                    continue
                try:
                    if decision_catalog is None:
                        decision_catalog = await catalog(
                            client, base + "/models?output_modalities=decisions", key
                        )
                    if entry.model not in decision_catalog:
                        logger.warning("Skipping unverified decision profile %s", entry.id)
                        continue
                except (httpx.HTTPError, KeyError, TypeError, ValueError, AttributeError):
                    logger.warning("Skipping unavailable decision catalog for %s", entry.id)
                    continue
                decision_routes[entry.id] = DecisionProfile(
                    id=entry.id,
                    model=entry.model,
                    endpoint="openrouter",
                    key=key,
                    allow_adult=bool(entry.allow_adult),
                    verified=True,
                )
                continue
            if entry.endpoint == "custom":
                if not entry.key_env or not entry.base_url:
                    raise ValueError(
                        "Custom routes require a base URL and a dedicated key reference"
                    )
                modes = TEMPLATES[entry.codec]
                routes[entry.id] = Settings(
                    os.getenv(entry.key_env, "").strip(),
                    entry.base_url.rstrip("/"),
                    entry.model,
                    id=entry.id,
                    endpoint="custom",
                    codec=entry.codec,
                    modes=modes,
                    reasoning=modes[0],
                    allow_adult=entry.allow_adult,
                    tasks=tasks,
                )
                continue
            if not allow_hosted:
                continue
            if entry.base_url or entry.key_env or entry.codec != "compatible":
                raise ValueError("Hosted endpoints have fixed roots, credentials and encodings")
            base, key_name, path = HOSTED[entry.endpoint]
            key = os.getenv(key_name, "").strip()
            if not key:
                continue
            if path:
                try:
                    if entry.endpoint not in catalogs:
                        catalogs[entry.endpoint] = await catalog(client, base + path, key)
                    item = catalogs[entry.endpoint][entry.model]
                    modes = controls(entry.endpoint, item)
                except (httpx.HTTPError, KeyError, TypeError, ValueError, AttributeError):
                    logger.warning("Skipping unverified profile %s", entry.id)
                    continue
                codec = entry.endpoint
            else:
                codec = "gemini_openai"
                modes = ("default", *entry.gemini_efforts)
            routes[entry.id] = Settings(
                key,
                base,
                entry.model,
                id=entry.id,
                endpoint=entry.endpoint,
                codec=codec,
                modes=modes,
                reasoning="default",
                allow_adult=entry.allow_adult,
                tasks=tasks,
            )
    return routes, decision_routes


async def load_routes(owner: Settings, transport=None):
    """Chat-only route discovery wrapper. Keeps OpenRouter Decisions separate from chat."""
    routes, _ = await load_all_routes(owner, transport)
    return routes

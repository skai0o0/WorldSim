"""OpenAI-compatible streaming for development. Only public text crosses this module."""

import asyncio
import json
import math
import re
from time import perf_counter

import httpx

from .profiles import wire_fields

SYSTEM = (
    "You are a conversational assistant. Reply naturally and concisely in Vietnamese "
    "unless asked for another language. Respect the user's chosen forms of address. "
    "Do not add stage directions or play other characters unless asked."
)


class StreamError(Exception):
    pass


def public_text(content: str):
    # A raw Gemma channel may span many network frames. Only release it after parsing.
    result = re.sub(
        r"<\|channel>thought\r?\n.*?<channel\|>", "", content, flags=re.DOTALL
    )
    if re.search(
        r"<(?:\||/?(?:think|analysis|channel|reasoning))", result, re.IGNORECASE
    ):
        raise StreamError("unclosed_channel")
    return result.strip()


async def frames(response):
    data = []
    async for line in response.aiter_lines():
        if line.startswith("data:"):
            data.append(line[5:].lstrip(" "))
        elif not line and data:
            yield "\n".join(data)
            data.clear()
    if data:
        yield "\n".join(data)


async def decode(response, publish, metrics, start):
    content = ""
    finish = None
    done = False
    async for raw in frames(response):
        if raw.strip() == "[DONE]":
            done = True
            break
        event = json.loads(raw)
        if event.get("error"):
            raise StreamError("upstream_error")
        model = event.get("model")
        if isinstance(model, str) and re.fullmatch(r"[\w./:-]{1,128}", model):
            metrics["reported_model"] = model
        if usage := event.get("usage"):
            for key in ("prompt_tokens", "completion_tokens", "total_tokens"):
                if type(usage.get(key)) is int:
                    metrics[key] = usage[key]
            tokens = (usage.get("completion_tokens_details") or {}).get(
                "reasoning_tokens"
            )
            if type(tokens) is int:
                metrics["reasoning_tokens"] = tokens
            cached = (usage.get("prompt_tokens_details") or {}).get("cached_tokens")
            if type(cached) is int and cached >= 0:
                metrics["cached_tokens"] = cached
            cost = usage.get("cost")
            if type(cost) in (int, float) and math.isfinite(cost) and cost >= 0:
                metrics["cost_usd"] = cost
        choices = event.get("choices") or []
        if not choices:
            continue
        if len(choices) != 1 or choices[0].get("index", 0) != 0:
            raise StreamError("unexpected_choice")
        choice = choices[0]
        delta = choice.get("delta") or {}
        if delta.get("tool_calls") or delta.get("function_call"):
            raise StreamError("unexpected_tool")
        if any(
            delta.get(k)
            for k in ("reasoning", "reasoning_content", "reasoning_details")
        ):
            metrics["reasoning_seen"] = True
        piece = delta.get("content")
        if piece:
            if (
                finish
                or not isinstance(piece, str)
                or len(content) + len(piece) > 32000
            ):
                raise StreamError("invalid_stream")
            content += piece
            # Never stream an incomplete inline delimiter, including a split opening tag.
            if "<" not in content:
                metrics.setdefault(
                    "first_text_ms", round((perf_counter() - start) * 1000)
                )
                publish(content)
        if reason := choice.get("finish_reason"):
            if reason not in ("stop", "length", "content_filter", "error"):
                raise StreamError("invalid_finish")
            finish = metrics["finish_reason"] = reason
            if finish != "stop":
                raise StreamError("upstream_error" if finish == "error" else finish)
    if not done or finish != "stop":
        raise StreamError("upstream_disconnected")
    answer = public_text(content)
    if not answer or "\x00" in answer:
        raise StreamError("empty_answer")
    metrics.setdefault("first_text_ms", round((perf_counter() - start) * 1000))
    return answer


async def generate(settings, messages, publish, metrics):
    start = perf_counter()
    body = {
        "model": settings.model,
        "stream": True,
        "max_tokens": settings.max_tokens,
        **wire_fields(settings),
        "messages": messages
        if messages and messages[0]["role"] == "system"
        else [{"role": "system", "content": SYSTEM}, *messages],
    }
    try:
        async with (
            asyncio.timeout(120),
            httpx.AsyncClient(
                timeout=httpx.Timeout(60, connect=5),
                trust_env=False,
                follow_redirects=False,
            ) as client,
            client.stream(
                "POST",
                f"{settings.base}/chat/completions",
                json=body,
                headers={
                    "Authorization": f"Bearer {settings.key}",
                    "Accept": "text/event-stream",
                },
            ) as response,
        ):
            if response.status_code != 200:
                raise StreamError(f"inference_http_{response.status_code}")
            if not response.headers.get("content-type", "").startswith(
                "text/event-stream"
            ):
                raise StreamError("invalid_stream")
            return await decode(response, publish, metrics, start)
    except (httpx.TimeoutException, TimeoutError):
        raise StreamError("timeout") from None
    except httpx.HTTPError:
        raise StreamError("upstream_disconnected") from None
    except (ValueError, TypeError, AttributeError, KeyError):
        raise StreamError("invalid_stream") from None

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
    def __init__(self, code, *, metrics=None):
        super().__init__(code)
        self.metrics = metrics or {}


# The final alternative catches unsupported channels and broken Gemma tags.
CHANNEL = re.compile(
    r"<\|channel>thought\r?\n|<channel\|>|<(?:\||/?(?:think|analysis|channel|reasoning))",
    re.IGNORECASE,
)
CONTROL_TAGS = ("<think", "<analysis", "<channel", "<reasoning")


def public_text(content: str, *, codec=None, metrics=None):
    # A closing tag must match exactly one opening tag across the entire stream.
    parts, start, private = [], 0, False
    for marker in CHANNEL.finditer(content):
        tag = marker.group()
        if codec != "gemma4_template":
            raise StreamError("unclosed_channel")
        if not private and tag in ("<|channel>thought\n", "<|channel>thought\r\n"):
            parts.append(content[start : marker.start()])
            private = True
        elif private and tag == "<channel|>":
            if metrics is not None and content[start : marker.start()].strip():
                metrics["reasoning_seen"] = True
            private = False
        else:
            raise StreamError("unclosed_channel")
        start = marker.end()
    if private:
        raise StreamError("unclosed_channel")
    parts.append(content[start:])
    result = "".join(parts).strip()
    tail = result[result.rfind("<") :].casefold()
    if CHANNEL.search(result) or (
        len(tail) >= 3 and any(tag.startswith(tail) for tag in CONTROL_TAGS)
    ):
        raise StreamError("unclosed_channel")
    return result


def record_metadata(event, metrics):
    for field, key in (("model", "reported_model"), ("provider", "upstream_provider")):
        value = event.get(field)
        if isinstance(value, str) and re.fullmatch(r"[\w./:-]{1,128}", value):
            metrics.setdefault(key, value)
    usage = event.get("usage")
    if not isinstance(usage, dict):
        return
    # Providers can repeat cumulative counters. Never add them to earlier frames.
    for key, parent in (
        ("prompt_tokens", None),
        ("completion_tokens", None),
        ("total_tokens", None),
        ("reasoning_tokens", "completion_tokens_details"),
        ("cached_tokens", "prompt_tokens_details"),
    ):
        source = usage.get(parent) if parent else usage
        value = source.get(key) if isinstance(source, dict) else None
        if type(value) is int and value >= 0:
            metrics[key] = value
    cost = usage.get("cost")
    if type(cost) in (int, float) and 0 <= cost < math.inf:
        metrics["cost_usd"] = cost
        metrics["billing_source"] = "usage.cost"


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


async def trailing_usage(stream, metrics):
    # A failed completion can still have a final accounting frame. Bound the wait
    # and ignore all subsequent choices, including any apparent recovery.
    try:
        async with asyncio.timeout(0.5):
            for _ in range(4):
                raw = await anext(stream, None)
                if raw is None or raw.strip() == "[DONE]":
                    return
                event = json.loads(raw)
                if isinstance(event, dict):
                    record_metadata(event, metrics)
    except (TimeoutError, httpx.HTTPError, ValueError, RecursionError):
        return  # Preserve the original failure.


async def read_completion(stream, publish, metrics, start):
    content = ""
    finish = None
    async for raw in stream:
        if raw.strip() == "[DONE]":
            if finish == "stop":
                return content
            break
        try:
            event = json.loads(raw)
        except (ValueError, RecursionError):
            raise StreamError("invalid_stream") from None
        if not isinstance(event, dict):
            raise StreamError("invalid_stream")
        record_metadata(event, metrics)
        if event.get("error") is not None:
            raise StreamError("upstream_error")
        choices = event.get("choices", [])
        if not isinstance(choices, list):
            raise StreamError("unexpected_choice")
        if not choices:
            continue
        if len(choices) != 1 or not isinstance(choices[0], dict):
            raise StreamError("unexpected_choice")
        choice = choices[0]
        index = choice.get("index", 0)
        if type(index) is not int or index != 0:
            raise StreamError("unexpected_choice")
        if choice.get("error") is not None:
            raise StreamError("upstream_error")
        if finish:
            raise StreamError("invalid_stream")
        delta = choice.get("delta", {})
        if not isinstance(delta, dict):
            raise StreamError("invalid_stream")
        if delta.get("tool_calls") or delta.get("function_call"):
            raise StreamError("unexpected_tool")
        if any(
            delta.get(k)
            for k in ("reasoning", "reasoning_content", "reasoning_details")
        ):
            metrics["reasoning_seen"] = True
        piece = delta.get("content")
        if piece is not None and piece != "":
            if not isinstance(piece, str) or len(content) + len(piece) > 32000:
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
    return None


async def decode(response, publish, metrics, start, *, codec=None):
    metrics.setdefault("reasoning_seen", False)
    request_id = response.headers.get("x-request-id")
    if request_id and re.fullmatch(r"[a-zA-Z0-9_.:-]{1,128}", request_id):
        metrics["request_id"] = request_id
    stream = frames(response)
    try:
        content = await read_completion(stream, publish, metrics, start)
    except StreamError:
        await trailing_usage(stream, metrics)
        raise
    if content is None:
        raise StreamError("upstream_disconnected")
    answer = public_text(content, codec=codec, metrics=metrics)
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
            return await decode(response, publish, metrics, start, codec=settings.codec)
    except (httpx.TimeoutException, TimeoutError):
        raise StreamError("timeout") from None
    except httpx.HTTPError:
        raise StreamError("upstream_disconnected") from None
    except (ValueError, TypeError, AttributeError, KeyError):
        raise StreamError("invalid_stream") from None

# Inference contracts

[Architecture](architecture.md) · [Endpoint profiles](../examples/inference-profiles.json) · [Sample chat](../examples/chat-trace.json) · [Sample decision](../examples/decision-request.json)

**Implementation status.** M1 binds [server profiles](../server/profiles.py) to [chat streaming](../server/inference.py) and a separate [bounded choice adapter](../server/decisions.py). The [development guide](development.md#additional-routes) explains the runtime configuration. Hosted integrations have offline coverage and remain unverified live.

### Development route

Use `owner_chat` on `owner_inference` for M0. Allow only the endpoint IDs in `defaults.development_endpoint_ids` for live development traffic. Keep hosted chat and decision requests in offline fixtures during development. Missing credentials or unavailable models must never trigger a call to another endpoint.

- Use [backend environment settings](../.env.example) and supply `WORLDSIM_INFERENCE_API_KEY` privately. Keep one active key. Do not cycle through alternate credentials after a failed request.
- Use `http://127.0.0.1:8765/v1` on the inference host. Use the owner's public HTTPS URL only through an explicit configuration change. Keep the direct PolyStrata service on port 8766 separate from the WorldSim chat API.
- Use the exact catalog ID `google/gemma-4-26B-A4B-it` unless `WORLDSIM_INFERENCE_MODEL` overrides it. Verify family, codec and controls again when the binding changes. Keep requested and reported model IDs separate.

**Direct check, 2026-12-18.** Authenticated `GET /models` returned two Gemma entries. Two independent `POST /chat/completions` requests sent a fictional Vietnamese message to the loopback service. Both returned HTTP 200 with SSE and a final `[DONE]`. Both reported `gemma-4-26b-a4b-hauhaucs-balanced`. The underlying weights and alias mapping remain unverified.

| Request | Result |
|---|---|
| Default reasoning, 128 maximum tokens | `reasoning_content` was present. The stream ended with `length` and no answer. Reject this turn |
| `chat_template_kwargs.enable_thinking=false`, 512 maximum tokens | 21 nonempty content chunks, zero nonempty reasoning chunks and `stop`. The answer contained Vietnamese address terms and mentioned the deposit |

Use the second configuration as the initial chat preset. These observations verify one transport path. The two requests changed both the token budget and the reasoning setting. They do not establish model quality, instruction fidelity or the independent effect of either change.

**M1 browser check.** An isolated browser session selected two catalog entries in one conversation. The test checked the server's persisted request options, the presence of private stream fields, the model label on each turn after reload and the layout at mobile width.

| Requested catalog ID | Thinking | Output limit | Reasoning observed | Turn duration |
|---|---|---:|---|---:|
| `hauhaucs/gemma-4-26b-a4b-uncensored` | Off | 768 | No | 596 ms |
| `google/gemma-4-26B-A4B-it` | On | 2048 | Yes | 1919 ms |

Both responses reported `gemma-4-26b-a4b-hauhaucs-balanced`. Keep both identifiers in the turn inspector. Treat this as verification of two request configurations on one server. The test does not establish that different weights were loaded. The two prompts differ, so these individual durations cannot isolate the latency cost of reasoning.

### Local profile check

On 2026-12-19 the [Chrome test](../client/tests/profiles.mjs) exercised every reasoning mode advertised by both configured profiles on `owner_inference` at loopback port 8765. The build used schema `0007_creator_trials` and the `gemma4_template` adapter in [inference.py](../server/inference.py), Git blob `8bd6f3de6271`. The six prompts were short Vietnamese questions in one fictional conversation.

| Requested model | Mode | Sent enable_thinking | Limit | Reasoning signal | Total tokens | Time | Status |
|---|---|---|---:|---|---:|---:|---|
| `hauhaucs/gemma-4-26b-a4b-uncensored` | Off | false | 768 | No | 81 | 1,475 ms | Passed |
| `google/gemma-4-26B-A4B-it` | On | true | 2,048 | Yes | 307 | 1,996 ms | Passed |
| `google/gemma-4-26B-A4B-it` | Off | false | 768 | No | 146 | 775 ms | Passed |
| `google/gemma-4-26B-A4B-it` | Default | omitted | 2,048 | Yes | 302 | 1,740 ms | Passed |
| `hauhaucs/gemma-4-26b-a4b-uncensored` | On | true | 2,048 | Yes | 337 | 1,735 ms | Passed |
| `hauhaucs/gemma-4-26b-a4b-uncensored` | Default | omitted | 2,048 | Yes | 434 | 2,232 ms | Passed |

All six turns ended in `stop` and reported `gemma-4-26b-a4b-hauhaucs-balanced`. The underlying weights remain unverified. Each stored turn retained its original model and controls across reload. The inspector showed the reasoning signal without channel contents and preserved the two distinct model labels in context. Cost was unavailable throughout. These single observations include different history lengths. Recheck the default after any server change. Hosted and additional endpoints remain unverified live.

## 1. Select a route

Resolve each task to one allowed profile. A profile identifies the endpoint, protocol, model ID, encoding rules, supported controls, stream format and data policy. Keep model family separate from the server's wire format. For example, a Qwen model behind OpenRouter uses the OpenRouter codec. A Qwen server that implements the reference template can use the Qwen codec.

| Connection | API root | Model discovery and operation |
|---|---|---|
| [OpenRouter](https://openrouter.ai/docs/api_reference/overview) | `https://openrouter.ai/api/v1` | `GET /models` and streaming `POST /chat/completions`. Use a separate [Decisions API](https://openrouter.ai/docs/guides/features/decisions) client |
| [Venice](https://docs.venice.ai/api-reference/endpoint/chat/completions) | `https://api.venice.ai/api/v1` | `GET /models?type=text` and streaming `POST /chat/completions` |
| Owner inference | `http://127.0.0.1:8765/v1` locally or `https://inference.skai0o0.id.vn/v1` remotely | OpenAI-compatible chat. The local development profile is the default. Verify the remote route independently |
| Additional servers | One complete API root per entry | Clone a compatible profile, set its independent credential reference and use a discovered or manually pinned model ID |
| [Google AI Studio](https://ai.google.dev/gemini-api/docs/openai) · optional | `https://generativelanguage.googleapis.com/v1beta/openai` | Gemini API key and OpenAI-compatible `POST /chat/completions`. Verify the chosen Gemini model separately |

**Configuration.** Use [chat-profiles.json](../examples/chat-profiles.json) for additional runtime bindings. The larger [design catalog](../examples/inference-profiles.json) illustrates the full task list. Trim a trailing slash and preserve the API path prefix. A local chat request goes to `http://127.0.0.1:8765/v1/chat/completions`. Do not append another `/v1`. An absent optional key or model disables only that profile. If a server has no model catalog, use an explicit model ID and a capability test with fictional text.

**Changing servers.** Update `WORLDSIM_INFERENCE_BASE_URL` and the appropriate model binding, review authentication for the new origin, then reload server settings. For a second server, add another endpoint ID and profile. Invalidate verification and capability caches when the URL, model, deployment version or adapter changes. Pin the configuration version for an active turn. A user changing settings must not change an in-flight request.

**Credentials and data.** Store bearer keys only on the backend, scoped to the approved origin. Explicitly configure unauthenticated local deployments. Never accept arbitrary target URLs, raw headers or provider JSON from a chat command. Disallow credential forwarding on redirects. Keep credentials out of Vite variables, database snapshots and traces. Approve external processing per task and data class. Disable cross-endpoint fallback by default. For OpenRouter, use [provider routing](https://openrouter.ai/docs/guides/routing/provider-selection) to require requested parameters, restrict upstream providers when required and disable unapproved fallback. A private route failure leaves the task pending or failed.

**Later bindings.** Test owner-hosted Gemma for expression and [Qwen4 35B A3B](https://openrouter.ai/qwen/qwen4-35b-a3b) for planning when available. Keep [OpenRouter Gemma](https://openrouter.ai/google/gemma-4-26b-a4b-it) and [DeepSeek V4.1 Flash](https://openrouter.ai/deepseek/deepseek-v4.1-flash) for separately enabled provider comparisons. Each model ID is scoped to its endpoint.

## 2. Reasoning controls and decoding

Use one requested mode per call. The UI shows only controls with evidence of support. Record the requested choice, the exact safe fields sent and the provider-reported result where available. An accepted request alone cannot prove how much computation occurred.

| Internal mode | Behavior |
|---|---|
| `default` | Omit reasoning overrides and display the provider default as unknown if undisclosed |
| `off` | Send a verified disable control. Reject the choice before dispatch for mandatory or unknown support |
| `on` | Enable with the route's verified default. Do not fabricate an effort level |
| `effort` | Require one value accepted by this model on this endpoint |
| `budget` | Require a supported positive reasoning token limit and reserve space for the visible answer |

Keep reasoning visibility independent from reasoning computation. The browser can show a reasoning phase when the provider signals one, associated usage when reported and time to first visible text. Private thinking, signatures, encrypted blocks and placeholders stay out of the UI, application logs, model history and stored traces. This first design supports text without tools. A route requiring private reasoning replay needs its own protocol review before use.

### Provider contracts

| Adapter | Request controls | Response handling |
|---|---|---|
| [OpenRouter](https://openrouter.ai/docs/guides/best-practices/reasoning-tokens) | Inspect `reasoning` metadata on the catalog model, including `mandatory`, `supported_efforts`, `default_enabled` and `supports_max_tokens`. Use a supported `reasoning.enabled`, `reasoning.effort` or `reasoning.max_tokens`. `reasoning.exclude` hides output while reasoning may still run | Read `delta.content` for the answer. Treat `delta.reasoning` and `delta.reasoning_details` as private, even when content appears in the same chunk |
| [Venice](https://docs.venice.ai/guides/features/reasoning-models) | Read `model_spec.capabilities` including `supportsReasoningEffort`, `reasoningEffortOptions` and `defaultReasoningEffort`. Use `reasoning.effort` or `reasoning.enabled=false` where supported. Only send the value `none` if advertised | Separate `delta.reasoning_content` from `delta.content`. An encrypted placeholder is private too. Record the Venice system prompt setting for comparisons |
| [Gemini OpenAI compatibility](https://ai.google.dev/gemini-api/docs/openai) | Map `reasoning_effort` for the specific Gemini model. Avoid combining it with native thinking settings | Accept only verified public content. Test this endpoint independently of Gemma |
| Generic compatible | Begin with `model`, `messages` and `stream`. Enable extensions only after verifying the deployment | Pin the server's channel format. If the separation is unknown, disable user traffic until a fictional probe passes |

### Family-specific contracts for compatible deployments

These are example encodings for servers that actually implement the listed protocols. The [profile examples](../examples/inference-profiles.json) include the exact wire fields. SDK options such as `extra_body` are merged into the JSON body by the SDK.

| Family | Controls for a verified deployment | Stream to expect and test |
|---|---|---|
| [Qwen4-35B-A3B](https://huggingface.co/Qwen/Qwen4-35B-A3B) | Reference serving example uses `chat_template_kwargs.reasoning_effort` with `off`, `low`, `high` or `xhigh`. Set `preserve_thinking=false` on supported stateless profiles. The reference default preserves thinking | Recognize private `reasoning_content` or `reasoning` deltas and separate answer `content`. Direct answers can occur at nonzero effort |
| [Gemma 4 26B A4B IT](https://gemma.ai/get-started/capabilities/thinking/) | A compatible [vLLM deployment](https://docs.vllm.ai/projects/recipes/en/stable/Google/Gemma4.html) uses `chat_template_kwargs.enable_thinking` and the Gemma 4 reasoning parser. Start with thinking off for brief dialogue | Prefer server-separated fields. A raw template may include `<\|channel>thought\n` through `<channel\|>`, including an empty block. Enable raw parsing only for an identified, tested template |
| [DeepSeek V4.1 Flash](https://api-docs.deepseek.com/guides/thinking_mode/) | The native chat protocol uses `thinking.type` set to `enabled` or `disabled`. With thinking on, use `reasoning_effort` of `low`, `high` or `max`. Do not send native fields through OpenRouter | Native streams split `reasoning_content` and `content`. Text-only history contains final answers. Tool-enabled conversations have additional replay requirements |

### Stream handling

1. Decode UTF-8 incrementally and buffer full SSE events across network reads. Ignore keep-alive comments. Parse errors even after HTTP success. Follow the [OpenRouter stream contract](https://openrouter.ai/docs/api_reference/streaming) for errors after the first token.
2. Accept one completion choice. Parse all fields independently so a mixed chunk can contribute valid public text exactly once. A role-only delta, an empty choice list with usage or a private placeholder contributes no answer. Never serialize unknown provider objects as text.
3. For a verified inline format, keep candidate delimiter prefixes across chunks. Hold the entire answer for raw templates until the private channel closes cleanly. Reject malformed framing, unfamiliar channels and unfinished delimiters. For already separated formats, forward only verified text as provisional M0 drafts. Simulation output always waits for full validation.
4. Require a supported successful finish and the endpoint's expected stream terminator. Reject truncation, errors, unexpected tools, an empty answer and a broken stream. Clear provisional text. Capture usage on the failure event. After a protocol failure, read up to four trailing data events within 500 ms for accounting only. Stop at the terminator, disconnect or caller deadline. A late completion cannot replace the failure. Cancellation preserves the counters already received.
5. Normalize input, output, reasoning and cached token counts separately. Reasoning can already be included in output. Keep missing usage, cost and timings null. Record the model returned, upstream provider, request ID, first visible text time, total latency and billing source where available. Measure local compute separately.

## 3. OpenRouter Decisions

For a bounded choice, consult the [Decisions guide](https://openrouter.ai/docs/guides/features/decisions) and query `GET /models?output_modalities=decisions`. Verify support for the selected question type. Use the documented `typesafe/jev-1.14` as a candidate. Gemini Decisions and Microsoft Decision remain comparison candidates pending a verified compatible listing or a dedicated adapter.

Send the [sample request](../examples/decision-request.json) as JSON to `POST https://openrouter.ai/api/v1/decisions`. It contains a model, a narrowly scoped state and a question map. Each `choice` criterion maps an allowed ID to its meaning. Keep different residents' evidence in separate requests. Chat history, chat reasoning settings and SSE options have no place in this body.

A synthetic response excerpt for the sample is

```json
{
  "answers": {
    "next_action": {
      "type": "choice",
      "choice": "request_delay_until_evening"
    }
  }
}
```

Require the exact expected question IDs, type and an allowed choice. Validate probabilities and confidence when returned. If the task requires a calibrated distribution and none is available, abstain. Record reported `usage.input_tokens`, `usage.output_tokens` and `usage.cost`. Treat a capability error as a configuration failure. A selected `defer_reply` is a social choice. A selected `uncertain`, an unsupported model or a timeout leaves the choice unresolved.

## 4. Choosing the smallest request

Use local rules for deterministic checks. Send one eligible option set to a decision model only if judgment is needed. If options are insufficient, send the permitted evidence to one logic model. Run a writer only when an approved act requires wording. The application rechecks each proposal before committing it. Budget and filter the [whole request](context.md), including instructions and output allowance.

In the sample decision, Mai may ask Vy to delay. The service checks whether the proposed message is still relevant, selects approved meanings and supplies the writer with the sisters' address pair and the line being answered. Mai's private reason stays out of the writing request. The resulting message changes neither Vy's intentions nor the payment balance.

## 5. Contract tests

Use the [synthetic streams](../examples/stream-cases.json) to check the adapter boundary. Each case contains decoded data events and a separate flag for the SSE terminator. For transport tests, encode each event as an SSE data frame, add keep-alive comments and split the UTF-8 bytes at different offsets. The sample usage values are invented for arithmetic checks. The first case reports 13 output tokens including 3 reasoning tokens. Count 13 output tokens in total.

| Case | Pass condition |
|---|---|
| Endpoint changes or missing credentials | Preserve the full API prefix. No inherited credentials, requests to an unapproved origin or automatic paid retries |
| Catalog lacks the requested control | Disable that setting or reject the override before a model call. Default mode still works on a verified profile |
| Stream split at every byte of a Vietnamese line and a Gemma marker | Exact public Unicode text, zero private fragments. Reject nested, incomplete and mismatched channels. Only the verified Gemma codec accepts inline thought blocks. Only nonempty blocks count as an observed signal |
| Private delta, mixed delta, empty thought, direct answer, encrypted placeholder | Collect the complete answer once. No thinking in browser events, stored messages, trace metadata or subsequent prompts |
| Usage-only event, keep-alive, missing usage or reasoning consuming the output budget | Retain valid cumulative counters once, including a charge of zero. Ignore negative and mistyped counters. Preserve the original failure when the accounting stream stalls. Empty or truncated replies cannot commit |
| Midstream error, cancellation or reconnect after success | No partial assistant message. Recover a committed result without another generation |
| Decision returns a wrong type, unknown option, missing question, invalid probability or unsupported capability | No invented action. Record the cause and apply an allowed local policy |
| Same family on two providers | Use each provider's own fields and parser. Record the two independent verification results |

Run recorded synthetic streams in automated tests first. Then test each configured endpoint using fictional text, a default setting and each advertised override. Save only sanitized outcomes. Label each route **unverified**, **passed** or **failed** with date, deployment and adapter version.

## 6. Task routing (`server/routing.py`)

M6 adds `TaskRouter` to map `writer`, `logic`/`interpreter`, `decision`, and `chat` independently without hardcoded loopback URLs:

- `WORLDSIM_INFERENCE_BASE_URL` / `WORLDSIM_OWNER_ALLOWED_URLS` — allow explicit HTTPS self-hosted endpoints for `owner_inference` (defaulting `allow_adult=True`).
- `WORLDSIM_WRITER_PROFILE` / `WORLDSIM_LOGIC_PROFILE` — point `writer` and `logic` to the same self-hosted Gemma 4 endpoint initially, or switch `logic` to a `qwen4_template` profile by config alone.
- `WORLDSIM_DECISION_MODELS` / `WORLDSIM_DECISION_PROFILES` / `WORLDSIM_DECISION_STRATEGY` — rotate across verified OpenRouter Decisions models (e.g. `typesafe/jev-1.14`, `microsoft/microsoft-decision-1.1`) using `"pinned"`, `"round_robin"`, `"ab_session"`, or `"local_only"`. The OpenRouter Decisions catalog is cached once during `load_all_routes()`.
- `sensitivity="adult_private"` restricts dispatch strictly to profiles with `allow_adult=True` (`adult_decision_profile` defaults to `logic_profile`), returning `adult_route_unavailable` rather than falling back to non-adult hosted endpoints.
- Inspect active key-free routing metadata at `GET /api/routing`. Run live paired trials with `python -m scripts.paired_trial live --decision-models typesafe/jev-1.14,microsoft/microsoft-decision-1.1`.

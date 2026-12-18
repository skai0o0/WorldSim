# Architecture and delivery

[Overview](../README.md) · [Inference contracts](inference.md) · [Example chat trace](../examples/chat-trace.json) · [Conversation checks](gap-review.md)

**First demo.** Start a local session, send a Vietnamese message, see the answer arrive, ask a follow-up, refresh and inspect both turns. Disconnect during a third reply and recover without duplicating the request. One configured chat model is enough. The simulation first appears in M2.

## 1. Runtime

| Boundary | Choice | Owns |
|---|---|---|
| Browser | React, Vite, TypeScript | Conversation list, composer, provisional text, stop control, turn inspector, later the map and character state |
| API | Python, FastAPI, Pydantic | Validate commands, resolve the session, publish OpenAPI types and serve server-sent events (SSE) |
| Application | One Python process with separate chat, inference and later simulation modules | Sequence work, build context, check results and authorize writes |
| Inference | Async HTTP client with explicit request and stream adapters | Resolve one backend profile per task, handle timeouts and normalize provider responses |
| Persistence | Local PostgreSQL, SQLAlchemy 2, psycopg 3 and Alembic | Transactions, constraints, history, trace metadata, schema upgrades and later world revisions |

Use the same PostgreSQL migrations in development and integration tests. Accept a server-side database URL for an existing local installation or a local container. Use a disposable test database. Bind the local stack to loopback, with Vite proxying `/api` to FastAPI. Generate TypeScript contracts from OpenAPI and test the SSE event types against the same Pydantic schemas.

Start with one FastAPI worker and a supervised task per active conversation. PostgreSQL holds the durable turn status. A browser connection only observes a task. Keep model calls outside transactions. Move work into a separate process only when measured concurrency or restart requirements warrant it. No separate broker, vector database or GPU service is required for M0.

## 2. The first data pipeline

```mermaid
sequenceDiagram
    participant UI as React
    participant API as FastAPI
    participant DB as PostgreSQL
    participant LLM as Selected endpoint
    UI->>API: POST text, client_turn_id, expected_revision
    API->>DB: Reserve turn and save user message
    API-->>UI: 202 with turn_id and events URL
    UI->>API: Subscribe to turn events
    API->>DB: Read completed history at the pinned revision
    API->>LLM: Stream one scoped chat request
    loop While generating
        LLM-->>API: Provider event
        API-->>UI: Stage or clean provisional text
    end
    API->>API: Check termination and answer
    API->>DB: Commit reply, revision and terminal event together
    API-->>UI: Final message ID and revision
```

The subscription can start after generation begins. Send the current status and any available draft on connect. A late subscriber to a completed turn reads the committed result.

| Stage | Input and operation | Inspectable output |
|---|---|---|
| `accept` | Verify session, text, idempotency key, route permission and revision | Turn ID, user message ID and base revision |
| `context` | Read only complete earlier exchanges in this conversation. Add the current user message once | Included message IDs, omitted count, template version and input estimate |
| `route` | Resolve the selected profile, privacy policy, model, capability snapshot and budget | Requested and effective controls, route version and allowed request fields |
| `generate` | Decode provider events, separate private reasoning from answer text and check errors | Time to first visible text, provisional answer, finish status, usage and billed cost if available |
| `validate` | Require a clean finish, nonempty text, valid channel separation and current authorization | Check names, outcomes and any failure code |
| `commit` | Compare revision and active turn, append the answer once, advance revision and finish the turn | Durable message ID, new revision and terminal status |

Clicking a turn opens its stages in order. Show the input references, transformation, output references, elapsed time, status and safe error code at each step. Mark skipped work and its reason. An authorized local developer may reconstruct a redacted request preview from retained messages and the pinned template. Distinguish a reconstruction from an exact captured request. Store neither raw HTTP bodies nor private reasoning in traces. The [fixture](../examples/chat-trace.json) includes synthetic payloads for design review only.

## 3. API and storage

| Method and path | Contract |
|---|---|
| `GET /api/profiles` | Return available profile IDs, display names, allowed models and supported controls |
| `POST /api/conversations` | Create an owned conversation with a chat profile and revision 0 |
| `GET /api/conversations` | List the current owner's conversations |
| `GET /api/conversations/{id}` | Return history including failed inputs with status, current revision and active turn ID |
| `POST /api/conversations/{id}/turns` | Accept text, client turn ID and expected revision. A permitted profile override applies to this turn only |
| `GET /api/turns/{id}/events` | Stream a snapshot followed by stage, draft and terminal events. Support reconnection |
| `GET /api/turns/{id}/trace` | Return the authorized stage history with redacted diagnostics |
| `POST /api/turns/{id}/cancel` | Request cancellation. Return the actual terminal state if already finished |

Keep IDs, references, order, time, status and frequently filtered fields in typed columns. Use JSONB for varying, validated metadata such as optional usage details. Index actual access paths. Avoid one database row per property or streamed token.

| M0 relation | Key data and constraints |
|---|---|
| `conversations` | ID, owner, default profile, revision, creation and update times |
| `turns` | Conversation ID, client turn ID, request fingerprint, base revision, status, timestamps, profile snapshot without credentials. Unique per conversation and client turn ID. Partial unique index for one queued or running turn per conversation |
| `messages` | Conversation ID, turn ID, position, role and text. Unique position per conversation and one message per turn and role for M0. Enforce matching conversation ownership through foreign keys |
| `turn_stages` | Turn ID, increasing sequence, stage, status, timestamps, safe references, metrics and error code. Unique per turn and sequence |

Order history by position. Advance the **completed exchange revision** once per successful reply. Retain failed user inputs for the UI and exclude them from future model history. Later world revisions advance per committed event group independently of the chat revision.

## 4. Failure and recovery

1. Lock the conversation briefly and check for the client turn ID **before** checking the revision. Return the original turn for an identical retry. Changed payload under the same key, another active turn or a stale new command returns a conflict. Reserve the turn and user message atomically.
2. Treat draft text as replaceable. Give durable stages a sequence number and use a per-turn draft offset for live updates. On reconnect, replace the browser draft with a fresh snapshot, then apply later events once. A missing offset triggers another snapshot. Disconnecting never submits a new turn.
3. On cancellation, close the upstream request when possible. Serialize cancellation and commit under the same lock. The first terminal transition wins. Discard late chunks. A provider may still charge for attempted work.
4. On a timeout, malformed stream, partial answer or validation error, record the failed stage and clear the draft. Keep the revision unchanged. After a service restart, reconcile committed turns first and mark orphaned active turns interrupted. An explicit retry creates a new client turn ID linked to the failed attempt. An uncertain provider outcome never triggers automatic resubmission.
5. Store the successful answer, updated revision, final stage and terminal status atomically. A disconnect after this transaction requires only a read. The guarantee is one committed effect per command. External inference billing can remain uncertain after a network failure.

## 5. How chat becomes a simulation

Keep the command, trace and recovery contracts. Give simulation turns their own event history and participant views. Raw participant commands, narrator output, observations and private messages have different audiences. Never reuse the M0 conversation transcript as universal resident memory.

| Simulation stage | Example at the counter | New durable data |
|---|---|---|
| Interpret and plan | Resolve Vy's quoted reply to cô Sáu, then an action and a private message to Mai. Prepare the whole proposed sequence before reactions | Owner, branch, plan steps, dependencies and stop conditions |
| Check and execute one step | Validate identity, address, current place, available phone and time. Stop at the first blocked step | Ordered world events, revision, affected state and pending work in one transaction |
| Distribute observations | Huy hears speech. He sees no message text. Mai learns the words only when they become accessible | Evidence per observer, channel and time |
| Choose a reaction | Start with rules. Use one bounded decision or a short logic request only where needed | Permitted options, selected attempt, evidence references, timing or explicit deferral |
| Write and validate | Supply the writer with the approved meaning, voice, visible scene and address. Check the complete draft before anyone sees it | Delivered language and audience, or an operational failure |
| Refresh and pause | Serve cards, map and conversation at the same revision. Wait for another action at +24 seconds | Current projections, scheduled work and the next participant control point |

Loop through due steps and reactions in [simulated order](turn-taking.md). An approved plan does not guarantee future success. An earlier committed send survives a missing key or a restart. Add a unique effect key per branch, turn and step. Recheck actor, authority and revision before every commit. Persist sources, accepted decisions and rule versions for replay. Wall time, browser reconnections and model latency advance no simulation clock.

In M0 a clean text stream can appear as a provisional answer. In a world, show generation progress while buffering speech, messages and narration until checks pass. Publish only perceptible, committed material. The [user panel](character-state.md), authorized developer inspector and individual resident inputs are separate views.

## 6. Build order and acceptance

Every increment ends with a live demonstration, an inspectable example turn and a repeatable failure test. Keep earlier checks in the suite. A fixture can verify plumbing. A real endpoint must pass before labeling a route operational.

### First implementation backlog

| Order | Smallest demonstrable change | What to inspect |
|---|---|---|
| M0.1 | Start PostgreSQL, migrate an empty database, create a conversation and send one real message through FastAPI to one chat model | The submitted user line, returned text and both database rows share the same turn ID. Reload through the API |
| M0.2 | Add the React conversation list, composer and history. Send a follow-up that depends on the first reply | Refresh the page. Verify ordering and that the new request contains the earlier pair exactly once |
| M0.3 | Stream clean answer text and expose the six stages through the turn inspector | Compare the selected profile, redacted input, draft and committed answer. Show any missing timing or usage as unknown |
| M0.4 | Add stop, reconnect, conflict handling and restart tests | Submit the same command twice, interrupt a stream and restore the session. Check the call count and final rows after each case |

Include the turn key, atomic writes and stage records in M0.1. M0.3 makes them visible. Keep the first screen limited to chat and an optional turn inspector. The GM, character editor and provider comparison screen can wait for their own demonstrations.

### Milestone gates

| Stage | Build in order | Demonstrate before moving on |
|---|---|---|
| M0 | Local database migration → one FastAPI turn → [self-hosted Gemma](inference.md#development-route) → React history and stream → trace and recovery | Two real Vietnamese exchanges, one call per new turn, reload, duplicate POST, concurrent tab, cancellation, lost connection and server restart. A failing stream adds no assistant message |
| M1 | Add OpenRouter, Venice and additional compatible profiles. Exercise hosted protocols, including Decisions, with offline fixtures in development. Google AI Studio is optional | Change a URL or model without a code change. Show supported controls and rejected settings. Run the [protocol checks](inference.md#5-contract-tests) and record live results separately for each explicitly enabled route |
| M2 | Introduce one rice shop scene, character state, a GM plan, deterministic execution and evidence filtering | Replay the [counter conversation](../examples/turn-trace.md). Test the two audiences, a missing key, read receipts off and an ambiguous reply. Inspect the exact stop point and scoped evidence |
| M3 | Add resident decisions, interruption, silence, validated expression and turn scheduling | Compare a spoken interruption with an explicit stop condition. Run the +24 and +54 second cases. Changing a hidden fact must leave uninformed packets identical |
| M4 | Add schedules, needs, memory, promises, relationships and deferred history | Six adults, three places, seven simulated days. Replay from a snapshot without new inference. Demonstrate a corrected belief and an unresolved promise |
| M5 | Add creator tools, a second world, larger runs and release checks | 24 adults, eight places, 30 simulated days. Publish measured latency, quality, coverage, failure and cost against the [alpha targets](evaluation.md) |

For each demo record the build and schema version, input fixture, route and model version, expected result, actual trace, unexplained differences and next correction. Use fictional data until a route's processing policy has been reviewed. Estimate later work after M0 measures the cost and reliability of the basic loop.

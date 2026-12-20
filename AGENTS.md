# WorldSim agent instructions

These instructions apply to the whole repository. Preserve the decisions below across milestones. Change a settled product rule only when the user explicitly revises it. Update the relevant design document, implementation and regression tests together. Treat proposals, example timings and candidate models as such.

## Product and language

- Build an open social simulation governed by creator-defined rules. Residents have limited perception, ongoing lives, goals, secrets, relationships and the freedom to refuse, wait, leave or stay silent. Give the participant no narrative priority. Avoid scripted outcomes, RPG progression and rewards for pursuing someone.
- The participant controls one resident's intentions. Never invent that resident's motives, feelings, replies or consent. Treat affection, trust, attraction and friction separately. A score, silence or prior closeness cannot authorize intimacy. Respect present boundaries and withdrawal.
- Write project files, documentation, comments, technical prompts, identifiers, enum values and JSON keys in English. Use short English kebab-case document and fixture names, snake_case data fields and stable IDs. Keep names in display data. Never transliterate Vietnamese phrases into code or filenames.
- Keep the user interface, resident voices, dialogue examples and language fixtures in natural Vietnamese with diacritics. Preserve participant wording. Use context-appropriate pronouns, omissions and regional speech. Avoid canned gestures, mind reading and exposition. Use original UI and prose. Reference images describe information needs only.
- Keep each resident's regional register consistent across a line, including fallback wording. At the rice shop, use coherent Southern Vietnamese for cô Sáu, Huy and Mai. Avoid pairing “Thế” with “hông” in cô Sáu's voice. Preserve quoted speech and participant input. A different setting can have different voices.

## World authority and knowledge

- The service owns time, permissions and durable changes. The GM interprets input and proposes steps. Models propose bounded choices or wording. Validate every effect in the simulation core.
- Bind the session, branch, role and controlled resident on the server. Recheck ownership, revision, physical capability, resources, access, audience and conditions at execution. Keep authorization errors outside the fiction.
- Use one committed revision for the map, cards, narrative and model context. Include time, zone, posture, activity, expression, gaze, clothes and held objects when relevant. Leave unknown fields unknown. The user may inspect all character cards. A resident can access only their own state and evidence available to them.
- Separate world facts, observations, reported claims, beliefs and intentions. Preserve source, observer, channel, time and uncertainty. A spoken location never moves a person. Track actual zone, reach, mentioned place, believed position and communication channel separately.
- Apply [Deferred Truth](docs/history.md). Leave unsimulated history open until a concrete consequence requires verification. Check established evidence and withhold only unsupported effects. A claimed promise of five million đồng proves that someone made a claim. It establishes no debt, deception or missing memory. Never invent retroactive witnesses or run a permanent investigation.
- Filter evidence by resident **before** retrieval, summarization and ranking. Never feed a shared transcript, owner inspector, hidden plan, future event or private draft into a resident's context. Every model gets the smallest sufficient packet for its task. Preserve negation, uncertainty, commitments and authorized address terms.
- Keep a report's immediate speaker separate from its original source. Count shared origins only when the listener has that attribution. An unknown origin supplies no independent confirmation. An unobserved obstacle can block an attempt when reached, without informing anyone in advance.

## Turn processing

1. Parse raw input before Markdown. Double quotes mark words. Accept straight and curly quotes. `*action*` and `**action**` mark actions. Keep quoted thoughts private. Never silently turn malformed or unmarked text into speech.
2. Plan the complete intended sequence before producing a reaction. Match planning effort to semantic complexity. Resolve the speaker, addressee, third-person references, channel, order, overlap and explicit conditions from context. If plausible interpretations change delivery, pause for clarification before the affected effect.
3. Resolve Vietnamese self-terms and address terms directionally for the current pair, setting, channel and audience. Respect explicit corrections and accepted usage. Distinguish the named person from the listener. Keep device owner, account and actual author separate when uncertain.
4. Execute in simulated order. Stop at the first blocked step. Preserve earlier committed effects and the remaining intent. Advance time only through authorized actions, waits or explicitly requested bounded runs. Typing, model latency, inspection, reloads and time away consume zero simulated seconds. Never take over the participant on disconnect.
5. Distribute only perceptible evidence at each event. Recheck range, visibility and attention as people move. Distinguish composing a draft, sending, delivery, notification, preview, read and receipt. A draft alone creates no report, alert or reaction. A bystander seeing a phone learns neither contact nor message text.
6. Let each affected resident independently consider their own evidence, obligations, availability and privacy. Schedule by simulated time with stable tie-breaking. Recheck stale bids and disclosure before speaking. Respect ordinary interruptions while preserving the participant's queued intent. Stop on an explicit condition only when its specified cue is perceived.
7. Validate the complete line against speaker, audience, channel, approved meaning and address before publication. Keep service failures distinct from deliberate silence. Never publish partial output, rejected drafts or hidden reasoning.
8. Commit each step, state, evidence, pending work and trace atomically. Use idempotency keys and revisions. Release database connections during inference and revalidate before committing. A retry cannot repeat a committed effect. Reconcile interrupted work from durable state.

See [conversation](docs/conversation.md), [turn taking](docs/turn-taking.md), [character state](docs/character-state.md) and [model context](docs/context.md).

## Engineering and inference

- Turn product requests into usable, tested increments. Resolve routine design choices independently using the existing rules and the simplest approach that covers common cases. Test likely failure modes before handoff. Reserve questions for consequential product tradeoffs that the requirements cannot resolve.
- Keep one modular Python FastAPI backend, local PostgreSQL with Alembic migrations, and React with Vite and TypeScript. Keep SQL and model credentials on the server. Use real PostgreSQL for integration tests. Regenerate `client/src/schema.ts` from the running updated API with `npm --prefix client run types`.
- Deliver small working increments. Preserve persistent chat, its inspector and the playable scene. Show the data flow from input through context, decisions, checks, effects and pause. Keep privileged traces separate from observations. Record safe timing, model, usage, failure and fallback metadata.
- Live development uses the owner's self-hosted model at `http://127.0.0.1:8765/v1`. Keep `WORLDSIM_ENABLE_HOSTED=0`. Test hosted chat and decision routes with offline fixtures. Never switch providers, endpoints or credentials silently. A missing model or key is an operational issue.
- Preserve configurable OpenAI-compatible routes for the owner, additional servers, OpenRouter, Venice and optional Google AI Studio. Keep OpenRouter Decisions separate from chat. Validate model capabilities and provider-specific reasoning controls for Qwen4, Gemma 4 and DeepSeek V4.1 Flash. Keep requested and reported IDs distinct. See [inference contracts](docs/inference.md).
- Keep secrets in the backend environment or hidden prompt. Never commit keys, private profiles, real conversations, database files, local logs or screenshots. Keep them out of browser bundles, fixtures, traces and public examples. Use fictional data for live checks.
- [M3](docs/scene.md) uses local rules, a simulated queue and constrained Gemma wording. A completed invalid draft may use a separately validated phrase for the same intent with visible provenance. Outages produce no line. These scene-specific choices can evolve. Keep the invariants above.
- Keep the [neighborhood preview](docs/neighborhood.md) separate from participant-controlled branches. Run it only on explicit bounded commands. Preserve each package, engine version and journal. Replay stored outcomes without model calls. A creator edit starts a separate branch.
- Validate browser ownership against the registered session, including after inference. An invalidated session cannot commit pending work. Use fresh test identities for revocation drills.

## Verification and handoff

Follow [development](docs/development.md) and [milestone checks](docs/architecture.md#6-build-order-and-acceptance). Run checks relevant to the change from the repository root.

```powershell
./.venv/Scripts/python.exe -m pytest -q
./.venv/Scripts/ruff.exe check server migrations tests
npm --prefix client run build
```

- Use the isolated `worldsim_test` database. With the app and loopback inference running, use `node client/tests/scene.mjs`, `node client/tests/smoke.mjs` and `node client/tests/profiles.mjs` for affected flows. Report live tests and synthetic checks separately.
- For simulation changes, replay the [counter example](examples/turn-trace.md). Vary hidden text and verify uninformed packets stay identical. Check a blocked step, a duplicate command, a conditional interruption and a reload. In the M3 fixture, pause at +24 seconds and then +54 after an explicit wait. Keep a missing read receipt private.
- Before publishing, review the staged file list and diff for secrets and local artifacts. Report the observed result, remaining limits and any assumptions. Keep the [delivery order](README.md#4-delivery-order) current.
- Keep [worldsim.bat](worldsim.bat), [scripts/launcher.ps1](scripts/launcher.ps1) and [.env.example](.env.example) updated whenever startup steps, dependencies, migrations, environment variables, build commands or ports change.
- For creator changes run `node client/tests/worlds.mjs` and `node client/tests/creator.mjs`. Follow the [alpha protocol](docs/alpha-protocol.md). Keep reader keys and returned forms local. Browser automation cannot supply independent human judgments. Missing billing stays unknown.
- For [profile rules](docs/simulation.md#profile-rules) run `node client/tests/profile-rules.mjs`. Check field priorities, equal-priority conflicts and a new hire on a separate branch. Compare the effective shift with the card and reply after reload. Keep original profiles and rule provenance out of resident packets.
- For voice or channel changes run `node client/tests/calls.mjs`. Check handset and speaker audiences, an interrupted connection, delayed attention and the difference between a past claim and a present offer. Verify [contextual address and source attribution](docs/neighborhood.md#one-late-opening) after changing resident communication.
- For [calls in resident play](docs/play.md#calling-across-the-neighborhood) also run `node client/tests/play-calls.mjs`. Check independent audiences at both ends, anonymous speaker playback, actual shift times, unanswered speech and a callback after reload.
- For [indoor movement and objects](docs/play.md#rooms-and-objects) run `node client/tests/spaces.mjs`. Check the current zone for physical reach, audience, access, address, supply and witness eligibility. Keep the authored package immutable. Preserve the original single-space preview and existing saves.
- For [resident trips](docs/play.md#a-break-during-the-shift) resume during a walk and check the next link, witnessed stops and resource contention. Compare the same witness's decision and writing packets with and without a drink out of sight. Keep itinerary data in the owner inspector.
- For [private loans](docs/play.md#loans-and-repayments) run `node client/tests/loans.mjs`. Separate reported history, present agreement, cash exchange and repayment. Check both directions, the utterance date, exact amount, current means, audience and duplicate commands. Preserve the resident's freedom to decline.
- For [room follow-ups](docs/play.md#passing-a-question-around-the-table) run `node client/tests/conversation.mjs`. Verify per-listener access to the earlier question, separate goals, a change of audience, an unclear title and resuming only the pending steps after reload.
- For [group questions](docs/play.md#group-questions) run `node client/tests/discussion.mjs`. Check the intended recipients against the actual audience, per-speaker evidence and second offsets, bounded calls, a quiet first candidate, an outage after a reply and a reload.
- For [address changes](docs/play.md#changing-how-someone-addresses-you) run `node client/tests/addressing.mjs`. Verify direction, the effective channel, the site, privacy, delayed reading and withdrawal. Compare the speaker's card with the terms used for that response. Keep the package and the reverse direction unchanged.
- For [reunion](docs/scene.md#meeting-an-old-teammate) or memory changes run `node client/tests/reunion.mjs`. Compare the two masked visitors on identical speech. Verify that recognition, private recall and disclosure each require their own evidence.

# WorldSim

WorldSim is an open social simulation shaped by rules that creators define. Residents have their own lives, limited knowledge and reasons to act. The experience depends on ordinary life, memory, privacy, affection, intimacy and natural Vietnamese conversation.

**[Play WorldSim](http://127.0.0.1:8781/)**. Create a world or choose **Hẻm Bông Giấy** and **Vào vai Vy**. Speak freely using quotes, use the map to move, send a private message and come back the next day. **Chơi tiếp** reopens a saved branch. See [resident play](docs/play.md) for controls, checks and limits.

**Creator trials.** Open [Khu phố](http://127.0.0.1:8781/#worlds) and run a day in **Hẻm Bông Giấy**. Choose **Trò chuyện với cư dân** to [speak at a saved minute](docs/neighborhood.md#speak-at-a-saved-minute) on a separate branch. You can also design a setting, compare shift-board rules or replay a 24-person month. See the [preview guide](docs/neighborhood.md), [independent creator exercise](http://127.0.0.1:8781/?trial=creator) and [measured results](docs/alpha-results.md). Human review and a paired routing comparison are pending.

[Enter the counter scene](http://127.0.0.1:8781/#counter) as Vy or use [regular model chat](http://127.0.0.1:8781/#chat). In the scene, send **Lượt mẫu**, choose **Đợi 30 giây** and open **Phản ứng** to inspect each resident's choice, timing and approved words. **Thử tình huống** offers eight more scenarios covering changing audiences, noise, power loss, missed calls and a disputed promise. Try [calling Mai](docs/scene.md#calling-mai) and switching the speaker on before she answers a question. The scene uses local rules for decisions and the owner's loopback model for constrained Vietnamese expression. Chat retains its own history, model controls and turn inspector.

In [Gặp lại bạn cũ](http://127.0.0.1:8781/#reunion), play a masked visitor at the same counter. Try **Gợi chuyện cũ**, then **Tháo khẩu trang**. Open **Phản ứng** to see which clues Huy connected. **Đổi vai** starts a separate visit with the other teammate. The [reunion guide](docs/scene.md#meeting-an-old-teammate) covers a private follow-up and a change of audience.

In the neighborhood editor, set [a late opening](docs/neighborhood.md#one-late-opening) to track how a first-hand observation travels between coworkers. **Theo hoàn cảnh** lets each speaker change address terms at home, in company and in private messages.

**Development default.** Use the owner's self-hosted Gemma endpoint at `http://127.0.0.1:8765/v1` for live development requests. Hosted providers are disabled during development. A failed turn retains its input and stays out of future prompts. No fallback model is contacted.

**Scope.** Spend simulation effort on what people can perceive, remember, decide and do next. Preserve established events, including secrets. Leave gaps in the past open until a concrete consequence depends on them.

## Working documents

| Document | Purpose |
|---|---|
| [Repository instructions](AGENTS.md) | Preserve the agreed simulation rules, implementation boundaries and verification steps |
| [Development guide](docs/development.md) | Install dependencies, run the app, inspect a turn, test and stop the local services |
| [Scene guide](docs/scene.md) | Play the local counter scene, inspect decisions and scoped evidence, and compare interruptions |
| [Neighborhood guide](docs/neighborhood.md) | Edit a package, inspect beliefs and compare two versions of a day |
| [Alpha protocol](docs/alpha-protocol.md) | Reproduce local trials and separate generated checks from human evaluation |
| [Creator exercise](docs/alpha-protocol.md#creator-exercise-and-recovery) | Recover an interrupted draft in the same tab and verify the latest replay before exporting feedback |
| [Decision comparison](docs/alpha-protocol.md#decision-packets-and-local-order-checks) | Prepare identical evidence for two routes and test whether changing option order affects the local model |
| [Paired decision trial](docs/alpha-protocol.md#paired-attempt-log) | Inspect the two request formats, rehearse abstention and replay every charge against the frozen cases |
| [Results](docs/alpha-results.md) | Compare measured latency, reliability, inference costs and open checks with the targets |
| [Architecture and delivery](docs/architecture.md) | Follow one chat turn, its database writes, failure recovery and the demo for each milestone |
| [Inference contracts](docs/inference.md) | Configure model routes, control thinking and handle chat streams and structured decisions |
| [Chat configuration](examples/chat-profiles.json) | Copy selected entries into a private server configuration to add models |
| [Endpoint profiles](examples/inference-profiles.json) | Review design examples, key references, task assignments and provider request fields |
| [Chat trace](examples/chat-trace.json) | Inspect a sample request, response and interrupted run from the first milestone |
| [Stream cases](examples/stream-cases.json) | Compare expected public text across reasoning formats and interrupted streams |
| [Decision request](examples/decision-request.json) | Inspect a later choice for one resident deciding how to respond |
| [Conversation gap review](docs/gap-review.md) | Track decisions, remaining edge cases and paper tests |
| [Character state](docs/character-state.md) | Keep the map, character cards, model context and narration consistent at each moment |
| [Counter scene](examples/counter-scene.md) | Start the first live conversation with Vy at the counter |
| [Turn trace](examples/turn-trace.md) | Follow a spoken answer and private message up to each listener's decision point |
| [Turn taking](docs/turn-taking.md) | Preserve participant intent while other residents speak, wait or interrupt |
| [Conversation design](docs/conversation.md) | Establish speaker identity, forms of address, place, channel and who can perceive each turn |
| [Deferred Truth](docs/history.md) | Handle a missing day without inventing a prior promise |
| [Social simulation](docs/simulation.md) | Define creator rules, individual lives, memory and relationships |
| [Model context](docs/context.md) | Select evidence, route requests, constrain replies and estimate cost |
| [Shift swap](examples/shift-swap.json) | Compare internal evidence with the individual model inputs for one situation |
| [Evaluation](docs/evaluation.md) | Review privacy, agency, continuity, language quality, performance and cost |

Use English for project documentation, technical prompts, filenames, identifiers, variables, enum values and JSON keys. Prefer short descriptive names. Use lowercase English words separated by hyphens for document and fixture filenames, with the conventional README.md exception. Use snake_case for data fields and symbolic IDs. Retain proper names, literal Vietnamese speech, forms of address and localized examples in their original language. Keep names in display data so a change of name never changes identity.

## 1. What should the experience prove?

After spending a simulated week away from the neighborhood, someone should still recognize familiar people by their voices, discover that things have changed and gradually learn why through the evidence available to them. Two people can remember the same evening differently, live with their interpretations and find their own reasons to speak again.

### An afternoon at the rice shop

Mai has an online interview with a company in Đà Nẵng. She privately asks Huy to cover her shift and keep the reason to himself. Vy, her younger sister, sees the new schedule. The sisters are considering a joint rental deposit.

> **Vy** · Chiều mai chị nghỉ hả? Vậy em chuyển cọc luôn nha?
>
> **Mai** · Ừ, chị nghỉ. Mà khoan chuyển em ơi. Tối về chị em mình nói chuyện.

This exchange illustrates one possible reply. The [live scene](examples/counter-scene.md) branches before Mai replies. Mai may worry about moving, Vy may suspect a shortage of money, and Huy may keep his promise indefinitely. An evening shift might prevent the sisters from talking before the landlord calls. The creator supplies conditions, schedules, resources, evidence and rules. A quiet resolution is as valid as a confrontation.

| Role | Experience | Limits |
|---|---|---|
| Creator | Set rules, seed communities, fast-forward, inspect causes and compare branches | Record interventions and isolate diagnostic views from roleplay |
| Observer | Follow an authorized location, public feed or viewpoint | Changing the view must leave schedules and decisions intact |
| Participant | Speak or attempt an action through a resident, wait, leave and return | Controls only their own intentions. Others can decline, ignore or leave |

**Omniscient user view.** The user can inspect [current character state](docs/character-state.md) anywhere in the world. Each resident still acts on personal knowledge. The map, conversation and character details share one source of truth. Their layout and wording are original. Use the supplied image only to identify information the user wants available.

Write Vietnamese dialogue in each speaker's own voice. Give the scene room for silence and ordinary exchanges. Let readers pick up on what the characters leave unsaid.

## 2. Proposed scope

- **First simulation trial** — six adults, three places, seven days, in-person speech, a staff board and private messages. Every resident has at least one goal unrelated to the participant.
- **Internal alpha** — 24 adults, eight places with travel times and 30 simulated days. Family, friendship and work networks overlap. A second world exercises the same rules system.
- **Reference community** — an alley in Ho Chi Minh City with a rice shop, rented rooms and staggered shifts. Establish one credible local voice before extending regional coverage.
- **Interface** — a text-first web experience with one active roleplaying session per world during alpha.
- **Time** — [turn-based only](docs/simulation.md#5-time-concurrency-and-scale). The entire world pauses for participant input. Actions and explicit waits advance simulated time. Closing the session adds no elapsed time on return.
- **Later work** — 3D maps, voice, simultaneous participants, macroeconomics, custom training and public world sharing. Relationship indicators describe current state. They unlock no dialogue, consent, quests, levels or rewards.

## 3. Architecture

Keep complexity in the simulation, evidence selection and validation. Give each model one limited task.

| Component | Responsibility |
|---|---|
| Creator tools | Validate and version world packages, compile rules and surface conflicts |
| Simulation core | Manage the clock, event queue, space, resources, collisions and committed history |
| Perception and memory | Determine what each person perceives, with sources, timing, uncertainty and conflicting memories |
| Personal life | Maintain schedules, needs, habits, emotions, values, goals, obligations and directional relationships |
| Action selection | Generate plausible attempts from a resident's perspective and allow deferral |
| Conversation | The GM interprets the input, resolves recipients in context and prepares an ordered plan before responses. The core checks each step as time advances |
| Character state | Serve the map, cards and scoped model inputs from one committed revision, including physical continuity, relationships and current activity |
| Context compiler | Filter by viewpoint, select minimal evidence, count tokens and prepare one packet per task |
| Model gateway | Select a route, check outputs, enforce budgets and handle failures |
| Vietnamese expression | Render approved intent with appropriate address, rhythm, individual voice and perceptible details |
| Inspection tools | Trace causes, compare beliefs, replay, audit disclosure and measure tokens and latency |

An event produces distinct observations. People update beliefs and choose attempts. The core checks actual conditions, records outcomes and distributes fresh observations. Validate words before transmission. A false claim can change a listener's beliefs without becoming a world fact.

Build one modular Python service with FastAPI, a local PostgreSQL database and a React client using Vite and TypeScript. Run inference through backend adapters. Keep time, authorization and database writes in the service. Introduce a separate worker or vector search only after measuring a bottleneck. See the [architecture and delivery plan](docs/architecture.md) for the first schema and recovery rules.

### Model assignments to evaluate

| Task | Candidate | Decision criterion |
|---|---|---|
| Schedules, movement, perception and state changes | Local simulation rules | Replayable outcomes with traceable causes |
| Classify a signal or select among bounded choices | Start with [OpenRouter Decisions](https://openrouter.ai/docs/guides/features/decisions) and compare [Jev](https://docs.typesafe.ai/introduction), [Gemini Decisions](https://aistudio.google.com/docs/decisions-api) and [Microsoft-Decision-1.1](https://learn.microsoft.com/en-us/azure/foundry/foundry-models/how-to/use-foundry-models-microsoft-decision) | Vietnamese error rates, abstention, latency and cost per acceptable decision |
| Interpret input, reconcile goals and suggest a short plan | [Qwen4-35B-A3B](https://huggingface.co/Qwen/Qwen4-35B-A3B) | Added value on cases that rules or bounded choices handle poorly |
| Write dialogue and narration from approved facts | [Gemma 4 26B A4B IT](https://huggingface.co/google/gemma-4-26B-A4B-it) | Blind review by Vietnamese readers for voice, naturalness and fidelity |
| Alternative for a difficult plan or a controlled comparison | [DeepSeek V4.1 Flash](https://openrouter.ai/deepseek/deepseek-v4.1-flash) | Quality, privacy, latency and cost on the same input as Qwen |

Choose one eligible route per task. Use [provider and model profiles](docs/inference.md) to configure OpenRouter, Venice, the owner's inference server, additional compatible servers and optional Google AI Studio. The candidate list does not imply availability on every endpoint. Keep private data on an approved route.

## 4. Delivery order

Try [adding a new employee](docs/play.md#a-new-employee) in the [world creator](http://127.0.0.1:8781/#create). Check how shop hours, pay and clothing apply to current and future staff. Inspect each [field's winning rule](docs/simulation.md#profile-rules) before saving and compare the new employee's own answer in play.

Choose **Vào vai Vy**, select **Huy** as the listener and open **Thao tác → Xưng hô với Huy** to [change an address term](docs/play.md#changing-how-someone-addresses-you). Compare a whisper and a public question, reload and check Huy's card. The resident decides whether to adopt a new term. A withdrawal takes effect when heard or read.

Open [WorldSim](http://127.0.0.1:8781/) and choose **Vào vai Vy → Thao tác → Soạn câu hỏi cả nhóm** to [ask several people at once](docs/play.md#group-questions). Send the question, compare the replies with each person's schedule and open **Luồng xử lý** to inspect the order, silence and model calls. Try **Hỏi tiếp giờ vô ca** after reloading.

Choose **Vào vai Vy** in the default setting and [pass a question around the table](docs/play.md#passing-a-question-around-the-table). Ask Huy about his plans, then ask “Còn chị Mai thì sao?” without using a recipient selector. Check who heard the original question and try resolving “Chị ơi” after a reload.

Choose **Chơi ngay · Lời hứa hôm qua** to test [a claim about five million đồng](docs/play.md#loans-and-repayments). Vary yesterday's message, ask for a new loan, then check both wallets and what Huy saw. In a custom world, select a listener and open **Thao tác** to draft either side of a loan.

Choose **Chơi ngay · Bàn sát cửa** for [rooms, objects and a resident's choice](docs/play.md#rooms-and-objects). Go to the window table, drink a glass, put it down and ask Huy for a refill. Wait for [Huy's break](docs/play.md#a-break-during-the-shift), then ask Huy and Mai separately where he went. Compare their accounts and the actual witnesses in **Luồng xử lý**. Edit a place under **Tạo thế giới → Địa điểm và đường đi → Chia khu và đặt đồ** to try the same actions in a new layout.

Try [a call in a playable save](docs/play.md#calling-across-the-neighborhood). As Vy at **Quán cơm**, set **Giờ vào vai** to 11:40. Choose **Gọi điện**, **Mai**, then **Gọi**. Ask `"Chị Mai ơi, trưa nay mấy giờ chị vô ca?"`. Compare what Huy and cô Sáu heard in **Ký ức**. The call shares the same clock, shift roster, relationships and observations as the rest of the neighborhood.

In the playable branch, [Lời ngỏ](docs/play.md#a-private-invitation) adds private dating decisions, one-sided attraction, refusal, withdrawal and a time-limited request to hold hands. Try **Chơi ngay · Lời ngỏ** at [WorldSim](http://127.0.0.1:8781/). Run `node client/tests/courtship.mjs` for the live check.

Each milestone extends the previous working demo. Keep the chat and turn inspector usable throughout. Ship the smallest complete loop first and estimate subsequent milestones using measured results.

| Stage | What a user can try | Proof to inspect |
|---|---|---|
| M0 · Persistent chat | Send two messages to a real model and reopen the conversation | One call per new turn, clean answer, stored history and a trace that survives reload |
| M1 · Inference profiles | Switch model and compare reasoning settings | [Six local requests](docs/inference.md#local-profile-check), model labels after reload, usage on failure and separate offline provider and decision tests |
| M2 · One scene | Talk as Vy at the rice shop using speech and private messages | Current state, audience, address, filtered evidence and the first blocked action |
| M3 · Independent reactions | Wait, interrupt, [follow up](docs/scene.md#following-an-exchange) or [meet an old teammate](docs/scene.md#meeting-an-old-teammate) | Per-person options, linked reactions, recall, time order, observations, [wording choices and fallback reasons](docs/scene.md#counter-voices) |
| M4 · Independent life | Advance [Hẻm Bông Giấy](docs/neighborhood.md) by seven simulated days | Schedules, memory, relationship changes, resource checks and deterministic replay |
| M5 · Creator and internal alpha | Design a setting, [speak as the room changes](docs/neighborhood.md#when-someone-enters-mid-conversation), [handle a shift request](docs/neighborhood.md#decide-about-a-shift), [choose at lunch](docs/neighborhood.md#choose-at-lunch), [follow the next shift](docs/neighborhood.md#follow-the-next-shift), [talk during a scheduled pause](docs/neighborhood.md#talk-during-a-scheduled-pause) or test the 24-person market | Versioned rules, per-line audiences, private decisions, overnight commitments, resource allocation, preserved intent, 30-day runs, outage drills, cost and [evaluation results](docs/alpha-results.md) |
| M6 · Multi-model `TaskRouter` | Configure remote HTTPS self-hosted Gemma 4 / Qwen4 and rotate OpenRouter Decisions (`typesafe/jev-1.14`, `microsoft/microsoft-decision-1.1`) | `GET /api/routing`, cached Decision catalog, `adult_private` guardrails and `scripts/paired_trial.py live` (`tests/test_routing.py`) |
| M7 · Open actions and declarative rules | Author object `Affordance`s, lockable private zones, `AccessRule`s, `NormRule`s and free `*...*` actions | `ActionRegistry`, 2-tier Logic grounding, third-party assertion stripping and conflict checks (`tests/test_grounding_and_rules.py`) |
| M8 · Episodic memory and context compiler | Recall commitments across 35+ simulated days, attribute multi-hop rumors and align KV-cache prefixes | Migration `0010_knowledge_and_rules`, `play_episodes`, `play_beliefs`, origin deduplication and 1,000-pair privacy checks (`tests/test_knowledge_and_rumors.py`) |
| M9 · Psychology, secrets and `life_v4` scale | Run 48-resident multi-shift neighborhoods up to 90 days with `stress`, `social`, `ActiveGoal`s and `SecretRecord`s | 20 seeds × 30 days × 48 residents deterministic replay, 45-day `life_v4` run and secret non-disclosure (`tests/test_psychology_and_scale.py`) |
| M10 · Adult intimacy and consent gate | Configure `general` / `romantic_fade` / `adult_explicit` worlds with session 18+ verification | Privacy/lock checks, step-by-step consent, instant withdrawal, `adult_private` routing and `AgeGate.tsx` (`tests/test_intimacy_and_consent.py`) |
| M11 · Fact-anchored Vietnamese and 3 worlds | Generate free dialect-consistent Vietnamese lines across **Hẻm Bông Giấy Mở Rộng** (30), **Xưởng May & Khu Tập Thể** (28) and **Khu Trọ Đa Ngành** (48) | `server/play/validator.py`, `Inspector` compiler/routing trace and `tests/test_vietnamese_validator.py` |

The [playable MVP](docs/play.md) brings the creator, clock, free dialogue, movement, observations and save recovery into a single resident branch. Open [WorldSim](http://127.0.0.1:8781/) and select **Chơi ngay · Bữa mưa ở quán** for [private memory](docs/play.md#a-past-that-belongs-to-one-person) or **Chơi ngay · Sau giờ tan ca** for [daily development and independent friendships](docs/play.md#after-work). Run `node client/tests/play.mjs`, `node client/tests/cognition.mjs` and `node client/tests/relationships.mjs` with the local model. See [milestone checks](docs/architecture.md#6-build-order-and-acceptance) for each stage. Reuse [conversation review cases](docs/gap-review.md) when their corresponding behavior enters the product.

## 5. After alpha

1. Invite independent creators to build a family, workplace and community with different norms. Measure setup time, code changes and deadlocks.
2. Try 100 and then 500 residents. Compare detailed simulation against batch processing for equivalent groups, including offscreen consequences.
3. Consider fine-tuning, additional quantization or local classifiers after recurring failures, rights-cleared data and cost baselines are available.
4. Before public publishing, add world package versioning, data migration, sharing permissions, moderation and deletion tools.

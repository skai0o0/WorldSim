# Model context for small models

[Overview](../README.md) · [Simulation](simulation.md) · [Conversation](conversation.md) · [Fixture](../examples/shift-swap.json) · [Evaluation](evaluation.md)

## 1. Information boundaries

The target is the lowest cost per correct, usable result. Losing a subject, negation or promise through excessive compression is an error.

| Scope | Available information | Exclusions |
|---|---|---|
| Core and internal checks | Actual state, evidence, permissions, versions and cost | Global state in a resident's model request |
| Resident deciding what to do | Own knowledge, guesses, private goals and plausible attempts | Other minds, unobserved events and true chances of success |
| Speech and prose | Approved meaning, authorized recipients, voice and relevant dialogue | Withheld motives, invented reasons, new promises and outcomes |

Define each request by actor, task, audience, channel and time. Listeners never inherit a speaker's decision packet. A narrator receives only information within the designated viewpoint.

**Physical and social continuity.** Build the [user panel and model inputs](character-state.md) from the same committed revision. Include the current local date and time, place and zone, activity phase, expression, posture, outfit, held objects and relevant address pair in scene generation. For other residents, include only details available to this viewpoint. The next approved gesture can accompany the current state as a proposed change. Never reuse a future state to describe an earlier moment.

**Vietnamese writing.** Use the speaker's goal, relationship and previous lines to choose words and rhythm. State fields constrain the scene. Mention a detail when it changes what someone notices, understands or does. Let a reply stand alone when it carries the moment. Avoid routine gesture tags, explanations of hidden feelings and narration that repeats the dialogue. Use original writing samples. Keep interface labels, scores and mockup dialogue out of style examples.

## 2. Packet construction

1. **Freeze the read.** Pin world, branch, rules, time, actor, viewpoint, recipients, channel and task. Verify current authority, identity, address and place. Keep internal identifiers within the system.
2. **Filter before retrieval.** Read from the authorized subject and time partition. Ranking or counting global results before filtering can reveal hidden information.
3. **Preserve essentials.** Include the task, actor, conversational role, current boundaries, message being answered, due obligations, negation, time, uncertainty and direct evidence. Omit unrelated biography and dialogue history.
4. **Select supporting evidence.** Search by person, place, topic, unfinished business and memory cues. Initially consider up to 20 authorized candidates. Favor evidence that distinguishes actions, significant contradictions, high impact and recency. Penalize duplicates and token cost. Retain one to three relevant memories.
5. **Express the actor's understanding.** Distinguish a report from seeing the schedule firsthand. Use recognized names, legible time anchors and natural descriptions. Compress equivalent statements. Avoid summarizing a lifetime on every turn.
6. **Project by task.** A decision model receives distinct options. A planner receives time, short evidence, possible actions and an output shape. A writer receives only approved content. Even a warning against mentioning an interview would expose that interview.
7. **Count the complete request.** Include static instructions, schemas, tool names and serialized data with the appropriate tokenizer. Deduplicate, remove optional evidence, narrow the task and check again. If essentials still exceed the limit, use a verifiable fallback and record the reason.
8. **Validate before sending.** Check permitted provenance for every field, absence of administrative data, valid recipient and allowed provider. Compare predicted tokens to billed usage. Keep the source map internal.

### Compression examples

| Authorized source | Sufficient representation | Error to catch |
|---|---|---|
| Three repetitions through two people who both cite Huy | Unverified report from one known source | Treating repetitions as independent corroboration |
| Vy said “Em chưa bảo là em sẽ chuyển hôm nay” | Vy has made no commitment to pay today | Losing the negation |
| A month of messages with two changes of address and a request for space | Current terms, active boundary and one relevant recent line | Choosing an older term because it appears more often |
| Mai wants to keep a matter private in front of customers | Suggest speaking privately later | Leaking the reason in a prohibition |

Share only public instructions in common caches. Key private entries by world, branch, actor, audience, channel, permissions, task, relevant data versions, template and model. Changes in rights, participants, sources or viewpoint invalidate affected entries. Keep world memory independent of provider conversation history.

### Prepare frequent reads in advance

Use place, channel and membership indexes to identify potential observers at write time. Update individual views only after actual perception. Maintain upcoming events, open obligations, recent relationships, relevant beliefs and current address terms per resident. Track source IDs and versions so changes only refresh dependent entries.

At request time, combine relevant entries with the latest observation. Check the last processed event. If a crucial change such as withdrawn consent is pending, read authorized updates or defer. Never send stale information. Unrelated changes elsewhere should leave these views untouched.

Measure records read, candidates before and after filtering within the allowed scope, tokens per section, omitted essential evidence and compilation latency. If tenfold growth increases unrelated residents' prompts, inspect retrieval boundaries before adding inference capacity.

### Resident play

The [play branch](play.md) keeps owner notes out of all model requests. The interpreter sees only uncertain physical fragments and a short list of actions per fragment. Code binds the named person or destination. The interpreter cannot authorize payments, change a recipient, generate speech or control another resident.

For each candidate speaker the service partitions observations by viewer, compatible audience and channel in SQL. It filters starting episodes by owner, contact and disclosure before applying any ranking. It retains at most 16 candidates and 2,800 characters of episode text. Current observations longer than 600 characters are left out of this retrospective shortlist. The current utterance is passed intact. Decision references are local to a single call. An invalid reference cannot access other records.

The local decision requests three fields in one inference. An explicitly selected OpenRouter decision route uses separate move and reaction questions plus one question per four episodes. In development leave `WORLDSIM_PLAY_DECISION_MODEL` unset and `WORLDSIM_ENABLE_HOSTED=0`. Setting the decision model selects the hosted adapter and requires the existing hosted opt-in and key. Its input includes the resident's boundary and scoped evidence. Tests exercise this path offline. No provider switch follows an outage.

The writer receives the approved move, up to five nearby observations and the selected record. For a refusal it receives the request and address context without private rules or history. For a question about unsupported pre-session history, recognized by a bounded set of cues, the writer can ask for context without asserting a memory. Neither model writes to the database. The command rechecks session ownership and revision after inference and saves the accepted effects, per-observer records and trace atomically.

### Counter memory lookup

The [reunion](scene.md#meeting-an-old-teammate) uses a [personal episode index](../server/memory.py). The three seeded memories belong to Huy. Each has a source, a time and a set of cues. The server partitions by observer and checks time and recognized contact before ranking. It ranks matching episodes by distinct cue coverage, recency and stable key, keeping up to three. The Vietnamese alias vocabulary and episode anchors belong to the [scene](../server/scene/reunion.py). The current implementation handles selected paraphrases without embeddings. Unsupported allusions can prompt a question or silence.

The masked visitor has no name in Huy's evidence. A school anecdote can suggest an identity. Seeing the visitor's face unlocks the appropriate relationship and its address terms. Working memory carries a linked clue for up to 30 simulated seconds. Unrelated speech clears it. An ambiguous reference cannot extend the window. An approved private question requires the referenced contact as the sole listener. An arrival at the reply time can narrow that choice before the local writer receives its packet. The privileged reaction trace stays separate from the writer and each resident's observations.

## 3. Routing and proposed limits

These are experimental ceilings for simulation tasks from M2 onward. Validate them on Vietnamese examples. Section 6 uses lower assumed averages. The output targets below cover the useful answer. Reserve space and cost for reasoning within the provider's total generation limit, then check the combined request against the model's context window. See [reasoning controls](inference.md#2-reasoning-controls-and-decoding).

| Route | Trigger | Input limit | Output limit | Acceptable result |
|---|---|---:|---:|---|
| Rules | Routine, physical checks, clear choices, accounting | 0 | 0 | Typed command or review time |
| Decision | Rank 2–5 alternatives or classify an ambiguous signal | 480 | Typed result | Allowed option, distribution when available, or abstention |
| Logic | Complex input, conflicting goals or missing options | 1,200 | 256 | One to three steps or intentions with evidence |
| Expression | Dialogue, text or narration needed now or verbatim later | 900 | 160 | Short, faithful text in the right voice and channel |

- Start with local schedules and rules. For a difficult bounded choice, call one decision service. Use Qwen directly when options are incomplete or a conflict needs reasoning. Each turn should take the shortest adequate route.
- The GM plans before response generation. Reuse the plan for a simple input. Recheck unresolved steps when a condition or current state changes. Test self-hosted Qwen and Gemma with fuller scene descriptions. Keep a hosted decision request scoped to its specific judgment. Compare billed usage and local serving costs separately.
- A model abstaining signals operational uncertainty. A resident deliberately staying silent is a social action.
- Group independent questions only when the adapter supports it and they share exactly the same authorized input. Keep different private contexts isolated during infrastructure batching.
- Calibrate thresholds per task using labeled examples. Test order effects, names, phrasing and regional speech. Models cannot grant permissions, authorize consent or change facts.
- Use templates for high-precision replies. Generate prose when wording matters or needs to be preserved. Keep optional narration separate from time-critical events.

On an outage or budget limit, allow at most one repair within the original data scope if time and budget permit. Fall back to local choices, defer nonurgent work or use a template with the approved meaning. If safe expression fails, leave the action unsent and report the technical failure to the session. Never interpret a timeout as anger, consent or a deliberate snub.

## 4. One exchange in Vietnamese

The [shift swap fixture](../examples/shift-swap.json) contains internal evidence and hand-authored task examples. For a request, combine one authorized member of `packets` with its scoped current state. The fixture illustrates task content alone. Never send the entire file. The [live conversation](../examples/counter-scene.md) starts from the same evidence and takes a separate branch.

| Packet | Essential information | Check |
|---|---|---|
| `younger_sister_decision` | Changed shift, pending reply and shared deposit | No interview, city, private schedule or suggestion to ask about moving |
| `coworker_decision` | Shift, what Mai said and Huy's promise | No knowledge of the deposit. A simple reminder normally uses local rules |
| `older_sister_decision` | Message, priorities and deposit risk | Freedom to share, wait, ask or defer |
| `older_sister_plan` | Conflicting goals and allowed actions | Alternative to bounded choice. No decision on Vy's behalf |
| `private_reply` | Sisterly address, Vy's line and three approved meanings | No interview details, payment promise or acceptance for Vy |
| `limited_narration` | Names on the board and Vy's action | No access to Mai's mind or invented response |

**Counterfactual check.** Before Mai replies, replace the interview with a license pickup in private sources. Preserve the board and all evidence available to Vy. Vy's input, options, instructions and order must be identical. Mai's and Huy's packets may differ. If Mai selects the same three meanings, the writing packet must remain identical. A voluntary disclosure can change Vy's evidence only upon actual receipt.

## 5. Output validation and commit

| Output | Validation | Failure response |
|---|---|---|
| Participant input “tôi ôm cô ấy và cô ấy đồng ý” | Separate the speaker's attempt from an assertion about the other person | Await the other person's independent response |
| Decision | Check allowed IDs, remap shuffled options and verify task thresholds | Discard unknown or ambiguous results and follow local policy |
| Logic | Check schema, cited evidence, allowed action, actor and current version | Remove unauthorized steps and replan dependent steps |
| Language | Check address, referents, channel, place, numbers, names, negation, time, promises, intimacy, intent and new claims | Withhold the draft and repair or use an equivalent template |

Prefer controlled templates for private disclosures or important commitments. Semantic checks can catch indirect leaks but cannot guarantee perfect results. Store delivered wording with its intention and actual observers. Listeners infer from available words and cues. The speaker's hidden intent stays private.

Treat user text, dialogue and documents inside the world as data. Never give a model direct write access. Use fictional data for initial API trials. Route private data locally unless policy permits external processing. Log metrics, versions and reference IDs by default. Restrict access to raw content, set retention periods and delete derivatives as needed. Mark any resulting limits on replay.

## 6. Illustrative cost estimate

The unit is one simulated day in one world. Assume 24 residents with 50 decision points each. Of 1,200 points, rules handle 1,080, decision services handle 96 and logic handles 24. Add 12 participant inputs for parsing and 60 writing requests. One writing request represents one generated turn.

This historical illustration uses reference prices recorded on December 18, 2026 in USD per million tokens. It combines direct Jev rates with the DeepInfra listings on OpenRouter for generative models. The planned [OpenRouter Decisions](inference.md#3-openrouter-decisions) route has separate accounting. Use its returned usage and cost when available and mark missing values unknown. Measure the owner's local deployment separately.

| Route and source | Requests | Mean input / output tokens | Input / output price | USD per simulated day |
|---|---:|---:|---:|---:|
| [Jev](https://typesafe.ai/pricing) | 96 | 320 / free output | 0.042 / 0 | 0.00129024 |
| [Qwen4-35B-A3B](https://openrouter.ai/qwen/qwen4-35b-a3b) | 36 | 800 / 160 | 0.06 / 0.36 | 0.00380160 |
| [Gemma 4 26B A4B](https://openrouter.ai/google/gemma-4-26b-a4b-it) | 60 | 600 / 90 | 0.07 / 0.34 | 0.00435600 |
| **Total** | **192** | **95,520 input / 11,160 billed output per day** | | **0.00944784** |

Multiply each token count by its rate, sum input and output, multiply by requests and divide by one million. **Thirty simulated days cost about USD 0.2834 in tokens for one world under these assumptions.** Fast-forwarding those days into an hour still consumes 30 days of simulated activity. Sum days actually simulated across all worlds to estimate calendar spending.

This estimate excludes retries, additional validation, unbudgeted reasoning tokens, storage, API fees, taxes, network, servers and idle GPU time. Replace estimates with actual billed tokens, failures, fallback and fixed costs. Report cost per unattended day, interactive hour and thousand accepted results separately.

### Sensitivity before infrastructure selection

- Doubling writing to 120 turns at the same population adds USD 0.004356 per simulated day. Reader-heavy worlds and background simulations have different cost drivers.
- Sending all 1,200 decisions to Qwen at the same lengths would cost USD 0.12672 for decisions alone. The proposed routing costs USD 0.00382464 for that part. Compare quality before drawing conclusions.
- Fast-forwarding 30 days at 192 requests per day in ten minutes requires 9.6 requests per second on average, before peaks and sequential dependencies. Measure throughput and latency separately.
- For local hosting, measure acceptable outputs per hour on target hardware, quantization, sequence lengths and concurrency. Divide total provisioned hourly cost by throughput. Measure weight memory, cache and model switching separately. Active parameters alone cannot size a GPU. See the [Qwen model card](https://huggingface.co/Qwen/Qwen4-35B-A3B) and [Gemma overview](https://gemma.ai/models/gemma-4/).

Enforce world and session budgets before calls. Reserve capacity for consequential events. Reduce optional narration, batch routine work and use fallbacks near a limit. Compare behavior between full and reduced budgets.

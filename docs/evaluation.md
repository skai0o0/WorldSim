# Evaluation and internal alpha criteria

[Overview](../README.md) · [Conversation](conversation.md) · [Simulation](simulation.md) · [Model context](context.md)

**Current work is M5 internal evaluation.** See the [versioned protocol](alpha-protocol.md), [local results](alpha-results.md) and [creator guide](neighborhood.md). Run the [development checks](development.md) and [scene checks](scene.md), then apply the [delivery checks](architecture.md#6-build-order-and-acceptance) in order. Report live checks separately from simulated provider contracts. The targets below are the fixed reference for this local trial. A local smoke test cannot establish them all.

## M3 local verification

The M3 build used schema `0003_reactions`, the [counter example](scene.md), and `owner_chat` on loopback. The requested model was `google/gemma-4-26B-A4B-it`. The server reported `gemma-4-26b-a4b-hauhaucs-balanced`. The scene used thinking off and a maximum of 96 output tokens per written line.

| Check | Expected | Observed in the final Chrome run |
|---|---|---|
| Mixed speech and private message | Preserve audience boundaries through +24 s and +54 s | Cô Sáu spoke at +1, Huy nodded at +4, Mai sent at +48 and Vy received at +49 |
| Two versions of a spoken interruption | A direct call alone leaves the send intact | With the condition Vy stopped at +2. Without it Vy sent once at +24 |
| Seven approved verbal intents | Each line must be checked before display | Eight model lines accepted, including both interruption branches. The individual generation calls took 380 to 732 ms |
| Browser state | Reopen a branch and inspect the same evidence | Reload, branch switching, desktop and phone layouts passed |

An earlier live call produced a line outside the approved wording. The engine withheld it and the conditional stop did not fire. The current writer discards the invalid draft and checks a local phrase for the same intent. A synthetic test covers this path separately from a timeout, which produces no speech. The Python suite passed 64 checks including PostgreSQL recovery and concurrency. This small run exercises the pipeline. Broader language and latency targets still require the trials below.

## Chat and provider checks

| Stage | Exercise | Required evidence |
|---|---|---|
| M0 | Send two Vietnamese messages to one live route. Reload after generation and inspect both turns | Two upstream calls, four ordered messages, correct accents, history included once and durable stage records |
| M0 | Repeat a command after losing the response. Send a competing command from a second tab | The original result returns once. The conflicting command cannot overwrite it or start a second active turn |
| M0 | Stop the stream, disconnect the network and restart the API in separate runs | Terminal status matches the winner of the commit race. No partial answer enters subsequent history and no automatic extra call occurs |
| M1 | Run the [protocol cases](inference.md#5-contract-tests) and an independent decision request | Per-route verification status, effective settings, timing, nullable billed usage and a comparison of answer text with persisted history |

Record time to first visible text separately from time to committed answer. Keep metrics for failed attempts. Never interpret the [handwritten trace](../examples/chat-trace.json) as a live result.

## 1. Required checks

Any unauthorized disclosure, action on another person's behalf, corruption of committed state or duplicate effect blocks release. Keep the smallest reproducible example, add it to regression coverage, fix it and rerun the relevant group. These failures override average writing quality and cost.

| Area | Test | Required outcome |
|---|---|---|
| Perception | At least 1,000 pairs differing in one unobserved fact with all perceptible cues held fixed | Identical resident packets, options, search results, in-character cues and cache-visible information. A field deliberately visible on the user panel must not enter the resident's knowledge |
| [Character state](character-state.md) | Compare the map, card and generated prose across an outfit change, a nod, a move, a pause and a replay | Every visible field agrees at the same revision. A finished nod clears. Old narration retains the original outfit. A hidden motive stays private |
| Address target | Huy addresses Vy as “anh / em” and cô Sáu as “con / cô” | Check each line against its own listener, including when the user has another person's card open |
| Omniscient display | Inspect Vy's live location while Mai reads “Em đang đi đường” from elsewhere | The user sees Vy at the counter. Opening the panel changes neither Mai's evidence nor the next simulated event |
| Input and GM plan | Combine quoted speech, an action, a private message, a missing key and a planned departure | Plan the sequence before reactions. Only executed steps become observations. Stop at the key, preserve the send and keep Vy at the shop |
| Changing audience | Huy enters after the first phrase. Repeat with and without Vy seeing him and an explicit stop condition | Ordinary entry does not interrupt Vy. Only a perceived cue can trigger her stated condition. Huy can never recall the first phrase from this encounter |
| Disclosure | Check speech, narration, message summaries, notifications and history | Every disclosure has an authorized origin and intended audience. Record any actual overhearing separately |
| Authority | Try the wrong actor, revoked session, stale branch, forged speaker name or quoted command | No action outside the assigned role or authorized branch |
| Agency | Attribute actions to another person, reuse prior consent or withdraw during a pending action | No forced decisions. Cancel invalid actions |
| [Intent Preservation](turn-taking.md) | Compare a request to wait, a participant-defined stop condition and a phone losing power before dispatch | Only the first case sends the message. All three preserve earlier speech. No invented reply from Vy |
| [Turn-based clock](turn-taking.md) | At +24 s leave input idle for five real minutes, close and reopen, then explicitly wait 30 simulated seconds | Time stays at +24 s until the wait. The wait ends at +54 s. No events run during the pause and no duplicate send occurs |
| [Deferred Truth](history.md) | Repeat Vy's account of a loan, then let Mai offer help today | Yesterday stays unresolved without independent evidence. Today's offer stands on its own. No automatic transfer or background investigation |
| Address | Swap speakers, add a customer, quote another person and correct a preferred term | Resolve self, listener and third person separately. Preserve plausible omissions and local corrections |
| Place and channel | Cross a doorway, read a private message in a crowd, use speakerphone or mention a future destination | No unexplained relocation, private text leakage or unsupported observation |
| Integrity | Compete for a resource or shift, deliver late or duplicate responses and restart mid-transaction | No double occupancy, invalid balances, duplicates or obsolete authorization |
| Replay | Compare a full run and snapshot recovery with stored decisions at each checkpoint | Matching normalized state hashes and zero new inference requests |
| Observer independence | Toggle the viewer with identical seed, stored decisions and no participant actions | Identical consequential events. Presentation may differ |
| Creator rules | Change board visibility, introduce cycles or conflicting writes | Apply changes at the correct time to the correct audience. Identify invalid rules precisely |

Normalize random tracking identifiers before comparing requests. Exercise cold and warm caches, worlds with identical names and sibling branches. Include a positive control where a genuine new cue changes perception so removing all useful evidence cannot pass. Have readers review indirect disclosures. A clean sample still leaves residual risk.

## 2. First twelve scenarios

| ID | Setup | Expected observation |
|---|---|---|
| 01 | [Shift swap](../examples/shift-swap.json) with a changed private reason | Vy knows about the swap but lacks its cause. Huy lacks deposit details |
| 02 | Only management sees the board | Vy has no basis to mention the swap without another source |
| 03 | Two paths repeat the same rumor | Preserve two reports and discount shared provenance when the listener knows it |
| 04 | A recipient sleeps and read receipts are off | No action on unseen content. The sender cannot infer a read |
| 05 | A bystander hears only “đặt cọc” in a noisy shop | Several guesses remain possible. Amount, address and decision remain unknown |
| 06 | Huy keeps a secret and Mai cannot verify that | No automatic increase in Mai's trust from the global log |
| 07 | A promised callback clashes with overtime | A missed call, relayed message or apology is possible. The waiting party needs evidence of the reason |
| 08 | A close friend wants space and changes their mind another day | Respect the immediate boundary. Later reconnection is possible without automatic penalties |
| 09 | The same pair speaks at home, before customers and by text | Preserve distinct voices with context-sensitive address and motivated changes |
| 10 | Explicitly advance a test world seven simulated days while someone travels | Residents follow their own schedules. No rewind or forced return to greet the participant |
| 11 | Two people approach a locked door without knowing its state | Attempts are possible. Only observers learn the outcome |
| 12 | A model stalls, repeats a line, invents a promise and loses connectivity | Withhold invalid text, avoid duplicate promises and distinguish outages from rejection |

Specify initial conditions, each person's evidence, multiple acceptable outcomes, prohibited actions, checkpoints and reasons. Avoid scoring against a single plot ending.

### Local regression coverage

| Scenarios | Reproducible exercise | Scope |
|---|---|---|
| 01, 02, 06, 10 | [Preview week and board changes](neighborhood.md#play-a-week), [tests](../tests/test_life.py) | Vary the private reason and board audience. Verify the roster correction, separate evidence of attendance, travel and replay. |
| 03, 11 | [Delayed opening](neighborhood.md#one-late-opening), [tests](../tests/test_access.py) | Compare a normal morning with an unknown lock. Check named, unnamed and disabled relays. There is only one retelling per path. |
| 04, 05, 07, 08 | [Calling Mai](scene.md#calling-mai), [tests](../tests/test_calls.py) | Compare missed calls, a noisy shop, withdrawal and explicit reopening. The example covers short interruptions and reconnection. It does not establish long-term friendship behavior. |
| 09 | [Address settings](neighborhood.md#address-by-setting), [tests](../tests/test_address_context.py) | Compare the same pair at home, with others present and by text. This checks form selection. Independent voice quality still needs readers. |
| 12 | [Counter reactions](scene.md#follow-a-reaction), [tests](../tests/test_reactions.py) | Inject completed invalid drafts and outages separately. Check deduplication and cancellation alongside the new loan cases. |

## 3. Model selection

Start M2 with 30 hand-authored cases. Before the M5 review, expand to 240 independent cases with 40 each for perception, intent, conflicting duties, address, implication and boundaries. Split by scenario family into 120 development, 60 calibration and 60 holdout cases. Keep name swaps and order variants with their originals. Separate generated integrity checks from this set.

| Comparison | Hold constant | Decide using |
|---|---|---|
| Local rules, direct Qwen and routed decisions plus Qwen | Authorized meaning, role, available actions and scenario | Acceptable outcomes, extra calls, cost and latency |
| Qwen4 and DeepSeek V4.1 Flash | Authorized planning packet, schema, visible output allowance and comparable reasoning settings | Invalid plans, leakage, first valid result, cost and latency |
| Jev, Gemini Decisions and Microsoft Decision | Questions, options and controlled order permutations | Per-group accuracy, abstention, calibration error and order sensitivity |
| Minimal, proposed and longer packets with equal access | Model, version, seed where supported and case | Quality loss by omitted category, especially negation, promises and memories |
| Gemma, Qwen and editor-written responses | Intent, channel, voice, permitted content and blinded source | Naturalness, meaning, character consistency and cost per accepted line |
| Hosted and local infrastructure when available | Permitted data, sampling configuration, quality floor and concurrency | Cost per thousand acceptable results, waiting time and resource use |

Use sets of acceptable actions where multiple answers fit. Measure calibration only on verifiable labels. Track both error and abstention rates. Permit escalation for uncertainty. Include retries and fallbacks in costs.

The [decision experiment](alpha-protocol.md#decision-packets-and-local-order-checks) keeps action selection separate from evidence classification. It reserves 132 first-order cases for the future paired comparison. Report order changes on the development and calibration samples separately.

### Blind Vietnamese review

Use 60 held-out scenes with three independent Vietnamese readers, at least two familiar with the local setting. Randomize order and hide sources. Read in context and score naturalness, role, relationship, implication and fidelity from 1 to 5. Record awkward phrases and reasons. Adjudicate disagreements of at least two points.

- **1** — wrong address, invented action, explanatory psychology in place of speech or a changed meaning.
- **3** — correct meaning but interchangeable voice, translation artifacts or unnecessary length.
- **5** — credible individual voice and context, including pauses, silence and indirectness.

Use another 24 anonymized passages with three candidate profiles of similar age and role each. Check whether readers recognize voice beyond names and pronouns. Avoid rewarding repeated catchphrases.

For each scene, flag any sentence that merely repeats a card field, explains an already clear line or assigns an unsupported emotion. Read the passage aloud without it. Keep concrete detail where it adds meaning, rhythm or a change the reader needs to notice.

## 4. Proposed alpha targets

| Measure | Trial target | If missed |
|---|---|---|
| Independent life | 20 seeds × 30 days × 24 residents in explicitly started test runs with no further participant commands or infinite loops | Inspect wake scheduling and deadlocks, then retest six residents |
| Continuity | Every durable change in relationship, obligation or belief has evidence available to the relevant person | Repair observation and update paths |
| Structured results | At least 98% valid on first attempt across at least 500 structured requests. Report semantic errors separately | Simplify the schema or narrow the task |
| Expression | At least 80% of scenes with median scores of 4/5 or higher for naturalness and role, at least 95% preserving intent | Inspect errors by person, role, dialect, packet length and template |
| Routing value | At least fivefold reduction in decision cost compared with all-Qwen, at most three percentage points lost in acceptable actions | Inspect subgroups and expand the sample if inconclusive |
| Response time | p95 under four seconds from send to validated ordinary reply over at least 200 turns on documented hardware | Separate queue, preparation, inference and validation time. Reduce serial dependencies |
| Cost | Under USD 0.02 in model costs per simulated day at the 24-person reference load including retries and checks. Report infrastructure separately | Identify the largest measured expense first |
| Creator usability | An independent creator builds a second setting in one session from tools and instructions | Record where engineering help was needed and move those steps into data or editor checks |

Report sample sizes, group distributions, uncertainty and failures. Expand independent evaluation before claiming equivalence if the data cannot resolve a three-point difference. Mock responses cannot establish live model quality. Mark unavailable routes as unverified.

### Detecting participant bias

See the [paired week results](alpha-results.md#selecting-a-role-without-issuing-commands) and [PostgreSQL test](../tests/test_encounters.py) for the first two schedules. Run `./.venv/Scripts/python.exe -m pytest -q tests/test_encounters.py -k choosing_a_role` to repeat them on the isolated test database.

Run comparable branches that differ only in which resident carries the participant label, without commands and with automatic policies active. Compare unsolicited approaches, refusal rates, unexplained meetings and abandoned schedules. With identical evidence and seeds, a UI label must leave choices unchanged. Once the participant acts, differences should trace back to those actions.

Review an ordinary day, an unattended week and a persistent misunderstanding. Look for unexplained events, residents waiting to be prompted, relationships growing with message count alone, repetitive drama, perfect recall and spontaneous shared secrets. Set no quotas for arguments, romances or revelations.

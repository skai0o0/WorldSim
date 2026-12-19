# Local alpha results

[Protocol](alpha-protocol.md) · [Targets](evaluation.md#4-proposed-alpha-targets) · [Try the previews](neighborhood.md)

**Scope.** This is the local M4 and M5 engineering trial. The week, month, creator editor, private counter and replay paths ran on this workstation. Reader scores, an independent creator session and a comparative routing cost remain open. These results do not establish readiness for public release.

## Counter timing and failure accounting

On 2026-12-19 the [200-command repeat](alpha-protocol.md#repeat-the-latency-sample) used the same Windows host, isolated PostgreSQL on schema `0007_creator_trials`, stream adapter `8bd6f3de6271` and writer `fb02fd4efd74` (Git blob prefixes). The first four intents had 29 commands each and the remaining three had 28 each. Each command used a fresh counter scene. The loopback server received `google/gemma-4-26B-A4B-it` with thinking off and a 96-token limit. All calls reported `gemma-4-26b-a4b-hauhaucs-balanced`.

| Measure | Result |
|---|---:|
| Validated replies matching a line in the packet | 200/200 |
| Fallbacks and transport failures | 0 |
| Median / p95 / maximum from ASGI send to persisted response | 648 / 737 / 1,025 ms |
| Writer p95 / remaining work p95, ranked separately | 714 / 26 ms |
| Input / output tokens | 50,592 / 2,307 |
| Token reports / price reports | 200 / 0 |

The p95 met the four-second target for this bounded workload. The [previous repeat](#counter-latency-after-adding-follow-up-turns) recorded 752 ms. Separate runs cannot isolate the effect of changing the stream adapter. Cost remains unknown. Selection from the offered lines does not establish naturalness or independent reader approval. See the [six chat checks](inference.md#local-profile-check) for default and forced reasoning modes.

Separate synthetic tests covered nested channels, a failed finish followed by accounting, an error carrying a zero charge, late content, cancellation and timeout. The [chat tests](../tests/test_chat.py) checked that only generation carried the charge. The [counter tests](../tests/test_reactions.py) replayed failed calls with no duplicate request, words or interruption cue. Simulated residents received no usage data. A [timed outage](../tests/test_review.py) prevented a latency pass even with 199 completed replies.

## Creator recovery and stale exports

The [Chrome check](../client/tests/creator.mjs) used two fictional exercises on schema `0007_creator_trials`. The print shop replay matched three checkpoints across 82 events. A reload kept the clock and required a fresh replay. Advancing the world from another request stopped an obsolete two-day export. The next complete export covered all four checkpoints through day three.

In the pottery workshop, reloads preserved an invalid age for correction, the selected place and resident, and the directional terms “mình / bạn” on a 320-pixel viewport. A blocked request left zero runs. A deliberate retry reused its command ID. Dropping the response after commit and reopening the trial left exactly one run and one day. A fresh browser identity could not reopen the earlier exercise. No feedback text was stored in the tab draft.

The [database tests](../tests/test_life.py) verified a preserved start time, creation retries, rejection of unrelated worlds and revoked sessions. These scripted checks used team feedback only. An independent creator's results remain outstanding.

## Speech at the lunch and departure decisions

The [Chrome exercise](../client/tests/encounters.mjs) ran the [scheduled conversation](neighborhood.md#talk-during-a-scheduled-pause) on the local Gemma endpoint. These are five individual writer calls in one run with attribution enabled. They do not measure end-to-end latency or reader ratings. Billing was unavailable.

| Day two | Listener | Admitted source | Published reply | Writer time |
|---|---|---|---|---:|
| 12:40:02 | Vy | Yesterday's corrected roster | Theo lịch thì hôm nay tới lượt anh. | 728 ms |
| 12:40:08 | Chị Lan | Her check at noon | Hồi đầu ca chị có thấy em mà. | 740 ms |
| 12:40:11 | Vy | Chị Lan speaking at 12:40:08 | Hồi nãy em nghe chị Lan nói đầu ca có thấy anh. | 869 ms |
| 12:40:14 | Vy | Same report, after reload | Em nghe chị Lan nói vậy thôi. | 818 ms |
| 19:00:02 | Chị Lan | Her check at the end of work | Lúc tan ca chị có thấy em mà. | 769 ms |

Vy stayed silent the first time Huy asked whether she had seen him at the start of work. This took zero writer calls. A reload preserved the pending question for chị Lan. After chị Lan answered, Vy could attribute what she heard. Her packet contained the time of that statement and no noon attendance record. Huy bought lunch at 12:40:15. Vy missed the evening conversation. The original room transcript stayed unchanged.

Separate [PostgreSQL tests](../tests/test_encounters.py) used a controlled writer. A change to Mai's private reason left Vy's packet unchanged. A restricted board prevented a public roster answer. The tests also exercised a repeated command, a wait beyond the current minute and a revoked session during inference.

In a synthetic missed-sighting case, Vy could repeat that the witness had yet to see Huy. She could draw no conclusion about his whereabouts. A writer outage created no report. A new listener prevented repetition. A separate PostgreSQL case checked that a participant naming the witness supplied no evidence from that witness.

## Overnight attendance on the participant branch

The [Chrome exercise](../client/tests/encounters.mjs) continued after Huy's delayed acceptance in the day-one alley. The original preview had run only one day. After the first lunch and a paid shift, Huy went home and rested. Reloading on day two restored the 11:48 departure decision, the confirmed commitment and 195,000 đồng. Choosing to travel brought him to work at noon. The 12:40 meal cost 25,000 đồng and took 15 minutes. At 19:00 the journal contained 405 worked minutes, one payment of 135,000 đồng, a completed commitment and 305,000 đồng in cash. The card showed rest before the walk home. The queue stopped after the 21:00 choice. The earlier speech and board observations remained readable.

Another branch started at 12:19 on day one with the same approved assignment. Huy stayed home on day two. The lunch question at 12:40 still showed a confirmed commitment. He skipped lunch. Only at 19:00 did the missed shift become final. His cash remained 195,000 đồng. The manager observed the empty post at noon without learning where Huy was. The two paths differ in both attendance and lunch spending.

| Additional [PostgreSQL check](../tests/test_encounters.py) | Observed result |
|---|---|
| Move the assigned start to 08:00 and open the gate at 08:16 | No advance warning. Waiting yielded 629 worked minutes after the meal and delay. Turning back yielded no pay. |
| Decline the request or leave it unread | Neither branch inherited the parent preview's confirmation. An unopened request stayed private overnight. |
| Choose the manager and decline to thank the substitute | The completed shift remained in the record. No words of thanks were attributed to the manager. |
| Retry a command, change an earlier event or change sessions | The duplicate did not repeat an effect. The changed prefix and unauthorized session could not advance the branch. |
| Continue the rehearsal setting or reach day 30 in the market | The rehearsal branch reached day two without changing its parent. Day 30 could not start an extra day. |

The [bounded schedule](neighborhood.md#follow-the-next-shift) used no model calls. It shares schema `0006_encounters` with the room. The weekday, travel times, wage and opportunities depend on the package. These are engineering checks on fictional data.

## Private shift decisions on a participant branch

The [Chrome exercise](../client/tests/encounters.mjs) used a fresh local session, the day-one alley and schema `0006_encounters`. Huy queued a 20-minute wait, a question to Vy and another three seconds. The phone sounded at 12:01. The first prompt at 12:05 disclosed neither sender nor reason. After a five-minute deferral and a reload, Huy opened the message at 12:10. Accepting and continuing led to a 12:11 send, a 12:16 read by Mai, a 12:18 confirmation and a 12:21 board observation by Vy.

| Reply time | Evidence available to Vy | Local Gemma selection | Call time |
|---|---|---|---|
| 12:20:02 | Board checked at 09:00 | “Theo lịch thì ngày mai tới lượt Mai.” | 770 ms |
| 12:21:05 | Board checked at 12:21 | “Theo lịch thì ngày mai tới lượt anh.” | 707 ms |

The self-hosted endpoint reported `gemma-4-26b-a4b-hauhaucs-balanced`. Both calls selected a validated line from a small set. Neither packet contained the reason or message choices. The scheduling and phone decisions used zero model calls. These two measurements do not estimate a latency percentile. The endpoint supplied no price.

On two additional branches the participant played Mai and then chị Lan. Mai opened Huy's acceptance and withheld the proposal after a reload. In the second branch chị Lan declined a submitted proposal. Vy received no update in either case. The [database suite](../tests/test_encounters.py) also varied the private reason while holding the decisions fixed. The two notification records, manager records, Vy's receipts and Vy's wording packets matched across the runs. The tests distinguish an unread request, no reply, a negative reply, an incompatible shift and a prior autonomous reply still waiting to be sent.

The room supports one creator-defined exchange. The [overnight exercise](#overnight-attendance-on-the-participant-branch) checks attendance after the participant closes the room. The independent [week exercise](neighborhood.md) covers the autonomous schedule.

## Lunch decisions on a participant branch

The [Chrome run](../client/tests/encounters.mjs) used the day-one alley, a fresh local identity, the self-hosted Gemma route and schema `0006_encounters`. At 12:39 Vy queued a two-minute wait followed by a question and another three-second wait. The order prompt arrived at 12:40. Stock ran out before Vy's turn. Her balance remained 85,000 đồng. Huy offered food. Reload preserved this unanswered offer and the remaining three steps.

After Vy accepted, the clock still read 12:40. Only the explicit continuation sent the question. Huy replied “Anh đang ăn cơm nè.” at 12:41:02 using his eating state. The accepted model call took 610 ms in this exercise. The order, offer and choice required no inference. The wording packet excluded Vy's balance, her failed purchase and the unfinished plan. A separate refusal followed by discarding the tail left the unsaid line absent after reload.

The [PostgreSQL exercises](../tests/test_encounters.py) also put the participant in Huy's role. Each case starts from the same snapshot. All outcomes below are rule-driven.

| Participant choice | Consequence on this branch |
|---|---|
| Huy buys, keeps his portion when Vy is considered and offers to Mai | One charge of 25,000 đồng. Mai accepts. Vy remains at work and learns only that her order failed. Huy's private decision is absent from her observations. |
| Huy skips and declines a coworker's offer | Vy gets the available portion, pays 25,000 đồng and independently offers to Mai. Mai accepts. Huy's own receipts omit that exchange. |
| The creator sets a price of 100,000 đồng | Vy cannot afford a portion. The order leaves her cash unchanged and creates no obligation. |

Two additional database cases used different actor IDs. On day one in **Gánh hát ven sông** the singer paid the creator's 20,000 đồng price. On day 30 in **Xóm Chợ Cũ** a diner received a shared portion and spent nothing. Both participants finished their meals and reached 12:59 after explicitly continuing. The original replay checkpoints matched in each case. Neither exercise used inference.

Changing a choice affects only the conversation branch. The parent preview retains its original allocations. These exercises cover a scheduled lunch. Arbitrary purchases and independent reader judgments remain outside their scope.

## Changing audiences and participant roles

The [live Chrome exercise](../client/tests/encounters.mjs) used the local Gemma route, the day-one alley setting and schema `0006_encounters`. The simulation clock and measured inference times are independent. All three answers below were accepted directly. This is a functional check of constrained wording, separate from the 200-command latency sample.

| Branch time | Observation | Inference |
|---|---|---:|
| 11:59:58 → 12:00:00 | Mai arrived after the question and heard only Huy's answer, “Theo lịch thì ngày mai tới lượt Mai.” | 570 ms |
| 12:15:59 → 12:16:01 | The board changed one second after Vy asked. Huy replied, “Theo lịch thì ngày mai tới lượt anh.” | 678 ms |
| 12:17:01 → 12:17:03 | Vy asked about his source at the edge of the context window. Two one-second waits preserved the reply, “Anh thấy trên bảng phân ca.” | 730 ms |

In another branch, Huy left at 15:00 when he would have answered. No reply appeared, 58 seconds of waiting remained and the next line was withheld. A synthetic case added a visitor outside the board audience. The listener's planned roster answer was canceled before inference. The [regression suite](../tests/test_encounters.py) also exercises speech immediately before, at and after the correction, different wait partitions and historical rows without audience lists.

### Selecting a role without issuing commands

The PostgreSQL exercise ran six independent seven-day previews. Each schedule was repeated with a dormant Vy branch, a dormant Huy branch and no participant branch. The role was chosen at a day-one snapshot after that day had run. Each preview then advanced six more days under its original policies. All event fields and all eight replay checkpoints matched within each group. The two opened conversations per group stayed at revision zero with no speech or model calls.

| Schedule | Events per week | Lunch offers | Shift request | Shifts started and paid |
|---|---:|---:|---|---:|
| Original alley | 436 | 7 | Accepted | 36 |
| Huy has a conflicting shift | 429 | 8 | Declined | 36 |

This checks isolation while a participant branch is idle. It does not establish the absence of bias after a person acts or in other settings.

## Participant conversation at a saved minute

The original [Chrome exercise](../client/tests/encounters.mjs) at `c9f7b66` used migration `0006_encounters` and an isolated browser identity. On day one at 12:16, Vy asked Huy about tomorrow's roster and then his source. Local Gemma returned two accepted options, “Theo lịch thì ngày mai tới lượt anh.” and “Anh thấy trên bảng phân ca.” The recorded calls took 840 and 743 ms in this run. These two calls exercise constrained selection. They cannot estimate a latency percentile or establish human ratings.

Mai heard both lines and cô Sáu heard neither. Reload preserved a pending reply. A request to stop canceled it. A conflicting vocative delivered no speech. The saved branch reopened with two resident lines. Chrome checked 1360 and 390 pixel widths, including usable composer width. Separate [synthetic checks](../tests/test_encounters.py) cover the earlier board, private evidence, a visitor outside the board audience, direct and secondhand accounts, a second setting, invalid drafts, outages, idempotency, isolation and revocation.

## Counter latency after adding follow-up turns

The [repeat](alpha-protocol.md#repeat-the-latency-sample) used the counter code at `37f0b09`, schema `0005_sessions`, isolated PostgreSQL and the same local Windows host with an Intel Core i5-13400F and NVIDIA GeForce RTX 4070 SUPER. The requested model was `google/gemma-4-26B-A4B-it` and all 200 calls reported `gemma-4-26b-a4b-hauhaucs-balanced`. Each of the first four intents occurred 29 times and each of the other three occurred 28 times. Each command started in a fresh session. This exercise measures ordinary commands with the revised software. It does not measure how response time grows in a long branch.

| Measure | Original 200 | Repeat 200 |
|---|---:|---:|
| p50 from ASGI send through response | 662 ms | 651 ms |
| p95 | 788 ms | 752 ms |
| Maximum | 1,165 ms | 833 ms |
| Validated local fallbacks | 1 | 0 |
| Transport errors | 0 | 0 |
| Reported tokens | 52,181 | 52,905 |
| Calls with billing data | 0 | 0 |

All 200 replies matched an offered line. The repeat had 50,592 input tokens and 2,313 output tokens. The writer's p95 was 727 ms and other work had a separate p95 of 28 ms. The observed total p95 met the four-second target. The two runs used different builds at different times. The 36 ms difference cannot be attributed to a particular change. Token use rose by 724 and cost remains unknown.

## Second offline reader round

The [frozen inputs](../examples/reader-holdout.tsv) contain 60 new scenes and 24 coworker tasks. None matched an original cue after normalization. Each of the seven scene intents appears eight or nine times. The project authored the prompts and supplied the intended action to the writer. The trial measures expression conditional on that action. Human scores are pending.

The first preparation stopped before writing any forms because a comparison contained identifying address. The scene portion of that attempt had 60 accepted lines. After moving the anonymity check to each individual comparison and clarifying the omission instruction, the completed run used the same frozen inputs. The loopback service reported `gemma-4-26b-a4b-hauhaucs-balanced` for 84 requests. All 24 comparisons passed on their first attempt in that run. Of the 60 scene lines, 59 used the model output and one used a separately validated local phrase. The completed run reported 18,265 input tokens and 1,070 completion tokens. These counts exclude the aborted preparation. No billing estimate was inferred.

The three new offline pages have distinct form identities and contain no model attribution, answer keys or attempt logs. The earlier audit and key remained unchanged. Chrome tested both collections with synthetic responses that were discarded. The scorer rejected cross-round returns. See the [reader protocol](alpha-protocol.md#review-the-evidence) for scoring and adjudication.

## Follow-up turns at the counter

The [follow-up exercise](scene.md#following-an-exchange) ran against local FastAPI with schema `0005_sessions` and loopback `gemma-4-26b-a4b-hauhaucs-balanced`. The baseline was `a3a9dc8`. Both builds received the same 22 fictional turns in five fresh sessions, with explicit listeners and five-second waits. After each turn a reload and an identical retry returned the stored view. Counts below refer to the addressed resident.

| Observation | Baseline | With follow-up state |
|---|---:|---:|
| Refusals followed by an incorrect proposal to send the container | 2 of 2 | 0 of 2 |
| Direct short permission understood after a question | 0 of 1 | 1 of 1 |
| Repeated replies to an immediate shift check or identical offer to help | 2 of 2 | 0 of 2 |
| Spoken replies / quiet choices / nods | 15 / 7 / 0 | 15 / 6 / 1 |

All 15 new lines came from the model, using 3,720 input tokens in total. Huy distinguished the time of his shift from the date of accepting it, including after Vy spoke to cô Sáu. The date remained open. In ten additional live turns Mai acknowledged a new evening window, remained quiet on a duplicate, respected a request for space, and cô Sáu paused an already accepted plan when asked.

Replaying the earlier 60 single-turn cues produced 60 expected intents, 60 model replies and 45 distinct word sequences after normalization. No reply combined “Thế” with “hông”. The most frequent sequence appeared four times. The run used 15,223 input tokens. These are engineering checks on known cues. Independent reader assessment remains separate.

An exploratory check exposed two more failures. A correction at the end of a sentence could leave the earlier permission in effect. Mentioning a different object, such as money received, could also be interpreted as accepting a shift. After the correction all ten two-turn probes produced the intended decision through the live API. The five-session exercise also passed again.

Ruff, 244 Python tests with isolated PostgreSQL, type generation and the client build passed. Browser checks covered the counter, calls, chat, profiles, neighborhood and synthetic reader forms. Additional deterministic tests covered inaudible questions, supersession, departure, timeout, a changed activity and expiry of the short reply window.

## Compact counter prompts

The [counter writer](scene.md#counter-voices) now sends up to four complete alternatives for one approved intent. The simulation still chooses whether to respond, the listener, timing and permitted meaning. The new loopback run used the same 60 fictional cues, explicit recipients, fresh sessions and 30-second waits as the previous live run. The reported model was `gemma-4-26b-a4b-hauhaucs-balanced`.

| Observation | Previous live run | Compact live run |
|---|---:|---:|
| Expected intents selected | 60 | 60 |
| Accepted model replies | 55 | 60 |
| Validated local fallbacks | 5 | 0 |
| Replies pairing “Thế” with “hông” | 0 | 0 |
| Distinct word sequences, ignoring punctuation and case | 39 | 42 |
| Distinct sequences for cô Sáu, Huy and Mai | 16, 11, 12 | 16, 12, 14 |
| Occurrences of the most frequent sequence | 4 | 4 |

All 60 accepted replies matched a supplied option. The service reported 15,175 input tokens across those calls. A separate prompt experiment for the same cues used 16,949 input tokens when presenting every complete combination and 15,175 with the four-option limit. The latter experiment needed one fallback. Counts can vary between runs. The token comparison is between two complete-line prompts. The earlier live run with fragments has no corresponding token total here.

These cues informed the change. Matching an intent does not establish conversational completeness or naturalness. For example, when Vy asked when Huy had arranged the swap, he confirmed the shift without answering when the arrangement was made. No such time was established. The historic reader forms and scores were left untouched.

Ruff, 214 Python tests with isolated PostgreSQL, API type generation and the client build passed. Chrome covered the counter, calls, chat, profiles, neighborhood and offline reader forms. The rejection categories and fallback paths were exercised with synthetic drafts, including invalid sentence boundaries, injected actions and mixed register. No rejected model text is recorded.

## Counter voice revision

The [voice rules](scene.md#counter-voices) were exercised against the same 60 fictional cues as the original reading forms. The earlier round supplied a fixed intent to the writer. In the new run each cue used a fresh scene, an explicit listener or message thread, then a 30-second wait. The running FastAPI service selected the reaction and used its loopback Gemma route. The service reported `gemma-4-26b-a4b-hauhaucs-balanced`. The 60 selected intents matched the intended tasks. The run tests contextual wording with known recipients. It does not test addressee inference on these cues.

| Observation | Archived wording | Revised live run |
|---|---:|---:|
| Replies pairing “Thế” with “hông” | 8 | 0 |
| Distinct word sequences across 60 replies | 21 | 39 |
| Distinct sequences for cô Sáu, Huy and Mai | 9, 8, 4 | 16, 11, 12 |
| Occurrences of the most frequent sequence | 8 | 4 |
| Model wording / validated fallback | 59 / 1 | 55 / 5 |

Counts ignore punctuation and case. The revised run had 40 distinct strings before normalization. The three constrained callbacks retained evening, a quiet shop and the end of service respectively. Huy confirmed his known shift without inventing the earlier date of the swap. An initial development run required eight fallbacks. Five remained after tightening the instructions and adjusting phrase boundaries. These comparisons describe observed samples. The cues informed the revision and cannot establish new independent language scores.

Ruff, 208 Python tests with isolated PostgreSQL, API type generation and the client build passed. Chrome covered the counter, calls, chat, profiles, neighborhood and archived offline reader forms. The [regression tests](../tests/test_phrasing.py) check both accepted wording and the separately validated fallback on all 60 cues, including negation, counterpart address and time constraints.

## Private message drafts

The [counter exercise](scene.md#unsent-messages) previously treated composing as dispatch. A mismatched trailing asterisk could also ring Mai before the planner stopped. The corrected build kept a draft in the owning branch at +24 and +54 seconds. A later explicit send released the original words once. In the loan test, the report first appeared at +54. The alert arrived at +55 and Mai read at +70. Vy received no read receipt. The malformed dial produced no call or time advance.

Two simulated runs varied only the draft body. At +54 their observations, reactions, writer packets and world state matched after excluding the draft field. The packets remained identical through fifteen seconds after sending. Once read, a callback offer prompted a reminder while a request for space led to silence. The test used a deterministic writer to isolate disclosure.

The local build passed Ruff, 196 Python tests with the isolated PostgreSQL database and seven Chrome scripts. The live chat turns took 916 and 748 ms. The two profiles reported the same Gemma model. All ten logged writing attempts in the counter script used local model wording. The calls script used six model lines and one checked local phrase for the present offer. The creator and reader runs used synthetic feedback. No new independent ratings or comparative billing were available.

## Offline review and creator feedback

The three original pages matched the archived prompts, answer keys and randomized option order for all 84 items apiece. The [offline review](alpha-protocol.md#external-evidence) now has separate resumable copies. Chrome restored partial ratings, Vietnamese notes, question position and voice choices. It rejected a draft from a different form. A synthetic discrepancy went through the private review page and scorer. Automated tests rejected incomplete decisions, changed returns and missing reasons. Original scores remained available.

The creator exercise distinguished an early export from the later verified result. Editing feedback required a fresh download. The test print shop replay matched three checkpoints across 82 events. The market ran for 30 days. Ruff, the client build and 177 Python tests passed with the isolated PostgreSQL test database. Browser responses were synthetic and discarded. The independent reader and creator targets remain open.

## Offline paired trial rehearsal

The [paired attempt log](alpha-protocol.md#paired-attempt-log) used the existing 168-case round. Preparation produced 336 request bodies with settings hash `b85f8fd291c841b26aa1683cb14c900a445c608a527c49164660764da89750f5`. All responses were synthetic. No request reached Qwen, a decision provider or the local model. No action entered a simulation.

| Rehearsal scope | Direct attempts | Initial decision attempts | Additional calls on abstention | Total attempts |
|---|---:|---:|---:|---:|
| Development | 18 | 18 | 4 | 40 |
| Calibration | 18 | 18 | 2 | 38 |
| Holdout | 132 | 132 | 22 | 286 |
| All cases | 168 | 168 | 28 | 364 |

The held-out partition included 22 invalid answers and 22 outages. All 44 remained unresolved. Replay produced the same counts. Separate [synthetic tests](../tests/test_paired_trial.py) exercised missing charges, repeated attempts, changed settings, mixed runs and a bill for a rejected choice. The real cost ratio and paired loss remain unverified. The holdout is still unused by live models.

## Action selection and option order

The [order check](alpha-protocol.md#decision-packets-and-local-order-checks) used the local Gemma route described below, thinking off, 64 output tokens, no retries and no world writes. Round `68bb11f503dcf7b50e993f725e22f9877a955b3aa05ecd4aab2c376c8921e332` freezes 168 packets. Only the 18 development and 18 calibration cases were sent to the model. Each appeared under the same six permutations in both runs. Recomputing the metrics used the stored redacted logs.

| Measure | Original JSON instruction | Four explicit JSON forms |
|---|---:|---:|
| Valid choices | 53/216 | 216/216 |
| Accepted choices including failures in the denominator | 52/216 | 215/216 |
| Accepted in primary order | 7/36 | 36/36 |
| Accepted under all six orders | 0/36 | 35/36 |
| Cases with more than one distinct valid action observed | 3/36 | 6/36 |
| Median / p95 / maximum call time, ms | 630 / 734 / 1,180 | 600 / 656 / 894 |
| Total reported tokens | 38,327 | 40,104 |
| Provider price records | 0/216 | 0/216 |

The parser stayed fixed. The original instruction had 163 invalid responses. One valid choice counted a tentative offer as five million đồng on hand. With the explicit forms, one order led the model to message both contacts named An. The authorized choices were to clarify or wait. Changing actions across orders can be acceptable when more than one choice fits. These observations mix order effects and sampling variability.

The experiment exposed a separate issue in the rule-based planner. A compound call could start dialing before detecting that a second recipient was unsupported. The [counter regression](scene.md#calling-mai) now requires clarification before the first contact. Neither experimental model choice was executed. The demo still uses a fixed cast.

The endpoint listed two Gemma IDs. It did not list Qwen. These measurements establish neither a routing cost ratio nor a paired quality difference. With 132 independent holdout cases, zero baseline-only wins would give a conservative upper loss of 2.83 points. One such win would give 4.17 points. These are sample-size calculations only. The new rubric has no independent adjudication.

### Local recovery and browser checks

A closed Windows prompt interrupted the PostgreSQL process. The first full suite lost its database connection. The [launcher](development.md#check-that-postgresql-survives-the-launch-terminal) now starts the database in a separate hidden console. After recovery, a read-only replay verified 443 checkpoints across 50 existing local worlds and 393 simulated days with zero inference calls. No active turns remained. This verifies committed world state only.

All seven browser scripts passed after reloading the updated API. The counter held a compound call at zero elapsed seconds, preserved the draft after reload and still handled the standard +24 and +54 second timeline. Both Gemma aliases returned the same reported model ID. The browser exercise of the creator and reader forms used synthetic responses.

## Follow-up on calls and workplace access

The local follow-up used schema `0005_sessions`, engine `life_v3`, the original seed packages and the same loopback Gemma service. To repeat the new checks run `node client/tests/calls.mjs` and `node client/tests/worlds.mjs` after rebuilding. Use fictional local sessions.

| Check | Observed |
|---|---|
| Python and storage | 153 tests passed with the isolated PostgreSQL database. The default 20-seed run again produced 137,036 events and reproduced all 600 daily checkpoints. The privacy run included 4,000 invariant comparisons, 2,000 positive controls and 1,000 counter pairs. |
| Seven Chrome scripts | Worlds, creator, reader form, scene, calls, chat and profiles passed. Two chat turns took 1,027 and 654 ms. The original scene produced ten approved model lines including a masked interruption. Synthetic reader and creator exports were discarded. |
| New conversation paths | The final call script recorded seven writing attempts. Six used model wording. The fresh two-million offer used a validated phrase after a completed invalid draft. The first development run needed this fallback for both loan lines. No model call was made for a sensitive reply blocked on speakerphone. Neither the unverified five-million report nor the new offer moved money. |
| Attention and noise | The caller's timeline matched for sleep and overtime. The recipient read the waiting message only after becoming available. In the noisy variant, Huy heard only “đặt cọc”. |
| Workplace | The first two workers waited outside until 08:16. Mai received two accounts naming one original witness. An unnamed relay left the origin unknown. The editor and browser check also exercised the public form of address and replay after a fork. |

The creator preview records a limited exchange of attributed meanings. The counter supports a single simulated phone contact. The current reader forms cover the original seven intents. They supply no independent ratings for the three newer intents. The measurements below retain their original engine, samples and scope.

## Environment and reproduction

The run used Windows, an Intel Core i5-13400F host with an NVIDIA GeForce RTX 4070 SUPER, Python 3.12.14, Node 24.19.0, local PostgreSQL, migration `0004_life`, engine `life_v2`, protocol 1 and the React production build. The single enabled inference route was the owner's `http://127.0.0.1:8765/v1`, requested `google/gemma-4-26B-A4B-it`, reported `gemma-4-26b-a4b-hauhaucs-balanced`. Model-server hardware utilization and energy were not instrumented.

From the repository root run the following with the development services available. The long model trials run sequentially. The key comes from the backend environment or a hidden prompt. Each invocation writes only the local trial data under the ignored `.local` directory. The ASGI trial and integration tests use `worldsim_test`. Run them separately.

```powershell
./.venv/Scripts/ruff.exe check server scripts migrations tests
./.venv/Scripts/python.exe -m pytest -qs
npm --prefix client run types
npm --prefix client run build
node client/tests/worlds.mjs
node client/tests/scene.mjs
node client/tests/smoke.mjs
node client/tests/profiles.mjs
node client/tests/creator.mjs
node client/tests/pause.mjs
./.venv/Scripts/python.exe -m scripts.live_trial --mode baseline
./.venv/Scripts/python.exe -m scripts.live_trial --mode assessment
./.venv/Scripts/python.exe -m scripts.live_trial --mode language
```

The follow-up suite passed 118 Python tests, Ruff, generated schema compilation and the client build. Seven Chrome scripts passed, including the six above and `node client/tests/readers.mjs` with the prepared reader forms. The reader and creator scripts used test data and discarded their downloads. [Trial instructions](alpha-protocol.md#external-evidence) cover actual collection. Run `./.venv/Scripts/python.exe -m scripts.alpha_review` to recompute the earlier model measurements without additional calls.

The five-minute Chrome check left the scene at +24 seconds, closed the tab, reopened it and matched the full saved scene twice. A single explicit wait reached +54 with one send. The check ran before migration `0005_sessions`. The upgrade retained all existing owner digests and the counts of conversations, scenes and worlds. The other six browser scripts passed again after migration. The scene check included an ambiguous second private quote after reload and a pause. It was withheld until the participant could clarify the channel. A regression also recovered the channel for an earlier save using only Vy's visible history. Isolated database tests revoked a session during inference in both chat and a counter turn. Neither published the pending line. The earlier measurements below retain their original samples.

## Independent life and replay

| Trial | Observed result |
|---|---|
| Alley, seed 17, six adults, three places | Seven days, 436 events. The stored checkpoint after day three reproduced all later hashes. Two Chrome runs recorded 20 and 46 ms of backend work. |
| Board comparison | Vy first read Mai's name and then Huy's at 12:16. In the managers-only copy she saw no roster. The private reason stayed outside her packet. |
| Deferred history | A report, tentative message, wrong author or mismatched amount could not establish the reported promise. Only matching unconditional terms supported it. All variants moved zero money for the historical claim. |
| Second setting | The browser created and renamed a rehearsal setting, then ran two days in 7 and 9 ms. This was an automated editor exercise. |
| Original setting through controls | An automated participant created a print shop with three people and three places. The server rejected an underage profile and missing reciprocal terms. A six-million report with a five-million earlier message stayed unresolved. Export and import into a new branch reproduced all 82 events by count and all three checkpoint hashes over two days. The trial form recorded the team role. |
| Market, seed 17, 24 adults, eight places | 30 days, 6,859 events. All 31 checkpoints matched. Two Chrome runs recorded 202 and 346 ms of backend work. No new inference during replay. |
| Market, seeds 0–19 | 600 days, 14,400 resident-days, 137,036 events. All 20 final states differed. All 600 daily replays matched. Local day execution p95 was 0.978 and 1.951 ms on consecutive trials, excluding storage and replay. |
| Evidence | 240 belief updates, 80 shift commitment updates and 2,672 directional relationship updates had matching personal observations. Each day's cash and meal totals agreed with receipts. |
| Memory | With seed 2, Huy offered to Mai before Vy on day three. Removing his memory of a shared meal changed the first recipient to Vy. The original seven-day result was also reproduced under the earlier engine. |
| Privacy | 1,000 hidden-reason pairs produced 4,000 equal uninformed packets, 2,000 changed informed packets and consistent Vy decisions. Another 1,000 private-message pairs preserved public counter cues, decisions and writer packets. |
| Durability | Stale revisions, foreign sessions, malformed rules, altered retries and duplicate submissions were checked. An injected day-two interruption rolled back the full command. A damaged journal in the test database failed verification. |

Backend run times include daily snapshot and journal writes before transaction completion. They exclude the browser, final transaction commit and subsequent projection fetch. The automated long run uses the same daily engine and reducer in memory. There is no resident prompt cache or vector retrieval system in this version.

The default market package digest starts with `1840c60db8dc`. The 30-day state digest starts with `c76238046f96`. The default alley package starts with `99bb0260a890`, and the seven-day state starts with `2e87bd8b513c`. These values apply to the stated engine and unchanged templates.

## Live model measurements

| Workload | Number | First response | Median | p95 | Total reported tokens |
|---|---:|---|---:|---:|---:|
| Validated counter command | 200 | 199 direct model lines, one checked local phrase | 662 ms | 788 ms | 52,181 |
| Original JSON instruction | 500 | 8 valid, 492 structural errors | 574 ms | 1,029 ms | 41,306 |
| Narrowed Boolean assessment | 500 | 500 valid, 500 correct | 548 ms | 659 ms | 48,346 |
| Independent language situations | 240 | 240 valid, 229 correct | 564 ms | 787 ms | 23,924 |

The scene limit was 96 output tokens with thinking off. Four intents had 29 commands each, three had 28. The only fallback was a shift confirmation. Maximum command latency was 1,165 ms. The latency sample used the standard counter path before adding opt-in interruption fixtures. The final Chrome check exercised the standard path again, the four variants, two real chat turns, model settings and reload.

The first structured run missed the 98% goal. All ten follow-up probes revealed Markdown fences in the baseline. One revised instruction specified exactly two legal records. The same strict single-record requirement rejected extra text, duplicate keys and non-Boolean values. The new 500-case run cleared the 98% target for this narrow task. It used 64 output tokens and thinking off. It neither validates arbitrary model-generated plans nor enables a model to authorize effects.

The 240 [situations](../examples/evaluation) contain 120 positive and 120 negative labels. Accuracy was 115/120 on development, 56/60 on calibration and 58/60 on holdout. All eleven mismatches were semantic. The final two holdout misses involved a reported term of address and a place-access condition. Keep source and access checks in the core.

| Group | Correct | Mismatches within group |
|---|---:|---|
| Perception | 36/40 | 08, 09, 23, 26 |
| Intent | 39/40 | 24 |
| Conflicting duties | 40/40 | None |
| Address | 37/40 | 15, 24, 34 |
| Implication | 38/40 | 11, 13 |
| Boundaries | 39/40 | 39 |

The approximate 95% Wilson interval is 88.6–99.1% for the 58/60 holdout score and 99.2–100% for 500/500 structural validity. Reused templates and one workstation limit generalization. The scenario labels have not been independently adjudicated. The Windows event loop logged one connection cleanup warning during the language run. All 240 requests returned complete records. No remote inference route was called.

## Failure drills and outstanding evidence

- Counter inspection confirmed +24 and +54 seconds, one dispatch, a blocked key, a conditional pause, a hidden arrival, a masked interruption and a dead phone. Synthetic tests separately covered transport errors, invalid model wording, timeouts, cancellation, stale bids, interrupted work and partial streams. Transport failure produced no substitute line. A completed invalid line could only be replaced with a separately checked phrase of the same intent.
- Each unattended 24-person day used zero model calls and USD 0 in variable inference charges. The target below USD 0.02 holds for that rule-based workload. The live model endpoint supplied token counts but no price or billing fields. No monetary figure can be assigned to its chat calls from these data. Electricity, equipment and operator time remain unpriced.
- The 60-scene reader set contains 59 accepted model lines and one validated local phrase. The 24 additional voice passages have three possible profiles each. Three offline forms were generated and their export paths tested. No independent reader scores have been entered. The 80% naturalness and role target and 95% intent target remain unverified.
- The second setting used the same engine and required no special backend path. Independent creator usability and time to complete are unmeasured. An independent trial should record which fields or validation messages required help.
- Hosted protocols and OpenRouter Decisions were checked only with fixtures. No controlled all-Qwen baseline, alternate live model or decision-provider prices were available on the enabled local route. The fivefold savings and three-point quality comparison are unverified.
- The bounded preview handles a single exchange and a single prior loan report. Broader rumor propagation, arbitrary phone calls, open-ended scene planning and multi-party conversations over the full month are outside these measurements.

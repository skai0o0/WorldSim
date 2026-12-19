# Internal alpha protocol, version 1

[Targets](evaluation.md) · [Corpus](../examples/evaluation) · [Loopback trial](../scripts/live_trial.py)

The trial is local and uses fictional data. Keep the deadlines and thresholds in [the target table](evaluation.md#4-proposed-alpha-targets) fixed for this round. Report failures, unknowns, missing routes and human ratings separately. Any unauthorized disclosure, forced action, duplicate effect or corrupted checkpoint blocks release.

## Machine checks

- Run the 20 seeds 0–19 through 30 full days with the market template. Require all daily checkpoints to match event replay, all activity to stop at the requested boundary, conservation of cash and meal inventory, and a personal observation for each changed tie, shift commitment and roster belief.
- Compare 1,000 pairs under different unobserved private reasons, spanning three board policies and five stock levels. Compare the entire packets of uninformed residents and their relevant choices. Require the two informed residents to have different packets. Separately vary private text in 1,000 counter commands and compare public observations, other decisions and writing requests.
- Measure 200 complete counter commands over seven approved intents from the ASGI send to the validated persisted response. Report p50, p95 (nearest rank), maximum, fallbacks, transport errors, token counts and billing coverage. The response time target is p95 below four seconds. The clock excludes scene setup, browser rendering and external network latency to the app.
- Measure first-attempt structural validity on 500 generated factual checks. Require at least 98% valid. Report wrong answers separately. Keep the original instruction and the narrowed [single Boolean contract](../server/assessment.py) in distinct runs. No automatic retry, JSON extraction from prose, string conversion, extra fields or repeated keys.
- Run the frozen assessment on the six UTF-8 TSV files in alphabetical filename order within each partition. Each scenario has a unique ID, a Vietnamese cue, a proposed inference and a human-readable reference label. True means the cue supports that particular inference. A negative label includes uncertainty. Limit scoring to the stated inference. No rule forces the resident to act. Never send labels, IDs, partition names, sibling cases or answer keys. Report schema errors, outages and false inferences. No post-hoc score threshold or prompt tuning on holdout.
- In each topic, cases 01–20 are development, 21–30 calibration and 31–40 holdout. Keep new variants together with their parent. The source set is manually authored for the project and has no independent adjudication yet. The 500 generated controls and the 240 independent situations are different tests. The latter is an evidence test, separate from blind review of language generation.

### Repeat the latency sample

Run `./.venv/Scripts/python.exe -m scripts.live_trial --mode counter` from the repository root with the local inference service running. The command uses `worldsim_test` and the same seven counter commands as the original baseline. Let it finish before running other integration tests. It prints a unique filename under `.local` and preserves the baseline. This mode skips the 500 structured controls.

Pass that file to `./.venv/Scripts/python.exe -m scripts.alpha_review --counter <path>`. Compare `measurements.counter_repeat` with `measurements.turn`. The repeat must cover all 200 commands in the specified order with one requested model. A failed attempt stays in the elapsed-time sample and prevents a pass. An abort after three consecutive outages leaves no completed report.

The writer records call duration and available usage even on transport failure. Earlier failures may lack timing. Count failed calls in overall latency and cost coverage. Exclude them from the completed reply count and its timing breakdown. The remaining duration is the same completed turn's elapsed time minus the writer duration, including API handling, database work, validation and serialization. Each p95 uses its own sorted sample. Adding these two percentiles does not reproduce total p95. Missing prices remain unknown.

## External evidence

The [original 60 counter cues](../examples/reader-scenes.tsv) informed an editorial revision. Keep their archived forms intact and reuse these cues for regression checks. The [new reading set](../examples/reader-holdout.tsv) was frozen in `c329ebc` before generation. It has a separate fingerprint, shuffle and archive. Do not use these cues for tuning while assessing this build. Keep editorial approvals separate from the three individual responses.

Use 60 held-out scenes and 24 additional voice comparisons for the independent Vietnamese reader review. Keep the three readers separate. Two must know the local setting. Keep source labels hidden. Record disagreement and require adjudication on any two-point gap. Do not infer a naturalness rating from response time, schema validity or an automatic classifier.

The [form builder](../scripts/reader_trial.py) tests seven intents with the validated production vocabulary. These are conditional wording tests with a given intent. They exclude decision selection. The 24 separate passages use three anonymized coworker profiles with the same role and similar age. The builder preserves the existing optional-object omission, checks for identifying address and randomizes question and candidate order. A completed comparison with invalid formatting or a prohibited address can be regenerated up to twice. This applies only to the 24 comparison passages. An outage stops generation. The private audit keeps usage per attempt and the first valid line. For each of the 60 scenes count a pass for naturalness and role only if both medians reach 4, and count intent preservation when median fidelity reaches 4. Keep the other scores and notes for review.

1. Both rounds are already prepared on the development workstation. The current round lives in `.local/reader-holdout/`. Only in a fresh workspace use `./.venv/Scripts/python.exe -m scripts.reader_trial --round holdout` with the local model. Preparation refuses a nonempty destination. Omitting the round selects the original collection under `.local/reader-review/`.
2. For an existing round with older forms, run `./.venv/Scripts/python.exe -m scripts.reader_trial --refresh`. This checks all three original pages, question order, choices and answer keys against the archived rows. It writes updated pages under `.local/reader-review/resumable/` without new inference. Keep all the originals, `keys.json` and `audit.json` private. A mismatch stops the refresh.
3. Use only the three individual HTML files from the current round, one per reader. The original round uses copies under `resumable/`. **Lưu bản nháp** downloads a private file with the current answers, notes and position. **Mở bản nháp** restores it on the matching page. **Câu còn thiếu** jumps to an incomplete item. The page has no server or automatic browser storage. Check the download before closing it.
4. **Tải kết quả** exports the completed response file. Keep drafts on the reader's machine. Place only final returns in the private review folder. New responses carry a fingerprint of the reader number and visible items. The scorer flags older returns in `unbound_readers` only when the corresponding original page lacked a fingerprint. Confirm their round manually. Check reader qualifications and identity separately for every return.

### Creator exercise and recovery

Invite an independent creator to use the workstation in a **fresh browser profile**. Open the [creator exercise](http://127.0.0.1:8781/?trial=creator). It starts from two unnamed people and two unnamed places, hides templates and JSON editing, and skips loading chat and world history. The exercise uses the normal editor and API. Its page is a convenience within the current browser session, so use a separate profile for privacy. The test world stays on the local server.

1. Select **Bắt đầu buổi thử**. Build another setting and assign at least one directional form of address. Run at least one day, inspect the journal and select **Phát lại** from day zero. The top panel allows early feedback and a partial export.
2. After an accidental reload in the same tab, select **Tiếp tục buổi thử**. The server checks the browser owner before reopening the draft or the saved world. The original start time includes time away. Recovery never advances the simulation. If a run is still outstanding, **Kiểm tra lại** submits the same command. A confirmed day is already visible.
3. Enter feedback again after reload. The tab temporarily keeps the fictional draft, selected person and place, trial identifiers and any pending run. A committed world replaces the draft. Role, assistance and notes stay out of browser storage and the server. A closed tab or disabled storage can prevent recovery. Choosing a new exercise replaces the tab's draft after confirmation.
4. Replay again after recovery or any new day. A complete export requires the latest verified revision. If another tab advanced the world, review the new day before downloading again. Keep the resulting `creator-review.json` private. Export again after changing feedback.

The file contains elapsed time, a recovery count, self-reported participation and help, an optional note, counts, version and final replay hash. Free text can contain personal information. The offline review flags recovered independent sessions for a continuity check. Older files have an unknown recovery count. Check independence, the actual setting and single-session completion separately. A team exercise cannot satisfy this criterion.

Keep remote routes disabled during local development. Compare costs only when the same cases, pricing, retries, result quality and sampling conditions are available for every arm. No model requests in an autonomous day means zero model usage for that day. Local energy, hardware and operator costs remain separate.

## Review the evidence

Use the same `--round holdout` option on the scoring, review-form and adjudication commands for the new collection. Place its three private final returns in their own folder. The scorer verifies the frozen prompts, item order, page identities and answer keys before calculating medians. Anonymous legacy files cannot count toward this round.

```powershell
./.venv/Scripts/python.exe -m scripts.alpha_review --round holdout --readers .local/reader-holdout/reader-1.json .local/reader-holdout/reader-2.json .local/reader-holdout/reader-3.json
```

Run the [offline review](../scripts/alpha_review.py) with only the files actually available. The first command recomputes counts and percentiles from local measurements. The other input groups can be provided separately or combined. Paths in the examples assume the reviewer has placed the private files under `.local`. No command in this section contacts inference or writes to the database.

```powershell
./.venv/Scripts/python.exe -m scripts.alpha_review
./.venv/Scripts/python.exe -m scripts.alpha_review --creator .local/creator-review.json
./.venv/Scripts/python.exe -m scripts.alpha_review --readers .local/reader-1.json .local/reader-2.json .local/reader-3.json
./.venv/Scripts/python.exe -m scripts.alpha_review --routes .local/rubric.json .local/baseline.json .local/routed.json
```

The review index maps each disputed dimension to the item shown to each reader. If the result says `adjudicate`, generate a private page and have a human review the disputed fields. Keep it separate from the readers. It contains their free text, which could identify them. The page omits reader numbers, answer keys and model attribution. Enter a score and reason for each field before downloading `adjudication.json`.

```powershell
./.venv/Scripts/python.exe -m scripts.reader_trial --score .local/reader-1.json .local/reader-2.json .local/reader-3.json --review-form
# Open .local/reader-review/adjudication.html privately. Store the finished return under .local.
./.venv/Scripts/python.exe -m scripts.alpha_review --readers .local/reader-1.json .local/reader-2.json .local/reader-3.json --adjudication .local/adjudication.json
```

The original medians and review index stay in the report. The separate `adjudicated` counts use the human rating for each disputed dimension and retain all other medians. Report both sets. The voice scores stay unchanged. The review is bound to all three forms and complete responses, including the notes. If a response changes, archive the old review page and its return privately before generating a new one. The tool refuses to overwrite a review page. The summary omits raw notes. Creator reports and reader independence still require human confirmation.

### Decision packets and local order checks

The [decision set](../examples/decisions) uses 168 new fictional situations. The older 240 Boolean judgments remain a separate evidence test. Each of six topics has three development cases, three calibration cases and 22 held-out cases. Each speaker receives a first-person cue, three possible actions and an option to abstain. In 45 situations two different actions are acceptable. The labels are project-authored and still need independent review.

Run these commands from the repository root. Only the two pilot commands make inference calls. They require the owner's loopback model and hosted providers disabled.

```powershell
./.venv/Scripts/python.exe -m scripts.decision_trial prepare
./.venv/Scripts/python.exe -m scripts.decision_trial pilot --contract original
./.venv/Scripts/python.exe -m scripts.decision_trial pilot --contract explicit
```

The [builder](../scripts/decision_trial.py) assigns opaque letters by sorting hashes of each cue and action. It writes a separate `rubric.json` and `packets.json` under `.local/decision-trial/<round>`. The round is the canonical digest of the entire rubric including the ordered packet hashes. Existing mismatched files stop preparation. Use the rubric from that round for `--routes`. Send only the selected packet through `Packet.chat()` or `Packet.decision(model)`. Both carry the same role, evidence, task and ordered meanings. The TSV columns, case IDs, splits and keys stay with the evaluator. Treat all listed actions as proposals for an offline exercise. Never apply them as world events.

Each pilot runs the six orders of the three actions with their IDs unchanged and abstention last. This gives 216 sequential attempts across 36 situations. The 132 holdout cases remain unused in the pilot. The original request describes the JSON shape. The explicit request lists the four legal outputs. Both use the same strict parser. Invalid answers, abstentions and outages remain in the denominator. Fluctuation across orders can include sampling variability. Six attempts on one situation do not establish six independent results.

Each run saves a new private JSONL log without prompts, drafts or credentials. To review one run use `./.venv/Scripts/python.exe -m scripts.decision_trial review --log <path-to-log>`. The reviewer checks that the expected set of ordered packets occurred exactly once and rejects mixed contracts. Record original-order acceptance, acceptance under every ordering, action changes, schema failures, timing and billing coverage. Local order checks cannot serve as either arm of the paired cost experiment.

### Paired attempt log

The [paired trial](../scripts/paired_trial.py) prepares requests, records individual attempts and checks their order before scoring. Its command line is offline. The two example model IDs are candidates. Availability, supported settings, provider identity and billing require separate verification. Keep hosted services off during development.

```powershell
./.venv/Scripts/python.exe -m scripts.paired_trial prepare
./.venv/Scripts/python.exe -m scripts.paired_trial rehearse
./.venv/Scripts/python.exe -m scripts.paired_trial review --log <path-to-log>
./.venv/Scripts/python.exe -m scripts.alpha_review --round holdout --paired <path-to-log>
```

Preparation checks the entire frozen rubric, its accepted actions and the primary order of all 168 packets. It writes `plan.json` and `requests.json` under `.local/decision-trial/<round>/<settings>/`. Existing files must match. The plan contains hashes and arm order. The request file holds bodies indexed by request hash. Only one body goes to an adapter at a time. Keep the plan, answer keys, case IDs, splits and file paths with the evaluator. The fingerprint covers the protocol, the complete request body and the order of the decision criteria, which sorted JSON keys alone would lose.

| Trial choice | Frozen behavior for `paired_v1` |
|---|---|
| Order | Serial. The first arm alternates by case. Each arm goes first 84 times. |
| Baseline | One chat request to `qwen/qwen4-35b-a3b` with low reasoning effort, 512 output tokens and the four explicit JSON choices. |
| Routed | One choice request to `typesafe/jev-1.14`. Only a valid `uncertain` answer schedules one Qwen call using the original chat body. |
| Failure | Invalid answers, transport failures and Qwen abstentions leave the action unresolved. Every attempt contributes its time and known charge. The collector may make no hidden retries. |
| Cost | Include provider or invoice charges for both attempts. Any unpriced attempt makes its aggregate price unknown. |

The rehearsal feeds synthetic answers through the two validators, with explicit outages, rejected answers and abstentions. It writes a fresh local fixture log and requires an identical result on replay. It sends no requests, including for the holdout. Its zero durations are placeholders. No rehearsal can establish speed, quality or cost.

For an independently authorized experiment, `capture(pairs, folder, receive, evidence=...)` takes a collector that receives just the protocol and a copy of the body. Use the saved round, a private folder and the appropriate evidence label. The collector returns a `Receipt` with the complete public chat answer or Decisions JSON, elapsed milliseconds, reported model and billing information when provided. An outage has a null answer. Read chat metadata from the validated stream. For Decisions the recorder also checks the response's model and usage, retaining a known charge even for a rejected choice. Never substitute the requested name for a missing reported name. Only an actual controlled experiment can supply `measured` evidence.

Each JSONL line binds the run, evidence type, settings, packet, exact request, policy, requested and reported models, elapsed time, status, validated action and billing. It omits prompts, drafts, private reasoning and credentials. An interrupted log stays private and incomplete. Replay rejects missing or extra attempts, swapped arms, a different model version and a changed request. Review original provider records separately. File consistency cannot attest to the weights or the invoice.

### Paired routing evidence

The [comparison tool](../scripts/compare_routes.py) also accepts the earlier three-file format via `--routes`. Use one format per review. The alpha summary marks a different rubric as `unverified` and keeps its descriptive totals. The three-file format cannot reconstruct request order or check individual payloads. Freeze the accepted actions before collecting the results. A single Boolean evidence classification or a reader score cannot substitute for a decision experiment.

| Input | Fields |
|---|---|
| Rubric | Array of `case_id`, `topic`, `split`, `packet_hash`, offered action IDs in `options` and accepted IDs in `acceptable`. Use `development`, `calibration` or `holdout`. Earlier rubrics without `options` can still be read. |
| Each arm | `policy` of `all_qwen` or `routed`, `evidence` of `measured` or `fixture`, `settings_hash` and a `rows` array |
| Per case | `case_id`, `packet_hash`, total `ms`, final validated `action` or null, and every attempted model call in an ordered `calls` array |
| Per call | `requested` and `reported` model IDs, `status` of `ok`, `invalid`, `abstain` or `outage`, `cost_usd` and `billing` of `provider`, `invoice` or `unknown`. Use null for unavailable model IDs and prices. The requested ID is required. |

Use lowercase hex SHA-256 over canonical UTF-8 JSON with sorted keys and compact separators. Hash the identical authorized evidence, role, task and ordered action meanings per case. Separately hash the common experiment configuration, including model versions, sampling, retry limits and concurrency. Leave routing policy outside that shared hash. Keep results, reference labels, identifying information and credentials outside the input packets. The hashes check agreement between supplied records. Review original provenance separately.

The tool rejects duplicate or mismatched cases. It includes failed attempts and escalations in spending. Unresolved actions count against the full denominator. The fivefold comparison uses total spend for the identical set. The report also shows spend per thousand acceptable actions. Unknown billing, missing reported identities, synthetic data and a zero-cost baseline cannot establish savings. Only the holdout is used for the review decision.

Keep one primary order per situation. Repeating an identical packet under another ID invalidates the sample. A call selecting `uncertain` has status `abstain` and no action. A later escalation counts as another attempt. A missing accepted baseline or a holdout with only the same reported model leaves the comparison unverified. Check `gaps` and `holdout_topics` separately from the descriptive totals over all splits. Compare the provider records to the declared model IDs, settings and paid amounts before interpreting a result. An ID alone cannot verify the weights served.

Paired loss in percentage points equals 100 times baseline-only successes minus routed-only successes, divided by the case count. As a conservative sample-size diagnostic, the upper Wilson endpoint for the baseline-only proportion ignores all gains. It assumes independent cases. Even zero losses in 60 cases cannot resolve three points with this check. Expand the holdout when inconclusive. A result flagged for measurement review still needs verification of costs, model versions and independence.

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

## External evidence

Use 60 held-out scenes and 24 additional voice comparisons for the independent Vietnamese reader review. Keep the three readers separate. Two must know the local setting. Keep source labels hidden. Record disagreement and require adjudication on any two-point gap. Do not infer a naturalness rating from response time, schema validity or an automatic classifier.

Use the [reading prompts](../examples/reader-scenes.tsv) and [form builder](../scripts/reader_trial.py). The 60 scenes cover seven intents with new cues and the same validated production vocabulary. These are conditional wording tests with a given intent. They exclude decision selection. The 24 separate passages use three anonymized coworker profiles with the same role and similar age. The builder removes optional personal references from those comparisons and randomizes question and candidate order. For each of the 60 scenes count a pass for naturalness and role only if both medians reach 4, and count intent preservation when median fidelity reaches 4. Keep the other scores and notes for review.

1. In a fresh workspace run `./.venv/Scripts/python.exe -m scripts.reader_trial` to prepare the local forms. The tool preserves existing rounds. The workstation already has a round. The generated files remain under the ignored directory `.local/reader-review`.
2. Open `reader-1.html`, `reader-2.html` and `reader-3.html` separately, one per reader. Keep `keys.json` and `audit.json` private. Each form runs offline. **Tải kết quả** exports the response file. No score is sent to a server. Keep the page open until export.
3. With the three independent JSON returns, run `./.venv/Scripts/python.exe -m scripts.reader_trial --score reader-1.json reader-2.json reader-3.json` using the actual paths. Check the reader qualifications and identity separately. A form identifier alone cannot establish independence. Resolve flagged disagreements with the original notes before reporting final scores.

Invite an independent creator to use the workstation in a **fresh browser profile**. Open the [creator exercise](http://127.0.0.1:8781/?trial=creator). It starts from two unnamed people and two unnamed places, hides templates and JSON editing, and skips loading chat and world history. The exercise uses the normal editor and API. Its page is a convenience within the current browser session, so use a separate profile for privacy. The test world stays on the local server.

The participant starts the timer, builds another setting, assigns address terms, runs at least one day and replays from day zero. The top panel lets them report help or stop early and export a partial result. Reloading loses the timer. The return file has elapsed time, self-reported participation and help, an optional note, counts, version and final replay hash. Free text can contain personal information. Keep the file private. Check independence, the actual setting and single-session completion separately. A team exercise cannot satisfy this criterion.

Keep remote routes disabled during local development. Compare costs only when the same cases, pricing, retries, result quality and sampling conditions are available for every arm. No model requests in an autonomous day means zero model usage for that day. Local energy, hardware and operator costs remain separate.

## Review the evidence

Run the [offline review](../scripts/alpha_review.py) with only the files actually available. The first command recomputes counts and percentiles from local measurements. The other input groups can be provided separately or combined. Paths in the examples assume the reviewer has placed the private files under `.local`. No command in this section contacts inference or writes to the database.

```powershell
./.venv/Scripts/python.exe -m scripts.alpha_review
./.venv/Scripts/python.exe -m scripts.alpha_review --creator .local/creator-review.json
./.venv/Scripts/python.exe -m scripts.alpha_review --readers .local/reader-1.json .local/reader-2.json .local/reader-3.json
./.venv/Scripts/python.exe -m scripts.alpha_review --routes .local/rubric.json .local/baseline.json .local/routed.json
```

The review index maps each disputed dimension to the item shown to each individual reader. Use the item numbers to review their original notes privately. Keep the pre-adjudication counts alongside the final determination. The output omits raw notes. Creator reports and observed reader thresholds require independent confirmation.

### Paired routing evidence

The [comparison tool](../scripts/compare_routes.py) consumes redacted JSON from a controlled experiment. Freeze the accepted actions before collecting the results. A single Boolean evidence classification or a reader score cannot substitute for a decision experiment.

| Input | Fields |
|---|---|
| Rubric | Array of `case_id`, `topic`, `split`, `packet_hash`, and an `acceptable` array of allowed action IDs. Use `development`, `calibration` or `holdout`. |
| Each arm | `policy` of `all_qwen` or `routed`, `evidence` of `measured` or `fixture`, `settings_hash` and a `rows` array |
| Per case | `case_id`, `packet_hash`, total `ms`, final validated `action` or null, and every attempted model call in an ordered `calls` array |
| Per call | `requested` and `reported` model IDs, `status` of `ok`, `invalid`, `abstain` or `outage`, `cost_usd` and `billing` of `provider`, `invoice` or `unknown`. Use null for unavailable model IDs and prices. The requested ID is required. |

Use lowercase hex SHA-256 over canonical UTF-8 JSON with sorted keys and compact separators. Hash the identical authorized evidence, role, task and ordered action meanings per case. Separately hash the common experiment configuration, including model versions, sampling, retry limits and concurrency. Leave routing policy outside that shared hash. Keep results, reference labels, identifying information and credentials outside the input packets. The hashes check agreement between supplied records. Review original provenance separately.

The tool rejects duplicate or mismatched cases. It includes failed attempts and escalations in spending. Unresolved actions count against the full denominator. The fivefold comparison uses total spend for the identical set. The report also shows spend per thousand acceptable actions. Unknown billing, missing reported identities, synthetic data and a zero-cost baseline cannot establish savings. Only the holdout is used for the review decision.

Paired loss in percentage points equals 100 times baseline-only successes minus routed-only successes, divided by the case count. As a conservative sample-size diagnostic, the upper Wilson endpoint for the baseline-only proportion ignores all gains. It assumes independent cases. Even zero losses in 60 cases cannot resolve three points with this check. Expand the holdout when inconclusive. A result flagged for measurement review still needs verification of costs, model versions and independence.

# Local development

Migration `0008_reunion` binds each of the two [guest branches](scene.md#meeting-an-old-teammate) to its visitor and keeps all earlier counter branches bound to Vy. Downgrade refuses to relabel existing guest saves. The reunion browser test uses a fresh session to compare masked writer packets, reload a pending identity, switch roles, and check disclosure during a change of audience.

[Overview](../README.md) · [Architecture](architecture.md) · [Model configuration](inference.md)

WorldSim opens on [resident play](http://127.0.0.1:8781/). It also includes [model chat](http://127.0.0.1:8781/#chat), an independent [counter scene](scene.md) and [neighborhood previews](neighborhood.md). Start the model server separately for chat and resident dialogue. Keep the same address and browser profile to retain access to your conversations, scenes and worlds.

Migration `0006_encounters` adds two tables for [participant conversations at a saved minute](neighborhood.md#speak-at-a-saved-minute). The original frame stays immutable. The current room, clock and stop state live in the branch state. New speech steps carry their own audiences. Old rows without that field use the original room. A restart marks any in-progress command interrupted. Future reads of the same ID return the saved prefix. The preview and its replay never call a model.

Migration `0007_creator_trials` keeps a [creator exercise](alpha-protocol.md#creator-exercise-and-recovery) bound to its owner. `POST /api/worlds/trials` starts a timer once per UUID. The trial editor supplies `trial_id` on world creation. A row lock binds one new world in the creation transaction. An existing preview or a fork cannot satisfy this exercise. The trial requires address terms before creation so that missing terms can be corrected in the editor. The ordinary editor still allows unrelated residents.

`GET /api/worlds/trials/{id}` returns elapsed time and the committed world ID, version, revision and checkpoint hash. This read performs no inference, run or replay. After reload the page checks ownership before restoring its tab draft. The browser keeps the original creation key and any outstanding run ID. Once the server has advanced, its revision supersedes the pending command. Export checks the current revision and final hash again. The timer measures elapsed wall time for the exercise only.

The [shift](neighborhood.md#decide-about-a-shift) and [lunch](neighborhood.md#choose-at-lunch) decisions share one branch in the existing JSONB state. The server accepts earlier lunch-only saves. It replays the original prefix, committed answers and bounded events before applying the next decision. The per-resident shift inspector reads only the saved branch receipts. Run `./.venv/Scripts/python.exe -m pytest -q tests/test_encounters.py tests/test_life.py` to check the queue, including two different private reasons with identical bystander packets, a deferred request followed by lunch, and a departure before delivery. The browser exercise uses fictional decisions and the local model for subsequent speech.

The [overnight schedule](neighborhood.md#follow-the-next-shift) uses `POST /api/encounters/{id}/schedule` with a fresh `id`, the current `expected_revision` and `action`. Start with `start`, then use only actions from the current question. The owner and role are fixed by the encounter. A single transaction locks the session and branch, checks the authenticated day and committed event prefixes, and stores the action, personal snapshot, journal and next pause. This queue uses local rules and no inference. Duplicate commands return the latest state. A changed question, command payload, revision or journal prefix cannot authorize a new effect.

The room clock and cards remain the archived conversation frame. `schedule.day`, `schedule.minute`, `schedule.second` and `schedule.body` describe the participant at the new pause. `GET /api/encounters/{id}/schedule/{person}` selects that person's receipts and physical actions from the committed continuation only. No read advances the queue. Check the private encounter and parent replay separately, including a parent that has run only one day.

For [speech at a decision](neighborhood.md#talk-during-a-scheduled-pause), send `id`, `expected_revision`, `listener` and marked `text` to `POST /api/encounters/{id}/schedule/speech`. The server restores the participant branch through its last committed event, including an unfinished minute, checks its saved state hash when present and derives the contacts and audience. It checks the frame again after inference. A pending reply blocks a new listener or schedule action. An overlong wait stops with `pause_limit`. Explicit waits and decisions share one clock within the minute.

The first step of the existing JSONB turn plan records the day, minute, schedule command count and listener. No change to migration 0006 is required. The owner view separates `schedule.turns` from the earlier room's `turns`. For a resident's audible lines, `GET /api/encounters/{id}/schedule/speech/{person}` projects each committed audience separately. The room observation endpoint excludes all scheduled dialogue. The writer receives only the approved choice and relevant evidence for the selected resident. Vary the requester's private reason and compare the uninformed resident's complete packet.

The [pause handler](../server/encounters/pause.py) stores a short report per bystander and shift checkpoint alongside the published line. Only validated firsthand answers can supply this evidence. A failed call, an unheard draft or a secondhand answer generates no report. A choice in the same minute retains these reports. Moving to another minute expires them. The [dialogue selector](../server/encounters/dialogue.py) checks the actor, place, audience and board policy again. A retelling packet carries the audible source and time. The witness's private observation ID and the full list of people present stay outside that packet.

## Start on this workstation

The prepared workspace includes a virtual environment, npm dependencies, a built client and a separate PostgreSQL cluster. Double-click `worldsim.bat` at the repository root to open the interactive status and update menu, or run one of its subcommands directly:

```powershell
.\worldsim.bat update     # Sync changed deps, migrate worldsim & worldsim_test, rebuild UI, restart API 8781
.\worldsim.bat quick      # Migrate DB and restart API 8781 without rebuilding client
.\worldsim.bat start      # Start or restart WorldSim (alias for update)
.\worldsim.bat dev        # Ensure DB + API 8781 run, then launch Vite hot reload on 5187
.\worldsim.bat sync       # Install deps, migrate both DBs, regenerate schema.ts (if running) and build client
.\worldsim.bat check      # Run ruff, pytest and client build
.\worldsim.bat status     # Show DB/API health, stale-change flags and key-free routing summary
.\worldsim.bat logs       # Tail .local/api.log, output.log and postgres.log
.\worldsim.bat stop       # Stop only API 8781
.\worldsim.bat stop-all   # Stop both API 8781 and PostgreSQL 55487
```

The underlying PowerShell scripts remain available when you need direct control:

```powershell
./scripts/start.ps1 -SkipBuild
```

The launcher starts the project database if needed, migrates it and starts one hidden FastAPI process serving the compiled client. It prompts for the inference key with hidden input when the backend environment has no key. The prompt stores the key in the running process environment. A new start requires the key again. The project keeps no inference key in source control.

Omit `-SkipBuild` to rebuild the client. Save work before stopping. To stop only the application, run `./scripts/stop.ps1`. To stop its private database as well, run `./scripts/stop.ps1 -WithDatabase`. Stopping the API interrupts active requests. On startup it marks unfinished turns interrupted and preserves committed messages.

### Check that PostgreSQL survives the launch terminal

The Windows launcher gives PostgreSQL a separate hidden console. It waits for the readiness result from `pg_ctl`. This keeps the database alive when the terminal that collected the inference key closes.

For a regression check, start with a stopped local cluster. In a temporary PowerShell window run `./scripts/database.ps1 start`. Close that window when the ready message appears. In another window run `./scripts/database.ps1 status` and then `./.venv/Scripts/python.exe -m pytest -q tests/test_life.py`. Confirm the database remains on loopback port 55487 and the stored checkpoint test passes. A running API on port 8781 alone cannot establish database health.

## First installation on another machine

Use Python 3.12, Node.js 24, PostgreSQL 17 and PowerShell on Windows. The launcher looks for PostgreSQL in `C:\Program Files\PostgreSQL\17\bin`. Set `WORLDSIM_PG_BIN` to use another binary directory.

```powershell
py -3.12 -m venv .venv
./.venv/Scripts/python.exe -m pip install -r requirements.txt
npm --prefix client ci
./scripts/start.ps1
```

The default PostgreSQL cluster listens on loopback port 55487. Its databases are `worldsim` and `worldsim_test`. Keep the ignored `.local` directory private. It contains the PostgreSQL files, generated development database password, logs and any locally generated test screenshots. Preserve it across launches. This cluster is isolated from the machine's existing PostgreSQL service.

For an existing dedicated PostgreSQL installation, supply a PostgreSQL connection URL in `WORLDSIM_DATABASE_URL` and run `./scripts/start.ps1 -ExternalDatabase`. Supply a separate `WORLDSIM_TEST_DATABASE_URL` ending in the database name `worldsim_test` for tests. The API runs one worker per database. Keep it on loopback. The session cookie identifies a browser profile, with no account recovery or remote login. Clearing cookies removes that browser's access to its previous conversations.

## Inference

The backend reads the [environment template](../.env.example) settings from the process or an optional ignored root `.env` file. Use the hidden prompt to avoid saving the key on disk. Never prefix private settings with `VITE_`.

- Click the current model at the bottom of the sidebar. Select a profile, reasoning setting and output limit. **Áp dụng** saves the selection for subsequent sends. Loopback preferences survive a reload. Remote selections expire on reload. **Về mặc định** restores the initial preset in the dialog. Click **Áp dụng** to confirm it.
- The initial self-hosted Gemma preset disables thinking and allows 512 output tokens. The output limit includes reasoning. Try a larger limit when enabling thinking. A truncated stream cannot commit. When configured, explicit reasoning budgets reserve at least 64 tokens for the final answer.
- Opening the settings panel makes no generation request. Inspect **Chọn model** for the requested model and exact public control fields. Compare **Sinh câu trả lời** for the reported model, reasoning usage and cost when returned. Two catalog IDs may point at the same deployment. No automatic fallback or alternate key is used.
- The initial context includes the current input, up to 12 complete earlier exchanges and a short system instruction. History is cut at whole pairs to stay within 16,000 message characters. This is a character limit. Model token usage comes from the server when available.
- Click **Luồng xử lý** to view the latest turn or the flow icon under an earlier message to inspect that turn. Expand **Chuẩn bị ngữ cảnh** for the actual message selection and per-turn model names. Compare the requested mode under **Chọn model** with the observed reasoning signal under **Sinh câu trả lời**. The same panel shows timing, reported model, available token counts and reported cost. **Dữ liệu JSON** expands the safe stage metadata.
- The input of a failed turn stays visible. An explicit retry uses the current profile and a new turn ID. A lost acknowledgment can be checked using the same client turn ID. Reloading mid-generation reconnects to the active turn.

### Additional routes

The backend queries the owner's model catalog at startup and exposes the configured model and recognized Gemma aliases. If discovery fails, the configured model stays available. Set `WORLDSIM_INFERENCE_MODEL` and `WORLDSIM_INFERENCE_CODEC` together when changing the primary model family. An unrecognized model uses the generic compatible mode unless the operator selects a codec.

For more servers, copy only the desired entries from [chat-profiles.json](../examples/chat-profiles.json) to `.local/chat-profiles.json`. Set `WORLDSIM_PROFILES_FILE=.local/chat-profiles.json` in the backend environment and restart. Example ports and model names must match the actual deployment. Each custom entry requires an independent credential variable matching `WORLDSIM_CUSTOM_*KEY` and a complete API root including its version prefix. The service permits HTTP on loopback and requires HTTPS elsewhere. No browser request can supply a URL or key. Use one of the following codecs after checking the server's request and stream formats.

| Codec | Reasoning settings |
|---|---|
| `compatible` | Provider default |
| `gemma4_template` | Off, on or default |
| `qwen4_template` | Off, low, high, xhigh or default |
| `deepseek_native` | Off, low, high, max or default |

Leave `WORLDSIM_ENABLE_HOSTED=0` in development. OpenRouter, Venice and Google profiles require a separate opt-in environment, corresponding API keys and configured models. The first two check their model catalogs. Gemini exposes only explicitly configured efforts. Verify remote routes using fictional data before sending private conversations. A change of endpoint sends the same selected history to the new endpoint on the next turn.

The [decision adapter](../server/decisions.py) accepts typed choice requests separately from chat. The offline suite checks the [sample request](../examples/decision-request.json) against a simulated OpenRouter catalog and response. No user chat invokes Decisions in this milestone.

## Local access

Migration `0005_sessions` registers the existing owner digests from conversations, scenes and worlds. A first visit to `GET /api/profiles` creates an opaque cookie and stores its digest. A missing or revoked digest cannot read or update an owned resource. A subsequent profile bootstrap gives that browser a fresh identity. No conversation or branch transfers to it. Revocation is an operator operation in [sessions.py](../server/sessions.py) with no public route. Never revoke an owner's session as part of a demonstration.

The chat and scene services recheck authority after inference, before committing. A revocation that wins the race leaves previously committed effects in place and interrupts pending publication. The browser profile still controls access to its local history. Use a fresh browser profile for each independent trial.

## Development and tests

Run the client with hot reload against the running API using `npm --prefix client run dev` and [open Vite](http://127.0.0.1:5187/). Run `npm --prefix client run types` after API schema changes. Restart the API after backend changes.

```powershell
./.venv/Scripts/python.exe -m pytest -q
./.venv/Scripts/ruff.exe check server migrations tests
npm --prefix client run build
node client/tests/play.mjs
node client/tests/cognition.mjs
node client/tests/conversation.mjs
node client/tests/discussion.mjs
node client/tests/addressing.mjs
node client/tests/profile-rules.mjs
node client/tests/relationships.mjs
node client/tests/courtship.mjs
node client/tests/play-calls.mjs
node client/tests/spaces.mjs
node client/tests/loans.mjs
node client/tests/smoke.mjs
node client/tests/profiles.mjs
node client/tests/scene.mjs
node client/tests/calls.mjs
node client/tests/reunion.mjs
node client/tests/worlds.mjs
node client/tests/encounters.mjs
node client/tests/creator.mjs
```

The Python suite uses synthetic model output, the [stream fixtures](../examples/stream-cases.json) and real PostgreSQL transactions in the test database. The browser smoke test uses installed Chrome, a fresh browser session and the **live local model**. It sends fictional data, tests history, reload, cancellation and trace inspection, and saves screenshots under `.local`. Its isolated conversations remain in the local development database. Set `WORLDSIM_BROWSER=msedge` to use Edge.

The [room conversation check](play.md#passing-a-question-around-the-table) uses the ordinary resident entry, leaves the recipient open, switches between shifts and personal plans, and resumes a paused command on mobile. The synthetic cases in `tests/test_conversation.py` vary private evidence, change the people in the room, check expired references and reject stale choices.

The [loan check](play.md#loans-and-repayments) compares three histories and drafts a new request in a creator save. It reports the number of voluntary agreements. For each agreement it also checks actual cash, repayment, reload, a bystander and mobile layout. The synthetic cases in `tests/test_loans.py` force both directions, silence, service failures, stale terms and rejected amounts independently of the model's choices.

The profiles check expects the two local Gemma aliases. It runs [every advertised mode](inference.md#local-profile-check), checks that the default omits the template override, inspects historical labels after reload and restores the preset in the narrow layout. The scene check calls the live loopback model for seven resident intents. It checks separate branches, audience privacy, read and delivery times, conditional stops, inspector output and navigation. Keep the original loopback preset available for this test. Check `.local/api.log` and `.local/postgres.log` for startup errors.

The worlds check creates isolated previews, inspects a resident packet and a prior message, compares board access, switches to a second setting and verifies a full month at desktop and narrow widths. The [alpha results](alpha-results.md) list the longer, optional trial commands. They are separate from the regular suite.

The creator check builds a print shop using only controls, tests invalid entries, checks the trial export, imports the package into another world and compares replay checkpoints. The optional `node client/tests/pause.mjs` leaves a scene idle for five real minutes, closes and reopens the tab, compares the complete projection and issues a single explicit wait.

With an archived reading round, use `./.venv/Scripts/python.exe -m scripts.reader_trial --refresh` before running `node client/tests/readers.mjs` on older forms. Run `node client/tests/readers.mjs --holdout` to check the new round separately. The browser test exercises draft recovery, rejection of mismatched files, final downloads and a single disputed field. It passes generated responses to the local scorer in memory and discards them. See [evidence review](alpha-protocol.md#review-the-evidence) for the offline summary.

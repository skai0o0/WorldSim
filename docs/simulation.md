# Social simulation

[Overview](../README.md) · [Conversation](conversation.md) · [Model context](context.md) · [Evaluation](evaluation.md)

## 1. Creator authority

Each world package has a version and initial data. The editor should let a creator compare two copies of a day under different rules. For example, who still has a reason to ask Mai about her shift if only managers can see the board?

| Domain | Example | Mechanism |
|---|---|---|
| Space, time and resources | Closing time at 21:00, twelve minutes home, one key | Connected places, schedules, occupancy intervals and resource transactions |
| Perception | A partition blocks sight, a blender masks a phrase, a message must be opened | Sense, distance, channel, attention and time |
| Institutions | Managers confirm shift swaps, staff read their own shop's board | Roles, eligibility and published fields |
| Social norms | Give notice before asking for cover, keep promises | Preferences, expectations and reactions from people who know |
| Personal and community history | Occupation, habits, money, health, values, family and speech | Initial conditions, experiences, directional relationships and personal routines |
| User access | Observe a public space, inhabit a resident or manage a branch | System permissions independent of fictional norms |

### Profile rules

At branch creation the server resolves up to 48 optional `profile_rules` against the original profiles. A rule has a stable ID, display name, numeric priority from 0 to 100 and at least one effect. Its workplace, home, role and resident filters must all match. Omitted filters match everyone. A rule may have no matches until a creator adds a resident to a new branch.

| Fields | Effect |
|---|---|
| `start`, `finish`, `day_off` | Set the normal shift in minutes and the weekly break, with Monday as day zero. The final shift must last at least two hours. |
| `cash`, `wage` | Set initial funds once and the wage for a worked shift. The ledger tracks subsequent changes. |
| `outfit`, `uniform` | Set everyday and work clothes. The current activity determines what is visible. |

The largest priority wins independently for each field. Different values at the same priority for the same person and field block creation, even if a higher rule would mask them. Equal values can share credit. The server validates the final schedule against shift exchanges. Rules cannot alter identity, goals, consent, access or knowledge.

The editor posts a package to `/api/worlds/preview-rules` for a read-only check. The owner can inspect original and effective values, winning IDs and lower-priority matches. The same resolver drives neighborhood previews, resident play, cards and the schedule used for speech. Resident packets contain only relevant personal evidence. Each branch retains its own authored package. Adding a person starts a new timeline and leaves old saves intact. Empty rule lists remain absent from historical package hashes.

### Proposed rule format

A declarative rule identifies a trigger, scope, conditions, effects, published fields and priority. Limit operations to an explicit set. This is a design example.

```yaml
id: shop.shift_board.v1
on: shift_swap_confirmed
scope: event.shop
when:
  all:
    - shop.board_enabled
    - event.approved_by_manager
emit:
  type: board_entry_posted
  channel: shop.staff_board
  fields: [day, period, original_worker, replacement]
  audience: shop.current_staff
priority: 20
```

Posting creates an opportunity to read. Vy needs staff access and an actual observation. The board omits the reason for the swap. Former staff may remember old entries while losing access to new ones. Changes take effect from the new rule version's activation time.

Check types, time units, references, zero-time loops, private field exposure, conflicting writes and impossible rules. Flag equal-priority rules that assign conflicting values. Bound event cascades and triggers per instant. Pause a faulty branch with an intelligible causal trace.

The core protects integrity, access and refusal. Creators define conditions and norms within those limits. Residents may miss appointments, lie, violate customs or leave groups. Consequences depend on who learns what. Direct administrative edits create an auditable branch.

**Hybrid World** uses [Deferred Truth](history.md) for gaps in the past. Committed events, creator-defined starting facts and their visibility rules remain in force. Unsimulated details have no preselected answer. An offscreen event that the simulation already recorded still happened.

## 2. One world, multiple interpretations

| Record | Main fields | Meaning |
|---|---|---|
| WorldEvent | world, branch, seq, time, cause_ids, rule_version, payload | Something happened, including the fact that someone spoke |
| Observation | observer, event, channel, observed_at, visible_parts, quality | What a specific person received |
| Claim | subject, predicate, value, temporal_scope, attribution | A proposition that may be true or false |
| Belief | holder, claim, evidence_ids, confidence, last_updated, status | Who believes what, why and with what doubt |
| Episode | owner, participants_as_known, time_range, cues, evidence_ids, salience | A subjective, potentially incomplete or distorted memory |
| Relationship | from, to, context, facets, evidence_ids, address_history | One person's stance toward another |
| Commitment | parties, terms, due, acceptance, visibility, state | Requests, promises, agreements, rejection and cancellation |
| Intention | actor, goal, step, basis, review_at, stop_condition | A plan and when to reconsider it |
| Boundary | owner, counterpart, scope, channel, state, updated_at | Personal limits for a person, act and occasion |
| Presence | actor_id, location_id, zone_id, since, source_event_id | Verified physical assignment, distinct from a report or destination |
| CharacterState | actor_id, revision, time, condition, activity, posture, expression, outfit, hands | Current physical state, joined to presence and directional relationships for [character cards and scene context](character-state.md) |

Scope all read models by world and branch. Internal identity is independent of recognition. If Vy sees a silhouette wearing blue, preserve that description until evidence links it to Huy. See [conversation design](conversation.md) for identity, address, place and audience checks.

### Secrets, memory and mistakes

1. Record Huy saying “Mai sắp chuyển đi” as a speech event. Moving requires its own evidence. Huy might exaggerate, misremember or mislead.
2. Separate sending, delivery, opening and understanding. A listener may catch half a sentence. Record individual observations and expose read receipts only where available.
3. Keep competing hypotheses. Repeated reports from one source should not count as independent corroboration when that common source is known. Keep perceived provenance separate from audit provenance. Retain contradictory evidence and the time of belief revision.
4. Let details fade with time, attention and recall. Someone may remember embarrassment and forget the words. Maintain active boundaries and outstanding commitments independently of recollection.
5. Treat disclosure as a choice. Select the content and recipient before rendering. A fictional breach of a promise must remain within system permissions.

Summarize only observations with the same owner and sharing scope. Retain evidence for every proposition and invalidate dependent summaries on source deletion or permission changes. Repeated compression must preserve hearsay as hearsay.

## 3. Individual life

### State at different timescales

- **Months or longer** — values, preferences, sensitive topics, conflict style, skills and habits. Allow gradual change after repeated experiences.
- **Daily** — work, chores, rent, concerns, goals, privacy, sleep, promises and unfinished tasks.
- **Within a scene** — fatigue, irritation, relief, embarrassment, attention, public image, pressure and time remaining.
- **Per relationship** — trust in statements, discretion, familiarity, safety, respect, attraction, gratitude and lingering resentment. Preserve these dimensions independently.

Mai may trust Huy to arrive on time yet hesitate to discuss family matters after a previous indiscretion. Huy may consider them close. Keeping a secret cannot increase Mai's trust automatically when she has no way of knowing.

### Decision cycle

1. Wake a resident for a deadline, relevant observation, need threshold or blocked plan. Schedule the next review and compute elapsed changes on demand.
2. Interpret events from the resident's beliefs. A cancellation may bring relief, sadness or worry depending on expectations and the explanation received. Store causes and recovery rates.
3. Generate attempts from goals and perceived possibilities. Work, ask privately, ask for cover, leave early, continue, wait or remain silent.
4. Estimate value, time, social risk, conflicting principles, momentum and subjective success. Keep two to five distinct options for difficult choices. Resolve clear routines locally.
5. Account for personality, urgency, gaps between options and evidence quality. Use seeded variation for near ties. Model confidence and a resident's hesitation are separate signals.
6. Check actual conditions at execution. Someone unaware of a locked door may still try to open it. Failure produces an observation. Removing the attempt early would reveal the lock.
7. Commit outcomes and update only residents with evidence. Separate immediate emotion from lasting relationship change. Limit repeated effects, message loops and constant goal switching.

If existing options are poor, allow Qwen to combine up to three known actions, such as requesting a different time, suggesting a call and waiting. Execute only the first step and review subsequent ones against new evidence. Count plans blocked by missing actions to guide rule expansion.

### Daily development in play

The playable branch keeps [development](../server/play/development.py) on each autonomous resident. The four initial ratings default to 50 on a 0–100 scale. Initiative affects spontaneous speech, visits and whether to raise the subject of friendship. Generosity affects meal sharing. Patience affects willingness to sit with someone after friction. Focus affects the choice between rest and a personal pursuit when energy is low. The decision packet includes the speaker's non-neutral values only. The participant has no automated personality changes.

Each day records distinct experiences from the person's own interactions, including missed meals, sharing, pressure, receiving help, a completed visit, fatigue and pursuing a goal. The influence table gives each experience a signed contribution for each relevant tendency. Duplicate experiences of one kind count once. Add the contributions per axis and take the sign. At local midnight the integration rate in hundredths is

```text
rate = clamp(70 + floor((patience + focus) / 5) + floor((energy - hunger) / 4), 60, 120)
```

Each axis carries its own signed remainder. Add or subtract the rate in the direction of the day's net evidence. On a neutral day move the remainder toward zero by at most 20. Each 180 accumulated units moves a rating one point and consumes that credit. Movement stays within 18 points of the creator's baseline and within the scale. These limits are tunable simulation choices. An isolated incident can change mood immediately. It takes repeated evidence to change a tendency. The last seven daily entries remain on the card. The branch journal retains earlier committed changes. No inference runs at midnight.

### Friendship in play

The [relationship rules](../server/play/relationships.py) retain distinct directed scores and a shared decision record for each pair. The latter never replaces a workplace, family role or address pair. A completed visit with a new person can establish an acquaintance. Existing family and friend roles are excluded from this particular invitation. Visits, accepted meals and shared meals count as shared experience on at most one day per pair per date. A completed visit on the first contact that day adds two closeness points for the participating autonomous resident. Time together never updates the participant's own feelings. Trust, friction and attraction retain separate rules.

At 20:30, residents at rest can seek out someone familiar nearby. They prefer contacts they have not met recently. A stable ordering uses the world seed, date index and resident ID. Each side checks its own condition, preferences and schedule. A shared ten-minute conversation reserves both people's time. Its meaning is retained without inventing a transcript. A bystander can notice the activity. Only the two participants receive a private friendship offer or its answer. No background invitation or visit controls the participant.

At the end of a visit either autonomous resident may initiate. Defaults require five distinct days together, closeness of at least 50 and trust of at least 55 with friction at most 10. A new friendship also requires a willing recipient. The creator can adjust those conditions or close an individual's circle. A resident's disposition, availability and initiative can prevent an offer even when all scores qualify. The participant can initiate directly and can answer an offer only in person. Deferring has no effect. The initiator's side loses three closeness points after refusal. When the participant initiates, only the autonomous side records the distance. A new approach needs another meeting after the default three-day pause and recovery of the initiating resident's thresholds. An explicit refusal by the participant prevents further unsolicited offers. Ending a friendship prevents automatic renewal. A friendship authorizes no intimacy.

These mechanisms run on the playable branch. The versioned neighborhood preview keeps its existing schedule and replay semantics.

### Indoor reach in resident play

Each optional place layout is an undirected graph. The first zone is the public entrance. The compiler validates identity, reachability, references, station uniqueness and display-name ambiguity. Access filters the graph before path search. The participant's current zone overrides the default entrance after a move. An autonomous resident's assigned station applies only if reachable under that resident's own access. See [rooms and objects](play.md#rooms-and-objects).

Only the current table and the speaker's own surroundings can enter a local model packet. Authored descriptions are inspection data. Picking up a portable item gives its stable ID a mutable location in the save. The original world definition stays intact. For each successful glass action, full and empty glasses on all tables plus the held glass conserve the starting glass count. Drinking consumes one serving. Pouring transfers one serving from the current pitcher. The service checks supplies and authorization, records evidence per recipient and commits the resulting snapshot at one revision.

The [indoor scheduler](../server/play/routines.py) persists each active resident, area, remaining links and purpose alongside the event queue. A new commute includes the walk to the door before the scheduled street departure. Attendance starts at the workplace door. Clocking out starts the return trip. A resident in transit is occupied. They can witness an event in an intermediate area during the minute spent there. A conditional wait responds to actual receipts at the participant's position. A witness cannot observe an entire route from the first departure.

When a workplace has a water point, each shift gets one opportunity after 240 minutes of attendance plus one minute per five focus points and a reproducible variation of zero to fourteen minutes. Breaks must fit before clock-out. Meals and calls can defer the trip up to four times. A trip consumes no inference calls. One minute at the point gives time for other actions before the stock check. A full glass becomes empty or an available empty glass is used to drink one pitcher serving. The engine assumes reusable glasses. Water does not regenerate at midnight.

[Recent outings](../server/play/sightings.py) use a bounded query over the speaker's own receipts. An ordinary first-person account requires a return to the current public area and evidence of an actual drinking attempt. A second resident can report seeing someone pass only when they witnessed both arrival and departure here. This projection excludes the destination and consumption result. Neither the owner trace nor pending steps are evidence for the speaker. The result is passed with the existing decision call.

### Affection and intimacy

In playable saves [courtship](../server/play/courtship.py) keeps a private directional interest separate from a shared dating status. Only adult non-family pairs qualify. A creator can supply a starting attraction and allow initiative, allow consideration only when invited or disallow dating. Each resident evaluates their own state, schedule, interest, familiarity and recent experiences. The first person may ask despite the other person's undisclosed lack of interest. A shared status requires both decisions. Offers expire. A refusal or breakup suppresses further automatic approaches. Only the person who drew the boundary can reopen the topic with a new explicit proposal. After an unanswered offer, a participant may raise the topic themselves.

Affection starts unknown and uses a neutral midpoint on the first experience. Each direction can record one positive and one negative contribution per day. A meal, time together and care can affect affection. Company can change an existing positive attraction by one, with upward change limited to eight above baseline. Hurt and pressure can reduce it. Neither indicator determines consent. These updates skip the participant. The owner inspector shows both directions. The private writer sees a mutually observed status only for that pair. Public retrieval excludes private lines even when the room is empty.

For an invitation or a response directed to the participant, the service verifies the selected wording against a small set for the approved intent and exact address pair. The service releases the connection during inference and rechecks the branch before storing the line together with its effect. Unavailable or invalid writing leaves previous actions intact. Neither an invitation nor an affirmative answer is invented on error. The offscreen simulation records the private meaning for each participant in that exchange without generating a quote.

The first physical example covers holding hands. The resident can decline even after accepting a relationship. Permission expires, cannot transfer and cannot be used for another gesture. Asking, agreement, contact and release are distinct. A direct request to stop, withdrawal under pressure and ending a relationship cancel contact. A refusal prevents repeated requests that day. Additional gestures, open-ended interpretation of consent and exclusivity rules are outside this example.

Include ordinary care such as setting food aside, remembering a shift, apologizing late, checking before visiting, keeping a respectful distance and sharing silence. Friendship, trust, attraction and family affection can develop separately. A person may care deeply while wanting space.

The proposed alpha uses adults. Each intimate proposal has a scope, participants, setting and time. Responses can be affirmative, negative, unclear or withdrawn. Pause or ask appropriately when unclear. Previous closeness, silence, a model score or a third party cannot authorize another person's decision. Cancel pending actions when conditions change. Avoid rewarding persistence after refusal.

## 4. Vietnamese as social state

| Dimension | What to retain |
|---|---|
| Directional address | Self and listener terms, names, omissions, recent use and reactions |
| Setting | Audience, home or workplace, family or work role, privacy, speech or text |
| Individual voice | Rhythm, directness, particles, line breaks, refusal style and rights-cleared samples |
| Implication | Goal, explicit content, hints, face-saving options and possible misunderstandings |
| Change | Motivation for a new term and the other person's independent response |

One person might tell her sister “Khoan chuyển em ơi”, text a landlord “Dạ, tối con báo cô được không ạ?” and say “Ừ, để chị tính” in front of customers. Names and omitted subjects are legitimate. Local review should preserve regional consistency and personal differences.

Point-of-view narration can describe Mai turning a phone face down if Vy sees it. Writing that Mai fears her sister finding out about an interview requires evidence and access to that inner state. Keep thoughts, audible words and listener interpretations distinct. Only describe approved gestures.

## 5. Time, concurrency and scale

**Decision A — Turn-based only.** The whole world pauses whenever control returns to the participant. Time spent thinking, typing, clarifying input or away from the session advances no simulated time. Pending events keep their scheduled times. On return, resume at the saved simulation time with no catch-up or automatic takeover of the participant's character.

An accepted action sequence advances the clock by its simulated duration. Other residents act independently during that interval. Stop when the sequence finishes, a stated stop condition applies or an obstacle blocks progress. A deliberate wait is an action. A delay in submitting input conveys no in-world silence. The [counter timeline](turn-taking.md) shows the difference.

Creator previews and unattended tests advance through explicitly requested, bounded runs. They use the same simulation clock and cannot advance a paused roleplaying session. Creators can define schedules and action durations within this single clock policy.

Order the queue by simulated time, phase and stable tie-breaker. Simultaneous decisions read the same snapshot. Resource rules and seeded arbitration settle conflicts independently of API response speed.

Every command carries an idempotency key and read versions. Recheck location, participants, authority, resources, boundaries and versions before a transactional write. Drop stale responses or reconsider once. Store events and follow-up work atomically. Duplicate delivery must leave the result unchanged.

For replay retain rule versions, seeds, per-resident random counters, accepted model outputs, fallback timing and event order. Rebuild from a snapshot and later events without new model calls. A run with a different model belongs to a separate experimental branch. Live sampling may vary.

| Situation | Processing |
|---|---|
| Sleeping, traveling or following routine work | Advance to the next relevant point with interrupts for intervening events |
| Encounter, schedule change or due promise | Preserve decisions, observations and the meaning needed for future consequences |
| Consequential exact wording or direct conversation | Generate, validate and retain the exact wording before delivery |

Handle promises, refusals, disclosure and changes of address even offscreen. Summarize routine interactions preserved only as meaning. Never invent verbatim quotations retroactively. Keep presentation and simulation budgets separate so opening a view cannot displace another person's decisions.

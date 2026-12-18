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

### Affection and intimacy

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

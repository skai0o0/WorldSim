# Conversation design

[Project overview](../README.md) · [First scene](../examples/counter-scene.md) · [Turn trace](../examples/turn-trace.md) · [Evaluation](evaluation.md)

**Status — design and tests.** The [M3 scene](scene.md) implements a bounded subset of these rules. The broader conversation design remains a reference for later milestones.

## 1. Who can speak, and who is speaking?

| Question | Evidence to check | If the check fails |
|---|---|---|
| Who controls this turn? | A valid session, world, branch, role and current assignment to one resident. Autonomous turns come from the resident's policy while control is available | Reject an unauthorized or stale write outside the fiction. Never turn a session error into a character action |
| Who produced the signal? | Actual speaker for speech, sending account and channel for messages, device operator if known | Keep account, device, author and quoted person separate. A shared phone can leave authorship open |
| Who does each observer recognize? | Sightline, familiar voice, introduction, contact label or previous exchange available to that observer | Use a description or an uncertain identity. A display name is weak evidence |
| Who is addressed? | Direct channel, turn history, gaze, explicit name, vocative, reply target and current group | Preserve plausible candidates. Ask or omit the reference when safe. Hold a private send if its recipient is ambiguous |
| Who actually perceived it? | Reach, attention, obstructions, reading, device visibility or loudspeaker state at that moment | Record partial evidence or none. A bystander may hear a remark without being addressed |

In a future connected session, the host would authenticate the user, bind role and resident on the server and recheck that binding before accepting a command. Ending a session, switching roles or changing branches invalidates old commands. A creator inspecting a scene has no implicit speaking role. In a paper scene, the role assignment substitutes for a login. Choice of account provider and session lifecycle remains open.

## 2. Resolve Vietnamese forms of address

Resolve the relationship **from one speaker toward one addressee in the present setting**. Keep the reverse direction and third-person references separate.

| Field | Example | Meaning |
|---|---|---|
| `speaker_id`, `addressee_id` | `resident_02`, `resident_01` | Vy speaking to Mai |
| `self_term`, `address_term` | “em”, “chị” | Forms the speaker currently prefers |
| `referent_id`, `reference_term` | Mai, “chị con” | A third person described by a different speaker addressing Vy |
| `setting`, `channel`, `audience` | Workplace, counter, customer present | Social role and who might hear |
| `basis`, `status`, `valid_from` | Established usage, confirmed, before this scene | Evidence, confidence and effective time for this direction |

1. Use a current explicit preference or correction within its stated scope. Otherwise consider accepted usage for this pair, role and audience. Then consider known kinship, introductions, workplace norms and local custom. Age alone cannot settle the choice.
2. Resolve each clause. “Chị” can mean the speaker, listener or a third person. In “chị con”, the addressee is the person referred to as “con”. In a quotation, use the quoted speaker's point of view. Keep “Mai” the person distinct from “mai” meaning tomorrow.
3. When uncertain, use a known name, natural omission or a question. Preserve ambiguity across multiple plausible people. Never reveal a hidden family tie through an address suggestion.
4. A change can express distance, teasing, anger, intimacy or a mistake. Record the observed wording once. Change a standing preference only when evidence supports its scope and duration. One person's shift does not force reciprocity.
5. Validate generated wording against the current speaker, recipient, quoted spans and intent. Allow deliberate departures when selected by the speaker. Preserve participant wording verbatim, including awkward speech. An unusual pronoun cannot transfer control of a character.

### Standing corrections in resident play

[Try a correction](play.md#changing-how-someone-addresses-you) in a resident save. A resolved direct listener can receive one explicit request, withdrawal or question about usage. The parser recognizes Vietnamese self-terms and short names, including capitalized names up to three words. A phone instruction, third-person report, private thought or conditional has no authority to change a pair. Ambiguous listeners require selection before delivery. A conflicting identity or unclear new term can prompt a question.

The recipient can accept, decline, seek clarification or stay silent. An acceptance requires both a decision and a checked complete line. The local writer chooses between phrasings for that meaning. An explicit withdrawal applies when perceived, including when the writer is unavailable. A pending earlier request cannot restore a withdrawn term. A draft or an unread message does not count. Keep the source time and effective time distinct for delayed replies.

Start with the creator's directional usage for the setting. Apply accepted general corrections, then site-specific ones in physical company, then private ones when appropriate, then message-only ones for text. Resolve self and listener terms independently. Use the public form for an audible call or speakerphone. The speaker gets no list of bystanders at the far end. A new rule replaces the same field and scope for that pair. Withdrawing a term removes its active uses, with the resident's name as a fallback if the underlying role would repeat it. Never mutate the package or infer a reciprocal change.

Resolve the active pair before writing. Exclude restricted evidence before ranking. Check conflicting direct vocatives locally so the model never needs a list of private nicknames. Free-form validation covers common uses and cannot settle every ambiguous third-person pronoun. The current implementation handles one explicit change per utterance initiated by the participant. NPC-to-NPC exchanges retain creator-defined directional terms.

### Short turns in resident play

For [a room exchange](play.md#passing-a-question-around-the-table), distinguish explicit address, a directional title, a recent glance, the previous speaker and an open floor. A title in a resident's name can inform the default pair when the creator supplied no bond. A current directional form takes precedence. A group address reopens the floor. Merely asking someone about a third person keeps the selected listener. A conflicting private address stops delivery, including a saved draft at send time.

For an ambiguous title, pause before distributing the participant's words. Return eligible nearby listeners to the owner only. A continuation names the paused command and one listener. Validate the latest command, revision, remaining words, channel and eligible set again. Apply only that suffix of the plan, with all ordinary execution checks. A stale selection cannot revive an older pause at the same revision. Repeated submission of the same command ID cannot repeat an earlier action.

Keep only the public turn's revision, speaker, time, location and audience in the short-lived reference. Retrieve the original question by revision and observer with an audience check. Never substitute another person's answer or a private conversation. A repeated question about a resident's plans can use their own goals. Recompute schedule answers from that speaker's shift. Unavailable context supports clarification, refusal or silence.

## 3. Resolve places and channels independently

| Concept | Proposed fields | Test |
|---|---|---|
| Physical position | `location_id`, `zone_id`, `since`, `source_event_id` | Start from a validated scene assignment, completed arrival or movement. A schedule alone does not place someone there |
| Reach and access | `origin_zone`, `destination_zone`, `travel_time`, `access_rule` | Check adjacency, opening hours, access and elapsed time. Departure may leave a person in transit |
| Communication | `channel_id`, `sender_id`, `recipient_ids`, `device_state` | A private thread connects people at different places. A call can expose audio through a speaker |
| Mentioned place | `surface_form`, `candidate_ids`, `anchor`, `time_scope` | Resolve “ở đây”, “bên đó”, “về nhà” relative to the speaker, quoted speaker, time and shared history |
| Believed position | `observer_id`, `subject_id`, `evidence_ids`, `observed_at` | Treat an old sighting or a message saying “chị ở nhà” as evidence that may be stale or false |

Assign each person at most one physical zone at a time within a branch. If no reliable initial position exists, mark it unknown and withhold unsupported sensory details. A remote message can still arrive. People may share a venue without sharing sight or hearing. Treat a place name in a plan or question as a reference. Only a completed movement changes occupancy.

When two places have the same name, keep both candidates until a landmark, known route or follow-up resolves them. If a participant says “qua đó”, a person can ask where they mean. Never substitute a secret address to complete a route. Recheck the audience when someone moves during speech, opens a door, puts a call on speaker or looks at another screen.

## 4. From participant input to a turn

**Input convention.** Parse the raw text before applying Markdown styling. Quotation marks delimit a character's words. Asterisks delimit a described action. The GM resolves who is being addressed, by which channel and in reply to which topic. The participant should not need to supply IDs.

| Participant input | Interpretation |
|---|---|
| `"Dạ không cô Sáu ơi, chị ấy ở lại nhà bạn chơi vài ngày."` | Spoken reply to cô Sáu. Mai is mentioned, not addressed |
| `*Tôi rút điện thoại ra nhắn cho chị Mai.* "Lát em gọi chị nhé!"` | Use the phone, then send the quoted words privately to Mai. No call is placed |
| `*Tôi soạn tin nhắn cho chị Mai.* "Em tính chuyển chỗ ở."` | Compose a private draft. Only an explicit send can create a report, delivery or response |
| `*Tôi nhắn chị Mai.* "Khoan chuyển tiền." *Tôi chưa gửi.*` | Resolve the withholding instruction before running the earlier step. Keep the text private |
| `*Tôi nghĩ bụng "Lát nữa gọi chị vậy."*` | Internal thought inside an action. Nobody hears it |
| `*Tôi kể lại lời chị Mai.* "Chị bảo ‘khoan chuyển’ mà."` | One spoken utterance with a quotation inside. No money movement |
| `*Nếu tôi nghe cô Sáu gọi thì tôi dừng gõ.*` | An explicit condition tied to Vy's perception. The GM checks it when a relevant cue occurs |

For compatibility with the handwritten examples, accept curly quotation marks and both `*action*` and `**action**` as equivalent delimiters. This is a proposed convenience. Preserve the original wording. An unmatched delimiter or unmarked note must never silently become public speech or a physical action.

**Recipient resolution.** Prefer an explicit recipient, active thread, named vocative or described gesture. Then consider open questions, the last speaker, current audience, topic, direction of address and channel. A messaging action binds its associated quoted text. It cannot silently redirect all future speech to that thread. A group remark may have several addressees. When candidates remain tied and delivery would differ, hold the affected step and clarify outside the fiction with the clock paused. Never broadcast a private guess.

**Plan first, then resolve.** Before the world generates a response, the GM lays out the participant's intended sequence, including any dependencies, conditions, ordering and intended audiences. Straightforward input needs only a short plan. Consult a reasoning model for ambiguous references, nested conditions or overlapping actions. Complexity depends on the meaning of the input, not its character count.

1. Read the current [state](character-state.md) and scoped evidence. Build an ordered list of proposed steps. Keep quoted text, channel and evidence for each inferred target. Leave conditional outcomes open.
2. At each step, check the current actor, conditions, resources, access, location and permissions. Use the prompt's “sau đó”, “trong khi”, “nếu” and “trước khi” to distinguish order, overlap and branches. Check conditions about the character's knowledge against their observations. A missing resource can prevent an action even if the character did not know it was missing.
3. Execute only the valid step. Commit its effects once, update observations, then allow affected residents to act independently. Nobody receives a future step, an unrealized condition or an unsent draft as evidence. No later event is presumed successful.
4. At the first blocked step, stop before its effect and all subsequent steps. Keep earlier events and the remaining plan. Report only obstacles the participant can legitimately see. Resume against the last committed step after correction. Recheck session, branch and ownership on reconnect. A retry never repeats a completed step.
5. A false conditional skips its branch as the participant specified. An ordinary request to wait does not cancel an authorized action. If the participant explicitly made that request a stop condition, honor it. For unresolved simultaneous events use the proposed tie rule in the [review](gap-review.md).

For example, Vy finishes saying goodbye, sends a message, reaches for a key and intends to leave by motorbike. If the key is missing, stop at the failed attempt to take it. The goodbye and send stand. Vy is still at the counter. The plan cannot put her on the road, invent transport or make Mai read an undelivered message.

### Review checklist

1. Preserve the input, time, active role and channel. Separate speech, narration, proposed action, quoted speech and out-of-character discussion.
2. Bind the authorized actor and verify presence or channel access. Distinguish the person addressed from others mentioned or within earshot.
3. Resolve address and place references using only evidence available to the speaker. Carry unresolved alternatives forward. If they change who receives private data or which physical action occurs, clarify first.
4. For a generated line, provide only approved meaning, role, address pair, relevant prior line, necessary setting and delivery style. Check for extra claims, involuntary disclosures or unauthorized movement.
5. Record what was said or attempted, then what each person perceived. Distinguish a request, an acceptance and a completed action. A message arriving, being read and being understood are separate events.
6. Note what changed, what stayed unknown and which rule needs review. Replay with one change, such as a different listener, time, door position or pronoun. Keep alternatives off the active branch.

## 5. Claims with missing history

**Design decision C.** Check what the speaker had access to before the utterance. Preserve uncertainty when the evidence does not distinguish the explanations. An opportunity to learn something establishes possibility only. Let the conversation continue while the cause is unresolved.

Separate the assertion from four questions about it.

| Field | What it records | What can support it |
|---|---|---|
| `world_status` | Whether the proposition holds at the relevant time | Independent world evidence for that proposition and time |
| `speaker_basis` | How the speaker arrived at it | An observation, report, inference or established background memory available before speaking |
| `speaker_belief` | What the speaker believed when speaking | A prior belief, an autonomous decision record or a private participant declaration |
| `speaker_intent` | What the speaker meant the listener to believe or do | A selected communicative intention or explicit private direction |

Check each proposition separately. Exclude the utterance itself and all retellings derived from it when searching for its original basis. A missing memory in a short prompt warrants checking the authorized history. A missing historical record leaves the source unknown. An explicit coverage rule may rule out a particular route, such as a call on a completely logged channel. Other sources may remain possible.

For autonomous residents, record the selected basis, stance and intent privately before rendering speech. For a participant, preserve any explicit private direction about their own character. When none is supplied, leave unsupported fields unknown. A confident tone is observable. It does not establish private certainty. A decision model may resolve references and extract claims, but cannot author missing memories or motives.

**Design decision — Deferred Truth within a Hybrid World.** A participant can describe a recollection. Keep the recollection, the disputed event and the evidence for it separate. Let the listener respond without resolving yesterday. Keep the time of speech, time of any later discovery and each observer's access distinct. See [Deferred Truth](history.md) for the loan example and limits on the game master.

Listeners receive the words and perceptible cues. They may form their own suspicions using their own evidence. Private intent and missing-source flags are excluded from their packets. Do not interrupt ordinary dialogue to demand a motive. If a later action genuinely requires a concrete destination or permission, resolve that specific prerequisite.

## 6. Timing and open questions

The [turn-taking design](turn-taking.md) follows **Intent Preservation**. Process speech and other events during the participant's action sequence. Continue the sequence unless a real obstacle prevents execution, a stated condition applies or the participant changes the instruction.

| ID | Case to test | Proposed behavior to challenge |
|---|---|---|
| C01 | A private message and an in-person question both await a reply. The participant writes only “Dạ được” | Check whether the active channel is obvious. If both are plausible, clarify before delivering anything |
| C02 | A customer asks about tomorrow morning after hearing about the afternoon shift | Keep the two time windows separate. A resident may speculate or ask someone |
| C03 | A statement starts at the counter and ends inside the kitchen | Determine what was audible during each part. Is an open doorway enough in this setting? |
| C04 | A regular asks to be called “chị” instead of “cô” only in front of customers | Decide how long the change lasts and who knows about it |
| C05 | A sister asks “Em đang ở đâu?” from a shared phone | Distinguish a known account from a verified writer. Decide which cues could make the recipient suspicious |
| C06 | Someone quotes “chị bảo em qua đây” in a later message | Resolve the original speaker, addressee, place and time. Ask if the quote lacks an anchor |
| C07 | A vague reply arrives after an interruption or while another resident is speaking | Preserve outstanding questions and decide who has the floor. Do not automatically answer the most recent sentence |
| C09 | Vy reports being on the road while still at the counter | Keep location and self-report separate. What independent evidence would let Mai notice a discrepancy? |
| C10 | Vy proposes a callback without answering the separate deposit request | Track topics separately. When does a vague proposal become an expectation or a promise? |
| C11 | Vy mentions staying with a friend and suggests supporting a regular customer | Preserve unresolved places and social roles. What would justify naming a destination or a business? |

Keep a record of the input, competing interpretations, observed problem, revised rule and repeat test for every gap. Review both ordinary and adversarial variations with the participant. Reuse these cases when adding scene behavior in [M2 and M3](architecture.md#6-build-order-and-acceptance). Verify the expected behavior before releasing each feature.

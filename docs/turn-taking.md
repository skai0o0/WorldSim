# Turn taking at the counter

[Scene](../examples/counter-scene.md) · [Input and observations](../examples/turn-trace.md) · [Conversation design](conversation.md)

**Decision B — Intent Preservation.** Carry out the participant's stated actions in order while they remain feasible and authorized. Other residents can act throughout. The timing examples below are illustrative.

**Clock decision A — Turn-based only.** The [simulation clock](simulation.md#5-time-concurrency-and-scale) stops while the participant chooses. Vy typing on her phone takes simulated time. The person playing Vy typing into the interface takes none.

The [GM prepares the participant's entire proposed sequence](conversation.md) before any resident response. The scheduler then reveals events one step at a time. A response may occur during a later action, using only what has already become perceptible. Preparing the plan consumes no simulated time and changes no character card.

## Group questions in resident play

In [resident play](play.md#group-questions) a direct public question to several people occupies one simulated minute. The service estimates spoken duration from Vietnamese syllables at four per second, then schedules openings using initiative and current activity. Names break equal ties in an explicit invitation. Open invitations rotate ties by simulated minute. Recheck availability, distance and the audience before each contribution. Each speaker can see up to two preceding public replies they heard in this step. Those words remain attributed reports.

Allow a beat after each published line. A pass consumes no speaking time. Stop when a shared issue has a useful answer, four residents have considered the question, three have spoken or the next contribution would no longer fit. The model's runtime has no effect on this order. The entire minute uses the save's existing revision and ownership checks. All committed utterances retain their own audience, order and time offset.

## 1. One possible run

Set zero at the end of Vy's spoken answer about Mai staying with a friend. Assume both listeners hear it, the screen remains private and Mai reads the message later. Vy already supplied the text and the intention to send it.

| Relative time | Observation or action | Why this happens |
|---|---|---|
| 0 s | Cô Sáu and Huy hear the answer. Each considers only their own evidence | Cô Sáu wants to return a container. Huy has already offered to pass it on. Mai hears nothing |
| +1 s | Vy starts typing. Cô Sáu begins “Ừ, vậy chiều mai cô gửi Huy nghen.” | The spoken turn ended. Cô Sáu chooses to settle her errand. Huy has nothing to add about Mai |
| +4 s | Huy nods to cô Sáu and continues working | The mention of his offer is a new cue. Acknowledgment is sufficient. No explanation of the shift is needed |
| +24 s | Vy's message is sent. **Pause for input.** | The requested sequence is complete. Delivery, reading and any reply are still pending |

If the participant now spends five real minutes thinking, the clock remains at +24 s. Vy can start another action at that instant. For the continuation below, assume the participant chooses “Tôi đợi 30 giây.”

| Relative time | Observation or action | Why this happens |
|---|---|---|
| +25 s | The message arrives on Mai's device without a visible preview | She can notice an alert. She has no access to its words yet |
| +40 s | Mai reads the message | The callback is deferred. Her request to wait on the deposit still has no acknowledgment |
| +48 s | Mai sends “Ừ, tới nơi gọi chị. Tiền cọc em khoan chuyển nha.” | She chooses a short reminder because the payment matters to her. Waiting for the callback is also valid |
| +54 s | **Pause for input.** | The 30-second wait has ended, regardless of whether Mai replied |

Vy can perceive the counter exchange. The private reply becomes available to her through a separate delivery and preview or read event. She does not automatically know when Mai read the first message or why Huy stayed quiet. These branches do not advance the original scene.

## 2. How each person decides

Autonomous residents run this check after a relevant observation, a deadline or a change in availability. A moment of quiet needs no polling. The participant's queued actions follow section 4.

1. **Check perception.** Use only what the person has heard, read or seen so far. A mention in another room does not wake the person named. An unsent draft never reaches its recipient.
2. **Check motive and cost.** Consider direct address, an unanswered request, personal stakes, urgency, a useful contribution, privacy, competing work and the social cost of interrupting. A direct question creates an opportunity. It does not compel an answer.
3. **Choose an action.** Compare continuing the current activity, deliberately withholding a reply, acknowledging nonverbally, waiting for an opening, speaking, messaging or leaving. Reserve interruption for an actual reason to speak before a natural pause, including urgency, strong emotion or an established habit.
4. **Propose timing.** For a chosen action record the actor, channel, addressee, trigger, intended meaning, earliest start, expiry or cancellation condition and whether an interruption is acceptable. Use the actor's availability, attention, pace and current task. Keep motives and private evidence local.
5. **Check again before acting.** If someone else has answered, the listener has gone, the audience has changed or the need has passed, drop or revise the proposal. Recheck disclosure and address before rendering. Once something is audible or sent it stays in history.

Treat an uninformed person, a busy person, someone waiting for a gap and someone choosing silence differently. From another person's perspective all four may look quiet. Do not invent a negative reaction from a lack of speech, an API timeout or the participant's real-world typing delay.

Use local rules for clear cases. A bounded decision model can choose between plausible actions such as waiting or reminding. Use a writer only for a selected verbal action with an approved meaning. The scheduler needs timing and channel metadata. It does not need the private explanation for Vy's message or Huy's promise. No game master call is needed for routine turn taking.

## 3. Who gets to speak?

- **Different channels.** Process actions by simulated time. Mai can text while cô Sáu is talking. Check individual capacity when one person tries to divide attention between typing, listening and speaking.
- **Same conversation.** Let a current speaker reach a natural phrase boundary. At a free opening, the earliest ready person can start. For simultaneous bids, prefer an urgent intervention, then a person explicitly given the turn, then a waiting contribution still relevant to the topic. Break remaining ties with a reproducible draw. A resident can decline an offered turn. No participant bonus.
- **Overlap.** A nod or brief “Dạ” need not take the floor. If two speakers start before they notice each other, allow a brief overlap. Each may yield, restart or stop. A person who yields must reassess whether the point is still worth making.
- **Mid-sentence interruption.** Use short phrases as perception boundaries. Listeners can act on the words already audible. Keep the rest private until spoken. If someone talks over Vy, preserve her remaining words and let her finish when possible. Individual listeners may miss parts of the sentence.
- **Stale replies.** Expire an attempt when its purpose disappears. A new observation can prompt a new decision. Reconsidering the same unchanged cue or receiving a late model response cannot produce duplicate dialogue.

The simulation clock drives order. Model completion speed and how long the human takes to type do not decide social priority.

## 4. Preserving the participant's intent

At each step, check whether the original action can still be performed as specified. Continue through requests, questions and new information unless the participant explicitly changes course or a condition they set applies. Let residents notice and react to what they perceive. Leave Vy's motives, replies and feelings to the participant.

If a required resource, permission or physical capability is missing, stop at that step and preserve completed events and pending input. Show the concrete obstacle. Do not invent a workaround, substitute another recipient or repeat completed actions. Return control when the sequence ends or an obstacle prevents it from continuing.

| Variant | Handling |
|---|---|
| Cô Sáu settles the container handoff while Vy types | Let the previously requested send proceed if still valid |
| Cô Sáu says “Vy, khoan nhắn đã. Cô có chuyện muốn nói riêng với con.” before dispatch | Show the request and finish sending the original message to Mai. Leave the request unanswered. Cô Sáu can see the phone but cannot identify the recipient |
| Vy explicitly instructed “Nếu cô Sáu gọi thì tôi dừng gõ.” | Her condition is part of the original intent. If triggered before dispatch, stop typing and keep the draft private |
| The phone loses power before dispatch | Stop the send. Mai receives nothing. Preserve Vy's earlier speech and the pending text without assuming the device saved a draft |
| The same request arrives after dispatch | Preserve the send. Vy can respond to cô Sáu or send a follow-up. The earlier message is already in transit |
| Cô Sáu says “Vậy chiều mai cô gửi…” and Huy says “Dạ, con nhận cho” | Huy can respond to her audible words and his own earlier offer. Cancel a redundant follow-up if she accepts |
| Nobody has anything to add | Let the scene progress to the next activity or return the conversational opening to Vy. Silence is a valid outcome |

### Replay checks

Change only the private message. The counter decisions remain unchanged until a perceptible cue changes. Delay Mai's read and her text-dependent decision must move with it. Reverse model completion order and preserve the same simulated ordering. Move cô Sáu's request across dispatch and verify exactly one send in either order. Repeat with power loss and verify that only a failure before dispatch prevents the send.

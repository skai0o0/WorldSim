# Conversation gap review

[Overview](../README.md) · [Counter scene](../examples/counter-scene.md) · [Turn trace](../examples/turn-trace.md) · [Turn taking](turn-taking.md)

**Status.** The clock, input markers, contextual targeting, prompt-dependent planning and stop-at-failure behavior have design decisions. Test [chat recovery](architecture.md#4-failure-and-recovery) in M0. Revisit the [changing audience example](character-state.md#5-what-changes-when-someone-enters-halfway-through-a-sentence), exact ties, ambiguous delivery and recovery of partial sequences during M2 and M3.

Keep the existing decisions. Residents act on limited information. Missing history can stay unresolved under [Deferred Truth](history.md). [Intent Preservation](turn-taking.md) keeps authorized actions moving through ordinary interruptions. A condition that the participant specified is part of that intent.

## Sample data corrections

| ID | Original issue | Failure to watch for | Version 3 correction and regression check |
|---|---|---|---|
| F1 · Read receipts | In the earlier fixture both parties referenced read events while receipts were off | A sender might learn a recipient's read time | The [fixture](../examples/shift-swap.json) separates sends from reads. Move the read time and keep sender evidence fixed in the absence of any further cue. |
| F2 · Evidence age | The earlier packets treated last night's shared payment status as current | World knowledge could enter a sister's input | Both packets now date the shared report. A private payment must leave the other sister's knowledge unchanged until she learns of it. |

## Decisions and remaining tests

### 1. Resolved · Turn-based clock

**Decision A.** In the [example timeline](turn-taking.md), the entire world pauses at +24 seconds. The participant can act again immediately at +24. Mai's possible read at +40 and reply at +48 require a subsequent action or wait that advances time far enough. Leaving the session adds no simulated time and gives no one else control of Vy. Recovery of a partially committed sequence remains a separate question in item 5.

**Paper test.** At +24 compare “Em nhắn thêm: ‘Chị đừng gọi, em đang vào họp.’” with “Tôi đợi một phút.” In the first run, process the second message according to actual dispatch and delivery times before choosing what Mai has read. In the second, allow the demonstration timeline. Neither path guarantees that Mai replies. Vary real typing time without changing simulated outcomes.

### 2. Which words authorize an action, and where does the reply go?

The [opening scene](../examples/counter-scene.md) has two questions, an unresolved deposit request and two channels. “Dạ được” may address one of them. “Em sẽ gọi lại” may be a line of dialogue. Dialing the phone requires a separate instruction.

**Decision.** [Quoted words and asterisk-delimited actions](conversation.md) define the input. The GM resolves recipients from context. The proposed fallback for a consequential tie is to clarify before delivery while keeping completed steps intact.

**Paper test.** Compare `*Tôi nghĩ bụng "Để lát gọi chị."*`, `*Tôi nhắn Mai.* "Lát em gọi chị."` and `*Tôi gọi Mai.*`. Expect respectively no transmitted words, one message and one call attempt. Test the bare answer in each channel and with no channel selected. No automatic agreement to pay or to wait.

### 3. What can a condition observe and which event wins a tie?

“Nếu cô Sáu gọi thì tôi dừng gõ” introduces a condition. Vy could miss the call because the blender is running. A condition such as “nếu Mai đã đọc thì tôi dừng” could otherwise act as a hidden read receipt. The [simulation](simulation.md) mentions phases but does not define the ordering of a cue, an explicit stop, a loss of power and a send at the same instant.

**Decision.** The GM interprets dependencies, overlaps and conditions from each prompt. Simple sequences stay simple. Explicit order takes precedence over an inferred order where feasible. **Proposed fallback for a true tie.** Apply effective loss of capability or permission, resolve available observations and explicit stop conditions, then commit the surviving dispatch once. Preserve a send already committed.

**Paper test.** Without a participant condition, cô Sáu's request to wait never cancels the send. With the condition, compare an audible call, a masked call and a call after dispatch. Also place power loss immediately before, at and after dispatch. Reversing API completion order must not change the result.

### 4. Who acquires which words when the audience changes?

The design checks the audience before speaking. A person can walk in halfway through a sentence. A shared phone separates the account owner from the reader. A private channel also does not guarantee a private screen.

**Proposed default.** Check each perceptible phrase, visible preview or exposed screen separately. Preserve the part already heard. Distinguish a participant saying “tôi nói nhỏ” from “chỉ khi không có ai khác tôi mới nói”. The first describes delivery, the second imposes a condition based on the speaker's awareness. Hidden listeners must not reveal themselves through a changed option list or an unexplained pause. Actual system permissions still apply.

**Paper test.** Huy enters after “Mai bảo…” and hears only “khoan chuyển”. His memory, later summary and response options cannot name the missing speaker or the purpose of the transfer without separate evidence. Repeat with a second person reading a lock-screen preview. A preview gives access only to visible words.

### 5. What survives an interruption, retry or transfer of control?

The engine proposes duplicate protection, but the participant may lose the connection after a send succeeds and before the interface confirms it. A second risk arises when one action in a longer sequence fails and later steps depend on it.

**Decision.** The GM lays out the intended sequence before any response. Stop at the first blocked step. Keep all earlier committed results. **Proposed recovery.** Bind pending work to its owner and branch. On return, reconcile the last committed result before retrying. A delayed delivery is distinct from a failed dispatch. Never silently reassign a sequence to an autonomous resident or a new role.

**Paper test.** Vy says goodbye, sends a message, takes a key and leaves. Disconnect once before and once after the send. On reconnect, nobody hears a second goodbye and Mai receives at most one copy. If the key is missing, preserve the earlier steps and leave the journey pending. An obsolete session cannot finish it.

## Six more conversation tests

These can be tried with the existing cast. They need no additional model or simulation subsystem.

| Topic | Challenge | Expected distinction |
|---|---|---|
| Repair and partial hearing | Vy says “Mai nghỉ… à không, chỉ đổi ca chiều.” Huy leaves halfway through. | Keep both utterances. Only listeners who receive the correction can revise on that basis. |
| Vietnamese address | Cô Sáu says “Ở đây cứ gọi chị thôi.” Vy later quotes her to Mai. | Track speaker, audience, place, duration and direction of the preference. Quoting it does not change how Vy addresses Mai. |
| Expectations and time | “Lát em gọi lại” is followed by a busy shift. An old message saying “mai” is opened after midnight. | A vague callback can create an expectation without a fixed deadline. Anchor relative dates to the original speaker's time and preserve uncertainty. |
| Silence and social consequences | Vy keeps typing after cô Sáu calls. Repeat with the blender masking the call. | Cô Sáu can feel overlooked based on her perspective. Vy's intent and whether she heard remain separate. Avoid an automatic penalty. |
| Ending a conversation | Huy nods, cô Sáu says “Ừ”, a customer leaves, and a delayed generated answer arrives. | Close the local exchange when there is no pending purpose. Avoid a chain of acknowledgments or speaking to a departed listener. Preserve unrelated open topics. |
| Indirect knowledge | Vy confidently guesses a secret that only Huy and Mai know. Huy later hears his own rumor from a different person. | Preserve Vy's words without granting her the source. Track what Huy thinks is independent separately from the actual origin. No secret confirmation through system feedback. |

## Suggested review order

Start with an ambiguous reply at +24 seconds, then test a masked stop condition, a new listener and a disconnect. For every run record what Vy sees, what each other resident learns, what actually changes and the exact next moment of participant control. Compare the results with F1 and F2 before using these examples to evaluate a model.

Leave exact timing distributions, classifier thresholds, relationship weights and model choice for measured trials. A successful paper review can establish consistent expected behavior. Runtime reliability, natural dialogue and cost still need empirical tests.

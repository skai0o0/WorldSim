# Scene 01 · Before anyone responds

[Opening scene](counter-scene.md) · [Conversation design](../docs/conversation.md) · [Model context](../docs/context.md) · [Next step — turn taking](../docs/turn-taking.md)

This is a manual walkthrough of one proposed participant turn. It leaves the opening scene intact. Stop at the evidence available to each resident before choosing whether to respond. No character response or model call is assumed.

## 1. Parse the participant's input once

At 16:06 on day 3, the participant controls Vy (`resident_02`). Vy is behind the counter with Huy. Two questions are open. Cô Sáu has asked about Mai's presence at the shop **tomorrow morning**. Mai has privately asked whether she can call **now**, after asking Vy to hold the deposit.

| Span | Exact input | Proposed interpretation |
|---|---|---|
| S1 | “Dạ không cô Sáu ơi, chị ấy ở lại nhà bạn chơi vài ngày.” | Speech directed to cô Sáu at the counter, answering her morning question |
| S2 | *Sau đó tôi rút điện thoại ra nhắn cho Chị Mai.* | Private action description. Use the phone after speaking and address the next text to Mai |
| S3 | “Em đang đi đường, lát em gọi lại cho chị nhé! Cô Sáu vừa hỏi thăm chị, nào chị về nhớ ghé ủng hộ cô nha!” | Outgoing message in the existing thread with Mai |

Retain the original input once with its branch, actor, order and source spans for restricted review. A resident cannot read this combined record. The action description is not spoken. “Sau đó” orders the acts without supplying their duration. The typing interval leaves room for interruption.

Before generating any response, the GM prepares the intended sequence from all three spans. S1 addresses cô Sáu. S2 selects the phone and Mai's thread. S3 supplies the message body. Delivery, reading and any reply depend on later events. Only the completed portion can affect another resident. See the [state and audience walkthrough](../docs/character-state.md) for a different exchange in which Huy enters mid-sentence.

**Continuity check.** Vy has just seen a notification. If the phone is still in her hand, preserve the original narration but treat the repeated retrieval as using the same device. If it was put away, retrieval may be observable. If the device is unavailable, keep the spoken event and stop before sending. Do not invent a second phone or a missing movement.

## 2. Resolve each reference in its own channel

| Words | Resolution | Remaining uncertainty |
|---|---|---|
| “Dạ không” | Negative answer about Mai at the rice shop on day 4 in the morning | Vy gives an answer. The schedule only establishes the afternoon change |
| “cô Sáu ơi” / “chị ấy” | Cô Sáu is the listener. Mai is the third person. Vy omits her self-term | Retain the omission even if the usual self-term is “con” |
| “nhà bạn” / “vài ngày” | A reported stay at a friend's place for an approximate duration | No specific friend, place ID, start date or return time |
| “tôi” / “Chị Mai” | The participant's actor and her intended contact | Resolve against the active role and known sibling thread. Hold the message if the recipient is ambiguous |
| “em” / “chị” | Vy refers to herself and addresses Mai | The same kinship term has changed grammatical role across channels |
| “đang đi đường” / “lát” | A self-report at message time and an imprecise future callback | No movement, exact deadline, completed call or confirmed agreement |
| “Cô Sáu” / “cô” | A third person mentioned to Mai, probably the same regular customer | Mai may know the name without identifying the person or her occupation |
| “nào chị về” / “ghé ủng hộ cô” | Conditional suggestion to visit or support cô Sáu | Destination, return date and kind of support are unspecified. No new shop, job or appointment |

## 3. Trace events and observations in order

The following is one possible uninterrupted path. Each row depends on the checks in that row. The delivery and read rows are conditional. Event order across different people is only constrained by actual dependencies.

| Step | Check and record | Who gains evidence? |
|---|---|---|
| E1 · `speech_emitted` | Verify Vy can speak here. Attach S1 to the outstanding counter question | Vy knows what she said. The intended listener is cô Sáu |
| E2 · `speech_heard` | Evaluate reach and attention per listener at the time of speech | Assume cô Sáu hears S1. Huy is within range. Store only what he actually catches. Mai has no audio |
| E3 · `device_used` | Check the current device, elapsed time and interruptions before applying S2 | Someone watching might see Vy use her phone. Neither contact nor text is visible in this scene |
| E4 · `message_sent` | Check current control, recipient, thread and successful dispatch of S3 | Vy knows the outgoing wording. Sending alone gives Mai no message content |
| E5 · `message_delivered` | Record arrival at the recipient's device if confirmed | A visible preview may expose a fragment. Without a preview or read, Mai has no text evidence |
| E6 · `message_read` | Attribute the observed portion to the actual reader. For this branch, suppose Mai reads the whole message | Mai can now interpret S3. With read receipts off, Vy still lacks confirmation that Mai read it |

Cô Sáu can respond immediately after E2, including while Vy is typing. Under [Intent Preservation](../docs/turn-taking.md), a spoken request to wait leaves the authorized send in place. Huy can independently consider participating if he heard something relevant. Mai's earlier question can remain pending independently of the outgoing text. A delivery alert may attract attention before any words are read.

## 4. Keep facts, reports and expectations distinct

| Item | Record now | Leave unchanged or unresolved |
|---|---|---|
| Mai's whereabouts | Vy told cô Sáu that Mai would be absent and was staying with a friend | Mai's actual place and morning availability are unknown. Lack of evidence for Vy's source does not prove deception |
| Vy's whereabouts | The last validated position remains the staff side of the counter. S3 claims she is on the road | Flag the discrepancy internally. Mai cannot see the counter. No automatic lie label, hidden motive or trust penalty |
| Callback | Vy proposes calling later. The immediate call request is pragmatically deferred if Mai understands the message | No fixed timer, accepted appointment or call event. Vy has not explicitly answered the separate deposit request |
| Customer inquiry | Cô Sáu actually asked about Mai's presence. Vy characterizes it as asking after Mai | Mai receives Vy's paraphrase only. She does not hear the exact question, the answer about a friend or the container discussion |
| Suggested visit | Mai receives a suggestion conditional on returning | No inference that cô Sáu owns a business, that Mai accepts, or that a destination is known |

For a report, preserve its source, speaker, subject, time scope and original wording. Separately track each observer's interpretation and confidence. Someone may be certain they heard a statement and still doubt its content. A later inconsistency becomes socially relevant to an observer only through evidence that observer can connect.

### Why did Vy say it?

Apply [decision C](../docs/conversation.md) to S1. The morning absence and the stay with a friend are two claims. The board establishes an afternoon shift swap. It does not establish either claim. In the current branch the stay, Vy's source, her belief and her purpose are all unresolved. The utterance itself is recorded.

Keep the spoken words fixed across the following hypothetical replays.

| Extra private evidence | What becomes supported | What stays open |
|---|---|---|
| Vy privately says “Tôi đoán thế vì chị hay ngủ lại bên đó.” | A guess based on a perceived habit | The stay and whether the habit is accurate |
| Vy privately says “Tôi nghĩ chị không ở đó, nhưng muốn cô Sáu tin là có.” | A deliberate attempt to mislead | Mai's actual location, even if Vy happens to be right |
| Vy recalls Mai saying so before the scene, with no matching record | A recollection attributed to Vy | Whether Mai said it and whether she followed the plan |
| An established earlier message shows Mai told Vy about the plan and Vy read it | Vy had access to a report about a plan | Whether she believed it or the stay happened |
| Later evidence establishes that Mai stayed elsewhere | The claim was inaccurate for that period | Whether Vy knew it was inaccurate when she spoke |

With the same words, cues and listener history, cô Sáu's initial packet must be identical across private variants. A new public cue or later discovery can change her judgment. None of these hypothetical variants modifies the live branch.

## 5. Minimum evidence before a decision

These are example inputs to a later decision step. Do not concatenate them. Packet metadata is internal. No resident has chosen to reply, and the narrator has no new dialogue to render.

### Cô Sáu after hearing S1

The immediate task is arranging the return of a food container. She knows her question, Huy's offer to pass it on and Vy's exact audible answer. Her usual address to Vy is “cô / con”. She has no evidence about the private thread.

### Huy if he hears S1

Huy was not addressed. Keep his own shift agreement and any relevant private knowledge separate from public speech. An online interview and a stay at a friend's home can both be true. There is no evidence for him about the callback. If he misses the sentence, omit it entirely.

### Mai only after reading S3

Below is a compact example for the full-read branch. The raw message already contains the report and suggestion, so the packet need not repeat them as facts.

```json
{
  "actor": "Mai",
  "contact": "Vy",
  "channel": "direct_message",
  "self_term": "chị",
  "address_term": "em",
  "previous_outgoing": "Khoan chuyển cọc nha em. Giờ chị gọi được không?",
  "incoming": "Em đang đi đường, lát em gọi lại cho chị nhé! Cô Sáu vừa hỏi thăm chị, nào chị về nhớ ghé ủng hộ cô nha!",
  "deposit_acknowledged": "unknown",
  "callback": {"proposed_by": "Vy", "time": "later", "confirmed": false}
}
```

Add a relevant personal goal from Mai's own state if the choice needs it. Do not attach the counter location, public transcript, bystander list or discrepancy flag. If the private message is still unread and there is no preview, this packet does not exist yet.

## 6. Replay checks for discussion

- Change only Vy's spoken explanation while keeping S3 and Mai's other evidence fixed. Mai's packet must remain identical until someone relays the change.
- Change only S3. The two counter listeners' evidence remains identical while the screen is private and visible behavior stays the same.
- Let Huy hear only “Dạ không”. He must not acquire the friend explanation from the complete transcript.
- Have cô Sáu ask Vy to wait while she types. The message still goes out once. In a separate run, cut power to the phone before dispatch. Cô Sáu's observation persists and Mai receives nothing.
- Show Mai independent evidence of Vy at the counter at the relevant time. She can now notice a possible inconsistency. Her response remains open.

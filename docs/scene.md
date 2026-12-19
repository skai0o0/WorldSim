# M3 · Independent reactions at the rice shop

[Open the scene](http://127.0.0.1:8781/#counter) · [Opening dialogue](../examples/counter-scene.md) · [Reference trace](../examples/turn-trace.md) · [Development](development.md)

The browser session controls Vy. Each branch starts independently on July 8, 2026 at 16:06 in Ho Chi Minh City. Dates, outfits, relationship indicators, timing and the opening lines are scenario inputs. The initial conversation is handwritten. M3 adds rule-based decisions and checked Vietnamese dialogue. The local server must be running to write lines. Each person acts on a separate observation. Switching the inspector between residents does not change the clock.

## Meeting an old teammate

Open [Gặp lại bạn cũ](http://127.0.0.1:8781/#reunion). The browser controls Phúc or Dũng in a separate counter branch. **Đổi vai** creates a new visit. Both variants start with a masked visitor, Huy packing meals and cô Sáu at the counter. The existing visit as Vy has its own selector and resume key.

1. Send **Gợi chuyện cũ** or try `"Bữa đó tao phải lục đồ dưới bồn rửa cho mày đỡ cú sút đó." *Tôi đợi 3 giây.*`. Huy remembers borrowing dishwashing gloves from Phúc for a school match. Other teammates saw it too. Huy can ask whether this is Phúc.
2. Send **Tháo khẩu trang**. Huy can now recognize the visitor. Repeat from a fresh visit as Dũng to hear him correct his guess. A name in speech cannot unlock another resident's private history.
3. As Phúc, send **Hỏi chuyện riêng**. Huy defers while cô Sáu can hear. Choose **Đợi 12 giây** and ask again. He can now ask about a plan mentioned in a private message four months ago. Its outcome remains unknown. Huy can also recall the last wedding if asked.
4. Cô Sáu leaves at +12 and returns at +36. These are fixture times. On a new visit as Phúc send `*Tôi tháo khẩu trang.* *Tôi đợi 33 giây.* "Còn nhớ chuyện bữa tao nhắn hông?" *Tôi đợi 3 giây.*`. At +36 the arrival takes priority over the queued reply. Inspect **Phản ứng** for the changed audience and **Góc nhìn** for what cô Sáu heard.

Quoted speech in this exercise addresses Huy. Actions include removing the mask, waiting and thinking privately. Shortcuts prepare editable commands. Speech alone queues an answer two simulated seconds later if Huy chooses to reply. A newer cue supersedes an unanswered bid. The server writes the participant's step, connection to a previous clue, reaction and individual observations with the existing counter transaction. Reloading reads the saved state.

## Try one turn

1. Choose **Lượt mẫu** and send the prepared turn. **Kế hoạch** shows the ordered speech, phone use and private send. The clock stops at 16:06:24.
2. Open **Góc nhìn** and select Huy or cô Sáu. Both hear Vy. They can see the phone but have no access to her contact or text. Mai has only her earlier message. At **Phản ứng**, cô Sáu chooses a handoff at +1 second. Huy initially keeps working and then nods at +4 when he hears his offer accepted.
3. Choose **Đợi 30 giây**. Mai's phone receives an alert at 16:06:25. Mai reads the text at 16:06:40. Mai can reply at 16:06:48. Her reply reaches Vy at 16:06:49 if the phone is in hand. The clock stops at 16:06:54. The participant can inspect Mai's observations. Vy's own timeline contains no read receipt.
4. Create a fresh branch with **Phiên mới**. Append `*Tôi lấy chìa khóa rồi đi ra ngoài.*` to the sample before sending. The send survives, the key is missing and Vy remains behind the counter. Switching back preserves the earlier branch.
5. Try `"Dạ được."` in the initial scene. Clarification buttons prepare an explicit recipient. Review the new command and send it yourself. Previously executed actions stay committed.

## Compare interruptions

Select **Thử ngắt lời**. With an active scene the button offers a new branch, preserving the current branch. Inspect the prepared input and send it.

> "Cô Sáu ơi, con đi đây."
>
> `*Tôi nhắn cho chị Mai.*` "Lát em gọi lại cho chị nhé!"
>
> `*Nếu cô Sáu gọi thì tôi dừng gõ.*`

Cô Sáu still wants to finish her errand. She calls Vy back at +2 seconds. The condition stops typing before dispatch. The approved call and the previous actions persist. **Soạn lại tin** places the private words back in the composer for review. A new send needs an explicit submission.

Repeat from a fresh branch after removing the final condition. Cô Sáu calls at the same point, the message goes out once at +24 seconds and no reply is invented for Vy. This condition requires a direct call during typing and exactly one proposed send. An ordinary question does not satisfy it. An unsupported conditional instruction beginning with "nếu" blocks execution during planning.

## Supported input

| Example | Result |
|---|---|
| `"Cô Sáu ơi, con chưa biết."` | Directed speech at the counter. Huy can hear it |
| `*Tôi nói với anh Huy.* "Anh cần em phụ không?"` | The addressee is Huy. The usual address terms are em and anh |
| `*Tôi nhắn cho chị Mai.* "Em đang đi đường."` | Private dispatch. The statement alone never changes Vy's location |
| `*Tôi soạn tin cho chị Mai.* "Em đang đi đường."` | Save a private draft for Mai. Nobody receives a message |
| `*Tôi gửi bản nháp cho chị Mai.*`, `*Tôi bỏ bản nháp.*` | Send or discard the current draft explicitly. Both actions require a powered phone in hand and no active call |
| `*Tôi gọi lại cho chị Mai.* "A lô, chị nghe rõ không?" *Tôi đợi 3 giây.*` | Dial once and wait for an answer. A missed call leaves the quoted line unsaid |
| `*Tôi bật loa ngoài.*`, `*Tôi tắt loa ngoài.*`, `*Tôi cúp máy.*` | Change the output channel or end this call. Hang up before texting or turning to a customer |
| `*Tôi nghĩ bụng "Lát nữa gọi chị."*` | A private thought. No transmitted speech or phone call |
| `*Tôi cất điện thoại.*` | The phone leaves Vy's hand |
| `*Tôi cất điện thoại.* *Tôi tháo tạp dề.*`, `*Tôi đeo lại tạp dề.*` | Vy needs free hands and the hook behind the counter. Earlier observations retain their own outfit. |
| `*Tôi xưng cháu với cô Sáu.* "Dạ, cháu nghe."` | A private preference on Vy's card. The spoken form is observed only when actually used. It cannot change cô Sáu's own terms. The supported pairs are con or cháu with cô Sáu and em or tôi with Huy. |
| `*Tôi vào bếp.*`, `*Tôi quay lại quầy.*`, `*Tôi ra ngoài.*` | Change zone. The kitchen and exterior are outside counter hearing range |
| `*Tôi đợi 30 giây.*` | Advance the branch and process due events. Each wait allows 1 to 3,600 seconds |

The [planner](../server/scene/planner.py) accepts straight or curly double quotes and one or two asterisks on each side of an action. It recognizes a limited Vietnamese vocabulary. It uses explicit addressees, vocatives, the current exchange and the sibling thread. Unsupported actions and unresolved recipients stop the plan. Calls are limited to Mai. Group calls, arbitrary new destinations and open-ended conditions remain outside this version.

After selecting Mai's thread, the next directly attached quote is a private message. A second quote without a new channel cue needs clarification. The guard survives a wait, private thought, retry or reload. For example, after a send, `*Tôi đợi 2 giây.* "Cô Sáu có hỏi chuyện đặt cọc không chị?"` advances the wait and leaves the question unsaid. Choose **Nhắn chị Mai** to prepare a private draft or explicitly address a listener at the counter. Putting away the phone ends that channel. A masked reply cannot change Vy's last perceived listener.

### Unsent messages

Try `*Tôi soạn tin nhắn cho chị Mai.* “Hôm qua chị hứa cho em mượn năm triệu mà.”` in a new branch. The same result follows an ordinary message with an immediate `*Tôi chưa gửi.*` instruction in the same command.

1. At +24 seconds the owner can open **Bản nháp cho chị Mai**. Vy sees a completion marker. Bystanders at the counter can see phone use. Neither the draft text nor the contact is shared with them. No loan report, alert, delivery or reaction is scheduled. A perceived interruption with a matching stop condition or loss of power can stop typing before completion.
2. Reload and choose **Đợi 30 giây**. At +54 the draft is still private. The scene keeps one active draft for Mai per branch. Completing a new draft replaces that slot. An unrelated direct message leaves it alone. Discarding a draft clears the slot. The owner's original command and plan remain in history.
3. **Chuẩn bị gửi** places the instruction in the composer. **Thực hiện** dispatches the stored words without charging the typing interval a second time. A simultaneous new quote pauses the dispatch for clarification. For the example above, the report first exists at dispatch. Mai can receive an alert one second later and read after sixteen seconds when available. No read receipt is shown to Vy. A retry cannot dispatch the same draft again.

An unmatched closing marker on the same unit stops the affected action or quote. For example, `*Tôi gọi chị Mai.**` cannot ring the phone. Bare lower-case `*Tôi gọi mai.*` pauses because the word might refer to tomorrow. Use `*Tôi gọi chị Mai.*` for an immediate call. The planner does not schedule a future call from this ambiguous phrase.

**Thử tình huống** starts a fresh branch with an editable example. The `variant` query argument on scene creation defaults to `standard`.

| Variant | Observable difference |
|---|---|
| `entry` | Huy has stepped into the kitchen after the opening exchange. He returns at +1. An ellipsis marks the pause between utterance fragments. With the condition `*Nếu thấy anh Huy bước ra thì tôi ngừng nói.*`, Vy sees him and stops. Remove the condition and he hears only the suffix. |
| `obscured_entry` | The same arrival occurs out of Vy's sight. Her condition never fires. Only “khoan chuyển.” reaches Huy from the new line. |
| `blender` | Noise masks cô Sáu's words for Vy between +1 and +4. Huy may hear them. Vy does not cancel the send based on a masked call. |
| `battery` | The phone loses power at +24, before any dispatch at that instant. Earlier utterances persist and the plan retains the unsent text. |
| `noisy_counter` | Nearby listeners catch only “đặt cọc” from Vy's call. They have no amount, address, contact name or decision. |
| `sleeping` | Mai sleeps through the ring. Vy sees a missed connection. Earlier texts wait for Mai's attention. |
| `overtime` | Mai hears the ring but cannot answer. Vy sees the same missed connection. |
| `assistance` | Mai is willing and able to offer two million đồng today. Yesterday's alleged promise remains open. |

### Calling Mai

Try `*Tôi gọi cho chị Mai và anh Huy.* "Hai người nghe rõ không?"`. The counter cannot resolve a group call. It pauses before touching the phone. Neither person gets a ring. **Sửa người nhận** restores the original draft for review when no step has been committed. If a separate wait preceded the call, the wait stays committed. Inspect the remaining plan and submit only the desired next step. The same guard covers a comma or “và” followed by an unresolved recipient in an addressed action. A recognized next action such as `*Tôi gọi chị Mai và đợi 3 giây.*` still runs in order.

**Gọi Mai** prepares a simulated [call](../server/scene/calls.py). Only an explicit action dials. An available Mai answers after four simulated seconds. A reply to a line of speech takes another two. Bystanders can hear Vy even on the handset. The microphone carries only Vy's voice. With the speaker on, a nearby person can hear a greeting without getting a verified caller identity. The engine checks the current audience before publishing sensitive speech. Try switching on the speaker between asking about the deposit and waiting for a reply. Check **Phản ứng**. Moving out of earshot changes the next check. Hanging up or losing power cancels pending voice replies, even on an immediate redial.

In the two missed-call variants Mai becomes available at +120 seconds. A previously due text can be read at +121. Its original send time is preserved. No read receipt reaches Vy. A request such as “Chị đừng trả lời nữa.” supersedes a pending answer when Mai perceives it. A later “Chị trả lời em được rồi.” lifts the restriction without requiring a reply or changing trust.

### A new offer and a reported promise

Choose **Lời hứa năm triệu**. The [loan record](../server/scene/loans.py) preserves Vy's statement “Chị Mai, hôm qua chị hứa cho em mượn năm triệu mà. Chị quên rồi hả?” with yesterday's date relative to the send. An ordinary question, a negation or an attributed third-party quote does not establish that report. Mai can ask when Vy needs help. If Vy says “Em cần tiền chiều nay chị ạ.” in this branch, Mai can make a separate offer for today. The owner can inspect both under **Kế hoạch**. Neither entry creates a balance, transfer or finding of deception. Repeating the claim supplies no new proof.

The [executor](../server/scene/engine.py) uses fixed demo timings. Speech is an instantaneous event, phone handling takes one second, composing and sending takes 23 seconds, and a zone change takes five. Each send from Vy schedules a notification after one second and a read attempt after 16 seconds. Typing in the browser, reloading and viewing a card never move the clock. Statements remain attributed reports. The simulation makes no claim about Vy's intent to deceive.

## Following an exchange

In a new counter session choose **Hỏi Huy đổi ca**. The button fills an editable first turn with an explicit five-second wait. Only **Thực hiện** submits it. Continue with any of the examples below, adding `*Tôi đợi 5 giây.*` to hear a scheduled response. Open **Phản ứng** and expand **Lượt liên quan** to see the earlier exchange. Reload between turns to inspect the persisted state.

| Vy's words | Local interpretation | Possible outcome |
|---|---|---|
| “Anh Huy ơi, anh đổi ca với chị Mai hồi nào vậy?” | The scheduled shift is known. The date Huy accepted it is open. | “Chiều mai anh đứng thay. Em hỏi bữa anh nhận ca hả?” |
| “Dạ, em hỏi lúc anh nhận ca á.” | The question now concerns the earlier arrangement. | “Cái đó anh phải coi lại mới chắc.” |
| “Hồi nào vậy anh?” | The date is still unverified. Huy has work in progress. | “Để anh xếp nốt mấy hộp này đã.” |
| “Thôi, khỏi coi lại nha anh.” | Vy withdraws the question. | Huy can nod. No historical date, promise to investigate or missing memory is recorded. |

The [continuation rules](../server/scene/dialogue.py) keep two levels of context in the existing branch state. An immediate reply can use a recent spoken turn from the same resident to Vy for up to 60 simulated seconds. This is a counter fixture setting. An intervening exchange, departure or masked question breaks that link. A named unresolved shift question can survive a change of subject. Its record contains the initial reaction ID, stage and whether Huy already returned to packing. A withdrawn question closes without making its premise true.

1. Hearing a direct question can open an issue even if the reply later fails. Only validated speech can advance it to clarification or deferral. The scheduler checks the current activity before Huy returns to packing. An immediately repeated shift check or offer to help can leave him working quietly. A request to repeat or an offer concerning a different task can elicit a new response.
2. “Dạ được cô.” can answer cô Sáu's audible request to leave the container with Huy. A refusal takes priority over a mention of Huy. Once Vy has asked her to wait, a report about Mai's location cannot lift that request. A subsequent explicit instruction such as “Giờ cô cứ gửi Huy đi cô.” can. Withdrawing after cô Sáu already agreed can elicit a new reply. The earlier speech remains in history. No physical handoff is inferred.
3. Mai can acknowledge a changed callback window once she hears or reads the new offer. Successful acceptance records the window. Repeated offers, a request for space and transport failure have distinct outcomes. An acknowledgment establishes no phone call or read receipt.

The inspector uses optional `follows` and `question_stage` fields on each reaction. The stage describes that moment in the exchange. Older branches need no backfill. The writer receives the current authorized cue and compatible lines. Neither links, earlier text nor the inspector enter the model packet. The examples exercise specific counter topics. They do not introduce general transcript memory or free-form topic inference.

## Counter voices

The register belongs to each speaker in this setting. Cô Sáu speaks to a younger regular in familiar Southern Vietnamese. Both “được không con?” and “được hông con?” fit. The counter does not mix “Thế” with “hông”. Someone else's words, including Vy's own use of “Thế”, remain intact. Huy speaks briefly while packing meals. Mai can caution her sister without sounding as though she first agreed to the transfer.

| Observed cue | Example of permitted wording | Constraint |
|---|---|---|
| “Cô ơi, con chưa biết sáng mai chị ấy có ghé không.” | “Vậy cô gửi Huy cái cà mèn được hông con?” | Ask permission. Avoid implying that Vy has already suggested Huy. |
| “Con phải đi rồi cô Sáu, trễ chuyến mất.” | “Vy ơi, cô hỏi nhanh một câu được hông con?” | Ask for a moment without deciding that Vy stays. |
| “Mai ai vào ca chiều vậy anh?” | “Chiều mai anh đứng thay.” | State the known shift. Never invent when it was arranged. |
| “Em làm giùm mấy cái nắp này cho anh được không?” | “Khỏi em, mấy cái nắp để anh lo.” | Mention the lids only if Huy heard about them. |
| “Giờ em chuyển cọc luôn được không chị?” | “Khoan em ơi, đừng chuyển vội.” | A question ending in “không” supplies no evidence that Vy agreed to wait. |
| “Em chưa đưa cọc. Hết giờ bán em gọi lại sau nhé chị.” | “Ừ, bán xong gọi chị nha.” | Preserve the stated condition. Other cases distinguish evening, a quiet shop and a short delay. |

Use **Phản ứng** to inspect the cue-specific rule in `writer.phrasing` and the actual model input in `writer.packet`. Earlier traces retain `packet.phrasing` and `packet.groups`. New packets carry the observed words, voice and up to four complete alternatives in `lines`. The service joins the approved phrase groups with the intended sentence boundaries before inference. A local shuffle seeded by the rule name and normalized cue varies the order across cues. Identical cues under the same rule get the same options in the same build. The original observed text is preserved, and the shuffle consumes no simulation randomness.

The model picks wording after the resident has decided what to do. The service independently checks the entire line against the rule for the original cue, including any valid combination outside the shortlist. A true `writer.selected` means the accepted line matched a supplied option exactly after removing a surrounding pair of quotes and normalizing Unicode and outer whitespace. A false value identifies other valid wording. A fallback has no `selected` flag. The original reader forms remain unchanged.

## Follow a reaction

1. The [resident rules](../server/scene/reactions.py) take the current observer's speech or read event and their own follow-up flags. A phone alert contains no text. Cô Sáu can ask again, Huy can decline help or remain quiet, and Mai can defer. A speech-only command ends at the current instant. Advance time with a wait to see queued actions.
2. The [scheduler](../server/scene/scheduler.py) checks eligibility again before execution. A more recent direct cue can supersede a bid. Leaving the counter cancels bids that need Vy within earshot. Equal timestamps use evidence first, then urgency, direct address, cue time and stable sequence. Counter speech reserves three seconds. Nods and private messages use separate channels. Bids older than 12 seconds expire.
3. The [writer](../server/scene/writer.py) receives one authorized cue, the speaker's physical state, local time, address pair, voice, channel, intent and complete alternatives from the [phrasing rules](../server/scene/phrasing.py). The writer never sees the entire command, another person's observations, or a pending message. Silent decisions and gestures make no model calls.
4. The backend buffers the full response and validates it against the selected intent and the original observed words. A valid model draft uses `local_model`. A rejected draft leaves only a category in `writer.rejection_reason`. The categories distinguish format errors, punctuation differences with the same words and other wording differences. A separately validated local phrase preserves the same contextual constraints, with `writer.source = approved_line` and a visible notice. An outage or budget limit records a technical failure without speech. The limit per command is four generation calls with 96 output tokens and a ten-second timeout each. Only the owner model at `127.0.0.1:8765/v1` is eligible. Chat settings never redirect scene data.
5. The owner can inspect choices, timing, decisions and the actual writer packet in **Phản ứng**. **Góc nhìn** shows what a resident perceived. When Vy has put the phone away, a new message gives her only an alert. Taking out the phone reveals its contents.

## Data and recovery

The [scene store](../server/scene/store.py) uses the same PostgreSQL database as chat with separate scene tables. The owner can inspect the full plan. Migration `0003_reactions` adds an empty change list to older steps. Existing branches retain their earlier observations. New decisions start on the next eligible cue.

| Operation | Contract |
|---|---|
| `POST /api/scenes` | Create a new branch with a fixed Vy assignment and four opening observations for Vy |
| `GET /api/scenes` | List branches belonging to the browser session |
| `GET /api/scenes/{id}` | Read one revision, including display state, participant timeline, plan and latest reaction records |
| `POST /api/scenes/{id}/turns` | Submit a UUID in `id`, an `expected_revision` and the participant's `text`. Up to 24 steps and 3,000 characters |
| `GET /api/scenes/{id}/observations/{viewer}` | Return the selected resident's evidence without raw commands, unseen events or scheduled work |

Each command has an idempotency key. The entire proposed plan is stored before execution. The turn reservation spans model calls while the database connection is released. Execution rechecks the branch revision, ownership and cursor before committing the current state, pending events, reaction changes, observations and cursor together. Failed preconditions leave the revision unchanged. A participant-requested pause after an audible interruption commits elapsed time and the heard event in a new revision while keeping the cursor on the unsent step. A retry with the same command returns the current view without repeating an effect. A service restart marks unfinished plans interrupted and preserves committed steps. New actions require a fresh command.

Run `./.venv/Scripts/python.exe -m pytest tests/test_scene.py tests/test_reactions.py tests/test_calls.py -q` against the isolated test database. With the app running, use `node client/tests/scene.mjs` and `node client/tests/calls.mjs` to verify desktop and mobile behavior in Chrome. The scene and live play feeds keep the latest line in view when the viewport changes. A reader who has scrolled up to review prior events stays there during a resize. Changing the viewport consumes no simulation time.

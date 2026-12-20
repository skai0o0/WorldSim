# Play a resident

[Open WorldSim](http://127.0.0.1:8781/) in the browser profile you will use to return. Pick an existing setting, or choose **Tạo thế giới**, edit the cast, timetable, locations and rules and save. The editor returns to role selection. Select a starting place, time and resident. Each entry creates a new save from the immutable starting package. An autonomous preview retains its own clock and journal.

For a ready-to-play example, click **Chơi ngay · Bữa mưa ở quán**. Start at the shop as Vy with one glass on the table. Mai has three private memories and a boundary about her diary. **Soạn thử câu hỏi về bữa mắc mưa** fills the composer for a conversation in the room. After the first step, **Soạn thử lời nói nhỏ với Mai** prepares a whisper. You can edit or discard either example. Nothing is sent until you submit. The same engine, local inference and storage handle both custom worlds and this example. No reply or reaction is prewritten.

## A new employee

1. Open the [creator](http://127.0.0.1:8781/#create) with **Hẻm Bông Giấy**. Expand **Luật áp dụng cho cư dân** and choose **Thử hai luật mẫu**. In the preview select **Chị Lan**. Her manager rule sets closing time to 19:30 and pay to 260,000 đồng. The shared uniform still comes from the general rule.
2. Save with **Tạo thế giới**, then choose **Tạo nhánh để sửa luật hoặc thêm cư dân**. In **Cư dân và lịch làm** add Duyên at the same shop. Leave her original finish at 17:00. In the rule preview her shift now ends at 18:00.
3. Choose **Lưu nhánh mới** and **Vào vai Vy**. Ask `"Duyên ơi, bữa nay mấy giờ tan ca?"`. Compare her answer with **Xem cư dân → Duyên → Luật đang áp dụng**. Reload the save. The original world still has six residents.

Each branch starts on day one. The [rule resolver](simulation.md#profile-rules) applies only to the seven supported fields.

## Changing how someone addresses you

Start with **Vào vai Vy** at the rice shop. Choose **Huy** under **Người nghe**, then **Thao tác → Xưng hô với Huy**. Enter **Út**, select where to use it and choose **Soạn lời đề nghị**. Review the editable line and send it. You can type these sentences directly instead. Use **Thẻ** for Huy's current usage and **Luồng xử lý** to see the result of a particular exchange.

| Participant input | What to check |
|---|---|
| `"Anh Huy ơi, từ giờ anh gọi em là Út nha."` | A direct request. Only an accepted reply changes Huy's term for Vy. His self-term and Mai's terms stay independent. |
| `"Anh Huy ơi, anh gọi em là gì?"` | Huy can answer with the current term. Reloading preserves it. |
| `"Bữa nay anh mấy giờ tan ca?"` | The writer can omit the vocative. A direct address uses Huy's active term for Vy and his answer still uses his own shift. |
| `"Anh Huy ơi, đừng gọi em là Út nữa nha."` | Hearing the withdrawal stops that usage even if Huy stays silent. |
| `"Từ nay cứ gọi em là Hạt Dẻ nha."` | Whisper this to Huy. Ask him the same question by message and again in front of the group. The private nickname stays out of the public answer. |
| `"Anh Huy ơi, khi nhắn tin cứ gọi em là Út nha."` | An explicit message-only preference is narrower than private speech. Compare a text and a whisper. |
| `"Anh Huy ơi, ở đây cứ gọi em là Vy nha."` | The current place ID limits the form to face-to-face contact at this site. |
| `"Anh Huy ơi, từ giờ anh xưng tui nha."` | A self-term request affects only how Huy refers to himself with Vy. |

**Soạn lời ngừng dùng** prepares a withdrawal of the entered term. **Hỏi cách xưng hô** prepares a question. Neither shortcut sends words. People nearby can hear a request made aloud even if the requested usage is private. To keep the request itself private, whisper or send a direct message.

The card shows the current room usage for nearby residents, message usage when apart and the actual call context on a connected line. The owner can inspect confirmed rules separately, including the source channel and time. The command trace records the forms for the actual response. A change affects neither identity, kinship nor the reverse direction. The [address rules](conversation.md#standing-corrections-in-resident-play) describe how the engine handles incomplete evidence.

## Group questions

Choose **Vào vai Vy** at 12:05 in the default setting. Keep **Nói trực tiếp** and **Mọi người** selected. Open **Thao tác** and choose **Soạn câu hỏi cả nhóm**. Edit the text or send it with **Thực hiện lượt**. The shortcut never submits a turn or replaces a draft. The same rule applies to questions typed directly in any playable save.

| Participant input | Evidence and speaking order |
|---|---|
| `"Mọi người ơi, bữa nay mỗi người mấy giờ tan ca?"` | Huy, Mai and chị Lan can each choose whether to answer. Their own shifts finish at 15:00, 19:00 and 20:00 respectively. |
| `"Còn giờ vô ca thì sao?"` | After a reply, the same audience and place allow the same group to answer about start times for up to five minutes. Changing the audience or waiting beyond that window invalidates the link. |
| `"Anh Huy với chị Mai ơi, dạo này hai người đang tính làm gì?"` | Only the named pair get the floor. Chị Lan can hear both of them. A missing or ambiguous name pauses the question before anyone hears it. |
| `"Mọi người ơi, trên bàn còn mấy ly nước?"` | One useful answer about the current table is enough. A silent resident leaves an opening for another person. |
| `"Mọi người ơi, rót giùm em ly nước nha?"` | With an empty glass and water in a pitcher, one willing person can refill it. The remaining bids close. The visible action and stock change have their own witnesses. |
| `"Mọi người ơi, hôm qua chị Mai hứa cho em mượn 5 triệu đúng không?"` | A public claim can prompt a request for privacy. It grants no access to an account or private evidence and creates no debt. |

The transcript shows the intended recipients and the simulated second of each line. **Luồng xử lý** distinguishes people who passed, people who never got the floor and a failed call. It lists decisions and model usage by resident. Only listeners who heard an earlier public line can use it. Other people's proposed choices, unsent text, motives and private memories stay out of the packet.

The [scheduler](turn-taking.md#group-questions-in-resident-play) has a one-minute window for a group question. It considers up to four speakers and publishes at most three replies. A service error stops the remaining bids and preserves earlier validated lines and the participant's pending steps. A reload reads the committed events without new calls. The current shortcuts and shift interpretation cover today's own hours. More general questions use the resident's usual evidence and free wording.

## Passing a question around the table

From the home screen choose **Vào vai Vy** with the default cast at the rice shop at 12:05. Leave the controls on **Nói trực tiếp** and **Mọi người**. Send one line at a time. Reloading between questions is safe. Each resident can still decline or stay silent.

| Participant input | What a reply can draw on |
|---|---|
| `"Anh Huy ơi, bữa nay anh mấy giờ tan ca?"` | Huy's shift ends at 15:00. Everyone within earshot can hear the question. |
| `"Còn chị Mai thì sao?"` | Mai can reuse the question she heard and consult her own shift ending at 19:00. |
| `"Vậy mấy giờ vô ca?"` | Mai was the last speaker. The new question concerns her 12:00 start. |
| `"Còn anh Huy?"` | Huy heard the new question. He starts at 08:00. |
| `*Tôi đứng lên.* "Chị ơi, hôm nay chị làm tới mấy giờ?" *Tôi ngồi xuống.*` | Vy stands. Both Mai and chị Lan fit the address. Choose **Tiếp tục với Chị Lan** after reloading. The room hears Vy once, chị Lan can consult her shift ending at 20:00 and Vy sits. |

Try `"Anh Huy ơi, dạo này anh đang tính làm gì?"` followed by `"Còn chị Mai thì sao?"`. The earlier question can help Mai understand the short turn. She draws on her own plans. A question about something remembered can cue her own shareable episodes. To check privacy, whisper a question to Huy and ask the same short follow-up in the room. Mai can ask what the question was. She gets no private content.

**Luồng xử lý** shows the basis for the chosen listener and the time of a shared question. The physical audience is displayed separately. Choosing a listener in the room leaves everyone else within earshot. For privacy use **Nói nhỏ** or **Nhắn tin**.

The current rule covers a single recent room exchange, including a chain that repeats the same question. The previous reply and the original question must each be within five simulated minutes, with the same room and audience. A shared question is limited to 360 characters. The service checks the new speaker's own record before using it. Moving, switching to a private conversation, a silent turn or an audience change breaks the chain. Questions about shift hours use the current day's roster. Short questions such as `"Còn mai?"` can refer to a day or a person, so the service asks for explicit wording. See [address resolution](conversation.md#2-resolve-vietnamese-forms-of-address).

## Loans and repayments

Choose **Chơi ngay · Lời hứa hôm qua**. Keep **Tin nhắn hôm qua** empty for an open past, or choose a message indicating consideration or a promise. Each launch starts a separate save. Vy has 85,000 đồng. Mai has 2,100,000 đồng. The first two suggestions prepare editable whispers. Inspect **Luồng xử lý** and the two wallets after each step.

| Participant input | What to check |
|---|---|
| `"Chị Mai ơi, hôm qua chị hứa cho em mượn năm triệu mà. Chị quên rồi hả?"` | [Deferred Truth](history.md#example--five-million-đồng) checks the recorded message for this pair, amount and day. All three histories leave the wallets and balance unchanged. |
| `"Giờ chị cho em mượn 2 triệu được không?"` | This is a new request. Mai can offer the full amount, suggest 1 million, ask for details, refuse or stay silent. A published agreement pauses any queued steps. |
| **Nhận tiền vay** | Check the displayed principal first. Only the agreed amount changes hands. With a 1 million offer, Vy now has 1,085,000 and Mai has 1,100,000. Huy can see a cash exchange from the same area. He learns neither its purpose nor its amount. |
| **Soạn câu hỏi anh Huy** | Ask privately who gave whom money. Huy can draw on his own sighting for the named direction within the previous 15 minutes. Change the amount in another save and his evidence stays the same. Someone in a different room has no such sighting. |
| `*Tôi trả chị Mai 500 nghìn.*` | The outstanding balance falls by the payment. The two wallets change in the opposite direction. Reload to check that the remaining debt persists. |
| `"Em còn nợ chị bao nhiêu?"` in private | A reply can draw on the balance for that borrower and lender. A speakerphone with other listeners receives no private evidence. |
| **Trả hết** | The remaining principal changes hands. A duplicate command cannot debit the wallet again. |

In any resident save, select a known person under **Người nghe**, open **Thao tác**, enter whole đồng and choose **Soạn lời hỏi mượn** or **Soạn lời cho mượn**. The composer uses a whisper nearby or keeps the selected message channel. Each direction uses its own address terms. An addressed conversation with only the two parties present or a private call can also open an offer. Messages are considered when read. Remote agreements require a meeting before cash can change hands.

The other resident weighs a bounded choice using their own relationship, state and means. A lender keeps at least the price of a meal. When the request exceeds half their spare cash, a smaller option is half the lesser of the request and spare cash, rounded down to 10,000 đồng. A resident can consider borrowing when hungry and short of meal money. If Vy lends, use **Soạn lời nhắc trả** to ask for repayment. A transfer back requires the borrower's own agreement and the exact amount they offered. Any handoff checks current reach, availability, roles, funds and the recorded terms again.

The decision model can choose only eligible actions. The writer selects a complete matching line or stays silent. A failed call or rejected line cannot authorize a handoff. This path recognizes common Vietnamese constructions and whole amounts up to 100 million đồng. Ambiguous terms cannot create a debt. Each pair has one current offer or active loan. An offer or proposed repayment lasts 24 simulated hours. A funded balance persists without interest, automatic collection or an implied deadline. The journal keeps past transfers when a new loan replaces a closed entry.

## Rooms and objects

Open **Chơi ngay · Bàn sát cửa**. Vy enters at 12:05. Mai is at the counter, Huy by the window. The owner can inspect all cards. At the entrance, trying to drink from the table fails even though a glass exists elsewhere in the shop.

| Action | What to check |
|---|---|
| `*Tôi đi đến Bàn sát cửa.*` | Vy crosses the counter area in two one-minute steps. Mai sees the passage. Huy can now hear Vy. |
| `"Anh Huy ơi, trên bàn còn mấy ly nước?"` | The current table holds one full glass. A direct answer uses the current count. Huy can still decline or stay quiet. |
| `*Tôi cầm ly nước trên bàn lên uống.* *Tôi đặt ly xuống.*` | The full glass becomes empty. The empty glass stays on this table across a reload. |
| `"Anh Huy ơi, rót giùm em ly nước nha?"` | If Huy chooses to help, a serving leaves the pitcher and fills the empty glass. The glass stays on the table. A whisper reaches only Huy. Others nearby can witness the action. |
| `*Tôi cầm ly rỗng.* *Tôi rót nước vào ly.*` | Requires a reachable empty glass and one remaining pitcher serving. If the pitcher is empty, Vy keeps the empty glass. |
| `*Tôi cầm thực đơn.* *Tôi qua Quầy cơm.* *Tôi đặt thực đơn xuống.*` | The menu moves once. Huy sees the pickup. Mai sees where Vy puts it down. |
| `*Tôi xem thực đơn.*` | Vy sees the description. This does not read it aloud. A fixed lamp can be inspected but cannot be carried. |
| `*Tôi vào Kho riêng.* "Có ai ở đây không?"` | The access rule blocks Vy before the quote. The earlier steps stay committed. |

The location strip shows travel time from the current area. Open **Trên bàn** to inspect the visible items or act on them without typing. Review **Luồng xử lý** for the route, before and after counts and the witnesses to a physical response. The map and character panels are owner views.

### A break during the shift

Start **Chơi ngay · Bàn sát cửa** with a fresh save. Click **Bàn sát cửa** and use the two wait suggestions in order. Each suggestion puts editable text in the composer. Huy works from 08:00 on the first day. The clock, individual focus, daily variation and actual availability determine the time of his break. These are the observed times for this layout with no interruptions.

| What Vy does | What Vy can learn |
|---|---|
| `*Tôi chờ 15 phút, nếu anh Huy rời đi thì dừng.*` | At 12:10 Vy sees Huy leave the table. The wait stops before any queued speech. Reloading here preserves the remaining route. |
| `*Tôi chờ 15 phút, nếu anh Huy quay lại thì dừng.*` | Huy returns at 12:15. Vy missed what happened at the counter and the water shelf. The owner can inspect the entire trip under **Luồng xử lý → Sinh hoạt trong khu**. |
| `"Anh Huy ơi, nãy anh đi đâu vậy?"` | Huy may mention getting water. His account depends on whether he actually drank. |
| `*Tôi ra Quầy cơm.* "Chị Mai ơi, nãy anh Huy đi đâu vậy?"` | Mai saw Huy cross the counter area. That sighting alone tells her nothing about what he did elsewhere. |

Try taking the last glass in another save. Go straight to **Kệ nước**, wait with `*Tôi chờ 10 phút, nếu anh Huy tới đây thì dừng.*` and pick up the glass before advancing one more minute. The pitcher still has water, but Huy needs a glass. If Vy keeps it, no serving is consumed. A call connected before the break can delay it. A call still ringing when someone walks away can go unanswered.

The recent outing question works in direct, in-person dialogue. The speaker needs a known listener, a two-person audience and evidence from the last fifteen simulated minutes. A public sighting can establish passage through the current area. No other person's route, hidden activity, failed attempt or private conversation is passed to the writer. The decision model can choose to respond, ask for clarification, decline or remain quiet. When it responds, the local writer chooses from Vietnamese lines that match the verified evidence.

### Creating a layout

Choose **Tạo thế giới → Địa điểm và đường đi** and select a place. Expand **Chia khu và đặt đồ**. Create the public entrance, then add another area. New areas initially connect to the selected area. Toggle connections to add shortcuts or create separate paths. Every area must be connected to the entrance. Each link takes a minute and works in both directions. A place supports up to twelve areas and twelve objects per area.

Set access to public, employees of that place, people living there, an explicit list, or closed. A closed area takes precedence over assigned stations. Assign residents to their usual area at home or work. When their route is unavailable they stay at the public entrance. The participant enters through the entrance and controls their own movements. The service chooses the shortest accessible path and uses the package order to break ties. Leaving the site includes the walk back to the entrance.

Add glasses, pitcher servings, a named object and an inspection detail. **Chỉ để xem** keeps an object fixed. **Có thể cầm** allows carrying it between areas within that site. Object names must be unique per place. The original layout is retained in the world package. Two saves start with independent inventories. The daily neighborhood preview continues to simulate at site level. Enter a resident save to play inside the layout.

Turn on **Chỗ uống nước giữa ca** for any area employees know as a shared place to get water. Stock it with full glasses and optional pitcher servings. A shift must last long enough for the round trip. Staff choose the nearest point they can reach and check the supply there. A restricted path can rule out a location. This setting defaults to off, so existing worlds keep their table supplies.

### Scope

An area is one shared visual and acoustic space. Links support movement only. Nearby checks apply to speech, handset and speaker playback, conditional arrivals and departures, direct interaction, address selection, shared meals and social visits. People walk between the entrance and their assigned area at home and at work. They can make one trip for water during a long shift. Meals remain a site-level service. Each leg takes one minute. Handling a table item as the participant takes no simulated minutes.

Directly asking a nearby resident for a refill offers one optional physical choice when they can act. The service uses the existing decision request and rechecks the local empty glass, pitcher and speaker before making the change. No writer call is needed for the physical act. A spoken reply alone cannot move an item or consume water. A request by phone or text cannot trigger this local action. The general language interpreter does not create inventory from unrecognized text.

Run `node client/tests/spaces.mjs` to exercise the example, build a new layout through the editor, inspect an item on mobile and try a refill request with the live model. The deterministic service tests cover refusal, silence, unauthorized choices and hidden witnesses.

## After work

Choose **Chơi ngay · Sau giờ tan ca**. Vy starts at the boarding house at 20:00. The first example prepares an invitation for Huy to sit and talk. If he joins, ten minutes pass. The second example prepares an explicit wait until tomorrow evening and another invitation. Other people can make plans while Vy waits. Edit or discard the text before sending. Both examples use the normal action parser. This short example sets Huy's initiative to 62 and uses a two-day, 44-closeness threshold. Ordinary saves use five days and 50.

Open **Quan hệ** and pick Huy. Select **Huy → Vy** to inspect Vy's side. The two closeness scores can differ even when the number of shared days agrees. A pending invitation survives a reload. Accept, decline or leave it unanswered. Neither waiting nor a quoted line can accept a relationship on the participant's behalf. Inspect other residents in the same panel. After midnight, **Thẻ → Thay đổi qua từng ngày** shows the resident's tendencies, work toward a personal goal and up to seven daily entries. **Luồng xử lý → Đời sống và quan hệ** separates changes in the step from the participant's observations.

| Action | Effect |
|---|---|
| `*Tôi rủ anh Huy ngồi chơi một lát.*` | Huy can decline if busy, tired or unwilling. A completed visit counts once that day. |
| `*Tôi ngỏ ý làm bạn với anh Huy.*` | A private offer. Huy makes his own decision. |
| `*Tôi nhận lời làm bạn với anh Huy.*` | Requires a current offer from Huy and a chance to confirm it in person. |
| `*Tôi từ chối lời kết bạn của anh Huy.*` | Closes the offer. Huy will not ask again unprompted. |
| `*Tôi dừng tình bạn với anh Huy.*` | Ends an established in-session friendship. His occupation and address terms remain unchanged. |

To change the thresholds or a resident's starting profile use **Tính cách và quan hệ** before entering a role. A resident can opt out of making new friends. These are save-specific inputs. See [daily development and friendship](simulation.md#daily-development-in-play) for the rules. Run `node client/tests/relationships.mjs` for the live browser walkthrough.

## A private invitation

Open **Chơi ngay · Lời ngỏ** for a short example. At 20:00 Vy and Huy are back at the boarding house. Huy has a pre-existing interest in Vy. The example uses one shared day and 42 closeness for an initial approach. **Soạn lời rủ Huy ngồi chơi** prepares an editable invitation to spend ten minutes together. Send the action and inspect the reply and **Luồng xử lý**. Answer, wait, leave or change the subject. Time passes only through commands.

The offer expires after 30 simulated minutes or at 23:59, whichever is earlier. The other person may withdraw it after pressure. Typing a line in quotes leaves the decision open. Use the explicit action or the corresponding button to answer.

| Action | Consequence |
|---|---|
| `*Tôi ngỏ lời hẹn hò với Huy.*` | A private proposal in person. Huy chooses independently. |
| `*Tôi nhận lời hẹn hò với Huy.*` | Requires Huy's active invitation and renewed availability. |
| `*Tôi từ chối hẹn hò với Huy.*` | Ends the invitation and prevents automatic repetition. |
| `*Tôi chờ Huy trả lời chuyện hẹn hò.*` | If a writer outage interrupted Huy's answer to Vy, **Thử lại** checks his current circumstances. The original invitation and deadline stay in place. |
| `*Tôi rút lại lời ngỏ hẹn hò với Huy.*` | Only the sender may withdraw a pending invitation. An answered or expired one cannot be retried. |
| `*Tôi xin phép nắm tay Huy.*` | A question about this moment, which Huy can decline. |
| `*Tôi nắm tay Huy.*` | Requires his current answer, the same room and an available hand. Both cards update. |
| `*Tôi buông tay.*` or `"Anh buông tay em ra đi!"` | Ends the contact. A clear request heard by the partner stops it immediately. |
| `*Tôi chia tay với Huy.*` | Ends the relationship and cancels any outstanding permission. Other roles remain. |

Under **Thao tác** choose a nearby listener and **Hỏi nắm tay** while dating. An affirmative reply starts a single two-minute window for that pair, action and place. A second button executes the gesture. The window includes the duration of the gesture. Either person may stop earlier. Compare the partner's **Ký ức** with a bystander's. A nearby observer may see joined hands and release without hearing the private question or response.

Use **Cảm tình và hẹn hò** in role setup to define an autonomous person's interest, approach and boundary for a particular contact. The reverse direction stays independent. The editor omits family pairs and the participant as interest owner. Without an authored signal attraction remains unknown. Ordinary saves use at least four shared days, attraction 55, closeness 50, trust 55 and friction at most 8 for consideration. The owner can adjust these values. Introductory offers during visits and the next decisions use local rules. The local writer selects an approved complete line for a private proposal, acceptance, refusal or answer about hand-holding addressed to the participant. A failed line cannot grant a relationship or contact. Background exchanges use attributed meanings. See [affection and intimacy](simulation.md#affection-and-intimacy).

Run `node client/tests/courtship.mjs` with the live service. The browser case uses fresh sessions, scripted participant actions, real local inference and both desktop and mobile viewports.

## Calling across the neighborhood

In **Hẻm Bông Giấy**, select Vy at **Quán cơm** and enter at 11:40. In the composer choose **Gọi điện**, **Mai**, then **Gọi**. The same actions work by typing. There is no real phone or microphone access.

| Input | Observation |
|---|---|
| `*Tôi gọi cho chị Mai.* "Chị Mai ơi, trưa nay mấy giờ chị vô ca?"` | A single dial takes a minute. If Mai answers and chooses to reply about her shift, today’s schedule supplies noon. Huy can hear Vy. Cô Sáu can hear Mai at the boarding house. |
| `*Tôi bật loa ngoài.* "Chị nghe rõ tiếng em không?"` | A reply can also reach Huy. He hears a voice over the speaker without a verified name. Compare **Luồng xử lý** and each resident's **Ký ức**. |
| `*Tôi tắt loa ngoài.* *Tôi chờ 10 phút.* "Để em hỏi thêm."` | At 11:48 Mai leaves for work. The line ends. The unsaid sentence remains pending and cannot accidentally reach the room. |
| `*Tôi cúp máy.* "Anh Huy ơi, anh nghe gì vậy?"` | On a connected line this explicitly hangs up before speaking to Huy in the room. |

For a missed call, start as Vy at **Chợ đầu hẻm** at 11:49. Enter `*Tôi gọi cho chị Mai.* “Chị có ghé chợ không?”` while Mai is walking. No quoted words go through. Wait 15 minutes. At noon Mai can see the earlier call, consider returning it and ring Vy. **Bắt máy** or **Từ chối** is a separate choice. Reloading and inspecting the trace leave the remaining ring time unchanged. The next unspoken quote after a failed dial or an interrupted call stays private. The most recent such quote for that contact appears when they reconnect. **Nói câu này** speaks it once. **Bỏ câu này** dismisses it. Neither connecting nor reading the note transmits it or resumes the rest of the plan.

The service uses a one-to-one simulated line with a handset by default. It uses the existing remote address form. The microphone carries only the two participants' own utterances. Each nearby listener gets their side of the conversation. A reply heard through the speaker carries no contact ID, remote location or address book information. A contact could still be mentioned in audible words. Someone physically beside both participants hears each line once. The service filters private recall before ranking when other people may hear the reply. The speaker never gets the remote room's occupant list. A projected voice can later be discussed as an unidentified source.

The current limits are two simulated minutes of ringing, fifteen connected minutes, and a cutoff at 23:59. A shift change, sleep, loss of availability or a decision to withdraw can end a call earlier. A missed caller with an established close tie may receive one return call after the other person checks their phone. The scheduler rechecks every five minutes for up to one hour on the same day. It coalesces missed attempts and skips a callback when the pair is already together. The original attempt and the time of noticing it remain separate. This rule never answers for the participant. A call has priority over reading messages on that device. Automated callbacks require an actual missed call.

Direct questions about the addressee's own shift today use the active schedule, including days off. An affirmative response selects a complete checked line for that time. Silence, refusal and clarification stay available. Questions about another person, future plans and arbitrary past attendance remain outside this narrow check. Other call dialogue uses the same decision and writing path as an in-person exchange.

## A practical check

Try **Hẻm Bông Giấy**, Vy, **Quán cơm**, 12:05. Optional glasses start at zero. Set one at the shop to try handling a physical object.

| Input | Observable effect |
|---|---|
| `"Chị Mai ơi, chiều nay chị có ghé chợ không?"` | Nearby people hear the question. The vocative addresses Mai. |
| `*Tôi soạn nháp cho chị Mai.* "Em gửi chậu cây ở sạp 37."` | A private draft persists across reload. Mai cannot read it yet. |
| `*Tôi gửi bản nháp.*` | Delivery is private. Compare Mai's and Huy's records in **Ký ức**. |
| `*Tôi cầm ly nước trên bàn lên uống.* *Tôi đặt ly xuống.*` | A real glass is required. With no glass, the attempt stops before the second action. |
| `*Tôi mời chị Mai ăn cơm.*` | An accepted meal uses a portion and cash and changes the recipient's trust and closeness. A refusal costs nothing. |
| `*Tôi đi đến Chợ đầu hẻm.*` | Nine minutes pass. Conversations now use the new audience. |
| `*Tôi nhắn cho chị Mai.* "Em gửi cây ở sạp số mấy vậy chị?"` | The speaker can recall the earlier exchange across places. A local listener has no access. |
| `*Tôi chờ 24 giờ.*` | The same branch crosses midnight. Reload or use **Chơi tiếp** to reopen the save. |

For a conditional pause, start at the shop at 14:58 on the first day as Vy. Submit `*Tôi chờ 20 phút, nếu anh Huy rời đi thì dừng.* "Anh về hả?"`. The departure at 15:00 stops the wait only if observed. The text after it remains unexecuted.

## A past that belongs to one person

Choose **Ký ức trước ngày đầu** during role selection. Set the owner to Mai and the contact to Vy. Add an episode from 101 days ago and leave it private.

> Hồi đi học hai chị em lấy tấm bảng thực đơn của quán cơm che đầu chạy về trong cơn mưa rào.

As Vy, address Mai at the shop. Ask `"Chị Mai ơi, chị có nhớ bữa hai chị em mình mắc mưa không?"` in the room. The private episode cannot be retrieved there. Switch to **Nói nhỏ** and ask `"Hồi còn mặc đồng phục, tụi mình quên mang dù. Chị nhớ hai đứa lấy cái gì đội cho khỏi ướt tóc không?"`. Look at **Luồng xử lý** to see the selected episode, scope and timings. **Ký ức** lets the owner inspect each resident's starting memories and recent observations separately.

Each authored episode has a single observer and a contact. The other person can have a different account. **Cả khi nói trước mọi người** permits recall in a room when addressing that contact. A private episode requires a whisper, a direct message or a handset reply with no bystander in earshot of the speaker. Private boundaries entered under **Bối cảnh và giọng nói** inform that resident's decision alone. Creator notes remain inspector-only.

Try `*Tôi thong thả đứng lên rồi quay mặt về phía anh Huy.* "Anh có hay làm đồ gỗ không?"`. The server validates each step against the current cast. If Huy has left the shop the first step still holds. A successful turn updates Vy's posture and gaze, addresses Huy and projects the spoken words to nearby listeners.

## Execution boundaries

An explicit request to pause replies in a direct message, such as `"Chị đừng nhắn lại nữa, để em bình tĩnh lại nha."`, closes that turn after the decision stage. No personal history is retrieved for the request. A later message is a new occasion to respond. A question about silence or a request to keep talking does not close the turn.

- The server binds one participant per save. It removes that resident from autonomous scheduling, lunch choices and automatic report or coverage scenarios involving them. The remaining residents use the neighborhood event queue. A normal spoken exchange or sent message uses one simulated minute. Travel, work, eating, rest and explicit waits use their stated durations. Inspection, drafts, inference and offline time leave the clock alone.
- The planner interprets quoted speech and a finite action grammar. Use the channel and recipient selectors when names are ambiguous. **Thao tác** provides common actions. Plain text and unsupported physical actions pause. The requested text and plan stay in the command record. Committed effects survive a blocked tail.
- A recognized [group invitation](#group-questions) opens a short sequence of turns. Other steps give the floor to at most one speaker. A wait of at least ten minutes can trigger an opening once per simulated hour. The potential listener may be another resident. The local model can answer freely, decline or yield. No hidden reasoning, drafts, owner notes, or unobserved messages enter the writer. A public statement can be mistaken and cannot create a place, debt, new relationship or action.
- A resident can read a message while the clock is advancing. Each reader keeps one pending decision about the latest message in their thread across saves and day changes. A new send can prompt its recipient immediately. Waiting, resting, sleeping, travel, work or a meal can give the oldest available thread the floor. An interrupted wait leaves the thread pending. Preparing a draft never prompts a response.
- PostgreSQL records each observation per viewer. Retrieval restricts the audience and channel before ranking. The decision stage matches meaning within a shortlist from up to 100 eligible observations and the resident's relevant starting memories. A shortlist can miss an older event or a complex paraphrase. The inspection panel shows the latest 180 observations per resident.
- **Luồng xử lý** shows the last command's committed steps, speaker selection, address, audience, model result, token usage when reported and elapsed time. A malformed answer gets one more local attempt. A service failure publishes no reply. A submitted command ID is safe to replay. After a service restart interrupted work stays paused.
- The default route is the local owner endpoint. A decision selects a move, a response to the speaker's conduct and an optional memory. Deliberate silence skips the writer. On an open floor a second eligible person can independently decide if the first yields. The service caps changes in closeness and friction once per type of experience per simulated day. The affected resident's immediate disposition expires separately. Words alone grant no consent, attraction, debt or access.
- The local action interpreter runs only for supported but unfamiliar phrasing. It chooses from grounded, per-fragment options before any effects. Explicit commands and unmarked text bypass this call. Address and format checks cannot verify every free-form claim. The separate counter scene covers second-by-second interruption, partial audibility, noise and battery loss. Session access depends on the original browser cookie.

Run `node client/tests/play.mjs` and `node client/tests/cognition.mjs` against the running local API and model. The browser checks use fresh cookies and fictional data. Run `tests/test_play.py` against the isolated test database for deterministic checks including revocation, blocked actions, privacy and service failures.

## Open actions, memory, psychology and adult intimacy (M7–M11)

- **Creator rules and affordances (M7)**: Places support `privacy` (`public` / `semi_private` / `private`) and `lockable` doors (`*Tôi khóa cửa.*` / `*Tôi mở khóa cửa.*`). Objects support `initial_state`, `charges`, `readable_text`, `wearable`, and data-only `Affordance`s. Packages accept priority-resolved `AccessRule`s and `NormRule`s (`server/life/rules.py`). Free-form `*...*` actions are grounded via `server/play/grounding.py` into `ActionRegistry`, stripping trailing third-party assertions so the participant never controls another resident.
- **Long-horizon knowledge and rumors (M8)**: Migration `0010_knowledge_and_rules` adds viewer-partitioned `play_episodes` and `play_beliefs`. `server/play/knowledge.py` records high-signal episodes and consolidates beliefs (loans, stances, rumor origin counts, held secrets). `server/play/rumors.py` relays non-secret claims with origin deduplication. `server/context_compiler.py` aligns prompt keys for KV-cache reuse and enforces token budgets (`480` decision / `900` writer / `1200` logic).
- **Psychology and `life_v4` scaling (M9)**: `Temperament` adds `discretion`; `PlayerCard` exposes `stress` and `social`; `PlayStart` supports `goals` and `secrets`. `evaluate_secret_guard()` withholds `secret.summary` from uninformed audiences and writer packets. Engine `life_v4` supports early/night `extended_shift` schedules, up to `64` residents / `24` places, and `90`-day runs while preserving `life_v1`–`life_v3` determinism.
- **Adult intimacy and consent (M10)**: `Package.intimacy_mode` (`general` / `romantic_fade` / `adult_explicit`) combines with session 18+ verification (`GET /api/sessions/age-gate`, `POST /api/sessions/verify-age`) and per-save mode toggling (`POST /api/play/{sid}/intimacy-mode`). `server/play/intimacy.py` enforces adults-only, non-family, privacy/lock checks, step-by-step consent (`close_touch` → `embrace_kiss` → `intimate_touch` → `explicit_intimacy` → `afterglow`), `adult_private` routing, and instant withdrawal (`*Tôi dừng lại.*` or spoken stop cues).
- **Fact-anchored Vietnamese and reference worlds (M11)**: `server/play/validator.py` validates freely composed Vietnamese lines for dialect consistency, directional address, required digits, refusal polarity, and intimacy-stage boundaries. `GET /api/worlds/templates` appends **Hẻm Bông Giấy Mở Rộng** (30), **Xưởng May & Khu Tập Thể** (28), and **Khu Trọ Đa Ngành** (48).

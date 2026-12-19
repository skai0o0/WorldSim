# Neighborhood previews

[Open WorldSim](http://127.0.0.1:8781/#worlds) · [Scene](scene.md) · [Protocol](alpha-protocol.md) · [Trial results](alpha-results.md)

The preview is an owner-only, explicitly started branch. All residents are autonomous here. A preview has no participant role. Vy in a paused counter session is never assigned to the preview engine. Regular model chat and the live [counter](scene.md) keep their own IDs and clocks.

## Play a week

1. Open **Khu phố** and choose **Hẻm Bông Giấy**. Select **Tạo thế giới**. The branch starts at midnight in Ho Chi Minh City. Select seven days and click **Chạy thêm**. The world pauses at the next boundary.
2. Select **Ngày 1**. Drag the clock to 08:55. Vy is walking from her room. At 09:00 she is at work and sees Mai on the shift board. Check the map, clothes and current activity together.
3. Compare 12:01, 12:05 and 12:16. Huy first hears an alert without text. After opening the request he can consider the change. If the manager confirms it and Vy reads the update, her previous belief remains attached to the new one. The board contains the shift, never the reason. See **Ngữ cảnh của Vy**. The diary is a creator trace and may show more than the selected resident knows.
4. Check 12:40 for meal purchases and sharing. Open a row to see the participants, choices, evidence and accepted changes. **Tất cả sự kiện** also shows routine activity. At 21:00 each resident chooses a personal pursuit or rest based on resources and fatigue.
5. Select day two. Huy only covers the shift if he agreed, the manager approved and the shift is available. A manager present at checkout can learn that he stayed. The manager's trust can change for this reason. Mai has no independent proof of Huy's discretion.
6. Open **Phát lại** with the checkpoint after day three. Five hashes cover that snapshot and four further daily checkpoints. The result should match the corresponding suffix of a full replay. Moving the time slider reads an earlier instant. A new run always extends the latest day.

Watch for **Nhớ lần được chia cơm**. With seed 17, Mai remembers receiving a portion from Huy on day four when she offers to share on day five. With seed 2, Huy offers to Mai first on day three. The memory regression removes just his recollection of receiving food and observes a different first recipient, Vy. The observer receiving an offer gets no private reason. Branches created with `life_v1` keep the original ordering. `life_v2` retains the memory rule. New branches use `life_v3` with optional gate and address settings. Omitting both preserves the original template hashes.

## Speak at a saved minute

1. In **Hẻm Bông Giấy**, run one day. Open **Trò chuyện với cư dân** and choose **Đến 12:16**. Select Vy and Huy, then **Bắt đầu trò chuyện**. Both residents must be awake at the same place, with an address form in each direction. Other awake residents at the site can hear. The independent creator exercise omits this feature.
2. Try `"Ngày mai ai trực vậy?" *Tôi đợi 3 giây.*` and then `"Sao biết vậy?" *Tôi đợi 3 giây.*`. The first question uses Huy's own view of the board. The second asks how he knows. A suggestion only fills the composer. Sending the proposed wait advances the branch.
3. Open **Luồng dữ liệu**. Select Mai, who is in the shop, and then cô Sáu, who is elsewhere. The hearing view uses only spoken events. The separate owner trace contains the input, ordered plan, selection, clock, model packet, validation result and any unexecuted tail.
4. Go back to **Các cuộc trò chuyện** to choose a different minute. Later runs never revise an existing conversation. Use the list to reopen one.

### When someone enters mid-conversation

Start a separate conversation as Vy with Huy at 11:59 on day one. Use these commands in order.

| Input | What happens in the branch |
|---|---|
| `*Tôi đợi 58 giây.* "Ngày mai ai trực vậy?"` | Vy speaks at 11:59:58. Mai has yet to arrive. |
| **Đợi 1 phút** | Mai enters at noon, just as Huy answers using the roster he saw that morning. Under **Luồng dữ liệu**, select Mai. She only heard his answer. The clock now reads 12:00:58. |
| `*Tôi đợi 15 phút.* *Tôi đợi 1 giây.* "Ngày mai ai trực vậy?" *Tôi đợi 3 giây.*` | Vy asks at 12:15:59. Huy sees the revised board at 12:16:00. At 12:16:01 he uses the new information. The wait ends at 12:16:02. |
| `*Đợi 59 giây.* "Sao biết vậy?" *Đợi 1 giây.* *Đợi 1 giây.*` | The question arrives exactly 60 seconds after his previous answer. Huy can still refer to its source at 12:17:03. |

Open **Trạng thái** to inspect each present speaker's activity, outfit, posture, gaze, hands, expression and condition at the branch clock. The autonomous preview has a separate clock. Each recorded speech has its own audience, even after a resident leaves.

### Decide about a shift

In **Hẻm Bông Giấy**, run day one. Under **Trò chuyện với cư dân**, choose **Trước khi đọc tin · 12:00**. Play Huy and speak with Vy. Send `*Đợi 20 phút.* "Ngày mai ai trực vậy?" *Đợi 3 giây.*`. Mai has sent the request at the selected minute. Vy can hear speech in the room. She cannot read Huy's phone.

| Branch time | What happens |
|---|---|
| 12:01 | Huy hears his phone. The signal has no sender, text or preview. |
| 12:05 | The wait pauses. Choose **Nhắc sau 5 phút**, then **Làm tiếp**. The reminder consumes no time until you continue. **Để nguyên chưa đọc** leaves the message unopened for this conversation. |
| 12:10 | Choose **Đọc tin**. Huy sees Mai's reason. Mai receives no read receipt. Choose **Nhắn nhận ca** and **Làm tiếp**. A conflicting shift removes this option. Silence and a negative reply are separate choices. |
| 12:11 to 12:18 | The reply leaves at 12:11. Mai hears the signal at 12:12 and opens it at 12:16. In this example she submits the proposal. The on-duty manager confirms it at 12:18. Only names and the shift reach the manager. |
| 12:20:02 | Vy still answers from her earlier observation. The board has changed but she has yet to check it. |
| 12:21 | Vy sees Huy on the board. After the first reply, send `*Đợi 1 phút.* "Ngày mai ai trực vậy?" *Đợi 3 giây.*`. Her answer now reflects the new name. |

Under **Luồng dữ liệu**, compare the records for Huy, Vy and chị Lan. The owner can inspect each resident separately. `GET /api/encounters/{id}/shifts/{person}` returns that person's branch receipts after the selected minute. A private reason belongs only to the sender and the recipient who opened the request. A board rule may prevent a coworker from seeing the correction. A later lunch choice uses the same branch history.

Try two other roles on **separate branches** of the original day. As Mai with Vy at 12:06, wait 15 minutes. Opening the reply leaves the decision to submit it to management with you. As chị Lan with Huy at 12:12, wait five minutes. The review can be refused. Neither withholding nor refusing changes the schedule. To decide whether to send the initial request, use a package where the worker is already in the room before noon.

These are [scheduled shift decisions](../server/encounters/shifts.py) for the creator's exchange. The engine records meaning and directional address forms. It invents no private dialogue. Selecting a resident never rewrites the original day. The conversation stays anchored to that day. The same participant can [continue into tomorrow](#follow-the-next-shift) after closing the conversation.

### Follow the next shift

Finish the delayed shift example above. In Huy's conversation, expand **Tiếp tục sinh hoạt cùng nhân vật** and choose **Khép lại trò chuyện và đi tiếp**. This closes the room for speech. **Xem lại lời thoại** reopens the record for inspection. The speaker, roles and decisions stay on the same private branch. The original preview retains its own schedule.

Each selection authorizes the queue to run until the next decision or 21:00 the following day. Closing the tab or inspecting a record uses zero simulated time. The option appears from noon on days 1 through 29, after resolving outstanding replies, choices and unfinished instructions. A conversation already stopped by a departure can continue into the schedule. A draft must be cleared or sent first.

| When | Try this | Check |
|---|---|---|
| Day 1, 12:40 | Buy lunch and offer to share | One portion costs 25,000 đồng. Earlier orders remain settled. |
| 15:00 to 22:30 | Go home, rest and sleep | Huy receives the first day's pay once. His balance is 195,000 đồng. |
| Day 2, 11:48 | Reload, then choose **Đi làm** | Mai's shift starts at noon. Huy needs 12 minutes to walk to the shop. Approval alone does not start the shift. |
| 12:40 | Buy lunch and offer to share | Huy is covering the shift. A meal takes 15 minutes. |
| 19:00 | Check the receipt and choose **Về nhà** | The day records 405 minutes of work, a completed commitment and 135,000 đồng in wages. The balance is 305,000 đồng. |
| 21:00 | Choose an evening activity | The queue stops. Compare the records for Huy, Vy and chị Lan under **Luồng dữ liệu**. |

For the other outcome, start at 12:19 on day one as Huy with Vy. Continue with the same lunch and evening choices. At the next departure choose **Ở nhà**. The lunch decision at home still happens. The commitment remains open until the end of the assigned shift. There is no substitute pay. An on-duty manager checking the workplace can observe that Huy is missing at the start. That check reveals neither his location nor his reason.

A delayed opening is discovered only on arrival. At a locked gate the participant can wait or walk back. A later opening reduces worked minutes. A completed shift still pays the fixed wage. Earlier messages left unread stay private. The bounded schedule handles work, meals, appointments, personal time and the existing shift exchange. The original room remains archived. The schedule ends the following evening and supports one substitute.

### Talk during a scheduled pause

Follow Huy to the shop on day two. Before buying lunch at 12:40, open **Trò chuyện tại đây**. Choose a listener and check the address terms in both directions. The panel also names anyone else who can hear. A suggestion fills the draft. Only **Gửi lời** delivers it.

| Address | Try this | Evidence available at this instant |
|---|---|---|
| Vy | `“Bữa nay ai trực vậy?” *Đợi 3 giây.*` | Vy read yesterday's board. Its last entry visible to her supports a roster answer. |
| Vy | `“Đầu ca em có thấy anh hông?” *Đợi 3 giây.*` | Reading the roster alone cannot establish who showed up. Vy stays silent here. |
| Chị Lan | `“Đầu ca chị có thấy em hông?”` | Reload and choose **Đợi 3 giây**. Chị Lan checked the post at noon. Her answer can refer to that check. |
| Vy, after chị Lan answers | `“Đầu ca em có thấy anh hông?” *Đợi 3 giây.*` then `“Sao biết vậy?” *Đợi 3 giây.*` | Vy can now say what she heard from chị Lan. In **Nhật ký quản trò · Lời thoại**, compare the time of the speech with the time of the original check. |
| Chị Lan, at 19:00 | `“Cuối ca chị có thấy em hông?” *Đợi 3 giây.*` | Her end-of-shift observation is now available. Vy has left. Inspect each person's **Lời … nghe được** under **Luồng dữ liệu**. |

Only awake residents in the same room with address terms for both directions can be selected. The selected person can answer or stay silent. An outstanding reply keeps that listener and the current decision in place. Wait for it or speak again to interrupt it. A failure to reach the writer is shown separately. The original decision still needs an explicit choice.

An audible answer about the start or end of the shift can support one level of attribution during that minute. Each bystander keeps the speaker, the time of the remark and whether the speaker reported seeing the participant. “Chưa thấy” leaves attendance open. Only people who heard the answer may be present when it is repeated. A personal observation takes priority. A participant quoting a coworker cannot create a statement by that coworker. The transcript remains inspectable after the minute ends.

This conversation fits inside the current decision minute. A reply takes two simulated seconds, so the last new question can start at second 57. Waiting past second 59 stops before that wait. Previous words remain delivered. A decision made afterwards keeps the elapsed seconds for actions in the same minute. The next minute starts at zero seconds. There is no chat while walking, waiting outside a locked gate or at the final cutoff.

### Choose at lunch

Start on day one in **Hẻm Bông Giấy**. Choose **Trò chuyện với cư dân**, **Trước bữa trưa · 12:39**, Vy and Huy. Enter `*Đợi 2 phút.* "Đang làm gì vậy?" *Đợi 3 giây.*`.

1. At 12:40 the wait pauses with 60 seconds left. Only the participant's money and the price are shown in the order prompt. The unfinished question has no audience.
2. Choose **Mua một phần** or **Không mua**. The creator's seed sets the order of service. Available stock and cash are checked when the order is served. In this example Vy reaches the counter after the last portion is gone. Her 85,000 đồng remains intact.
3. A resident who bought a portion may offer to share. If Huy offers, choose **Nhận phần cơm** or **Từ chối**. A purchase or an accepted offer includes a 15-minute meal, followed by a return to the previous activity. Time still advances only on explicit instructions. Selecting Huy as the participant instead lets you choose whom to offer a portion to when an opportunity arises. The other resident may decline.
4. Review the remaining steps. **Làm tiếp** consumes only the unspent wait and the following instructions. Vy asks at 12:41:00. **Bỏ phần còn lại** clears those steps at 12:40 without speaking. Reloading keeps the same choice open. Neither option reverses an earlier payment or response.
5. Open **Luồng dữ liệu** and select a resident. The meal view shows that resident's own purchase, offer or response records. A private inability to buy stays with the diner. The speech view contains only audible words. Buttons represent actions and never produce invented dialogue.

The [branch policy](../server/encounters/decisions.py) uses the same queue, portions, hunger, work shifts and relationship rules as the [autonomous day](../server/life/engine.py). Each choice binds to the server's current question, participant, counterpart and revision. Only a single marked action can answer it. A quoted answer, an extra command or a choice from another revision cannot settle the meal. Explicit choices and committed effects stay in the branch. The server checks the original journal prefix and the stored outcomes when reconstructing the queue through a later requested minute. A changed allocation can affect another resident's activity and the next wording packet. The preview's journal stays intact.

The order prompt is available only when an eligible participant crosses the start of lunch during a wait. Starting at 12:40 or later loads an already settled minute. Branches that stopped in earlier versions retain their recorded stop.

### Branch and delivery rules

The [API](../server/encounters/api.py) accepts an explicit world revision, day, minute, state hash, actor, listener and request ID at `POST /api/worlds/{id}/encounters`. It restores only through that minute, checks the hash and freezes an encounter outside the autonomous journal. The browser stores the active branch ID. PostgreSQL owns the role, room, participants, address terms, clock, pending reply and ordered turns. The parent's controls always operate on the preview, even when a conversation from an earlier minute is open.

Each new `POST /api/encounters/{id}/turns` includes the last seen revision, a fresh command ID and raw text. A retry uses the original ID and payload. A second simultaneous command cannot reserve a running branch. A committed prefix survives a blocked action or restart. A restart marks a running turn interrupted and leaves any outstanding reply pending for an explicit wait. Reading or reopening a conversation never generates speech.

| Step | Behavior |
|---|---|
| Plan | Parse up to 24 quoted speech and marked wait steps. Bare text, unsupported actions and a conflicting call such as “Chị Mai ơi” when addressing Huy stop before delivery. The picker binds the listener. Free-form recipient inference is limited. |
| Speak | Deliver the exact words at the current second. Only the selected listener can respond. Other awake residents in this room can hear the exchange. `GET /api/encounters/{id}/observations/{person}` omits the plan and model trace. |
| Decide | Consider availability, trust and friction, requests for space, private topics and the current question. Supported topics include greetings, thanks, activity, condition, a late opening, today's or tomorrow's duty, attendance and the source of the preceding report. An unknown topic can produce silence. |
| Check evidence | A reported delay supports hearsay only. A roster answer needs the listener's own board observation for the requested day. Firsthand attendance answers require a personal check at the requested point in the shift. During a scheduled pause a bystander can attribute a statement to the witness who spoke. Both work topics require a board policy allowing everyone in earshot. The contextual form is resolved for this pair in this room. |
| Wait | A proposed reply is due two simulated seconds after the cue. Further speech before that point cancels the pending reply. A wait can last up to 60 minutes. The server replays relevant journal changes through the requested time. Changes at the exact reply second take precedence. |
| Publish | Use the local writer for a choice between complete approved lines. Check membership again after generation. A completed invalid draft can use a checked alternative. A service error produces no line. Recheck the session, branch and pending step before committing. |

The [timeline](../server/encounters/timeline.py) checks the saved day and the starting state before projecting across a minute boundary. The writer receives the listener's information at the instant of speech. A new arrival can change which address form applies or make a planned disclosure inappropriate. The service then withholds an unsafe reply without calling the model. The source of an earlier report stays linked for up to 60 seconds. A timely follow-up retains its link across split waits unless the evidence or room invalidates it.

The branch pauses for supported shift and lunch choices. It ends when the listener leaves, before an unsupported participant action or at the end of the saved day. The trace retains the unfinished wait and remaining steps. For example, start at 14:59 as Vy with Huy, then enter `*Đợi 58 giây.* "Chào anh." *Đợi 1 phút.*`. Huy leaves at 15:00 before he can answer. The last 58 seconds remain unspent. A stopped conversation can be inspected and a fresh one started at a chosen point. A conversation cannot change the parent journal. Only the chosen listener responds verbally here. For calls, free-text private messages, movement, conditions and independent bids from several residents, use the [counter scene](scene.md).

## One late opening

1. Start a new **Hẻm Bông Giấy** or fork it. Expand **Mở cửa trễ** and select **Đặt giờ mở cửa trễ**. Choose **Quán cơm**, day one, 08:16 and **Nhắc tên người đã thấy**. Run one day.
2. Check 07:59 and 08:01. Huy and chị Lan learn of the lock only on arrival at 08:00. They stay outside in street clothes. At 08:16 they enter, change and can consult the board. Waiting reduces worked minutes. A completed shift still pays the fixed daily wage.
3. At 09:01 Vy hears about the delay from Huy. At 12:01 select Mai. She has two reports, one from Vy and one from Huy. Both identify Huy as the original witness. Check the source count and **Ký ức gần đây**. Mai never gets chị Lan's observation.
4. Fork with **Không nhắc tên khi kể lại**. Vy's report now has an unknown origin for Mai. It cannot confirm Huy's account independently. **Giữ riêng** leaves only the witnesses informed.

The [access rule](../server/life/access.py) applies at one workplace on one day, with opening between 08:01 and 09:00. An earlier coworker can quietly tell a later arrival if both are on duty, the speaker has a directional bond and trust exceeds friction. Each listener gets at most three reports, each with at most one retelling. A summary uses that resident's retained observations from the current day. Reports create no new witness, trust increase or disclosure to another person.

### Address by setting

Under **Quan hệ và xưng hô**, select a direction and expand **Theo hoàn cảnh**. The default applies unless that speaker has a matching override. Private messages use the message setting. In a shared room, other awake people present select the company setting. At the speaker's home with only the pair awake, the home setting can apply. The reverse direction stays independent. Try “em / chị Mai” from Vy to Mai in company and inspect Mai's receipt at 12:01. Unused alternatives never enter that receipt. The preview records meanings and terms for reports, private messages and addressed meal offers. It does not reconstruct exact sentences.

## Build a setting from scratch

1. Select **Tạo mới** if a world is open. Choose **Tự thiết kế**. The two required places and two adult profiles start without names. Pick the opening date and give the new setting a name.
2. Name each place in **Địa điểm và đường đi**. Set walking minutes and available meals. Add places as needed. For an example, use a boarding house, a print shop and a manager's home.
3. Select each profile in **Cư dân và lịch làm** and fill in the name, home, workplace, job, hours, day off and personal goal. Check age, starting cash, pay, clothes and manager status. Each home must differ from the workplace. Staff can start from 08:00 to 16:00 and finish from 10:00 to 20:00. A shift lasts at least two hours.
4. In **Quan hệ và xưng hô** pick two people. Add each direction separately. Hạnh might use “em / anh” with Tâm while Tâm uses “anh / em”. No reverse relationship is inferred. Removing a referenced person or place requires editing the links first. A newly added entity gets a new ID even when a name is reused.
5. In **Đổi ca và quyền xem bảng** add an optional request with three distinct coworkers and a private reason. Set board rules by site. Higher priority wins. The day of the request's proposed shift and board visibility appear near the top of the form. Leave shifts unchanged by omitting the request.
6. Use **Lời kể về khoản vay** for a reported promise. A separate prior message can have a different amount, sender or recipient. Editing the report never rewrites an existing message.
7. Create the world and run it. Under **Phiên bản và lịch sử chạy**, choose **Tải bối cảnh**. The file includes private initial conditions and adult profiles. It excludes sessions, event history and chat. To recreate the starting point, choose **Tạo mới** → **Sửa JSON**, paste the file and create a separate world. Compare the package version, engine and replay hashes over the same days.

## Compare a rule

Choose **Tách nhánh**, set **Bảng ca** to **Chỉ quản lý** and keep the same seed. Save and run the first day. Select Vy. Her view now compares the board information from both branches. A branch uses its own immutable package from day one. Its parent ID and observed parent revision document the intervention. A comparison is available through that revision. No active world is retroactively edited.

For another setting, create **Gánh hát ven sông**. Change the room names, minutes to the junction, individual occupations, goals, shifts or opening date. Keep the IDs stable. Run two days to see how a rehearsal request works with a manager-only board. **Xóm Chợ Cũ** has 24 adults, eight locations and overlapping household, work, family and friend links. Select 30 days for the full run.

Use **Sửa JSON** to change the entire package, including people, relationships and exchange participants. Discarding JSON edits returns to the last form values. Unknown fields, unrecognized references, conflicting board priorities, underage profiles, invalid work hours and zero travel durations are rejected. The highest priority at a site wins. The compiler only allows projection of roster fields on a confirmed swap. Packages cannot create executable actions, triggers, cycles or additional fields on the board. Missing board rules mean closed. An invalid package creates no world.

## Deferred history

In the alley preview Vy reports a prior loan promise privately to Mai. The sender sees dispatch. The recipient must open it to learn the content. The creator can inspect the report without changing what they know.

The initial **Tin nhắn từ hôm trước** setting leaves the past open. Try one branch with an earlier message expressing consideration and one with an explicit undertaking. The archive is an initial condition, separate from today's report. The check matches author, recipient, date scope and amount. Only an exact unconditional promise supports those terms. Neither a promise nor a claim proves payment or default. No money changes hands for the claim. A new package is required to change the starting archive.

## Execution and storage

- [Definitions](../server/life/package.py) describe a dated package of 2 to 32 adults, 2 to 12 places, direct relationships and a finite set of optional starting conditions. Times are minutes since midnight. Monday is day off 0. Travel via the common junction takes the sum of the two place durations. The branch has a 30-day cap. The SHA-256 package digest, engine version and seed are stored alongside the parent reference.
- [Daily execution](../server/life/engine.py) processes scheduled callbacks in minute, phase and stable actor order. Each profile has a weekly day off. A substitute takes the actual start and end of the original duty. Wages require attendance. Meal attempts use the same pre-allocation snapshot, then settle by a deterministic hash of seed, date index, place and actor. Stock and price are rechecked. Sharing requires both parties and one actual portion.
- [Social rules](../server/life/social.py) retain attributed meanings for routine offscreen messages and speech. The simulation never invents a quote for them. A visible notification has no preview. No read receipt is returned. Episode memory holds up to fourteen receipts within a five-day window. Outstanding terms, current roster beliefs with their prior source, and evidence for relationship changes survive routine memory turnover. Only the actor's own records feed their [personal packet](../server/life/state.py).
- [Persistence](../server/life/api.py) uses PostgreSQL migration `0004_life`. The session cookie from `GET /api/profiles` binds every branch. `GET /api/worlds/templates` lists the starter packages. `POST /api/worlds` accepts an idempotent UUID, package and optional parent plus revision. `GET /api/worlds` lists owned branches.
- `POST /api/worlds/{id}/runs` accepts a UUID, expected revision and day count. The server holds the branch row lock during local execution. One transaction records the command, ordered daily changes, personal observations, snapshots, hashes and final revision. A failed run rolls back as a unit. A retry under the same key returns the original receipt. An altered retry or stale revision fails. No model call occurs under the lock.
- `GET /api/worlds/{id}?day=1&minute=736` reconstructs the selected instant. The API projects only the elapsed portion of the day. Cards omit private memories. Owner diagnostics, including starting data and hidden observations, stay separate from `GET /api/worlds/{id}/packets/{actor}` with the same time parameters.
- `GET /api/worlds/{id}/replay?start=3` verifies the starting snapshot, ordered journal digests, every subsequent snapshot and the final revision. The reducer consumes stored effects and never consults a model. Checksums detect mismatches in storage. They are not authentication against a privileged database writer.

## Limits

This engine supports a single proposed exchange and a single historical loan report per package. Meals, daily needs and personal work recur. Travel uses one junction. The preview operates at minute resolution and contains simplified routines. It does not produce a free-form month of dialogue. In-person roleplay with checked model wording remains available at the counter. The preview editor creates private local branches, with no public publishing or external users.

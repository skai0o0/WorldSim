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

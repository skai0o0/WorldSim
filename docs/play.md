# Play a resident

[Open WorldSim](http://127.0.0.1:8781/) in the browser profile you will use to return. Pick an existing setting, or choose **Tạo thế giới**, edit the cast, timetable, locations and rules and save. The editor returns to role selection. Select a starting place, time and resident. Each entry creates a new save from the immutable starting package. An autonomous preview retains its own clock and journal.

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

## Execution boundaries

- The server binds one participant per save. It removes that resident from autonomous scheduling, lunch choices and automatic report or coverage scenarios involving them. The remaining residents use the neighborhood event queue. A normal spoken exchange or sent message uses one simulated minute. Travel, work, eating, rest and explicit waits use their stated durations. Inspection, drafts, inference and offline time leave the clock alone.
- The planner interprets quoted speech and a finite action grammar. Use the channel and recipient selectors when names are ambiguous. **Thao tác** provides common actions. Plain text and unsupported physical actions pause. The requested text and plan stay in the command record. Committed effects survive a blocked tail.
- Each step can give the floor to at most one speaker. A wait of at least ten minutes can trigger an opening once per simulated hour. The potential listener may be another resident. The local model can answer freely, decline or yield. No hidden reasoning, drafts, owner notes, or unobserved messages enter the writer. A public statement can be mistaken and cannot create a place, debt, new relationship or action.
- PostgreSQL records each observation per viewer. The writer queries only compatible audiences, excludes private channels on public turns, then combines recent evidence, two channel-specific records and word or alias matches among up to 100 eligible records. This is bounded recall. Unrelated paraphrases can be missed. The inspection panel shows the latest 180 observations per resident.
- **Luồng xử lý** shows the last command's committed steps, speaker selection, address, audience, model result, token usage when reported and elapsed time. A malformed answer gets one more local attempt. A service failure publishes no reply. A submitted command ID is safe to replay. After a service restart interrupted work stays paused.
- Playing uses the local owner endpoint only. The model writes dialogue. Address and format checks cannot verify every free-form claim. The simulation uses rules for effects, scheduling and speaker selection. Phone calls and fine-grained acoustic interruption remain in the separate counter scene. Creator notes are inspector-only. Session access depends on the original browser cookie.

Run `node client/tests/play.mjs` against the running local API and model. The browser check uses a fresh cookie and fictional data. Run `tests/test_play.py` against the isolated test database for deterministic checks including revocation, blocked actions, privacy and service failures.

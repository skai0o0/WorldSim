# Character state and perception

[Overview](../README.md) · [Conversation](conversation.md) · [Turn taking](turn-taking.md) · [Model context](context.md)

**Design requirement.** A character has one current state in each world and branch. The map, character panel and model requests read that state at a particular simulated instant. A narrative sentence is evidence of a state change only when the simulation has accepted the underlying action or expression.

## 1. What the user sees

**Decision A — Omniscient.** Use one visibility rule. The user can inspect every resident's current display fields at any distance. An unknown field stays unknown. The reference image establishes the information to cover. Design the layout, labels and prose independently.

| Surface | Required information | Consistency rule |
|---|---|---|
| Scene header | Local date and time, place and zone, social setting, tension | Use the turn clock. Atmosphere is a scene description. It establishes no consent or personal motive |
| Map | Location hierarchy, occupants, travel in progress | Use the same physical assignment as the cards. A destination is not an arrival |
| Identity and presence | Name, avatar or initials, distance or relative position, current condition | Derive proximity from position relative to the selected resident |
| Activity | Current action, phase, object in use, occupied hands, posture and focus | Display the present step. Never preview an unexecuted plan as an action |
| Appearance | Clothing layers, color, accessories, worn or held items and relevant changes such as wet sleeves | Carry the outfit across turns until a change occurs. A removed apron can remain in a hand |
| Expression | Face, gaze, visible gesture, vocal delivery and observable demeanor | Keep transient cues separate from private emotion. End a nod when it finishes |
| Relationship | Shared role or history, closeness, trust and friction toward the selected person | Preserve direction. Huy's trust in Vy need not match Vy's trust in Huy |
| Forms of address | Self-term, listener term, target person, setting and any temporary change | The card can show how Huy speaks to Vy while a separate active line uses his terms for cô Sáu |

**Illustrative values.** The example uses 0–100 for closeness, trust and interpersonal friction, and four levels for scene tension. Labels and scales remain open. No score determines a resident's choice.

## 2. One state, distinct readers

| Reader | Input from the same revision |
|---|---|
| User inspecting the panel | Current display fields for every resident, including actual location, activity and relationship indicators. Keep private messages, concealed reasons and internal thought out of the cards |
| GM and simulation core | Authorized state, applicable rules and the current plan step. Verify feasibility and select the fields each downstream task can see |
| Resident choosing an action | Their own state, relevant relationships, prior knowledge, perceived people, cues and unresolved topics. Never copy the entire user panel |
| Writer and viewpoint narrator | Approved act, speaker and addressee, time, place, current action, expression, outfit, posture, held objects, address terms and perceptible details relevant to the scene |

Inspecting a card creates no event, advances no time and grants no knowledge to a character. The user can see Vy at the counter while Mai reads “Em đang đi đường”. Mai receives only the message and her own evidence. Never use panel-only information to satisfy a resident's conditional action.

Keep the full display state available for inspection. Send compact, self-contained descriptions for active characters to the writer. Include references to other people only as the viewpoint permits. A narrow decision about replying may need the current task and time pressure but no fabric description. Preserve any physical detail that affects the choice. Self-hosting makes it possible to test richer writing inputs. Measure latency and memory before expanding every request.

## 3. A concrete snapshot

This illustrative branch uses the counter scene at +4 seconds. For this example only, day 3 is July 8, 2026, zero is 16:06:00, Vy is selected, and Huy acknowledges cô Sáu. Clothing, posture and scores are invented test inputs. The branch does not modify the original scene.

```json
{
  "world_id": "alley",
  "branch_id": "card_demo",
  "revision": 42,
  "local_time": "2026-07-08T16:06:04+07:00",
  "scene": {
    "location_id": "rice_shop",
    "setting": "routine_service",
    "tension": 1
  },
  "selected_id": "resident_02",
  "character": {
    "id": "resident_03",
    "name": "Huy",
    "initials": "H",
    "location_id": "rice_shop",
    "zone_id": "counter_staff",
    "relative_position": "beside_selected",
    "condition": "normal",
    "posture": "standing",
    "outfit": ["white cotton shirt", "navy apron", "dark trousers"],
    "activity": {"action": "stack_takeaway_boxes", "phase": "in_progress"},
    "hands": {"left": "box_stack", "right": "box_lid"},
    "expression": {"face": "relaxed", "gesture": "nod", "gaze_target": "customer_01"},
    "toward_selected": {
      "target_id": "resident_02",
      "summary": "Longtime coworker who shares counter duties",
      "closeness": 62,
      "trust": 78,
      "friction": 6,
      "self_term": "anh",
      "address_term": "em"
    },
    "current_interaction": {
      "target_id": "customer_01",
      "self_term": "con",
      "address_term": "cô",
      "act": "acknowledge_silently"
    }
  }
}
```

**Example writer context for the same instant**

```json
{
  "time": "2026-07-08T16:06:04+07:00",
  "place": "rice shop, staff side of counter",
  "viewpoint": "Vy",
  "visible_actor": "Huy, standing beside Vy, white shirt, navy apron, dark trousers",
  "activity": "Stacking boxes, stack in left hand, lid in right",
  "expression": "Relaxed, looking at cô Sáu",
  "approved_act": "Nod to cô Sáu without speaking"
}
```

**A possible exchange**

> “Mai cô đem qua. Huy, con nhớ đưa giùm cô nghen.”
>
> Huy gật đầu.

The nod answers the request. The writer can leave the boxes and apron out of the prose. Both still constrain what Huy can do next.

## 4. Keep the cards and prose synchronized

1. Read the latest committed world, branch, revision and simulated time. A paused turn freezes the card, including expressions still in progress.
2. Propose the next action. Include its expected effects and the exact address pair for the current listener. Keep proposed changes private until accepted.
3. Check movement, elapsed time, clothing, occupied hands, audience, boundaries and the active channel. Validate the intended line before delivery. A model may omit a detail but may not contradict it.
4. Commit the accepted changes and any approved words together. Update map, panel and observation records from that revision. If relevant state changed while the model worked, revalidate the draft against the new revision before publishing.
5. End a gesture or action through a completion, replacement or interruption. A persistent outfit survives the end of an expression. On replay, old messages use the state at their own event, while the live panel shows the current revision.

**Address test.** Huy calls himself “anh” with Vy and “con” with cô Sáu. Check the actual listener, relationship context and time before correcting a generated line. Record deliberate changes with their scope. A single unusual line cannot silently redefine a standing relationship. Preserve participant speech verbatim.

## 5. What changes when someone enters halfway through a sentence?

Use a separate variant where Huy starts in the kitchen, outside hearing range. Vy speaks to cô Sáu at the counter. Her words are divided at meaningful phrase boundaries when the audience changes.

| Interval | Spoken or visible event | Cô Sáu receives | Huy receives |
|---|---|---|---|
| First phrase | “Chị Mai dặn con…” | Mai is the reported source | Nothing from this phrase |
| Movement | Huy comes into hearing range at the doorway | May notice Huy if facing him | Sees the counter and recognizes Vy |
| Second phrase | “…khoan chuyển tiền cọc.” | The rest of the statement | Only “khoan chuyển tiền cọc” |
| Follow-up | Vy types a private message with the screen turned away | May see the phone | May see typing. No recipient or message text |

The GM knows the complete sentence. Huy can remember the fragment and form a guess. His context cannot present Mai as the source from this exchange. If he independently knew something earlier, preserve that evidence separately. A narrator must not turn his guess into a witnessed fact.

**Proposed minimum.** Reassess only when a meaningful phrase, audience, sensory condition or channel changes. Use separate checks for sight, hearing and text. In a noisy shop, seeing Vy speak does not imply hearing the words. No continuous audio physics or model call per word is required.

Under [Intent Preservation](turn-taking.md), an ordinary arrival does not stop Vy's sentence. With an explicit condition such as `*Nếu thấy Huy bước ra thì tôi ngừng nói.*`, stop at the next unspoken phrase only if Vy actually notices him in time. If Huy returns unseen, he can still hear the rest. If the controlling condition is unclear, the GM resolves it from the prompt before assuming a stop.

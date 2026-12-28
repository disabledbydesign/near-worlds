# Why the rest of the questions exist

Every question the system asks Gemma, outside the six world-building steps. Those have their own page, checked more closely: [worlding-why-each-question.md](worlding-why-each-question.md).

**Read a question's row before cutting or rewording it.** Many were found by trial and error. An answer that nothing later reads may still be doing its work inside the reply.

**How far to trust this.** Agents traced these reasons through the notes, code, tests, commit messages and the Human's own messages (2026-12-25). A program checked that each quote behind a reason is real. Nobody has checked that every quote means what the row says, and the Human has not read it through. Where a reason was found only in the prompt itself, it counts as not found.

- **Compared:** read with and without it, or two ways.
- **Seen:** things got better, but other changes were made at the same time.
- **Reasoned:** someone gave a reason; it was not tested.
- **Not found:** no reason on record. That is not a reason to cut it: ask the Human, or test it.

**Not covered:** the answers a question lets Gemma choose between (such as the shapes in `currents-shape.md`, or the reasons for a break in `storyteller-paragraphs-revisit.md`), and `tonights_weave` in `diviner.md`.

## The Narrator: judging and resolving a round

### `prompts/roles/narrator-judge.md`

| Question | What it's for | Why it's there | How sure | Found in |
|---|---|---|---|---|
| `moods_now` | Name each resident’s current mood so its strengths and weaknesses can follow changes during the evening. | The Human wanted the bonus to follow the current mood. The opening roll could be out of date, so the Narrator translates the resident’s latest feeling into a mood. | Reasoned | the Human's messages, commit messages |
| `action_judgments` | Give code a decision for each resident’s intended action or movement before the Narrator describes the outcome. | The design gives the Narrator the judgment about uncertainty and code the dice. The Narrator then reads the result alongside what the happening did. | Reasoned | docs/mechanics-plan.md, docs/story-machinery.md, tools/venus_narrator.py |
| `resident (action_judgments)` | Identify whose action, sheet, conditions and movement the judgment belongs to. | Residents answer simultaneously. Each gets a private outcome, and the Storyteller must distinguish their own rolls from everyone else’s before quoting an attempt. | Reasoned | docs/story-machinery.md, tests/test_venus_storyteller.py |
| `needs_roll` | Decide whether an action or step is uncertain enough to roll. | Ordinary actions should happen directly. A failed attempt can stop a journey at its next step, so the distinction matters even for routine travel. | Reasoned | docs/story-machinery.md, tests/test_venus_journeys.py |
| `stat` | Choose which ability governs an uncertain attempt and which sheet exceptions can apply. | The design gives different abilities different jobs. Deliberately working something out, for example, takes wits. Simply reading what reaches you is free. | Reasoned | docs/story-machinery.md |
| `difficulty` | Choose a named difficulty that code converts into the target for an attempt. | The designers expected named steps to give more consistent judgments than raw numbers. Code uses the margin against the target to distinguish full, partial and missed attempts. | Reasoned | docs/story-machinery.md, tools/venus_dice.py |
| `applies (action_judgments)` | Select the resident’s relevant strengths, weaknesses and temporary conditions for this attempt. | A specific weakness can override a strong general ability. Reading the first full evening revealed that phrases copied with their sheet labels were being discarded. The matching code was revised. | Reasoned | docs/story-machinery.md, commit messages, docs/mechanics-plan.md |
| `mood_bears (action_judgments)` | Say whether the current mood helps, hinders or leaves this attempt alone. | Asked for a phrase, the Narrator returned the mood’s name. That left code unable to tell which side applied. The new answer picks the strength, weakness or neither. | Compared | tools/venus_narrator.py, tests/test_mood_judging.py |
| `toward` | Identify whose relationship with the actor supplies the closeness modifier on a Rapport attempt. | Closeness belongs to a particular relationship and direction. The actor’s view of the other resident can differ from the other resident’s view of them. | Reasoned | docs/story-machinery.md, tools/venus_dice.py, tests/test_venus_dice.py |
| `what (action_judgments)` | Name the attempt for the outcome, dice record and Storyteller’s check against the resident’s words. | The Storyteller needs to avoid quoting an action as completed when it went differently. The attempt description helps match the judgment to its dice record. | Reasoned | docs/storyteller-design-plan.md, tools/venus_storyteller.py |
| `holding_checks` | Identifies residents facing a sudden physical jolt that may provoke an impulse. | The Human narrowed the trigger after the earlier wording prompted 46 checks across five episodes, with 20 failures causing involuntary startles. The revised wording aimed to reserve checks for genuinely sharp events; later runs had fewer checks, though whether the remainder were genuine startles was left to the Human’s judgment. | Seen | docs/post-pilot-tuning-plan.md |
| `resident (holding_checks)` | Identify whose nerve is tested and whose body may react before they choose. | A failed check briefly takes choice away from the affected resident. The body’s reaction is particular to that resident. Code also checks whether their own roll permits a narrated reaction. | Reasoned | docs/story-machinery.md, commit messages |
| `applies (holding_checks)` | Select nerve exceptions and conditions that matter for this resident’s particular jolt. | General nerve can hide a very specific vulnerability. The Cat normally has +2 nerve and drops to −2 when startled. The judge identifies when that exception matters. | Reasoned | docs/story-machinery.md, docs/resident-map-and-conditions-design.md |
| `mood_bears (holding_checks)` | Choose whether the present mood helps or hinders keeping steady through this jolt. | A mood name alone left the direction of its effect unclear. The judge now chooses which side of the mood applies to nerve. This affects the roll itself. | Compared | tools/venus_narrator.py, tests/test_mood_judging.py |
| `touched` | Name the part of the resident’s body, senses or character that the jolt reached. | The resident needs a personal frame for reading the moment after an involuntary reaction. For the Inkblob, that might be how others see it. | Reasoned | docs/story-machinery.md, docs/post-pilot-prompt-drafts.md |
| `what (holding_checks)` | Name the physical event that prompted a nerve roll. | The Human chose to give the resident the jolt and let it play its own involuntary movement. Naming the event also lets the Storyteller match the check to the logged roll. | Reasoned | docs/post-pilot-tuning-plan.md, tools/venus_storyteller.py |
| `exchanges` | Open turn-taking when residents meet directly or investigate something together. | Ordinary rounds collect everyone’s actions at once. Exchanges let residents respond to each other in turn, each seeing only what their own senses catch. This is where relationships develop. | Reasoned | docs/mechanics-plan.md, docs/story-machinery.md |
| `participants` | List who takes turns and who starts the exchange. | The list supports groups as well as pairs. In the first full evening the Narrator always put the Cat first, so only its gestures were rolled. Code now chooses between the first two beats by chance. | Reasoned | docs/story-machinery.md, commit messages, tools/venus_misreading.py |
| `place (exchanges)` | Record where the judge says the exchange takes place. | No reason found. | **Not found** |  |
| `focus` | Distinguish attention to each other from joint attention to a named happening or object. | Residents can gather around something together. An accepted exchange on a happening counts as engagement, which affects whether a turn directed at a resident can go ahead. | Reasoned | docs/mechanics-plan.md, docs/post-pilot-tuning-plan.md, tests/test_venus_context.py |
| `why (exchanges)` | Describe what opened the exchange when the initiator’s action is missing. | No reason found. | **Not found** |  |
| `what_bears` | Collect each participant’s relevant strengths, weaknesses and mood effects for communication and startle rolls. | The exchange loop had been making rolls that skipped sheet strengths. The judge now supplies what matters in this meeting alongside traits that always apply. | Reasoned | commit messages, tools/venus_narrator.py |
| `resident (what_bears)` | Match each participant’s modifiers and gesture frequency to the right speaker or listener. | Either participant can be misunderstood, and a listener can be startled. The two rolls use different residents’ sheets as the speakers and listeners change. | Reasoned | commit messages, docs/story-machinery.md, tools/venus_narrator.py |
| `on_being_understood` | Select the speaker’s Rapport exceptions and conditions that affect how clearly this gesture comes across. | The communication roll had skipped situational strengths and weaknesses. The judge can now name them alongside any standing sheet rule. The roll determines how the gesture lands while the listener still chooses a response. | Reasoned | commit messages, docs/story-machinery.md, tests/test_between_residents.py |
| `mood_on_being_understood` | Say whether the speaker’s current mood helps or hinders getting a gesture across. | The judge’s mood answers were extended to communication rolls when the missing sheet effects were restored. A mood name alone had left the direction of its effect unclear. | Reasoned | tools/venus_narrator.py, commit messages, tests/test_between_residents.py |
| `every_gesture` | Flag a participant whose signals need a clarity roll every time in this meeting. | Rolling every gesture sent six or seven exchanges in ten astray. The usual rule became one roll per exchange. The judge can still call for repeated rolls in a particular meeting. | Compared | tools/venus_misreading.py, tests/test_sheet_bears.py |
| `on_staying_steady` | Select the listener’s nerve exceptions and conditions if another resident’s gesture startles them. | A gesture can trigger a separate nerve roll for the listener. The exchange rolls had skipped sheet strengths. The judge now adds circumstances specific to this meeting alongside standing startle traits. | Reasoned | docs/story-machinery.md, commit messages, tests/test_between_residents.py |
| `mood_on_staying_steady` | Say whether the listener’s current mood helps or hinders staying steady if startled. | The exchange startle roll needed the listener’s own mood effect. A mood name alone had left the direction unclear. The judge can choose separately for staying steady and being understood. | Reasoned | tools/venus_narrator.py, tests/test_between_residents.py |
| `contests` | Identify direct opposition between residents so code can compare their rolls. | When one hides and another seeks, both roll. The higher total wins and a close result goes partway. This gives the opposition a shared outcome. | Reasoned | docs/story-machinery.md, tests/test_venus_dice.py |
| `a` | Identify the first contestant and whose sheet and conditions govern that side. | Both residents roll individually. The result must identify the winner and let each resident’s record name the opponent. No separate reason for the first position surfaced. | Reasoned | tools/venus_dice.py |
| `a_stat` | Choose the ability the first contestant uses against the other resident. | The two residents may be doing different things, such as hiding and seeking. Each side rolls with its own ability. The dice test pairs nimbleness with perception. | Reasoned | docs/story-machinery.md, tests/test_venus_dice.py |
| `b` | Identify the second contestant and whose sheet and conditions govern that side. | Both residents roll individually. Each record needs the opponent’s identity, and the result must name the winner. No separate reason for the second position surfaced. | Reasoned | tools/venus_dice.py |
| `b_stat` | Choose the ability the second contestant uses against the first resident. | An opponent may need a different ability to counter the first resident. The dice test pairs the Cat’s nimbleness with the Octopus’s perception. | Reasoned | docs/story-machinery.md, tests/test_venus_dice.py |
| `what (contests)` | Name what the residents are contesting for the outcome and both dice records. | The Storyteller needs to know whether an action happened as written. The contest description and opponent identify the relevant roll for each resident. | Reasoned | docs/storyteller-design-plan.md, tools/venus_storyteller.py |
| `a_applies` | Select the first contestant’s relevant strengths, weaknesses and conditions for their chosen ability. | Contest rolls had skipped sheet strengths. The change gave each side its own exceptions so the first resident’s particular strengths and weaknesses can affect the comparison. | Reasoned | commit messages, tools/venus_dice.py |
| `b_applies` | Select the second contestant’s relevant strengths, weaknesses and conditions for their chosen ability. | Contest rolls had skipped sheet strengths. Each side now has its own exceptions so the second resident’s strengths and weaknesses can affect the comparison independently. | Reasoned | commit messages, tools/venus_dice.py |
| `a_mood_bears` | Say whether the first contestant’s present mood helps or hinders their side. | The judge’s mood decision was extended to both contest rolls when missing sheet effects were restored. A mood name alone had left code unable to choose the strength or weakness. | Reasoned | tools/venus_narrator.py, tests/test_between_residents.py |
| `b_mood_bears` | Say whether the second contestant’s present mood helps or hinders their side. | The judge’s mood decision was extended to both contest rolls when missing sheet effects were restored. The second resident’s mood can bear differently on their own ability. A mood name alone left the direction unclear. | Reasoned | tools/venus_narrator.py, tests/test_between_residents.py |
| `keen_on` | Judge what each nearby happening draws a resident’s attention to and what affects sensing it. | The design keeps interests in ordinary words on each sheet. The Narrator judges the fit, and code uses it for perception. Positive ratings also count as engagement when a happening takes a turn. | Reasoned | docs/story-machinery.md, docs/post-pilot-tuning-plan.md, prompts/block-text.toml |
| `resident (keen_on)` | Identify whose interests and perception affect noticing this happening. | Each resident has its own interests and gets a private account of what it catches. The design keeps missed happenings from that resident. | Reasoned | docs/story-machinery.md, tools/venus_narrator.py |
| `happening (keen_on)` | Identify which happening the resident’s interest and sensing modifiers concern. | The design judges interest separately for each thing that reaches a resident. Engagement also determines which happenings can take a turn directed at someone. | Reasoned | docs/story-machinery.md, tools/venus_narrator.py |
| `level` | Grade the match to a resident’s interests for a perception bonus and the current engagement decision. | The design gives a stronger match a larger bonus. The roll can reveal the whole happening, only a fragment or nothing. A positive rating also counts as engagement. | Reasoned | docs/mechanics-plan.md, docs/story-machinery.md, tools/venus_narrator.py |
| `applies (keen_on)` | Select perception exceptions and conditions that affect sensing this particular happening. | Catching rolls had skipped sheet strengths. The judge now names relevant phrases for later rolls. A separate first-round call was added because no judgment exists yet when those dice are rolled. | Reasoned | commit messages, tools/venus_narrator.py |
| `mood_bears (keen_on)` | Say whether the resident’s current mood helps, hinders, or leaves sensing this happening alone. | Asked for a phrase, Gemma gave the mood’s name, which left the direction of the bonus unclear. The Human wanted the bonus to follow the current mood. The Judge now chooses the direction explicitly. | Seen | tools/venus_narrator.py, the Human's messages |

### `prompts/roles/narrator-resolve.md`

| Question | What it's for | Why it's there | How sure | Found in |
|---|---|---|---|---|
| `outcomes` | Collect what happened to each active resident after the rolls and exchanges. | Residents answer simultaneously and can be in different places. The Narrator brings the rolls and the happening’s turn together for each resident, so each can play onward from what reached them. | Reasoned | docs/story-machinery.md, docs/mechanics-plan.md |
| `resident (outcomes)` | Identify whose action, location, bodily jolt, and conditions this result belongs to. | Residents in different places play separate threads. The Storyteller needs to match each attempt to its actual result, and the Chronicler needs to select the right resident’s account. | Reasoned | docs/story-machinery.md, docs/storyteller-design-plan.md, tools/venus_storyteller.py |
| `new_place` | Record where the resident ends the round, including the next stop on a longer journey. | An unobstructed step could come back as staying put. Resolve now gets one retry, and code checks stray destinations. The destination also lets a scene retain the place where the action began. | Reasoned | commit messages, tools/venus_context.py |
| `outcome` | Tell the resident what their action and the world did to their senses and body. | The Storyteller needs the actual result beside the attempted action. The Human wanted residents to play their own reactions. First-contact notices had already supplied alarm reactions, so the same physical-contact rule was extended to outcomes. | Reasoned | docs/post-pilot-prompt-drafts.md, docs/post-pilot-tuning-plan.md, docs/storyteller-design-plan.md |
| `holding_reaction` | Records the physical jolt from a failed Holding roll, if any. | The Human chose wording where a failed Holding roll supplies the physical jolt and the resident plays their involuntary reaction. | Reasoned | docs/post-pilot-tuning-plan.md |
| `reaction` | Describes the sudden physical jolt before the resident steadies themselves. | The Human chose wording where a failed Holding roll supplies the physical jolt and the resident plays their involuntary reaction. | Reasoned | docs/post-pilot-tuning-plan.md |
| `touched (holding_reaction)` | Name the part of the resident’s body, senses, or character that the jolt touched. | The resident needs a specific part of its own character sheet through which to read the moment. For the Inkblob that could be how others see it. The resident then chooses what to do. | Reasoned | docs/story-machinery.md, tools/venus_context.py |
| `visible_activity` | Show what someone sharing the resident’s destination could see them doing. | Residents need to see one another’s actions while keeping their own readings private. The first told pages kept reactions but lost companions’ gestures. The Storyteller now gets each activity in the round where it happened. | Reasoned | docs/story-machinery.md, commit messages |
| `conditions_add` | Give a resident a temporary state that shapes play and can help or hinder rolls. | Fear had rolls, bodily tells and distress conditions. The Human widened the range to include pleasure and absorption, grounded feelings in what residents expressed, and gave the Narrator sole responsibility for adding conditions. | Reasoned | docs/post-pilot-tuning-plan.md, docs/resident-map-and-conditions-design.md |
| `conditions_clear` | End specified conditions from this episode and prevent them from carrying forward. | Clearing lets a temporary state end when it passes. In the pilot every carried condition disappeared in the next opening round, including all three from Episode 1. Code now protects earlier conditions until their count runs out. | Reasoned | docs/resident-map-and-conditions-design.md, docs/post-pilot-tuning-plan.md, commit messages |
| `room_events` | Record striking public moments that awake residents in the same place could witness. | A sudden retreat can be over by the next turn. Witnesses and final journals need that moment. The Human added mixed examples after the pilot’s emotional range narrowed around fear. | Reasoned | docs/story-machinery.md, docs/post-pilot-tuning-plan.md |
| `place (room_events)` | Identify which room or outdoor place could witness the event. | Residents in different places play separate threads. The place lets the Narrator deliver a public moment only to residents there and lets the Storyteller reconstruct the local scene. | Reasoned | docs/story-machinery.md, tools/venus_context.py |
| `event` | Describe the visible moment witnesses shared, without exposing anyone’s private reading. | Two residents can experience the same occurrence differently. A visible cue lets their accounts meet and lets a later storyteller return to the same moment. The design example shares a leap and silence while each resident keeps its own view. | Reasoned | docs/diviner-continuity-and-multinaturalism-plan.md, docs/storyteller-design-plan.md, tests/test_venus_storyteller.py |
| `movements` | Record how creatures, objects, and phenomena moved between spots within one place. | The Storyteller needed the route between spots inside a place. The first told pages repeated one surfacing several times. The later handling puts each move into one gap in its own round. | Reasoned | commit messages |
| `who_or_what` | Identify the creature, object, or phenomenon that changed position. | The Storyteller needs to follow the same mover across rounds. Reviewers found that the Narrator used both ‘the Cat’ and ‘cat’. Code now joins those names and checks the mover’s last position. | Reasoned | commit messages, tools/venus_storyteller.py |
| `place (movements)` | Locate the movement within a place the storyteller could have witnessed. | The Storyteller gets movements only from places its teller occupied. The place also tells code whether a remembered perch still applies when the same creature moves again. | Reasoned | commit messages, tools/venus_storyteller.py |
| `from_where` | Give the starting spot for a move within a place. | Review of the first pages prompted a continuity check. A move should start where the mover last stood. The Storyteller uses the supplied spot when it has no earlier position and corrects it when it does. | Reasoned | commit messages, tools/venus_storyteller.py |
| `to_where` | Give the spot where the mover came to rest. | The next move needs to begin where this one ended. The Storyteller saves the destination as the mover’s position for later rounds and uses it to stage the scene. | Reasoned | commit messages, tools/venus_storyteller.py |
| `how (movements)` | Describe the bodily manner of moving between spots. | The Storyteller’s design calls for exact physical gestures. The movement record gives the writer how the mover got there, alongside the two positions. | Reasoned | docs/storyteller-design-plan.md, commit messages |
| `now_beside` | Identify who or what is immediately beside the mover at the end. | No reason found. | **Not found** |  |
| `happening_updates` | Collect the changes to each happening after its rolled turn. | The pilot left turn effects to improvisation. ‘Hides’ produced five different results and ‘echoes’ never added a place. Code now fixes reach and activity while the Narrator writes fresh sensory details. | Reasoned | docs/post-pilot-tuning-plan.md |
| `name (happening_updates)` | Match each update to the happening that rolled the turn. | A happening can return on another night. Keeping its name and ID lets the system follow the same occurrence across nights and match the Narrator’s text to the correct rolled effect. | Reasoned | docs/pilot6-tuning-plan.md, tools/venus_narrator.py |
| `still_active` | Report whether the happening survived this round’s turn. | In the pilot, ‘hides’ sometimes ended a happening. Code now decides activity from the roll and checks the model’s answer against it. A disagreement is logged and the rolled value wins. | Reasoned | docs/post-pilot-tuning-plan.md, tools/venus_narrator.py |
| `sensed_by_place` | Describe what can be sensed fully or faintly at each rolled place or shared reach. | The Static retreated from three residents pressed against its window, leaving them catching it at −4 for two rounds. Code now fixes the reach. The Narrator supplies the changing sensory text, which also starts the next night. | Reasoned | docs/post-pilot-tuning-plan.md, docs/pilot6-tuning-plan.md |
| `went_against` | Flag witnessed breaks in how one event ordinarily leads to the next. | The world Chronicler needed the Narrator’s report of a break in cause and effect before asking a mystery question. The earlier Pass 2 had restated nine of ten world entries as mysteries. The new test of causation has no recorded comparison. | Reasoned | tools/venus_narrator.py, docs/post-pilot-tuning-plan.md, commit messages |
| `place (went_against)` | Locate the break in the ordinary sequence of events. | No reason found. | **Not found** |  |
| `ordinarily` | State what would normally follow from the observed cause. | The Human wanted the expected sequence and the actual result laid out before the question. That gives the Chronicler a specific gap to ask about, even when an unfamiliar event might otherwise invite curiosity. | Reasoned | tools/venus_world_passes.py, tests/test_growth_integration.py |
| `instead` | State what actually happened in place of the expected result. | The Chronicler needs a witnessed event to compare with the ordinary sequence. The Human put both before the question so the mystery rests on the difference between them. | Reasoned | tools/venus_world_passes.py, prompts/block-text.toml |
| `scene_summary` | Summarize the round in atmospheric prose for the episode transcript. | No reason found. | **Not found** |  |
| `episode_settled` | Decide whether the night has reached a natural stopping point. | The design gives the Narrator judgment over when the night settles. Journeys added a safeguard against ending midway through travel. Code enforces the minimum rounds and can defer settling until the last round. | Reasoned | docs/story-machinery.md, commit messages |
| `settled_reason` | Explain why the night continues or settles. | No reason found. | **Not found** |  |

### `prompts/shared/narrator-resolve-views-multinatural.md`

| Question | What it's for | Why it's there | How sure | Found in |
|---|---|---|---|---|
| `resident_happening_views` | Record changes to each resident’s private, continuing encounter with a happening. | The same event can become different things for different residents. Each needs its own encounter next round even without another Catching roll. Leaving unchanged encounters out protects them from accidental loss. | Reasoned | docs/diviner-continuity-and-multinaturalism-plan.md, commit messages |
| `resident` | Identify whose private encounter this change belongs to. | Two residents can meet the same happening differently. The resident key keeps their accounts separate and lets code reject an encounter for someone who never met it. | Reasoned | docs/diviner-continuity-and-multinaturalism-plan.md |
| `happening` | Identify which encountered happening this resident’s view concerns. | The Narrator can name the active happening while code links it to a stable ID. This keeps separate encounters distinct and lets a later Storyteller revisit the same occurrence through another resident’s senses. | Reasoned | docs/diviner-continuity-and-multinaturalism-plan.md, docs/story-machinery.md |
| `status` | Open, update, or explicitly end one resident’s encounter. | A local model can accidentally omit an active encounter. Omission therefore preserves it, while an explicit end lets the resident’s encounter settle independently of the happening’s wider life. | Reasoned | docs/diviner-continuity-and-multinaturalism-plan.md, commit messages |
| `experience` | Describe how the continuing encounter now meets this resident’s body and senses. | Gemma repeated Round 1’s wording as actions unfolded. The revised prompt asked for changes in the encounter and left reactions to the resident. In replay, identical views fell from 6 of 9 to 2 of 8 in Episode 1 but rose in Episode 2. | Compared | docs/post-pilot-tuning-plan.md, docs/post-pilot-prompt-drafts.md |
| `what_remains_open` | Keep the resident’s own unresolved question, if one arose. | Gemma copied hidden Diviner questions into later turns, giving residents details they had never sensed. The revised wording tied questions to their own experience. In replay, questions sharing five or more words with the Diviner’s fell from nine to zero in Episode 2. | Compared | docs/post-pilot-tuning-plan.md |

## The Narrator: everything else

### `prompts/roles/narrator-exchange.md`

| Question | What it's for | Why it's there | How sure | Found in |
|---|---|---|---|---|
| `what_they_did` | Describe the gesture as the listener senses it. | The prompt restricts this to sensory evidence so the Narrator does not supply the speaker’s intentions or the listener’s interpretation. No field-specific trial result found. | Reasoned | docs/story-machinery.md |
| `how_it_landed` | Privately record how clearly the gesture crossed to the listener. | The prompt specifies a brief clarity note for the episode log and Storyteller. The plan says it should reflect communication clarity without supplying meaning or emotion. No with-and-without comparison found. | Reasoned | docs/post-pilot-prompt-drafts.md |
| `triggers_holding` | Flag a gesture that physically jolts or pulls the listener for a Holding roll. | The prompt limits this to a sudden physical jolt or pull and excludes harmless comic mishaps. The mechanics plan says startling gestures can trigger optional Holding rolls; no comparison found. | Reasoned | docs/mechanics-plan.md |
| `holding_touched` | Names the part of the listener’s character sheet that the gesture touched. | A failed Holding roll gives the listener a physical jolt and a cue from their sheet. The listener plays the involuntary movement. The exchange uses the same description of the jolt each time. | Reasoned | docs/post-pilot-prompt-drafts.md, tools/venus_narrator.py |

### `prompts/roles/narrator-exchange-multinatural.md`

| Question | What it's for | Why it's there | How sure | Found in |
|---|---|---|---|---|
| `what_they_did` | Describe the gesture through what reaches the listener in their own world. | The added instruction says a physical change on the speaker’s side should land in the listener’s sensed place while preserving each world’s names. No field-specific comparison found. | Reasoned | docs/world-building-prompts/narrator-exchange-multinatural.md |
| `how_it_landed` | Records how clearly the gesture reached the listener, apart from what they made of it. | Rapport determines how clearly a gesture comes across. The listener keeps authority over its meaning and their response. The private note lets the roll report show what happened to the signal. | Reasoned | tools/venus_narrator.py, tools/venus_storyteller.py |
| `triggers_holding` | Flags a physical shock strong enough to warrant a Holding roll for the listener. | A gesture can startle the listener even when communication succeeds. A comic mistake should stay comic. Pilot 6 had two harmless natural-1 mishaps and three Holding checks overall, down from 46. The rules and code changed together. | Seen | docs/story-machinery.md, tools/venus_narrator.py, docs/pilot6-tuning-plan.md |
| `holding_touched` | Names what the contact touched on the listener’s sheet if the gesture calls for Holding. | The listener needs a cue from their own sheet to play the impulse after a failed roll. The Narrator supplies what struck their senses and what it touched, leaving the movement to them. | Reasoned | docs/post-pilot-prompt-drafts.md, tools/venus_narrator.py, tools/venus_context.py |

### `prompts/roles/narrator-first-contact.md`

| Question | What it's for | Why it's there | How sure | Found in |
|---|---|---|---|---|
| `resident` | Identify which resident received this translation. | The schema requires one item per supplied catch, so each translation needs the catch’s resident identity. No field-specific trial result found. | Reasoned | docs/diviner-continuity-and-multinaturalism-plan.md |
| `happening` | Identify which caught happening the translation describes. | The schema requires one item per supplied catch, retaining the catch identity alongside its translation. No field-specific trial result found. | Reasoned | docs/diviner-continuity-and-multinaturalism-plan.md |
| `strength` | Preserve whether the catch was full or only an edge fragment. | The prompt explicitly requires the translation to keep the catch strength: full is clear, edge is brief and ambiguous. No comparison found. | Reasoned | docs/diviner-continuity-and-multinaturalism-plan.md |
| `text` | Render the happening as this resident can physically sense it. | The prompt requires a bodily, sensory translation that preserves the event but adds no meaning, feeling, or chosen action. No field-specific trial result found. | Reasoned | docs/diviner-continuity-and-multinaturalism-plan.md, docs/post-pilot-tuning-plan.md |

### `prompts/roles/narrator-navigation.md`

| Question | What it's for | Why it's there | How sure | Found in |
|---|---|---|---|---|
| `pull` | States where the resident’s words lead before the Narrator chooses fitting places. | An ordinary action beside an impossible destination made Gemma read the move as staying put. Wording only partly helped. The revised wording gave the destination priority. I found no separate trial of the opening sentence. | Reasoned | docs/gemma-tuning-guide.md, commit messages, tools/venus_narrator.py |
| `on_the_lakeside` | Decide whether the words point to physical placement or movement on the mapped lakeside. | The prompt distinguishes physical movement on the lakeside from non-spatial or inner targets, so the Narrator can route the latter for taking up. No comparison found. | Reasoned | docs/pilot7-build-plan.md |
| `left_behind` | Record the named place the resident is moving away from or past. | The prompt separates a destination from a place used only as a starting edge, preventing the latter from being chosen as the landing place. No comparison found. | Reasoned | tools/venus_navigation.py |
| `fitting_places` | List eligible mapped corners for the dice to choose as the resident’s landing place. | The prompt asks for all corners that fit a drift or search, while named destinations and stays resolve to one place. The build plan confirms dice choose from the list; no comparison found. | Reasoned | docs/pilot7-build-plan.md |
| `reason` | Explains the private judgment about which places fit, including any place passed or unreachable. | No reason found. | **Not found** |  |

### `prompts/roles/narrator-where-they-rest.md`

| Question | What it's for | Why it's there | How sure | Found in |
|---|---|---|---|---|
| `crossings` | List boundaries the resident’s words bring their body up to or across, in order. | The prompt distinguishes actual boundaries from surfaces and companions merely touched, and says an empty list is often correct. Code then uses crossings to decide whether to retell an opening from the far side. No trial comparison found. | Reasoned | tools/venus_doorway.py |
| `what` | Names the boundary the resident approached or crossed. | The Narrator repeated a crossing the resident had already described. A reminder in the long call went unread. The first short call now identifies the boundary so the second can tell the sentence from its far side. | Reasoned | tools/venus_doorway.py |
| `their_words` | Quotes the resident’s own evidence for the crossing. | The rewrite is reserved for a crossing the creature actually told. The quote lets code reject invented evidence and retrieve the original action for the second call. | Reasoned | tools/venus_doorway.py, tests/test_venus_doorway.py |
| `kind` | Distinguishes passages, water surfaces and shores from things merely touched. | A hop off a desk can resemble a crossing. Doorways and shores require a change of place, while a creature can break the water’s surface within one place. The distinction controls whether to rewrite. | Reasoned | tools/venus_doorway.py, tests/test_venus_doorway.py |
| `how_far` | Distinguishes a completed crossing from movement toward a boundary. | Only a crossing already told should disappear from the Narrator’s opening. If the resident is still approaching, the Narrator may legitimately take them through. | Reasoned | tests/test_venus_doorway.py, tools/venus_doorway.py |

### `prompts/roles/narrator-takes-it-up.md`

| Question | What it's for | Why it's there | How sure | Found in |
|---|---|---|---|---|
| `what_they_are_doing` | Identifies the resident’s actual act and whether it is ordinary or strange. | The Human’s design replaced three kinds of slip and a menu of ways forward. The resident’s act now determines what happens. A broken reply can still describe an ordinary act. No separate trial of this field surfaced. | Reasoned | commit messages, docs/story-machinery.md, tests/test_venus_taken_up.py |
| `what_comes_of_it` | Tells the resident what their action brought within reach of their senses. | The Human wanted the act to have consequences even when the ordinary step failed. The resident needs to hear them and the Narrator needs to continue without repeating them. In a small wording trial, removing reusable nouns varied the replies. | Compared | tools/venus_taken_up.py, prompts/block-text.toml, docs/gemma-tuning-guide.md |
| `place` | Sets the resident’s position after the Narrator takes up their action. | The earlier temporary no_place gave way to a position the night could continue from. An ordinary act can leave the resident on the map. A strange one can take them outside it without adding a new map entry. | Reasoned | docs/pilot7-build-plan.md, tools/venus_taken_up.py, tools/venus_narrator.py |
| `somewhere` | Gives the resident a concrete name for their current off-map location. | The shared off-map marker needs a place the resident can recognise. The wording turned to the resident’s own words after stock nouns produced repeated “weightless pocket” voids. Removing those nouns varied the replies. | Compared | commit messages, docs/gemma-tuning-guide.md, tools/venus_context.py |
| `open_mystery` | Leave one outward unresolved trace when a strange outcome changes the lakeside. | The prompt ties the mystery to what shifted in the outcome and requires null for plain outcomes. Code carries saved mysteries forward; no prompt comparison found. | Reasoned | tools/venus_taken_up.py |

### `prompts/roles/narrator-already-across.md`

| Question | What it's for | Why it's there | How sure | Found in |
|---|---|---|---|---|
| `going_through` | Identifies the words in the opening sentence that repeat the completed crossing. | The Narrator had walked creatures through the same doorway twice. A reminder beforehand failed. The second call isolates the repeated movement in the opening sentence so the rest of the telling can stand. | Reasoned | tools/venus_doorway.py |
| `on_this_side` | Places the resident’s body at the destination before the sentence is rewritten. | A follow-up change called for the retold sentence to say where the creature is now. The field appeared in that change. I found no comparison of the two versions. | Reasoned | commit messages, tests/test_venus_doorway.py |
| `opening` | Replaces the first sentence with the resident already across the boundary. | The Narrator repeated crossings because the meeting itself had left the recorded position unchanged. A reminder in the long call failed. The new call rewrites just the first sentence and code preserves the rest verbatim. | Reasoned | tools/venus_doorway.py |

### `prompts/roles/shows-through.md`

| Question | What it's for | Why it's there | How sure | Found in |
|---|---|---|---|---|
| `what_happens` | Describes the story passage on its own before comparing it with the Human’s day. | No reason found. | **Not found** |  |
| `would_be_recognised` | Decide whether a specific real day event remains recognisable in the story passage. | The prompt distinguishes a recognisable retelling from shared mood or ordinary words. The build plan says a word check was removed after comparing eight days with and without it, but that comparison refers to the shape call, not this field. | Reasoned | docs/pilot7-build-plan.md |
| `nearest_item` | Identifies the numbered event someone could recognise in the passage. | The privacy check replaced word matching with a reader’s ability to point to a real event. It asks once per passage because Gemma fills every box and would find a match for every item if asked separately. | Reasoned | tools/venus_shows_through.py |
| `what_shows` | Explains which details of the real event survive in the story passage. | No reason found. | **Not found** |  |

### `prompts/roles/continuity-check-narrator.md`

| Question | What it's for | Why it's there | How sure | Found in |
|---|---|---|---|---|
| `candidates` | Return possible continuity conflicts for human review, or an empty list. | The prompt defines candidates as review questions rather than verdicts; the pilot plan says the checks remain log-only after one false positive among the pilot checks. No field-level comparison found. | Seen | docs/diviner-continuity-and-multinaturalism-plan.md, docs/post-pilot-tuning-plan.md |
| `round` | Identify the round containing the possible conflict. | The schema asks for the round number so the reviewer can locate the outcome under review. No field-specific reason or trial result found. | Reasoned | docs/diviner-continuity-and-multinaturalism-plan.md |
| `resident` | Identify which resident or the world the candidate concerns. | The schema asks for a resident slug or `world` to scope the possible conflict. No field-specific reason or trial result found. | Reasoned | docs/diviner-continuity-and-multinaturalism-plan.md |
| `outcome_passage` | Quote the exact short passage from the resolved round that may conflict. | The exact excerpt anchors the candidate in the resolved outcome for review. No field-specific reason or trial result found. | Reasoned | docs/diviner-continuity-and-multinaturalism-plan.md |
| `established` | Quotes the prior world or resident record that an outcome may have overlooked. | The quote lets code check whether a flag rests on the relevant record. Pilot 5 and rehearsals repeatedly compared rounds within the episode and flagged legitimate differences between residents. The checks stayed advisory. | Reasoned | docs/gemma-tuning-guide.md, tools/venus_continuity_checks.py |
| `reason` | Briefly explain the possible conflict while acknowledging uncertainty. | The prompt requires a concise, uncertain explanation because a candidate is for review, not a verdict. No field-specific comparison found. | Reasoned | docs/diviner-continuity-and-multinaturalism-plan.md |

## The residents

### `prompts/roles/resident-round.md; prompts/roles/resident-round-gathers.md`

| Question | What it's for | Why it's there | How sure | Found in |
|---|---|---|---|---|
| `meanwhile` | Records the resident’s current bodily mood and any ongoing habit. | The Human tested two wordings across nine saved rounds. Listing mood changes caused nearly every reply to reuse those words; asking plainly how the mood feels in the body produced varied answers. | Seen | docs/gemma-tuning-guide.md |
| `notices` | Keep a separate reading for each thing caught, including an empty list when nothing reached the resident. | Each encounter can mean something different to the resident. Keeping readings separate lets the Narrator resolve each encounter in that resident’s world and preserve the corresponding memory. | Reasoned | docs/diviner-continuity-and-multinaturalism-plan.md, tools/venus_narrator.py, tools/venus_storyteller.py |
| `what_crosses_my_mind` | Give the place, nearby company or an earlier thought room to catch attention alongside numbered events. | The Human wanted more thinking during play and noticed missing scene setting. The question gives the place itself room even in a busy round. A quiet round requires an answer. | Reasoned | the Human's messages, commit messages, tests/test_voice.py |
| `from_elsewhere` | Describe how a distant hint or thought of a friend affects a resident who is alone. | A hint in prose alone went unmentioned in seven of eight saved rounds. With this question and the follow choice together, all eight answered and one followed. The comparison tested the pair. | Compared | docs/gemma-tuning-guide.md |
| `do_i_follow` | Choose whether to leave in pursuit of a distant hint or stay put. | The prose hint alone produced no moves in eight rounds. With both questions, all eight answered and one followed. An explicit choice lets the Narrator use the hint as the destination when the resident leaves it unstated. | Compared | docs/gemma-tuning-guide.md, commit messages, tests/test_venus_elsewhere.py |
| `journey_choice` | Decide each travelling round whether to continue, linger here or turn aside. | A distant destination takes several rounds. Asking after the notices gives the resident a chance to change course in response to what it meets before committing to an action. | Reasoned | tools/venus_night.py, tools/venus_journeys.py, tests/test_venus_journeys.py |
| `move_to` | Give the intended destination or direction when leaving the current place. | A fixed list exposed authoritative place names and blocked uncertain routes. Free wording lets a resident try a route from its own knowledge. The Narrator interprets the attempt, and distant destinations start journeys. | Reasoned | docs/resident-map-and-conditions-design.md, commit messages, tools/venus_journeys.py |

### `prompts/roles/resident-round.md; prompts/roles/resident-round-gathers.md; prompts/resident-notice.md`

| Question | What it's for | Why it's there | How sure | Found in |
|---|---|---|---|---|
| `notice` | Match a reading to the numbered sensation that prompted it. | The number lets code retrieve the right reading for each encounter. The standalone version also checks for missing, repeated or unknown numbers. | Reasoned | tools/venus_narrator.py, tools/venus_storyteller.py, tests/test_venus_residents.py |
| `why` | Record the resident’s felt response and motive. Current rounds save three feeling answers under this older name. | Memories preserve how an encounter felt alongside what it meant. The wider emotional wording made room for amusement and indifference. Current rounds combine the three answers under the name used by saved nights. The standalone prompt still asks directly. | Reasoned | docs/story-machinery.md, docs/post-pilot-prompt-drafts.md, tools/venus_voice.py |

### `prompts/roles/resident-round.md; prompts/roles/resident-round-gathers.md; prompts/roles/resident-exchange.md; prompts/roles/resident-exchange-gathers.md; prompts/resident-notice.md`

| Question | What it's for | Why it's there | How sure | Found in |
|---|---|---|---|---|
| `how_i_read_it` | Give the resident’s own interpretation of a sensation or another creature’s gesture, including possible misreadings. | Meaning belongs to the resident. The Narrator resolves encounters inside that reading, and misunderstandings can persist. In Episode 5, one settling bluff became a singing house, a heartbeat, a jumping giant and a sleeping chest across the cast. | Seen | docs/diviner-continuity-and-multinaturalism-plan.md, docs/story-machinery.md, docs/pilot6-tuning-plan.md |
| `what_i_do` | State the resident’s chosen action or response, leaving its outcome to the world and others. | The resident chooses the attempt. Dice settle uncertainty so the model cannot quietly turn every attempt into success. In an exchange the next listener gets the outward action and chooses their own reply. | Reasoned | docs/mechanics-plan.md, docs/storyteller-design-plan.md, tools/venus_narrator.py |

### `prompts/roles/resident-round.md; prompts/roles/resident-round-gathers.md; prompts/roles/resident-exchange.md; prompts/roles/resident-exchange-gathers.md`

| Question | What it's for | Why it's there | How sure | Found in |
|---|---|---|---|---|
| `what_i_wonder` | Give a resident’s own question room during play, once per round or meeting, with silence allowed. | The Human wanted more wondering outside journals and wanted thoughts to drive action. The first told pages lost every wondering. The question now follows each creature’s own way of wondering and can be empty. | Reasoned | the Human's messages, commit messages |
| `how_it_feels_in_me` | Locate the feeling this moment stirred in the resident’s body. | The resident owns the feeling. Asking just before action connects it to what happens next, even in quiet rounds. The first two parts carry into the next turn. Earlier trials of the separate mood question found that suggested answers made different creatures sound alike. | Reasoned | docs/post-pilot-tuning-plan.md, tools/venus_night.py, tools/venus_voice.py |
| `how_my_body_shows_it` | Show the feeling through a bodily change another creature could sense. | These creatures communicate through bodies and their surroundings. A separate bodily response gives the feeling a visible or audible form and lets the next turn and the Storyteller retain it independently of the passing urge. | Reasoned | docs/story-machinery.md, tools/venus_voice.py |
| `what_it_makes_me_want` | Name the immediate urge between feeling or wondering and choosing what to do. | The Human wanted thought to drive action and identified the jellyfish’s longing as worth keeping. The urge sits directly before the deed. The Human later noticed that stating the want and then acting could repeat the same material. | Reasoned | the Human's messages, tools/venus_voice.py |

### `prompts/roles/resident-exchange.md; prompts/roles/resident-exchange-gathers.md`

| Question | What it's for | Why it's there | How sure | Found in |
|---|---|---|---|---|
| `pulling_away` | Decide whether the listener leaves the exchange or stays engaged for another turn. | The listener controls its participation. A withdrawal removes that resident from the exchange, lets others continue if enough remain and gives the room a visible retreat. | Reasoned | docs/mechanics-plan.md, tools/venus_narrator.py |

### `prompts/roles/resident-evening.md; prompts/roles/resident-evening-gathers.md`

| Question | What it's for | Why it's there | How sure | Found in |
|---|---|---|---|---|
| `where_i_go` | Choose a known place, stay put or give a direction into unfamiliar ground. | The Human wanted organic discovery. In 15 openings with hints headed by a known place, every reply named a known place. The open choice lets residents describe a direction and leave the landing to the Narrator. | Reasoned | docs/pilot6-build-decisions.md, docs/gemma-tuning-guide.md |
| `my_opening` | Give the resident’s opening activity and motive, including what draws it into unfamiliar ground. | The opening ties activity and place to mood, habits and the visible night. A wander can begin with a physical attraction. Navigation receives that account alongside the direction to interpret where the resident might land. | Reasoned | docs/story-machinery.md, docs/pilot6-build-decisions.md, tools/venus_narrator.py |
| `parting_gesture` | Offer a visible or audible goodbye that nearby residents can interpret for themselves. | Housemates drifted apart partly because code told them others had gone out of sight. A departing resident can now show something before the next resident chooses. Each watcher gets a translation and decides its meaning. | Reasoned | docs/post-pilot-tuning-plan.md, commit messages |

### `prompts/roles/resident-journal.md; prompts/roles/resident-journal-gathers.md`

| Question | What it's for | Why it's there | How sure | Found in |
|---|---|---|---|---|
| `entry` | Preserve the episode as the resident lived it, including misreadings and the experiences of separate body parts. | The journal supplies recent personal history without a second resident-written summary. Whole-journal selection later lost 75 of 77 passages, so the Storyteller now considers each part separately. | Reasoned | docs/mechanics-plan.md, commit messages |
| `thoughts_on_others` | Collect the resident’s private impressions of others separately for each companion. | Relationships run in one direction at a time. The Chronicler uses the resident’s own reading to update regard and shared ways. The Human also wanted thoughts about others preserved in the story. | Reasoned | docs/story-machinery.md, the Human's messages |
| `who` | Identify the companion each private impression concerns. | An impression can stand alone on the page. Without a saved name, readers may have no way to tell whom it concerns. The Storyteller checks that the impression identifies its subject. | Reasoned | tools/venus_storyteller.py, tests/test_venus_storyteller.py, commit messages |
| `impression` | Record how the resident felt about a companion or how the encounter changed that feeling. | A resident’s sense of having been rejected can shape its later relationship. The Human wanted these thoughts kept. Whole-journal selection lost 75 of 77 passages, prompting separate selection of impressions. | Reasoned | docs/story-machinery.md, the Human's messages, commit messages |
| `what_lingers` | Carry a feeling, fixation, question or quiet ending into the next episode. | The resident can leave an open impression for later growth. Pilot review found fear had most of the machinery. The wording widened to include pleasant and ordinary feelings and allow a night to settle cleanly. | Reasoned | docs/resident-growth-design.md, docs/post-pilot-tuning-plan.md |

### `prompts/roles/anglerfish-journal-signal.md`

| Question | What it's for | Why it's there | How sure | Found in |
|---|---|---|---|---|
| `deep_signal` | Carry an outward lure pulse or question from the Anglerfish to Venus across episodes. | The signal lets Venus answer through light while the rest of the journal stays private. Episodes 4 and 5 delivered a signal but buried the reply cue. After the handoff changed, Venus answered in p6-a2b. | Seen | tools/venus_chronicler.py, docs/pilot6-tuning-plan.md, docs/pilot6-build-decisions.md |

### `prompts/resident-evening.md`

| Question | What it's for | Why it's there | How sure | Found in |
|---|---|---|---|---|
| `where_i_go` | Choose a listed place for the night’s perception rolls and company. | The standalone run chooses a place before rolling perception. That choice determines which happenings can reach the resident and which other residents are present. The schema restricts the answer to the supplied places. | Reasoned | tools/venus_residents.py |
| `my_evening` | Establish what the resident is doing and why before anything unusual reaches it. | The evening design gives residents an activity grounded in mood, habits and their own story. The second call receives that account, so the resident can continue what it was doing when something reaches it. | Reasoned | docs/story-machinery.md, tools/venus_residents.py |

### `prompts/resident-notice.md`

| Question | What it's for | Why it's there | How sure | Found in |
|---|---|---|---|---|
| `notice` | Identify which numbered sensation the resident is answering. | The standalone checks use the number to flag unanswered sensations and unknown or repeated answers. A test specifically checks that an omitted answer is flagged. | Reasoned | tools/venus_residents.py, tests/test_venus_residents.py |
| `how_i_read_it` | Say what the resident thinks it caught, allowing confusion or error. | The resident’s interpretation can be partial or mistaken. Reading is free, while deliberately investigating takes a roll. Even a successful roll gives a detail and leaves the meaning to the resident. | Reasoned | tools/venus_residents.py, docs/story-machinery.md |
| `what_i_do` | Choose what to attempt about each thing caught, including ignoring it. | The standalone step ends with the resident’s choice. Resolution comes afterward. Keeping the attempt separate gives dice room to decide uncertain outcomes instead of letting the model smooth every attempt into success. | Reasoned | tools/venus_residents.py, docs/mechanics-plan.md |
| `why` | Explain what in the resident motivates its response or decision to turn away. | No reason found. | **Not found** |  |
| `meanwhile` | Keep track of the resident’s ongoing activity, thoughts and attention beyond the numbered sensations. | A night with no unusual sensation still counts as a complete evening. This question remains required when the notices array must be empty, giving the resident room to describe that evening. | Reasoned | docs/story-machinery.md, tools/venus_residents.py |

## The Diviner and the currents

### `prompts/diviner.md`

| Question | What it's for | Why it's there | How sure | Found in |
|---|---|---|---|---|
| `first_noticed` | Anchors the episode’s opening in one concrete lakeside sensation. | Added to anchor the weave in physical sensation before describing the evening. | Reasoned | docs/pilot7-build-plan.md |
| `episode_weave` | Sets the physical character of the evening and gives happenings a shared starting context. | The earlier weave wording produced a stock frame; anchoring it in a concrete dusk detail was adopted to address that pattern. | Seen | docs/pilot7-build-plan.md |
| `venus_message` | Give the star a visible way to speak across the lake and answer the Deep. | The Anglerfish’s question can return as light across episodes. Gemma missed the buried reply cue twice. With the signal beside the field and a separate handoff to the Chronicler, Venus answered cleanly in p6-a2b. | Seen | docs/story-machinery.md, docs/pilot6-tuning-plan.md, docs/pilot6-build-decisions.md |
| `sky_and_weather` | Give residents and the Narrator a shared physical description of the sky and air. | The sky kept coming out heavy and dark. The Human wanted code to set the hour. The later design rolls a starting sky and has the Diviner describe it so everyone shares the same conditions. | Reasoned | docs/post-pilot-tuning-plan.md, the Human's messages |
| `happenings` | Start events residents can encounter, act on or miss, with consequences that can outlast the episode. | The Diviner prepares opportunities for play and leaves choices to residents. Even unnoticed events can leave traces. The original three-to-six count gave way to two fresh events plus a possible return. I found no reason for the original limits. | Reasoned | docs/story-machinery.md, docs/pilot6-tuning-plan.md |

### `prompts/roles/diviner-job.md`

| Question | What it's for | Why it's there | How sure | Found in |
|---|---|---|---|---|
| `kind` | Carries the rolled temper into the happening’s scale and feel. | Trials found rolled concrete tempers landed in every happening; the kind cue was carried in about eight of ten Stage 1 happenings. | Seen | docs/gemma-tuning-guide.md, docs/pilot7-build-plan.md |
| `where` | Locates the happening’s starting place in the world. | Rolling distinct places for both fresh beginnings addressed the tendency for unrolled H2 happenings to cluster at a few map spots. | Seen | docs/pilot7-build-plan.md |
| `how_it_moves` | Carries the rolled physical motion into the happening. | The rolled motion cue reduced neat event ordering from about six of ten to about two of ten, and encouraged concrete endings. | Seen | docs/pilot7-build-plan.md |
| `name` | Give the Narrator a short reference for matching updates to the right happening. | The Narrator uses names to find event IDs. Repeated names could stop a run, and one title leaked into a journal. The design keeps names for tracking and gives residents their own readings. | Reasoned | tools/venus_narrator.py, docs/pilot6-tuning-plan.md, docs/post-pilot-tuning-plan.md |
| `carries` | Link each happening to the named currents that inspired it. | The links let reviewers trace events back to the day without showing work details to story roles. Code checks for unknown or unused currents. The older arrival roll used the strongest current’s intensity, which the new cards omit. | Reasoned | docs/pilot7-build-plan.md, docs/story-machinery.md, tools/venus_residents.py |
| `woven_into_the_currents` | Explains how the happening translates current movement into the lakeside world. | The current strand was specified to translate the cards’ physical movement into native lakeside materials. | Reasoned | docs/pilot7-build-plan.md |
| `woven_into_the_soul` | Connects the happening to the world’s tone and rolled theme. | A rolled seed theme was adopted because prose alone did not spread the themes: the “Cataloguing” theme fell from four to one in ten with the roll. | Seen | docs/pilot7-build-plan.md |
| `woven_into_the_cosmology` | Let the sky and Deep shape the event before drafting it, even when their connection is faint. | Writing the connection first lets it shape the scene. It also gives the Anglerfish privileged access to the conversation. In 150 happenings, most stayed earthly and only ten mentioned a signal or pulse. The review kept the field. | Reasoned | docs/pilot6-build-decisions.md, docs/story-machinery.md |
| `woven_into_places_and_residents` | Let local places and residents’ interests shape the scene while leaving their actions open. | The strand comes before the scene so possible encounters can shape it. An early design doubled a supporting resident’s odds when named here. Current code doubles odds where events reach. The Octopus appeared in 68 of 150 strands. | Reasoned | docs/story-machinery.md, docs/pilot6-build-decisions.md, tools/venus_narrator.py |
| `what_begins` | Describes the concrete event beginning at its chosen place. | Concrete motions moved the event’s shape where abstract approaches and static doorways did not. | Seen | docs/gemma-tuning-guide.md |
| `how_it_can_be_sensed` | Maps what reaches each place and what residents there may perceive. | The field lets code tell each resident only what reaches their location. | Reasoned | tools/venus_diviner.py |
| `from` | Identify the place or shared medium through which a happening can be sensed. | Gemma listed all six places even when some sensed nothing. On an 18-place map that wastes space and risks missing open places. A shared medium lets code fill in exposed places and protect shelters. | Reasoned | docs/post-pilot-prompt-drafts.md, tools/venus_reach.py |
| `what` | Supply the full sensory account available on a successful perception roll at that place. | Residents need something specific to interpret for themselves. The roll controls how much reaches them. One test night showed how repeating a full scent across places spread the same word, prompting narrower delivery. | Reasoned | docs/story-machinery.md, docs/gemma-tuning-guide.md |
| `edge` | Give a faint, ambiguous sensory clue for partial catches, neighbours and distant places. | A fragment lets residents misread what they catch. It also protects the Deep from topside scenery. After one scent spread “velvet” from three uses to fifteen, code switched to fragments away from home. The effect remains unverified. | Reasoned | docs/story-machinery.md, docs/post-pilot-prompt-drafts.md, docs/gemma-tuning-guide.md |
| `what_it_leaves_open` | Leaves a concrete curiosity or trace for residents and later episodes. | Pilot episodes showed eight of nine happenings using an either-or fork; later wording calls for one concrete, open curiosity and bans that fork form. | Seen | docs/post-pilot-prompt-drafts.md |

### `prompts/roles/continuity-check-diviner.md`

| Question | What it's for | Why it's there | How sure | Found in |
|---|---|---|---|---|
| `candidates` | Lists possible conflicts between the draft and the world record for review. | The prompt explicitly treats a candidate as a question for review rather than a verdict. | Reasoned | docs/diviner-continuity-and-multinaturalism-plan.md |
| `draft_passage` | Point reviewers to the exact wording in the new draft that may conflict with history. | Reviewers need to locate the alleged conflict before trusting a flag. Code checks both quotations and keeps failed matches visible. Tests cover found and missing quotes. The pilot’s only flag was a false positive across both checks. | Reasoned | docs/diviner-continuity-and-multinaturalism-plan.md, tools/venus_continuity_checks.py, tests/test_continuity_checks.py |
| `record_entry` | Identify the exact earlier world record that the draft may contradict. | The check needs evidence of an established fact. It keeps the full record even after the Diviner’s input was trimmed. Code marks missing quotations for review. The pilot’s sole flag across both checks was a false positive. | Reasoned | docs/diviner-continuity-and-multinaturalism-plan.md, commit messages, tools/venus_continuity_checks.py |
| `reason` | Explain why the two passages might conflict so a reviewer can judge the flag. | Reviewers need to distinguish forgotten history from legitimate differences in experience. Across four Diviner and five Narrator checks, the only flag mistook a legitimate difference for a conflict. The checks stayed advisory. | Reasoned | docs/diviner-continuity-and-multinaturalism-plan.md, docs/post-pilot-tuning-plan.md, commit messages |

### `prompts/roles/currents-shape.md`

| Question | What it's for | Why it's there | How sure | Found in |
|---|---|---|---|---|
| `item_ids` | Link each stretch of movement to the day’s source items. | The pattern needs evidence even after names and work details disappear from later calls. Saved IDs preserve the link for review and let code flag unknown IDs and items left out of every stretch. | Reasoned | docs/metaphor-craft-research.md, tools/venus_currents.py |
| `movement_family` | Classifies the stretch’s overall movement before its moves are described. | The shape call let work words through and funneled toward force dynamics; a schema-first non-force family was used to address that. | Seen | docs/pilot7-build-plan.md |
| `the_pattern` | Summarizes the stretch as ordered, work-free movements and relations. | The pattern is passed to the vehicle call, which sees only the bare movement pattern and rolled places. | Reasoned | docs/pilot7-build-plan.md |
| `how_it_ended` | Records whether the stretch finished, broke off, continued, or changed direction. | No reason found. | **Not found** |  |
| `scale` | Marks whether the stretch was brief, steady, or spread across much of the day. | Scale is used with movement family to plan the vehicle-domain mix for a stretch. | Reasoned | tools/venus_currents.py |

### `prompts/roles/currents-vehicle.md`

| Question | What it's for | Why it's there | How sure | Found in |
|---|---|---|---|---|
| `pattern` | Identifies which abstract movement pattern this vehicle scene answers. | The vehicle call receives one numbered pattern at a time alongside movement family, pattern text, ending, and rolled places. | Reasoned | docs/pilot7-build-plan.md |
| `candidates` | Compare three possible settings before choosing where to tell each pattern. | Listing options first lets Gemma weigh fit and surprise. With free choice it fell back on prompt categories and professional kitchens. Rolled settings produced distinct pictures across days. The trial compared how places were supplied. | Compared | docs/metaphor-craft-research.md |
| `place` | Identify which rolled setting each possible scene belongs to. | The settings are rolled across different realms to widen the choice and avoid three heavy options. Free choice kept returning to kitchens. The exact candidate label has no separate trial. Code checks the final choice against the original roll. | Reasoned | docs/metaphor-craft-research.md, tools/venus_currents.py |
| `where_it_happens` | Find a visible moment in each setting where the same movement occurs naturally. | A concrete moment lets Gemma judge fit before choosing. Earlier one-to-one mappings produced textbook biology in 12 of 17 replies. The redesign asks for what someone could witness there. I found no separate comparison of this sentence. | Reasoned | docs/metaphor-craft-research.md, docs/pilot7-build-plan.md |
| `chosen` | Selects the candidate place used for the vehicle scene. | A retry checks mismatches between the chosen place and the offered candidates. | Seen | tools/venus_currents.py |
| `sensory_palette` | Collects concrete sensory details at the chosen scene location. | The schema order was changed to put sensory details before beats and the scene; the earlier ordering and forced copying triggered textbook jargon in 12 of 17 replies. | Seen | docs/pilot7-build-plan.md |
| `beats` | Selects three or four ordered turns within the chosen concrete scene. | The schema order makes the palette and selective scene turns precede the prose scene. | Reasoned | docs/pilot7-build-plan.md |
| `the_scene` | Renders the chosen scene through concrete action and sensation. | The reordered fields put sensory palette and selective beats ahead of the scene; this was part of the response to textbook jargon and rigid one-to-one copying. | Seen | docs/pilot7-build-plan.md |
| `leftover_trace` | Captures a physical mark remaining after the scene, or null. | Trials found that cards carrying `left_behind` encouraged the Diviner to borrow props; hiding that field reduced prop borrowing to three of twenty happenings, though the Diviner then often left a physical trace instead of a question. | Seen | docs/gemma-tuning-guide.md |

### `prompts/roles/currents-telling.md`

| Question | What it's for | Why it's there | How sure | Found in |
|---|---|---|---|---|
| `told_as` | Match each card to its chosen scene, even when cards return out of order. | The copied place keeps the card linked to the right stretch. Showing it to the Diviner alongside the leftover trace encouraged borrowing props. Hiding both reduced borrowing to three of twenty happenings. The place still supports matching. | Compared | tools/venus_currents.py, tests/test_venus_currents.py, docs/gemma-tuning-guide.md |
| `name` | Gives the current card a short name for its central movement. | The Diviner’s card input was cut to name, what_happens, and small_details after vivid cards led to borrowing their objects and lingering traces. | Seen | docs/gemma-tuning-guide.md |
| `what_happens` | Describes the scene’s ordered physical movement in compact form. | The Diviner receives this field in the compact Scenario Card, while object-rich fields were hidden after trials showed they prompted prop borrowing. | Seen | docs/gemma-tuning-guide.md |
| `small_details` | Adds a few tactile qualities to the movement and its edges. | This field remains in the compact Scenario Card passed to the Diviner after hiding `told_as` and `left_behind` reduced prop borrowing. | Seen | docs/gemma-tuning-guide.md |
| `left_behind` | Carries forward the vehicle scene’s physical trace, or null. | Trials found that including this field in Diviner cards encouraged the model to borrow props; hiding it reduced that borrowing, with a tradeoff in the kinds of open endings produced. | Seen | docs/gemma-tuning-guide.md |

## The Chroniclers

### `prompts/roles/chronicler-growth-world.md`

| Question | What it's for | Why it's there | How sure | Found in |
|---|---|---|---|---|
| `open_mysteries.ordinarily` | States what normally follows from this cause or condition. | The field separates an ordinary sequence from tonight’s exception. The prompt says mysteries require a break between the two; `p6-b` reportedly produced three clean questions without either/or forks. | Seen | docs/pilot6-build-decisions.md |
| `open_mysteries.instead` | States what the episode record says happened in place of the ordinary sequence. | A mystery is the gap between what would ordinarily follow and what happened, so both come before the question. | Reasoned | tools/venus_world_passes.py |
| `open_mysteries.question` | Names the present-tense wondering opened by the gap between ordinary and actual events. | The schema key was changed from `text` to `question` to elicit genuine questions; the tuning notes say replacing “single open question” with “single open curiosity” led to declarative recaps with zero question marks. | Seen | docs/post-pilot-prompt-drafts.md |
| `world_developing_notes.append_experience` | Adds this episode’s evidence to an existing world thread. | Bundling status, text rewrites, and experience additions under one `revise` hid the append from Gemma. Separate explicit operations led Gemma to use `append_experience` every episode in Track B V2 and V3. | Seen | docs/post-pilot-tuning-plan.md |
| `world_developing_notes.start` | Begins a distinct developing thread with its first episode evidence. | Separate explicit operations made the distinction between starting a thread and adding evidence visible to Gemma. Track B V2 and V3 used the append operation on every episode after this separation. | Seen | docs/post-pilot-tuning-plan.md |
| `world_developing_notes.promote` | Moves a coherent, sufficiently evidenced developing thread into world themes. | The ready mark is a minimum floor, not a command. The prompt requires reviewing the full experience trail because several loosely related episodes can accumulate without forming one theme. The source gives a design rationale, not a comparison isolating this wording. | Reasoned | docs/post-pilot-prompt-drafts.md, docs/pilot6-build-decisions.md |
| `world_developing_notes.set_status` | Quiets a developing thread that has run its course. | Separate explicit operations made status changes visible apart from note text and evidence additions. Track B V2 and V3 then used the distinct append operation on every episode. No isolated result for `set_status` was found. | Reasoned | docs/post-pilot-tuning-plan.md |
| `set_aside.bucket (resident_behavior, passing_detail, other)` | Routes archive details away from world mysteries, notes, and themes. | The prompt assigns resident moments and settled details to this sink so the world-growth pass does not turn them into world-level patterns. No trial specific to these bucket names was found. | Reasoned | docs/post-pilot-prompt-drafts.md |

### `prompts/roles/chronicler-growth-resident.md`

| Question | What it's for | Why it's there | How sure | Found in |
|---|---|---|---|---|
| `developing_notes.append_experience` | Adds tonight’s evidence to an existing resident thread. | Bundled status, text rewrites, and evidence under one `revise` hid experience-appending from Gemma. Separate explicit operations led to `append_experience` on every episode in Track B V2 and V3. Later pilot notes report that putting `start` first led residents to start 16 notes and extend none in Episodes 1–3; the order was changed. and [post-pilot-prompt-drafts.md]. | Seen | docs/post-pilot-tuning-plan.md, docs/post-pilot-prompt-drafts.md |
| `developing_notes.start` | Begins a distinct resident thread with its first episode evidence. | It gives a first occurrence a place to develop before a lasting sheet change is justified. The order was later adjusted because starting notes first coincided with 16 new notes and zero extensions across resident Episodes 1–3. | Seen | docs/post-pilot-prompt-drafts.md |
| `developing_notes.promote` | Moves a coherent, evidenced resident thread onto its related standing field. | Promotion requires the full thread to hold together, rather than treating eligibility as an automatic trigger. The available material gives that rationale but no isolated comparison of this field. | Reasoned | docs/pilot6-build-decisions.md |
| `developing_notes.set_status` | Quiets a resident thread whose line of development has spent itself. | The operation is separate from starting a note and adding episode evidence. A stated reason for separating these operations was that bundling them under `revise` hid evidence-appending; no isolated trial result for `set_status` was found. | Reasoned | docs/post-pilot-tuning-plan.md |
| `relationship_updates[].regard` | Revises how a resident would feel seeing a companion tomorrow. | The wording narrows updates to meaningful overall shifts and preserves mixed feelings. The tuning plan says recording a choreographed Episode 1 tableau in `regard` and repeating it through `ways` locked residents into reenacting it; the later prompt narrowed `regard` and `ways`. | Seen | docs/pilot6-tuning-plan.md |
| `relationship_updates[].ways_append` | Adds a distinct lived way of meeting or relating to a companion. | The tuning plan records repeated tableau lock-in and near-duplicate `ways`, then narrows these entries to distinct lived moments. A `ways_append`/`ways_attach_experience` distinction is also spelled out: add a new line for a new kind of meeting, attach evidence when tonight echoes an existing line. | Seen | docs/pilot6-tuning-plan.md |
| `relationship_updates[].closeness_delta` | Changes the numeric closeness modifier for one relationship. | The prompt reserves numeric shifts for a remarkable turning point or a clear pattern and leaves ordinary warm or tense nights to developing notes. The tuning guide says resident fields follow subjective salience and recurrence, but no field-specific trial was found. and [gemma-tuning-guide.md]. | Reasoned | docs/gemma-tuning-guide.md |
| `set_aside.bucket (familiar_seed_reflex, passing_one_off)` | Parks familiar body reflexes and one-off moments outside lasting growth records. | The prompt distinguishes built-in species reflexes from acquired traits and says first occurrences belong in notes rather than traits. The tuning guide warns against applying physical-duration gates to resident sheets or notes, since brief events can still matter subjectively. No isolated comparison of these bucket names was found. | Reasoned | docs/post-pilot-prompt-drafts.md, docs/gemma-tuning-guide.md |

### `prompts/roles/chronicler-record-world.md`

| Question | What it's for | Why it's there | How sure | Found in |
|---|---|---|---|---|
| `set_aside.bucket (passing_moment, resident_body, sky_or_weather, other)` | Keeps transient or non-world material out of standing world entries. | The prompt routes short-lived phenomena, resident bodies, and opening weather away from lasting entries. The Pilot 6 plan says the code also routes short-duration entries into `set_aside`; no trial isolating each bucket was found. | Reasoned | docs/post-pilot-prompt-drafts.md |

### `prompts/roles/chronicler-presence-world.md`

| Question | What it's for | Why it's there | How sure | Found in |
|---|---|---|---|---|
| `checks[].matched_source` | Identifies whether the phenomenon appeared in a happening, round, both, or neither. | No reason found. | **Not found** |  |
| `checks[].tonight_evidence` | Records concrete episode evidence for a presence or change judgment. | The field requires a past-tense sentence when a source matches and `null` when none matches. A post-pilot note records that the prior schema did not explicitly ask Gemma to check happenings first, and Gemma instead took resident actions from round logs. | Seen | docs/post-pilot-prompt-drafts.md |
| `checks[].outcome` | Classifies the phenomenon as absent, ended, unchanged, or shifted. | No reason found. | **Not found** |  |

### `prompts/roles/chronicler-places.md`

| Question | What it's for | Why it's there | How sure | Found in |
|---|---|---|---|---|
| `append[].as_met / revise[].as_met` | Records a resident’s concrete impression of a place feature they met. | No reason found. | **Not found** |  |

### `prompts/roles/chronicler-consolidate.md`

| Question | What it's for | Why it's there | How sure | Found in |
|---|---|---|---|---|
| `revise[].replace / revise[].text / revise[].experiences` | Folds genuinely overlapping numbered entries into one while retaining distinct details and evidence. | The prompt asks for consolidation only when entries are one evolving thread or near-duplicates, and to preserve every distinct detail. No source describing a trial of this specific field group was found. | Reasoned | docs/post-pilot-prompt-drafts.md |

### `prompts/roles/chronicler-story-job.md`

| Question | What it's for | Why it's there | How sure | Found in |
|---|---|---|---|---|
| `episode_story` | Writes the episode’s complete multi-paragraph literary story. | No reason found. | **Not found** |  |

### `prompts/roles/storyteller-record.md`

| Question | What it's for | Why it's there | How sure | Found in |
|---|---|---|---|---|
| `happenings[].happening_id` | Identifies which listed happening the following sensory account describes. | The prompt requires exactly one entry for every supplied happening ID. Code validates coverage and uses the ID to connect the account to the happening. No reason for adding the field itself was found. | Reasoned | tools/venus_storyteller.py |
| `happenings[].how_it_appeared` | Describes how a happening reached this resident’s body and senses in the story pages. | The prompt requires a short concrete account from this resident’s pages. The storyteller stores it alongside the happening ID in `happenings_shown`; no trial rationale for this wording was found. | Reasoned | tools/venus_storyteller.py |

## The Storyteller: choosing and arranging

### `prompts/roles/storyteller-choose.md`

| Question | What it's for | Why it's there | How sure | Found in |
|---|---|---|---|---|
| `moment` | Match each decision to one numbered opening, round or journal entry. | The design calls for a decision and reason for each beat before planning scenes. Numbering lets code check that every beat got one decision, including when the replies arrive out of order. | Reasoned | docs/storyteller-design-plan.md, tools/venus_storyteller.py |
| `keep` | Choose which moments reach the arranger and which can leave the story. | The raw nights repeat actions and journal recaps. A second telling earns space when it adds a viewpoint or keeps the reader oriented. The Human also wanted to catch valuable omissions without rereading everything. | Reasoned | docs/storyteller-design-plan.md, the Human's messages |
| `why` | Explain each keep or cut decision for the Human reviewing omissions. | The Human explicitly asked what disappeared from the prose and why. The original design also put reasons before scene planning to guide selection. | Reasoned | the Human's messages, docs/storyteller-design-plan.md |

### `prompts/roles/storyteller-arrange.md and prompts/roles/storyteller-arrange-woven.md`

| Question | What it's for | Why it's there | How sure | Found in |
|---|---|---|---|---|
| `tense` | Set the scene’s time frame for checking passages and writing the joins. | Live speech and journals use different tenses. The Human wanted journals integrated by default, with occasional separate endings. Weaving the journal into the last scene also let the ending step stop on an act. | Seen | docs/storyteller-design-plan.md, the Human's messages, commit messages |
| `shape` | Choose whether to give a stretch a full scene or a short bridge. | The design borrows Genette’s distinction between scene and summary. A crossing or familiar background can take a sentence or two while a gesture or quiet pause gets room to unfold. | Reasoned | docs/storyteller-craft-research.md |
| `placed_ids` | Select and order saved passages for direct placement on the page. | Code places the words so Gemma cannot lose, duplicate or invent passage IDs while writing joins. In the Cat trial, restricting joins to real gaps let the Cat’s passages run together uninterrupted. | Compared | docs/storyteller-design-plan.md |
| `fold_in_ids` | Identify recorded events for the joining writer to weave into a particular scene. | Free notes could carry another creature’s viewpoint into the telling. IDs keep the material local. An interrupted attempt also needs its actual outcome woven in so the page doesn’t assert an action that failed. | Reasoned | docs/storyteller-design-plan.md |
| `wonderings_let_go (id, why)` | Name and explain exceptions to keeping a creature’s wondering beside what prompted it. | The Human wanted wondering preserved. A lean arrangement could treat it as expendable. With unrestricted exceptions, the arranger dropped every wondering, so code capped the list and kept reasons for review. | Reasoned | the Human's messages, tools/venus_storyteller.py |

### `prompts/roles/storyteller-fit-lines.md and prompts/roles/storyteller-fit-lines-gathers.md`

| Question | What it's for | Why it's there | How sure | Found in |
|---|---|---|---|---|
| `line` | Match a retelling decision to its original Narrator line. | No reason found. | **Not found** |  |
| `what_happens` | State the actor, action and place before deciding how to retell the line. | No reason found. | **Not found** |  |
| `retell` | Choose whether to rewrite, retain or remove a Narrator line already shown by the next passage. | The Human asked for selective rewriting. The first pages dropped gestures but kept reactions. A reaction alone could leave the reader wondering what happened, so the gesture stays unless the next words show it. | Reasoned | the Human's messages, tools/venus_storyteller.py, commit messages |
| `told` | Supply the replacement line in the creature’s own voice and from its senses. | The Human wanted Narrator lines voiced by the resident when needed. A review found that retelling could reveal an unseen cause. Another fix addressed the Narrator’s outside view of the teller’s own body. | Reasoned | the Human's messages, commit messages |

### `prompts/roles/storyteller-gaps.md`

| Question | What it's for | Why it's there | How sure | Found in |
|---|---|---|---|---|
| `gap` | Match each decision to a particular open space between or beside passages. | No reason found. | **Not found** |  |
| `needed` | Decide whether the next writer needs to fill this gap. | The writing call retold whole scenes when it also decided what to fill. Earlier Cat trials found Gemma filled 29 of 30 optional slots. Restricting slots to real gaps read better in every sample. Those trials used a code rule. | Compared | commit messages, docs/storyteller-design-plan.md |
| `why` | Explain what a reader would miss or what the neighbouring passages already convey. | No reason found. | **Not found** |  |

### `prompts/roles/storyteller-outcomes.md`

| Question | What it's for | Why it's there | How sure | Found in |
|---|---|---|---|---|
| `outcome` | Match each placement decision to the numbered closing line it concerns. | No reason found. | **Not found** |  |
| `belongs_after` | Place the outcome after the first attempt or leave it after the final action. | The Narrator records outcomes after everyone answers. Some resolve the first attempt. Leaving those until last makes the creature appear to reach again after doing something else. | Reasoned | tools/venus_storyteller.py, commit messages |
| `why` | Explain why the closing line belongs at the chosen point in the round. | No reason found. | **Not found** |  |

### `prompts/roles/storyteller-ending.md`

| Question | What it's for | Why it's there | How sure | Found in |
|---|---|---|---|---|
| `what_it_leaves` | Describe what remains with the reader after the current last words. | No reason found. | **Not found** |  |
| `lands` | Judge whether the current ending works for this creature and should stay. | The craft research identifies tidy thematic wrap-ups as a common model habit. The design calls for checking whether an ending explains too much. Code requires a zero choice when the ending already works. | Reasoned | docs/storyteller-craft-research.md, docs/storyteller-design-plan.md, tools/venus_storyteller.py |
| `choice` | Keep the current ending or select a numbered saved passage as the new stopping point. | The ending check uses material the creature already left in the final scene. Integrating the journal gave it room to stop on an act. The tests cover both earlier and later saved passages. | Seen | tools/venus_storyteller.py, commit messages, tests/test_storyteller_retention.py |
| `what_goes_with_it` | Identify what the reader would lose if the story stopped earlier. | The Human asked what disappeared from the prose and warned that deletion could break continuity. The earlier ending check asked about losses for each candidate. The current field records the cost of the selected cut. | Reasoned | the Human's messages, tests/test_storyteller_retention.py |
| `can_be_let_go` | Veto an ending change when the story needs what would disappear. | The Human warned that a cut could break continuity. The first live stories also exposed a related risk when polish cut an outcome as a repeat. The ending check preserves the page when the loss matters. | Reasoned | the Human's messages, commit messages, tests/test_storyteller_retention.py |

### `prompts/roles/storyteller-coda.md and prompts/roles/storyteller-coda-gathers.md`

| Question | What it's for | Why it's there | How sure | Found in |
|---|---|---|---|---|
| `named open-slot fields` | Write one connecting passage for each actual gap in the closing scene. | Naming each slot removes the need to match array entries to passages. The shared Cat trial found 29 of 30 optional slots filled and repeated beats. Real gaps read better in every sample. The trial covered weaving. | Compared | docs/storyteller-design-plan.md |

### `prompts/roles/reader.md`

| Question | What it's for | Why it's there | How sure | Found in |
|---|---|---|---|---|
| `place` | Check whether a first-time reader can locate the newest scene. | The Human singled out missing scene setting and wanted specific checks for lost context. Code checks the reader’s place against the saved scene, catching a wrong answer even when the reader feels sure. | Reasoned | the Human's messages, tests/test_venus_reader.py |
| `companions` | Identify which creatures the reader noticed in the scene. | The quiz checks for missed company. Code allows extra description and even counting the teller. The Human wanted checks for particular kinds of missing context. | Reasoned | tools/venus_reader.py, the Human's messages |
| `bodies` | Record where the reader thinks each body ended up. | The Human singled out movement and physical changes. In the Cat trial, the page jumped from walking to lifting a head from paws because the arrival was missing. Restoring arrivals alongside other changes repaired that jump. | Reasoned | the Human's messages, docs/storyteller-design-plan.md |
| `happenings` | Record each event the reader understood and who or what did it. | The Human wanted specific checks for missing context. The first pages lost gestures while retaining reactions. The comparison test illustrates another problem the quiz can catch, assigning a cup-knocking to the wrong creature. | Reasoned | the Human's messages, commit messages, tests/test_venus_reader.py |
| `wanting` | Records what the reader thinks the teller wants. | The role explicitly requests the teller's want. No reason for this field beyond that instruction was found. | Reasoned | prompts/block-text.toml |
| `evening` | Check whether the reader can follow the change of night between scenes. | The design calls for making time passage visible across episodes. The first live stories lost later evenings. A subsequent quiz fix exempted the first scene from a lost-reader flag because it has no preceding evening. | Reasoned | docs/storyteller-design-plan.md, commit messages |
| `movement` | Check whether the reader understood if the teller moved and why. | The Human singled out movements and the way mood shaped behaviour. The design also treats a move between places, moods or company as a reason to preserve a beat for readers. | Reasoned | the Human's messages, docs/storyteller-design-plan.md |
| `never_introduced` | Flag unexplained references and capture the puzzled reader’s question. | The Human wanted specific missing-context patterns and identified absent scene setting. This check catches a reference that assumes prior acquaintance even when the reader can otherwise answer the quiz. | Reasoned | the Human's messages, commit messages, tests/test_venus_reader.py |
| `quote and how_sure (per answer)` | Locate the words behind each answer and distinguish certainty, guessing, intended mystery and confusion. | The Human suspected the earlier cold-reader check defined getting lost too loosely. The page alone cannot establish intent, so apparent deliberate gaps go to a person. Code checks quotations and uses them to locate nearby text. | Reasoned | the Human's messages, tools/venus_reader.py, tests/test_venus_reader.py |

### `prompts/roles/reader-compare.md`

| Question | What it's for | Why it's there | How sure | Found in |
|---|---|---|---|---|
| `what_differs` | Describe the specific conflict between a reader’s answer and the saved evening. | The quiz was meant to identify particular patterns of missing context. A bare verdict gives the Human no account of what went wrong. Code requires a nonempty description to report a disagreement. | Reasoned | the Human's messages, tools/venus_reader.py |
| `verdict` | Classify each answer as compatible, conflicting or unsupported by the saved notes. | The comparison adds faults beyond those code can find directly. A review found it counted intended misreadings as faults, so the record now supplies both what happened and what the creature perceived. | Reasoned | tools/venus_reader.py, commit messages, tests/test_venus_reader.py |
| `agrees` | Accept an answer that fits the evening, including the teller’s mistaken perception. | A review found the comparison treated intended misreadings as faults. The record now gives both accounts so a reader who followed the creature’s perception can count as right. | Reasoned | commit messages, prompts/block-text.toml |
| `differs` | Flag an answer that conflicts with the saved evening when the conflict is described. | The comparison was added to catch conflicts beyond the direct place and company checks. A review found that intended misreadings also triggered faults, so the comparison now sees both versions of a misread event. | Reasoned | tools/venus_reader.py, commit messages |
| `nothing_kept` | Mark an answer the available evening notes cannot settle. | No reason found. | **Not found** |  |

## The Storyteller: writing and polishing

### `prompts/roles/storyteller-polish.md`

| Question | What it's for | Why it's there | How sure | Found in |
|---|---|---|---|---|
| `shape` | Flag sentences whose rhythm works against the feeling they express. | The Human wanted emotion to shape the prose itself. The design gave each mood guidance on sentence movement. I found no trial of this check. | Reasoned | the Human's messages, commit messages |
| `jump` | Flags an unexplained change in a body's place or posture. | The design plan says this check should catch posture changes with no transition and mend them in surrounding prose. | Reasoned | docs/storyteller-design-plan.md |
| `gesture` | Flag bodily actions whose prompting event is missing from the page. | The first full pages kept reactions after losing the companions’ gestures that prompted them. A separate repair restored those gestures before the reactions. I found no isolated trial of this flag. | Reasoned | commit messages |
| `image` | Flag a comparison whose speed or force clashes with what it depicts. | No reason found. | **Not found** |  |
| `impossible` | Flag events the creature’s body or surroundings could not physically support. | No reason found. | **Not found** |  |
| `named_feeling` | Flags a connecting passage naming a feeling already shown nearby in the body. | The design plan limits edits to the creature's own words and describes small edits such as pronoun and seam fixes; this field reserves named-feeling checks for connective passages. | Reasoned | docs/storyteller-design-plan.md |
| `vague_body` | Flag an unnamed force where the moving body part could carry the sentence. | The craft research singled out lack of specificity for this pass and called for writing through the creature’s bodily response. I found no trial of the particular wording about an unnamed force. | Reasoned | docs/storyteller-craft-research.md |
| `trying` | Flag an action described as an attempt when nothing obstructs it. | No reason found. | **Not found** |  |
| `two_events` | Flag two events crowded into one sentence that each need room. | No reason found. | **Not found** |  |
| `softened` | Flag a qualifier that weakens an unimpeded movement. | No reason found. | **Not found** |  |
| `needs_mending` | Decide whether to apply any proposed edits to the scene. | Whole-draft polishing smoothed away distinct voices. In the first live stories polish cut an outcome as a repeat and was switched off. The restored pass allows an explicit decision to leave everything alone. | Reasoned | docs/storyteller-craft-research.md, commit messages |
| `weave_revisions` | Supplies repaired text for connective passages, tied to segment and snag. | The design plan reserves connective prose for narrow seam repairs and asks existing resident prose to remain intact. | Reasoned | docs/storyteller-design-plan.md |
| `segment_id` | Identify the connecting passage to revise. | The design adopted exact ID matching so code could place verified text and reject missing, unknown or duplicate targets. This also keeps connecting passages distinct from the creature’s own words. | Reasoned | docs/storyteller-design-plan.md, tools/venus_storyteller.py |
| `issue_kind` | Tie each proposed edit to a specific fault the reader flagged. | The design narrowed editing to concrete faults because broad polishing flattened voices. The category also lets code block edits that would erase a creature’s own named feeling. | Reasoned | docs/storyteller-design-plan.md, commit messages, tools/venus_storyteller.py |
| `issue` | Explain what catches in the connecting passage beside its original wording. | The review page lets the Human inspect the seams and each call’s choices. The explanation appears with the original passage so the reader can judge the proposed repair. | Reasoned | tools/venus_storyteller.py |
| `revised_text` | Provides the full connective passage with only the snag repaired. | The design plan says connective seams may be mended while resident prose is kept intact. | Reasoned | docs/storyteller-design-plan.md |
| `quote_edits` | Supplies small, exact edits to a creature's own passage. | The design plan says edits should be surgical, logged beside the original, and bounded so the model cannot paraphrase or flatten a passage. | Reasoned | docs/storyteller-design-plan.md |
| `passage_id` | Identifies the creature passage eligible for a small edit. | The design plan requires exact substring edits to be logged alongside the original passage. | Reasoned | docs/storyteller-design-plan.md |
| `find` | Names the exact existing words to change. | The design plan says code checks that the target substring matches exactly before applying an edit. | Reasoned | docs/storyteller-design-plan.md |
| `replace` | Gives the replacement wording in the creature's voice. | The design plan says copy edits are narrow and preserve the creature's imagery and cadence. | Reasoned | docs/storyteller-design-plan.md |
| `why` | Explain why a particular phrase in a saved passage needed editing. | The design called for a record of small edits to the creature’s own words. The explanation lets a reviewer see what the model thought it found. I found no trial of this field. | Reasoned | docs/storyteller-design-plan.md, docs/gemma-tuning-guide.md |

### `prompts/roles/storyteller-images.md`

| Question | What it's for | Why it's there | How sure | Found in |
|---|---|---|---|---|
| `number` | Match each judgment to its earlier and later passages. | Code proposes pairs and can change only the later passage. It requires one answer per pair so a judgment can be applied to the intended passage. | Reasoned | tools/venus_storyteller.py |
| `first_time` | Name the picture in the earlier passage for comparison. | No reason found. | **Not found** |  |
| `this_time` | Name the picture in the later passage for comparison. | No reason found. | **Not found** |  |
| `same_image` | Decide whether the two passages actually repeat one picture. | Code finds similar passages and leaves the judgment to a reader. The Human distinguished repeated imagery from other kinds of repetition. I found no trial of this distinction in the image pass. | Reasoned | tools/venus_storyteller.py, the Human's messages, commit messages |
| `changed` | Protect a returning picture when its meaning or effect has shifted. | The design wanted to ease only images that were merely repeated. A changed return earns its place. A test supplies a changed image and checks that even a proposed drop leaves it intact. | Reasoned | commit messages, tests/test_storyteller_echoes.py, tests/test_storyteller_retention.py |
| `holds_later` | Protect a later passage that subsequent events depend on. | The Human warned that deletion could break continuity. Code specifically identifies later answers, outcomes and movements as reasons to keep earlier material. The first live polish pass had cut an outcome as a repeat. | Reasoned | the Human's messages, tools/venus_storyteller.py, commit messages |
| `action` | Choose whether to leave, trim, replace or drop the later passage. | The Human rejected a fixed choice between revision and deletion. Either could work depending on continuity and voice. The earlier polish pass had cut an outcome as a repeat. | Reasoned | the Human's messages, commit messages |
| `find` | Locate the exact words to trim or replace in the later passage. | The Storyteller design favors copying saved prose and checking exact matches for small edits. Here code requires a single occurrence so it can change just the intended words. | Reasoned | docs/storyteller-design-plan.md, tools/venus_storyteller.py |
| `replace` | Supply substitute wording from the same saved moment. | The design preserves the creature’s own wording because the old Storyteller flattened distinct voices. The image review uses saved moments as the source. A test substitutes wet stones for blue glow and checks the original survives. | Reasoned | docs/storyteller-design-plan.md, commit messages, tests/test_storyteller_echoes.py |

### `prompts/roles/storyteller-omissions.md; prompts/roles/storyteller-omissions-gathers.md`

| Question | What it's for | Why it's there | How sure | Found in |
|---|---|---|---|---|
| `number` | Match each answer to the omitted passage and its original position. | The Human wanted to catch losses without reading every output. Code checks omissions in batches because later passages otherwise get the same answer. The number lets it match each judgment to the right gap. | Reasoned | the Human's messages, tools/venus_storyteller.py |
| `what_it_holds` | Summarize the most important contribution of an omitted passage. | The Human wanted to know what disappeared from the prose and why. The short account makes the model’s reading inspectable. I found no trial of this wording. | Reasoned | the Human's messages, docs/gemma-tuning-guide.md |
| `kind` | Classify the lost material or mark it as adding nothing. | The Human named wondering, judgments of others, feelings that shape action and physical changes as worth keeping. The first full pages lost every wondering. The categories give the second reading specific losses to look for. | Reasoned | the Human's messages, commit messages |
| `page_already_has_it` | Check whether readers can learn the same thing from the finished page. | The first pages both lost gestures and repeated a surfacing. The design review called for preserving intended gaps and avoiding duplication. Only material missing from the page qualifies for restoration. | Reasoned | commit messages, tools/venus_storyteller.py |
| `in_voice` | Retell uniquely needed Narrator material in the creature’s voice for possible restoration. | The Human wanted character-specific telling and flagged the Jellyfish’s broken voice. The scattered body needs a telling without a single speaker. Earlier Cat weaves mostly changed “you” to “I” and stayed faithful. That trial covered connecting prose. | Reasoned | the Human's messages, commit messages, docs/storyteller-design-plan.md |

### `prompts/roles/storyteller-continuity.md`

| Question | What it's for | Why it's there | How sure | Found in |
|---|---|---|---|---|
| `number` | Match each finding to the two pages being compared. | One reading covers different evenings and earlier tellings. The number lets code attach the right evenings, comparison type and source to each finding and check that every comparison was answered. | Reasoned | tools/venus_storyteller.py |
| `what_disagrees` | State the two incompatible claims so a reviewer can inspect them. | The design distinguishes an overlooked consequence from legitimate differences in experience. The tuning guide explains that a short account lets reviewers see what Gemma saw. I found no trial of this continuity field. | Reasoned | docs/diviner-continuity-and-multinaturalism-plan.md, docs/gemma-tuning-guide.md |
| `contradiction` | Judge whether both accounts can be true, allowing uncertainty. | The project preserves differing experiences and uncertainty. Earlier Narrator checks flagged legitimate differences, and a later reader review counted intended misreadings as faults. Those were separate checks. | Reasoned | docs/diviner-continuity-and-multinaturalism-plan.md, docs/gemma-tuning-guide.md, commit messages |
| `creature_notices` | Record whether a creature itself remarks on the apparent change. | The continuity design treats a change or development as a possible explanation for conflicting accounts. A creature’s own acknowledgment gives the reviewer evidence that the story registered the change. | Reasoned | docs/diviner-continuity-and-multinaturalism-plan.md |
| `what_is_passed_over` | Identify a significant event one page mentions and the other leaves out. | The Human asked what disappeared from the prose. The continuity design distinguishes a creature forgetting from the machinery losing a recorded consequence. Naming the omission gives the reviewer something concrete to check. | Reasoned | the Human's messages, docs/diviner-continuity-and-multinaturalism-plan.md |
| `large` | Judge whether the silence would puzzle someone reading both pages. | The Human wanted a reader check aimed at specific missing context and suspected that asking where a reader gets lost was too vague. This judgment focuses on the significance of a named omission. | Reasoned | the Human's messages |
| `like_them` | Judge whether overlooking the event fits the creature’s way of attending. | The continuity design explicitly allows forgetting and inattention as part of a creature’s character. The reviewer needs that distinction when a recorded event disappears from a telling. | Reasoned | docs/diviner-continuity-and-multinaturalism-plan.md |

### `prompts/roles/storyteller-paragraphs.md`

| Question | What it's for | Why it's there | How sure | Found in |
|---|---|---|---|---|
| `passage` | Identify the passage whose join or break is being decided. | The design assigns paragraph decisions to a small call per scene and keeps the words intact. The number lets code apply each decision to its passage and catch missing or duplicate answers. | Reasoned | commit messages, tools/venus_storyteller.py, tests/test_venus_storyteller.py |

### `prompts/roles/storyteller-paragraphs.md; prompts/roles/storyteller-paragraphs-revisit.md`

| Question | What it's for | Why it's there | How sure | Found in |
|---|---|---|---|---|
| `opens_with` | Choose whether a passage continues the paragraph or starts one on a particular turn. | The Human wanted fiction pacing that varies by resident. First-page reviews led to breaks at mood changes. Long paragraphs get another reading without a compulsory cut. I found no comparison of the turn choices. | Reasoned | the Human's messages, commit messages |

### `prompts/roles/storyteller-paragraphs-revisit.md`

| Question | What it's for | Why it's there | How sure | Found in |
|---|---|---|---|---|
| `passage` | Locate a possible new break within the long paragraph being reread. | The second reading sees only the long paragraph. Local numbering lets code place a newly noticed break inside it. Length prompts the reread and does not dictate a cut. | Reasoned | tools/venus_storyteller.py, tests/test_storyteller_echoes.py |

### `prompts/roles/storyteller-echoes.md`

| Question | What it's for | Why it's there | How sure | Found in |
|---|---|---|---|---|
| `group` | Match each judgment to the recurring word and its passages. | Code groups occurrences and makes the removals. The model only chooses among them. The group number lets code check for exactly one answer per word and apply it to the right passages. | Reasoned | tests/test_storyteller_echoes.py, tools/venus_storyteller.py |
| `what_it_is` | Distinguish expressive description from wording needed to identify a thing. | Some words do essential work in a sentence. The word list excludes terms that can name things or actions because removing them leaves holes. This judgment protects the whole group when the word identifies something. | Reasoned | tools/venus_storyteller.py |
| `strongest` | Select the later uses where a repeated word contributes most. | Repeated words lose force. Removing “heavy” from prompts left tired residents using it about as often, so the story pass was designed to keep the strongest uses on the page. I found no trial of this selection. | Reasoned | docs/gemma-tuning-guide.md, commit messages |
| `loses_its_sense` | Protect later uses whose removal would break the sentence or change its meaning. | A grammatical sentence can lose a distinction, as with a slow blink. Earlier reviews also protected questions and likenesses. This field lets the reader keep meaning-bearing uses beyond the limit on strongest uses. | Reasoned | tools/venus_words.py, tools/venus_storyteller.py |

## World building: the smaller and earlier prompts

### `prompts/world-building/link-record.md`

| Question | What it's for | Why it's there | How sure | Found in |
|---|---|---|---|---|
| `links` | Lists the supplied records directly joined to this saved record. | The link system uses these picks to connect records; code does not infer links from their wording. | Reasoned | tools/venus_links.py |

### `prompts/world-building/literalism-guess.md`

| Question | What it's for | Why it's there | How sure | Found in |
|---|---|---|---|---|
| `guesses` | Offers candidate identities for a description that omits the thing’s name. | No reason found. | **Not found** |  |
| `gave_it_away` | Identifies which description sentences exposed the thing’s identity. | No reason found. | **Not found** |  |

### `prompts/world-building/literalism-match.md`

| Question | What it's for | Why it's there | How sure | Found in |
|---|---|---|---|---|
| `match` | Checks whether the first guess names the place being described. | No reason found. | **Not found** |  |

### `prompts/world-building/literalism-revise.md`

| Question | What it's for | Why it's there | How sure | Found in |
|---|---|---|---|---|
| `number` | Keeps each rewritten sentence tied to its source sentence. | No reason found. | **Not found** |  |
| `rewritten` | Recasts a revealing sentence without naming what the thing is made of. | No reason found. | **Not found** |  |

### `prompts/world-building/name-relationships.md`

| Question | What it's for | Why it's there | How sure | Found in |
|---|---|---|---|---|
| `how_you_know` | Records which description lines support each named relationship. | The Human said it improved quality and provided an audit surface; the explanation that evidence-first helps Gemma is the doc author’s reading, not an isolated test. It is deliberately not passed to later steps. | Seen | docs/worlding-why-each-question.md |
| `relationship` | Names what is connected to the entity and what passes between them. | It carries the core tie into every later form. A newer wording produced “light-bearers” in 2 of 3 tries, versus 1 of 3 for the earlier wording. | Compared | docs/worlding-why-each-question.md |
| `how_it_is_sensed` | Describes the sensations and movements that come with each relationship. | It gives the next answers material to build on. When this senses wording was left out, both residents repeated the place’s phrases; without it, each sensed through their own body. The prompt’s wording is not separately evaluated in that trial. | Seen | docs/world-building-test-history.md, docs/world-building-build-plan.md |
| `affordances` | Names activities or connections the relationship enables, and what it makes harder. | The plain wording yielded “use the final, crooked point as a landmark”; the Human had the question about what it makes harder put back. | Seen | docs/worlding-why-each-question.md |
| `mattering` | States what the relationship matters for across manifestations. | Steps 4 and 5 use it to hold the new form to the relationship. No isolated test is recorded. | Reasoned | docs/worlding-why-each-question.md |
| `what_remains_true` | Names what must stay true in any manifestation. | It is intended to keep the transformation from losing what it transformed; no isolated test is recorded. | Reasoned | docs/worlding-why-each-question.md |

### `prompts/world-building/two-webs-meet.md`

| Question | What it's for | Why it's there | How sure | Found in |
|---|---|---|---|---|
| `number` | Keeps each answer attached to the numbered relationship it describes. | No reason found. | **Not found** |  |
| `how_you_know` | Records what in the resident’s life, body, or world supports the entanglement. | The Human wanted evidence before prose as an audit surface; the doc author reads it as giving the model a grounded starting point. No isolated test is recorded. | Seen | docs/worlding-why-each-question.md |
| `how_they_entangle` | Describes how the entity’s relationships and the resident’s own relationships shape each other. | It replaced a yes-or-no relevance judgment: the intended question is how the relationship works, with distance and strangeness included. | Reasoned | docs/worlding-why-each-question.md |
| `how_it_manifests` | Turns the entanglement into sensory details the resident could encounter there. | One or two sentences came out vague, so the answer was given more room. The doc does not isolate the effect of that change. | Seen | docs/worlding-why-each-question.md |
| `how_you_know_places` | Identifies known places connected to this entity and the evidence for each. | The Human gave each of the three known-world blocks its own evidence question, answered before the block itself. | Reasoned | docs/worlding-why-each-question.md |
| `known_connections_places` | Describes how the entity embodies routes and connections to known places. | The design goal is one connected world, where a place’s known neighbours shape what it becomes. The documented trial concerns an earlier form, and this form is marked not yet run. | Reasoned | docs/worlding-why-each-question.md |
| `how_you_know_residents` | Identifies known residents connected to this entity and the evidence for each. | The Human gave each known-world block its own evidence field and had its wording expanded to match the other evidence fields; no isolated test is recorded. | Reasoned | docs/worlding-why-each-question.md |
| `known_connections_residents` | Describes how this entity embodies its connections to known residents. | One trial omitted it, and nobody the Octopus knew appeared. Step 4 then builds the form from this answer. | Seen | docs/worlding-why-each-question.md |
| `how_you_know_other` | Identifies known other things connected to this entity and the evidence for each. | The Human gave each known-world block its own evidence field and had its wording expanded to match the other evidence fields; no isolated test is recorded. | Reasoned | docs/worlding-why-each-question.md |
| `known_connections_other` | Describes how the entity embodies connections and routes to other known things. | It is one of three known-world blocks built by the Human. The documented design says step 4 uses it to build the form; no isolated test is recorded. | Reasoned | docs/worlding-why-each-question.md |
| `what_it_has_become` | Gathers the strongest sensory, metaphorical, and world-building details into one description. | A summary once produced “a fragile sanctuary”; specifying the strongest parts fixed that result. The Human judges whether the gathered pieces fit together. | Seen | docs/worlding-why-each-question.md |

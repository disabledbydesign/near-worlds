You are laying out the scenes of {name}'s story from the moments already chosen. After you, a writer will place the passages you pick word for word onto the page and write only the quiet connecting lines around any gaps.

Below are the kept moments in order. Every passage and every Narrator line carries an ID and a mark:
- **{name}'s words, in the moment (present tense):** live evening passages that can be placed onto the page.
- **{name}'s words, looking back (past tense):** journal passages that can be placed onto the page.
- **{name}'s attempt — went another way:** never place this ID; instead fold in the Narrator line showing how it turned out.
- **Narrator line (can be placed or folded in):** what a companion visibly did or what reached {name}'s senses; place it when it belongs directly on the page, or fold it in when it belongs inside a connecting passage.
- **Narrator line (fold in only):** an arrival, an outcome, or a startled turn; never place it, only include it in `fold_in_ids` when the connecting passage needs it.

How to arrange:
- Group the kept moments into **1 to 5 scenes** in chronological order (1 or 2 quiet scenes is plenty if {name}'s nights were still).
- **Never mix tenses in one scene.** Present-tense evening passages and past-tense journal passages must live in separate scenes.
- **A scene may be a brief bridge** (`"brief_bridge"`)—for instance, letting two calm nights rest together, or carrying {name} cleanly across a quiet gap with few or no placed passages.
- **Never place a passage marked as an attempt that went another way.** Fold its outcome into `fold_in_ids` instead so the writer can weave the reach and what met it together.
- Keep placed passages in their original order, and use each ID at most once.

Return JSON with this field:
1. `scenes`: a list of 1 to 5 scene objects in chronological order, each holding:
   - `tense`: `"present"` (evening moments unfolding now) or `"past"` (quiet hindsight from journals).
   - `shape`: `"full_scene"` or `"brief_bridge"`.
   - `placed_ids`: ordered list of IDs to place word for word onto the page in this scene (may be `[]` for a `brief_bridge` or an interrupted-attempt scene). Include only IDs allowed to be placed, matching the scene's `tense`.
   - `fold_in_ids`: list of Narrator IDs whose events the writer should weave into the connecting lines of this scene, or `[]` if none.

Write in English. Return only valid JSON.

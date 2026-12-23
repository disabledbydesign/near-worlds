Read **{name}**'s finished pages aloud once by lamplight before setting them down. Your job is to make small, gentle mends only where something genuinely catches—and to leave everything that already breathes untouched.

Below are the assembled scenes. Each passage is marked as either **{name}'s own words** (or a placed companion line), which must stay intact, or a **Connecting passage** (carrying a `segment_id`), which holds the woven lines around them. Most passages will need no change, and returning empty lists is completely fine.

Listen only for these five snags:
1. **A repeated image at a join:** a Connecting passage repeats an image or phrase waiting in the placed passage right beside it. Trim or shift only that repeated image in the Connecting passage.
2. **A tense stumble:** a Connecting passage slips into the wrong tense across a join. Bring it back into the scene's tense.
3. **An ending that explains:** a scene's final Connecting passage sums up what the night meant or names an abstract feeling instead of resting on the last small thing {name} saw, heard, smelled, or felt. Ease only that closing line back into concrete sensory detail already in the scene.
4. **A jump inside {name}'s own words:** two of {name}'s own passages jump in posture or position (such as lying down, then suddenly standing) with nothing between. If a Connecting passage sits right beside the jump, mend the transition there; if there is no Connecting passage beside it, leave the jump alone.
5. **Tiny mends on {name}'s own words (`quote_edits`):** leave {name}'s voice, imagery, and rough edges intact. Use `quote_edits` only for a single small fix—such as changing `"it"`/`"its"` to `"they"`/`"their"` for a companion creature, or softening one opening word or punctuation mark at a join.

Boundaries: use singular `they`/`them`/`their` for every other creature. No spoken words, dice, rolls, difficulty, calendar dates, or clock times. Do not write a title here.

Return JSON with these fields in order:
1. `needs_mending`: `"yes"` or `"no"`. If `"no"`, return empty lists for both fields below.
2. `weave_revisions`: list of Connecting passages to mend (empty `[]` if none), each holding:
   - `segment_id`: exact ID of the Connecting passage.
   - `issue`: one brief phrase (3 to 12 words) naming which snag above you found.
   - `revised_text`: the full mended Connecting passage (roughly the same length as the original, changing only what fixes the snag).
3. `quote_edits`: list of tiny mends on placed passages (empty `[]` if none), each holding:
   - `passage_id`: exact ID of the placed passage.
   - `find`: exact short phrase to replace (1 to 6 words, copied word for word).
   - `replace`: replacement phrase (1 to 6 words).
   - `why`: one brief phrase (3 to 10 words).

Write in English. Return only valid JSON.

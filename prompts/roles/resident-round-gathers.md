Write this round for {name}, staying strictly inside what reached its senses and what this body and its parts can physically do.

Return JSON with:

{place_answer_field}- `meanwhile`: how the starting mood sits in this body right now, alongside any quiet ongoing habit. One or two sentences.
{before_notices_fields}- `notices`: an array with one object per numbered thing that reached the body above (empty array `[]` if nothing unusual arrived). Each object has:
  - `notice`: its integer number.
  - `how_i_read_it`: what the body and senses take this to be, and what seems to be happening here. One to three sentences.
  - `what_i_wonder`: one open-ended question this wakes—asking what is behind what arrived or what would happen if the body acted on it—something to go and find out, or keep turning over. One sentence.
- `what_crosses_my_mind` *(only when `notices` is empty)*: something in this place, about a companion here, or lingering from earlier that pulls at attention right now, and which way the body leans in answer. One or two sentences.
- `from_elsewhere` *(only when something reached this body from elsewhere above)*: how that faint sign, passing trace of a companion, or distant hint lands in the current mood and body—whether it pulls the body away from here, or barely tugs where it rests. One or two sentences.
- `do_i_follow` *(only when something reached this body from elsewhere above)*: choose `"follow"` to leave this place and head toward that sign, go looking for that companion, or drift toward that hint; choose `"stay"` to remain here and let it pass.
- `journey_choice` *(only when currently on the way somewhere)*: choose `"continue"` to keep moving along the way toward the destination, `"linger"` to pause and stay here with whatever arrived, or `"turn_aside"` to head somewhere else instead.
{before_action_fields}- `how_it_feels_in_me`: the feeling this moment has stirred in the body, and the part where it sits. One sentence.
- `how_my_body_shows_it`: what that part does with the feeling, plainly enough for someone nearby to see or brush against. One sentence, with the part doing the moving.
- `what_it_makes_me_want`: which way the feeling pulls the body this very moment. One sentence.
- `what_i_do`: what this body does about that pull this round—going with it, or turning another way—including shifting within this place or drawing closer to someone already here—written straight into physical movement, leaving how anyone else or the world answers to them. When `"follow"` is chosen in `do_i_follow`, show the body actually setting out that way; when `"stay"` is chosen, stay with what is happening here. Keep every movement faithful to how {name} communicates and moves. A few sentences.
- `move_to`: `null` when staying in the current place—including shifting about within it or drawing closer to someone already here (keep local shifts in the body-movement lines above)—or when `"continue"` is chosen to keep moving along the current journey. When leaving this place for somewhere else (including when `"follow"` is chosen in `do_i_follow`, or `"turn_aside"` on a journey), describe where the body is heading in its own words, uncertainty included: toward another place, toward the sign or hint that pulled at it, drifting off in some direction past the known edges, or going off to find someone not here (naming whom and where to look). Arrival is decided by the narrator, not here.
{after_action_fields}

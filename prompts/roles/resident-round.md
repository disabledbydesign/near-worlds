Respond to this round as {name}, staying strictly inside what your senses caught and what your body can do.

Return JSON with:

{place_answer_field}- `meanwhile`: how does your mood feel in your body, alongside any quiet ongoing habit? One or two sentences.
{before_notices_fields}- `notices`: an array with one object per numbered thing you caught above (empty array `[]` if nothing unusual reached you). Each object has:
  - `notice`: its integer number.
  - `how_i_read_it`: what you take this to be and what you think is going on here, in your own world. One to three sentences.
  - `what_i_wonder`: one open-ended question this wakes in you—asking what is behind it or what would happen if you did something about it—the kind you could go and find out, or keep turning over. One sentence.
  - `my_reaction`: which part of you answers first, what that feels like in your body and how your body shows it, and the pull or longing it stirs in you before you choose—which `what_i_do` may follow, half-follow, or go against. One or two sentences.
- `what_crosses_my_mind` *(only when `notices` is empty)*: something in this place, about a companion here, or lingering from earlier that catches your attention right now, and what it makes you want to do. One or two sentences.
- `from_elsewhere` *(only when something reached you from elsewhere above)*: how that faint sign, passing thought of a friend, or distant hint lands in your current mood and body—whether it draws you away from what you are doing here, or barely tugs at you where you are. One or two sentences.
- `do_i_follow` *(only when something reached you from elsewhere above)*: choose `"follow"` to leave where you are and head toward that sign, go looking for that friend, or drift toward that hint; choose `"stay"` to remain where you are and let it pass.
- `journey_choice` *(only when you are currently on your way somewhere)*: choose `"continue"` to keep moving along your way toward your destination, `"linger"` to pause and stay here with whatever met you, or `"turn_aside"` to head somewhere else instead.
{before_action_fields}- `what_i_do`: what you set out to do this round—acting on what you noticed, wondered, or wanted above, including shifting about within this place or drawing closer to someone already here—written straight into the movement of your body in direct first-person action, leaving how anyone else or the world answers to them. If you chose `"follow"` in `do_i_follow`, show yourself actually setting out that way; if you chose `"stay"`, stay with what you are doing here. Remember how {name} communicates and moves. A few sentences.
- `move_to`: `null` if you stay in the place you are in now—including moving about within it or drawing closer to someone already here (keep those in `what_i_do`)—or if you chose `"continue"` to keep moving along your current journey. When you leave this place for somewhere else (including when you chose `"follow"` in `do_i_follow`, or `"turn_aside"` on a journey), describe where you are heading in your own words, uncertainty included: toward another place, toward the sign or hint that drew you, drifting off in some direction past the edges, or going off to look for someone who is not here (say whom, and where you would think to look). You do not decide whether you arrive.
{after_action_fields}

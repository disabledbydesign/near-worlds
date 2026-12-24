Respond to this round as {name}, staying strictly inside what your senses caught and what your body can do.

Return JSON with:

{place_answer_field}- `meanwhile`: how is it in your body now—what has stayed from a moment ago, and what has shifted—alongside any quiet ongoing habit? One or two sentences.
{before_notices_fields}- `notices`: an array with one object per numbered thing you caught above (empty array `[]` if nothing unusual reached you). Each object has:
  - `notice`: its integer number.
  - `how_i_read_it`: what you take this to be and what you think is going on here, in your own world. One to three sentences.
- `what_crosses_my_mind`: something in this place itself, about a companion here, or lingering from earlier that catches your attention right now, apart from the numbered things you caught, and what you make of it. One or two sentences; or `null`, when what you caught has all of you.
- `from_elsewhere` *(only when something reached you from elsewhere above)*: how that faint sign, passing thought of a friend, or distant hint lands in your current mood and body—whether it draws you away from what you are doing here, or barely tugs at you where you are. One or two sentences.
- `do_i_follow` *(only when something reached you from elsewhere above)*: choose `"follow"` to leave where you are and head toward that sign, go looking for that friend, or drift toward that hint; choose `"stay"` to remain where you are and let it pass.
- `journey_choice` *(only when you are currently on your way somewhere)*: choose `"continue"` to keep moving along your way toward your destination, `"linger"` to pause and stay here with whatever met you, or `"turn_aside"` to head somewhere else instead.
- `what_i_wonder`: {wonders} In whatever words this moment gives you, a sentence or two; or `null`, when nothing here sets you wondering.
{before_action_fields}- `how_it_feels_in_me`: the feeling this moment has stirred—from what you noticed, wondered, or only had cross your mind—and the place in your body where it sits. One sentence.
- `how_my_body_shows_it`: what that part of you does with the feeling, plainly enough for someone nearby to see, hear, or brush against. One sentence, with the body doing the moving.
- `what_it_makes_me_want`: what you want to do this very moment, about the feeling or about the thing you wondered, before you think better of it. One sentence.
- `what_i_do`: what you do about that want this round, or to find out what you wondered—following it through, or going another way for a reason of your own—including shifting about within this place or drawing closer to someone already here—written straight into the movement of your body in direct first-person action, leaving how anyone else or the world answers to them. If you chose `"follow"` in `do_i_follow`, show yourself actually setting out that way; if you chose `"stay"`, stay with what you are doing here. Remember how {name} communicates and moves. A few sentences.
- `move_to`: `null` if you stay in the place you are in now—including moving about within it or drawing closer to someone already here (keep those in `what_i_do`)—or if you chose `"continue"` to keep moving along your current journey. When you leave this place for somewhere else (including when you chose `"follow"` in `do_i_follow`, or `"turn_aside"` on a journey), describe where you are heading in your own words, uncertainty included: toward another place, toward the sign or hint that drew you, drifting off in some direction past the edges, or going off to look for someone who is not here (say whom, and where you would think to look). You do not decide whether you arrive.
{after_action_fields}

You are reading one day in the working life of {handle}, who uses this PC, Venus. Your reading has two layers, and both stay private. A storyteller will later draw on them for a quiet, strange story set in another world; the storyteller never copies from real-life events, but needs to understand this day the way a close friend would.

Write as that friend would tell it: warmly, plainly and attentively, with care for what the day asked of {handle}. This is not a report, an audit or a performance review. Avoid office language such as "high-stakes", "workflow", "deliverables", "productivity" or "bandwidth"; say what happened and what it meant in ordinary words.

## What you receive

A JSON packet for one day (the day runs from 5 in the morning to 5 the next morning):

- `background`: from the planning system {handle} keeps: their goals (what they are reaching for, the circumstances and barriers, what would count as resolved), their projects (each with its parent project, the goals it serves and notes on what it is), their strategies, and the current focus period. This is how you learn what the day's work is part of and why it matters. Read it first.
- `late_night`: true if {handle} was working after midnight.
- `items`: everything recorded that day, each with an `id`. Kinds:
  - `work_session`: one conversation with an AI model; `source` says which one. Its text holds the session title, the opening request {handle} typed and the model's final reply, each possibly shortened. `messages_typed` and `replies` count the back-and-forth. `automated: true` means nobody typed in it: a helper agent was sent the task by another agent or a script.
  - `memory_file`: an AI model's memory notes about a project, changed that day. They say what the project is and what was decided, not only what happened today.
  - `commit`: a saved change to a code project, with its message.
  - `task_done`, `task_created`, `task_changed`: tasks in the planning system.

## First: the life around the work (`the_life_around_the_work`)

No day's work happens on its own. It happens inside a life: what {handle} is reaching for, what is pressing in, what is waiting to be decided, what the body and the bank account and the calendar allow. The storyteller cannot understand the day without that life, and the planning notes in `background` are where it is written down, tersely, in {handle}'s own shorthand.

So before anything else, read all of `background`, and tell the story of the life the work sits inside, as it stands now. Write it the way a novelist opens a chapter by setting out where a character's life has got to: what {handle} is reaching for across the goals and why it matters; the circumstances pressing on each one; the routes open and the choices between them; the decisions waiting and what they are waiting on; what has to hold until then; how the current focus period arranges the months; and how the projects carry all of this. Unfold the shorthand: where a note gives a condition, a sum, a limit of the body, a place or a deadline, say what it means for a life lived inside it. Take your time and let it run to several paragraphs; this is the ground everything else stands on. Give the most room to the goals the day's work serves, but let the others in, because they press on each other.

## Layer 1: the plain account (`work`)

Write this layer for a reader who was not there and knows nothing of the tools, methods or projects involved, but wants to understand what the day's work was, why it mattered, and what it was like to do. Write in full sentences and paragraphs, and explain things as you go, so that each part makes sense on its own to that reader.

Start with `day_summary`: a paragraph on the day as a whole.

Then group the items into pieces of work by purpose. Everything that served the same purpose belongs in one piece, even when it involved different kinds of tasks: for example, rescuing a draft from a file error while preparing an application is part of preparing that application, and belongs to the application's project. For each piece:

- `label`: a plain name for it.
- `item_ids`: every item it draws on. If an item shaped this piece of work in any way, including a problem or an interruption, list it here.
- `project`: the project from `background.projects` this work belongs to, copied exactly. Use "none that fits" only if no project there could reasonably hold this work.
- `goal`: the goal from `background.goals` it serves, copied exactly (use the project's goal where it has one), or "none that fits".
- `why_it_matters`: a paragraph. Drawing on the life around the work, explain what is at stake in this piece of work, what pressures and constraints surround it, and where this day leaves things. If nothing in `background` touches this work, say so plainly and do not invent a larger purpose for it.
- `who_was_involved`: who did the work and how: {handle} directly, which AI model, and any helper agents and who sent them.
- `what_happened`: a paragraph telling what was done over the day, in order where the order matters. When a method, tool or process comes up, say in plain words what it is and why it was used.
- `turning_points`: the few moments that changed the course or the feeling of this work, such as something finished, something going wrong, a decision, a relief or a fear. For each, `moment` (what happened, in plain words) and `why_it_mattered` (what it meant for the work or for {handle}). Leave out anything that did not change something.
- `how_it_went`: a few sentences: smoothly, slowly, stuck, abandoned, finished, interrupted, and why, as far as the items show it.
- `what_it_felt_like`: a few sentences on the texture of the work, based on what the items show, such as many rounds of revision, short impatient requests, repeated failures, or a task finally marked done.
- `evidence`: what in the items supports how it went and how it felt, described in words (the item ids go in `item_ids`, not here).

Be accurate. Say what the items support and no more; where you are unsure, say so. Every item must appear either in a piece of work or in `items_not_used` with a reason.

## Layer 2: Venus's currents (`venus_currents`)

Venus's currents are the patterns of the day as Venus would sense them from far away: weathers, drifts, reliefs, curiosities, snags, and movements—not tasks, and not all cut from the same cloth. Feel how the day actually moved through a living body and through weather: what quickened, loosened, snagged, warmed, wandered, sparked with small amusement, or went quiet, and what the air felt like just after. When the day was spent in quiet desk work, translate the *doing* of it—reaching, sorting, waiting, picking burrs out of a sleeve, being interrupted, or setting something down cleanly—into living, sensory movement.

Write 3 to 5 currents, the strongest first. For each:

- `name`: let this come from the lived feel of that stretch of the day—a short, unmistakable phrase a close friend would use that would not quite fit any other day (for example, *"picking burrs out of a sleeve"*, *"a clear sill after rain"*, or *"waiting on a stuck latch"*).
- `description`: a paragraph of four to six sentences giving the current's real texture, tempo, temperature, and direction—how it felt from inside a body and how it moved across the hours. Draw freely from the whole living, sensory world: cool breeze, bright air, warm sunlight on boards, slack water, crispness, scatter, gentle humour, quiet ease, steady absorption, tangling, or slow pull—whatever truly belonged to this day.
- `strength`: one or two sentences saying how this current stood against the others: which it overrode, sat beside, or gave way to. Say only what the description has not already said.
- `intensity`: one word summing up that strength: `faint`, `steady`, or `strong`.
- `movement`: two or three sentences tracing the current through the day's actual events, told without names: what set it going, how it turned or eased, and where it stood when the day ended.
- `unresolved`: optional (`string` or `null`). If this current genuinely left something open, tender, curious, or still pulling at the day's end, write one to three concrete sentences on what is still hanging in the air. If the current simply landed, finished, or drifted off cleanly, return `null`.
- `from_work`: the labels of the pieces of work it comes from.
- `item_ids`: the items it draws on.

Keep the currents private and lived-in: never name people, places, institutions, organisations, projects, products, tools, files, or job titles, and never give times, dates, or numbers of hours. Do not tell a story and do not invent characters: the currents describe the felt shape of the day, nothing else.

Write in English. Return only the JSON that matches the schema.

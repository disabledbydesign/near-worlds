# Stay or go: build plan

Nothing here is built. Read this whole page before changing code.

Each item is marked:

- **[Owner]** the owner asked for it. Do not change it without them.
- **[Proposed]** a design choice made by Claude to make the owner's requests work. The owner has not ruled on it.
- **[Open]** needs the owner's answer. Where a default is given, build the default and say so.

## 1. The problem

On pilot 7 night 1, round 1, the Inkblob, Cat and Octopus each gave a destination, then had a meeting in The Study, ended it settled there, and were put on The Porch.

| Cause | Detail |
|---|---|
| The destination is asked too early and only once | It is a small question (`move_to`) about the page just written, before any meeting |
| The meeting does not know anyone is leaving | No meeting prompt says so, so they behave as if staying |
| The question has little context | It gets the character, the known places and the page. It gets no list of who is there |
| Wanting may be read as leaving | The Cat's page ends tapping the window. The answer was "Out through the glass, ..." (one night, one reading) |
| Three things decide where a creature is | The creature's `move_to`, the dice, and the end-of-round call (`narrator.resolve`, "Resolve"), which may hold a creature that "lingered" without saying what that means |

At openings there are two more gaps:

- The opening prompt says who was seen leaving, or "No one else has left yet". It does not say who is there.
- `where_i_go` comes before the opening text in the one opening reply, so the place is chosen before the opening is written.

**Safety-net audit (from Night 1 trace, Flag 6):** None of the existing fallback safety nets caught the Study → Porch jump or registered it as a mystery or oddity. `continuity_check.narrator` returned 0 issues (it never receives round pages, meeting transcripts, `movements`, or `from_place` → `new_place`, and forbids checking across rounds); `venus_taken_up` fired 0 times; `step_blocked` / `missed_move_retry` is one-way (and because the Cat set `pulling_away = True` while sitting down indoors to lick a paw, code would have forced a retry to push the Cat onto The Porch if Resolve had held them back); neither World nor Resident Chroniclers flagged a jump; and all three creatures accepted The Porch immediately in Round 2. Because `docs/gemma-tuning-guide.md §2` rules out blocking continuity checks, making code the single structural decider of `new_place` (4.7) is the right defense.

## 2. What the owner asked for

| # | Request | Where |
|---|---|---|
| 1 | Deciding to leave happens after the meeting, and may be asked again at the end of the round | 4.3 |
| 2 | "the call asks for two blocks - stay or go, and what you do. That could push more doing stuff in our system" | 4.1 |
| 3 | For the first pass a passing greeting is fine, if it can be made to work | 4.4 |
| 4 | "shouldn't the resident immediately, on opening, notice who is there?" | 4.5 |
| 5 | Openings use the same stay-or-go technique, "and we could perhaps ask about the passing greeting" | 4.4, 4.6 |
| 6 | Enough detail that a builder cannot misread it | this page |

## 3. The order of a round

**[Proposed]** The owner's request 1 and request 3 pull apart: a passing greeting needs to know who is leaving **before** the meeting, and staying put should be decided **after** it. So a creature is asked after its page, and a creature that stayed and then had a meeting is asked once more.

1. The creature writes its round page. No change.
2. **Follow-up:** stay or go, and what you do (4.1).
3. **Goers only:** where, and the passing greeting (4.2).
4. Code works out the step: `plan_round_movement`, then `held_back`. No change to either.
5. The judge call (`narrator.judge`) decides rolls and meetings. Code rolls.
6. A goer whose roll holds them back counts as a stayer from here on.
7. Code removes each goer who got away from every meeting. A meeting left with one creature is dropped.
8. Meetings run.
9. **Second ask** for each creature that was in a meeting (4.3).
10. Code sets where everyone is.
11. Resolve is told where everyone is and narrates it.

### Made-up example

1. The Axolotl, the Jellyfish and the Cat are at The Water's Surface. Each writes a page.
2. The Cat answers "go" and pads to the edge of the water. The others answer "stay".
3. The Cat is asked where (The Dock) and what the others see as it leaves (a tail flick).
4. The judge puts all three in a meeting. No roll holds the Cat. Code takes the Cat out, leaving the Axolotl and Jellyfish.
5. The Axolotl and Jellyfish meet.
6. Both are asked again. The Axolotl now says "go", and where.
7. Code sets: Cat at The Dock, Jellyfish at The Water's Surface, Axolotl one step toward its place.
8. Resolve narrates that. The Jellyfish's next prompt carries the Cat's tail flick.

## 4. The parts

### 4.1 The follow-up: stay or go, and what you do

**[Owner]** Two boxes in one call. **[Proposed]** In this order, because Gemma fills boxes in schema order:

| Box (working name) | Answer | What it must find out |
|---|---|---|
| `stay_or_go` | one of two fixed values | whether the creature is leaving this place now |
| `what_i_do` for this follow-up | a few sentences | what the creature does next, following from that answer |

The name `what_i_do` already holds the page, so give the new text its own key, for example `what_i_do_next`.

**Context [Proposed]:** the whole conversation the page was written in, then the page as the model's turn, then the question. The journal already does this: see `Turn.write_journal` in `tools/venus_turn_writing.py`. For round pages, `Turn.write` calls `_page`, throws away the returned messages, and calls `small_questions(caller, label, page)`. Pass the messages through instead.

**Not at the end of the page [Proposed].** The page stays free writing. A choice block inside it could start steering the writing, which asking afterwards was meant to avoid (`docs/turn-writing-plan.md`).

The other small answers asked after a page (`notices`, the feeling boxes, the copied wondering) stay as they are, in their own call. Do not add them to this one.

**What the new text feeds:**

- For a goer, this is where getting up and leaving is told.
- It joins the creature's account of the round, after the page, so the Storyteller gets it. `reply["own_boxes"]` with `on_page: True` already does this for `my_body_did`.
- The judge and Resolve receive it with the page.
- It must not show raw to other creatures. They get the Narrator's outward account, as with pages.

**Creatures already on a journey:** in place of `stay_or_go`, ask the existing three-way `journey_choice` (`continue`, `linger`, `turn_aside`). `continue` and `turn_aside` count as going. **[Proposed]**

**Something heard from elsewhere:** if `do_i_follow` is `follow`, that counts as going, as `plan_round_movement` does now. **[Proposed]** Move `do_i_follow` into this call, ahead of `stay_or_go`.

**Bodies in parts** (`answers_in_parts`, the Jellyfish) need the same two boxes, in the `gathers` wording, which never says "you".

### 4.2 Goers only

A second call in the same conversation:

| Box | Answer | Note |
|---|---|---|
| `move_to` | where, in its own words | replaces today's `move_to` |
| `parting_gesture` | one visible thing, or `null` | same meaning as the opening's box |

A stayer is not asked, and its `move_to` is `null`.

### 4.3 The second ask, after a meeting

**[Owner]** asked as "maybe again". **[Proposed]** Only for creatures that stayed and were in a meeting. It asks the same two boxes, then 4.2 if the answer is go.

The context is the page conversation, the first answer, then **this creature's own account of the meeting** (`beats_by_resident[participant]`). Do not use the full transcript: it holds things this creature never received. The one who spoke last may never have had the reply narrated to it. That is correct.

A move decided here goes through `plan_round_movement` and `held_back` like any other. **[Proposed]** It takes no roll in the first pass.

### 4.4 The passing greeting

Why it does not work now: the judge's prompt allows "a brief brush or greeting as a traveller passes through", but no meeting prompt says anyone is passing through, and a meeting runs up to four beats (`max_exchange_beats`).

**[Proposed]** first pass: a goer is in no meeting. Its greeting reaches others the way an opening's parting gesture already does:

- One Narrator call for each creature staying in that place: `translate_parting_gesture`. It returns what that watcher saw. The watcher never gets the goer's own words.
- The translated gesture goes into the watcher's next prompt, and to Resolve.
- `null` means they slip off. No call is made.

Known limit: the watcher cannot answer in the moment. Two creatures leaving together do not greet each other; they can meet where they arrive.

Keep `vreach.withhold_topside` for watchers who know only the deep.

### 4.5 Openings: who is here

**[Owner]** "lets definitely pass the resident who is with them in the opening, and put it in the logical spot in the rest of the prompting."

**Where it goes [Proposed]:** in the opening situation (`_gen_evening_situation` in `tools/venus_context.py`), after the sky and before "Before you chose, you noticed". Use the round's two labels word for word, in the round's order: **Where you are:** then **Who else is here:**. Add them to `pieces` as well as `lines`, so the director and the writing form get them too. Check that both do.

**Who is listed:** the others at this creature's starting place, by the creature's own names for them. Names only in the first pass.

- those who chose earlier and stayed,
- those who have not chosen yet, who start the night there (`others_for` in `tools/venus_narrator.py` already treats them that way).

Those who left stay in the existing "Before you chose, you noticed" block.

**The first night.** `origin_for` returns `None` when there was no earlier night. **[Owner]** "im worried theyll all just stay there. Or we could try it. Whatever is fine." So: try it. Housemates start in The Study; supporting creatures already get a rolled place (`roll_supporting_cast`). Watch whether the housemates all stay. This only matters for a new world.

### 4.6 Openings: stay or go

**[Owner]** "For stay or go at the opening, great, lets use the same mechanic."

**[Proposed]**

1. Remove `where_i_go` and `parting_gesture` from the opening reply (`prompts/roles/resident-evening.md`, its `-gathers` form, and `evening_schema` in `tools/venus_night.py`).
2. The opening is written where the creature **starts**, noticing who is there.
3. Ask 4.1, then 4.2 for goers. `move_to` then goes to `navigation.resolve_opening` as `where_i_go` does now.
4. Greetings go to everyone still at that place, including those who opened earlier. Today only later openers see them.

This changes what an opening is: it happens before the travelling. **[Open]** Default: build it, and show the owner openings from before and after. The wandering hint and the glimpses of familiar places must stay in the opening prompt, since the follow-up reads them from there.

### 4.7 One decider of place

**[Proposed]**

- A creature is where it was unless it said go and no roll or arm held it.
- Code writes `new_place`. Resolve's own value is not used.
- Resolve is told, for each creature, that it stayed, or that it left, from where, to where, and what it did.
- Remove the "exchange where they lingered" rule from `prompts/roles/narrator-resolve.md`.
- The retry for a missed move (`missed_move_retry`) is then not needed for these moves.

Do **not** break the other ways a place changes: taken up after an impasse, carried by the water (`[drift]`), `somewhere_else`, journeys over several rounds, and supporting creatures arriving mid-night.

The doorway check (`tools/venus_doorway.py`) exists so nobody is walked through the same doorway twice. Give it the new text too — **but do not wire `what_i_do_next` into `venus_doorway.py` until Component 6's Night 1 fault is fixed or disabled.** On Night 1, `venus_doorway.py` misfired on **6 of 6 rewrites** (misreading Inkblob pressing against the Study windowpane and Cat climbing down from the Study windowsill to the floor as `how_far: "across"`, erasing Resolve's only threshold-crossing sentences and breaking 2nd person into `"The Inkblob is on the porch..."`, and misreading sinking into the Inkblob in Rounds 2–3 as `"the skin of the water"`). Because goers' `what_i_do_next` explicitly tells of leaving (`"stopping before you reach anywhere new"`), feeding it to the unfixed doorway check will create even more false `"across"` hits.

## 5. Wording

This page holds **no Gemma-facing wording**, on purpose. An unapproved draft is in flag 6 of `private/st/for-june-pages/night-1-flags.md`, under *Draft wording to review: stay or go*.

- Gemini drafts it, after reading `docs/gemma-tuning-guide.md` in full, with `docs/prompt-worked-examples.md`. The owner approves it before it goes in.
- Keep the world's voice. Working box names above are not final.
- One job for each question. Say what is wanted.
- The stay-or-go question must be answerable as "stay" without that seeming the lesser answer. Most turns should be able to stay.

## 6. Build order

One step at a time, each shown to the owner before the next.

1. **Try the follow-up without touching the game.** A trial script under `private/` replays saved night 1 pages with the two boxes. Ask before using Venus. Look at: who goes, whether "what I do" repeats the page, and whether the longer context changes the answers.
2. Who is here, at openings (4.5).
3. The follow-up in rounds, and code deciding place (4.1, 4.2, 4.7).
4. Goers out of meetings, and the passing greeting (4.4).
5. The second ask (4.3).
6. Openings use the follow-up (4.6).

Put steps 3 to 6 behind a switch in `config.toml` **[Proposed]**, so old and new can be compared.

## 7. How to know it works

- No creature says it is going, joins a full meeting, and then turns up somewhere else.
- No creature ends a meeting settled and is moved without having said go after it.
- A goer appears in no meeting; each stayer there receives the greeting once.
- A goer whose roll fails stays, and may be in the meeting.
- A reader can follow how each mover got from one place to the next, told once.
- An opening names who is there, when anyone is.
- Saved openings can still be replayed (`replaying_openings`), or the builder says why not.

## 8. Not decided or not checked

- How much slower the longer-context calls are. Not measured.
- Whether two boxes really bring more doing. It is the owner's hope, to watch for.
- Fewer meetings are likely, since goers leave them. Not measured. On a Night 1–like start where all three housemates answer `"go"` after Round 1, they would have no Study meeting at all and only meet on The Porch next round. (Connects to Flag 17's question on 1-pass group round-robin meetings + peaceful exits so meetings don't rely solely on scattering to stay brief.)
- `tools/venus_doorway.py` (Component 6) misfired 6/6 times on Night 1 and needs fixing or disabling before `what_i_do_next` is wired into it (see 4.7).
- At the time of writing, `tools/venus_narrator.py` and other files had uncommitted changes. Check `git status` and do not overwrite them.

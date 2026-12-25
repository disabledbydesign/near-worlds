# Building each resident's world: build and test plan

**Start here to build this.** The design and the reasons are in [storyteller-design-plan.md](storyteller-design-plan.md) §9.10; where the two differ, ask the Human. The wording is in [world-building-prompts/](world-building-prompts/). Read [gemma-tuning-guide.md](gemma-tuning-guide.md) before changing any of it.

**In one paragraph.** When something first meets a resident (a place, a thing, a happening), the Narrator works out what is there *for them* and what it does with them, from what is between them. The resident then says what it is to them, and the Narrator carries that on. A thing that came into the world through one resident stays theirs. Another who reaches it meets something of their own, or shares it on a good roll. Places keep what is found in them.

## The founding principle (the Human)
**Whatever a resident meets, be it a place, a thing, a happening or another resident, is understood through its own relationships.** What it is for them grows from how those meet the resident's own. How it already lives in another resident's world, where that has been shared, is one of those relationships. Every mechanic that builds a world is checked against this, and it goes into `prompts/shared/ontology-multinatural.md` (approved wording, ready to copy: `world-building-prompts/ontology-multinatural.md`, and its counterpart for situated mode) once the Pilot 7 build has merged.

### The ties are shared, not the thing (the Human)
There is no fixed thing that arrives before it is found, and what is found is not free-floating either. What holds across residents is a web of ties: where it is, what it does to others and what it is joined to. World building is the moment when that web meets the web of a resident's own ties, and one has to be *translated* into the other. What the thing is comes out of that meeting.
- Anything that holds the same web will do. Something that drops it (one leaf, for what lies over a whole lake) will not.
- Between two residents, what crosses is the movement and its effect, never what it is for the other, unless they come to share it.
- **A place stays a place.** Code always uses its map name, paths and neighbours, whatever it is for a resident.
- **Repeats:** the wording now in use offers no candidates to choose between. If worlds start to repeat, compare new ones with recent ones by meaning.

## Current design, all decided by the Human unless marked *proposed*
This section is what to build. What was tried on the way is in [world-building-test-history.md](world-building-test-history.md), which is not for building from.

**1. When a world is built.** The first time a resident meets something, and again only at a meaningful change: a new event, a changed bond, or sharing another's world. Otherwise what they found is kept and carried forward.

**2. What the Narrator is given.** Code looks up saved records; no extra model call chooses them.
- **About what is met:** its own saved description, read from its one source when needed and never copied into a second file. For a place that is `seed.md`, `places.toml` and lasting changes in `ledger.json`.
- **About the resident:** see *Where ties come from*.
- **One meaning per line (the Human, 2026-12-24).** A description is written with one meaningful relationship, pattern or thing per line. Code never cuts one at a full stop or semicolon, and the model is not asked to split it. Step 1 reads places from `place-lines.toml`. *Open:* that file repeats `seed.md`, against the one-source rule above, until the seed itself is written as lines.
- **A description is not a list of ties.** A crack or a snail is not a relationship. Ties are what passes between: what this does to those who meet it, what they come to it for, what it goes with. Step 1 names them.
- **Places are tied to other places,** and what one has become for a resident shapes what its neighbour becomes. If the house is breathing, the next room is part of the same body, not another lung.

**3. Name the webs of ties, then let them meet, then transform (the Human, 2026-12-22).** This is the core of the build. Two calls, with code between them:

| Step | What it does | Sees | When |
|---|---|---|---|
| 1. Name the entity's relationships | `how_you_know`, `relationship`, `how_it_is_sensed`, `affordances`, `mattering`, `what_remains_true`; then the literalism check below | its saved description, lasting changes, what play has added | once per place or thing, then updated when its record changes |
| 2. The two webs meet | how each relationship entangles with the resident's own and manifests to them, and how the place embodies what they already know | step 1's answers without `how_you_know` or `how_it_is_sensed`; the resident's records, looked up by code; never the description or its name | first meeting, a meaningful change, or a won roll |

Both run in multinatural mode only. Situated-knowledge mode is unchanged.

- **A resident's existing world is always carried in (the Human):** step 2 is shown whatever connected places, things and residents have already become for this resident, looked up by code. A new place becomes another part of that world, not a fresh invention.
- **Step 2 asks how, never whether (the Human):** no yes/no on relevance. Distance and strangeness are relationships too. It gets every category: existing world, body, those they are close to, temperament and knowledge, memories of the place and who was there, tonight's mood, action, company and events.
- **The arriving resident is not abstracted:** tested once, it lost the Octopus, the Inkblob and the seedling. Code passes their own records. When a resident is the one being *met*, step 1 runs on them.
- **Step 1 on other kinds, one try each with only the noun changed:** strong for a thing (the seedling), good for a happening (the thud), usable for a resident being met.
- **Step 1 wording is the Human's.** Code saves `how_you_know` for us and never passes it on. **`how_it_is_sensed` is not passed to step 2 either** (tested 2026-12-23): Gemma copied its sentences, so the Cat and the Octopus sensed the same things. Without it, each sensed the place through their own body. It stays in the saved record; *ask the Human* whether step 1 should still write it. The description goes in as numbered lines and `how_you_know` gives their numbers, so code can see when a feature (the mended pane) was used by nothing. **Still to do:** adapt the wording for things and happenings.
- A thing on its own is not a relationship; the sentence must hold if the entity looked completely different.
- Mood and body colour how a tie is felt; they are not ties.
- A place stays a place because code keeps its map name, paths and neighbours. If step 2 ever turns one into something nobody could be inside, use the fallback the Human agreed: ask once more, then use its own description.
- Every tie named must be traceable: each step says how it knows, so a strange result can be followed back to the relationships that made it.
- **Updating a place's or thing's relationships (the Human, 2026-12-22):** named once, then updated when its saved record changes (a Chronicler addition, a lasting change, an edited description), at most once a night, after the Chronicler. Gemma gets the existing list and what is new, and says what is added or changed; the list is not redone from scratch. An ordinary visit triggers nothing. A passing happening is never updated unless it stays.
- **An update is contained:** for each resident it arrives as one new thing that fits within the overall form the place already has for them. It does not remake that form.
- Step 1's saved list is made from the source and never edited by hand; corrections go in the source.
- No fixed number of relationships, and code does not choose among them.

**Links: how code knows what is connected (to build; the Human asked for it, details *proposed*).** Step 2 needs "what is already there for them", and nothing yet records which saved things belong together.

- **What a link is:** each saved record (a place, a thing, a happening, a resident's piece of knowledge, a memory) carries a list of what it is connected to: places, things, residents, and lasting threads of the world such as Venus.
- **Who writes it:** whoever writes the record, in the same reply, choosing from a list code supplies. Code never guesses links from the wording. Map neighbours come from `places.toml` with no model.
- **Records that already exist:** tagged once by Gemma, then read by the Human.
- **What code surfaces:** only what is linked directly to the thing being met, one step away. A resident's other knowledge stays out, which also keeps one night's image (the lung) from entering every call.
- **What is shown for each linked thing:** what it has become for this resident, if they have a world for it. **If they have none, never its literal description,** which would pull the new place back into one fixed nature (the Human's concern): show its step 1 relationships and this resident's own ties to it. Other residents are shown through this resident's ties to them.
- **An empty group is left out whole:** its section and its two output fields. Tested: with "Nothing yet" Gemma wrote filler ("a lonely monument"); without the section, none.

**Step 2 wording (the Human's; use it as written, and Gemini only for a tone pass if asked), tested on the Cat at the glasshouse, one run a version:** for each of the place's relationships, `how_you_know`, `how_they_entangle` (2-4 sentences) and `how_it_manifests` (3-5, building directly on the entanglement); then `how_you_know` and a 4-6 sentence `known_connections_` field each for places, residents and other things. Files: `private/replays/world-check/probe-meet/`.

- **This subtler perspectivism is wanted (the Human):** the place is made of the resident's own relationships without always turning into a different object. It may run more than once, starting from what is already there. The risk is that it stays only metaphor; comparisons becoming real (6) is what makes one literal.
- **What it writes goes in that resident's own map (the Human),** under that place, and is what the Narrator reads when they are there. `how_you_know` is kept for us only.
- **Older versions become memories** the search can find; the map holds only the current one. Each night's archive also keeps the version in use that night, for the Storyteller (`storyteller-design-plan.md` §9.12).
- **A last short field, `what_it_has_become`,** gathers the strongest parts of the resident's own answers: vivid images, sense and movement, metaphors and symbols, details of the world. **It draws in the worldbuilding from the `known_connections` answers (the Human):** what this place becomes through the residents, places and things they already know. It is what shows this place as a neighbour later. If tuning cannot keep the best parts, use the fuller fields.
- **Winning any roll runs this step again with one thing added** (*proposed*): how it is for the other resident or for the thing mimicked, or what the resident compared it to.

**Literalism check on step 1 (the Human and Claude, 2026-12-22).** Runs once, when a place or thing is first named or updated.
1. *Guess:* a fresh call sees the answers as numbered sentences, without name or description, and gives three guesses, likeliest first, and the sentences that gave it away.
2. *Compare:* for the first guess only, Gemma picks from our list of place names, or *none of these* (`literalism-match.md`). It counts as a leak only when it picks the real one. All six test guesses came out right (a greenhouse and a terrarium matched; a jungle, a dream and a wound did not). A yes/no question said yes to everything, and ranking by embeddings missed "a greenhouse".
3. *Revise:* a small call sees only those sentences, never the guess or the name, and translates the material thing into what it does: how it reaches the senses, how it moves, what it brings together or keeps apart. Once only.
4. Code puts the rewritten sentences back; everything else stays as written.

**No new wording is tested until the Human has read the whole prompt in context,** and results are shown beside it.

**4. Meeting something alone is fine.** Others come in when they are there, or when this resident remembers them there. **The exception is taking on another resident's ways,** even when that resident is away: this opens the sharing roll (§9.10, same bonuses and penalties). A success opens how the other's tie to this place or thing *feels*, never their private memories.

**5. Taking on the ways of a thing.** When the Inkblob moves as a thing does in order to understand it (pulsing with the monitor's light "as if I am trying to learn its heartbeat"), that also opens the roll. *Proposed bonus:* their standing +3, and +2 for moving alike; the +7 stays for residents' shapes.

- **Still to build for things** (mimicking residents is already designed, stages 6 and 7): the Inkblob naming a thing as what they mimic, the judge confirming it from what they did, the roll opening for it, and a result line of its own, since the present ones speak of another resident's world.
- **What a success gives (*proposed*):** the thing meets the Inkblob as one of its own.

**6. Comparisons becoming real.** Each judge job is a call of its own.
- **Returns:** the judge says yes or no, then what connection it saw. What counts is the imagery coming back, not a repeated word. **A return gets its own roll (the Human).** If that proves too hectic in a real run, require a tally of returns first. **Show them as pairs,** one earlier comparison beside one new reading.
- **Only comparisons about something they met count (the Human):** "I am like X" gets no roll. The Inkblob's own shapes go in their shape field. A roll for physically transforming would be a new mechanic, not planned.
- **Acting on a comparison:** the judge lists a resident's comparisons and says, yes or no, whether they acted as if each were true. It needs no earlier comparisons, and its list is what later returns are checked against. The judge picks candidates, code rolls (at most one per resident at a time), and the Narrator makes a winner real. A few weak candidates are fine. A plain startle is not one.
- **Their exact words are kept (the Human):** code letters each passage, the judge gives the letter, and code saves the whole passage beside the judge's short version.
- **Comparisons made in an exchange** are read a round late, because the judge runs first. The last round's need one check at the end of the night.
- One resident per call, so nobody's comparisons reach another's. *Proposed:* a comparison that is already real does not roll again.
- **Mimicry is a separate way in** (step 5 and the sharing roll): it opens what something is like from the inside, and needs no comparison. If both happen at once, one roll per resident.
- Across nights, search by meaning may find earlier comparisons to show the judge. It never decides.

**7. What enters a resident's saved knowledge.** On `pilot6` night 2 the Cat's "invisible lung" was saved as something they know, and it came back every night after. *Proposed, from the Human's idea:* a comparison enters knowledge only if it went through step 6 and took hold. Code tells the Chronicler which did. The rest stay memories.

**8. One record for things.** See *Things and phenomena*. It also holds dreams (whose dream, and no place), and absences if they come up.

## Wiring: who writes each record and who reads it
Fill this in as each stage is built. A stage is not done while its row has a gap.

| Record | Written by | Kept in | Read by |
|---|---|---|---|
| What a place is | the Human | `seed.md`, `places.toml` | step 1, Narrator (exchange, `resolve`), Diviner, `chronicler.places` |
| What play adds to a place | `chronicler.places` | `place-details.json` | the same, and that resident's own map |
| A thing or phenomenon | *to design:* Diviner (happenings), the check between rounds (new things), Narrator (made or changed), `chronicler.places` (what stays) | one record per thing, with an id | steps 1 and 2, judge, Chroniclers, Diviner |
| A place's own relationships (step 1) | `venus_relationships.py run`, read by the Human, then `apply`; the Chronicler only marks a record out of date (*waiting on* an updating prompt) | `state/relationships.json`, with the numbered source lines, their fingerprint and the literalism check | step 2, without `how_you_know` or `how_it_is_sensed`; the lookup, for a linked place that has become nothing yet for a resident |
| What a place is for a resident | step 2 (`narrator.meet`); *waiting on stage 5:* `resolve` when it changes | that resident's own map, under the place (`place_version`); tonight's first in `episode.json` | Narrator (exchange, `resolve`): where they are, all but `how_they_entangle` (`[place_meeting] narrator_reads`); `what_it_has_become` next door; the resident, in the round it is written; step 2, when it is next to a new place |
| The resident's own answer to it (top-level `what_this_place_is_to_me`) | the resident, in that round's reply | the same version on their map; it wins where the two differ | the same readers, and that resident's own map view from then on |
| An earlier version of a place | the Chronicler, when a new one replaces it | that resident's memories (`place_version`); *waiting on* wording for an update, so none is replaced yet | memory search; the lookup, as their own tie to the place |
| The versions in use on a night | the Chronicler | the night's `chronicler-summary.json` (`place_worlds.in_use`) | *waiting on* the Storyteller |
| What a thing or happening is for a resident | *waiting on* the one record for things and stage 5 | – | – |
| Links between records | whoever writes the record, in the same reply (`chronicler.places`, the world record, the growth Chronicler's knowledge lines, the journal); map lines, memories and neighbours by the ids they already hold; old records tagged once (`venus_links.py tag`, `apply`) | `state/links.json`, by record id; a journal's on the memory itself | step 2, through `venus_links.connected` |
| A resident's comparisons tonight | the judge's calls | the night's `episode.json` | judge, `resolve`, that resident's Chronicler |

**Against drift (*proposed*):** keep this table as a small file that code reads, with a unit test. It fails when a record has no writer or no reader, or when a new kind of record or model call is missing from the file. Whoever adds one must then say what it reads and writes.


## Where ties come from (agreed by the Human)
- **The entity's:** for a place, its description in the seed, neighbours and what it opens to, lasting changes recorded there. The test scenes used three invented sentences, much thinner than the seed's own description.
- **The resident's:** their map; **their own memories, which already record place and who was there**; regard, ways and closeness; what they know and tend; what has happened tonight.
- **Mood, conditions and temperament** always count, as how a tie is felt.
- **Absent residents** count only where this resident has a memory of them there.
- After five pilot nights every resident's map notes were empty, so the map fix comes before this.

**Gathering ties is code's job, by looking up records.** No extra model call. The entity's list holds only its own ties; a resident's bonds with others belong in the resident's list. Step 2 shows Gemma all that is linked; it does not choose.

### Things and phenomena (one record: agreed by the Human)
Checked against the five `pilot6` nights and the seed, what is neither place nor resident includes:
1. fixtures of a place (the monitor, the lantern);
2. things with a history of their own (the seedling);
3. a happening tonight (the Diviner's);
4. a happening that stayed (the dark mass under the Dock, there since night 2);
5. what is there for one resident only (the Cat's rug);
6. what residents make or become together (the Inkblob and Octopus as one mass; threads around the Cat's paw);
7. what has no single place (Venus, the deep glow, weather);
8. what can be carried off;
9. living things that are not residents (minnows, moths, snails);
10. dreams.

One small record can serve all ten, opened only when somebody first meets the thing: where it is (a place, a reach, or who carries it); what it does; what it is joined to; who made, tends or changed it; what it has become for each resident; what has happened to it. It extends the numbered lines under a place, with an id so that it can move and be remembered. Already stored: 1 and 2 in the seed, 3 with the Diviner, 4 in `world_entries`, 7 in the reaches. Nothing holds 5, 6, 8 and 9 yet. Memories carry an id for happenings only, so they need one for things as well.

## Rules for this build
- **No regex or word matching that decides anything** without workshopping it with the Human first. Use fixed-choice fields, numbered lists and ids. *Already affected:* the near-duplicate check on place lines in §9.10 would be one. Show the Chronicler the numbered lines and let it revise instead, or take a proposal to the Human.
- **New wording comes from Gemini,** as targeted revisions so that what is good is not lost; simple fixes can be made directly. Gemma must be able to follow each prompt from its inputs alone.
- **Never put a test case, or anything like it, in a prompt.** The rug and the eight-legged cat are test cases.
- Situated-knowledge mode must not change, except for the additions §9.10 names for it.
- Save every model reply as it completes, and skip saved ones on a rerun ([save-and-resume-plan.md](save-and-resume-plan.md)).
- Commit after each stage passes. No push.
- Each stage is judged by reading, with the Human, before the next is wired in.

## Open, to settle with the Human before stage 3
1. **Who says what they feel: settled** (the Human left it to Claude, asking for what fits the system). It follows §9.10: step 2 writes how the place turns toward the resident; the resident is shown that and says in their own reply what it is to them; the Narrator carries on from their answer. Where the two differ, the resident's answer wins and goes in their map.
2. **Cards: in (the Human, who liked them in the earlier tests).** Code sometimes adds one card from the deck (`cues.toml`) to step 2, reversal among them; none when mimicry succeeds, and never the same card twice running for one resident. They were tested with the older wording, so the first stage 3 reading is step 2 with and without a card, and it settles how often one is dealt.
3. **Home places (the Human).** They trigger step 2 like any other place: the first time a resident is in a place with no version of their own, on the first night too. Residents' memories of living there go in as their ties, so it is not written as a discovery. Expect the first night to be longer.
4. **Happenings:** step 1 runs on them, as on everything else (*proposed*; the Human wants one process for everything).
5. **What each sharing result adds: drafted** in `cues.toml`. On the rug, one try each: *works* let the Octopus meet a rug by name, and the word appeared in no other result. *Partway* and *comic mishap* read as different things once the senses were left out. *Goes differently* was only tried with them in. *Something extra* and moving as a thing does are untested.
6. **What the Narrator reads** (*proposed, build this way so it can be changed*): the whole entry for residents in the place, `what_it_has_become` for neighbours. The whole entry is about 600 words for one resident and place, and `resolve` already reads 12,000 to 14,000.
7. **The literal description beside the resident's own.** The Narrator still gets the place's own layout (§9.10 table). Gemma tends to follow the nouns it sees, so test whether "glass" wins over the Cat's version.
8. **Time.** Step 2 takes under two minutes for each resident and place. Count first meetings a night before building, and time the opening build in 3.
9. **A place found by wandering:** the resident does not know its real name, so nothing step 2 writes for them may carry it. Step 2 is never shown the name, but the names of linked places can give it away.

### Which stages can be built
- **1, 2, 2b and 10:** cleared (the link details in 2b are still to be confirmed by the Human).
- **3:** cleared 2026-12-23. The Human allowed Claude to clear stages. Keep every prompt in its own file, because wording may still change.
- **4 to 9 and 11:** not cleared. Their wording has to be brought in line with the two-step design and read by the Human first.

## Before starting
- **Order (the Human, 2026-12-22, relayed by the Pilot 7 session):** the movement branch `p7-w24c` merges into main, then this is built, then Pilot 7 runs its three nights in a fresh world. The Storyteller also lands before Pilot 7 (relayed by the build session). *Ask the Human:* must stage 3 and later land before Pilot 7 too?
- **Who builds:** a fresh agent, with this session as reviewer (the Human's plan).
- **Run step 1 once** on all 18 places and the standing things; the Human reads the results before anything uses them.
- The Pilot 7 wandering work is committed. It changes the opening, the resident maps and their tests.
- The remaining wording has been read by the Human and tested. Stages 1, 2 and 10 can start without it.

## Stages and tests

| # | Build | Code tests | Reading tests |
|---|---|---|---|
| 0 | **Cold check of the wording** (`tools/venus_world_check.py`; replies in `private/replays/world-check/`) | – | Did Gemma understand the task from the prompt alone? Swap the names: would it still fit another resident? Does the Cat's word for a thing reach the Octopus unshared? Do the kin cues work for pairs that are not the Cat and the Octopus? |
| 1 | **Place layout and `chronicler.places`** | All 18 places split cleanly; `append` and `revise` land on the right numbered line; each line carries its resident; no line is lost on a rerun | Replays of the `pilot5` and `pilot6` nights in §9.10: finds the rug on `pilot6` night 2, stays quiet on quiet nights, keeps passing weather out |
| 2 | **Places and own maps reach the Narrator; new lines are copied to the resident's own map** | Each call gets only the places and maps in the §9.10 table; nobody's private notes appear in a resident's prompt | A resident's map that is wrong about a place: does the Narrator handle it, in each mode? Is furniture being recited? |
| 2b | **Links between records, and the lookup** (before stage 3) | Only known names can be linked; only direct links are surfaced; something with no world for this resident never shows its literal description; an empty group drops its field | Read the links Gemma gave the existing records. For three first meetings, does the lookup bring what matters and leave out the rest? |
| 3 | **Steps 1 and 2, the literalism check, and the map entry they write.** Give first contact the resident's notes, relationships and continuing encounters | `how_you_know` never leaves code; every feature line of a description is used by some relationship; a world already built is not built again; situated prompts are unchanged, byte for byte | The same place, thing and happening for three residents: swap the names, and does each still fit only its own? Are the senses the same for all of them? Then ten encounters for one resident side by side: do they fall into a rut? |
| 4 | **The residents' question** (`resident-round-multinatural.md`) | Field order is `why` first, in multinatural mode only | Old and new wording on the same saved moments: is the variety of readings kept? Then the growth Chronicler on the new replies: does one impression become a law on a sheet? |
| 5 | **The check between rounds, the judge's `spot_meetings`, and `narrator.meeting`** without rolls | Same-night things get numbers and reach the next judge call; the meeting runs before exchanges and what it wrote reaches both exchange and `resolve`; nothing runs when nobody reaches anything | Finds the rug in the saved exchange on `pilot6` night 2; does not list comparisons nobody acted on. Then §9.10 cases (a) to (f). Bring the wording of `spot_meetings` and `narrator-spots.md` in line with the newer drafts ("spot", "corner", the list of verbs) |
| 6 | **Sharing rolls,** bonuses, the Anglerfish's penalties both ways, sheet lines counted in communication rolls | Every row of the results table, with fixed dice; the two endings below 11 are evenly split; each penalty counted once; the Inkblob never below *partway*; a stranger's roll works with no relationship on file | Every result on one saved moment, in random order without labels: can a reader tell which is which? |
| 7 | **The Inkblob's shape:** `my_shape`, `mimicking`, the judge's confirmation, the sensory note | The bonus comes only when both agree; `mimicking` accepts only its fixed choices | Does the Inkblob use it with range? Do they sense through the shape, for a resident and for a thing, without others' memories? |
| 8 | **Seeing kin** (a rolled 20) | The cue reaches only the outcome of the resident whose world it is | Several pairs. The other must be recognisable, and it must not turn up elsewhere |
| 9 | **Comparisons that take hold** | The judge sees this round's replies and last round's exchange replies; code rolls; `resolve` gets only the ones that took hold | How often does the judge name one, and was it acted on? Tune the chance. Does the change last, or is it forgotten next round? |
| 10 | **Exchanges:** the short block, and each speaker's roll results | A failed reach is visible to the exchange that follows | A back-and-forth across a thing one of them owns, several beats long: does a movement count on both sides? |
| 11 | **A fresh run of three nights** in a new trial folder | All unit tests; time per night compared with `pilot6` | Do places grow, do worlds build on themselves across nights, and does anything run away or repeat? Read each resident's last-step texts together across nights |

Stages 1, 2 and 10 stand alone. 3 and 4 are best read together. 6 needs 5; 7 and 8 need 6.

## After the fresh run succeeds
**Do not close this plan until these have been raised with the Human:**
- **A roll for physical transformation** ("I am like X" coming true): a new mechanic the Human named but has not asked for.
- **Expand the deck** of ways things turn toward someone, if cards come back (the Human asked for this once testing succeeds). Start from which cards gave physically and sensorily different results.
- Whether the steps should also cover residents meeting one another.
- Whether the sharing threshold for closeness should drop from 3 to 2.
- Cards on several independent axes, or shaped more by the resident's body, if variety runs short (the Human's ideas).
- **How a living thing that is not a resident could become one** through play. Not designed. Its record should hold enough to grow from.
- spaCy as a help to the judge, only if the judge struggles.

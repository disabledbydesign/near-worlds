# Building each resident's world: build and test plan

**Start here to build this.** The design and the reasons are in [storyteller-design-plan.md](storyteller-design-plan.md) §9.10; where the two differ, ask the Human. The wording is in [world-building-prompts/](world-building-prompts/). Read [gemma-tuning-guide.md](gemma-tuning-guide.md) before changing any of it.

**In one paragraph.** When something first meets a resident (a place, a thing, a happening), the Narrator works out what is there *for them* and what it does with them, from how they stand with each other. The resident then says what it is to them, and the Narrator carries that on. A thing that came into the world through one resident stays theirs. Another who reaches it meets something of their own, or shares it on a good roll. Places keep what is found in them.

## Rules for this build
- **No regex or word matching that decides anything** without workshopping it with the Human first. Use fixed-choice fields, numbered lists and ids. *Already affected:* the near-duplicate check on place lines in §9.10 would be one. Show the Chronicler the numbered lines and let it revise instead, or take a proposal to the Human.
- **New wording comes from Gemini;** simple fixes can be made directly. Gemma must be able to follow each prompt from its inputs alone.
- **Never put a test case, or anything like it, in a prompt.** The rug and the eight-legged cat are test cases.
- Situated-knowledge mode must not change, except for the additions §9.10 names for it.
- Save every model reply as it completes, and skip saved ones on a rerun ([save-and-resume-plan.md](save-and-resume-plan.md)).
- Commit after each stage passes. No push.
- Each stage is judged by reading, with the Human, before the next is wired in.

## Before starting
- The Pilot 7 wandering work is committed. It changes the opening, the resident maps and their tests.
- The cold check has been read and the wording settled. **Not yet: see the first round below.** Stages 1, 2 and 10 can start without it.

## Stages and tests

| # | Build | Code tests | Reading tests |
|---|---|---|---|
| 0 | **Cold check of the wording** (`tools/venus_world_check.py`; replies in `private/replays/world-check/`) | – | Did Gemma understand the task from the prompt alone? Swap the names: would it still fit another resident? Does the Cat's word for a thing reach the Octopus unshared? Does the last step alone do as well as all four? Do the kin cues work for pairs that are not the Cat and the Octopus? |
| 1 | **Place layout and `chronicler.places`** | All 18 places split cleanly; `append` and `revise` land on the right numbered line; each line carries its resident; no line is lost on a rerun | Replays of the `pilot5` and `pilot6` nights in §9.10: finds the rug on `pilot6` night 2, stays quiet on quiet nights, keeps passing weather out |
| 2 | **Places and own maps reach the Narrator; new lines are copied to the resident's own map** | Each call gets only the places and maps in the §9.10 table; nobody's private notes appear in a resident's prompt | A resident's map that is wrong about a place: does the Narrator handle it, in each mode? Is furniture being recited? |
| 3 | **The steps in first contact, and for a place met for the first time,** with the deck. Give first contact the resident's notes, relationships and continuing encounters | Only the last field is passed on; a card never repeats for a resident twice running; a world already built is not built again; situated prompts are unchanged, byte for byte | The same happening for three residents, with and without the deck. Then ten encounters for one resident side by side: do they fall into a rut? |
| 4 | **The residents' question** (`resident-round-multinatural.md`) | Field order is `why` first, in multinatural mode only | Old and new wording on the same saved moments: is the variety of readings kept? Then the growth Chronicler on the new replies: does one impression become a law on a sheet? |
| 5 | **The check between rounds, the judge's `spot_meetings`, and `narrator.meeting`** without rolls | Same-night things get numbers and reach the next judge call; the meeting runs before exchanges and its last field reaches both exchange and `resolve`; nothing runs when nobody reaches anything | Finds the rug in the saved exchange on `pilot6` night 2; does not list comparisons nobody acted on. Then §9.10 cases (a) to (f). Bring the wording of `spot_meetings` and `narrator-spots.md` in line with the newer drafts ("spot", "corner", the list of verbs) |
| 6 | **Sharing rolls,** bonuses, the Anglerfish's penalties both ways, sheet lines counted in communication rolls | Every row of the results table, with fixed dice; the two endings below 11 are evenly split; each penalty counted once; the Inkblob never below *partway*; a stranger's roll works with no relationship on file | Every result on one saved moment, in random order without labels: can a reader tell which is which? |
| 7 | **The Inkblob's shape:** `my_shape`, `mimicking`, the judge's confirmation, the sensory note | The bonus comes only when both agree; `mimicking` accepts only its fixed choices | Does the Inkblob use it with range? Do they sense through the shape, for a resident and for a thing, without others' memories? |
| 8 | **Seeing kin** (a rolled 20) | The cue reaches only the outcome of the resident whose world it is | Several pairs. The other must be recognisable, and it must not turn up elsewhere |
| 9 | **Comparisons that take hold** | The judge sees this round's replies and last round's exchange replies; code rolls; `resolve` gets only the ones that took hold | How often does the judge name one, and was it acted on? Tune the chance. Does the change last, or is it forgotten next round? |
| 10 | **Exchanges:** the short block, and each speaker's roll results | A failed reach is visible to the exchange that follows | A back-and-forth across a thing one of them owns, several beats long: does a movement count on both sides? |
| 11 | **A fresh run of three nights** in a new trial folder | All unit tests; time per night compared with `pilot6` | Do places grow, do worlds build on themselves across nights, and does anything run away or repeat? Read each resident's last-step texts together across nights |

Stages 1, 2 and 10 stand alone. 3 and 4 are best read together. 6 needs 5; 7 and 8 need 6.

## Cold check, first round (2026-12-22): 27 cases, three samples each
- **Seeing kin: works,** for all four pairs, not only the Cat and the Octopus. Weakest when the Octopus sees the Cat, and real colours are sometimes lost.
- **Comparisons taking hold: works** for the house breathing ("a vast, slow-beating lung"). The lake holding its breath came out as heaviness, without the breath.
- **Borrowed shape: works.** The Inkblob meets the rug with paws and claws.
- **The steps: do not work yet.** The same mist was a damp, velvety chill for the Cat, the Octopus and the Axolotl alike. Gemma described the texture of the thing on the skin. The cards left almost no trace, reversal included, and the last step alone did about as well as all four.
- **Sharing results cannot be told apart,** except the mishap and *partway*. The Octopus met a woven, fibrous rug every time, also when it should have stayed closed, and also when the rug was not named as what is met.
- **The judge names too many comparisons:** one for nearly every resident each round. At least one was not a comparison the resident had made.

**Likely reason:** what works tells Gemma what the thing now *is*. The steps forbid saying so and ask for the senses, so it writes sensation. **Next version to test:** (1) before the last step, a private field that commits to what this is for this resident, passed to nobody, so that the resident still says it for themselves; (2) when nothing is shared, the other resident's thing is left out of the input altogether, and the ordinary steps run on the place they reach. Withholding works better than forbidding. Stages 3 to 6 wait for this.

## After the fresh run succeeds
**Do not close this plan until these have been raised with the Human:**
- **Expand the deck** of ways things turn toward someone (the Human asked for this once testing succeeds). Start from which cards gave physically and sensorily different results.
- Whether the steps should also cover residents meeting one another.
- Whether the sharing threshold for closeness should drop from 3 to 2.
- Whether to keep all the steps, if fewer did as well.

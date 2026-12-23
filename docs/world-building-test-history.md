# World building: test history

**A record only. Do not build from this:** much of the wording and several designs here were later dropped. The current design is in [world-building-build-plan.md](world-building-build-plan.md).

What was tried and what it showed. Where it differs from *Current design*, that section wins.

## Cold check, first round (2026-12-22): 27 cases, three samples each
- **Seeing kin: works,** for all four pairs, not only the Cat and the Octopus. Weakest when the Octopus sees the Cat, and real colours are sometimes lost.
- **Comparisons taking hold: works** for the house breathing ("a vast, slow-beating lung"). The lake holding its breath came out as heaviness, without the breath.
- **Borrowed shape: works.** The Inkblob meets the rug with paws and claws.
- **The steps: do not work yet.** The same mist was a damp, velvety chill for the Cat, the Octopus and the Axolotl alike. Gemma described the texture of the thing on the skin. The cards left almost no trace, reversal included, and the last step alone did about as well as all four.
- **Sharing results cannot be told apart,** except the mishap and *partway*. The Octopus met a woven, fibrous rug every time, also when it should have stayed closed, and also when the rug was not named as what is met.
- **The judge names too many comparisons:** one for nearly every resident each round. At least one was not a comparison the resident had made.

**Likely reason:** what works tells Gemma what the thing now *is*. The steps forbid saying so and ask for the senses, so it writes sensation. **Next version to test:** (1) before the last step, a private field that commits to what this is for this resident, passed to nobody, so that the resident still says it for themselves; (2) when nothing is shared, the other resident's thing is left out of the input altogether, and the ordinary steps run on the place they reach. Withholding works better than forbidding. Stages 3 to 6 wait for this.

## Cold check, second round (2026-12-22): 19 cases, three samples each
- **Withholding works:** with the Cat's world closed and the rug left out of the input, no rug appeared.
- **The private field commits** to something ("a humid, green-scented lung"), but the last field often falls back to damp, velvet and weight.
- **`reversal` still gives three residents nearly one mist.** `contrary` did differ. The three mist cases share one card, so part of the likeness comes from the test itself.
- **The mishap is still the rug,** shared results never name it, and the borrowed shape kept some of the Inkblob's own ink.
- **`borrowed_presence` invented a creature** when no companion was named. Do not deal that card then.
- **The judge names 0 to 2 comparisons a round,** down from about one per resident.

**Decided by the Human:** comparisons acted on matter most, and ones a resident comes back to are kept if the judge can track them; *stance* joins *feeling*, in the sociolinguistic sense. **To test side by side:** the last field unnamed, as now, against saying plainly what is there.

## Third round and the noun probes (2026-12-22)
- **Fixed:** *works* names the rug every time; *goes differently* gives new things (amber resin, solid moonlight), though nearly always as a coil around the arms; the Inkblob in the Cat's shape stays in paws.
- **Not fixed:** the mist is still nearly one mist, whether the last field hints or says it plainly. *Partway* still shows the rug, from the Cat's own line. The mishap became the Cat's leg or claws, which moves the Cat without asking them. The judge never uses `passing_likeness` or `returned_to`, and still keeps one or two a round.
- **Missing input:** the prompt never receives the resident's temperament, voice or knowledge, so *reversal* has no cataloguing to turn around. Add them. This alone did not change the results.
- **Probes** (`private/replays/world-check/probe-nouns`, `probe-wall`): see the tuning guide, "Give it a fact to work out".

**Agreed next (the Human):** test finding and meeting as two calls.
1. **Find:** one call sees what the thing *does* and what it is joined to, not its name, and offers three candidates.
2. **Pick:** code chooses one, avoiding recent ones.
3. **Meet:** a second call writes the meeting from that thing alone.

- **Never overrule a relationship the resident already has.** Code deals no invented role. It varies only where the looking starts: one entry from the resident's own sheet or map.
- **For every mechanic that builds a resident's world:** whatever is met is understood through its own relationships (what it is joined to and answers to), including how it already lives in another resident's world where that has been shared.
- The Inkblob keeps its own body beside the borrowed one, since the shape can waver.
- **The judge can see returns but misses them:** the Octopus came back to a dragged stone and no sample caught it. The question is being reshaped. In the live build, code must keep the numbered list of the night's comparisons and pass it in; nothing does yet.
- **Comparisons from earlier nights (stage 9, after the same-night fix passes):** for each resident, code finds the few earlier readings closest in meaning to tonight's, using the memory search already in `venus_memory.py` (on the CPU, a few seconds), and adds them to the numbered list with their night. The judge decides whether one came back. No threshold decides anything. A first look at `pilot6` found the Octopus on night 5 returning to its dragged stone from night 2. But most pairs share a *subject* (the hum, the monitor) and not a comparison, so the judge must see both texts. **Watch for ruts:** an image Gemma repeats out of habit is not a relationship deepening. A return keeps a comparison in play; only acting on it lets it take hold.
- **What the build must supply:** each happening needs a line saying what it does and what it is joined to, **without its name**. The Diviner has to write it, because code cannot strip a name out. Places can use their neighbours and what has been met there.
- **The judge's `comparisons_returned`** goes in the prompt and the schema only when there are earlier comparisons to list. A return keeps a comparison in play and never rolls by itself.
- **For the Human to decide:** how code avoids a recent pick. Comparing the wording of `what_it_is` would be word matching. The test picks at random.
- If this passes, stage 3 becomes these two calls.

## Fourth round (2026-12-22): find, then meet, as two calls; 14 scenes, two samples each
- **Works:** one happening now gives three residents three different things. Sharing names the rug, the Inkblob is ink in a cat's shape, and mishaps move nobody.
- **Overshoots:** what is found is often an object lying nearby (a leaf, a brass key) and no longer *is* the happening or the place.
- **Relationships are thin:** `how_they_stand` describes a pose. New rut: brass relics, lenses, "translucent, gelatinous".
- **The judge still misses the returning stone** and reports false returns. Next idea: code pairs each earlier comparison with that resident's closest reading by meaning, and the judge says whether it is the same likeness or only the same subject.
- **Cost:** 30 to 40 seconds for the two calls together, not the 10 first guessed. Count first meetings per night before the build.
- Next wording: `private/world-building-brief-36.md`.

## Fifth round (2026-12-22): better wording for the two calls; 12 scenes, two samples each
- **Better:** the thud stays a thing rising from the deep; mishaps stay part of the floor; the Inkblob keeps an ink body in a cat's shape.
- **Not fixed by wording:** what lies over the lake still shrank to a petal, a wooden scrap and a brass key, and the glasshouse to a leak or its floor. Asked to restate the ties itself, Gemma dropped most of them. Code has to hold them.
- **Relationships are still thin,** and the judge still missed the returning stone when given two readings per pair. It also stopped keeping the Inkblob's cushion.
- **Next:** numbered ties on both sides (`private/world-building-brief-37.md`), and a small separate call for returning comparisons.

## The judge, one job per call (2026-12-22; three tries each)
- **Returning comparisons: a call of its own with one reading per line works much better.** Both real returns were caught in all three tries (the combined call caught neither). Two things changed at once, so either may be the cause.
- **It also gave a false return in all three tries:** the same reading sat beside two earlier comparisons, and Gemma gave both the same answer. To try: show each reading once with that resident's earlier comparisons under it, and ask which one, if any, it returns to.
- **Comparisons acted on: a separate call did not help.** The cushion was kept in two tries of three, the bright fish in three, the grain of sand and the heartbeat in none, with weak ones added. The question needs changing, not the call. Proposed to the Human: is the resident trying to *be*, or to deal with, the thing they named?

## The Human's judge wording (2026-12-22)

Returns, two tries each. Pairs: the dragged stone 2/2, the sleeping house 2/2, tide and swell 2/2; weaker matches also 2/2 (the Cat's invisible insect and invisible lung, the Jellyfish's silk). List: stone 0/2, sleeping house 0/2, silk 2/2.

Acting on a comparison, one try each: 25 of 81 comparisons came back *yes*. All three wanted ones were there (the cushion, the bright fish, the light's heartbeat), but so was the Axolotl's grain of sand, and 13 of 14 resident passages had at least one. Many are the resident making *themselves* like something (bead, pebble, cushion, moss), which is closer to mimicry than to a changed world.

## Naming a place's relationships, the Human's first wording (2026-12-22)

One try each on the Glasshouse and the Deep. Gemma named three themes a place. `relationship` and `affordances` were strongest, `characterizes` mostly repeated them. The original leaked in places ("the glass", "boulders"), the voice was academic, and the mended pane was not read as care. The Human is choosing which fields to keep.

## Numbered description lines, more senses, and the Cat beside the Octopus (2026-12-22)

Two tries of the place step, then one each for the Cat and the Octopus (`probe-chain-2/`).
- **Numbered lines worked:** all seven were used in both tries, and the mended pane came through both times ("a layered history of repair").
- **The two worlds differ in feeling:** wary and leaking for the Cat, sheltering for the Octopus.
- **Their senses do not:** both repeat the place's own phrases (the percussion of dripping and rattling, slick surfaces, geometries that fracture and dissolve), although the prompt says the senses are only what the place gives off.
- **The short field** also copied the place's sentences for the Cat.
- **Literalism check:** the first guess was a rainforest before and after the rewrite. The yes/no question said yes to every guess.

## The rest of the wording, and the senses left out (2026-12-23)

One try each (`probe-chain-3/`, `probe-night/`, `probe-nosense/`).
- **A line asking Gemma to build what is there out of the place's sensations** did not stop the copying. Both residents still had the percussion of dripping and the fleeting geometries, and lungs came back.
- **Leaving out `how_it_is_sensed` did.** The Octopus tasted "the metallic tang of old water, the musk of soft rot"; the Cat heard small things scuttle "with a slow, wet friction". No lungs in any of the four. Some words still come from step 1 ("vessel").
- **The Study, for the Cat at home** (with the senses in) read as lived in: drafts, old paper, the seedling, the Octopus settling. It also described the room fairly literally.
- **Cards on the glasshouse:** *borrowed presence* gave it the absent Octopus's weight. *Reversal* had the place sample the Octopus and take them in, which is only part of the way to a reversal.
- **The rug and the Octopus:** the comic mishap was not comic with the senses in; without them it was "a dry, feline joke", a hollow that stalls the arms.
- **Voice:** some replies slid into "you", so the prompt now asks for the resident's name (not tested).
- **Acting on a comparison, only things they met:** 13 yes out of 49, over 14 inputs. All three wanted ones were there, and the pebble and the grain of sand were a no. Weak ones remain (tapping back at a click).

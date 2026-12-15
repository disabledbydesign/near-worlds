# Resident maps and conditions: working design

This describes the intended resident map and condition mechanics. The implementation is staged for review; a complete live-model, multi-episode rehearsal has not yet established its behavior.

## A world and its residents' maps

The authoritative map continues to describe the places and connections the world uses. The Diviner, Narrator, and movement resolution can use it. A resident does not receive an authoritative description or route merely because they heard a name.

Each resident has their own map: a small set of entries written from that resident's perspective. This **replaces the existing `[world].known_places` field** in each character sheet; `resident_map` was a working name, not a second map. The growth Chronicler maintains `known_places` with numbered `append` and `revise`, preserving untouched entries. It reads only the resident's own account, journal, recalled material, and permitted episode records. The existing `known_places_add` output and every consumer of the old list of strings must be migrated to the new structure; the old list must not remain as an independent disclosure switch.

Each place contains:

- `place`: the name the resident uses. It can be an imperfect or secondhand name; it is not proof that a place exists as imagined.
- `knowledge`: a numbered list of what the resident understands about the place and how. Each item has an open-ended `kind`, a `description` in their voice, and an `episode_id` supporting its latest addition or revision. Starting kinds are `visited`, `glimpsed`, and `heard_of`; the Chronicler may use another fitting kind. A seeded baseline has a seed source rather than an invented episode.
- `spatial_relationships`: a separate numbered list of where the resident understands the place to lie in relation to others. Each item has `other_place` in the resident's own terms, an open-ended `kind`, a `description`, and an `episode_id`. A connection can be tentative or wrong, and need not correspond to the authoritative map.
- `heard_from`: a resident slug on a `knowledge` or `spatial_relationships` item only when its kind is `heard_of`, or `null` if the resident cannot identify the source. Its description should say who told them when known. Other kinds omit this field.

There is no separate `understanding` or `familiarity` field: the numbered `knowledge` entries carry both what the resident understands and how they know it. An ordinary repeat visit does not itself require an entry. A place needs no spatial relationship if the resident has no understanding of one.

For example, an entry might say a creature has **heard of** a warm, bright place from a companion and thinks it lies beyond a particular shore. That need not make either the description or the connection true. Later, when the creature visits or hears a different account, the Chronicler may revise the entry to show how their understanding changed; a mistaken first impression can remain part of the story rather than being corrected omnisciently.

The model returns edits, not the whole map. A new place contains the fields above. A revision names an existing 1-based place and only the parts that need to change; `knowledge` and `spatial_relationships` each have numbered `append` and `revise` edits. The model may append a place and revise others together, or return multiple distinct revisions. All indices refer to the original numbered lists before any edits in that response. Overlapping places or items may be combined by naming multiple numbers and providing one replacement, preserving their history. Each changed item cites the episode supporting its latest change; a place-level rename or consolidation also cites its supporting episode. Unchanged entries remain verbatim.

Use provisional soft guides of **15 places per resident, 15 knowledge items per place, and 12 spatial relationships per place**. Fifteen aligns with existing character traits and relationship ways; twelve gives the smaller set of connections room beyond the current roughly six places. These are review cues, not limits or quotas. Above each guide, the corresponding numbered list gets the existing consolidation prompt, inviting the Chronicler to weave genuinely overlapping entries. Extend the existing soft-cap monitor to the resident's place list and each stable place's two nested lists. Count only episodes in which the resident played; after three consecutive active observations above a guide without a reduction, report a warning. A reduction resets the no-reduction streak; the warning never deletes or blocks content.

The resident's active map holds their current understanding, not a running account of every experience that formed it. An ordinary, familiar place can simply be familiar; it need not repeatedly explain how or when it became known. A `heard_of` item identifies its source by slug when known, with the source in its description as well. When later experience changes their knowledge, the Chronicler may revise or consolidate the entries. Each changed item cites the episode supporting that change, not every experience in the resident's history.

### Following a place's history back to episodes

The citations need to be available to later Chroniclers, not merely archived out of sight. Give each place and each nested knowledge or spatial item a stable, code-assigned history identifier, separate from its changeable 1-based display number. For every applied map edit, preserve an append-only resident-scoped history record containing the relevant identifiers, operation, affected entries, supporting episode IDs, and the before/after change. Initial seeded knowledge has a baseline source instead of an invented episode.

The growth Chronicler sees current numbers and history identifiers alongside map entries. It can request a place's or a particular item's change history by identifier in a repeated lookup loop. Code returns that resident's chronological change records and episode IDs; the Chronicler can then request relevant underlying episode records through the existing resident-scoped `lookup_episodes` loop. Neither lookup may return another resident's private records. The resident's own episode prompt gets their current map, not the bookkeeping identifiers or accumulated citation history.

On revision, keep the same history identifier. On a merge, link the replacement to the histories of all merged entries, so their prior changes and sources remain discoverable. Display numbers may change without breaking those links. On a split, link each resulting entry to its prior history. If history becomes large, return it in navigable pages, without an arbitrary limit on which earlier changes can be requested; do not silently discard citations. The episode archive and the change history can grow, while the active map remains concise.

Existing growth lookup currently supports episode IDs only. Adding map-history lookup, validation, archival persistence, merge lineage, and resident-only visibility is necessary implementation work; saving references without making them retrievable is not sufficient.

```json
{
  "known_places": {
    "append": [{
      "place": "the warm place",
      "knowledge": [{"kind": "heard_of", "description": "You have only heard of its warmth from the Octopus.", "episode_id": "episode-001", "heard_from": "octopus"}],
      "spatial_relationships": [{"other_place": "the shore", "kind": "heard_of", "description": "The Octopus said it lies beyond the shore, though you have not found the way.", "episode_id": "episode-001", "heard_from": "octopus"}]
    }],
    "revise": []
  }
}
```

This illustrates only the map field, not a complete growth response or an instruction to introduce these details. The embedded `episode_id` replaces root-level evidence for map items only; implementation must adjust validation and archival provenance without changing evidence for unrelated fields.

For example, if that place is entry 1 and the resident later visits, a partial revision could update just its knowledge. Omitted place-level fields and untouched spatial relationships stay unchanged:

```json
{
  "known_places": {
    "append": [],
    "revise": [{
      "replace": [1],
      "knowledge": {
        "append": [],
        "revise": [{"replace": [1], "kind": "visited", "description": "You have now visited and felt its warmth for yourself.", "episode_id": "episode-002"}]
      }
    }]
  }
}
```

Code checks the shape, including slug or `null` for `heard_of`, but the Chronicler decides which open-ended kind fits the resident's experience. An unknown source remains unknown; code must not invent one or expose another resident's private knowledge.

### Movement and incomplete knowledge

The resident sees their own map and the situation they can perceive. Their choices may include trying to follow a remembered or rumored route, or exploring in a direction, without first being shown the authoritative list of neighboring places. `other_place` is the resident's own label or impression, not an automatic canonical-map match or a true reciprocal edge. The Narrator resolves the attempt using the actual map and the episode's rolls, and reports only what reaches the resident. A wrong belief does not change the world's geometry or force a neat correction: the attempt might lead somewhere unexpected, only partway, or leave the question open.

This requires changing both the text shown in resident rounds and the movement output schema. It is not enough to filter a list: the current enumerated `move_to` choices themselves can reveal authoritative names and prevent a resident from trying an uncertain route. How a freeform intention is matched to the map must remain inspectable, and ambiguity should be resolved by the Narrator rather than guessed as a certain destination by string matching.

**Required code change:** residents must no longer be fed the authoritative map. Replace resident-facing `places_for_resident` and `places_for_anglerfish` assembly with the resident's own structured `known_places`; remove automatic seed-place descriptions, canonical layout prose, and authoritative neighbor names from resident system, opening, round, exchange, and journal inputs. Replace or redesign enumerated opening and round movement choices so the schema does not disclose the map either. Audit supporting-cast placement and special cases, including the Anglerfish, and ensure they do not reinsert canonical geography into resident prompts. The Narrator and Diviner retain the authoritative map; the resident may still learn place details through their own perceptions, communications, journals and memories, without a separate authoritative-map reveal.

In particular, `_gen_round_situation` currently reads neighbors directly from `places.toml` despite the runner having prepared a filtered list. Remove that exposure as part of the change. Tests must inspect the complete resident model messages and output schemas, not only the system prompt or map block. Cover initially unknown names and connections, secondhand and mistaken knowledge, each resident's private perspective, and attempted movement based on an incorrect belief.

The current initial `known_places` lists are migration inputs only and must be replaced by the structured entries, not retained as a second active field or automatic disclosure switch. Baseline entries should be prepared from what each resident was actually seeded to know, without copying unknown descriptions or adding a made-up source. The transition must preserve the existing cast's baseline knowledge and be staged and reviewed before any real story state is rewritten. For a resident without a migrated map, do not fall back to showing the entire map.

### Growth Chronicler wording

> Document {name}'s internal map of the world under `known_places`. They may know of places by living there, visiting, glimpsing them from afar, or learning of them through other characters. This map is given back to {name} in future episodes, so they can choose where to go and maintain their own sense of the spatial landscape.
>
> Add a place when it becomes part of {name}'s understanding:
> - `place`: the name {name} uses for the place, which may be incomplete or mistaken.
> - `knowledge`: a list of dictionaries representing {name}'s knowledge about this `place`.
> - `spatial_relationships`: a list of dictionaries representing {name}'s understanding about where each `place` lies in relation to others.
> - `kind`: how {name} knows an item. This is an open schema. Use `visited`, `glimpsed`, or `heard_of`, or create a new `kind` if none fit.
> - `description`: one or two sentences describing the understanding and how it was learned.
> - `heard_from`: include only when `kind` is `heard_of`. Use the source's resident slug when known, or `null` if unknown, and name them in `description` when known.
> - `episode_id`: the episode supporting this item's latest addition or revision. A seeded baseline has a seed source instead of an invented episode.
>
> Each `place` carries numbered `knowledge` and `spatial_relationships` lists. Each item has its own `kind`, `description`, and `episode_id`; spatial items also name `other_place`, and `heard_of` items include `heard_from`. When {name} learns about a new place, add it to `known_places`. Use `append` or `revise` when their understanding of an already known place grows or changes in a meaningful way. Their knowledge of a connection may be incomplete or mistaken. Let their account hold uncertainty, sensory life, and even a misreading.
>
> Leave entries alone when nothing has changed.

The wording should be accompanied by a filled example of the relevant JSON fields. For example, if the cited episode, other resident and numbered entry are available:

```json
{
  "known_places": {
    "append": [{
      "place": "the warm place",
      "knowledge": [{"kind": "heard_of", "description": "The Octopus told you of a place that feels warm.", "heard_from": "octopus", "episode_id": "episode-003"}],
      "spatial_relationships": [{"other_place": "the shore", "kind": "heard_of", "description": "The Octopus said it is beyond the shore, though you have not found the way.", "episode_id": "episode-003", "heard_from": "octopus"}]
    }],
    "revise": [{
      "replace": [1],
      "knowledge": {"append": [], "revise": [{"replace": [1], "kind": "visited", "description": "You have now felt the cool water there for yourself.", "episode_id": "episode-003"}]}
    }]
  }
}
```

This is the map portion of a response, not all the fields a growth Chronicler must return. It illustrates an append and a separate revision; untouched place fields and numbered items remain as they were.

## Conditions in play

A condition is a temporary circumstance carried by a resident. Its qualitative frame gives the resident something to play from; its `good_at` and/or `poor_at` say when it affects a roll. A condition may have both. It is not a lasting trait and does not dictate the resident's choices.

The Narrator can use a fitting existing condition or create one when play gives it a reason. New conditions should grow out of the resident's visible action and the outcome, without imposing an inner interpretation the Narrator cannot know. They may be bodily or emotional, and should feel at home in this world. Do not require a new condition when an outcome can simply be narrated. Fate's temporary situation aspects are an inspiration for conditions arising from the scene, not a requirement to import Fate rules or text.

Each condition supplies:

- `name`: a short, distinct label for this temporary state.
- `frame`: how it feels or acts on the resident in their own in-world terms, supplied to that resident so they can play from it.
- `good_at` and `poor_at`: strings or `null`, with at least one present. Each names a concrete kind of action where the existing dice rules apply the temporary advantage or disadvantage; both may be present.
- `future_episodes`: a nonnegative integer. Zero means this episode only; a positive number means it may carry into that many subsequent episodes in which this resident plays. Usually one or two will be enough, but the Narrator chooses the duration. Time away does not consume the count. The Narrator can clear an active condition when it no longer applies.

The Narrator chooses the condition and its duration during resolution. The Chronicler does not generate a second set of conditions after the episode. The count begins **after** the episode in which the condition is set: `0` means it can affect the rest of the current episode but does not carry forward; `1` means the rest of the current episode and the resident's next played episode; `2` means the rest of the current episode and their next two played episodes. Once a carried condition has been present for a played episode, reduce its remaining count at that episode's end. Away episodes do not reduce it. A condition can also end sooner if the Narrator clears it.

`conditions_clear` is the list of active condition IDs that the Narrator decides have ended for this resident. Code assigns a stable ID when each condition is added and shows the Narrator the IDs and frames of the resident's currently active conditions. An empty list means nothing is cleared. Validate each requested ID against that resident's active conditions; an unknown or another resident's ID must not remove anything. IDs for new additions are assigned after the response, so they cannot be cleared in that same response. Clearing removes the condition immediately from the current episode and from any carryover, even if its duration has not run out. A condition that remains active at episode end is saved with its remaining duration. This prevents cleared conditions from reappearing.

The resident receives the qualitative frame and applicable modifier when the condition becomes active and on later turns; the Narrator sees enough to judge when a modifier bears on a roll. A Narrator may use an existing condition or create one, but simply repeating or rewording an existing condition must not silently extend its duration. Any explicit extension needs to identify the existing condition and the new duration; its precise output operation must be defined and tested rather than inferred from a similar name.

```json
{
  "conditions_add": [{
    "name": "steadied",
    "frame": "Your breathing has slowed; there is room to try the uncertain thing again.",
    "good_at": "trying that uncertain approach again",
    "poor_at": null,
    "future_episodes": 1
  }],
  "conditions_clear": []
}
```

This is illustrative, not a condition the Narrator must introduce. Conditions created for one episode remain episode state, not automatically new permanent definitions. A separately reviewed reusable condition library may be considered after seeing play.

### Narrator wording

> A condition is a temporary circumstance that affects how a resident experiences and interacts with the world: a feeling, bodily state, or environmental factor that changes how they meet the next moment. Find each resident's current conditions and their IDs under `### Active conditions` in the round's resident context. You can also add new conditions as called for by the moment.
>
> Conditions include:
>  - `name`: a slug for the temporary state.
>  - `frame`: a description that tells the resident how to role play the condition.
>  - `good_at`/`poor_at`: circumstances in which the condition affects rolls; a condition may include one or both of these.
>  - `future_episodes`: how many later episodes in which this resident plays the condition may last. Use `0` for the rest of this episode only. Usually one or two future episodes is substantial.
>
> Conditions are not lasting traits and do not dictate the resident's choices. Assign the condition and let the resident feel it in their own body and voice.
>
> You may use a condition already given to you, or create one that belongs to this moment. Say how it feels, what it helps or hinders, and whether it lasts only through this episode or into future episodes the resident plays. Usually one or two future episodes will be enough. Clear it when play shows it has passed. Do not turn a passing feeling into a permanent trait, and do not impose an understanding the resident could not have reached.
>
> In `conditions_clear`, name the IDs of this resident's currently active conditions that have ended; use `[]` if none have ended. Use the IDs supplied to you, never invent one.
>
> For example, if `condition-cat-01` is already active for this resident, the condition fields of their outcome might be:

```json
{
  "conditions_add": [{
    "name": "steadied",
    "frame": "Your breathing has slowed; there is room to try the uncertain thing again.",
    "good_at": "trying that uncertain approach again",
    "poor_at": null,
    "future_episodes": 1
  }],
  "conditions_clear": ["condition-cat-01"]
}
```

This is the condition portion of one resident's Narrator outcome, not a complete Narrator response. Here the existing condition ends immediately, while the new one lasts through the rest of this episode and the resident's next played episode unless cleared sooner.

## Staged verification

1. Build and review the resident map schema, prompt, and migration using isolated copies. Check that a secondhand misunderstanding stays the resident's, can be revised, and exposes no authoritative description or route.
2. Build and test movement intentions against the authoritative map, including an uncertain or mistaken route and the currently unfiltered neighboring-place text. Confirm no other resident's private information is exposed.
3. Build and test Narrator-created conditions through the round, next-episode carryover, away episodes, and clearing. Check both qualitative frames and applicable dice modifiers, including a condition with both good-at and poor-at. Ensure the growth Chronicler no longer sets conditions.
4. Review a complete multi-episode rehearsal and its exact model inputs and outputs before treating either change as established. No keyboard interaction is needed.

### Migrating existing resident maps

Existing character sheets use the old list of place names. Until they are migrated, the Chronicler's `--apply` refuses to write episode updates for affected active residents. From `machinery/`, prepare a preview in a new private directory, for example:

```powershell
python tools/migrate_resident_maps.py --worldbuilding ../world/worldbuilding --preview-dir ../world/story/resident-map-migration-preview
```

Review `REVIEW.md` and the before/after TOML files in that directory. This conservative migration carries over the names and keeps existing character knowledge, but does not infer visits, descriptions, or geographical connections from the authoritative map. Some residents' existing knowledge may need thoughtful manual enrichment after review. Nothing is written to character sheets during preview.

After reviewing the preview, apply it explicitly:

```powershell
python tools/migrate_resident_maps.py --worldbuilding ../world/worldbuilding --preview-dir ../world/story/resident-map-migration-preview --apply
```

The command checks that the preview and source files have not changed, retains the original files in the preview directory, and attempts rollback if a write fails. If the source or preview changes, generate and review a fresh preview. The preview contains private creative material and belongs in `world/`, not `machinery/`.

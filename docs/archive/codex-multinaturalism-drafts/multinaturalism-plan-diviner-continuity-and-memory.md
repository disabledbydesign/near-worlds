Plan how the diviner can continue a coherent world through resident perspectives and events beyond their experience, as the cast and archive grow.

# In scope

- Explore an indexed archive and retrieval of linked, attributed perspectives, including events no resident encountered.

- For the first version, group directly linked perceptions using existing links. Label journals and other related material as episode-level context when no event-level link exists; preserve distinct attribution.

- Code suggests older records based on available context, and the diviner may search or request more before writing. Consider hybrid retrieval using keywords, structured tags and embeddings; test whether it finds useful, varied material.

- Base first archive suggestions on both recent world history and the new currents. Test whether current-based suggestions produce overly literal or repetitive translations.

- Occasionally invite the diviner to revisit an older thread even without a current match. The diviner chooses whether to use it.

- The choice between rotating and randomly selecting older invitations is an implementation detail; use a simple reproducible method and inspect its results in the pilot.

- Preserve the distinction between residents forgetting and the machinery losing track of consequential changes.

- Keep concrete lasting changes available to the diviner. Preserve unresolved events and relationships between phenomena too; these do not all need to be in its active context.

- Give the diviner the complete standing record for the pilot. Measure context use and stop with a clear error if the full required input cannot fit; do not silently truncate it. Investigate quality and speed separately because a successful fit does not guarantee effective use.

- Give the diviner every resident's full historical arc in the pilot, including as the cast grows. Measure context growth and apply the same no-silent-truncation rule.

- The existing world-growth chronicler maintains the standing world record and handles continuity needs in the same pass, using episode evidence. Inspect results during the pilot and refine the rules; routine human approval is not required.

- Replace the world record pass before the full-system pilot. Fold the proposed lightweight consistency work into the existing world-growth chronicler rather than adding a separate agent or pass; adapt its history and evidence inputs.

- When a possible contradiction is detected, present the earlier record and ask the diviner to reconsider. If an apparent discrepancy remains or is detected after play, preserve the supported accounts and their sources as an attributed open question: potentially answerable through play, or open as a mystery where the story calls for it. Never silently invent a cause or discard an account. Inspect flags and outcomes during the pilot.

- Give the diviner the journals written in the most recent world episodes; make older journals searchable, including those of absent residents. Defer comparing journal access approaches unless the test or context costs make it useful.

- After building the continuity changes, test the full system with a fresh run that includes the other changes already made. Do not base the test on outputs from prior tests.

- Measure context use, runtime and story quality; resident arc size and future cast size are not settled.

- Explain the project as a perspectival story engine in the README, with due credit to Donna Haraway and Eduardo Viveiros de Castro. Explore the user's adaptation of multinaturalism and embodied, relational felt experience.

- Perspectives and material possibilities are fluid and shaped by residents' relationships with one another, objects, and the world. An object can mediate and transform a resident's reality. The Inkblob can, through mimicry, experience reality as another resident does. Sensory, embodied metaphors can edge into or shape material reality; keep these transformations legible to readers and viewers.

- When the Inkblob takes on another resident's perspective, it can experience that resident's way of being; the other resident's private memories remain their own. Do not tell the Inkblob this ability upfront: let the narrator and the Inkblob discover it through play.

- Adapt the existing narrator's instructions and outputs to handle perspectival encounters, and review the results in the full-system test. Multiple residents' perspectives can shape an encounter through felt experience, relationships, comparisons, and actions; what a happening is may unfold across turns. Carry distinct experiences forward without exposing private interpretations or flattening shared consequences.

- Provide a perspective toggle. In both settings residents retain embodied, situated perspectives and distinct voices. In the multinatural setting, their relational perspectives may also shape materially divergent realities; the standpoint setting uses a shared material situation. Animation of these effects is a later problem.

- Choose the perspective setting when starting a new story. The owner's keyboard story will start with multinatural ontology.

- Changing the perspective setting applies to future episodes; preserve prior history and its consequences. Explain the impact and how continuity is handled, and request confirmation before changing the setting.

# Implementation and checks

For review: [Revised world-growth prompt and JSON](multinaturalism-plan-world-growth-prompt-and-JSON-plan.md), [other verbatim prompt changes](multinaturalism-plan-verbatim-proposed-prompt-changes.md), [shared prompts, search and proposal policies](multinaturalism-plan-shared-wording-semantic-search-and-mode-blocks.md), and [detailed implementation and data contracts](multinaturalism-plan-detailed-implementation-and-data-contracts.md). The earlier world prompt remains visible in the other prompt page with the user's edits, but is superseded by the revised draft.

1. **Archive episode evidence.** Save a durable, sanitized divination with each completed episode; link its happenings to the available outcomes, turns and resident records by episode and existing event links. Mark journals as episode-level context and leave unattended outcomes unknown where the engine recorded no more. Check that records survive refreshed run folders and exclude private day details.

2. **Replace the world record pass and adapt world growth.** Feed the existing world-growth chronicler archived episode evidence and IDs. Extend that same pass to preserve concrete consequences needed for continuity, with uncertainty and evidence links. Continue its existing work on traces, mysteries, themes, deep-signal routing and world proposals; adapt schemas and contracts as needed. Check rehearsals, evidence lookup, signal routing and old-ledger handling; hold unsupported legacy data with a clear message.

3. **Assemble diviner context and retrieval.** Supply all resident arcs, the full standing record, recent-episode journals and recent happenings paired with available outcomes. Search older records, suggest material based on recent history and currents, and occasionally invite an older thread. Enforce diviner-specific access without widening resident or world-growth visibility. Check unattended events, divergent perspectives, an absent resident and empty results. Measure inputs, reserve output capacity and fail clearly if required material cannot fit.

4. **Support both perspective settings.** Choose a setting at new-story setup; the keyboard story uses multinatural ontology. Adapt the narrator and resident prompts and the round handoff so relational, sensory and material differences may develop across turns. Retain private knowledge, shared consequences, the map and dice outcomes. Record the setting per episode. When changing it, explain the forward-only effect and request confirmation, while preserving prior history. Check both settings, switching, multi-round encounters and Inkblob mimicry without access to another resident's private memories.

5. **Check continuity and document the project.** Flag possible inconsistencies and give the diviner relevant prior evidence for reconsideration, while allowing meaningful divergence and unexplained change. Preserve the flag and outcome for review. Update the machinery README to explain the perspectival story engine and its relationship to Haraway and Viveiros de Castro, identifying the project's artistic interpretation. Keep creative material in the private world repository.

6. **Run the fresh full-system pilot.** After implementation, run fresh sequential episodes using isolated copies of both story state and worldbuilding. Run enough to exercise an older journal leaving the recent window, a standing change and retrieval; choose the count from what is needed to observe the behaviors. Review the complete episode flow, source attribution, unnoticed events, privacy, context and runtime, consistency flags and reader legibility. Compare journal strategies only if this run gives a reason. Ask before sending anything to the keyboard.

# Proposed data handoffs

- **Episode archive:** retain original sanitized divination, actual recorded outcomes and links to source records. Record missing or uncertain links explicitly; an unattended happening may have only an initial description and a closing turn.

- **Resident views:** retain each resident's own experience and journals under existing visibility rules. The diviner receives an explicitly authorized view with attribution; other residents do not inherit journal access.

- **Standing continuity:** each retained consequence should link to the episode evidence and preserve whose experience, if any, supports it. The model's citation is traceability, not proof of correctness.

- **Round handoff:** provide each resident their own sensory outcome, carry consequential state into the next round, and expose to others only what reaches their senses. Do not force differing experiences into a single definitive description.

- **Setting:** save which perspective mode applied to each episode; preserve history across changes. Reconcile any mode change with an in-progress episode before implementation.

## Proposed record shapes for review

These are illustrative contracts, not existing schemas. Keep original source records available; do not infer links or outcomes that were not recorded.

```json
{
  "episode_id": "episode-002",
  "perspective_mode": "multinatural",
  "happenings": [
    {
      "source_id": "episode-002/happening-1",
      "divination": {"source_ref": "episode-002/divination", "status": "began"},
      "outcomes": [{"source_ref": "episode-002/round-1", "status": "recorded"}],
      "resident_views": [{"resident": "cat", "source_ref": "episode-002/cat/notice-1"}],
      "unresolved": true
    }
  ],
  "episode_journals": [{"resident": "cat", "source_ref": "episode-002/cat/journal"}]
}
```

The source ID is scoped to the episode and links source data; the model does not use it to assign private knowledge. The absence of a recorded outcome is not an invented resolution. Journals remain episode-level references unless a reliable event-level link exists. Preserve sanitized source material itself, not only pointers into temporary run directories.

```json
{
  "text": "A specific consequence, retaining uncertainty where needed.",
  "experiences": [{"episode_id": "episode-002", "experience": "A specific recorded occurrence supporting it."}]
}
```

This illustrates a proposed world-growth item using the resident-growth per-item experiences pattern. Preserve supporting evidence on revision and avoid making private journal content into a world fact. See the revised prompt for full append, revise, fade, proposal and signal examples.

## Prompt changes to review

- **Diviner:** read the full standing record, attributed arcs, recent-episode journals and recent happenings with outcomes; search older records when useful. Treat resident accounts as situated and allow unanswered or unattended happenings. Set conditions in motion without prescribing resident choices.

- **Narrator, multinatural:** use each resident's sensory, felt and relational encounter to resolve actions across turns. More than one perspective may shape what follows; comparisons are only one possible influence. Preserve what others can actually perceive and keep the nature of an encounter open when the story has not established it.

- **Narrator, standpoint:** retain embodied, situated resident accounts while resolving a shared material situation. Both modes honor the map, rolls and resident agency.

- **Inkblob:** taking another resident's form can open their way of experiencing reality; it does not transfer that resident's private memories.

- **World-growth chronicler:** in the existing pass, also ask what occurred that needs to remain available to prevent accidental continuity breaks. Cite episode evidence and preserve uncertainty, distinct perspectives and relational consequences. Do not interpret every difference as an error or make a single sensory impression into a permanent world rule. Keep its existing growth responsibilities.

- **Reconsideration:** present a possible conflict and its earlier evidence to the diviner. Invite it to revise or retain an intentional, narratively supported change; log the result without assuming every flag is accurate.

Exact wording, schema validation, source visibility, selection limits and handling of existing state are implementation-review items, not approved final designs.

# Review and limits

A model may overlook a continuity issue or flag a meaningful divergence. Prompt-size checks cannot prove that the model attended to every detail; qualitative review remains necessary. The current growth pass depends on world-record history and evidence IDs, so replacing it requires a coordinated handoff, not deletion of one call. Specific data structures and prompt wording should be reviewed with the owner.

Sources: [Haraway, Situated Knowledges](https://s3.amazonaws.com/files.commons.gc.cuny.edu/wp-content/blogs.dir/11202/files/2020/02/Haraway_Situated-Knowledges_1988.pdf); [Viveiros de Castro, Cosmological Deixis and Amerindian Perspectivism](https://johannesneurath.wordpress.com/wp-content/uploads/2012/08/3-viveirosdecastro-deixisoriginal.pdf).

# Questions for the pilot

- Does the world-growth chronicler retain important continuity changes without promoting passing impressions into facts? Do context use and runtime remain acceptable?

- Do retrieval and older-thread invitations bring back useful material without making diviner responses too literal or repetitive?

- Does the replacement archive provide enough evidence and context for the growth pass, including its existing signal routing?

- How many fresh episodes are needed to observe a journal leaving the recent window and an older thread returning?

- Can the narrator carry distinct, relational realities across turns in a way readers can follow? Do continuity checks avoid flattening meaningful differences?

# Open design choices

- For world proposals, notify and proceed by default. Make delivery channels independently configurable: open a local text file in Notepad, retain details in the episode report, and offer a best-effort desktop notification. Keep an audit regardless of channel delivery.

- Confirm the proposed common per-item `experiences` contract, including whether the resident record pass should be migrated as well as world growth; preserve legacy evidence without inventing experience descriptions.

## World consistency objects

The World Growth Chronicler maintains a separate evidence-linked `world_consistency` ledger for material things, places, phenomena, commitments and other conditions. Entries can hold multiple situated accounts and link a phenomenon to several scenes where it may be perceptible. Empty perspectives mean that the source establishes no resident perceived the account; unknown perception is represented separately. The Diviner receives the complete active ledger in the pilot; the Narrator receives relevant, visibility-checked scene context. See the [complete World Growth prompt and JSON](multinaturalism-plan-world-growth-prompt-and-JSON-plan.md) and [implementation contracts](multinaturalism-plan-detailed-implementation-and-data-contracts.md).
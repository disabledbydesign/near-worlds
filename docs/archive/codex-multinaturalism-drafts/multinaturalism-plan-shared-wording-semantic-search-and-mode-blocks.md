

These are proposed exact additions for review. They supplement the earlier prompt draft; they do not replace the user's edited narrator multinatural block. Assemble mode selection with an explicit validated story-mode selector, not the current audience-tag `when` mechanism, which does not yet support perspective mode. Capture a mode for each episode; supply historically relevant mode context when a later check considers an episode from a different mode.

## Diviner: semantic retrieval explanation

Target: insert after the Diviner's `The histories you receive` block in `prompts/roles/diviner-job.md`. The archive exploration prompt retains the user's wording; its ID-list field is `lookup_episodes`, matching the resident chronicler. Individual experience objects use `episode_id`.

Code uses retrieval-augmented generation (RAG) to search the archive. A semantic search can find earlier material by similarity of meaning as well as exact words; code may also use names, places, and keyword matches. Search results and previews are leads, not proof that a thread is relevant or that you have seen its source. Request the full permitted record when you need to understand what happened.

You may receive suggestions from recent world history and the day's currents, along with an occasional older thread offered without a current match. These are invitations, not obligations. Follow a thread when it belongs in this episode; a quiet episode or a new direction is also welcome.

Implementation must actually attempt local embedding-based semantic search in this path. If an embedding service is unavailable and lexical search is used, label that fallback in the supplied context and diagnostics; do not silently describe the fallback as semantic. If required retrieval is unavailable, hold the run or return an explicit empty/fallback state rather than inventing evidence. Match and merge this wording with the existing paragraph so it appears once in the assembled prompt.

## Resident growth: proposed wording addition

Target: `machinery/prompts/roles/chronicler-growth-resident.md`, immediately after the existing paragraph beginning “Code (using RAG) may show you compact previews of quiet notes”. The existing request shapes and visibility rules remain.

These previews are invitations, not obligations. Follow a thread when it belongs in this episode; a quiet episode or a new direction is also welcome. A preview may echo an earlier experience without belonging to the present moment. Let {name}'s own experience guide what you pursue, and leave a thread untouched when nothing has developed.

## Diviner: multinatural mode insert

Target: `machinery/prompts/roles/diviner-multinatural.md`, selected only when the current episode uses the multinatural mode. This is a role-specific adaptation of the user's narrator text, not a copy of narrator-only instructions.

## Relational, changing realities

Residents encounter the world through their bodies, senses, histories, and relationships with one another and with the world. Their felt and material realities may differ, meet, and change. More than one resident's experience can shape what unfolds. Sensation, bodily response, memory, action, relationship, and comparison may all matter.

A material object or substance may mediate how realities meet or change. A resident's metaphor or comparison may edge into material reality; at other times a change may be subtle or take several rounds. What a happening is may unfold through encounters, and need not resolve into a single answer.

Set conditions in motion that leave room for these possibilities. Do not decide what any resident feels, notices, or does, and do not prescribe an outcome or a transformation. Their perspectives emerge through their own actions, relationships, senses, and the unfolding episode.

## Continuity detection: mode-aware addition

Target: append to `machinery/prompts/roles/diviner-continuity-detect.md` when the current draft or earlier cited episode was produced in multinatural mode. Code supplies the mode of the draft and each cited record.

## Reading experiences across modes

The current draft and the earlier records may have been produced under different perspective settings. Read the supplied setting and evidence for each record. Do not rewrite an earlier experience to fit the current setting.

In multinatural episodes, embodied and relational experiences can shape different material possibilities for different residents and can change over time. Such differences, unfinished meanings, and unknown outcomes are not in themselves continuity errors. An accidental inconsistency is a specific conflict with a recorded consequence under the relevant circumstances, where no recorded change or unresolved possibility makes room for it. Flag the concrete passage and prior evidence when you find such a candidate; do not force one universal interpretation.

## Existing world context and voice

The existing `chronicler.world` assembly already supplies shared opening, selected seed sections on tone, themes, wants, environment, sky, seedling and cosmology, map reach, cast overview, prior state and a world-scoped episode slice. Preserve those sections and show the owner the rendered prompt. The world-growth role should write in the Diviner's in-world voice, but should not receive the owner's day reading or imply it is the Diviner itself. The revised world-growth prompt supplies detailed instructions for each root field on top of that context.

# Consistency of evidence contracts

Resident growth already uses per-item `experiences: [{episode_id, experience}]`; world growth currently uses a root `evidence` array with `episodes`. Resident historical-arc edits use a per-item `evidence` list of episode IDs. Proposed unification: new world-growth, resident-growth and resident-record changes use the per-item `experiences` shape and common validation, including structured removals/fades and proposals. Change resident record schema, staging, validators, prompts, tests and downstream consumers together. Do not fabricate experience descriptions for existing ID-only records: retain legacy evidence and version-aware read compatibility, and design any migration explicitly. If full unification of resident record is undesired, decide that in review before implementation.

# Structural proposal policy toggle

Current code flags `world_proposals` in summaries and writes a proposal flag into the evolution log when applied. It does not provide a complete approval interface or automatically create proposed world objects. The following is a proposed new config, not current behavior:

```toml
[world_proposals]
handling = "notify" # "review", "notify", or "automatic"
```

- `review`: stage a concrete proposal and hold its structural application for a human decision; preserve the episode and clearly report what is pending.

- `notify`: apply a validated, supported proposal and deliver the configured local notifications without waiting for an owner response. Keep the proposal and its outcome in the durable audit even if a presentation channel is disabled or fails.

- `automatic`: apply a validated, supported proposal and record it in the audit, without a separate notification.

All three preserve the proposal and its supporting experiences. Only supported typed operations with complete validated payloads may apply. The current `{kind,name,proposal,why}` prose alone is not a safe or complete executable payload for creating a map place or resident. If a proposal cannot be translated into a valid concrete change, leave it pending and report it in every mode; do not invent missing fields. Apply state, archive and changes in one recoverable transaction. Distinguish review of structural world proposals from automatically applying ordinary evidence-backed standing entries.

For the owner's story, use `notify` by default. Delivery channels are independently configurable: write a local text notification and open it in Notepad, include details in the episode report, and show a best-effort Windows desktop notification. Keep notification delivery separate from the canonical proposal audit so another channel can replace any of these. Clearly report a failed channel; do not silently lose the recorded notice or undo an applied change. Do not send email or external messages without explicit authorization.

## Proposed local notification settings

```toml
[world_proposals]
handling = "notify" # "review", "notify", or "automatic"

[world_proposals.notifications]
open_text_file = true
episode_report = true
desktop = true
```

This is proposed configuration, not existing code. The text file provides a plain-language local record and can open in Notepad when a relevant notification is created. The episode report retains proposal details; the desktop banner is a best-effort prompt. Channel settings affect presentation, not the proposal policy or durable audit. Use small, independent channel interfaces so alternatives can be added without rewriting proposal handling. Store machine-specific paths or commands in local config, not in either repository.
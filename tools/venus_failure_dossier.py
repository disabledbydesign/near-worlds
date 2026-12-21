"""Failure dossier: a factual report on one Chronicler call that stayed invalid.

Written next to the call's files as ``<stem>-failure.md`` whenever a call is contained
(its changes dropped, the episode applied) or held. It is for whoever fixes the prompt:
which rule failed, the exact error messages of every attempt, the offending field of
each reply verbatim, the parts of the model's input that field depends on, and the
file names of the full inputs and replies (``<stem>-failure-attempt-NN-input.txt`` and
``-reply.json``). It quotes; it does not interpret.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import venus_currents as vc

# Reply fields, longest first so `world_developing_notes` is not read as `developing_notes`.
# `revise` (the consolidation call's only change field) comes last, so `world_knowledge.revise[1]`
# still names `world_knowledge`.
FIELDS = ("world_developing_notes", "relationship_updates", "withdraw_staged_changes", "lookup_map_history",
          "search_quiet_notes", "deep_signal_update", "world_knowledge", "emergent_traits", "form_vocabulary",
          "developing_notes", "emerging_themes", "world_proposals", "lookup_episodes", "open_mysteries",
          "world_entries", "known_places", "arc", "revise")
# Error prefixes that name a field differently from its reply key.
ALIASES = (("relationship target", "relationship_updates"), ("relationship ", "relationship_updates"),
           ("invalid known_places", "known_places"))
# The key a field's resulting list has in a staged preview.
PREVIEW_KEYS = {"world_knowledge": "knowledge", "relationship_updates": "relationships",
                "world_entries": "world_entries_after_this_episode",
                "open_mysteries": "open_mysteries_after_this_episode",
                "emerging_themes": "emerging_themes_after_this_episode",
                "world_developing_notes": "world_developing_notes_after_this_episode",
                "deep_signal_update": "signal_values", "world_proposals": "world_proposals_for_the_episode_report",
                "revise": "entries_after_consolidation"}
STAGED_HEADING = "## Staged changes and resulting preview"


def field_sections(block_text: dict) -> dict[str, list[str]]:
    """Input headings each field depends on (headings start the line; matched by prefix)."""
    wp = block_text.get("world_passes") or {}
    consolidation = block_text.get("consolidation") or {}
    form = (block_text.get("body_vocab") or {}).get("form_heading")
    return {
        "form_vocabulary": [h for h in (form, "### Current numbered `form_vocabulary`") if h],
        "emergent_traits": ["### Current numbered `emergent_traits`"],
        "world_knowledge": ["### Current numbered `world.knowledge`"],
        "known_places": ["## Your resident's numbered known_places"],
        "relationship_updates": ["### Current directional relationships", "## Eligible relationship residents"],
        "developing_notes": ["## Your private active developing notes", "## Quiet notes linked to recalled episodes"],
        "arc": ["## Historical arc (numbered; revise by number)"],
        "world_entries": [h for h in (wp.get("world_entries_heading"),) if h],
        "open_mysteries": [h for h in (wp.get("mysteries_heading"),) if h],
        "emerging_themes": [h for h in (wp.get("themes_heading"),) if h],
        "world_developing_notes": [h for h in (wp.get("world_developing_notes_heading"),) if h],
        "deep_signal_update": [h for h in (wp.get("signal_heading"),) if h],
        "world_proposals": [h for h in (wp.get("turns_heading"),) if h],
        "revise": [h for h in (consolidation.get("entries_heading"),) if h],
    }


def field_of(error: str) -> str | None:
    """The reply field an error message names, or None."""
    text = str(error)
    for prefix, field in ALIASES:
        if text.startswith(prefix):
            return field
    head = text.split(":", 1)[0]
    # The earliest field named in the head wins: an item label can quote the item's
    # own text, which may name another field later on.
    found = [(m.start(), FIELDS.index(field), field) for field in FIELDS
             if (m := re.search(rf"(^|[^a-z_]){field}([^a-z_]|$)", head))]
    if found:
        return min(found)[2]
    for field in FIELDS:
        if re.search(rf"(^|[^a-z_]){field}([^a-z_]|$)", text):
            return field
    return None


def section(text: str, heading: str) -> str | None:
    """The first section whose heading line starts with ``heading``, up to the next heading of its level or higher."""
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if line.startswith(heading):
            level = len(line) - len(line.lstrip("#"))
            out = [line]
            for nxt in lines[i + 1:]:
                m = re.match(r"^(#+) ", nxt)
                if m and len(m.group(1)) <= level:
                    break
                out.append(nxt)
            return "\n".join(out).rstrip()
    return None


def bullets(text: str, field: str) -> list[str]:
    """Prompt bullets that define the field: lines starting ``- **`field`` plus their indented sub-bullets."""
    lines, out = text.splitlines(), []
    for i, line in enumerate(lines):
        if line.startswith(f"- **`{field}"):
            block = [line]
            for nxt in lines[i + 1:]:
                if nxt.startswith("  ") and nxt.strip():
                    block.append(nxt)
                else:
                    break
            out.append("\n".join(block))
    return out


def _find_key(value: Any, key: str) -> Any:
    if isinstance(value, dict):
        if key in value:
            return value[key]
        for item in value.values():
            found = _find_key(item, key)
            if found is not None:
                return found
    return None


def staged_material(system: str, field: str) -> str | None:
    """From the last staged-changes section of the input: that field's staged changes and its preview."""
    start = system.rfind("\n" + STAGED_HEADING)
    if start < 0:
        return None
    body = system[start + len(STAGED_HEADING) + 1:].lstrip("\n")
    try:
        data, _ = json.JSONDecoder().raw_decode(body)
    except ValueError:
        return None
    staged = [c for c in data.get("staged_changes") or [] if c.get("field") == field]
    preview = _find_key(data.get("preview"), PREVIEW_KEYS.get(field, field))
    parts = [f"Staged changes for `{field}` shown in the input (`staged_changes`):",
             "```json", json.dumps(staged, ensure_ascii=False, indent=1), "```"]
    if preview is not None:
        parts += [f"The preview's `{PREVIEW_KEYS.get(field, field)}` shown in the input (list positions are not numbers):",
                  "```json", json.dumps(preview, ensure_ascii=False, indent=1), "```"]
    return "\n".join(parts)


def write_dossier(chron_dir: Path, stem: str, *, label: str, episode: int, outcome: str, reason: str,
                  attempts: list[dict], block_text: dict, extra_files: list[str] | None = None,
                  dropped_parts: list[dict] | None = None) -> Path:
    """Write ``<stem>-failure.md`` and the failing attempts' full inputs and replies; return the dossier path.

    ``dropped_parts`` (a partly contained round, ``venus_reply_parts.contain``) adds a
    "Dropped parts" section: each dropped part or item verbatim, with its reason.
    """
    chron_dir = Path(chron_dir)
    chron_dir.mkdir(parents=True, exist_ok=True)
    # The failing call is the last one made; earlier calls in the loop passed.
    final = [a for a in attempts if a.get("base") == attempts[-1].get("base")] if attempts else []
    lines = [f"# Failure dossier: `{label}`", "",
             f"- **Episode:** {episode}",
             f"- **Call:** `{label}`" + (f" (failing round: `{final[0]['base']}`)" if final else ""),
             f"- **Outcome:** {outcome}",
             f"- **Reason:** {reason}", ""]
    fields: list[str] = []
    files: list[str] = []
    for number, attempt in enumerate(final, 1):
        name = f"{stem}-failure-attempt-{number:02d}"
        messages = attempt.get("messages") or []
        (chron_dir / f"{name}-input.txt").write_text(vc.model_input_text(messages), encoding="utf-8")
        reply = attempt.get("raw") if isinstance(attempt.get("raw"), str) else json.dumps(attempt.get("reply"), ensure_ascii=False, indent=1)
        (chron_dir / f"{name}-reply.json").write_text(reply or "", encoding="utf-8")
        files += [f"{name}-input.txt", f"{name}-reply.json"]
        errors = attempt.get("errors") or []
        lines += [f"## Attempt {number} (`{attempt.get('call')}`)", "", "Error messages, exactly as returned:", ""]
        lines += [f"- {e}" for e in errors] or ["- (none recorded for this attempt)"]
        lines.append("")
        attempt_fields = list(dict.fromkeys(f for f in (field_of(e) for e in errors) if f))
        fields += [f for f in attempt_fields if f not in fields]
        parsed = attempt.get("reply")
        for field in attempt_fields:
            lines.append(f"Reply field `{field}`, verbatim:")
            lines.append("")
            if isinstance(parsed, dict) and field in parsed:
                lines += ["```json", json.dumps(parsed[field], ensure_ascii=False, indent=1), "```"]
            else:
                lines.append("(the reply has no such field)")
            lines.append("")
        if not attempt_fields:
            lines += ["No reply field is named in these errors; the full reply is in "
                      f"`{name}-reply.json`.", ""]
    if not final:
        lines += ["No attempt was recorded for this call.", ""]
    if dropped_parts:
        lines += ["## Dropped parts", "",
                  "Only these were dropped from the round; the rest of the reply passed validation and went on.", ""]
        for record in dropped_parts:
            lines += [f"### `{record.get('part')}`" + (f" ({record['operation']})" if record.get("operation") else ""), "",
                      f"- **Reason:** {record.get('reason')}"]
            if record.get("change_id"):
                lines.append(f"- **Staged change:** `{record['change_id']}`")
            lines += ["", ("Withdrawn from the staged changes, verbatim:" if record.get("change_id")
                           else "Dropped from this round's reply, verbatim:"), "",
                      "```json", json.dumps(record.get("item"), ensure_ascii=False, indent=1), "```", ""]
            if record.get("withdrawn_staged"):
                lines += ["Staged changes of this part from earlier rounds, withdrawn with it, verbatim:", "",
                          "```json", json.dumps(record["withdrawn_staged"], ensure_ascii=False, indent=1), "```", ""]
    system = ""
    if final:
        system = next((m.get("content", "") for m in final[-1].get("messages") or [] if m.get("role") == "system"), "")
    sections = field_sections(block_text)
    for field in fields:
        lines += [f"## Input the field `{field}` depends on (from the last attempt's input)", ""]
        found = False
        for text in bullets(system, field):
            lines += ["The field's bullet in the prompt:", "", text, ""]
            found = True
        for heading in sections.get(field, []):
            body = section(system, heading)
            if body:
                lines += [f"Input section `{heading}`:", "", "````markdown", body, "````", ""]
                found = True
        staged = staged_material(system, field)
        if staged:
            lines += [staged, ""]
            found = True
        if not found:
            lines += ["(no input section is mapped for this field)", ""]
    lines += ["## Files", ""]
    lines += [f"- `{f}`" for f in files + list(extra_files or [])] or ["- (none)"]
    path = chron_dir / f"{stem}-failure.md"
    path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    return path

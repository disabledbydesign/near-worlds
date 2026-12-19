"""The two sequential world Chronicler passes (plan §1.3, §2.3).

Pass 1, ``chronicler.record.world`` (temperature 0.4), tends ``world_entries``.
Pass 2, ``chronicler.growth.world`` (temperature 0.55), runs after Pass 1
confirms and reads Pass 1's staged entries as read-only context; it tends
``open_mysteries``, its own ``world_developing_notes`` (working threads kept in
the ledger and shown to no other role; a note citing three or more distinct
episodes is marked ready and can be promoted into a theme), ``emerging_themes``
(three or more distinct cited episodes), the deep signal and report-only ``world_proposals``. Both read the outward world only and are driven by
``venus_chronicler_drafts.run_incremental_loop``. Nothing is applied here: the
caller applies both confirmed replies together inside the ``before/`` boundary.
Every call's verbatim input and reply is saved beside the other Chronicler files.
"""
from __future__ import annotations

import copy
import json
import os
import re
from pathlib import Path
from typing import Any, Callable

import config
import venus_chronicler_drafts as vdrafts
import venus_currents as vc
import venus_failure_dossier as vdossier
import venus_growth_contract as vgrowth
import venus_numbered_targets as vtargets
from venus_memory import OllamaEmbedder
from venus_world_entries import (ENTRY_KINDS, NearDuplicateEntries, active_world_entries, apply_code_fades, apply_world_entries_ops,
                                 check_entry_checks, render_anchor_vocabulary, render_numbered_world_entries,
                                 unseen_phenomena, validate_world_entries_reply)

RECORD_LABEL = "chronicler.record.world"
GROWTH_LABEL = "chronicler.growth.world"
TEMPERATURES = {RECORD_LABEL: 0.4, GROWTH_LABEL: 0.55}
SOFT_WORLD_ENTRIES = 15
SOFT_OPEN_MYSTERIES = 12
SOFT_EMERGING_THEMES = 8
THEME_MIN_EPISODES = 3
PROPOSAL_KINDS = ("new_place", "newcomer_sheet", "rare_happening", "happening_turn")
GROWTH_FIELDS = ("open_mysteries", "world_developing_notes", "emerging_themes", "world_proposals")
NOTE_OPERATIONS = ("start", "append_experience", "promote", "set_status")
NOTE_STATUSES = ("active", "quiet")
# Added to an unknown-ID append_experience error when the same reply starts a note.
STARTED_NOTE_FACT = (" A note started in this reply has no ID until code assigns one after the reply, so no item in the "
                     "reply can name it: a started note takes all of tonight's experiences in its own start item's "
                     "experiences_append list. append_experience targets only note IDs listed under the supplied active notes.")

# Plan §3.8, gentle verification for both world passes. Pass 2 adds the
# bracketed signal clause; Pass 1 omits it.
_VERIFY = ("Look over your staged changes and preview to check that each update landed as you meant it to. "
           "Check that every entry stays faithful to the recorded world-facing episode, preserves uncertainty and distinct perspectives, "
           "and keeps the tactile lakeside register—withdraw or adjust anything that invented an outcome, flattened a difference, "
           "slipped into essay abstractions, or turned a single occasion into a law. Never repeat edits already listed in `staged_changes`—"
           "they are already kept unless you list their ID in `withdraw_staged_changes` (to replace a staged item, withdraw its ID in the same reply). "
           "Return only new changes or withdrawals and any lookups, or return empty changes, lookups, and withdrawals{signal} to confirm.")
RECORD_VERIFY = _VERIFY.format(signal="")
GROWTH_VERIFY = _VERIFY.format(signal=" with the complete signal values shown in the preview")


def current_happening_turns(rules: dict | None = None) -> list[str]:
    """The turns dice can currently roll for happenings: the keys of ``rules/dice.toml`` ``[turns]``."""
    import venus_dice as vdice
    return list(vdice.rule(rules if rules is not None else vdice.load_rules(), "turns"))


class WorldPassHeld(RuntimeError):
    """A world pass did not confirm or failed validation; nothing was applied.

    ``label``, ``kind``, ``contained``, ``errors`` and ``attempts`` describe the failed
    call (see ``venus_chronicler_drafts.containable``); ``dossier`` is its failure report.
    """

    def __init__(self, message: str, *, label: str = "", kind: str = "invalid", contained: bool = False,
                 errors: list[str] | None = None, attempts: list[dict] | None = None, dossier: Path | None = None) -> None:
        super().__init__(message)
        self.label, self.kind, self.contained = label, kind, contained
        self.errors, self.attempts, self.dossier = list(errors or []), list(attempts or []), dossier


def temperature_for(label: str, default: float) -> float:
    """The pass temperature for a call label (including .retry/.verify suffixes)."""
    for prefix, temperature in TEMPERATURES.items():
        if label == prefix or label.startswith(prefix + "."):
            return temperature
    return default


# ---------------------------------------------------------------------------
# Items: open_mysteries and emerging_themes
# ---------------------------------------------------------------------------

def normalize_items(items: list | None) -> list[dict]:
    """Items are {"text", "experiences", "history"}, plus ``"active": False`` once
    faded; a bare string has no record yet."""
    out = []
    for item in items or []:
        if isinstance(item, dict):
            norm = {"text": str(item.get("text") or ""), "experiences": copy.deepcopy(item.get("experiences") or []),
                    "history": copy.deepcopy(item.get("history") or [])}
            if item.get("active", True) is False:
                norm["active"] = False
            out.append(norm)
        else:
            out.append({"text": str(item), "experiences": [], "history": []})
    return out


def active_items(items: list | None) -> list:
    """Items still open: a faded mystery stays in the ledger's history, inactive."""
    return [item for item in items or [] if not isinstance(item, dict) or item.get("active", True) is not False]


def item_text(item: Any) -> str:
    return str(item.get("text") or "") if isinstance(item, dict) else str(item)


def apply_growth_ops(items: list | None, ops: dict) -> list[dict]:
    """Apply validated append/revise/fade operations against the active items' numbers.

    Revise keeps earlier text and sources in history; fade keeps the item, inactive,
    with its fading sources in history.
    """
    slots = normalize_items(items)
    active = active_items(slots)
    merged: set[int] = set()
    for rev in ops.get("revise") or []:
        indices = sorted(rev["replace"])
        target = active[indices[0] - 1]
        history = list(target["history"]) + [{"text": target["text"], "experiences": target["experiences"]}]
        for index in indices[1:]:
            other = active[index - 1]
            history.extend(other["history"])
            history.append({"text": other["text"], "experiences": other["experiences"]})
            merged.add(id(other))
        target.update({"text": rev["text"], "experiences": copy.deepcopy(rev["experiences"]), "history": history})
    for fade in ops.get("fade") or []:
        target = active[fade["index"] - 1]
        target["history"].append({"fade": copy.deepcopy(fade["experiences"])})
        target["active"] = False
    result = [item for item in slots if id(item) not in merged]
    result.extend({"text": item["text"], "experiences": copy.deepcopy(item["experiences"]), "history": []}
                  for item in ops.get("append") or [])
    return result


# ---------------------------------------------------------------------------
# world_developing_notes: Pass 2's own working threads (never shown to other roles)
# ---------------------------------------------------------------------------

def normalize_notes(notes: list | None) -> list[dict]:
    """Stored notes are {"id", "status", "text", "experiences"}; a ledger without any is []."""
    out = []
    for note in notes or []:
        if isinstance(note, dict) and isinstance(note.get("id"), str):
            out.append({"id": note["id"], "status": note.get("status") if note.get("status") in NOTE_STATUSES else "active",
                        "text": str(note.get("text") or ""), "experiences": copy.deepcopy(note.get("experiences") or [])})
    return out


def active_notes(notes: list | None) -> list[dict]:
    return [note for note in normalize_notes(notes) if note["status"] == "active"]


def note_episodes(note: dict) -> list[str]:
    """The distinct episode IDs a note's experiences cite, sorted."""
    return sorted({e["episode_id"] for e in note.get("experiences") or []
                   if isinstance(e, dict) and isinstance(e.get("episode_id"), str)})


def ready_count(note: dict) -> int | None:
    """The episode count for a ready mark: an active note citing THEME_MIN_EPISODES or more distinct episodes; else None."""
    if note.get("status") != "active":
        return None
    count = len(note_episodes(note))
    return count if count >= THEME_MIN_EPISODES else None


def _with_appends(notes: list | None, ops: dict | None) -> list[dict]:
    """The notes after this reply's append_experience items, before any status change."""
    result = normalize_notes(notes)
    by_id = {note["id"]: note for note in result}
    for change in (ops or {}).get("append_experience") or []:
        by_id[change["id"]]["experiences"].extend(copy.deepcopy(change["experiences_append"]))
    return result


def promoted_themes(notes: list | None, ops: dict | None) -> list[dict]:
    """The themes built by validated ``promote`` items: the model's text and the note's
    full experience trail, including this reply's append_experience items on that note."""
    by_id = {note["id"]: note for note in _with_appends(notes, ops)}
    return [{"text": change["text"].strip(), "experiences": copy.deepcopy(by_id[change["id"]]["experiences"])}
            for change in (ops or {}).get("promote") or []]


def apply_notes_ops(notes: list | None, ops: dict | None) -> list[dict]:
    """Apply validated note operations; untouched notes and every note's text are kept.

    ``append_experience`` applies first; a promoted note is then quieted (its theme
    comes from ``promoted_themes``). A started note gets the next code-assigned
    ``wnote-NNN`` ID for this collection. A reply saved before ``promote`` existed
    has none.
    """
    ops = ops or {}
    result = _with_appends(notes, ops)
    by_id = {note["id"]: note for note in result}
    for change in ops.get("promote") or []:
        by_id[change["id"]]["status"] = "quiet"
    for change in ops.get("set_status") or []:
        by_id[change["id"]]["status"] = change["status"]
    number = max((int(m.group(1)) for ident in by_id if (m := re.fullmatch(r"wnote-(\d+)", ident))), default=0)
    for start in ops.get("start") or []:
        number += 1
        result.append({"id": f"wnote-{number:03d}", "status": "active", "text": start["text"],
                       "experiences": copy.deepcopy(start["experiences_append"])})
    return result


def validate_notes_ops(ops: Any, notes: list | None, authorized: set[str],
                       check_story_dates: Callable[[str, list[str], list[str]], None]) -> list[str]:
    """Only supplied (active) note IDs and authorized episodes; one status change per note (repeated appends merge)."""
    field = "world_developing_notes"
    if not isinstance(ops, dict):
        return [f"{field}: expected an operations object"]
    supplied = {note["id"] for note in active_notes(notes)}
    errors: list[str] = []
    promoting = {item.get("id") for item in ops.get("promote") or [] if isinstance(item, dict)} if isinstance(ops.get("promote"), list) else set()
    for operation in NOTE_OPERATIONS:
        entries = ops.get(operation)
        if not isinstance(entries, list):
            errors.append(f"{field}.{operation}: expected a list")
            continue
        used: set[str] = set()
        for pos, item in enumerate(entries, 1):
            label = vtargets.reply_item(f"{field}.{operation}", pos, item)
            if not isinstance(item, dict):
                errors.append(f"{label}: expected an object")
                continue
            texts: list[str] = []
            if operation == "start":
                if not isinstance(item.get("text"), str) or not item["text"].strip():
                    errors.append(f"{label}: text must be nonempty")
                else:
                    texts.append(item["text"])
            else:
                ident = item.get("id")
                if not isinstance(ident, str) or ident not in supplied:
                    message = f"{label}: unknown note ID {ident!r}; use only the supplied active note IDs ({sorted(supplied)})"
                    if operation == "append_experience" and ops.get("start"):
                        message += "." + STARTED_NOTE_FACT
                    errors.append(message)
                elif ident in used and operation in ("set_status", "promote"):
                    # Repeated append_experience items on one note are merged in order;
                    # two status changes or promotions for one note are ambiguous.
                    errors.append(f"{label}: note ID {ident!r} used more than once in {operation}")
                elif operation == "set_status" and ident in promoting:
                    errors.append(f"{label}: note ID {ident!r} is promoted in this reply, and promote quiets it; "
                                  "one note takes promote or set_status, not both")
                else:
                    used.add(ident)
            if operation == "set_status":
                if item.get("status") not in NOTE_STATUSES:
                    errors.append(f"{label}: status must be one of {list(NOTE_STATUSES)}")
            elif operation == "promote":
                if not isinstance(item.get("text"), str) or not item["text"].strip():
                    errors.append(f"{label}: text must be nonempty")
                else:
                    texts.append(item["text"])
                if isinstance(ident, str) and ident in supplied:
                    appends = [change for change in ops.get("append_experience") or []
                               if isinstance(change, dict) and change.get("id") == ident
                               and isinstance(change.get("experiences_append"), list)]
                    note = next(n for n in active_notes(notes) if n["id"] == ident)
                    cited = note_episodes({"experiences": [*note["experiences"],
                                                           *(e for change in appends for e in change["experiences_append"])]})
                    if len(cited) < THEME_MIN_EPISODES:
                        errors.append(f"{label}: note ID {ident!r} cites {len(cited)} distinct episode ID(s) {cited}, counting "
                                      f"this reply's append_experience; promote needs {THEME_MIN_EPISODES} or more")
            else:
                errors.extend(_experience_errors(item, authorized, label, key="experiences_append"))
                texts.extend(str(e.get("experience") or "") for e in item.get("experiences_append") or [] if isinstance(e, dict))
            check_story_dates(label, texts, errors)
    return errors


def _experience_errors(item: dict, authorized: set[str], label: str, key: str = "experiences") -> list[str]:
    experiences = item.get(key)
    if not isinstance(experiences, list) or not experiences:
        return [f"{label}: {key} must be a nonempty list"]
    errors = []
    for exp in experiences:
        if not isinstance(exp, dict):
            errors.append(f"{label}: invalid experience")
            continue
        if not isinstance(exp.get("episode_id"), str) or exp["episode_id"] not in authorized:
            errors.append(vtargets.uncitable_episode(label, exp.get("episode_id"), authorized))
        if not isinstance(exp.get("experience"), str) or not exp["experience"].strip():
            errors.append(f"{label}: experience must be nonempty")
    return errors


def validate_growth_reply(reply: dict, mysteries: list, themes: list, authorized,
                          check_story_dates: Callable[[str, list[str], list[str]], None],
                          notes: list | None = None) -> list[str]:
    """Pass 2 rules the schema cannot hold: numbering, sources, note IDs, three-episode themes, signal values."""
    if not isinstance(reply, dict):
        return ["expected a JSON object"]
    errors: list[str] = []
    authorized = set(authorized)
    for field, current in (("open_mysteries", mysteries), ("emerging_themes", themes)):
        ops = reply.get(field)
        if not isinstance(ops, dict):
            errors.append(f"{field}: expected an operations object")
            continue
        count = len(active_items(current))
        used: dict[int, str] = {}
        for operation in ("append", "revise", "fade") if field == "open_mysteries" else ("append", "revise"):
            entries = ops.get(operation)
            if not isinstance(entries, list):
                errors.append(f"{field}.{operation}: expected a list")
                continue
            for pos, item in enumerate(entries, 1):
                label = vtargets.reply_item(f"{field}.{operation}", pos, item)
                if not isinstance(item, dict):
                    errors.append(f"{label}: expected an object")
                    continue
                if operation != "fade" and (not isinstance(item.get("text"), str) or not item["text"].strip()):
                    errors.append(f"{label}: text must be nonempty")
                if operation == "revise":
                    target_errors = vtargets.check_targets(label, "replace", item.get("replace"), count, used,
                                                           list_name=f"The numbered `{field}` list")
                    errors.extend(target_errors)
                    if not target_errors:
                        errors.extend(vtargets.duplicate_errors(label, item.get("text"), item.get("replace"),
                                                                [item_text(i) for i in active_items(current)],
                                                                list_name=f"The numbered `{field}` list"))
                elif operation == "fade":
                    errors.extend(vtargets.check_targets(label, "index", item.get("index"), count, used,
                                                         list_name=f"The numbered `{field}` list", single=True))
                errors.extend(_experience_errors(item, authorized, label))
                if field == "emerging_themes" and operation in ("append", "revise"):
                    cited = {e.get("episode_id") for e in item.get("experiences") or []
                             if isinstance(e, dict) and isinstance(e.get("episode_id"), str)}
                    if len(cited) < THEME_MIN_EPISODES:
                        errors.append(f"{label}: a theme must cite {THEME_MIN_EPISODES} or more distinct episode IDs in experiences "
                                      f"(found {len(cited)}); request a scrolled-out episode in lookup_episodes before citing it, "
                                      "or keep the thread in world_developing_notes")
                check_story_dates(label, [str(item.get("text") or ""), *(str(e.get("experience") or "") for e in item.get("experiences") or [] if isinstance(e, dict))], errors)
        errors.extend(vtargets.append_duplicate_errors(field, ops, [item_text(i) for i in active_items(current)],
                                                       list_name=f"The numbered `{field}` list"))
    note_ops = reply.get("world_developing_notes")
    if isinstance(note_ops, dict) and "promote" not in note_ops and set(note_ops) == set(NOTE_OPERATIONS) - {"promote"}:
        note_ops = {**note_ops, "promote": []}  # a reply saved before promote existed
    errors.extend(validate_notes_ops(note_ops, notes, authorized, check_story_dates))
    proposals = reply.get("world_proposals")
    if not isinstance(proposals, list):
        errors.append("world_proposals: expected a list")
        proposals = []
    for pos, item in enumerate(proposals, 1):
        label = vtargets.reply_item("world_proposals", pos, item)
        if not isinstance(item, dict):
            errors.append(f"{label}: expected an object")
            continue
        if item.get("kind") not in PROPOSAL_KINDS:
            errors.append(f"{label}: kind must be one of {list(PROPOSAL_KINDS)}")
        for key in ("name", "proposal", "why"):
            if not isinstance(item.get(key), str) or not item[key].strip():
                errors.append(f"{label}: {key} must be nonempty")
        errors.extend(_experience_errors(item, authorized, label))
        check_story_dates(label, [*(str(item.get(k) or "") for k in ("name", "proposal", "why")),
                                  *(str(e.get("experience") or "") for e in item.get("experiences") or [] if isinstance(e, dict))], errors)
    signal = reply.get("deep_signal_update")
    keys = ("active_signal_for_diviner", "pending_reply_for_away_anglerfish")
    if not isinstance(signal, dict) or any(k not in signal for k in keys):
        errors.append("deep_signal_update must give active_signal_for_diviner and pending_reply_for_away_anglerfish")
    else:
        for key in keys:
            if signal[key] is not None and not isinstance(signal[key], str):
                errors.append(f"deep_signal_update.{key} must be a string or null")
        check_story_dates("deep_signal_update", [str(signal.get(k) or "") for k in keys], errors)
    return errors


# ---------------------------------------------------------------------------
# Schemas (format=schema shapes only; input-dependent rules are validated above)
# ---------------------------------------------------------------------------

def entry_checks_schema(active_count: int) -> dict:
    """``entry_checks`` (G5): one check per numbered active entry the model chooses to check."""
    if active_count < 1:
        return {"type": "array", "maxItems": 0}
    check = {"type": "object", "properties": {
        "index": {"type": "integer", "enum": list(range(1, active_count + 1))},
        "status": {"type": "string", "enum": ["shown", "not_shown"]},
        "evidence_quote": {"type": ["string", "null"]}},
        "required": ["index", "status", "evidence_quote"], "additionalProperties": False}
    return {"type": "array", "items": check}


def record_schema(places, reaches, residents, *, has_entries: bool, active_count: int = 0) -> dict:
    anchor = {"type": "object", "properties": {
        "type": {"type": "string", "enum": ["place", "reach", "resident", "unknown"]},
        "id": {"type": "string", "enum": sorted(set(places) | set(reaches) | set(residents) | {"unknown"})}},
        "required": ["type", "id"], "additionalProperties": False}
    # G6: kind comes first, then the optional shorter span, then the text, so the
    # chronicler decides what sort of thing it records before describing it
    # (Ollama fills properties in schema order).
    entry = {"type": "object", "properties": {"kind": {"type": "string", "enum": list(ENTRY_KINDS)},
                                              "fade_after_unseen": {"type": ["integer", "null"], "enum": [1, None]},
                                              "text": {"type": "string"}, "where": {"type": "array", "items": anchor},
                                              "experiences": vgrowth.experiences_schema()},
             "required": ["kind", "fade_after_unseen", "text", "where", "experiences"], "additionalProperties": False}
    revision = copy.deepcopy(entry)
    revision["properties"]["replace"] = {"type": "array", "minItems": 1, "items": {"type": "integer", "minimum": 1}}
    revision["required"] = ["replace", "kind", "fade_after_unseen", "text", "where", "experiences"]
    if has_entries:
        entry["properties"]["differs_from"] = {
            "type": ["object", "null"], "properties": {
                "index": {"type": "integer", "minimum": 1},
                "difference": {"type": "string"},
            }, "required": ["index", "difference"], "additionalProperties": False,
        }
    fade = {"type": "object", "properties": {"index": {"type": "integer", "minimum": 1}, "experiences": vgrowth.experiences_schema()},
            "required": ["index", "experiences"], "additionalProperties": False}
    ops = {"append": {"type": "array", "items": entry},
           "revise": {"type": "array", "items": revision} if has_entries else {"type": "array", "maxItems": 0},
           "fade": {"type": "array", "items": fade} if has_entries else {"type": "array", "maxItems": 0}}
    # entry_checks comes first, so each kept entry is checked against tonight's
    # slice before any revise that a changed state calls for (G5).
    return {"type": "object", "properties": {
        "entry_checks": entry_checks_schema(active_count),
        "world_entries": {"type": "object", "properties": ops, "required": ["append", "revise", "fade"], "additionalProperties": False},
        "set_aside": vgrowth.set_aside_schema("passing_moment", "resident_body", "sky_or_weather", "other"),
        "lookup_episodes": {"type": "array", "items": {"type": "string"}},
        "withdraw_staged_changes": {"type": "array", "items": {"type": "string"}, "uniqueItems": True}},
        "required": ["entry_checks", "world_entries", "set_aside", "lookup_episodes", "withdraw_staged_changes"], "additionalProperties": False}


def notes_schema(note_ids: list[str]) -> dict:
    """``world_developing_notes``: start, append_experience, promote and set_status (IDs from the supplied notes)."""
    experiences = vgrowth.experiences_schema()
    start = {"type": "object", "properties": {"text": {"type": "string"}, "experiences_append": experiences},
             "required": ["text", "experiences_append"], "additionalProperties": False}
    ident = {"type": "string", "enum": list(note_ids)}
    append = {"type": "object", "properties": {"id": ident, "experiences_append": experiences},
              "required": ["id", "experiences_append"], "additionalProperties": False}
    status = {"type": "object", "properties": {"id": ident, "status": {"type": "string", "enum": list(NOTE_STATUSES)}},
              "required": ["id", "status"], "additionalProperties": False}
    promote = {"type": "object", "properties": {"id": ident, "text": {"type": "string"}},
               "required": ["id", "text"], "additionalProperties": False}
    closed = {"type": "array", "maxItems": 0}
    props = {"start": {"type": "array", "items": start},
             "append_experience": {"type": "array", "items": append} if note_ids else closed,
             "promote": {"type": "array", "items": promote} if note_ids else closed,
             "set_status": {"type": "array", "items": status} if note_ids else closed}
    return {"type": "object", "properties": props, "required": list(NOTE_OPERATIONS), "additionalProperties": False}


def growth_schema(*, has_mysteries: bool, has_themes: bool, note_ids: list[str] | None = None) -> dict:
    mysteries = vgrowth.numbered_schema(removable=True)
    mysteries["properties"]["fade"] = mysteries["properties"].pop("remove")
    mysteries["required"] = ["append", "revise", "fade"]
    if not has_mysteries:
        mysteries["properties"]["revise"] = {"type": "array", "maxItems": 0}
        mysteries["properties"]["fade"] = {"type": "array", "maxItems": 0}
    themes = vgrowth.numbered_schema()
    if not has_themes:
        themes["properties"]["revise"] = {"type": "array", "maxItems": 0}
    proposal = {"type": "object", "properties": {
        "kind": {"type": "string", "enum": list(PROPOSAL_KINDS)}, "name": {"type": "string"},
        "proposal": {"type": "string"}, "why": {"type": "string"}, "experiences": vgrowth.experiences_schema()},
        "required": ["kind", "name", "proposal", "why", "experiences"], "additionalProperties": False}
    signal = {"type": "object", "properties": {
        "active_signal_for_diviner": {"type": ["string", "null"]},
        "pending_reply_for_away_anglerfish": {"type": ["string", "null"]}},
        "required": ["active_signal_for_diviner", "pending_reply_for_away_anglerfish"], "additionalProperties": False}
    return {"type": "object", "properties": {
        "open_mysteries": mysteries, "world_developing_notes": notes_schema(note_ids or []),
        "emerging_themes": themes, "deep_signal_update": signal,
        "world_proposals": {"type": "array", "items": proposal},
        "set_aside": vgrowth.set_aside_schema("resident_behavior", "passing_detail", "other"),
        "lookup_episodes": {"type": "array", "items": {"type": "string"}},
        "withdraw_staged_changes": {"type": "array", "items": {"type": "string"}, "uniqueItems": True}},
        "required": ["open_mysteries", "world_developing_notes", "emerging_themes", "deep_signal_update",
                     "world_proposals", "set_aside", "lookup_episodes", "withdraw_staged_changes"], "additionalProperties": False}


# ---------------------------------------------------------------------------
# Saved handoffs
# ---------------------------------------------------------------------------

def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.tmp")
    tmp.write_text(text, encoding="utf-8", newline="\n")
    os.replace(tmp, path)


def _json(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, indent=1) + "\n"


class _CallLog:
    """Save each call's verbatim input and reply as it happens, so a held pass keeps them too."""

    def __init__(self, chron_dir: Path, stem: str) -> None:
        self.dir, self.stem, self.calls = Path(chron_dir), stem, []

    def wrap(self, caller: Callable) -> Callable:
        def call(label: str, messages: list[dict], schema: dict) -> dict:
            number = len(self.calls) + 1
            name = f"{self.stem}-call-{number:02d}"
            text = vc.model_input_text(messages)
            _write(self.dir / f"{name}-input.txt", text)
            if number == 1:
                _write(self.dir / f"{self.stem}-prompt.txt", text)
            entry = {"call": number, "label": label, "input": f"{name}-input.txt"}
            self.calls.append(entry)
            try:
                result = caller(label, messages, schema)
            except Exception as exc:
                entry["error"] = str(exc)
                _write(self.dir / f"{self.stem}-calls.json", _json(self.calls))
                raise
            raw = result.get("raw") if isinstance(result, dict) else None
            content = raw.get("message", {}).get("content") if isinstance(raw, dict) and isinstance(raw.get("message"), dict) else None
            reply = content if isinstance(content, str) else _json(result.get("parsed") if isinstance(result, dict) else result)
            _write(self.dir / f"{name}-reply.json", reply)
            entry.update({"reply": f"{name}-reply.json", "seconds": result.get("seconds") if isinstance(result, dict) else None})
            _write(self.dir / f"{self.stem}-calls.json", _json(self.calls))
            return result
        return call


# ---------------------------------------------------------------------------
# The passes
# ---------------------------------------------------------------------------

class WorldPasses:
    """Inputs, validation, previews and the run for both world passes of one episode."""

    def __init__(self, *, record_prompt: str, growth_prompt: str, episode: int, world_episodes: list[dict],
                 world_state: dict, signal: dict, places: dict, residents: dict[str, str], recent_window: int,
                 block_text: dict, check_story_dates: Callable[[str, list[str], list[str]], None],
                 happening_turns: list[str] | None = None, tonight_slice: str | None = None,
                 phenomenon_fade_after_unseen: int | None = None, entry_embedder: OllamaEmbedder | None = None) -> None:
        self.record_prompt, self.growth_prompt = record_prompt.strip(), growth_prompt.strip()
        # Tonight's outward episode slice exactly as Pass 1 receives it (the
        # assembled "This episode across the world" block); entry_checks quotes
        # are verified against it (G5).
        self.tonight_slice = tonight_slice
        self.entry_check_attempts: list[dict] = []
        # Checks that still failed after the retry, turned into not_shown (or dropped)
        # so the rest of Pass 1 applies; listed in the entry-checks report.
        self.failed_checks_converted: list[dict] = []
        # G6: code fades a phenomenon unseen for this many episodes (config default,
        # overridable by VENUS_PHENOMENON_FADE) unless the entry set a shorter span.
        entry_settings = config.world_entries_settings()
        self.phenomenon_fade = int(entry_settings["phenomenon_fade_after_unseen"] if phenomenon_fade_after_unseen is None
                                   else phenomenon_fade_after_unseen)
        self.episode, self.episode_id = int(episode), f"episode-{int(episode):03d}"
        self.places, self.residents = places, dict(residents)
        self.place_names = [name for name in places if not name.startswith("_")]
        self.reach_ids = list((places.get("_reaches") or {}).keys())
        self.block_text = block_text
        self.labels, self.notes = block_text["world_passes"], block_text["chronicler"]
        self.check_story_dates = check_story_dates
        self.entries = copy.deepcopy(world_state.get("world_entries") or [])
        self.near_duplicates = NearDuplicateEntries(
            active_world_entries(self.entries), entry_embedder, entry_settings["near_duplicate_threshold"],
            entry_settings["near_duplicate_note_threshold"], self.labels.get("near_duplicate_append", ""))
        self.mysteries = normalize_items(world_state.get("open_mysteries"))
        self.themes = normalize_items(world_state.get("emerging_themes"))
        # Pass 2's own working threads; an older ledger without them starts with none.
        self.dev_notes = normalize_notes(world_state.get("world_developing_notes"))
        self.turns = list(happening_turns) if happening_turns is not None else current_happening_turns()
        self.signal = {"active_signal_for_diviner": signal.get("active_signal_for_diviner"),
                       "pending_reply_for_away_anglerfish": signal.get("pending_reply_for_away_anglerfish")}
        prior = sorted((r for r in world_episodes if r.get("id") != self.episode_id), key=lambda r: int(r["episode"]))
        self.by_id = {r["id"]: r for r in prior}
        # The Diviner's next window holds the n most recent episodes including
        # this one; the oldest of the current window is about to leave it.
        n = max(int(recent_window), 0)
        self.recent = prior[-(n - 1):] if n > 1 else []
        self.leaving = prior[-n] if n and len(prior) >= n else None
        shown = [*self.recent, *([self.leaving] if self.leaving else [])]
        self.authorized = sorted({r["id"] for r in shown} | {self.episode_id})
        self.lookup_ids = [r["id"] for r in prior if r["id"] not in {s["id"] for s in shown}]
        # The episode sequence that unseen nights are counted over (G6).
        self.episode_numbers = sorted({int(r["episode"]) for r in prior} | {self.episode})

    # -- rendering -----------------------------------------------------------
    def _fill(self, key: str, **values: Any) -> str:
        text = self.labels[key]
        for name, value in values.items():
            text = text.replace("{" + name + "}", str(value))
        return text

    def _cue(self, count: int, soft: int) -> str:
        if count <= soft:
            return ""
        return "\n" + self.notes["soft_consolidate_note"].replace("{count}", str(count)).replace("{threshold}", str(soft))

    def _numbered(self, items: list[dict], soft: int) -> str:
        items = active_items(items)
        if not items:
            return self.labels["none_yet"]
        lines = []
        for number, item in enumerate(items, 1):
            lines.append(f"{number}. {item['text']}")
            citations = "; ".join(f"{e.get('episode_id')}: {e.get('experience')}" for e in item.get("experiences") or [])
            if citations:
                lines.append(self._fill("item_episodes", citations=citations))
        return "\n".join(lines) + self._cue(len(items), soft)

    def _notes_listing(self) -> str:
        notes = active_notes(self.dev_notes)
        if not notes:
            return self.labels["none_yet"]
        lines = []
        for note in notes:
            count = ready_count(note)
            mark = " " + self._fill("note_ready_mark", count=count) if count is not None else ""
            lines.append(f"- {note['id']}{mark}: {note['text']}")
            citations = "; ".join(f"{e.get('episode_id')}: {e.get('experience')}" for e in note["experiences"])
            if citations:
                lines.append(self._fill("item_episodes", citations=citations))
        return "\n".join(lines)

    def _turns_section(self) -> str:
        return (self.labels["turns_heading"] + "\n\n" + self.labels["turns_intro"] + "\n\n"
                + "\n".join(f"- {turn}" for turn in self.turns))

    def _episodes_section(self) -> str:
        parts = [self.labels["episodes_heading"], "",
                 self._fill("episodes_intro", authorized=json.dumps(self.authorized),
                            lookup=json.dumps(self.lookup_ids))]
        if self.recent:
            parts += ["", self.labels["recent_heading"]]
            parts += ["\n" + self._fill("recent_item", episode_id=r["id"], episode=r["episode"], text=r.get("text", "")) for r in self.recent]
        if self.leaving:
            parts += ["", self.labels["leaving_heading"], "",
                      self._fill("recent_item", episode_id=self.leaving["id"], episode=self.leaving["episode"], text=self.leaving.get("text", ""))]
        return "\n".join(parts)

    def record_messages(self) -> list[dict]:
        active = active_world_entries(self.entries)
        listing = render_numbered_world_entries(self.entries, self.block_text) if active else self.labels["none_yet"]
        system = "\n\n".join([
            self.record_prompt,
            self.labels["world_entries_heading"] + "\n\n" + listing + self._cue(len(active), SOFT_WORLD_ENTRIES),
            self.labels["anchors_heading"] + "\n\n" + render_anchor_vocabulary(self.places, self.residents, self.block_text),
            self._episodes_section(),
        ])
        return [{"role": "system", "content": system},
                {"role": "user", "content": self._fill("record_request", episode=self.episode)}]

    def growth_messages(self, record_preview: dict) -> list[dict]:
        themes = self._numbered(self.themes, SOFT_EMERGING_THEMES) + "\n\n" + self.labels["themes_rule"]
        system = "\n\n".join([
            self.growth_prompt,
            self.labels["staged_entries_heading"] + "\n\n" + self.labels["staged_entries_intro"] + "\n\n"
            + json.dumps(record_preview, ensure_ascii=False, indent=2),
            self.labels["mysteries_heading"] + "\n\n" + self._numbered(self.mysteries, SOFT_OPEN_MYSTERIES),
            self.labels["world_developing_notes_heading"] + "\n\n" + self._notes_listing(),
            self.labels["themes_heading"] + "\n\n" + themes,
            self.labels["signal_heading"] + "\n\n" + self.labels["signal_intro"] + "\n\n"
            + json.dumps(self.signal, ensure_ascii=False, indent=2),
            self._turns_section(),
            self._episodes_section(),
        ])
        return [{"role": "system", "content": system},
                {"role": "user", "content": self._fill("growth_request", episode=self.episode)}]

    def record_schema(self) -> dict:
        count = len(active_world_entries(self.entries))
        return record_schema(self.place_names, self.reach_ids, self.residents, has_entries=bool(count), active_count=count)

    def growth_schema(self) -> dict:
        return growth_schema(has_mysteries=bool(active_items(self.mysteries)), has_themes=bool(active_items(self.themes)),
                             note_ids=[note["id"] for note in active_notes(self.dev_notes)])

    # -- previews --------------------------------------------------------------
    def entries_after(self, draft: dict) -> list[dict]:
        """Pass 1's changes and verified entry checks applied, before code fading."""
        return apply_world_entries_ops(self.entries, draft["world_entries"], draft.get("entry_checks"), self.episode_id)

    def code_fades(self, draft: dict) -> list[dict]:
        """Phenomena that code fades once this draft applies (G6)."""
        return unseen_phenomena(self.entries_after(draft), episode_numbers=self.episode_numbers, tonight=self.episode,
                                default_span=self.phenomenon_fade)

    def record_preview(self, draft: dict, *, with_code_fades: bool = False) -> dict:
        """The world record after this draft. Pass 1's own preview shows its changes only;
        Pass 2 reads the record after code fading too, which is what the world holds."""
        after = self.entries_after(draft)
        if with_code_fades:
            after = apply_code_fades(after, self.code_fades(draft), self.episode_id)
        before_active = {e["id"] for e in active_world_entries(self.entries)}
        return {
            "world_entries_after_this_episode": [{k: copy.deepcopy(e.get(k)) for k in
                                                  [*(k for k in ("kind", "fade_after_unseen") if k in e), "text", "where", "experiences"]}
                                                 for e in active_world_entries(after)],
            "faded_or_woven_together": [{"text": e["text"], **({"woven_into": next(x["text"] for x in after if x["id"] == e["merged_into"])} if e.get("merged_into") else {"faded": True})}
                                        for e in after if e["id"] in before_active and not e.get("active", True)],
        }

    def growth_preview(self, draft: dict) -> dict:
        shown = lambda items: [{"text": i["text"], "experiences": i["experiences"]} for i in active_items(items)]
        before = {note["id"]: note["status"] for note in self.dev_notes}
        notes = []
        for note in apply_notes_ops(self.dev_notes, draft["world_developing_notes"]):
            if note["status"] != "active" and before.get(note["id"]) == note["status"]:
                continue
            count = ready_count(note) if note["id"] in before else None
            notes.append({"id": note["id"], "ready_mark": self._fill("note_ready_mark", count=count), **note}
                         if count is not None else note)
        themes = apply_growth_ops(self.themes, draft["emerging_themes"])
        themes.extend({**theme, "history": []} for theme in promoted_themes(self.dev_notes, draft["world_developing_notes"]))
        return {
            "open_mysteries_after_this_episode": shown(apply_growth_ops(self.mysteries, draft["open_mysteries"])),
            "world_developing_notes_after_this_episode": notes,
            "emerging_themes_after_this_episode": shown(themes),
            "signal_values": copy.deepcopy(draft["deep_signal_update"]),
            "world_proposals_for_the_episode_report": copy.deepcopy(draft["world_proposals"]),
        }

    def empty_record(self) -> dict:
        return {"entry_checks": [], "world_entries": {"append": [], "revise": [], "fade": []}}

    # -- one pass --------------------------------------------------------------
    def _pass(self, *, label: str, messages: list[dict], schema: dict, check: Callable, preview: Callable,
              change_fields: list[str], whole_fields: tuple[str, ...], verify_instruction: str,
              caller: Callable, chron_dir: Path, call_with_retry: Callable, max_verifications: int,
              salvage: Callable | None = None) -> tuple[dict, float]:
        """One pass through the draft loop. ``salvage(reply, checker, call, source)`` may turn a
        reply that still failed after the retry into a passing one (Pass 1's entry checks)."""
        stem = label.replace(".", "-")
        _write(Path(chron_dir) / f"{stem}-schema.json", _json(schema))
        log = _CallLog(chron_dir, stem)
        logged = log.wrap(caller)
        visible = set(self.authorized)
        supplied: set[str] = set()

        def input_check(obj: dict) -> list[str]:
            errors = vgrowth.validate_schema(obj, schema)
            if errors:
                # The schema only guides decoding; add the plain rule so a retry can act on it.
                try:
                    errors.extend(check(obj, visible))
                except (TypeError, ValueError, KeyError, AttributeError):
                    pass
                return list(dict.fromkeys(errors))
            for ident in obj["lookup_episodes"]:
                if ident in visible or ident in supplied:
                    errors.append(f"lookup_episodes: {ident!r} is already supplied")
                elif ident not in self.by_id:
                    errors.append(f"lookup_episodes: {ident!r} is not an available earlier world episode")
            if len(set(obj["lookup_episodes"])) != len(obj["lookup_episodes"]):
                errors.append("lookup_episodes: repeated episode ID")
            return errors

        def resolve(obj: dict) -> list[dict]:
            ids = obj["lookup_episodes"]
            supplied.update(ids)
            visible.update(ids)
            return [{key: self.by_id[i].get(key) for key in ("id", "episode", "perspective_mode", "text")} for i in ids]

        attempts: list[dict] = []

        def call(name: str, msgs: list[dict], checker: Callable) -> tuple[Any, float, list[str]]:
            if salvage is None:
                return call_with_retry(logged, name, msgs, schema, checker, attempts=attempts)
            replies: list[Any] = []

            def recording(call_label: str, call_messages: list[dict], call_schema: dict) -> dict:
                result = logged(call_label, call_messages, call_schema)
                replies.append(result.get("parsed") if isinstance(result, dict) else None)
                return result

            parsed, seconds, errors = call_with_retry(recording, name, msgs, schema, checker, attempts=attempts)
            if not errors:
                return parsed, seconds, errors
            if isinstance(parsed, dict):
                candidates = [(parsed, "the last reply")]
            else:
                # The retry reply was not valid JSON: fall back to the first reply.
                candidates = [(replies[0], "the first reply (the retry reply was not valid JSON)")] if replies else []
            for reply, source in candidates:
                fixed = salvage(reply, checker, name, source)
                if fixed is not None:
                    return fixed, seconds, []
            return parsed, seconds, errors

        try:
            reply, seconds, _ = vdrafts.run_incremental_loop(
                label=label, messages=messages, call=call,
                check=lambda combined: check(combined, visible), input_check=input_check,
                lookup_fields=["lookup_episodes"], resolve_lookups=resolve, preview=preview, verify=True,
                max_verifications=max_verifications, change_fields=change_fields, whole_fields=whole_fields,
                verify_instruction=verify_instruction, material_heading=self.labels["lookup_heading"])
        except vdrafts.DraftLoopError as exc:
            _write(Path(chron_dir) / f"{stem}-held.json",
                   _json({"reply": exc.reply, "errors": exc.errors or [str(exc)], "messages": exc.messages}))
            raise WorldPassHeld(f"{exc}; the episode is held and no world or resident changes were applied "
                                f"(see {stem}-held.json)", label=label, kind=exc.kind,
                                contained=vdrafts.containable(exc), errors=exc.errors or [str(exc)],
                                attempts=attempts) from exc
        reply.pop("lookup_episodes", None)
        _write(Path(chron_dir) / f"{stem}-reply.json", _json(reply))
        return reply, seconds

    def check_record(self, combined: dict, visible: set[str]) -> list[str]:
        errors = validate_world_entries_reply(combined, self.entries, self.place_names, self.reach_ids,
                                              self.residents, visible, self.check_story_dates,
                                              sky_only_phenomenon=self.labels.get("sky_only_phenomenon", ""))
        if not errors:
            errors.extend(self.near_duplicates.check(combined["world_entries"]["append"]))
        active = active_world_entries(self.entries)
        check_errors, outcomes = check_entry_checks(combined.get("entry_checks"), len(active), self.tonight_slice,
                                                    [str(e.get("text") or "") for e in active])
        # Every distinct check the model offered, verified or not, for the episode report.
        for outcome in outcomes:
            if outcome not in self.entry_check_attempts:
                self.entry_check_attempts.append(outcome)
        return errors + check_errors

    def salvage_record(self, reply: Any, checker: Callable, call: str, source: str) -> dict | None:
        """Pass 1 fails soft on entry checks: after the retry, a reply whose only failing part
        is ``entry_checks`` passes with each failing check turned into ``not_shown`` (evidence
        null). A check naming no entry, or an entry already checked, is dropped instead. Every
        change is logged in ``failed_checks_converted``. Returns None when anything else in the
        reply still fails, so the pass fails as before.
        """
        if not isinstance(reply, dict):
            return None
        active = active_world_entries(self.entries)
        checks = reply.get("entry_checks")
        kept: list[Any] = []
        converted: list[dict] = []
        if isinstance(checks, list):
            _, outcomes = check_entry_checks(checks, len(active), self.tonight_slice,
                                             [str(e.get("text") or "") for e in active])
            for check, outcome in zip(checks, outcomes):
                if outcome["outcome"] in ("verified", "not_shown"):
                    kept.append(check)
                    continue
                entry = {"call": call, "reply_used": source, "check": copy.deepcopy(check),
                         "evidence_quote": check.get("evidence_quote") if isinstance(check, dict) else None,
                         "outcome": outcome["outcome"], "errors": list(outcome.get("errors") or [])}
                if outcome["outcome"] in ("invalid", "unknown_index", "duplicate_index"):
                    entry["converted_to"] = "dropped"
                else:
                    kept.append({"index": outcome["index"], "status": "not_shown", "evidence_quote": None})
                    entry["converted_to"] = "not_shown"
                converted.append(entry)
        else:
            converted.append({"call": call, "reply_used": source, "check": copy.deepcopy(checks), "evidence_quote": None,
                              "outcome": "invalid", "errors": ["entry_checks: expected a list"], "converted_to": "dropped"})
        if not converted:
            return None
        candidate = {**copy.deepcopy(reply), "entry_checks": kept}
        try:
            if checker(candidate):
                return None
        except (TypeError, ValueError, KeyError, AttributeError):
            return None
        self.failed_checks_converted.extend(converted)
        print(f"  [{call}] {len(converted)} entry check(s) still failed after the retry; converted to not_shown "
              f"and the rest of the reply kept (see {RECORD_LABEL.replace('.', '-')}-entry-checks.json)")
        return candidate

    def entry_checks_report(self, record: dict | None) -> dict:
        """What the reviewer counts: confirmed checks by status, and every attempt including failed quotes."""
        active = active_world_entries(self.entries)
        confirmed = []
        for check in (record or {}).get("entry_checks") or []:
            entry = active[check["index"] - 1]
            confirmed.append({**check, "entry_id": entry.get("id"), "entry_text": entry.get("text")})
        failed = [a for a in self.entry_check_attempts if a["outcome"] not in ("verified", "not_shown")]
        return {
            "episode_id": self.episode_id,
            "active_entries_checked_against": len(active),
            "confirmed": confirmed,
            "counts": {"shown": sum(c["status"] == "shown" for c in confirmed),
                       "not_shown": sum(c["status"] == "not_shown" for c in confirmed),
                       "unchecked": len(active) - len(confirmed),
                       "failed_attempts": len(failed),
                       "failed_quotes": sum(a["outcome"] == "quote_not_found" for a in failed),
                       "converted": len(self.failed_checks_converted)},
            "attempts": copy.deepcopy(self.entry_check_attempts),
            "failed_checks_converted": copy.deepcopy(self.failed_checks_converted),
            "near_duplicates": copy.deepcopy(self.near_duplicates.report),
        }

    def check_growth(self, combined: dict, visible: set[str]) -> list[str]:
        return validate_growth_reply(combined, self.mysteries, self.themes, visible, self.check_story_dates, notes=self.dev_notes)

    def _dossier(self, exc: WorldPassHeld, chron_dir: Path, outcome: str) -> Path:
        stem = exc.label.replace(".", "-")
        exc.dossier = vdossier.write_dossier(
            chron_dir, stem, label=exc.label, episode=self.episode, outcome=outcome, reason=str(exc).split("; the episode is held")[0],
            attempts=exc.attempts, block_text=self.block_text,
            extra_files=[f"{stem}-held.json", f"{stem}-calls.json", f"{stem}-schema.json"])
        return exc.dossier

    def empty_growth(self) -> dict:
        """Pass 2 with no changes: every list unchanged and the signal values as they stood."""
        return {"open_mysteries": {"append": [], "revise": [], "fade": []},
                "world_developing_notes": {op: [] for op in NOTE_OPERATIONS},
                "emerging_themes": {"append": [], "revise": []},
                "deep_signal_update": copy.deepcopy(self.signal), "world_proposals": []}

    def run(self, *, caller: Callable, chron_dir: Path, call_with_retry: Callable, max_verifications: int) -> dict:
        """Pass 1 to confirmation, then Pass 2 with Pass 1's staged entries.

        A failed Pass 1 raises WorldPassHeld: Pass 2 reads Pass 1's staged entries, and the
        world record is what later episodes' Diviner, narrator and world passes build on.
        A Pass 2 whose reply stayed invalid is contained: its changes are dropped, the result
        carries ``growth_failure`` and ``growth_reply`` is None. A structural Pass 2 failure
        still raises. Each failure writes ``<stem>-failure.md``.
        """
        common = {"caller": caller, "chron_dir": chron_dir, "call_with_retry": call_with_retry,
                  "max_verifications": max_verifications}
        record = None
        try:
            record, record_seconds = self._pass(
                label=RECORD_LABEL, messages=self.record_messages(), schema=self.record_schema(),
                check=self.check_record, preview=self.record_preview, change_fields=["entry_checks", "world_entries"],
                whole_fields=(), verify_instruction=RECORD_VERIFY, salvage=self.salvage_record, **common)
        except WorldPassHeld as exc:
            self._dossier(exc, chron_dir, "Held. The world record pass (Pass 1) failed, so nothing from this episode was applied: "
                                          "no world, resident or story changes, and the ledger is unchanged.")
            raise
        finally:
            _write(Path(chron_dir) / f"{RECORD_LABEL.replace('.', '-')}-entry-checks.json",
                   _json(self.entry_checks_report(record)))
        code_fades = self.code_fades(record)
        _write(Path(chron_dir) / "chronicler-world-code-fades.json",
               _json({"episode_id": self.episode_id, "phenomenon_fade_after_unseen": self.phenomenon_fade, "fades": code_fades}))
        try:
            growth, growth_seconds = self._pass(
                label=GROWTH_LABEL, messages=self.growth_messages(self.record_preview(record, with_code_fades=True)),
                schema=self.growth_schema(), check=self.check_growth, preview=self.growth_preview, change_fields=list(GROWTH_FIELDS),
                whole_fields=("deep_signal_update",), verify_instruction=GROWTH_VERIFY, **common)
        except WorldPassHeld as exc:
            if not exc.contained:
                self._dossier(exc, chron_dir, "Held. The world growth pass (Pass 2) failed structurally, so nothing from "
                                              "this episode was applied.")
                raise
            path = self._dossier(exc, chron_dir, "Contained. The world growth pass (Pass 2) changes for this episode were dropped: "
                                                 "open_mysteries, emerging_themes, world_developing_notes and world_proposals are "
                                                 "unchanged, and the deep-signal values stay as they stood (an active Anglerfish's "
                                                 "journal deep_signal still reaches the Diviner through code). Pass 1's world_entries, "
                                                 "the residents and the story applied.")
            return {"record_reply": record, "growth_reply": None, "entry_checks": self.entry_checks_report(record),
                    "code_fades": code_fades, "phenomenon_fade_after_unseen": self.phenomenon_fade,
                    "growth_failure": {"label": exc.label, "kind": exc.kind, "errors": exc.errors, "dossier": path.name,
                                       "dropped": "world growth pass (Pass 2) changes"},
                    "timings": {RECORD_LABEL: record_seconds, GROWTH_LABEL: None}}
        return {"record_reply": record, "growth_reply": growth, "entry_checks": self.entry_checks_report(record),
                "code_fades": code_fades, "phenomenon_fade_after_unseen": self.phenomenon_fade,
                "timings": {RECORD_LABEL: record_seconds, GROWTH_LABEL: growth_seconds}}

    def write_inputs(self, chron_dir: Path) -> None:
        """Dry run: save both passes' first inputs and schemas without calling a model.

        Pass 2's input shows the standing entries without Pass 1 changes, because
        none exist without a model call; code fading of unseen phenomena still applies.
        """
        for label, messages, schema in (
                (RECORD_LABEL, self.record_messages(), self.record_schema()),
                (GROWTH_LABEL, self.growth_messages(self.record_preview(self.empty_record(), with_code_fades=True)),
                 self.growth_schema())):
            stem = label.replace(".", "-")
            _write(Path(chron_dir) / f"{stem}-prompt.txt", vc.model_input_text(messages))
            _write(Path(chron_dir) / f"{stem}-schema.json", _json(schema))

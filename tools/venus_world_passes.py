"""The two sequential world Chronicler passes (plan §1.3, §2.3).

Before Pass 1, a narrow presence check reads tonight's outward events when
active phenomena exist. It supplies evidence and classifications, never edits.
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
from collections import Counter
from pathlib import Path
from typing import Any, Callable

import venus_cast as vcast
import config
import venus_carry as vcarry
import venus_context as vctx
import venus_chronicler_drafts as vdrafts
import venus_currents as vc
import venus_dice as vdice
import venus_failure_dossier as vdossier
import venus_growth_contract as vgrowth
import venus_links as vlinks
import venus_numbered_targets as vtargets
import venus_reply_parts as vparts
from venus_memory import OllamaEmbedder
from venus_world_entries import (DURATION_KINDS, PASSING_DURATIONS, NearDuplicateEntries, active_world_entries,
                                 apply_code_fades, apply_world_entries_ops, faded_world_entries, render_anchor_vocabulary,
                                 render_numbered_world_entries, unseen_phenomena, validate_world_entries_reply,
                                 world_entry_anchor_line)

PRESENCE_LABEL = "chronicler.presence.world"
PRESENCE_SOURCES = ("happening", "round_event", "both", "none")
PRESENCE_OUTCOMES = ("not_present", "explicitly_ended", "continued_same", "shifted")
RECORD_LABEL = "chronicler.record.world"
GROWTH_LABEL = "chronicler.growth.world"
TEMPERATURES = {PRESENCE_LABEL: 0.2, RECORD_LABEL: 0.4, GROWTH_LABEL: 0.55}
SOFT_WORLD_ENTRIES = 15
SOFT_OPEN_MYSTERIES = 12
SOFT_EMERGING_THEMES = 8
THEME_MIN_EPISODES = 3
PROPOSAL_KINDS = ("new_place", "newcomer_sheet", "rare_happening", "happening_turn")
GROWTH_FIELDS = ("open_mysteries", "world_developing_notes", "emerging_themes", "world_proposals")
NOTE_OPERATIONS = ("append_experience", "start", "promote", "set_status")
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
    return list(dict.fromkeys(vdice.canonical_turn(turn)
                              for turn in vdice.rule(rules if rules is not None else vdice.load_rules(), "turns")))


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

AGAINST = ("ordinarily", "instead")


def _both_sides(item: dict) -> dict[str, str]:
    """What would ordinarily have followed and what came instead, on a mystery that says so."""
    return {k: item[k] for k in AGAINST if isinstance(item.get(k), str) and item[k].strip()}


def normalize_items(items: list | None) -> list[dict]:
    """Items are {"text", "experiences", "history"}, plus ``"active": False`` once
    faded; a bare string has no record yet."""
    out = []
    for item in items or []:
        if isinstance(item, dict):
            norm = {"text": str(item.get("text") or ""), "experiences": copy.deepcopy(item.get("experiences") or []),
                    "history": copy.deepcopy(item.get("history") or []), **_both_sides(item)}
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


def _mystery_text_ops(ops: dict) -> dict:
    """Map reply questions to text for the resulting preview, confirmed reply and ledger."""
    mapped = dict(ops)
    for operation in ("append", "revise"):
        mapped[operation] = [
            {"text" if key == "question" else key: value for key, value in item.items()}
            for item in ops[operation]
        ]
    return mapped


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
        for key in AGAINST:   # an older gap does not stand beside a new question
            target.pop(key, None)
        target.update({**_both_sides(rev), "text": rev["text"], "experiences": copy.deepcopy(rev["experiences"]), "history": history})
    for fade in ops.get("fade") or []:
        target = active[fade["index"] - 1]
        target["history"].append({"fade": copy.deepcopy(fade["experiences"])})
        target["active"] = False
    result = [item for item in slots if id(item) not in merged]
    result.extend({"text": item["text"], "experiences": copy.deepcopy(item["experiences"]), "history": [], **_both_sides(item)}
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
                          notes: list | None = None, *, labels: dict | None = None) -> list[str]:
    """Pass 2 rules the schema cannot hold: numbering, sources, note IDs, three-episode themes, signal values."""
    if not isinstance(reply, dict):
        return ["expected a JSON object"]
    errors: list[str] = []
    authorized = set(authorized)
    # Each message is tagged with the reply part it belongs to (venus_reply_parts).
    for field, current in (("open_mysteries", mysteries), ("emerging_themes", themes)):
        start = len(errors)
        is_mystery = field == "open_mysteries"
        text_key = "question" if is_mystery else "text"
        ops = reply.get(field)
        if not isinstance(ops, dict):
            errors.append(f"{field}: expected an operations object")
            vparts.tag(errors, start, (field,))
            continue
        count = len(active_items(current))
        used: dict[int, str] = {}
        for operation in ("append", "revise", "fade") if is_mystery else ("append", "revise"):
            entries = ops.get(operation)
            if not isinstance(entries, list):
                errors.append(f"{field}.{operation}: expected a list")
                continue
            for pos, item in enumerate(entries, 1):
                label = vtargets.reply_item(f"{field}.{operation}", pos, item)
                if not isinstance(item, dict):
                    errors.append(f"{label}: expected an object")
                    continue
                text = item.get(text_key)
                if operation != "fade":
                    if not isinstance(text, str) or not text.strip():
                        errors.append(f"{label}: {text_key} must be nonempty")
                    elif is_mystery and not text.strip().endswith("?"):
                        if labels is None:
                            labels = vctx.load_block_text()["world_passes"]
                        errors.append(labels["mystery_needs_question"].replace("{text}", text))
                    # The schema asks for both; replies saved before they were asked for hold neither.
                    if is_mystery and any(k in item and not str(item[k] or "").strip() for k in AGAINST):
                        if labels is None:
                            labels = vctx.load_block_text()["world_passes"]
                        errors.append(labels["mystery_needs_both"].replace("{text}", str(text)))
                if operation == "revise":
                    replace = item.get("replace")
                    if is_mystery and isinstance(replace, list) and len(replace) != 1:
                        if labels is None:
                            labels = vctx.load_block_text()["world_passes"]
                        target_errors = [labels["mystery_revise_single_target"].format(text=text, replace=replace)]
                    else:
                        target_errors = vtargets.check_targets(label, "replace", replace, count, used,
                                                               list_name=f"The numbered `{field}` list")
                    errors.extend(target_errors)
                    if not target_errors:
                        errors.extend(vtargets.duplicate_errors(label, text, replace,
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
                check_story_dates(label, [str(text or ""), *(str(e.get("experience") or "") for e in item.get("experiences") or [] if isinstance(e, dict))], errors)
        errors.extend(vtargets.append_duplicate_errors(field, ops, [item_text(i) for i in active_items(current)],
                                                       list_name=f"The numbered `{field}` list", text_key=text_key))
        vparts.tag(errors, start, (field,))
    start = len(errors)
    note_ops = reply.get("world_developing_notes")
    if isinstance(note_ops, dict) and "promote" not in note_ops and set(note_ops) == set(NOTE_OPERATIONS) - {"promote"}:
        note_ops = {**note_ops, "promote": []}  # a reply saved before promote existed
    errors.extend(validate_notes_ops(note_ops, notes, authorized, check_story_dates))
    vparts.tag(errors, start, ("world_developing_notes",))
    start = len(errors)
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
    vparts.tag(errors, start, ("world_proposals",))
    start = len(errors)
    signal = reply.get("deep_signal_update")
    keys = ("active_signal_for_diviner", "pending_reply_for_away_anglerfish")
    if not isinstance(signal, dict) or any(k not in signal for k in keys):
        errors.append("deep_signal_update must give active_signal_for_diviner and pending_reply_for_away_anglerfish")
    else:
        for key in keys:
            if signal[key] is not None and not isinstance(signal[key], str):
                errors.append(f"deep_signal_update.{key} must be a string or null")
        check_story_dates("deep_signal_update", [str(signal.get(k) or "") for k in keys], errors)
    vparts.tag(errors, start, ("deep_signal_update",))
    return errors


# ---------------------------------------------------------------------------
# Schemas (format=schema shapes only; input-dependent rules are validated above)
# ---------------------------------------------------------------------------

def presence_schema() -> dict:
    properties = {
        "index": {"type": "integer"},
        "matched_source": {"type": "string", "enum": list(PRESENCE_SOURCES)},
        "tonight_evidence": {"type": ["string", "null"]},
        "outcome": {"type": "string", "enum": list(PRESENCE_OUTCOMES)},
    }
    item = {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}
    return {"type": "object", "properties": {"checks": {"type": "array", "items": item}},
            "required": ["checks"], "additionalProperties": False}


def validate_presence_reply(reply: Any, indexes: set[int]) -> tuple[dict[int, dict], list[str]]:
    """Return unambiguous, valid checks and all errors for the attempt."""
    schema = presence_schema()
    errors = vgrowth.validate_schema(reply, schema)
    checks = reply.get("checks") if isinstance(reply, dict) else None
    if not isinstance(checks, list) or set(reply) != {"checks"}:
        return {}, errors
    counts = Counter(item["index"] for item in checks
                     if isinstance(item, dict) and type(item.get("index")) is int)
    valid = {}
    item_schema = schema["properties"]["checks"]["items"]
    for item in checks:
        if vgrowth.validate_schema(item, item_schema):
            continue
        index, source = item["index"], item["matched_source"]
        evidence, outcome = item["tonight_evidence"], item["outcome"]
        if index not in indexes:
            errors.append(f"checks: index {index} is not a numbered active phenomenon")
        elif counts[index] > 1:
            continue
        elif (source == "none") != (outcome == "not_present"):
            errors.append(f"checks: index {index}: matched_source={source!r}, outcome={outcome!r}")
        elif source == "none" and evidence is not None:
            errors.append(f"checks: index {index} requires null tonight_evidence")
        elif source != "none" and (evidence is None or not evidence.strip()):
            errors.append(f"checks: index {index} requires nonempty tonight_evidence")
        else:
            valid[index] = item.copy()
    if repeated := sorted(index for index, count in counts.items() if count > 1):
        errors.append(f"checks: repeated indexes {repeated}")
    if missing := sorted(indexes - counts.keys()):
        errors.append(f"checks: missing indexes {missing}")
    return valid, errors


def record_schema(places, reaches, residents, *, has_entries: bool, faded_ids: list[str] | None = None) -> dict:
    """Pass 1's reply. ``faded_ids`` are the faded entries ``revive`` may wake (A1); with none,
    ``revive`` stays an empty list. ``differs_from`` names an active entry by ``index`` or a
    faded entry by ``id``, never both."""
    faded_ids = sorted(faded_ids or [])
    anchor = {"type": "object", "properties": {
        "type": {"type": "string", "enum": ["place", "reach", "resident", "unknown"]},
        "id": {"type": "string", "enum": sorted(set(places) | set(reaches) | set(residents) | {"unknown"})}},
        "required": ["type", "id"], "additionalProperties": False}
    # Duration comes before prose in schema-constrained replies.
    entry = {"type": "object", "properties": {
        "gone_in": {"type": "string", "enum": list(DURATION_KINDS)},
        "text": {"type": "string"}, "where": {"type": "array", "items": anchor},
        "experiences": vgrowth.experiences_schema()},
        "required": ["gone_in", "text", "where", "experiences"], "additionalProperties": False}
    revision = copy.deepcopy(entry)
    revision["properties"]["replace"] = {"type": "array", "minItems": 1, "items": {"type": "integer", "minimum": 1}}
    revision["required"].append("replace")
    # The order of §9.9.1: id, gone_in, text, where, experiences. A revival lasts beyond tonight.
    revival = {"type": "object", "properties": {
        "id": {"type": "string", "enum": faded_ids},
        "gone_in": {"type": "string", "enum": [kind for kind in DURATION_KINDS if kind not in PASSING_DURATIONS]},
        **{key: copy.deepcopy(entry["properties"][key]) for key in ("text", "where", "experiences")}},
        "required": ["id", "gone_in", "text", "where", "experiences"], "additionalProperties": False}
    shapes = []
    if has_entries:
        shapes.append({"type": "object", "properties": {
            "index": {"type": "integer", "minimum": 1}, "difference": {"type": "string"},
        }, "required": ["index", "difference"], "additionalProperties": False})
    if faded_ids:
        shapes.append({"type": "object", "properties": {
            "id": {"type": "string", "enum": faded_ids}, "difference": {"type": "string"},
        }, "required": ["id", "difference"], "additionalProperties": False})
    if len(shapes) == 1:
        entry["properties"]["differs_from"] = {**shapes[0], "type": ["object", "null"]}
    elif shapes:
        entry["properties"]["differs_from"] = {"anyOf": [*shapes, {"type": "null"}]}
    target = {"type": "object", "properties": {
        "index": {"type": "integer", "minimum": 1},
        "experiences": vgrowth.experiences_schema()},
        "required": ["index", "experiences"], "additionalProperties": False}
    ops = {"append": {"type": "array", "items": entry},
           "revise": {"type": "array", "items": revision} if has_entries else {"type": "array", "maxItems": 0},
           "revive": {"type": "array", "items": revival} if faded_ids else {"type": "array", "maxItems": 0},
           "fade": {"type": "array", "items": target} if has_entries else {"type": "array", "maxItems": 0}}
    properties = {
        "set_aside": vgrowth.set_aside_schema("passing_moment", "resident_body", "sky_or_weather", "other"),
        "world_entries": {"type": "object", "properties": ops, "required": list(ops), "additionalProperties": False},
        "lookup_episodes": {"type": "array", "items": {"type": "string"}},
        "withdraw_staged_changes": {"type": "array", "items": {"type": "string"}, "uniqueItems": True},
    }
    return {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}


def notes_schema(note_ids: list[str]) -> dict:
    """``world_developing_notes`` in reply order: promote, append_experience, start and set_status (IDs from the supplied notes)."""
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
    # `promote` is written first, so a ready note's whole trail is weighed before tonight's moments.
    # Code still applies append_experience before promote (see apply_notes_ops and promoted_themes).
    props = {"promote": {"type": "array", "items": promote} if note_ids else closed,
             "append_experience": {"type": "array", "items": append} if note_ids else closed,
             "start": {"type": "array", "items": start},
             "set_status": {"type": "array", "items": status} if note_ids else closed}
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


def growth_schema(*, has_mysteries: bool, has_themes: bool, note_ids: list[str] | None = None) -> dict:
    mysteries = vgrowth.numbered_schema(removable=True, single_revision=True, text_key="question")
    # What would ordinarily follow, and what happened instead, come before the question: a mystery is the gap between them.
    for operation in ("append", "revise"):
        item = mysteries["properties"][operation]["items"]
        item["properties"] = {**{k: {"type": "string"} for k in AGAINST}, **item["properties"]}
        item["required"] = [*AGAINST, *item["required"]]
    mysteries["properties"]["fade"] = mysteries["properties"].pop("remove")
    # Nothing pins a night onto a standing mystery; only append, revise and fade are offered.
    mysteries["properties"].pop("attach_experience")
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
    properties = {
        "set_aside": vgrowth.set_aside_schema("resident_behavior", "passing_detail", "other"),
        "open_mysteries": mysteries, "world_developing_notes": notes_schema(note_ids or []),
        "emerging_themes": themes, "deep_signal_update": signal,
        "world_proposals": {"type": "array", "items": proposal},
        "lookup_episodes": {"type": "array", "items": {"type": "string"}},
        "withdraw_staged_changes": {"type": "array", "items": {"type": "string"}, "uniqueItems": True},
    }
    return {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}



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

def _route_passing_appends(reply: dict) -> tuple[dict, list[dict]]:
    """Route transient appends to the same diagnostic sink as explicit set-asides."""
    ops = reply["world_entries"]
    standing, passing = [], []
    for item in ops["append"]:
        if item["gone_in"] in PASSING_DURATIONS:
            passing.append({"bucket": "passing_moment", "note": item["text"]})
        else:
            standing.append(item)
    return {**reply, "world_entries": {**ops, "append": standing}}, passing


class WorldPasses:
    """Inputs, validation, previews and the run for both world passes of one episode."""

    def __init__(self, *, record_prompt: str, growth_prompt: str, episode: int, world_episodes: list[dict],
                 world_state: dict, signal: dict, places: dict, residents: dict[str, str], recent_window: int,
                 block_text: dict, check_story_dates: Callable[[str, list[str], list[str]], None],
                 happening_turns: list[str] | None = None, linger_places: set[str] | None = None,
                 phenomenon_fade_after_unseen: int | None = None, entry_embedder: OllamaEmbedder | None = None,
                 episode_slice: dict | None = None, link_choices: list[dict] = ()) -> None:
        self.link_choices = link_choices  # what an entry can be joined to (venus_links); empty in situated mode
        self.record_prompt, self.growth_prompt = record_prompt.strip(), growth_prompt.strip()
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
        self.evidence_ctx = {"block_text": block_text, "block_text_used": set(),
                             "max_inline_experiences": config.continuity_settings().get("max_inline_experiences", 3)}
        self.labels, self.notes = block_text["world_passes"], block_text["chronicler"]
        self.check_story_dates = check_story_dates
        self.entries = copy.deepcopy(world_state.get("world_entries") or [])
        self.episode_slice = episode_slice or {}
        self.phenomena = {index: entry for index, entry in enumerate(active_world_entries(self.entries), 1)
                          if self.episode != 1 and entry.get("kind") == "phenomenon"}
        self.presence_checks: list[dict] = []
        self.presence_diagnostics: dict = {"status": "skipped", "checks": [], "shifted_fallback": []}
        self.near_duplicates = NearDuplicateEntries(
            self.entries, entry_embedder,
            same_place_threshold=entry_settings["near_duplicate_same_place_threshold"],
            different_place_threshold=entry_settings["near_duplicate_different_place_threshold"],
            note_threshold=entry_settings["near_duplicate_note_threshold"],
            retry_text=self.labels["near_duplicate_append"], faded_retry_text=self.labels["near_duplicate_faded_append"],
            residents=self.residents)
        self.mysteries = normalize_items(world_state.get("open_mysteries"))
        self.themes = normalize_items(world_state.get("emerging_themes"))
        # Pass 2's own working threads; an older ledger without them starts with none.
        self.dev_notes = normalize_notes(world_state.get("world_developing_notes"))
        self.turns = ([vdice.canonical_turn(turn) for turn in happening_turns]
                      if happening_turns is not None else current_happening_turns())
        self.linger_places = set(linger_places or ())
        self.signal = {"active_signal_for_diviner": signal.get("active_signal_for_diviner"),
                       "pending_reply_for_away_anglerfish": signal.get("pending_reply_for_away_anglerfish")}
        self.happenings = (self.episode_slice.get("divination") or {}).get("happenings") or []
        sky = vdice.episode_sky(self.episode_slice.get("divination") or {})
        message = ((self.episode_slice.get("divination") or {}).get("venus_message") or "").strip()
        self.delivered_signal = ((self.signal["active_signal_for_diviner"] or "").strip()
                                 if sky.get("venus_visible") and message else "")
        self.signal_delivery_lines = []
        if self.delivered_signal:
            self.signal_delivery_lines.append(self._fill("signal_delivered", signal=self.delivered_signal,
                                                         venus_message=message))
            if not any(vcast.sends_signals(row["id"]) for row in self.episode_slice.get("resident_trajectories") or []):
                self.signal_delivery_lines.append(self.labels["signal_delivered_anglerfish_away"])
        self.skipped_live_fades = []
        self.growth_partial: list[tuple[list[str], list[dict], list[dict]]] = []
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

    def _evidence_lines(self, item: dict) -> list[str]:
        recent, _, omitted = vctx.chronicler_evidence(self.evidence_ctx, item.get("experiences") or [])
        citations = vctx.chronicler_citations(recent)
        return ([self._fill("item_episodes", citations=citations)] if citations else []) + ([omitted] if omitted else [])

    def _numbered(self, items: list[dict], soft: int) -> str:
        items = active_items(items)
        if not items:
            return self.labels["none_yet"]
        lines = []
        for number, item in enumerate(items, 1):
            lines.append(f"{number}. {item['text']}")
            lines.extend(self._evidence_lines(item))
        return "\n".join(lines) + self._cue(len(items), soft)

    def _promote_cue(self) -> str:
        """The calm review cue above the notes, only when an active note already carries the ready mark."""
        ready = any(ready_count(note) is not None for note in active_notes(self.dev_notes))
        return self.labels["promote_review_cue"] + "\n\n" if ready else ""

    def _notes_listing(self) -> str:
        notes = active_notes(self.dev_notes)
        if not notes:
            return self.labels["none_yet"]
        lines = []
        for note in notes:
            count = ready_count(note)
            mark = " " + self._fill("note_ready_mark", count=count) if count is not None else ""
            lines.append(f"- {note['id']}{mark}: {note['text']}")
            lines.extend(self._evidence_lines(note))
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

    def presence_messages(self, phenomena: dict | None = None) -> list[dict]:
        """`phenomena`: only these, under the numbers they already have; all of them without it."""
        job = (vctx.PROMPTS / "roles" / "chronicler-presence-world.md").read_text(encoding="utf-8")
        entries = "\n".join(f"{index}. {entry['text']}\n{world_entry_anchor_line(entry, self.evidence_ctx)}"
                            for index, entry in (self.phenomena if phenomena is None else phenomena).items())
        events = vctx.render_world_presence_events(self.episode_slice, self.block_text)
        system = "\n\n".join(filter(None, (job.rstrip(), events, self.labels["presence_entries_heading"], entries)))
        return [{"role": "system", "content": system},
                {"role": "user", "content": self._fill("presence_request", episode=self.episode)}]

    def _presence_sections(self) -> list[str]:
        sections = []
        for outcome, key in (("shifted", "presence_shifted"), ("explicitly_ended", "presence_ended")):
            lines = [f"{row['index']}. {row['tonight_evidence']}"
                     for row in self.presence_checks if row["outcome"] == outcome]
            if lines:
                sections.append("\n\n".join((self.labels[f"{key}_heading"], self.labels[f"{key}_intro"],
                                            "\n".join(lines))))
        return sections

    def record_messages(self) -> list[dict]:
        active = active_world_entries(self.entries)
        budget = self.evidence_ctx["max_inline_experiences"]
        listing = (render_numbered_world_entries(self.entries, self.block_text, max_inline_experiences=budget)
                   if active else self.labels["none_yet"])
        system = "\n\n".join([
            self.record_prompt,
            self.labels["world_entries_heading"] + "\n\n" + listing + self._cue(len(active), SOFT_WORLD_ENTRIES),
            *self._presence_sections(),
            *self._happening_links(active),
            self.labels["anchors_heading"] + "\n\n" + render_anchor_vocabulary(self.places, self.residents, self.block_text),
            self._episodes_section(),
            *([vlinks.choices_text(self.link_choices, self.block_text)] if self.link_choices else []),
        ])
        return [{"role": "system", "content": system},
                {"role": "user", "content": self._fill("record_request", episode=self.episode)}]

    def _happening_links(self, active: list[dict]) -> list[str]:
        numbers = {entry["id"]: index for index, entry in enumerate(active, 1)}
        entries = {entry["id"]: entry for entry in self.entries}
        sections = {"carried_happenings": [], "carried_unlinked": [], "returning_thread": []}
        for h in self.happenings:
            thread = h.get("returning_thread") or {}
            entry_id, _ = vcarry.active_entry_link(h.get("world_entry_id") or thread.get("entry_id"), entries)
            index = numbers.get(entry_id)
            if h.get("carried_from"):
                key = "carried_happenings_item" if index else "carried_happenings_unlinked"
                sections["carried_happenings" if index else "carried_unlinked"].append(self._fill(
                    key, name=h["name"], place=h["where"], from_episode=h["carried_from"], index=index))
            if thread and index:
                sections["returning_thread"].append(self._fill(
                    "returning_thread_item", name=h["name"], place=h["where"], index=index))
        return ["\n\n".join((self.labels[f"{key}_heading"], self.labels[f"{key}_intro"], "\n".join(lines)))
                for key, lines in sections.items() if lines]

    def growth_messages(self, record_preview: dict) -> list[dict]:
        themes = self._numbered(self.themes, SOFT_EMERGING_THEMES) + "\n\n" + self.labels["themes_rule"]
        ended = record_preview["faded_or_woven_together"]
        standing = {
            "world_entries_after_this_episode": record_preview["world_entries_after_this_episode"],
            "faded_or_woven_together": [entry for entry in ended if "woven_into" in entry],
        }
        handoff = []
        faded = [entry["text"] for entry in ended if entry.get("faded")]
        if faded:
            handoff.append("\n\n".join((self.labels["faded_entries_heading"], self.labels["faded_entries_intro"],
                                        "\n".join(f"- {text}" for text in faded))))
        if set_aside := record_preview.get("set_aside"):
            handoff.append("\n\n".join((self.labels["pass1_set_aside_heading"], self.labels["pass1_set_aside_intro"],
                                        json.dumps(set_aside, ensure_ascii=False, indent=2))))
        system = "\n\n".join([
            self.growth_prompt,
            self.labels["staged_entries_heading"] + "\n\n" + self.labels["staged_entries_intro"] + "\n\n"
            + json.dumps(standing, ensure_ascii=False, indent=2),
            *handoff,
            self.labels["mysteries_heading"] + "\n\n" + self._numbered(self.mysteries, SOFT_OPEN_MYSTERIES),
            self.labels["world_developing_notes_heading"] + "\n\n" + self._promote_cue() + self._notes_listing(),
            self.labels["themes_heading"] + "\n\n" + themes,
            self.labels["signal_heading"] + "\n\n" + self.labels["signal_intro"] + "\n\n"
            + json.dumps(self.signal, ensure_ascii=False, indent=2),
            *self.signal_delivery_lines,
            self._turns_section(),
            self._episodes_section(),
        ])
        return [{"role": "system", "content": system},
                {"role": "user", "content": self._fill("growth_request", episode=self.episode)}]

    def record_schema(self) -> dict:
        schema = record_schema(self.place_names, self.reach_ids, self.residents,
                               has_entries=bool(active_world_entries(self.entries)),
                               faded_ids=[entry["id"] for entry in faded_world_entries(self.entries)])
        if self.link_choices:
            ops = schema["properties"]["world_entries"]["properties"]
            for op in ("append", "revise", "revive"):
                if "items" in ops[op]:
                    vlinks.add_field(ops[op]["items"], self.link_choices)
        return schema

    def growth_schema(self) -> dict:
        return growth_schema(has_mysteries=bool(active_items(self.mysteries)), has_themes=bool(active_items(self.themes)),
                             note_ids=[note["id"] for note in active_notes(self.dev_notes)])

    # -- previews --------------------------------------------------------------
    def entries_after(self, draft: dict, *, include_presence: bool = True) -> list[dict]:
        """Pass 1's changes applied, before code fading."""
        return apply_world_entries_ops(self.entries, draft["world_entries"], episode_id=self.episode_id,
                                       linger_places=self.linger_places, places=self.places,
                                       presence_checks=self.presence_checks if include_presence else ())

    def code_fades(self, draft: dict) -> list[dict]:
        """Phenomena that code fades once this draft applies (G6)."""
        after = self.entries_after(draft)
        entries = {entry["id"]: entry for entry in after}
        live = {}
        for h in self.happenings:
            thread = h.get("returning_thread") or {}
            entry_id, _ = vcarry.active_entry_link(h.get("world_entry_id") or thread.get("entry_id"), entries)
            if entry_id:
                live.setdefault(entry_id, []).append(h["name"])
        fades = unseen_phenomena(after, episode_numbers=self.episode_numbers, tonight=self.episode,
                                 default_span=self.phenomenon_fade)
        self.skipped_live_fades = [{**fade, "reason": "linked_happening_live", "happenings": live[fade["id"]]}
                                   for fade in fades if fade["id"] in live]
        return [fade for fade in fades if fade["id"] not in live]

    def record_preview(self, draft: dict, *, code_fades: list[dict] | None = None, include_presence: bool = True) -> dict:
        """The world record after this draft. Pass 1's own preview shows its changes only;
        Pass 2 reads the record after code fading too, which is what the world holds."""
        after = self.entries_after(draft, include_presence=include_presence)
        if code_fades:
            after = apply_code_fades(after, code_fades, self.episode_id)
        before_active = {e["id"] for e in active_world_entries(self.entries)}
        standing = []
        for entry in active_world_entries(after):
            revisions = [old for old in entry.get("history") or [] if old.get("text")]
            item = {key: entry[key] for key in ("kind", "fade_after_unseen", "text", "where", "experiences") if key in entry}
            standing.append(vctx.chronicler_evidence_item(
                self.evidence_ctx, item, revision=revisions[-1] if revisions else None,
                history=[exp for old in revisions[:-1] for exp in old.get("experiences") or []]))
        return {
            **({"set_aside": copy.deepcopy(draft["set_aside"])} if draft.get("set_aside") else {}),
            "world_entries_after_this_episode": standing,
            "faded_or_woven_together": [{"text": e["text"], **({"woven_into": next(x["text"] for x in after if x["id"] == e["merged_into"])} if e.get("merged_into") else {"faded": True})}
                                        for e in after if e["id"] in before_active and not e.get("active", True)],
        }

    def growth_preview(self, draft: dict) -> dict:
        def shown(items: list[dict]) -> list[dict]:
            return [vctx.chronicler_evidence_item(self.evidence_ctx, {"text": item["text"], "experiences": item["experiences"]})
                    for item in active_items(items)]
        before = {note["id"]: note["status"] for note in self.dev_notes}
        notes = []
        for note in apply_notes_ops(self.dev_notes, draft["world_developing_notes"]):
            if note["status"] != "active" and before.get(note["id"]) == note["status"]:
                continue
            count = ready_count(note) if note["id"] in before else None
            shown_note = vctx.chronicler_evidence_item(self.evidence_ctx, note)
            notes.append({"id": note["id"], "ready_mark": self._fill("note_ready_mark", count=count), **shown_note}
                         if count is not None else shown_note)
        themes = apply_growth_ops(self.themes, draft["emerging_themes"])
        themes.extend({**theme, "history": []} for theme in promoted_themes(self.dev_notes, draft["world_developing_notes"]))
        mysteries = apply_growth_ops(self.mysteries, _mystery_text_ops(draft["open_mysteries"]))
        return {
            "open_mysteries_after_this_episode": shown(mysteries),
            "world_developing_notes_after_this_episode": notes,
            "emerging_themes_after_this_episode": shown(themes),
            "signal_values": copy.deepcopy(draft["deep_signal_update"]),
            "world_proposals_for_the_episode_report": copy.deepcopy(draft["world_proposals"]),
        }

    def empty_record(self) -> dict:
        return {"world_entries": {"append": [], "revise": [], "revive": [], "fade": []}}

    def _run_presence(self, caller: Callable, chron_dir: Path) -> float:
        stem = PRESENCE_LABEL.replace(".", "-")
        schema = presence_schema()
        _write(chron_dir / f"{stem}-schema.json", _json(schema))
        log = _CallLog(chron_dir, stem)
        call = log.wrap(caller)
        valid, attempts, seconds = {}, [], 0.0
        for label in (PRESENCE_LABEL, PRESENCE_LABEL + ".retry"):
            # A usable check is kept as it is, and only the others are asked about again.
            left = {index: entry for index, entry in self.phenomena.items() if index not in valid}
            messages = self.presence_messages(left)
            try:
                response = call(label, messages, schema)
                seconds += float(response.get("seconds") or 0)
                usable, errors = validate_presence_reply(response.get("parsed"), set(left))
                valid.update(usable)
            except (OSError, RuntimeError, ValueError, KeyError, TypeError, AttributeError) as exc:
                if vc.was_cut_off(exc):
                    raise
                errors = [str(exc)]
            attempts.append(errors)
            if self.phenomena.keys() <= valid.keys():
                errors = []   # every one has its answer, whatever else came with them
                break
        if filename := log.calls[-1].get("reply"):
            raw = (chron_dir / filename).read_bytes()
            (chron_dir / f"{stem}-reply.json").write_bytes(raw)
        unchecked = sorted(self.phenomena.keys() - valid.keys())
        self.presence_checks = [valid.get(index, {"index": index, "matched_source": "none",
                                                  "tonight_evidence": None, "outcome": "not_present"})
                                for index in self.phenomena]
        self.presence_diagnostics.update(status="contained" if errors else "checked", checks=self.presence_checks,
                                         attempt_errors=attempts, unchecked_indexes=unchecked)
        if errors:
            message = f"{PRESENCE_LABEL} failed after retry."
            if unchecked:
                message += f" Treated unchecked entries {unchecked} as not_present."
            self.presence_diagnostics["warning"] = message
        return round(seconds, 1)

    # -- one pass --------------------------------------------------------------
    def _pass(self, *, label: str, messages: list[dict], schema: dict, check: Callable, preview: Callable,
              change_fields: list[str], whole_fields: tuple[str, ...], verify_instruction: str,
              caller: Callable, chron_dir: Path, call_with_retry: Callable, max_verifications: int,
              route_reply: Callable | None = None) -> tuple[dict, float]:
        """Run, validate and record one world pass through the draft loop."""
        stem = label.replace(".", "-")
        _write(Path(chron_dir) / f"{stem}-schema.json", _json(schema))
        log = _CallLog(chron_dir, stem)
        logged = log.wrap(caller)
        visible = set(self.authorized)
        supplied: set[str] = set()

        growth = label == GROWTH_LABEL
        partial: list[tuple[list[str], list[dict], list[dict]]] = []

        def input_check(obj: dict) -> list[str]:
            errors = vgrowth.validate_schema(obj, schema, parts=vparts.schema_parts("world_growth") if growth else None)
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
            result = call_with_retry(logged, name, msgs, schema, checker, attempts=attempts,
                                     **({"standing": {"deep_signal_update": self.signal}} if growth else {}))
            parsed, seconds, errors = result
            # Pass 2 only: after the usual retry, drop just the parts the errors name and what
            # depends on them (venus_reply_parts). Pass 1 still holds the episode whole.
            if growth and errors and isinstance(parsed, dict) and callable(getattr(checker, "staged_changes", None)):
                kept = vparts.contain(parsed, errors, kind="world_growth", staged=checker.staged_changes(),
                                      reply_changes=checker.reply_changes, recheck=checker,
                                      whole_default=lambda field: copy.deepcopy(self.signal))
                if kept is not None:
                    cleaned, dropped = kept
                    partial.append((list(errors), attempts[-2:], dropped))
                    return cleaned, seconds, []
            return result

        try:
            reply, seconds, _ = vdrafts.run_incremental_loop(
                label=label, messages=messages, call=call,
                check=lambda combined: check(combined, visible), input_check=input_check,
                lookup_fields=["lookup_episodes"], resolve_lookups=resolve, preview=preview, verify=True,
                max_verifications=max_verifications, change_fields=change_fields, whole_fields=whole_fields,
                verify_instruction=verify_instruction, set_aside_hint=self.labels["verify_set_aside_hint"],
                material_heading=self.labels["lookup_heading"], route_reply=route_reply,
                render_staged=lambda changes: vctx.compact_chronicler_evidence(self.evidence_ctx, changes))
        except vdrafts.DraftLoopError as exc:
            _write(Path(chron_dir) / f"{stem}-held.json",
                   _json({"reply": exc.reply, "errors": exc.errors or [str(exc)], "messages": exc.messages}))
            raise WorldPassHeld(f"{exc}; the episode is held and no world or resident changes were applied "
                                f"(see {stem}-held.json)", label=label, kind=exc.kind,
                                contained=vdrafts.containable(exc), errors=exc.errors or [str(exc)],
                                attempts=attempts) from exc
        reply.pop("lookup_episodes", None)
        if label == GROWTH_LABEL:
            reply["open_mysteries"] = _mystery_text_ops(reply["open_mysteries"])
            self.growth_partial = partial
        _write(Path(chron_dir) / f"{stem}-reply.json", _json(reply))
        return reply, seconds

    def check_record(self, combined: dict, visible: set[str]) -> list[str]:
        reserved = {row["index"]: PRESENCE_LABEL for row in self.presence_checks if row["outcome"] == "explicitly_ended"}
        errors = validate_world_entries_reply(combined, self.entries, self.place_names, self.reach_ids,
                                              self.residents, visible, self.check_story_dates,
                                              labels=self.labels, reserved_targets=reserved)
        if not errors:
            errors.extend(self.near_duplicates.check(combined["world_entries"]["append"]))
        return errors

    def entry_diagnostics(self) -> dict:
        return {"episode_id": self.episode_id, "near_duplicates": copy.deepcopy(self.near_duplicates.report),
                "presence": copy.deepcopy(self.presence_diagnostics)}

    def check_growth(self, combined: dict, visible: set[str]) -> list[str]:
        return validate_growth_reply(combined, self.mysteries, self.themes, visible, self.check_story_dates,
                                     notes=self.dev_notes, labels=self.labels)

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
        carries ``growth_failure`` and ``growth_reply`` is None. A Pass 2 round whose errors all
        name parts drops only those parts (``venus_reply_parts``) and goes on; such rounds are
        listed in ``growth_partial``. A structural Pass 2 failure still raises. Each whole
        failure writes ``<stem>-failure.md``; the caller writes the partial rounds' dossiers.
        """
        common = {"caller": caller, "chron_dir": chron_dir, "call_with_retry": call_with_retry,
                  "max_verifications": max_verifications}
        timings = {}
        try:
            if self.phenomena:
                timings[PRESENCE_LABEL] = self._run_presence(caller, Path(chron_dir))
            record, record_seconds = self._pass(
                label=RECORD_LABEL, messages=self.record_messages(), schema=self.record_schema(),
                check=self.check_record, preview=lambda draft: self.record_preview(draft, include_presence=False),
                change_fields=["world_entries"],
                whole_fields=(), verify_instruction=RECORD_VERIFY, route_reply=_route_passing_appends, **common)
            self.near_duplicates.resolve(record["world_entries"])
            revised = {index for item in record["world_entries"]["revise"] for index in item["replace"]}
            self.presence_diagnostics["shifted_fallback"] = [
                row["index"] for row in self.presence_checks if row["outcome"] == "shifted" and row["index"] not in revised]
        except WorldPassHeld as exc:
            self._dossier(exc, chron_dir, "Held. The world record pass (Pass 1) failed, so nothing from this episode was applied: "
                                          "no world, resident or story changes, and the ledger is unchanged.")
            raise
        finally:
            _write(Path(chron_dir) / f"{RECORD_LABEL.replace('.', '-')}-entry-checks.json",
                   _json(self.entry_diagnostics()))
        timings[RECORD_LABEL] = record_seconds
        code_fades = self.code_fades(record)
        _write(Path(chron_dir) / "chronicler-world-code-fades.json",
               _json({"episode_id": self.episode_id, "phenomenon_fade_after_unseen": self.phenomenon_fade,
                      "fades": code_fades,
                      **({"skipped_live": self.skipped_live_fades} if self.skipped_live_fades else {})}))
        try:
            growth, growth_seconds = self._pass(
                label=GROWTH_LABEL, messages=self.growth_messages(self.record_preview(record, code_fades=code_fades)),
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
            return {"record_reply": record, "growth_reply": None, "entry_diagnostics": self.entry_diagnostics(),
                    "code_fades": code_fades, "phenomenon_fade_after_unseen": self.phenomenon_fade,
                    "growth_failure": {"label": exc.label, "kind": exc.kind, "errors": exc.errors, "dossier": path.name,
                                       "dropped": "world growth pass (Pass 2) changes"},
                    "timings": {**timings, GROWTH_LABEL: None}}
        return {"record_reply": record, "growth_reply": growth, "entry_diagnostics": self.entry_diagnostics(),
                "code_fades": code_fades, "phenomenon_fade_after_unseen": self.phenomenon_fade,
                # Rounds of Pass 2 that dropped only some parts: (errors, attempts, dropped records).
                "growth_partial": list(self.growth_partial),
                "timings": {**timings, GROWTH_LABEL: growth_seconds}}

    def write_inputs(self, chron_dir: Path) -> dict[str, int]:
        """Dry run: save the first inputs and schemas without calling a model.

        Pass 2's input shows the standing entries without Pass 1 changes, because
        none exist without a model call; code fading of unseen phenomena still applies.
        """
        record = self.empty_record()
        inputs = [
                (RECORD_LABEL, self.record_messages(), self.record_schema()),
                (GROWTH_LABEL, self.growth_messages(self.record_preview(record, code_fades=self.code_fades(record))),
                 self.growth_schema())]
        if self.phenomena:
            inputs.insert(0, (PRESENCE_LABEL, self.presence_messages(), presence_schema()))
        sizes = {}
        for label, messages, schema in inputs:
            stem = label.replace(".", "-")
            text = vc.model_input_text(messages)
            _write(Path(chron_dir) / f"{stem}-prompt.txt", text)
            _write(Path(chron_dir) / f"{stem}-schema.json", _json(schema))
            sizes[label] = len(text)
        return sizes

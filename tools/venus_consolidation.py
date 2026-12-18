"""G11: the escalation consolidation call for one overgrown list (tuning plan, Track D G11).

The regular growth pass keeps its soft consolidation cue. When a group stays above its
soft guide without a reduction for ``[continuity] consolidation_after_observations``
active observations (default 3; the cap monitor's warning, ``tools/venus_cap_monitor.py``),
code runs one separate call whose only job is to fold that group's overlapping entries.

A *group* is one field on one resident's sheet: ``world.knowledge``, ``emergent_traits``,
one relationship's ``ways``, the Inkblob's ``form_vocabulary``, or one place's
``knowledge``. An *active observation* is an episode the resident played (the cap monitor
samples a resident's lists only then). Forms and place knowledge require their own
prompt rules before the call can run. The world group (lasting changes anchored to
one place) waits on Test 4 (G6).

The call reuses the numbered-target contract: ``revise`` items with ``replace: [i, j, ...]``,
``experiences`` and ``withdraw_staged_changes``, driven by
``venus_chronicler_drafts.run_incremental_loop`` (staged, previewed and verified like the
other passes). Its prompt is ``prompts/roles/chronicler-consolidate.md``; its labels are
``[chronicler] consolidate_voice_*`` and ``[consolidation]`` in ``prompts/block-text.toml``.
Nothing is applied here: the caller applies the confirmed result, records each fold in
the resident's ``growth_history`` (operation ``consolidate``, with every earlier wording in
``before`` and each one's source experiences in ``before_experiences``) and settles the
monitor. Every call's verbatim input and reply is saved beside the other Chronicler files.
"""
from __future__ import annotations

import copy
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

import venus_chronicler_drafts as vdrafts
import venus_context as vctx
import venus_growth_contract as vgrowth
import venus_numbered_targets as vtargets
import venus_resident_map as vrmap
import venus_world_passes as vworld

LABEL_PREFIX = "chronicler.consolidate"
PREVIEW_KEY = "entries_after_consolidation"
MIN_FOLD = 2  # The prompt's job: combine two or more numbered entries.


@dataclass(frozen=True)
class Group:
    """One consolidation group: its cap-monitor scope, where its list lives, and how it is named."""

    side: str            # "resident"; "world" once lasting changes per place exist (G6)
    owner: str           # resident id
    kind: str            # field type
    scope: str           # cap-monitor scope key
    field: str           # growth_history field name
    list_name: str       # for numbered-target messages
    who: str | None = None
    place_id: str | None = None
    place_name: str | None = None

    @property
    def label(self) -> str:
        tail = self.kind
        if self.kind == "ways":
            tail = f"ways.{self.who}"
        elif self.kind == "place_knowledge":
            tail = f"place_knowledge.{self.place_id}"
        return f"{LABEL_PREFIX}.{self.side}.{self.owner}.{tail}"

    @property
    def stem(self) -> str:
        return self.label.replace(".", "-")

    @property
    def fallback_label(self) -> str:
        return {
            "world_knowledge": "`world.knowledge`",
            "emergent_traits": "`emergent_traits`",
            "ways": f"`relationships.{self.who}.ways`",
            "form_vocabulary": "`form_vocabulary`",
            "place_knowledge": f"`knowledge` for {self.place_name}",
        }[self.kind]


def resident_groups(resident: str, character: dict) -> list[Group]:
    """The resident sheet lists that can be consolidated, in a fixed order."""
    groups = [
        Group("resident", resident, "world_knowledge", f"resident.{resident}.world.knowledge", "world_knowledge",
              "The numbered `world.knowledge` list"),
        Group("resident", resident, "emergent_traits", f"resident.{resident}.personality.emergent_traits",
              "emergent_traits", "The numbered `emergent_traits` list"),
    ]
    for who in sorted((character.get("relationships") or {})):
        groups.append(Group("resident", resident, "ways", f"resident.{resident}.relationships.{who}.ways",
                            f"relationship_updates.{who}.ways", f"The numbered `ways` list for {who}", who))
    if resident == "inkblob":
        groups.append(Group("resident", resident, "form_vocabulary", f"resident.{resident}.body.form_vocabulary",
                            "form_vocabulary", "The numbered `form_vocabulary` list"))
    for place in (character.get("world") or {}).get("known_places") or []:
        if not isinstance(place, dict) or not isinstance(place.get("id"), str):
            continue
        place_id = place["id"]
        name = place["place"]
        field = f"known_places.{place_id}.knowledge"
        groups.append(Group("resident", resident, "place_knowledge", f"resident.{resident}.{field}", field,
                            f"The numbered `knowledge` list for {name}", place_id=place_id, place_name=name))
    return groups


def _place(character: dict, group: Group) -> dict:
    return next(place for place in character["world"]["known_places"]
                if isinstance(place, dict) and place.get("id") == group.place_id)


def items(character: dict, group: Group) -> list:
    if group.kind == "world_knowledge":
        return list((character.get("world") or {}).get("knowledge") or [])
    if group.kind == "emergent_traits":
        return list((character.get("personality") or {}).get("emergent_traits") or [])
    if group.kind == "form_vocabulary":
        return list((character.get("body") or {}).get("form_vocabulary") or [])
    if group.kind == "place_knowledge":
        return list(_place(character, group).get("knowledge") or [])
    return list((((character.get("relationships") or {}).get(group.who)) or {}).get("ways") or [])


def set_items(character: dict, group: Group, values: list) -> None:
    if group.kind == "world_knowledge":
        character.setdefault("world", {})["knowledge"] = list(values)
    elif group.kind == "emergent_traits":
        character.setdefault("personality", {})["emergent_traits"] = list(values)
    elif group.kind == "form_vocabulary":
        character.setdefault("body", {})["form_vocabulary"] = list(values)
    elif group.kind == "place_knowledge":
        _place(character, group)["knowledge"] = list(values)
    else:
        character.setdefault("relationships", {}).setdefault(group.who, {})["ways"] = list(values)


def due_groups(monitor: dict, characters: dict[str, dict], active_ids: list[str], episode: int,
               threshold: int, *, block_text: dict | None = None) -> list[Group]:
    """Groups sampled this episode that stayed above their guide without a reduction for ``threshold`` observations."""
    scopes = (monitor or {}).get("scopes") or {}
    due = []
    for resident in sorted(set(active_ids)):
        character = characters.get(resident) or {}
        for group in resident_groups(resident, character):
            if group.kind in {"form_vocabulary", "place_knowledge"} and not _label(
                    block_text or {}, f"rules_{group.kind}").strip():
                continue
            entry = scopes.get(group.scope) or {}
            if (entry.get("last_episode") == episode
                    and int(entry.get("episodes_without_reduction", 0)) >= threshold
                    and len(items(character, group)) > int(entry.get("soft_cap", 0))):
                due.append(group)
    return due


def settle_monitor(monitor: dict, group: Group, *, episode: int, outcome: str, count_before: int,
                   count_after: int) -> None:
    """Record the call on the group's monitor entry; a completed call starts the count again.

    ``outcome`` is ``folded``, ``nothing_to_fold`` or ``failed``. After a completed call the
    next over-guide observation counts as the first, so another call needs a full streak.
    A failed call leaves the streak, so the next active observation tries again.
    """
    entry = monitor.setdefault("scopes", {}).setdefault(group.scope, {})
    entry["last_consolidation"] = {"episode": episode, "outcome": outcome,
                                   "count_before": count_before, "count_after": count_after}
    if outcome == "failed":
        return
    entry["count"] = count_after
    entry["episodes_without_reduction"] = 0
    if count_after <= int(entry.get("soft_cap", 0)):
        entry["episodes_over_cap"] = 0


# ---------------------------------------------------------------------------
# Sources: each line's recorded experiences, from the resident's growth_history
# ---------------------------------------------------------------------------

def _norm(text: Any) -> str:
    return " ".join(str(text or "").split()).casefold()


def _merge(*lists: list) -> list[dict]:
    out: list[dict] = []
    for values in lists:
        for item in values or []:
            if isinstance(item, dict) and item not in out:
                out.append(copy.deepcopy(item))
    return out


def line_sources(history: list[dict], group: Group, lines: list[str]) -> list[list[dict]]:
    """The experiences recorded for each current line; a seed or untracked line has none.

    A revision or fold carries its own experiences plus those of every line it replaced,
    so a line's sources reach back through earlier wordings.
    """
    by_text: dict[str, list[dict]] = {}
    for record in history or []:
        if not isinstance(record, dict) or record.get("field") != group.field:
            continue
        change = record.get("change") if isinstance(record.get("change"), dict) else {}
        own = change.get("experiences") if isinstance(change.get("experiences"), list) else []
        operation = record.get("operation")
        if operation in ("append", "promote"):
            by_text[_norm(change.get("text"))] = _merge(by_text.get(_norm(change.get("text")), []), own)
        elif operation in ("revise", "consolidate"):
            earlier = [by_text.get(_norm(line), []) for line in record.get("before") or []]
            earlier += [e for e in record.get("before_experiences") or [] if isinstance(e, list)]
            by_text[_norm(change.get("text"))] = _merge(*earlier, own)
    return [by_text.get(_norm(line), []) for line in lines]


# ---------------------------------------------------------------------------
# The call
# ---------------------------------------------------------------------------

def schema() -> dict:
    """The drafts' reply shape: the shared numbered ``revise`` item, folding two or more entries."""
    revise = copy.deepcopy(vgrowth.numbered_schema()["properties"]["revise"])
    revise["items"]["properties"]["replace"]["minItems"] = MIN_FOLD
    return {"type": "object",
            "properties": {"revise": revise,
                           "withdraw_staged_changes": {"type": "array", "items": {"type": "string"}, "uniqueItems": True}},
            "required": ["revise", "withdraw_staged_changes"], "additionalProperties": False}


def _label(block_text: dict, key: str) -> str:
    return str((block_text.get("consolidation") or {}).get(key) or "")


class Consolidation:
    """Input, checks and preview for one group's call, against the list as it stands after the growth pass."""

    def __init__(self, *, group: Group, character: dict, history: list[dict], name: str, episode: int,
                 recent_ids: list[str], block_text: dict, template: str,
                 apply_edits: Callable[..., tuple[list[str], dict]],
                 check_story_dates: Callable[[str, list[str], list[str]], None]) -> None:
        self.group, self.name, self.episode = group, name, int(episode)
        self.block_text, self.template = block_text, template.strip()
        self.apply_edits, self.check_story_dates = apply_edits, check_story_dates
        self.character = character
        values = items(character, group)
        self.knowledge = values if group.kind == "place_knowledge" else []
        self.lines = [item["description"] for item in self.knowledge] if group.kind == "place_knowledge" else values
        self.sources = ([item.get("experiences") or [] for item in self.knowledge]
                        if group.kind == "place_knowledge" else line_sources(history, group, self.lines))
        cited = {e.get("episode_id") for src in self.sources for e in src if isinstance(e.get("episode_id"), str)}
        cited.update(item["episode_id"] for item in self.knowledge if isinstance(item.get("episode_id"), str))
        # Recent IDs are citable only when the label that shows them is written.
        self.recent_ids = sorted(set(recent_ids)) if _label(block_text, "episodes_intro") else []
        self.authorized = cited | set(self.recent_ids)

    def messages(self) -> list[dict]:
        placeholders = {"{name}": self.name, "{who}": str(self.group.who), "{place}": str(self.group.place_name)}
        group_label = _label(self.block_text, f"group_{self.group.kind}")
        group_label = (vctx.fill_placeholders(group_label, placeholders)
                       if group_label else self.group.fallback_label)
        voice = vctx.fill_placeholders(self.block_text["chronicler"][f"consolidate_voice_{self.group.side}"],
                                       {"{name}": self.name})
        system = [vctx.fill_placeholders(self.template, {"{group_label}": group_label, "{voice_guidance}": voice})]
        rules = _label(self.block_text, f"rules_{self.group.kind}")
        if rules:
            system.append(vctx.fill_placeholders(rules, placeholders))
        entries = []
        for number, (line, src) in enumerate(zip(self.lines, self.sources), 1):
            entry = {"number": number, "text": line, "experiences": src}
            if self.knowledge:
                item = self.knowledge[number - 1]
                entry.update({key: item[key] for key in ("kind", "heard_from", "episode_id") if key in item})
            entries.append(entry)
        entries = json.dumps(entries, ensure_ascii=False, indent=1)
        heading = _label(self.block_text, "entries_heading")
        system.append(f"{heading}\n\n{entries}" if heading else entries)
        if self.recent_ids:
            system.append(vctx.fill_placeholders(_label(self.block_text, "episodes_intro"),
                                                 {"{authorized}": json.dumps(self.recent_ids)}))
        out = [{"role": "system", "content": "\n\n".join(system)}]
        request = _label(self.block_text, "request")
        if request:
            out.append({"role": "user", "content": vctx.fill_placeholders(request, {"{name}": self.name})})
        return out

    def verify_instruction(self) -> str:
        return _label(self.block_text, "verify") or vdrafts.RESIDENT_VERIFY_INSTRUCTION

    def _apply(self, revise: list[dict], soft: list[str]) -> list[str]:
        result, _ = self.apply_edits(self.lines, revise=revise, label=self.group.label, soft_adjustments=soft)
        return result

    def map_result(self, revise: list[dict]) -> tuple[list[dict], list[dict]]:
        """Fold one place's knowledge, carrying its map metadata and history through the shared map editor."""
        changes = []
        for item in revise:
            selected = [self.knowledge[number - 1] for number in sorted(item["replace"])]
            first = selected[0]
            change = {"replace": item["replace"], "description": item["text"].strip(), "kind": first["kind"],
                      "experiences": _merge(*(entry.get("experiences") or [] for entry in selected), item["experiences"])}
            if change["kind"] == "heard_of":
                change["heard_from"] = first.get("heard_from")
            changes.append(change)
        place = _place(self.character, self.group)
        if not changes:
            return self.knowledge, []
        known_sources = {entry["heard_from"] for entry in self.knowledge if entry.get("heard_from")}
        edits = {"append": [], "revise": [{"replace": [1], "knowledge": {"append": [], "revise": changes}}]}
        [new_place], history = vrmap.apply_edits([place], edits, resident=self.group.owner, episode=self.episode,
                                               allowed=self.authorized, known_residents=known_sources)
        return new_place["knowledge"], history

    def check(self, combined: dict) -> list[str]:
        errors: list[str] = []
        revise = combined.get("revise")
        if not isinstance(revise, list):
            return ["revise must be an array"]
        used: dict[int, str] = {}
        for pos, item in enumerate(revise, 1):
            where = vtargets.reply_item("revise", pos, item)
            errors.extend(vgrowth.validate_experiences(item, self.authorized, where, lookup=False))
            if not isinstance(item, dict):
                continue
            if not isinstance(item.get("text"), str) or not item["text"].strip():
                errors.append(f"{where}: text must be nonempty")
            target_errors = vtargets.check_targets(where, "replace", item.get("replace"), len(self.lines), used,
                                                   list_name=self.group.list_name)
            errors.extend(target_errors)
            if not target_errors:
                errors.extend(vtargets.duplicate_errors(where, item.get("text"), item.get("replace"),
                                                        [str(line) for line in self.lines], list_name=self.group.list_name))
            if not target_errors and len(item["replace"]) < MIN_FOLD:
                errors.append(f"{where}: replace must hold {MIN_FOLD} or more numbers; "
                              f"received {len(item['replace'])} ({item['replace']}).")
            if not target_errors and self.knowledge:
                sources = {(self.knowledge[number - 1].get("kind"), self.knowledge[number - 1].get("heard_from"))
                           for number in item["replace"]}
                if len(sources) > 1:
                    errors.append(f"{where}: the selected knowledge entries must share the same kind and source")
        if self.group.kind == "world_knowledge":
            errors.extend(vgrowth.seedling_errors(self.group.owner, self.lines, revise=revise))
        self.check_story_dates(self.group.label, [str(i.get("text") or "") for i in revise if isinstance(i, dict)]
                               + [str(e.get("experience") or "") for i in revise if isinstance(i, dict)
                                  for e in i.get("experiences") or [] if isinstance(e, dict)], errors)
        if not errors:
            soft: list[str] = []
            self._apply(revise, soft)
            errors.extend(soft)  # A fold the applier would hold is an error here, so preview = applied.
        if not errors and self.group.kind == "place_knowledge":
            try:
                self.map_result(revise)
            except (KeyError, ValueError) as exc:
                errors.append(f"{self.group.label}: invalid knowledge fold: {exc}")
        return errors

    def preview(self, draft: dict) -> dict:
        return {PREVIEW_KEY: self._apply(draft["revise"], [])}

    def records(self, revise: list[dict]) -> list[dict]:
        out = []
        for item in revise:
            numbers = sorted(item["replace"])
            out.append({"episode_id": f"episode-{self.episode:03d}", "field": self.group.field,
                        "operation": "consolidate", "before": [self.lines[n - 1] for n in numbers],
                        "before_experiences": [copy.deepcopy(self.sources[n - 1]) for n in numbers],
                        "change": copy.deepcopy(item)})
        return out


def run_group(consolidation: Consolidation, *, caller: Callable, call_with_retry: Callable, chron_dir: Path,
              max_verifications: int, attempts: list[dict]) -> dict:
    """Run one group's call to confirmation; return its reply, the list after it, and history records.

    Raises ``venus_chronicler_drafts.DraftLoopError`` when the draft fails; ``attempts``
    then holds every model attempt for the failure dossier, and ``<stem>-held.json`` is saved.
    """
    group = consolidation.group
    chron_dir = Path(chron_dir)
    reply_schema = schema()
    vworld._write(chron_dir / f"{group.stem}-schema.json", vworld._json(reply_schema))
    logged = vworld._CallLog(chron_dir, group.stem).wrap(caller)

    def input_check(obj: dict) -> list[str]:
        errors = vgrowth.validate_schema(obj, reply_schema)
        if errors:
            # The schema only guides decoding; add the plain rule so a retry can act on it.
            try:
                errors.extend(consolidation.check(obj))
            except (TypeError, ValueError, KeyError, AttributeError):
                pass
        return list(dict.fromkeys(errors))

    try:
        reply, seconds, _ = vdrafts.run_incremental_loop(
            label=group.label, messages=consolidation.messages(),
            call=lambda name, msgs, checker: call_with_retry(logged, name, msgs, reply_schema, checker, attempts=attempts),
            check=consolidation.check, input_check=input_check, lookup_fields=[],
            resolve_lookups=lambda obj: [], preview=consolidation.preview, verify=True,
            max_verifications=max_verifications, change_fields=["revise"],
            verify_instruction=consolidation.verify_instruction())
    except vdrafts.DraftLoopError as exc:
        vworld._write(chron_dir / f"{group.stem}-held.json",
                      vworld._json({"reply": exc.reply, "errors": exc.errors or [str(exc)], "messages": exc.messages}))
        raise
    vworld._write(chron_dir / f"{group.stem}-reply.json", vworld._json(reply))
    after = consolidation.preview(reply)[PREVIEW_KEY]
    after_items, map_history = (consolidation.map_result(reply["revise"])
                                if group.kind == "place_knowledge" else (after, []))
    return {"group": group.scope, "label": group.label, "reply": reply, "seconds": seconds,
            "before": list(consolidation.lines), "after": after, "after_items": after_items,
            "records": consolidation.records(reply["revise"]), "map_history": map_history}

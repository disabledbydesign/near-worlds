"""The parts of a Chronicler reply: asking again for only a broken piece, and dropping only a failed part.

The second ask (``sound_part`` and ``join``). A first reply that fails its check keeps every
entry that is sound, word for word, and only the rest is asked for again. The broken entries
are found by running the same check with each entry left out in turn: leaving a broken one
out clears a problem. What stays has passed the whole check by itself. No message is read.

After a failed second ask (``contain``). What follows is about this.

A resident growth reply, or the world growth pass (Pass 2), that is still invalid after its
one retry used to be dropped whole. Now each remaining error is mapped to the part of the
reply it belongs to, using structured error data (``PartError``: field, ``who``, item),
never the message text. The erroring parts are dropped, with everything that depends on
them, the remainder is validated again in full, and only if that passes does the rest of
the reply go on. Anything unclear falls back to dropping the whole reply, exactly as before:

- an error that carries no part (a plain string) or names no part in ``PARTS``;
- a remainder with no change left in it;
- a remainder that fails the full validation.

A part covers the whole draft the validators read, which in the incremental loop is the
changes staged in earlier rounds together with this round's reply. Dropping a part drops
it from this round's reply and withdraws its staged changes (through
``withdraw_staged_changes``, the loop's own mechanism), so nothing of it survives.

The one exception is the older bad-attachment rule: an ``attach_experience`` index outside
its numbered list (``venus_growth_contract.AttachmentIndexError``) drops only that one
attachment item, not its whole part. When the same part also has another error, the whole
part goes.

Dependencies are structural references only, listed in ``PARTS`` beside each operation:
a field name means "goes when that part goes"; ``NOTE_PROMOTION_TARGET`` means "the sheet
list this promote writes into". The dependent item is dropped on its own (not its whole
part), because nothing else in a reply refers to it. Every other cross-part reading found
in the validators and apply code was checked and is recorded at the end of this module.
Nothing here writes text that a model reads.
"""
from __future__ import annotations

import copy
from typing import Any, Callable, Iterable

# A dependency resolved from the draft: the sheet list a resident note's promote writes into,
# chosen by the note's tags (stored tags plus any this draft's append_experience adds).
NOTE_PROMOTION_TARGET = "note_promotion_target"

# How a reply field is treated:
#   "part"       an edit part, dropped as a unit (or, for an "entries" part, per entry);
#   "diagnostic" set_aside notes: reported, never a change, droppable with no dependents;
#   "request"    a lookup or search: not an edit; an error here drops the whole reply;
#   "withdrawal" withdraw_staged_changes: not an edit; an error here drops the whole reply,
#                and a withdrawal of a dropped part's staged change simply stands.
# "shape" says what an emptied part looks like: "ops" (an object of operation lists),
# "entries" (a list of entries, one part per ``entry_key`` value), "list" (a plain list,
# staged item by item as "append") or "whole" (one value taken from the latest reply).
# "operations" maps each operation (or, for entries and whole values, each key) to the
# parts it depends on.
PARTS: dict[str, dict[str, dict[str, Any]]] = {
    "resident_growth": {
        "set_aside": {"treat": "diagnostic", "shape": "list", "operations": {}},
        "developing_notes": {"treat": "part", "shape": "ops", "operations": {
            "append_experience": (), "start": (), "promote": (NOTE_PROMOTION_TARGET,), "set_status": ()}},
        "world_knowledge": {"treat": "part", "shape": "ops", "operations": {
            "append": (), "attach_experience": (), "revise": (), "remove": ()}},
        "known_places": {"treat": "part", "shape": "ops", "operations": {"append": (), "revise": ()}},
        "relationship_updates": {"treat": "part", "shape": "entries", "entry_key": "who", "operations": {
            "who": (), "regard": (), "ways_append": (), "ways_attach_experience": (), "ways_revise": (),
            "ways_remove": (), "closeness_delta": ()}},
        "emergent_traits": {"treat": "part", "shape": "ops", "operations": {
            "append": (), "attach_experience": (), "revise": (), "remove": ()}},
        "form_vocabulary": {"treat": "part", "shape": "ops", "operations": {"append": (), "revise": ()}},
        "search_quiet_notes": {"treat": "request", "operations": {}},
        "lookup_episodes": {"treat": "request", "operations": {}},
        "lookup_map_history": {"treat": "request", "operations": {}},
        "withdraw_staged_changes": {"treat": "withdrawal", "operations": {}},
    },
    "world_growth": {
        "set_aside": {"treat": "diagnostic", "shape": "list", "operations": {}},
        "open_mysteries": {"treat": "part", "shape": "ops", "operations": {
            "append": (), "revise": (), "fade": ()}},
        "world_developing_notes": {"treat": "part", "shape": "ops", "operations": {
            "append_experience": (), "start": (), "promote": ("emerging_themes",), "set_status": ()}},
        "emerging_themes": {"treat": "part", "shape": "ops", "operations": {"append": (), "revise": ()}},
        "deep_signal_update": {"treat": "part", "shape": "whole", "operations": {
            "active_signal_for_diviner": (), "pending_reply_for_away_anglerfish": ()}},
        "world_proposals": {"treat": "part", "shape": "list", "operations": {"append": ()}},
        "lookup_episodes": {"treat": "request", "operations": {}},
        "withdraw_staged_changes": {"treat": "withdrawal", "operations": {}},
    },
}


class PartError(str):
    """An error message that also names the reply part it belongs to.

    The message text is unchanged (it goes back to the model in the retry). ``part`` is
    ``(field,)`` or, for an entries part, ``(field, entry_key_value)``; ``item`` and
    ``operation`` name one reply item when only that item is to go (the attachment rule).
    ``piece`` is ``(field, item)`` in a top-level list, for a check that cannot be run again
    to find it (``sound_part``); ``contain`` does not read it.
    """

    def __new__(cls, message: str, *, part: tuple | None, item: Any = None, operation: str | None = None,
                piece: tuple | None = None):
        error = super().__new__(cls, message)
        error.part, error.item, error.operation, error.piece = part, item, operation, piece
        return error

    def __reduce__(self):
        # Copies and pickles keep the message and the part (subclasses included).
        return _rebuild_part_error, (type(self), str(self), dict(self.__dict__))


def _rebuild_part_error(cls: type, message: str, state: dict) -> PartError:
    error = str.__new__(cls, message)
    error.__dict__.update(state)
    return error


class PartValueError(ValueError):
    """A ValueError raised while assembling a draft that also names its part."""

    def __init__(self, message: str, *, part: tuple | None) -> None:
        super().__init__(message)
        self.part = part


def error_text(exc: BaseException) -> str:
    """``str(exc)``, carrying the part when the exception names one."""
    part = getattr(exc, "part", None)
    return PartError(str(exc), part=part) if part else str(exc)


def tag(errors: list, start: int, part: tuple | None) -> None:
    """Name ``part`` on every plain message in ``errors[start:]``; already named ones keep theirs."""
    if part is None:
        return
    errors[start:] = [e if isinstance(e, PartError) else PartError(e, part=part) for e in errors[start:]]


def entry_keys(kind: str) -> dict[str, str]:
    """Fields whose parts are one entry each, with the key that names the entry."""
    return {field: spec["entry_key"] for field, spec in PARTS[kind].items() if spec.get("entry_key")}


def droppable_fields(kind: str) -> set[str]:
    return {field for field, spec in PARTS[kind].items() if spec["treat"] in ("part", "diagnostic")}


def schema_parts(kind: str) -> dict[str, str | None]:
    """For ``venus_growth_contract.validate_schema``: each droppable field and its entry key (or None)."""
    return {field: PARTS[kind][field].get("entry_key") for field in droppable_fields(kind)}


def part_label(part: tuple) -> str:
    if len(part) == 2:
        return f"{part[0]}[who={part[1]}]" if part[0] == "relationship_updates" else f"{part[0]}[{part[1]}]"
    return part[0]


def is_part(kind: str, part: Any) -> bool:
    if not isinstance(part, tuple) or not part or part[0] not in droppable_fields(kind):
        return False
    keyed = bool(PARTS[kind][part[0]].get("entry_key"))
    return len(part) == 2 and isinstance(part[1], str) if keyed else len(part) == 1


def _part_of(kind: str, field: str, who: Any) -> tuple:
    return (field, who) if PARTS[kind].get(field, {}).get("entry_key") else (field,)


def _empty(kind: str, field: str, whole_default: Callable[[str], Any] | None) -> Any:
    spec = PARTS[kind][field]
    if spec["shape"] == "ops":
        return {op: [] for op in spec["operations"]}
    if spec["shape"] == "whole":
        if whole_default is None:
            raise ValueError(f"{field}: no standing value to fall back to")
        return whole_default(field)
    return []


def _remove_first(items: list, value: Any) -> bool:
    for index, item in enumerate(items):
        if item == value:
            del items[index]
            return True
    return False


# ---- The second ask ----
ROUNDS = 8   # one problem can hide another, so what stays is looked at again until it is sound


def _entries(reply: dict, standing: dict) -> list[tuple]:
    """The path to every entry that can be left out by itself. An entry about somebody (``who``) also holds entries."""
    paths: list[tuple] = [(field,) for field, value in standing.items() if field in reply and reply[field] != value]

    def listed(items: list, path: tuple) -> None:
        for i, item in enumerate(items):
            paths.append((*path, i))
            if isinstance(item, dict) and "who" in item:
                for key, value in item.items():
                    if isinstance(value, list):
                        paths.extend((*path, i, key, j) for j in range(len(value)))
                    elif key != "who" and value is not None:
                        paths.append((*path, i, key))

    for field, value in reply.items():
        if field in standing:
            continue
        if isinstance(value, list):
            listed(value, (field,))
        elif isinstance(value, dict):
            for operation, items in value.items():
                if isinstance(items, list):
                    listed(items, (field, operation))
    return paths


def _without(reply: dict, paths: Iterable[tuple], standing: dict) -> dict:
    left = copy.deepcopy(reply)
    for path in sorted(paths, reverse=True):   # from the end, so that the places of the others hold
        holder: Any = left
        for step in path[:-1]:
            holder = holder[step]
        if isinstance(holder, list):
            del holder[path[-1]]
        else:
            holder[path[-1]] = copy.deepcopy(standing[path[0]]) if len(path) == 1 else None
    return left


def sound_part(reply: dict, errors: Iterable, check: Callable[[dict], list], *, standing: dict | None = None) -> dict | None:
    """The reply without its broken entries, which passes ``check``; None when they cannot be told from the rest.

    ``standing``: for each field that is one whole value, what holds when the reply does not change it.
    """
    errors, standing = list(errors), standing or {}
    named = [getattr(error, "piece", None) for error in errors]
    if errors and all(named):
        left = copy.deepcopy(reply)
        for field, item in named:
            _remove_first(left[field], item)
        return left

    def problems(candidate: dict) -> list:
        try:
            return list(check(candidate))
        except (TypeError, ValueError, KeyError, AttributeError, IndexError) as exc:
            return [f"{type(exc).__name__}: {exc}"]

    def built_up(candidate: dict) -> list[tuple]:
        """The entries that cannot join the others when each is put back in turn, for a check that tells one problem at a time."""
        out = sorted(_entries(candidate, standing))
        if problems(_without(candidate, out, standing)):
            return []   # the trouble is not in any entry
        for path in out * 2:   # twice, for an entry that leans on one after it
            if path not in out or any(path[:n] in out for n in range(1, len(path))):
                continue
            # An entry about somebody goes back whole, or else without its lines, which are then tried in turn.
            for back in ([p for p in out if p[:len(path)] == path], [path]):
                rest = [p for p in out if p not in back]
                if not problems(_without(candidate, rest, standing)):
                    out = rest
                    break
        return out

    left = copy.deepcopy(reply)
    for _ in range(ROUNDS):
        if not errors:
            return left
        broken = [path for path in _entries(left, standing) if len(problems(_without(left, [path], standing))) < len(errors)] or built_up(left)
        # The smallest thing: an entry about somebody stays when leaving out one line of it is enough.
        broken = [path for path in broken if not any(len(other) > len(path) and other[:len(path)] == path for other in broken)]
        if not broken:
            return None
        left = _without(left, broken, standing)
        errors = problems(left)
    return None


def _aims_at(operation: str, item: Any) -> set[tuple]:
    """What an entry changes: the numbered lines it rewrites or removes, or the note or line it adds to."""
    if not isinstance(item, dict):
        return set()
    numbers = item["replace"] if isinstance(item.get("replace"), list) else [item[key] for key in ("index", "number", "id") if key in item]
    kind = "line" if operation in ("revise", "remove", "fade", "ways_revise", "ways_remove") else operation
    return {(kind, item.get("place") if "number" in item else None, number) for number in numbers if isinstance(number, (int, str))}


def _add(kept: dict, new: dict) -> None:
    """Put the new entries after the kept ones. A kept entry stays over one sent again, or one aimed at the same thing."""
    taken = {aim for operation, items in kept.items() if isinstance(items, list) for item in items for aim in _aims_at(operation, item)}
    for operation, items in new.items():
        here = kept.get(operation)
        if not isinstance(here, list) or not isinstance(items, list):
            if here is None:
                kept[operation] = copy.deepcopy(items)
            continue
        before = list(here)
        here.extend(copy.deepcopy(item) for item in items if item not in before and not _aims_at(operation, item) & taken)


def form_to_mend(schema: dict, reply: dict, kept: dict, errors: list[str], *, closed: Iterable[str] = ()) -> dict:
    """The reply form with only what a second ask is for: the boxes that held something broken, and any the errors name.
    Inside a box made of lists (add, revise, fade), the same again, so that a line to mend does not come back as a new one.
    ``closed``: boxes that stay shut even when an error names them."""
    told = " ".join(map(str, errors)).lower()

    def narrowed(form: dict, was: dict, now: dict, shut: Iterable[str] = ()) -> dict:
        broken = {name for name in form["properties"] if name in was and now.get(name) != was[name]}
        if not broken:
            return form
        fields = {name: shape for name, shape in form["properties"].items()
                  if name in broken or name not in shut and name in told}
        for name in broken:
            shape = fields[name]
            if shape.get("type") == "object" and isinstance(was[name], dict) and isinstance(now.get(name), dict) \
                    and all(x.get("type") == "array" for x in shape.get("properties", {}).values()):
                fields[name] = narrowed(shape, was[name], now[name])
        return {**form, "properties": fields, "required": [name for name in form.get("required", []) if name in fields]}
    return narrowed(schema, reply, kept, closed)


def join(kept: dict, reply: dict, *, whole: Iterable[str] = ()) -> dict:
    """The kept part of a first reply with what the second ask brought. ``whole``: the one-value fields that were broken."""
    joined = copy.deepcopy(kept)
    for field, value in reply.items():
        here = joined.get(field)
        if field not in joined or field in whole:
            joined[field] = copy.deepcopy(value)
        elif isinstance(here, list) and isinstance(value, list) and any(isinstance(x, dict) and "who" in x for x in [*here, *value]):
            for entry in value:
                same = next((x for x in here if isinstance(x, dict) and isinstance(entry, dict) and x.get("who") == entry.get("who")), None)
                if same is None:
                    here.append(copy.deepcopy(entry))
                else:
                    _add(same, entry)
        elif isinstance(here, list) and isinstance(value, list):
            _add({field: here}, {field: value})
        elif isinstance(here, dict) and isinstance(value, dict) and any(isinstance(x, list) for x in here.values()):
            _add(here, value)
    return joined


def resident_promote_targets(notes: list[dict]) -> Callable[[dict, list[dict]], set[tuple]]:
    """Resolve ``NOTE_PROMOTION_TARGET`` for a resident note's promote.

    A note's tags are its stored ``related_fields`` plus any this draft's append_experience
    on the same note adds. One promotable tag names one list; none or both (a promote the
    validators reject anyway) count as both lists, to stay on the safe side.
    """
    import venus_developing_notes as vnotes

    def targets(unit: dict, live: list[dict]) -> set[tuple]:
        ident = unit["value"].get("id") if isinstance(unit["value"], dict) else None
        stored = next((note for note in notes if isinstance(note, dict) and note.get("id") == ident), {})
        tags = set(stored.get("related_fields") or [])
        for other in live:
            value = other["value"]
            if (other["field"] == "developing_notes" and other["operation"] == "append_experience"
                    and isinstance(value, dict) and value.get("id") == ident):
                tags.update(t for t in value.get("related_fields") or [] if isinstance(t, str))
        found = {vnotes.PROMOTION_FIELDS[t] for t in tags if t in vnotes.PROMOTION_FIELDS}
        return {(field,) for field in (found if len(found) == 1 else set(vnotes.PROMOTION_FIELDS.values()))}
    return targets


def _depends(kind: str, unit: dict, live: list[dict], resolvers: dict[str, Callable]) -> set[tuple]:
    spec = PARTS[kind].get(unit["field"], {})
    found: set[tuple] = set()
    for dep in spec.get("operations", {}).get(unit["operation"], ()):
        if dep in PARTS[kind]:
            found.add((dep,))
        elif dep in resolvers:
            found |= resolvers[dep](unit, live)
        else:
            raise KeyError(f"no resolver for dependency {dep!r}")
    return found


def contain(reply: dict, errors: Iterable, *, kind: str, staged: list[dict],
            reply_changes: Callable[[dict], list[tuple]], recheck: Callable[[dict], list],
            resolvers: dict[str, Callable] | None = None,
            whole_default: Callable[[str], Any] | None = None,
            prune_entry: Callable[[dict], bool] | None = None) -> tuple[dict, list[dict]] | None:
    """Drop only the failed parts of ``reply`` and what depends on them; None means drop it whole.

    ``staged`` are the loop's staged changes (``{"id", "field", "operation", "value", "who"?}``);
    ``reply_changes`` splits a reply into ``(field, operation, value, who)`` changes as the
    loop stages them; ``recheck`` is the loop's full check of a reply (staged changes included).
    ``prune_entry`` says whether an entry emptied by dropping items should go too.
    Returns the cleaned reply and one record per dropped thing, verbatim, with its reason.
    """
    errors = list(errors)
    if not errors or not isinstance(reply, dict):
        return None
    resolvers = resolvers or {}
    part_errors: dict[tuple, list[str]] = {}
    item_errors: list[PartError] = []
    for error in errors:
        part = getattr(error, "part", None) if isinstance(error, PartError) else None
        if not is_part(kind, part):
            return None
        if error.item is not None and error.operation:
            item_errors.append(error)
        else:
            part_errors.setdefault(part, []).append(str(error))

    cleaned = copy.deepcopy(reply)
    records: list[dict] = []
    touched_entries: set[tuple] = set()
    for error in item_errors:
        if error.part in part_errors:
            part_errors[error.part].append(str(error))
            continue
        field = error.part[0]
        key = PARTS[kind][field].get("entry_key")
        holders = ([entry for entry in cleaned.get(field) or [] if isinstance(entry, dict) and entry.get(key) == error.part[1]]
                   if key else [cleaned.get(field)])
        removed = False
        for holder in holders:
            items = holder.get(error.operation) if isinstance(holder, dict) else None
            if isinstance(items, list) and _remove_first(items, error.item):
                removed = True
                break
        if not removed:
            # Not in this round's reply: let its whole part go instead.
            part_errors.setdefault(error.part, []).append(str(error))
            continue
        if key:
            touched_entries.add(error.part)
        records.append({"part": part_label(error.part), "operation": error.operation, "item": copy.deepcopy(error.item),
                        "reason": f"error: {error}", "errors": [str(error)], "attachment": True})
    # Attachment items already taken out of a part that now goes whole are recorded with that part.
    for part in part_errors:
        for record in [r for r in records if r["part"] == part_label(part)]:
            part_errors[part].extend(record["errors"])
            records.remove(record)
    dropped_parts = set(part_errors)

    withdrawn_by_reply = set(reply.get("withdraw_staged_changes") or []) if isinstance(reply.get("withdraw_staged_changes"), list) else set()
    staged_units = [{"origin": "staged", "id": item["id"], "field": item["field"], "operation": item["operation"],
                     "value": item["value"], "who": item.get("who")} for item in staged if item["id"] not in withdrawn_by_reply]
    try:
        reply_units = [{"origin": "reply", "id": None, "field": field, "operation": op, "value": value, "who": who}
                       for field, op, value, who in reply_changes(cleaned)]
    except (TypeError, KeyError, ValueError, AttributeError):
        return None

    def part_of(unit: dict) -> tuple:
        return _part_of(kind, unit["field"], unit["who"])

    live = [u for u in staged_units + reply_units if part_of(u) not in dropped_parts]
    dependents: list[tuple[dict, tuple]] = []
    changed = True
    while changed:
        changed = False
        for unit in list(live):
            hit = next((dep for dep in sorted(_depends(kind, unit, live, resolvers)) if dep in dropped_parts), None)
            if hit is not None:
                live.remove(unit)
                dependents.append((unit, hit))
                changed = True

    withdraw = [ident for ident in reply.get("withdraw_staged_changes") or []] if withdrawn_by_reply else []
    for part in sorted(part_errors):
        field = part[0]
        key = PARTS[kind][field].get("entry_key")
        # The record quotes the part as the reply sent it (before any attachment was taken out).
        if key:
            entries = cleaned.get(field) if isinstance(cleaned.get(field), list) else []
            sent = reply.get(field) if isinstance(reply.get(field), list) else []
            value = [entry for entry in sent if isinstance(entry, dict) and entry.get(key) == part[1]]
            cleaned[field] = [entry for entry in entries if not (isinstance(entry, dict) and entry.get(key) == part[1])]
        else:
            value = reply.get(field)
            try:
                cleaned[field] = _empty(kind, field, whole_default)
            except ValueError:
                return None
        staged_here = [u for u in staged_units if part_of(u) == part]
        withdraw.extend(u["id"] for u in staged_here)
        records.append({"part": part_label(part), "reason": "error: " + "; ".join(part_errors[part]),
                        "errors": list(part_errors[part]), "item": copy.deepcopy(value),
                        "withdrawn_staged": [{k: copy.deepcopy(u[k]) for k in ("id", "field", "operation", "value", "who") if u[k] is not None}
                                             for u in staged_here]})
    for unit, dep in dependents:
        part = part_of(unit)
        record = {"part": f"{part_label(part)}.{unit['operation']}", "item": copy.deepcopy(unit["value"]),
                  "reason": f"depends on {part_label(dep)}", "errors": [], "depends_on": part_label(dep)}
        if unit["origin"] == "staged":
            withdraw.append(unit["id"])
            record["change_id"] = unit["id"]
        else:
            field, key = unit["field"], PARTS[kind][unit["field"]].get("entry_key")
            holders = ([entry for entry in cleaned.get(field) or [] if isinstance(entry, dict) and entry.get(key) == unit["who"]]
                       if key else [cleaned.get(field)])
            if not any(isinstance(h, dict) and isinstance(h.get(unit["operation"]), list)
                       and _remove_first(h[unit["operation"]], unit["value"]) for h in holders):
                return None
            if key:
                touched_entries.add(part)
        records.append(record)
    for part in touched_entries:
        field, key = part[0], PARTS[kind][part[0]]["entry_key"]
        if prune_entry is not None and isinstance(cleaned.get(field), list):
            cleaned[field] = [entry for entry in cleaned[field]
                              if not (isinstance(entry, dict) and entry.get(key) == part[1] and prune_entry(entry))]
    if withdraw:
        cleaned["withdraw_staged_changes"] = list(dict.fromkeys(withdraw))

    # Nothing sound left: drop the whole reply, as before.
    kept_staged = [u for u in staged_units if u["id"] not in withdraw and u["operation"] != "create"]
    try:
        kept_reply = [change for change in reply_changes(cleaned) if change[1] != "create"]
    except (TypeError, KeyError, ValueError, AttributeError):
        return None
    whole = [field for field, spec in PARTS[kind].items() if spec.get("shape") == "whole" and field in cleaned]
    whole_changed = whole_default is not None and any(cleaned[field] != whole_default(field) for field in whole)
    if not (kept_staged or kept_reply or whole_changed):
        return None
    # The remainder must pass the full, normal validation; no new model call is made.
    if recheck(cleaned):
        return None
    return cleaned, records


# ----------------------------------------------------------------------------------------
# Cross-part readings checked and found not to be dependencies (kept here so the next
# person adding a validator can see what was weighed). Each was read in the code named.
#
# Resident growth (tools/venus_growth_contract.py, venus_developing_notes.py,
# venus_chronicler.py `_growth_with_history`, `_quick_res_check`):
# - developing_notes `related_residents` / `related_fields` (start, append_experience): tags.
#   No apply or validation step reads relationship_updates or a sheet list through them;
#   the only note operation that writes into another part is promote (listed above).
# - The bond guard (`drop_unmet_extensions`, `extension_flags`, `met_tonight`): reads a note's
#   stored related_residents and who was met tonight (episode facts), not relationship_updates.
# - Closeness rules (new relationship -> closeness_delta null; value -1/1): read the stored
#   sheet and the same entry only. Blank new relationships are routed per entry.
# - The trait episode minimum, attach-baseline and seedling rules: the same list and stored
#   history only.
# - known_places `heard_from`: checked against the eligible residents (episode facts), not
#   against relationship_updates.
# - Duplicate checks (append vs list, append vs revise): within one list only. A promoted
#   line joins its list after the draft's appends and a repeat is skipped, never an error.
# - Story dates and personal paths (`_check_story_dates` over the whole reply, labelled with
#   the call) and a relationship target outside the eligible list: these messages carry no
#   part, so they drop the whole reply, as before.
# - Staged changes: belong to the part of their field (and `who`); a part's staged changes go
#   with it. A conflict between a staged and a new edit of the same item names that part.
# - withdraw_staged_changes: an ID naming a change of a dropped part stays withdrawn; an
#   unknown or repeated ID carries no part, so the whole reply goes.
# - Caps and the cap monitor are soft (observed after apply), never validation errors.
#
# World growth (tools/venus_world_passes.py `validate_growth_reply`, `apply_*`):
# - open_mysteries and emerging_themes operations name numbers in their own list only;
#   note operations name note IDs in world_developing_notes only; proposals name nothing.
# - world_developing_notes promote writes a theme into emerging_themes (listed above).
# - deep_signal_update is one value from the latest reply; dropped, the standing values stay.
#   The Anglerfish's journal signal is a separate code fallback, unaffected.
#
# The resident record call (`_record_continuity`) holds one edit part, `arc` (append and
# revise), plus lookup_episodes and withdraw_staged_changes; arc appends are trimmed against
# the same reply's revises. With one part there is nothing finer to keep, so it stays whole.

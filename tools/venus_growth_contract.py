"""Resident growth edit shapes and source checks; world Chronicler is separate."""
from __future__ import annotations

import copy
import re
from typing import Any

import venus_numbered_targets as vtargets
from venus_reply_parts import PartError, tag as _tag

# An emergent trait must cite this many distinct episodes (plan §4.7); a first
# occurrence goes to developing_notes, and a ready trait note can be promoted.
TRAIT_MIN_EPISODES = 2


def experiences_schema() -> dict:
    return {"type": "array", "minItems": 1, "items": {"type": "object", "properties": {
        "episode_id": {"type": "string"}, "experience": {"type": "string"}},
        "required": ["episode_id", "experience"], "additionalProperties": False}}


def set_aside_schema(*buckets: str) -> dict:
    """Optional diagnostics reported by a Chronicler, outside its state changes."""
    return {
        "type": "array",
        "items": {
            "type": "object",
            "properties": {"bucket": {"type": "string", "enum": list(buckets)}, "note": {"type": "string"}},
            "required": ["bucket", "note"],
            "additionalProperties": False,
        },
    }


def numbered_schema(*, removable: bool = False, disabled: bool = False, single_revision: bool = False,
                    text_key: str = "text") -> dict:
    source = experiences_schema()
    append = {"type": "object", "properties": {text_key: {"type": "string"}, "experiences": source}, "required": [text_key, "experiences"], "additionalProperties": False}
    revision = {"type": "object", "properties": {**append["properties"], "replace": {"type": "array", "minItems": 1, "items": {"type": "integer", "minimum": 1}}}, "required": ["replace", text_key, "experiences"], "additionalProperties": False}
    if single_revision:
        revision["properties"]["replace"]["maxItems"] = 1
    removal = {"type": "object", "properties": {"index": {"type": "integer", "minimum": 1}, "experiences": source}, "required": ["index", "experiences"], "additionalProperties": False}
    props = {"append": {"type": "array", "items": append}}
    if removable:
        props["attach_experience"] = {"type": "array", "items": removal}
    props["revise"] = {"type": "array", "items": revision}
    if disabled:
        props = {k: {"type": "array", "maxItems": 0} for k in props}
    if removable:
        props["remove"] = {"type": "array", "items": removal}
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


def relationship_schema(targets: list[str], *, existing: set[str] | None = None) -> dict:
    if not targets:
        return {"type": "array", "maxItems": 0}
    edits = numbered_schema(removable=True)["properties"]
    regarding = {"type": "object", "properties": {"text": {"type": "string"}, "experiences": experiences_schema()}, "required": ["text", "experiences"]}
    delta = {"type": "object", "properties": {"value": {"type": "integer", "enum": [-1, 1]}, "experiences": experiences_schema()}, "required": ["value", "experiences"]}
    props = {"who": {"type": "string", "enum": targets}, "regard": {"anyOf": [regarding, {"type": "null"}]},
             "ways_append": edits["append"], "ways_attach_experience": edits["attach_experience"],
             "ways_revise": edits["revise"], "ways_remove": edits["remove"],
             "closeness_delta": {"anyOf": [delta, {"type": "null"}]}}
    item = {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}
    if existing is None:
        return {"type": "array", "items": item}
    variants = []
    for target in targets:
        variant = copy.deepcopy(item)
        variant["properties"]["who"] = {"type": "string", "enum": [target]}
        if target not in existing:
            variant["properties"]["closeness_delta"] = {"type": "null"}
        variants.append(variant)
    return {"type": "array", "items": {"anyOf": variants}}


def validate_experiences(item: Any, allowed: set[str], label: str, *, lookup: bool = True) -> list[str]:
    """``lookup`` marks a call where ``lookup_episodes`` can make an earlier episode citable."""
    src = item.get("experiences") if isinstance(item, dict) else None
    if not isinstance(src, list) or not src:
        return [f"{label}: experiences must be a nonempty list"]
    for s in src:
        if not isinstance(s, dict):
            return [f"{label}: each experience must be an object with episode_id and experience"]
        if s.get("episode_id") not in allowed:
            return [vtargets.uncitable_episode(label, s.get("episode_id"), allowed, lookup=lookup)]
        if not isinstance(s.get("experience"), str) or not s["experience"].strip():
            return [f"{label}: experience must be nonempty"]
    return []


def seedling_errors(resident: str, existing: list, *, revise: Any = None, remove: Any = None) -> list[str]:
    """A housemate's foundational seedling line in `world.knowledge` may be revised but not removed or revised away."""
    if resident not in {"cat", "octopus", "inkblob"}:
        return []
    errors: list[str] = []
    for item in remove or []:
        index = item.get("index") if isinstance(item, dict) else None
        if type(index) is int and 1 <= index <= len(existing) and "seedling" in existing[index - 1].lower():
            errors.append("cannot remove foundational seedling knowledge")
    for item in revise or []:
        if not isinstance(item, dict):
            continue
        indexes = item.get("replace") or []
        if any(type(i) is int and 1 <= i <= len(existing) and "seedling" in existing[i - 1].lower() for i in indexes) and "seedling" not in str(item.get("text") or "").lower():
            errors.append("cannot revise away foundational seedling knowledge")
    return errors


WAYS_OPERATIONS = ("append", "attach_experience", "revise", "remove")


class AttachmentIndexError(PartError):
    """A retry message that also identifies the attachment in the draft.

    Its part is the list (or the relationship entry) holding the attachment; ``item`` and
    ``operation`` let only that attachment be dropped (``venus_reply_parts.contain``).
    """

    def __new__(cls, message: str, *, field: str, who: str | None, item: dict):
        part = ("relationship_updates", who) if who is not None else (field,)
        operation = "ways_attach_experience" if who is not None else "attach_experience"
        error = super().__new__(cls, message, part=part, item=item, operation=operation)
        error.field, error.who = field, who
        return error


def ways_edits(relationship: dict) -> dict:
    return {op: relationship.get(f"ways_{op}") for op in WAYS_OPERATIONS}


def blank_new_relationship(relationship: dict, existing: dict) -> bool:
    regard = relationship.get("regard")
    text = regard.get("text") if isinstance(regard, dict) else regard
    return (relationship.get("who") not in existing and (text is None or isinstance(text, str) and not text.strip())
            and relationship.get("closeness_delta") is None and not any(ways_edits(relationship).values()))


def validate_growth(obj: dict, allowed: set[str], character: dict, resident: str, targets: set[str], *,
                    history: list[dict] | None = None, name: str | None = None,
                    block_text: dict | None = None) -> list[str]:
    errors: list[str] = []
    def numbered(value: Any, current: list, label: str, removable: bool, list_name: str,
                 op_names: dict[str, str] | None = None, who: str | None = None) -> None:
        names = op_names or {}
        ops = WAYS_OPERATIONS if removable else ("append", "revise")
        if not isinstance(value, dict) or any(not isinstance(value.get(op), list) for op in ops):
            errors.append(f"{label} must contain its edit arrays")
            return
        touched: dict[int, str] = {}
        for op in ops:
            op_label = f"{label}.{names.get(op, op)}"
            for pos, item in enumerate(value[op], 1):
                where = vtargets.reply_item(op_label, pos, item)
                errors.extend(validate_experiences(item, allowed, where))
                if not isinstance(item, dict):
                    continue
                if op in ("append", "revise") and (not isinstance(item.get("text"), str) or not item["text"].strip()):
                    errors.append(f"{where}: text must be nonempty")
                if op == "revise":
                    target_errors = vtargets.check_targets(where, "replace", item.get("replace"),
                                                           len(current), touched, list_name=list_name)
                    errors.extend(target_errors)
                    if not target_errors:
                        errors.extend(vtargets.duplicate_errors(where, item.get("text"), item.get("replace"),
                                                                [str(line) for line in current], list_name=list_name))
                elif op in ("attach_experience", "remove"):
                    def attachment_index_error(message: str) -> AttachmentIndexError:
                        from venus_context import load_block_text

                        labels = (block_text or load_block_text())["chronicler"]
                        cue = labels.get("attach_out_of_range", "PENDING-GEMINI attach_out_of_range")
                        return AttachmentIndexError(f"{message} {cue.format(count=len(current))}",
                                                    field=label, who=who, item=item)

                    errors.extend(vtargets.check_targets(where, "index", item.get("index"),
                                                         len(current), touched, list_name=list_name, single=True,
                                                         out_of_range=attachment_index_error if op == "attach_experience" else str))
        errors.extend(vtargets.append_duplicate_errors(label, value, [str(line) for line in current],
                                                       list_name=list_name, op_names=names))
    # Each message is tagged with the reply part it belongs to (venus_reply_parts).
    start = len(errors)
    knowledge = (character.get("world") or {}).get("knowledge") or []
    numbered(obj.get("world_knowledge"), knowledge, "world_knowledge", True,
             "The numbered `world.knowledge` list")
    wk = obj.get("world_knowledge") if isinstance(obj.get("world_knowledge"), dict) else {}
    attachments = wk.get("attach_experience")
    if isinstance(attachments, list) and attachments:
        import venus_context as vctx

        evidence = sheet_line_evidence(history, "world_knowledge", knowledge)
        for item in attachments:
            index = item.get("index") if isinstance(item, dict) else None
            if type(index) is int and 1 <= index <= len(knowledge) and not evidence[index - 1]:
                labels = (block_text or vctx.load_block_text())["chronicler"]
                errors.append(labels["attach_baseline_home_fact"].format(
                    index=index, text=knowledge[index - 1], name=name or character.get("name") or resident))
    errors.extend(seedling_errors(resident, knowledge, revise=wk.get("revise"), remove=wk.get("remove")))
    _tag(errors, start, ("world_knowledge",))
    start = len(errors)
    numbered(obj.get("emergent_traits"), (character.get("personality") or {}).get("emergent_traits") or [], "emergent_traits", True,
             "The numbered `emergent_traits` list")
    traits = obj.get("emergent_traits")
    for pos, item in enumerate((traits.get("append") if isinstance(traits, dict) else None) or [], 1):
        if not isinstance(item, dict) or not isinstance(item.get("experiences"), list):
            continue
        cited = sorted({e["episode_id"] for e in item["experiences"] if isinstance(e, dict) and isinstance(e.get("episode_id"), str)})
        if len(cited) < TRAIT_MIN_EPISODES:
            errors.append(f"{vtargets.reply_item('emergent_traits.append', pos, item)}: an emergent trait must cite {TRAIT_MIN_EPISODES} or more distinct "
                          f"episode IDs in experiences (found {len(cited)}: {cited}); request a scrolled-out episode in "
                          "lookup_episodes before citing it, or keep the thread in developing_notes")
    _tag(errors, start, ("emergent_traits",))
    start = len(errors)
    fv = obj.get("form_vocabulary")
    numbered(fv, (character.get("body") or {}).get("form_vocabulary") or [], "form_vocabulary", False,
             "The numbered `form_vocabulary` list")
    if isinstance(fv, dict):
        for pos, item in enumerate(fv.get("revise") or [], 1):
            if isinstance(item, dict) and isinstance(item.get("replace"), list) and len(item["replace"]) != 1:
                errors.append(f"{vtargets.reply_item('form_vocabulary.revise', pos, item)}: replace must hold exactly one number; "
                              f"received {len(item['replace'])} ({item['replace']}).")
    if isinstance(fv, dict):
        for item in (fv.get("append") or []) + (fv.get("revise") or []):
            if isinstance(item, dict) and isinstance(item.get("text"), str):
                text = re.sub(r"^category:\s*description:\s*", "", item["text"].strip(), flags=re.I)
                if not text.strip():
                    errors.append("form_vocabulary text must remain nonempty after normalization")
    if resident != "inkblob" and isinstance(fv, dict) and (fv.get("append") or fv.get("revise")):
        errors.append("form_vocabulary is only available to inkblob")
    _tag(errors, start, ("form_vocabulary",))
    rels = obj.get("relationship_updates")
    if not isinstance(rels, list):
        errors.append("relationship_updates must be an array")
        return errors
    seen: set[str] = set()
    for rel in rels:
        if not isinstance(rel, dict) or rel.get("who") not in targets or rel.get("who") in seen:
            errors.append("invalid or repeated relationship target")
            continue
        who = rel["who"]
        seen.add(who)
        start = len(errors)
        relationships = character.get("relationships") or {}
        if blank_new_relationship(rel, relationships):
            continue
        old = relationships.get(who) or {}
        numbered(ways_edits(rel), old.get("ways") or [],
                 f"relationship_updates[who={who}]", True, f"The numbered `ways` list for {who}",
                 {op: f"ways_{op}" for op in WAYS_OPERATIONS}, who=who)
        regard = rel.get("regard")
        if regard is not None:
            errors.extend(validate_experiences(regard, allowed, f"relationship {who} regard"))
            if not isinstance(regard, dict) or not isinstance(regard.get("text"), str) or not regard["text"].strip():
                errors.append(f"relationship {who} regard needs text")
        delta = rel.get("closeness_delta")
        if delta is not None:
            errors.extend(validate_experiences(delta, allowed, f"relationship {who} closeness"))
            if who not in (character.get("relationships") or {}):
                errors.append(f"relationship {who} is new: set closeness_delta to null; code starts it at 0")
            elif not isinstance(delta, dict) or type(delta.get("value")) is not int or delta["value"] not in (-1, 1):
                errors.append(f"relationship {who} closeness_delta must be null or an object with value -1 or 1")
        _tag(errors, start, ("relationship_updates", who))
    return errors


def validate_schema(value: Any, schema: dict, path: str = "response", *,
                    diagnose_attachment_indexes: bool = False, parts: dict[str, str | None] | None = None,
                    _keys: tuple[str, ...] = (), _part: tuple | None = None) -> list[str]:
    """Validate the subset of JSON Schema used by resident output contracts.

    With ``parts`` (top-level field -> entry key or None, from ``venus_reply_parts``), each
    message below a listed field names that field's part, or for an entry field the part of
    the entry (by its entry key). Messages about the top-level object itself name no part.
    """
    return _validate_schema(value, schema, path, diagnose_attachment_indexes=diagnose_attachment_indexes,
                            parts=parts, _keys=_keys, _part=_part)


def _validate_schema(value: Any, schema: dict, path: str, *, diagnose_attachment_indexes: bool,
                     parts: dict[str, str | None] | None, _keys: tuple[str, ...], _part: tuple | None) -> list[str]:
    def named(messages: list[str]) -> list[str]:
        return [PartError(m, part=_part) if parts is not None and _part is not None and not isinstance(m, PartError) else m
                for m in messages]

    if "anyOf" in schema:
        return [] if any(not _validate_schema(value, choice, path, diagnose_attachment_indexes=diagnose_attachment_indexes,
                                              parts=None, _keys=_keys, _part=None) for choice in schema["anyOf"]) else named([f"{path} does not match an allowed shape"])
    types = schema.get("type")
    if isinstance(types, str):
        types = [types]
    checks = {"object": lambda v: isinstance(v, dict), "array": lambda v: isinstance(v, list),
              "string": lambda v: isinstance(v, str), "integer": lambda v: type(v) is int,
              "number": lambda v: type(v) in (int, float), "boolean": lambda v: type(v) is bool,
              "null": lambda v: v is None}
    if types and not any(t in checks and checks[t](value) for t in types):
        return named([f"{path} has invalid type"])
    if "enum" in schema and value not in schema["enum"]:
        return named([f"{path} has invalid value"])
    if isinstance(value, dict):
        errors = named([f"{path} is missing {k}" for k in schema.get("required", []) if k not in value])
        for key, child in schema.get("properties", {}).items():
            if key in value:
                child_part = _part
                if parts is not None and not _keys:
                    # A top-level field: its own part (an entry field is named per entry below).
                    child_part = (key,) if key in parts else None
                # After an item label (which ends in a quote), `>` marks the key inside that item.
                errors.extend(_validate_schema(value[key], child, f"{path} > {key}" if path.endswith((")", "sent")) else f"{path}.{key}",
                                               diagnose_attachment_indexes=diagnose_attachment_indexes, parts=parts,
                                               _keys=(*_keys, key), _part=child_part))
        if schema.get("additionalProperties") is False:
            errors.extend(named([f"{path} has unknown field {k}" for k in value if k not in schema.get("properties", {})]))
        return errors
    if isinstance(value, list):
        errors = []
        if len(value) < schema.get("minItems", 0) or len(value) > schema.get("maxItems", float("inf")):
            errors.append(f"{path} has invalid length")
        if schema.get("uniqueItems") and any(value[i] == value[j] for i in range(len(value)) for j in range(i)):
            errors.append(f"{path} contains duplicate items")
        entry_key = parts.get(_keys[0]) if parts is not None and len(_keys) == 1 and _part == (_keys[0],) else None
        if not entry_key:
            # (An entry field's list as a whole is not a part; each entry is, by its entry key.)
            errors = named(errors)
        if "items" in schema:
            for i, item in enumerate(value, 1):
                item_part = _part
                if entry_key:
                    who = item.get(entry_key) if isinstance(item, dict) else None
                    item_part = (_keys[0], who) if isinstance(who, str) else None
                errors.extend(_validate_schema(item, schema["items"], vtargets.reply_item(path, i, item),
                                               diagnose_attachment_indexes=diagnose_attachment_indexes, parts=parts,
                                               _keys=_keys, _part=item_part))
        return errors
    if type(value) in (int, float) and value < schema.get("minimum", float("-inf")):
        if diagnose_attachment_indexes and _keys[-2:] in (("attach_experience", "index"), ("ways_attach_experience", "index")):
            return []  # Let the numbered-target check diagnose the index during recovery.
        return named([f"{path} is below minimum"])
    return []


def preview(character: dict, notes: list[dict], draft: dict, *, resident: str, episode: int,
            allowed: set[str], targets: set[str], visible_quiet_ids: set[str],
            history: list[dict] | None = None, name: str | None = None, block_text: dict | None = None,
            soft_adjustments: list[str] | None = None) -> dict:
    """Build a private, repeatable preview from original state and one complete draft."""
    import venus_developing_notes as note_store
    import venus_resident_map as resident_map
    errors = validate_growth(draft, allowed, character, resident, targets,
                             history=history, name=name, block_text=block_text)
    if errors:
        raise ValueError("; ".join(errors))

    def edit_list(original: list, edits: dict, *, clean=None) -> list:
        slots = list(original)
        for item in edits.get("revise", []):
            indexes = sorted(item["replace"])
            text = item["text"].strip()
            slots[indexes[0] - 1] = clean(text) if clean else text
            for index in indexes[1:]:
                slots[index - 1] = None
        for item in edits.get("remove", []):
            slots[item["index"] - 1] = None
        result = []
        for item in slots:
            if item is not None:
                result.append(item)
        for item in edits.get("append", []):
            text = item["text"].strip()
            if clean:
                text = clean(text)
            if text not in result:
                result.append(text)
        return result

    proposed_notes, promoted = note_store.apply_edits_with_promotions(
        notes, draft["developing_notes"], allowed_episodes=allowed, eligible_residents=targets,
        visible_quiet_ids=visible_quiet_ids, soft_adjustments=soft_adjustments)
    result = copy.deepcopy(character)
    personality = result.setdefault("personality", {})
    def with_promotions(field: str) -> dict:
        return {**draft[field], "append": [*draft[field]["append"],
                                          *(item for item in promoted if item["field"] == field)]}

    personality["emergent_traits"] = edit_list(personality.get("emergent_traits") or [], with_promotions("emergent_traits"))
    world = result.setdefault("world", {})
    world["knowledge"] = edit_list(world.get("knowledge") or [], with_promotions("world_knowledge"))
    if resident in {"cat", "octopus", "inkblob"} and not any("seedling" in item.lower() for item in world["knowledge"]):
        anchor = next((item for item in (character.get("world") or {}).get("knowledge") or [] if "seedling" in item.lower()), None)
        if anchor:
            world["knowledge"].insert(min(1, len(world["knowledge"])), anchor)
    world["known_places"], map_history = resident_map.apply_edits(resident_map.entries(character, resident), draft["known_places"], resident=resident, episode=episode, allowed=allowed, known_residents=targets)
    map_history.extend(resident_map.dedupe_spatial_relationships(world["known_places"]))
    if resident == "inkblob":
        body = result.setdefault("body", {})
        body["form_vocabulary"] = edit_list(body.get("form_vocabulary") or [], draft["form_vocabulary"],
                                            clean=lambda text: re.sub(r"^category:\s*description:\s*", "", text.strip(), flags=re.I))
    relationships = result.setdefault("relationships", {})
    for rel in draft["relationship_updates"]:
        who = rel["who"]
        if blank_new_relationship(rel, relationships):
            continue
        old = relationships.get(who) or {}
        current = copy.deepcopy(old)
        if resident in {"cat", "octopus", "inkblob"} and who in {"cat", "octopus", "inkblob"}:
            current["group"] = "housemate"
        if rel["regard"] is not None:
            current["regard"] = rel["regard"]["text"].strip()
        else:
            current.setdefault("regard", "")
        current["ways"] = edit_list(old.get("ways") or [], ways_edits(rel))
        delta = rel["closeness_delta"]
        current["closeness"] = max(-2, min(3, int(old.get("closeness", 0)) + (delta["value"] if delta else 0)))
        relationships[who] = current
    return {"character": result, "developing_notes": proposed_notes, "map_history": map_history,
            "promotions": promoted}


def resident_visible_sheet(character: dict) -> dict:
    """Project the character fields rendered to the resident, excluding game metadata."""
    personality = character.get("personality") or {}
    body = character.get("body") or {}
    world = character.get("world") or {}
    visible = {
        "personality": {key: copy.deepcopy(personality[key]) for key in ("voice", "temperament", "emergent_traits") if key in personality},
        "body": ({"form_vocabulary": copy.deepcopy(body["form_vocabulary"])} if body.get("form_vocabulary")
                 else ({"physical_vocabulary": copy.deepcopy(body["physical_vocabulary"])} if body.get("physical_vocabulary") else {})),
        "world": {"knowledge": copy.deepcopy(world.get("knowledge") or [])},
        "stats": {name: {key: copy.deepcopy(value[key]) for key in ("value", "very_good_at", "good_at", "poor_at", "very_poor_at") if key in value}
                  for name, value in (character.get("stats") or {}).items() if isinstance(value, dict)},
        "relationships": {who: {key: copy.deepcopy(rel[key]) for key in ("regard", "ways") if key in rel}
                          for who, rel in (character.get("relationships") or {}).items() if isinstance(rel, dict)},
    }
    places = []
    for place in world.get("known_places") or []:
        if not isinstance(place, dict):
            continue
        item = {key: copy.deepcopy(place[key]) for key in ("place",) if key in place}
        for key in ("knowledge", "spatial_relationships"):
            item[key] = [{name: copy.deepcopy(entry[name]) for name in ("kind", "description", "other_place", "heard_from") if name in entry}
                         for entry in place.get(key) or [] if isinstance(entry, dict)]
        places.append(item)
    visible["world"]["known_places"] = places
    return visible


def sheet_line_evidence(history: list[dict] | None, field: str, lines: list[str]) -> list[dict]:
    """Rebuild the evidence for current lines from private history."""
    def merge(*lists: list) -> list[dict]:
        merged = []
        for values in lists:
            for item in values:
                if isinstance(item, dict) and item not in merged:
                    merged.append(item)
        return merged

    by_text: dict[str, dict] = {}
    for record in history or []:
        if not isinstance(record, dict) or record.get("field") != field:
            continue
        change = record.get("change")
        if not isinstance(change, dict):
            continue
        own = change.get("experiences") or []
        op = record.get("operation")
        before = record.get("before") or []
        text = vtargets.normalize_text(change.get("text"))
        if op in ("append", "promote"):
            prior = by_text.get(text, {})
            by_text[text] = {**prior, "experiences": merge(prior.get("experiences", []), own)}
        elif op == "attach_experience" and before:
            original = vtargets.normalize_text(before[0])
            if field == "world_knowledge" and original not in by_text:
                continue  # Old attachments alone do not establish a lived line.
            prior = by_text.setdefault(original, {})
            prior["experiences"] = merge(prior.get("experiences", []), own)
        elif op in ("revise", "consolidate") and before:
            prior = [by_text.pop(vtargets.normalize_text(line), {}) for line in before]
            stored = record.get("before_experiences") or []
            earlier = [merge(item.get("experiences", []), stored[i] if i < len(stored) else [])
                       for i, item in enumerate(prior)]
            by_text[text] = {"experiences": merge(*earlier, own),
                             "revision": {"text": before[0], "experiences": earlier[0],
                                          "episode_id": record.get("episode_id")}}
        elif op == "remove":
            for line in before:
                by_text.pop(vtargets.normalize_text(line), None)
    return [by_text.get(vtargets.normalize_text(line), {}) for line in lines]


def sheet_with_evidence(character: dict, history: list[dict], ctx: dict) -> dict:
    """Render a Growth-only view with bounded sources beside standing lines."""
    import venus_context as vctx

    def shown(field: str, lines: list[str]) -> list:
        return [vctx.chronicler_evidence_item(ctx, {"text": line, "experiences": evidence["experiences"]},
                                             revision=evidence.get("revision")) if evidence else
                {"text": line, "note": vctx._t(ctx, "chronicler.baseline_home_fact_label")}
                if field == "world_knowledge" else line
                for line, evidence in zip(lines, sheet_line_evidence(history, field, lines))]

    sheet = resident_visible_sheet(character)
    for section, key, field in (("world", "knowledge", "world_knowledge"),
                                ("personality", "emergent_traits", "emergent_traits"),
                                ("body", "form_vocabulary", "form_vocabulary")):
        if key in sheet[section]:
            sheet[section][key] = shown(field, sheet[section][key])
    for who, rel in sheet["relationships"].items():
        if "ways" in rel:
            rel["ways"] = shown(f"relationship_updates.{who}.ways", rel["ways"])
    return sheet


def change_history(character: dict, draft: dict, *, episode: int, promoted: list[dict] | None = None,
                   history: list[dict] | None = None) -> list[dict]:
    """Build private audit records from an already validated draft and original state."""
    records = []

    def add(field: str, operation: str, change: dict, before: Any) -> None:
        records.append({"episode_id": f"episode-{episode:03d}", "field": field, "operation": operation,
                        "before": copy.deepcopy(before), "change": copy.deepcopy(change)})

    def edits(field: str, original: list, value: dict) -> None:
        for item in value.get("append") or []:
            add(field, "append", item, [])
        attachments = value.get("attach_experience") or []
        if attachments:
            existing = sheet_line_evidence(history, field, original)
            for item in attachments:
                index = item["index"] - 1
                seen = {(exp.get("episode_id"), exp.get("experience")) for exp in existing[index].get("experiences", [])}
                new = []
                for exp in item["experiences"]:
                    pair = (exp["episode_id"], exp["experience"])
                    if pair not in seen:
                        new.append(exp)
                        seen.add(pair)
                if new:
                    add(field, "attach_experience", {**item, "experiences": new}, [original[index]])
        for item in value.get("revise") or []:
            add(field, "revise", item, [original[i - 1] for i in item["replace"]])
        for item in value.get("remove") or []:
            add(field, "remove", item, [original[item["index"] - 1]])

    edits("world_knowledge", (character.get("world") or {}).get("knowledge") or [], draft["world_knowledge"])
    edits("emergent_traits", (character.get("personality") or {}).get("emergent_traits") or [], draft["emergent_traits"])
    for item in promoted or []:
        field = item["field"]
        add(field, "promote", {key: value for key, value in item.items() if key != "field"}, [])
    edits("form_vocabulary", (character.get("body") or {}).get("form_vocabulary") or [], draft["form_vocabulary"])
    for rel in draft["relationship_updates"]:
        who = rel["who"]
        relationships = character.get("relationships") or {}
        if blank_new_relationship(rel, relationships):
            continue
        old = relationships.get(who) or {}
        if rel["regard"] is not None:
            add(f"relationship_updates.{who}.regard", "revise", rel["regard"], old.get("regard"))
        if rel["closeness_delta"] is not None:
            add(f"relationship_updates.{who}.closeness", "revise", rel["closeness_delta"], old.get("closeness", 0))
        edits(f"relationship_updates.{who}.ways", old.get("ways") or [], ways_edits(rel))
    return records

"""Resident growth edit shapes and source checks; world Chronicler is separate."""
from __future__ import annotations

import copy
import re
from typing import Any

import venus_numbered_targets as vtargets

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


def numbered_schema(*, removable: bool = False, disabled: bool = False, single_revision: bool = False) -> dict:
    source = experiences_schema()
    append = {"type": "object", "properties": {"text": {"type": "string"}, "experiences": source}, "required": ["text", "experiences"], "additionalProperties": False}
    revision = {"type": "object", "properties": {**append["properties"], "replace": {"type": "array", "minItems": 1, "items": {"type": "integer", "minimum": 1}}}, "required": ["replace", "text", "experiences"], "additionalProperties": False}
    if single_revision:
        revision["properties"]["replace"]["maxItems"] = 1
    removal = {"type": "object", "properties": {"index": {"type": "integer", "minimum": 1}, "experiences": source}, "required": ["index", "experiences"], "additionalProperties": False}
    props = {"append": {"type": "array", "items": append}, "revise": {"type": "array", "items": revision}}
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
             "ways_append": edits["append"], "ways_revise": edits["revise"], "ways_remove": edits["remove"],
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


def validate_growth(obj: dict, allowed: set[str], character: dict, resident: str, targets: set[str]) -> list[str]:
    errors: list[str] = []
    def numbered(value: Any, current: list, label: str, removable: bool, list_name: str,
                 op_names: dict[str, str] | None = None) -> None:
        names = op_names or {}
        ops = ["append", "revise", "remove"] if removable else ["append", "revise"]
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
                if op != "remove" and (not isinstance(item.get("text"), str) or not item["text"].strip()):
                    errors.append(f"{where}: text must be nonempty")
                if op == "revise":
                    target_errors = vtargets.check_targets(where, "replace", item.get("replace"),
                                                           len(current), touched, list_name=list_name)
                    errors.extend(target_errors)
                    if not target_errors:
                        errors.extend(vtargets.duplicate_errors(where, item.get("text"), item.get("replace"),
                                                                [str(line) for line in current], list_name=list_name))
                elif op == "remove":
                    errors.extend(vtargets.check_targets(where, "index", item.get("index"),
                                                         len(current), touched, list_name=list_name, single=True))
        errors.extend(vtargets.append_duplicate_errors(label, value, [str(line) for line in current],
                                                       list_name=list_name, op_names=names))
    numbered(obj.get("world_knowledge"), (character.get("world") or {}).get("knowledge") or [], "world_knowledge", True,
             "The numbered `world.knowledge` list")
    wk = obj.get("world_knowledge") if isinstance(obj.get("world_knowledge"), dict) else {}
    errors.extend(seedling_errors(resident, (character.get("world") or {}).get("knowledge") or [],
                                  revise=wk.get("revise"), remove=wk.get("remove")))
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
        old = (character.get("relationships") or {}).get(who) or {}
        numbered({"append": rel.get("ways_append"), "revise": rel.get("ways_revise"), "remove": rel.get("ways_remove")}, old.get("ways") or [],
                 f"relationship_updates[who={who}]", True, f"The numbered `ways` list for {who}",
                 {"append": "ways_append", "revise": "ways_revise", "remove": "ways_remove"})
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
    return errors


def validate_schema(value: Any, schema: dict, path: str = "response") -> list[str]:
    """Validate the subset of JSON Schema used by resident output contracts."""
    if "anyOf" in schema:
        return [] if any(not validate_schema(value, choice, path) for choice in schema["anyOf"]) else [f"{path} does not match an allowed shape"]
    types = schema.get("type")
    if isinstance(types, str):
        types = [types]
    checks = {"object": lambda v: isinstance(v, dict), "array": lambda v: isinstance(v, list),
              "string": lambda v: isinstance(v, str), "integer": lambda v: type(v) is int,
              "number": lambda v: type(v) in (int, float), "boolean": lambda v: type(v) is bool,
              "null": lambda v: v is None}
    if types and not any(t in checks and checks[t](value) for t in types):
        return [f"{path} has invalid type"]
    if "enum" in schema and value not in schema["enum"]:
        return [f"{path} has invalid value"]
    if isinstance(value, dict):
        errors = [f"{path} is missing {k}" for k in schema.get("required", []) if k not in value]
        for key, child in schema.get("properties", {}).items():
            if key in value:
                # After an item label (which ends in a quote), `>` marks the key inside that item.
                errors.extend(validate_schema(value[key], child, f"{path} > {key}" if path.endswith((")", "sent")) else f"{path}.{key}"))
        if schema.get("additionalProperties") is False:
            errors.extend(f"{path} has unknown field {k}" for k in value if k not in schema.get("properties", {}))
        return errors
    if isinstance(value, list):
        errors = []
        if len(value) < schema.get("minItems", 0) or len(value) > schema.get("maxItems", float("inf")):
            errors.append(f"{path} has invalid length")
        if schema.get("uniqueItems") and any(value[i] == value[j] for i in range(len(value)) for j in range(i)):
            errors.append(f"{path} contains duplicate items")
        if "items" in schema:
            for i, item in enumerate(value, 1):
                errors.extend(validate_schema(item, schema["items"], vtargets.reply_item(path, i, item)))
        return errors
    if type(value) in (int, float) and value < schema.get("minimum", float("-inf")):
        return [f"{path} is below minimum"]
    return []


def preview(character: dict, notes: list[dict], draft: dict, *, resident: str, episode: int,
            allowed: set[str], targets: set[str], visible_quiet_ids: set[str]) -> dict:
    """Build a private, repeatable preview from original state and one complete draft."""
    import venus_developing_notes as note_store
    import venus_resident_map as resident_map
    errors = validate_growth(draft, allowed, character, resident, targets)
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

    # A promoted trait note becomes an emergent trait carrying the note's experiences.
    proposed_notes, promoted = note_store.apply_edits_with_promotions(
        notes, draft["developing_notes"], allowed_episodes=allowed, eligible_residents=targets,
        visible_quiet_ids=visible_quiet_ids)
    result = copy.deepcopy(character)
    personality = result.setdefault("personality", {})
    traits = dict(draft["emergent_traits"])
    traits["append"] = [*(traits.get("append") or []), *promoted]
    personality["emergent_traits"] = edit_list(personality.get("emergent_traits") or [], traits)
    world = result.setdefault("world", {})
    world["knowledge"] = edit_list(world.get("knowledge") or [], draft["world_knowledge"])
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
        old = relationships.get(who) or {}
        current = copy.deepcopy(old)
        if resident in {"cat", "octopus", "inkblob"} and who in {"cat", "octopus", "inkblob"}:
            current["group"] = "housemate"
        if rel["regard"] is not None:
            current["regard"] = rel["regard"]["text"].strip()
        else:
            current.setdefault("regard", "")
        current["ways"] = edit_list(old.get("ways") or [], {"append": rel["ways_append"], "revise": rel["ways_revise"], "remove": rel["ways_remove"]})
        delta = rel["closeness_delta"]
        current["closeness"] = max(-2, min(3, int(old.get("closeness", 0)) + (delta["value"] if delta else 0)))
        relationships[who] = current
    return {"character": result, "developing_notes": proposed_notes, "map_history": map_history,
            "promoted_traits": promoted}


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


def change_history(character: dict, draft: dict, *, episode: int, promoted: list[dict] | None = None) -> list[dict]:
    """Build private audit records from an already validated draft and original state.

    ``promoted`` holds the traits code built from promoted notes (``preview``'s
    ``promoted_traits``); each is recorded as an ``emergent_traits`` ``promote``.
    """
    records = []

    def add(field: str, operation: str, change: dict, before: Any) -> None:
        records.append({"episode_id": f"episode-{episode:03d}", "field": field, "operation": operation,
                        "before": copy.deepcopy(before), "change": copy.deepcopy(change)})

    def edits(field: str, original: list, value: dict) -> None:
        for item in value.get("append") or []:
            add(field, "append", item, [])
        for item in value.get("revise") or []:
            add(field, "revise", item, [original[i - 1] for i in item["replace"]])
        for item in value.get("remove") or []:
            add(field, "remove", item, [original[item["index"] - 1]])

    edits("world_knowledge", (character.get("world") or {}).get("knowledge") or [], draft["world_knowledge"])
    edits("emergent_traits", (character.get("personality") or {}).get("emergent_traits") or [], draft["emergent_traits"])
    for item in promoted or []:
        add("emergent_traits", "promote", item, [])
    edits("form_vocabulary", (character.get("body") or {}).get("form_vocabulary") or [], draft["form_vocabulary"])
    for rel in draft["relationship_updates"]:
        who = rel["who"]
        old = (character.get("relationships") or {}).get(who) or {}
        if rel["regard"] is not None:
            add(f"relationship_updates.{who}.regard", "revise", rel["regard"], old.get("regard"))
        if rel["closeness_delta"] is not None:
            add(f"relationship_updates.{who}.closeness", "revise", rel["closeness_delta"], old.get("closeness", 0))
        edits(f"relationship_updates.{who}.ways", old.get("ways") or [], {"append": rel["ways_append"], "revise": rel["ways_revise"], "remove": rel["ways_remove"]})
    return records

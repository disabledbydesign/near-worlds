"""Subjective resident maps and resident-scoped, traceable numbered edits."""
from __future__ import annotations

import copy
import uuid
from typing import Any

import venus_numbered_targets as vtargets


# Names from before the seed §5 map was renamed.
LEGACY_PLACE_NAMES = {
    "Indoors (The Study)": "The Study",
    "Porch": "The Porch",
    "Shore / Dock": "The Dock",
    "Swimming (Surface Layer)": "The Water's Surface",
    "Underwater (The Deep)": "The Deep",
}


def normalize_place(name: str, valid_places: set[str]) -> str:
    if name in valid_places:
        return name
    mapped = LEGACY_PLACE_NAMES.get(name)
    return mapped if mapped in valid_places else name


def edit_schema() -> dict[str, Any]:
    def item(spatial: bool, revision: bool = False) -> dict:
        props = {"kind": {"type": "string"}, "description": {"type": "string"},
                 "experiences": {"type": "array", "minItems": 1, "items": {"type": "object", "properties": {"episode_id": {"type": "string"}, "experience": {"type": "string"}}, "required": ["episode_id", "experience"]}},
                 "heard_from": {"type": ["string", "null"]}}
        required = ["kind", "description", "experiences"]
        if spatial:
            props["other_place"] = {"type": "string"}
            required.append("other_place")
        if revision:
            props["replace"] = {"type": "array", "items": {"type": "integer"}}
            required.append("replace")
        return {"type": "object", "properties": props, "required": required}
    def changes(spatial: bool) -> dict:
        return {"type": "object", "properties": {"append": {"type": "array", "items": item(spatial)},
                "revise": {"type": "array", "items": item(spatial, True)}}, "required": ["append", "revise"]}
    new_place = {"type": "object", "properties": {"place": {"type": "string"},
                 "knowledge": {"type": "array", "items": item(False)},
                 "spatial_relationships": {"type": "array", "items": item(True)}},
                 "required": ["place", "knowledge", "spatial_relationships"]}
    revision = {"type": "object", "properties": {"replace": {"type": "array", "items": {"type": "integer"}},
                "place": {"type": "string"}, "experiences": {"type": "array", "minItems": 1, "items": {"type": "object", "properties": {"episode_id": {"type": "string"}, "experience": {"type": "string"}}, "required": ["episode_id", "experience"]}},
                "knowledge": changes(False), "spatial_relationships": changes(True)},
                "required": ["replace", "place", "knowledge", "spatial_relationships"]}
    schema = {"type": "object", "properties": {"append": {"type": "array", "items": new_place},
              "revise": {"type": "array", "items": revision}}, "required": ["append", "revise"]}

    def close_objects(node: Any) -> None:
        if isinstance(node, dict):
            if node.get("type") == "object":
                node["additionalProperties"] = False
            for value in node.values():
                close_objects(value)
        elif isinstance(node, list):
            for value in node:
                close_objects(value)

    close_objects(schema)
    return schema


def baseline_map(resident: str, names: list[str]) -> list[dict[str, Any]]:
    """Prepare a conservative in-memory migration without asserting visits or routes."""
    return [{"id": str(uuid.uuid5(uuid.NAMESPACE_URL, f"resident-map:{resident}:{i}:{name}")),
             "place": name, "knowledge": [], "spatial_relationships": [], "source": "seed"}
            for i, name in enumerate(names)]


def names(character: dict[str, Any]) -> list[str]:
    entries = (character.get("world") or {}).get("known_places") or []
    return [x if isinstance(x, str) else x.get("place", "") for x in entries if isinstance(x, (str, dict))]


# A place found by wandering (brief 24, decision 5): the resident's own setting-out words as `place`,
# plus a private link to the real place on the map. The link is code bookkeeping only: it is never
# rendered to the resident or written into anything a model reads (see `model_view`).
WANDERED_SOURCE = "wandered"
CANONICAL_KEY = "canonical_place"
NEWLY_WANDERED_KEY = "newly_wandered"
# The place additions (state/place-details.json ids) a map item came from: also code bookkeeping.
DETAILS_KEY = "place_details"
# What the place has become for this resident (venus_meeting.py), as the current version. Each reader is given its
# part of it on purpose; the numbered map, its history and every other reader never see it.
VERSION_KEY = "place_version"
PRIVATE_KEYS = (CANONICAL_KEY, DETAILS_KEY, VERSION_KEY)


def labelled_places(character: dict[str, Any], valid_places: set[str]) -> list[tuple[str, str | None]]:
    """(the resident's own label, its canonical place or None) for each known place, in map order.

    A wandered entry is recognised through its private link; any other label through its name
    (case-insensitive, legacy names mapped)."""
    by_fold = {name.casefold(): name for name in valid_places}
    out: list[tuple[str, str | None]] = []
    for item in (character.get("world") or {}).get("known_places") or []:
        if isinstance(item, str):
            label, link = item, None
        elif isinstance(item, dict):
            label, link = str(item.get("place") or ""), item.get(CANONICAL_KEY)
        else:
            continue
        canonical = link if isinstance(link, str) and link in valid_places else by_fold.get(
            normalize_place(label, valid_places).casefold())
        out.append((label, canonical))
    return out


def label_for(character: dict[str, Any], place: str | None, valid_places: set[str] | None = None) -> str | None:
    """The resident's own name for a canonical place, or None when its map does not hold it."""
    if not place:
        return None
    valid = set(valid_places or ()) | {place}
    for label, canonical in labelled_places(character, valid):
        if canonical == place or label.casefold() == place.casefold():
            return label
    return None


def wandered_entry(resident: str, *, episode: int, where_i_go: str, canonical: str) -> dict[str, Any]:
    """The map entry code adds after a wander lands in a place the resident did not know."""
    return {"id": str(uuid.uuid5(uuid.NAMESPACE_URL, f"resident-map:{resident}:episode:{episode}:wandered:{canonical}")),
            "place": where_i_go.strip(), "knowledge": [], "spatial_relationships": [],
            "source": WANDERED_SOURCE, CANONICAL_KEY: canonical, NEWLY_WANDERED_KEY: True}


def add_wandered(character: dict[str, Any], resident: str, entry: dict[str, Any]) -> bool:
    """Add a wandered entry to this resident's own map, unless the map already holds that place."""
    canonical = entry[CANONICAL_KEY]
    if label_for(character, canonical, {canonical}) is not None:
        return False
    current = entries(character, resident)
    character.setdefault("world", {})["known_places"] = current + [copy.deepcopy(entry)]
    return True


def entry_named(character: dict[str, Any], place: str) -> dict[str, Any] | None:
    """The map entry that goes by this place's real name; a wandered place under other words does not."""
    return next((item for item in (character.get("world") or {}).get("known_places") or []
                 if isinstance(item, dict)
                 and normalize_place(str(item.get("place") or ""), {place}).casefold() == place.casefold()), None)


def add_place_detail(entry: dict[str, Any], resident: str, *, episode_id: str, detail_id: str, description: str,
                     history: list[dict[str, Any]]) -> str:
    """Add what this resident met in a place (tools/venus_places.py) to its entry on their own map, linked to the
    addition, with its map-history rows. Returns the new item's id."""
    baseline = history_baseline(entry)
    if baseline is not None and baseline["id"] not in {row["id"] for row in history}:
        history.append(baseline)
    item = {"id": str(uuid.uuid5(uuid.NAMESPACE_URL, f"resident-map:{resident}:place-detail:{detail_id}")),
            "kind": "visited", "description": description,
            "experiences": [{"episode_id": episode_id, "experience": description}], DETAILS_KEY: [detail_id]}
    entry.setdefault("knowledge", []).append(item)
    history.append({"id": item["id"], "operation": "append", "parents": [], "episode_ids": [episode_id], "before": [],
                    "after": copy.deepcopy(item)})
    return item["id"]


def entry_at(character: dict[str, Any], place: str) -> dict[str, Any] | None:
    """The map entry itself for a real place, whatever this resident calls it."""
    label = label_for(character, place)
    return next((item for item in (character.get("world") or {}).get("known_places") or []
                 if isinstance(item, dict) and item.get("place") == label), None) if label is not None else None


def version_at(character: dict[str, Any], place: str) -> dict[str, Any] | None:
    """What this place has become for the resident, if they have a version of it."""
    return (entry_at(character, place) or {}).get(VERSION_KEY)


def is_newly_wandered(entry: Any) -> bool:
    return isinstance(entry, dict) and bool(entry.get(NEWLY_WANDERED_KEY))


def newly_wandered_words(character: dict[str, Any], place: str | None) -> str | None:
    """The setting-out words a wandered place still goes by, or None once it is named (or was never one)."""
    return next((str(item.get("place") or "") for item in (character.get("world") or {}).get("known_places") or []
                 if is_newly_wandered(item) and place and item.get(CANONICAL_KEY) == place), None)


def model_view(value: Any) -> Any:
    """A copy with the private links removed everywhere, for anything a model reads."""
    if isinstance(value, list):
        return [model_view(item) for item in value]
    if isinstance(value, dict):
        return {key: model_view(item) for key, item in value.items() if key not in PRIVATE_KEYS}
    return value


def history_baseline(place: dict[str, Any]) -> dict[str, Any] | None:
    """The first map-history record for an entry code added itself (seed baseline or a wandered place)."""
    source = place.get("source")
    place = {key: value for key, value in place.items() if key != VERSION_KEY}
    if source == "seed":
        return {"id": place["id"], "operation": "baseline", "source": "seed", "episode_ids": [], "before": [], "after": copy.deepcopy(place)}
    if source == WANDERED_SOURCE:
        return {"id": place["id"], "operation": "wandered", "source": WANDERED_SOURCE, "episode_ids": [], "before": [], "after": copy.deepcopy(place)}
    return None


def add_history(history: list[dict[str, Any]], rows: list[dict[str, Any]]) -> None:
    """Add code's own rows (`add_place_detail`), leaving out a baseline the history already holds."""
    known = {row.get("id") for row in history}
    history.extend(copy.deepcopy(row) for row in rows if row["id"] not in known)


def entries(character: dict[str, Any], resident: str) -> list[dict[str, Any]]:
    raw = (character.get("world") or {}).get("known_places") or []
    if all(isinstance(x, str) for x in raw):
        return baseline_map(resident, raw)
    if not all(isinstance(x, dict) for x in raw):
        raise ValueError(f"Mixed legacy and structured known places for {resident}")
    return copy.deepcopy(raw)


def dedupe_spatial_relationships(places: list[dict]) -> list[dict]:
    """Keep the first ID of each exact relation within a place and record all source entries."""
    history = []
    provenance_keys = {"id", "episode_id", "experiences"}
    for place in places:
        original = place.get("spatial_relationships") or []
        groups: dict[tuple, list[dict]] = {}
        for item in original:
            key = tuple(sorted((field, value) for field, value in item.items() if field not in provenance_keys))
            groups.setdefault(key, []).append(item)
        if len(groups) == len(original):
            continue
        kept = []
        for matches in groups.values():
            first, *duplicates = matches
            if duplicates:
                first = copy.deepcopy(first)
                experiences = []
                episode_ids = set()
                for item in matches:
                    if isinstance(item.get("episode_id"), str):
                        episode_ids.add(item["episode_id"])
                    for experience in item.get("experiences") or []:
                        if experience not in experiences:
                            experiences.append(experience)
                        episode_ids.add(experience["episode_id"])
                if experiences:
                    first["experiences"] = copy.deepcopy(experiences)
                history.append({"id": first["id"], "operation": "deduplicate",
                                "parents": [item["id"] for item in matches], "episode_ids": sorted(episode_ids),
                                "before": copy.deepcopy(matches), "after": copy.deepcopy(first)})
            kept.append(first)
        place["spatial_relationships"] = kept
    return history


def _source_refs(item: dict[str, Any], allowed: set[str]) -> list[str]:
    """Validate nested sources, while continuing to accept stored legacy map edits."""
    experiences = item.get("experiences")
    if experiences is None and isinstance(item.get("episode_id"), str):
        if item["episode_id"] not in allowed:
            raise ValueError("map item cites unavailable episode")
        return [item["episode_id"]]
    if not isinstance(experiences, list) or not experiences:
        raise ValueError("map item requires experiences")
    refs = []
    for source in experiences:
        if not isinstance(source, dict) or source.get("episode_id") not in allowed or not isinstance(source.get("experience"), str) or not source["experience"].strip():
            raise ValueError("map item has invalid or unavailable experience")
        refs.append(source["episode_id"])
    return refs


def _item(item: Any, *, spatial: bool, allowed: set[str], known_residents: set[str]) -> dict[str, Any]:
    if not isinstance(item, dict):
        raise ValueError("map item must be an object")
    for field in ("kind", "description") + (("other_place",) if spatial else ()):
        if not isinstance(item.get(field), str) or not item[field].strip():
            raise ValueError(f"map item requires {field}")
    _source_refs(item, allowed)
    if item["kind"] == "heard_of":
        if "heard_from" not in item or (item["heard_from"] is not None and item["heard_from"] not in known_residents):
            raise ValueError("heard_of requires a known source slug or null")
    elif "heard_from" in item:
        raise ValueError("heard_from is only valid for heard_of")
    return {key: copy.deepcopy(item[key]) for key in ("kind", "description", "episode_id", "experiences", "other_place", "heard_from") if key in item and item[key] is not None}


def apply_edits(current: list[dict[str, Any]], edits: dict[str, Any], *, resident: str,
                episode: int, allowed: set[str], known_residents: set[str]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Apply edits atomically; append/revise indexes always refer to original lists."""
    if not isinstance(edits, dict) or not isinstance(edits.get("append"), list) or not isinstance(edits.get("revise"), list):
        raise ValueError("known_places requires append and revise arrays")
    original = copy.deepcopy(current)
    slots: list[dict[str, Any] | None] = copy.deepcopy(current)
    history: list[dict[str, Any]] = []
    counter = 0
    def new_id() -> str:
        nonlocal counter
        counter += 1
        return str(uuid.uuid5(uuid.NAMESPACE_URL, f"resident-map:{resident}:episode:{episode}:item:{counter}"))
    def make_items(items: list, spatial: bool) -> list[dict]:
        out = []
        for item in items:
            value = _item(item, spatial=spatial, allowed=allowed, known_residents=known_residents)
            value["id"] = new_id()
            history.append({"id": value["id"], "operation": "append", "parents": [], "episode_ids": _source_refs(value, allowed), "before": [], "after": copy.deepcopy(value)})
            out.append(value)
        return out
    def change_list(old: list[dict], value: Any, spatial: bool, where: str, list_name: str) -> list[dict]:
        if not isinstance(value, dict) or not isinstance(value.get("append"), list) or not isinstance(value.get("revise"), list):
            raise ValueError("nested map edits require append and revise arrays")
        parts: list[dict | None] = copy.deepcopy(old)
        touched: dict[int, str] = {}
        for pos, change in enumerate(value["revise"], 1):
            targets = change.get("replace") if isinstance(change, dict) else None
            target_errors = vtargets.check_targets(vtargets.reply_item(f"{where} > revise", pos, change), "replace", targets, len(old), touched, list_name=list_name)
            if target_errors:
                raise ValueError(" ".join(target_errors))
            targets = sorted(targets)
            new = _item(change, spatial=spatial, allowed=allowed, known_residents=known_residents)
            new["id"] = old[targets[0]-1]["id"]
            if links := list(dict.fromkeys(link for i in targets for link in old[i-1].get(DETAILS_KEY) or [])):
                new[DETAILS_KEY] = links
            history.append({"id": new["id"], "operation": "revise", "parents": [old[i-1]["id"] for i in targets], "episode_ids": _source_refs(new, allowed), "before": [old[i-1] for i in targets], "after": copy.deepcopy(new)})
            parts[targets[0]-1] = new
            for i in targets[1:]: parts[i-1] = None
        return [x for x in parts if x is not None] + make_items(value["append"], spatial)
    touched: dict[int, str] = {}
    for pos, change in enumerate(edits["revise"], 1):
        targets = change.get("replace") if isinstance(change, dict) else None
        where = vtargets.reply_item("known_places.revise", pos, change)
        target_errors = vtargets.check_targets(where, "replace", targets, len(original), touched,
                                               list_name="The numbered known_places list")
        if target_errors:
            raise ValueError(" ".join(target_errors))
        targets = sorted(targets)
        before = [original[i-1] for i in targets]
        start_history = len(history)
        if len(targets) > 1:
            if not isinstance(change.get("place"), str) or not change["place"].strip() or any(not isinstance(change.get(k), list) for k in ("knowledge", "spatial_relationships")):
                raise ValueError("place merge needs a name, evidence, and complete replacement lists")
            _source_refs(change, allowed)
            new = {"id": before[0]["id"], "place": change["place"].strip(),
                   "knowledge": make_items(change["knowledge"], False), "spatial_relationships": make_items(change["spatial_relationships"], True)}
            # A merged place rewrites its nested lists. Preserve their lineage,
            # including predecessors whose details were woven into a new item.
            for key in ("knowledge", "spatial_relationships"):
                parents = [entry["id"] for place in before for entry in place.get(key, []) if entry.get("id")]
                for entry in new[key]:
                    record = next(h for h in history[start_history:] if h["id"] == entry["id"])
                    record["parents"] = parents[:]
            # A wandered place keeps its private link through a merge (the first linked entry's).
            link = next((p[CANONICAL_KEY] for p in before if p.get(CANONICAL_KEY)), None)
            if link:
                new.update({"source": WANDERED_SOURCE, CANONICAL_KEY: link})
            version = next((p[VERSION_KEY] for p in before if p.get(VERSION_KEY)), None)
            if version:
                new[VERSION_KEY] = version
        else:
            new = copy.deepcopy(before[0])
            # Revising a wandered place is the Chronicler taking it up: no longer newly wandered.
            new.pop(NEWLY_WANDERED_KEY, None)
            if "place" in change and change["place"] != new["place"]:
                if not isinstance(change["place"], str) or not change["place"].strip():
                    raise ValueError("renaming requires a nonempty place")
                # The evidence may sit on the rename itself or on the details added with it; `refs` below
                # still refuses a rename with neither.
                if change.get("experiences") or change.get("episode_id"):
                    _source_refs(change, allowed)
                new["place"] = change["place"].strip()
            for key in ("knowledge", "spatial_relationships"):
                if key in change:
                    new[key] = change_list(new.get(key) or [], change[key], key == "spatial_relationships",
                                           f"{where} > {key}",
                                           f"Place {targets[0]}'s numbered `{key}` list")
        refs = _source_refs(change, allowed) if change.get("episode_id") or change.get("experiences") else sorted({r for h in history[start_history:] for r in h.get("episode_ids", [])})
        if not refs:
            raise ValueError("place revision has no changes or supporting episode; add `experiences` on the place revision itself")
        history.append({"id": new["id"], "operation": "revise", "parents": [x["id"] for x in before], "episode_ids": refs, "before": before, "after": copy.deepcopy(new)})
        slots[targets[0]-1] = new
        for index in targets[1:]: slots[index-1] = None
    for change in edits["append"]:
        if not isinstance(change, dict) or not isinstance(change.get("place"), str) or not change["place"].strip():
            raise ValueError("new place needs a name")
        if not isinstance(change.get("knowledge"), list) or not isinstance(change.get("spatial_relationships"), list):
            raise ValueError("new place needs knowledge and spatial_relationships lists")
        value = {"id": new_id(), "place": change["place"].strip(), "knowledge": make_items(change["knowledge"], False), "spatial_relationships": make_items(change["spatial_relationships"], True)}
        refs = [ref for key in ("knowledge", "spatial_relationships") for x in value[key] for ref in _source_refs(x, allowed)]
        if not refs:
            raise ValueError("new place requires an evidenced observation")
        history.append({"id": value["id"], "operation": "append", "parents": [], "episode_ids": sorted(set(refs)), "before": [], "after": copy.deepcopy(value)})
        slots.append(value)
    for row in history:  # the version has its own history, as memories
        for place in [*(row["before"] if isinstance(row["before"], list) else [row["before"]]), row["after"]]:
            place.pop(VERSION_KEY, None)
    return [p for p in slots if p is not None], history

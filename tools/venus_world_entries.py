"""Validation, storage and input rendering for the standing world record."""
from __future__ import annotations

import copy
import re

import venus_numbered_targets as vtargets


def active_world_entries(entries: list[dict]) -> list[dict]:
    return [entry for entry in entries if entry.get("active", True)]


_EPISODE_NUMBER = re.compile(r"(\d+)$")


def _episode_number(value) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    match = _EPISODE_NUMBER.search(str(value or ""))
    return int(match.group(1)) if match else None


def entry_age_nights(entry: dict, world_episodes: list[dict]) -> int | None:
    """Nights since an entry was last seen, counted in world episodes (G2).

    `world_episodes` is the ledger's ordered world episode list; the episode
    being made comes right after it. The entry's newest `experiences` episode
    is located in that sequence (an ID missing from it is placed by its
    number), and the age is how many world episodes later the current one is:
    1 means last night. An entry citing the current episode counts as 1.
    Returns None when no cited episode can be placed (legacy entries).
    """
    order = {str(record.get("id")): index for index, record in enumerate(world_episodes or [])
             if isinstance(record, dict) and record.get("id")}
    numbers = [_episode_number(record.get("episode", record.get("id"))) if isinstance(record, dict) else None
               for record in world_episodes or []]
    positions = []
    for experience in entry.get("experiences") or []:
        if not isinstance(experience, dict):
            continue
        episode_id = str(experience.get("episode_id") or "")
        if episode_id in order:
            positions.append(order[episode_id])
            continue
        number = _episode_number(episode_id)
        if number is not None:
            positions.append(sum(1 for n in numbers if n is not None and n < number))
    if not positions:
        return None
    return max(1, len(world_episodes or []) - max(positions))


def validate_world_entries_reply(reply: dict, world_entries: list[dict], places, reaches, residents,
                                 authorized_episode_ids, check_story_dates) -> list[str]:
    """Validate operations against the original active list and caller-supplied vocabularies."""
    errors = []
    ops = reply.get("world_entries") if isinstance(reply, dict) else None
    if not isinstance(ops, dict):
        return ["world_entries: expected an operations object"]
    vocab = {"place": set(places), "reach": set(reaches), "resident": set(residents), "unknown": {"unknown"}}
    authorized = set(authorized_episode_ids)
    used: dict[int, str] = {}
    count = len(active_world_entries(world_entries))
    for operation in ("append", "revise", "fade"):
        items = ops.get(operation)
        if not isinstance(items, list):
            errors.append(f"world_entries.{operation}: expected a list")
            continue
        for pos, item in enumerate(items, 1):
            label = vtargets.reply_item(f"world_entries.{operation}", pos, item)
            if not isinstance(item, dict):
                errors.append(f"{label}: expected an object")
                continue
            if operation == "revise":
                target_errors = vtargets.check_targets(label, "replace", item.get("replace"), count, used,
                                                       list_name="The numbered `world_entries` list")
                errors.extend(target_errors)
                if not target_errors:
                    errors.extend(vtargets.duplicate_errors(label, item.get("text"), item.get("replace"),
                                                            [str(e.get("text") or "") for e in active_world_entries(world_entries)],
                                                            list_name="The numbered `world_entries` list"))
            elif operation == "fade":
                errors.extend(vtargets.check_targets(label, "index", item.get("index"), count, used,
                                                     list_name="The numbered `world_entries` list", single=True))
            texts = []
            if operation != "fade":
                value = item.get("text")
                if not isinstance(value, str) or not value.strip():
                    errors.append(f"{label}: text must be nonempty")
                else:
                    texts.append(value)
                anchors = item.get("where")
                if not isinstance(anchors, list):
                    errors.append(f"{label}: where must be a list")
                else:
                    seen = set()
                    for anchor in anchors:
                        if not isinstance(anchor, dict) or not isinstance(anchor.get("type"), str) or not isinstance(anchor.get("id"), str):
                            errors.append(f"{label}: invalid anchor")
                            continue
                        kind, ident = anchor["type"], anchor["id"]
                        if kind not in vocab or ident not in vocab[kind]:
                            errors.append(f"{label}: unknown anchor {kind}:{ident}")
                        if (kind, ident) in seen:
                            errors.append(f"{label}: duplicate anchor {kind}:{ident}")
                        seen.add((kind, ident))
                        texts.extend([kind, ident])
            experiences = item.get("experiences")
            if not isinstance(experiences, list) or not experiences:
                errors.append(f"{label}: experiences must be a nonempty list")
            else:
                for exp in experiences:
                    if not isinstance(exp, dict):
                        errors.append(f"{label}: invalid experience")
                        continue
                    eid, experience = exp.get("episode_id"), exp.get("experience")
                    if not isinstance(eid, str) or eid not in authorized:
                        errors.append(vtargets.uncitable_episode(label, eid, authorized))
                    if not isinstance(experience, str) or not experience.strip():
                        errors.append(f"{label}: experience must be nonempty")
                    else:
                        texts.append(experience)
            check_story_dates(label, texts, errors)
    return errors


def apply_world_entries_ops(world_entries: list[dict], ops: dict) -> list[dict]:
    """Apply previously validated operations without mutating inputs or reusing IDs."""
    result = copy.deepcopy(world_entries)
    active = active_world_entries(result)
    for item in ops["revise"]:
        targets = [active[i - 1] for i in item["replace"]]
        target = min(targets, key=lambda entry: int(entry["id"].split("-")[1]))
        for old in targets:
            snapshot = {key: copy.deepcopy(old.get(key, [] if key != "text" else "")) for key in ("text", "where", "experiences")}
            old.setdefault("history", []).append(snapshot)
            if old is not target:
                old["active"] = False
                old["merged_into"] = target["id"]
        for key in ("text", "where", "experiences"):
            target[key] = copy.deepcopy(item[key])
    for item in ops["fade"]:
        target = active[item["index"] - 1]
        target.setdefault("history", []).append({"fade": copy.deepcopy(item["experiences"])})
        target["active"] = False
    max_id = max((int(m.group(1)) for entry in result if (m := re.fullmatch(r"we-(\d+)", entry.get("id", "")))), default=0)
    for item in ops["append"]:
        max_id += 1
        result.append({"id": f"we-{max_id:03d}", **{key: copy.deepcopy(item[key]) for key in ("text", "where", "experiences")}, "history": [], "active": True})
    return result


def render_numbered_world_entries(world_entries: list[dict], block_text: dict | None = None) -> str:
    import venus_context as vctx
    ctx = {"block_text": block_text if block_text is not None else vctx.load_block_text(), "block_text_used": set()}
    lines = []
    for number, entry in enumerate(active_world_entries(world_entries), 1):
        anchors = ", ".join(f"{a['type']}: {a['id']}" for a in entry.get("where", [])) or vctx._t(ctx, "world_entry_labels.none")
        citations = "; ".join(f"{e['episode_id']}: {e['experience']}" for e in entry.get("experiences", [])) or vctx._t(ctx, "world_entry_labels.none")
        lines.append(f"{number}. {entry['text']}\n" + vctx._t(ctx, "world_entry_labels.where", anchors=anchors) + "\n" + vctx._t(ctx, "world_entry_labels.episodes", citations=citations))
    return "\n".join(lines)


def render_anchor_vocabulary(places: dict, residents: dict, block_text: dict | None = None) -> str:
    """Render places.toml and a mapping of resident slugs to display names."""
    import venus_context as vctx
    ctx = {"block_text": block_text if block_text is not None else vctx.load_block_text(), "block_text_used": set()}
    place_names = sorted(name for name in places if name != "_reaches" and not name.startswith("_"))
    reaches = places.get("_reaches", {})
    lines = [vctx._t(ctx, "world_entry_labels.places"), *(f"- {name}" for name in place_names), vctx._t(ctx, "world_entry_labels.reaches")]
    lines.extend(f"- {key}: {value}" for key, value in sorted(reaches.items()))
    lines.append(vctx._t(ctx, "world_entry_labels.residents"))
    lines.extend(f"- {key}: {value}" for key, value in sorted(residents.items()))
    lines.append(vctx._t(ctx, "world_entry_labels.unknown"))
    return "\n".join(lines)

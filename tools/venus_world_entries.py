"""Validation, storage and input rendering for the standing world record."""
from __future__ import annotations

import copy
import re


def active_world_entries(entries: list[dict]) -> list[dict]:
    return [entry for entry in entries if entry.get("active", True)]


def validate_world_entries_reply(reply: dict, world_entries: list[dict], places, reaches, residents,
                                 authorized_episode_ids, check_story_dates) -> list[str]:
    """Validate operations against the original active list and caller-supplied vocabularies."""
    errors = []
    ops = reply.get("world_entries") if isinstance(reply, dict) else None
    if not isinstance(ops, dict):
        return ["world_entries: expected an operations object"]
    vocab = {"place": set(places), "reach": set(reaches), "resident": set(residents), "unknown": {"unknown"}}
    authorized = set(authorized_episode_ids)
    used = set()
    count = len(active_world_entries(world_entries))
    for operation in ("append", "revise", "fade"):
        items = ops.get(operation)
        if not isinstance(items, list):
            errors.append(f"world_entries.{operation}: expected a list")
            continue
        for pos, item in enumerate(items, 1):
            label = f"world_entries.{operation}[{pos}]"
            if not isinstance(item, dict):
                errors.append(f"{label}: expected an object")
                continue
            indices = item.get("replace") if operation == "revise" else [item.get("index")] if operation == "fade" else []
            if not isinstance(indices, list) or (operation == "revise" and not indices):
                errors.append(f"{label}: replace must be a nonempty list")
                indices = []
            for index in indices:
                if type(index) is not int or not 1 <= index <= count:
                    errors.append(f"{label}: invalid original active index {index!r}")
                elif index in used:
                    errors.append(f"{label}: original active index {index} used more than once")
                else:
                    used.add(index)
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
                        errors.append(f"{label}: unauthorized episode {eid!r}")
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

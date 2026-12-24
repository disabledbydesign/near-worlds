"""Observe persistent soft-cap pressure without changing or truncating content.

Counts use *active observations*: world lists are observed for every processed
episode; a resident's lists are observed only when that resident plays. A
decrease while still above the cap starts a fresh streak. The monitor belongs
in the staged/applied ledger and is not itself a reason to block an episode.
The same streak triggers the G11 escalation consolidation call for resident
sheet lists (tools/venus_consolidation.py), which restarts it after a call.
"""
from __future__ import annotations

import copy
from typing import Any

import venus_cast as vcast


def _items(value: Any) -> list:
    return value if isinstance(value, list) else []


def _dict(value: Any) -> dict:
    return value if isinstance(value, dict) else {}


def track_caps(
    prior_ledger: dict[str, Any],
    next_ledger: dict[str, Any],
    characters: dict[str, dict[str, Any]],
    active_ids: list[str],
    episode_num: int,
    warn_after: int = 3,
    *,
    place_knowledge_cap: int = 15,
) -> tuple[dict[str, Any], list[str]]:
    """Return the new monitor and warning strings; never mutate any input.

    The caller stores the returned monitor under ``next_ledger['cap_monitor']``.
    Each scope is sampled at most once for a given episode. A warning is emitted
    after ``warn_after`` (config ``[continuity] consolidation_after_observations``,
    default three) consecutive over-cap active observations without a decrease;
    this is advisory and never prunes the content.
    """
    prior_monitor = _dict(prior_ledger.get("cap_monitor"))
    next_monitor = _dict(next_ledger.get("cap_monitor"))
    monitor = copy.deepcopy(next_monitor or prior_monitor)
    scopes = monitor.setdefault("scopes", {})
    if not isinstance(scopes, dict):
        scopes = monitor["scopes"] = {}
    scopes.pop("world.arc", None)
    scopes.pop("world.threads_and_traces", None)
    monitor["version"] = 1

    continuity = _dict(next_ledger.get("continuity"))
    resident_cont = _dict(continuity.get("residents"))
    world = _dict(next_ledger.get("world_state"))
    samples: list[tuple[str, int, int]] = [
        ("world.world_entries", sum(1 for entry in _items(world.get("world_entries")) if not isinstance(entry, dict) or entry.get("active", True)), 15),
        ("world.open_mysteries", sum(1 for item in _items(world.get("open_mysteries")) if not isinstance(item, dict) or item.get("active", True) is not False), 12),
        ("world.emerging_themes", sum(1 for item in _items(world.get("emerging_themes")) if not isinstance(item, dict) or item.get("active", True) is not False), 8),
    ]
    for rid in sorted(set(active_ids)):
        ch = _dict(characters.get(rid))
        pers = _dict(ch.get("personality"))
        known = _dict(ch.get("world"))
        samples.extend([
            (f"resident.{rid}.arc", len(_items(_dict(resident_cont.get(rid)).get("arc"))), 15),
            (f"resident.{rid}.world.knowledge", len(_items(known.get("knowledge"))), 25),
            (f"resident.{rid}.personality.emergent_traits", len(_items(pers.get("emergent_traits"))), 15),
        ])
        places = _items(known.get("known_places"))
        samples.append((f"resident.{rid}.known_places", len(places), 15))
        for place in places:
            if not isinstance(place, dict) or not isinstance(place.get("id"), str):
                continue
            key = place["id"]
            samples.append((f"resident.{rid}.known_places.{key}.knowledge", len(_items(place.get("knowledge"))), place_knowledge_cap))
            samples.append((f"resident.{rid}.known_places.{key}.spatial_relationships", len(_items(place.get("spatial_relationships"))), 12))
        if vcast.nature_of(ch)["takes_shapes"]:
            samples.append((f"resident.{rid}.body.form_vocabulary", len(_items(_dict(ch.get("body")).get("form_vocabulary"))), 25))
        for other, relationship in sorted(_dict(ch.get("relationships")).items()):
            samples.append((f"resident.{rid}.relationships.{other}.ways", len(_items(_dict(relationship).get("ways"))), 15))

    warnings: list[str] = []
    for scope, count, cap in samples:
        previous = _dict(scopes.get(scope))
        if previous.get("last_episode") == episode_num:
            entry = previous  # Idempotent when this episode is prepared again.
        else:
            old_count = int(previous.get("count", 0))
            old_over = int(previous.get("episodes_over_cap", 0))
            old_streak = int(previous.get("episodes_without_reduction", 0))
            if count <= cap:
                over, streak = 0, 0
            else:
                over = old_over + 1 if old_count > cap else 1
                streak = old_streak + 1 if old_count > cap and count >= old_count else 1
            entry = {
                "last_episode": episode_num,
                "count": count,
                "soft_cap": cap,
                "episodes_over_cap": over,
                "episodes_without_reduction": streak,
            }
            scopes[scope] = entry
        if int(entry.get("episodes_without_reduction", 0)) >= warn_after:
            warnings.append(
                f"Soft cap: {scope} has {entry['count']} entries (guide {entry['soft_cap']}); "
                f"no reduction across {entry['episodes_without_reduction']} active observations. "
                "Consider whether to weave entries together or revisit the guide."
            )
    return monitor, warnings

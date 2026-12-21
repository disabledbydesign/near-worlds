"""Private Narrator interpretation of resident navigation intentions."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable

PROMPT = Path(__file__).resolve().parent.parent / "prompts" / "roles" / "narrator-navigation.md"


def interpret_opening(caller: Callable, *, resident_id: str, intention: str,
                      resident_map: list[dict], places: dict, current_place: str | None,
                      allow_away: bool = False) -> dict[str, Any]:
    valid_places = [name for name in places if not name.startswith("_")]
    choices: list[Any] = valid_places + (["away"] if allow_away else []) + [None]
    schema = {"type": "object", "properties": {
        "resolved_place": {"type": ["string", "null"], "enum": choices},
        "reason": {"type": "string"},
    }, "required": ["resolved_place", "reason"]}
    data = {"resident": resident_id, "intention": intention, "current_place": current_place,
            "resident_map": resident_map, "world_map": {k: v for k, v in places.items() if not k.startswith("_")},
            "may_be_away": allow_away}
    messages = [{"role": "system", "content": PROMPT.read_text(encoding="utf-8")},
                {"role": "user", "content": json.dumps(data, ensure_ascii=False, indent=1)}]
    response = caller(f"narrator.navigation.opening.{resident_id}", messages, schema)
    result = response.get("parsed")
    if not isinstance(result, dict) or result.get("resolved_place") not in choices or not isinstance(result.get("reason"), str):
        raise RuntimeError(f"Narrator could not interpret {resident_id}'s opening intention")
    if result["resolved_place"] is None:
        if current_place not in valid_places:
            raise RuntimeError(f"Narrator could not determine {resident_id}'s opening place; episode held")
        result = {**result, "resolved_place": current_place}
    return {**result, "intention": intention}


def opening_for_continuation(reply: dict, origin: str | None, destination: str | None) -> dict:
    """Keep the raw gesture of a stayer, or of a resident with no known origin, in the saved Opening only."""
    if (origin is None or origin == destination) and reply.get("parting_gesture") is not None:
        return {**reply, "parting_gesture": None}
    return reply


def neighbours_of(places: dict, place: str | None) -> list[str]:
    """Places listed as `neighbours` of `place` in places.toml."""
    info = places.get(place) if place else None
    return list(info.get("neighbours") or []) if isinstance(info, dict) else []


def in_view(places: dict, watcher_place: str | None, place: str | None) -> bool:
    """Whether `place` is the watcher's own place or one of its neighbours."""
    return bool(watcher_place and place) and (place == watcher_place or place in neighbours_of(places, watcher_place))


def first_step(places: dict, origin: str | None, destination: str | None) -> str | None:
    """The first place after `origin` on a shortest route to `destination` through `neighbours`.

    Breadth-first, in the order neighbours are listed, so the same world always gives the same step.
    None when there is no step to take (unknown places, the same place, or no route).
    """
    if not origin or not destination or origin == destination or origin not in places or destination not in places:
        return None
    first: dict[str, str] = {}
    frontier = [origin]
    seen = {origin}
    while frontier:
        nxt: list[str] = []
        for place in frontier:
            for nb in neighbours_of(places, place):
                if nb in seen or nb.startswith("_") or nb not in places:
                    continue
                seen.add(nb)
                first[nb] = nb if place == origin else first[place]
                if nb == destination:
                    return first[nb]
                nxt.append(nb)
        frontier = nxt
    return None

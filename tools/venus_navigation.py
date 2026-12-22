"""Private Narrator interpretation of resident navigation intentions."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable

import venus_wandering as wandering

PROMPT = Path(__file__).resolve().parent.parent / "prompts" / "roles" / "narrator-navigation.md"

# The two navigation inputs for Wandering at Openings, as Gemini named them (brief 20 §5);
# prompts/roles/narrator-navigation.md refers to them by these names.
WANDERING_HINT_KEY = "wandering_hint"
BODY_AND_HABITAT_KEY = "body_and_habitat"


def navigation_hint(evening_hint: dict | None) -> dict | None:
    """What the private Narrator sees of a hint shown in the opening: the hint and the known place it drifted from."""
    if not evening_hint or not evening_hint.get("hint"):
        return None
    return {"from_place": evening_hint["from_place"], "hint": evening_hint["hint"]}


def interpret_opening(caller: Callable, *, resident_id: str, intention: str,
                      resident_map: list[dict], places: dict, current_place: str | None,
                      allow_away: bool = False, character: dict | None = None,
                      wandering_hint: dict | None = None, drawn_toward: str | None = None) -> dict[str, Any]:
    """Resolve an opening intention. With `character`, a landing in a place the resident does not know
    (a wander past the edge) is checked by code; a landing that fails stays where the resident was,
    with the reason kept in `wander` for the record. There is no retry. A place the resident's
    whereabouts already place it in, or the friend's place a drawn-in resident is drawn toward
    (`drawn_toward`), is an ordinary arrival, not a wander."""
    valid_places = [name for name in places if not name.startswith("_")]
    choices: list[Any] = valid_places + (["away"] if allow_away else []) + [None]
    schema = {"type": "object", "properties": {
        "resolved_place": {"type": ["string", "null"], "enum": choices},
        "reason": {"type": "string"},
    }, "required": ["resolved_place", "reason"]}
    world_map = {k: {key: value for key, value in v.items() if key != wandering.HINTS_KEY} if isinstance(v, dict) else v
                 for k, v in places.items() if not k.startswith("_")}
    data = {"resident": resident_id, "intention": intention, "current_place": current_place,
            "resident_map": resident_map, "world_map": world_map,
            "may_be_away": allow_away,
            WANDERING_HINT_KEY: wandering_hint,
            BODY_AND_HABITAT_KEY: wandering.body_and_habitat(character, places) if character is not None else None}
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
    landed = result["resolved_place"]
    ordinary = {current_place, drawn_toward, "away", *(character or {}).get("whereabouts", {})}
    if character is not None and landed not in ordinary and not wandering.is_known(character, places, landed):
        problems = wandering.check_landing(places, landed, origin=current_place, character=character)
        result = {**result, "wander": {"landed": landed, "held": not problems, "problems": problems}}
        if problems:
            if current_place not in valid_places and allow_away:
                result["resolved_place"] = "away"
            elif current_place not in valid_places:
                raise RuntimeError(f"Narrator's wander landing for {resident_id} did not hold "
                                   f"({'; '.join(problems)}) and there is no known place to stay; episode held")
            else:
                result["resolved_place"] = current_place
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


def route(places: dict, origin: str | None, destination: str | None,
          allowed: Callable[[str], bool] | None = None) -> list[str] | None:
    """The places stepped into, in order, on a shortest route from `origin` to `destination`
    through `neighbours` (brief 24 §3 journeys): `[S1, S2, ..., destination]`.

    Breadth-first, in the order neighbours are listed, like `first_step`, so the same world always
    gives the same route. `allowed(place)` keeps the route to places a body can enter (the origin
    itself is never checked). None when there is no route (unknown places, the same place, or every
    way blocked).
    """
    if not origin or not destination or origin == destination or origin not in places or destination not in places:
        return None
    came_from: dict[str, str] = {}
    frontier = [origin]
    seen = {origin}
    while frontier:
        nxt: list[str] = []
        for place in frontier:
            for nb in neighbours_of(places, place):
                if nb in seen or nb.startswith("_") or nb not in places or (allowed is not None and not allowed(nb)):
                    continue
                seen.add(nb)
                came_from[nb] = place
                if nb == destination:
                    steps = [nb]
                    while came_from[steps[-1]] != origin:
                        steps.append(came_from[steps[-1]])
                    return steps[::-1]
                nxt.append(nb)
        frontier = nxt
    return None

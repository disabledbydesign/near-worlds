"""Journeys during a night (Pilot 7, brief 24 §3; the Human's decision 3).

After the Opening a resident moves one place per round. A round's `move_to` that names a neighbour of
where the resident is becomes a one-step move; one that names a known place farther away starts a
journey along the shortest route the resident's body can take, and the resident passes through each
place on the way, choosing each round (`journey_choice`) to keep going, linger, or turn aside.

This module holds the code-side logic only (matching a `move_to` to a place, planning the round's
step, keeping the journey record). Every model-facing word lives in prompts/block-text.toml
(`[round] on_the_way*`, `[journey]`) and the role prompts; venus_narrator.py wires it into the night.

A journey, kept on `resident_state[res_id]["journey"]` between rounds and saved in the episode record:

    {"destination": D,                # canonical final place
     "destination_label": label(D),   # the resident's own name for D
     "origin": A,                     # canonical place where they set out
     "route": [S_next, ..., D],       # canonical places still to step into; route[0] is the next step
     "started_round": n,
     "steps_taken": [S1, ...]}        # canonical places stepped into so far
"""
from __future__ import annotations

import re
from typing import Any

import venus_navigation as navigation
import venus_wandering as wandering

JOURNEY_KEY = "journey"
CHOICE_KEY = "journey_choice"
CHOICES = ("continue", "linger", "turn_aside")

# An action roll that did not work holds a resident back from this round's step (dice ladder in
# rules/dice.toml: anything below "works", and a natural 1).
BLOCKING_ROLL_OUTCOMES = frozenset(("partway, or at a price", "goes differently", "critical failure"))


def _world(places: dict) -> dict[str, dict]:
    return {k: v for k, v in places.items() if not k.startswith("_") and isinstance(v, dict)}


def body_allows(character: dict, places: dict):
    """A test for places the resident's body can enter: its reachable zones (`venus_wandering`).
    A resident whose sheet says nothing about where it lives is not limited."""
    zones = wandering.body_zones(character, places)
    if not zones:
        return lambda place: place in _world(places)
    horizon = wandering.reachable_zones(zones)
    return lambda place: wandering.place_zone(places, place) in horizon


def known_labels(character: dict, places: dict) -> dict[str, str]:
    """{canonical place: the resident's own name for it} for the places it knows."""
    return wandering.known_canonical(character, places)


def label_for(character: dict, places: dict, place: str | None) -> str | None:
    """The resident's own name for a canonical place, or None when it does not know it."""
    return known_labels(character, places).get(place or "")


def _names(character: dict, places: dict) -> list[tuple[str, str]]:
    """(name as written, canonical place) for every canonical name on the map and every label the
    resident gives a place it knows."""
    names = [(name, name) for name in _world(places)]
    names += [(label, canonical) for canonical, label in known_labels(character, places).items() if label]
    return names


def match_place(text: Any, character: dict, places: dict) -> str | None:
    """The one canonical place a resident's own words name, or None.

    Case-insensitive. Words that are exactly a place name (canonical, or the resident's own label)
    match it; otherwise a phrase that contains exactly one place's name (for example "the far end of
    the dock") matches that place. Two or more different places named, or none, gives None.
    """
    if not isinstance(text, str) or not text.strip():
        return None
    folded = " ".join(text.casefold().split()).strip(" .,;:!?\"'")
    names = [(" ".join(n.casefold().split()), c) for n, c in _names(character, places) if n.strip()]
    exact = {c for n, c in names if n == folded}
    if len(exact) == 1:
        return exact.pop()
    spans: list[tuple[int, int, str]] = []
    for name, canonical in names:
        for m in re.finditer(r"(?<!\w)" + re.escape(name) + r"(?!\w)", folded):
            spans.append((m.start(), m.end(), canonical))
    # A name found inside a longer name's match (a label inside a place name) does not count twice.
    kept = {c for s, e, c in spans
            if not any((s2 <= s and e <= e2) and (e2 - s2) > (e - s) for s2, e2, _ in spans)}
    return kept.pop() if len(kept) == 1 else None


def plan_toward(place: str, *, character: dict, places: dict, current_place: str | None) -> dict[str, Any]:
    """The round's movement toward a canonical place.

    kind: `stay` (already there), `step` (a neighbour within the body: `step_target` is that place),
    `journey` (a known place farther away: `route` and its first step), `impasse` (no route the body
    can take), or `unmatched` (a place the resident does not know that is not next to it).
    """
    world = _world(places)
    if current_place not in world or place not in world:
        return {"kind": "unmatched", "named": place}
    if place == current_place:
        return {"kind": "stay", "named": place}
    allowed = body_allows(character, places)
    neighbour = place in navigation.neighbours_of(places, current_place)
    if neighbour and allowed(place):
        return {"kind": "step", "destination": place, "step_target": place}
    if not neighbour and place not in known_labels(character, places):
        return {"kind": "unmatched", "named": place}
    steps = navigation.route(places, current_place, place, allowed)
    if not steps:
        return {"kind": "impasse", "destination": place,
                "reason": f"no route from {current_place} to {place} within a {wandering.body_kind(wandering.body_zones(character, places)) or 'unlimited'} body"}
    return {"kind": "journey", "destination": place, "step_target": steps[0], "route": steps}


def plan_move(move_to: Any, *, character: dict, places: dict, current_place: str | None) -> dict[str, Any]:
    """The round's movement for a resident's `move_to` words (no journey under way)."""
    if not isinstance(move_to, str) or not move_to.strip():
        return {"kind": "stay"}
    place = match_place(move_to, character, places)
    if place is None:
        return {"kind": "unmatched", "named": None}
    return plan_toward(place, character=character, places=places, current_place=current_place)


def new_journey(plan: dict, *, character: dict, places: dict, current_place: str, round_num: int) -> dict[str, Any]:
    """The journey record for a `journey` plan, before its first step is taken."""
    destination = plan["destination"]
    return {
        "destination": destination,
        "destination_label": label_for(character, places, destination) or destination,
        "origin": current_place,
        "route": list(plan["route"]),
        "started_round": round_num,
        "steps_taken": [],
    }


def continue_plan(journey: dict, *, character: dict, places: dict, current_place: str) -> dict[str, Any]:
    """This round's step for a resident keeping on along its journey. The route's next step is taken
    when it is next to where the resident is; otherwise the route is found again from here."""
    route = journey.get("route") or []
    if route and route[0] in navigation.neighbours_of(places, current_place):
        return {"kind": "journey_step", "destination": journey["destination"], "step_target": route[0]}
    steps = navigation.route(places, current_place, journey["destination"], body_allows(character, places))
    if not steps:
        return {"kind": "impasse", "destination": journey["destination"],
                "reason": f"the journey's route from {current_place} toward {journey['destination']} cannot continue"}
    journey["route"] = steps
    return {"kind": "journey_step", "destination": journey["destination"], "step_target": steps[0], "rerouted": True}


def advance(journey: dict | None, new_place: str) -> tuple[dict | None, str]:
    """Update a journey after the round. Returns (journey or None, what happened): `arrived` (the
    destination reached, journey cleared), `stepped` (one place farther along), or `held` (still at
    the place before the next step, which stays at the front of the route)."""
    if not journey:
        return None, "none"
    route = journey.get("route") or []
    if new_place == journey["destination"]:
        journey["steps_taken"] = [*journey.get("steps_taken", []), new_place]
        journey["route"] = []
        return None, "arrived"
    if route and new_place == route[0]:
        journey["route"] = route[1:]
        journey["steps_taken"] = [*journey.get("steps_taken", []), new_place]
        return journey, "stepped"
    return journey, "held"


def round_view(journey: dict, *, character: dict, places: dict) -> dict[str, Any]:
    """What the traveller's round prompt needs: its own name for the destination, and its own name
    for the next step only when it knows that place and it is not the destination (else None, so
    `[round] on_the_way_next` is used and no canonical name leaks)."""
    route = journey.get("route") or []
    next_step = route[0] if route else journey["destination"]
    next_label = None if next_step == journey["destination"] else label_for(character, places, next_step)
    return {"destination_label": journey["destination_label"], "next_step_label": next_label}

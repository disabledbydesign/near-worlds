"""Something from elsewhere (brief 39): at the start of a round, a resident who is alone may catch one
thing from beyond the place it is in, and is free to follow it, misread it or leave it.

Code and dice only. First whether anything comes: a chance set for each round. Most evenings alone
bring something, because a resident who is absorbed mostly stays (one of eight followed in the first live
trial). Then a friend or a place, so that neither meeting nor exploring takes over. Closeness raises a
friend's weight and distance lowers it. A friend in a neighbouring place comes as a faint, unnamed sign
(`[faint_signs]` in characters/_shared.toml), one farther off as a wish to look for them, and a
place as one of its `wandering_hints` (places.toml).

It has its own random stream, like the opening's wandering hint, so the night's other dice come out
exactly as they would without it.
"""
from __future__ import annotations

import random
from typing import Any

import config
import venus_journeys as journeys
import venus_navigation as navigation
import venus_wandering as wandering

SIGNS_KEY = "faint_signs"  # table in characters/_shared.toml: resident -> list. Sheets are rewritten nightly; this file is not
SIGN, WISH, PLACE = "sign", "wish", "place"


def _texts(values: Any, used: set[str]) -> list[str]:
    return [v.strip() for v in values or [] if isinstance(v, str) and v.strip() and v.strip() not in used]


def friend_options(resident_id: str, here: str, *, characters: dict, signs: dict, places: dict, others: list[dict],
                   used: set[str], cfg: dict) -> list[dict[str, Any]]:
    """Each other resident on the map tonight whose sign, or absence, could reach this one."""
    character = characters[resident_id]
    allowed = journeys.body_allows(character, places)
    options = []
    for other in others:
        who, there = other["resident"], other["place"]
        if there == here:
            continue
        closeness = int(((character.get("relationships") or {}).get(who) or {}).get("closeness", 0))
        weight = cfg["friend_weight_by_closeness"][max(0, min(closeness, 3))]
        if there in navigation.neighbours_of(places, here):
            # A sign can cross to a body that could not make the way itself.
            for sign in _texts(signs.get(who), used):
                options.append({"kind": SIGN, "who": who, "from_place": there, "text": sign, "closeness": closeness,
                                "steps": 1, "group": who, "weight": weight})
        elif closeness >= 1 and f"{WISH}:{who}" not in used:
            steps = navigation.route(places, here, there, allowed)
            if steps:
                options.append({"kind": WISH, "who": who, "from_place": None, "text": None, "closeness": closeness,
                                "steps": len(steps), "group": who, "weight": weight * cfg["distance_factor"] ** (len(steps) - 1)})
    return options


def place_options(resident_id: str, here: str, *, characters: dict, places: dict, used: set[str], cfg: dict) -> list[dict[str, Any]]:
    """The hints of the neighbouring places this body could go to."""
    allowed = journeys.body_allows(characters[resident_id], places)
    return [{"kind": PLACE, "who": None, "from_place": nb, "text": hint, "group": nb, "weight": 1.0}
            for nb in navigation.neighbours_of(places, here) if allowed(nb)
            for hint in _texts(places[nb].get(wandering.HINTS_KEY), used)]


def roll(resident_id: str, here: str, *, characters: dict, signs: dict, places: dict, others: list[dict],
         used: set[str], seed: Any, episode: int, round_num: int, cfg: dict | None = None) -> dict[str, Any] | None:
    """The round's record, with `came` and (when something came) its kind, text and source; None when nothing could."""
    cfg = cfg or config.elsewhere_settings()
    friends = friend_options(resident_id, here, characters=characters, signs=signs, places=places, others=others, used=used, cfg=cfg)
    spots = place_options(resident_id, here, characters=characters, places=places, used=used, cfg=cfg)
    rng = random.Random(f"from elsewhere:{seed}:{episode}:{round_num}:{resident_id}")
    by_round = cfg["chance_by_round"]
    chance = by_round[round_num - 1] if round_num <= len(by_round) else 0.0
    # One weight a friend, however many signs it has; one for all the places together.
    groups = {f"{WISH if o['kind'] == WISH else SIGN}:{o['group']}": o["weight"] for o in friends}
    if spots:
        groups[PLACE] = cfg["place_weight"]
    groups = {k: v for k, v in groups.items() if v > 0}
    if not groups:
        return None
    record: dict[str, Any] = {"round": round_num, "place": here, "chance": round(chance, 3),
                              "weights": {k: round(v, 3) for k, v in groups.items()}, "came": rng.random() < chance}
    if not record["came"]:
        return record
    pick = rng.choices(list(groups), weights=list(groups.values()))[0]
    if pick == PLACE:
        nb = rng.choice(sorted({o["from_place"] for o in spots}))
        chosen = rng.choice([o for o in spots if o["from_place"] == nb])
    else:
        chosen = rng.choice([o for o in friends if o["group"] == pick.split(":", 1)[1]])
    return {**record, **{k: chosen[k] for k in ("kind", "who", "from_place", "text")}}


def mark_used(used: set[str], record: dict) -> None:
    """Nothing comes twice in a night."""
    used.add(f"{WISH}:{record['who']}" if record["kind"] == WISH else record["text"])


def for_navigation(record: dict | None, here: str | None) -> dict | None:
    """What the private Narrator sees when the resident sets out after a sign or a place's hint. A wish
    names a friend, and the call already has where everyone is."""
    if not record or not record.get("came") or not record.get("text"):
        return None
    return {"from_place": here, "hint": record["text"], "comes_from": record["from_place"]}

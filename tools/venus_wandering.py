"""Wandering at Openings (Pilot 7 A6): a resident's body horizon, rolled unnamed hints, landing checks.

Option A: a resident may give a wandering direction in `where_i_go`. Since brief 24 the places it
could land in are listed by code first (`venus_navigation.reachable_places`: next to where it started
or to a place it knows, and within its body), the Narrator names those that fit, and dice pick one.
`check_landing` states the same rule for a single landing.

Option B: now and then a resident is shown one unnamed hint (`wandering_hints` in places.toml) from a
neighbouring place it does not know, kept to its natural horizon. The hint has its own random stream,
so the night's other dice come out exactly as they would without it.

A place's body zone comes from its `reaches` in places.toml (see `[wandering]` in config.toml), and a
resident's horizon from the zones of the places it knows or is placed in (`known_places`, `whereabouts`).
A dry place with lake water to swim into (`swim_in = true`: under the Dock, the Grotto's pool) is open water to a body
that lives only in water, and stays dry ground to every other.
"""
from __future__ import annotations

import random
import tomllib
from pathlib import Path
from typing import Any

import config
import venus_resident_map as resident_map

PROMPTS = Path(__file__).resolve().parent.parent / "prompts"

DRY, OPEN_WATER, UNDERWATER = "dry", "open_water", "underwater"
ALL_ZONES = frozenset((DRY, OPEN_WATER, UNDERWATER))

# Body kinds, keyed to their model-facing labels in prompts/block-text.toml [navigation].
DRY_FOOTED, AMPHIBIOUS, AQUATIC_ONLY, DEEP_WATER = "dry_footed", "amphibious", "aquatic_only", "deep_water"

HINTS_KEY = "wandering_hints"  # per-place list in places.toml


def settings() -> dict:
    return config.wandering_settings()


def _places(places: dict) -> dict[str, dict]:
    return {k: v for k, v in places.items() if not k.startswith("_") and isinstance(v, dict)}


def place_zone(places: dict, place: str | None, cfg: dict | None = None) -> str | None:
    """`underwater`, `open_water` or `dry`, read from the place's reaches; None for a place not on the map."""
    cfg = cfg or settings()
    info = _places(places).get(place or "")
    if info is None:
        return None
    reaches = {r.get("id"): r.get("quality") for r in info.get("reaches") or [] if isinstance(r, dict)}
    if reaches.get(cfg["underwater_reach"]) == "direct":
        return UNDERWATER
    if reaches.get(cfg["open_water_reach"]) == "direct" and cfg["underwater_reach"] in reaches:
        return OPEN_WATER
    return DRY


def known_canonical(character: dict, places: dict) -> dict[str, str]:
    """{canonical place: the resident's own name for it} for each known place that is on the map."""
    out: dict[str, str] = {}
    for label, canonical in resident_map.labelled_places(character, set(_places(places))):
        if canonical and canonical not in out:
            out[canonical] = label
    return out


def body_zones(character: dict, places: dict, cfg: dict | None = None) -> set[str]:
    """Zones of the places the resident knows or is placed in by its whereabouts."""
    cfg = cfg or settings()
    homes = set(known_canonical(character, places)) | {
        p for p in (character.get("whereabouts") or {}) if p in _places(places)}
    # A place that is both says nothing of the body, unless it is all there is to go by: a swimmer that has been
    # under the Dock has not learned to walk.
    either = {p for p in homes if _places(places)[p].get("swim_in")}
    return {z for z in (place_zone(places, p, cfg) for p in (homes - either or homes)) if z}


def zone_for(places: dict, place: str | None, zones: set[str], cfg: dict | None = None) -> str | None:
    """The place's zone as this body meets it: `swim_in` water is open water to one that lives at the top of the lake and never on land."""
    if DRY not in zones and OPEN_WATER in zones and (_places(places).get(place or "") or {}).get("swim_in"):
        return OPEN_WATER
    return place_zone(places, place, cfg)


def body_kind(zones: set[str]) -> str | None:
    if not zones:
        return None
    if DRY in zones:
        return AMPHIBIOUS if UNDERWATER in zones else DRY_FOOTED
    return DEEP_WATER if zones == {UNDERWATER} else AQUATIC_ONLY


def reachable_zones(zones: set[str]) -> frozenset[str]:
    """An amphibious body reaches every zone; any other only the zones it already lives in."""
    return ALL_ZONES if body_kind(zones) == AMPHIBIOUS else frozenset(zones)


def body_and_habitat(character: dict, places: dict, cfg: dict | None = None,
                     block_text: dict | None = None) -> str | None:
    """The resident's body label for the navigation call, or None when the data says nothing."""
    kind = body_kind(body_zones(character, places, cfg))
    if kind is None:
        return None
    labels = (block_text or tomllib.loads((PROMPTS / "block-text.toml").read_text(encoding="utf-8")))["navigation"]
    return labels["body_" + kind]


def check_landing(places: dict, landed: str | None, *, origin: str | None, character: dict,
                  cfg: dict | None = None) -> list[str]:
    """Problems with landing in a place the resident does not know (empty list: the landing holds)."""
    cfg = cfg or settings()
    world = _places(places)
    if landed not in world:
        return [f"{landed!r} is not a place on the map"]
    problems = []
    known = known_canonical(character, places)
    edges = ({origin} if origin in world else set()) | set(known)
    if not any(landed in (world[e].get("neighbours") or []) for e in edges):
        problems.append(f"{landed} is next to neither the starting place nor any place the resident knows")
    zones = body_zones(character, places, cfg)
    zone = zone_for(places, landed, zones, cfg)
    if zones and zone not in reachable_zones(zones):
        problems.append(f"{landed} is {zone}, beyond a {body_kind(zones)} body")
    return problems


def is_known(character: dict, places: dict, place: str | None) -> bool:
    return place in known_canonical(character, places)


def hint_candidates(character: dict, places: dict, cfg: dict | None = None) -> list[tuple[str, str]]:
    """(known place, unknown neighbour) pairs whose neighbour has hints and lies within the body's horizon."""
    cfg = cfg or settings()
    world = _places(places)
    known = known_canonical(character, places)
    zones = body_zones(character, places, cfg)
    horizon = reachable_zones(zones)
    pairs = []
    for home in known:
        for nb in world[home].get("neighbours") or []:
            if nb in known or nb not in world or (nb, home) in pairs:
                continue
            hints = [h for h in world[nb].get(HINTS_KEY) or [] if isinstance(h, str) and h.strip()]
            if hints and zone_for(places, nb, zones, cfg) in horizon:
                pairs.append((home, nb))
    return pairs


def roll_hint(character: dict, places: dict, *, seed: Any, episode: int, resident_id: str,
              cfg: dict | None = None) -> dict | None:
    """The night's roll: None when no neighbour is eligible, else a record with `shown` and the hint.

    Its own generator, seeded from the night's seed, so the main dice are never drawn from.
    """
    cfg = cfg or settings()
    pairs = hint_candidates(character, places, cfg)
    if not pairs:
        return None
    rng = random.Random(f"wandering hint:{seed}:{episode}:{resident_id}")
    chance = float(cfg["hint_chance"])
    shown = rng.random() < chance
    record: dict[str, Any] = {"chance": chance, "eligible": sorted({nb for _, nb in pairs}), "shown": shown}
    if not shown:
        return record
    place = rng.choice(record["eligible"])
    home = rng.choice([h for h, nb in pairs if nb == place])
    hints = [h.strip() for h in _places(places)[place][HINTS_KEY] if isinstance(h, str) and h.strip()]
    return {**record, "place": place, "from_place": home,
            "from_label": known_canonical(character, places)[home], "hint": rng.choice(hints)}

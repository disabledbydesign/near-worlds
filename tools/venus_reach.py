"""Validate structured place reaches and expand world-entry anchors."""
from __future__ import annotations

import re
import tomllib
from pathlib import Path

QUALITIES = frozenset({"direct", "through_window", "in_gaps", "distant", "looking_down", "from_below", "refracted"})
EDGE_ONLY_QUALITIES = frozenset({"from_below", "refracted", "carried"})
# Scents and sounds that travel: away from the place a happening lives in, only its edge arrives, so one
# happening does not fill every woodland place alike. What is seen (sky, lake light) still carries whole.
CARRYING_REACHES = frozenset({"woodland_air", "freshwater"})


def _sensing_sources(entries: list[dict], places: dict, home: str | None = None) -> dict:
    """Choose the compact source and vantage for each place, in stable order. `home` is where the happening lives."""
    reaches = places.get("_reaches", {})
    sources = {}
    explicit = {}
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        origin = entry.get("from", "")
        if not isinstance(origin, str):
            continue
        if origin in reaches:
            for place, info in places.items():
                if place.startswith("_"):
                    continue
                for reach in info.get("reaches", []):
                    if reach["id"] != origin:
                        continue
                    quality = reach["quality"]
                    if origin in CARRYING_REACHES and home in places and place != home:
                        quality = "carried"
                    if quality == "direct" or sources.get(place, (None, None))[1] != "direct":
                        sources[place] = (entry, quality)
        elif origin in places and not origin.startswith("_"):
            explicit[origin] = (entry, "direct")
    return {**sources, **explicit}


def expand_sensing(entries: list[dict], places: dict, *,
                   vantage: dict[str, str] | None = None, home: str | None = None) -> list[dict]:
    """Resolve compact sensing to one concrete cue per place."""
    expanded = []
    for place, (entry, quality) in _sensing_sources(entries, places, home).items():
        edge = entry.get("edge", "")
        what = edge if quality in EDGE_ONLY_QUALITIES else entry.get("what", "")
        if quality != "direct" and vantage and quality in vantage:
            what = vantage[quality].format(what=what, edge=edge)
        expanded.append({"from": place, "what": what, "edge": edge})
    return expanded


def edge_only_places(entries: list[dict], places: dict, home: str | None = None) -> set[str]:
    return {place for place, (_, quality) in _sensing_sources(entries, places, home).items()
            if quality in EDGE_ONLY_QUALITIES}


def topside_sensing(entries: list[dict], places: dict, deep_place: str) -> dict[str, str]:
    """Full reach cues to replace with their edges on the deep side."""
    edge_reaches = {reach["id"] for reach in places.get(deep_place, {}).get("reaches", [])
                    if reach["quality"] in EDGE_ONLY_QUALITIES}
    explicit = {entry.get("what") for entry in entries if isinstance(entry, dict) and entry.get("from") == deep_place}
    return {entry["what"].strip(): entry.get("edge", "") for entry in entries
            if isinstance(entry, dict) and isinstance(entry.get("from"), str) and entry["from"] in edge_reaches
            and (entry.get("what") or "").strip() and entry["what"] not in explicit
            and entry["what"] != entry.get("edge")}


def withhold_topside(value, cues: dict[str, str]):
    """Replace copied full cues with the supplied edges in a deep-only view."""
    if not cues:
        return value
    patterns = [
        (re.compile(r"(?<!\w)" + r"\s+".join(re.escape(word) for word in what.split()) + r"(?!\w)",
                    re.IGNORECASE), cues[what])
        for what in sorted(cues, key=len, reverse=True)
    ]

    def replace(item):
        if isinstance(item, str):
            for pattern, edge in patterns:
                item = pattern.sub(lambda _: edge, item)
        elif isinstance(item, dict):
            item = {key: replace(part) for key, part in item.items()}
        elif isinstance(item, list):
            item = [replace(part) for part in item]
        return item

    return replace(value)


def load_reaches(worldbuilding: Path) -> dict:
    data = tomllib.loads((Path(worldbuilding) / "places.toml").read_text(encoding="utf-8"))
    validate_reaches(data)
    return data


def validate_reaches(data: dict) -> None:
    reaches = data.get("_reaches")
    if not isinstance(reaches, dict):
        raise ValueError("places.toml must contain a _reaches table")
    for place, info in data.items():
        if place.startswith("_"):
            continue
        if not isinstance(info, dict) or not isinstance(info.get("reaches"), list):
            raise ValueError(f"Place {place!r} must have a reaches list")
        for reach in info["reaches"]:
            if not isinstance(reach, dict) or reach.get("id") not in reaches:
                raise ValueError(f"Place {place!r} has an unknown reach id: {reach!r}")
            if reach.get("quality") not in QUALITIES:
                raise ValueError(f"Place {place!r} has an unknown reach quality: {reach.get('quality')!r}")


def expand_anchors(anchors: list[dict], places: dict, resident_places: dict[str, str]) -> tuple[list[dict], list[dict]]:
    """Return place matches (with reach quality where applicable), and unresolved anchors."""
    validate_reaches(places)
    matches, unresolved = [], []
    for anchor in anchors:
        kind, ident = anchor.get("type"), anchor.get("id")
        if kind == "place" and ident in places and not ident.startswith("_"):
            matches.append({"place": ident})
        elif kind == "reach" and ident in places["_reaches"]:
            for name, info in places.items():
                if not name.startswith("_"):
                    matches.extend({"place": name, "reach": ident, "quality": reach["quality"]}
                                   for reach in info["reaches"] if reach["id"] == ident)
        elif kind == "resident" and resident_places.get(ident) in places and not resident_places[ident].startswith("_"):
            matches.append({"place": resident_places[ident], "resident": ident})
        else:
            unresolved.append(dict(anchor))
    return matches, unresolved

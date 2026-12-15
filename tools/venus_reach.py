"""Validate structured place reaches and expand world-entry anchors."""
from __future__ import annotations

import tomllib
from pathlib import Path

QUALITIES = frozenset({"direct", "through_window", "in_gaps", "distant", "looking_down", "from_below", "refracted"})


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

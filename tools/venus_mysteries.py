"""A vision from Venus, for a creature whose sheet has [mysteries] (June, 2026-12-25).

A roll at each of its turns decides whether Venus reaches it (venus_dice.py venus_reaches), once a night at most. What comes is the
first of these that exists: one happening as two or three others met it, in their own words; a mystery still open from another night, where something went against how one
thing ordinarily leads to another; or something it has always known. The first crosses the wall between residents' private
readings on purpose, here and nowhere else, and nobody is named by code. No model is called from here.
"""
from __future__ import annotations

import re
from typing import Any

from venus_voice import _rest

OTHERS, MOMENT, KNOWN = ("others", "a_moment", "what_is_known")   # where a vision came from
MOST_BODIES = 3
# When a gesture comes across this well, all it said of its vision goes with it, not only the piece it picked out. About half
# of the times it is understood (June, 2026-12-25; rules/dice.toml [attempt.bands]).
WHOLE_ON = ("works, with something extra", "critical success")


def whole(vision: Any, names: list[str]) -> str | None:
    """All a creature said of its vision, or None if it said nothing or named somebody: nobody is ever told whose eyes these were."""
    told = " ".join(((vision or {}).get("told") or "").split())
    someone = [re.escape(re.sub(r"^the ", "", n, flags=re.I)) for n in names if n]
    return None if not told or (someone and re.search(rf"\b(?:{'|'.join(someone)})\b", told, re.I)) else told


def against_the_ordinary(rows: Any) -> list[dict[str, Any]]:
    """The moments that say both what would ordinarily follow and what came instead."""
    return [r for r in rows or [] if isinstance(r, dict) and r.get("active") is not False
            and all(isinstance(r.get(k), str) and r[k].strip() for k in ("ordinarily", "instead"))]


def met_by_others(who: str, records: list[dict]) -> dict[str, dict[str, str]]:
    """What each other creature last took a happening for, for every happening at least two of them met."""
    met: dict[str, dict[str, str]] = {}
    for r in records:
        if r.get("reading") and r.get("happening_id") and r.get("perspective") != who:
            met.setdefault(r["happening_id"], {})[r["perspective"]] = " ".join(r["reading"].split())
    return {h: by for h, by in met.items() if len(by) > 1}


def _in_other_bodies(template: str, readings: list[str]) -> str:
    """Each reading on the next line that has room for one. A line left without one goes."""
    left, out = iter(readings), []
    for line in template.strip().splitlines():
        if "{reading}" in line:
            if (reading := next(left, None)) is None:
                continue
            line = line.replace("{reading}", reading)
        out.append(line)
    return "\n".join(out)


def vision(dice: Any, who: str, has: dict, *, tonight: list[dict], night_before: list[dict], left_open: list,
           used: dict[str, list[str]]) -> dict[str, str]:
    """What Venus shows it, and where that came from. There is always something: the last source is its own sheet."""
    if met := met_by_others(who, tonight) or met_by_others(who, night_before):
        most = max(map(len, met.values()))
        chosen = met[dice._pick("which happening the vision holds", who, {h: 1 for h, by in met.items() if len(by) == most})]
        readings = dice.rng.sample(list(chosen.values()), min(MOST_BODIES, len(chosen)))
        return {"from": OTHERS, "text": _in_other_bodies(has["vision_of_others"], readings)}
    if rows := against_the_ordinary(left_open):
        row = dice.rng.choice(rows)
        text = has["vision_of_a_moment"].strip()
        for key in ("ordinarily", "instead"):
            text = text.replace("{%s}" % key, row[key].strip())
        return {"from": MOMENT, "text": text}
    return {"from": KNOWN, "text": has["vision_of_what_is_known"].strip().replace("{known}", _rest(dice, "mystery_known", who, has["knows"], used))}

"""Which of this world's mysteries goes out when a creature that knows them means to share one (June, 2026-12-25).

Its sheet keeps the ones it has always known (`[mysteries] knows`). Besides those there are the questions the Chronicler has
left open at a place that touches the water. A question left open on dry land stays unknown to it. No model is called from
here, and no creature is named: tools/venus_narrator.py asks the Narrator how a question from above would reach the deep.
"""
from __future__ import annotations

from typing import Any

from venus_carry import _mystery_place, _named_places
from venus_voice import _rest

AT_THE_SURFACE = ("direct", "from_below")


def touches_the_water(info: dict) -> bool:
    return any(r["id"] == "deep_water" or r["id"] == "lake_surface" and r["quality"] in AT_THE_SURFACE for r in info.get("reaches") or [])


def left_open_in_the_water(ledger: dict, places: dict) -> list[dict[str, str]]:
    """The open questions whose one named place touches the water, each with what was met there."""
    names, out = [p for p in places if not p.startswith("_")], []
    for item in (ledger.get("world_state") or {}).get("open_mysteries") or []:
        item = item if isinstance(item, dict) else {"text": item}
        question = item.get("question") or item.get("text")
        if not question or item.get("active") is False:
            continue
        met = "\n".join(e.get("experience") or "" for e in item.get("experiences") or []).strip()
        place, _ = _mystery_place(question, met, names)
        if place and touches_the_water(places[place]):
            out.append({"question": question, "met": met})
    return out


def names_something_above(text: str, places: dict, creatures: list[str]) -> bool:
    """Whether a retelling for the deep still names a place it cannot know, or a creature. The deep and the surface over it are known."""
    def known(info: dict) -> bool:
        reaches = {r["id"]: r["quality"] for r in info.get("reaches") or []}
        return "deep_water" in reaches and reaches.get("lake_surface") in AT_THE_SURFACE
    return bool(_named_places(text, [*(p for p, info in places.items() if not p.startswith("_") and not known(info)), *creatures]))


def one_to_share(dice: Any, who: str, known: list[str], open_ones: list[dict[str, str]], used: dict[str, list[str]]) -> tuple[str, dict | None]:
    """One it has always known, and, half the time when there is one, a question left open in the water to share in its place.
    Dice choose, because a creature shown several took the last it read, word for word. Both kinds rest once used."""
    line = _rest(dice, "mystery_known", who, known, used)
    if not open_ones or dice._pick("which mystery", who, {"known": 1, "left open": 1}) == "known":
        return line, None
    question = _rest(dice, "mystery_open", who, [x["question"] for x in open_ones], used)
    return line, next(x for x in open_ones if x["question"] == question)

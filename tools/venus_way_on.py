"""The Narrator finds the way on (brief 33): when something a resident sent leaves the night unsettled,
one private Narrator call reviews the material and chooses among what the story can do, before any small
lakeside slip (`venus_slips`). The slip is one of its choices, and the last resort when it answers with
nothing usable. Every consultation is kept in episode.json (`ways_on`), for reading back later.

Words: prompts/roles/narrator-way-on.md and `[way_on]` in prompts/block-text.toml.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any, Callable

import venus_navigation as navigation
import venus_wandering as wandering

PROMPT = Path(__file__).resolve().parent.parent / "prompts" / "roles" / "narrator-way-on.md"
SETTING_OUT, ROUND_MOVE, STEP_NOT_TAKEN = "setting_out", "round_move", "step_not_taken"
GO, STAY, SLIP = "go", "stay", "slip"


def schema(places: list[str], may_stay: bool) -> dict:
    choices = [*([GO] if places else []), *([STAY] if may_stay else []), SLIP]
    return {
        "type": "object",
        "properties": {
            "what_i_make_of_it": {"type": "string"},
            "way_on": {"type": "string", "enum": choices},
            "place": {"enum": [*places, None]},
            "as_they_live_it": {"type": ["string", "null"]},
        },
        "required": ["what_i_make_of_it", "way_on", "place", "as_they_live_it"],
        "additionalProperties": False,
    }


def others_seen(current_place: str | None, others: list[dict]) -> list[dict]:
    """`others_tonight`, without the real whereabouts of anyone this resident has lost sight of: this call
    names one place, with no dice, so it is not told where a search would succeed."""
    return [row if row["beside_them"] or row["last_seen_place"] else {**row, "actual_place": None}
            for row in navigation.others_tonight(current_place, others)]


def find(caller: Callable, *, moment: str, unsettled: str, resident_id: str, resident_name: str, character: dict,
         places: dict, current_place: str | None, their_words: dict, earlier_tries: list, candidates: list[dict],
         others: list[dict], round_num: int, user_intro: str) -> dict[str, Any]:
    """Ask for the way on. Returns {"way_on", "place", "as_they_live_it", ...}; `way_on` is SLIP whenever the
    reply cannot be used, with `unusable` saying so."""
    names = [c["place"] for c in candidates if c["place"] != current_place]  # staying is its own choice
    may_stay = current_place is not None
    record = {"resident": resident_id, "round": round_num, "moment": moment, "what_went_unsettled": unsettled,
              "their_words": their_words, "earlier_tries": copy.deepcopy(earlier_tries), "from_place": current_place,
              "offered": names, "reply": None, "way_on": SLIP, "place": None, "as_they_live_it": None}
    if not names and not may_stay:
        return {**record, "unusable": "nothing to choose between"}
    payload = {
        "resident": resident_id, "resident_name": resident_name,
        navigation.BODY_AND_HABITAT_KEY: wandering.body_and_habitat(character, places),
        "moment": moment, "what_went_unsettled": unsettled, "their_words": their_words,
        "earlier_tries": earlier_tries, "current_place": current_place,
        navigation.OTHERS_KEY: others_seen(current_place, others),
        navigation.REACHABLE_KEY: [c for c in candidates if c["place"] in names],
    }
    response = caller(f"narrator.way_on.{moment}.{'opening' if moment == SETTING_OUT else f'r{round_num}'}.{resident_id}",
                      [{"role": "system", "content": PROMPT.read_text(encoding="utf-8")},
                       {"role": "user", "content": user_intro + "\n\n" + json.dumps(payload, ensure_ascii=False, indent=1)}],
                      schema(names, may_stay))
    reply = response.get("parsed")
    record["reply"] = copy.deepcopy(reply)
    if not isinstance(reply, dict):
        return {**record, "unusable": "the reply could not be read"}
    way, lived = reply.get("way_on"), reply.get("as_they_live_it")
    if way == SLIP:
        return record
    lived = lived.strip() if isinstance(lived, str) else ""
    if not lived or way not in (GO, STAY) or (way == GO and reply.get("place") not in names) or (way == STAY and not may_stay):
        return {**record, "unusable": "the choice was not one of those offered, or came with no words"}
    return {**record, "way_on": way, "place": reply["place"] if way == GO else current_place, "as_they_live_it": lived}


def summary(ways: list[dict]) -> str:
    """One line for the run's status output."""
    if not ways:
        return "none"
    return f"{len(ways)} (" + "; ".join(
        f"{w['resident']}, {'opening' if w['moment'] == SETTING_OUT else 'round ' + str(w['round'])}: {w['way_on']}"
        + (" (unusable reply)" if w.get("unusable") else "") for w in ways) + ")"

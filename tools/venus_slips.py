"""Small lakeside slips (Pilot 7, brief 24 §4; the Human's decision 4): failures the world takes up.

When a story step cannot resolve, although every reply was readable, the night goes on and code hands
one plain value to those who meet it. A slip is a dict, one object shared by the records that hold it:

    {"kind": NO_PLACE | NOWHERE | SAME_SPOT,
     "tried": the resident's own wording (sealed: for the resident and the private Narrator only),
     "resident": id, "round": the round it is met in, "met_at": "opening" | "movement" | "resolve",
     "place": the canonical place they were left at, or NO_PLACE, "reason": why, for the record,
     "outward_note": what others could see of it, filled in once that round has resolved}

`NO_PLACE` stands as a resident's `place` while it lasts. It is never a place on the map: not in
places.toml, not on a resident's map, not a starting place and not a happening's place. Code compares
these values exactly and never looks for them inside anything a model wrote.

Every model-facing word is in prompts/block-text.toml `[slip]`. Machine faults (caller errors, replies
that cannot be read, privacy guards, assertions) are never slips and still stop the run.
"""
from __future__ import annotations

from typing import Any

NO_PLACE = "no_place"
NOWHERE = "nowhere_in_particular"
SAME_SPOT = "same_spot_again"
KINDS = (NO_PLACE, NOWHERE, SAME_SPOT)

RESIDENT_NOTES = {NO_PLACE: "slip.resident_note_no_place", NOWHERE: "slip.resident_note_nowhere",
                  SAME_SPOT: "slip.resident_note_same_spot"}
NARRATOR_NOTES = {NO_PLACE: "slip.narrator_no_place", NOWHERE: "slip.narrator_nowhere",
                  SAME_SPOT: "slip.narrator_same_spot"}

RECENT_KEY = "recent_slips"            # ledger.json: what the Diviner may echo
RECENT_EPISODES = 2                    # how many later nights an entry stays
AFTER_NO_PLACE_KEY = "after_no_place"  # ledger residents: the last night ended in NO_PLACE, not yet told
AFTER_NO_PLACE_TOLD_KEY = "after_no_place_told"  # episode.json: residents whose Opening said so


def make(kind: str, *, resident_id: str, tried: Any, place: str, round_num: int, met_at: str,
         reason: str | None = None) -> dict[str, Any]:
    if kind not in KINDS:
        raise ValueError(f"unknown slip kind {kind!r}")
    # Trimmed as `[round] wander_arrival` trims it, since the wording sets it inside a sentence.
    words = str(tried or "").strip().rstrip(".")
    return {"kind": kind, "tried": words, "resident": resident_id, "round": round_num, "met_at": met_at,
            "place": place, "reason": reason, "outward_note": ""}


def outward_note(resident_state: dict) -> str:
    """What fills `{outward_note}`: the resident's `visible_activity` from the round the slip is met in
    (call it once that round's outcomes are applied), with the place it was seen at, which that sentence
    often leaves out (Gemini, brief 31 §3). Nothing sealed: others there could see it."""
    seen = str(resident_state.get("visible_activity") or "").strip()
    place = on_map(resident_state.get("place"))
    return f"At {place} \u2014 {seen}" if place and seen else seen


def on_map(place: str | None) -> str | None:
    """The place, or None while the resident is in NO_PLACE: for anything that keeps or searches by place."""
    return None if place == NO_PLACE else place


def next_recent(prior: list[dict] | None, episode: dict) -> list[dict]:
    """The ledger's `recent_slips` after this episode applies: older entries count down one night and
    drop at zero, tonight's join with their full span. Outward text only, never `tried`."""
    kept = [{**item, "episodes_left": int(item["episodes_left"]) - 1} for item in prior or []]
    return [item for item in kept if item["episodes_left"] > 0] + [
        {"episode": int(episode["episode"]), "kind": slip["kind"], "place_or_seam": slip["place"],
         "brief_outward_note": slip["outward_note"], "episodes_left": RECENT_EPISODES}
        for slip in episode.get("slips") or []]


def summary(slips: list[dict]) -> str:
    """One line for the run's status output: how many, which, whose. Nothing the resident wrote."""
    if not slips:
        return "none"
    return f"{len(slips)} (" + "; ".join(f"{s['kind']}: {s['resident']}, round {s['round']}" for s in slips) + ")"

"""The Narrator takes it up (briefs 33 and 34, the Human's design): when something a resident sent cannot be
used in the ordinary way, whatever they wrote is what they do, and one private Narrator call tells what comes
of it. If doing it is strange, the strange thing happens and can leave a new open mystery on the lakeside.

`SOMEWHERE_ELSE` stands as a resident's `place` while they are somewhere that is no corner of the map, with the
Narrator's own phrase for it kept beside it. It is not in places.toml, not on a resident's map, not a starting
place and not a happening's place. Code compares it exactly and never looks for it in what a model wrote.

Words: prompts/roles/narrator-takes-it-up.md and `[taken_up]` in prompts/block-text.toml.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any, Callable

import venus_navigation as navigation
from venus_memory import SOMEWHERE_ELSE
import venus_wandering as wandering

PROMPT = Path(__file__).resolve().parent.parent / "prompts" / "roles" / "narrator-takes-it-up.md"
RECENT_KEY = "recent_mysteries"   # ledger.json: what the Diviner may echo
RECENT_EPISODES = 2               # how many later nights an entry stays
AFTER_KEY = "after_somewhere"     # ledger residents: where off the map the last night ended, for the next Opening


def on_map(place: str | None) -> str | None:
    """The place, or None while somewhere else: for anything that keeps or searches by place."""
    return None if place == SOMEWHERE_ELSE else place


def schema(places: list[str]) -> dict:
    return {
        "type": "object",
        "properties": {
            "what_they_are_doing": {"type": "string"},
            "what_comes_of_it": {"type": "string"},
            "place": {"type": "string", "enum": [*places, SOMEWHERE_ELSE]},
            "somewhere": {"type": ["string", "null"]},
            "open_mystery": {"type": ["string", "null"]},
        },
        "required": ["what_they_are_doing", "what_comes_of_it", "place", "somewhere", "open_mystery"],
        "additionalProperties": False,
    }


def others_seen(current_place: str | None, others: list[dict]) -> list[dict]:
    """`others_tonight`, without the real whereabouts of anyone this resident has lost sight of: this call
    names one place, with no dice, so it is not told where a search would succeed."""
    return [row if row["beside_them"] or row["last_seen_place"] else {**row, "actual_place": None}
            for row in navigation.others_tonight(current_place, others)]


def _text(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


def _problem(reply: Any, places: list[str]) -> str | None:
    if not isinstance(reply, dict):
        return "it could not be read"
    if not _text(reply.get("what_comes_of_it")):
        return "what_comes_of_it was empty"
    if reply.get("place") not in (*places, SOMEWHERE_ELSE):
        return "place: " + json.dumps(reply.get("place"), ensure_ascii=False)
    if reply["place"] == SOMEWHERE_ELSE and not _text(reply.get("somewhere")):
        return "somewhere was empty"
    return None


def take_up(caller: Callable, *, label: str, words: dict[str, str], resident_id: str, resident_name: str, character: dict,
            places: dict, current_place: str | None, somewhere: str | None, what_they_sent: Any, earlier_readings: list,
            candidates: list[dict], others: list[dict], round_num: int) -> dict[str, Any]:
    """Ask what comes of what a resident sent. `words` is the `[taken_up]` table. After a retry that still
    cannot be used, the resident stays where it was and is told that nothing happened (or, with no starting
    place, is somewhere unnamed), and the record says so in `unusable`."""
    names = list(dict.fromkeys([c["place"] for c in candidates] + ([current_place] if on_map(current_place) else [])))
    payload = {
        "resident": resident_id, "resident_name": resident_name,
        navigation.BODY_AND_HABITAT_KEY: wandering.body_and_habitat(character, places),
        "what_they_sent": what_they_sent, "earlier_readings": earlier_readings, "current_place": current_place,
        **({"somewhere": somewhere} if current_place == SOMEWHERE_ELSE else {}),
        navigation.OTHERS_KEY: others_seen(on_map(current_place), others), navigation.REACHABLE_KEY: candidates,
    }
    messages = [{"role": "system", "content": PROMPT.read_text(encoding="utf-8")},
                {"role": "user", "content": words["user_intro"] + "\n\n" + json.dumps(payload, ensure_ascii=False, indent=1)}]
    record = {"resident": resident_id, "round": round_num, "label": label, "from_place": current_place,
              "what_they_sent": copy.deepcopy(what_they_sent), "earlier_readings": copy.deepcopy(earlier_readings)}
    response = caller(label, messages, schema(names))
    reply, first = response.get("parsed"), None
    if issue := _problem(reply, names):
        first = {"reply": copy.deepcopy(reply), "issue": issue}
        messages = messages + [{"role": "assistant", "content": navigation._reply_content(response)},
                               {"role": "user", "content": words["retry"].replace("{issue}", issue)}]
        reply = caller(label, messages, schema(names)).get("parsed")
    if first:
        record["first_try"] = first
    if issue := _problem(reply, names):
        return {**record, "reply": copy.deepcopy(reply), "unusable": issue, "open_mystery": None,
                # Still somewhere they know: they tried, and nothing happened. Theirs to wonder about.
                "what_comes_of_it": words["nothing_happened"] if current_place else None,
                "place": current_place or SOMEWHERE_ELSE,
                "somewhere": None if on_map(current_place) else somewhere or words["somewhere_unnamed"]}
    away = reply["place"] == SOMEWHERE_ELSE
    return {**record, "what_they_are_doing": _text(reply.get("what_they_are_doing")),
            "what_comes_of_it": _text(reply["what_comes_of_it"]), "place": reply["place"],
            "somewhere": _text(reply["somewhere"]).rstrip(".") if away else None,
            "open_mystery": _text(reply.get("open_mystery")) or None}


def next_recent(prior: list[dict] | None, episode: dict) -> list[dict]:
    """The ledger's recent mysteries after this episode applies: older ones count down a night and drop at zero."""
    kept = [{**item, "episodes_left": int(item["episodes_left"]) - 1} for item in prior or []]
    return [item for item in kept if item["episodes_left"] > 0] + [
        {"episode": int(episode["episode"]), "open_mystery": t["open_mystery"], "episodes_left": RECENT_EPISODES}
        for t in episode.get("taken_up") or [] if t.get("open_mystery")]


def summary(taken: list[dict]) -> str:
    """One line for the run's status output. Nothing the resident wrote."""
    if not taken:
        return "none"
    return f"{len(taken)} (" + "; ".join(
        f"{t['resident']}, {'round ' + str(t['round']) if t['round'] else 'opening'}: {t['place']}"
        + (", left a mystery open" if t.get("open_mystery") else "") + (", reply unusable" if t.get("unusable") else "")
        for t in taken) + ")"

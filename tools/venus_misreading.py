"""How one creature honestly gets another wrong.

Asked to misread, Gemma performs a mistake. Given only part of what happened, it can be wrong and mean it. So nothing
here tells a creature that a reading might be off. An unclear signal picks one mechanic, and the mechanic changes what
somebody is given: by code where code can, by one line to the Narrator where words must change.

An exchange has one roll to be understood, on the first gesture of one of the two; a coin says whose, since the Narrator
tends to name the same one first all evening. (Rolled for every gesture, 6 or 7 exchanges in 10 went astray.) What the listener comes to believe then carries through the rest of the exchange in its own words.

No creature is named here. Which mechanic comes up follows each sheet's [misreading] leans (tools/venus_sheets.py).
"""
from __future__ import annotations

from typing import Any

import venus_sheets as sheets

BASE_WEIGHT = 1     # any creature can get any mechanic; its leans add to this
CLEAR = ("critical success", "works, with something extra", "works")
MISHAP = "critical failure"   # a natural 1 is already its own comic moment


def weight(character: dict, mechanic: str) -> float:
    return BASE_WEIGHT + float(((character.get("misreading") or {}).get("leans") or {}).get(mechanic, 0))


def possible(listener: dict, earlier: str | None, answered: bool = False) -> list[str]:
    """What can happen here: an earlier gesture has to exist to be answered late, a sheet has to say what is normal, and
    nobody can wonder where an answer came from when they have just reached out for it (`answered`)."""
    normal = (listener.get("misreading") or {}).get("normal_for_me")
    return [m for m in sheets.MECHANICS if m != "sure_it_landed"
            and (m != "the_wrong_moment" or earlier) and (m != "what_is_normal_for_me" or normal)
            and (m != "effect_without_a_cause" or not answered)]


def choose(dice: Any, roll: Any, characters: dict[str, dict], speaker: str, listener: str, earlier: str | None,
           answered: bool = False) -> dict | None:
    """What goes astray in this exchange, or None when the gesture came across (or was a comic mishap).

    The listener's own way of missing things comes first. The speaker may then also be left sure that it landed: that
    can only sit on top, since it takes somebody who did not understand. What was meant is saved beside it."""
    if roll is None or roll.outcome in CLEAR or roll.outcome == MISHAP:
        return None
    names = possible(characters[listener], earlier, answered)
    weights = {m: weight(characters[speaker if m in sheets.SPEAKERS_MECHANICS else listener], m) for m in names}
    picked = dice._pick("misreading", listener, weights, inputs={"speaker": speaker})
    lean = weight(characters[speaker], "sure_it_landed")
    others = weight(characters[speaker], "the_body_says_something_extra") + 2 * BASE_WEIGHT
    sure = dice._pick("sure it landed", speaker, {"yes": lean, "no": others}, inputs={"listener": listener}) == "yes"
    out = {"mechanic": picked, "speaker": speaker, "listener": listener, "sure_it_landed": sure}
    if picked == "the_wrong_moment":
        out["given_instead"] = earlier
    if picked == "what_is_normal_for_me":
        lines = characters[listener]["misreading"]["normal_for_me"]
        out["normal_for_me"] = dice._pick("what is normal", listener, dict.fromkeys(lines, 1))
    return out


def narrators_line(misread: dict | None, speaker: str, opening: bool, outcome: str | None = None) -> str:
    """The key of the Narrator's one instruction for this gesture (block-text.toml [misreading])."""
    if opening:
        if not misread:
            return {"critical success": "extra", "works, with something extra": "extra", MISHAP: "mishap"}.get(outcome, "clear")
        return misread["mechanic"] if misread["mechanic"] in NARRATED else "clear"
    # The answer going back to whoever opened: only what was visibly done, with no sign that they were not understood.
    return "sure_it_landed" if misread and misread["sure_it_landed"] and speaker == misread["listener"] else "clear"


# What can go astray when nobody signalled: a thing, caught only faintly. (A slip of the body and being sure it landed
# both need somebody who made a gesture.)
THINGS = ("effect_without_a_cause", "details_without_the_whole", "the_wrong_moment", "body_first", "busy_so_it_is_missed", "what_is_normal_for_me")


def choose_thing(dice: Any, who: str, character: dict, earlier: str | None, busy: bool) -> dict | None:
    """How a thing caught only faintly goes astray, or None. By the creature's own leans, among what can happen here: an
    older glimpse of the same thing has to exist to be met again, and something else has to hold it for this to be missed."""
    chance = float(dice.rules["misreading_things"]["chance"])
    if dice._pick("a thing misread", who, {"yes": chance, "no": 1 - chance}) == "no":
        return None
    normal = (character.get("misreading") or {}).get("normal_for_me")
    names = [m for m in THINGS if (m != "the_wrong_moment" or earlier) and (m != "busy_so_it_is_missed" or busy)
             and (m != "what_is_normal_for_me" or normal)]
    out = {"mechanic": dice._pick("misreading", who, {m: weight(character, m) for m in names})}
    if out["mechanic"] == "the_wrong_moment":
        out["given_instead"] = earlier
    if out["mechanic"] == "what_is_normal_for_me":
        out["normal_for_me"] = dice._pick("what is normal", who, dict.fromkeys(normal, 1))
    return out


NARRATED = ("what_is_normal_for_me", "body_first", "effect_without_a_cause", "details_without_the_whole", "the_body_says_something_extra")
# Asked only in one line, Gemma tells the plain gesture anyway. A box of its own, answered first, makes it happen.
THINGS_NARRATED = ("effect_without_a_cause", "details_without_the_whole", "body_first")
ANSWERED_FIRST = {"body_first": "first_instant", "the_body_says_something_extra": "what_slips_out", "details_without_the_whole": "the_plain_main_thing",
                  "what_is_normal_for_me": "what_catches_them"}

"""A part that gets on with something its creature has not noticed (June, 2026-12-24).

It acts first, turn after turn, on its own small call. A roll says when its creature notices. Two things are noticed without
a roll: whatever reaches the beak, and the pull when the creature sets off while the part has hold of something that stays put.
Then the creature turns its attention to the thing before it settles what it thinks: it chooses how to inquire, is given only
what it asked for, says what it makes of it, and only then what it does. No model is called from here, and no creature is
named: tools/venus_narrator.py makes the calls, and the words are in prompts/block-text.toml [own_part].
"""
from __future__ import annotations

from typing import Any, Callable

LOOK, TOUCH, TASTE, LET_IT_BE = "look", "touch", "taste", "let_it_be"
LET_GO, STAY, PULL = "let_go", "stay", "pull"
INQUIRE, MAKES, DOES, SEES, HOLD = "inquire", "what_i_make_of_it", "what_i_do_with_it", "before_my_eyes", "the_hold"


def _object(properties: dict[str, Any]) -> dict[str, Any]:
    return {"type": "object", "properties": properties, "required": list(properties)}


def texts(*names: str) -> dict[str, Any]:
    return _object({n: {"type": "string"} for n in names})


ARM_REPLY = _object({"what_i_feel": {"type": "string"}, "what_i_do": {"type": "string"}, "in_the_beak": {"type": "boolean"}})
INQUIRE_REPLY = _object({INQUIRE: {"type": "array", "minItems": 1, "items": {"type": "string", "enum": [LOOK, TOUCH, TASTE, LET_IT_BE]}}})


def chosen(reply: Any) -> list[str] | None:
    """The ways it turned to the thing, each once. Letting it be only counts alone. None when nothing readable came."""
    said = reply.get(INQUIRE) if isinstance(reply, dict) else None
    ways = [w for w in (LOOK, TOUCH, TASTE) if w in said] if isinstance(said, list) else []
    return ways or ([] if isinstance(said, list) and LET_IT_BE in said else None)


def noticed_text(t: Callable, arm: dict, tug: bool) -> str:
    """What it comes to notice, without what it is then asked (own_part.inquire)."""
    key = "tug" if tug else "in_the_beak" if arm.get("in_the_beak") else "has_hold" if arm.get("fast") else "in_its_grip"
    part = arm["part"]
    return "\n\n".join([t(key, part=part, Part=part[:1].upper() + part[1:]), t("so_far", part=part, feels=arm["feels"], did=arm["did"])])


def found_text(t: Callable, thing: str, ways: list[str], met: dict[str, str], known: bool = False) -> str:
    """Only what it asked for. Its eyes always tell it plainly what the thing is; touch and taste only when a roll says so (`known`)."""
    return "\n".join([*([t("eyes_find", thing=thing)] if LOOK in ways else []), *(t(f"{w}_finds", text=met[w].strip()) for w in (TOUCH, TASTE) if met.get(w)),
                      *([t("suckers_know", thing=thing)] if known else [])])


def then_asked(t: Callable, *, looked: bool, tug: bool) -> tuple[str, dict[str, Any]]:
    """What it makes of it, then what it does, in that order; then a plain yes or no for code: has it brought the thing to its
    eyes after all? In a tug, what comes of the hold as well."""
    ask, reply = [t("then")], {MAKES: {"type": "string"}, DOES: {"type": "string"}}
    if not looked:
        ask.append(t("then_eyes"))
        reply[SEES] = {"type": "boolean"}
    if tug:
        ask.append(t("then_hold"))
        reply[HOLD] = {"type": "string", "enum": [LET_GO, STAY, PULL]}
    return "\n".join(ask), _object(reply)


def own_words(answers: list[dict], place: str) -> list[dict]:
    """What it said of the thing, as boxes of its own: the only way any of this reaches its story."""
    return [{"key": key, "kind": kind, "text": a[key].strip(), "place": place, "on_page": True}
            for a in answers for key, kind in ((MAKES, "wondering"), (DOES, "action")) if isinstance(a.get(key), str) and a[key].strip()]

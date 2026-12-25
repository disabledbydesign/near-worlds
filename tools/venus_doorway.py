"""Nobody is walked through the same doorway twice (June, 2026-12-25).

What a creature writes in a meeting does not move it in the record. So the Narrator, settling the round afterwards, walked
it over the threshold it had just crossed in its own words, and the page had it cross twice. Telling the Narrator so
beforehand did not help: the note sat in a very long call and was passed over. So the Narrator writes as it always has, and
then two small calls look at one creature at a time:

1. `crossed` asks which doorways, shores and surfaces the creature's own words bring it to, and which it is already across.
2. `already_across` has the Narrator's opening sentence, and only that, told again with the creature already there. Code
   keeps the rest of what the Narrator wrote, word for word.

The second is asked only when the first found a crossing whose words really are the creature's. A doorway or a shore counts
only when the round also left the creature somewhere new, so a hop off a desk is no doorway. A call that fails, or an answer
that cannot be used, leaves the Narrator's words as they were.

Words: prompts/roles/narrator-where-they-rest.md and narrator-already-across.md.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Callable

ROLES = Path(__file__).resolve().parent.parent / "prompts" / "roles"
LABEL, AFTER = "narrator.where_they_rest.", "narrator.already_across."
WAY, WATER, SHORE, TOUCHED = "a way through", "the skin of the water", "a shore", "only touched"
_TEXT = {"type": "string"}
_FIRST_SENTENCE = re.compile(r"(?s).+?[.!?…][\"”’']?(?=\s|$)")


def _object(**fields) -> dict:
    return {"type": "object", "properties": fields, "required": list(fields)}


def schema() -> dict:
    return _object(crossings={"type": "array", "items": _object(
        what=_TEXT, their_words=_TEXT, kind={"type": "string", "enum": [WAY, WATER, SHORE, TOUCHED]}, how_far={"type": "string", "enum": ["across", "toward"]})})


def after_schema() -> dict:
    return _object(going_through={"type": ["string", "null"]}, on_this_side=_TEXT, opening=_TEXT)


def words_that_stand(resident: str, reply: Any, exchanges: list[dict], reach_failed: bool) -> list[str]:
    """What the creature did this round, in its own words and in order. A reach the dice turned aside did not happen as
    it was written, so only what it did afterwards, in a meeting, stands."""
    did = [] if reach_failed or not isinstance(reply, dict) else [reply.get("what_i_do")]
    did += [(b.get("listener_reply") or {}).get("what_i_do") for e in exchanges for b in e["beats"] if b["listener"] == resident]
    return [x.strip() for x in did if isinstance(x, str) and x.strip()]


def _plain(text: str) -> str:
    return " ".join(re.findall(r"\w+", text.casefold()))


def _role(file: str, **values: str) -> str:
    text = (ROLES / f"{file}.md").read_text(encoding="utf-8").strip()
    for key, value in values.items():
        text = text.replace("{" + key + "}", value)
    return text


def _quoted(texts: list[str]) -> str:
    return "\n\n".join("> " + x.replace("\n", "\n> ") for x in texts)


def crossed(caller: Callable, *, resident: str, name: str, before: str, now: str, did: list[str], round_num: int) -> list[dict]:
    """The crossings the creature has already told, last one last."""
    messages = [{"role": "system", "content": _role("narrator-where-they-rest", name=name, place=before)}, {"role": "user", "content": _quoted(did)}]
    reply = caller(f"{LABEL}r{round_num}.{resident}", messages, schema()).get("parsed")
    found = reply.get("crossings") if isinstance(reply, dict) else None
    return [c for c in found or [] if isinstance(c, dict) and all(isinstance(c.get(k), str) and c[k].strip() for k in ("what", "their_words"))
            and c.get("how_far") == "across" and (c.get("kind") == WATER or c.get("kind") in (WAY, SHORE) and now != before)
            and _plain(c["their_words"]) and any(_plain(c["their_words"]) in _plain(x) for x in did)]


def already_across(caller: Callable, *, resident: str, name: str, now: str, did: list[str], crossing: dict, outcome: str, round_num: int) -> str:
    """The Narrator's telling, with its opening sentence begun on the far side."""
    first = _FIRST_SENTENCE.match(outcome.strip())
    if not first:
        return outcome
    own = next(x for x in did if _plain(crossing["their_words"]) in _plain(x))
    messages = [{"role": "system", "content": _role("narrator-already-across", name=name, place=now.lower(), crossed=crossing["what"].strip().rstrip("."))},
                {"role": "user", "content": f"**{name[0].upper() + name[1:]}'s own words:**\n{_quoted([own])}\n\n**The Narrator's opening sentence:**\n{_quoted([first[0]])}"}]
    reply = caller(f"{AFTER}r{round_num}.{resident}", messages, after_schema()).get("parsed")
    opening = reply.get("opening") if isinstance(reply, dict) else None
    # One sentence for one sentence: more than that and the Narrator has begun telling something new.
    if not isinstance(opening, str) or not opening.strip() or len(opening.split()) > 1.5 * len(first[0].split()) + 4:
        return outcome
    opening = opening.strip()
    return (opening if opening[-1] in ".!?…\"”’'" else opening + ".") + outcome.strip()[first.end():]


def told_once(caller: Callable, *, resident: str, name: str, before: str, now: str, did: list[str], outcome: str, round_num: int) -> dict | None:
    """What was found and what the Narrator's telling became; None when the creature had crossed nothing."""
    if not did or not outcome.strip():
        return None
    across = crossed(caller, resident=resident, name=name, before=before, now=now, did=did, round_num=round_num)
    if not across:
        return None
    told = already_across(caller, resident=resident, name=name, now=now, did=did, crossing=across[-1], outcome=outcome, round_num=round_num)
    return {"crossings": across, "narrator_wrote": outcome, "outcome": told}

"""Where a resident goes: known places resolved in code, and the private Narrator's wander call.

Brief 24 (decisions 1 and 2):
  - An Opening that names a place the resident knows (its canonical name or the resident's own label,
    or a phrase holding exactly one such name) is an ordinary arrival there: no route, no model call.
  - Anything else is a wander. Code lists the places the resident could step into (`reachable_places`),
    the Narrator names every one that fits the drift (`fitting_places`), and the episode dice pick one.
    A resident that sets out always arrives somewhere on that list.
  - When there is nothing to list, or the Narrator still names nothing usable after one retry, the
    night meets `navigation_impasse` (for now: the episode is held).

`interpret_wander` and `reachable_places` are written to serve round moves too (journeys stream).
"""
from __future__ import annotations

import json
import re
import tomllib
from pathlib import Path
from typing import Any, Callable

import venus_resident_map as resident_map
import venus_wandering as wandering

PROMPTS = Path(__file__).resolve().parent.parent / "prompts"
PROMPT = PROMPTS / "roles" / "narrator-navigation.md"

# The navigation inputs as Gemini named them (brief 20 §5, brief 24 §2);
# prompts/roles/narrator-navigation.md refers to them by these names.
WANDERING_HINT_KEY = "wandering_hint"
BODY_AND_HABITAT_KEY = "body_and_habitat"
REACHABLE_KEY = "reachable_places"
AWAY = "away"

# Words that, just before a known place's name, mark it as a border the resident slips past rather
# than where it is going ("past The Dock toward the velvety echo"): such a name is not a destination.
_BORDER_BEFORE = re.compile(r"(?:\bpast|\bbeyond|\bbehind|\boutside|\bfrom|\bleaving|\boff|\baround|\bedges? of|"
                            r"\bout of|\baway from)(?:\s+the)?\s*$")


def _block_text() -> dict:
    return tomllib.loads((PROMPTS / "block-text.toml").read_text(encoding="utf-8"))


def navigation_hint(evening_hint: dict | None) -> dict | None:
    """What the private Narrator sees of a hint shown in the opening: the hint and the known place it drifted from."""
    if not evening_hint or not evening_hint.get("hint"):
        return None
    return {"from_place": evening_hint["from_place"], "hint": evening_hint["hint"]}


# ---------------------------------------------------------------------------
# Known places, matched in code
# ---------------------------------------------------------------------------

def _fold(text: str) -> str:
    text = str(text or "").replace("\u2019", "'").replace("\u2018", "'")
    return re.sub(r"\s+", " ", text).strip().strip(".,;:!?\"'\u201c\u201d()").strip().casefold()


def known_names(character: dict, places: dict) -> dict[str, str]:
    """{folded name: canonical place} for every name the resident's known places go by (canonical and own label)."""
    valid = set(wandering._places(places))
    out: dict[str, str] = {}
    for label, canonical in resident_map.labelled_places(character, valid):
        if canonical:
            for name in (label, canonical):
                if _fold(name):
                    out.setdefault(_fold(name), canonical)
    return out


def match_known_place(character: dict, places: dict, where_i_go: str) -> str | None:
    """The known place `where_i_go` names, or None.

    Exact (case-insensitive) on a canonical name or the resident's own label; otherwise a phrase that
    holds exactly one known place's name, such as "The Study windowsill". A name inside a longer
    matched name counts only as the longer one, and a name presented as a border to slip past
    ("past The Dock") is not a destination.
    """
    names = known_names(character, places)
    text = _fold(where_i_go)
    if not text:
        return None
    if text in names:
        return names[text]
    spans = []
    for name, canonical in names.items():
        for m in re.finditer(rf"(?<!\w){re.escape(name)}(?!\w)", text):
            spans.append((m.start(), m.end(), canonical))
    spans = [s for s in spans
             if not any(o[0] <= s[0] and s[1] <= o[1] and (o[1] - o[0]) > (s[1] - s[0]) for o in spans)]
    found = {canonical for start, _, canonical in spans if not _BORDER_BEFORE.search(text[:start])}
    return found.pop() if len(found) == 1 else None


# ---------------------------------------------------------------------------
# The places a resident could step into
# ---------------------------------------------------------------------------

def _horizon(character: dict, places: dict) -> frozenset[str]:
    zones = wandering.body_zones(character, places)
    return wandering.reachable_zones(zones) if zones else wandering.ALL_ZONES


def reachable_places(character: dict, places: dict, current_place: str | None, *,
                     descriptions: dict[str, str] | None = None, mode: str = "opening",
                     include: tuple | list = ()) -> list[dict[str, Any]]:
    """The places this resident could step into, in map order, each as the navigation call sees it.

    `mode="opening"`: every place next to `current_place` or to any place the resident knows, plus the
    known places, all within the body's reachable zones; `current_place` itself is always listed (a
    resident may stay). `mode="round"`: the neighbours of `current_place` within the body, plus the
    known places within the body. `include` adds other places, body permitting (a drawn-in resident's
    friend's place). `current_place` may be None (a world's first night).
    """
    if mode not in ("opening", "round"):
        raise ValueError(f"unknown reachable_places mode {mode!r}")
    world = wandering._places(places)
    cfg = wandering.settings()
    known = wandering.known_canonical(character, places)
    horizon = _horizon(character, places)
    chosen: set[str] = set()

    def add(place: str | None) -> None:
        if place in world and wandering.place_zone(places, place, cfg) in horizon:
            chosen.add(place)

    edges = [current_place] + (list(known) if mode == "opening" else [])
    for edge in edges:
        for nb in neighbours_of(places, edge):
            add(nb)
    for place in known:
        add(place)
    for place in include:
        add(place)
    if mode == "opening" and current_place in world:
        chosen.add(current_place)
    descriptions = descriptions or {}
    return [{"place": name,
             "known_to_resident": name in known,
             "resident_name": known.get(name),
             "neighbours": [nb for nb in world[name].get("neighbours") or [] if nb in world],
             "open_to": list(world[name].get("open_to") or []),
             "description": descriptions.get(name)}
            for name in world if name in chosen]


# ---------------------------------------------------------------------------
# The navigation call
# ---------------------------------------------------------------------------

def wander_schema(names: list[str], may_be_away: bool) -> dict:
    """The reply shape (brief 24 §2): `pull`, `fitting_places`, `reason`, in that order."""
    return {
        "type": "object",
        "properties": {
            "pull": {"type": "string"},
            "fitting_places": {
                "type": "array",
                "minItems": 1,
                "uniqueItems": True,
                "items": {"type": "string", "enum": list(names) + ([AWAY] if may_be_away else [])},
            },
            "reason": {"type": "string"},
        },
        "required": ["pull", "fitting_places", "reason"],
        "additionalProperties": False,
    }


def navigation_impasse(*, resident_id: str, where_i_go: str, current_place: str | None,
                       reason: str, candidates: list[dict] | None = None) -> dict:
    """A wander that cannot land anywhere: nothing to list, or nothing usable named after a retry.

    The one place a story-resolution impasse in navigation ends up. For now it holds the episode;
    the mysteries stream replaces this body so the night takes the slip up instead (and returns the
    navigation result the caller then uses).
    """
    raise RuntimeError(f"Narrator could not determine {resident_id}'s place ({reason}); episode held")


def _reply_content(response: dict) -> str:
    raw = response.get("raw")
    if isinstance(raw, dict):
        content = (raw.get("message") or {}).get("content")
        if isinstance(content, str):
            return content
    parsed = response.get("parsed")
    return json.dumps(parsed, ensure_ascii=False) if parsed is not None else ""


def _fitting(parsed: Any, allowed: list[str]) -> tuple[list[str], Any]:
    """The usable names in a reply (in the reply's order, no repeats), and what it sent as fitting_places."""
    sent = parsed.get("fitting_places") if isinstance(parsed, dict) else None
    usable: list[str] = []
    for name in sent if isinstance(sent, list) else []:
        if isinstance(name, str) and name in allowed and name not in usable:
            usable.append(name)
    return usable, sent


def interpret_wander(caller: Callable, dice, *, resident_id: str, character: dict, places: dict,
                     current_place: str | None, where_i_go: str, opening_or_action: str | None,
                     wandering_hint: dict | None, may_be_away: bool, candidates: list[dict],
                     resident_name: str | None = None, label: str | None = None,
                     block_text: dict | None = None) -> dict[str, Any]:
    """Ask the private Narrator which listed places fit a wander, and roll one among them.

    Every option comes from `candidates` (see `reachable_places`), so the landing always holds.
    One retry when the reply names no listed place; after that, or with nothing to list,
    `navigation_impasse`.
    """
    names = [c["place"] for c in candidates]
    if not names:
        return navigation_impasse(resident_id=resident_id, where_i_go=where_i_go, current_place=current_place,
                                  reason="no reachable places", candidates=candidates)
    labels = (block_text or _block_text())["navigation"]
    allowed = names + ([AWAY] if may_be_away else [])
    schema = wander_schema(names, may_be_away)
    payload = {
        "resident": resident_id,
        "resident_name": resident_name,
        BODY_AND_HABITAT_KEY: wandering.body_and_habitat(character, places),
        "current_place": current_place,
        "where_i_go": where_i_go,
        "opening_or_action": opening_or_action,
        WANDERING_HINT_KEY: wandering_hint,
        "may_be_away": may_be_away,
        REACHABLE_KEY: candidates,
    }
    messages = [{"role": "system", "content": PROMPT.read_text(encoding="utf-8")},
                {"role": "user", "content": labels["wander_user_intro"] + "\n\n"
                 + json.dumps(payload, ensure_ascii=False, indent=1)}]
    label = label or f"narrator.navigation.opening.{resident_id}"
    response = caller(label, messages, schema)
    parsed = response.get("parsed")
    fitting, sent = _fitting(parsed, allowed)
    retried = None
    if not fitting:
        # {issue} carries back only what the reply sent as fitting_places, so the Narrator sees its own list.
        issue = "fitting_places: " + json.dumps(sent, ensure_ascii=False)
        messages = messages + [{"role": "assistant", "content": _reply_content(response)},
                               {"role": "user", "content": labels["wander_retry"].replace("{issue}", issue)}]
        response = caller(label, messages, schema)
        retried = {"first_reply": parsed, "issue": issue}
        parsed = response.get("parsed")
        fitting, sent = _fitting(parsed, allowed)
        if not fitting:
            return navigation_impasse(resident_id=resident_id, where_i_go=where_i_go, current_place=current_place,
                                      reason="no listed place named after a retry", candidates=candidates)
    landed = dice.wander_landing(resident_id, fitting, inputs={"where_i_go": where_i_go,
                                                               "current_place": current_place})
    roll = dice.log[-1]
    result = {
        "resolved_place": landed,
        "pull": parsed.get("pull") if isinstance(parsed.get("pull"), str) else None,
        "reason": parsed.get("reason") if isinstance(parsed.get("reason"), str) else None,
        "wander": {"landed": landed, REACHABLE_KEY: names, "fitting_places": fitting,
                   "roll": {"seq": roll.get("seq"), "kind": roll.get("kind"), "outcome": roll.get("outcome")}},
    }
    if retried:
        result["wander"]["retried"] = retried
    return result


def resolve_opening(caller: Callable, dice, *, resident_id: str, character: dict, places: dict,
                    current_place: str | None, where_i_go: str, opening_or_action: str | None = None,
                    wandering_hint: dict | None = None, may_be_away: bool = False,
                    descriptions: dict[str, str] | None = None, drawn_toward: str | None = None,
                    resident_name: str | None = None) -> dict[str, Any]:
    """Where an Opening takes the resident: a known place directly, else a wander through the Narrator.

    A wander's `new_to_resident` is True when it landed in a place the resident did not know (not its
    starting place, the friend's place it is drawn toward, or one of its whereabouts): that is the
    resident's arrival somewhere unnamed, kept on its map afterwards.
    """
    known = match_known_place(character, places, where_i_go)
    if known is not None:
        return {"intention": where_i_go, "how": "known place", "resolved_place": known}
    candidates = reachable_places(character, places, current_place, descriptions=descriptions, mode="opening",
                                  include=(drawn_toward,) if drawn_toward else ())
    result = interpret_wander(caller, dice, resident_id=resident_id, character=character, places=places,
                              current_place=current_place, where_i_go=where_i_go,
                              opening_or_action=opening_or_action, wandering_hint=wandering_hint,
                              may_be_away=may_be_away, candidates=candidates, resident_name=resident_name)
    landed = result["resolved_place"]
    ordinary = {current_place, drawn_toward, AWAY, *(character.get("whereabouts") or {})}
    result["wander"]["new_to_resident"] = landed not in ordinary and not wandering.is_known(character, places, landed)
    return {"intention": where_i_go, "how": "wander", **result}


def opening_for_continuation(reply: dict, origin: str | None, destination: str | None) -> dict:
    """Keep the raw gesture of a stayer, or of a resident with no known origin, in the saved Opening only."""
    if (origin is None or origin == destination) and reply.get("parting_gesture") is not None:
        return {**reply, "parting_gesture": None}
    return reply


def neighbours_of(places: dict, place: str | None) -> list[str]:
    """Places listed as `neighbours` of `place` in places.toml."""
    info = places.get(place) if place else None
    return list(info.get("neighbours") or []) if isinstance(info, dict) else []


def in_view(places: dict, watcher_place: str | None, place: str | None) -> bool:
    """Whether `place` is the watcher's own place or one of its neighbours."""
    return bool(watcher_place and place) and (place == watcher_place or place in neighbours_of(places, watcher_place))


def first_step(places: dict, origin: str | None, destination: str | None) -> str | None:
    """The first place after `origin` on a shortest route to `destination` through `neighbours`.

    Breadth-first, in the order neighbours are listed, so the same world always gives the same step.
    None when there is no step to take (unknown places, the same place, or no route).
    """
    if not origin or not destination or origin == destination or origin not in places or destination not in places:
        return None
    first: dict[str, str] = {}
    frontier = [origin]
    seen = {origin}
    while frontier:
        nxt: list[str] = []
        for place in frontier:
            for nb in neighbours_of(places, place):
                if nb in seen or nb.startswith("_") or nb not in places:
                    continue
                seen.add(nb)
                first[nb] = nb if place == origin else first[place]
                if nb == destination:
                    return first[nb]
                nxt.append(nb)
        frontier = nxt
    return None


def route(places: dict, origin: str | None, destination: str | None,
          allowed: Callable[[str], bool] | None = None) -> list[str] | None:
    """The places stepped into, in order, on a shortest route from `origin` to `destination`
    through `neighbours` (brief 24 §3 journeys): `[S1, S2, ..., destination]`.

    Breadth-first, in the order neighbours are listed, like `first_step`, so the same world always
    gives the same route. `allowed(place)` keeps the route to places a body can enter (the origin
    itself is never checked). None when there is no route (unknown places, the same place, or every
    way blocked).
    """
    if not origin or not destination or origin == destination or origin not in places or destination not in places:
        return None
    came_from: dict[str, str] = {}
    frontier = [origin]
    seen = {origin}
    while frontier:
        nxt: list[str] = []
        for place in frontier:
            for nb in neighbours_of(places, place):
                if nb in seen or nb.startswith("_") or nb not in places or (allowed is not None and not allowed(nb)):
                    continue
                seen.add(nb)
                came_from[nb] = place
                if nb == destination:
                    steps = [nb]
                    while came_from[steps[-1]] != origin:
                        steps.append(came_from[steps[-1]])
                    return steps[::-1]
                nxt.append(nb)
        frontier = nxt
    return None

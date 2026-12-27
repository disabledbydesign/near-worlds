"""Where a resident goes: the private Narrator's navigation call, landed by dice.

Brief 24 (decisions 1 and 2), and the Human's ruling that code never matches words in a resident's reply:
  - Every Opening, and every round's `move_to`, is read by the Narrator, plainly named places included.
    Code lists the places the resident could step into (`reachable_places`, its known places among
    them), the Narrator names every one that fits (`fitting_places`), and the episode dice pick one.
    A resident that sets out always arrives somewhere on that list, or stays where it is.
  - When the words reach for no corner of the lakeside (the Narrator answers so, or with an empty list), there is
    nothing to list, or its answer still cannot be used after one retry, the result is a
    `navigation_impasse`: it names no place, and the caller has the Narrator take up what was sent
    (`venus_taken_up`).
"""
from __future__ import annotations

import json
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
OTHERS_KEY = "others_tonight"
ON_THE_LAKESIDE = "on_the_lakeside"  # false: the words reach for no corner of the map (brief 36)
LEFT_BEHIND = "left_behind"  # the place the words go past or away from: never where they lead (brief 39)
AWAY = "away"


def _block_text() -> dict:
    return tomllib.loads((PROMPTS / "block-text.toml").read_text(encoding="utf-8"))


def navigation_hint(evening_hint: dict | None) -> dict | None:
    """What the private Narrator sees of a hint shown in the opening: the hint and the known place it drifted from."""
    if not evening_hint or not evening_hint.get("hint"):
        return None
    return {"from_place": evening_hint["from_place"], "hint": evening_hint["hint"]}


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
    known places, all within the body's reachable zones. `mode="round"`: the neighbours of
    `current_place` within the body, plus the known places within the body. `current_place` itself is
    always listed, known or not (a resident may stay, or go deeper into where it is). `include`
    adds other places, body permitting (a drawn-in resident's friend's place). `current_place` may be None (a world's first night).
    """
    if mode not in ("opening", "round"):
        raise ValueError(f"unknown reachable_places mode {mode!r}")
    world = wandering._places(places)
    cfg = wandering.settings()
    known = wandering.known_canonical(character, places)
    horizon, zones = _horizon(character, places), wandering.body_zones(character, places)
    chosen: set[str] = set()

    def add(place: str | None) -> None:
        if place in world and wandering.zone_for(places, place, zones, cfg) in horizon:
            chosen.add(place)

    edges = [current_place] + (list(known) if mode == "opening" else [])
    for edge in edges:
        for nb in neighbours_of(places, edge):
            add(nb)
    for place in known:
        add(place)
    for place in include:
        add(place)
    if current_place in world:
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

def others_tonight(current_place: str | None, others: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The other residents awake tonight, as the navigation call sees them (brief 32): where each really is,
    which only the Narrator may know, and where this resident last saw them or saw them set off toward.

    `others` holds {"resident", "name", "place", "last_seen"}. Someone last seen right here who is here no
    longer slipped off unseen, so nothing is known of where they went."""
    rows = []
    for other in others:
        beside = current_place is not None and other["place"] == current_place
        seen = other.get("last_seen")
        rows.append({"resident": other["resident"], "name": other["name"], "actual_place": other["place"],
                     "beside_them": beside,
                     "last_seen_place": current_place if beside else (None if seen == current_place else seen)})
    return rows


def wander_schema(names: list[str], may_be_away: bool) -> dict:
    """The reply shape (brief 24 §2): `pull`, `on_the_lakeside`, `left_behind`, `fitting_places`,
    `reason`, in that order."""
    return {
        "type": "object",
        "properties": {
            "pull": {"type": "string"},
            ON_THE_LAKESIDE: {"type": "boolean"},
            LEFT_BEHIND: {"anyOf": [{"type": "string", "enum": list(names)}, {"type": "null"}]},
            "fitting_places": {
                "type": "array",
                "uniqueItems": True,
                "items": {"type": "string", "enum": list(names) + ([AWAY] if may_be_away else [])},
            },
            "reason": {"type": "string"},
        },
        "required": ["pull", ON_THE_LAKESIDE, LEFT_BEHIND, "fitting_places", "reason"],
        "additionalProperties": False,
    }


def navigation_impasse(*, resident_id: str, where_i_go: str, current_place: str | None,
                       reason: str, candidates: list[dict] | None = None) -> dict:
    """A wander with no landing on the map. The result names no place and carries `impasse`; whoever asked has
    the Narrator take it up."""
    return {"resolved_place": None, "pull": None, "reason": None, "impasse": reason,
            "wander": {"landed": None, REACHABLE_KEY: [c["place"] for c in candidates or []],
                       "fitting_places": [], "roll": None}}


def _reply_content(response: dict) -> str:
    raw = response.get("raw")
    if isinstance(raw, dict):
        content = (raw.get("message") or {}).get("content")
        if isinstance(content, str):
            return content
    parsed = response.get("parsed")
    return json.dumps(parsed, ensure_ascii=False) if parsed is not None else ""


def _fitting(parsed: Any, allowed: list[str], current_place: str | None = None) -> tuple[list[str], Any]:
    """The usable names in a reply (in the reply's order, no repeats), and what it sent as fitting_places."""
    sent = parsed.get("fitting_places") if isinstance(parsed, dict) else None
    usable: list[str] = []
    for name in sent if isinstance(sent, list) else []:
        if isinstance(name, str) and name in allowed and name not in usable:
            usable.append(name)
    behind = parsed.get(LEFT_BEHIND) if isinstance(parsed, dict) else None
    # "Past the Dock" is not the Dock, and not where they set out from either: code knows the start, the
    # Narrator names the place gone beyond. Each stays only when nothing else is named: the reply is unclear.
    for passed in (behind, current_place) if isinstance(behind, str) else ():
        usable = [name for name in usable if name != passed] or usable
    return usable, sent


def interpret_wander(caller: Callable, dice, *, resident_id: str, character: dict, places: dict,
                     current_place: str | None, where_i_go: str, opening_or_action: str | None,
                     wandering_hint: dict | None, may_be_away: bool, candidates: list[dict],
                     resident_name: str | None = None, others: list[dict] | None = None, label: str | None = None,
                     block_text: dict | None = None,
                     beyond: Callable[[str], list[dict]] | None = None) -> dict[str, Any]:
    """Ask the private Narrator which listed places fit a wander, and roll one among them.

    Every option comes from `candidates` (see `reachable_places`), so the landing always holds.
    An empty list is an answer. One retry when it names something not listed or cannot be read; then
    `navigation_impasse`.

    `beyond` gives the candidates again with the places next to a named one added. When the words go past
    a place whose far side is not listed, the Narrator is asked once more with that ground on the list.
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
        OTHERS_KEY: others_tonight(current_place, others or []),
        "may_be_away": may_be_away,
        REACHABLE_KEY: candidates,
    }
    messages = [{"role": "system", "content": PROMPT.read_text(encoding="utf-8")},
                {"role": "user", "content": labels["wander_user_intro"] + "\n\n"
                 + json.dumps(payload, ensure_ascii=False, indent=1)}]
    label = label or f"narrator.navigation.opening.{resident_id}"
    response = caller(label, messages, schema)
    parsed = response.get("parsed")
    behind = parsed.get(LEFT_BEHIND) if isinstance(parsed, dict) and parsed.get(ON_THE_LAKESIDE) is not False else None
    if beyond and isinstance(behind, str) and behind in names and behind != current_place:
        wider = beyond(behind)
        if {c["place"] for c in wider} - set(names):
            result = interpret_wander(
                caller, dice, resident_id=resident_id, character=character, places=places, current_place=current_place,
                where_i_go=where_i_go, opening_or_action=opening_or_action, wandering_hint=wandering_hint,
                may_be_away=may_be_away, candidates=wider, resident_name=resident_name, others=others,
                label=f"{label}.beyond", block_text=block_text)
            result["wander"]["before_looking_beyond"] = parsed
            return result
    fitting, sent = _fitting(parsed, allowed, current_place)
    retried = None
    if isinstance(parsed, dict) and (parsed.get(ON_THE_LAKESIDE) is False or not fitting and sent == []):
        # Its own answer: the words reach for no corner of the lakeside. The Narrator takes them up.
        impasse = navigation_impasse(resident_id=resident_id, where_i_go=where_i_go, current_place=current_place,
                                     reason="no corner of the lakeside", candidates=candidates)
        impasse["wander"]["reply"] = parsed
        return impasse
    if not fitting:
        # {issue} carries back only what the reply sent as fitting_places, so the Narrator sees its own list.
        issue = "fitting_places: " + json.dumps(sent, ensure_ascii=False)
        messages = messages + [{"role": "assistant", "content": _reply_content(response)},
                               {"role": "user", "content": labels["wander_retry"].replace("{issue}", issue)}]
        response = caller(label, messages, schema)
        retried = {"first_reply": parsed, "issue": issue}
        parsed = response.get("parsed")
        fitting, sent = _fitting(parsed, allowed, current_place)
        if not fitting:
            impasse = navigation_impasse(resident_id=resident_id, where_i_go=where_i_go, current_place=current_place,
                                         reason="no listed place named after a retry", candidates=candidates)
            impasse["wander"]["retried"] = {**retried, "second_reply": parsed}
            return impasse
    landed = dice.wander_landing(resident_id, fitting, inputs={"where_i_go": where_i_go,
                                                               "current_place": current_place})
    roll = dice.log[-1]
    result = {
        "resolved_place": landed,
        "pull": parsed.get("pull") if isinstance(parsed.get("pull"), str) else None,
        "reason": parsed.get("reason") if isinstance(parsed.get("reason"), str) else None,
        "wander": {"landed": landed, REACHABLE_KEY: names, "fitting_places": fitting, LEFT_BEHIND: parsed.get(LEFT_BEHIND),
                   "roll": {"seq": roll.get("seq"), "kind": roll.get("kind"), "outcome": roll.get("outcome")}},
    }
    if retried:
        result["wander"]["retried"] = retried
    return result


def resolve_opening(caller: Callable, dice, *, resident_id: str, character: dict, places: dict,
                    current_place: str | None, where_i_go: str, opening_or_action: str | None = None,
                    wandering_hint: dict | None = None, may_be_away: bool = False,
                    descriptions: dict[str, str] | None = None, drawn_toward: str | None = None,
                    resident_name: str | None = None, others: list[dict] | None = None) -> dict[str, Any]:
    """Where an Opening takes the resident, read by the Narrator and landed by dice.

    `new_to_resident` is True when it landed in a place the resident did not know (not its
    starting place, the friend's place it is drawn toward, or one of its whereabouts): that is the
    resident's arrival somewhere unnamed, kept on its map afterwards. At an
    `impasse` there is no `resolved_place`.
    """
    candidates = reachable_places(character, places, current_place, descriptions=descriptions, mode="opening",
                                  include=(drawn_toward,) if drawn_toward else ())
    result = interpret_wander(caller, dice, resident_id=resident_id, character=character, places=places,
                              current_place=current_place, where_i_go=where_i_go,
                              opening_or_action=opening_or_action, wandering_hint=wandering_hint,
                              may_be_away=may_be_away, candidates=candidates, resident_name=resident_name, others=others)
    result["wander"]["new_to_resident"] = is_new_to(character, places, result["resolved_place"], current_place, drawn_toward)
    return {"intention": where_i_go, "how": "navigation call", **result}


def is_new_to(character: dict, places: dict, landed: str | None, *ordinary: str | None) -> bool:
    """Whether arriving at `landed` is arriving somewhere the resident does not know: not on its map, not
    one of its whereabouts, not away, and not one of the `ordinary` places named by the caller."""
    return (bool(landed) and landed not in {AWAY, *ordinary, *(character.get("whereabouts") or {})}
            and not wandering.is_known(character, places, landed))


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

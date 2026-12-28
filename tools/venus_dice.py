"""The dice: every roll the night makes, and a log of each one saved with its seed.

This module rolls and adds up. What a total *means* (the target a catch needs, how big the keen-on
bonus is, what holding is rolled against) is read from rules/dice.toml. A value left empty there is
not decided: the roll that needs it stops with DiceRuleMissing, naming the file and the key, rather
than inventing an answer.

Agreed rules this follows (docs/story-machinery.md, "Stats", "Rolls", "How a happening turns",
"Supporting cast"):
  - each roll is d20 + stat;
  - a good-at / poor-at that applies is an override: good at = max(v+2, +2), poor at = min(v-2, -2),
    very good / very poor the same with 4;
  - a condition that bears works as a temporary good-at or poor-at (prompts/conditions.toml);
  - rapport toward someone adds the holder's closeness to them;
  - a keyed-in resident catching from a neighbouring place rolls at -4 and catches at most the edge;
  - natural 20 and natural 1 are flagged;
  - contests: both roll, the higher wins, close is partway.

    python tools/venus_dice.py demo cat --seed 7     # a few sample rolls for one resident, with the log
"""
from __future__ import annotations

import argparse
import json
import logging
import random
import sys
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config  # noqa: E402

RULES_FILE = config.REPO / "rules" / "dice.toml"
EXCEPTION_KINDS = ("good_at", "very_good_at", "poor_at", "very_poor_at")
LINGER_TURN = "lingers into the next night"
MAX_HAPPENINGS = 6


def canonical_turn(turn: str | None) -> str | None:
    return LINGER_TURN if turn == "lingers past dawn" else turn


class DiceRuleMissing(LookupError):
    """A roll needs a value that rules/dice.toml leaves empty (not decided yet)."""


def load_rules(path: Path | None = None) -> dict:
    return tomllib.loads((path or RULES_FILE).read_text(encoding="utf-8"))


def rule(rules: dict, dotted: str) -> Any:
    """Read `a.b.c` from the rules; empty ("" or []) or missing means not decided, and stops the roll."""
    node: Any = rules
    for part in dotted.split("."):
        if not isinstance(node, dict) or part not in node:
            raise DiceRuleMissing(f"rules/dice.toml has no {dotted!r}. Add it once it is decided.")
        node = node[part]
    if node == "" or node == []:
        raise DiceRuleMissing(f"rules/dice.toml: {dotted!r} is not decided yet (empty). Set it there to use this roll.")
    return node


# ============================================================================
# Modifiers
# ============================================================================

def effective_stat_modifier(base_value: int, exception: str | None = None) -> int:
    """The agreed override rule: an exception replaces the stat, it does not dent it."""
    if exception is None:
        return base_value
    if exception == "good_at":
        return max(base_value + 2, 2)
    if exception == "very_good_at":
        return max(base_value + 4, 4)
    if exception == "poor_at":
        return min(base_value - 2, -2)
    if exception == "very_poor_at":
        return min(base_value - 4, -4)
    raise ValueError(f"Unknown stat exception kind: {exception!r}")


def roll_mood(weights: dict, tired_moods: dict | None, rng: random.Random) -> dict:
    """Tonight's starting mood by weight; after a late night, tired_moods multiplies the weights first."""
    tired = bool(tired_moods)
    used = {mood: w * (tired_moods.get(mood, 1) if tired else 1) for mood, w in weights.items()}
    moods = [m for m in used if used[m] > 0]
    mood = rng.choices(moods, weights=[used[m] for m in moods])[0]
    return {"mood": mood, "weights": used, "tired": tired}


@dataclass
class Applies:
    """One good-at or poor-at the narrator says applies, found on the sheet or in a condition."""
    kind: str        # good_at, very_good_at, poor_at, very_poor_at
    text: str        # the words, exactly as written in the source
    source: str      # "<resident>.toml stats.<stat>" or "condition <name>"


def find_applies(character: dict, stat: str, phrases: list[str], conditions: list[dict] | None = None) -> list[Applies]:
    """Turn the narrator's named phrases into exceptions, checked against the resident's own sheet.

    A phrase must match an entry under that stat, or a condition the resident carries; otherwise it
    is an error, so a roll can never use an exception the sheet does not have.
    """
    entries: dict[str, Applies] = {}
    stat_block = character["stats"][stat]
    for kind in EXCEPTION_KINDS:
        for text in stat_block.get(kind, []):
            entries[text] = Applies(kind, text, f"stats.{stat}")
    for cond in conditions or []:
        both = sum(bool(cond.get(kind)) for kind in EXCEPTION_KINDS) > 1   # its name alone would not say which way it bears
        for kind in EXCEPTION_KINDS:
            if cond.get(kind):
                # The rolled mood rides here too, marked `_mood` (prompts/moods.toml).
                source = f"{'mood' if cond.get('_mood') else 'condition'} {cond['name']}"
                applies = Applies(kind, cond[kind], source)
                entries[cond[kind]] = applies
                if not both:
                    entries[cond["name"]] = applies
    out = []
    for phrase in phrases:
        if phrase not in entries:
            known = ", ".join(repr(k) for k in entries) or "none"
            raise ValueError(f"{phrase!r} is not a good-at or poor-at for {stat} on this sheet or in its conditions (has: {known})")
        out.append(entries[phrase])
    return out


def stat_after_exceptions(rules: dict, base: int, applies: list[Applies]) -> int:
    if not applies:
        return base
    if len(applies) == 1:
        return effective_stat_modifier(base, applies[0].kind)
    how = rule(rules, "exceptions.when_several_apply")
    if how == "strongest":  # the one that moves the stat furthest from its value
        return max((effective_stat_modifier(base, a.kind) for a in applies), key=lambda v: abs(v - base))
    if how == "in_turn":  # each override applied to the result of the one before
        value = base
        for a in applies:
            value = effective_stat_modifier(value, a.kind)
        return value
    raise DiceRuleMissing(f"rules/dice.toml: exceptions.when_several_apply = {how!r} is not one this module knows (strongest, in_turn)")


# ============================================================================
# The roller and its log
# ============================================================================

@dataclass
class Roll:
    kind: str
    who: str
    stat: str | None
    natural: int | None
    base: int | None = None
    stat_used: int | None = None
    applies: list[dict] = field(default_factory=list)
    modifiers: dict[str, int] = field(default_factory=dict)
    total: int | None = None
    target: int | None = None
    margin: int | None = None
    outcome: str | None = None
    natural_20: bool = False
    natural_1: bool = False
    note: str = ""
    inputs: dict = field(default_factory=dict)

    def as_dict(self) -> dict:
        return {k: v for k, v in self.__dict__.items() if v not in (None, [], {}, "", False) or k in ("natural_20", "natural_1")}


def episode_sky(record: dict) -> dict:
    """Extract a complete sky roll, or nothing for legacy records."""
    phase, weather = record.get("time_of_day"), record.get("sky_weather")
    if not phase or not weather:
        return {}
    return {"time_of_day": phase, "venus_visible": phase != "deep_night", "sky_weather": weather}


class Dice:
    """One night's dice: a seeded generator and a log of every roll, in order."""

    def __init__(self, seed: int | None = None, rules: dict | None = None, characters: dict[str, dict] | None = None):
        self.seed = seed if seed is not None else random.randrange(10 ** 6)
        self.rng = random.Random(self.seed)
        self.rules = rules if rules is not None else load_rules()
        self.characters = characters or {}
        self.log: list[dict] = []

    # ---- bookkeeping ----
    def _record(self, roll: Roll) -> Roll:
        entry = roll.as_dict()
        entry["seq"] = len(self.log) + 1
        self.log.append(entry)
        return roll

    def save(self, path: Path, *, sky: dict | None = None) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"seed": self.seed, "rules_file": "rules/dice.toml", **(sky or {}), "rolls": self.log},
                                   ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    def d20(self) -> int:
        return self.rng.randint(1, 20)

    def record_place_glimpses(self, who: str, episode: int, glimpses: list[dict[str, str]],
                              count: int | None = None) -> None:
        """Record choices made independently of the main dice generator (`count`: how many were to be shown)."""
        self._record(Roll(kind="place glimpse", who=who, stat=None, natural=None, inputs={
            "episode": episode, "places_glimpsed": [
                {"place": item["place"], "clause": item["glimpse"]} for item in glimpses
            ], **({"count": count} if count is not None else {}),
        }))

    def record_wandering_hint(self, who: str, episode: int, roll: dict) -> None:
        """Record the opening's wandering-hint roll (its own generator, venus_wandering.roll_hint)."""
        self._record(Roll(kind="wandering hint", who=who, stat=None, natural=None, outcome="shown" if roll["shown"] else "not shown",
                          inputs={"episode": episode, **{k: roll[k] for k in ("chance", "eligible", "place", "from_place", "hint") if k in roll}}))

    def drift(self, who: str, place: str, beside: list[str], episode: int, round_num: int, one_in: int) -> str | None:
        """Whether the water carries a creature that chose to go nowhere (one chance in `one_in`), and to which place beside it.
        Its own generator, as for `place_becomes`."""
        if not beside:
            return None
        own = random.Random(f"drift:{self.seed}:{episode}:{round_num}:{who}")
        natural = own.randint(1, one_in)
        to = own.choice(beside) if natural == one_in else None
        self._record(Roll(kind="drift", who=who, stat=None, natural=natural, total=natural, target=one_in,
                          outcome=f"carried to {to}" if to else "stays", inputs={"place": place, "episode": episode, "round": round_num}))
        return to

    def place_becomes(self, who: str, place: str, episode: int, needs: int, *, event: str = "") -> bool:
        """Whether a place becomes something in this resident's own world as they arrive, or as
        `event` happens there. Its own generator, seeded from the
        night's seed, so the main dice are never drawn from and a night taken up again rolls the same."""
        natural = random.Random(":".join(["place arrival", str(self.seed), str(episode), who, place, *([event] if event else [])])).randint(1, 20)
        self._record(Roll(kind="place event" if event else "place arrival", who=who, stat=None, natural=natural, total=natural, target=needs,
                          outcome="becomes something" if natural >= needs else "stays as it is", inputs={"place": place, "episode": episode, **({"event": event} if event else {})}))
        return natural >= needs

    def meeting_becomes(self, who: str, kind: str, name: str, ident: str, episode: int, needs: int) -> bool:
        """The same for a thing or a happening as this resident meets it."""
        natural = random.Random(f"{kind} meeting:{self.seed}:{episode}:{who}:{ident}").randint(1, 20)
        self._record(Roll(kind=f"{kind} meeting", who=who, stat=None, natural=natural, total=natural, target=needs,
                          outcome="becomes something" if natural >= needs else "stays as it is", inputs={kind: name, "episode": episode}))
        return natural >= needs

    # ---- the core: d20 + stat ----
    def _stat_roll(self, kind: str, who: str, stat: str, *, applies: list[str] = (), conditions: list[dict] | None = None,
                   toward: str | None = None, extra: dict[str, int] | None = None, character: dict | None = None, lowest_of: int = 1) -> Roll:
        char = character or self.characters.get(who)
        if char is None:
            raise KeyError(f"No character file loaded for {who!r}")
        if stat not in char["stats"]:
            raise KeyError(f"{who} has no stat {stat!r}")
        base = int(char["stats"][stat]["value"])
        found = find_applies(char, stat, list(applies), conditions)
        stat_used = stat_after_exceptions(self.rules, base, found)
        modifiers = dict(extra or {})
        if toward is not None:
            if stat != "rapport":
                raise ValueError("Closeness adds only to rapport rolls toward someone")
            rel = char.get("relationships", {}).get(toward)
            if rel is None:
                raise KeyError(f"{who} has no relationship record for {toward!r}")
            modifiers[f"closeness toward {toward}"] = int(rel["closeness"])
        natural = min(self.d20() for _ in range(lowest_of))
        total = natural + stat_used + sum(modifiers.values())
        return Roll(kind=kind, who=who, stat=stat, natural=natural, base=base, stat_used=stat_used,
                    applies=[a.__dict__ for a in found], modifiers=modifiers, total=total,
                    natural_20=natural == 20, natural_1=natural == 1)

    # ---- catching (perception) ----
    def catch(self, who: str, *, keen_on: str = "no", from_neighbour: bool = False, applies: list[str] = (),
              conditions: list[dict] | None = None, what: str = "", departure_of: str | None = None) -> Roll:
        """What a resident catches of one thing reaching it: "full", "edge" or "nothing".

        `departure_of` marks the roll an engrossed resident makes to notice a housemate leaving
        (rules/dice.toml [departures]); "edge" or better means they noticed.
        """
        extra = {}
        bonus = rule(self.rules, f"catching.keen_on.{keen_on}")
        if bonus:
            extra[f"keen on ({keen_on})"] = int(bonus)
        if from_neighbour:
            extra["from a neighbouring place"] = int(rule(self.rules, "catching.neighbour_modifier"))
        r = self._stat_roll("catching", who, "perception", applies=applies, conditions=conditions, extra=extra)
        full_at, edge_at = int(rule(self.rules, "catching.full_at")), int(rule(self.rules, "catching.edge_at"))
        if r.total >= full_at and not from_neighbour:
            r.outcome, r.target = "full", full_at
        elif r.total >= edge_at:
            r.outcome, r.target = "edge", edge_at
        else:
            r.outcome, r.target = "nothing", edge_at
        r.margin = r.total - r.target
        if from_neighbour:
            r.note = "from a neighbouring place: the edge at most"
        r.inputs = {"keen_on": keen_on, "from_neighbour": from_neighbour, "what": what}
        if departure_of is not None:
            r.inputs["departure_of"] = departure_of
        return self._record(r)

    def notice_own_part(self, who: str, *, applies: list[str] = (), conditions: list[dict] | None = None, what: str = "") -> Roll:
        """Whether a creature notices what one of its own parts has been at: "noticed" or "not yet"."""
        r = self._stat_roll("noticing its own part", who, "perception", applies=applies, conditions=conditions)
        r.target = int(rule(self.rules, "own_parts.noticed_at"))
        r.margin = r.total - r.target
        r.outcome = "noticed" if r.margin >= 0 else "not yet"
        r.inputs = {"what": what}
        return self._record(r)

    def know_by_touch(self, who: str, senses: int, *, applies: list[str] = (), conditions: list[dict] | None = None, what: str = "") -> Roll:
        """Whether a creature that touches or tastes a thing, without looking, knows what it is: "known" or "not known"."""
        extra = {"touch and taste together": int(rule(self.rules, "own_parts.both_senses"))} if senses > 1 else None
        r = self._stat_roll("knowing by touch", who, "perception", applies=applies, conditions=conditions, extra=extra)
        r.target = int(rule(self.rules, "own_parts.known_at"))
        r.margin = r.total - r.target
        r.outcome = "known" if r.margin >= 0 else "not known"
        r.inputs = {"what": what}
        return self._record(r)

    # ---- holding (nerve) ----
    def hold(self, who: str, *, applies: list[str] = (), conditions: list[dict] | None = None, what: str = "") -> Roll:
        """Whether a resident's nerve holds when something happens to it: "held" or "reaction"."""
        r = self._stat_roll("holding", who, "nerve", applies=applies, conditions=conditions)
        r.target = int(rule(self.rules, "holding.target"))
        r.margin = r.total - r.target
        r.outcome = "held" if r.margin >= 0 else "reaction"
        r.inputs = {"what": what}
        return self._record(r)

    # ---- attempting ----
    def attempt(self, who: str, stat: str, difficulty: str, *, applies: list[str] = (), conditions: list[dict] | None = None,
                toward: str | None = None, what: str = "") -> Roll:
        """A resident tries something uncertain. The narrator names a step on the ladder."""
        ladder = rule(self.rules, "attempt.ladder")
        if difficulty not in ladder:
            raise ValueError(f"{difficulty!r} is not on the ladder in rules/dice.toml: {', '.join(ladder)}")
        r = self._stat_roll("attempting", who, stat, applies=applies, conditions=conditions, toward=toward)
        r.target = int(ladder[difficulty])
        r.margin = r.total - r.target
        if r.natural_20:
            r.outcome = "critical success"
            r.note = "natural 20 — a stroke of grace: works cleanly, and something extra or quietly wonderful comes of it"
        elif r.natural_1:
            r.outcome = "critical failure"
            r.note = "natural 1 — a harmless, comic mishap: goes distinctly sideways in a funny or awkward way, with zero real harm"
        else:
            r.outcome = self.band(r.margin)
        r.inputs = {"difficulty": difficulty, "what": what}
        return self._record(r)

    def signal(self, who: str, toward: str, *, known_well: bool = False, applies: list[str] = (), conditions: list[dict] | None = None, what: str = "",
               mystery: str | None = None) -> Roll:
        """How clearly one resident's gesture comes across to another. Closeness adds to the roll, so closer friends
        are clearer, but a low enough natural roll goes astray between anyone (rules/dice.toml [between_residents]).
        `known_well`: housemates, or two who have learned each other's ways. `applies`: what on its sheet always bears on this.
        `mystery`: a piece of a vision it means to share, for the record. The hard roll was for the vision (venus_reaches)."""
        known = toward in (self.characters.get(who) or {}).get("relationships", {})
        closeness = int(self.characters[who]["relationships"][toward].get("closeness", 0)) if known else 0
        step = "close" if known_well or closeness >= 2 else "closeness_1" if closeness == 1 else "strangers"
        r = self._stat_roll("signalling", who, "rapport", applies=applies, conditions=conditions, toward=toward if known else None)
        r.target = int(rule(self.rules, f"between_residents.{step}"))
        r.margin = r.total - r.target
        if r.natural_20:
            r.outcome, r.note = "critical success", "natural 20 — a stroke of grace: works cleanly, and something extra or quietly wonderful comes of it"
        elif r.natural_1:
            r.outcome, r.note = "critical failure", "natural 1 — a harmless, comic mishap: goes distinctly sideways in a funny or awkward way, with zero real harm"
        else:
            r.outcome = self.band(r.margin)
            if r.margin >= 0 and r.natural <= int(rule(self.rules, "between_residents.always_astray_at")):
                r.outcome, r.note = self.band(-1), "even close friends miss each other now and then"
        r.inputs = {"difficulty": step, "what": what, **({"mystery": mystery} if mystery else {})}
        return self._record(r)

    def venus_reaches(self, who: str, *, applies: list[str] = (), conditions: list[dict] | None = None) -> Roll:
        """Whether Venus reaches a creature with a vision this turn: "reached" or "not this time". Two dice, keeping the lower."""
        r = self._stat_roll("a vision from Venus", who, "rapport", applies=applies, conditions=conditions, lowest_of=2)
        r.target = int(rule(self.rules, "between_residents.mystery"))
        r.margin = r.total - r.target
        r.outcome = "reached" if r.margin >= 0 else "not this time"
        return self._record(r)

    def band(self, margin: int) -> str:
        extra_at = int(rule(self.rules, "attempt.bands.extra_at"))
        partway_down_to = int(rule(self.rules, "attempt.bands.partway_down_to"))
        if margin >= extra_at:
            return "works, with something extra"
        if margin >= 0:
            return "works"
        if margin >= partway_down_to:
            return "partway, or at a price"
        return "goes differently"

    # ---- contests ----
    def contest(self, a: dict, b: dict, *, what: str = "") -> dict:
        """Two bodies contest: each side is {"who", "stat", "applies"?, "conditions"?, "toward"?}."""
        close_within = int(rule(self.rules, "contest.close_within"))
        rolls = []
        for side in (a, b):
            r = self._stat_roll("contest", side["who"], side["stat"], applies=side.get("applies", ()),
                                conditions=side.get("conditions"), toward=side.get("toward"))
            rolls.append(r)
        gap = rolls[0].total - rolls[1].total
        if abs(gap) <= close_within:
            outcome, winner = "partway", None
        else:
            winner = a["who"] if gap > 0 else b["who"]
            outcome = f"{winner} wins"
        for r in rolls:
            r.outcome = outcome
            r.margin = gap if r.who == a["who"] else -gap
            r.inputs = {"what": what, "against": b["who"] if r.who == a["who"] else a["who"]}
            self._record(r)
        return {"outcome": outcome, "winner": winner, "gap": abs(gap), "rolls": rolls}

    # ---- unweighted and weighted picks ----
    def _pick(self, kind: str, who: str, weights: dict[str, float], note: str = "", inputs: dict | None = None) -> str:
        options = [k for k, w in weights.items() if w > 0]
        if not options:
            raise ValueError(f"No option with a weight above 0 for {kind} ({who})")
        choice = self.rng.choices(options, weights=[weights[k] for k in options])[0]
        self._record(Roll(kind=kind, who=who, stat=None, natural=None, outcome=choice, note=note,
                          inputs=dict(inputs or {}, weights=weights)))
        return choice

    def wander_landing(self, who: str, fitting_places: list[str], *, inputs: dict | None = None) -> str:
        """Where a wander lands: an even pick among the places the Narrator named as fitting (brief 24 §2)."""
        if not fitting_places:
            raise ValueError(f"No fitting place to land {who}'s wander in")
        inputs = {**(inputs or {}), "fitting_places": list(fitting_places)}
        if len(fitting_places) == 1:
            # Nothing to choose between: logged, but no draw, so the night's other dice are unchanged.
            self._record(Roll(kind="wander landing", who=who, stat=None, natural=None, outcome=fitting_places[0],
                              note="only one fitting place", inputs=inputs))
            return fitting_places[0]
        return self._pick("wander landing", who, {place: 1.0 for place in fitting_places}, inputs=inputs)

    def mood(self, who: str, weights: dict, tired_moods: dict | None = None) -> dict:
        """Tonight's starting mood; after a late night, tired_moods multiplies the weights first."""
        rolled = roll_mood(weights, tired_moods, self.rng)
        self._record(Roll(kind="mood", who=who, stat=None, natural=None, outcome=rolled["mood"],
                          note="tired" if rolled["tired"] else "", inputs={"weights": rolled["weights"]}))
        return rolled

    def turn(self, happening: str, *, exclude=(), round_num: int | None = None) -> str:
        """How a happening turns this round (or at the end, for one nobody engaged with)."""
        excluded = {canonical_turn(turn) for turn in exclude}
        weights = {canonical_turn(k): float(v) for k, v in rule(self.rules, "turns").items()
                   if canonical_turn(k) not in excluded}
        return self._pick("turn", happening, weights,
                          inputs={"excluded": sorted(excluded), "round": round_num})

    def roll_episode_sky(self, *, late_night: bool = False, previous_weather: str | None = None,
                         recent_weathers: tuple | list = ()) -> dict:
        tilt = "late_night" if late_night else "normal"
        phase = self._pick("time_of_day", "episode", rule(self.rules, f"time_of_day.{tilt}"),
                           inputs={"late_night": late_night})
        excluded = set(recent_weathers)
        if previous_weather is not None:
            excluded.add(previous_weather)
        weights = {k: v for k, v in rule(self.rules, "sky_weather").items() if k not in excluded}
        if not weights and previous_weather is not None:
            weights = {k: v for k, v in rule(self.rules, "sky_weather").items() if k != previous_weather}
        weather = self._pick("sky_weather", "episode", weights,
                             inputs={"previous_weather": previous_weather, "recent_weathers": list(recent_weathers)})
        return episode_sky({"time_of_day": phase, "sky_weather": weather})

    def starting_places(self, places: list[str], *, recent_places: list[str] = (),
                        count: int | None = None) -> list[str]:
        """Roll distinct starting places, lifting cooldown if it covers the eligible map."""
        if count is None:
            count = rule(self.rules, "starting_places.count")
        if count <= 0:
            return []
        settings = rule(self.rules, "starting_places")
        excluded = settings.get("exclude", [])
        overrides = settings.get("weights", {})
        default_weight = rule(self.rules, "starting_places.default_weight")
        weights = {place: overrides.get(place, default_weight) for place in places if place not in excluded}
        eligible = {place: weight for place, weight in weights.items() if weight > 0}
        weights = {place: weight for place, weight in eligible.items() if place not in recent_places} or eligible
        capped = min(count, MAX_HAPPENINGS, len(weights))
        if capped < count:
            logging.getLogger(__name__).warning("Capped starting-place roll count from %s to %s", count, capped)
        inputs = {"recent_places": list(recent_places), "excluded": list(excluded),
                  "requested_count": count, "count": capped}
        rolled = []
        for _ in range(capped):
            place = self._pick("starting_place", "diviner", weights.copy(), inputs=inputs)
            rolled.append(place)
            del weights[place]
        return rolled

    def evening_order(self, residents: list[str]) -> list[str]:
        order = list(residents)
        self.rng.shuffle(order)
        self._record(Roll(kind="evening order", who="all", stat=None, natural=None, outcome=" → ".join(order),
                          inputs={"residents": list(residents)}))
        return order

    def whereabouts(self, who: str, *, calling: list[str] = (), character: dict | None = None) -> str:
        """Where a supporting resident is tonight, or "away". A happening calling to it doubles its odds there."""
        char = character or self.characters.get(who)
        weights = dict(char["whereabouts"])
        mult = float(rule(self.rules, "whereabouts.calling_multiplier"))
        for place in calling:
            if place not in weights:
                raise ValueError(f"{place!r} is not in {who}'s whereabouts range: {', '.join(weights)}")
            weights[place] = weights[place] * mult
        return self._pick("whereabouts", who, weights, inputs={"calling": list(calling)})

    def draw_in(self, who: str, toward: str, *, character: dict | None = None) -> bool:
        """Once a relationship has grown, whether `who` is drawn toward `toward` tonight."""
        char = character or self.characters.get(who)
        closeness = int(char["relationships"][toward]["closeness"])
        if closeness < 1:
            raise ValueError(f"{who}'s closeness toward {toward} is {closeness}: a draw-in roll needs +1 or more")
        chance = float(rule(self.rules, f"draw_in.chance_by_closeness.{closeness}"))
        if not 0 <= chance <= 1:
            raise ValueError(f"rules/dice.toml: draw_in chance for closeness {closeness} must be from 0 to 1, got {chance}")
        draw = self.rng.random()
        drawn = draw < chance
        self._record(Roll(kind="draw-in", who=who, stat=None, natural=None, outcome="drawn" if drawn else "not drawn",
                          inputs={"toward": toward, "closeness": closeness, "chance": chance, "drew": round(draw, 4)}))
        return drawn


# ============================================================================
# Demo
# ============================================================================

def _try(label: str, fn) -> None:
    try:
        r = fn()
        print(f"  {label:42} {r.outcome if isinstance(r, Roll) else r}")
    except DiceRuleMissing as exc:
        print(f"  {label:42} not rolled: {exc}")


def cmd_demo(args) -> int:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import venus_context as vctx  # noqa: E402 (only the demo needs the story files)
    shared, characters = vctx.load_characters(config.story_paths()["worldbuilding"])
    conditions = vctx.load_conditions()
    who = args.resident
    if who not in characters:
        raise SystemExit(f"Unknown resident {who!r}; available: {', '.join(sorted(characters))}")
    dice = Dice(args.seed, characters=characters)
    char = characters[who]
    print(f"Dice seed {dice.seed}, rules from {RULES_FILE.relative_to(config.REPO)}")
    _try("mood", lambda: dice.mood(who, char["moods"])["mood"])
    _try("evening order", lambda: " → ".join(dice.evening_order(["cat", "octopus", "inkblob"])))
    _try("attempt: nimbleness, hard", lambda: dice.attempt(who, "nimbleness", "hard"))
    _try("attempt while tired (condition bears)", lambda: dice.attempt(who, "wits", "ordinary", applies=["tired"], conditions=[conditions["tired"]]))
    _try("catching", lambda: dice.catch(who, keen_on="yes"))
    _try("holding", lambda: dice.hold(who))
    _try("turn of a happening", lambda: dice.turn("happening 1"))
    if "whereabouts" in char:
        _try("whereabouts", lambda: dice.whereabouts(who))
    if args.save:
        out = config.REPO / "private" / "diagnostics" / "dice" / f"demo-{who}-{dice.seed}.json"
        dice.save(out)
        print(f"Log: {out}")
    else:
        print(json.dumps(dice.log, ensure_ascii=False, indent=1))
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("demo", help="a few sample rolls for one resident")
    p.add_argument("resident")
    p.add_argument("--seed", type=int)
    p.add_argument("--save", action="store_true", help="write the log to private/diagnostics/dice/ instead of printing it")
    args = parser.parse_args(argv)
    return cmd_demo(args)


if __name__ == "__main__":
    sys.exit(main())

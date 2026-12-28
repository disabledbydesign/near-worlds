"""What a place, thing or happening is in one resident's own world, in six steps (the version the Human approved).

1 relationships | 2 landscape and the creature's own life | 3 two webs meet | 4 choose what each thing is made from |
5 transform, one line a call and with no opening | 6 gather. Everything a call reads is handed in; nothing here
looks at the story folder. The wording lives in prompts/world-building/worlding/ and is changed only by the Human.
Before cutting or changing a question, read what it is for: docs/worlding-why-each-question.md. Some answers are read by no
later step on purpose.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Callable

import config
import venus_relationships as vrel

PROMPTS = config.REPO / "prompts" / "world-building" / "worlding"
T = vrel.TEXT
AGAIN = 2  # how many more times a line is asked for when a resident became the thing or the answer was cut off
IN_THIS = {"place": "in this place", "thing": "around this thing", "happening": "during this happening"}
HOW_PLACED = {"place": "what it lies beside or between, what it opens onto, and how one gets through"}
HOW_FOUND = "what place it is in, what lies around it, and how one comes upon it"
NAMED = ("relationship", "what_can_be_sensed", "what_they_sense", "how_it_reaches_the_body", "affordances", "mattering", "what_remains_true")
MET = ("how_you_know", "how_they_entangle", "how_it_manifests", "how_you_know_residents", "known_connections_residents",
       "how_you_know_other", "known_connections_other")
REMINDS = ("who_it_reminds_them_of", "what_it_reminds_them_of")
JOBS = (("What gives it form", ("own_life", "how_it_holds_there", "known_connections_residents", "known_connections_other")),
        ("What must stay true", ("mattering", "what_remains_true")),
        ("How it feels", ("what_they_sense", "how_it_reaches_the_body", "how_it_manifests")),
        ("What it does", ("how_they_entangle", "affordances")))
CHOOSE = ("takes_its_form_from", "where_it_fits")
TURN = ("relationship_transformation", "thing_transformation", "what_this_is")
FEW = ("relationship", "mattering", "what_remains_true", "affordances")
Made = tuple[str, dict, Callable[[dict], list[str]]]  # what to ask, the shape of the answer, what is wrong with one


def lowered(name: str) -> str:
    return name[0].lower() + name[1:] if name.startswith("The ") else name


def plain(text: str, called: dict[str, str]) -> str:
    """No place goes by its proper name: "The Dock" is "the dock", with a capital only where a sentence begins."""
    for name in sorted(called, key=len, reverse=True):
        def said(m: re.Match) -> str:
            begins = re.search(r"(^|\n|[.!?] |^- |\n- )$", m.string[max(0, m.start() - 3):m.start()])
            return called[name][:1].upper() + called[name][1:] if begins else called[name]
        text = re.sub(rf"\b[Tt]he {re.escape(name.removeprefix('The '))}\b", said, text)
    return text


def called(places_toml: dict) -> dict[str, str]:
    """What each place is called in these prompts: `called` in places.toml, or its own name in small letters."""
    return {name: held.get("called") or name.lower() for name, held in places_toml.items() if not name.startswith("_")}


def _numbered(count: int) -> dict:
    return {"type": "integer", "enum": list(range(1, count + 1))}


def _once(count: int, key: str) -> Callable[[dict], list[str]]:
    return lambda reply: [] if [row["number"] for row in reply[key]] == list(range(1, count + 1)) else [f"`{key}`: each number once, in order"]


def _fine(reply: dict) -> list[str]:
    return []


def _told(item: dict, fields: tuple[str, ...]) -> str:
    return "\n".join(f"   - `{name}`: {item[name]}" for name in fields)


@dataclass
class Worlding:
    kind: str
    entity: str                   # what step 1 calls it: "The Garden Terrace", or "this place" for one without a name
    lines: list[str]
    name: str                     # "the Cat"
    map_lines: list[str]          # where it is, one fact a line
    body_and_temperament: list[str]
    connected: dict[str, list[str]]  # places, residents, other: lines beginning "- "
    already: list[str]
    mood: str
    company: str
    become: dict[str, str] = field(default_factory=dict)  # what the places next to it already are for this resident
    farther: dict[str, str] = field(default_factory=dict)  # what places farther off already are for them, for the last step's map
    within_reach: list[str] = field(default_factory=list)  # small things a part of this body could be touching there

    def __post_init__(self) -> None:
        creature = self.name.removeprefix("the ").lower()
        article = "an" if creature[0] in "aeiou" else "a"
        self.life = f"in_{article}_{creature}_life"
        self.words = {"kind": self.kind, "entity": self.entity, "name": self.name, "Name": self.name[0].upper() + self.name[1:],
                      "in_this": IN_THIS[self.kind], "in_a_life": self.life, "a_creature": f"{article} {creature}",
                      "the_creature": f"the {creature}"}

    def prompt(self, file: str, **more: str) -> str:
        values = {**self.words, **more}
        # One pass, so nothing in a record can be taken for a placeholder.
        return re.sub(r"\{(\w+)\}", lambda m: values[m.group(1)], (PROMPTS / f"{file}.md").read_text(encoding="utf-8").strip())

    def heading(self, number: int, item: dict) -> str:
        return f"{number}. {f'(this {self.kind} as a whole) ' if item['is'] == 'whole' else ''}{item['relationship']}"

    # 1
    def relationships(self) -> Made:
        count, say = len(self.lines), {"how_you_know": T, **{name: T for name in NAMED}}

        def own(number: int) -> dict:
            one = {"type": "array", "items": {"type": "integer", "enum": [number]}, "minItems": 1, "maxItems": 1}
            return vrel.obj({"lines": one, **say})
        several = {"type": "array", "items": _numbered(count), "minItems": 2}
        schema = {f"line_{number}": own(number) for number in range(1, count + 1)}
        return (self.prompt("1-relationships", numbered_description="\n".join(f"{n}. {line}" for n, line in enumerate(self.lines, 1))),
                vrel.obj({**schema, "the_whole": vrel.obj(say), "groups": vrel.rows({"lines": several, **say})}), _fine)

    def in_order(self, reply: dict, drop_repeats: bool = True) -> list[dict]:
        """Each line, then the groups the model chose, then the whole. A group of every line is the whole again, and
        the same group twice is one group."""
        count, groups = len(self.lines), []
        for group in ({**g, "lines": sorted(set(g["lines"])), "is": "group"} for g in reply["groups"]):
            if not drop_repeats or len(group["lines"]) < count and group["lines"] not in [held["lines"] for held in groups]:
                groups.append(group)
        return [*({**reply[f"line_{number}"], "is": "line"} for number in range(1, count + 1)), *groups,
                {"lines": list(range(1, count + 1)), **reply["the_whole"], "is": "whole"}]

    # 2
    def landscape(self, items: list[dict]) -> Made:
        *most, last = list(self.become) or [""]
        names = " and ".join(part for part in (", ".join(most), last) if part)
        already = "".join(["## What the places next to it already are for ", self.name, "\n\n",
                           "\n".join(f"- {place}: {text}" for place, text in self.become.items()), "\n\n"]) if self.become else ""
        text = self.prompt(
            "2-landscape-and-life", map_lines="\n".join(self.map_lines), how_placed=HOW_PLACED.get(self.kind, HOW_FOUND),
            relationships="\n\n".join(self.heading(n, item) + "\n" + _told(item, NAMED[1:]) for n, item in enumerate(items, 1)),
            neighbours_already=already,
            neighbour_questions=self.prompt("2-when-a-neighbour-has-become-something", neighbour_names=names) + "\n" if already else "")
        row = {"number": _numbered(len(items)), self.life: T, "how_it_holds_there": T}
        return (text, vrel.obj({"where_it_sits": T, **({"known_connections_places": T} if already else {}),
                                "relationships": vrel.rows(row, minItems=len(items), maxItems=len(items))}), _once(len(items), "relationships"))

    # 3
    def two_webs(self, items: list[dict]) -> Made:
        shown = [{**item, "in_their_own_life": item["own_life"]} for item in items]
        fields = (*NAMED[1:], "in_their_own_life", "how_it_holds_there")
        text = self.prompt(
            "3-two-webs-meet", relationships="\n\n".join(self.heading(n, item) + "\n" + _told(item, fields) for n, item in enumerate(shown, 1)),
            comes_to="comes to a place" if self.kind == "place" else f"meets a {self.kind}", mood=self.mood, company=self.company,
            body_and_temperament="\n".join(f"- {line}" for line in self.body_and_temperament),
            connected_places="\n".join(self.connected["places"]) or "- None yet.",
            connected_residents="\n".join(self.connected["residents"]) or "- Nobody yet.",
            connected_other="\n".join(self.connected["other"]) or "- Nothing yet.",
            already_done_here="\n".join(self.already))
        row = {"number": _numbered(len(items)), **{name: T for name in MET}}
        return (text, vrel.obj({"relationships": vrel.rows(row, minItems=len(items), maxItems=len(items)), **{name: T for name in REMINDS}}),
                _once(len(items), "relationships"))

    # 4
    def choose(self, items: list[dict], land: dict, met: dict) -> Made:
        rows = [{**item, **row} for item, row in zip(items, met["relationships"])]
        parts, whole, beside = [row for row in rows if row["is"] != "whole"], rows[-1], land.get("known_connections_places")

        def told(row: dict, first: str) -> str:
            return first + "\n\n" + "\n\n".join(
                f"{job}:\n" + "\n".join(f"- `{self.life if name == 'own_life' else name}`: {row[name]}" for name in fields) for job, fields in JOBS)
        text = "\n".join([f"# This {self.kind} as a whole", "", "Where it is among the places around it:", f"- `where_it_sits`: {land['where_it_sits']}",
                          *([f"- `known_connections_places`: {beside}"] if beside else []), "", told(whole, f"`relationship`: {whole['relationship']}"), "",
                          "Who and what it brings to mind:", *(f"- `{name}`: {met[name]}" for name in REMINDS), "",
                          f"# The relationships that make up this {self.kind}", "",
                          "\n\n".join(told(row, f"## {n}\n\n`relationship`: {row['relationship']}") for n, row in enumerate(parts, 1))])
        use = f" The places next to this one already are something for {self.name}: this {self.kind} belongs to the same landscape." if beside else ""
        row = {"number": _numbered(len(parts)), **{name: T for name in CHOOSE}}
        return (self.prompt("4-choose", everything_so_far=text, neighbours_named=", `known_connections_places`" if beside else "", neighbours_use=use),
                vrel.obj({"what_it_is": T, "each_thing": vrel.rows(row, minItems=len(parts), maxItems=len(parts))}), _once(len(parts), "each_thing"))

    # 5
    def transform(self, item: dict, picked: dict) -> Made:
        number = picked["number"]
        text = self.prompt("5-transform-one-line", number=str(number), four_answers="\n".join(f"- `{name}`: {item[name]}" for name in FEW),
                           takes_its_form_from=picked["takes_its_form_from"])
        row = {"number": {"type": "integer", "enum": [number]}, **{name: T for name in TURN}}
        return text, vrel.obj({"each_thing": vrel.rows(row, minItems=1, maxItems=1)}), _fine

    # 6
    def gather(self, whole: str, things: list[dict], land: dict) -> Made:
        """The parts become one, on the whole map: what every changed place already is for them, and how this one fits there."""
        already = "".join(f"## What {which} already are for {self.name}\n\n" + "\n".join(f"- {place}: {text}" for place, text in held.items()) + "\n\n"
                          for which, held in (("the places around it", self.become), ("places farther off", self.farther)) if held)
        fits = "\n".join(f"- `{name}`: {land[name]}" for name in ("where_it_sits", *(["known_connections_places"] if self.become else [])))
        told = "\n\n".join(f"## {thing['number']}\n\n" + "\n".join(f"- `{name}`: {thing[name]}" for name in CHOOSE + TURN) for thing in things)
        return self.prompt("6-gather", what_it_is=whole, things=told, map_lines="\n".join(self.map_lines), places_already=already, how_it_fits=fits), vrel.obj({"what_it_has_become": T}), _fine

    # 7, only for a body whose parts reach for things by themselves
    def reach(self, become: str, things: list[dict]) -> Made:
        told = "\n".join(f"{thing['number']}. {thing['thing_transformation']}" for thing in things)
        text = self.prompt("7-within-reach", what_it_has_become=become, things=told, within_reach="\n".join(f"{n}. {x}" for n, x in enumerate(self.within_reach, 1)))
        count = len(self.within_reach)
        return (text, vrel.obj({"within_reach": vrel.rows({"number": _numbered(count), "what_it_is_now": T}, minItems=count, maxItems=count)}),
                _once(count, "within_reach"))

    def write(self, ask: Callable[[str, bool, Made], dict], wrong: Callable[[dict], list[str]] = lambda answer: [],
              drop_repeats: bool = True) -> dict[str, Any]:
        """`ask(step, with_opening, made)` gives the model's reply. `wrong(answer)` says what is amiss with a transformed line."""
        items = self.in_order(ask("1", True, self.relationships()), drop_repeats)
        land = ask("landscape", True, self.landscape(items))
        items = [{**item, "own_life": row[self.life], "how_it_holds_there": row["how_it_holds_there"]} for item, row in zip(items, land["relationships"])]
        met = ask("2", True, self.two_webs(items))
        chosen = ask("choose", True, self.choose(items, land, met))
        things = []
        for item, picked in zip(items, chosen["each_thing"]):
            for time in range(AGAIN + 1):
                step = f"turn-{picked['number']}" + (f"-again-{time}" if time else "")
                made = ask(step, False, self.transform(item, picked))["each_thing"][0]
                amiss = wrong(made)
                if not amiss:
                    break
            things.append({**picked, **made, "lines": item["lines"], **({"asked_again": time} if time else {}), **({"still_amiss": amiss} if amiss else {})})
        become = ask("gather", True, self.gather(chosen["what_it_is"], things, land))["what_it_has_become"]
        written = {"where_it_sits": land["where_it_sits"], **({"known_connections_places": land["known_connections_places"]} if self.become else {}),
                "relationships": [{name: row[name] for name in ("number", "how_you_know", "how_they_entangle", "how_it_manifests")} for row in met["relationships"]],
                "what_it_is": chosen["what_it_is"], "each_thing": things,
                "what_it_has_become": become}
        if self.within_reach:
            try:
                now = ask("reach", False, self.reach(become, things))["within_reach"]
                written["within_reach"] = {was: row["what_it_is_now"].strip().rstrip(".") for was, row in zip(self.within_reach, now)}
            except vrel.CallFailed:   # its parts then go without a thing to touch, rather than back to what was there before
                written["within_reach"] = {}
        return written

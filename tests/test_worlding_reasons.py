"""Every question the six steps ask has its reason written down, so nobody cuts one without knowing what it is for."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import venus_worlding as vworld

DOC = Path(__file__).resolve().parents[1] / "docs" / "worlding-why-each-question.md"


def asked() -> dict[int, set[str]]:
    """The fields each step asks for, from the shapes of its answers."""
    w = vworld.Worlding(kind="place", entity="this place", lines=["One.", "Two."], name="the Cat", map_lines=[], body_and_temperament=[],
                        connected={"places": [], "residents": [], "other": []}, already=[], mood="", company="", become={"the porch": "A sill."}, within_reach=["a jar"])
    item = {name: "x" for name in (*vworld.NAMED, "own_life", "how_it_holds_there")} | {"is": "line", "lines": [1]}
    items = [item, {**item, "is": "whole"}]
    met = {"relationships": [{name: "x" for name in vworld.MET}] * 2, **{name: "x" for name in vworld.REMINDS}}
    picked = {"number": 1, **{name: "x" for name in vworld.CHOOSE}}
    steps = [w.relationships(), w.landscape(items), w.two_webs(items), w.choose(items, {"where_it_sits": "x"}, met), w.transform(item, picked),
             w.gather("x", [turned := {**picked, **{name: "x" for name in vworld.TURN}}], {"where_it_sits": "x", "known_connections_places": "x"}), w.reach("x", [turned])]
    holders = {"number", "relationships", "each_thing", "groups", "the_whole", "line_1", "line_2", "within_reach"}  # they hold answers and ask nothing

    def names(shape: dict) -> set[str]:
        inside = shape.get("properties") or {}
        return set(inside) | {name for held in [*inside.values(), *([shape["items"]] if "items" in shape else [])] for name in names(held)}
    return {n: {"in_a_life" if name == w.life else name for name in names(schema) - holders} for n, (_, schema, _) in enumerate(steps, 1)}


def test_every_question_has_its_reason_and_no_reason_is_for_a_question_that_is_gone():
    parts = re.split(r"^## (\d)\. .*$", DOC.read_text(encoding="utf-8"), flags=re.M)
    written = {int(n): set(re.findall(r"^\| `(\w+)`", text.split("\n## ")[0], flags=re.M)) for n, text in zip(parts[1::2], parts[2::2])}
    assert written == asked(), f"Bring {DOC.name} up to date: what is each question for, and what was seen when it was tried?"

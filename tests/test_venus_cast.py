"""What a creature is comes from its sheet, whatever it is called."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import venus_cast as cast  # noqa: E402
import venus_context as context  # noqa: E402
import venus_night as night  # noqa: E402


def test_nature_is_read_from_what_a_sheet_holds_or_says():
    house = cast.nature_of({"moods": {}})
    assert house["lives_here"] and not house["knows_only_the_deep"] and not house["takes_shapes"]
    deep = cast.nature_of({"whereabouts": {"The Deep": 3, "away": 7}})
    assert deep["knows_only_the_deep"] and deep["sends_signals"] and not deep["lives_here"]
    assert not cast.nature_of({"whereabouts": {"The Deep": 3, "The Dock": 1, "away": 7}})["knows_only_the_deep"]
    assert cast.nature_of({"body": {"form_vocabulary": []}})["takes_shapes"]
    assert cast.nature_of({"whereabouts": {"The Dock": 1}, "nature": {"sends_signals": True}})["sends_signals"]


def test_a_creature_nobody_has_met_is_treated_by_its_nature(monkeypatch):
    monkeypatch.setattr(cast, "_known", {})
    cast.learn({"blind-eel": {"whereabouts": {"The Deep": 1, "away": 1}}, "wax-moth": {"body": {"form_vocabulary": ["a folded leaf"]}}})
    assert "deep_signal" in night.journal_schema("blind-eel")["properties"]
    assert "deep_signal" not in night.journal_schema("wax-moth")["properties"]
    audiences = context.tomllib.loads((context.PROMPTS / "context-map.toml").read_text(encoding="utf-8"))["audiences"]
    tags = lambda who: context.compute_effective_audience("resident", who, [], audiences)
    assert "deep_resident" in tags("blind-eel") and not {"study_resident", "surface_world"} & tags("blind-eel")
    assert {"study_resident", "surface_world"} <= tags("wax-moth") and "deep_resident" not in tags("wax-moth")
    assert cast.signaller(["wax-moth", "blind-eel"]) == "blind-eel" and cast.signaller(["wax-moth"]) is None


def test_the_engine_decides_nothing_by_a_creatures_name():
    names = r"""["'](cat|octopus|inkblob|axolotl|jellyfish|anglerfish)["']"""
    named = [f"{path.name}:{n}" for path in sorted(Path(context.__file__).parent.glob("venus_*.py"))
             for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
             if re.search(names, line.split("#")[0]) and "evening_order([" not in line]   # a demonstration on the command line
    assert not named, named


def test_a_misspelt_nature_is_caught():
    import pytest, venus_sheets
    venus_sheets.check("moth", {"nature": {"sends_signals": True}})
    with pytest.raises(ValueError, match="nature"):
        venus_sheets.check("moth", {"nature": {"sends_signal": True}})
    with pytest.raises(ValueError, match="sends_signals"):
        venus_sheets.check("moth", {"nature": {"sends_signals": "yes"}})

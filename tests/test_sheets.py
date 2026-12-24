"""The optional sheet settings (tools/venus_sheets.py): caught when wrong, carried whole when a night saves the sheet."""
import copy
import sys
import tomllib
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import config  # noqa: E402
import venus_chronicler as vchron  # noqa: E402
import venus_context as vctx  # noqa: E402
import venus_sheets as sheets  # noqa: E402

# A creature from no world we have: a new world must need only a sheet like this one.
KITE = tomllib.loads('''
[stats.perception]
value = 1
good_at = []
poor_at = []
[body]
look = "A paper kite with one torn corner."
physical_vocabulary = ["tail: six knotted ribbons"]
[voice]
attitudes = ["Tugs once at its string, then pretends it was the wind."]
comparison_sources = ["string", "rooftops"]
comparison_odds = { none = 5, one = 3, two = 1 }
habits = ["Loses the thread halfway and finds it lower down."]
[questions]
round = [{ key = "what_the_wind_wants", kind = "reading", place = "before_action", ask = "Where is the wind pulling?" }]
[misreading]
root = "takes every breath for weather"
normal_for_me = ["Anything that lets go of a string is setting off somewhere."]
leans = { the_wrong_moment = 3, body_first = 1 }
[self]
where_the_i_lives = "gathers_and_scatters"
parts = ["the torn corner", "the long ribbon", "the spine"]
awake = { 1 = 3, 2 = 2, 3 = 1 }
whole_chance = { 1 = 0.25, 2 = 0.375, 3 = 0.5 }
gatherings = { no_self = 1, hint = 1, i = 1 }
[storytelling]
nights_needed = 2
journal_ending = { woven = 1, alone = 1 }
[recall]
slots = 2
''')


def test_a_new_creature_loads_and_survives_a_night_being_saved():
    sheets.check("kite", KITE)
    assert tomllib.loads(vchron.dump_character_toml(KITE, {"stats": ["perception"]})) == KITE


def test_every_real_sheet_still_loads_and_saves():
    shared, characters = vctx.load_characters(config.story_paths()["worldbuilding"])
    for character in characters.values():
        assert tomllib.loads(vchron.dump_character_toml(character, shared)) == character


@pytest.mark.parametrize("table, key, value, said", [
    ("voice", "attitude", ["x"], "attitude"), ("misreading", "leans", {"body_frist": 1}, "body_frist"),
    ("self", "where_the_i_lives", "somewhere", "somewhere"), ("self", "awake", {"4": 1}, "more parts"),
    ("self", "awake", {"1": 0}, "odds of 0"), ("storytelling", "nights_needed", 0, "nights_needed"),
    ("questions", "round", [{"key": "a b", "kind": "reading", "ask": "?"}], "reply box"), ("voice", "habits", [" "], "habits"),
])
def test_a_mistake_is_named(table, key, value, said):
    wrong = copy.deepcopy(KITE)
    wrong[table][key] = value
    with pytest.raises(ValueError, match="kite.toml") as stop:
        sheets.check("kite", wrong)
    assert said in str(stop.value)

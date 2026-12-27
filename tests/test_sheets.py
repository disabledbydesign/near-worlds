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


def test_turn_writing_settings_are_checked_and_saved():
    character = copy.deepcopy(KITE)
    character["turn_writing"] = {"metaphors": "Wind and paper.", "own_questions": ["Where next?"], "voice": "Short sentences."}
    sheets.check("kite", character)
    assert tomllib.loads(vchron.dump_character_toml(character, {"stats": ["perception"]})) == character
    for key, value in (("metaphors", " "), ("own_questions", [""]), ("voice", []), ("unknown", "something")):
        wrong = copy.deepcopy(character)
        wrong["turn_writing"][key] = value
        with pytest.raises(ValueError) as stop:
            sheets.check("kite", wrong)
        assert key in str(stop.value)


def test_turn_writing_settings_do_not_reach_existing_prompts():
    _, characters = vctx.load_characters(config.story_paths()["worldbuilding"])
    plain = copy.deepcopy(characters)
    marked = copy.deepcopy(characters)
    for character in plain.values():
        character.pop("turn_writing", None)
    for character in marked.values():
        character["turn_writing"] = {"metaphors": "MARKER_METAPHORS", "voice": "MARKER_VOICE", "own_questions": ["MARKER_QUESTION"]}
    for who in characters:
        for turn, more in (("system", {}), ("round", {"round_data": {"place": "The Deep", "others_here": [], "previous_outcome": "", "notices": []}})):
            args = dict(resident_id=who, mood="calm", conditions=[], **more)
            without = vctx.assemble_context(f"resident.{turn}", characters_override=plain, **args).verbatim
            with_settings = vctx.assemble_context(f"resident.{turn}", characters_override=marked, **args).verbatim
            assert with_settings == without


@pytest.mark.parametrize("table, key, value, said", [
    ("voice", "attitude", ["x"], "attitude"), ("misreading", "leans", {"body_frist": 1}, "body_frist"),
    ("self", "where_the_i_lives", "somewhere", "somewhere"), ("self", "awake", {"4": 1}, "more parts"),
    ("self", "awake", {"1": 0}, "odds of 0"), ("self", "awake", {"0": 1}, "number of parts"), ("rolls", "startled", ["no such phrase"], "no such phrase"), ("storytelling", "nights_needed", 0, "nights_needed"),
    ("questions", "round", [{"key": "a b", "kind": "reading", "ask": "?"}], "reply box"), ("voice", "habits", [" "], "habits"),
])
def test_a_mistake_is_named(table, key, value, said):
    wrong = copy.deepcopy(KITE)
    wrong.setdefault(table, {})[key] = value
    with pytest.raises(ValueError, match="kite.toml") as stop:
        sheets.check("kite", wrong)
    assert said in str(stop.value)


def test_what_a_creature_does_not_know_about_itself_reaches_everyone_else():
    """Others are told what they find up close. The creature is not, and neither line about play reaches a creature."""
    import copy

    import config
    import venus_context as vctx

    _, chars = vctx.load_characters(config.story_paths()["worldbuilding"])
    chars = copy.deepcopy(chars)
    me, other = "jellyfish", "axolotl"
    chars[me]["body"].update(others_find="FIXTURE_FOUND", in_play="FIXTURE_PLAY")
    chars[other].setdefault("relationships", {}).setdefault(me, {"closeness": 0, "regard": "", "ways": []})
    prompts = {who: "\n".join(vctx.assemble_context(f"resident.{turn}", resident_id=who, mood="calm", conditions=[], characters_override=chars, **more).verbatim
                              for turn, more in (("system", {}), ("round", {"round_data": {"place": "The Deep", "others_here": [], "previous_outcome": "", "notices": []}})))
               for who in (me, other)}
    assert "FIXTURE_FOUND" not in prompts[me] and "FIXTURE_FOUND" in prompts[other]
    assert "FIXTURE_PLAY" not in prompts[me] + prompts[other]
    ctx = {"cast": {me: {"name": "The Jellyfish", "full_text": "A bell.", "start_line": 1, "end_line": 1}}, "characters": chars,
           "shared_rules": vctx.load_characters(config.story_paths()["worldbuilding"])[0], "worldbuilding": config.story_paths()["worldbuilding"],
           "block_text": vctx.load_block_text(), "block_text_used": set(), "active_residents": [me]}
    narrator = vctx._gen_narrator_cast_dossier(ctx)[0]
    assert "FIXTURE_FOUND" in narrator and "FIXTURE_PLAY" in narrator


def test_a_body_that_gathers_and_scatters_is_never_addressed():
    """Every prompt it meets in a night, with one of everything in it. Only a rolled gathering may bring an `I`."""
    import re

    import config
    import venus_context as vctx
    import venus_night as vn

    _, chars = vctx.load_characters(config.story_paths()["worldbuilding"])
    scattered = [k for k, c in chars.items() if (c.get("self") or {}).get("where_the_i_lives") == "gathers_and_scatters"]
    assert scattered
    for who in scattered:
        body = chars[who]["self"]["parts"][:2]
        card = {"attitude": "ATTITUDE", "habit": "HABIT", "comparisons": ["A"], "body": {"awake": body, "at_once": True, "spread": "whole", "gathering": "no_self", "reached": {"1": body[0]}}}
        common = dict(resident_id=who, mood="longing", card=card, conditions=[{"name": "SECRET_NAME", "frame": "One edge stays cold."}])
        turns = {
            "system": {}, "opening": {"divination": vn.sample_divination(), "eligible_places": ["The Deep"]},
            "round": {"round_data": {"place": "The Deep", "notices": [{"number": 1, "text": "A light slides by."}], "others_here": [], "previous_outcome": "The water turns.",
                                     "holding_reaction": {"reaction": "A cold rush.", "touched": "the dark"}}},
            "exchange": {"exchange_data": {"place": "The Deep", "with_who": "The Anglerfish", "what_they_did": "One slow pulse."}},
            "journal": {"journal_data": {"ending_place": "The Deep"}}}
        for turn, more in turns.items():
            text = vctx.assemble_context(f"resident.{turn}", **common, **more).verbatim
            assert "SECRET_NAME" not in text and not re.search(r"\bsting", text, re.I), turn
            quoted_out = re.sub(r"`[^`]*`|\"[^\"]*\"", "", text)
            lines = [x for x in quoted_out.splitlines() if re.search(r"\b([Yy]ou|[Yy]ours?|[Yy]ourself|I|[Mm]y|[Mm]e|[Mm]ine|[Mm]yself)\b", x)]
            assert not lines, (turn, lines)


@pytest.mark.parametrize("change, says", [({"share": None}, "has no share"), ({"ask": "No room."}, "choices"), ({"plain": ["one"]}, "two or more"), ({"share": "two"}, "everyday"),
                                          ({"knows": None}, "has no knows"), ({"vision_of_others": "- {reading}"}, "two or more lines"),
                                          ({"vision_of_a_moment": "{instead}"}, "ordinarily"), ({"vision_of_what_is_known": "Sure."}, "known"), ({"showed": None}, "has no showed")])
def test_a_mystery_needs_all_its_parts_and_everyday_answers(change, says):
    whole = {"ask": "One of {choices}.", "plain": ["one", "two"], "share": "some of it", "knows": ["a", "b"], "tell": "Which?", "showed": "what it was",
             "vision_of_others": "- {reading}\n- {reading}", "vision_of_a_moment": "{ordinarily} {instead}", "vision_of_what_is_known": "{known}"}
    sheets.check("ada", {"mysteries": whole})
    with pytest.raises(ValueError, match=says):
        sheets.check("ada", {"mysteries": {k: v for k, v in {**whole, **change}.items() if v is not None}})

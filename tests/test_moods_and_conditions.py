"""Plan §4.8 option 4 (S5) code: optional mood frames (prompts/moods.toml), each sheet's optional
[mood_tells], and condition roles read from prompts/conditions.toml (`set_by`).

All content here is fixture text; the real files are written by Gemini."""
import copy
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import venus_chronicler as vchron  # noqa: E402
import venus_context as vctx  # noqa: E402
import venus_narrator as vnarr  # noqa: E402
from test_emotional_register import _run  # noqa: E402
from venus_night import sample_divination  # noqa: E402

GAME = "FIXTURE turning a strange thing into a game"


def _board():
    shared, _ = vctx.load_characters(vnarr.config.story_paths()["worldbuilding"])
    return shared["board"]


def _write_moods(folder: Path, moods: dict[str, dict]) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    lines = []
    for name, spec in moods.items():
        lines.append(f"[{name}]")
        lines += [f"{k} = {json.dumps(v)}" for k, v in spec.items()]
        lines.append("")
    (folder / vctx.MOODS_FILE).write_text("\n".join(lines), encoding="utf-8")
    return folder


def _use_moods(monkeypatch, folder: Path):
    original = vctx.load_moods
    monkeypatch.setattr(vctx, "load_moods", lambda prompts_dir=None, board=None: original(folder, board=board))


def _all_moods_fixture():
    return {m: {"frame": f"FRAME_{m}", "good_at": GAME} for m in _board()}


def _with_label(monkeypatch, section: str, key: str, value: str):
    original = vctx.load_block_text

    def patched(prompts_dir=None):
        text = copy.deepcopy(original(prompts_dir))
        text[section][key] = value
        return text

    monkeypatch.setattr(vctx, "load_block_text", patched)


def _tonight(prompt: str) -> str:
    return prompt.split("### This episode", 1)[1]


# ---- 1. Mood frames ------------------------------------------------------------------------------

def test_no_moods_file_leaves_the_mood_a_bare_word(tmp_path, monkeypatch):
    empty = tmp_path / "no-moods"
    empty.mkdir()
    _use_moods(monkeypatch, empty)
    assert vctx.load_moods(board=_board()) == {}
    prompt = vctx.assemble_context("resident.system", resident_id="cat", mood="bored").verbatim
    assert "- **Starting mood — bored**\n" in _tonight(prompt)  # no frame: the {frame} slot and its colon drop
    assert vctx.mood_as_condition({}, "bored") is None


def test_mood_frame_and_modifiers_render_like_a_condition(tmp_path, monkeypatch):
    _use_moods(monkeypatch, _write_moods(tmp_path, {
        "playful": {"frame": "FRAME_PLAY.", "good_at": GAME},
        "bored": {"frame": "FRAME_BORED.", "good_at": "G_BORED", "poor_at": "P_BORED"},
        "calm": {"frame": "FRAME_CALM."},
    }))
    labels = vctx.load_block_text()["character_sheet"]
    for mood, frame, mods in [("playful", "FRAME_PLAY.", [labels["condition_good_at"].format(what=GAME)]),
                              ("bored", "FRAME_BORED.", [labels["condition_good_at"].format(what="G_BORED"),
                                                         labels["condition_poor_at"].format(what="P_BORED")]),
                              ("calm", "FRAME_CALM.", [])]:
        tonight = _tonight(vctx.assemble_context("resident.system", resident_id="cat", mood=mood).verbatim)
        expected = labels["mood"].format(mood=mood, frame=frame)  # the frame fills {frame} (drafts §13.2)
        if mods:
            expected += labels["condition_mods"].format(mods="; ".join(mods))
        assert expected + "\n" in tonight
    # A mood without a table stays bare: the {frame} slot goes with its colon.
    bare = _tonight(vctx.assemble_context("resident.system", resident_id="cat", mood="curious").verbatim)
    assert "- **Starting mood — curious**\n" in bare and "curious:**" not in bare


def test_mood_tables_must_be_board_moods_with_a_frame(tmp_path):
    board = _board()
    _write_moods(tmp_path / "a", {"grumpy": {"frame": "F"}})
    with pytest.raises(ValueError, match="grumpy"):
        vctx.load_moods(tmp_path / "a", board=board)
    _write_moods(tmp_path / "b", {"calm": {"good_at": "x"}})
    with pytest.raises(ValueError, match="frame"):
        vctx.load_moods(tmp_path / "b", board=board)
    _write_moods(tmp_path / "c", {"calm": {"frame": "F", "goodat": "x"}})
    with pytest.raises(ValueError, match="goodat"):
        vctx.load_moods(tmp_path / "c", board=board)
    assert set(vctx.load_moods(_write_moods(tmp_path / "d", _all_moods_fixture()), board=board)) == set(board)


def test_mood_as_condition_reaches_the_dice():
    defs = {"playful": {"name": "playful", "frame": "F", "good_at": GAME}}
    cond = vctx.mood_as_condition(defs, "playful")
    assert cond == {"name": "playful", "frame": "F", "good_at": GAME, "_mood": True}
    _, chars = vctx.load_characters(vnarr.config.story_paths()["worldbuilding"])
    found = vnarr.vdice.find_applies(chars["cat"], "wits", [GAME], [cond])
    assert found[0].kind == "good_at" and found[0].source == "mood playful"
    assert vnarr.filter_valid_applies(chars["cat"], "wits", [GAME, "playful"], [cond]) == [GAME, "playful"]
    assert vnarr.filter_valid_applies(chars["cat"], "wits", [GAME], []) == []
    assert vctx.mood_as_condition({"calm": {"name": "calm", "frame": "F"}}, "calm") is None  # frame only: no modifier


@pytest.mark.parametrize("with_moods", [False, True])
def test_judge_can_apply_the_rolled_moods_phrase(tmp_path, monkeypatch, with_moods):
    if with_moods:
        _use_moods(monkeypatch, _write_moods(tmp_path / "moods", _all_moods_fixture()))
    judge = {"action_judgments": [{"resident": "cat", "needs_roll": True, "stat": "wits", "difficulty": "ordinary",
                                   "applies": [GAME], "toward": None, "what": "batting at it"}]}
    ep, _, out_dir = _run(tmp_path, monkeypatch, residents=["cat", "octopus"], judge_extra=judge)
    rolls = json.loads((out_dir / "dice-rolls.json").read_text(encoding="utf-8"))["rolls"]
    attempt = next(r for r in rolls if r.get("kind") == "attempting" and r["who"] == "cat")
    mood = ep["residents"]["cat"]["starting_mood"]
    if with_moods:
        assert attempt["applies"] == [{"kind": "good_at", "text": GAME, "source": f"mood {mood}"}]
    else:
        assert "applies" not in attempt  # unknown phrase dropped, as before


# ---- 2. Mood tells -------------------------------------------------------------------------------

def _without_sheet_tells():
    """Real sheets with any [mood_tells] removed: exercises the word-matching fallback."""
    _, chars = vctx.load_characters(vnarr.config.story_paths()["worldbuilding"])
    chars = copy.deepcopy(chars)
    for character in chars.values():
        character.pop("mood_tells", None)
    return chars


def _characters_with_tells(tells: dict):
    chars = _without_sheet_tells()
    chars["cat"]["mood_tells"] = tells
    return chars


def test_sheet_tells_replace_the_heuristic_for_that_resident():
    chars = _characters_with_tells({"curious": "FIXTURE_TELL_CURIOUS", "bored": ["T1", "T2"]})
    assert vctx.mood_tells(chars["cat"], "curious") == ["FIXTURE_TELL_CURIOUS"]
    assert vctx.mood_tells(chars["cat"], "bored") == ["T1", "T2"]
    # The table has no playful line: no tell, and no fallback to the body vocabulary.
    assert vctx.mood_tells(chars["cat"], "playful") == []
    # Other residents (no table) keep the heuristic.
    assert vctx.mood_tells(chars["inkblob"], "curious")[0].startswith("learning & curiosity:")


def test_sheet_tells_reach_the_failed_holding_line(monkeypatch):
    original = vctx.load_block_text

    def slots(prompts_dir=None):
        text = copy.deepcopy(original(prompts_dir))
        text["holding"]["reaction"] = "JOLT {reaction} / MOOD={mood} / TELLS={mood_tells}"
        return text

    monkeypatch.setattr(vctx, "load_block_text", slots)
    chars = _characters_with_tells({"curious": "FIXTURE_TELL_CURIOUS"})
    round_data = {"place": "The Study", "others_here": [], "notices": [], "room_events": [], "previous_outcome": "",
                  "holding_reaction": {"reaction": "A splash.", "touched": "fur"}}
    prompt = vctx.assemble_context("resident.round", resident_id="cat", mood="curious", round_data=round_data,
                                   characters_override=chars).verbatim
    assert "JOLT A splash. / MOOD=curious / TELLS=FIXTURE_TELL_CURIOUS" in prompt
    assert "ears: pricking forward" not in prompt.split("JOLT", 1)[1].split("\n", 1)[0]


def test_sheet_tell_shows_with_the_starting_mood_only_under_a_written_label(monkeypatch):
    chars = _characters_with_tells({"curious": "FIXTURE_TELL_CURIOUS", "bored": ["T1", "T2"]})
    labels = vctx.load_block_text()["character_sheet"]
    # The written label (drafts §13.2) uses {tell}; several lines for one mood are joined.
    written = vctx.assemble_context("resident.system", resident_id="cat", mood="bored", characters_override=chars).verbatim
    mood_line = _tonight(written).split("\n- **Starting mood", 1)[1].split("\n", 1)[0]
    assert "\n- **Starting mood" + mood_line + "\n" + labels["mood_tell"].format(tell="T1; T2") in written
    _with_label(monkeypatch, "character_sheet", "mood_tell", "")
    bare = vctx.assemble_context("resident.system", resident_id="cat", mood="curious", characters_override=chars).verbatim
    assert "FIXTURE_TELL_CURIOUS" not in bare
    _with_label(monkeypatch, "character_sheet", "mood_tell", "LABEL {mood}: {tells}")  # wave5c's {tells} still works
    labelled = vctx.assemble_context("resident.system", resident_id="cat", mood="curious", characters_override=chars).verbatim
    assert "\nLABEL curious: FIXTURE_TELL_CURIOUS" in labelled
    # Heuristic tells are not added to the sheet (the body vocabulary is already there).
    no_table = vctx.assemble_context("resident.system", resident_id="cat", mood="curious",
                                     characters_override=_without_sheet_tells()).verbatim
    assert "LABEL curious" not in no_table


def test_other_roles_never_see_a_residents_tells(monkeypatch, tmp_path):
    _with_label(monkeypatch, "character_sheet", "mood_tell", "LABEL {mood}: {tells}")
    chars = _characters_with_tells({m: "FIXTURE_SECRET_TELL" for m in _board()})
    for res_id in ("octopus", "inkblob", "axolotl"):
        for context in ("resident.system", "resident.round"):
            text = vctx.assemble_context(context, resident_id=res_id, mood="curious", characters_override=chars,
                                         story_dir=tmp_path,
                                         round_data={"place": "The Study", "notices": []}).verbatim
            assert "FIXTURE_SECRET_TELL" not in text
    narrator = vctx.assemble_context("narrator.system", active_residents=["cat", "octopus"], characters_override=chars,
                                     divination=sample_divination()).verbatim
    assert "FIXTURE_SECRET_TELL" not in narrator


def test_mood_tells_must_name_board_moods():
    with pytest.raises(ValueError, match="grumpy"):
        vctx.assemble_context("resident.system", resident_id="cat", mood="calm",
                              characters_override=_characters_with_tells({"grumpy": "x"}))
    with pytest.raises(ValueError, match="calm"):
        vctx.assemble_context("resident.system", resident_id="cat", mood="calm",
                              characters_override=_characters_with_tells({"calm": ""}))


def test_chronicler_sheet_rewrite_keeps_mood_tells():
    wb = vnarr.config.story_paths()["worldbuilding"]
    shared, chars = vctx.load_characters(wb)
    original = (wb / "characters" / "cat.toml").read_text(encoding="utf-8")
    data = copy.deepcopy(chars["cat"])
    data["mood_tells"] = {"bored": "tail-tip flicks", "calm": ["slow blink", "paws tucked"]}
    rendered = vchron.dump_character_toml(data, shared, original)  # verifies the round trip itself
    assert "[mood_tells]" in rendered and 'bored = "tail-tip flicks"' in rendered
    assert rendered.index("calm =", rendered.index("[mood_tells]")) < rendered.index("bored =", rendered.index("[mood_tells]"))
    # The real sheet's own table survives a rewrite unchanged.
    real = vchron.dump_character_toml(chars["cat"], shared, original)
    for mood, tell in (chars["cat"].get("mood_tells") or {}).items():
        assert tell in real


# ---- 3. Conditions: roles from the file -----------------------------------------------------------

def _conditions_fixture(folder: Path, extra: str) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    real = (vctx.PROMPTS / vctx.CONDITIONS_FILE).read_text(encoding="utf-8")
    (folder / vctx.CONDITIONS_FILE).write_text(real + "\n" + extra, encoding="utf-8")
    return folder


FIXTURE_CONDITIONS = """
[sun-warm]
set_by = ["narrator"]
frame = "FIXTURE_SUN_FRAME"
good_at = "FIXTURE_SUN_GOOD"

[fixture_fond]
set_by = ["growth"]
frame = "FIXTURE_FOND_FRAME"
good_at = "FIXTURE_FOND_GOOD"
"""


# Drafts §13.3 "Role ownership".
NARRATOR_NEW = ["absorbed", "warmed", "giddy", "at_ease", "charmed", "sated"]
GROWTH_NEW = ["fond", "drawn_to", "tickled"]


def test_existing_conditions_keep_their_roles():
    assert vctx.condition_names_set_by("code") == ["tired"]
    assert vctx.condition_names_set_by("narrator") == ["soaked", "shaken", *NARRATOR_NEW]
    assert vctx.condition_names_set_by("growth") == ["emboldened", "uneasy", *GROWTH_NEW]
    assert vchron.cross_episode_conditions() == ["emboldened", "uneasy", *GROWTH_NEW]
    assert all("set_by" not in c for c in vctx.load_conditions().values())  # roles stay out of runtime dicts


def test_set_by_is_required_and_checked(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "a" / vctx.CONDITIONS_FILE).write_text('[x]\nframe = "F"\npoor_at = "p"\n', encoding="utf-8")
    with pytest.raises(ValueError, match=r"\[x\] set_by"):
        vctx.load_conditions(tmp_path / "a")
    (tmp_path / "b").mkdir()
    (tmp_path / "b" / vctx.CONDITIONS_FILE).write_text('[x]\nset_by = ["diviner"]\nframe = "F"\n', encoding="utf-8")
    with pytest.raises(ValueError, match="diviner"):
        vctx.condition_names_set_by("narrator", tmp_path / "b")


def test_new_tables_reach_their_roles_without_code_edits(tmp_path, monkeypatch):
    folder = _conditions_fixture(tmp_path, FIXTURE_CONDITIONS)
    assert vctx.condition_names_set_by("narrator", folder) == ["soaked", "shaken", *NARRATOR_NEW, "sun-warm"]
    original = vctx.condition_names_set_by
    monkeypatch.setattr(vctx, "condition_names_set_by", lambda role, prompts_dir=None: original(role, folder))
    schema = vchron.resident_chronicler_schema(resident_id="cat", eligible_relationship_targets=[], valid_places=[],
                                               addable_places=[], has_scrolling_journal=False)
    assert schema["properties"]["conditions_set"]["items"]["properties"]["name"]["enum"] == ["emboldened", "uneasy", *GROWTH_NEW, "fixture_fond"]


def test_standing_list_shown_to_the_narrator_only_under_a_written_heading(tmp_path, monkeypatch):
    folder = _conditions_fixture(tmp_path / "p", FIXTURE_CONDITIONS)
    orig_names, orig_load = vctx.condition_names_set_by, vctx.load_conditions
    monkeypatch.setattr(vctx, "condition_names_set_by", lambda role, prompts_dir=None: orig_names(role, folder))
    monkeypatch.setattr(vctx, "load_conditions", lambda prompts_dir=None: orig_load(folder))
    nd = {"residents": {}, "roll_lines": [], "happening_turns": {}}
    bare = vctx.assemble_context("narrator.resolve", active_residents=["cat"], narrator_data=nd).verbatim
    assert "FIXTURE_SUN_FRAME" not in bare
    _with_label(monkeypatch, "narrator_resolve", "standing_conditions", "HEADING_STANDING")
    shown = vctx.assemble_context("narrator.resolve", active_residents=["cat"], narrator_data=nd).verbatim
    listed = json.loads(shown.split("HEADING_STANDING\n", 1)[1].split("\n", 1)[0])
    assert [c["name"] for c in listed] == ["soaked", "shaken", *NARRATOR_NEW, "sun-warm"]
    assert listed[-1] == {"name": "sun-warm", "frame": "FIXTURE_SUN_FRAME", "good_at": "FIXTURE_SUN_GOOD", "poor_at": None}
    assert "FIXTURE_FOND_FRAME" not in shown  # growth-only


def test_naming_a_standing_condition_fills_it_and_roles_are_respected(tmp_path, monkeypatch):
    folder = _conditions_fixture(tmp_path / "p", FIXTURE_CONDITIONS)
    orig_names, orig_load = vctx.condition_names_set_by, vctx.load_conditions
    monkeypatch.setattr(vctx, "condition_names_set_by", lambda role, prompts_dir=None: orig_names(role, folder))
    monkeypatch.setattr(vctx, "load_conditions", lambda prompts_dir=None: orig_load(folder))
    empty = {"frame": "", "good_at": None, "poor_at": None, "future_episodes": 0}
    ep, prompts, _ = _run(tmp_path, monkeypatch, residents=["cat", "octopus"], conditions_add={
        "cat": [{"name": "Sun-Warm", **empty},                     # narrator's own standing condition: filled
                {"name": "fond", **empty}],                        # growth-only: not filled, so rejected
        "octopus": [{"name": "shaken", "frame": "OWN_FRAME", "good_at": None, "poor_at": "OWN_POOR",
                     "future_episodes": 0}],                       # the narrator's own words win
    })
    rnd = ep["rounds"][0]
    assert ep["residents"]["cat"]["ending_conditions"] == ["sun-warm"]
    assert [(x["condition_add"]["name"], x["reason"]) for x in rnd["rejected_outcome_items"] if x.get("resident") == "cat"] \
        == [("fond", "name and frame are required")]
    assert "sun-warm" in prompts["cat.journal"]  # accepted only because the file's frame and good_at were filled in
    assert ep["residents"]["octopus"]["ending_conditions"] == ["shaken"]
    filled = vnarr._with_standing_condition({"name": "shaken", "frame": "OWN_FRAME", "good_at": None, "poor_at": "OWN_POOR"},
                                            vctx.load_conditions(), {"shaken": "shaken"})
    assert filled["frame"] == "OWN_FRAME" and filled["poor_at"] == "OWN_POOR"


# ---- 4. Drafts §13 (Brief 8): Gemini's wording in place, and the code that carries it -------------

ROOT = Path(__file__).resolve().parent.parent


def _section_13_blocks() -> list[str]:
    """The code blocks of drafts §13 in order, with list indentation removed."""
    import re
    drafts = (ROOT / "docs" / "post-pilot-prompt-drafts.md").read_text(encoding="utf-8")
    lines = drafts.split("## 13. Moods with Weight", 1)[1].split("\n## 14. ", 1)[0].splitlines()
    blocks, i = [], 0
    while i < len(lines):
        opening = re.match(r"^(\s*)```\w*\s*$", lines[i])
        if opening:
            indent, body, i = len(opening.group(1)), [], i + 1
            while not re.match(r"^\s*```\s*$", lines[i]):
                body.append(lines[i][indent:])
                i += 1
            blocks.append("\n".join(body))
        i += 1
    return blocks


def _lines(*parts: str) -> list[str]:
    return (ROOT / "prompts" / Path(*parts)).read_text(encoding="utf-8").splitlines()


def test_section_13_prompt_text_is_in_place_verbatim():
    b = _section_13_blocks()
    assert len(b) == 18
    block_text = _lines("block-text.toml")
    labels = vctx.load_block_text()
    # 13.1: moods.toml is the block as written.
    assert (ROOT / "prompts" / "moods.toml").read_text(encoding="utf-8").strip() == b[0].strip()
    # 13.2: tonight_intro, mood, mood_tell, the [holding] reaction; resident-round meanwhile and why.
    assert all(line in block_text for line in b[1].splitlines())
    assert b[2] in block_text and labels["holding"]["reaction"] in b[2]
    round_lines = _lines("roles", "resident-round.md")
    assert b[3] in round_lines and "  " + b[4] in round_lines  # `why` keeps its place under `notices`
    # 13.3: the nine conditions as written, each with set_by from "Role ownership".
    conditions = (ROOT / "prompts" / "conditions.toml").read_text(encoding="utf-8")
    assert b[5] in "\n".join(l for l in conditions.splitlines() if not l.startswith("set_by = "))
    assert vctx.condition_names_set_by("narrator")[2:] == NARRATOR_NEW
    assert vctx.condition_names_set_by("growth")[2:] == GROWTH_NEW
    # 13.4: exchange_reaction, dice explanation, how the night goes, narrator-exchange, input labels.
    assert b[6] in block_text
    assert b[7] in _lines("explain", "dice.md")
    assert b[8] in _lines("roles", "resident-how-night-goes.md")
    exchange = _lines("roles", "narrator-exchange.md")
    assert exchange[5] == b[9] and exchange[11:13] == b[10].splitlines()
    assert labels["chronicler"]["holding_reaction_resident"] == b[11]
    assert labels["chronicler"]["holding_reaction_story"] == b[12]
    # 13.5: the four promote fixes and the example label.
    world, resident = _lines("roles", "chronicler-growth-world.md"), _lines("roles", "chronicler-growth-resident.md")
    assert b[13] in world and b[14] in world
    assert b[15] in resident and b[16] in resident
    assert any(l.startswith("- Quieting a spent or relationship note (`set_status`)") for l in resident)
    assert not any("Quieting a promoted or spent note" in l for l in resident)
    assert b[17] in block_text
    # Old wording is gone.
    everything = "\n".join(block_text + round_lines + exchange + _lines("explain", "dice.md"))
    for old in ("Startled by the sudden movement", "where you start, not where you must stay",
                "your inner state, mood shift", "lands awkwardly or sharply", "Promote a motif to"):
        assert old not in everything
    source = (ROOT / "tools" / "venus_context.py").read_text(encoding="utf-8")
    assert "Involuntary nerve reaction" not in source and "Involuntary reaction:" not in source


def test_mood_frame_fills_the_frame_slot_then_its_modifiers():
    moods = vctx.load_moods(board=_board())
    assert set(moods) == set(_board())
    labels = vctx.load_block_text()["character_sheet"]
    tonight = _tonight(vctx.assemble_context("resident.system", resident_id="cat", mood="curious").verbatim)
    expected = (labels["mood"].format(mood="curious", frame=moods["curious"]["frame"])
                + labels["condition_mods"].format(mods=labels["condition_good_at"].format(what=moods["curious"]["good_at"])))
    assert expected in tonight
    assert "{frame}" not in tonight
    # With no frame for a mood the slot and its colon go.
    ctx = {"block_text": {"character_sheet": {"mood": labels["mood"]}}, "block_text_used": set()}
    assert vctx._t_dropping(ctx, "character_sheet.mood", "frame", mood="calm") == "- **Starting mood — calm**"


def _holding_prompt(chars, mood="curious") -> str:
    round_data = {"place": "The Study", "others_here": [], "notices": [], "room_events": [], "previous_outcome": "",
                  "holding_reaction": {"reaction": "A splash.", "touched": "fur"}}
    prompt = vctx.assemble_context("resident.round", resident_id="cat", mood=mood, round_data=round_data,
                                   characters_override=chars).verbatim
    return next(l for l in prompt.splitlines() if "A splash." in l)


def test_holding_line_with_and_without_tells_never_leaves_an_empty_slot():
    with_tells = _holding_prompt(_characters_with_tells({"curious": "FIXTURE_TELL", "bored": ["T1", "T2"]}))
    assert "(**curious**; FIXTURE_TELL)" in with_tells
    joined = _holding_prompt(_characters_with_tells({"bored": ["T1", "T2"]}), mood="bored")
    assert "(**bored**; T1; T2)" in joined
    no_tells = _holding_prompt(_characters_with_tells({"bored": "T"}))  # the table has no curious line
    assert "(**curious**)" in no_tells and "; )" not in no_tells and "{mood_tells}" not in no_tells


def test_fond_and_drawn_to_take_a_named_companion_or_place(monkeypatch, tmp_path):
    defs = vctx.load_conditions()
    fond = vctx.materialize_condition(defs, "fond", who="The Octopus")
    assert fond["who"] == "The Octopus"
    assert fond["frame"] == defs["fond"]["who_frame"].replace("{who}", "The Octopus")
    assert fond["good_at"] == defs["fond"]["who_good_at"].replace("{who}", "The Octopus")
    plain = vctx.materialize_condition(defs, "fond")
    assert (plain["frame"], plain["good_at"]) == (defs["fond"]["frame"], defs["fond"]["good_at"]) and "who" not in plain
    drawn = vctx.materialize_condition(defs, "drawn_to", place="The Dock")
    assert drawn["frame"] == defs["drawn_to"]["place_frame"].replace("{place}", "The Dock")
    assert drawn["good_at"] == defs["drawn_to"]["place_good_at"].replace("{place}", "The Dock")
    assert vctx.materialize_condition(defs, "drawn_to")["frame"] == defs["drawn_to"]["frame"]
    # uneasy keeps working the same way.
    assert vctx.materialize_condition(defs, "uneasy", place="The Dock")["poor_at"] == "keeping your composure at The Dock"
    # A carried growth condition restored from the ledger keeps its companion.
    ledger = {"residents": {"cat": {"conditions": [{"name": "fond", "who": "The Octopus", "future_episodes": 1}]}}}
    monkeypatch.setattr(vchron, "load_ledger", lambda story_dir: ledger)
    restored = vchron.active_conditions_for_episode(tmp_path, "cat", defs)
    assert restored[0]["frame"] == fond["frame"] and restored[0]["_carried"] is True


def test_absorbed_counts_as_engrossed():
    rules = vnarr.vdice.load_rules()
    assert "absorbed" in vnarr.vdice.rule(rules, "departures.engrossed_conditions")
    assert vnarr._engrossed(rules, "curious", [{"name": "absorbed"}])
    assert not vnarr._engrossed(rules, "curious", [{"name": "warmed"}])


def test_standing_names_match_with_spaces_or_hyphens():
    defs = vctx.load_conditions()
    standing = {vnarr.standing_condition_key(n): n for n in vctx.condition_names_set_by("narrator")}
    empty = {"frame": "", "good_at": None, "poor_at": None, "future_episodes": 0}
    for written in ("at ease", "At-Ease", "at_ease", " AT  EASE "):
        filled = vnarr._with_standing_condition({"name": written, **empty}, defs, standing)
        assert filled["name"] == "at_ease" and filled["frame"] == defs["at_ease"]["frame"]
        assert filled["good_at"] == defs["at_ease"]["good_at"]
    assert vnarr.standing_condition_key("drawn to") == vnarr.standing_condition_key("drawn-to") == "drawn_to"
    # drawn_to is the growth Chronicler's, so the narrator naming it is left as written.
    assert vnarr._with_standing_condition({"name": "drawn to", **empty}, defs, standing)["name"] == "drawn to"

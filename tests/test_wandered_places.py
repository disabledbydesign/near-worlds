"""Brief 24, decision 5: a place found by wandering joins the wanderer's own map, with a private link."""
import copy
import json
import sys
import tomllib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import config  # noqa: E402
import venus_chronicler as chronicler  # noqa: E402
import venus_context as vctx  # noqa: E402
import venus_navigation as navigation  # noqa: E402
import venus_resident_map as resident_map  # noqa: E402
import venus_wandering as wandering  # noqa: E402

WORDS = "past the rail after a damp moss smell"
FOUND = "The Root Hollow"   # a real place the stand-in cat does not know
DIVINATION = {"sky_and_weather": "Mist over the water.", "venus_message": "", "happenings": []}


def _standin():
    paths = config.story_paths()
    shared, characters = vctx.load_characters(paths["worldbuilding"])
    return paths, shared, characters, vctx.load_places(paths["worldbuilding"])


def _entry(episode=4):
    return resident_map.wandered_entry("cat", episode=episode, where_i_go=WORDS, canonical=FOUND)


def test_the_entry_joins_only_the_wanderers_map_and_is_recognised_through_its_link():
    _, _, characters, places = _standin()
    before = copy.deepcopy(characters)
    assert not wandering.is_known(characters["cat"], places, FOUND)
    assert resident_map.add_wandered(characters["cat"], "cat", _entry())
    entry = characters["cat"]["world"]["known_places"][-1]
    assert {k: entry[k] for k in ("place", "source", "canonical_place", "newly_wandered", "knowledge")} == {
        "place": WORDS, "source": "wandered", "canonical_place": FOUND, "newly_wandered": True, "knowledge": []}
    assert all(characters[r] == before[r] for r in characters if r != "cat")
    assert wandering.is_known(characters["cat"], places, FOUND)
    assert wandering.known_canonical(characters["cat"], places)[FOUND] == WORDS
    assert resident_map.label_for(characters["cat"], FOUND) == WORDS
    # The next opening: the call sees it as a place the resident knows, under its own words.
    listed = {p["place"]: p for p in navigation.reachable_places(characters["cat"], places, None)}
    assert listed[FOUND]["known_to_resident"] is True and listed[FOUND]["resident_name"] == WORDS
    assert not resident_map.add_wandered(characters["cat"], "cat", _entry(episode=5))  # known already


def test_the_link_never_reaches_the_resident_and_the_unmapped_note_does():
    paths, _, characters, _ = _standin()
    resident_map.add_wandered(characters["cat"], "cat", _entry())
    prompt = vctx.assemble_context("resident.system", resident_id="cat", worldbuilding=paths["worldbuilding"],
                                   story_dir=paths["story"], characters_override=characters, divination=DIVINATION)
    block = next(b for b in prompt.blocks if b.block_id == "places_for_resident")
    note = vctx.load_block_text()["places_for_resident"]["wandered_unmapped_note"]
    assert f"### {WORDS}\n- {note}" in block.text
    assert FOUND not in block.text and "canonical_place" not in prompt.verbatim
    round_prompt = vctx.assemble_context(
        "resident.round", resident_id="cat", characters_override=characters, divination=DIVINATION,
        round_data={"place": FOUND, "previous_outcome": "", "notices": []}).verbatim
    where = vctx.load_block_text()["round"]["where"]
    stretch = vctx.load_block_text()["round"]["where_wandered"].replace("{words}", WORDS)
    assert where.replace("{place}", stretch) in round_prompt and FOUND not in round_prompt
    # Once the growth Chronicler names it, the name stands alone.
    entry = characters["cat"]["world"]["known_places"][-1]
    entry.pop("newly_wandered"), entry.update(place="the cold root room")
    assert vctx.place_label(characters["cat"], FOUND) == "the cold root room"


def test_the_note_goes_once_the_place_has_lived_impressions():
    paths, _, characters, _ = _standin()
    entry = {**_entry(), "knowledge": [{"kind": "visited", "description": "Roots breathed cold around you.",
                                       "experiences": [{"episode_id": "episode-004", "experience": "You went in."}]}]}
    resident_map.add_wandered(characters["cat"], "cat", entry)
    prompt = vctx.assemble_context("resident.system", resident_id="cat", worldbuilding=paths["worldbuilding"],
                                   story_dir=paths["story"], characters_override=characters, divination=DIVINATION)
    block = next(b for b in prompt.blocks if b.block_id == "places_for_resident")
    assert "Roots breathed cold around you." in block.text
    assert vctx.load_block_text()["places_for_resident"]["wandered_unmapped_note"] not in block.text


def test_the_growth_chronicler_sees_the_mark_and_cue_but_never_the_link():
    block_text = vctx.load_block_text()
    labels = block_text["chronicler"]
    places = resident_map.baseline_map("cat", ["The Study"]) + [_entry()]
    numbered = [{**place, "number": i} for i, place in enumerate(places, 1)]
    ctx = {"block_text": block_text, "block_text_used": set(), "max_inline_experiences": 3}
    text = chronicler.numbered_map_text(numbered, block_text=block_text, name="the Cat", evidence_ctx=ctx)
    cue = labels["wandered_place_cue"].replace("{name}", "the Cat")
    assert text.startswith(cue + "\n")
    listed = json.loads(text[len(cue) + 1:])
    assert listed[1]["newly_wandered"] == labels["wandered_place_mark"].replace("{name}", "the Cat")
    assert listed[1]["place"] == WORDS and "source" not in listed[1] and listed[0]["source"] == "seed"
    assert FOUND not in text and "canonical_place" not in text
    quiet = chronicler.numbered_map_text(numbered[:1], block_text=block_text, name="the Cat", evidence_ctx=ctx)
    assert cue not in quiet and labels["wandered_place_mark"].split("{")[0] not in quiet


def test_a_revise_clears_newly_wandered_and_keeps_the_link():
    current = resident_map.baseline_map("cat", ["The Study"]) + [_entry()]
    exp = [{"episode_id": "episode-004", "experience": "Cold roots closed over you."}]
    renamed, history = resident_map.apply_edits(current, {"append": [], "revise": [{
        "replace": [2], "place": "the cold root room", "experiences": exp,
        "knowledge": {"append": [{"kind": "visited", "description": "Cold roots met you.", "experiences": exp}],
                      "revise": []}, "spatial_relationships": {"append": [], "revise": []}}]},
        resident="cat", episode=4, allowed={"episode-004"}, known_residents=set())
    place = renamed[1]
    assert place["place"] == "the cold root room" and "newly_wandered" not in place
    assert place["canonical_place"] == FOUND and place["source"] == "wandered"
    assert wandering.is_known({"world": {"known_places": renamed}}, _standin()[3], FOUND)
    merged, _ = resident_map.apply_edits(current, {"append": [], "revise": [{
        "replace": [1, 2], "place": "the roots and the room", "experiences": exp,
        "knowledge": [], "spatial_relationships": []}]},
        resident="cat", episode=4, allowed={"episode-004"}, known_residents=set())
    assert merged[0]["canonical_place"] == FOUND and "newly_wandered" not in merged[0]


def test_the_entry_persists_on_the_sheet_and_is_recognised_next_night():
    paths, shared, characters, places = _standin()
    wb = paths["worldbuilding"]
    original = {r: (wb / "characters" / f"{r}.toml").read_text(encoding="utf-8") for r in characters}
    ep = {"episode": 4, "active_residents": ["cat"],
          "residents": {"cat": {"wandered_places": [{"place": WORDS, "canonical_place": FOUND, "id": _entry()["id"]}]}}}
    added = chronicler.apply_wandered_places(characters, ep)
    assert added == {"cat"}
    # A growth pass with no changes (or a dropped one) still keeps the code bookkeeping.
    prepared = chronicler.validate_and_prepare_updates(
        ep=ep, resident_replies={"cat": chronicler._empty_resident_growth()},
        resident_slices={"cat": {"eligible_relationship_targets": [], "journal": {}, "ending_place": "HERE",
                                 "prior_story_arc": ""}},
        world_reply=None, characters=characters, original_char_texts=original, shared_rules=shared,
        valid_places=set(vctx.seed_places_list((wb / "seed.md").read_text(encoding="utf-8"))),
        prior_ledger={}, existing_resident_states={}, block_text=vctx.load_block_text(), force_render=added)
    # (No world replies are given here, so only the resident side is checked.)
    errors = [e for e in prepared["validation"]["hard_errors"] if not e.startswith("world passes:")]
    assert not errors, errors
    sheet = tomllib.loads(prepared["rendered_char_tomls"]["cat"])
    saved = sheet["world"]["known_places"][-1]
    assert saved["place"] == WORDS and saved["canonical_place"] == FOUND and saved["newly_wandered"] is True
    assert set(prepared["rendered_char_tomls"]) == {"cat"}
    history = prepared["next_ledger"]["residents"]["cat"]["map_history"]
    assert any(h["operation"] == "wandered" and h["id"] == saved["id"] for h in history)
    # Next night the sheet is read back from disk, and the place is known under those words.
    assert wandering.is_known(sheet, places, FOUND)
    assert chronicler.apply_wandered_places({"cat": sheet}, ep) == set()  # never added twice


def test_map_history_lookups_drop_the_link():
    record = resident_map.history_baseline(_entry())
    assert record["operation"] == "wandered" and record["after"]["canonical_place"] == FOUND
    assert "canonical_place" not in json.dumps(resident_map.model_view([record]))

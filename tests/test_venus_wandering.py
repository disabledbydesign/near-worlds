"""Wandering at Openings (Pilot 7 A6): body horizons, landing checks, the rolled hint, and arrival text."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import config  # noqa: E402
import venus_context as vctx  # noqa: E402
import venus_dice as vdice  # noqa: E402
import venus_navigation as navigation  # noqa: E402
import venus_resident_map as resident_map  # noqa: E402
import venus_wandering as wandering  # noqa: E402

DIVINATION = {"sky_and_weather": "Mist over the water.", "venus_message": "", "happenings": []}
CFG = {"hint_chance": 0.5, "underwater_reach": "deep_water", "open_water_reach": "lake_surface"}


def _place(neighbours, reaches=(), hints=("A damp draft.", "A far drip.", "A cool shimmer.")):
    return {"neighbours": list(neighbours), "reaches": [{"id": i, "quality": q} for i, q in reaches],
            "wandering_hints": list(hints)}


# A small lakeside: two dry places, a creek (dry), open water, the deep, and a dry cave beside the deep.
WORLD = {
    "_reaches": {"deep_water": "below", "lake_surface": "surface"},
    "Porch": _place(["Dock", "Woods"]),
    "Woods": _place(["Porch", "Creek", "Cave"]),
    "Creek": _place(["Woods"], hints=()),
    "Dock": _place(["Porch", "Surface"], [("lake_surface", "direct")]),
    "Surface": _place(["Dock", "Deep", "Cave"], [("lake_surface", "direct"), ("deep_water", "looking_down")]),
    "Deep": _place(["Surface", "Cave"], [("deep_water", "direct"), ("lake_surface", "from_below")]),
    "Cave": _place(["Woods", "Surface", "Deep"], [("deep_water", "looking_down")]),
}


def _resident(known, whereabouts=None):
    character = {"world": {"known_places": list(known)}}
    if whereabouts:
        character["whereabouts"] = dict(whereabouts)
    return character


CAT = _resident(["Porch", "Dock", "Surface"])
JELLYFISH = _resident(["Surface", "Deep"], {"Surface": 10, "Deep": 5, "away": 80})
ANGLERFISH = _resident(["Deep"], {"Deep": 25, "away": 75})
AXOLOTL = _resident(["Deep", "Surface", "Dock"], {"Deep": 5, "Cave": 3})


@pytest.fixture(autouse=True)
def fixed_settings(monkeypatch):
    monkeypatch.setattr(wandering, "settings", lambda: dict(CFG))


def test_place_zones_come_from_reaches():
    zones = {p: wandering.place_zone(WORLD, p) for p in WORLD if not p.startswith("_")}
    assert zones == {"Porch": "dry", "Woods": "dry", "Creek": "dry", "Dock": "dry",
                     "Surface": "open_water", "Deep": "underwater", "Cave": "dry"}
    assert wandering.place_zone(WORLD, "Nowhere") is None


def test_body_kinds_are_derived_from_known_places_and_whereabouts():
    labels = vctx.load_block_text()["navigation"]
    assert wandering.body_and_habitat(CAT, WORLD) == labels["body_dry_footed"] == "dry-footed"
    assert wandering.body_and_habitat(JELLYFISH, WORLD) == labels["body_aquatic_only"] == "aquatic-only"
    assert wandering.body_and_habitat(ANGLERFISH, WORLD) == labels["body_deep_water"] == "deep-water"
    assert wandering.body_and_habitat(AXOLOTL, WORLD) == labels["body_amphibious"] == "amphibious"
    assert wandering.body_and_habitat(_resident(["a place off the map"]), WORLD) is None


@pytest.mark.parametrize(("character", "origin", "landed", "problem"), [
    (CAT, "Porch", "Woods", None),                       # next to where it started
    (CAT, None, "Woods", None),                          # next to a place it knows
    (CAT, "Porch", "Creek", "next to neither"),          # two steps past the edge
    (CAT, "Surface", "Deep", "beyond a dry_footed body"),  # habitat: no cat in the deep
    (JELLYFISH, "Surface", "Dock", "beyond a aquatic_only body"),
    (ANGLERFISH, "Deep", "Surface", "beyond a deep_water body"),
    (AXOLOTL, "Deep", "Cave", None),
    (CAT, "Porch", "Nowhere", "not a place on the map"),
])
def test_check_landing(character, origin, landed, problem):
    problems = wandering.check_landing(WORLD, landed, origin=origin, character=character)
    if problem is None:
        assert problems == []
    else:
        assert any(problem in p for p in problems), problems


def _nav_caller(resolved, seen):
    def caller(label, messages, schema):
        seen.append((label, messages, schema))
        return {"parsed": {"resolved_place": resolved, "reason": "Followed the drift."}}
    return caller


def test_wander_landing_that_holds_moves_the_resident_and_is_logged():
    seen = []
    hint = {"from_place": "Porch", "hint": "A damp draft."}
    result = navigation.interpret_opening(
        _nav_caller("Woods", seen), resident_id="cat", intention="past the porch rail toward the damp draft",
        resident_map=resident_map.entries(CAT, "cat"), places=WORLD, current_place="Porch",
        character=CAT, wandering_hint=hint)
    assert result["resolved_place"] == "Woods"
    assert result["wander"] == {"landed": "Woods", "held": True, "problems": []}
    _, messages, _ = seen[0]
    assert messages[0]["content"] == navigation.PROMPT.read_text(encoding="utf-8")
    data = json.loads(messages[1]["content"])
    assert data[navigation.WANDERING_HINT_KEY] == hint
    assert data[navigation.BODY_AND_HABITAT_KEY] == "dry-footed"
    assert all(wandering.HINTS_KEY not in info for info in data["world_map"].values())


@pytest.mark.parametrize(("character", "origin", "landed"), [
    (CAT, "Porch", "Creek"),      # not adjacent
    (CAT, "Surface", "Deep"),     # habitat-wrong
])
def test_wander_landing_that_fails_leaves_the_resident_where_they_are(character, origin, landed):
    seen = []
    result = navigation.interpret_opening(
        _nav_caller(landed, seen), resident_id="cat", intention="somewhere past the edge",
        resident_map=resident_map.entries(character, "cat"), places=WORLD, current_place=origin, character=character)
    assert result["resolved_place"] == origin
    assert result["wander"]["landed"] == landed and result["wander"]["held"] is False and result["wander"]["problems"]
    assert len(seen) == 1  # no retry


def test_failed_wander_without_a_place_to_stay_is_away_or_held():
    caller = _nav_caller("Creek", [])
    common = dict(resident_id="cat", intention="past the edge", resident_map=[], places=WORLD,
                  current_place=None, character=CAT)
    assert navigation.interpret_opening(caller, allow_away=True, **common)["resolved_place"] == "away"
    with pytest.raises(RuntimeError, match="episode held"):
        navigation.interpret_opening(caller, **common)


def test_known_places_drawn_in_places_and_legacy_callers_are_not_wanders():
    seen = []
    known = navigation.interpret_opening(_nav_caller("Dock", seen), resident_id="cat", intention="the dock",
                                         resident_map=[], places=WORLD, current_place="Porch", character=CAT)
    assert "wander" not in known
    drawn = navigation.interpret_opening(_nav_caller("Creek", seen), resident_id="cat", intention="to my friend",
                                         resident_map=[], places=WORLD, current_place=None, allow_away=True,
                                         character=CAT, drawn_toward="Creek")
    assert drawn["resolved_place"] == "Creek" and "wander" not in drawn
    legacy = navigation.interpret_opening(_nav_caller("Creek", seen), resident_id="cat", intention="x",
                                          resident_map=[], places=WORLD, current_place="Porch")
    assert legacy["resolved_place"] == "Creek" and "wander" not in legacy
    data = json.loads(seen[-1][1][1]["content"])
    assert data[navigation.WANDERING_HINT_KEY] is None and data[navigation.BODY_AND_HABITAT_KEY] is None


def test_navigation_prompt_names_both_inputs_and_offers_wandering():
    text = navigation.PROMPT.read_text(encoding="utf-8")
    assert f"`{navigation.WANDERING_HINT_KEY}`" in text and f"`{navigation.BODY_AND_HABITAT_KEY}`" in text
    assert "wanders past the edge" in text


def test_hint_candidates_stay_inside_the_body_horizon():
    # Cat: unknown neighbours are Woods (dry, from Porch), Deep (underwater, filtered) and Cave (dry, from Surface).
    assert sorted(wandering.hint_candidates(CAT, WORLD)) == [("Porch", "Woods"), ("Surface", "Cave")]
    assert wandering.hint_candidates(JELLYFISH, WORLD) == []   # never topside
    assert wandering.hint_candidates(ANGLERFISH, WORLD) == []  # never topside
    # Places without hints are skipped: a cat that knows Woods gets nothing from the hintless Creek.
    cat_in_woods = _resident(["Porch", "Dock", "Surface", "Woods"])
    assert ("Woods", "Creek") not in wandering.hint_candidates(cat_in_woods, WORLD)


def test_hint_frequency_follows_the_configured_chance(monkeypatch):
    rolls = [wandering.roll_hint(CAT, WORLD, seed=s, episode=3, resident_id="cat") for s in range(400)]
    share = sum(r["shown"] for r in rolls) / len(rolls)
    assert 0.4 < share < 0.6
    shown = next(r for r in rolls if r["shown"])
    assert shown["place"] in {"Woods", "Cave"} and shown["hint"] in WORLD[shown["place"]]["wandering_hints"]
    assert shown["from_place"] in {"Porch", "Surface"} and shown["from_label"] == shown["from_place"]
    for chance, expected in ((0, False), (1, True)):
        monkeypatch.setattr(wandering, "settings", lambda chance=chance: {**CFG, "hint_chance": chance})
        assert {wandering.roll_hint(CAT, WORLD, seed=s, episode=3, resident_id="cat")["shown"] for s in range(50)} == {expected}
    assert wandering.roll_hint(ANGLERFISH, WORLD, seed=1, episode=3, resident_id="anglerfish") is None


def test_config_sets_one_in_two_by_default():
    assert config.wandering_settings()["hint_chance"] == 0.5


# ---- in the assembled opening (stand-in world) ----

def _standin():
    paths = config.story_paths()
    _, characters = vctx.load_characters(paths["worldbuilding"])
    return paths, characters, vctx.load_places(paths["worldbuilding"])


def _opening(characters, dice, resident="cat", origin="The Porch"):
    paths = config.story_paths()
    return vctx.assemble_context(
        "resident.opening", resident_id=resident, worldbuilding=paths["worldbuilding"], story_dir=paths["story"],
        characters_override=characters, divination=DIVINATION, opening_origin=origin,
        opening_dice=dice, episode_num=4)


def _evening_meta(prompt):
    return next(b.meta for b in prompt.blocks if b.block_id == "evening_situation")


def test_hint_is_rendered_with_the_known_place_in_the_residents_own_words(monkeypatch):
    paths, characters, places = _standin()
    if not any(info.get("wandering_hints") for info in places.values() if isinstance(info, dict)):
        pytest.skip("this world's places.toml carries no wandering_hints")
    monkeypatch.setattr(wandering, "settings", lambda: {**CFG, "hint_chance": 1})
    known = resident_map.names(characters["cat"])
    characters["cat"]["world"]["known_places"] = [("the creaky porch" if p == "The Porch" else p) for p in known]
    prompt = _opening(characters, vdice.Dice(seed=11))
    meta = _evening_meta(prompt)["wandering_hint"]
    labels = vctx.load_block_text()["evening"]
    assert meta["place"] not in known and meta["place"] != "The Deep"
    assert meta["hint"] in places[meta["place"]]["wandering_hints"]
    expected_label = "the creaky porch" if meta["from_place"] == "The Porch" else meta["from_place"]
    line = labels["wandering_hint_item"].replace("{from_place}", expected_label).replace("{hint}", meta["hint"])
    assert meta["line"] == line
    assert prompt.verbatim.find(labels["wandering_hint_heading"] + "\n" + line) > prompt.verbatim.find(labels["places"].split("{")[0])
    assert meta["place"] not in prompt.verbatim.split(labels["wandering_hint_heading"])[1]


def test_hint_roll_leaves_the_nights_other_dice_unchanged(monkeypatch):
    _, characters, _ = _standin()
    monkeypatch.setattr(wandering, "settings", lambda: {**CFG, "hint_chance": 1})
    with_hint = vdice.Dice(seed=23)
    _opening(characters, with_hint)
    monkeypatch.setattr(wandering, "roll_hint", lambda *args, **kwargs: None)
    without = vdice.Dice(seed=23)
    _opening(characters, without)
    assert with_hint.rng.getstate() == without.rng.getstate()
    strip = lambda log: [{k: v for k, v in r.items() if k != "seq"} for r in log if r["kind"] != "wandering hint"]
    assert strip(with_hint.log) == strip(without.log)
    hint_rolls = [r for r in with_hint.log if r["kind"] == "wandering hint"]
    if hint_rolls:
        assert hint_rolls[0]["outcome"] == "shown" and hint_rolls[0]["who"] == "cat"


def test_resident_evening_prompt_is_the_one_the_opening_loads():
    _, characters, _ = _standin()
    text = (Path(__file__).resolve().parent.parent / "prompts" / "roles" / "resident-evening.md").read_text(encoding="utf-8")
    assert "wander past the edge of what you know" in text
    assert text.strip() in _opening(characters, None).verbatim


def test_where_unfamiliar_only_on_the_wander_arrival_round():
    _, characters, _ = _standin()
    labels = vctx.load_block_text()["round"]
    unknown = "The Root Hollow"
    assert unknown not in resident_map.names(characters["cat"])

    def where(**flags):
        rd = {"place": unknown, "previous_outcome": "", "notices": [], **flags}
        return vctx.assemble_context("resident.round", resident_id="cat", characters_override=characters,
                                     divination=DIVINATION, round_data=rd).verbatim

    arrival = where(wander_arrival=True)
    assert labels["where"].replace("{place}", labels["where_unfamiliar"]) in arrival
    assert labels["where"].replace("{place}", "an unfamiliar place") in where(wander_arrival=False)
    assert labels["where"].replace("{place}", "an unfamiliar place") in where()
    known = vctx.assemble_context("resident.round", resident_id="cat", characters_override=characters,
                                  divination=DIVINATION,
                                  round_data={"place": "The Porch", "previous_outcome": "", "notices": [],
                                              "wander_arrival": True}).verbatim
    assert labels["where_unfamiliar"] not in known


def test_a_discovered_place_joins_the_map_and_stops_being_a_wander():
    before = _resident(["Porch", "Dock", "Surface"])
    assert not wandering.is_known(before, WORLD, "Woods")
    entries = resident_map.entries(before, "cat")
    updated, _ = resident_map.apply_edits(entries, {"append": [{"place": "Woods", "knowledge": [{
        "kind": "visited", "description": "Damp under the trees.",
        "experiences": [{"episode_id": "episode-004", "experience": "Wandered in past the porch rail."}]}],
        "spatial_relationships": []}], "revise": []}, resident="cat", episode=4, allowed={"episode-004"},
        known_residents=set())
    after = {"world": {"known_places": updated}}
    assert wandering.is_known(after, WORLD, "Woods")
    assert ("Porch", "Woods") not in wandering.hint_candidates(after, WORLD)
    result = navigation.interpret_opening(_nav_caller("Woods", []), resident_id="cat", intention="the woods",
                                          resident_map=updated, places=WORLD, current_place="Porch", character=after)
    assert "wander" not in result

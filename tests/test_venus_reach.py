"""Shared reach precedence, vantage, turn footprints, and Catching."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import venus_context as context
import venus_dice as dice
import venus_narrator as narrator
import venus_night as night
import venus_reach as reach


SKY = {
    "The Study": "through_window", "The Porch": "direct", "The Forest": "in_gaps",
    "The Dock": "direct", "The Water's Surface": "direct", "The Deep": "refracted",
    "The Headland Bluff": "direct", "The Overgrown Glasshouse": "through_window",
    "The Woodland Creek": "in_gaps", "The Garden Terrace": "direct",
    "The Old Orchard": "in_gaps", "The Clover Meadow": "direct", "The Warm Spring": "in_gaps",
    "The Fern Fen": "in_gaps", "The Lichen Stones": "in_gaps",
}
WOODLAND = {
    "The Porch": "distant", "The Forest": "direct", "The Headland Bluff": "direct",
    "The Woodland Creek": "direct", "The Garden Terrace": "distant", "The Old Orchard": "direct",
    "The Clover Meadow": "direct", "The Warm Spring": "direct", "The Fern Fen": "direct",
    "The Lichen Stones": "direct",
}
FRESHWATER = {"The Dock": "distant", "The Woodland Creek": "direct",
              "The Warm Spring": "direct", "The Fern Fen": "direct"}
VANTAGE = context.load_block_text()["reach_vantage"]


@pytest.fixture
def places():
    media = {"sky": SKY, "woodland_air": WOODLAND, "freshwater": FRESHWATER,
             "lake_surface": {"The Dock": "direct", "The Deep": "from_below"},
             "deep_water": {"The Deep": "direct", "The Water's Surface": "looking_down"}}
    data = {"_reaches": {ident: ident for ident in media}}
    for place in [*SKY, "The Grotto", "The Toolshed", "The Root Hollow"]:
        data[place] = {"reaches": [{"id": ident, "quality": coverage[place]}
                                  for ident, coverage in media.items() if place in coverage]}
    data["The Forest"]["neighbours"] = ["The Toolshed", "The Root Hollow"]
    data["The Toolshed"]["neighbours"] = ["The Forest"]
    data["The Root Hollow"]["neighbours"] = ["The Forest"]
    return data


def cue(origin, what="Copper sails turn in the open air.", edge="a soft ticking"):
    return {"from": origin, "what": what, "edge": edge}


@pytest.mark.parametrize(("medium", "coverage"), [("sky", SKY), ("woodland_air", WOODLAND), ("freshwater", FRESHWATER)])
def test_reaches_cover_exact_place_sets(places, medium, coverage):
    expanded = reach.expand_sensing([cue(medium)], places, vantage=VANTAGE)
    assert {sense["from"] for sense in expanded} == set(coverage)
    assert all(sense["edge"] == cue(medium)["edge"] for sense in expanded)


def test_vantage_and_precedence(places):
    sky = cue("sky")
    woodland = cue("woodland_air", "Pine needles shake.")
    lake = cue("lake_surface", "Wind ruffles the lake.")
    deep = cue("deep_water", "A pebble rolls.")

    def expanded(*entries):
        return {s["from"]: s["what"] for s in reach.expand_sensing(list(entries), places, vantage=VANTAGE)}

    assert expanded(sky)["The Study"] == "Through the glass: " + sky["what"]
    assert expanded(sky)["The Forest"] == "Through gaps in the canopy: " + sky["what"]
    assert expanded(woodland)["The Porch"] == "Carrying from farther off: " + woodland["what"]
    assert expanded(deep)["The Water's Surface"] == "Down through the dark water: " + deep["what"]
    assert expanded(sky)["The Deep"] == "Refracted down through the water from above: " + sky["edge"]
    assert expanded(lake)["The Deep"] == "Felt from the water's surface far above: " + lake["edge"]
    assert expanded(deep, sky)["The Deep"] == deep["what"]
    assert expanded(woodland, sky)["The Forest"] == woodland["what"]
    assert expanded(sky, lake)["The Dock"] == lake["what"]
    override = cue("The Deep", "A pattern forms in the silt.")
    assert expanded(override, sky)["The Deep"] == override["what"]
    assert reach.edge_only_places([sky], places) == {"The Deep"}
    assert reach.edge_only_places([sky, override], places) == set()
    assert reach.expand_sensing([sky], {"_reaches": {}, "The Deep": {}}, vantage=VANTAGE) == []


@pytest.mark.parametrize("medium", ["sky", "woodland_air"])
@pytest.mark.parametrize("turn", ["hides", "deepens", "echoes"])
def test_turn_effects_and_updates_keep_compact_keys(places, medium, turn):
    entries = [cue(medium)]
    h = {"name": "A ticking", "id": "h-1", "where": "The Forest", "how_it_can_be_sensed": entries}
    roller = dice.Dice(31, rules={"turns": {turn: 1}})
    effect = narrator.roll_happening_turn(roller, h, places)
    assert effect["previous_places"] == [medium]
    if turn == "echoes":
        [added] = effect["target_places"]
        assert added in {"The Toolshed", "The Root Hollow"}
        assert set(effect["places"]) == {medium, added}
    else:
        assert effect["places"] == [medium]
    row = cue(medium, "The pattern quickens.")
    update = {"name": h["name"], "still_active": True, "sensed_by_place": [row]}
    [resolved], _, _ = narrator.enforce_happening_updates([h], [update], {h["name"]: effect}, {h["name"]: h})
    assert {s["from"] for s in resolved["sensed_by_place"]} == set(effect["places"])
    assert row in resolved["sensed_by_place"]
    assert resolved["edge_only"] == (turn == "hides")


@pytest.mark.parametrize(("footprint", "was_shared", "shared"), [
    (["sky"], False, True),
    (["The Forest", "sky"], False, True),
    (["The Forest"], True, True),
    (["The Forest"], False, False),
])
def test_reveals_uses_the_happenings_shared_footprint(places, footprint, was_shared, shared):
    name, origin = "A ticking", "The Forest"
    happening = {"name": name, "where": origin, "edge_only": True,
                 "how_it_can_be_sensed": [cue(place) for place in footprint]}
    roller = dice.Dice(31, rules={"turns": {"reveals": 1}})
    effect = narrator.roll_happening_turn(roller, happening, places, shared_footprint=was_shared)
    block_text = context.load_block_text()
    labels = block_text["narrator_resolve"]
    line = context._happening_turn_line({"block_text": block_text, "block_text_used": set()}, name, effect)
    key = "turn_effect_reveals_shared" if shared else "turn_effect_reveals"
    text = labels[key].format(origin=origin, places=", ".join(footprint))
    assert line == labels["happening_turn_effect"].format(name=name, turn="reveals", effect=text)
    assert effect["places"] == footprint and not effect["edge_only"]


def test_catching_expands_full_open_cues_but_delivers_only_edges_to_shelters_and_deep(places, monkeypatch):
    monkeypatch.setattr(dice.Dice, "d20", lambda self: 20)
    sky = cue("sky")
    div = {"happenings": [{"name": "A ticking", "how_it_can_be_sensed": [sky]}]}
    for place in ("The Forest", "The Toolshed", "The Root Hollow", "The Deep"):
        roller = dice.Dice(7, characters={"cat": {"stats": {"perception": {"value": 3}}}})
        [notice], [detail] = night.roll_catching_for_place(roller, "cat", place, div, places, keen_on="yes")
        if place == "The Forest":
            assert notice["caught"] == "full" and sky["what"] in notice["text"]
        else:
            assert notice["caught"] == "edge" and sky["what"] not in notice["text"]
            assert sky["edge"] in notice["text"]
        assert detail["from_neighbour"] == (place in {"The Toolshed", "The Root Hollow"})


def test_a_carried_scent_arrives_faintly_away_from_where_it_lives():
    places = {"_reaches": {"woodland_air": "", "sky": ""},
              **{n: {"reaches": [{"id": "woodland_air", "quality": "direct"}, {"id": "sky", "quality": "direct"}]}
                 for n in ("Hollow", "Bluff")}}
    scent = [{"from": "woodland_air", "what": "wet velvet and cedar", "edge": "a soft breath"}]
    sensed = {s["from"]: s["what"] for s in reach.expand_sensing(scent, places, home="Hollow")}
    assert sensed == {"Hollow": "wet velvet and cedar", "Bluff": "a soft breath"}
    assert reach.edge_only_places(scent, places, "Hollow") == {"Bluff"}
    # Named outright, or seen in the sky, or with no one place to live in: whole.
    assert reach.edge_only_places(scent + [{"from": "Bluff", "what": "x", "edge": "y"}], places, "Hollow") == set()
    assert reach.edge_only_places([{"from": "sky", "what": "x", "edge": "y"}], places, "Hollow") == set()
    assert reach.edge_only_places(scent, places, "the whole shore") == set()

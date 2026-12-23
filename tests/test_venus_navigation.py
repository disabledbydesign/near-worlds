"""Brief 24: every Opening and move is read by the Narrator against the places in reach, and dice land it."""
import json
import random
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import venus_context as vctx  # noqa: E402
import venus_dice as vdice  # noqa: E402
import venus_navigation as navigation  # noqa: E402
import venus_resident_map as resident_map  # noqa: E402
import venus_wandering as wandering  # noqa: E402

CFG = {"hint_chance": 0.5, "underwater_reach": "deep_water", "open_water_reach": "lake_surface"}


def _place(neighbours, reaches=(), open_to=("the dusk",)):
    return {"neighbours": list(neighbours), "reaches": [{"id": i, "quality": q} for i, q in reaches],
            "open_to": list(open_to), "wandering_hints": ["A damp draft."]}


# Two dry rooms, a porch and woods, a dock, open water, the deep and a dry cave beside the deep.
WORLD = {
    "_reaches": {"deep_water": "below", "lake_surface": "surface"},
    "The Study": _place(["The Porch"]),
    "The Porch": _place(["The Study", "The Dock", "The Woods"]),
    "The Woods": _place(["The Porch", "The Creek", "The Cave"]),
    "The Creek": _place(["The Woods"]),
    "The Dock": _place(["The Porch", "The Surface"], [("lake_surface", "direct")]),
    "The Surface": _place(["The Dock", "The Deep", "The Cave"], [("lake_surface", "direct"), ("deep_water", "looking_down")]),
    "The Deep": _place(["The Surface", "The Cave"], [("deep_water", "direct"), ("lake_surface", "from_below")]),
    "The Cave": _place(["The Woods", "The Surface", "The Deep"], [("deep_water", "looking_down")]),
}
DESCRIPTIONS = {name: f"Seed words for {name}." for name in WORLD if not name.startswith("_")}


def _resident(known, whereabouts=None):
    character = {"world": {"known_places": list(known)}}
    if whereabouts:
        character["whereabouts"] = dict(whereabouts)
    return character


CAT = _resident(["The Study", "The Porch", "The Dock"])                      # dry-footed
JELLYFISH = _resident(["The Surface", "The Deep"], {"The Surface": 5, "away": 5})  # aquatic-only
AXOLOTL = _resident(["The Deep", "The Surface", "The Dock"])                # amphibious


@pytest.fixture(autouse=True)
def fixed_settings(monkeypatch):
    monkeypatch.setattr(wandering, "settings", lambda: dict(CFG))


def _caller(*replies, seen=None):
    """A navigation caller giving `replies` in turn (each a list of fitting places, or a whole parsed reply)."""
    queue = list(replies)

    def caller(label, messages, schema):
        if seen is not None:
            seen.append((label, messages, schema))
        reply = queue.pop(0)
        parsed = reply if not isinstance(reply, list) else {"pull": "A cool draft.", "fitting_places": reply,
                                                            "reason": "It fits."}
        return {"parsed": parsed, "raw": {"message": {"content": json.dumps(parsed)}}, "seconds": 0}
    return caller


def _payload(messages):
    intro, body = messages[1]["content"].split("\n\n", 1)
    return intro, json.loads(body)


# ---- a known place is read by the call too: code never matches words in a reply ----

@pytest.mark.parametrize("where", ["The Dock", "the dock.", "past the Dock toward a velvety echo", "somewhere warm"])
def test_every_opening_is_read_by_the_call_even_a_plainly_named_place(where):
    seen = []
    result = navigation.resolve_opening(_caller(["The Dock"], seen=seen), vdice.Dice(seed=1), resident_id="cat",
                                        character=CAT, places=WORLD, current_place="The Study", where_i_go=where)
    assert len(seen) == 1 and _payload(seen[0][1])[1]["where_i_go"] == where
    assert result["resolved_place"] == "The Dock" and result["how"] == "navigation call"
    assert result["wander"]["new_to_resident"] is False


def test_the_replys_words_never_overrule_the_calls_reading():
    result = navigation.resolve_opening(_caller(["The Porch"]), vdice.Dice(seed=1), resident_id="cat", character=CAT,
                                        places=WORLD, current_place="The Study", where_i_go="The Dock")
    assert result["resolved_place"] == "The Porch"


# ---- the places a wander could reach ----

def test_opening_candidates_follow_adjacency_and_keep_hints_out():
    places = navigation.reachable_places(CAT, WORLD, "The Study", descriptions=DESCRIPTIONS)
    names = [p["place"] for p in places]
    # Next to the Study or to a known place (Porch, Dock), plus the known places; the Creek is two steps out,
    # the Surface is open water beyond a dry-footed body.
    assert names == ["The Study", "The Porch", "The Woods", "The Dock"]
    woods = next(p for p in places if p["place"] == "The Woods")
    assert woods == {"place": "The Woods", "known_to_resident": False, "resident_name": None,
                     "neighbours": ["The Porch", "The Creek", "The Cave"], "open_to": ["the dusk"],
                     "description": "Seed words for The Woods."}
    assert next(p for p in places if p["place"] == "The Porch")["known_to_resident"] is True
    assert all(wandering.HINTS_KEY not in p for p in places)


def test_first_night_candidates_come_from_the_known_places_alone():
    names = [p["place"] for p in navigation.reachable_places(CAT, WORLD, None)]
    assert names == ["The Study", "The Porch", "The Woods", "The Dock"]
    assert navigation.reachable_places(_resident([]), WORLD, None) == []


@pytest.mark.parametrize(("character", "current", "inside", "outside"), [
    (CAT, "The Dock", {"The Woods", "The Dock"}, {"The Surface", "The Deep"}),
    (JELLYFISH, "The Surface", {"The Surface", "The Deep"}, {"The Dock", "The Cave"}),
    (AXOLOTL, "The Deep", {"The Cave", "The Deep", "The Dock", "The Porch"}, {"The Study"}),
])
def test_candidates_stay_within_the_body(character, current, inside, outside):
    names = {p["place"] for p in navigation.reachable_places(character, WORLD, current)}
    assert inside <= names and not (outside & names)


def test_round_candidates_are_the_current_neighbours_and_known_places_within_the_body():
    names = [p["place"] for p in navigation.reachable_places(CAT, WORLD, "The Porch", mode="round")]
    assert names == ["The Study", "The Porch", "The Woods", "The Dock"]
    names = [p["place"] for p in navigation.reachable_places(CAT, WORLD, "The Dock", mode="round")]
    assert "The Woods" not in names and "The Surface" not in names  # Woods is not next to the Dock


def test_a_round_always_lists_where_the_resident_is_even_unknown_to_it():
    entry = next(p for p in navigation.reachable_places(CAT, WORLD, "The Woods", mode="round") if p["place"] == "The Woods")
    assert entry["known_to_resident"] is False and entry["resident_name"] is None


def test_a_wandered_entry_counts_as_known_through_its_private_link():
    cat = _resident(list(CAT["world"]["known_places"]))
    resident_map.add_wandered(cat, "cat", resident_map.wandered_entry(
        "cat", episode=3, where_i_go="past the rail after the damp draft", canonical="The Woods"))
    woods = next(p for p in navigation.reachable_places(cat, WORLD, "The Study") if p["place"] == "The Woods")
    assert woods["known_to_resident"] is True and woods["resident_name"] == "past the rail after the damp draft"
    assert "The Creek" in {p["place"] for p in navigation.reachable_places(cat, WORLD, "The Study")}


# ---- the call, its schema and its retry ----

def test_schema_is_pull_then_fitting_places_then_reason_with_the_listed_names():
    schema = navigation.wander_schema(["The Porch", "The Woods"], may_be_away=False)
    assert schema == {
        "type": "object",
        "properties": {
            "pull": {"type": "string"},
            "on_the_lakeside": {"type": "boolean"},
            "left_behind": {"anyOf": [{"type": "string", "enum": ["The Porch", "The Woods"]}, {"type": "null"}]},
            "fitting_places": {"type": "array", "uniqueItems": True,
                               "items": {"type": "string", "enum": ["The Porch", "The Woods"]}},
            "reason": {"type": "string"},
        },
        "required": ["pull", "on_the_lakeside", "left_behind", "fitting_places", "reason"],
        "additionalProperties": False,
    }
    assert list(schema["properties"]) == ["pull", "on_the_lakeside", "left_behind", "fitting_places", "reason"]
    away = navigation.wander_schema(["The Porch"], may_be_away=True)
    assert away["properties"]["fitting_places"]["items"]["enum"] == ["The Porch", "away"]


def test_the_call_sends_the_payload_gemini_named():
    seen = []
    hint = {"from_place": "The Porch", "hint": "A damp draft."}
    navigation.resolve_opening(_caller(["The Woods"], seen=seen), vdice.Dice(seed=1), resident_id="cat",
                               resident_name="The Cat", character=CAT, places=WORLD, current_place="The Study",
                               where_i_go="past the rail after a draft", opening_or_action="I slip out.",
                               wandering_hint=hint, descriptions=DESCRIPTIONS)
    label, messages, schema = seen[0]
    assert label == "narrator.navigation.opening.cat"
    assert messages[0]["content"] == navigation.PROMPT.read_text(encoding="utf-8")
    intro, data = _payload(messages)
    assert intro == vctx.load_block_text()["navigation"]["wander_user_intro"]
    assert list(data) == ["resident", "resident_name", "body_and_habitat", "current_place", "where_i_go",
                          "opening_or_action", "wandering_hint", "others_tonight", "may_be_away", "reachable_places"]
    assert data["resident_name"] == "The Cat" and data["body_and_habitat"] == "dry-footed"
    assert data["opening_or_action"] == "I slip out." and data["wandering_hint"] == hint
    assert schema["properties"]["fitting_places"]["items"]["enum"] == [p["place"] for p in data["reachable_places"]]


def test_others_tonight_says_where_each_one_is_and_what_the_mover_last_saw():
    others = [{"resident": "octopus", "name": "The Octopus", "place": "The Study", "last_seen": None},
              {"resident": "inkblob", "name": "The Inkblob", "place": "The Woods", "last_seen": "The Porch"},
              {"resident": "axolotl", "name": "The Axolotl", "place": "The Deep", "last_seen": "The Study"},
              {"resident": "jellyfish", "name": "The Jellyfish", "place": "The Surface", "last_seen": None}]
    seen = []
    navigation.resolve_opening(_caller(["The Porch"], seen=seen), vdice.Dice(seed=1), resident_id="cat", character=CAT,
                               places=WORLD, current_place="The Study", where_i_go="after the Inkblob", others=others)
    rows = _payload(seen[0][1])[1]["others_tonight"]
    assert list(rows[0]) == ["resident", "name", "actual_place", "beside_them", "last_seen_place"]
    assert [(r["actual_place"], r["beside_them"], r["last_seen_place"]) for r in rows] == [
        ("The Study", True, "The Study"), ("The Woods", False, "The Porch"),
        ("The Deep", False, None),      # last seen right here, and gone: nothing known of where
        ("The Surface", False, None)]


def test_one_retry_when_no_listed_place_comes_back():
    seen = []
    result = navigation.resolve_opening(_caller(["The Glade", "The Glade"], ["The Woods"], seen=seen),
                                        vdice.Dice(seed=1), resident_id="cat", character=CAT, places=WORLD,
                                        current_place="The Study", where_i_go="into the green dark")
    assert len(seen) == 2 and result["resolved_place"] == "The Woods"
    retry = seen[1][1]
    expected = vctx.load_block_text()["navigation"]["wander_retry"].replace(
        "{issue}", 'fitting_places: ["The Glade", "The Glade"]')
    assert retry[-1] == {"role": "user", "content": expected}
    assert retry[-2]["role"] == "assistant" and "The Glade" in retry[-2]["content"]
    assert result["wander"]["retried"]["issue"] == 'fitting_places: ["The Glade", "The Glade"]'


def test_a_partly_listed_reply_keeps_its_listed_places_without_a_retry():
    seen = []
    result = navigation.resolve_opening(_caller(["The Glade", "The Woods", "The Woods"], seen=seen),
                                        vdice.Dice(seed=1), resident_id="cat", character=CAT, places=WORLD,
                                        current_place="The Study", where_i_go="into the green dark")
    assert len(seen) == 1 and result["wander"]["fitting_places"] == ["The Woods"]


# ---- the dice ----

def test_dice_pick_evenly_among_fitting_places_and_log_it():
    fitting = ["The Porch", "The Woods", "The Dock"]
    dice = vdice.Dice(seed=9)
    result = navigation.resolve_opening(_caller(fitting), dice, resident_id="cat", character=CAT, places=WORLD,
                                        current_place="The Study", where_i_go="out into the evening")
    roll = dice.log[-1]
    assert roll["kind"] == "wander landing" and roll["who"] == "cat"
    assert roll["inputs"]["fitting_places"] == fitting and roll["inputs"]["weights"] == dict.fromkeys(fitting, 1.0)
    assert roll["outcome"] == result["resolved_place"] == random.Random(9).choices(fitting, weights=[1, 1, 1])[0]
    assert result["wander"]["roll"] == {"seq": roll["seq"], "kind": "wander landing", "outcome": roll["outcome"]}
    picks = {navigation.resolve_opening(_caller(fitting), vdice.Dice(seed=s), resident_id="cat", character=CAT,
                                        places=WORLD, current_place="The Study",
                                        where_i_go="out into the evening")["resolved_place"] for s in range(40)}
    assert picks == set(fitting)


def test_a_single_fitting_place_is_logged_without_drawing_from_the_dice():
    dice, control = vdice.Dice(seed=4), vdice.Dice(seed=4)
    navigation.resolve_opening(_caller(["The Woods"]), dice, resident_id="cat", character=CAT, places=WORLD,
                               current_place="The Study", where_i_go="out after the draft")
    assert dice.log[-1]["outcome"] == "The Woods" and dice.log[-1]["note"] == "only one fitting place"
    assert dice.rng.getstate() == control.rng.getstate()


# ---- the impasse hook: a story slip, never a guess ----

def test_nothing_to_list_is_an_impasse_without_a_call():
    seen = []
    result = navigation.resolve_opening(_caller(seen=seen), vdice.Dice(seed=1), resident_id="cat",
                                        character=_resident([]), places=WORLD, current_place=None,
                                        where_i_go="somewhere warm")
    assert seen == []
    assert result["resolved_place"] is None and result["impasse"] == "no reachable places"
    assert result["wander"]["new_to_resident"] is False  # never a place found by wandering


def test_not_on_the_lakeside_outweighs_any_place_named_beside_it():
    dice, seen = vdice.Dice(seed=1), []
    result = navigation.resolve_opening(
        _caller({"pull": "x", "on_the_lakeside": False, "fitting_places": ["The Porch"], "reason": "x"}, seen=seen),
        dice, resident_id="cat", character=CAT, places=WORLD, current_place="The Study", where_i_go="into the green dark")
    assert len(seen) == 1 and result["impasse"] == "no corner of the lakeside" and not dice.log


@pytest.mark.parametrize("behind, named, rolled", [
    ("The Porch", ["The Porch", "The Study"], ["The Study"]),   # past the Porch is not the Porch
    ("The Porch", ["The Porch", "The Study", "The Dock"], ["The Dock"]),  # nor the Study, where it set out
    (None, ["The Porch", "The Study"], ["The Porch", "The Study"]),
    ("The Porch", ["The Porch"], ["The Porch"])])               # nothing else named: it stays
def test_the_place_left_behind_is_never_where_they_land(behind, named, rolled):
    result = navigation.resolve_opening(
        _caller({"pull": "x", "on_the_lakeside": True, "left_behind": behind, "fitting_places": named, "reason": "x"}),
        vdice.Dice(seed=1), resident_id="cat", character=CAT, places=WORLD, current_place="The Study", where_i_go="past the Porch")
    assert result["wander"]["fitting_places"] == rolled and result["wander"]["left_behind"] == behind


def test_an_empty_list_is_an_answer_and_is_not_asked_again():
    dice, seen = vdice.Dice(seed=1), []
    result = navigation.resolve_opening(_caller({"pull": "x", "fitting_places": [], "reason": "x"}, seen=seen),
                                        dice, resident_id="cat", character=CAT, places=WORLD,
                                        current_place="The Study", where_i_go="into the green dark")
    assert len(seen) == 1 and result["impasse"] == "no corner of the lakeside" and result["resolved_place"] is None
    assert not dice.log  # nothing was rolled


def test_a_reply_that_cannot_be_used_twice_is_an_impasse():
    seen = []
    def broken(label, messages, schema):
        seen.append(label)
        return {"parsed": None, "raw": {}, "seconds": 0}
    result = navigation.resolve_opening(broken, vdice.Dice(seed=1), resident_id="cat", character=CAT, places=WORLD,
                                        current_place="The Study", where_i_go="into the green dark")
    assert len(seen) == 2 and result["impasse"] and result["resolved_place"] is None


def test_the_navigation_prompt_asks_for_places_from_the_list():
    text = navigation.PROMPT.read_text(encoding="utf-8")
    assert "resolved_place" not in text and "`others_tonight`" in text and "`fitting_places`" in text and "`reachable_places`" in text


# ---- past a place, into ground beyond it ----

def _round_words(character, here, words, *replies, seen):
    import venus_narrator as vn
    return vn._navigate_move(resident_id="cat", resident_name="The Cat", character=character, places=WORLD,
                             descriptions=DESCRIPTIONS, current_place=here, move_to=words, what_i_do="I go.",
                             round_num=2, others=[], caller=_caller(*replies, seen=seen), dice=vdice.Dice(seed=3))


def test_past_a_place_opens_the_ground_beyond_it():
    walker = _resident(["The Study", "The Porch", "The Woods"])
    seen = []
    first = {"pull": "x", "on_the_lakeside": True, "left_behind": "The Woods", "fitting_places": ["The Woods"], "reason": "x"}
    result = _round_words(walker, "The Study", "past the Woods", first, {**first, "fitting_places": ["The Creek", "The Cave"]}, seen=seen)
    assert [label for label, _, _ in seen] == ["narrator.navigation.round2.cat", "narrator.navigation.round2.cat.beyond"]
    listed = [{p["place"] for p in _payload(m)[1]["reachable_places"]} for _, m, _ in seen]
    assert "The Creek" not in listed[0] and {"The Creek", "The Cave"} <= listed[1]
    assert result["resolved_place"] in ("The Creek", "The Cave")
    assert result["wander"]["before_looking_beyond"] == first


def test_the_second_look_only_happens_when_there_is_more_ground_to_list():
    first = {"pull": "x", "on_the_lakeside": True, "left_behind": None, "fitting_places": ["The Porch"], "reason": "x"}
    seen = []
    _round_words(CAT, "The Study", "the Porch", first, seen=seen)
    # Everything next to the Study is already listed from the Porch.
    _round_words(CAT, "The Porch", "past the Study", {**first, "left_behind": "The Study", "fitting_places": ["The Woods"]}, seen=seen)
    assert len(seen) == 2

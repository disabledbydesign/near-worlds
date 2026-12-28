"""Brief 24 §3: journeys during a night — reading a round's `move_to`, routes within the body, the
journey record, what the traveller and the Narrator are shown, `journey_choice`, the missed-move
catch, settling and the journal line. Model calls are stubbed."""
import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import config  # noqa: E402
import venus_context as vctx  # noqa: E402
import venus_journeys as journeys  # noqa: E402
import venus_narrator as vnarr  # noqa: E402
from test_venus_narrator import first_contact_stub  # noqa: E402
import venus_navigation as navigation  # noqa: E402
import venus_night as vn  # noqa: E402

DIVINATION = {"sky_and_weather": "Mist over the water.", "venus_message": "", "happenings": []}


def _place(neighbours, reaches=()):
    return {"neighbours": list(neighbours), "reaches": [{"id": i, "quality": q} for i, q in reaches]}


# A small lakeside: dry Porch, Woods, Creek, Dock and Cave; open water at Surface; the Deep below.
WORLD = {
    "_reaches": {"deep_water": "below", "lake_surface": "surface"},
    "Porch": _place(["Dock", "Woods"]),
    "Woods": _place(["Porch", "Creek", "Cave"]),
    "Creek": _place(["Woods"]),
    "Dock": _place(["Porch", "Surface"], [("lake_surface", "direct")]),
    "Surface": _place(["Dock", "Deep", "Cave"], [("lake_surface", "direct"), ("deep_water", "looking_down")]),
    "Deep": _place(["Surface", "Cave"], [("deep_water", "direct"), ("lake_surface", "from_below")]),
    "Cave": _place(["Woods", "Surface", "Deep"], [("deep_water", "looking_down")]),
}
# Two dry shores parted by open water, for a body with no way across.
ISLANDS = {
    "Near Shore": _place(["Channel"]),
    "Channel": _place(["Near Shore", "Far Shore"], [("lake_surface", "direct"), ("deep_water", "looking_down")]),
    "Far Shore": _place(["Channel"]),
}


def _resident(known, whereabouts=None):
    character = {"world": {"known_places": list(known)}}
    if whereabouts:
        character["whereabouts"] = dict(whereabouts)
    return character


AMPHIBIAN = _resident(["Porch", "Deep"])      # dry and underwater: every zone
DRY_FOOT = _resident(["Porch", "Woods", "Cave", "Dock"])
SWIMMER = _resident(["Surface", "Deep"])      # open water and the deep only


# ---- the route helper ----

def test_route_is_the_shortest_path_in_neighbour_order_and_ends_at_the_destination():
    assert navigation.route(WORLD, "Porch", "Deep") == ["Dock", "Surface", "Deep"]
    assert navigation.route(WORLD, "Porch", "Woods") == ["Woods"]
    assert navigation.route(WORLD, "Creek", "Deep") == ["Woods", "Cave", "Deep"]
    assert navigation.first_step(WORLD, "Porch", "Deep") == navigation.route(WORLD, "Porch", "Deep")[0]


def test_route_keeps_to_places_the_body_allows_and_gives_none_without_a_way():
    dry = journeys.body_allows(DRY_FOOT, WORLD)
    assert navigation.route(WORLD, "Dock", "Cave", dry) == ["Porch", "Woods", "Cave"]
    assert navigation.route(WORLD, "Porch", "Deep", dry) is None
    assert navigation.route(WORLD, "Porch", "Porch") is None
    assert navigation.route(WORLD, "Porch", "Nowhere") is None
    assert navigation.route(WORLD, None, "Deep") is None


# ---- planning the round's step ----

def test_a_neighbour_is_a_one_step_move():
    plan = journeys.plan_toward("Woods", character=DRY_FOOT, places=WORLD, current_place="Porch")
    assert plan == {"kind": "step", "destination": "Woods", "step_target": "Woods"}


def test_a_known_place_farther_away_starts_a_journey_along_the_body_valid_route():
    plan = journeys.plan_toward("Deep", character=AMPHIBIAN, places=WORLD, current_place="Porch")
    assert plan == {"kind": "journey", "destination": "Deep", "step_target": "Dock", "route": ["Dock", "Surface", "Deep"]}
    dry = journeys.plan_toward("Cave", character=DRY_FOOT, places=WORLD, current_place="Dock")
    assert dry["route"] == ["Porch", "Woods", "Cave"] and dry["step_target"] == "Porch"
    journey = journeys.new_journey(plan, character=AMPHIBIAN, places=WORLD, current_place="Porch", round_num=2)
    assert journey == {"destination": "Deep", "destination_label": "Deep", "origin": "Porch",
                       "route": ["Dock", "Surface", "Deep"], "started_round": 2, "steps_taken": []}


def test_an_unknown_far_place_is_a_journey_whose_name_is_never_shown():
    stranger = _resident(["Porch", "Woods"])
    plan = journeys.plan_toward("Creek", character=stranger, places=WORLD, current_place="Porch")
    assert plan["kind"] == "journey" and plan["route"] == ["Woods", "Creek"]
    journey = journeys.new_journey(plan, character=stranger, places=WORLD, current_place="Porch", round_num=1,
                                   words="past the Woods")
    assert journey["words"] == "past the Woods" and "Creek" not in journey["destination_label"]
    view = journeys.round_view({**journey, "route": ["Creek"]}, character=stranger, places=WORLD)
    assert "Creek" not in str(view)


def test_a_place_off_the_map_is_unmatched_and_a_place_past_the_body_is_an_impasse():
    assert journeys.plan_toward("Nowhere", character=SWIMMER, places=WORLD, current_place="Surface") == {"kind": "unmatched", "named": "Nowhere"}
    # A neighbour the body cannot enter, and a known place with no way across.
    assert journeys.plan_toward("Dock", character=SWIMMER, places=WORLD, current_place="Surface")["kind"] == "impasse"
    shore = _resident(["Near Shore", "Far Shore"])
    plan = journeys.plan_toward("Far Shore", character=shore, places=ISLANDS, current_place="Near Shore")
    assert plan["kind"] == "impasse" and plan["destination"] == "Far Shore"
    assert journeys.plan_toward("Porch", character=DRY_FOOT, places=WORLD, current_place="Porch")["kind"] == "stay"


def test_advance_steps_along_holds_the_next_step_and_clears_on_arrival():
    journey = {"destination": "Deep", "destination_label": "Deep", "origin": "Porch",
               "route": ["Dock", "Surface", "Deep"], "started_round": 1, "steps_taken": []}
    journey, what = journeys.advance(journey, "Porch")
    assert what == "held" and journey["route"] == ["Dock", "Surface", "Deep"] and journey["steps_taken"] == []
    journey, what = journeys.advance(journey, "Dock")
    assert what == "stepped" and journey["route"] == ["Surface", "Deep"] and journey["steps_taken"] == ["Dock"]
    journey, what = journeys.advance(journey, "Surface")
    journey, what = journeys.advance(journey, "Deep")
    assert what == "arrived" and journey is None


def test_round_view_names_the_next_step_only_when_known_and_not_the_destination():
    journey = {"destination": "Deep", "destination_label": "the cold below", "route": ["Surface", "Deep"]}
    assert journeys.round_view(journey, character=AMPHIBIAN, places=WORLD) == {
        "destination_label": "the cold below", "next_step_label": None}  # Surface is not on its map
    assert journeys.round_view(journey, character=SWIMMER, places=WORLD)["next_step_label"] == "Surface"
    assert journeys.round_view({**journey, "route": ["Deep"]}, character=SWIMMER, places=WORLD)["next_step_label"] is None


# ---- the round schema ----

def test_journey_choice_sits_between_notices_and_what_i_do_only_on_a_journey():
    plain = vn.round_schema(1, [])
    assert list(plain["properties"]) == ["meanwhile", "notices", "what_crosses_my_mind", "what_i_wonder", *vn.FELT, "what_i_do", "move_to"]
    assert plain["required"] == list(plain["properties"])
    on_way = vn.round_schema(0, [], journey=True)
    assert list(on_way["properties"]) == ["meanwhile", "notices", "what_crosses_my_mind", "journey_choice", "what_i_wonder", *vn.FELT, "what_i_do", "move_to"]
    assert on_way["required"] == list(on_way["properties"])
    assert on_way["properties"]["journey_choice"] == {"type": "string", "enum": ["continue", "linger", "turn_aside"]}


# ---- what the traveller and the Narrator are shown ----

def _standin():
    _, characters = vctx.load_characters(config.story_paths()["worldbuilding"])
    return characters


def _round_text(characters, place, journey, resident="octopus"):
    rd = {"place": place, "previous_outcome": "", "notices": [], "others_here": [], "journey": journey}
    return vctx.assemble_context("resident.round", resident_id=resident, characters_override=characters,
                                 divination=DIVINATION, round_data=rd).verbatim


def test_on_the_way_follows_where_you_are_and_never_leaks_an_unknown_next_step():
    characters = _standin()
    labels = vctx.load_block_text()
    where = labels["round"]["where"].replace("{place}", "The Porch")
    named = _round_text(characters, "The Porch", {"destination_label": "The Deep", "next_step_label": "The Forest"})
    expected = (labels["round"]["on_the_way"].replace("{place}", "The Porch").replace("{destination}", "The Deep")
                .replace("{next_step}", "The Forest"))
    assert where + "\n" + expected in named
    unnamed = _round_text(characters, "The Forest", {"destination_label": "The Deep", "next_step_label": None})
    expected_next = labels["round"]["on_the_way_next"].replace("{place}", "The Forest").replace("{destination}", "The Deep")
    assert expected_next in unnamed and "The Grotto" not in unnamed
    recap = labels["journey"]["recap_part"].replace("{destination}", "The Deep")
    assert recap in named and recap in unnamed
    still = _round_text(characters, "The Porch", None)
    assert "**On your way:**" not in still and "Heading toward:" not in still


def test_journal_line_when_the_night_settles_mid_journey():
    characters = _standin()
    line = vctx.load_block_text()["journey"]["journal_paused_on_the_way"]

    def journal(journey):
        return vctx.assemble_context("resident.journal", resident_id="octopus", characters_override=characters,
                                     divination=DIVINATION,
                                     journal_data={"ending_place": "The Forest", "journey": journey}).verbatim
    assert line.replace("{destination}", "The Deep").replace("{place}", "The Forest") in journal({"destination_label": "The Deep"})
    assert "You had been on your way" not in journal(None)


def test_judge_and_resolve_inputs_carry_each_residents_movement_line():
    movement = vctx.block_text_line("journey.narrator_passing_through", place="The Porch",
                                    destination="The Deep", step_target="The Forest")
    residents = {"octopus": {"place": "The Porch", "mood": "curious", "conditions": [], "reply": {"move_to": None},
                             "movement": movement, "established": {}},
                 "cat": {"place": "The Study", "mood": "sleepy", "conditions": [], "reply": {"move_to": None},
                         "movement": None, "established": {}}}
    ctx = {"narrator_data": {"residents": residents}, "perspective_mode": "situated_knowledge", "places_toml": {},
           "block_text": vctx.load_block_text(), "block_text_used": set(), "prompts_dir": vctx.PROMPTS}
    for gen in (vctx._gen_narrator_round_input, vctx._gen_narrator_resolve_input):
        text = gen(dict(ctx, block_text_used=set()))[0]
        assert f"  - {movement}" in text
        assert text.count("this round's step") == 1


# ---- whole nights with a stubbed model ----

def _step_target(text):
    found = re.findall(r"this round's step (?:reaches|arrives at) ([^)]+)\)", text)
    return found[-1] if found else None


def _run_night(tmp_path, monkeypatch, *, rounds, resolve_place=None, retry_place=None, judge_roll=None,
               max_rounds=5, resident="octopus", start="The Study", holding=False, lands=None, behind=None):
    """One resident's night. `rounds[n-1]` is its round-n reply (journey_choice included as given);
    `resolve_place(round, here, target)` is Resolve's new_place (default: the step's target, else here).
    `lands` says which place the stubbed navigation call reads in a `move_to`; other words must be a listed name."""
    monkeypatch.setattr(vnarr.config, "memory_settings", lambda: {"mode": "recent", "recent_count": 3})
    story = tmp_path / "story"
    (story / "memories").mkdir(parents=True)
    (story / "state").mkdir(parents=True)
    ledger = vnarr.vchron.default_ledger()
    ledger["residents"] = {resident: {"last_physical_place": start}}
    (story / "state" / "ledger.json").write_text(json.dumps(ledger), encoding="utf-8")
    calls, prompts, schemas = [], {}, {}

    def caller(label, messages, schema):
        calls.append(label)
        text = "\n".join(m["content"] for m in messages)
        prompts[label] = text
        schemas[label] = schema
        if ".lost_part." in label:   # an arm can come back in any round
            return {"parsed": {"what_i_do": "I curl tighter."}, "raw": {}, "seconds": 0.1}
        if label.startswith("narrator.first_contact"):
            return first_contact_stub(messages)
        if label.startswith("continuity_check."):
            reply = {"candidates": []}
        elif label.startswith("narrator.navigation.opening"):
            reply = {"pull": "Home.", "fitting_places": [start], "reason": "Here."}
        elif label.startswith("narrator.navigation.round"):
            data = json.loads(messages[-1]["content"].split("\n\n", 1)[1])
            place = (lands or {}).get(data["where_i_go"], data["where_i_go"])
            listed = schema["properties"]["fitting_places"]["items"]["enum"]
            passed = (behind or {}).get(data["where_i_go"])
            assert place in listed or passed and not label.endswith(".beyond"), place
            reply = {"pull": "That way.", "left_behind": passed, "fitting_places": [place if place in listed else passed],
                     "reason": "It fits."}
        elif label == f"{resident}.opening":
            reply = {"where_i_go": start, "my_opening": "I settle in.", "parting_gesture": None}
        elif label.startswith(f"{resident}.round"):
            reply = {"notices": [], "what_i_do": "I go on.", "move_to": None, "meanwhile": "Easy.",
                     **rounds[int(label.rsplit("round", 1)[1]) - 1]}
        elif label.startswith("narrator.judge"):
            roll = judge_roll is not None
            reply = {"action_judgments": [{"resident": resident, "needs_roll": roll,
                                           "stat": "nimbleness" if roll else None,
                                           "difficulty": "ordinary" if roll else None,
                                           "applies": [], "toward": None, "what": "going"}],
                     "holding_checks": [{"resident": resident, "applies": [], "touched": "its nerve",
                                         "what": "a sudden splash"}] if holding else [],
                     "exchanges": [], "contests": [], "keen_on": []}
        elif label.startswith("narrator.resolve"):
            rnd = int(re.match(r"narrator\.resolve\.r(\d+)", label).group(1))
            here = re.search(rf"\*\*`{resident}`\*\* at \*\*([^*]+)\*\*", text).group(1)
            target = _step_target(prompts[f"narrator.resolve.r{rnd}"])
            if ".missed_move." in label:
                place = retry_place(rnd, here, target) if retry_place else target
            elif resolve_place:
                place = resolve_place(rnd, here, target)
            else:
                place = target or here
            reply = {"outcomes": [{"resident": resident, "new_place": place, "outcome": "You go.",
                                   "holding_reaction": None, "visible_activity": "Going.",
                                   "conditions_add": [], "conditions_clear": []}],
                     "happening_updates": [], "room_events": [], "scene_summary": "Quiet.",
                     "episode_settled": True, "settled_reason": "Quiet."}
        elif label == f"{resident}.journal":
            reply = {"entry": "Quiet.", "thoughts_on_others": [], "what_lingers": "Quiet.", "deep_signal": None}
        elif label.startswith("narrator.taken_up."):
            reply = {"what_they_are_doing": "Staying.", "what_comes_of_it": "You find yourself still here.",
                     "place": "The Study", "somewhere": None, "open_mystery": None}
        else:
            raise AssertionError(label)
        return {"parsed": reply, "raw": {}, "seconds": 0}

    if judge_roll is not None:
        monkeypatch.setattr(vnarr.vdice.Dice, "d20", lambda self: judge_roll)
    ep = vnarr.run_episode(divination=DIVINATION, source_label="test", episode_num=2, seed=7,
                           residents_override=[resident], min_rounds=2, max_rounds=max_rounds, story_dir=story,
                           out_dir=tmp_path / "ep", no_embed=True, caller=caller, verbose=False)
    return ep, calls, prompts, schemas


def _places(ep, resident="octopus"):
    return [r["movements"][resident]["ended_at"] for r in ep["rounds"]]


def test_a_journey_passes_through_each_place_and_ends_on_arrival(tmp_path, monkeypatch):
    rounds = [{"move_to": "down into The Deep"}] + [{"journey_choice": "continue"}] * 4
    ep, calls, prompts, schemas = _run_night(tmp_path, monkeypatch, rounds=rounds, lands={"down into The Deep": "The Deep"})
    # Setting out is read by the navigation call; keeping on along the way needs no call.
    assert [c for c in calls if c.startswith("narrator.navigation.round")] == ["narrator.navigation.round1.octopus"]
    route = navigation.route(vctx.load_places(config.story_paths()["worldbuilding"]), "The Study", "The Deep",
                             journeys.body_allows(_standin()["octopus"], vctx.load_places(config.story_paths()["worldbuilding"])))
    assert route == ["The Porch", "The Forest", "The Grotto", "The Deep"]
    assert _places(ep) == route  # one place per round, then the night settles once nobody is travelling
    first = ep["rounds"][0]["movements"]["octopus"]
    assert first["kind"] == "journey" and first["step_target"] == "The Porch"
    assert first["journey_after"]["route"] == ["The Forest", "The Grotto", "The Deep"]
    assert first["journey_after"]["steps_taken"] == ["The Porch"] and first["journey_after"]["started_round"] == 1
    assert ep["rounds"][-1]["movements"]["octopus"]["journey_progress"] == "arrived"
    assert ep["residents"]["octopus"]["journey"] is None
    # journey_choice is asked only while a journey is under way
    assert "journey_choice" not in schemas["octopus.round1"]["properties"]
    assert all("journey_choice" in schemas[f"octopus.round{n}"]["properties"] for n in (2, 3, 4))
    # Settling is held while travelling, then the night settles on arrival.
    assert [r.get("settled_held_for_journeys") for r in ep["rounds"]] == [["octopus"], ["octopus"], ["octopus"], None]
    assert len(ep["rounds"]) == 4
    # The Narrator's lines name each round's step.
    fill = lambda key, **v: vctx.block_text_line(f"journey.{key}", **v)
    assert fill("narrator_setting_out", origin="The Study", destination="The Deep", step_target="The Porch") in prompts["narrator.judge.r1"]
    assert fill("narrator_passing_through", place="The Porch", destination="The Deep", step_target="The Forest") in prompts["narrator.resolve.r2"]
    assert fill("narrator_arriving", place="The Grotto", destination="The Deep", step_target="The Deep") in prompts["narrator.judge.r4"]
    # The traveller sees its way, by its own names; an unknown next step is never named.
    assert "**On your way:**" not in prompts["octopus.round1"]
    assert "with The Forest next along the way" in prompts["octopus.round2"]
    for n in (3, 4):
        assert "just one stretch farther ahead" in prompts[f"octopus.round{n}"]
        assert "The Grotto" not in prompts[f"octopus.round{n}"]
    assert "Heading toward: The Deep" in prompts["octopus.round3"]
    # On its own side the Narrator reads the unknown place by the octopus's words, stepping there and once in it.
    for n in (3, 4):
        own = prompts[f"narrator.resolve.r{n}"].split("## Each resident's own map\n")[1].split("\n## ")[0]
        assert "An unnamed corner as the Octopus knows it (The Deep)" in own and "The Grotto" not in own
    assert not any(".missed_move." in c for c in calls)


def test_a_night_ending_mid_journey_keeps_the_record_and_tells_the_journal(tmp_path, monkeypatch):
    rounds = [{"move_to": "The Deep"}, {"journey_choice": "continue"}]
    ep, _, prompts, _ = _run_night(tmp_path, monkeypatch, rounds=rounds, max_rounds=2)
    assert _places(ep) == ["The Porch", "The Forest"]
    assert ep["residents"]["octopus"]["journey"]["route"] == ["The Grotto", "The Deep"]
    assert "settled_held_for_journeys" in ep["rounds"][0] and "settled_held_for_journeys" not in ep["rounds"][1]
    line = vctx.load_block_text()["journey"]["journal_paused_on_the_way"]
    assert line.replace("{destination}", "The Deep").replace("{place}", "The Forest") in prompts["octopus.journal"]


def test_linger_clears_the_journey_and_keeps_them_here(tmp_path, monkeypatch):
    rounds = [{"move_to": "The Deep"}, {"journey_choice": "linger", "move_to": "The Forest"}, {}]
    ep, _, prompts, _ = _run_night(tmp_path, monkeypatch, rounds=rounds, max_rounds=3,
                                   resolve_place=lambda rnd, here, target: "The Forest" if rnd == 2 else (target or here))
    second = ep["rounds"][1]["movements"]["octopus"]
    assert second["kind"] == "linger" and second["journey_choice"] == "linger" and second["journey_after"] is None
    assert _places(ep)[:2] == ["The Porch", "The Porch"]
    assert ep["rounds"][1]["movement_corrections"] == [
        {"resident": "octopus", "new_place": "The Forest", "corrected_to": "The Porch", "kind": "linger"}]
    assert vctx.block_text_line("journey.narrator_lingering", destination="The Deep", place="The Porch") in prompts["narrator.judge.r2"]
    # Nobody is travelling any more, so the night may settle after round 2.
    assert len(ep["rounds"]) == 2 and "settled_held_for_journeys" not in ep["rounds"][1]
    assert ep["residents"]["octopus"]["journey"] is None


def test_turn_aside_ends_the_journey_and_resolves_the_new_aim(tmp_path, monkeypatch):
    rounds = [{"move_to": "The Deep"}, {"journey_choice": "turn_aside", "move_to": "back to The Study"}, {}]
    ep, _, prompts, _ = _run_night(tmp_path, monkeypatch, rounds=rounds, max_rounds=3, lands={"back to The Study": "The Study"})
    second = ep["rounds"][1]["movements"]["octopus"]
    assert second["kind"] == "step" and second["step_target"] == "The Study" and second["journey_after"] is None
    assert _places(ep)[:2] == ["The Porch", "The Study"]
    judge = prompts["narrator.judge.r2"]
    assert vctx.block_text_line("journey.narrator_turning_aside", destination="The Deep", place="The Porch",
                                new_aim="The Study") in judge
    assert vctx.block_text_line("journey.narrator_setting_out", origin="The Porch", destination="The Study",
                                step_target="The Study") in judge


def test_turn_aside_toward_a_far_place_starts_a_new_journey_and_with_no_aim_it_lingers(tmp_path, monkeypatch):
    rounds = [{"move_to": "The Deep"}, {"journey_choice": "turn_aside", "move_to": "The Woodland Creek"}, {}]
    ep, _, _, _ = _run_night(tmp_path, monkeypatch, rounds=rounds, max_rounds=3)
    second = ep["rounds"][1]["movements"]["octopus"]
    assert second["kind"] in ("step", "journey") and second["destination"] == "The Woodland Creek"
    rounds = [{"move_to": "The Deep"}, {"journey_choice": "turn_aside", "move_to": None}, {}]
    ep, _, _, _ = _run_night(tmp_path / "b", monkeypatch, rounds=rounds, max_rounds=3)
    assert ep["rounds"][1]["movements"]["octopus"]["kind"] == "linger"


def test_a_failed_roll_holds_the_step_and_keeps_it_at_the_front_of_the_route(tmp_path, monkeypatch):
    rounds = [{"move_to": "The Deep"}, {"journey_choice": "continue"}, {"journey_choice": "continue"}]
    # A natural 1 on every roll: the step does not happen, and Resolve keeps them where they are.
    ep, calls, _, _ = _run_night(tmp_path, monkeypatch, rounds=rounds, max_rounds=3, judge_roll=1,
                                 resolve_place=lambda rnd, here, target: here)
    assert _places(ep) == ["The Study", "The Study", "The Study"]
    for rnd in ep["rounds"]:
        mv = rnd["movements"]["octopus"]
        assert mv["step_target"] == "The Porch" and mv["journey_after"]["route"][0] == "The Porch"
        assert rnd["missed_move_retries"] == []
    assert not any(".missed_move." in c for c in calls)


def test_a_failed_holding_roll_holds_the_step_without_a_retry(tmp_path, monkeypatch):
    monkeypatch.setattr(vnarr.vdice.Dice, "d20", lambda self: 1)
    rounds = [{"move_to": "The Porch"}, {}]
    ep, calls, _, _ = _run_night(tmp_path, monkeypatch, rounds=rounds, max_rounds=2, holding=True,
                                 resolve_place=lambda rnd, here, target: here)
    assert _places(ep)[0] == "The Study"
    assert ep["rounds"][0]["missed_move_retries"] == [] and not any(".missed_move." in c for c in calls)


def test_a_missed_move_is_retried_once_and_moves_on_the_retry(tmp_path, monkeypatch):
    rounds = [{"move_to": "The Porch"}, {}]
    ep, calls, prompts, schemas = _run_night(tmp_path, monkeypatch, rounds=rounds, max_rounds=2,
                                       resolve_place=lambda rnd, here, target: here)
    assert "narrator.resolve.r1.missed_move.octopus" in calls
    retry = prompts["narrator.resolve.r1.missed_move.octopus"]
    assert vctx.block_text_line("journey.missed_move_retry", name=ep["residents"]["octopus"]["name"], resident="octopus",
                                step_target="The Porch", destination="The Porch", place="The Study") in retry
    asked = schemas["narrator.resolve.r1.missed_move.octopus"]["properties"]   # only the one block that is used
    assert list(asked) == ["outcomes"] and asked["outcomes"]["maxItems"] == 1
    assert asked["outcomes"]["items"]["properties"]["resident"]["enum"] == ["octopus"]
    first = ep["rounds"][0]
    assert first["missed_move_retries"][0]["moved"] is True
    assert _places(ep)[0] == "The Porch"


def test_a_missed_move_that_still_holds_is_taken_up_and_the_journey_waits(tmp_path, monkeypatch):
    rounds = [{"move_to": "The Deep"}, {"journey_choice": "continue"}]
    ep, calls, _, _ = _run_night(tmp_path, monkeypatch, rounds=rounds, max_rounds=2,
                                 resolve_place=lambda rnd, here, target: here,
                                 retry_place=lambda rnd, here, target: here)
    assert [c for c in calls if ".missed_move." in c or ".taken_up." in c] == [
        "narrator.resolve.r1.missed_move.octopus", "narrator.taken_up.step1.octopus",
        "narrator.resolve.r2.missed_move.octopus", "narrator.taken_up.step2.octopus"]
    assert _places(ep) == ["The Study", "The Study"]
    missed = ep["rounds"][0]["missed_move_retries"][0]
    assert missed["step_target"] == "The Porch" and missed["retry_new_place"] == "The Study" and not missed["moved"]
    # Still on the way: the step stays at the front of the route.
    assert ep["residents"]["octopus"]["journey"]["route"][0] == "The Porch"


def test_a_stray_landing_is_corrected_to_the_step(tmp_path, monkeypatch):
    rounds = [{"move_to": "The Porch"}, {}]
    ep, _, _, _ = _run_night(tmp_path, monkeypatch, rounds=rounds, max_rounds=2,
                             resolve_place=lambda rnd, here, target: "The Deep" if rnd == 1 else here)
    assert _places(ep)[0] == "The Porch"
    assert ep["rounds"][0]["movement_corrections"] == [{"resident": "octopus", "new_place": "The Deep",
                                                        "corrected_to": "The Porch", "step_target": "The Porch",
                                                        "step_blocked": False}]


def test_a_plainly_named_neighbour_still_goes_through_the_call(tmp_path, monkeypatch):
    rounds = [{"move_to": "The Porch"}, {}]
    ep, calls, prompts, _ = _run_night(tmp_path, monkeypatch, rounds=rounds, max_rounds=2)
    assert [c for c in calls if c.startswith("narrator.navigation.round")] == ["narrator.navigation.round1.octopus"]
    sent = json.loads(prompts["narrator.navigation.round1.octopus"].rsplit("\n\n", 1)[1])
    assert sent["where_i_go"] == "The Porch" and sent["opening_or_action"] == "I go on."
    assert sent["current_place"] == "The Study" and sent["wandering_hint"] is None and sent["may_be_away"] is False
    assert all(p["description"] for p in sent["reachable_places"])
    mv = ep["rounds"][0]["movements"]["octopus"]
    assert mv["kind"] == "step" and mv["navigation"]["wander"]["roll"]["kind"] == "wander landing"
    assert _places(ep)[0] == "The Porch"


def test_words_that_keep_them_here_are_a_stay_not_a_missed_move(tmp_path, monkeypatch):
    rounds = [{"move_to": "nearer the window"}, {}]
    ep, calls, _, _ = _run_night(tmp_path, monkeypatch, rounds=rounds, max_rounds=2, lands={"nearer the window": "The Study"})
    assert ep["rounds"][0]["movements"]["octopus"]["kind"] == "stay" and _places(ep)[0] == "The Study"
    assert not any(".missed_move." in c for c in calls)


def test_a_vague_pull_can_start_a_journey(tmp_path, monkeypatch):
    rounds = [{"move_to": "wherever the cold water pulls"}, {"journey_choice": "continue"}]
    ep, _, _, _ = _run_night(tmp_path, monkeypatch, rounds=rounds, max_rounds=2,
                             lands={"wherever the cold water pulls": "The Deep"})
    assert ep["rounds"][0]["movements"]["octopus"]["kind"] == "journey"
    assert _places(ep) == ["The Porch", "The Forest"]


def test_a_round_wander_into_an_unknown_place_joins_the_map_but_a_place_passed_through_does_not(tmp_path, monkeypatch):
    characters, places = _standin(), vctx.load_places(config.story_paths()["worldbuilding"])
    octopus, here = characters["octopus"], "The Forest"
    allowed = journeys.body_allows(octopus, places)
    found = next(n for n in places[here]["neighbours"] if allowed(n) and not navigation.wandering.is_known(octopus, places, n))
    words = "deeper, after the smell of cold roots"
    ep, _, prompts, _ = _run_night(tmp_path, monkeypatch, rounds=[{"move_to": words}, {}], start=here, max_rounds=2,
                                   lands={words: found})
    assert _places(ep)[0] == found
    [kept] = ep["residents"]["octopus"]["wandered_places"]
    assert kept["place"] == words and kept["canonical_place"] == found
    unfamiliar = vctx.load_block_text()["round"]["where_unfamiliar"]
    assert unfamiliar in prompts["octopus.round2"] and found not in prompts["octopus.round2"]
    # A journey to a known place passes through The Grotto, which stays off the map.
    rounds = [{"move_to": "The Deep"}] + [{"journey_choice": "continue"}] * 4
    ep, _, _, _ = _run_night(tmp_path / "b", monkeypatch, rounds=rounds)
    assert "The Grotto" in _places(ep) and "wandered_places" not in ep["residents"]["octopus"]


def test_a_journey_to_unknown_ground_beyond_joins_the_map_on_arrival_and_is_never_named(tmp_path, monkeypatch):
    characters, places = _standin(), vctx.load_places(config.story_paths()["worldbuilding"])
    octopus = characters["octopus"]
    allowed, known = journeys.body_allows(octopus, places), journeys.known_labels(octopus, places)
    start, past, found = next(
        (a, b, c) for b in known for a in navigation.neighbours_of(places, b) for c in navigation.neighbours_of(places, b)
        if a in known and allowed(a) and allowed(b) and allowed(c) and c not in known and c != a
        and len(navigation.route(places, a, c, allowed)) == 2)
    words = "past there, after the smell of cold roots"
    ep, _, prompts, _ = _run_night(tmp_path, monkeypatch, rounds=[{"move_to": words}, {"journey_choice": "continue"}, {}],
                                   start=start, max_rounds=3, lands={words: found}, behind={words: past})
    assert ep["rounds"][0]["movements"]["octopus"]["kind"] == "journey" and _places(ep)[1] == found
    [kept] = ep["residents"]["octopus"]["wandered_places"]
    assert kept["place"] == words and kept["canonical_place"] == found
    later = {label: text for label, text in prompts.items() if label.startswith(("octopus.round", "octopus.journal"))}
    assert "octopus.round2" in later and not [label for label, text in later.items() if found in text]


def test_no_route_for_the_body_is_taken_up_and_resolve_cannot_move_them(tmp_path, monkeypatch):
    monkeypatch.setattr(vnarr.journeys, "body_allows", lambda character, places: (lambda place: place != "The Porch"))
    ep, _, _, _ = _run_night(tmp_path, monkeypatch, rounds=[{"move_to": "The Deep"}, {}], max_rounds=2,
                             resolve_place=lambda rnd, here, target: "The Porch")
    first = ep["rounds"][0]
    assert first["movements"]["octopus"]["kind"] == "taken_up"
    assert first["taken_up"][0]["resident"] == "octopus" and first["movement_corrections"][0]["corrected_to"] == "The Study"
    assert _places(ep)[0] == "The Study" and ep["residents"]["octopus"]["journey"] is None


def test_brief_24_role_wording_is_in_place():
    roles = Path(__file__).resolve().parent.parent / "prompts" / "roles"
    resolve = (roles / "narrator-resolve.md").read_text(encoding="utf-8")
    judge = (roles / "narrator-judge.md").read_text(encoding="utf-8")
    round_ = (roles / "resident-round.md").read_text(encoding="utf-8")
    assert resolve.startswith("Every requested die has been rolled, along with how each active happening turns this round.")
    assert "**Movement, journeys, and being somewhere else:**" in resolve
    assert "{resident_happening_views_clause}- `scene_summary`:" in resolve
    assert "and nobody is still actively stepping through an intermediate place on a journey" in resolve
    assert "  - `still_active`: match the rolled turn effect above (`false` when the rolled turn is `fades`, otherwise `true`)." in resolve
    assert "Code has rolled" not in resolve and "may be mistaken about a route" not in resolve
    assert "Ordinary step-by-step travel along a clear path needs no roll." in judge
    assert "including a brief brush or greeting as a traveller passes through" in judge
    assert round_.index("- `notices`:") < round_.index("- `journey_choice`") < round_.index("- `what_i_do`:")
    assert "I intend to" not in round_
    labels = vctx.load_block_text()
    assert "{name}" not in labels["round"]["wander_arrival"] and "I intend to" not in labels["turn_recap"]["checklist"]
    assert set(labels["journey"]) == {"recap_part", "narrator_setting_out", "narrator_passing_through", "narrator_arriving",
                                      "narrator_lingering", "narrator_turning_aside", "journal_paused_on_the_way",
                                      "missed_move_retry", "narrator_carried", "missed_carried_retry"}

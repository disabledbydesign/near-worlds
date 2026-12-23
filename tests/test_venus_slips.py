"""Brief 24 §4: small lakeside slips. A story step that cannot resolve is taken up by the world and the
night goes on; machine faults still stop it. Model calls are stubbed."""
import copy
import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import config  # noqa: E402
import venus_chronicler as chronicler  # noqa: E402
import venus_context as vctx  # noqa: E402
import venus_narrator as vnarr  # noqa: E402
import venus_navigation as navigation  # noqa: E402
import venus_resident_map as resident_map  # noqa: E402
import venus_slips as slips  # noqa: E402

DIVINATION = {"sky_and_weather": "Mist over the water.", "venus_message": "", "happenings": []}
NOWHERE_WORDS = "toward the hum behind the rain"
LABEL = vctx.load_block_text()["slip"]


def fill(key, **values):
    return vctx.block_text_line(f"slip.{key}", **values)


def _standin():
    paths = config.story_paths()
    _, characters = vctx.load_characters(paths["worldbuilding"])
    seed = (paths["worldbuilding"] / "seed.md").read_text(encoding="utf-8")
    return paths, characters, vctx.seed_places_list(seed)


def _enums(schema):
    """Every enum list in a schema, with the path to it."""
    def walk(node, path):
        if isinstance(node, dict):
            if isinstance(node.get("enum"), list):
                yield ".".join(path), node["enum"]
            for key, value in node.items():
                if key != "enum":
                    yield from walk(value, (*path, str(key)))
        elif isinstance(node, list):
            for i, value in enumerate(node):
                yield from walk(value, (*path, str(i)))
    return list(walk(schema, ()))


def night(tmp_path, monkeypatch, *, residents=("octopus",), openings=None, rounds=None, resolve_place=None,
          rounds_played=3, ledger=None, navigate=None, judge=None, way=None, episode=2, divination=DIVINATION):
    """A whole stubbed night. `rounds[resident][n-1]` is its round-n reply. The navigation call finds a
    listed place named in full, and otherwise nothing; `navigate(label, data)` may answer first."""
    monkeypatch.setattr(vnarr.config, "memory_settings", lambda: {"mode": "recent", "recent_count": 3})
    monkeypatch.setattr(vnarr, "roll_supporting_cast", lambda *a, **k: ({}, []))
    story = tmp_path / "story"
    (story / "memories").mkdir(parents=True)
    (story / "state").mkdir(parents=True)
    state = chronicler.default_ledger()
    state["residents"] = {r: {"last_physical_place": "The Study"} for r in residents}
    state.update(ledger or {})
    (story / "state" / "ledger.json").write_text(json.dumps(state), encoding="utf-8")
    calls, prompts, schemas = [], {}, {}

    def caller(label, messages, schema):
        calls.append(label)
        text = "\n".join(m["content"] for m in messages)
        # A resident's earlier turns stay in its conversation; what a call newly says is its last message.
        prompts[label], schemas[label] = messages[-1]["content"], schema
        who, _, stage = label.partition(".")
        if label.startswith("continuity_check."):
            reply = {"candidates": []}
        elif label.startswith("narrator.navigation."):
            data = json.loads(messages[1]["content"].split("\n\n", 1)[1])
            reply = navigate(label, data) if navigate else None
            if reply is None:
                listed = schema["properties"]["fitting_places"]["items"]["enum"]
                found = [data["where_i_go"]] if data["where_i_go"] in listed else []
                reply = {"pull": "That way.", "fitting_places": found, "reason": "It fits."}
            if reply == "unreadable":
                return {"parsed": None, "raw": {}, "seconds": 0}
        elif label.startswith("narrator.way_on."):
            reply = (way(label, json.loads(messages[1]["content"].split("\n\n", 1)[1])) if way else None) or {
                "what_i_make_of_it": "It points nowhere.", "way_on": "slip", "place": None, "as_they_live_it": None}
        elif stage == "opening":
            reply = {"where_i_go": (openings or {}).get(who, "The Study"), "my_opening": "I set out.", "parting_gesture": None}
        elif stage.startswith("round"):
            given = (rounds or {}).get(who, [])
            n = int(stage.removeprefix("round"))
            reply = {"notices": [], "what_i_do": "I go on.", "move_to": None, "meanwhile": "Easy.",
                     **(given[n - 1] if n <= len(given) else {})}
        elif label.startswith("narrator.judge"):
            reply = {"action_judgments": [{"resident": r, "needs_roll": False, "stat": None, "difficulty": None,
                                           "applies": [], "toward": None, "what": "going"} for r in residents],
                     "holding_checks": [], "exchanges": [], "contests": [], "keen_on": []}
            if judge:
                reply.update(judge(int(label.rsplit("r", 1)[1])) or {})
        elif label.startswith("narrator.resolve"):
            rnd = int(re.match(r"narrator\.resolve\.r(\d+)", label).group(1))
            outcomes = []
            for r in residents:
                here = re.search(rf"\*\*`{r}`\*\* at \*\*([^*]+)\*\*", text).group(1)
                step = re.findall(rf"\*\*`{r}`\*\* at.*?(?=\n- \*\*`|\Z)", text, re.S)
                target = next(iter(re.findall(r"this round's step (?:reaches|arrives at) ([^)]+)\)", "".join(step))), None)
                place = resolve_place(r, rnd, here, target) if resolve_place else target or here
                outcomes.append({"resident": r, "new_place": place, "outcome": f"SCENE {r} {rnd}.", "holding_reaction": None,
                                 "visible_activity": f"Seen {r} {rnd}.", "conditions_add": [], "conditions_clear": []})
            reply = {"outcomes": outcomes, "happening_updates": [], "room_events": [], "scene_summary": "Quiet.",
                     "episode_settled": True, "settled_reason": "Quiet."}
        elif stage == "journal":
            reply = {"entry": "Quiet.", "thoughts_on_others": [], "what_lingers": "Quiet.", "deep_signal": None}
        else:
            reply = {"what_they_did": "A slow wave.", "how_it_landed": "Softly.", "triggers_holding": False,
                     "holding_touched": None, "how_i_read_it": "Kindly.", "what_i_do": "I wave.", "pulling_away": True}
        return {"parsed": copy.deepcopy(reply), "raw": {}, "seconds": 0}

    ep = vnarr.run_episode(divination=divination, source_label="test", episode_num=episode, seed=7,
                           residents_override=list(residents), min_rounds=rounds_played, max_rounds=rounds_played,
                           story_dir=story, out_dir=tmp_path / "ep", no_embed=True, caller=caller, verbose=False)
    return ep, calls, prompts, schemas


def told(prompts, line):
    return sorted(label for label, text in prompts.items() if line in text)


# ---- wording ----

def test_block_text_keys_and_slots():
    assert set(LABEL) == {"narrator_no_place", "narrator_nowhere", "narrator_same_spot", "resident_where_no_place",
                          "resident_note_no_place", "resident_note_nowhere", "resident_note_same_spot",
                          "post_resolve_same_spot", "journal_where_no_place", "evening_after_no_place",
                          "world_episode_heading", "world_episode_note", "diviner_heading", "diviner_intro", "diviner_item"}
    values = dict(name="N", tried="T", place="P", kind="K", outward_note="O", episode=1)
    for key in LABEL:
        assert "{" not in fill(key, **values), key


# ---- the three slips let the night finish ----

def test_an_unplaceable_opening_goes_on_in_no_place_and_walks_out_in_one_step(tmp_path, monkeypatch):
    rounds = {"octopus": [{}, {"move_to": "The Deep"}, {}]}
    ep, calls, prompts, schemas = night(tmp_path, monkeypatch, openings={"octopus": NOWHERE_WORDS + "."}, rounds=rounds)
    [slip] = ep["slips"]
    assert (slip["kind"], slip["tried"], slip["place"], slip["round"]) == ("no_place", NOWHERE_WORDS, "no_place", 1)
    assert slip["outward_note"] == "Seen octopus 1."
    assert ep["residents"]["octopus"]["slips"] == [slip] and ep["rounds"][0]["slips"] == [slip]
    assert ep["residents"]["octopus"]["opening_resolved_place"] == "no_place"
    assert not ep["residents"]["octopus"].get("wandered_places")
    # Told once to each reader, in round 1.
    where = fill("resident_where_no_place")
    assert told(prompts, fill("resident_note_no_place", tried=NOWHERE_WORDS)) == ["octopus.round1"]
    name = ep["residents"]["octopus"]["name"]
    assert told(prompts, fill("narrator_no_place", name=name, tried=NOWHERE_WORDS)) == ["narrator.judge.r1", "narrator.resolve.r1"]
    assert where in prompts["octopus.round1"] and where in prompts["octopus.round2"] and where not in prompts["octopus.round3"]
    # Leaving is read as an Opening with no current place, and lands in one step however far it is.
    move = ep["rounds"][1]["movements"]["octopus"]
    assert move["kind"] == "step" and move["step_target"] == "The Deep" and move["ended_at"] == "The Deep"
    assert ep["residents"]["octopus"]["journey"] is None and ep["residents"]["octopus"]["ending_place"] == "The Deep"
    listed = schemas["narrator.navigation.round2.octopus"]["properties"]["fitting_places"]["items"]["enum"]
    _, characters, _ = _standin()
    places = vctx.load_places(config.story_paths()["worldbuilding"])
    assert set(listed) == {c["place"] for c in navigation.reachable_places(characters["octopus"], places, None,
                                                                          descriptions={}, mode="opening")}
    # Offered only while someone is there, and never as somewhere a happening is sensed from.
    for label, schema in schemas.items():
        offered = [path for path, enum in _enums(schema) if "no_place" in enum]
        if label in ("narrator.judge.r1", "narrator.judge.r2"):
            assert offered == ["properties.exchanges.items.properties.place"]
        elif label in ("narrator.resolve.r1", "narrator.resolve.r2"):
            assert len(offered) == 2 and not any("sensed" in path for path in offered)
        else:
            assert offered == [], label
    transcript = (tmp_path / "ep" / "EPISODE-TRANSCRIPT.md").read_text(encoding="utf-8")
    assert "**Small lakeside slips:** 1 (no_place: octopus, round 1)" in transcript
    assert "### Round 1 — Small Lakeside Slips" in transcript
    saved = json.loads((tmp_path / "ep" / "episode.json").read_text(encoding="utf-8"))
    assert saved["slips"] == ep["slips"]


@pytest.mark.parametrize("cause", ["no listed place", "no route"])
def test_an_impossible_way_goes_nowhere_in_particular(tmp_path, monkeypatch, cause):
    tried = NOWHERE_WORDS
    if cause == "no route":
        tried = "The Deep"
        monkeypatch.setattr(vnarr.journeys, "body_allows", lambda character, places: (lambda place: place != "The Porch"))
    ep, _, prompts, _ = night(tmp_path, monkeypatch, rounds={"octopus": [{"move_to": tried}, {}, {}]})
    [slip] = ep["slips"]
    assert (slip["kind"], slip["tried"], slip["place"], slip["round"]) == ("nowhere_in_particular", tried, "The Study", 1)
    assert ep["rounds"][0]["movement_impasses"][0]["slip"] == slip
    assert ep["rounds"][0]["movements"]["octopus"]["ended_at"] == "The Study"
    name = ep["residents"]["octopus"]["name"]
    assert told(prompts, fill("narrator_nowhere", name=name, tried=tried)) == ["narrator.judge.r1", "narrator.resolve.r1"]
    assert told(prompts, fill("resident_note_nowhere", tried=tried, place="The Study")) == ["octopus.round2"]


def test_a_twice_missed_move_comes_out_at_the_same_spot(tmp_path, monkeypatch):
    ep, calls, prompts, _ = night(tmp_path, monkeypatch, rounds={"octopus": [{"move_to": "The Porch"}, {}, {}]},
                                  resolve_place=lambda r, rnd, here, target: here)
    assert "narrator.resolve.r1.missed_move.octopus" in calls
    [slip] = ep["slips"]
    assert (slip["kind"], slip["tried"], slip["place"]) == ("same_spot_again", "The Porch", "The Study")
    outcome = ep["rounds"][0]["resolved"]["outcomes"][0]
    assert outcome["outcome"] == fill("post_resolve_same_spot", tried="The Porch", place="The Study")
    assert ep["rounds"][0]["missed_moves"][0]["outcome_replaced"] == "SCENE octopus 1."
    assert outcome["outcome"] in prompts["octopus.round2"] and "SCENE octopus 1." not in prompts["octopus.round2"]
    name = ep["residents"]["octopus"]["name"]
    assert told(prompts, fill("resident_note_same_spot", place="The Study", tried="The Porch")) == ["octopus.round2"]
    assert told(prompts, fill("narrator_same_spot", name=name, place="The Study", tried="The Porch")) == [
        "narrator.judge.r2", "narrator.resolve.r2"]


def test_a_journey_keeps_its_next_step_and_a_continued_one_is_tried_by_its_destination(tmp_path, monkeypatch):
    rounds = {"octopus": [{"move_to": "The Deep"}, {"journey_choice": "continue"}, {"journey_choice": "continue"}]}
    ep, _, _, _ = night(tmp_path, monkeypatch, rounds=rounds,
                        resolve_place=lambda r, rnd, here, target: here if rnd == 2 else target or here)
    [slip] = ep["slips"]
    assert (slip["kind"], slip["tried"], slip["place"], slip["round"]) == ("same_spot_again", "The Deep", "The Porch", 2)
    assert ep["rounds"][2]["movements"]["octopus"]["ended_at"] == "The Forest"


def test_a_slip_on_the_last_round_is_told_in_the_journal(tmp_path, monkeypatch):
    ep, _, prompts, _ = night(tmp_path, monkeypatch, rounds={"octopus": [{"move_to": NOWHERE_WORDS}]}, rounds_played=1)
    assert told(prompts, fill("resident_note_nowhere", tried=NOWHERE_WORDS, place="The Study")) == ["octopus.journal"]


def test_an_impasse_inside_no_place_stays_there(tmp_path, monkeypatch):
    ep, _, prompts, _ = night(tmp_path, monkeypatch, openings={"octopus": NOWHERE_WORDS}, rounds_played=2,
                              rounds={"octopus": [{"move_to": "past the last ripple"}, {}]})
    assert [s["kind"] for s in ep["slips"]] == ["no_place", "nowhere_in_particular"]
    assert ep["residents"]["octopus"]["ending_place"] == "no_place"
    line = fill("resident_note_nowhere", tried="past the last ripple", place=fill("resident_where_no_place"))
    assert told(prompts, line) == ["octopus.round2"]


# ---- machine faults still stop the run ----

@pytest.mark.parametrize("where", ["opening", "round"])
def test_an_unreadable_navigation_reply_still_raises(tmp_path, monkeypatch, where):
    broken = lambda label, data: "unreadable" if f".navigation.{where}" in label else None
    with pytest.raises(RuntimeError, match="readable reply"):
        night(tmp_path, monkeypatch, navigate=broken, rounds={"octopus": [{"move_to": "The Porch"}]})


def test_a_caller_error_still_raises(tmp_path, monkeypatch):
    def down(label, data):
        raise ConnectionError("model unreachable")
    with pytest.raises(ConnectionError):
        night(tmp_path, monkeypatch, navigate=down)


# ---- company in no_place ----

def test_two_in_no_place_meet_and_nobody_else_is_put_there(tmp_path, monkeypatch):
    def resolve_place(r, rnd, here, target):
        return "no_place" if r == "axolotl" else "The Study"  # sends one in, lets two drift out
    ep, _, prompts, _ = night(
        tmp_path, monkeypatch, residents=("octopus", "cat", "axolotl"),
        openings={"octopus": NOWHERE_WORDS, "cat": NOWHERE_WORDS}, resolve_place=resolve_place, rounds_played=2,
        judge=lambda n: {"exchanges": [{"participants": ["octopus", "cat"], "place": "no_place", "focus": "the mist",
                                        "opens": "octopus"}]} if n == 1 else None)
    names = {r: ep["residents"][r]["name"] for r in ("octopus", "cat", "axolotl")}
    assert names["cat"] in prompts["octopus.round1"] and names["octopus"] in prompts["cat.round1"]
    # The bare value is only ever the one inside Gemini's wording.
    for label, text in prompts.items():
        if label.startswith(("octopus.", "cat.")):
            for value in LABEL.values():
                for part in re.split(r"\{\w+\}", value):
                    if "no_place" in part:
                        text = text.replace(part, "")
            assert "no_place" not in text, label
    corrected = {c["resident"]: (c["new_place"], c["corrected_to"]) for c in ep["rounds"][0]["movement_corrections"]}
    assert corrected == {"octopus": ("The Study", "no_place"), "cat": ("The Study", "no_place"),
                         "axolotl": ("no_place", "The Study")}
    assert ep["residents"]["axolotl"]["ending_place"] == "The Study"


def test_no_place_has_no_local_happenings(tmp_path, monkeypatch):
    """The same seed and night, told apart only by where the resident is."""
    happening = {"name": "The brass hum", "where": "The Study", "what_begins": "BRASS HUMS.", "ways_it_could_open": [],
                 "how_it_can_be_sensed": [{"from": "The Study", "what": "BRASS HUM CUE.", "edge": "A hum."}]}
    seen = {}
    for spot, words in (("The Study", "The Study"), ("no_place", NOWHERE_WORDS)):
        ep, _, prompts, _ = night(tmp_path / spot, monkeypatch, openings={"octopus": words}, rounds_played=2,
                                  divination={**DIVINATION, "happenings": [copy.deepcopy(happening)]})
        assert ep["residents"]["octopus"]["ending_place"] == spot
        seen[spot] = [n for r in ep["rounds"] for n in r["catching"].get("octopus") or []]
    assert seen["The Study"] and not seen["no_place"]


def test_a_happening_never_moves_into_no_place():
    places = vctx.load_places(config.story_paths()["worldbuilding"])
    happening = {"name": "Mist", "where": "The Porch", "how_it_can_be_sensed": [{"from": "The Porch", "what": "x", "edge": "x"}]}
    for seed in range(40):
        turned = vnarr.roll_happening_turn(vnarr.vdice.Dice(seed=seed), copy.deepcopy(happening), places, {"no_place"})
        assert "no_place" not in json.dumps(turned, default=str)


def test_memory_records_from_no_place_name_no_place():
    record = vnarr.vm.journal_record(3, "cat", {"entry": "x", "thoughts_on_others": [], "what_lingers": "y"},
                                     place="no_place", characters=[])
    assert record["places"] == []


# ---- the night after ----

def _growth(res="octopus", known=None):
    return {res: {**chronicler._empty_resident_growth(), **({"known_places": known} if known else {})}}


def prepare(ep, prior, *, known=None):
    paths, _, places = _standin()
    shared, characters = vctx.load_characters(paths["worldbuilding"])
    texts = {r: (paths["worldbuilding"] / "characters" / f"{r}.toml").read_text(encoding="utf-8") for r in characters}
    active = ep["active_residents"]
    return chronicler.validate_and_prepare_updates(
        ep=ep, resident_replies=_growth(known=known) if active else {},
        resident_slices={r: {"eligible_relationship_targets": [], "journal": {}, "prior_story_arc": ""} for r in active},
        world_reply=None, characters=characters, original_char_texts=texts, shared_rules=shared, valid_places=set(places),
        prior_ledger=prior, existing_resident_states={}, block_text=vctx.load_block_text()), characters


def test_a_night_ending_in_no_place_clears_the_way_for_the_next_opening_once(tmp_path, monkeypatch):
    ep, _, prompts, _ = night(tmp_path, monkeypatch, openings={"octopus": NOWHERE_WORDS}, rounds_played=1)
    assert ep["residents"]["octopus"]["ending_place"] == "no_place"
    assert fill("journal_where_no_place") in prompts["octopus.journal"]
    prior = {"last_episode": 1, "residents": {"octopus": {"last_physical_place": "The Study"}}}
    prepared, characters = prepare(ep, prior)
    state = prepared["next_ledger"]["residents"]["octopus"]
    assert state["last_physical_place"] is None and state["after_no_place"] is True
    assert "no_place" not in json.dumps(state.get("map_history") or [])
    assert "no_place" not in json.dumps(resident_map.entries(characters["octopus"], "octopus"), default=str)

    cue = fill("evening_after_no_place")
    second, _, prompts, _ = night(tmp_path / "2", monkeypatch, ledger=prepared["next_ledger"], episode=3, rounds_played=1)
    assert told(prompts, cue) == ["octopus.opening"]
    assert second["residents"]["octopus"]["opening_origin"] is None
    third_ledger = prepare(second, prepared["next_ledger"])[0]["next_ledger"]
    assert "after_no_place" not in third_ledger["residents"]["octopus"]
    assert third_ledger["residents"]["octopus"]["last_physical_place"] == "The Study"
    _, _, prompts, _ = night(tmp_path / "3", monkeypatch, ledger=third_ledger, episode=4, rounds_played=1)
    assert told(prompts, cue) == []


def test_slip_values_never_go_on_a_residents_map():
    exp = [{"episode_id": "episode-004", "experience": "Mist closed over you."}]
    know = [{"kind": "visited", "description": "Mist.", "experiences": exp}]
    link = lambda other: {"kind": "beside", "description": "Near.", "other_place": other, "experiences": exp}
    current = resident_map.baseline_map("cat", ["The Study"])
    edits = {"append": [{"place": "no_place", "knowledge": know, "spatial_relationships": []},
                        {"place": fill("resident_where_no_place"), "knowledge": know, "spatial_relationships": []},
                        {"place": "The mossy step", "knowledge": know, "spatial_relationships": [link("no_place"), link("The Study")]}],
             "revise": [{"replace": [1], "place": "nowhere_in_particular", "experiences": exp}]}
    updated, history = resident_map.apply_edits(current, edits, resident="cat", episode=4, allowed={"episode-004"},
                                                known_residents=set())
    assert [p["place"] for p in updated] == ["The Study", "The mossy step"]
    assert [r["other_place"] for r in updated[1]["spatial_relationships"]] == ["The Study"]
    assert not any(kind in json.dumps(updated) + json.dumps(history) for kind in slips.KINDS)
    # An edit with nothing left in it is dropped rather than refused.
    only = {"append": [], "revise": [{"replace": [1], "knowledge": {"append": [], "revise": []},
                                      "spatial_relationships": {"append": [link("no_place")], "revise": []}}]}
    assert resident_map.apply_edits(current, only, resident="cat", episode=4, allowed={"episode-004"},
                                    known_residents=set()) == (current, [])
    assert resident_map.add_wandered({"world": {"known_places": current}}, "cat", {"place": "x", "canonical_place": "no_place"}) is False


# ---- recent slips, the Diviner and the world Chroniclers ----

def test_recent_slips_over_three_nights_and_older_ledgers():
    slip = {"kind": "no_place", "tried": "SEALED", "resident": "cat", "round": 1, "place": "no_place",
            "outward_note": "Blinking slowly."}
    empty = lambda n: {"episode": n, "active_residents": [], "residents": {}}
    one = prepare({**empty(1), "slips": [slip]}, {"last_episode": 0, "residents": {}})[0]["next_ledger"]  # no key: loads
    assert one["recent_slips"] == [{"episode": 1, "kind": "no_place", "place_or_seam": "no_place",
                                    "brief_outward_note": "Blinking slowly.", "episodes_left": 2}]
    two = prepare(empty(2), one)[0]["next_ledger"]
    assert [s["episodes_left"] for s in two["recent_slips"]] == [1]
    assert prepare(empty(3), two)[0]["next_ledger"]["recent_slips"] == []


def test_an_older_ledger_file_loads_with_no_recent_slips(tmp_path):
    (tmp_path / "state").mkdir()
    (tmp_path / "state" / "ledger.json").write_text(json.dumps({"continuity_format": "stage2-v1", "last_episode": 4, "residents": {}}), encoding="utf-8")
    assert chronicler.load_ledger(tmp_path)["recent_slips"] == []


def test_diviner_block_shows_only_while_a_slip_is_recent(tmp_path):
    (tmp_path / "state").mkdir()
    ctx = {"story_dir": tmp_path, "block_text": vctx.load_block_text(), "block_text_used": set()}
    assert vctx._gen_diviner_recent_slips(ctx)[0] == ""
    ledger = {"continuity_format": "stage2-v1", "recent_slips": [{"episode": 4, "kind": "same_spot_again", "place_or_seam": "The Porch",
                                "brief_outward_note": "Eyeing the step.", "episodes_left": 1}]}
    (tmp_path / "state" / "ledger.json").write_text(json.dumps(ledger), encoding="utf-8")
    assert vctx._gen_diviner_recent_slips(ctx)[0] == "\n\n".join((LABEL["diviner_heading"], LABEL["diviner_intro"], fill(
        "diviner_item", episode=4, kind="same_spot_again", outward_note="Eyeing the step.")))
    blocks = [b["id"] for b in vctx.load_context_map()["contexts"]["diviner.system"]["blocks"]]
    assert blocks[blocks.index("diviner_returning_thread") + 1] == "diviner_recent_slips"


def test_world_chroniclers_see_the_slip_outward_only(tmp_path, monkeypatch):
    ep, _, _, _ = night(tmp_path, monkeypatch, openings={"octopus": "SEALED WORDS"}, rounds_played=2,
                        rounds={"octopus": [{"move_to": "MORE SEALED"}, {}]})
    paths, _, _ = _standin()
    cast = vctx.extract_cast_entries((paths["worldbuilding"] / "seed.md").read_text(encoding="utf-8"))
    world = chronicler.build_world_chronicler_slice(ep, DIVINATION, cast, set(), chronicler.default_ledger())
    assert "SEALED" not in json.dumps(world)
    text = vctx._gen_chronicler_world_episode(
        {"chronicler_data": world, "block_text": vctx.load_block_text(), "block_text_used": set(), "withheld": [],
         "places_toml": {}, "prompts_dir": vctx.PROMPTS, "perspective_mode": "situated_knowledge"})[0]
    for context in ("chronicler.record.world", "chronicler.growth.world"):  # both passes read this block
        assert "chronicler_world_episode" in [b["id"] for b in vctx.load_context_map()["contexts"][context]["blocks"]]
    assert "SEALED" not in text and "{tried}" not in text
    assert LABEL["world_episode_heading"] in text
    name = ep["residents"]["octopus"]["name"]
    notes = {slip["kind"]: slip["outward_note"] for slip in ep["slips"]}
    assert notes["no_place"] == "Seen octopus 1."  # no place to name
    for kind, note in notes.items():
        assert LABEL["world_episode_note"].format(kind=kind, name=name, outward_note=note) in text


def test_summary_names_and_counts_the_slips():
    met = [slips.make(slips.NOWHERE, resident_id="cat", tried="x", place="The Study", round_num=2, met_at="movement")]
    assert slips.summary(met) == "1 (nowhere_in_particular: cat, round 2)" and slips.summary([]) == "none"

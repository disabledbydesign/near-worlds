"""The Storyteller's code without a model. Every record here is invented."""
import copy
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import config  # noqa: E402
import venus_dice as vdice  # noqa: E402
import venus_night as vn  # noqa: E402
import venus_storyteller as vs  # noqa: E402

SETTINGS = {"start_at_episode": 3, "min_untold": 2, "core_residents": ["cat", "octopus", "inkblob"],
            "coda_enabled": True, "coda_residents": ["anglerfish"], "coda_uses_up_night": True}


# ---- one invented night -----------------------------------------------------

def notice(number, text, happening_id="episode-001/happening-1"):
    return {"number": number, "happening": "SECRET-NAME", "happening_id": happening_id, "caught": "full",
            "text": text, "place": "The Dock", "source_text": "SECRET-SOURCE"}


def reading(number, text, why):
    return {"notice": number, "how_i_read_it": text, "why": why}


def turn(turn_id, kind, response, **more):
    return {"turn_id": turn_id, "kind": kind, "input": "PROMPT", "memories_presented": [], "response": response, **more}


def round_reply(do, notices=(), **more):
    return {"notices": list(notices), "what_i_do": do, "move_to": None, "meanwhile": f"Body during {do}", **more}


def beat(number, speaker, listener, text, present=(), **more):
    return {"beat": number, "speaker": speaker, "listener": listener, "also_present": list(present), "comm": "SECRET-COMM",
            "what_they_did": text, "how_it_landed": "SECRET-LANDED", "triggers_holding": False, "listener_reply": {}, **more}


def transcript():
    return [
        turn("opening", "opening", {"where_i_go": "the dock", "my_opening": "  I pad out.\n", "parting_gesture": None}, system_input="PROMPT"),
        turn("round-1", "round", round_reply("I tap the plank.", [reading(1, "A tapping.", "It itches.")]),
             notices=[notice(1, "Something taps under the wood.")]),
        turn("exchange-ex1-beat-2", "exchange", {"how_i_read_it": "It wants to play.", "what_i_do": "I bow.", "pulling_away": False}),
        {"turn_id": "round-1-outcome", "kind": "outcome", "outcome": "You tap, and the plank answers."},
        turn("round-2", "round", round_reply("I go in.", from_elsewhere="Somebody hums.", do_i_follow="follow"), notices=[]),
        {"turn_id": "round-2-outcome", "kind": "outcome", "outcome": "You slip through the door."},
        turn("journal", "journal", {"entry": "First.\n\nSecond.", "what_lingers": "The hum.",
                                    "thoughts_on_others": [{"who": "The Octopus", "impression": "Kind."}]}),
    ]


def record(episode=1):
    return {
        "episode": episode,
        "residents": {"cat": {"name": "The Cat", "opening": {"where_i_go": "the dock"}, "opening_resolved_place": "The Dock",
                              "ending_place": "The Study", "ending_place_perceived": "the warm room",
                              "resident_episode_transcript": transcript()}},
        "from_elsewhere": [{"resident": "cat", "round": 2, "came": True, "kind": "sign", "who": "inkblob", "text": "a low hum"}],
        "rounds": [
            {"round": 1, "places_perceived": {"cat": "the long planks"},
             "resolved": {"outcomes": [{"resident": "cat", "new_place": "The Dock"}]},
             "judgments": {"action_judgments": [], "holding_checks": [], "contests": []},
             "exchanges": [{"id": "ex1", "beats": [
                 beat(1, "octopus", "inkblob", "The Octopus curls toward the Inkblob.", ["cat"]),
                 beat(2, "inkblob", "cat", "The Inkblob ripples."),
                 beat(3, "cat", "octopus", "The Cat bows.", ["inkblob"]),
                 beat(4, "octopus", "inkblob", "The Octopus waves by the Cat.", ["cat"])]}]},
            {"round": 2, "places_perceived": {"cat": "the warm room"},
             "resolved": {"outcomes": [{"resident": "cat", "new_place": "The Study"}]},
             "judgments": {"action_judgments": [], "holding_checks": [], "contests": []}, "exchanges": []},
        ],
    }


def night(episode=1, **more):
    return {"episode": episode, "resident": "cat", "name": "The Cat", "transcript": transcript(), "journal": {},
            "views": [{"happening": "SECRET-NAME", "happening_id": "episode-001/happening-1", "status": "open",
                       "experience": "A tapping I carry.", "what_remains_open": "Who taps?"}],
            "record": record(episode), "rolls": [], **more}


def told(**more):
    return vs.timeline(night(**more), strict=True)


def item(line, id_):
    return next(x for x in line["items"] if x["id"] == id_)


# ---- timeline ---------------------------------------------------------------

def test_the_night_comes_in_order_with_its_ids():
    line = told()
    assert [x["id"] for x in line["items"]] == [
        "ep1-open", "ep1-arrival", "ep1-r1-notice-1", "ep1-r1-read-1", "ep1-r1-felt-1", "ep1-r1-do", "ep1-r1-body",
        "ep1-r1-ex1-b1-witnessed", "ep1-r1-ex1-b2-seen", "ep1-r1-ex1-b2-read", "ep1-r1-ex1-b2-do", "ep1-r1-ex1-b4-witnessed",
        "ep1-r1-outcome", "ep1-r2-came", "ep1-r2-elsewhere", "ep1-r2-do", "ep1-r2-body", "ep1-r2-outcome",
        "ep1-j-p1", "ep1-j-p2", "ep1-j-lingers", "ep1-j-other-octopus"]
    assert line["unhandled"] == [] and line["unknown"] == []
    assert item(line, "ep1-r1-read-1")["answers"] == "ep1-r1-notice-1"
    assert item(line, "ep1-r1-ex1-b2-read")["answers"] == "ep1-r1-ex1-b2-seen"
    assert item(line, "ep1-r2-elsewhere")["answers"] == "ep1-r2-came"
    assert item(line, "ep1-r1-do")["tense"] == "present" and item(line, "ep1-j-p2")["tense"] == "past"
    assert item(line, "ep1-open")["text"] == "  I pad out.\n"


def test_places_are_the_residents_own_names_for_them():
    line = told()
    assert item(line, "ep1-arrival")["text"] == "You settled in at the long planks."
    assert [item(line, i)["place"] for i in ("ep1-r1-outcome", "ep1-r2-do", "ep1-r2-outcome", "ep1-j-p1")] == [
        "the long planks", "the long planks", "the warm room", "the warm room"]


def test_an_opening_place_without_a_name_of_its_own_is_unknown():
    rec = record()
    rec["rounds"][0]["resolved"]["outcomes"][0]["new_place"] = "The Porch"
    line = told(record=rec)
    assert "ep1-arrival" not in {x["id"] for x in line["items"]}
    assert {"ep1-arrival", "ep1-opening-place"} <= set(line["unknown"])


def test_the_diviners_words_dice_words_and_prompts_stay_out():
    line = told()
    names = line.pop("happening_names")
    assert names == {"episode-001/happening-1": "SECRET-NAME"}
    kept = json.dumps(line)
    assert "SECRET" not in kept and "PROMPT" not in kept
    assert "inkblob" not in json.dumps(item(line, "ep1-r2-came"))   # whose sign it was


def test_a_notice_left_in_the_diviners_words_is_not_an_item():
    turns = transcript()
    turns[1]["notices"][0]["text"] = "SECRET-SOURCE"
    line = told(transcript=turns)
    assert line["unknown"] == ["ep1-r1-notice-1-untranslated"]
    assert "SECRET-SOURCE" not in json.dumps(line["items"])


def test_without_episode_json_the_rest_is_marked_unknown():
    line = told(record=None, rolls=None)
    assert {"ep1-companions-seen", "ep1-witnessed", "ep1-places", "ep1-arrival", "ep1-landed-as-written",
            "ep1-r1-ex1-b2-seen", "ep1-r2-came"} <= set(line["unknown"])
    assert item(line, "ep1-r1-ex1-b2-do")["text"] == "I bow." and item(line, "ep1-r1-do")["place"] is None
    assert line["landed_as_written"] == {}


def test_a_taken_up_opening_arrives_with_what_came_of_it():
    rec = record()
    rec["taken_up"] = [{"resident": "cat", "round": 0, "what_comes_of_it": "The fog lets you through."}]
    assert item(told(record=rec), "ep1-arrival")["text"] == "The fog lets you through."


def test_same_named_entries_get_ids_of_their_own():
    turns = transcript()
    turns[-1]["response"]["thoughts_on_others"] *= 2
    assert [x["id"] for x in told(transcript=turns)["items"]][-2:] == ["ep1-j-other-octopus", "ep1-j-other-octopus-2"]


# ---- registry ---------------------------------------------------------------

def test_the_registry_covers_every_reply_the_night_asks_for():
    schemas = {"opening": vn.evening_schema([]), "exchange": vn.exchange_schema(), "journal": vn.journal_schema("anglerfish"),
               "round": vn.round_schema(1, [], journey=True, elsewhere=True)}
    for kind, schema in schemas.items():
        assert set(schema["properties"]) <= set(vs.REPLY_FIELDS[kind]), kind
    assert set(schemas["round"]["properties"]["notices"]["items"]["properties"]) <= set(vs.READING_FIELDS)
    assert set(schemas["journal"]["properties"]["thoughts_on_others"]["items"]["properties"]) <= set(vs.THOUGHT_FIELDS)


def test_anything_unlisted_is_reported_and_the_night_goes_on():
    turns = transcript()
    turns[1]["response"]["new_field"] = "x"
    turns[1]["notices"][0]["shimmer"] = 1
    turns[2]["mood"] = "x"
    turns[3]["outcome"] = 7
    turns[4]["response"] = "not an object"
    turns.insert(5, turn("dream-1", "dream", {}))
    line = told(transcript=turns)
    assert [u["field"] for u in line["unhandled"]] == [
        "round.new_field", "notice.shimmer", "turn.mood", "outcome: not text", "round: not an object", "turn kind 'dream'"]
    assert line["items"][-1]["id"] == "ep1-j-other-octopus"


def test_background_fields_are_kept_off_the_timeline():
    assert {b["field"]: b["value"] for b in told()["background"]} == {
        "opening.where_i_go": "the dock", "round.do_i_follow": "follow", "exchange.pulling_away": False}


# ---- landed_as_written ------------------------------------------------------

def roll(kind, outcome, who="cat", what="a leap", **more):
    return {"kind": kind, "who": who, "stat": "nimbleness", "outcome": outcome, "inputs": {"what": what, "difficulty": "hard", **more}}


def landed(judgments, rolls, exchanges=(), strict=True):
    rec = {"rounds": [{"round": 1, "judgments": judgments, "exchanges": list(exchanges)}]}
    return vs.landed_as_written(rec, rolls, "cat", strict=strict)[1]


ATTEMPT = {"action_judgments": [{"resident": "cat", "needs_roll": True, "stat": "nimbleness", "difficulty": "hard", "what": "a leap"}]}
HOLD = {"holding_checks": [{"resident": "cat", "what": "a leap"}]}
CONTEST = {"contests": [{"a": "cat", "b": "octopus", "what": "a leap"}]}


@pytest.mark.parametrize("judgments, kind, outcome, expected", [
    *((ATTEMPT, "attempting", o, v) for o, v in vs.LANDED["attempting"].items()),
    *((HOLD, "holding", o, v) for o, v in vs.LANDED["holding"].items()),
    *((CONTEST, "contest", o, v) for o, v in (("cat wins", True), ("partway", False), ("octopus wins", False)))])
def test_each_outcome_is_read(judgments, kind, outcome, expected):
    more = {"against": "octopus"} if kind == "contest" else {}
    assert landed(judgments, [roll(kind, outcome, **more)]) is expected


def test_every_outcome_the_dice_can_give_is_listed():
    character = {"stats": {"nimbleness": {"value": 0}, "nerve": {"value": 0}}}
    attempts, holds, contests = set(), set(), set()
    for seed in range(300):
        dice = vdice.Dice(seed, characters={"cat": character, "octopus": character})
        attempts.add(dice.attempt("cat", "nimbleness", "ordinary").outcome)
        holds.add(dice.hold("cat").outcome)
        contests.add(dice.contest({"who": "cat", "stat": "nerve"}, {"who": "octopus", "stat": "nerve"})["outcome"])
    assert attempts == set(vs.LANDED["attempting"]) and holds == set(vs.LANDED["holding"])
    assert contests == {"cat wins", "octopus wins", "partway"}


def test_rounds_without_a_roll_landed_and_other_peoples_rolls_do_not_count():
    assert landed({"action_judgments": [{**ATTEMPT["action_judgments"][0], "needs_roll": False}]}, []) is True
    assert landed(ATTEMPT, [roll("attempting", "goes differently", who="octopus"), roll("attempting", "works")]) is True


def test_a_missing_result_is_unknown_and_an_unrolled_contest_is_nothing():
    assert landed(ATTEMPT, []) is None and landed(ATTEMPT, None) is None
    assert landed(CONTEST, []) is True and landed(CONTEST, None) is None


def test_a_startle_in_an_exchange_counts_but_an_ignored_one_does_not():
    startled = {"id": "ex1", "beats": [beat(1, "octopus", "cat", "x", triggers_holding=True)]}
    assert landed({}, [roll("holding", "reaction", what="startled by octopus")], [startled]) is False
    startled["beats"][0]["holding_ignored"] = "why"
    assert landed({}, [], [startled]) is True


def test_an_unknown_outcome_raises_here_and_counts_as_not_landed_in_use():
    with pytest.raises(ValueError, match="sideways"):
        landed(ATTEMPT, [roll("attempting", "sideways")])
    assert landed(ATTEMPT, [roll("attempting", "sideways")], strict=False) is False


def test_the_same_attempt_in_two_rounds_takes_its_own_roll():
    rec = {"rounds": [{"round": n, "judgments": ATTEMPT, "exchanges": []} for n in (1, 2)]}
    rolls = [roll("attempting", "goes differently"), roll("attempting", "works")]
    assert vs.landed_as_written(rec, rolls, "cat", strict=True) == {1: False, 2: True}


# ---- gaps, slots, splicing ---------------------------------------------------

def slots(placed, items=None):
    return [(s["slot"], [x["id"] for x in s["items"]]) for s in vs.open_slots(items or told()["items"], placed)]


def test_slots_open_only_where_a_narrator_item_is_missing():
    # The reading answers the notice; the resident's own skipped words and witnessed beats open nothing.
    assert slots(["ep1-open", "ep1-r1-read-1", "ep1-r1-do", "ep1-r1-ex1-b2-do"]) == [
        ("after_Q1", ["ep1-arrival"]), ("after_Q3", ["ep1-r1-ex1-b2-seen"]), ("after_Q4", ["ep1-r1-outcome"])]
    assert slots(["ep1-r1-do", "ep1-r1-ex1-b2-seen", "ep1-r1-ex1-b2-do", "ep1-r1-outcome"]) == [
        ("lead_in", ["ep1-arrival", "ep1-r1-notice-1"])]


def test_the_edges_of_a_scene_stay_inside_their_round():
    assert slots(["ep1-r2-do"]) == [("lead_in", ["ep1-r2-came"]), ("after_Q1", ["ep1-r2-outcome"])]
    assert slots(["ep1-j-p1"]) == [("lead_in", [])]


def test_a_change_of_place_or_night_opens_a_slot():
    first, second = told(), told(episode=2)
    both = first["items"] + second["items"]
    found = vs.open_slots(both, ["ep1-r2-outcome", "ep1-j-p1", "ep2-open"])
    assert [(s["slot"], s["place_changes"], s["night_changes"]) for s in found] == [
        ("lead_in", False, False), ("after_Q2", True, True)]
    moved = vs.open_slots(both, ["ep1-r2-body", "ep1-r2-outcome"])
    assert [(s["slot"], s["items"], s["place_changes"]) for s in moved if s["slot"] != "lead_in"] == [("after_Q1", [], True)]


def test_the_schema_requires_one_text_for_each_open_slot():
    found = vs.open_slots(told()["items"], ["ep1-open", "ep1-r1-do"])
    schema = vs.slot_schema(found)
    assert schema["required"] == ["after_Q1", "after_Q2"] == list(schema["properties"])
    assert all(p == {"type": "string"} for p in schema["properties"].values())


@pytest.mark.parametrize("placed", [[], ["ep1-r1-do", "ep1-open"], ["ep1-open", "ep1-open"], ["ep9-open"]])
def test_passages_must_exist_and_follow_the_night(placed):
    with pytest.raises(ValueError):
        vs.open_slots(told()["items"], placed)


def test_splicing_leaves_placed_words_untouched():
    items, placed = told()["items"], ["ep1-open", "ep1-r1-do"]
    found = vs.open_slots(items, placed)
    out = vs.splice(items, placed, found, {"after_Q1": " Woven. ", "after_Q2": "  "})
    assert [(s["kind"], s["text"], s["passage_id"]) for s in out] == [
        ("quote", "  I pad out.\n", "ep1-open"), ("weave", "Woven.", None), ("quote", "I tap the plank.", "ep1-r1-do")]
    for wrong in ({"after_Q1": "x"}, {"after_Q1": "x", "after_Q2": "y", "after_Q3": "z"}):
        with pytest.raises(ValueError):
            vs.splice(items, placed, found, wrong)


# ---- the one pattern ---------------------------------------------------------

@pytest.mark.parametrize("text, expected", [
    ("The Octopus circles the cat.", True), ("It drifts past YOUR paws.", True), ("You settle.", True),
    ("The young catkins sway.", False), ("It leans against them.", False)])
def test_lines_that_name_or_address_the_storyteller_are_marked(text, expected):
    assert vs.mentions_storyteller(text, "The Cat") is expected


def test_the_mark_never_costs_a_line():
    assert vs.mentions_storyteller("You settle.", None) == "unknown"
    line = told(name=None)
    assert len(line["items"]) == len(told()["items"])
    assert item(line, "ep1-arrival")["mentions_storyteller"] == "unknown"
    assert "mentions_storyteller" not in item(line, "ep1-open")


# ---- whose story --------------------------------------------------------------

PILOT = {"cat": [1, 2, 3, 4, 5], "octopus": [1, 2, 3, 4, 5], "inkblob": [1, 2, 3, 4, 5], "axolotl": [1, 2, 3, 4, 5],
         "jellyfish": [2, 5], "anglerfish": [3]}


def play(attendance, nights, settings=SETTINGS):
    state, chosen = vs._settled([], 1, settings), {}
    for episode in range(1, nights + 1):
        pick = vs.select_pov(episode, attendance, state, settings)
        if pick:
            chosen[episode] = pick
            inst = {"episode": episode, "pov_resident": pick["pov_resident"], "episodes_covered": pick["untold"], "coda": pick["coda"]}
            state = vs._settled([*state["installments"], inst], 1, settings)
    return chosen


def test_the_five_nights_of_attendance():
    chosen = play(PILOT, 5)
    assert {e: p["pov_resident"] for e, p in chosen.items()} == {3: "cat", 4: "octopus", 5: "jellyfish"}
    assert chosen[3]["coda"] == {"resident": "anglerfish", "episode": 3} and chosen[4]["coda"] is None
    assert chosen[4]["untold"] == [1, 2, 3, 4] and chosen[5]["untold"] == [2, 5]


def test_thirty_nights_leave_nobody_out():
    repeated = {rid: [e + 5 * k for k in range(6) for e in nights] for rid, nights in PILOT.items()}
    chosen = play(repeated, 30)
    assert sorted(chosen) == list(range(3, 31))
    for rid in ("cat", "octopus", "inkblob", "axolotl", "jellyfish"):
        turns = [0, *(e for e, p in chosen.items() if p["pov_resident"] == rid), 30]
        assert max(b - a for a, b in zip(turns, turns[1:])) <= 10, (rid, turns)
    assert [e for e, p in chosen.items() if p["coda"]] == [3, 8, 13, 18, 23, 28]


def test_a_coda_that_leaves_its_night_untold_earns_a_full_story():
    settings = {**SETTINGS, "coda_uses_up_night": False}
    attendance = {"cat": list(range(1, 9)), "octopus": list(range(1, 9)), "anglerfish": [3, 8]}
    assert play(attendance, 8)[8]["coda"] == {"resident": "anglerfish", "episode": 8}
    later = play(attendance, 8, settings)
    assert later[3]["coda"] and later[8]["pov_resident"] == "anglerfish" and later[8]["untold"] == [3, 8]


def test_a_thin_night_falls_back_to_the_core_and_an_empty_one_to_nobody():
    state = vs._settled([], 1, SETTINGS)
    assert vs.select_pov(3, {"cat": [3], "axolotl": [3]}, state, SETTINGS)["pov_resident"] == "cat"
    assert vs.select_pov(3, {"axolotl": [3]}, state, SETTINGS) is None
    off = {**SETTINGS, "coda_enabled": False}
    assert vs.select_pov(3, PILOT, state, off)["coda"] is None


# ---- overlap --------------------------------------------------------------------

def test_shared_moments_are_found_by_id_and_the_other_account_stays_apart():
    line = told()
    theirs = copy.deepcopy(line)
    theirs["resident"] = "octopus"
    theirs["items"] = [{**x, "text": "THEIR WORDS"} for x in theirs["items"]]
    shown = vs.shown_on_page(line["items"], ["ep1-r1-read-1", "ep1-r1-ex1-b2-do"])
    assert shown == {"happening_ids": ["episode-001/happening-1"], "exchange_ids": ["ep1-ex1"]}
    inst = {"installment": 1, "pov_resident": "octopus", "episodes_covered": [1],
            "happenings_shown": [{"happening_id": "episode-001/happening-1", "how_it_appeared": "THEIR WORDS"}],
            "exchanges_shown": ["ep1-ex1"]}
    mine = {**inst, "installment": 2, "pov_resident": "cat"}
    unrelated = {**inst, "installment": 3, "happenings_shown": [], "exchanges_shown": ["ep1-ex7"]}
    shared, accounts = vs.overlap([line], [inst, mine, unrelated], {"octopus": [theirs]})
    assert [s["installment"] for s in shared] == [1]
    assert shared[0]["own_passage_ids"] == ["ep1-r1-read-1", "ep1-r1-felt-1", "ep1-r1-ex1-b2-read", "ep1-r1-ex1-b2-do"]
    assert "THEIR WORDS" not in json.dumps(shared) and "THEIR WORDS" not in f"{accounts} {accounts!r}"
    with pytest.raises(TypeError):
        json.dumps(accounts)
    assert {x["text"] for x in accounts.by_installment[1]} == {"THEIR WORDS"}


# ---- state -----------------------------------------------------------------------

def installment(episode, rid, title="Low Water", covered=(), coda=None):
    return {"episode": episode, "pov_resident": rid, "title": title, "episodes_covered": list(covered or [episode]), "coda": coda}


def test_folder_first_then_state_with_the_state_before_kept(tmp_path, monkeypatch):
    story, episodes = tmp_path / "story", tmp_path / "episodes"
    saved = vs.save_installment(story, episodes, installment(3, "cat", covered=[1, 2, 3], coda={"resident": "anglerfish", "episode": 3}),
                                {"story.md": "One.\n"}, SETTINGS)
    assert saved["folder"] == "0001-cat-low-water"
    state = vs.load_state(story, SETTINGS)
    assert state["next_installment"] == 2 and state["core_turn_order"] == ["octopus", "inkblob", "cat"]
    assert state["last_pov_episode"] == {"cat": 3, "octopus": 0, "inkblob": 0, "anglerfish": 3}
    vs.save_installment(story, episodes, installment(4, "octopus"), {"story.md": "Two.\n"}, SETTINGS)
    assert json.loads((episodes / "0002-octopus-low-water" / vs.STATE_BEFORE).read_text(encoding="utf-8")) == state

    before = (story / "state" / vs.STATE_FILE).read_bytes()
    write = vs.vchron._write_json

    def fail_on_state(path, data):
        if path.name == vs.STATE_FILE:
            raise OSError("no room")
        write(path, data)
    monkeypatch.setattr(vs.vchron, "_write_json", fail_on_state)
    with pytest.raises(OSError):
        vs.save_installment(story, episodes, installment(5, "inkblob"), {"story.md": "Three.\n"}, SETTINGS)
    assert (story / "state" / vs.STATE_FILE).read_bytes() == before
    monkeypatch.undo()
    # The half-finished folder is left alone, and the next try gets its own.
    assert vs.save_installment(story, episodes, installment(5, "inkblob"), {}, SETTINGS)["folder"] == "0003-inkblob-low-water-v2"


def test_redoing_the_latest_keeps_the_earlier_version(tmp_path):
    vs.save_installment(tmp_path, tmp_path / "e", installment(3, "cat"), {"story.md": "Old."}, SETTINGS)
    assert vs.state_before_latest(tmp_path, SETTINGS)["installments"] == []
    redone = vs.redo_latest(tmp_path, tmp_path / "e", installment(3, "octopus"), {"story.md": "New."}, SETTINGS)
    again = vs.redo_latest(tmp_path, tmp_path / "e", installment(3, "octopus"), {"story.md": "Newer."}, SETTINGS)
    assert (redone["installment"], redone["folder"]) == (1, "0001-octopus-low-water")
    assert again["folder"] == "0001-octopus-low-water-v2"
    assert again["earlier_versions"] == ["0001-cat-low-water", "0001-octopus-low-water"]
    assert (tmp_path / "e/0001-cat-low-water/story.md").read_text(encoding="utf-8") == "Old."
    state = vs.load_state(tmp_path, SETTINGS)
    assert len(state["installments"]) == 1 and state["last_pov_episode"]["cat"] == 0 and state["next_installment"] == 2
    with pytest.raises(ValueError):
        vs.redo_latest(tmp_path, tmp_path / "e", installment(4, "cat"), {}, SETTINGS)


def test_withdrawing_a_night_keeps_the_files_and_frees_the_nights(tmp_path):
    vs.save_installment(tmp_path, tmp_path / "e", installment(3, "cat", covered=[1, 2, 3]), {}, SETTINGS)
    vs.save_installment(tmp_path, tmp_path / "e", installment(4, "octopus", covered=[1, 2, 4]), {"story.md": "x"}, SETTINGS)
    assert vs.withdraw(tmp_path, 9, SETTINGS) == []
    assert [i["pov_resident"] for i in vs.withdraw(tmp_path, 4, SETTINGS)] == ["octopus"]
    state = vs.load_state(tmp_path, SETTINGS)
    assert state["last_pov_episode"]["octopus"] == 0 and state["core_turn_order"][0] == "octopus"
    assert state["next_installment"] == 3 and (tmp_path / "e/0002-octopus-low-water/story.md").exists()


# ---- loading and the command line --------------------------------------------------

def saved_story(tmp_path):
    story, runs = tmp_path / "story", tmp_path / "runs"
    details = {"resident_episode_transcript": transcript(), "journal": {}, "resident_happening_views": []}
    later = [turn("opening", "opening", {"my_opening": "I wake."})]
    ledger = {"continuity_format": "stage2-v1", "continuity": {"residents": {"cat": {"episodes": [
        {"episode": 2, "details": {**details, "resident_episode_transcript": later}}, {"episode": 1, "details": details}]}}}}
    other = record()
    other["residents"]["cat"]["resident_episode_transcript"] = later
    dry = record()
    del dry["residents"]["cat"]["resident_episode_transcript"]
    for path, data in ((story / "state/ledger.json", ledger), (runs / "episode-001-a-dry-run/episode/episode.json", dry),
                       (runs / "episode-001-b/episode/episode.json", other), (runs / "episode-001-c/episode/episode.json", record()),
                       (runs / "episode-001-c/episode/dice-rolls.json", {"rolls": []})):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data), encoding="utf-8")
    return story, runs


def test_nights_load_in_order_from_the_run_that_holds_the_same_turns(tmp_path):
    story, runs = saved_story(tmp_path)
    first, second = vs.load_nights(story, "cat", runs)
    assert (first["episode"], second["episode"]) == (1, 2)
    assert first["record"]["residents"]["cat"]["resident_episode_transcript"] == transcript() and first["rolls"] == []
    assert second["record"] is None and second["name"] == "The Cat"
    assert [n["episode"] for n in vs.load_nights(story, "cat", None, through=1)] == [1]
    assert vs.attendance(vs._read_json(story / "state/ledger.json")) == {"cat": [1, 2]}
    with pytest.raises(ValueError, match="moth"):
        vs.load_nights(story, "moth")


def test_inspect_prints_and_saves(tmp_path, capsys):
    story, runs = saved_story(tmp_path)
    out = tmp_path / "out"
    assert vs.main(["inspect", "--story", str(story), "--runs", str(runs), "--resident", "cat", "--through", "1", "--out", str(out)]) == 0
    printed = capsys.readouterr().out
    assert "ep1-r1-do" in printed and "Unhandled: nothing" in printed
    assert json.loads((out / "timeline-cat-through-1.json").read_text(encoding="utf-8"))[0]["episode"] == 1


# ---- settings ------------------------------------------------------------------------

def test_the_settings_in_config_toml_are_valid():
    assert set(SETTINGS) <= set(config.storyteller_settings())


@pytest.mark.parametrize("key, value", [("start_at_episode", 0), ("min_untold", True), ("core_residents", []), ("core_residents", ["cat", "cat"]),
                                        ("coda_residents", "anglerfish"), ("coda_uses_up_night", 1), ("max_lookup_rounds", -1),
                                        ("max_quote_edit_ratio", 1.5)])
def test_wrong_settings_are_refused(monkeypatch, key, value):
    monkeypatch.setattr(config, "_merged_section", lambda section: {key: value})
    with pytest.raises(ValueError, match=key):
        config.storyteller_settings()

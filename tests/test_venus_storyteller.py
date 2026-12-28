"""The Storyteller's code, with stand-ins for the model. Every record here is invented."""
import copy
import dataclasses
import json
import re
import sys
import tomllib
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import config  # noqa: E402
import venus_context as vctx  # noqa: E402
import venus_dice as vdice  # noqa: E402
import venus_night as vn  # noqa: E402
import venus_voice as vvoice  # noqa: E402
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
    def saved(names):
        return set(vvoice.settle(dict.fromkeys(names, "x"), [], {}))   # under the names a night saves them by

    for kind, schema in schemas.items():
        assert saved(schema["properties"]) <= set(vs.REPLY_FIELDS[kind]), kind
    assert saved(schemas["round"]["properties"]["notices"]["items"]["properties"]) <= set(vs.READING_FIELDS)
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
    assert slots(["ep1-j-p1"]) == []   # nothing to show, so no slot


def test_a_change_of_place_or_night_opens_a_slot():
    first, second = told(), told(episode=2)
    both = first["items"] + second["items"]
    found = vs.open_slots(both, ["ep1-r2-outcome", "ep1-j-p1", "ep2-open"])
    assert [(s["slot"], s["place_changes"], s["night_changes"]) for s in found] == [
        ("lead_in", False, False), ("after_Q2", True, True)]
    transition = vs.open_slots(first["items"], ["ep1-r2-body", "ep1-r2-outcome"])
    assert [s["slot"] for s in transition] == ["lead_in", "after_Q1"]
    assert any(f.get("from_place") == "The Dock" and f.get("to_place") == "The Study" for f in transition[1]["facts"])


def test_the_schema_requires_one_text_for_each_open_slot():
    found = vs.open_slots(told()["items"], ["ep1-open", "ep1-r1-do"])
    schema = vs.slot_schema(found)
    assert schema["required"] == ["after_Q1", "after_Q2"] == list(schema["properties"])
    assert all(p == {"type": "string"} for p in schema["properties"].values())


def test_only_an_arrival_or_an_outcome_as_meant_may_stay_empty():
    line = lambda kind, by="narrator": {"kind": kind, "by": by, "text": kind}
    gap = lambda *items, slot="after_Q1", night=False, place=False: {"slot": slot, "items": list(items), "night_changes": night, "place_changes": place}
    assert vs.may_stay_empty(gap(line("arrival"))) and vs.may_stay_empty(gap(line("arrival"), line("outcome")))
    for slot in (gap(), gap(line("arrival"), slot="lead_in"), gap(line("arrival"), night=True), gap(line("arrival"), place=True),
                 gap(line("arrival"), line("gesture")), gap(line("action", "self"), line("outcome"))):
        assert not vs.may_stay_empty(slot)   # an opening, a crossing, a companion's move, an attempt that went another way


class Answers:
    """Answers every call from a list of replies, and keeps what was asked."""
    def __init__(self, *replies): self.replies, self.asked = list(replies), []
    def ask(self, name, kind, teller, material):
        self.asked.append((name, material))
        reply = self.replies.pop(0)
        return {"replies": [reply] if reply else [], "issues": [] if reply else ["broken"], "file": name}
    def must(self, *args): return self.ask(*args)["replies"][-1]


def test_gaps_are_asked_about_before_writing_and_a_failed_answer_leaves_them_open():
    line = lambda kind: {"kind": kind, "by": "narrator", "text": f"{kind} line"}
    gap = lambda slot, *kinds: {"slot": slot, "items": [line(k) for k in kinds], "night_changes": False, "place_changes": False}
    by_id, scenes = {i: {"text": i, "kind": "reading"} for i in "abc"}, [{"placed": ["a", "b"]}, {"placed": ["c"]}]
    plan = lambda: [[gap("lead_in", "arrival"), gap("after_Q1", "arrival")], [gap("after_Q1", "outcome")]]
    calls, kept = Answers({"gaps": [{"gap": 1, "needed": "no", "why": "x"}, {"gap": 2, "needed": "yes", "why": "y"}]}), plan()
    asked = vs._leave_empty(calls, None, scenes, kept, by_id, {"b": "B mended"}, "")
    assert [(g["before"], g["after"], g["needed"]) for g in asked] == [("a", "B mended", "no"), ("c", None, "yes")]
    assert [[s["slot"] for s in slots] for slots in kept] == [["lead_in"], ["after_Q1"]]
    kept = plan()
    assert [g["needed"] for g in vs._leave_empty(Answers(None), None, scenes, kept, by_id, {}, "")] == ["yes", "yes"] and kept == plan()


def test_a_parting_is_told_by_the_opening_written_just_after_it():
    items = [{"id": f"ep{n}-{k}", "episode": n, "round": None, "kind": k, "by": by, "answers": None, "place": "x"}
             for n in (1, 2) for k, by in (("parting", "narrator"), ("opening", "self"))]
    assert vs.told_already(items, {"placed": ["ep1-opening"], "folded": ["ep1-parting", "ep2-parting"]}) == {"ep1-parting": "ep1-opening"}


def test_a_parting_may_go_when_the_residents_own_opening_follows_it():
    slot = {"slot": "lead_in", "items": [{"kind": "parting", "by": "narrator"}], "night_changes": True, "place_changes": False}
    assert vs.may_stay_empty(slot, {"kind": "opening"}) and not vs.may_stay_empty(slot, {"kind": "reading"}) and not vs.may_stay_empty(slot)
    shown = vs._show_gaps(vs._labels("The Cat"), {"gaps": [{"gap": 1, "before": None, "happened": ["Off it goes."], "after": "I follow."}]})
    assert "The scene opens here." in shown and "Off it goes." in shown


@pytest.mark.parametrize("answer, moved", [("attempt", True), ("ending", False), (None, False)])
def test_how_it_turned_out_follows_the_attempt_only_when_it_is_about_it(answer, moved):
    items = told()["items"]
    before = [x["id"] for x in items]
    scenes = [{"placed": ["ep1-r1-do", "ep1-r1-ex1-b2-do"], "folded": ["ep1-r1-outcome"]}]
    calls = Answers({"outcomes": [{"outcome": 1, "belongs_after": answer, "why": "x"}]} if answer else None)
    asked = vs._place_outcomes(calls, None, scenes, items, (), "")
    assert (asked[0]["attempt"], asked[0]["line"]) == (item(told(), "ep1-r1-do")["text"], item(told(), "ep1-r1-outcome")["text"])
    after = [x["id"] for x in items]
    assert sorted(after) == sorted(before) and (after == before) != moved
    if moved:
        assert after[after.index("ep1-r1-do") + 1] == "ep1-r1-outcome"
        assert [s["slot"] for s in vs.open_slots(items, scenes[0]["placed"], folded=scenes[0]["folded"]) if "ep1-r1-outcome" in [x["id"] for x in s["items"]]] == ["after_Q1"]
    assert vs._place_outcomes(Answers(), None, scenes, told()["items"], {"ep1-r1-outcome"}, "") == []   # already told


def test_with_only_the_attempt_on_the_page_the_outcome_follows_it_without_a_call_and_takes_the_startle_along():
    items = told()["items"]
    at = next(i for i, x in enumerate(items) if x["id"] == "ep1-r1-outcome")
    items.insert(at, {**items[at], "id": "ep1-r1-startle", "kind": "startle"})
    assert vs._place_outcomes(Answers(), None, [{"placed": ["ep1-r1-do"], "folded": []}], items, (), "") == []
    ids = [x["id"] for x in items]
    at = ids.index("ep1-r1-do")
    assert ids[at + 1:at + 3] == ["ep1-r1-startle", "ep1-r1-outcome"]


def test_a_slot_is_shown_only_the_passages_beside_it():
    line = told()
    placed = ["ep1-open", "ep1-r1-read-1", "ep1-r1-do", "ep1-r1-ex1-b2-do"]
    seen, pages = woven_inputs(line["items"], {1: line}, [{"placed": placed}])
    parts = seen[0]["parts"]
    for i, p in enumerate(parts):
        assert "slot" in p or any("slot" in y for y in parts[max(i - 1, 0):i + 2])
    assert [s["passage_id"] for s in pages[0]["segments"] if s["kind"] == "quote"] == placed   # the page keeps them all


def test_every_evening_is_arranged_in_a_call_of_its_own():
    scene = lambda i: {"scenes": [{"tense": "present", "shape": "full_scene", "placed_ids": [i], "fold_in_ids": []}]}
    kept = [{"moment": n, "episode": e, "part": "round 1", "place": "x", "items": []} for n, e in ((1, 1), (2, 1), (3, 2), (4, 4))]
    calls = Answers(scene("a"), scene("b"), scene("c"))
    assert [s["placed"] for s in vs._arrange_each_night(calls, None, kept, {}, False, "")] == [["a"], ["b"], ["c"]]
    assert [(name, [mo["moment"] for mo in m["moments"]]) for name, m in calls.asked] == [("arrange-night-1", [1, 2]), ("arrange-night-2", [3]), ("arrange-night-4", [4])]
    many = [{**kept[0], "moment": n} for n in range(1, 6)]
    calls = Answers(scene("a"))
    vs._arrange_each_night(calls, None, many, {}, False, "")
    assert calls.asked[0][1]["most_scenes"] == 5   # room for every kept moment
    calls = Answers(scene("a"))
    assert len(vs._arrange_each_night(calls, None, kept, {}, True, "-coda")) == 1 and calls.asked[0][1]["most_scenes"] == 1


def test_a_kept_moment_left_out_twice_gets_a_scene_of_its_own():
    piece = lambda i, by="self": {"id": i, "text": i, "by": by, "tense": "present", "placeable": by == "self"}
    m = {"moments": [{"moment": n, "part": f"round {n}", "items": [piece(f"{c}1"), piece(f"{c}2", "narrator")]} for n, c in enumerate("abc", 1)]}
    scene = lambda c: {"tense": "present", "shape": "full_scene", "placed_ids": [f"{c}1"], "fold_in_ids": [f"{c}2"]}
    reply = {"scenes": [scene("a"), scene("c")]}
    assert vs._check_arrange(reply, m)
    whole = vs._with_every_moment(reply, m)
    assert whole["scenes"] == [scene(c) for c in "abc"] and not vs._check_arrange(whole, m)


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


@pytest.mark.parametrize("key, value", [("start_at_episode", 0), ("min_untold", True), ("core_residents", ["cat", "cat"]),
                                        ("coda_residents", "anglerfish"), ("coda_uses_up_night", 1), ("max_lookup_rounds", -1),
                                        ("max_quote_edit_ratio", 1.5)])
def test_wrong_settings_are_refused(monkeypatch, key, value):
    monkeypatch.setattr(config, "_merged_section", lambda section: {key: value})
    with pytest.raises(ValueError, match=key):
        config.storyteller_settings()


# ---- what S2 added to the timeline and the slots --------------------------------------

def test_a_shift_within_the_room_reaches_the_storyteller_only_from_where_the_teller_was():
    rec = record()
    here = {"who_or_what": "a brass thimble", "place": "The Dock", "from_where": "the post", "to_where": "the wet planks", "how": "rolled off.", "now_beside": None}
    rec["rounds"][0]["resolved"]["movements"] = [here, {**here, "who_or_what": "a far kettle", "place": "The Study"}, {**here, "who_or_what": "a moth", "now_beside": "the lamp"}]
    facts = [f for x in told(record=rec)["items"] if x["round"] == 1 for f in x["facts"] if f["label"].startswith("scene_slot_moved")]
    assert {f["who"] for f in facts} == {"a brass thimble", "a moth"}
    lines = {vs._labels("The Cat")(f["label"], **f) for f in facts}
    assert "- a brass thimble went from the post to the wet planks: rolled off." in lines
    assert "- a moth went from the post to the wet planks: rolled off. Beside them now: the lamp." in lines


def test_partings_startles_and_room_events_join_the_night():
    rec = record()
    rec["residents"]["cat"]["departures_seen"] = [
        {"leaver": "octopus", "shown": "place", "gesture": "The Octopus waves an arm."}, {"leaver": "inkblob", "shown": None, "gesture": "Unseen."}]
    first = rec["rounds"][0]["resolved"]
    first["outcomes"][0]["holding_reaction"] = {"reaction": "Your fur jumps.", "touched": "fur"}
    first["room_events"] = [{"place": "The Dock", "event": "A plank floats off."}, {"place": "The Study", "event": "Elsewhere."}]
    ids = [x["id"] for x in told(record=rec)["items"]]
    assert ids[:2] == ["ep1-parting-octopus", "ep1-open"]
    at = ids.index("ep1-r1-outcome")
    assert ids[at - 1:at + 2] == ["ep1-r1-startle", "ep1-r1-outcome", "ep1-r1-room"] and "ep1-r2-room" not in ids
    assert not vs._placeable({"kind": "startle"}) and not vs._placeable({"kind": "room"}) and vs._placeable({"kind": "gesture"})


def of_moment(items, *parts):
    return {x["id"] for x in items if vs._moment_key(x)[1] in parts}


def test_a_moment_left_out_reaches_no_slot_unless_folded_in():
    items = told()["items"]
    out = of_moment(items, 1)   # round 1 was not kept
    placed = ["ep1-open", "ep1-r2-body"]
    found = vs.open_slots(items, placed, left_out=out)
    assert [x["id"] for x in found[0]["items"]] == ["ep1-arrival", "ep1-r2-came"] and found[0]["around"] == []
    found = vs.open_slots(items, placed, left_out=out, folded=["ep1-r1-notice-1"])
    assert [x["id"] for x in found[0]["items"]] == ["ep1-arrival", "ep1-r1-notice-1", "ep1-r2-came"]
    # Alone, such a moment opens nothing.
    assert [s["slot"] for s in vs.open_slots(items, ["ep1-r1-do", "ep1-r1-body"], left_out=out)] == ["lead_in"]


def test_a_night_or_place_crossed_through_left_out_moments_still_arrives():
    first, second = told(), told(episode=2)
    items = first["items"] + second["items"]
    out = {x["id"] for x in second["items"] if vs._moment_key(x)[1] in ("opening",)} | of_moment(first["items"], "journal", 2)
    found = vs.open_slots(items, ["ep1-r1-ex1-b2-do", "ep2-r1-do", "ep2-r2-outcome"], left_out=out)
    assert found[1]["night_changes"] and [x["id"] for x in found[1]["items"]] == ["ep1-r1-outcome", "ep2-arrival", "ep2-r1-notice-1"]
    moved = vs.open_slots(first["items"], ["ep1-r1-do", "ep1-j-p1"], left_out=of_moment(first["items"], 1, 2))
    assert [s["slot"] for s in moved] == ["lead_in", "after_Q1"]
    assert any(f.get("from_place") == "The Dock" and f.get("to_place") == "The Study" for f in moved[1]["facts"])
    later = [{**x, "place": "the reeds"} if x["id"] == "ep1-r2-do" else x for x in first["items"]]
    moved = vs.open_slots(later, ["ep1-r1-do", "ep1-r2-do"], left_out=of_moment(later, 1, 2))
    assert [x["text"] for x in moved[1]["items"]] == ["You settled in at the reeds."]


def test_scenes_never_tell_the_same_item_twice():
    items = told()["items"]
    scenes = [{"placed": ["ep1-r1-do"], "folded": []}, {"placed": ["ep1-r1-ex1-b2-do"], "folded": ["ep1-r1-notice-1"]}, {"placed": [], "folded": ["ep1-r2-came"]}]
    plan = vs.plan_slots(items, scenes, ())
    ids = [[x["id"] for s in slots for x in s["items"]] for slots in plan]
    assert ids == [["ep1-arrival", "ep1-r1-ex1-b2-seen"], ["ep1-r1-notice-1", "ep1-r1-outcome"], ["ep1-r2-came"]]
    assert plan[0][0]["night_changes"] and not plan[1][0]["night_changes"]


# ---- telling, with stand-ins -----------------------------------------------------------

def lived(rid, episode, words):
    turns = [turn("opening", "opening", {"my_opening": f"{words} opening {episode}.", "where_i_go": "x", "parting_gesture": None}),
             turn("round-1", "round", round_reply(f"{words} deed.", [reading(1, f"{words} reading.", f"{words} feeling.")]),
                  notices=[notice(1, "Something taps.", f"episode-{episode:03d}/happening-1")]),
             {"turn_id": "round-1-outcome", "kind": "outcome", "outcome": "You tap, and it answers."},
             turn("journal", "journal", {"entry": f"{words} journal.", "what_lingers": f"{words} lingers.", "thoughts_on_others": []})]
    info = {"name": f"The {rid.capitalize()}", "opening": {"where_i_go": "x"}, "opening_resolved_place": "The Study", "starting_mood": "calm",
            "ending_place": "The Study", "ending_place_perceived": "The Study", "resident_episode_transcript": turns}
    return turns, info


WORDS = {"cat": "CATWORDS", "octopus": "OCTOWORDS"}


@pytest.fixture
def pond(tmp_path):
    """Four evenings of a cat and an octopus in one room, meeting the same happenings."""
    story, runs = tmp_path / "story", tmp_path / "runs"
    residents = {rid: {"episodes": []} for rid in WORDS}
    for n in range(1, 5):
        infos = {}
        for rid, words in WORDS.items():
            turns, infos[rid] = lived(rid, n, words)
            residents[rid]["episodes"].append({"episode": n, "details": {"resident_episode_transcript": turns, "journal": {}}})
        rec = {"episode": n, "perspective_mode": "multinatural", "time_of_day": "dusk", "sky_weather": "soft_mist", "residents": infos, "rounds": [
            {"round": 1, "places_perceived": dict.fromkeys(WORDS, "The Study"), "exchanges": [],
             "judgments": {"action_judgments": [{**ATTEMPT["action_judgments"][0], "resident": rid} for rid in WORDS]},
             "resolved": {"outcomes": [{"resident": rid, "new_place": "The Study"} for rid in WORDS]}}]}
        folder = runs / f"episode-{n:03d}-x" / "episode"
        folder.mkdir(parents=True)
        (folder / "episode.json").write_text(json.dumps(rec), encoding="utf-8")
        (folder / "dice-rolls.json").write_text('{"rolls": []}', encoding="utf-8")
    (story / "state").mkdir(parents=True)
    (story / "state/ledger.json").write_text(json.dumps({"continuity_format": "stage2-v1", "continuity": {"residents": residents}}), encoding="utf-8")
    return story, runs, tmp_path / "out"


class Fake:
    """The stand-in, with some calls answered otherwise; keeps everything that was sent."""

    def __init__(self, **answers):
        self.answers, self.sent = answers, []

    def __call__(self, call, messages, schema, temperature):
        self.sent.append((call["name"], "\n".join(m["content"] for m in messages)))
        reply = json.loads(vs.stand_in(call, messages, schema, temperature)["message"]["content"])
        change = self.answers.get(call["kind"])
        if change:
            reply = change(reply, call["material"]) if callable(change) else change
        return {"message": {"content": reply if isinstance(reply, str) else json.dumps(reply)}, "done_reason": "stop"}

    def names(self):
        return [name for name, _ in self.sent]


def go(pond, caller, through=3, **more):
    story, runs, out = pond
    return vs.tell(story, runs, out, through, config.storyteller_settings(), caller, **more)


def test_nothing_of_another_residents_reaches_any_call_but_compare(pond):
    before = {p: p.read_bytes() for folder in pond[:2] for p in folder.rglob("*") if p.is_file()}
    go(pond, Fake(record=lambda r, m: {"happenings": [{**h, "how_it_appeared": "SECRETHOW"} for h in r["happenings"]], "reader_summary": "SECRETSUMMARY"}))
    fake = Fake(compare={"comparison": "differ", "showing_passages": ["A"], "what_differs": "SECRETDIFFERS", "known_again_by": None})
    folder, done = go(pond, fake, 4)
    assert done["pov_resident"] == "octopus" and done["installment"] == 2
    compared = [text for name, text in fake.sent if name.startswith("compare")]
    others = "\n".join(text for name, text in fake.sent if not name.startswith(("compare", "continuity")))
    assert compared and all("CATWORDS" in text and "OCTOWORDS" in text for text in compared)
    # How the last stories opened is shown, by one sentence each, so this one can open another way.
    assert "CATWORDS opening 1." in others
    assert "OCTOWORDS" in others and "CATWORDS" not in others.replace("CATWORDS opening 1.", "")
    everything = "\n".join(text for _, text in fake.sent)
    assert not any(secret in everything for secret in ("SECRETHOW", "SECRETSUMMARY", "SECRETDIFFERS", "SECRET-SOURCE"))
    assert "SECRETDIFFERS" in (folder / "reading.md").read_text(encoding="utf-8")
    assert not [name for name, text in fake.sent if "SECRET-NAME" in text]   # Diviner names are not title seeds
    assert before == {p: p.read_bytes() for folder in pond[:2] for p in folder.rglob("*") if p.is_file()}


def test_a_moment_readers_have_met_is_known_again_by_one_thing_anyone_could_see(pond):
    go(pond, Fake())
    fake = Fake(choose=lambda r, m: {**r, "moments": [{**x, "keep": "yes"} for x in r["moments"]]})
    go(pond, fake, 4)
    offered = [text for name, text in fake.sent if name.startswith("compare") and "What anyone there could have noticed" in text]
    assert offered
    assert any("will know it again by this" in text for name, text in fake.sent if name.startswith("weave"))


def test_two_paragraphs_are_not_verse():
    part = lambda text, how=None: {"text": text, "opens_with": how}
    assert vs._page([part("One.\n\nTwo."), part("Three.", "runs_on")]) == "One.\n\nTwo. Three."
    assert vs._page([part("one\ntwo"), part("three", "runs_on")]) == "one\ntwo\nthree"


def test_a_tellers_own_words_tell_its_move_and_the_narrators_note_of_it_stays_out():
    move = {"label": "scene_slot_moved", "who": "the Cat", "text": "a leap", "how": "a leap", "from_where": "the sill", "to_where": "the desk", "beside": "", "told_by": ["did"]}
    line = lambda id_, round_, **more: {"id": id_, "episode": 1, "round": round_, "place": "The Study", "text": id_, "by": "self", "kind": "action", "answers": None, "facts": [move] if round_ == 1 else [], **more}
    items = [line("did", 1), line("felt", 1, kind="reading"), line("next", 2)]
    facts = lambda placed: [f for s in vs.open_slots(items, placed) for f in s["facts"]]
    assert not facts(["did", "next"]) and facts(["felt", "next"]) == [move]


def test_a_move_an_earlier_scene_told_is_not_told_over_as_the_next_one_opens():
    move = {"label": "scene_slot_moved", "who": "the Cat", "text": "a leap", "how": "a leap", "from_where": "the sill", "to_where": "the desk", "beside": "", "told_by": ["did"], "mine": True}
    line = lambda id_, round_, **more: {"id": id_, "episode": 1, "round": round_, "place": "The Study", "text": id_, "by": "self", "kind": "action", "answers": None, "facts": [move] if round_ == 1 else [], **more}
    items = [line("did", 1), line("next", 2)]
    assert vs.plan_slots(items, [{"placed": ["did"], "folded": []}, {"placed": ["next"], "folded": []}], ())[1] == []


def test_a_mover_is_known_by_name_or_id_and_starts_from_where_it_last_stood():
    rec = record()
    move = {"who_or_what": "the Cat", "place": "The Dock", "from_where": "the post", "to_where": "the planks", "how": "a hop", "now_beside": None}
    rec["rounds"][0]["resolved"]["movements"] = [move]
    rec["rounds"][1]["resolved"]["movements"] = [{**move, "who_or_what": "cat", "from_where": "a windowsill nobody was on", "to_where": "the rope"}]
    line = told(record=rec)
    facts = [f for x in line["items"] for f in x.get("facts", []) if f["label"] == "scene_slot_moved"]
    assert facts and all(f["mine"] and f["told_by"] for f in facts)
    assert {f["from_where"] for f in facts if f["to_where"] == "the rope"} == {"the planks"}
    assert item(line, "ep1-r2-do")["stands"]["cat"] == "the planks"


def test_what_a_creature_meets_on_arriving_comes_after_it_arrives():
    box = {"key": "meets", "kind": "reading", "text": "My arm finds a jar.", "on_page": True}
    order = lambda place: [x["id"] for x in vs.timeline(_opened_with({**box, "place": place}), strict=False)["items"]][:3]
    assert order("after_action") == ["ep1-open", "ep1-arrival", "ep1-open-own-1"]
    assert order("before_action") == ["ep1-open-own-1", "ep1-open", "ep1-arrival"]


def _opened_with(box):
    n = night()
    turn = next(t for t in n["transcript"] if t["kind"] == "opening")
    turn["response"] = {**turn["response"], "own_boxes": [box]}
    return n


def test_a_place_and_a_housemate_are_new_to_readers_once():
    line = told()
    here = [x["id"] for x in line["items"] if x["round"] == 1 and x["by"] == "self"], [x["id"] for x in line["items"] if x["round"] == 2 and x["by"] == "self"]
    scenes = [{"tense": "present", "shape": "full_scene", "folded": [], "placed": list(p)} for p in here]
    seen = []

    class Asked:
        def must(self, name, kind, teller, material):
            seen.append(material)
            return {p["slot"]: "Woven." for p in material["parts"] if "slot" in p}

    vs._weave(Asked(), vs.Teller("cat", "The Cat", "multinatural", Path("."), Path(".")), scenes, vs.plan_slots(line["items"], scenes, ()), line["items"], {1: line}, {}, False, met_before={})
    told_new = [r["who"] for m in seen for r in m["readers"]]
    assert told_new and len(told_new) == len(set(told_new))


def test_what_readers_know_a_moment_by_sits_in_its_own_place():
    items = [{"id": i, "episode": 1, "round": 1, "place": "The Study", "text": i, "by": "narrator" if i == "leap" else "self", "kind": "gesture"} for i in ("a", "leap", "b")]
    scenes, plan = [{"placed": ["a", "b"], "folded": []}], [[]]
    vs.know_again(items, scenes, plan, ["leap"])
    slot, = plan[0]
    assert slot["slot"] == "after_Q1" and slot["facts"][0]["text"] == "leap" and not vs.may_stay_empty(slot)


def test_a_story_is_saved_with_every_call_and_can_be_redone(pond):
    folder, done = go(pond, Fake())
    names = {p.name for p in folder.iterdir()}
    assert {"01-choose-input.txt", "01-choose-schema.json", "01-choose-reply.json", "02-arrange-night-1-input.txt",
            "reading.md", "story.md", "story.json", "run.json"} <= names
    saved = json.loads((folder / "story.json").read_text(encoding="utf-8"))
    quotes = [x for s in saved["scenes"] for x in s["segments"] if x["kind"] == "quote" and x["by"] == "self"]
    assert "CATWORDS opening 1." in [x["text"] for x in quotes]
    assert done["episodes_covered"] == [1, 2, 3] and done["places_visited"] == ["The Study"]
    reading = (folder / "reading.md").read_text(encoding="utf-8")
    assert "on the page instead: " in reading and "**[woven]**" in reading and "**Not kept.**" in reading and "CATWORDS lingers." in reading
    again, redone = go(pond, Fake())
    assert again != folder and redone["installment"] == 1 and redone["earlier_versions"] == [done["folder"]]
    with pytest.raises(ValueError, match="use another --out"):
        go(pond, Fake(), dry_run=True)
    with pytest.raises(ValueError, match="outside"):
        vs.tell(pond[0], pond[1], pond[0] / "deep", 3, config.storyteller_settings(), Fake())


def test_a_beat_is_told_once_in_the_residents_own_words():
    items = told()["items"]
    everything = [x["id"] for x in items if x["round"] == 1 and x["kind"] not in vs.NEVER_OPENS_A_SLOT and x["kind"] != "outcome"]
    scenes = [{"placed": list(everything), "folded": ["ep1-r1-outcome"]}]
    assert vs._once_each(items, scenes) == {
        "ep1-r1-notice-1": "ep1-r1-read-1", "ep1-r1-outcome": "ep1-r1-ex1-b2-do"}
    # What a companion did stays: the reaction to it does not show it.
    assert scenes[0]["folded"] == [] and "ep1-r1-ex1-b2-seen" in scenes[0]["placed"]
    # Without the answer or the last action on the page, the Narrator's lines stay.
    scenes = [{"placed": ["ep1-r1-do", "ep1-r1-ex1-b2-seen"], "folded": ["ep1-r1-outcome"]}]
    assert vs._once_each(items, scenes) == {} and scenes[0]["folded"] == ["ep1-r1-outcome"]


@pytest.mark.parametrize("change", ["rolled", "startled", "moved", "no record"])
def test_an_outcome_that_may_hold_news_is_kept(change):
    rec = record()
    first = rec["rounds"][0]
    if change == "rolled":
        first["judgments"] = ATTEMPT
    if change == "startled":
        first["resolved"]["outcomes"][0]["holding_reaction"] = {"reaction": "Fur up."}
    if change == "moved":
        first["resolved"]["outcomes"][0]["new_place"] = "The Study"
    items = vs.timeline(night(record=None if change == "no record" else rec))["items"]
    scenes = [{"placed": ["ep1-r1-ex1-b2-do"], "folded": ["ep1-r1-outcome"]}]
    assert "ep1-r1-outcome" not in vs._once_each(items, scenes)


def test_a_telling_takes_unchanged_replies_from_another(pond):
    folder, _ = go(pond, Fake())
    fake = Fake()
    again, _ = go(pond, fake, reuse=folder)
    assert fake.names() == [] and (again / "story.md").read_text(encoding="utf-8") == (folder / "story.md").read_text(encoding="utf-8")


def test_an_undecided_moment_is_kept_and_no_choice_stops_a_story(pond):
    folder, done = go(pond, Fake(choose="not json"))
    assert done and "No usable decision, so it is kept." in (folder / "reading.md").read_text(encoding="utf-8")
    assert (folder / "01-choose-retry-input.txt").exists() and not (folder / "02-choose-input.txt").exists()


@pytest.mark.parametrize("kind, answer", [("arrange", "broken"), ("weave", lambda r, m: {k: " " for k in r}), ("weave", lambda r, m: {k: "At 10:30 pm." for k in r})])
def test_a_failed_arrangement_or_weave_leaves_a_note_and_the_state_alone(pond, kind, answer):
    fake = Fake(**{kind: answer})
    folder, done = go(pond, fake)
    assert done is None and kind in (folder / "failure.md").read_text(encoding="utf-8")
    assert fake.names().count(fake.names()[-1]) == 2   # one retry, then it stops
    assert not (pond[2] / "state").exists() and not (folder / "story.md").exists()


def test_the_smaller_calls_fall_back(pond):
    fake = Fake(polish="broken", record="broken")
    folder, done = go(pond, fake)
    assert done["title"] == done["title_one"] and done["title_two"]
    assert done["record_missing"] and done["reader_summary"] is None
    polished = [name for name in fake.names() if name.startswith("polish-scene-")]
    assert polished and all(polished.count(name) == 2 for name in set(polished))
    quiet = Fake()
    go((*pond[:2], pond[2].parent / "quiet"), quiet, polish=False)
    assert not any(name.startswith("polish") for name in quiet.names())


def test_title_step_without_two_titles_stops_and_leaves_state_alone(pond):
    fake = Fake(title={"title": "One"})
    folder, done = go(pond, fake)
    assert done is None and "title" in (folder / "failure.md").read_text(encoding="utf-8")
    assert fake.names().count("title") == 2
    assert not (pond[2] / "state").exists() and not (folder / "story.md").exists()


def test_an_older_night_is_opened_in_a_call_of_its_own(pond):
    story, runs, out = pond
    go(pond, Fake(), 2, resident="cat")
    fake = Fake(choose=lambda r, m: {**r, "open_older_nights": [] if m["opened"] else [1]})
    folder, done = vs.tell(story, runs, out, 3, config.storyteller_settings(), fake, resident="cat")
    assert done["episodes_covered"] == [3] and done["lookup_episodes_used"] == [1]
    first, second = (text for name, text in fake.sent if name.startswith("choose"))
    assert "CATWORDS opening 1." not in first and "**Night 2:**" in first
    assert "CATWORDS opening 1." in second and "CATWORDS opening 3." not in second


# ---- single calls -----------------------------------------------------------------------

def arranged(*scenes):
    material = {"most_scenes": 5, "moments": [{"moment": 1, "episode": 1, "part": "round 1", "place": "x", "met": None, "differs_in": [], "items": [
        {"id": i, "text": i, "by": by, "tense": tense, "placeable": ok, "label": "x"} for i, by, tense, ok in (
            ("a", "self", "present", True), ("try", "self", "present", False), ("n", "narrator", "present", True), ("out", "narrator", "present", False), ("j", "self", "past", True))]}]}
    reply = {"scenes": [{"tense": t, "shape": "full_scene", "placed_ids": p, "fold_in_ids": f} for t, p, f in scenes]}
    return vs._shape_arrange(material), vs._check_arrange(reply, material)


def test_arranging_offers_only_what_may_be_used_and_checks_the_rest():
    shape, issues = arranged(("present", ["a", "n"], ["out"]), ("past", ["j"], []))
    fields = shape["properties"]["scenes"]["items"]["properties"]
    assert fields["placed_ids"]["items"]["enum"] == ["a", "n", "j"] and fields["fold_in_ids"]["items"]["enum"] == ["n", "out"]
    assert issues == []
    assert len(arranged(("present", ["a", "j"], []))[1]) == 1
    assert arranged(("present", ["n", "a"], []))[1] == [] == arranged(("present", ["n"], ["n"]))[1]   # code puts order and doubles right
    assert "Scene 1 holds no passage and no Narrator line." in arranged(("present", [], []))[1]


def test_a_kept_moment_that_reaches_no_scene_is_asked_for_again():
    item = lambda i: {"id": i, "text": i, "by": "self", "tense": "present", "placeable": True, "label": "x"}
    material = {"moments": [{"moment": n, "part": part, "items": items} for n, part, items in (
        (1, "round 1", [item("a")]), (2, "round 2", [item("b")]), (3, "round 3", []), (4, "the journal", [item("j")]))]}
    reply = {"scenes": [{"tense": "present", "shape": "full_scene", "placed_ids": ["a"], "fold_in_ids": []}]}
    assert vs._check_arrange(reply, material) == [
        "Moment 2 was kept, but none of its passages or lines are in a scene.",
        "Moment 4 was kept, but none of its passages or lines are in a scene.",
    ]


def test_a_line_that_cannot_be_mended_leaves_the_page_for_its_slot():
    items = told()["items"]
    by_id = {x["id"]: x for x in items}
    by_id["ep1-r1-ex1-b2-seen"]["mentions_storyteller"] = True

    class Asked:
        def ask(self, name, kind, teller, material):
            self.material = material
            return {"replies": [{"lines": [{"line": 1, "what_happens": "", "retell": "no", "told": None}, {"line": 2, "what_happens": "", "retell": "yes", "told": ""}]}], "issues": ["x"]}

    asked, scenes = Asked(), [{"placed": ["ep1-r1-do", "ep1-r1-notice-1", "ep1-r1-ex1-b2-seen", "ep1-r1-ex1-b2-do"], "folded": []}]
    lines = vs._fit_lines(asked, vs.Teller("cat", "The Cat", "", Path("."), Path(".")), scenes, by_id, {"inkblob": "The Inkblob", "octopus": "The Octopus"}, "")
    assert [x["result"] for x in lines] == ["left as it was", "left the page: no usable mend"]
    assert scenes == [{"placed": ["ep1-r1-do", "ep1-r1-notice-1", "ep1-r1-ex1-b2-do"], "folded": ["ep1-r1-ex1-b2-seen"]}]
    assert asked.material["lines"][1]["companions"] == ["the Inkblob"] and asked.material["lines"][0]["previous"] == "I tap the plank."
    text = vs._show_fit_lines(vs._labels("The Cat"), {"lines": [{**x, "marked": m} for x, m in zip(asked.material["lines"], ("unknown", True))]})
    assert text.count("**[Names the Cat]**") == 1


def test_only_mends_that_land_are_kept():
    material = {"most_changed": 0.2, "scenes": [{"tense": "present", "segments": [
        {"id": "s1-lead_in", "by": "weave", "text": "Old."}, {"id": "q", "by": "self", "text": "It hums and it hums, a long low sound in the boards under the window."},
        {"id": "last", "by": "weave", "text": "The evening ends."}]}]}
    edit = lambda find, new: {"passage_id": "q", "find": find, "replace": new, "why": "x"}   # noqa: E731
    reply = {"needs_mending": "yes", "weave_revisions": [{"segment_id": "s1-lead_in", "issue": "echo", "revised_text": "New."}],
             "quote_edits": [edit("It hums", "They hum"), edit("hums", "hum"), edit("nowhere", "x"), edit("a long low sound in the boards", "quiet")]}
    done, issues = vs.polished(reply, material)
    assert done["s1-lead_in"]["text"] == "New." and done["q"]["text"].startswith("They hum and it hum,")
    assert len(issues) == 2   # one phrase is not there, and the last edit is too much
    assert vs.polished({**reply, "needs_mending": "no"}, material) == ({}, [])


def test_the_new_sky_stands_between_the_nights_in_a_slot():
    nights = {n: {**told(episode=n), "sky": {"time_of_day": "dusk", "sky_weather": "soft_mist", "venus_visible": True}} for n in (1, 2)}
    items = [x for n in nights.values() for x in n["items"]]
    slot = vs.open_slots(items, ["ep1-r2-body", "ep2-r1-do"])[1]
    parts = vs._stretches(slot, nights, {x["id"]: i for i, x in enumerate(items)}, 2)
    assert [bool(p["sky"]) for p in parts] == [False, True] and [x["text"] for x in parts[0]["material"]] == ["You slip through the door."]
    phase, line = parts[1]["sky"]
    assert phase == "Dusk" and "mist" in line
    assert "mist" not in vs.sky_lines({**nights[1], "resident": "anglerfish"})[1]


def test_probe_sends_the_same_input_unless_wording_is_changed(pond, tmp_path):
    folder, _ = go(pond, Fake())
    fake = Fake()
    out = vs.probe(folder, "weave:1", 2, tmp_path / "same", fake)
    assert (out / "input.txt").read_text(encoding="utf-8") == next(folder.glob("*-weave-scene-1-input.txt")).read_text(encoding="utf-8")
    vs.probe(folder, "weave:1", 3, tmp_path / "same", fake)
    assert len(fake.sent) == 3 and (out / "sample-3.json").exists()   # the first two were already there
    prompt, labels = tmp_path / "p.md", tmp_path / "l.toml"
    prompt.write_text("Hum as {name}.", encoding="utf-8")
    labels.write_text('[storyteller]\nweave_user_intro = "Fill, {name}:"\n', encoding="utf-8")
    changed = vs.probe(folder, "weave:1", 1, tmp_path / "new", fake, prompt=prompt, labels=labels)
    text = (changed / "input.txt").read_text(encoding="utf-8")
    assert "Hum as the Cat." in text and "Fill, the Cat:" in text and "CATWORDS deed." in text and "Step inside" not in text
    with pytest.raises(ValueError, match="another --out"):
        vs.probe(folder, "weave:1", 1, tmp_path / "same", fake, prompt=prompt)
    with pytest.raises(ValueError, match="matches"):
        vs.probe(folder, "weave", 1, tmp_path / "many", fake)


def test_prompts_can_come_from_another_folder_with_the_rest_from_prompts(pond, tmp_path):
    folder = tmp_path / "wording"
    folder.mkdir()
    with pytest.raises(ValueError, match="No storyteller"):
        go(pond, Fake(), prompts=folder)
    (folder / "storyteller-choose.md").write_text("Choose for {name}.", encoding="utf-8")
    fake = Fake()
    out, _ = go(pond, fake, prompts=folder)
    sent = dict(fake.sent)
    assert sent["choose"].startswith("Choose for the Cat.") and "arranges the kept moments" in sent["arrange-night-1"]
    assert json.loads((out / "run.json").read_text(encoding="utf-8"))["prompts"] == str(folder)
    blocks = json.loads((out / "01-choose-material.json").read_text(encoding="utf-8"))["blocks"]
    assert blocks[0]["from"] == str(folder) and blocks[1]["from"] == "prompts/"


def woven_inputs(items, nights, scenes):
    """The scenes' material, as `_weave` hands it to the model."""
    seen = []

    class Asked:
        def must(self, name, kind, teller, material):
            seen.append(material)
            return {p["slot"]: "Woven." for p in material["parts"] if "slot" in p}

    scenes = [{"tense": "present", "shape": "full_scene", "folded": [], **s} for s in scenes]
    teller = vs.Teller("cat", "The Cat", "multinatural", Path("."), Path("."))
    out = vs._weave(Asked(), teller, scenes, vs.plan_slots(items, scenes, ()), items, nights, {}, False)
    return seen, out


def test_a_room_event_is_offered_to_choose_but_reaches_no_slot():
    rec = record()
    rec["rounds"][0]["resolved"]["room_events"] = [{"place": "The Dock", "event": "A plank floats off."}]
    line = told(record=rec)
    found = vs.open_slots(line["items"], ["ep1-r1-ex1-b2-do"])
    assert [x["id"] for x in found[-1]["items"]] == ["ep1-r1-outcome"] and [x["kind"] for x in found[-1]["around"]] == ["witnessed"]
    choose = vs._choose_material(vs.moments([line]), {1: line}, {}, [], False)
    assert "A plank floats off." in vs._show_choose(vs._labels("The Cat"), choose)


def test_a_failed_attempt_stands_directly_before_how_it_turned_out():
    line = told()
    items = [{**x, "went_another_way": True} if x["id"] == "ep1-r1-do" else x for x in line["items"]]
    placed = ["ep1-r1-read-1", "ep1-r1-ex1-b2-do"]
    # The outcome reaches the slot by itself, or folded in.
    for folded in ([], ["ep1-r1-outcome"]):
        seen, _ = woven_inputs(items, {1: line}, [{"placed": placed, "folded": folded}])
        text = vs._show_scene("weave_user_intro")(vs._labels("The Cat"), seen[0])
        assert "did not come out this way):** I tap the plank.\n- **What truly met the Cat (" in text and "own body):** You tap, and the plank answers." in text
        assert text.count("I tap the plank.") == 1
    alone, _ = woven_inputs(items, {1: line}, [{"placed": [], "folded": ["ep1-r1-outcome"]}])
    assert [x["text"] for x in alone[0]["parts"][0]["stretches"][0]["material"]] == ["I tap the plank.", "You tap, and the plank answers."]
    landed = woven_inputs(line["items"], {1: line}, [{"placed": placed}])[0]
    assert "did not come out this way" not in vs._show_scene("weave_user_intro")(vs._labels("The Cat"), landed[0])


def test_a_slot_with_nothing_under_it_does_not_open():
    line = told()   # its sky was not saved
    seen, pages = woven_inputs(line["items"], {1: line}, [{"tense": "past", "placed": ["ep1-j-p1", "ep1-j-p2"]}])
    assert seen == [] and [x["kind"] for x in pages[0]["segments"]] == ["quote", "quote"]
    night_1 = {**line, "sky": {"time_of_day": "dusk", "sky_weather": "soft_mist", "venus_visible": True}}
    seen, _ = woven_inputs(line["items"], {1: night_1}, [{"tense": "past", "placed": ["ep1-j-p1", "ep1-j-p2"]}])
    assert [p["slot"] for p in seen[0]["parts"] if "slot" in p] == ["lead_in"]   # a new sky is something


def test_the_sky_is_given_only_when_the_residents_own_opening_is_not_on_the_page():
    line = told()
    night = {1: {**line, "sky": {"time_of_day": "dusk", "sky_weather": "soft_mist", "venus_visible": True}}}
    skies = lambda seen: [bool(m["sky"]) or any(s["sky"] for p in m["parts"] if "slot" in p for s in p["stretches"]) for m in seen]
    later = {"placed": ["ep1-r1-read-1", "ep1-r1-do"]}
    seen, _ = woven_inputs(line["items"], night, [{"placed": ["ep1-open"]}, later])
    assert seen and not any(skies(seen))   # said once, in their words, for every scene of that night
    seen, _ = woven_inputs(line["items"], night, [later])
    assert skies(seen) == [True]


def test_an_impression_says_whom_it_is_about_or_is_not_placed():
    line = told()
    impression = item(line, "ep1-j-other-octopus")
    assert impression["about"] == "The Octopus" and vs._placeable(impression)
    t, about = vs._labels("The Cat"), "the Cat's own words about the Octopus"
    assert "the Cat's impression of the Octopus" in vs._show_choose(t, vs._choose_material(vs.moments([line]), {1: line}, {}, [], False))
    night_1 = {**line, "sky": {"time_of_day": "dusk", "sky_weather": "soft_mist", "venus_visible": True}}
    seen, pages = woven_inputs(line["items"], {1: night_1}, [{"tense": "past", "placed": ["ep1-j-other-octopus"]}])
    assert f"**Q1** ({about} — kept untouched):\n> Kind." in vs._show_scene("weave_user_intro")(t, seen[0])

    class Asked:
        def ask(self, name, kind, teller, material):
            self.text = vs.CALLS[kind].show(t, material)
            return {"replies": [{"scenes": []}] if kind == "arrange" else [], "issues": []}

        def must(self, name, kind, teller, material):
            self.ask(name, kind, teller, material)
            return {"scenes": []}

    asked = Asked()
    vs._polish(asked, None, pages, 0.2, "")
    assert f"**{about} (`ep1-j-other-octopus`):**" in asked.text
    vs._arrange(asked, None, vs.moments([line]), {}, 5, "")
    assert "`ep1-j-other-octopus` (the Cat's impression of the Octopus, looking back): Kind." in asked.text
    turns = transcript()
    turns[-1]["response"]["thoughts_on_others"] = [{"impression": "Kind."}]
    nameless = told(transcript=turns)
    assert not vs._placeable(item(nameless, "ep1-j-other-unnamed"))
    vs._arrange(asked, None, vs.moments([nameless]), {}, 5, "")
    assert "Kind." not in asked.text and "Second." in asked.text


def test_an_arrival_opens_a_slot_between_setting_out_and_being_there():
    found = vs.open_slots(told()["items"], ["ep1-open", "ep1-r1-read-1", "ep1-r1-do"])
    assert [(s["slot"], [x["id"] for x in s["items"]]) for s in found][0] == ("after_Q1", ["ep1-arrival"])


@pytest.mark.parametrize("phase", ["sunset", "dusk", "late_evening", "deep_night", "predawn", "dawn"])
def test_the_new_sky_line_carries_the_hour_and_claims_no_other(phase):
    night_1 = {**told(), "sky": {"time_of_day": phase, "sky_weather": "soft_mist", "venus_visible": True}}
    named, line = vs.sky_lines(night_1)
    text = vs._labels("The Cat")("scene_slot_new_dusk", phase=named, sky_line=line)
    assert text == f"**A new stretch of dark or half-light opens here ({named} — background only; bring in only what reaches the Cat right where they are):** {line}"


@pytest.mark.parametrize("rid, block", [("cat", "places_for_resident"), ("anglerfish", "places_for_anglerfish")])
def test_a_scene_shows_only_its_own_places_and_no_empty_map(rid, block):
    _, characters = vctx.load_characters(config.story_paths()["worldbuilding"])
    said = lambda text: [{"kind": "x", "description": text}]   # noqa: E731
    characters[rid]["world"]["known_places"] = [
        {"id": "1", "place": "the long planks", "knowledge": said("They creak."), "spatial_relationships": [], "source": "seed"},
        {"id": "2", "place": "the warm room", "knowledge": said("It glows."), "spatial_relationships": [], "source": "seed"},
        {"id": "3", "place": "The Porch", "knowledge": [], "spatial_relationships": [], "source": "seed"},
        {"id": "4", "place": "past the reeds.", "knowledge": [], "spatial_relationships": [], "source": "wandered", "canonical_place": "The Grotto", "newly_wandered": True}]

    def shown(kind, *places):
        prompt = vctx.assemble_context(f"storyteller.{kind}", resident_id=rid, perspective_mode="multinatural", characters_override=characters, scene_places=list(places))
        return next((b.text for b in prompt.blocks if b.block_id == block), None)

    for kind in ("weave", "coda"):
        text = shown(kind, "the long planks")
        assert "### the long planks\n- They creak." in text and "glows" not in text and "Porch" not in text
        assert shown(kind, "The Porch") is None and shown(kind) is None
        text = shown(kind, "the unnamed stretch you wandered into (past the reeds)")
        assert "past the reeds" in text and "Grotto" not in text


# ---- what each storyteller context may see -----------------------------------------------

@pytest.mark.parametrize("resident, sees, never", [
    ("cat", {"seed_lakeside_environment", "places_for_resident"}, {"places_for_anglerfish", "seed_sky_deep_conversation"}),
    ("octopus", {"seed_lakeside_environment", "places_for_resident"}, {"places_for_anglerfish", "seed_sky_deep_conversation"}),
    ("anglerfish", {"places_for_anglerfish", "seed_sky_deep_conversation"}, {"seed_lakeside_environment", "places_for_resident"})])
@pytest.mark.parametrize("kind", ["weave", "coda"])
def test_a_storyteller_sees_what_its_resident_sees(resident, sees, never, kind):
    prompt = vctx.assemble_context(f"storyteller.{kind}", resident_id=resident, perspective_mode="multinatural")
    own = vctx.assemble_context("resident.system", resident_id=resident, perspective_mode="multinatural")
    assert set(prompt.effective_audience) - {"storyteller"} == set(own.effective_audience) - {"resident"}
    ids = {b.block_id for b in prompt.blocks}
    assert sees <= ids and not never & ids and "storyteller_mode_situated_knowledge" not in ids
    assert "{" not in prompt.blocks[0].text


def test_a_storyteller_needs_a_resident_and_a_wrong_block_is_refused():
    with pytest.raises(ValueError):
        vctx.assemble_context("storyteller.choose")
    context_map = copy.deepcopy(vctx.load_context_map())
    context_map["contexts"]["storyteller.weave"]["blocks"].append({"id": "seed_sky_deep_conversation"})
    with pytest.raises(vctx.VisibilityError):
        vctx.assemble_context("storyteller.weave", resident_id="cat", context_map=context_map)


def test_saved_movement_activity_and_wondering_reach_the_storyteller():
    rec = record()
    rec['residents']['other'] = {'name': 'A companion', 'opening_resolved_place': 'The Dock'}
    rec['rounds'][1]['resolved']['outcomes'][0]['visible_activity'] = 'A body rests by the door.'
    rec['rounds'][1]['resolved']['outcomes'].append({'resident': 'other', 'new_place': 'The Study', 'visible_activity': 'A companion waits by the door.'})
    rec['rounds'][1]['resident_happening_views'] = [{'resident': 'cat', 'what_remains_open': 'Where does it go?'}]
    turns = transcript()
    turns[4]['response']['move_to'] = 'The Study'
    line = told(record=rec, transcript=turns)
    facts = item(line, 'ep1-r2-do')['facts']
    assert {f.get('text') for f in facts} >= {'A body rests by the door.', 'A companion waits by the door.'}
    assert any(f.get('intent') == 'The Study' and f.get('from_place') == 'The Dock' and f.get('to_place') == 'The Study' for f in facts)
    assert any(f.get('who') == 'A companion' and f.get('from_place') == 'The Dock' and f.get('to_place') == 'The Study' for f in facts)
    material = vs._choose_material(vs.moments([line]), {1: line}, {}, [], False)
    prompt = vs._show_choose(vs._labels('The Cat'), material)
    assert 'Where does it go?' in prompt and 'A companion waits by the door.' in prompt
    slots = vs.open_slots(line['items'], ['ep1-r2-body', 'ep1-r2-outcome'])
    transition = next(s for s in slots if s['slot'] == 'after_Q1')
    stretches = vs._stretches(transition, {1: line}, {x['id']: i for i, x in enumerate(line['items'])}, None)
    assert any(f.get('intent') == 'The Study' for s in stretches for f in s['material'])
    turns[1]['response']['move_to'] = 'A place not reached'
    stationary = told(record=rec, transcript=turns)
    assert any(f.get('intent') == 'A place not reached' and not f.get('moved') for f in item(stationary, 'ep1-r1-do')['facts'])


def test_scheduler_reads_each_sheet_threshold(pond):
    story, _, _ = pond
    characters = story.parent / 'worldbuilding' / 'characters'
    characters.mkdir(parents=True, exist_ok=True)
    (characters / 'octopus.toml').write_text('[storytelling]\nnights_needed = 2\n')
    (characters / 'cat.toml').write_text('[storytelling]\nnights_needed = 5\n')
    settings = {**SETTINGS, 'min_untold': 5, 'core_residents': []}
    state = {'last_pov_episode': {}, 'core_turn_order': [], 'installments': []}
    assert vs._whose_turn(story, 3, state, settings, None)['pov_resident'] == 'octopus'


def test_a_shift_within_the_room_may_open_a_line_between_rounds():
    moved = {"label": "scene_slot_moved", "who": "a brass thimble", "from_where": "the post", "to_where": "the planks", "how": "rolled off", "beside": "", "text": "rolled off"}

    def passage(n, **more):
        return {"id": f"p{n}", "by": "self", "kind": "action", "text": f"Beat {n}.", "tense": "present", "answers": None, "episode": 1, "round": n,
                "place": "The Dock", "facts": [], **more}
    still = vs.open_slots([passage(1), passage(2)], ["p1", "p2"])
    slots = vs.open_slots([passage(1, facts=[moved]), passage(2)], ["p1", "p2"])
    assert not [s for s in still if s["slot"] == "after_Q1"]
    opened = next(s for s in slots if s["slot"] == "after_Q1")
    assert not opened["items"] and opened["shifts"] == [moved] and vs.may_stay_empty(opened)
    # A second passage from the same round, or a new place, is not this case.
    assert not [s for s in vs.open_slots([passage(1, facts=[moved]), passage(2, round=1)], ["p1", "p2"]) if s["slot"] == "after_Q1"]


def test_somebody_readers_have_never_met_comes_into_view_first():
    def item(n, **more):
        return {"id": f"ep1-r1-{n}", "episode": 1, "round": 1, "by": "self", "kind": "reading", "nearby": ["bo"], **more}
    items = [{**item(0), "id": "ep1-open", "kind": "opening"}, item(1), item(2, who="bo")]
    scenes, looks = [{"placed": [x["id"] for x in items]}], {"bo": ("The Bo", "a round grey thing")}
    plan = [[]]
    vs.introduce(items, scenes, plan, looks, {})
    assert [(s["slot"], s["introduces"], s["facts"][0]["text"]) for s in plan[0]] == [("after_Q1", ["bo"], "a round grey thing")]
    assert not vs.may_stay_empty(plan[0][0])
    told = [{"episode": 1, "pov_resident": "ada", "companions_seen": ["bo"], "places_visited": ["The Pond"]}]
    met = vs.readers_have_met(told, "ada", 2)
    assert vs.how_known(met, "bo") is None and vs.how_known(vs.readers_have_met(told, "cy", 2), "bo") == "new_here"
    assert vs.how_known(vs.readers_have_met(told, "ada", 6), "The Pond") == "a_while" and vs.how_known(met, "dee") == "new"
    plan = [[]]
    vs.introduce(items, scenes, plan, looks, met)
    assert plan == [[]]


def test_paragraphs_join_passages_and_change_no_words():
    texts = ["A bell.", "It rings on.", "Is it for me?", "The signal.", "Reeds nod.", "Hush."]
    scene = {"segments": [{"text": t, **({"must_keep": True} if t == "The signal." else {})} for t in texts]}

    class Asked:
        turns = ["runs_on", "runs_on", "runs_on", "runs_on", "lands_alone"]

        def ask(self, name, kind, teller, material):
            assert material["passages"] == texts and material["lean"] == "Short."
            return {"issues": self.issues, "replies": [{"joins": [{"passage": n, "opens_with": t} for n, t in enumerate(self.turns, 2)]}]}

    class Teller:
        character = {"storytelling": {"paragraphs": "Short."}}
    Asked.issues = []
    vs._paragraphs(Asked(), Teller(), [scene], "")
    assert vs._page(scene["segments"]) == "A bell. It rings on. Is it for me?\n\nThe signal.\n\nReeds nod.\n\nHush."
    Asked.issues = ["broken"]
    vs._paragraphs(Asked(), Teller(), [scene], "")
    assert vs._page(scene["segments"]) == "A bell. It rings on. Is it for me?\n\nThe signal.\n\nReeds nod.\n\nHush."
    verse = [{"text": "a rim\na lift"}, {"text": "a settling", "opens_with": "runs_on"}]
    assert vs._page(verse) == "a rim\na lift\na settling"


def test_a_passage_label_never_reaches_the_page():
    clean = lambda text: vs.PASSAGE_LABEL.sub("", text).strip()
    assert clean("I wait for the speck. Q3 ") == "I wait for the speck." and clean("**Q4** The rain starts.") == "The rain starts."
    assert clean("I wait. **Q3**:") == "I wait."
    parts = {"parts": [{"slot": "after_Q2"}]}
    assert vs._check_scene({"after_Q2": "I wait. Q3"}, parts) == []
    assert "label" in vs._check_scene({"after_Q2": "I wait, as in Q3, for rain."}, parts)[0] and "empty" in vs._check_scene({"after_Q2": "Q3"}, parts)[0]


def test_what_one_part_is_at_reads_as_a_sentence():
    say = vs._with_its_part
    assert say("the left middle arm", "curled loosely near my mantle") == "The left middle arm is curled loosely near my mantle."
    assert say("the left tip", "still on the brass.") == "The left tip, still on the brass."
    assert say("the left tip", "The left tip rests.") == "The left tip rests." and say("the left tip", "I rest it.") == "I rest it."
    assert say("the left tip", "my arm has the lid off.") == "My arm has the lid off."


def test_a_wondering_stays_with_what_raised_it_unless_the_arranger_lets_it_go():
    items = [{"id": i, "kind": k, "episode": 1, "round": r, "text": i} for i, k, r in
             (("saw", "reading", 1), ("guess", "wondering", 1), ("heard", "reading", 2), ("idle", "wondering", 2))]
    scenes = [{"placed": ["saw", "heard"], "folded": [], "let_go": {"idle": "nothing takes it up"}}]
    assert vs._keep_wondering(items, scenes) == {"idle": "nothing takes it up"}
    assert scenes == [{"placed": ["saw", "guess", "heard"], "folded": []}]
    shown = {"most_scenes": 1, "moments": [{"moment": 1, "items": [{"id": x["id"], "text": x["id"], "by": "self", "tense": "present", "placeable": True,
                                                                  "kind": x["kind"]} for x in items]}]}
    scene = {"tense": "present", "shape": "full_scene", "placed_ids": ["saw", "idle"], "fold_in_ids": []}
    assert list(vs._shape_arrange(shown)["properties"]) == ["wonderings_let_go", "scenes"]
    assert any("let go" in x for x in vs._check_arrange({"wonderings_let_go": [{"id": "idle", "why": "w"}], "scenes": [scene]}, shown))


def test_long_paragraph_gets_another_look_without_forced_breaks():
    parts = [{"text": "word " * 100, "passage_id": "ep1-r1-a"},
             {"text": "word " * 100, "passage_id": "ep1-r2-b", "opens_with": "runs_on"}]

    class Asked:
        def __init__(self, turn, failed=False):
            self.turn, self.failed = turn, failed

        def ask(self, name, kind, teller, material):
            assert kind == "paragraphs_revisit"
            assert material["passages"][1].startswith("A little later.")
            return {"issues": ["failed"] if self.failed else [],
                    "replies": [{"joins": [{"passage": 2, "opens_with": self.turn}]}]}

    vs._breathe(Asked("runs_on"), None, parts, 1, "")
    assert parts[1]["opens_with"] == "runs_on"
    vs._breathe(Asked("attention_moves", failed=True), None, parts, 1, "")
    assert parts[1]["opens_with"] == "runs_on"
    vs._breathe(Asked("attention_moves"), None, parts, 1, "")
    assert parts[1]["opens_with"] == "attention_moves"


# ---- what the first pages of 2026-12-24 got wrong -----------------------------------------

def test_a_slip_in_the_order_is_put_right_and_costs_no_story():
    m = {"moments": [{"items": [{"id": i} for i in "abcdef"]}]}
    got = vs._in_order({"scenes": [{"placed_ids": ["a", "c", "a"], "fold_in_ids": ["b"]}, {"placed_ids": ["b", "e", "d"], "fold_in_ids": ["f", "a"]}]}, m)
    assert [s["placed_ids"] for s in got["scenes"]] == [["a", "b", "c"], ["d", "e"]] and [s["fold_in_ids"] for s in got["scenes"]] == [[], ["f"]]


def test_most_wonderings_stay():
    def most(n):
        items = [{"id": f"w{i}", "text": "w", "by": "self", "tense": "present", "placeable": True, "kind": "wondering"} for i in range(n)]
        return vs._shape_arrange({"most_scenes": 1, "moments": [{"moment": 1, "items": items}]})["properties"]["wonderings_let_go"]["maxItems"]
    assert [most(n) for n in (1, 5, 6)] == [1, 1, 2]


def test_a_reaction_brings_what_it_answers_onto_the_page():
    items = told()["items"]
    scenes = [{"placed": ["ep1-r1-do", "ep1-r1-ex1-b2-read"], "folded": ["ep1-r1-ex1-b2-seen"]}]
    vs._keep_wondering(items, scenes)
    assert scenes[0]["placed"].index("ep1-r1-ex1-b2-seen") + 1 == scenes[0]["placed"].index("ep1-r1-ex1-b2-read") and not scenes[0]["folded"]


def told_twice_answer(own, told_again, facts=(), readers=("the Inkblob", "the Inkblob"), world=Path(".")):
    items = told()["items"]
    by_id = {x["id"]: x for x in items}
    by_id["ep1-r1-ex1-b2-read"]["text"] = own
    by_id["ep1-r1-ex1-b2-seen"]["facts"] = [{"label": f} for f in facts]

    class Asked:
        asked = []
        reading = iter(readers)

        def ask(self, name, kind, teller, material):
            self.asked = [*self.asked, material]
            if kind == "who_did_it":
                return {"replies": [{"what_tells_them": None, "who": next(self.reading)}], "issues": []}
            return {"replies": [{"things_done": [{"what": "x", "told_again": q} for q in told_again]}], "issues": []}

    calls, scenes = Asked(), [{"placed": ["ep1-r1-do", "ep1-r1-ex1-b2-seen", "ep1-r1-ex1-b2-read"], "folded": []}]
    gone = vs._told_twice(calls, vs.Teller("cat", "The Cat", "", world, Path(".")), scenes, by_id, {"inkblob": "The Inkblob"}, "")
    return [x["id"] for x in gone], scenes[0]["placed"], calls.asked


def test_a_line_leaves_the_page_when_the_next_words_tell_it_and_say_who():
    own = "The Inkblob has slid up beside me and leaned in. They want company."
    gone, placed, asked = told_twice_answer(own, ["has slid up beside me", "leaned in"])
    assert gone == ["ep1-r1-ex1-b2-seen"] and placed == ["ep1-r1-do", "ep1-r1-ex1-b2-read"]
    assert asked[0]["doer"] == "the Inkblob" and asked[0]["follows"] == own
    assert told_twice_answer(own, ["has slid up ... leaned in", "leaned in", None])[0]   # one small thing may go untold


def test_a_line_stays_while_a_reader_still_needs_it():
    own = "The Inkblob has slid up beside me and leaned in. They want company."
    assert not told_twice_answer(own, ["has slid up beside me", None])[0]   # half of it would be lost
    assert not told_twice_answer(own, ["has slid up beside me", "leaned in", None, None])[0]
    assert not told_twice_answer(own, ["it purred at me", "leaned in"])[0]   # words that aren't there don't count


@pytest.mark.parametrize("readers", [("nobody could say", "the Inkblob"), ("the Inkblob", "the Octopus"), ("the Octopus", "the Octopus")])
def test_a_line_stays_unless_a_reader_knows_both_times_who_did_it(readers):
    own, quotes = "They have slid up beside me and leaned in.", ["slid up beside me", "leaned in"]
    assert not told_twice_answer(own, quotes, readers=readers)[0]
    gone, _, asked = told_twice_answer(own, quotes)   # no name in the words, and still nobody is lost
    assert gone and len(asked) == 3
    line, reading = asked[0]["text"], asked[1]
    assert reading["follows"] == own and reading["before"] and line not in json.dumps(reading) and "the Cat" not in reading["company"]


def test_the_reader_chooses_among_creatures_and_never_the_shared_settings(tmp_path):
    (tmp_path / "characters").mkdir()
    for name in ("_shared", "cat", "inkblob", "octopus"):
        (tmp_path / "characters" / f"{name}.toml").write_text("")
    asked = told_twice_answer("They have slid up beside me and leaned in.", ["slid up beside me", "leaned in"], world=tmp_path)[2]
    assert asked[1]["company"] == ["the Inkblob", "the Octopus"]


def test_who_did_it_is_only_asked_once_the_telling_has_been_counted():
    assert len(told_twice_answer("The Inkblob has slid up beside me.", ["has slid up beside me", None])[2]) == 1


def test_a_whole_telling_lets_a_line_told_twice_go_and_shows_it_for_review(pond):
    story, runs, out = pond
    came = turn("exchange-ex1-beat-1", "exchange", {"how_i_read_it": "The Octopus has curled an arm around me.", "what_i_do": "I lean in.", "pulling_away": False})
    ledger, saved = story / "state/ledger.json", next(runs.glob("episode-001-x/episode/episode.json"))
    whole, rec = json.loads(ledger.read_text()), json.loads(saved.read_text())
    whole["continuity"]["residents"]["cat"]["episodes"][0]["details"]["resident_episode_transcript"].insert(2, came)
    rec["residents"]["cat"]["resident_episode_transcript"].insert(2, came)
    rec["rounds"][0]["exchanges"] = [{"id": "ex1", "beats": [beat(1, "octopus", "cat", "NARRATORSLINE curls an arm round the Cat.")]}]
    ledger.write_text(json.dumps(whole)); saved.write_text(json.dumps(rec))

    def place_all(reply, m):
        for scene in reply["scenes"]:
            scene["placed_ids"] = [x["id"] for mo in m["moments"] for x in mo["items"] if x["placeable"] and x["tense"] == scene["tense"]]
        return reply

    quoted = {"things_done": [{"what": "curls an arm round the Cat", "told_again": "has curled an arm around me"}]}
    fake = Fake(arrange=place_all, told_twice=quoted, who_did_it={"what_tells_them": "The Octopus", "who": "the Octopus"}, choose=lambda r, m: {**r, "moments": [{**x, "keep": "yes"} for x in r["moments"]]})
    folder, _ = go(pond, fake, resident="cat")
    assert any(name.startswith("told_twice") for name in fake.names())
    story_page, review = (folder / "story.md").read_text(), (folder / "reading.md").read_text()
    assert "The Octopus has curled an arm around me." in story_page and "NARRATORSLINE" not in story_page
    assert "NARRATORSLINE" in review and "on the page instead: The Octopus has curled an arm around me." in review


def test_a_misread_gesture_keeps_the_line_that_shows_what_was_done():
    own = "The Inkblob has slid up beside me and leaned in."
    gone, placed, asked = told_twice_answer(own, ["has slid up beside me", "leaned in"], ["scene_slot_missed"])
    assert not gone and len(placed) == 3 and not asked


def test_the_outcome_follows_what_it_did_and_not_a_small_habit():
    x = lambda i, kind, **k: {"id": i, "kind": kind, "episode": 1, "round": 1, "place": "p", "text": i, **k}
    items = [x("habit", "action", own_box=True), x("felt", "feeling"), x("do", "action"), x("read", "reading"), x("outcome", "outcome")]
    vs._place_outcomes(None, None, [{"placed": ["habit", "felt", "do"]}], items, [], "")
    assert [i["id"] for i in items] == ["habit", "felt", "do", "outcome", "read"]


def test_joining_words_leave_a_neighbours_passage_behind():
    saved = "My tail tip flicks back and forth, betraying the sudden spike in my pulse."
    assert vs.without_neighbours(f"The desk is dark.\n\n> {saved}", [saved]) == "The desk is dark."
    assert vs.without_neighbours("The desk is dark.\n\nThe lamp ticks.", [saved]) == "The desk is dark.\n\nThe lamp ticks."


def test_each_move_is_handed_to_one_gap():
    move, other = {"label": "scene_slot_movement", "who": "a"}, {"label": "scene_slot_activity", "who": "b"}
    plan = [[{"facts": [move]}, {"facts": [move, other]}], [{"facts": [other]}, {}]]
    vs._facts_once(plan)
    assert [[s["facts"] for s in slots] for slots in plan] == [[[move], [other]], [[], []]]


def test_a_mend_neither_unnames_a_creatures_feeling_nor_stutters():
    material = {"most_changed": 0.9, "scenes": [{"tense": "present", "segments": [
        {"id": "q", "by": "self", "text": "A surge of predatory focus tightens in my stomach, and the boards hum."}, {"id": "last", "by": "weave", "text": "The evening ends."}]}]}
    edit = lambda kind, find, new: {"needs_mending": "yes", "weave_revisions": [], "quote_edits": [{"passage_id": "q", "issue_kind": kind, "find": find, "replace": new, "why": "x"}]}   # noqa: E731
    for reply in (edit("named_feeling", "predatory focus", "heat"), edit("jump", "predatory focus tightens", "tightening surge pulls")):
        done, issues = vs.polished(reply, material)
        assert done == {} and len(issues) == 1
    assert vs.polished(edit("jump", "and the boards hum", "and the floor hums"), material)[0]["q"]["text"].endswith("the floor hums.")


def test_a_move_waits_for_the_round_it_happens_in():
    move = {"label": "scene_slot_movement", "who": "The Octopus", "from_place": "The Grotto", "to_place": "The Water's Surface", "moved": True}
    at = lambda place, kind="body": {"place": place, "kind": kind}
    assert vs._still_to_come(move, at("The Grotto")) and not vs._still_to_come(move, at("The Water's Surface"))
    assert not vs._still_to_come(move, at("The Grotto", "outcome"))   # the outcome is where it lands
    assert not vs._still_to_come({"label": "scene_slot_thing_missed"}, at("The Grotto"))


def test_the_jolt_comes_before_the_body_it_leaves_behind():
    turns = transcript()
    reply = next(t for t in turns if t["kind"] == "round")["response"]
    box = lambda key, text: {"key": key, "kind": "action", "place": "before_notices", "text": text, "on_page": True}
    reply["own_boxes"] = [box("first_glimpse", "A shape."), box("my_body_did", "My fur stands up.")]
    did, body = reply.pop("what_i_do"), reply.pop("meanwhile", None) or "My fur is settling."
    reply.update(meanwhile=body, what_i_do=did)
    texts = [x["text"] for x in told(transcript=turns)["items"] if x["round"] == 1]
    assert texts.index("My fur stands up.") < texts.index(body) < texts.index("A shape.") and texts.count("My fur stands up.") == 1


def test_a_bare_place_name_is_not_put_back():
    x = {"id": "a", "kind": "arrival", "by": "narrator", "place": "The Study", "text": "You settled in at The Study."}
    assert vs._put_back({}, {"item": x, "before": (0, 0, {}), "after": (2, 0, {})}, {"in_voice": "I settled in."}) is False


# ---- the fifth look, 2026-12-24 -----------------------------------------------------------

def test_a_feeling_saved_in_parts_can_be_kept_in_part():
    turns = transcript()
    turn = next(t for t in turns if t["kind"] == "round")
    turn["felt"] = {"how_it_feels_in_me": "Bright.", "how_my_body_shows_it": "My tail lifts.", "what_it_makes_me_want": "I want to go."}
    turn["response"]["why"] = "Bright. My tail lifts. I want to go."
    ids = ("ep1-r1-felt", "ep1-r1-felt-body", "ep1-r1-felt-want")
    mine = [x for x in told(transcript=turns)["items"] if x["id"] in ids]
    assert [x["text"] for x in mine] == ["Bright.", "My tail lifts.", "I want to go."] and [bool(x.get("wants")) for x in mine] == [False, False, True]
    turn["response"]["why"] = "Something held back."   # changed after it was sent: what was saved wins
    assert [x["text"] for x in told(transcript=turns)["items"] if x["id"] in ids] == ["Something held back."]


def test_a_thing_is_known_only_as_far_as_it_had_been_met():
    nights = {1: {"met_as": {1: {"experience": "A hum.", "question": "Whose?"}, 3: {"experience": "Bright yarn.", "question": "Why here?"}}}}
    at = lambda r: (vs._met_as(nights, {"episode": 1, "round": r}) or {}).get("experience")
    assert [at(r) for r in (1, 2, 3, None)] == ["A hum.", "A hum.", "Bright yarn.", None]


def test_a_step_that_never_ran_is_said_first():
    log = [{"name": "images", "issues": ["no answer"], "replies": []}, {"name": "weave", "issues": ["short"], "replies": [{}]}, {"name": "ending", "issues": [], "replies": [{}]}]
    assert vs.did_not_run(log) == [{"step": "images", "why": "no answer"}]


def test_a_body_settling_from_a_jolt_brings_the_jolt():
    x = lambda i, kind, r, **k: {"id": i, "kind": kind, "episode": 1, "round": r, "text": i, "by": "self", **k}
    items = [x("jolt", "action", 1, own_box="my_body_did"), x("settling", "body", 1), x("read", "reading", 1), x("jolt2", "action", 2, own_box="my_body_did"), x("do2", "action", 2)]
    scenes = [{"placed": ["settling", "read", "do2"], "folded": []}]
    vs._keep_wondering(items, scenes)
    assert scenes[0]["placed"] == ["jolt", "settling", "read", "do2"]


def test_every_step_that_writes_is_told_the_hour_and_no_storyteller_line_calls_it_an_evening(pond, monkeypatch):
    """June, 2026-12-25: code sets the time of day. The night's own opening is on the page here, so its sky is held back."""
    folder, _ = go(pond, fake := Fake(), resident="cat")
    writes = {k: [text for name, text in fake.sent if name.startswith(k)] for k in ("weave", "polish", "title", "record")}
    assert all(writes.values())
    assert all("**The hour:** dusk" in text for text in writes["weave"])
    assert all("the hour: dusk)" in text for text in writes["polish"])
    assert all("**The hour of these scenes:** dusk." in text for text in [*writes["title"], *writes["record"]])
    lines = {k: v for k, v in vctx.load_block_text()["storyteller"].items() if k != "hour_late_evening"}
    roles = {p.name: p.read_text(encoding="utf-8") for p in (vctx.PROMPTS / "roles").glob("storyteller-*.md")}
    assert not [k for k, v in {**lines, **roles}.items() if re.search(r"(?i)\bevenings?\b", v)]
    phases = tomllib.loads((vctx.PROMPTS.parent / "rules" / "dice.toml").read_text(encoding="utf-8"))["time_of_day"]
    assert all(f"hour_{hour}" in vctx.load_block_text()["storyteller"] for table in phases.values() for hour in table)


def test_the_hour_of_a_narrator_line_goes_with_it_and_an_unsaved_one_is_not_made_up():
    show = lambda hour: vs._show_fit_lines(vs._labels("the Cat"), {"lines": [{"line": 1, "hour": hour, "text": "A tap.", "marked": False, "companions": [], "previous": None}]})
    assert "The hour: dawn" in show(vs._hour({"time_of_day": "dawn"}))
    assert "The hour" not in show(vs._hour(None)) and vs._show_hours(vs._labels("the Cat"), {"hours": ["hour_unknown"]}) == []


def test_a_crossing_told_just_above_the_gap_is_handed_over_as_already_told():
    """The Inkblob flowed past the threshold in its own words, and the joining text took it past again straight after."""
    line = copy.deepcopy(told())
    did, came = item(line, "ep1-r1-do"), item(line, "ep1-r1-outcome")
    came["facts"] = [{"label": "scene_slot_movement", "who": "the Cat", "from_place": "The Study", "to_place": "The Porch", "intent": "-", "moved": True}]
    came["place"] = "The Porch"
    seen, _ = woven_inputs(line["items"], {1: line}, [{"placed": ["ep1-r1-read-1", "ep1-r1-do"]}])
    slot = next(p for p in seen[0]["parts"] if p.get("slot") == "after_Q2")
    labels = [(m["label"], m.get("text")) for stretch in slot["stretches"] for m in stretch["material"]]
    assert ("scene_slot_already_told", did["text"].strip()) in labels


def test_page_is_one_passage_linked_to_every_notice_and_gesture():
    data = night()
    rd = data['transcript'][1]
    rd.update(page=True, felt={'how_it_feels_in_me': 'Feeling.', 'how_my_body_shows_it': 'Body.'},
              card={'director_notes': {'writing_guidance': ['A note.']}})
    rd['notices'].append(notice(2, 'Another sound.'))
    rd['response'] = {'page': True, 'what_i_do': 'A whole private page.', 'why': 'Feeling. Body.',
                      'notices': [reading(1, 'First reading.', ''), reading(2, 'Second reading.', '')], 'move_to': None}
    ex = data['transcript'][2]
    ex.update(page=True, felt={'how_it_feels_in_me': 'Quiet.', 'how_my_body_shows_it': 'Still.'})
    ex['response'] = {'page': True, 'what_i_do': 'A meeting page.', 'how_i_read_it': 'A reading.', 'why': 'Quiet. Still.', 'pulling_away': False}
    line = vs.timeline(data, strict=True)
    page = item(line, 'ep1-r1-do')
    assert page['answers'] == ['ep1-r1-notice-1', 'ep1-r1-notice-2']
    assert not page.get('went_another_way')
    assert item(line, 'ep1-r1-ex1-b2-do')['answers'] == ['ep1-r1-ex1-b2-seen']
    assert not [x for x in line['items'] if x['id'] in ('ep1-r1-read-1', 'ep1-r1-read-2', 'ep1-r1-felt', 'ep1-r1-ex1-b2-read')]
    assert line['meant']['ep1-r1']['felt'] == ['Feeling.', 'Body.']
    assert line['meant']['ep1-r1']['notes'] == ['A note.']


def test_arrangement_and_tally_with_no_wondering_items():
    page = {'id': 'p', 'text': 'Page.', 'by': 'self', 'tense': 'present', 'placeable': True, 'kind': 'action', 'episode': 1, 'round': 1}
    material = {'most_scenes': 1, 'moments': [{'moment': 1, 'items': [page]}]}
    assert 'wonderings_let_go' not in vs._shape_arrange(material)['properties']
    answer = {'scenes': [{'tense': 'present', 'shape': 'full_scene', 'placed_ids': ['p'], 'fold_in_ids': []}]}
    assert vs._check_arrange(answer, material) == []
    scenes = [{'placed': ['p'], 'folded': []}]
    assert vs._keep_wondering([page], scenes) == {}
    tally = vs._tally([{'episode': 1, 'items': [page]}], [page], {'p'}, [])
    assert tally['wondering']['available'] == tally['wondering']['kept'] == 0


def test_page_keeps_words_from_separate_body_calls_before_it():
    data = night()
    rd = data['transcript'][1]
    rd['page'] = True
    rd['response'] = {'page': True, 'what_i_do': 'A page.', 'own_boxes': [
        {'key': 'my_body_did', 'kind': 'action', 'text': 'Body first.', 'place': 'before_notices', 'on_page': True},
        {'key': 'arm_words', 'kind': 'thread', 'text': 'An arm moves.', 'part': 'arm', 'place': 'before_action', 'on_page': True}]}
    line = vs.timeline(data, strict=True)
    ids = [x['id'] for x in line['items']]
    assert ids.index('ep1-r1-own-1') < ids.index('ep1-r1-do')
    assert item(line, 'ep1-r1-own-1')['text'] == 'An arm moves.'
    assert not [x for x in line['items'] if x['text'] == 'Body first.']   # the page was built on it, and tells it


def test_a_page_stays_whole_through_a_failed_roll_a_vision_and_a_gathering(monkeypatch):
    data = night()
    rd = data['transcript'][1]
    rd.update(page=True, input='**A small habit of yours:** Bat at something small.',
              card={'habit': 'Bat at something small.', 'habit_box': 'A question from the form.', 'vision': {'from': 'the_far_one'}, 'body': {'gathering': 'whole'}})
    rd['response'] = {'page': True, 'what_i_do': 'A page.', 'own_boxes': [
        {'key': vs.vvoice.VISION, 'kind': 'reading', 'text': 'What it showed me.', 'place': 'first', 'on_page': True, 'vision_of': 'the_far_one'}]}
    monkeypatch.setattr(vs, 'landed_as_written', lambda *a, **k: {1: False})
    line = vs.timeline(data, strict=True)
    page = item(line, 'ep1-r1-do')
    assert vs._placeable(page) and not page.get('went_another_way')
    assert page['must_keep'] and page['vision_of'] == 'the_far_one' and page['gathering'] == 'whole'
    assert not [x for x in line['items'] if x['text'] == 'What it showed me.']   # it is on the page already
    assert line['meant']['ep1-r1']['habit'] == ['Bat at something small.']


def test_a_sign_from_elsewhere_is_told_before_the_page_that_answers_it():
    data = night()
    rd = data['transcript'][1]
    rd['page'], rd['response'] = True, {'page': True, 'what_i_do': 'A page.', 'do_i_follow': 'stay'}
    data['record']['from_elsewhere'] = [{'resident': data['resident'], 'round': 1, 'came': True, 'text': 'A far bell.'}]
    line = vs.timeline(data, strict=True)
    ids = [x['id'] for x in line['items']]
    assert ids.index('ep1-r1-came') < ids.index('ep1-r1-do')
    assert 'ep1-r1-came' in item(line, 'ep1-r1-do')['answers']


@pytest.mark.parametrize("second,expected", [
    ({"outcomes": [{"outcome": 1, "belongs_after": "ending", "why": "Changed"},
                   {"outcome": 2, "belongs_after": "ending", "why": "Second"}]}, False),
    ({"outcomes": []}, True),
])
def test_outcome_retry_keeps_first_row_and_asks_only_for_missing(tmp_path, second, expected):
    material = {"outcomes": [{"outcome": n} for n in (1, 2)]}
    original = {"outcome": 1, "belongs_after": "attempt", "why": "First words"}
    replies = iter([{"outcomes": [original]}, second])
    seen = []
    def caller(call, messages, schema, temperature):
        seen.append(schema)
        return {"message": {"content": json.dumps(next(replies))}, "done_reason": "stop"}
    call = vs.CALLS["outcomes"]
    call = dataclasses.replace(call, show=lambda t, m: "material")
    t = lambda key, **kw: key + kw.get("issues", "")
    entry = vs.Calls(caller, tmp_path).ask_prepared("outcomes", "outcomes", material, call, t, [])
    assert seen[1]["properties"]["outcomes"]["items"]["properties"]["outcome"]["enum"] == [2]
    assert entry["replies"][-1]["outcomes"][0] == original
    assert bool(entry["issues"]) is expected


def test_unreadable_outcome_retry_uses_whole_form(tmp_path):
    material = {"outcomes": [{"outcome": 1}]}
    seen = []
    def caller(call, messages, schema, temperature):
        seen.append((messages, schema))
        return {"message": {"content": "broken"}, "done_reason": "stop"}
    call = dataclasses.replace(vs.CALLS["outcomes"], show=lambda t, m: "material")
    t = lambda key, **kw: key + kw.get("issues", "")
    entry = vs.Calls(caller, tmp_path).ask_prepared("outcomes", "outcomes", material, call, t, [])
    assert seen[0][1] == seen[1][1]
    assert seen[1][0][-1]["content"].startswith("retry_outcomes")
    assert entry["issues"] == [vs.BROKEN]


def test_arrange_retry_keeps_scene_numbers_and_groups_new_scene():
    def item(id_, tense="present", by="self", placeable=True):
        return {"id": id_, "text": id_, "tense": tense, "by": by, "placeable": placeable}
    material = {"most_scenes": 4, "moments": [
        {"moment": 1, "items": [item("a")]},
        {"moment": 2, "items": [item("b"), item("n", by="narrator", placeable=False)]}]}
    first = {"scenes": [
        {"tense": "past", "shape": "full_scene", "placed_ids": [], "fold_in_ids": []},
        {"tense": "present", "shape": "full_scene", "placed_ids": ["a"], "fold_in_ids": []}]}
    schema, join = vs._mend_arrange(first, material, vs._shape_arrange(material))
    row = schema["properties"]["placements"]["items"]["properties"]
    assert row["id"]["enum"] == ["b", "n"] and row["scene"]["enum"] == [0, 2]
    joined = join({"placements": [{"id": "b", "scene": 0}, {"id": "n", "scene": 0}]})
    assert joined["scenes"][0] == first["scenes"][1]
    assert joined["scenes"][1]["placed_ids"] == ["b"] and joined["scenes"][1]["fold_in_ids"] == ["n"]
    assert vs._check_arrange(joined, material) == []


def test_arrange_asks_for_everything_when_no_small_answer_could_do():
    item = lambda id_, tense: {"id": id_, "text": id_, "tense": tense, "by": "self", "placeable": True, "must_keep": True}
    scene = lambda tense, *ids: {"tense": tense, "shape": "full_scene", "placed_ids": list(ids), "fold_in_ids": []}
    material = {"most_scenes": 1, "moments": [{"moment": 1, "items": [item("a", "past")]}, {"moment": 2, "items": [item("b", "present")]}]}
    assert vs._mend_arrange({"scenes": [scene("past", "a")]}, material, {}) is None   # no room for a scene in the present
    material["moments"].append({"moment": 3, "items": [item("c", "past")]})
    assert vs._mend_arrange({"scenes": [scene("past", "a"), scene("present", "b")]}, material, {}) is None   # already one scene too many


def test_a_wondering_let_go_and_then_placed_is_no_longer_let_go():
    items = [{"id": "a", "text": "a", "tense": "present", "by": "self", "placeable": True},
             {"id": "w", "text": "w", "tense": "past", "by": "self", "placeable": True, "kind": "wondering"}]
    material = {"most_scenes": 3, "moments": [{"moment": 1, "items": items}]}
    first = {"scenes": [{"tense": "present", "shape": "full_scene", "placed_ids": ["a", "w"], "fold_in_ids": []}],
             "wonderings_let_go": [{"id": "w", "why": "slight"}]}
    shape, join = vs._mend_arrange(first, material, {})
    assert shape["properties"]["placements"]["minItems"] == 1
    joined = join({"placements": [{"id": "w", "scene": 0}]})
    assert joined["wonderings_let_go"] == [] and vs._check_arrange(joined, material) == []


def test_polish_retry_checks_edits_after_kept_edits():
    material = {"most_changed": 1, "scenes": [{"tense": "present", "segments": [
        {"id": "q", "by": "self", "text": "The blue stone rests near the door."},
        {"id": "last", "by": "weave", "text": "The end."}]}]}
    edit = lambda find, replacement: {"passage_id": "q", "issue_kind": "jump", "find": find, "replace": replacement, "why": "x"}
    first = {"snags": dict.fromkeys(vs.POLISH_SNAGS, "yes"), "needs_mending": "yes", "weave_revisions": [],
             "quote_edits": [edit("blue", "green"), edit("missing", "gone")]}
    shape, join = vs._mend_polish(first, material, vs._shape_polish(material))
    assert shape["properties"]["quote_edits"]["items"]["properties"]["passage_id"]["enum"] == ["q"]
    joined = join({"weave_revisions": [], "quote_edits": [edit("blue", "red"), edit("green", "gold")]})
    done, issues = vs.polished(joined, material)
    assert not issues and done["q"]["text"] == "The gold stone rests near the door."
    assert joined["quote_edits"][0] == first["quote_edits"][0]


def test_journal_retry_can_remove_every_bad_thing(tmp_path):
    material = {"text": "A bright window", "passages": 1}
    thing = {"words": "different words", "thing": "x", "closest": "x", "number": 1, "what_it_is": "thought", "same": "no"}
    responses = iter([{"things": [thing]}, {"things": []}])
    def caller(call, messages, schema, temperature):
        return {"message": {"content": json.dumps(next(responses))}, "done_reason": "stop"}
    call = dataclasses.replace(vs.CALLS["journal_new"], show=lambda t, m: "material")
    entry = vs.Calls(caller, tmp_path).ask_prepared("journal", "journal_new", material, call, lambda k, **kw: k, [])
    assert entry["replies"][-1] == {"things": []} and not entry["issues"]


def test_a_saved_whole_second_reply_gives_only_what_was_broken(tmp_path):
    material = {"outcomes": [{"outcome": 1}, {"outcome": 2}]}
    row = lambda n, why: {"outcome": n, "belongs_after": "attempt", "why": why}
    raw = lambda x: {"message": {"content": json.dumps(x)}, "done_reason": "stop"}
    saved = tmp_path / "saved.json"
    saved.write_text(json.dumps([raw({"outcomes": [row(1, "kept")]}), raw({"outcomes": [row(1, "old"), row(2, "old")]})]))
    called = []
    def caller(call, messages, schema, temperature):
        called.append(schema)
        return raw({"outcomes": [row(2, "new")]})
    call = dataclasses.replace(vs.CALLS["outcomes"], show=lambda t, m: "material")
    calls = vs.Calls(caller, tmp_path)
    calls.saved[calls._key(vs._messages([], "material"), call.shape(material))] = saved
    entry = calls.ask_prepared("outcomes", "outcomes", material, call, lambda k, **kw: k, [])
    assert not called and not entry["issues"]
    assert entry["replies"][-1]["outcomes"] == [row(1, "kept"), row(2, "old")]


def test_record_with_a_stray_row_and_no_summary_asks_only_for_the_summary():
    reply = {"happenings": [], "reader_summary": " "}
    schema = vs._shape_record({"happenings": []})
    stray = {**reply, "happenings": [{"happening_id": "x", "how_it_appeared": "y"}]}
    shape, join = vs._mend("record", stray, {"happenings": []}, schema)
    assert list(shape["properties"]) == ["reader_summary"] and join({"reader_summary": "S"}) == {"happenings": [], "reader_summary": "S"}


def test_a_second_revision_of_a_mended_passage_is_not_asked_about():
    segments = [{"id": i, "by": "weave", "text": f"The water lay quite still under the old boards, {i}."} for i in ("a", "b")]
    material = {"scenes": [{"segments": segments}]}
    revision = lambda text: {"segment_id": "a", "issue_kind": "jump", "issue": "i", "revised_text": text}
    reply = {"snags": dict.fromkeys(vs.POLISH_SNAGS, "yes"), "needs_mending": "yes", "quote_edits": [],
             "weave_revisions": [revision("The water lay still under the old boards, a."), revision(" ")]}
    shape, join = vs._mend_polish(reply, material, vs._shape_polish(material))
    assert shape is None and join(None)["weave_revisions"] == reply["weave_revisions"][:1]


@pytest.mark.parametrize("kind,field,key,material", [
    ("choose", "moments", "moment", {"moments": [{"moment": 1}, {"moment": 2}], "older": [], "opened": False}),
    ("outcomes", "outcomes", "outcome", {"outcomes": [{"outcome": 1}, {"outcome": 2}]}),
    ("gaps", "gaps", "gap", {"gaps": [{"gap": 1}, {"gap": 2}]}),
    ("fit_lines", "lines", "line", {"lines": [{"line": n, "companions": [], "text": "Text"} for n in (1, 2)]}),
    ("omissions", "passages", "number", {"passages": [{"number": n, "by": "self"} for n in (1, 2)]}),
    ("continuity", "checks", "number", {"checks": [{"number": 1}, {"number": 2}]}),
    ("echoes", "groups", "group", {"groups": [{"group": n, "passages": [{"id": "a"}]} for n in (1, 2)], "fills": {"most_kept": 1}}),
    ("paragraphs", "joins", "passage", {"passages": ["a", "b", "c"]}),
    ("paragraphs_revisit", "joins", "passage", {"passages": ["a", "b", "c"]}),
    ("picture_choose", "others", "showing", {"showings": [1, 2, 3]}),
])
@pytest.mark.parametrize("mode", ["valid", "failed", "unreadable"])
def test_numbered_retries_preserve_rows(kind, field, key, material, mode, tmp_path):
    call = dataclasses.replace(vs.CALLS[kind], show=lambda t, m: "material")
    schema = call.shape(material)
    def sample(shape):
        if "enum" in shape:
            return shape["enum"][0]
        if shape.get("type") == "object":
            return {k: sample(v) for k, v in shape["properties"].items()}
        if shape.get("type") == "array":
            return []
        if shape.get("type") == "integer":
            return 1
        return "Text"
    row_shape = schema["properties"][field]["items"]
    numbers = row_shape["properties"][key]["enum"]
    first_number, second_number = (numbers[1], numbers[2]) if kind == "picture_choose" else numbers[:2]
    kept = {**sample(row_shape), key: first_number}
    other = {**sample(row_shape), key: second_number}
    if kind == "fit_lines":
        kept["retell"] = other["retell"] = "no"
    first = {k: sample(v) for k, v in schema["properties"].items()}
    first[field] = [kept]
    if kind == "picture_choose":
        first["strongest"] = 1
    sent = []
    def caller(info, messages, shape, temperature):
        sent.append((messages, shape))
        value = "not json" if mode == "unreadable" else json.dumps(first if len(sent) == 1 else {field: [other, {**kept, **({"why": "Changed"} if "why" in kept else {})}]})
        if mode == "failed" and len(sent) == 2:
            value = "not json"
        return {"message": {"content": value}, "done_reason": "stop"}
    entry = vs.Calls(caller, tmp_path).ask_prepared(kind, kind, material, call, lambda k, **kw: k, [])
    if mode == "unreadable":
        assert sent[1][1] == schema and sent[1][0][-1]["content"] == "retry_" + kind
    else:
        assert sent[1][1]["properties"][field]["items"]["properties"][key]["enum"] == [second_number]
        assert entry["replies"][-1][field][0] == kept
        assert bool(entry["issues"]) == (mode == "failed")


@pytest.mark.parametrize("kind,material,first,second,field,kept", [
    ("title", {"recent": []}, {"title_one": "The Blue Stone", "title_two": ""},
     {"title_one": "Changed Again", "title_two": "The Quiet Door"}, "title_two", "title_one"),
    ("weave", {"parts": [{"slot": "one"}, {"slot": "two"}]}, {"one": "First words.", "two": ""},
     {"one": "Changed.", "two": "Second words."}, "two", "one"),
    ("coda", {"parts": [{"slot": "one"}, {"slot": "two"}]}, {"one": "First words.", "two": ""},
     {"one": "Changed.", "two": "Second words."}, "two", "one"),
    ("record", {"happenings": []}, {"happenings": [], "reader_summary": ""},
     {"happenings": [], "reader_summary": "A short note."}, "reader_summary", "happenings"),
])
@pytest.mark.parametrize("mode", ["valid", "failed", "unreadable"])
def test_field_retries_keep_the_other_answers(kind, material, first, second, field, kept, mode, tmp_path):
    call = dataclasses.replace(vs.CALLS[kind], show=lambda t, m: "material")
    sent = []
    def caller(info, messages, shape, temperature):
        sent.append((messages, shape))
        value = "not json" if mode == "unreadable" or mode == "failed" and len(sent) == 2 else json.dumps(first if len(sent) == 1 else second)
        return {"message": {"content": value}, "done_reason": "stop"}
    entry = vs.Calls(caller, tmp_path).ask_prepared(kind, kind, material, call, lambda k, **kw: k, [])
    if mode == "unreadable":
        assert sent[1][1] == call.shape(material)
    else:
        assert list(sent[1][1]["properties"]) == [field]
        assert entry["replies"][-1][kept] == first[kept]
        assert bool(entry["issues"]) == (mode == "failed")


def test_journal_retry_discards_a_resent_kept_thing(tmp_path):
    material = {"text": "Bright window and soft rain", "passages": 1}
    def thing(words, name):
        return {"words": words, "thing": name, "closest": "x", "number": 1, "what_it_is": "thought", "same": "no"}
    kept, bad = thing("Bright window", "window"), thing("missing", "rain")
    answers = iter([{"things": [kept, bad]}, {"things": [thing("changed words", "window"), thing("soft rain", "rain")]}])
    def caller(call, messages, schema, temperature):
        return {"message": {"content": json.dumps(next(answers))}, "done_reason": "stop"}
    call = dataclasses.replace(vs.CALLS["journal_new"], show=lambda t, m: "material")
    entry = vs.Calls(caller, tmp_path).ask_prepared("journal", "journal_new", material, call, lambda k, **kw: k, [])
    assert not entry["issues"] and entry["replies"][-1]["things"] == [kept, thing("soft rain", "rain")]


def test_repeated_row_is_asked_for_again():
    material = {"outcomes": [{"outcome": 1}, {"outcome": 2}]}
    def row(n, why):
        return {"outcome": n, "belongs_after": "attempt", "why": why}
    first = {"outcomes": [row(1, "good"), row(2, "first"), row(2, "second")]}
    shape, join = vs._mend("outcomes", first, material, vs._shape_outcomes(material))
    assert shape["properties"]["outcomes"]["items"]["properties"]["outcome"]["enum"] == [2]
    assert join({"outcomes": [row(2, "fixed")]}) == {"outcomes": [row(1, "good"), row(2, "fixed")]}


def test_same_titles_ask_again_only_for_the_second():
    reply = {"title_one": "A Blue Stone", "title_two": "A Blue Stone"}
    shape, join = vs._mend("title", reply, {"recent": []}, vs.CALLS["title"].shape({}))
    assert list(shape["properties"]) == ["title_two"]
    assert join({"title_two": "A Soft Rain"}) == {"title_one": "A Blue Stone", "title_two": "A Soft Rain"}


def test_polish_strict_missing_snag_is_refused():
    material = {"strict": True, "most_changed": 1, "scenes": [{"segments": [
        {"id": "q", "by": "self", "text": "A blue stone lies beside the window."},
        {"id": "end", "by": "weave", "text": "The end."}]}]}
    edit = {"passage_id": "q", "issue_kind": "jump", "find": "blue", "replace": "green", "why": "x"}
    reply = {"snags": dict.fromkeys(vs.POLISH_SNAGS, "no"), "needs_mending": "yes", "weave_revisions": [], "quote_edits": [edit]}
    shape, join = vs._mend_polish(reply, material, vs._shape_polish(material))
    assert shape["properties"]["quote_edits"]["items"]["properties"]["passage_id"]["enum"] == ["q"]
    assert join({"weave_revisions": [], "quote_edits": []})["quote_edits"] == []


def test_arrange_does_not_offer_new_scene_when_already_full():
    item = lambda id_: {"id": id_, "text": id_, "tense": "present", "by": "self", "placeable": True}
    material = {"most_scenes": 1, "moments": [{"moment": 1, "items": [item("a")]}, {"moment": 2, "items": [item("b")]}]}
    reply = {"scenes": [{"tense": "present", "shape": "full_scene", "placed_ids": ["a"], "fold_in_ids": []}]}
    shape, join = vs._mend_arrange(reply, material, vs._shape_arrange(material))
    assert shape["properties"]["placements"]["items"]["properties"]["scene"]["enum"] == [1]
    assert not vs._check_arrange(join({"placements": [{"id": "b", "scene": 1}]}), material)

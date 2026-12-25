"""The card, a creature's own boxes, and awake parts (tools/venus_voice.py)."""
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import config  # noqa: E402
import venus_dice as vdice  # noqa: E402
import pytest  # noqa: E402
import venus_night as vn  # noqa: E402
import venus_sheets as vs  # noqa: E402
import venus_voice as vv  # noqa: E402
from test_sheets import KITE  # noqa: E402

OWN = [
    {"key": "met", "kind": "reading", "place": "before_action", "per": "part", "instead_of": ["notices", "what_crosses_my_mind", "what_i_wonder", *vs.FELT], "ask": "What met it?"},
    {"key": "moved", "kind": "action", "place": "before_action", "per": "part", "ask": "How did it move?"},
    {"key": "all_of_it", "kind": "feeling", "place": "before_action", "when": "whole", "ask": "What gathers?"},
    {"key": "record", "kind": "action", "place": "after_action", "instead_of": "what_i_do", "on_page": False, "ask": "Where is it now?"},
]


def cards(n=6000, sheet=KITE):
    dice = vdice.Dice(3, characters={"kite": sheet})
    return [vv.roll_parts(dice, "kite", sheet) for _ in range(n)]


def test_the_body_gathers_as_often_as_agreed():
    """A third of rounds take in the whole body, and a third of those hold an `I` (working document 3.12)."""
    rolled = cards()
    whole = [c for c in rolled if c["spread"] == "whole"]
    assert abs(len(whole) / len(rolled) - 1 / 3) < 0.03
    assert all(abs(n / len(whole) - 1 / 3) < 0.05 for n in Counter(c["gathering"] for c in whole).values())
    apart = Counter(c["spread"] for c in rolled if c["spread"] != "whole")
    assert abs(apart["here"] - apart["some"]) / len(rolled) < 0.04 and all("gathering" not in c for c in rolled if c["spread"] != "whole")
    assert abs(Counter(len(c["awake"]) for c in rolled)[1] / len(rolled) - 0.5) < 0.03


def test_an_ordinary_sheet_rolls_nothing():
    dice = vdice.Dice(3, characters={"cat": {}})
    assert vv.roll_card(dice, "cat", {"stats": {}}, {}) == {} and dice.log == []


def test_nothing_comes_back_while_others_wait():
    sheet = {"voice": {"habits": ["a", "b", "c", "d"]}}
    dice, used = vdice.Dice(3, characters={"x": sheet}), {}
    seen = [vv.roll_card(dice, "x", sheet, used)["habit"] for _ in range(40)]
    assert all(seen[i] not in seen[max(0, i - 2):i] for i in range(40)) and set(seen) == set("abcd")


def test_a_habit_never_says_the_attitude_over_again():
    lean = "Allows one brief touch or lean-in, then steps half a pace away and sits facing the wall."
    again, other = "Allow one brief lean-in or touch, then step half a pace back.", "Test a detail twice before deciding."
    sheet = {"voice": {"attitudes": [lean], "habits": [again, other]}}
    dice, used = vdice.Dice(3, characters={"x": sheet}), {}
    assert {vv.roll_card(dice, "x", sheet, used)["habit"] for _ in range(20)} == {other}
    only = {"voice": {"attitudes": [lean], "habits": [again]}}
    assert vv.roll_card(dice, "x", only, {})["habit"] == again   # nothing else to choose


def test_own_boxes_stand_in_for_shared_ones_and_the_night_still_reads_them():
    card = {"body": {"awake": ["the spine", "the long ribbon"], "at_once": True, "spread": "whole", "gathering": "i"}}
    own = vv.boxes({"questions": {"round": OWN}}, "round", card)
    schema = vv.with_boxes(vn.round_schema(1, []), own, card)
    assert list(schema["properties"]) == schema["required"] == ["meanwhile", "awake_parts", "all_of_it", "record", "move_to"]
    parts = schema["properties"]["awake_parts"]
    assert parts["minItems"] == parts["maxItems"] == 2 and list(parts["items"]["properties"]) == ["part", "met", "moved"]
    out = vv.settle({"meanwhile": "m", "awake_parts": [{"part": "the spine", "met": "wind", "moved": "bent"}], "all_of_it": "up", "record": "It rose.",
                     "move_to": None}, own, card)
    assert out["notices"] == [] and out["what_i_do"] == "It rose." and out["gathering"] == "i"
    assert [(b["key"], b.get("part"), b["on_page"]) for b in out["own_boxes"]] == [
        ("met", "the spine", True), ("moved", "the spine", True), ("all_of_it", None, True), ("record", None, False)]


def test_the_whole_body_is_not_asked_when_it_did_not_gather():
    card = {"body": {"awake": ["the spine"], "at_once": False, "spread": "some"}}
    assert "all_of_it" not in [q["key"] for q in vv.boxes({"questions": {"round": OWN}}, "round", card)]


def test_a_forgotten_part_comes_back_a_round_or_two_later_and_only_once():
    dice = vdice.Dice(3, characters={})
    doing = {"left arm": {"text": "counting", "round": 1}}
    assert vv.forgotten_part(dice, {"body": {"awake": ["left arm"]}}, doing, 2) is None
    assert vv.forgotten_part(dice, {"body": {"awake": ["right arm"]}}, doing, 3) == {"part": "left arm", "was": "counting"}
    assert vv.forgotten_part(dice, {"body": {"awake": ["right arm"]}}, doing, 3) is None


def test_reactions_are_saved_under_the_name_old_nights_use():
    out = vv.settle({"notices": [], "how_it_feels_in_me": "A fizz.", "how_my_body_shows_it": "It hops.", "what_it_makes_me_want": "Up.", "what_i_do": "d"}, [], {})
    assert out == {"notices": [], "why": "A fizz. It hops. Up.", "what_i_do": "d"}


def test_the_roll_only_chooses_where_an_evening_begins():
    """June, 2026-12-24: the mood roll chooses a starting mood, and from there it unfolds."""
    say = lambda key, **v: " ".join([key, *map(str, v.values())])
    begins = vv.card_lines(say, "X", "Dry.", "", {"mood_feel": "One ear itches."}, "opening", ["It snaps off short."], "Everything is a game.")
    assert "mood_one One ear itches." in begins and "ready Everything is a game." in begins and "feeling_moves It snaps off short." in begins
    later = vv.card_lines(say, "X", "Dry.", "tail flat", {"mood_feel": "One ear itches."}, "round", [], "Everything is a game.")
    assert not any(x.startswith(("mood_", "ready")) for x in later)


def test_the_last_feeling_leaves_out_what_was_wanted():
    sent = {"how_it_feels_in_me": "A fizz.", "how_my_body_shows_it": "It hops.", "what_it_makes_me_want": "Up."}
    assert vv.feeling_now(sent, [{"kind": "feeling", "text": "Half in shadow."}]) == "A fizz. It hops."
    assert vv.feeling_now({}, [{"kind": "feeling", "text": "All of it closes."}, {"kind": "feeling", "text": "one edge", "part": "rim"}]) == "All of it closes."
    assert vv.feeling_now(None, None) is None


def test_an_instruction_file_loses_the_lines_that_were_replaced():
    text = "Head\n{here}- `notices`: a list\n  - `notice`: n\n  - `what_i_wonder`: w\n- `what_i_do`: do\n- `move_to`: go"
    assert vv.without_replaced(text, OWN) == "Head\n{here}- `move_to`: go"


def test_a_mood_sits_in_the_body_a_new_way_each_turn():
    sheet = {"mood_tells": {"bored": "The tail lies flat."}, "mood_feels": {"bored": ["One ear itches.", "The jaw wants a yawn."]}}
    dice, used = vdice.Dice(3, characters={"x": sheet}), {}
    shown = [vv.roll_card(dice, "x", sheet, used, "bored")["mood_feel"] for _ in range(30)]
    assert set(shown) == {"The tail lies flat.", "One ear itches.", "The jaw wants a yawn."} and all(a != b for a, b in zip(shown, shown[1:]))
    assert "mood_feel" not in vv.roll_card(dice, "x", sheet, used, "calm")
    said = vv.card_lines(lambda key, **v: " ".join([key, *map(str, v.values())]), "X", "", "The tail lies flat.", {"mood_feel": "One ear itches."}, "opening")
    assert any("One ear itches." in line for line in said) and not any("tail" in line for line in said)
    vs.check("x", sheet)
    with pytest.raises(ValueError, match="no line in"):
        vs.check("x", {**sheet, "mood_feels": {"giddy": ["Fizz."]}})


def test_a_passing_sense_keeps_to_where_it_can_happen():
    pond = {"passing": {"chance": 1, "places": ["The Pond"], "senses": [{"felt": "a stir.", "was": "a leaf."}]}}
    dice = vdice.Dice(3, characters={"x": pond})
    assert vv.passing(dice, "x", pond, {}, "The Pond") and not vv.passing(dice, "x", pond, {}, "The Shelf")


def test_more_parts_are_free_in_the_water():
    walker = {"self": {"where_the_i_lives": "centre_with_parts", "parts": ["a", "b", "c"], "awake": {"1": 1}, "awake_in_water": {"3": 1}}}
    dice = vdice.Dice(3)
    busy = lambda doing: len(vv.roll_card(dice, "w", walker, {}, doing=doing)["body"]["awake"])
    assert busy("still") == busy("moving") == 1 and busy("floating") == busy("on_the_bed") == busy("swimming") == 3   # what a sheet leaves out


def test_wondering_is_asked_once_and_an_edge_that_leans_is_not_a_question():
    assert vv.unasked({"wondered_already": True}) == ("what_i_wonder",) and vv.unasked(None) == vv.unasked({}) == ()
    again = vv.with_boxes(vn.exchange_schema(), [], {}, without=("what_i_wonder",))
    assert "what_i_wonder" not in again["properties"] and "what_i_wonder" not in again["required"]
    assert vv.without_replaced("- `what_i_wonder`: w\n- `what_i_do`: d", [], ("what_i_wonder",)) == "- `what_i_do`: d"
    far = {"key": "far", "kind": "wondering", "instead_of": "what_i_wonder", "ask": "What is out there?"}
    lean = {"key": "lean", "kind": "reading", "instead_of": "what_i_wonder", "ask": "What pulls?"}
    assert vv.settle({"far": "Who lit it?"}, [far], {})["what_i_wonder"] == "Who lit it?"
    assert "what_i_wonder" not in vv.settle({"lean": "Toward the glow."}, [lean], {})


def test_what_it_meets_on_arriving_is_asked_once_it_is_there():
    sheet = {"questions": {"arrival": [{"key": "first", "kind": "reading", "place": "after_action", "ask": "What meets you?"}],
                           "round": [{"key": "look", "kind": "reading", "place": "before_notices", "ask": "What moved?"}, {"key": "hum", "kind": "feeling", "place": "before_notices", "ask": "How?"}]}}
    keys = lambda turn, card: [(q["key"], q["place"]) for q in vv.boxes(sheet, turn, card)]
    assert keys("opening", {}) == []   # it has only chosen where to go
    assert keys("round", {"just_arrived": True}) == [("first", "before_notices"), ("hum", "before_notices")]
    assert keys("round", {}) == [("look", "before_notices"), ("hum", "before_notices")]


def test_one_part_learns_from_what_touches_it_and_the_others_do_not():
    """3.12: the Jellyfish is told only that something met one part and was gone; that part's lessons add up over the nights."""
    sheet = {"self": {"where_the_i_lives": "gathers_and_scatters", "parts": ["the rim", "the arms"], "brushed": ["the arms"]}}
    vs.check("x", sheet)
    with pytest.raises(ValueError, match="brushed"):
        vs.check("x", {"self": {**sheet["self"], "brushed": ["the tail"]}})
    met = {"perspective": "x", "tags": [vv.BRUSHED, vv.part_tag("the arms")]}
    card = {"body": {"awake": ["the rim", "the arms"], "spread": "faint", "at_once": True}}
    assert vv.learned(card, "x", [met, met, {**met, "perspective": "y"}, {**met, "tags": [vv.part_tag("the rim")]}]) == {"the arms": 2}
    say = lambda body: vv._body_lines(lambda key, **v: key, body)
    assert say({**card["body"], "learned": {"the arms": 4}}) == say(card["body"])   # counted for the record; the creature is not told


def test_a_busy_round_still_leaves_room_for_the_place_itself():
    quiet, busy = (vn.round_schema(n, ["The Porch"])["properties"]["what_crosses_my_mind"]["type"] for n in (0, 2))
    assert quiet == "string" and busy == ["string", "null"]


def test_a_touch_is_kept_only_where_the_narrator_says_one_happened():
    import venus_narrator as vnarr
    asked = vnarr.exchange_mediation_schema(None, ["the arms"])
    assert asked["properties"]["what_was_brushed"]["enum"] == ["the arms", None] and "what_was_brushed" in asked["required"]
    assert "what_was_brushed" not in vnarr.exchange_mediation_schema()["properties"]


def test_a_round_explains_only_what_it_asks():
    text = "- `from_elsewhere`: a sign.\n- `do_i_follow`: follow it.\n- `journey_choice`: go on.\n- `move_to`: somewhere[[elsewhere: (toward the sign)]][[journey: (or turn aside)]]."
    def shown(round_data):
        without = vv.unasked(None, round_data)
        return vv.only_what_is_asked(vv.without_replaced(text, [], without), without)
    assert shown({}) == "- `move_to`: somewhere."
    assert shown({"journey": {"to": "x"}}) == "- `journey_choice`: go on.\n- `move_to`: somewhere (or turn aside)."
    assert shown({"from_elsewhere": "a hum"}).endswith("somewhere (toward the sign).") and "[[" not in shown(None)


def test_each_busy_arm_has_something_of_the_place_within_reach():
    dice, used = vdice.Dice(3, characters={}), {}
    turns = []
    for _ in range(4):
        card = {"body": {"awake": ["one arm", "another"]}}
        vv.within_reach(dice, "x", card, ["a jar", "a rope", "a latch", "a leaf"], used)
        turns.append(list(card["body"]["near"].values()))
    assert all(len(set(t)) == 2 for t in turns) and len({x for t in turns for x in t}) == 4
    pulsing = {"body": {"awake": ["the rim"], "spread": "here"}}
    vv.within_reach(dice, "x", pulsing, ["a jar"], used)
    assert "near" not in pulsing["body"]


def test_a_lesson_travels_only_with_a_gathering_and_only_to_a_part_without_it():
    sheet = {"self": {"parts": ["bell", "arm", "hem"]}}
    rules = vdice.Dice(3, characters={"kite": sheet}).rules
    met = {"perspective": "kite", "tags": [vv.BRUSHED, vv.part_tag("bell")]}
    def times(spread, learned={"bell": "warm"}, memories=(met,)):
        dice, got = vdice.Dice(5, characters={"kite": sheet}), []
        for _ in range(3000):
            card = {"body": {"spread": spread, "learned": learned}}
            if x := vv.pass_on(dice, "kite", sheet, card, list(memories)):
                assert x["from"] == "bell" and x["to"] in ("arm", "hem") and card["body"]["passed_on"] == x
                got.append(x)
        return len(got) / 3000
    assert times("here") == 0 and times("whole", learned={}) == 0
    assert times("some") == 0 and abs(times("whole") - rules["lessons"]["whole"]) < 0.04
    everyone = [{"perspective": "kite", "tags": [vv.BRUSHED, vv.part_tag(p)]} for p in sheet["self"]["parts"]]
    assert times("whole", memories=everyone) == 0


def test_the_mood_by_now_says_how_a_creature_takes_things():
    rules = vdice.Dice(3, characters={}).rules
    assert vv.how_it_takes_things(rules, "wary", []) == "testing"
    assert vv.how_it_takes_things(rules, "wary", [{"name": "absorbed"}]) == "sure"
    assert vv.how_it_takes_things(rules, "calm", []) is None and vv.how_it_takes_things(rules, None, []) is None


def test_the_habit_has_a_box_that_may_stay_empty():
    card = {"habit": "Count twice.", "habit_box": "A small habit: Count twice."}
    own = vv.boxes({}, "round", card)
    assert [q["key"] for q in own] == [vv.HABIT] and vv.boxes({}, "exchange", card) == vv.boxes({}, "opening", card) == []
    schema = vv.with_boxes(vn.round_schema(0, []), own, card)
    order = list(schema["properties"])
    assert schema["properties"][vv.HABIT] == {"type": ["string", "null"]} and order.index("notices") < order.index(vv.HABIT) < order.index("what_i_do")
    assert "own_boxes" not in vv.settle({vv.HABIT: None, "what_i_do": "I sit."}, own, card)
    assert vv.settle({vv.HABIT: "I count.", "what_i_do": "I sit."}, own, card)["own_boxes"][0]["text"] == "I count."
    theirs = {"questions": {"round": [{"key": "pulse", "kind": "feeling", "instead_of": ["meanwhile"], "place": "before_action", "ask": "?"}]}}
    assert [q["key"] for q in vv.boxes(theirs, "round", card)] == ["pulse"]


ARMS = ["front arm", "side arm", "back arm", "tail arm"]


def _armed(**more) -> dict:
    return {"self": {"where_the_i_lives": "centre_with_parts", "parts": ARMS, "awake": {"4": 1}, **more},
            "questions": {"round": [{"key": "at", "kind": "thread", "place": "before_action", "per": "part", "ask": "At what?"}]}}


def test_several_arms_can_be_at_one_thing_and_answer_once():
    sheet, dice, used = _armed(separate_things={"1": 1, "2": 1, "9": 5}), vdice.Dice(3), {}
    seen = Counter()
    for _ in range(60):
        card = vv.roll_card(dice, "o", sheet, {})
        vv.within_reach(dice, "o", card, ["a jar", "a rope", "a latch", "a leaf"], used)
        body = card["body"]
        seen[len(body["awake"])] += 1
        assert sorted(p for t in body["teams"].values() for p in t) == sorted(ARMS)   # every awake arm, once
        assert body["awake"] == list(body["teams"]) == list(body["near"])
        entry = vv.with_boxes({"properties": {"what_i_do": {}}}, vv.boxes(sheet, "round", card), card)["properties"]["awake_parts"]
        assert entry["maxItems"] == len(body["awake"]) and entry["items"]["properties"]["part"]["enum"] == body["awake"]
    assert set(seen) == {1, 2}
    assert vv.team_name(ARMS[:1]) == "front arm" and vv.team_name(ARMS[:2]) == "front arm with side arm"
    assert vv.team_name(ARMS) == "front arm with side arm, back arm and tail arm"


def test_a_body_that_is_swimming_has_no_arm_to_ask():
    sheet, dice = _armed(awake_swimming={"0": 1}), vdice.Dice(3)
    card = vv.roll_card(dice, "o", sheet, {}, doing="swimming")
    vv.within_reach(dice, "o", card, ["a jar"], {})
    assert card["body"]["awake"] == [] and vv.boxes(sheet, "round", card) == []
    assert vv.forgotten_part(dice, card, {"front arm": {"text": "x", "round": 1}}, 2) is None
    assert not any("busy" in line for line in vv.card_lines(lambda key, **v: key, "O", "", "", card, "round"))


def test_a_team_comes_back_only_when_none_of_it_is_busy_again():
    dice = vdice.Dice(3)
    doing = {"front arm with side arm": {"text": "at the jar", "round": 1, "parts": ["front arm", "side arm"]}}
    busy = lambda team: {"body": {"awake": [vv.team_name(team)], "teams": {vv.team_name(team): team}}}
    assert vv.forgotten_part(dice, busy(["side arm", "back arm"]), doing, 2) is None
    back = vv.forgotten_part(dice, busy(["back arm"]), doing, 2)
    assert back["part"] in ("front arm", "side arm") and back["was"] == "at the jar"   # one arm of the two is the one it lost


def test_a_part_nothing_was_heard_of_goes_on_near_what_it_was_near():
    t = lambda key, **v: f"near {v['thing']}"
    card = {"body": {"awake": ["left arm", "right arm", "back arm"], "near": {"left arm": "a jar", "right arm": "a rope"}}}
    said = [{"key": "at", "kind": "thread", "part": "left arm", "text": "My arm has a lid off."}]
    assert vv.what_parts_are_at(t, _armed(), card, said) == {"left arm": "My arm has a lid off.", "right arm": "near a rope"}
    assert vv.what_parts_are_at(t, _armed(), card, None) == {"left arm": "near a jar", "right arm": "near a rope"}   # it had just arrived, and was not asked
    assert vv.what_parts_are_at(t, {"questions": {}}, card, None) == {}   # a creature that keeps no such thread


def test_arriving_a_part_is_not_asked_after_twice_and_may_have_nothing_to_say():
    sheet = _armed()
    sheet["questions"]["arrival"] = [{"key": "meets", "kind": "reading", "place": "after_action", "ask": "What do your arms meet?"}]
    sheet["questions"]["round"][0]["may_be_empty"] = True
    card = {"body": {"awake": ["left arm"]}}
    assert [q["key"] for q in vv.boxes(sheet, "round", {**card, "just_arrived": True})] == ["meets"]
    own = vv.boxes(sheet, "round", card)
    assert vv.with_boxes({"properties": {"what_i_do": {}}}, own, card)["properties"]["awake_parts"]["items"]["properties"]["at"]["type"] == ["string", "null"]
    assert not vv.settle({"awake_parts": [{"part": "left arm", "at": None}]}, own, card).get("own_boxes")


def test_a_lost_part_is_told_only_what_there_is_to_tell():
    sheet = {"self": {"lost_part_asked": "You are {part}.\n**Near:** {near}\n**Felt:** {felt}\n**Remembered:** {remembered}\nWhat do you do?"}}
    assert vv.lost_part_prompt(sheet, "front arm", "a jar", " cold glass ", "") == "You are front arm.\n**Near:** a jar\n**Felt:** cold glass\nWhat do you do?"
    saw = lambda *said: {"account": [{"noticed": x} for x in said]}
    assert vv.remembered_here([saw("One."), saw("Two."), saw("Two."), saw("Three.")]) == "Three. Two." and vv.remembered_here([{"account": None}]) == ""


# ---- something clean forgotten, or never known ----
def _an_evening():
    import json
    t = lambda key, **v: {"and": " and ", "part_near": "{part} (near {thing})", "parts_busy": "**Busy:** {parts}."}[key].format(**v)
    card = {"body": {"awake": ["left arm", "right arm"], "near": {"left arm": "a feather", "right arm": "a rope"}}}
    asked = vv._body_lines(t, card["body"])[0] + "\n- one entry for each: " + vv._listed(t, card["body"]["awake"]) + "."
    said = {"meanwhile": "The feather is soft. The water is cold.", "awake_parts": [{"part": "left arm", "at": "curled round a feather"}, {"part": "right arm", "at": "on a rope"}],
            "what_i_wonder": None, "what_i_do": "I drift."}
    return t, [{"role": "system", "content": "You."}, {"role": "user", "content": asked}, {"role": "assistant", "content": json.dumps(said)}], [{"input": asked, "card": card, "response": said}], said


def test_a_thing_clean_forgotten_is_gone_from_what_is_sent_and_nothing_else_is():
    import json
    t, messages, turns, _ = _an_evening()
    before = json.dumps([messages, turns])
    after = vv.forget(messages, turns, "left arm", "a feather", t)
    assert "feather" not in json.dumps(after) and "left arm" not in json.dumps(after) and json.dumps([messages, turns]) == before
    assert after[1]["content"] == "**Busy:** right arm (near a rope).\n- one entry for each: right arm."
    left = json.loads(after[2]["content"])
    assert left == {"meanwhile": "The water is cold.", "awake_parts": [{"part": "right arm", "at": "on a rope"}], "what_i_wonder": None, "what_i_do": "I drift."}


def test_what_it_did_with_a_thing_cannot_be_forgotten():
    import json
    t, messages, turns, said = _an_evening()
    messages[2]["content"] = json.dumps({**said, "what_i_do": "I hold up the feather."})
    assert vv.forget(messages, turns, "left arm", "a feather", t) is None


def test_what_the_evening_has_spoken_of_cannot_be_forgotten():
    t, messages, turns, _ = _an_evening()
    messages.append({"role": "user", "content": "A feather turns on the step."})
    assert vv.forget(messages, turns, "left arm", "a feather", t) is None


def test_a_part_brings_back_only_what_can_be_brought_back():
    sheet = {"self": {"parts": ["left arm", "right arm", "back arm"], "comes_back": {"lost_track": 0, "forgotten": 1, "never_knew": 1}}}
    card, dice = {"body": {"awake": ["right arm"]}}, vdice.Dice(3, characters={})
    at = {"text": "curled round a feather", "round": 1, "parts": ["left arm"], "near": "a feather", "small": "a feather"}
    back = lambda doing, **k: vv.comes_back(dice, "o", sheet, card, doing, 3, **k)
    assert back({"left arm": dict(at)}) is None                      # nothing can be clean forgotten, and lost track of is off
    assert back({"left arm": dict(at)}, clean={"left arm": []})["held"] == "a feather"
    assert back({}, unseen=["back arm", "right arm"], finds=["a leaf"]) == {"part": "back arm", "was": "", "held": "a leaf", "way": "never_knew"}
    assert back({}, unseen=["right arm"], finds=["a leaf"])["part"] in ("left arm", "back arm")   # the only one unseen is busy, so any free one will do
    assert back({}, unseen=["back arm"], finds=[]) is None
    assert vv.small_thing("a smooth pebble among the reeds", ["a smooth pebble"]) == "a smooth pebble" and vv.small_thing("a boulder", ["a leaf"]) is None


def test_every_small_thing_is_within_reach_in_its_place():
    import tomllib
    places = tomllib.loads((config.story_paths()["worldbuilding"] / "places.toml").read_text(encoding="utf-8"))
    kept = {p: x for p, v in places.items() if isinstance(v, dict) for x in v.get("small_things") or [] if not any(y.startswith(x) for y in v["within_reach"])}
    assert not kept and any(v.get("small_things") for v in places.values() if isinstance(v, dict))


def test_what_holds_fast_is_within_reach_in_its_place_and_too_big_to_carry():
    import tomllib
    places = [v for v in tomllib.loads((config.story_paths()["worldbuilding"] / "places.toml").read_text(encoding="utf-8")).values() if isinstance(v, dict) and v.get("holds_fast")]
    assert places and all(set(v["holds_fast"]) <= set(v["within_reach"]) for v in places)
    assert not any(x.startswith(y) for v in places for x in v["holds_fast"] for y in v.get("small_things") or [])


def test_a_part_at_something_unnoticed_is_never_said_to_be_elsewhere():
    sheet = {"self": {"where_the_i_lives": "centre_with_parts", "parts": ["left arm", "right arm", "back arm"], "awake": {"3": 1}}}
    dice = vdice.Dice(5, characters={})
    assert all(vv.roll_parts(dice, "o", sheet, taken=frozenset({"left arm"}))["awake"] in (["right arm"], ["back arm"], ["right arm", "back arm"], ["back arm", "right arm"]) for _ in range(20))


def test_a_part_may_take_hold_of_something_that_stays_put():
    sheet = {"self": {"parts": ["left arm", "right arm"], "comes_back": {"never_knew": 1}}}
    back = vv.comes_back(vdice.Dice(3, characters={}), "o", sheet, {"body": {"awake": ["right arm"]}}, {}, 1, fast=["a piling"])
    assert back == {"part": "left arm", "was": "", "held": "a piling", "way": "never_knew", "fast": True}

"""Tests for tools/venus_dice.py: the mechanism only. Numbers that are not decided are filled in
here with made-up test values (TEST_RULES), never in rules/dice.toml."""
import copy
import random
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import venus_dice as vdice  # noqa: E402

REAL_RULES = vdice.load_rules()

# Made-up values for the undecided keys, so every roll can be exercised. Not proposals.
TEST_RULES = copy.deepcopy(REAL_RULES)
TEST_RULES["catching"].update(full_at=15, edge_at=10)
TEST_RULES["catching"]["keen_on"].update(yes=3, somewhat=1)
TEST_RULES["holding"]["target"] = 10
TEST_RULES["contest"]["close_within"] = 1
TEST_RULES["draw_in"]["chance_by_closeness"].update({"1": 0.2, "2": 0.5, "3": 0.9})
TEST_RULES["exceptions"]["when_several_apply"] = "strongest"

CAT = {
    "stats": {
        "perception": {"value": 2, "good_at": ["glints"], "poor_at": ["anything under the water"]},
        "nimbleness": {"value": 2, "good_at": ["leaping"], "poor_at": ["water"]},
        "wits": {"value": 0, "good_at": [], "poor_at": []},
        "rapport": {"value": 1, "good_at": [], "poor_at": []},
        "nerve": {"value": 2, "good_at": [], "poor_at": ["being startled"]},
    },
    "relationships": {"octopus": {"closeness": 2}, "axolotl": {"closeness": 0}},
    "whereabouts": {"Porch": 1, "away": 1},
}
TIRED = {"name": "tired", "frame": "...", "poor_at": "staying alert"}
EMBOLDENED = {"name": "emboldened", "frame": "...", "good_at": "pressing on"}


class FixedDice(vdice.Dice):
    """Dice whose d20 comes from a list, to check the arithmetic exactly."""

    def __init__(self, naturals, rules=TEST_RULES):
        super().__init__(seed=0, rules=rules, characters={"cat": CAT, "octopus": CAT})
        self.naturals = list(naturals)

    def d20(self):
        return self.naturals.pop(0)


@pytest.mark.parametrize("count", [0, 1, 2])
def test_starting_places_count_and_roll_log(count):
    dice = vdice.Dice(seed=7)
    rolled = dice.starting_places(["a", "b", "c"], count=count)
    assert len(rolled) == len(set(rolled)) == count
    assert [roll["outcome"] for roll in dice.log] == rolled
    assert all((roll["kind"], roll["who"]) == ("starting_place", "diviner") for roll in dice.log)
    if count == 2:
        assert rolled[0] not in dice.log[1]["inputs"]["weights"]
    # Pilot 7 A3: by default both fresh beginnings get a place; a one-place pool caps the roll.
    assert len(vdice.Dice(seed=7).starting_places(["a", "b", "c"])) == 2
    assert vdice.Dice(seed=7).starting_places(["a"]) == ["a"]


def test_starting_places_weights_exclusion_and_cooldown():
    rules = copy.deepcopy(REAL_RULES)
    rules["starting_places"].update(exclude=["excluded"], default_weight=3,
                                   weights={"excluded": 100, "favored": 20, "disabled": 0})
    places = ["excluded", "favored", "ordinary", "disabled"]
    dice = vdice.Dice(seed=7, rules=rules)
    assert dice.starting_places(places, recent_places=["favored"], count=2) == ["ordinary"]
    inputs = dice.log[0]["inputs"]
    assert inputs["recent_places"] == ["favored"] and inputs["excluded"] == ["excluded"]
    assert inputs["weights"] == {"ordinary": 3}
    assert dice.starting_places(places, recent_places=["favored", "ordinary"], count=2) == ["favored", "ordinary"]
    assert dice.log[1]["inputs"]["weights"] == {"favored": 20, "ordinary": 3}


@pytest.mark.parametrize("available, expected", [(10, 6), (2, 2), (0, 0)])
def test_starting_places_cap_at_six_and_eligible_places(available, expected, caplog):
    dice = vdice.Dice(seed=7)
    assert len(dice.starting_places([str(n) for n in range(available)], count=9)) == expected
    assert f"Capped starting-place roll count from 9 to {expected}" in caplog.text
    assert all(roll["inputs"]["count"] == expected for roll in dice.log)


def test_every_real_rules_key_is_decided_and_empty_key_stops_roll():
    # Every starting threshold in rules/dice.toml is now decided and rolls cleanly
    dice = vdice.Dice(seed=1, characters={"cat": CAT})
    assert dice.catch("cat", keen_on="yes").outcome in ("full", "edge", "nothing")
    assert dice.hold("cat").outcome in ("held", "reaction")
    assert dice.contest({"who": "cat", "stat": "nimbleness"}, {"who": "cat", "stat": "perception"})["outcome"]
    assert dice.attempt("cat", "nimbleness", "ordinary").outcome
    assert dice.turn("h1") in REAL_RULES["turns"]
    assert isinstance(dice.draw_in("cat", "octopus"), bool)
    # An intentionally blank rule key still stops its roll loudly with DiceRuleMissing
    blank = copy.deepcopy(REAL_RULES)
    blank["holding"]["target"] = ""
    with pytest.raises(vdice.DiceRuleMissing, match="holding.target"):
        vdice.Dice(seed=1, rules=blank, characters={"cat": CAT}).hold("cat")


def test_override_rule_is_unchanged():
    assert vdice.effective_stat_modifier(2, "poor_at") == -2
    assert vdice.effective_stat_modifier(-1, "poor_at") == -3
    assert vdice.effective_stat_modifier(2, "very_poor_at") == -4
    assert vdice.effective_stat_modifier(0, "good_at") == 2
    assert vdice.effective_stat_modifier(2, "good_at") == 4
    assert vdice.effective_stat_modifier(3, "very_good_at") == 7


def test_attempt_bands_follow_the_margin():
    # nimbleness +2 against ordinary (12)
    cases = {15: "works, with something extra", 10: "works", 5: "partway, or at a price", 4: "goes differently"}
    for natural, outcome in cases.items():
        r = FixedDice([natural]).attempt("cat", "nimbleness", "ordinary")
        assert (r.total, r.target, r.outcome) == (natural + 2, 12, outcome)


def test_attempt_critical_success_and_critical_failure():
    crit_ok = FixedDice([20]).attempt("cat", "nimbleness", "all but impossible")
    assert crit_ok.natural_20 and crit_ok.outcome == "critical success" and "stroke of grace" in crit_ok.note
    crit_fail = FixedDice([1]).attempt("cat", "nimbleness", "very easy")
    assert crit_fail.natural_1 and crit_fail.outcome == "critical failure" and "comic mishap" in crit_fail.note


def test_a_poor_at_replaces_the_stat_and_must_be_on_the_sheet():
    r = FixedDice([10]).attempt("cat", "nimbleness", "ordinary", applies=["water"])
    assert r.stat_used == -2 and r.total == 8
    assert r.applies[0]["source"] == "stats.nimbleness"
    with pytest.raises(ValueError, match="not a good-at or poor-at"):
        FixedDice([10]).attempt("cat", "nimbleness", "ordinary", applies=["flying"])


def test_a_condition_works_as_a_temporary_exception():
    r = FixedDice([10]).attempt("cat", "wits", "ordinary", applies=["tired"], conditions=[TIRED])
    assert r.stat_used == -2 and r.applies[0]["source"] == "condition tired"
    r = FixedDice([10]).hold("cat", applies=["pressing on"], conditions=[EMBOLDENED])
    assert r.stat_used == 4


def test_several_exceptions_need_a_decided_rule():
    undecided = copy.deepcopy(TEST_RULES)
    undecided["exceptions"]["when_several_apply"] = ""
    with pytest.raises(vdice.DiceRuleMissing, match="when_several_apply"):
        FixedDice([10], rules=undecided).hold("cat", applies=["being startled", "tired"], conditions=[TIRED])
    # strongest: both are poor-at -> -2
    assert FixedDice([10]).hold("cat", applies=["being startled", "tired"], conditions=[TIRED]).stat_used == -2
    in_turn = copy.deepcopy(TEST_RULES)
    in_turn["exceptions"]["when_several_apply"] = "in_turn"
    assert FixedDice([10], rules=in_turn).hold("cat", applies=["being startled", "tired"], conditions=[TIRED]).stat_used == -4


def test_closeness_adds_to_rapport_toward_someone_only():
    r = FixedDice([10]).attempt("cat", "rapport", "ordinary", toward="octopus")
    assert r.modifiers == {"closeness toward octopus": 2} and r.total == 13
    with pytest.raises(ValueError, match="only to rapport"):
        FixedDice([10]).attempt("cat", "wits", "ordinary", toward="octopus")


def test_catching_full_edge_nothing_and_the_neighbour_cap():
    # perception +2, keen yes +3: natural 10 -> 15 full; 5 -> 10 edge; 4 -> 9 nothing
    assert FixedDice([10]).catch("cat", keen_on="yes").outcome == "full"
    assert FixedDice([5]).catch("cat", keen_on="yes").outcome == "edge"
    assert FixedDice([4]).catch("cat", keen_on="yes").outcome == "nothing"
    # from a neighbouring place: -4, and never more than the edge
    r = FixedDice([20]).catch("cat", keen_on="yes", from_neighbour=True)
    assert r.modifiers["from a neighbouring place"] == -4 and r.total == 21 and r.outcome == "edge"
    assert r.natural_20


def test_holding_and_naturals():
    r = FixedDice([1]).hold("cat")
    assert r.outcome == "reaction" and r.natural_1
    assert FixedDice([8]).hold("cat").outcome == "held"


def test_contest_higher_wins_and_close_is_partway():
    a, b = {"who": "cat", "stat": "nimbleness"}, {"who": "octopus", "stat": "perception"}
    assert FixedDice([15, 10]).contest(a, b)["winner"] == "cat"
    res = FixedDice([10, 11]).contest(a, b)
    assert res["outcome"] == "partway" and res["winner"] is None


def test_whereabouts_calling_doubles_and_draw_in_needs_closeness():
    counts = {"Porch": 0, "away": 0}
    for seed in range(2000):
        counts[vdice.Dice(seed, rules=TEST_RULES, characters={"cat": CAT}).whereabouts("cat", calling=["Porch"])] += 1
    assert 1.6 < counts["Porch"] / counts["away"] < 2.5
    with pytest.raises(ValueError, match="needs \\+1"):
        vdice.Dice(1, rules=TEST_RULES, characters={"cat": CAT}).draw_in("cat", "axolotl")
    assert isinstance(vdice.Dice(1, rules=TEST_RULES, characters={"cat": CAT}).draw_in("cat", "octopus"), bool)


def test_same_seed_same_rolls_and_every_roll_is_logged(tmp_path):
    def night(seed):
        d = vdice.Dice(seed, rules=TEST_RULES, characters={"cat": CAT, "octopus": CAT})
        d.mood("cat", {"calm": 1, "wary": 1})
        d.evening_order(["cat", "octopus", "inkblob"])
        d.catch("cat", keen_on="somewhat")
        d.attempt("cat", "wits", "hard")
        d.turn("h1")
        return d
    a, b = night(42), night(42)
    assert a.log == b.log
    assert [e["seq"] for e in a.log] == [1, 2, 3, 4, 5]
    path = tmp_path / "rolls.json"
    a.save(path)
    import json
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["seed"] == 42 and len(saved["rolls"]) == 5


def test_mood_roll_matches_the_earlier_helper():
    weights = {"calm": 3, "sleepy": 1, "never": 0}
    for seed in range(50):
        assert vdice.Dice(seed, rules=TEST_RULES).mood("cat", weights)["mood"] == \
            vdice.roll_mood(weights, None, random.Random(seed))["mood"]

"""One creature honestly getting another wrong (tools/venus_misreading.py)."""
import sys
from collections import Counter
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import venus_dice as vdice  # noqa: E402
import venus_misreading as vmis  # noqa: E402
import venus_narrator as narrator  # noqa: E402
import venus_sheets as sheets  # noqa: E402
from test_between_residents import pair  # noqa: E402


def drawn(leans_listener=None, leans_speaker=None, earlier="a curled tail", normal=("Tails talk.",), n=4000, **also):
    who = pair(0, 2)
    who["bo"]["misreading"] = {"normal_for_me": list(normal), "leans": leans_listener or {}} if normal else {"leans": leans_listener or {}}
    who["ada"]["misreading"] = {"leans": leans_speaker or {}}
    dice = vdice.Dice(5, characters=who)
    roll = vdice.Roll(kind="signalling", who="ada", stat="rapport", natural=4, outcome="partway, or at a price")
    return [vmis.choose(dice, roll, who, "ada", "bo", earlier, **also) for _ in range(n)]


@pytest.mark.parametrize("outcome, astray", [("works", False), ("critical success", False), ("critical failure", False),
                                             ("partway, or at a price", True), ("goes differently", True)])
def test_partway_is_enough_to_go_astray(outcome, astray):
    """Between housemates every unclear roll is `partway`, so waiting for anything worse would mean never."""
    who = pair(0, 2)
    roll = vdice.Roll(kind="signalling", who="ada", stat="rapport", natural=5, outcome=outcome)
    assert bool(vmis.choose(vdice.Dice(1, characters=who), roll, who, "ada", "bo", None)) is astray


def test_a_creature_leans_its_own_way_and_can_still_surprise():
    counts = Counter(x["mechanic"] for x in drawn({"details_without_the_whole": 6}))
    assert counts.most_common(1)[0][0] == "details_without_the_whole"
    assert set(counts) == set(sheets.MECHANICS) - {"sure_it_landed"}


def test_only_what_can_happen_here_comes_up():
    assert not {"the_wrong_moment", "what_is_normal_for_me"} & {x["mechanic"] for x in drawn(earlier=None, normal=(), n=500)}
    leans = {"effect_without_a_cause": 6}   # but nobody wonders whose answer it is when they have just reached out
    assert "effect_without_a_cause" in {x["mechanic"] for x in drawn(leans, n=500)}
    assert "effect_without_a_cause" not in {x["mechanic"] for x in drawn(leans, n=500, answered=True)}


def test_being_sure_it_landed_follows_the_one_who_signalled():
    def share(leans):
        return sum(x["sure_it_landed"] for x in drawn(leans_speaker=leans)) / 4000
    assert share({"sure_it_landed": 6}) > 0.6 > 0.35 > share({})


def test_a_small_thing_can_be_taken_for_something_else():
    """The creature is given what it felt, and sometimes what it takes for granted. What it really was is only saved."""
    import venus_voice as vvoice

    pond = {"misreading": {"normal_for_me": ["A stir means company."]}, "passing": {"chance": 0.4, "senses": [{"felt": "a stir", "was": "a pebble"}, {"felt": "a tug", "was": "a root"}]}}
    dice = vdice.Dice(5, characters={"x": pond})
    rolled = [vvoice.passing(dice, "x", pond, {}) for _ in range(4000)]
    passed = [r for r in rolled if r]
    assert abs(len(passed) / 4000 - 0.4) < 0.03 and all({"felt", "was"} <= set(r) for r in passed)
    assert abs(sum("normal_for_me" in r for r in passed) / len(passed) - 0.34) < 0.05
    assert vvoice.passing(dice, "x", {"misreading": pond["misreading"]}, {}) == vvoice.passing(dice, "x", {}, {}) == {}


def test_a_thing_caught_faintly_goes_astray_the_way_this_creature_leans():
    """June: a faint catch can bring in a mechanic. A slip of the body and being sure it landed need somebody who signalled."""
    sheet = {"misreading": {"normal_for_me": ["A stir means company."], "leans": {"busy_so_it_is_missed": 6}}}
    dice = vdice.Dice(5, characters={"x": sheet})
    drawn = [vmis.choose_thing(dice, "x", sheet, "an older glint", busy=True) for _ in range(6000)]
    astray = [x["mechanic"] for x in drawn if x]
    assert abs(len(astray) / 6000 - 0.34) < 0.03 and set(astray) == set(vmis.THINGS)
    assert abs(astray.count("busy_so_it_is_missed") / len(astray) - 7 / 12) < 0.05
    assert {x["given_instead"] for x in drawn if x and x["mechanic"] == "the_wrong_moment"} == {"an older glint"}
    bare = {x["mechanic"] for x in (vmis.choose_thing(dice, "x", {}, None, busy=False) for _ in range(2000)) if x}
    assert bare == {"effect_without_a_cause", "details_without_the_whole", "body_first"}   # nothing older, nothing else holding it, no fact on its sheet


@pytest.mark.parametrize("place, eligible", [("dock", True), ("shore", False)])
def test_an_earlier_glimpse_only_returns_where_it_was_had(place, eligible):
    state = {"place": place, "met_things": {"h1": {"place": "dock", "text": "an older glint"}}}
    earlier = narrator._earlier_thing(state, "h1")

    class ChooseWrongMoment:
        rules = {"misreading_things": {"chance": 1}}

        def _pick(self, kind, who, weights):
            if kind == "a thing misread":
                return "yes"
            assert ("the_wrong_moment" in weights) is eligible
            return "the_wrong_moment" if eligible else "body_first"

    result = vmis.choose_thing(ChooseWrongMoment(), "x", {}, earlier, busy=False)
    if eligible:
        assert result == {"mechanic": "the_wrong_moment", "given_instead": "an older glint"}
    else:
        assert earlier is None and result["mechanic"] == "body_first"

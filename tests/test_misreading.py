"""One creature honestly getting another wrong (tools/venus_misreading.py)."""
import sys
from collections import Counter
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import venus_dice as vdice  # noqa: E402
import venus_misreading as vmis  # noqa: E402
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
    rolled = [vvoice.passing(dice, "x", pond, False, {}) for _ in range(4000)]
    passed = [r for r in rolled if r]
    assert abs(len(passed) / 4000 - 0.4) < 0.03 and all({"felt", "was"} <= set(r) for r in passed)
    assert abs(sum("normal_for_me" in r for r in passed) / len(passed) - 0.34) < 0.05
    plain = {"misreading": {"normal_for_me": ["A stir means company."]}}
    assert not vvoice.passing(dice, "x", plain, False, {}) and any(vvoice.passing(dice, "x", plain, True, {}) for _ in range(30))   # a faint catch is enough
    assert vvoice.passing(dice, "x", {}, True, {}) == {}

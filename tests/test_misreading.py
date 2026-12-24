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


def drawn(leans_listener=None, leans_speaker=None, earlier="a curled tail", normal=("Tails talk.",), n=4000):
    who = pair(0, 2)
    who["bo"]["misreading"] = {"normal_for_me": list(normal), "leans": leans_listener or {}} if normal else {"leans": leans_listener or {}}
    who["ada"]["misreading"] = {"leans": leans_speaker or {}}
    dice = vdice.Dice(5, characters=who)
    roll = vdice.Roll(kind="signalling", who="ada", stat="rapport", natural=4, outcome="partway, or at a price")
    return [vmis.choose(dice, roll, who, "ada", "bo", earlier) for _ in range(n)]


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
    assert set(counts) == set(sheets.MECHANICS) - {"sure_it_landed", *vmis.NOT_YET}


def test_only_what_can_happen_here_comes_up():
    assert not {"the_wrong_moment", "what_is_normal_for_me"} & {x["mechanic"] for x in drawn(earlier=None, normal=(), n=500)}


def test_being_sure_it_landed_follows_the_one_who_signalled():
    def share(leans):
        return sum(x["sure_it_landed"] for x in drawn(leans_speaker=leans)) / 4000
    assert share({"sure_it_landed": 6}) > 0.6 > 0.35 > share({})

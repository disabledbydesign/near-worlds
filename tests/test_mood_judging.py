"""The mood a creature is in by now, named by the Narrator before it judges, and which way it bears on a roll."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import pytest  # noqa: E402
import venus_dice as vdice  # noqa: E402
import venus_narrator as vnarr  # noqa: E402

MOOD = {"name": "playful", "good_at": "quick turns", "poor_at": "sitting still", "_mood": True}
CAT = {"stats": {"nerve": {"value": 0, "good_at": [], "poor_at": []}}}


def test_the_narrator_says_which_way_a_mood_bears():
    with_ = lambda bears: vnarr.with_mood([], {"mood_bears": bears}, [MOOD])
    assert [with_(b) for b in ("helps", "gets_in_the_way", "neither", None)] == [["quick turns"], ["sitting still"], [], []]
    assert vnarr.with_mood(["quick turns"], {"mood_bears": "helps"}, [MOOD]) == ["quick turns"]
    assert vnarr.with_mood([], {"mood_bears": "helps"}, []) == []


def test_a_moods_bare_name_never_picks_a_side_for_it():
    assert vdice.find_applies(CAT, "nerve", ["sitting still"], [MOOD])[0].kind == "poor_at"
    with pytest.raises(ValueError):
        vdice.find_applies(CAT, "nerve", ["playful"], [MOOD])
    only = {"name": "tired", "poor_at": "long efforts"}
    assert vdice.find_applies(CAT, "nerve", ["tired"], [only])[0].kind == "poor_at"

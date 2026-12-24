"""Worn words rest, so that they don't go round from evening to evening (tools/venus_words.py)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import venus_narrator as vnarr  # noqa: E402
import venus_words as vw  # noqa: E402


def test_a_word_rests_once_it_has_coloured_enough_lines():
    resting = vw.Resting(most=2)
    lines = [resting.line(t) for t in ("A heavy lid.", "A heavy bell.", "A heavy, muffled thud.", "The lid is heavy.")]
    assert lines == ["A heavy lid.", "A heavy bell.", "A muffled thud.", "The lid is heavy."]   # the last can't lose it and stay whole
    assert resting.lifted == [{"was": "A heavy, muffled thud.", "now": "A muffled thud."}]
    assert resting.line(None) is None and resting.fields({"what": None, "other": 3}, "what", "gone") == {"what": None, "other": 3}


def test_a_feeling_copied_from_somebody_else_is_not_worn_as_ones_own():
    frame = "A grinding has left your edges quivering."
    conds = {"unsettled": {"frame": "Something unsettled you earlier.", "poor_at": "composure"}}
    copied = vnarr._in_its_own_words({"name": "unsettled", "frame": frame, "good_at": None, "poor_at": "calm"}, [None, frame])
    assert vnarr._with_standing_condition(copied, conds, {"unsettled": "unsettled"})["frame"] == "Something unsettled you earlier."
    own = {"name": "unsettled", "frame": "Your fur won't lie flat."}
    assert vnarr._in_its_own_words(own, [frame]) is own

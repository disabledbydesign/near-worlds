"""Being understood by another resident: everyone rolls, closeness helps, and nobody is perfectly understood."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import venus_dice as vdice  # noqa: E402
import venus_narrator as vnarr  # noqa: E402

CLEAR = ("critical success", "works, with something extra", "works")


def pair(rapport: int, closeness: int | None, **more) -> dict:
    stats = {s: {"value": 0} for s in ("perception", "nimbleness", "wits", "nerve")} | {"rapport": {"value": rapport}}
    return {"ada": {"stats": stats, "relationships": {} if closeness is None else {"bo": {"closeness": closeness, **more}}},
            "bo": {"stats": stats, "relationships": {}}}


def unclear(rapport: int, closeness: int | None, known_well: bool = False) -> float:
    """The exact share of unclear signals: every face of the die, once."""
    dice = vdice.Dice(1, characters=pair(rapport, closeness))
    faces = []
    for face in range(1, 21):
        dice.d20 = lambda face=face: face
        faces.append(dice.signal("ada", "bo", known_well=known_well).outcome not in CLEAR)
    return sum(faces) / 20


def test_close_friends_sometimes_miss_each_other():
    assert [unclear(r, 2) for r in (0, 1, 3)] == [0.30, 0.25, 0.15]


def test_each_step_of_closeness_helps_until_the_floor():
    odds = [unclear(0, c, known_well=True) for c in (-2, -1, 0, 1, 2, 3)]
    assert odds == sorted(odds, reverse=True) and len(set(odds)) == 6
    assert unclear(3, 3) == unclear(6, 3) == 0.10   # nobody is ever perfectly understood


def test_strangers_are_harder_to_read_than_friends():
    assert unclear(0, None) > unclear(0, 1) > unclear(0, 2)


@pytest.mark.parametrize("more, known_well", [({"group": "housemate"}, True), ({"ways": ["a shared blink"]}, True), ({}, False)])
def test_no_relationship_skips_the_roll(more, known_well):
    summary, _, known = vnarr._exchange_relationship(pair(0, 3, **more), "ada", "bo")
    assert known is known_well and "roll" not in summary


def test_what_a_sheet_says_always_bears_changes_the_odds_of_being_understood():
    who = pair(0, None)
    who["ada"]["stats"]["rapport"]["poor_at"] = ["being understood"]
    who["ada"]["rolls"] = {"being_understood": ["being understood"]}
    dice = vdice.Dice(1, characters=who)
    clear = 0
    for face in range(1, 21):
        dice.d20 = lambda face=face: face
        clear += dice.signal("ada", "bo", applies=vnarr.always_bears(who["ada"], "being_understood")).outcome in CLEAR
    assert clear / 20 == 0.40 and 1 - unclear(0, None) == pytest.approx(0.50)   # June: strangers even odds
    assert vnarr.always_bears(who["bo"], "startled") == []


@pytest.mark.parametrize("zone, moving, doing", [("dry", False, "still"), ("dry", True, "moving"), (None, False, "still"), ("open_water", False, "floating"),
                                                 ("underwater", False, "on_the_bed"), ("open_water", True, "swimming"), ("underwater", True, "swimming")])
def test_what_a_body_is_at(zone, moving, doing):
    assert vnarr.body_doing(zone, moving) == doing


def test_the_judge_says_what_bears_and_only_what_is_really_on_the_sheet_counts():
    ada = pair(1, None)["ada"]
    ada["stats"]["rapport"]["good_at"], ada["stats"]["nerve"]["poor_at"] = ["gentleness"], ["sudden things"]
    ada["rolls"] = {"startled": ["sudden things"]}
    mood = {"name": "joyful", "good_at": "winning others over", "poor_at": "staying guarded", "_mood": True}
    judged = {"on_being_understood": ["good at: gentleness", "made up"], "mood_on_being_understood": "helps", "on_staying_steady": [], "mood_on_staying_steady": "gets_in_the_way"}
    assert vnarr.bearing_in_meeting(ada, "being_understood", judged, [mood]) == ["gentleness", "winning others over"]
    assert vnarr.bearing_in_meeting(ada, "startled", judged, [mood]) == ["sudden things", "staying guarded"]
    assert vnarr.bearing_in_meeting(ada, "startled", None, []) == ["sudden things"] and vnarr.bearing(ada, "perception", None, []) == []


def test_the_judge_is_asked_about_every_roll_code_makes():
    props = vnarr.judge_schema(["ada", "bo"], ["A Hum"], ["The Dock"], ["calm"])["properties"]
    meeting = props["exchanges"]["items"]["properties"]["what_bears"]["items"]["properties"]
    assert {"on_being_understood", "mood_on_being_understood", "on_staying_steady", "mood_on_staying_steady"} < set(meeting)
    assert {"a_applies", "a_mood_bears", "b_applies", "b_mood_bears"} < set(props["contests"]["items"]["properties"])
    assert {"applies", "mood_bears"} < set(props["keen_on"]["items"]["properties"])


def test_venus_rarely_reaches_anyone_and_what_is_shared_after_takes_the_ordinary_roll():
    odds, plain, sharing = [], [], []
    for closeness in (None, 1, 2, 3):
        who = pair(0, closeness)
        who["ada"]["stats"]["rapport"]["poor_at"] = ["being understood"]
        dice, clear = vdice.Dice(1, characters=who), 0
        for first in range(1, 21):
            for second in range(1, 21):
                faces = iter((first, second))
                dice.d20 = lambda: next(faces)
                clear += dice.venus_reaches("ada", applies=["being understood"]).outcome == "reached"
        odds.append(round(clear / 400, 4))
        for out, more in ((plain, {}), (sharing, {"mystery": "A true thing."})):
            faces = iter(range(1, 21))
            dice.d20 = lambda: next(faces)
            out.append(sum(dice.signal("ada", "bo", applies=["being understood"], **more).outcome in CLEAR for _ in range(20)))
    assert odds == [0.0625] * 4   # about 6% a turn, whoever is near
    assert plain == sharing and dice.log[-1]["kind"] == "signalling"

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

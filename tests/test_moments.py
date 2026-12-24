"""The second roll: what kind of moment something becomes."""
import re
import sys
from collections import Counter
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import venus_dice as vdice  # noqa: E402
import venus_moments as vmom  # noqa: E402
import venus_sheets as vs  # noqa: E402

LINES = {"a": "A.", "b": "B.", "c": "C.", "d": "D."}


def rolls(sheet, n=6000, lines=LINES):
    dice, used = vdice.Dice(8, characters={"x": sheet}), {}
    return [vmom.roll(dice, "x", "read", sheet, used, lines) for _ in range(n)]


def test_most_moments_stay_plain_and_the_rest_take_turns():
    out = rolls({})
    assert abs(sum(r is None for r in out) / len(out) - 0.6) < 0.03
    kinds = [r["kind"] for r in out if r]
    assert set(kinds) == set(LINES) and all(a != b for a, b in zip(kinds, kinds[1:]))   # one that came up rests
    assert max(Counter(kinds).values()) < 1.2 * min(Counter(kinds).values())


def test_a_sheet_leans_and_a_cut_line_is_gone():
    leaning = Counter(r["kind"] for r in rolls({"moments": {"read": {"a": 6}}}) if r)
    assert leaning["a"] > 1.25 * leaning["b"]
    assert {r["kind"] for r in rolls({}, lines={"b": "B."}) if r} == {"b"} and set(rolls({}, 50, {})) == {None}


def test_the_written_kinds():
    tried, read, scattered = vmom.kinds("tried"), vmom.kinds("read"), vmom.kinds("read", gathers=True)
    assert tried and set(read) == set(scattered)
    assert not any(re.search(r"\b(you|your|I|me|my)\b", line, re.I) for line in scattered.values())
    vs.check("x", {"moments": {"read": {next(iter(read)): 2}}})
    with pytest.raises(ValueError, match="is not one of"):
        vs.check("x", {"moments": {"tried": {"explodes": 1}}})


def test_nobody_joins_in_where_nobody_is():
    assert "someone_joins" in vmom.kinds("tried") and "someone_joins" not in vmom.kinds("tried", alone=True)

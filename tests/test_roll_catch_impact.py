import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from venus_narrator import _render_roll_summary_tables


@pytest.mark.parametrize(
    "astray,notice,expected",
    [
        ({"happening_id": "h1", "mechanic": "busy_so_it_is_missed"}, None,
         "Missed: something else had all of its attention."),
        ({"happening_id": "h2", "mechanic": "busy_so_it_is_missed"}, None, "No notice recorded."),
        ({"happening_id": "h1", "mechanic": "body_first"}, None, "No notice recorded."),
        (None, None, "No notice recorded."),
        ({"happening_id": "h1", "mechanic": "busy_so_it_is_missed"},
         {"happening": "rain", "number": 1, "text": "A sound."}, "A sound."),
    ],
)
def test_catch_impact_uses_the_saved_round_card(astray, notice, expected):
    ep = {
        "active_residents": ["cat"],
        "residents": {"cat": {"resident_episode_transcript": [
            {"turn_id": "round-1", "card": {"thing_astray": astray}}
        ]}},
        "rounds": [{"catching": {"cat": [{"happening": "rain", "happening_id": "h1"}]},
                    "notices": {"cat": [notice] if notice else []}}],
    }
    roll = {"kind": "catch", "who": "cat", "outcome": "edge", "inputs": {"what": "rain"}}
    rendered = "\n".join(_render_roll_summary_tables(ep, [roll]))
    assert expected in rendered


def test_catch_with_nothing_is_still_reported_as_withheld():
    ep = {"active_residents": ["cat"], "residents": {"cat": {}},
          "rounds": [{"catching": {"cat": [{"happening": "rain", "happening_id": "h1"}]}}]}
    roll = {"kind": "catch", "who": "cat", "outcome": "nothing", "inputs": {"what": "rain"}}
    assert "Withheld silently" in "\n".join(_render_roll_summary_tables(ep, [roll]))

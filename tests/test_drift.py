"""A creature whose sheet has `[drift]` can be carried somewhere it did not choose to go."""
import sys
import tomllib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import config
import venus_context as vctx
import venus_dice
import venus_memory as vm

JELLYFISH = Path(config.REPO).parent / "venusian-currents" / "worldbuilding" / "characters" / "jellyfish.toml"


def test_a_roll_decides_whether_the_water_carries_it_and_where():
    dice = venus_dice.Dice(seed=7)
    assert dice.drift("jellyfish", "The Deep", [], 1, 1, 1) is None
    assert dice.drift("jellyfish", "The Deep", ["The Grotto"], 1, 1, 21) is None
    assert dice.drift("jellyfish", "The Deep", ["The Grotto"], 1, 1, 1) == "The Grotto"
    carried = [dice.drift("jellyfish", "The Deep", ["The Grotto"], 1, n, 16) for n in range(400)]
    assert 0.15 < sum(map(bool, carried)) / len(carried) < 0.35
    again = venus_dice.Dice(seed=7)
    assert carried == [again.drift("jellyfish", "The Deep", ["The Grotto"], 1, n, 16) for n in range(400)]


def test_the_jellyfish_sheet_says_how_often():
    assert tomllib.loads(JELLYFISH.read_text())["drift"]["needs"] == 16


def test_a_body_in_parts_is_never_said_to_have_wandered_as_you(monkeypatch):
    monkeypatch.setattr(vctx.resident_map, "newly_wandered_words", lambda character, place: "cool dark water.")
    sheet = tomllib.loads(JELLYFISH.read_text())
    assert vctx.place_label(sheet, "The Grotto") == "the unnamed stretch drifted into (cool dark water)"
    assert vctx.place_label({}, "The Grotto") == "the unnamed stretch you wandered into (cool dark water)"


def test_a_meeting_is_remembered_with_what_was_wondered():
    record = vm.exchange_record(1, "cat", exchange_id="x", place="The Dock", with_who="Octopus",
                                beats=[{"other_did": "An arm lifts.", "i_read": "A greeting.", "i_wondered": "Is it warm?", "i_did": "I sniff."}])
    assert "How I took it: A greeting. What I wondered: Is it warm? I responded: I sniff." in record["text"]

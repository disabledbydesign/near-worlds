"""Synthetic tests for tools/venus_residents.py. No model is called."""
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import venus_residents as vr  # noqa: E402

SEED = """## 5. Places
1. **Indoors (The Study):** a room
2. **Porch:** eaves

---

## 6. Cast

### Core
* **The Cat** *(Indoors, Porch)*
  * A living shadow.
* **The Octopus** *(Underwater, and damp Indoors)*
  * Bridges the deep water and the house.

### Visitors
* **The Late-Night Moth** *(Porch, Study window)* — Rare visitor.
* **The Axolotl** *(Porch)* — Gentle.
* **The Jellyfish** *(Porch)* — Drifts.

---

## 7. Storytelling
"""
GUIDE = """## 4. Cast Identity

### Shadow Cat (Living-Shadow Identity)
- Melts into any dark background.

### Octopus (Redesign)
- Chromatophores.

---

## 5. Emotion Study
"""
PLACES = ["Indoors (The Study)", "Porch"]
HUM = {"name": "Hum", "carries": ["Weight"], "how_it_can_be_sensed": [
    {"from": "Porch", "what": "a low hum", "edge": "a buzz"},
    {"from": "Indoors (The Study)", "what": "the glass buzzes", "edge": "a tickle in the floor"}]}
SILT = {"name": "Silt", "carries": [], "how_it_can_be_sensed": [{"from": "Porch", "what": "a sour smell", "edge": "a smell"}]}


class Dice(random.Random):
    """A die that gives set rolls in order."""
    def __init__(self, rolls):
        super().__init__(0)
        self.rolls = list(rolls)

    def randint(self, a, b):
        return self.rolls.pop(0)

    def choice(self, seq):
        return seq[-1]


def test_cast_entries_are_verbatim_with_their_places():
    residents = vr.cast(SEED)
    assert list(residents) == ["The Cat", "The Octopus", "The Late-Night Moth", "The Axolotl", "The Jellyfish"]
    assert residents["The Cat"]["entry"] == "* **The Cat** *(Indoors, Porch)*\n  * A living shadow."
    assert vr.home_places(residents["The Octopus"]["zones"], PLACES) == ["Indoors (The Study)"]


def test_appearance_is_the_guide_section_verbatim():
    assert vr.appearance("The Cat", GUIDE) == "### Shadow Cat (Living-Shadow Identity)\n- Melts into any dark background."
    assert vr.appearance("The Octopus", GUIDE).endswith("- Chromatophores.")
    assert vr.appearance("The Axolotl", GUIDE) == ""


def test_arrival_tonight_or_not_yet():
    assert vr.arrival(HUM, {"Weight": "strong"}, Dice([6]))["arrives"]          # 6 + 2 = 8
    assert not vr.arrival(HUM, {"Weight": "faint"}, Dice([9]))["arrives"]       # 9 - 2 = 7
    assert vr.arrival(SILT, {}, Dice([4]), nights_waited=2)["arrives"]          # 4 + 4 = 8
    assert not vr.arrival(SILT, {}, Dice([1]), nights_waited=5)["arrives"]      # a natural 1


def test_unarrived_happenings_wait_then_sink():
    candidates = [(HUM, 0), (SILT, vr.SINKS_AFTER - 1)]
    waiting, sunk = vr.still_waiting(candidates, [{"arrives": False}, {"arrives": False}])
    assert waiting == [{"nights_waited": 1, "happening": HUM}] and sunk == [SILT]
    assert vr.still_waiting(candidates, [{"arrives": True}, {"arrives": True}]) == ([], [])


def test_perception_catches_fully_at_the_edge_or_misses():
    assert vr.perceive(3, False, Dice([9]))["caught"] == "full"     # 12
    assert vr.perceive(3, True, Dice([9]))["caught"] == "edge"      # 10, tired
    assert vr.perceive(0, False, Dice([5]))["caught"] == "missed"
    assert vr.perceive(-5, True, Dice([20]))["caught"] == "full"    # a natural 20


def test_places_reached_carry_full_and_edge_text():
    reaching = vr.reaching_places([HUM, SILT], {p: {} for p in PLACES})
    assert [i["happening"] for i in reaching["Porch"]] == ["Hum", "Silt"]
    assert reaching["Indoors (The Study)"] == [{"happening": "Hum", "what": "the glass buzzes", "edge": "a tickle in the floor"}]


def test_at_most_one_visitor_and_never_a_rare_happening():
    residents = vr.cast(SEED)
    reaching = vr.reaching_places([HUM], {p: {} for p in PLACES})
    rolls = vr.chance_visitors(residents, ["The Cat", "The Octopus"], PLACES, reaching, Dice([20, 20]))
    assert [r["resident"] for r in rolls] == ["The Axolotl", "The Jellyfish"]
    assert [r["visits"] for r in rolls] == [True, False]


def test_inputs_hold_the_night_but_not_the_happenings():
    system = vr.system_prompt("The Cat", "SEED TEXT", "ENTRY", "LOOK", {"perception": 3}, vr.FIRST_NIGHT)
    assert "You are the Cat" in system and "SEED TEXT" in system and "LOOK" in system and "perception +3" in system
    assert "{" not in system.replace("{}", "")
    evening = vr.evening_message({"venus_message": "Rose light.", "sky_and_weather": "Mist."}, True, PLACES, None)
    assert "Rose light." in evening and "You are tired tonight." in evening and "Indoors (The Study); Porch" in evening
    notice = vr.notice_message("Porch", ["The Octopus"], [{"number": 1, "text": "a buzz"}])
    assert "Also here: the Octopus." in notice and "1. a buzz" in notice and "Hum" not in notice


def test_unanswered_notices_are_flagged():
    result = vr.checks({"done_reason": "stop"}, 32768, {"notices": []}, [{"number": 1}])
    assert result["notices_unanswered"] == [1] and "notices_unanswered" in result["problems"]

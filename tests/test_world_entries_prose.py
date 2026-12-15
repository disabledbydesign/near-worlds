import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from venus_chronicler import render_world_entries_prose
from venus_cap_monitor import track_caps


def test_world_entries_audience_and_reach_quality():
    places = {"_reaches": {"sky": "the sky over the lake"},
              "Dock": {"reaches": [{"id": "sky", "quality": "direct"}]},
              "Study": {"reaches": [{"id": "sky", "quality": "through_window"}]}}
    entries = [
        {"text": "Light lingers.", "where": [{"type": "reach", "id": "sky"}]},
        {"text": "A mark remains.", "where": [{"type": "unknown", "id": "unknown"}]},
        {"text": "A promise hangs.", "where": []},
        {"text": "A ribbon trails.", "where": [{"type": "resident", "id": "cat"}]},
    ]
    diviner = render_world_entries_prose(entries, places, resident_names={"cat": "The Cat"})
    assert all(e["text"] in diviner for e in entries)
    assert "place unresolved" in diviner
    assert "carried by The Cat" in diviner
    narrator = render_world_entries_prose(entries, places, audience="narrator",
                                           active_places=["Study"], resident_places={"cat": "Study"},
                                           resident_names={"cat": "The Cat"})
    assert "Light lingers." in narrator and "through the window at Study" in narrator
    assert "A ribbon trails." in narrator and "carried by The Cat" in narrator
    assert "A mark remains." not in narrator and "A promise hangs." not in narrator


def test_world_entries_cap_warning_after_three_observations():
    ledger = {"world_state": {"world_entries": [{}] * 16}}
    for episode in range(1, 4):
        monitor, warnings = track_caps(ledger, ledger, {}, [], episode)
        ledger["cap_monitor"] = monitor
        assert bool(warnings) == (episode == 3)
    assert "world.world_entries" in warnings[0]


def test_world_entries_prose_skips_faded_and_merged():
    places = {"_reaches": {}, "Dock": {"reaches": []}}
    entries = [{"text": "Still here.", "where": [{"type": "place", "id": "Dock"}]},
               {"text": "Spent.", "where": [{"type": "place", "id": "Dock"}], "active": False}]
    for audience in ("diviner", "narrator"):
        out = render_world_entries_prose(entries, places, audience=audience, active_places=["Dock"])
        assert "Still here." in out and "Spent." not in out

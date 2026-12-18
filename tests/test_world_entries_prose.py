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


# G2: entries reach the Diviner and narrator with how long ago they were last seen.

def _world_episodes(count):
    return [{"id": f"episode-{n:03d}", "episode": n, "text": ""} for n in range(1, count + 1)]


def _cited(*episode_ids):
    return [{"episode_id": e, "experience": "seen"} for e in episode_ids]


def test_entry_age_counts_world_episodes_since_newest_experience():
    from venus_world_entries import entry_age_nights
    seq = _world_episodes(4)  # the episode being made is the fifth
    assert entry_age_nights({"experiences": _cited("episode-004")}, seq) == 1
    assert entry_age_nights({"experiences": _cited("episode-001", "episode-003")}, seq) == 2
    assert entry_age_nights({"experiences": _cited("episode-001")}, seq) == 4
    # The sequence decides, not the ID's number: a gap in numbering is not a night.
    gapped = [{"id": "episode-001", "episode": 1}, {"id": "episode-005", "episode": 5}]
    assert entry_age_nights({"experiences": _cited("episode-001")}, gapped) == 2
    # An ID missing from the sequence is placed by its number.
    assert entry_age_nights({"experiences": _cited("episode-003")}, gapped) == 1
    # Citing the episode being made counts as last night.
    assert entry_age_nights({"experiences": _cited("episode-005")}, seq) == 1
    # Legacy entries: no experiences, or nothing that can be placed.
    assert entry_age_nights({"text": "old"}, seq) is None
    assert entry_age_nights({"experiences": [{"episode_id": "", "experience": "?"}]}, seq) is None


def test_entry_age_suffix_wording_and_long_ago_threshold(monkeypatch):
    import config
    settings = {**config.continuity_settings(), "entry_age_long_ago_after": 10}
    monkeypatch.setattr(config, "continuity_settings", lambda: settings)
    places = {"_reaches": {}, "Dock": {"reaches": []}}
    seq = _world_episodes(20)
    entries = [
        {"text": "Fresh.", "where": [{"type": "place", "id": "Dock"}], "experiences": _cited("episode-020")},
        {"text": "Older.", "where": [{"type": "place", "id": "Dock"}], "experiences": _cited("episode-018")},
        {"text": "Ten.", "where": [], "experiences": _cited("episode-011")},
        {"text": "Eleven.", "where": [], "experiences": _cited("episode-010")},
        {"text": "Legacy.", "where": []},
    ]
    out = render_world_entries_prose(entries, places, world_episodes=seq)
    assert "Fresh. (Dock) (last seen last night)" in out
    assert "Older. (Dock) (last seen 3 nights ago)" in out
    assert "Ten. (last seen 10 nights ago)" in out
    assert "Eleven. (last seen long ago)" in out
    assert "Legacy." in out and "Legacy. (" not in out
    settings["entry_age_long_ago_after"] = 2
    assert "Older. (Dock) (last seen long ago)" in render_world_entries_prose(entries, places, world_episodes=seq)
    narrator = render_world_entries_prose(entries, places, audience="narrator", active_places=["Dock"], world_episodes=seq)
    assert "Fresh. (Dock) (last seen last night)" in narrator and "Ten." not in narrator


def test_entry_age_absent_without_episode_sequence_and_from_chronicler_inputs():
    from venus_world_entries import render_numbered_world_entries
    places = {"_reaches": {}, "Dock": {"reaches": []}}
    entries = [{"text": "Fresh.", "where": [{"type": "place", "id": "Dock"}], "experiences": _cited("episode-002")}]
    assert render_world_entries_prose(entries, places) == "Fresh. (Dock)"
    # The world Chroniclers' numbered list is rendered separately and carries no age.
    numbered = render_numbered_world_entries(entries)
    assert "last seen" not in numbered and "Fresh." in numbered

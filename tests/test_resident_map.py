import copy
import json
import sys
import tomllib
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import venus_resident_map as maps
import migrate_resident_maps as migrate


def test_baseline_migration_never_invents_visits_or_connections():
    result = maps.baseline_map("cat", ["a place"])
    assert result[0]["source"] == "seed"
    assert result[0]["knowledge"] == [] and result[0]["spatial_relationships"] == []
    assert result == maps.baseline_map("cat", ["a place"])


def test_live_18_place_sheets_pass_migration_preview(tmp_path, monkeypatch):
    context = migrate.context
    worldbuilding = context.config.story_paths()["worldbuilding"]
    if not worldbuilding.is_dir():
        pytest.skip("Configured live worldbuilding folder is absent; resident-map migration needs its character sheets")
    places = {name for name in context.load_places(worldbuilding) if not name.startswith("_")}
    assert len(places) == 18
    _, characters = context.load_characters(worldbuilding)
    preview = tmp_path / "preview"
    artifacts = {}

    def capture(path, text, **kwargs):
        assert path.parent == preview
        artifacts[path.name] = text

    monkeypatch.setattr(Path, "write_text", capture)
    assert migrate.preview(worldbuilding, preview) == len(characters) == 6
    manifest = json.loads(artifacts["manifest.json"])
    assert {entry["resident"] for entry in manifest["files"]} == characters.keys()
    for resident, character in characters.items():
        legacy = character["world"]["known_places"]
        assert legacy and set(legacy) <= places
        assert set(character.get("whereabouts", {})) - {"away"} <= places
        updated = tomllib.loads(artifacts[f"{resident}.after.toml"])
        migrated = updated["world"]["known_places"]
        assert [entry["place"] for entry in migrated] == legacy
        assert all(entry["spatial_relationships"] == [] for entry in migrated)


def test_simultaneous_append_and_distinct_revisions_preserve_sources():
    original = maps.baseline_map("cat", ["first", "second"])
    edits = {"append": [{"place": "rumor", "knowledge": [{"kind": "heard_of", "description": "Octopus told you of warmth.", "heard_from": "octopus", "episode_id": "episode-002"}], "spatial_relationships": []}],
             "revise": [{"replace": [1], "knowledge": {"append": [{"kind": "visited", "description": "You felt the floor.", "episode_id": "episode-002"}], "revise": []}},
                        {"replace": [2], "spatial_relationships": {"append": [{"kind": "guessed", "description": "Perhaps beyond first.", "other_place": "first", "episode_id": "episode-002"}], "revise": []}}]}
    before = copy.deepcopy(original)
    result, history = maps.apply_edits(original, edits, resident="cat", episode=2, allowed={"episode-002"}, known_residents={"octopus"})
    assert original == before
    assert [x["place"] for x in result] == ["first", "second", "rumor"]
    assert result[0]["id"] == before[0]["id"] and result[1]["spatial_relationships"][0]["kind"] == "guessed"
    assert result[2]["knowledge"][0]["heard_from"] == "octopus"
    assert all(item["episode_ids"] == ["episode-002"] for item in history)


def test_map_rejects_unknown_sources_and_unavailable_evidence():
    original = maps.baseline_map("cat", ["first"])
    edits = {"append": [{"place": "rumor", "knowledge": [{"kind": "heard_of", "description": "They told you.", "heard_from": "stranger", "episode_id": "episode-001"}], "spatial_relationships": []}], "revise": []}
    with pytest.raises(ValueError, match="source"):
        maps.apply_edits(original, edits, resident="cat", episode=2, allowed={"episode-001"}, known_residents={"octopus"})
    edits["append"][0]["knowledge"][0]["heard_from"] = None
    with pytest.raises(ValueError, match="unavailable"):
        maps.apply_edits(original, edits, resident="cat", episode=2, allowed={"episode-002"}, known_residents={"octopus"})


def test_merging_places_preserves_predecessor_item_lineage():
    old = maps.baseline_map("cat", ["one", "two"])
    for i, place in enumerate(old):
        place["knowledge"] = [{"id": f"observation-{i}", "kind": "visited", "description": f"visit {i}", "episode_id": "episode-001"}]
    edits = {"append": [], "revise": [{"replace": [1, 2], "place": "the same place", "episode_id": "episode-002", "knowledge": [{"kind": "familiar", "description": "The two names belong together.", "episode_id": "episode-002"}], "spatial_relationships": []}]}
    result, history = maps.apply_edits(old, edits, resident="cat", episode=2, allowed={"episode-002"}, known_residents=set())
    record = next(h for h in history if h["id"] == result[0]["knowledge"][0]["id"])
    assert set(record["parents"]) == {"observation-0", "observation-1"}
    assert next(h for h in history if h["id"] == result[0]["id"])["before"] == old


def test_spatial_deduplication_is_exact_local_and_idempotent():
    first, second = places = maps.baseline_map("cat", ["one", "two"])
    a = {"id": "a", "kind": "visited", "description": "You climbed uphill.",
         "other_place": "two", "experiences": [{"episode_id": "episode-001", "experience": "Wet paws."}]}
    b = dict(a, id="b", experiences=[{"episode_id": "episode-002", "experience": "Dry paws."}])
    different = dict(a, id="c", description="You climbed a slope.")
    first["spatial_relationships"] = [a, different, b]
    second["spatial_relationships"] = [dict(a, id="d")]
    second_before = copy.deepcopy(second)
    history = maps.dedupe_spatial_relationships(places)
    assert [item["id"] for item in first["spatial_relationships"]] == ["a", "c"]
    assert first["spatial_relationships"][0]["experiences"] == a["experiences"] + b["experiences"]
    assert history[0]["before"] == [a, b] and history[0]["parents"] == ["a", "b"]
    assert second == second_before
    assert maps.dedupe_spatial_relationships(places) == []

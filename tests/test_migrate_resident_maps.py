"""Migration is reviewable, conflict-checked, and exercised only on copies."""
import shutil
import sys
import tomllib
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import migrate_resident_maps as migration
import config


def test_preview_and_apply_preserve_recorded_names_without_inventing_routes(tmp_path):
    wb = tmp_path / "worldbuilding"
    shutil.copytree(config.story_paths()["worldbuilding"] / "characters", wb / "characters")
    target = wb / "characters" / "cat.toml"
    original = target.read_text(encoding="utf-8")
    old = tomllib.loads(original)["world"]
    output = tmp_path / "preview"
    assert migration.preview(wb, output) > 0
    assert target.read_text(encoding="utf-8") == original
    assert "No visits, descriptions, or connections are assumed" in (output / "REVIEW.md").read_text(encoding="utf-8")
    migration.apply(wb, output)
    new = tomllib.loads(target.read_text(encoding="utf-8"))["world"]
    assert [item["place"] for item in new["known_places"]] == old["known_places"]
    assert new.get("knowledge") == old.get("knowledge")
    assert all(item["knowledge"] == [] and item["spatial_relationships"] == [] for item in new["known_places"])
    assert (output / "cat.before.toml").read_text(encoding="utf-8") == original
    with pytest.raises(ValueError, match="changed since preview"):
        migration.apply(wb, output)

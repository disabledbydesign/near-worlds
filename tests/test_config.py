"""Tests for tools/config.py story-root resolution."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import config  # noqa: E402


def _make_repo(parent: Path, name: str = "near-worlds") -> Path:
    repo = parent / name
    repo.mkdir()
    (repo / "config.toml").write_text(
        '[story]\nroot = "../world"\nworldbuilding = "worldbuilding"\nstory = "story"\nepisodes = "episodes"\n',
        encoding="utf-8",
    )
    return repo


def test_story_paths_uses_default_world_when_present(tmp_path, monkeypatch):
    repo = _make_repo(tmp_path)
    world = tmp_path / "world"
    world.mkdir()
    (tmp_path / "venusian-currents").mkdir()
    monkeypatch.setattr(config, "REPO", repo)
    assert config.story_paths()["root"] == world.resolve()


def test_story_paths_falls_back_to_venusian_currents_without_renaming(tmp_path, monkeypatch):
    repo = _make_repo(tmp_path, name="near-worlds")
    vc = tmp_path / "venusian-currents"
    vc.mkdir()
    monkeypatch.setattr(config, "REPO", repo)
    paths = config.story_paths()
    assert paths["root"] == vc.resolve()
    assert paths["worldbuilding"] == (vc / "worldbuilding").resolve()


def test_story_paths_respects_local_override_even_when_missing(tmp_path, monkeypatch):
    repo = _make_repo(tmp_path)
    (tmp_path / "venusian-currents").mkdir()
    (repo / "config.local.toml").write_text('[story]\nroot = "../custom-world"\n', encoding="utf-8")
    monkeypatch.setattr(config, "REPO", repo)
    assert config.story_paths()["root"] == (tmp_path / "custom-world").resolve()

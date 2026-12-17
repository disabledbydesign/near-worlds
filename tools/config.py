"""Where the story folders are. All machinery should get its paths from here.

    python tools/config.py      # show the folders in use

Reads config.toml, then config.local.toml on top of it. Needs Python 3.11+.
"""
import os
import tomllib
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
FOLDERS = ("worldbuilding", "story", "episodes")
PERSPECTIVE_MODES = frozenset(("multinatural", "situated_knowledge"))


def validate_perspective_mode(mode: str) -> str:
    if not isinstance(mode, str) or mode not in PERSPECTIVE_MODES:
        raise ValueError(f"Invalid perspective_mode {mode!r}; expected multinatural or situated_knowledge")
    return mode


def perspective_mode() -> str:
    return validate_perspective_mode(_merged_section("story").get("perspective_mode", "multinatural"))


def _merged_section(section: str) -> dict:
    """Read a table from config.toml, overlaid with config.local.toml if present."""
    settings = {}
    for name in ("config.toml", "config.local.toml"):
        path = REPO / name
        if path.exists():
            with path.open("rb") as file:
                settings.update(tomllib.load(file).get(section, {}))
    return settings


def story_paths():
    """Return {"root": Path, "worldbuilding": Path, "story": Path, "episodes": Path}."""
    settings = _merged_section("story")
    root = (REPO / Path(settings["root"]).expanduser()).resolve()
    paths = {"root": root}
    for folder in FOLDERS:
        paths[folder] = (root / Path(settings[folder]).expanduser()).resolve()
    return paths


def embedding_settings() -> dict:
    """Return merged [embeddings] config with resolved cache_dir Path."""
    defaults = {
        "model": "nomic-embed-text",
        "url": "http://localhost:11434/api/embed",
        "num_gpu": 0,
        "min_score": 0.35,
        "max_items": 3,
        "max_chars": 1500,
        "cache_dir": "private/memory-cache",
    }
    settings = {**defaults, **_merged_section("embeddings")}
    settings["cache_dir"] = (REPO / Path(settings["cache_dir"])).resolve()
    return settings


def memory_settings() -> dict:
    """Return merged [memory] config: how a turn recalls earlier nights."""
    return {"mode": "search", "recent_count": 3, **_merged_section("memory")}


def continuity_settings() -> dict:
    """The shared recent-journal and Chronicler episode window."""
    settings = {"recent_episodes": 3, "growth_verification_calls": 3, "diviner_conflict_policy": "log_only", "narrator_conflict_policy": "log_only", **_merged_section("continuity")}
    for key, allowed in (("diviner_conflict_policy", ("log_only", "reconsider")), ("narrator_conflict_policy", ("log_only",))):
        if settings[key] not in allowed:
            raise ValueError(f"[continuity].{key} must be one of {', '.join(allowed)}")
    count = settings["recent_episodes"]
    if not isinstance(count, int) or isinstance(count, bool) or count < 1:
        raise ValueError("[continuity].recent_episodes must be a positive integer")
    reviews = settings["growth_verification_calls"]
    if not isinstance(reviews, int) or isinstance(reviews, bool) or reviews < 1:
        raise ValueError("[continuity].growth_verification_calls must be a positive integer")
    return settings


PHENOMENON_FADE_ENV = "VENUS_PHENOMENON_FADE"


def world_entries_settings() -> dict:
    """Merged [world_entries] config (G6). ``VENUS_PHENOMENON_FADE`` overrides the
    phenomenon fade span for one run, so replays can compare spans from one commit."""
    settings = {"phenomenon_fade_after_unseen": 2, **_merged_section("world_entries")}
    override = os.environ.get(PHENOMENON_FADE_ENV)
    if override is not None and override.strip():
        try:
            settings["phenomenon_fade_after_unseen"] = int(override)
        except ValueError:
            raise ValueError(f"{PHENOMENON_FADE_ENV} must be a positive integer, not {override!r}") from None
    span = settings["phenomenon_fade_after_unseen"]
    if not isinstance(span, int) or isinstance(span, bool) or span < 1:
        raise ValueError("[world_entries].phenomenon_fade_after_unseen must be a positive integer")
    return settings


if __name__ == "__main__":
    for key, path in story_paths().items():
        print(f"{key:14}{path}{'' if path.is_dir() else '  (missing)'}")

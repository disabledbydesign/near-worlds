"""Where the story folders are. All machinery should get its paths from here.

    python tools/config.py      # show the folders in use

Reads config.toml, then config.local.toml on top of it. Needs Python 3.11+.
"""
import tomllib
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
FOLDERS = ("worldbuilding", "story", "episodes")


def story_paths():
    """Return {"root": Path, "worldbuilding": Path, "story": Path, "episodes": Path}."""
    settings = {}
    for name in ("config.toml", "config.local.toml"):
        path = REPO / name
        if path.exists():
            with path.open("rb") as file:
                settings.update(tomllib.load(file).get("story", {}))
    root = (REPO / Path(settings["root"]).expanduser()).resolve()
    paths = {"root": root}
    for folder in FOLDERS:
        paths[folder] = (root / Path(settings[folder]).expanduser()).resolve()
    return paths


if __name__ == "__main__":
    for key, path in story_paths().items():
        print(f"{key:14}{path}{'' if path.is_dir() else '  (missing)'}")

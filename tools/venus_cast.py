"""What each creature is, read from its sheet, for the code that has to treat some of them differently.

No creature is named here or anywhere the engine decides something. A sheet may say these things outright in a [nature] table:
  knows_only_the_deep   nothing from above the water ever reaches it
  sends_signals         its journal may send something up to the sky, and an answer may wait for it while it is away
  takes_shapes          it keeps a list of the forms it can take (`[body] form_vocabulary`)
A sheet without the table is read from what it already holds: where it may be found, and whether it keeps forms.
Whoever has no [whereabouts] table lives in the house and is there every evening; the others come and go.
"""
from __future__ import annotations

import tomllib

import config

DEEP = "The Deep"
NATURE = ("knows_only_the_deep", "sends_signals", "takes_shapes")
_known: dict[str, dict[str, bool]] = {}


def nature_of(sheet: dict) -> dict[str, bool]:
    said, found = sheet.get("nature") or {}, set(sheet.get("whereabouts") or {}) - {"away"}
    deep = said.get("knows_only_the_deep", found == {DEEP})
    return {"knows_only_the_deep": deep, "sends_signals": said.get("sends_signals", deep),
            "takes_shapes": said.get("takes_shapes", "form_vocabulary" in (sheet.get("body") or {})),
            "lives_here": not sheet.get("whereabouts")}


def learn(characters: dict[str, dict]) -> None:
    """Remember a loaded cast, so that code holding only an id can ask."""
    _known.update({rid: nature_of(sheet) for rid, sheet in characters.items()})


def _nature(rid: str | None) -> dict[str, bool]:
    if rid and rid not in _known:   # nobody has loaded a cast yet: read the sheet from the story folder
        path = config.story_paths()["worldbuilding"] / "characters" / f"{rid}.toml"
        _known[rid] = nature_of(tomllib.loads(path.read_text(encoding="utf-8"))) if path.is_file() else {}
    return _known.get(rid or "", {})


def knows_only_the_deep(rid: str | None) -> bool:
    return _nature(rid).get("knows_only_the_deep", False)


def sends_signals(rid: str | None) -> bool:
    return _nature(rid).get("sends_signals", False)


def takes_shapes(rid: str | None) -> bool:
    return _nature(rid).get("takes_shapes", False)


def lives_here(rid: str | None) -> bool:
    return _nature(rid).get("lives_here", False)


def signaller(ids) -> str | None:
    """The one among these who sends signals, if any."""
    return next((rid for rid in ids if sends_signals(rid)), None)

"""What kind of moment something becomes, beside how well it went.

A roll already says how well a thing goes. A second one here says what sort of turn it takes, and any sort can come with
any result, so the dice open a range instead of a scale from bad to good. Plain is the commonest, or every moment would
become an event. A kind rests once it has come up.

The kinds and their wording are in prompts/moments.toml: cut a line there and that kind stops happening. A sheet may lean
toward some ([moments] tried / read). No creature is named here.
"""
from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Any

MOMENTS_FILE = Path(__file__).resolve().parents[1] / "prompts" / "moments.toml"
PLAIN = "plain"


def kinds(which: str, gathers: bool = False, alone: bool = False, path: Path | None = None) -> dict[str, str]:
    """`tried`: when a creature attempts something (for the Narrator). `read`: when it takes in another's gesture."""
    table = tomllib.loads((path or MOMENTS_FILE).read_text(encoding="utf-8"))
    lines = table.get(f"{which}_gathers" if gathers else which) or {}
    return {k: v for k, v in lines.items() if not alone or k not in (table.get("needs_company") or [])}


def roll(dice: Any, who: str, which: str, character: dict, used: dict[str, list[str]], lines: dict[str, str]) -> dict[str, str] | None:
    """The kind and its line, or None for a plain moment."""
    resting = used.setdefault(f"moment {which}", [])
    fresh = [k for k in lines if k not in resting] or list(lines)
    if not fresh or dice._pick(f"kind of moment ({which})", who, {PLAIN: (plain := float(dice.rules["moments"][PLAIN])), "a turn": 1 - plain}) == PLAIN:
        return None
    leans = (character.get("moments") or {}).get(which) or {}
    kind = dice._pick(f"which kind ({which})", who, {k: 1 + float(leans.get(k, 0)) for k in fresh})
    resting.append(kind)
    del resting[:-max(1, len(lines) // 2)]
    return {"kind": kind, "line": lines[kind]}

"""Private Narrator interpretation of resident navigation intentions."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable

PROMPT = Path(__file__).resolve().parent.parent / "prompts" / "roles" / "narrator-navigation.md"


def interpret_opening(caller: Callable, *, resident_id: str, intention: str,
                      resident_map: list[dict], places: dict, current_place: str | None,
                      allow_away: bool = False) -> dict[str, Any]:
    valid_places = [name for name in places if not name.startswith("_")]
    choices: list[Any] = valid_places + (["away"] if allow_away else []) + [None]
    schema = {"type": "object", "properties": {
        "resolved_place": {"type": ["string", "null"], "enum": choices},
        "reason": {"type": "string"},
    }, "required": ["resolved_place", "reason"]}
    data = {"resident": resident_id, "intention": intention, "current_place": current_place,
            "resident_map": resident_map, "world_map": {k: v for k, v in places.items() if not k.startswith("_")},
            "may_be_away": allow_away}
    messages = [{"role": "system", "content": PROMPT.read_text(encoding="utf-8")},
                {"role": "user", "content": json.dumps(data, ensure_ascii=False, indent=1)}]
    response = caller(f"narrator.navigation.opening.{resident_id}", messages, schema)
    result = response.get("parsed")
    if not isinstance(result, dict) or result.get("resolved_place") not in choices or not isinstance(result.get("reason"), str):
        raise RuntimeError(f"Narrator could not interpret {resident_id}'s opening intention")
    if result["resolved_place"] is None:
        if current_place not in valid_places:
            raise RuntimeError(f"Narrator could not determine {resident_id}'s opening place; episode held")
        result = {**result, "resolved_place": current_place}
    return {**result, "intention": intention}

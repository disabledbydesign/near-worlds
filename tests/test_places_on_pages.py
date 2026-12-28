"""World building and turn writing together: what a place has become is what a page is written from."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import pytest

import config
import venus_meeting
import venus_turn_writing as writing
from test_venus_meeting import MEMORY, happen, play

PAGE = {"text": "A whole page."}


@pytest.fixture(autouse=True)
def no_things(monkeypatch):
    monkeypatch.setattr(venus_meeting, "load_things", lambda worldbuilding: [])   # places and happenings only


def fill(shape, key=""):
    if "enum" in shape:
        return next((value for value in shape["enum"] if value is not None), None)
    kinds = shape.get("type", "string")
    kind = next((k for k in (kinds if isinstance(kinds, list) else [kinds]) if k != "null"), None)
    if kind == "object":
        return {name: fill(value, name) for name, value in shape.get("properties", {}).items()}
    if kind == "array":
        return [fill(shape.get("items", {"type": "string"}), key) for _ in range(max(shape.get("minItems", 0), 1))]
    if kind == "boolean":
        return False
    return shape.get("minimum", 1) if kind in ("integer", "number") else f"<{key}>"


def pages(seen):
    """The director, the page and the small questions are answered here; every other call goes on to the usual stand-in."""
    def through(caller):
        def call(label, messages, schema):
            if label.split(".")[0] in ("cat", "octopus"):
                seen[label] = "\n".join(m["content"] for m in messages)
            if schema is None:
                return {"parsed": PAGE["text"], "raw": {}, "seconds": 0}
            if label.endswith((".director", ".small", ".small.again")):
                return {"parsed": fill(schema), "raw": {}, "seconds": 0}
            return caller(label, messages, schema)
        return call
    return through


def test_a_place_that_changes_is_past_on_the_map_the_later_pages_are_built_from(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "turn_writing_settings", lambda: {"on": True})
    seen = {}
    play(tmp_path, monkeypatch, through=pages(seen))
    for who in ("cat", "octopus"):
        note = f"- {who} note on The Study."
        maps = {label: text for label, text in seen.items() if label.startswith(f"{who}.round2.") and note in text}
        assert maps, (who, list(seen))
        for label, text in maps.items():
            assert f"FOR {who.upper()} what_it_has_become" in text and text.index(MEMORY) < text.index(note), label


def test_a_happening_that_changes_things_does_not_stop_a_page(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "turn_writing_settings", lambda: {"on": True})
    seen = {}
    episode, *_ = happen(tmp_path, monkeypatch, relationships=("The Study", "The Dock"), through_pages=pages(seen))
    assert any(label.endswith("round2.writer") for label in seen)


def test_a_memory_from_before_a_change_is_past_on_a_page_and_its_place_is_told_once():
    old = {"episode": 1, "when": "a place", "text": "The boards were dry."}
    past = {"place": "The Study", "whole": ["WHOLE TELLING"], "again": ["SHORT TELLING"]}
    blocks = [type("B", (), {"block_id": "recalled_memories", "parts": {"memories": [
        {**old, "changed": past}, {**old, "text": "It smelled of dust.", "changed": past}]}})()]
    turn = writing.Turn.__new__(writing.Turn)
    turn.situations, turn.given, turn.words = [writing.Given([], [old])], blocks, writing.LABELS
    told = turn.earlier()
    assert "In episode 1" not in told and told.count("WHOLE TELLING") == 1 and told.count("SHORT TELLING") == 1
    assert told.index("WHOLE TELLING") < told.index("SHORT TELLING")

"""A creature's sheet shapes its recall at the episode boundary."""
import copy
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import venus_narrator as narrator
import venus_memory as memory
from test_emotional_register import _run


@pytest.mark.parametrize("sheet,expected", [
    ({"slots": 1, "prefer": ["warm stones", "a distant song"]}, 1),
    ({}, 3),
])
def test_sheet_caps_returned_memories_and_adds_search_phrases(tmp_path, monkeypatch, sheet, expected):
    original_load = narrator.vctx.load_characters
    # The external Jellyfish sheet currently uses an unsupported list-valued
    # instead_of. Isolate recall until that separate sheet/engine mismatch is fixed.
    monkeypatch.setattr(narrator.vctx.venus_sheets, "check", lambda *args: None)

    def load_characters(*args, **kwargs):
        shared, characters = original_load(*args, **kwargs)
        characters = copy.deepcopy(characters)
        for character in characters.values():
            character.pop("questions", None)
        characters["cat"]["recall"] = sheet
        return shared, characters

    monkeypatch.setattr(narrator.vctx, "load_characters", load_characters)
    calls = []

    def recall(records, **kwargs):
        calls.append(kwargs)
        # Recent and combined modes can return more than max_items; simulate that
        # so the test verifies the cap on what the resident actually receives.
        memories = [memory.RecalledMemory(
            record={"id": f"m{i}", "episode": i, "kind": "journal", "text": f"Memory {i}", "visible_to": ["cat"]},
            score=0, semantic_score=0, tag_score=0, lexical_score=0,
        ) for i in range(3)]
        return memory.RetrievalResult(memories=memories, mode="recent journals", query_text="", query_tags=[],
                                      blocked_by_visibility=[], below_threshold=0, total_considered=3)

    monkeypatch.setattr(narrator.vm, "recall", recall)
    episode, _, _ = _run(tmp_path, monkeypatch, residents=["cat"])
    turns = episode["residents"]["cat"]["resident_episode_transcript"]
    memory_turns = [turn for turn in turns if turn.get("memories_presented")]
    assert memory_turns and all(len(turn["memories_presented"]) == expected for turn in memory_turns)
    if sheet:
        assert all("warm stones a distant song" in call["query_text"] for call in calls)
        assert all(call["max_items"] == 1 for call in calls)
    else:
        assert all("warm stones" not in call["query_text"] for call in calls)

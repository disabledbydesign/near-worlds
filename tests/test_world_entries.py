import copy
import json

import pytest

import venus_chronicler as c


PLACES = {"Dock": {"reaches": []}, "_reaches": {"sky": "sky overhead"}}
RESIDENTS = {"cat": "Cat"}
EPISODES = {"episode-001", "episode-002"}


def item(text="A mark.", where=None, episode="episode-001"):
    return {"gone_in": "until_changed", "text": text, "where": where if where is not None else [],
            "experiences": [{"episode_id": episode, "experience": "A mark appeared."}]}


def ops(append=None, revise=None, fade=None, attach_experience=None):
    return {"append": append or [], "attach_experience": attach_experience or [], "revise": revise or [], "fade": fade or []}


def validate(operations, entries=()):
    return c.validate_world_entries_reply({"world_entries": operations}, list(entries),
                                          ["Dock"], ["sky"], RESIDENTS, EPISODES)


def initial():
    return c.apply_world_entries_ops([], ops(append=[item("First"), item("Second"), item("Third")]))


@pytest.mark.parametrize("anchor", [None, {"type": "place", "id": "Dock"},
    {"type": "reach", "id": "sky"}, {"type": "resident", "id": "cat"},
    {"type": "unknown", "id": "unknown"}])
def test_valid_anchors(anchor):
    assert not validate(ops(append=[item(where=[anchor] if anchor else [])]))


@pytest.mark.parametrize("anchor", [{"type": "place", "id": "missing"},
    {"type": "reach", "id": "missing"}, {"type": "resident", "id": "missing"},
    {"type": "unknown", "id": "sky"}])
def test_bad_anchors(anchor):
    assert validate(ops(append=[item(where=[anchor])]))


def test_validation_rejects_bad_sources_duplicates_and_dates():
    assert validate(ops(append=[item(episode="episode-999")]))
    invalid = item(); invalid["experiences"] = []
    assert validate(ops(append=[invalid]))
    assert validate(ops(append=[item(where=[{"type": "place", "id": "Dock"}] * 2)]))
    assert validate(ops(append=[item(text="On 2025-01-01")]))
    assert validate(ops(append=[item(text="At 10:15")]))
    assert validate(ops(append=[item(text="Found at C:\\Users\\someone\\story")]))
    assert validate(ops(append=[item(text="  ")]))


def test_revise_weave_fade_and_never_reuse_id():
    original = initial(); saved = copy.deepcopy(original)
    edit = {**item("Woven", episode="episode-002"), "replace": [2, 1]}
    fading = {"index": 3, "experiences": item(episode="episode-002")["experiences"]}
    changes = ops(revise=[edit], fade=[fading])
    assert not validate(changes, original)
    result = c.apply_world_entries_ops(original, changes)
    assert original == saved
    assert result[0]["id"] == "we-001" and result[0]["text"] == "Woven"
    assert result[0]["history"][0]["text"] == "First"
    assert result[1]["merged_into"] == "we-001" and not result[1]["active"]
    assert result[1]["history"][0]["text"] == "Second"
    assert not result[2]["active"] and result[2]["experiences"][0]["episode_id"] == "episode-001"
    assert result[2]["history"][-1]["fade"][0]["episode_id"] == "episode-002"
    result = c.apply_world_entries_ops(result, ops(append=[item()]))
    assert result[-1]["id"] == "we-004"
    assert "Second" not in c.render_world_entries_prose(result, PLACES)
    numbered = c.render_numbered_world_entries(result)
    assert "1. Woven" in numbered and "2. A mark." in numbered and "episode-002" in numbered
    assert "sky: sky overhead" in c.render_anchor_vocabulary(PLACES, RESIDENTS)


def test_collisions_and_noop():
    original = initial()
    revision = {**item(), "replace": [1, 2]}
    assert validate(ops(revise=[revision, {**item(), "replace": [2]}]), original)
    assert validate(ops(revise=[revision], fade=[{"index": 1, "experiences": item()["experiences"]}]), original)
    assert validate(ops(fade=[{"index": True, "experiences": item()["experiences"]}]), original)
    assert validate(ops(revise=[{**item(), "replace": [4]}]), original)
    assert not validate(ops(), original)
    assert c.apply_world_entries_ops(original, ops()) == original


def test_legacy_marker_refused(tmp_path):
    state = tmp_path / "state"; state.mkdir()
    (state / "ledger.json").write_text(json.dumps({"continuity_format": "stage1-v1"}), encoding="utf-8")
    with pytest.raises(RuntimeError, match="stage2-v1"):
        c.load_ledger(tmp_path)

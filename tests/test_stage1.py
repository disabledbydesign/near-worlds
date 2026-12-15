import copy
import json

import pytest

import config
import venus_chronicler as chronicler
import venus_context as context
import venus_reach as reach


def test_modes_and_policies(monkeypatch):
    assert config.validate_perspective_mode("situated_knowledge") == "situated_knowledge"
    with pytest.raises(ValueError, match="perspective_mode"):
        config.validate_perspective_mode("other")
    monkeypatch.setattr(config, "_merged_section", lambda section: {"narrator_conflict_policy": "reconsider"})
    with pytest.raises(ValueError, match="narrator_conflict_policy"):
        config.continuity_settings()


def test_mode_switch_and_legacy_ledger(tmp_path, monkeypatch):
    state = tmp_path / "state"
    state.mkdir()
    path = state / "ledger.json"
    path.write_text(json.dumps({"last_episode": 1}), encoding="utf-8")
    with pytest.raises(RuntimeError, match="Legacy ledger"):
        chronicler.load_ledger(tmp_path)
    ledger = chronicler.default_ledger()
    ledger["continuity"] = {"world": {"episodes": [{"perspective_mode": "multinatural"}]}}
    path.write_text(json.dumps(ledger), encoding="utf-8")
    monkeypatch.setattr(config, "perspective_mode", lambda: "situated_knowledge")
    with pytest.raises(RuntimeError, match="Prior history and consequences are kept"):
        chronicler.check_mode_change(tmp_path)
    assert chronicler.check_mode_change(tmp_path, confirm_mode_change=True) == "situated_knowledge"


def test_mode_block_selector():
    cmap = context.load_context_map()
    cmap = copy.deepcopy(cmap)
    refs = cmap["contexts"]["resident.system"]["blocks"]
    refs[0]["mode"] = "situated_knowledge"
    included = context.assemble_context("resident.system", resident_id="cat", context_map=cmap, perspective_mode="situated_knowledge")
    skipped = context.assemble_context("resident.system", resident_id="cat", context_map=cmap, perspective_mode="multinatural")
    assert any(refs[0]["id"] in item and "Mode block" in item for item in skipped.withheld)
    assert not any(refs[0]["id"] in item and "Mode block" in item for item in included.withheld)
    refs[0]["mode"] = "invalid"
    with pytest.raises(ValueError, match="perspective_mode"):
        context.assemble_context("resident.system", resident_id="cat", context_map=cmap)


def test_reach_expansion_and_validation():
    places = {"_reaches": {"sky": "sky"}, "A": {"reaches": [{"id": "sky", "quality": "direct"}]}, "B": {"reaches": []}}
    matches, unresolved = reach.expand_anchors([{"type": "reach", "id": "sky"}, {"type": "resident", "id": "cat"}, {"type": "unknown", "id": "unknown"}], places, {"cat": "B"})
    assert matches == [{"place": "A", "reach": "sky", "quality": "direct"}, {"place": "B", "resident": "cat"}]
    assert unresolved == [{"type": "unknown", "id": "unknown"}]
    assert reach.expand_anchors([], places, {}) == ([], [])
    for invalid in ({"_reaches": {}, "A": {}}, {"_reaches": {}, "A": {"reaches": [{"id": "x", "quality": "direct"}]}}, {"_reaches": {"sky": "sky"}, "A": {"reaches": [{"id": "sky", "quality": "bad"}]}}):
        with pytest.raises(ValueError):
            reach.validate_reaches(invalid)


def test_world_digest_unattended_and_privacy():
    source = {"divination": {"episode_weave": "secret", "happenings": [{"name": "Drift", "where": "A", "what_begins": "A ripple starts."}]}, "unnoticed_happenings": [{"name": "Drift", "closing_turn": None}], "round_summaries": []}
    safe = chronicler._source_for_history(source, world=True)
    digest = chronicler.world_history_digest(safe)
    assert "secret" not in json.dumps(safe)
    assert "Not caught." in digest and "Closing turn" not in digest

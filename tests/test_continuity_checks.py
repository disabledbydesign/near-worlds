import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import config
import venus_continuity_checks as checks
import venus_diviner as diviner
import venus_chronicler as chronicler
import venus_pilot as pilot


@pytest.fixture
def setup(tmp_path, monkeypatch):
    wb = config.story_paths()["worldbuilding"]
    story = tmp_path / "pilot-one" / "world" / "story"
    story.mkdir(parents=True)
    monkeypatch.setattr(config, "REPO", tmp_path / "machinery")
    monkeypatch.setattr(config, "story_paths", lambda: {"worldbuilding": wb, "story": story})
    return wb, story


@pytest.mark.parametrize("mode", ["multinatural", "situated_knowledge"])
def test_both_contexts_and_quotes(setup, tmp_path, mode):
    wb, story = setup
    calls = []
    def call(label, messages, schema):
        calls.append((label, messages, schema))
        if label.endswith("diviner"):
            candidates = [{"draft_passage": "soft ripple", "record_entry": "old stone", "reason": "perhaps"},
                          {"draft_passage": "missing", "record_entry": "old stone", "reason": "perhaps"}]
        else:
            assert schema["properties"]["candidates"]["items"]["properties"]["resident"]["enum"] == ["cat", "world"]
            candidates = [{"round": 1, "resident": "cat", "outcome_passage": "soft ripple", "established": "cat record", "reason": "perhaps"},
                          {"round": 1, "resident": "cat", "outcome_passage": "soft ripple", "established": "other resident secret", "reason": "perhaps"}]
        return {"parsed": {"candidates": candidates}, "raw": {}, "seconds": 0}
    rd = [{"round": 1, "scene_world_entries": "old stone", "established_by_resident": {"cat": "cat record", "other": "other resident secret"}, "outcomes": [{"resident": "cat", "outcome": "soft   ripple"}], "room_events": []}]
    a = checks.run_check("diviner", worldbuilding=wb, story_dir=story, episode=2, mode=mode, out_dir=tmp_path / "div", caller=call, record="old stone", draft=[{"what": "soft   ripple"}])
    b = checks.run_check("narrator", worldbuilding=wb, story_dir=story, episode=2, mode=mode, out_dir=tmp_path / "ep", caller=call, rounds=rd, residents=["cat"])
    assert [c["quote_found"] for c in a["candidates"]] == [True, False]
    assert [c["quote_found"] for c in b["candidates"]] == [True, False]
    assert [x[0] for x in calls] == ["continuity_check.diviner", "continuity_check.narrator"]
    for _, messages, _ in calls:
        block = (Path(__file__).resolve().parents[1] / "prompts/shared/continuity-multinatural.md").read_text(encoding="utf-8").strip()
        assert (block in messages[0]["content"]) == (mode == "multinatural")
    assert checks.diagnostic_path(story, 2, "narrator").is_file()
    assert (tmp_path / "ep" / "continuity-check-narrator-reply.txt").exists()


@pytest.mark.parametrize("failure", ["invalid", "exception"])
def test_failed_call_is_logged(setup, tmp_path, failure):
    wb, story = setup
    def call(*args):
        if failure == "exception":
            raise RuntimeError("private error")
        return {"parsed": {"candidates": "invalid"}, "raw": {"message": {"content": "invalid raw"}}}
    result = checks.run_check("narrator", worldbuilding=wb, story_dir=story, episode=1, mode="multinatural", out_dir=tmp_path / "out", caller=call, rounds=[], residents=[])
    assert result["status"] == "error" and result["count"] == 0
    assert "private error" not in json.dumps(result)
    assert checks.diagnostic_path(story, 1, "narrator").exists()
    if failure == "invalid":
        assert (tmp_path / "out" / "continuity-check-narrator-reply.txt").read_text() == "invalid raw"


@pytest.mark.parametrize("mode,history", [("multinatural", "situated_knowledge"), ("situated_knowledge", "multinatural")])
def test_cross_mode_and_first_episode(setup, tmp_path, mode, history):
    wb, story = setup
    (story / "state").mkdir()
    ledger = chronicler.default_ledger()
    (story / "state" / "ledger.json").write_text(json.dumps(ledger), encoding="utf-8")
    assembled = diviner.assemble_diviner_system(worldbuilding=wb, story_dir=story, perspective_mode=mode, handle="the Human")
    def never(*args):
        pytest.fail("first episode called")
    first = diviner.check_divination(assembled, {}, worldbuilding=wb, story_dir=story, out_dir=tmp_path / "out", mode=mode, caller=never)
    assert first["status"] == "skipped" and "first episode" in first["reason"]
    ledger["continuity"] = {"world": {"episodes": [{"text": "A past event.", "perspective_mode": history}]}, "residents": {}}
    (story / "state" / "ledger.json").write_text(json.dumps(ledger), encoding="utf-8")
    assembled = diviner.assemble_diviner_system(worldbuilding=wb, story_dir=story, perspective_mode=mode, handle="the Human")
    called = []
    def call(label, messages, schema):
        called.append(messages[-1]["content"])
        return {"parsed": {"candidates": []}, "raw": {}, "seconds": 0}
    result = diviner.check_divination(assembled, {}, worldbuilding=wb, story_dir=story, out_dir=tmp_path / "out", mode=mode, caller=call)
    assert result["status"] == "ok" and len(called) == 1 and "A past event." in called[0]


def test_report_totals(setup, monkeypatch, capsys):
    wb, story = setup
    monkeypatch.setattr(pilot, "PILOTS", config.REPO / "private" / "pilot")
    root = pilot.PILOTS / "pilot-one"
    root.mkdir(parents=True)
    (root / "pilot.json").write_text("{}")
    for number in (1, 2):
        for kind, count in (("diviner", number), ("narrator", 2)):
            path = checks.diagnostic_path(story, number, kind)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps({"mode": "multinatural", "count": count}))
    pilot.report("pilot-one")
    output = capsys.readouterr().out
    assert "Episode 001 (multinatural): Diviner 1, Narrator 2" in output
    assert "Totals: Diviner 3, Narrator 4 candidates (2 episodes)" in output

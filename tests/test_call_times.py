import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import venus_call_times as times  # noqa: E402
import venus_currents as currents  # noqa: E402
import venus_narrator as narrator  # noqa: E402

REPLY = {"message": {"content": '{"a": 1}'}, "total_duration": 90e9, "prompt_eval_duration": 60e9, "eval_duration": 30e9,
         "prompt_eval_count": 1000, "prompt_eval_cached_count": 400, "eval_count": 50}


def test_each_call_of_a_night_is_kept_whole_and_the_times_add_up(tmp_path, monkeypatch):
    monkeypatch.setattr(currents, "_send", lambda request: dict(REPLY))
    ask = narrator._default_ollama_caller("m", 1000, 0.8, False)
    shape = {"type": "object", "properties": {"a": {"type": "integer"}}}
    said = [{"role": "user", "content": "SAID"}]
    with currents.keeping_calls():
        currents.keep_calls_in(tmp_path / "calls")
        ask("cat.round1", said, shape)
        ask("octopus.round2", said, shape)
        ask("narrator.judge.r1", said, shape)
        currents.call_ollama("m", said, 1000, 0.7, False, schema=shape)   # one that nobody named
    ask("cat.round3", said, shape)   # afterwards nothing more is kept
    kept = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((tmp_path / "calls").glob("*.json"))]
    assert [k["label"] for k in kept] == ["cat.round1", "octopus.round2", "narrator.judge.r1", "a"]
    assert kept[0]["messages"] == said and kept[0]["schema"] == shape and kept[0]["temperature"] == 0.8 and kept[0]["reply"] == REPLY
    page = times.report(tmp_path / "calls")
    assert "Gemma: 4 calls, 6 minutes: 4 reading and 2 writing." in page
    assert "| (creature).round# | 2 | 3.0 | 2.0 | 1.0 | 1000 | 600 | 50 |" in page and "| narrator.judge.r# | 1 |" in page
    assert times.report(tmp_path / "nothing") == ""


def test_a_storys_calls_are_read_from_the_replies_it_keeps(tmp_path):
    """One file for each call, with the retry's reply beside the first."""
    for name, kind, replies in (("01-weave-scene-1", "weave", [REPLY, REPLY]), ("02-weave-scene-2", "weave", [REPLY])):
        (tmp_path / f"{name}-reply.json").write_text(json.dumps(replies))
        (tmp_path / f"{name}-material.json").write_text(json.dumps({"kind": kind}))
    page = times.report(tmp_path)
    assert "Gemma: 3 calls, 4 minutes" in page and "| weave | 3 | 4.5 |" in page


def test_each_step_of_a_turn_is_its_own_kind_of_call():
    """So that the page says which step the time goes to (venus_steps.py)."""
    assert times.kind("cat.round2.step4") == times.kind("octopus.round3.step4") != times.kind("cat.round2.step5")
    assert times.kind("cat.round2.step3b").endswith("round#.step3b")

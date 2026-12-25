"""Where a sheet's strengths reach the rolls made before, or without, the Narrator's judge."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import venus_dice as vdice  # noqa: E402
import venus_narrator as vnarr  # noqa: E402
import test_emotional_register as ter  # noqa: E402


def _evening(tmp_path, monkeypatch, reply, **more):
    run, asked = vnarr.run_episode, {}

    def wrapped(*a, caller, **k):
        def answers(label, messages, schema):
            if label == "narrator.sensing.first":
                asked.update(text=messages[-1]["content"], schema=schema)
                return {"parsed": reply(schema), "raw": {}, "seconds": 0.1}
            return caller(label, messages, schema)
        return run(*a, caller=answers, **k)
    monkeypatch.setattr(vnarr, "run_episode", wrapped)
    ep, prompts, out = ter._run(tmp_path, monkeypatch, residents=["cat", "octopus"], place="The Dock", **more)
    return asked, prompts, json.loads((out / "dice-rolls.json").read_text(encoding="utf-8"))["rolls"]


def test_what_bears_on_the_first_round_is_asked_before_it_is_rolled(tmp_path, monkeypatch):
    def reply(schema):
        row = schema["properties"]["what_bears"]["items"]["properties"]
        return {"what_bears": [{"resident": "cat", "happening": h, "applies": ["glints", "made up"], "mood_bears": "neither"} for h in row["happening"]["enum"]]}
    asked, _, rolls = _evening(tmp_path, monkeypatch, reply)
    assert "`cat` (" in asked["text"] and set(asked["schema"]["properties"]["what_bears"]["items"]["properties"]["resident"]["enum"]) == {"cat", "octopus"}
    caught = {who: [r for r in rolls if r["kind"] == "catching" and r["who"] == who] for who in ("cat", "octopus")}
    assert caught["cat"] and all("glints" in json.dumps(r) and "made up" not in json.dumps(r) for r in caught["cat"])
    assert caught["octopus"] and not any("glints" in json.dumps(r) for r in caught["octopus"])


@pytest.mark.parametrize("reply", [None, {}, {"what_bears": None}, {"what_bears": ["x", {"resident": "axolotl", "happening": "y"}]}])
def test_the_evening_goes_on_when_that_reply_cannot_be_used(tmp_path, monkeypatch, reply):
    _, _, rolls = _evening(tmp_path, monkeypatch, lambda schema: reply)
    assert any(r["kind"] == "catching" for r in rolls)


@pytest.mark.parametrize("every, rolled", [(True, 4), (False, 1), (None, 1)])
def test_the_judge_says_whether_every_gesture_in_a_meeting_is_rolled(tmp_path, monkeypatch, every, rolled):
    bears = [{"resident": r, "on_being_understood": [], "on_staying_steady": [], **({"every_gesture": every} if every is not None else {})} for r in ("octopus", "cat")]
    _, prompts, rolls = _evening(tmp_path, monkeypatch, lambda schema: None, stays=True, judge_extra={"exchanges": [
        {"participants": ["octopus", "cat"], "place": "The Dock", "focus": "each other", "why": "x", "what_bears": bears}]})
    assert sum(r["kind"] == "signalling" for r in rolls) == rolled and "cat.exchange.ex1.b1" in prompts


def test_a_sheet_says_what_bears_on_noticing_somebody_leave():
    who = {"stats": {"perception": {"value": 1, "good_at": ["movement"], "poor_at": []}}, "rolls": {"noticing_someone_leave": ["movement"]}}
    dice = vdice.Dice(seed=3, characters={"ada": who})
    places = {"Here": {"neighbours": ["There"]}, "There": {"neighbours": ["Here"]}}
    earlier = [{"id": "bo", "name": "Bo", "origin": "Here", "place": "There"}]
    vnarr.seen_departures(dice=dice, watcher="ada", watcher_origin="Here", earlier=earlier, places=places, mood="hyperfixated",
                          conditions=[{"name": "absorbed"}])
    assert "movement" in json.dumps(dice.log[-1]) and dice.log[-1]["kind"] == "catching"


def test_the_mood_the_evening_began_in_can_bear_on_the_first_round(tmp_path, monkeypatch):
    seen = []
    catch = vdice.Dice.catch

    def watched(self, who, **k):
        seen.append((who, [c for c in k.get("conditions") or [] if c.get("_mood")]))
        return catch(self, who, **k)
    monkeypatch.setattr(vdice.Dice, "catch", watched)
    monkeypatch.setattr(vnarr.vctx, "mood_as_condition", lambda moods, mood: {"name": mood, "frame": "x", "good_at": "noticing", "_mood": True} if mood else None)
    _, _, rolls = _evening(tmp_path, monkeypatch, lambda schema: {"what_bears": [
        {"resident": "cat", "happening": h, "applies": [], "mood_bears": "helps"} for h in schema["properties"]["what_bears"]["items"]["properties"]["happening"]["enum"]]})
    assert any(who == "cat" and moods for who, moods in seen)
    assert any("noticing" in json.dumps(r) for r in rolls if r["kind"] == "catching" and r["who"] == "cat")

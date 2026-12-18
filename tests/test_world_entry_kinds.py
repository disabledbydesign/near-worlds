"""Test 4 (G6): kinds of world entry, and code fading of unseen phenomena."""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import config  # noqa: E402
import venus_chronicler as vchron  # noqa: E402
import venus_context as vctx  # noqa: E402
import venus_world_entries as vwe  # noqa: E402
import venus_world_passes as vworld  # noqa: E402
from test_world_passes import PLACES, empty_record, run, sandbox, scripted, world_pass_reply  # noqa: E402,F401


def exp(episode: int, text: str = "It was there.") -> dict:
    return {"episode_id": f"episode-{episode:03d}", "experience": text}


def entry(n: int, kind: str | None, seen: list[int], span=None, text: str | None = None) -> dict:
    out = {"id": f"we-{n:03d}", "text": text or f"Entry {n}.", "where": [], "experiences": [exp(e) for e in seen],
           "history": [], "active": True}
    if kind is not None:
        out = {"id": out["id"], "kind": kind, "fade_after_unseen": span, **{k: v for k, v in out.items() if k != "id"}}
    return out


def item(kind="phenomenon", span=None, text="A pale sheen lay on the planks.", episode=2) -> dict:
    return {"kind": kind, "fade_after_unseen": span, "text": text, "where": [], "experiences": [exp(episode)]}


def fades(entries, tonight, default=2, numbers=None):
    numbers = numbers if numbers is not None else range(1, tonight + 1)
    return [f["id"] for f in vwe.unseen_phenomena(entries, episode_numbers=numbers, tonight=tonight, default_span=default)]


def validate(ops):
    return vchron.validate_world_entries_reply({"world_entries": {"append": [], "revise": [], "fade": [], **ops}},
                                               [entry(1, None, [1])], ["The Dock"], [], {}, {"episode-001", "episode-002"})


def test_kind_and_span_come_before_text_in_the_schema():
    schema = vworld.record_schema(["The Dock"], [], ["cat"], has_entries=True, active_count=1)
    ops = schema["properties"]["world_entries"]["properties"]
    for operation in ("append", "revise"):
        props = ops[operation]["items"]["properties"]
        assert list(props)[:3] == ["kind", "fade_after_unseen", "text"], operation
        assert props["kind"]["enum"] == ["lasting_change", "phenomenon"]
        assert props["fade_after_unseen"] == {"type": ["integer", "null"], "enum": [1, None]}
        assert {"kind", "fade_after_unseen"} <= set(ops[operation]["items"]["required"])
    assert list(ops["fade"]["items"]["properties"]) == ["index", "experiences"]


def test_span_must_be_null_for_a_lasting_change_and_only_one_may_be_set():
    assert validate({"append": [item("phenomenon", 1), item("phenomenon", None, text="A hum rose."),
                                item("lasting_change", None, text="A plank split.")]}) == []
    assert validate({"append": [item("lasting_change", 1)]}) == [
        'world_entries.append, the 1st item you sent (text "A pale sheen lay on the planks."): '
        "fade_after_unseen must be null for a lasting_change (code never fades lasting changes)"]
    assert validate({"append": [item("phenomenon", 3)]}) == ['world_entries.append, the 1st item you sent (text "A pale sheen lay on the planks."): '
        "fade_after_unseen must be 1 or null"]
    assert validate({"append": [item("phenomenon", True)]}) == ['world_entries.append, the 1st item you sent (text "A pale sheen lay on the planks."): '
        "fade_after_unseen must be 1 or null"]
    missing = item()
    del missing["kind"]
    assert validate({"append": [missing]}) == ['world_entries.append, the 1st item you sent (text "A pale sheen lay on the planks."): '
        "kind must be one of ['lasting_change', 'phenomenon']"]
    assert validate({"revise": [{**item("lasting_change", 1), "replace": [1]}]}) == [
        'world_entries.revise, the 1st item you sent (text "A pale sheen lay on the planks."): '
        "fade_after_unseen must be null for a lasting_change (code never fades lasting changes)"]


def test_kind_is_stored_and_revise_keeps_the_earlier_kind_in_history():
    stored = vwe.apply_world_entries_ops([], {"append": [item("phenomenon", 1)], "revise": [], "fade": []})
    assert stored[0]["kind"] == "phenomenon" and stored[0]["fade_after_unseen"] == 1
    revised = vwe.apply_world_entries_ops(stored, {"append": [], "fade": [],
                                                   "revise": [{**item("lasting_change", None, "The sheen dried to a stain."), "replace": [1]}]})
    assert revised[0]["kind"] == "lasting_change" and revised[0]["fade_after_unseen"] is None
    assert revised[0]["history"][0]["kind"] == "phenomenon" and revised[0]["history"][0]["fade_after_unseen"] == 1
    # A legacy entry gains a kind only when it is revised.
    legacy = vwe.apply_world_entries_ops([entry(1, None, [1])], {"append": [], "fade": [], "revise": [{**item(), "replace": [1]}]})
    assert legacy[0]["kind"] == "phenomenon" and "kind" not in legacy[0]["history"][0]


def test_phenomenon_fades_after_the_default_span_of_unseen_nights():
    entries = [entry(1, "phenomenon", [1])]
    assert fades(entries, tonight=1) == []
    assert fades(entries, tonight=2) == []          # one unseen night
    assert fades(entries, tonight=3) == ["we-001"]  # two unseen nights
    assert fades(entries, tonight=2, default=1) == ["we-001"]
    # Seen again tonight (a revise, or a verified "shown" check): no unseen nights.
    assert fades([entry(1, "phenomenon", [1, 3])], tonight=3) == []
    # Nights are counted along the episode sequence, not by number gaps.
    assert fades(entries, tonight=7, numbers=[1, 7]) == []
    detail = vwe.unseen_phenomena(entries, episode_numbers=[1, 2, 3], tonight=3, default_span=2)
    assert detail == [{"id": "we-001", "text": "Entry 1.", "last_seen_episode": "episode-001", "unseen_nights": 2,
                       "fade_after_unseen": 2, "span_from": "default"}]


def test_phenomenon_with_a_shorter_span_fades_after_one_unseen_night():
    entries = [entry(1, "phenomenon", [1], span=1), entry(2, "phenomenon", [1])]
    assert fades(entries, tonight=2) == ["we-001"]
    assert vwe.unseen_phenomena(entries, episode_numbers=[1, 2], tonight=2, default_span=2)[0]["span_from"] == "entry"


def test_lasting_changes_and_legacy_entries_are_never_faded_by_code():
    entries = [entry(1, "lasting_change", [1]), entry(2, None, [1]), entry(3, "phenomenon", [])]
    assert fades(entries, tonight=12, default=1) == []
    faded = [entry(4, "phenomenon", [1])]
    faded[0]["active"] = False
    assert fades(faded, tonight=12) == []


def test_code_fade_keeps_the_entry_and_its_history_with_a_code_marker():
    original = [entry(1, "phenomenon", [1]), entry(2, "lasting_change", [1])]
    found = vwe.unseen_phenomena(original, episode_numbers=[1, 2, 3], tonight=3, default_span=2)
    after = vwe.apply_code_fades(original, found, "episode-003")
    assert original[0]["active"] is True  # inputs are not mutated
    assert after[0]["active"] is False and after[0]["text"] == "Entry 1." and after[0]["experiences"] == [exp(1)]
    assert after[0]["history"] == [{"fade": [], "faded_by": "code", "episode_id": "episode-003",
                                    "last_seen_episode": "episode-001", "unseen_nights": 2, "fade_after_unseen": 2}]
    assert after[1] == original[1]
    assert vwe.active_world_entries(after) == [after[1]]


def test_config_default_and_environment_override(monkeypatch):
    monkeypatch.delenv(config.PHENOMENON_FADE_ENV, raising=False)
    assert config.world_entries_settings()["phenomenon_fade_after_unseen"] == 2
    monkeypatch.setenv("VENUS_PHENOMENON_FADE", "1")
    assert config.world_entries_settings()["phenomenon_fade_after_unseen"] == 1
    passes = world_passes([entry(1, "phenomenon", [1])], episode=2)
    assert passes.phenomenon_fade == 1 and [f["id"] for f in passes.code_fades(empty_record())] == ["we-001"]
    for bad in ("0", "two"):
        monkeypatch.setenv("VENUS_PHENOMENON_FADE", bad)
        with pytest.raises(ValueError):
            config.world_entries_settings()


def world_passes(world_entries, episode=3, span=None):
    episodes = [{"id": f"episode-{n:03d}", "episode": n, "text": f"DIGEST_{n}", "perspective_mode": "multinatural"}
                for n in range(1, episode)]
    return vworld.WorldPasses(
        record_prompt="RECORD ROLE", growth_prompt="GROWTH ROLE", episode=episode, world_episodes=episodes,
        world_state={"world_entries": world_entries}, signal={}, places=PLACES, residents={"cat": "The Cat"},
        recent_window=3, block_text=vctx.load_block_text(), check_story_dates=vchron._check_story_dates,
        tonight_slice="## This episode across the world\n\nNothing returned.", phenomenon_fade_after_unseen=span)


def test_pass2_reads_the_record_after_code_fading_and_fades_are_logged(tmp_path):
    passes = world_passes([entry(1, "phenomenon", [1], text="A violet mist hung by the porch."),
                           entry(2, "lasting_change", [1], text="A pane cracked.")], episode=3, span=2)
    seen = {}

    def caller(label, messages, schema):
        seen[label] = copy.deepcopy(messages)
        return {"parsed": copy.deepcopy(world_pass_reply(label)), "raw": {}, "seconds": 0.0}

    result = passes.run(caller=caller, chron_dir=tmp_path, call_with_retry=vchron._call_with_one_retry, max_verifications=3)
    assert [f["id"] for f in result["code_fades"]] == ["we-001"] and result["phenomenon_fade_after_unseen"] == 2
    # Pass 1's own preview shows only its changes; Pass 2 sees what the world holds after code fading.
    record_preview = passes.record_preview(empty_record())
    assert [e["text"] for e in record_preview["world_entries_after_this_episode"]] == ["A violet mist hung by the porch.", "A pane cracked."]
    growth_input = seen["chronicler.growth.world"][0]["content"]
    staged = json.loads(growth_input.split("any entries those changes faded or wove together:\n\n", 1)[1].split("\n\n## ", 1)[0])
    assert [e["text"] for e in staged["world_entries_after_this_episode"]] == ["A pane cracked."]
    assert staged["world_entries_after_this_episode"][0]["kind"] == "lasting_change"
    assert staged["faded_or_woven_together"] == [{"text": "A violet mist hung by the porch.", "faded": True}]
    saved = json.loads((tmp_path / "chronicler-world-code-fades.json").read_text(encoding="utf-8"))
    assert saved == {"episode_id": "episode-003", "phenomenon_fade_after_unseen": 2, "fades": result["code_fades"]}


def test_chronicler_applies_code_fades_to_the_ledger_and_reports_them(sandbox, monkeypatch):
    wb, story, ep_dir, _ = sandbox
    monkeypatch.setenv("VENUS_PHENOMENON_FADE", "1")
    (story / "state").mkdir(parents=True, exist_ok=True)
    # The sandbox replays Episode 1, so these entries were last seen the night before it.
    (story / "state" / "ledger.json").write_text(json.dumps({
        "last_episode": 0, "continuity_format": "stage2-v1",
        "world_state": {"world_entries": [entry(1, "phenomenon", [0]), entry(2, "lasting_change", [0]), entry(3, None, [0])]}}),
        encoding="utf-8")
    summary = run(sandbox, scripted())
    assert summary["mode"] == "applied" and summary["validation"]["passed"]
    assert summary["world_code_fades"]["phenomenon_fade_after_unseen"] == 1
    assert [f["id"] for f in summary["world_code_fades"]["fades"]] == ["we-001"]
    ledger = json.loads((story / "state" / "ledger.json").read_text(encoding="utf-8"))
    by_id = {e["id"]: e for e in ledger["world_state"]["world_entries"]}
    assert by_id["we-001"]["active"] is False and by_id["we-001"]["history"][-1]["faded_by"] == "code"
    assert by_id["we-002"]["active"] is True and by_id["we-003"]["active"] is True
    import venus_narrator as vnarr
    text = "\n".join(vnarr._render_chronicler_detail_section(summary))
    assert "chronicler-world-code-fades.json" in text

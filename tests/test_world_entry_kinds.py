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


def item(gone_in="a_few_nights", text="A pale sheen lay on the planks.", episode=2) -> dict:
    return {"gone_in": gone_in, "text": text, "where": [], "experiences": [exp(episode)]}


def fades(entries, tonight, default=2, numbers=None):
    numbers = numbers if numbers is not None else range(1, tonight + 1)
    return [f["id"] for f in vwe.unseen_phenomena(entries, episode_numbers=numbers, tonight=tonight, default_span=default)]


def test_schema_puts_gone_in_first_for_append_and_revise():
    schema = vworld.record_schema(["The Dock"], [], ["cat"], has_entries=True, active_count=1)
    ops = schema["properties"]["world_entries"]["properties"]
    assert list(ops) == ["append", "attach_experience", "revise", "fade"]
    for operation in ("append", "revise"):
        props = ops[operation]["items"]["properties"]
        assert list(props)[:4] == ["gone_in", "text", "where", "experiences"], operation
        assert props["gone_in"] == {"type": "string", "enum": ["seconds_or_minutes", "by_dawn", "a_few_nights", "until_changed"]}
        assert ops[operation]["items"]["required"][0] == "gone_in"
        assert not {"kind", "fade_after_unseen"} & props.keys()
    assert list(ops["fade"]["items"]["properties"]) == ["index", "experiences"]


def test_duration_maps_to_kind_and_revise_keeps_the_earlier_kind_in_history():
    ops = empty_record()["world_entries"]
    stored = vwe.apply_world_entries_ops([], {**ops, "append": [item(), item("until_changed", "A plank split.")]})
    assert [entry["kind"] for entry in stored] == ["phenomenon", "lasting_change"]
    assert all("gone_in" not in e and "fade_after_unseen" not in e for e in stored)
    # Existing span overrides stay available until an entry is revised.
    stored[0]["fade_after_unseen"] = 1
    revise = {**item("until_changed", "The sheen dried to a stain."), "replace": [1]}
    revised = vwe.apply_world_entries_ops(stored, {**ops, "revise": [revise]})
    assert revised[0]["kind"] == "lasting_change" and "fade_after_unseen" not in revised[0]
    assert revised[0]["history"][0]["kind"] == "phenomenon" and revised[0]["history"][0]["fade_after_unseen"] == 1
    legacy = vwe.apply_world_entries_ops([entry(1, None, [1])], {**ops, "revise": [{**item(), "replace": [1]}]})
    assert legacy[0]["kind"] == "phenomenon" and "kind" not in legacy[0]["history"][0]


def test_phenomenon_fades_after_the_default_span_of_unseen_nights():
    entries = [entry(1, "phenomenon", [1])]
    assert fades(entries, tonight=1) == []
    assert fades(entries, tonight=2) == []          # one unseen night
    assert fades(entries, tonight=3) == ["we-001"]  # two unseen nights
    assert fades(entries, tonight=2, default=1) == ["we-001"]
    # Seen again tonight (a revise, or an attachment): no unseen nights.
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
        phenomenon_fade_after_unseen=span)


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
    staged_text, faded_section = growth_input.split("### World entries faded this episode (read-only)", 1)
    staged = json.loads(staged_text.split("any entries those changes faded or wove together:\n\n", 1)[1])
    assert [e["text"] for e in staged["world_entries_after_this_episode"]] == ["A pane cracked."]
    assert staged["world_entries_after_this_episode"][0]["kind"] == "lasting_change"
    assert staged["faded_or_woven_together"] == []
    assert "- A violet mist hung by the porch." in faded_section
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


@pytest.mark.parametrize("duration", ["seconds_or_minutes", "by_dawn"])
def test_passing_revise_retries_instead_of_routing_or_rewriting(tmp_path, duration):
    passes = world_passes([entry(1, "lasting_change", [1])], episode=2)
    reply = empty_record()
    reply["world_entries"]["revise"] = [{**item(duration), "replace": [1]}]
    retry = empty_record()
    retry["world_entries"]["fade"] = [{"index": 1, "experiences": [exp(2)]}]
    seen = {}
    result = passes.run(
        caller=scripted(seen=seen, override={vworld.RECORD_LABEL: reply, vworld.RECORD_LABEL + ".retry": retry}.get),
        chron_dir=tmp_path, call_with_retry=vchron._call_with_one_retry, max_verifications=3)
    assert "To retire an existing entry that has genuinely ended or mended, use `world_entries.fade` (never `revise` with `seconds_or_minutes` or `by_dawn`)." in seen[vworld.RECORD_LABEL + ".retry"][-1]["content"]
    assert result["record_reply"]["set_aside"] == []
    assert result["record_reply"]["world_entries"]["revise"] == []
    assert not passes.entries_after(result["record_reply"])[0]["active"]


@pytest.mark.parametrize("operation", ["revise", "fade"])
def test_attach_experience_cannot_target_an_entry_also_revised_or_faded(operation):
    passes = world_passes([entry(1, "lasting_change", [1])], episode=2)
    reply = empty_record()
    reply["world_entries"]["attach_experience"] = [{"index": 1, "experiences": [exp(2)]}]
    reply["world_entries"][operation] = (
        [{**item("until_changed"), "replace": [1]}] if operation == "revise"
        else [{"index": 1, "experiences": [exp(2)]}])
    [error] = passes.check_record(reply, set(passes.authorized))
    assert "Each numbered item can be the target of one edit per draft." in error


@pytest.mark.parametrize("index", [0, -1, 2, True, "1"])
def test_attach_experience_needs_an_original_active_index(index):
    faded = {**entry(1, "phenomenon", [1]), "active": False}
    passes = world_passes([faded, entry(2, "phenomenon", [1])], episode=2)
    reply = empty_record()
    reply["world_entries"]["attach_experience"] = [{"index": index, "experiences": [exp(2)]}]
    [error] = passes.check_record(reply, set(passes.authorized))
    expected = "not a numbered item" if type(index) is int else "not a whole number"
    assert expected in error


@pytest.mark.parametrize(("experiences", "expected"), [
    ([], "experiences must be a nonempty list"),
    ([exp(3)], "experiences cite episode 'episode-003'"),
])
def test_attach_experience_requires_authorized_evidence(experiences, expected):
    passes = world_passes([entry(1, "phenomenon", [1])], episode=2)
    reply = empty_record()
    reply["world_entries"]["attach_experience"] = [{"index": 1, "experiences": experiences}]
    [error] = passes.check_record(reply, set(passes.authorized))
    assert expected in error


def test_attach_experience_updates_last_seen_and_resets_the_unseen_count(sandbox, monkeypatch):
    _, story, _, _ = sandbox
    monkeypatch.setenv("VENUS_PHENOMENON_FADE", "1")
    (story / "state").mkdir(exist_ok=True)
    original = entry(1, "phenomenon", [0])
    unseen = entry(2, "phenomenon", [0])
    original["where"] = [{"type": "place", "id": "The Dock"}]
    path = story / "state" / "ledger.json"
    path.write_text(json.dumps({"last_episode": 0, "continuity_format": "stage2-v1",
                                "world_state": {"world_entries": [original, unseen]}}), encoding="utf-8")
    reply = empty_record()
    fresh = exp(1, "The light wavered under the same boards.")
    reply["world_entries"]["attach_experience"] = [{"index": 1, "experiences": [fresh]}]
    summary = run(sandbox, scripted(record=reply))
    assert [fade["id"] for fade in summary["world_code_fades"]["fades"]] == ["we-002"]
    kept, faded = json.loads(path.read_text(encoding="utf-8"))["world_state"]["world_entries"]
    assert kept == {**original, "experiences": [*original["experiences"], fresh], "linger_grace_nights": 1}
    assert vwe.last_seen_episode(kept) == 1 and not faded["active"]
    assert fades([kept], tonight=1, default=1) == []
    assert fades([kept], tonight=2, default=1) == []
    [after] = vwe.apply_code_fades([kept], [], "episode-002")
    assert "linger_grace_nights" not in after and after["linger_grace_used_since"] == 1
    assert fades([after], tonight=3, default=1) == ["we-001"]


@pytest.mark.parametrize("replacement_episode", [None, "episode-011"])
def test_pass1_evidence_budget_keeps_recent_experiences_and_one_revision_highlight(tmp_path, monkeypatch, replacement_episode):
    standing = entry(1, "lasting_change", [])
    evidence = lambda night: exp(night, f"EVIDENCE_{night:03d}")
    standing["experiences"] = [*(evidence(n) for n in range(12, 51)), evidence(11)]
    standing["history"] = [{"text": "First prior wording.", "experiences": [evidence(n) for n in range(1, 6)]},
                           {"text": "Newest prior wording.", "experiences": [evidence(n) for n in range(6, 11)]}]
    if replacement_episode:
        standing["history"][-1]["episode_id"] = replacement_episode
    original = copy.deepcopy(standing)
    passes = world_passes([standing], episode=51)
    prompt = passes.record_messages()[0]["content"]
    assert all(f"EVIDENCE_{n:03d}" in prompt for n in (10, 48, 49, 50))
    assert all(f"EVIDENCE_{n:03d}" not in prompt for n in range(1, 48) if n != 10)
    label = "revised in episode-011" if replacement_episode else "before revision"
    assert f"Earlier wording ({label}): Newest prior wording." in prompt
    assert "First prior wording." not in prompt
    assert "[... 46 earlier episodes in history; request via lookup_episodes if needed]" in prompt

    first = empty_record()
    first["lookup_episodes"] = ["episode-001"]
    seen = {}
    passes.run(caller=scripted(record=first, seen=seen,
                               override={vworld.RECORD_LABEL + ".with_history": empty_record()}.get),
               chron_dir=tmp_path, call_with_retry=vchron._call_with_one_retry, max_verifications=3)
    assert "DIGEST_1" in seen[vworld.RECORD_LABEL + ".with_history"][0]["content"]
    assert passes.entries == [original] and standing == original

    settings = config.continuity_settings()
    monkeypatch.setattr(config, "continuity_settings", lambda: {**settings, "max_inline_experiences": 1})
    smaller = world_passes([standing], episode=51).record_messages()[0]["content"]
    assert "EVIDENCE_049" not in smaller and "[... 48 earlier episodes in history;" in smaller


def test_two_identical_world_attaches_in_one_reply_retry(tmp_path):
    passes = world_passes([entry(1, "lasting_change", [1])], episode=2)
    duplicate = empty_record()
    duplicate["world_entries"]["attach_experience"] = [{"index": 1, "experiences": [exp(2)]}] * 2
    corrected = empty_record()
    corrected["world_entries"]["attach_experience"] = duplicate["world_entries"]["attach_experience"][:1]
    seen = {}
    result = passes.run(caller=scripted(record=duplicate, seen=seen,
                                        override={vworld.RECORD_LABEL + ".retry": corrected}.get),
                        chron_dir=tmp_path, call_with_retry=vchron._call_with_one_retry, max_verifications=3)
    assert "Each numbered item can be the target of one edit per draft." in seen[vworld.RECORD_LABEL + ".retry"][-1]["content"]
    assert result["record_reply"]["world_entries"]["attach_experience"] == corrected["world_entries"]["attach_experience"]

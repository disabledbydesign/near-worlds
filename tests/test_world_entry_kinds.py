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
    schema = vworld.record_schema(["The Dock"], [], ["cat"], has_entries=True)
    ops = schema["properties"]["world_entries"]["properties"]
    assert list(ops) == ["append", "revise", "revive", "fade"]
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


def world_passes(world_entries, episode=3, span=None, episode_slice=None):
    episodes = [{"id": f"episode-{n:03d}", "episode": n, "text": f"DIGEST_{n}", "perspective_mode": "multinatural"}
                for n in range(1, episode)]
    return vworld.WorldPasses(
        record_prompt="RECORD ROLE", growth_prompt="GROWTH ROLE", episode=episode, world_episodes=episodes,
        world_state={"world_entries": world_entries}, signal={}, places=PLACES, residents={"cat": "The Cat"},
        recent_window=3, block_text=vctx.load_block_text(), check_story_dates=vchron._check_story_dates,
        phenomenon_fade_after_unseen=span, episode_slice=episode_slice)


def test_pass2_reads_the_record_after_code_fading_and_fades_are_logged(tmp_path):
    passes = world_passes([entry(1, "phenomenon", [1], text="A violet mist hung by the porch."),
                           entry(2, "lasting_change", [1], text="A pane cracked.")], episode=3, span=2)
    seen = {}

    def caller(label, messages, schema):
        seen[label] = copy.deepcopy(messages)
        reply = ({"checks": [presence_check(1)]} if label == vworld.PRESENCE_LABEL else world_pass_reply(label))
        return {"parsed": copy.deepcopy(reply), "raw": {}, "seconds": 0.0}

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
def presence_check(index, outcome="not_present", evidence=None, *, source=None):
    if source is None:
        source = "none" if outcome == "not_present" else "round_event"
    return {"index": index, "matched_source": source, "tonight_evidence": evidence, "outcome": outcome}


@pytest.mark.parametrize(("checks", "error"), [
    ([], "missing indexes [2]"),
    ([presence_check(2), presence_check(2)], "repeated indexes [2]"),
    ([presence_check(1), presence_check(2)], "index 1 is not a numbered active phenomenon"),
    ([presence_check(True)], "index has invalid type"),
    ([{"index": 2, "tonight_evidence": None, "outcome": "not_present"}], "is missing matched_source"),
    ([presence_check(2, source="guessed")], "matched_source has invalid value"),
    ([presence_check(2, [])], "outcome has invalid type"),
    ([presence_check(2, "guessed")], "outcome has invalid value"),
    ([presence_check(2, "not_present", "It rang.")], "requires null tonight_evidence"),
    ([presence_check(2, evidence="")], "requires null tonight_evidence"),
    ([presence_check(2, source="happening")], "matched_source='happening', outcome='not_present'"),
    ([presence_check(2, "continued_same", "It rang.", source="none")], "matched_source='none', outcome='continued_same'"),
    ([presence_check(2, "continued_same")], "requires nonempty tonight_evidence"),
    ([presence_check(2, "shifted", "  ")], "requires nonempty tonight_evidence"),
    ([presence_check(2, "explicitly_ended", 5)], "tonight_evidence has invalid type"),
    ([{**presence_check(2), "extra": 1}], "has unknown field extra"),
])
def test_presence_validation(checks, error):
    valid, errors = vworld.validate_presence_reply({"checks": checks}, {2})
    assert any(error in e for e in errors)
    assert set(valid) == ({2} if error.startswith("index 1") else set())


def test_presence_schema_and_temperature():
    schema = vworld.presence_schema()["properties"]["checks"]["items"]
    assert list(schema["properties"]) == schema["required"] == ["index", "matched_source", "tonight_evidence", "outcome"]
    assert schema["properties"]["matched_source"]["enum"] == ["happening", "round_event", "both", "none"]
    assert vworld.validate_presence_reply({"checks": [presence_check(2)]}, {2}) == ({2: presence_check(2)}, [])
    assert vworld.validate_presence_reply({"checks": [presence_check(2)], "extra": ""}, {2})[0] == {}
    assert vworld.temperature_for(vworld.PRESENCE_LABEL, 0.8) == 0.2
    assert vworld.temperature_for(vworld.PRESENCE_LABEL + ".retry", 0.8) == 0.2


@pytest.mark.parametrize(("episode", "entries"), [
    (1, [entry(1, "phenomenon", [0])]),
    (2, [entry(1, "lasting_change", [1]), entry(2, None, [1]),
         {**entry(3, "phenomenon", [1]), "active": False}]),
])
def test_presence_skips_without_eligible_phenomena(tmp_path, episode, entries):
    passes = world_passes(entries, episode=episode)
    calls = []
    result = passes.run(caller=scripted(calls=calls), chron_dir=tmp_path,
                        call_with_retry=vchron._call_with_one_retry, max_verifications=3)
    assert vworld.PRESENCE_LABEL not in calls
    assert result["entry_diagnostics"]["presence"]["status"] == "skipped"
    assert not list(tmp_path.glob("chronicler-presence-world-*"))


@pytest.mark.parametrize("retry_valid", [True, False])
def test_presence_keeps_the_first_good_check_and_asks_only_about_the_rest(tmp_path, retry_valid):
    label = vworld.PRESENCE_LABEL
    passes = world_passes([entry(1, "phenomenon", [1]), entry(2, "phenomenon", [1])], span=1)
    kept = presence_check(1, "continued_same", "It rang beneath the planks.")
    # Sent again with other words, the check already kept stays as it was.
    again = presence_check(1, "continued_same", "Other words.")
    replies = {label: {"checks": [kept]},
               label + ".retry": {"checks": [again, presence_check(2)] if retry_valid else [again]}}
    calls = []
    result = passes.run(caller=scripted(calls=calls, override=replies.get), chron_dir=tmp_path,
                        call_with_retry=vchron._call_with_one_retry, max_verifications=3)
    assert calls[:3] == [label, label + ".retry", vworld.RECORD_LABEL]
    assert len([call for call in calls if call.startswith(label)]) == 2
    diagnostics = result["entry_diagnostics"]["presence"]
    assert diagnostics["status"] == ("checked" if retry_valid else "contained")
    assert diagnostics["checks"] == [kept, presence_check(2)]
    assert diagnostics["unchecked_indexes"] == ([] if retry_valid else [2])
    assert ("warning" in diagnostics) is not retry_valid
    assert [fade["id"] for fade in result["code_fades"]] == ["we-002"]
    second = (tmp_path / "chronicler-presence-world-call-02-input.txt").read_text(encoding="utf-8")
    assert "2. Entry 2." in second and "1. Entry 1." not in second


def test_outcomes_apply_using_original_indexes_and_keep_verbatim_evidence(tmp_path):
    entries = [entry(1, "lasting_change", [1]), {**entry(2, "phenomenon", [1]), "active": False},
               entry(3, "phenomenon", [2]), entry(4, "phenomenon", [1]), entry(5, "phenomenon", [1]),
               entry(6, "phenomenon", [1]), entry(7, "phenomenon", [1]), entry(8, "phenomenon", [1])]
    entries[3]["where"] = [{"type": "place", "id": "The Dock"}]
    passes = world_passes(entries, span=2)
    ended, same, shifted = "It went silent.  ", "  The sheen still hung.", "It split into two thin strands. "
    checks = [presence_check(2, "explicitly_ended", ended), presence_check(3, "continued_same", same, source="both"),
              presence_check(4, "continued_same", "It still shone."), presence_check(5, "shifted", shifted, source="happening"),
              presence_check(6, "shifted", "It narrowed to a thread."), presence_check(7)]
    record = empty_record()
    record["world_entries"]["revise"] = [{**item(text="The lit ring grew smaller.", episode=3), "replace": [4]},
                                        {**item(text="A narrow thread glinted.", episode=3), "replace": [6]}]
    seen = {}
    raw = json.dumps({"checks": checks}, indent=3)
    stub = scripted(record=record, seen=seen)

    def caller(label, messages, schema):
        if label == vworld.PRESENCE_LABEL:
            assert schema == vworld.presence_schema()
            return {"parsed": {"checks": checks}, "raw": {"message": {"content": raw}}}
        return stub(label, messages, schema)

    result = passes.run(caller=caller, chron_dir=tmp_path,
                        call_with_retry=vchron._call_with_one_retry, max_verifications=3)
    chron = tmp_path / "chronicler-presence-world"
    assert chron.with_name(chron.name + "-call-01-reply.json").read_bytes() == raw.encode()
    assert chron.with_name(chron.name + "-reply.json").read_bytes() == raw.encode()
    raw_checks = json.loads(chron.with_name(chron.name + "-reply.json").read_bytes())["checks"]
    assert all(list(check) == ["index", "matched_source", "tonight_evidence", "outcome"] for check in raw_checks)
    assert chron.with_name(chron.name + "-call-01-input.txt").read_bytes() == vworld.vc.model_input_text(passes.presence_messages()).encode()
    saved_schema = json.loads(chron.with_name(chron.name + "-schema.json").read_bytes())
    assert saved_schema == vworld.presence_schema()
    assert list(saved_schema["properties"]["checks"]["items"]["properties"]) == list(raw_checks[0])
    presence = passes.presence_messages()[0]["content"]
    record_prompt = seen[vworld.RECORD_LABEL][0]["content"]
    labels = passes.labels
    assert "1. Entry 1." in record_prompt and "1. Entry 1." not in presence
    for index, entry_id in enumerate(range(3, 9), 2):
        assert f"{index}. Entry {entry_id}." in presence
        assert f"{index}. Entry {entry_id}." in record_prompt
    assert labels["presence_shifted_heading"] in record_prompt and f"5. {shifted}" in record_prompt
    assert labels["presence_ended_heading"] in record_prompt and f"2. {ended}" in record_prompt
    assert "- Entry 3." in seen[vworld.GROWTH_LABEL][0]["content"].split(labels["faded_entries_heading"])[1]
    assert [fade["id"] for fade in result["code_fades"]] == ["we-008"]
    after = passes.entries_after(result["record_reply"])
    assert not after[2]["active"] and after[2]["history"][-1] == {"fade": [exp(3, ended)]}
    assert after[3] == {**entries[3], "experiences": [exp(1), exp(3, same)]}
    assert after[4]["experiences"] == [exp(3)]
    assert after[5]["experiences"] == [exp(1), exp(3, shifted)]
    assert after[6]["experiences"] == [exp(3)]
    saved = json.loads((tmp_path / "chronicler-record-world-entry-checks.json").read_text(encoding="utf-8"))
    assert saved["presence"]["checks"] == checks and saved["presence"]["shifted_fallback"] == [5]
    for check in saved["presence"]["checks"]:
        del check["matched_source"]
    passes.presence_checks = saved["presence"]["checks"]
    assert passes.entries_after(result["record_reply"]) == after


@pytest.mark.parametrize("operation", ["revise", "fade"])
def test_presence_ended_reserves_its_number_for_the_existing_collision_retry(tmp_path, operation):
    passes = world_passes([entry(1, "phenomenon", [1])], episode=2)
    reply = empty_record()
    reply["world_entries"][operation] = (
        [{**item("until_changed"), "replace": [1]}] if operation == "revise"
        else [{"index": 1, "experiences": [exp(2)]}])
    seen = {}
    overrides = {vworld.RECORD_LABEL: reply, vworld.RECORD_LABEL + ".retry": empty_record(),
                 vworld.PRESENCE_LABEL: {"checks": [presence_check(1, "explicitly_ended", "The ringing stopped.")]}}
    result = passes.run(caller=scripted(seen=seen, override=overrides.get), chron_dir=tmp_path,
                        call_with_retry=vchron._call_with_one_retry, max_verifications=3)
    assert "Each numbered item can be the target of one edit per draft." in seen[vworld.RECORD_LABEL + ".retry"][-1]["content"]
    assert not passes.entries_after(result["record_reply"])[0]["active"]


def test_presence_reads_only_current_outward_events():
    withheld = {
        "episode_weave": "WITHHOLD_WEAVE", "tonights_weave": "WITHHOLD_TONIGHTS_WEAVE",
        "sky_and_weather": "WITHHOLD_SKY", "venus_message": "WITHHOLD_VENUS",
        "woven_into_the_soul": "WITHHOLD_SOUL", "woven_into_the_cosmology": "WITHHOLD_COSMOLOGY",
        "woven_into_places_and_residents": "WITHHOLD_PLACES", "woven_into_the_currents": "WITHHOLD_CURRENTS",
        "what_it_leaves_open": "WITHHOLD_LEAVES_OPEN",
    }
    div = {**withheld, "happenings": [
        {**withheld, "name": "Closing Name", "where": "The Dock", "what_begins": "SHOW_OPENING"},
        {"name": "Round Name", "where": "The Dock", "what_begins": "SHOW_SECOND_OPENING"},
    ]}
    ep = {"episode": 2, "unengaged_closing_turns": {"Closing Name": "hides"}, "rounds": [{
        "round": 1,
        "happening_turns": {"Round Name": "deepens", "Closing Name": "shifts"},
        "exchanges": [{"place": "The Dock", "beats": [{"speaker": "cat", "listener": "octopus",
                       "what_they_did": "SHOW_EXCHANGE", "private": "WITHHOLD_EXCHANGE_PRIVATE"}]}],
        "notices": {},
        "resolved": {
            "scene_summary": "WITHHOLD_ROUND_RECAP",
            "happening_updates": [{"happening": "Round Name", "what_shifted": "SHOW_SHIFT",
                                   "private": "WITHHOLD_SHIFT_PRIVATE"}],
            "room_events": [{"place": "The Dock", "event": "SHOW_EVENT", "id": "WITHHOLD_ROOM_ID"}],
            "outcomes": [{"resident": "cat", "new_place": "The Dock", "visible_activity": "SHOW_ACTION",
                          "private": "WITHHOLD_ACTION_PRIVATE"}],
        },
    }, {"round": 2, "happening_turns": {"Round Name": "lingers past dawn"}}]}
    sliced = vchron.build_world_chronicler_slice(ep, div, {}, {"The Dock"}, {"active_deep_signal": "WITHHOLD_SIGNAL"})
    sliced["prior_world_episodes"] = [{"text": "WITHHOLD_PRIOR_RECAP"}]
    original = {**entry(1, "phenomenon", [], text="SHOW_ENTRY"), "experiences": [exp(1, "WITHHOLD_EVIDENCE")],
                "history": [{"text": "WITHHOLD_OLD_TEXT"}]}
    passes = world_passes([original], episode=2, episode_slice=sliced)
    prompt = vworld.vc.model_input_text(passes.presence_messages())
    happenings, rounds = prompt.split("\n## What unfolded in the rounds", 1)
    assert "## What stirred in the world tonight\n" in happenings
    assert "- **Closing Name** (The Dock): SHOW_OPENING\n  - *How it turned tonight:* Closing turn: `hides`" in happenings
    assert ("- **Round Name** (The Dock): SHOW_SECOND_OPENING\n  - *How it turned tonight:* "
            "Round 1: `deepens` · Round 2: `lingers into the next night`") in happenings
    assert "`shifts`" not in happenings
    for material in ("SHOW_ENTRY", "SHOW_SHIFT", "SHOW_EXCHANGE", "SHOW_EVENT", "SHOW_ACTION"):
        assert material in rounds
    assert "*Happening turn (" not in rounds
    assert "### Diviner opening before play" not in prompt and "What begins:" not in prompt
    assert "WITHHOLD_" not in prompt and "DIGEST_" not in prompt


def test_presence_applies_to_ledger_and_retains_linger_grace(sandbox, monkeypatch):
    _, story, ep_dir, _ = sandbox
    run(sandbox, scripted())
    episode_path = ep_dir / "episode.json"
    episode = json.loads(episode_path.read_text(encoding="utf-8"))
    episode_path.write_text(json.dumps({**episode, "episode": 2}), encoding="utf-8")
    memories = ep_dir / "memory-records.jsonl"
    records = [json.loads(line) for line in memories.read_text(encoding="utf-8").splitlines()]
    memories.write_text("\n".join(json.dumps({**record, "episode": 2, "id": record["id"].replace("ep001", "ep002")})
                                   for record in records) + "\n", encoding="utf-8")
    monkeypatch.setenv("VENUS_PHENOMENON_FADE", "1")
    original = entry(1, "phenomenon", [1])
    original["where"] = [{"type": "place", "id": "The Dock"}]
    path = story / "state" / "ledger.json"
    ledger = json.loads(path.read_text(encoding="utf-8"))
    ledger["world_state"]["world_entries"] = [original, entry(2, "phenomenon", [1])]
    path.write_text(json.dumps(ledger), encoding="utf-8")
    evidence = "The light wavered under the same boards."
    # Leave the other check unresolved even on retry. Its age still advances.
    reply = {"checks": [presence_check(1, "continued_same", evidence)]}
    summary = run(sandbox, scripted(override={vworld.PRESENCE_LABEL: reply, vworld.PRESENCE_LABEL + ".retry": reply}.get))
    assert summary["mode"] == "applied" and summary["validation"]["passed"]
    assert summary["world_entry_checks"]["presence"]["unchecked_indexes"] == [2]
    assert any("Treated unchecked entries [2] as not_present." in warning for warning in summary["validation"]["soft_adjustments"])
    kept, faded = json.loads(path.read_text(encoding="utf-8"))["world_state"]["world_entries"]
    assert kept == {**original, "experiences": [exp(1), exp(2, evidence)], "linger_grace_nights": 1}
    assert vwe.last_seen_episode(kept) == 2 and not faded["active"]
    assert fades([kept], tonight=3, default=1) == []
    [after] = vwe.apply_code_fades([kept], [], "episode-003")
    assert "linger_grace_nights" not in after and after["linger_grace_used_since"] == 2
    assert fades([after], tonight=4, default=1) == ["we-001"]

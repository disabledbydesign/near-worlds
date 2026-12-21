"""Continuity history, evidence and growth pressure across played episodes."""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import venus_continuity as chronicler  # noqa: E402
import venus_chronicler as engine  # noqa: E402
import venus_context as vctx  # noqa: E402
import venus_cap_monitor as cap_monitor  # noqa: E402
import venus_currents as currents  # noqa: E402
from test_venus_chronicler import _copy_world_sandbox, _synthetic_episode_dir, _stage_structured_maps  # noqa: E402
from test_world_passes import world_pass_reply  # noqa: E402


def test_recent_world_and_resident_history_uses_played_episodes_in_order():
    world = [{"episode": i, "text": f"world episode {i}"} for i in (5, 1, 3, 2, 4)]
    # A resident who sat out episodes 2 and 4 carries their own three played
    # episodes, not the world's three most recent or a fabricated absence.
    cat = [{"episode": i, "text": f"cat episode {i}"} for i in (5, 1, 3)]
    world_before, cat_before = copy.deepcopy(world), copy.deepcopy(cat)
    assert [r["episode"] for r in chronicler.recent_history(world, limit=3)] == [3, 4, 5]
    assert [r["episode"] for r in chronicler.recent_history(cat, limit=3)] == [1, 3, 5]
    assert world == world_before and cat == cat_before


def test_one_setting_controls_record_context_journal_window_and_n_placeholder(monkeypatch):
    settings = {"recent_episodes": 2}
    monkeypatch.setattr(engine.config, "continuity_settings", lambda: settings)
    records = [
        {"id": f"episode-{i:03d}", "episode": i, "text": f"cat journal {i}",
         "details": {"ending_place": "The Study", "journal": {"entry": f"cat journal {i}", "what_lingers": f"pull {i}"}}}
        for i in range(1, 5)
    ]
    ledger = {"continuity": {"residents": {"cat": {"episodes": records}, "axolotl": {"episodes": [
        {"id": "episode-004", "episode": 4, "details": {"journal": {"entry": "OTHER_PRIVATE"}}}
    ]}}}}
    scope = {"episodes": records, "arc": []}
    recent_json = engine._history_prompt(scope, 5).split("## Recent episode records\n", 1)[1].split("\n\n## Historical arc", 1)[0]
    assert [r["episode"] for r in json.loads(recent_json)] == [3, 4]
    old_window = [{"episode": 4, "place": "The Study", "entry": "cat journal 4", "what_lingers": "pull 4"}]
    current = {"episode": 5, "place": "The Study", "entry": "cat journal 5", "what_lingers": "pull 5"}
    assert [j["episode"] for j in engine._recent_resident_journals(ledger, "cat", old_window, current)] == [4, 5]
    assert engine._format_resident_record_job("{name}'s {n} entries; {name's} record", "The Cat") == "The Cat's 2 entries; The Cat's record"
    settings["recent_episodes"] = 4
    expanded = engine._recent_resident_journals(ledger, "cat", old_window, current)
    assert [j["episode"] for j in expanded] == [2, 3, 4, 5]
    assert all("OTHER_PRIVATE" not in j["entry"] for j in expanded)
    recent_json = engine._history_prompt(scope, 5).split("## Recent episode records\n", 1)[1].split("\n\n## Historical arc", 1)[0]
    assert [r["episode"] for r in json.loads(recent_json)] == [1, 2, 3, 4]
    assert "4 entries" in engine._format_resident_record_job("{n} entries", "The Cat")


def test_recent_window_configuration_rejects_nonpositive_values(monkeypatch):
    monkeypatch.setattr(engine.config, "_merged_section", lambda section: {"recent_episodes": 0})
    with pytest.raises(ValueError, match="positive integer"):
        engine.config.continuity_settings()


def test_resident_prompt_refreshes_journals_when_window_changes(tmp_path, monkeypatch):
    wb, story = _copy_world_sandbox(tmp_path)
    settings = {"recent_episodes": 2}
    monkeypatch.setattr(engine.config, "continuity_settings", lambda: settings)
    state = story / "state"
    state.mkdir(parents=True, exist_ok=True)
    (state / "cat.md").write_text(
        "### Earlier and unfolding history\n\nCAT_ARC\n\n### Your recent journals\n\nOLD_WINDOW\n",
        encoding="utf-8",
    )
    records = [
        {"id": f"episode-{i:03d}", "episode": i,
         "details": {"ending_place": "The Study", "journal": {"entry": f"CAT_JOURNAL_{i}", "what_lingers": "a trace"}}}
        for i in range(1, 5)
    ]
    ledger = {"continuity": {"residents": {"cat": {"episodes": records}, "octopus": {"episodes": [
        {"episode": 4, "details": {"journal": {"entry": "OTHER_PRIVATE"}}}
    ]}}}}
    (state / "ledger.json").write_text(json.dumps(ledger), encoding="utf-8")
    prompt = vctx.assemble_context("resident.system", worldbuilding=wb, story_dir=story, resident_id="cat").verbatim
    assert "CAT_ARC" in prompt and "CAT_JOURNAL_3" in prompt and "CAT_JOURNAL_4" in prompt
    assert "CAT_JOURNAL_1" not in prompt and "OLD_WINDOW" not in prompt and "OTHER_PRIVATE" not in prompt
    settings["recent_episodes"] = 4
    expanded = vctx.assemble_context("resident.system", worldbuilding=wb, story_dir=story, resident_id="cat").verbatim
    assert all(f"CAT_JOURNAL_{i}" in expanded for i in range(1, 5))
    assert "OTHER_PRIVATE" not in expanded


def test_arc_append_and_revision_keep_untouched_words_and_evidence():
    existing = [
        {"text": "A light trembled at the dock.", "evidence": ["episode-1"]},
        {"text": "A shape moved through the fog.", "evidence": ["episode-2"]},
        {"text": "The cat watched the water.", "evidence": ["episode-3"]},
    ]
    before = copy.deepcopy(existing)
    updated, errors = chronicler.apply_history_edits(
        existing,
        append=[{"text": "The reeds settled again.", "evidence": ["episode-4"]}],
        revise=[{"replace": [1, 2], "text": "A light trembled as a shape moved through fog.", "evidence": ["episode-4"]}],
        allowed_evidence={"episode-1", "episode-2", "episode-3", "episode-4"},
    )
    assert errors == []
    assert existing == before
    assert len(updated) == 3
    merged = next(x for x in updated if x["text"] == "A light trembled as a shape moved through fog.")
    assert set(merged["evidence"]) == {"episode-1", "episode-2", "episode-4"}
    assert before[2] in updated
    assert {"text": "The reeds settled again.", "evidence": ["episode-4"]} in updated


def test_arc_rejects_unavailable_evidence_and_preserves_existing_history():
    # In a sealed resident arc the allowed IDs come only from that resident's
    # own episode records. Another character's event must never be promoted.
    existing = [{"text": "You watched the window.", "evidence": ["cat-1"]}]
    updated, errors = chronicler.apply_history_edits(
        existing,
        append=[{"text": "You knew what happened in the Deep.", "evidence": ["axolotl-1"]}],
        revise=[{"replace": [1], "text": "You heard a secret in the Deep.", "evidence": ["axolotl-1"]}],
        allowed_evidence={"cat-1", "cat-2"},
    )
    assert errors
    assert updated == existing


def test_invalid_arc_revision_never_replaces_or_erases_an_entry():
    existing = [{"text": "A mist covered the shore.", "evidence": ["episode-1"]}]
    updated, errors = chronicler.apply_history_edits(
        existing,
        append=[],
        revise=[{"replace": [2], "text": "The mist returned.", "evidence": ["episode-2"]}],
        allowed_evidence={"episode-1", "episode-2"},
    )
    assert errors
    assert updated == existing


def test_arc_edits_are_atomic_when_one_citation_is_invalid():
    existing = [{"text": "The water stirred.", "evidence": ["episode-1"]}]
    updated, errors = chronicler.apply_history_edits(
        existing,
        append=[
            {"text": "A shell washed ashore.", "evidence": ["episode-2"]},
            {"text": "The stars answered.", "evidence": []},
        ],
        revise=[],
        allowed_evidence={"episode-1", "episode-2"},
    )
    assert errors
    assert updated == existing


def test_chronicler_can_request_earlier_sealed_history():
    scope = {
        "episodes": [{"id": f"episode-{i:03d}", "episode": i, "text": f"CAT_ONLY_RECORD_{i}"} for i in range(1, 6)],
        "arc": [],
    }
    seen = []
    def mock(label, messages, schema):
        seen.append((label, messages[0]["content"]))
        lookup = ["episode-001"] if len(seen) == 1 else []
        parsed = {
            "episode_record": "You returned to the shore.",
            "arc": {"append": [{"text": "You found your way back to the shore.", "evidence": ["episode-001", "episode-006"]}], "revise": []},
            "lookup_episodes": lookup,
        }
        return {"parsed": parsed, "seconds": 0.01}
    updated, _, _, _ = engine._record_continuity(mock, "chronicler.record.resident.cat", "Your lived record.", scope, 6)
    assert len(seen) == 2
    assert "CAT_ONLY_RECORD_1" not in seen[0][1]
    assert "CAT_ONLY_RECORD_1" in seen[1][1]
    assert "CAT_ONLY_RECORD_2" not in seen[1][1]
    assert updated["episodes"][-1]["episode"] == 6
    assert set(updated["arc"][0]["evidence"]) == {"episode-001", "episode-006"}


def test_resident_arc_gets_recent_journals_then_can_request_episode_detail(monkeypatch):
    monkeypatch.setattr(engine.config, "continuity_settings", lambda: {"recent_episodes": 2})
    scope = {"episodes": [
        {"id": f"episode-{i:03d}", "episode": i, "text": f"JOURNAL_{i}",
         "details": {"journal": {"entry": f"JOURNAL_{i}", "what_lingers": f"LINGERS_{i}"}, "rounds": [{"reply": f"DETAIL_{i}"}]}}
        for i in range(1, 4)
    ], "arc": []}
    seen = []
    def mock(label, messages, schema):
        seen.append(messages[0]["content"])
        return {"parsed": {"arc": {"append": [], "revise": []}, "lookup_episodes": ["episode-001"]} if len(seen) == 1 else
                {"arc": {"append": [], "revise": []}, "lookup_episodes": []}, "seconds": 0.01}
    engine._record_continuity(mock, "chronicler.record.resident.cat", "CURRENT_JOURNAL", scope, 4,
                              resident_journal="CURRENT_JOURNAL")
    assert "JOURNAL_2" in seen[0] and "JOURNAL_3" in seen[0] and "LINGERS_2" in seen[0]
    assert "JOURNAL_1" not in seen[0] and "DETAIL_2" not in seen[0] and "DETAIL_3" not in seen[0]
    assert "JOURNAL_1" in seen[1] and "DETAIL_1" in seen[1] and "DETAIL_2" not in seen[1]
    world = engine._history_prompt(scope, 4)
    assert "DETAIL_2" in world and "DETAIL_3" in world


def test_record_mixed_arc_update_and_lookup_preserves_draft():
    scope = {"episodes": [{"id": "episode-001", "episode": 1,
                           "text": "You heard a sound.", "details": {"rounds": [{"reply": "You listened."}]}}],
             "arc": []}
    arc = {"append": [{"text": "You returned to the water.", "evidence": ["episode-002"]}], "revise": []}
    prompts = []

    def caller(label, messages, schema):
        prompts.append(messages[0]["content"])
        return {"parsed": {"arc": copy.deepcopy(arc) if len(prompts) == 1 else {"append": [], "revise": []},
                            "lookup_episodes": ["episode-001"] if len(prompts) == 1 else []},
                "seconds": 0.01}

    updated, result, _, _ = engine._record_continuity(
        caller, "chronicler.record.resident.cat", "CURRENT", scope, 2,
        resident_journal="You returned to the water.")
    assert len(prompts) == 2
    assert "You listened." in prompts[1] and "You returned to the water." in prompts[1]
    assert updated["arc"] == arc["append"]
    assert result["arc"] == arc and result["lookup_episodes"] == []


def test_record_later_turn_can_withdraw_and_replace_one_staged_arc_change():
    scope = {"episodes": [{"id": "episode-001", "episode": 1, "text": "You heard a sound."}], "arc": []}
    replies = iter([
        {"arc": {"append": [{"text": "First interpretation.", "evidence": ["episode-002"]},
                             {"text": "A separate event.", "evidence": ["episode-002"]}], "revise": []},
         "lookup_episodes": ["episode-001"]},
        {"arc": {"append": [{"text": "Revised interpretation.", "evidence": ["episode-001"]}], "revise": []},
         "lookup_episodes": [], "withdraw_staged_changes": ["change-001"]},
    ])
    def caller(label, messages, schema):
        return {"parsed": next(replies), "seconds": 0.01}

    updated, _, _, _ = engine._record_continuity(
        caller, "chronicler.record.resident.cat", "CURRENT", scope, 2, resident_journal="You listened.")
    assert [item["text"] for item in updated["arc"]] == ["A separate event.", "Revised interpretation."]


def test_resident_arc_can_request_unlimited_prior_episodes_over_multiple_rounds():
    scope = {
        "episodes": [{"id": f"episode-{i:03d}", "episode": i, "text": f"PRIVATE_{i}"} for i in range(1, 11)],
        "arc": [{"text": "An earlier thread", "evidence": ["episode-001", "episode-006"]}],
    }
    prompts = []

    def mock(label, messages, schema):
        prompts.append(messages[0]["content"])
        assert "episode_record" not in schema["properties"]
        assert "maxItems" not in schema["properties"]["lookup_episodes"]
        if len(prompts) == 1:
            return {"parsed": {"arc": {"append": [], "revise": []}, "lookup_episodes": [f"episode-{i:03d}" for i in range(1, 6)]}, "seconds": 0.01}
        if len(prompts) == 2:
            return {"parsed": {"arc": {"append": [], "revise": []}, "lookup_episodes": ["episode-006", "episode-007"]}, "seconds": 0.01}
        return {"parsed": {"lookup_episodes": [], "arc": {"append": [], "revise": [
            {"replace": [1], "text": "The thread developed.", "evidence": ["episode-001", "episode-006", "episode-011"]}
        ]}}, "seconds": 0.01}

    updated, reply, _, prompt = engine._record_continuity(
        mock, "chronicler.record.resident.cat", "Your own memories.", scope, 11,
        resident_journal="The resident's exact journal.",
    )
    assert len(prompts) == 3
    assert "PRIVATE_1\"" not in prompts[0] and "PRIVATE_8\"" in prompts[0]
    assert "PRIVATE_1\"" in prompts[1] and "PRIVATE_6\"" not in prompts[1]
    assert "PRIVATE_1\"" in prompts[2] and "PRIVATE_6\"" in prompts[2]
    assert updated["episodes"][-1]["text"] == "The resident's exact journal."
    assert set(updated["arc"][0]["evidence"]) == {"episode-001", "episode-006", "episode-011"}
    assert reply["lookup_episodes"] == [] and prompt == prompts[-1]


def test_growth_can_cite_recalled_episode_outside_recent_history():
    scope = {"episodes": [{"id": f"episode-{i:03d}", "episode": i, "text": "recent"} for i in range(4, 8)]}
    seen = []
    def mock(label, messages, schema):
        return {"parsed": {"lookup_episodes": []}, "seconds": 0.01}
    def check(obj, allowed):
        seen.append(allowed)
        return [] if "episode-001" in allowed else ["recalled episode unavailable"]
    engine._growth_with_history(mock, "chronicler.resident.cat", [{"role": "system", "content": "Recalled episode 1."}, {"role": "user", "content": "Return JSON."}], {}, scope, check, recalled_evidence={"episode-001"})
    assert "episode-001" in seen[0]


def test_growth_chronicler_requests_only_its_own_older_records():
    scope = {"episodes": [{"id": f"episode-{i:03d}", "episode": i, "text": f"CAT_ONLY_{i}"} for i in range(1, 6)], "arc": []}
    seen = []
    def mock(label, messages, schema):
        seen.append(messages[0]["content"])
        return {"parsed": {
            "world_knowledge": {"append": ["You found a sheltered step."], "revise": []},
            "evidence": [{"field": "world_knowledge.append", "item": 1, "episodes": ["episode-001", "episode-002"], "experience": "You found the step in the earlier episode."}],
            "lookup_episodes": ["episode-001"] if len(seen) == 1 else (["episode-002"] if len(seen) == 2 else []),
        }, "seconds": 0.01}
    messages = [{"role": "system", "content": engine._render_history(scope, resident=True)}, {"role": "user", "content": "Consider growth."}]
    result, _, prompt = engine._growth_with_history(mock, "chronicler.resident.cat", messages, {}, scope, engine._check_growth_evidence)
    assert len(seen) == 3 and "CAT_ONLY_1" not in seen[0]
    assert "CAT_ONLY_1" in seen[1] and "CAT_ONLY_2" not in seen[1]
    assert "CAT_ONLY_1" in seen[2] and "CAT_ONLY_2" in seen[2]
    assert "CAT_ONLY_1" in prompt and result["evidence"][0]["episodes"] == ["episode-001", "episode-002"]

    def bad_lookup(label, messages, schema):
        return {"parsed": {"lookup_episodes": ["someone-elses-episode"]}, "seconds": 0.01}
    with pytest.raises(RuntimeError, match="lookup_episodes"):
        engine._growth_with_history(bad_lookup, "chronicler.resident.cat", messages, {}, scope, engine._check_growth_evidence)


def test_history_lookup_stops_if_the_model_only_repeats_the_same_request():
    scope = {"episodes": [{"id": "episode-001", "episode": 1, "text": "An earlier journal."}], "arc": []}
    def repeat(label, messages, schema):
        return {"parsed": {"arc": {"append": [], "revise": []}, "lookup_episodes": ["episode-001"]}, "seconds": 0.01}
    with pytest.raises(RuntimeError, match="requested again"):
        engine._record_continuity(repeat, "chronicler.record.resident.cat", "Your memories.", scope, 2,
                                  resident_journal="The present journal.")


def test_archived_world_and_resident_detail_keeps_only_scoped_episode_material(tmp_path):
    wb, _ = _copy_world_sandbox(tmp_path)
    ep_dir, div = _synthetic_episode_dir(tmp_path, wb)
    ep = json.loads((ep_dir / "episode.json").read_text(encoding="utf-8"))
    _, chars = vctx.load_characters(wb)
    seed = (wb / "seed.md").read_text(encoding="utf-8")
    cast = vctx.extract_cast_entries(seed)
    places = set(vctx.seed_places_list(seed))
    world = engine.build_world_chronicler_slice(ep, div, cast, places, {})
    world["prior_world_arc"] = "OLD_STATE_DO_NOT_ARCHIVE"
    source = engine._source_for_history(world, world=True)
    world_text = json.dumps(source)
    assert "OLD_STATE_DO_NOT_ARCHIVE" not in world_text
    assert "DIVINER_SECRET_WEAVE" not in world_text and "HOST_PC_SECRET" not in world_text
    assert "UNCAUGHT_FOREST_HAPPENING" in world_text
    assert "CAT_PRIVATE_JOURNAL_SECRET" not in world_text
    assert "Threshold quiet." in world_text

    cat = engine.build_resident_chronicler_slice(ep, "cat", chars, cast, {})
    cat["prior_story_arc"] = "OLD_PRIVATE_STATE"
    own = engine._source_for_history(cat, world=False)
    own_text = json.dumps(own)
    assert "CAT_PRIVATE_JOURNAL_SECRET" in own_text
    assert "OCTOPUS_PRIVATE_JOURNAL_SECRET" not in own_text
    assert "AXOLOTL_EXCHANGE_PRIVATE_READ" not in own_text
    assert "OLD_PRIVATE_STATE" not in own_text


def test_archived_episode_detail_refuses_dated_material():
    with pytest.raises(RuntimeError, match="cannot be safely saved"):
        engine._source_for_history({"opening": "At 14:30 the lantern lit."}, world=True)


def test_stripping_recorded_history_preserves_recent_journals():
    prompt = ("## Continuity\n\n### Earlier and unfolding history\n\nOLD_ARC\n\n"
              "### Recent episodes you lived\n\n#### Episode 1\n\nOLD_RECORD\n\n"
              "### Your recent journals\n\nJOURNAL_KEPT\n\n## Next section\n\nOTHER_KEPT")
    cleaned = engine._strip_recorded_history(prompt)
    assert "OLD_ARC" not in cleaned and "OLD_RECORD" not in cleaned
    assert "JOURNAL_KEPT" in cleaned and "OTHER_KEPT" in cleaned


def test_invalid_numbered_revision_is_held_instead_of_becoming_an_append():
    notes = []
    result, counts = engine.apply_numbered_edits(
        ["kept entry"], revise=[{"replace": [99], "text": "unsupported addition"}],
        label="knowledge", soft_adjustments=notes,
    )
    assert result == ["kept entry"] and counts["appended"] == 0
    assert notes and "held revision" in notes[0]


@pytest.mark.parametrize("last_episode", [1, 2])
def test_force_already_applied_or_older_episode_does_not_change_world(tmp_path, last_episode):
    wb, story = _copy_world_sandbox(tmp_path)
    ep_dir, div = _synthetic_episode_dir(tmp_path, wb)
    state = story / "state"
    state.mkdir()
    (state / "ledger.json").write_text(json.dumps({"last_episode": last_episode, "continuity_format": "stage2-v1"}), encoding="utf-8")
    (state / "world.md").write_text("Prior world must survive.", encoding="utf-8")
    archive = story / "archive" / "episode-001" / "before"
    archive.mkdir(parents=True)
    (archive / "manifest.json").write_text('{"files": []}', encoding="utf-8")
    before = {p.relative_to(story): p.read_bytes() for p in story.rglob("*") if p.is_file()}
    called = []
    def should_not_call(*args):
        called.append(args)
        raise RuntimeError("generation failed")
    with pytest.raises(RuntimeError, match="applied"):
        engine.run_chronicler(ep_dir=ep_dir, divination=div, worldbuilding=wb, story_dir=story,
                              apply=True, force=True, no_embed=True, caller=should_not_call, verbose=False)
    assert not called
    assert {p.relative_to(story): p.read_bytes() for p in story.rglob("*") if p.is_file()} == before
    with pytest.raises(RuntimeError, match="applied"):
        engine._apply_to_world(story_dir=story, worldbuilding_dir=wb, prepared={"episode": 1},
                               memory_records=[], summary_for_archive={}, embedder=None, force=True)
    assert {p.relative_to(story): p.read_bytes() for p in story.rglob("*") if p.is_file()} == before


@pytest.mark.parametrize("target_name", ["chronicler-summary.json", "evolution-log.jsonl"])
def test_archive_write_failure_rolls_back_story_and_memory(tmp_path, monkeypatch, target_name):
    wb, story = _copy_world_sandbox(tmp_path)
    ep_dir, _ = _synthetic_episode_dir(tmp_path, wb)
    state = story / "state"
    state.mkdir()
    (state / "world.md").write_text("Earlier world.\n", encoding="utf-8")
    (state / "ledger.json").write_text('{"last_episode": 0, "continuity_format": "stage2-v1"}\n', encoding="utf-8")
    archive = story / "archive" / "episode-001"
    archive.mkdir(parents=True)
    summary = archive / "chronicler-summary.json"
    summary.write_text("earlier summary\n", encoding="utf-8")
    log = story / "archive" / "evolution-log.jsonl"
    log.write_text("earlier events\n", encoding="utf-8")
    memory_path = story / "memories" / "episode-001.jsonl"
    prepared = {"episode": 1, "world_md": "Changed world.\n", "next_ledger": {"last_episode": 1},
                "resident_states_md": {}, "rendered_char_tomls": {},
                "evolution_events": [{"episode": 1, "kind": "test"}], "proposals": []}
    records = [json.loads(line) for line in (ep_dir / "memory-records.jsonl").read_text(encoding="utf-8").splitlines()]
    original_write = engine._atomic_write_text
    fail_path = summary if target_name == "chronicler-summary.json" else log
    failures = []
    def fail_once(path, text):
        if Path(path) == fail_path and not failures:
            failures.append(path)
            raise OSError("injected archive write failure")
        return original_write(path, text)
    monkeypatch.setattr(engine, "_atomic_write_text", fail_once)
    with pytest.raises(OSError, match="injected archive write failure"):
        engine._apply_to_world(story_dir=story, worldbuilding_dir=wb, prepared=prepared,
                               memory_records=records, summary_for_archive={"episode": 1}, embedder=None, force=False)
    assert failures
    assert (state / "world.md").read_text(encoding="utf-8") == "Earlier world.\n"
    assert json.loads((state / "ledger.json").read_text(encoding="utf-8"))["last_episode"] == 0
    assert not memory_path.exists()
    assert summary.read_text(encoding="utf-8") == "earlier summary\n"
    assert log.read_text(encoding="utf-8") == "earlier events\n"


def test_exchange_does_not_grant_all_places_partner_knows(tmp_path):
    wb, _ = _copy_world_sandbox(tmp_path)
    ep_dir, _ = _synthetic_episode_dir(tmp_path, wb)
    ep = json.loads((ep_dir / "episode.json").read_text(encoding="utf-8"))
    _, chars = vctx.load_characters(wb)
    seed = (wb / "seed.md").read_text(encoding="utf-8")
    cast = vctx.extract_cast_entries(seed)
    places = set(vctx.seed_places_list(seed))
    assert "The Deep" not in chars["cat"]["world"]["known_places"]
    assert "The Deep" in chars["axolotl"]["world"]["known_places"]
    initial = engine.build_resident_chronicler_slice(ep, "cat", chars, cast, {}, valid_places=places)
    assert "The Deep" not in initial["accessible_places"]
    ep["residents"]["cat"]["journal"]["entry"] += " I wonder about The Deep."
    learned = engine.build_resident_chronicler_slice(ep, "cat", chars, cast, {}, valid_places=places)
    assert "The Deep" in learned["accessible_places"]
    ep["residents"]["cat"]["journal"]["entry"] = "I watched a pale creature."
    ep["rounds"][0]["exchanges"][0]["beats"].append({
        "speaker": "axolotl", "listener": "cat", "what_they_did": "Points toward The Deep.",
        "how_it_landed": "A gesture toward The Deep.",
        "listener_reply": {"how_i_read_it": "They indicate The Deep.", "what_i_do": "I look toward the water."},
    })
    learned_exchange = engine.build_resident_chronicler_slice(ep, "cat", chars, cast, {}, valid_places=places)
    assert "The Deep" in learned_exchange["accessible_places"]


def test_recent_rendering_tracks_global_and_individual_played_windows():
    world = {"episodes": [], "arc": []}
    cat = {"episodes": [], "arc": []}
    def record(scope, episode, prefix):
        def mock(label, messages, schema):
            return {"parsed": {"episode_record": f"{prefix}_RECORD_{episode}", "arc": {"append": [], "revise": []}, "lookup_episodes": []}, "seconds": 0.01}
        return engine._record_continuity(mock, "test", "Context.", scope, episode)[0]
    for episode in range(1, 7):
        world = record(world, episode, "WORLD")
        if episode not in (2, 4):
            cat = record(cat, episode, "CAT")
    world_text = engine._render_history(world, resident=False)
    cat_text = engine._render_history(cat, resident=True)
    for episode in (4, 5, 6):
        assert f"WORLD_RECORD_{episode}" in world_text
    assert "WORLD_RECORD_3" not in world_text
    for episode in (3, 5, 6):
        assert f"CAT_RECORD_{episode}" in cat_text
    assert "CAT_RECORD_1" not in cat_text
    assert len(world["episodes"]) == 6 and len(cat["episodes"]) == 4


def test_soft_cap_tracks_persistent_excess_without_cutting_content():
    below = chronicler.observe_soft_cap({}, count=3, threshold=3)
    assert below["count"] == 3 and below["threshold"] == 3
    assert below["consecutive_over"] == 0
    first = chronicler.observe_soft_cap(below, count=4, threshold=3)
    second = chronicler.observe_soft_cap(first, count=5, threshold=3)
    assert first["consecutive_over"] == 1
    assert second["consecutive_over"] == 2
    assert second["count"] == 5 and second["peak"] == 5
    eased = chronicler.observe_soft_cap(second, count=3, threshold=3)
    assert eased["consecutive_over"] == 0
    assert eased["peak"] == 5


def test_resident_growth_schema_omits_reflection_and_separate_arc():
    schema = engine._growth_schema(engine.resident_chronicler_schema(
        resident_id="cat", eligible_relationship_targets=[], valid_places=[], addable_places=[],
    ), resident=True)
    assert "knowledge_reflection" not in schema["properties"] and "knowledge_reflection" not in schema["required"]
    assert "story_arc" not in schema["properties"] and "story_arc" not in schema["required"]


def test_storyteller_can_use_ordinary_word_matching_a_current_label(tmp_path):
    wb, story = _copy_world_sandbox(tmp_path)
    ep_dir, div = _synthetic_episode_dir(tmp_path, wb)
    div["happenings"][0]["carries"] = ["weight"]
    calls = []
    def mock(label, messages, schema):
        calls.append(label)
        if world_pass_reply(label) is not None:
            parsed = world_pass_reply(label)
        elif label.startswith("chronicler.record."):
            parsed = {"arc": {"append": [], "revise": []}, "lookup_episodes": []}
        elif label.startswith("chronicler.resident."):
            parsed = {"emergent_traits": {"append": [], "attach_experience": [], "revise": [], "remove": []},
                      "world_knowledge": {"append": [], "attach_experience": [], "revise": [], "remove": []}, "relationship_updates": [],
                      "known_places": {"append": [], "revise": []}, "form_vocabulary": {"append": [], "revise": []},
                      "developing_notes": {"start": [], "append_experience": [], "promote": [], "set_status": []}, "set_aside": [], "search_quiet_notes": [],
                      "lookup_episodes": [], "lookup_map_history": []}
        elif label.startswith("chronicler.story"):
            parsed = {"episode_story": "The light had a gentle weight across the lake."}
        else:
            raise AssertionError(label)
        return {"parsed": parsed, "raw": {}, "seconds": 0.01}
    _stage_structured_maps(wb)
    result = engine.run_chronicler(ep_dir=ep_dir, divination=div, worldbuilding=wb, story_dir=story,
                                   apply=True, no_embed=True, caller=mock, verbose=False)
    assert "chronicler.story.retry" not in calls
    assert result["validation"]["passed"] and result["mode"] == "applied"
    assert result["episode_digest"] == "The light had a gentle weight across the lake."
    assert (story / "state" / "ledger.json").exists()
    assert not (ep_dir / "chronicler" / "storyteller-held.json").exists()
    assert (ep_dir / "chronicler" / "chronicler-story-reply.json").exists()


def test_full_pipeline_keeps_mixed_draft_and_quiet_note_private_through_review(tmp_path):
    """A draft and lookup coexist, then the note can be reactivated after retrieval."""
    wb, story = _copy_world_sandbox(tmp_path)
    _stage_structured_maps(wb)
    ep_dir, div = _synthetic_episode_dir(tmp_path, wb)
    ep_path = ep_dir / "episode.json"
    ep = json.loads(ep_path.read_text(encoding="utf-8"))
    ep["episode"] = 2
    ep_path.write_text(json.dumps(ep), encoding="utf-8")
    quiet = {"id": "note-001", "status": "quiet", "text": "PRIVATE_NOTE: You hesitate near the water.",
             "related_fields": ["emergent_traits", "relationship_updates"], "related_residents": ["jellyfish"],
             "experiences": [{"episode_id": "episode-001", "experience": "You paused beside the water."}]}
    ledger = engine.default_ledger()
    ledger["last_episode"] = 1
    ledger["continuity"] = {"world": {"episodes": [], "arc": []}, "residents": {
        "cat": {"episodes": [{"id": "episode-001", "episode": 1, "text": "You paused by the water."}],
                "arc": [], "developing_notes": [quiet]}}}
    (story / "state").mkdir(parents=True, exist_ok=True)
    (story / "state" / "ledger.json").write_text(json.dumps(ledger), encoding="utf-8")
    # An emergent trait cites two distinct episodes (plan §4.7).
    source = [{"episode_id": "episode-001", "experience": "You paused by the water."},
              {"episode_id": "episode-002", "experience": "You approached the water."}]
    blank = {"world_knowledge": {"append": [], "attach_experience": [], "revise": [], "remove": []},
             "known_places": {"append": [], "revise": []}, "relationship_updates": [],
             "emergent_traits": {"append": [], "attach_experience": [], "revise": [], "remove": []},
             "form_vocabulary": {"append": [], "revise": []},
             "developing_notes": {"start": [], "append_experience": [], "promote": [], "set_status": []}, "set_aside": [], "search_quiet_notes": [],
             "lookup_episodes": [], "lookup_map_history": []}
    first = copy.deepcopy(blank)
    first["emergent_traits"]["append"] = [{"text": "You approach water with curiosity.", "experiences": source}]
    first["search_quiet_notes"] = [{"query": "water", "cursor": None}]
    final = copy.deepcopy(first)
    final["search_quiet_notes"] = []
    final["developing_notes"]["set_status"] = [{"id": "note-001", "status": "active"}]
    calls = []
    seen = {}
    current_episode = [2]
    third = copy.deepcopy(blank)
    third["developing_notes"]["set_status"] = [{"id": "note-001", "status": "quiet"}]

    def caller(label, messages, schema):
        calls.append(label)
        seen[label] = messages[0]["content"]
        if label.startswith("chronicler.record.resident."):
            parsed = {"arc": {"append": [], "revise": []}, "lookup_episodes": []}
        elif world_pass_reply(label) is not None:
            parsed = world_pass_reply(label)
        elif label in {"chronicler.resident.cat", "chronicler.resident.cat.verify"} and current_episode[0] == 3:
            parsed = third
        elif label == "chronicler.resident.cat":
            parsed = first
        elif label in {"chronicler.resident.cat.with_history", "chronicler.resident.cat.verify"}:
            parsed = final
        elif label.startswith("chronicler.resident."):
            parsed = blank
        elif label == "chronicler.story":
            parsed = {"episode_story": "The lake was quiet."}
        else:
            raise AssertionError(label)
        return {"parsed": copy.deepcopy(parsed), "raw": {}, "seconds": 0.01}

    result = engine.run_chronicler(ep_dir=ep_dir, divination=div, worldbuilding=wb,
                                   story_dir=story, apply=True, no_embed=True, caller=caller, verbose=False)
    assert result["validation"]["passed"] and result["mode"] == "applied"
    assert calls.index("chronicler.resident.cat") < calls.index("chronicler.resident.cat.with_history") < calls.index("chronicler.resident.cat.verify")
    assert "PRIVATE_NOTE" in seen["chronicler.resident.cat.with_history"]
    assert "You approach water with curiosity." in seen["chronicler.resident.cat.with_history"]
    assert "PRIVATE_NOTE" not in seen["chronicler.resident.octopus"]
    stored = json.loads((story / "state" / "ledger.json").read_text(encoding="utf-8"))
    saved = stored["continuity"]["residents"]["cat"]["developing_notes"]
    assert saved == [{**quiet, "status": "active"}]
    _, chars = vctx.load_characters(wb)
    assert "You approach water with curiosity." in chars["cat"]["personality"]["emergent_traits"]
    resident = vctx.assemble_context("resident.system", worldbuilding=wb, story_dir=story, resident_id="cat").verbatim
    assert "PRIVATE_NOTE" not in resident

    # The other resident is away, and no standing relationship exists. The
    # active note's existing association still makes its later quieting valid.
    assert "jellyfish" not in (chars["cat"].get("relationships") or {})
    next_root = tmp_path / "next_episode"
    next_root.mkdir()
    ep3_dir, div3 = _synthetic_episode_dir(next_root, wb)
    ep3_path = ep3_dir / "episode.json"
    ep3 = json.loads(ep3_path.read_text(encoding="utf-8"))
    ep3["episode"] = 3
    assert "jellyfish" in ep3["away_residents"] and "jellyfish" not in ep3["active_residents"]
    cast = {name: {"name": name} for name in chars}
    prior_slice = engine.build_resident_chronicler_slice(ep3, "cat", chars, cast, stored)
    assert "jellyfish" not in prior_slice["eligible_relationship_targets"]
    ep3_path.write_text(json.dumps(ep3), encoding="utf-8")
    (ep3_dir / "memory-records.jsonl").write_text("", encoding="utf-8")
    current_episode[0] = 3
    outcome = engine.run_chronicler(ep_dir=ep3_dir, divination=div3, worldbuilding=wb,
                                    story_dir=story, apply=True, no_embed=True, caller=caller, verbose=False)
    assert outcome["validation"]["passed"] and outcome["mode"] == "applied"
    updated = json.loads((story / "state" / "ledger.json").read_text(encoding="utf-8"))
    assert updated["continuity"]["residents"]["cat"]["developing_notes"] == [quiet]


def test_cap_monitor_only_counts_active_resident_episodes_and_never_truncates():
    ledger = {"continuity": {"world": {"arc": ["w"] * 16}, "residents": {"cat": {"arc": []}}}, "world_state": {}}
    chars = {"cat": {"world": {"knowledge": [f"knowledge {n}" for n in range(26)]}}}
    before = copy.deepcopy((ledger, chars))
    monitors = []
    for episode, active in ((1, ["cat"]), (2, []), (3, ["cat"]), (4, ["cat"])):
        prior = copy.deepcopy(ledger)
        monitor, warnings = cap_monitor.track_caps(prior, ledger, chars, active, episode)
        ledger["cap_monitor"] = monitor
        monitors.append((copy.deepcopy(monitor), list(warnings)))
    scope = "resident.cat.world.knowledge"
    assert monitors[0][0]["scopes"][scope]["episodes_over_cap"] == 1
    assert monitors[1][0]["scopes"][scope]["episodes_over_cap"] == 1
    assert monitors[2][0]["scopes"][scope]["episodes_over_cap"] == 2
    assert monitors[3][0]["scopes"][scope]["episodes_over_cap"] == 3
    assert any(scope in warning for warning in monitors[3][1])
    assert ledger["continuity"] == before[0]["continuity"] and chars == before[1]
    repeated, _ = cap_monitor.track_caps(ledger, ledger, chars, ["cat"], 4)
    assert repeated["scopes"][scope]["episodes_over_cap"] == 3
    chars["cat"]["world"]["knowledge"].append("another entry")
    higher, _ = cap_monitor.track_caps(ledger, ledger, chars, ["cat"], 5)
    ledger["cap_monitor"] = higher
    chars["cat"]["world"]["knowledge"].pop()
    lower, _ = cap_monitor.track_caps(ledger, ledger, chars, ["cat"], 6)
    assert lower["scopes"][scope]["episodes_over_cap"] == 5
    assert lower["scopes"][scope]["episodes_without_reduction"] == 1
    ledger["cap_monitor"] = lower
    chars["cat"]["world"]["knowledge"].pop()
    lower, _ = cap_monitor.track_caps(ledger, ledger, chars, ["cat"], 7)
    assert lower["scopes"][scope]["episodes_without_reduction"] == 0


def test_ollama_request_refuses_silent_context_truncation(monkeypatch):
    captured = {}
    class Response:
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def read(self):
            return b'{"message":{"content":"ok"}}'
    def fake_open(request, timeout):
        captured.update(json.loads(request.data.decode("utf-8")))
        return Response()
    monkeypatch.setattr(currents.urllib.request, "urlopen", fake_open)
    messages = [{"role": "system", "content": "Complete history for the episode."}]
    currents.call_ollama("test-model", messages, 100, 0.5, False)
    assert captured["messages"] == messages
    assert captured["truncate"] is False and captured["shift"] is False


def test_ollama_caps_output_and_retries_a_runaway_reply(monkeypatch, capsys):
    sent = []
    replies = [b'{"done_reason":"length","message":{"content":"{\\"a\\": \\"loop loop"}}',
               b'{"done_reason":"stop","message":{"content":"{}"}}']
    class Response:
        def __init__(self, body):
            self.body = body
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def read(self):
            return self.body
    def fake_open(request, timeout):
        sent.append(json.loads(request.data.decode("utf-8")))
        return Response(replies[len(sent) - 1])
    monkeypatch.setattr(currents.urllib.request, "urlopen", fake_open)
    result = currents.call_ollama("test-model", [], 100, 0.5, False)
    assert result["done_reason"] == "stop" and len(sent) == 2
    assert all(body["options"]["num_predict"] == currents.MAX_OUTPUT_TOKENS for body in sent)
    assert "hit the" in capsys.readouterr().out


def test_ollama_gives_back_a_cut_off_reply_after_the_retries(monkeypatch):
    calls = []
    class Response:
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def read(self):
            return b'{"done_reason":"length","message":{"content":"{\\"a\\": "}}'
    monkeypatch.setattr(currents.urllib.request, "urlopen", lambda request, timeout: calls.append(1) or Response())
    result = currents.call_ollama("test-model", [], 100, 0.5, False)
    assert result["done_reason"] == "length" and len(calls) == currents.MAX_LENGTH_RETRIES + 1


def test_two_pass_records_are_used_in_next_episode_with_sealed_perspectives(tmp_path):
    wb, story = _copy_world_sandbox(tmp_path)
    ep_dir, div = _synthetic_episode_dir(tmp_path, wb)
    calls = []
    seen = {}
    current_episode = [1]

    def mock(label, messages, schema):
        calls.append(label)
        seen[label] = messages[0]["content"]
        if label.startswith("chronicler.record.resident."):
            name = label.rsplit(".", 1)[-1]
            assert "episode_record" not in schema["properties"]
            assert "lingering_pulls" not in schema["properties"]
            parsed = {
                "arc": {"append": [{"text": f"{name.upper()}_PRIVATE_ARC_{current_episode[0]}: You heard the lantern.", "evidence": [f"episode-{current_episode[0]:03d}"]}], "revise": []},
                "lookup_episodes": [],
            }
        elif world_pass_reply(label) is not None:
            parsed = world_pass_reply(label)
        elif label.startswith("chronicler.resident."):
            assert "lingering_pulls" not in schema["properties"]
            parsed = {
                "emergent_traits": {"append": [], "attach_experience": [], "revise": [], "remove": []},
                "world_knowledge": {"append": [], "attach_experience": [], "revise": [], "remove": []},
                "relationship_updates": [], "known_places": {"append": [], "revise": []},
                "form_vocabulary": {"append": [], "revise": []},
                "developing_notes": {"start": [], "append_experience": [], "promote": [], "set_status": []}, "set_aside": [], "search_quiet_notes": [],
                "lookup_episodes": [], "lookup_map_history": [],
            }
        elif label == "chronicler.story":
            parsed = {"episode_story": "A lantern hummed near the water."}
        else:
            raise AssertionError(f"Unexpected call: {label}")
        return {"parsed": parsed, "raw": {}, "seconds": 0.01}

    _stage_structured_maps(wb)
    result = engine.run_chronicler(
        ep_dir=ep_dir, divination=div, worldbuilding=wb, story_dir=story,
        apply=True, no_embed=True, caller=mock, verbose=False,
    )
    assert result["validation"]["passed"]
    for name in ("cat", "octopus", "inkblob", "axolotl", "anglerfish"):
        assert f"chronicler.record.resident.{name}" in calls
        assert f"chronicler.resident.{name}" in calls
        assert calls.index(f"chronicler.record.resident.{name}") < calls.index(f"chronicler.resident.{name}")
        record_prompt = seen[f"chronicler.record.resident.{name}"]
        growth_prompt = seen[f"chronicler.resident.{name}"]
        assert "### Current stats" not in record_prompt
        assert "## This episode's private journal" in record_prompt
        assert "### Opening choice" not in record_prompt
        assert "### Round 1 (at" not in record_prompt
        assert "## How to read your stats" not in record_prompt
        assert "### Current stats" in growth_prompt
        assert "## How to read your stats" in growth_prompt
    assert "chronicler.record.resident.jellyfish" not in calls
    assert calls.index("chronicler.record.world") < calls.index("chronicler.growth.world")

    ledger = json.loads((story / "state" / "ledger.json").read_text(encoding="utf-8"))
    continuity = ledger["continuity"]
    assert "The Lantern Hum" in continuity["world"]["episodes"][-1]["text"]
    assert "WORLD_RECORD" not in continuity["world"]["episodes"][-1]["text"]
    assert continuity["residents"]["cat"]["episodes"][-1]["text"].startswith("CAT_PRIVATE_JOURNAL_SECRET")
    assert "jellyfish" not in continuity["residents"]

    diviner = vctx.assemble_context("diviner.system", worldbuilding=wb, story_dir=story).verbatim
    cat = vctx.assemble_context("resident.system", worldbuilding=wb, story_dir=story, resident_id="cat").verbatim
    octopus = vctx.assemble_context("resident.system", worldbuilding=wb, story_dir=story, resident_id="octopus").verbatim
    assert "WORLD_ARC" not in diviner
    assert "CAT_PRIVATE_JOURNAL_SECRET" not in diviner and "OCTOPUS_PRIVATE_JOURNAL_SECRET" not in diviner
    assert "CAT_PRIVATE_JOURNAL_SECRET" in cat and "CAT_PRIVATE_ARC" in cat
    assert "CAT_PULL: You wonder about the lantern." not in cat
    assert "CAT_PULL: You wonder about the lantern." not in seen["chronicler.resident.cat"]
    assert "OCTOPUS_PRIVATE_JOURNAL_SECRET" not in cat and "WORLD_RECORD" not in cat
    assert "OCTOPUS_PRIVATE_JOURNAL_SECRET" in octopus and "CAT_PRIVATE_JOURNAL_SECRET" not in octopus
    assert "CAT_PRIVATE_JOURNAL_SECRET" not in seen["chronicler.record.world"]
    assert "CAT_PRIVATE_JOURNAL_SECRET" not in seen["chronicler.growth.world"]

    # A second applied episode must consume the first saved records, then
    # carry both forward into the actual Diviner and resident prompts.
    next_dir = tmp_path / "second"
    next_dir.mkdir()
    ep2_dir, div2 = _synthetic_episode_dir(next_dir, wb)
    ep2_path = ep2_dir / "episode.json"
    ep2 = json.loads(ep2_path.read_text(encoding="utf-8"))
    ep2["episode"] = 2
    ep2["residents"]["cat"]["journal"]["entry"] += " EPISODE_TWO_PRIVATE"
    ep2["residents"]["cat"]["recalled_memories"] = [{"id": "ep001-cat-journal", "episode": 1, "kind": "journal", "text": "CAT_RECALLED_PRIVATE", "visible_to": ["cat"]}]
    ep2["residents"]["octopus"]["recalled_memories"] = [{"id": "ep001-octopus-journal", "episode": 1, "kind": "journal", "text": "OCTOPUS_RECALLED_PRIVATE", "visible_to": ["octopus"]}]
    for resident in ("cat", "octopus"):
        memories = ep2["residents"][resident]["recalled_memories"]
        ep2["residents"][resident]["resident_episode_transcript"] = [{
            "turn_id": "round-1", "kind": "round", "input": memories[0]["text"],
            "memories_presented": memories, "response": {"what_i_do": "I listen."},
        }]
    ep2_path.write_text(json.dumps(ep2), encoding="utf-8")
    (ep2_dir / "memory-records.jsonl").write_text("", encoding="utf-8")
    current_episode[0] = 2
    result2 = engine.run_chronicler(ep_dir=ep2_dir, divination=div2, worldbuilding=wb, story_dir=story,
                                    apply=True, no_embed=True, caller=mock, verbose=False)
    assert result2["validation"]["passed"]
    assert "CAT_PRIVATE_JOURNAL_SECRET" in seen["chronicler.record.resident.cat"]
    assert "OCTOPUS_PRIVATE_JOURNAL_SECRET" not in seen["chronicler.record.resident.cat"]
    assert "CAT_RECALLED_PRIVATE" in seen["chronicler.resident.cat"]
    assert "OCTOPUS_RECALLED_PRIVATE" not in seen["chronicler.resident.cat"]
    assert "CAT_RECALLED_PRIVATE" not in seen["chronicler.resident.octopus"]
    assert "CAT_RECALLED_PRIVATE" in seen["chronicler.record.resident.cat"]
    assert "CAT_RECALLED_PRIVATE" not in seen["chronicler.record.world"]
    assert "CAT_RECALLED_PRIVATE" not in seen["chronicler.growth.world"]
    diviner2 = vctx.assemble_context("diviner.system", worldbuilding=wb, story_dir=story).verbatim
    cat2 = vctx.assemble_context("resident.system", worldbuilding=wb, story_dir=story, resident_id="cat").verbatim
    assert "WORLD_ARC" not in diviner2
    assert "CAT_PRIVATE_JOURNAL_SECRET" in cat2 and "EPISODE_TWO_PRIVATE" in cat2
    assert cat2.count("EPISODE_TWO_PRIVATE") == 1
    assert "CAT_PRIVATE_RECORD" not in cat2
    for episode in range(3, 7):
        episode_dir = tmp_path / f"next_{episode}"
        episode_dir.mkdir()
        ep_dir_next, div_next = _synthetic_episode_dir(episode_dir, wb)
        ep_path = ep_dir_next / "episode.json"
        ep_data = json.loads(ep_path.read_text(encoding="utf-8"))
        ep_data["episode"] = episode
        ep_path.write_text(json.dumps(ep_data), encoding="utf-8")
        (ep_dir_next / "memory-records.jsonl").write_text("", encoding="utf-8")
        current_episode[0] = episode
        result = engine.run_chronicler(ep_dir=ep_dir_next, divination=div_next, worldbuilding=wb, story_dir=story,
                                       apply=True, no_embed=True, caller=mock, verbose=False)
        assert result["validation"]["passed"]
        resident = vctx.assemble_context("resident.system", worldbuilding=wb, story_dir=story, resident_id="cat").verbatim
        assert "CAT_PULL: You wonder about the lantern." not in resident


def test_identical_resend_of_a_staged_change_counts_as_confirmation():
    import venus_chronicler_drafts as drafts
    edit = {"text": "same words", "replace": [5]}
    replies = iter([
        {"notes": {"append": [], "revise": [edit]}, "lookup": [], "withdraw_staged_changes": []},
        {"notes": {"append": [], "revise": [dict(edit)]}, "lookup": [], "withdraw_staged_changes": []},
    ])
    calls = []

    def call(label, messages, checker):
        calls.append(label)
        reply = next(replies)
        return reply, 0.0, checker(reply)

    combined, _, _ = drafts.run_incremental_loop(
        label="chronicler.test", messages=[{"role": "system", "content": "S"}, {"role": "user", "content": "U"}],
        call=call, check=lambda obj: [], input_check=lambda obj: [], lookup_fields=["lookup"],
        resolve_lookups=lambda obj: {}, preview=lambda draft: draft, verify=True, change_fields=["notes"])
    assert len(calls) == 2
    assert combined["notes"]["revise"] == [edit]


def test_changed_resend_of_a_staged_index_still_holds():
    import pytest as _pytest
    import venus_chronicler_drafts as drafts
    replies = iter([
        {"notes": {"append": [], "revise": [{"text": "first", "replace": [5]}]}, "lookup": [], "withdraw_staged_changes": []},
        {"notes": {"append": [], "revise": [{"text": "different", "replace": [5]}]}, "lookup": [], "withdraw_staged_changes": []},
    ])

    def call(label, messages, checker):
        reply = next(replies)
        return reply, 0.0, checker(reply)

    with _pytest.raises(drafts.DraftLoopError, match="already staged"):
        drafts.run_incremental_loop(
            label="chronicler.test", messages=[{"role": "system", "content": "S"}, {"role": "user", "content": "U"}],
            call=call, check=lambda obj: [], input_check=lambda obj: [], lookup_fields=["lookup"],
            resolve_lookups=lambda obj: {}, preview=lambda draft: draft, verify=True, change_fields=["notes"])


@pytest.mark.parametrize("tag,field", [("emergent_traits", "emergent_traits"), ("world_hunch", "world_knowledge")])
def test_full_pipeline_promotes_a_ready_resident_note(tmp_path, tag, field):
    """A ready note is marked in the growth input; promote lands a trait with the note's experiences and quiets the note."""
    wb, story = _copy_world_sandbox(tmp_path)
    _stage_structured_maps(wb)
    ep_dir, div = _synthetic_episode_dir(tmp_path, wb)
    ep_path = ep_dir / "episode.json"
    ep = json.loads(ep_path.read_text(encoding="utf-8"))
    ep["episode"] = 3
    ep_path.write_text(json.dumps(ep), encoding="utf-8")
    trail = [{"episode_id": "episode-001", "experience": "You held still as the glow faltered."},
             {"episode_id": "episode-002", "experience": "You held still again by the sill."}]
    ready = {"id": "note-001", "status": "active", "text": "You held still when the glow faltered.",
             "related_fields": [tag], "related_residents": [], "experiences": trail}
    early = {"id": "note-002", "status": "active", "text": "You sniffed at the reeds.",
             "related_fields": [tag], "related_residents": [], "experiences": trail[:1]}
    ledger = engine.default_ledger()
    ledger["last_episode"] = 2
    ledger["continuity"] = {"world": {"episodes": [], "arc": []}, "residents": {
        "cat": {"episodes": [{"id": f"episode-00{n}", "episode": n, "text": f"Night {n} by the sill."} for n in (1, 2)],
                "arc": [], "developing_notes": [ready, early]}}}
    (story / "state").mkdir(parents=True, exist_ok=True)
    (story / "state" / "ledger.json").write_text(json.dumps(ledger), encoding="utf-8")
    blank = {"world_knowledge": {"append": [], "attach_experience": [], "revise": [], "remove": []},
             "known_places": {"append": [], "revise": []}, "relationship_updates": [],
             "emergent_traits": {"append": [], "attach_experience": [], "revise": [], "remove": []},
             "form_vocabulary": {"append": [], "revise": []},
             "developing_notes": {"start": [], "append_experience": [], "promote": [], "set_status": []}, "set_aside": [], "search_quiet_notes": [],
             "lookup_episodes": [], "lookup_map_history": []}
    promote = copy.deepcopy(blank)
    promote["developing_notes"]["promote"] = [{"id": "note-001", "text": "PROMOTED_TRAIT: you wait out a faltering glow."}]
    seen = {}

    def caller(label, messages, schema):
        seen[label] = messages[0]["content"]
        if label.startswith("chronicler.record.resident."):
            parsed = {"arc": {"append": [], "revise": []}, "lookup_episodes": []}
        elif world_pass_reply(label) is not None:
            parsed = world_pass_reply(label)
        elif label == "chronicler.resident.cat":
            parsed = promote
        elif label.startswith("chronicler.resident."):
            parsed = blank
        elif label == "chronicler.story":
            parsed = {"episode_story": "The lake was quiet."}
        else:
            raise AssertionError(label)
        return {"parsed": copy.deepcopy(parsed), "raw": {}, "seconds": 0.01}

    result = engine.run_chronicler(ep_dir=ep_dir, divination=div, worldbuilding=wb,
                                   story_dir=story, apply=True, no_embed=True, caller=caller, verbose=False)
    assert result["validation"]["passed"] and result["mode"] == "applied"
    notes_input = seen["chronicler.resident.cat"].split("## Your private active developing notes\n", 1)[1].split("\n\n## ", 1)[0]
    labels = vctx.load_block_text()["chronicler"]
    # A ready note brings the calm review cue, directly above the notes list.
    cue_line, notes_input = notes_input.split("\n", 1)
    assert cue_line == labels["promote_review_cue"]
    shown = json.loads(notes_input)
    mark = labels["note_ready_mark_world_hunch" if tag == "world_hunch" else "note_ready_mark"]
    assert shown[0] == {"id": "note-001", "ready_mark": mark.format(count=2),
                        **{k: v for k, v in ready.items() if k != "id"}}
    assert shown[1] == early  # one episode: no mark
    _, chars = vctx.load_characters(wb)
    section, key = ("world", "knowledge") if tag == "world_hunch" else ("personality", "emergent_traits")
    assert "PROMOTED_TRAIT: you wait out a faltering glow." in chars["cat"][section][key]
    guides = seen["chronicler.resident.cat"].split("## Active note soft guides\n", 1)[1].split("\n\n## ", 1)[0]
    assert json.loads(guides)[tag] == {"count": 2, "guide": 8}
    stored = json.loads((story / "state" / "ledger.json").read_text(encoding="utf-8"))
    cat = stored["continuity"]["residents"]["cat"]
    assert cat["developing_notes"] == [{**ready, "status": "quiet"}, early]
    assert {"episode_id": "episode-003", "field": field, "operation": "promote", "before": [],
            "change": {"text": "PROMOTED_TRAIT: you wait out a faltering glow.", "experiences": trail,
                       "note_id": "note-001"}} in cat["growth_history"]
    assert result["resident_replies"]["cat"]["_promotions"][0]["note_id"] == "note-001"

"""Synthetic tests for tools/venus_diviner.py. No model is called."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import venus_diviner as vd  # noqa: E402

SEED = """# The World Seed

## 1. Premise
The Cat naps by the lake under Venus.

---

## 7. Guardrails
Keep it strange.

---

## 8. Visual & Mockup Spec
Palette #130A2E.
"""

READING = {"the_life_around_the_work": "Alex is applying to Harbour College.",
           "day_summary": "A day of drafting with Obsidian.",
           "work": [{"label": "Letters", "what_happened": "Fixed the CV margins."}],
           "venus_currents": [{"name": "A careful weight"}, {"name": "Scattered gathering"}]}


def good_output():
    happening = {"name": "x", **{f: "x" for f in vd.WOVEN}, "what_begins": "The lake hums.", "where": "Shore", "how_it_can_be_sensed": [{"from": "Porch", "what": "a hum", "edge": "a buzz"}],
                 "what_it_leaves_open": "x", "carries": ["A careful weight"]}
    return {"episode_weave": "Two pulls meet.", "venus_message": "Slow rose light.", "sky_and_weather": "Mist.", "happenings": [happening] * 3}


def test_seed_is_sections_one_to_seven_verbatim(tmp_path):
    path = tmp_path / "seed.md"
    path.write_text(SEED, encoding="utf-8")
    text = vd.seed_text(path)
    assert text.startswith("# The World Seed") and text.endswith("Keep it strange.")
    assert "Visual" not in text and "#130A2E" not in text


def test_model_input_holds_seed_reading_and_no_placeholders():
    messages = vd.build_messages(READING, "THE SEED TEXT")
    system, user = messages[0]["content"], messages[1]["content"]
    assert "THE SEED TEXT" in system and vd.STORY_START in system
    assert "{seed}" not in system and "{handle}" not in system and "{story_so_far}" not in system
    assert "Harbour College" in user


def test_checks_pass_on_a_clean_output():
    terms = vd.reading_terms(READING, None, "The Cat naps by the lake under Venus.", "Alex")
    checks = vd.check(READING, good_output(), {"prompt_eval_count": 100, "done_reason": "stop"}, 32768, terms)
    assert checks["problems"] == []
    assert checks["currents_not_carried"] == ["Scattered gathering"]


def test_checks_catch_leaks_numbers_and_unknown_currents():
    terms = vd.reading_terms(READING, None, "The Cat naps by the lake under Venus.", "Alex")
    assert {"Harbour", "College", "Obsidian", "CV", "Alex"} <= terms and "Venus" not in terms
    out = good_output()
    out["venus_message"] = "Alex's Obsidian light at 11:30."
    out["happenings"] = out["happenings"][:2] + [dict(out["happenings"][0], carries=["Invented current"])]
    checks = vd.check(READING, out, {"prompt_eval_count": 100, "done_reason": "length"}, 32768, terms)
    assert checks["possible_leaks"] == [{"in": "venus_message", "terms": ["Alex", "Obsidian"]}]
    assert checks["times_or_numbers"] == ["venus_message"]
    assert checks["unknown_currents_carried"] == ["Invented current"]
    assert {"possible_leaks", "times_or_numbers", "unknown_currents_carried", "did_not_finish_normally"} <= set(checks["problems"])


def test_too_few_happenings_is_a_problem():
    out = good_output()
    out["happenings"] = out["happenings"][:1]
    checks = vd.check(READING, out, {"prompt_eval_count": 1, "done_reason": "stop"}, 32768, set())
    assert "happening_count" in checks["problems"]


def test_woven_strands_are_checked_for_leaks():
    terms = vd.reading_terms(READING, None, "The Cat naps by the lake under Venus.", "Alex")
    out = good_output()
    out["happenings"] = [dict(out["happenings"][0], name="y", woven_into_the_currents="The weight of the CV margins.")] + out["happenings"][1:]
    checks = vd.check(READING, out, {"prompt_eval_count": 1, "done_reason": "stop"}, 32768, terms)
    assert checks["possible_leaks"] == [{"in": "happening: y", "terms": ["CV"]}]


def test_happening_fields_put_the_day_and_the_world_before_the_scene():
    schema = vd.build_schema(["Porch"])
    order = list(schema["properties"]["happenings"]["items"]["properties"])
    assert all(order.index(f) < order.index("what_begins") for f in vd.WOVEN)
    assert list(schema["properties"])[0] == "episode_weave"


def test_places_come_from_the_seed_and_bound_the_senses():
    seed = "## 5. Places\n1. **Indoors (The Study):** a room\n2. **Porch:** eaves\n## 6. Cast\n"
    assert vd.seed_places(seed) == ["Indoors (The Study)", "Porch"]
    sensed = vd.build_schema(["Porch"])["properties"]["happenings"]["items"]["properties"]["how_it_can_be_sensed"]
    assert sensed["items"]["properties"]["from"]["enum"] == ["Porch"]


def test_a_happening_sensed_from_nowhere_is_a_problem():
    out = good_output()
    out["happenings"] = out["happenings"][:2] + [dict(out["happenings"][0], name="z", how_it_can_be_sensed=[])]
    checks = vd.check(READING, out, {"prompt_eval_count": 1, "done_reason": "stop"}, 32768, set())
    assert checks["sensed_from_nowhere"] == ["z"] and "sensed_from_nowhere" in checks["problems"]


def test_diviner_single_source_assembly_preserves_key_instructions():
    assembled = vd.assemble_diviner_system(handle="Alex")
    text = assembled.verbatim
    assert "Alex's PCs" in text
    assert "## The Diviner's Job" in text
    assert "## How your work is used" in text
    assert "## What you write" in text
    assert "## Places: openness and neighbours" in text
    assert "episode_weave" in text and "how_it_can_be_sensed" in text
    assert "Visual & Mockup Spec" not in text
    assert "{" not in text


def test_diviner_world_record_privacy_and_window(tmp_path, monkeypatch):
    import json
    import venus_chronicler as chronicler
    marker = 'PRIVATE_RESIDENT_RECORD_XYZ'
    story = tmp_path / 'story'
    (story / 'state').mkdir(parents=True)
    (story / 'memories').mkdir()
    (story / 'memories' / 'episode-001.jsonl').write_text(marker, encoding='utf-8')
    source = {'divination': {'happenings': [{'name': 'Still water', 'where': 'The Dock', 'what_begins': 'A ripple begins.'}]},
              'unnoticed_happenings': [{'name': 'Still water', 'closing_turn': 'The ripple thins.'}],
              'round_summaries': [{'round': 1, 'happening_turns': {'Still water': 'INVENTED_OUTCOME'}}]}
    digest = chronicler.world_history_digest(source)
    ledger = {'continuity_format': 'stage2-v1', 'active_deep_signal': 'A deep pulse.',
              'pending_deep_reply': marker,
              'world_state': {'world_entries': [{'id': 'we-001', 'text': 'A branch rests.', 'where': [{'type': 'place', 'id': 'The Dock'}]},
                                                 {'id': 'we-002', 'text': 'FADED_MARKER', 'active': False, 'where': []}],
                              'open_mysteries': [{'text': 'A question remains.'}], 'emerging_themes': [{'text': 'Slow echoes.'}]},
              'residents': {'cat': {'arc': marker}},
              'continuity': {'world': {'episodes': [{'episode': 1, 'text': 'OLD_DIGEST'}, {'episode': 2, 'text': digest, 'details': {'resident_records': marker}}]},
                             'residents': {'cat': {'episodes': [{'journal': marker, 'notices': marker, 'views': marker}]}}}}
    (story / 'state' / 'ledger.json').write_text(json.dumps(ledger), encoding='utf-8')
    monkeypatch.setattr(vd.config, 'continuity_settings', lambda: {'recent_episodes': 1})
    result = vd.assemble_diviner_system(story_dir=story, handle='the Human').verbatim
    for expected in ('A branch rests.', 'The Dock', 'A question remains.', 'Slow echoes.', 'A deep pulse.', 'A ripple begins.', 'The ripple thins.'):
        assert expected in result
    assert 'Episode 2:\n' + digest in result
    monkeypatch.setattr(vd.config, 'continuity_settings', lambda: {'recent_episodes': 2})
    result_two = vd.assemble_diviner_system(story_dir=story, handle='the Human').verbatim
    assert result_two.index('Episode 1:\nOLD_DIGEST') < result_two.index('Episode 2:\n' + digest)
    for forbidden in (marker, 'FADED_MARKER', 'we-001', 'OLD_DIGEST', 'INVENTED_OUTCOME', '"where":'):
        assert forbidden not in result


def test_diviner_mode_blocks_and_job_text(tmp_path):
    for mode in ('multinatural', 'situated_knowledge'):
        prompt = vd.assemble_diviner_system(story_dir=tmp_path, handle='the Human', perspective_mode=mode)
        ids = [block.block_id for block in prompt.blocks]
        job = ids.index('diviner_job')
        assert ids[job - 1] == 'ontology_' + mode
        assert ('diviner_multinatural' in ids) == (mode == 'multinatural')
        if mode == 'multinatural':
            assert ids[job + 1] == 'diviner_multinatural'
    job_text = (vd.REPO / 'prompts/roles/diviner-job.md').read_text(encoding='utf-8')
    assert 'tonight' not in job_text.lower()


def test_diviner_refuses_unconfirmed_mode_change(tmp_path, monkeypatch):
    import json
    import pytest
    (tmp_path / 'state').mkdir()
    (tmp_path / 'state' / 'ledger.json').write_text(json.dumps({'continuity_format': 'stage2-v1', 'continuity': {'world': {'episodes': [{'perspective_mode': 'situated_knowledge'}]}}}), encoding='utf-8')
    monkeypatch.setattr(vd.config, 'perspective_mode', lambda: 'multinatural')
    with pytest.raises(RuntimeError, match='--confirm-mode-change'):
        vd.main(['--quiet', '--dry-run'], story_dir=tmp_path)
    assert vd.chronicler.check_mode_change(tmp_path, confirm_mode_change=True) == 'multinatural'


def test_ollama_request_disables_context_loss(monkeypatch):
    import json
    import io
    captured = {}
    def open_request(request, timeout):
        captured.update(json.loads(request.data))
        return io.BytesIO(b'{}')
    monkeypatch.setattr(vd.vc.urllib.request, 'urlopen', open_request)
    vd.vc.call_ollama('model', [], 128, 0.8, False)
    assert captured['truncate'] is False and captured['shift'] is False


def test_diviner_world_entries_carry_their_age(tmp_path):
    import json
    story = tmp_path / 'story'
    (story / 'state').mkdir(parents=True)
    episodes = [{'id': f'episode-{n:03d}', 'episode': n, 'text': f'Digest {n}.', 'perspective_mode': 'multinatural'} for n in (1, 2, 3)]
    ledger = {'continuity_format': 'stage2-v1',
              'world_state': {'world_entries': [
                  {'id': 'we-001', 'text': 'A branch rests.', 'where': [{'type': 'place', 'id': 'The Dock'}],
                   'experiences': [{'episode_id': 'episode-001', 'experience': 'It drifted in.'}]},
                  {'id': 'we-002', 'text': 'Mist hangs.', 'where': [],
                   'experiences': [{'episode_id': 'episode-003', 'experience': 'It rose.'}]},
                  {'id': 'we-003', 'text': 'An old mark.', 'where': []}]},
              'continuity': {'world': {'episodes': episodes}, 'residents': {}}}
    (story / 'state' / 'ledger.json').write_text(json.dumps(ledger), encoding='utf-8')
    result = vd.assemble_diviner_system(story_dir=story, handle='the Human', perspective_mode='multinatural').verbatim
    assert 'A branch rests. (The Dock) (last seen 3 nights ago)' in result
    assert 'Mist hangs. (last seen last night)' in result
    assert 'An old mark.' in result and 'An old mark. (' not in result

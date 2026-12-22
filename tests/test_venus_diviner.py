"""Synthetic tests for tools/venus_diviner.py. No model is called."""
import json
import re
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
# The step-1 packet (diagnostics input.json): the leak check reads the day's names from its items.
PACKET = {"items": [{"id": "i01", "where": "Harbour College", "text": "Drafted a letter in Obsidian."},
                    {"id": "i02", "where": "letters", "text": "Fixed the CV margins."}]}
SEED_LINE = "The Cat naps by the lake under Venus."


def good_output():
    happening = {"name": "x", **{f: "x" for f in vd.WOVEN}, "what_begins": "The lake hums.", "where": "Shore", "how_it_can_be_sensed": [{"from": "Porch", "what": "a hum", "edge": "a buzz"}],
                 "what_it_leaves_open": "x", "carries": ["A careful weight"]}
    return {"episode_weave": "Two pulls meet.", "venus_message": "Slow rose light.", "sky_and_weather": "Mist.", "happenings": [happening] * 2}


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
    assert user.startswith(vd.vctx.load_block_text()["diviner_currents"]["user_intro"] + "\n\n")
    assert json.loads(user.split("\n\n", 1)[1]) == {"venus_currents": [{"name": "A careful weight"}, {"name": "Scattered gathering"}]}
    assert "Harbour College" not in user and "The day on Venus" not in user


def test_checks_pass_on_a_clean_output():
    terms = vd.reading_terms(PACKET, SEED_LINE, "Alex")
    checks = vd.check(READING, good_output(), {"prompt_eval_count": 100, "done_reason": "stop"}, 32768, terms)
    assert checks["problems"] == []
    assert checks["currents_not_carried"] == ["Scattered gathering"]


def test_checks_catch_leaks_numbers_and_unknown_currents():
    terms = vd.reading_terms(PACKET, SEED_LINE, "Alex")
    assert {"Harbour", "College", "Obsidian", "CV", "Alex"} <= terms and "Venus" not in terms
    out = good_output()
    out["venus_message"] = "Alex's Obsidian light at 11:30."
    out["happenings"] = out["happenings"][:1] + [dict(out["happenings"][0], carries=["Invented current"])]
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
    terms = vd.reading_terms(PACKET, SEED_LINE, "Alex")
    out = good_output()
    out["happenings"] = [dict(out["happenings"][0], name="y", woven_into_the_currents="The weight of the CV margins.")] + out["happenings"][1:]
    checks = vd.check(READING, out, {"prompt_eval_count": 1, "done_reason": "stop"}, 32768, terms)
    assert checks["possible_leaks"] == [{"in": "happening: y", "terms": ["CV"]}]


def test_happening_fields_put_the_day_and_the_world_before_the_scene():
    schema = vd.build_schema(["Porch"])
    order = list(schema["properties"]["happenings"]["items"]["properties"])
    assert all(order.index(f) < order.index("what_begins") for f in vd.WOVEN)
    assert list(schema["properties"])[:2] == ["first_noticed", "episode_weave"]
    assert schema["required"] == list(schema["properties"])


def test_places_come_from_the_seed_and_bound_the_senses():
    seed = "## 5. Places\n1. **Indoors (The Study):** a room\n2. **Porch:** eaves\n## 6. Cast\n"
    assert vd.seed_places(seed) == ["Indoors (The Study)", "Porch"]
    sensed = vd.build_schema(["Porch"])["properties"]["happenings"]["items"]["properties"]["how_it_can_be_sensed"]
    assert sensed["items"]["properties"]["from"]["enum"] == ["Porch"]


def test_a_happening_sensed_from_nowhere_is_a_problem():
    out = good_output()
    out["happenings"] = out["happenings"][:1] + [dict(out["happenings"][0], name="z", how_it_can_be_sensed=[])]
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
    monkeypatch.setattr(vd.config, 'continuity_settings', lambda: {'recent_episodes': 1, 'recent_kinds_episodes': 3})
    wb = vd.config.story_paths()["worldbuilding"]
    assembled = vd.assemble_diviner_system(story_dir=story, handle='the Human')
    result = assembled.verbatim
    full = vd.save_diviner_records(assembled, worldbuilding=wb, story_dir=story, out_dir=tmp_path, mode=None)
    for expected in ('A branch rests.', 'The Dock', 'Slow echoes.'):
        assert expected in result
    for expected in ('A branch rests.', 'The Dock', 'A question remains.', 'Slow echoes.', 'A deep pulse.', 'A ripple begins.', 'The ripple thins.'):
        assert expected in full
    assert 'Episode 2:\n' + digest in full
    assert (tmp_path / "diviner-record-full.txt").read_text(encoding="utf-8").strip() == full
    trimmed = (tmp_path / "diviner-record-trimmed.txt").read_text(encoding="utf-8")
    assert 'A branch rests.' in trimmed
    for forbidden in ('A question remains.', 'A deep pulse.', 'A ripple begins.', 'The ripple thins.', 'Reading earlier Diviner accounts'):
        assert forbidden not in result and forbidden not in trimmed
    monkeypatch.setattr(vd.config, 'continuity_settings', lambda: {'recent_episodes': 2, 'recent_kinds_episodes': 3})
    result_two = vd.save_diviner_records(assembled, worldbuilding=wb, story_dir=story, out_dir=None, mode=None)
    assert result_two.index('Episode 1:\nOLD_DIGEST') < result_two.index('Episode 2:\n' + digest)
    for forbidden in (marker, 'FADED_MARKER', 'we-001', 'OLD_DIGEST', 'INVENTED_OUTCOME', '"where":'):
        assert forbidden not in result and forbidden not in full


def test_diviner_mode_blocks_and_job_text(tmp_path):
    for mode in ('multinatural', 'situated_knowledge'):
        prompt = vd.assemble_diviner_system(story_dir=tmp_path, handle='the Human', perspective_mode=mode)
        ids = [block.block_id for block in prompt.blocks]
        job = ids.index('diviner_job')
        assert ids[job - 1] == 'ontology_' + mode
        assert ('diviner_multinatural' in ids) == (mode == 'multinatural')
        assert ids[job + 1] == 'diviner_job_closing'  # no dice block without a night's rolls
        if mode == 'multinatural':
            assert ids[job + 2] == 'diviner_multinatural'
    job_text = (vd.REPO / 'prompts/roles/diviner-job.md').read_text(encoding='utf-8')
    assert "two fresh beginnings" in job_text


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


# ---- D1a: the Diviner's happening `kind`, kept in the world record and listed back to it ----

def _section_6():
    """Drafts §6 (D1a): its two code blocks and the tie-in's before/after quotes, as written."""
    import re
    drafts = (vd.REPO / 'docs' / 'post-pilot-prompt-drafts.md').read_text(encoding='utf-8')
    section = drafts.split('## 6. D1a', 1)[1].split('\n## 7. ', 1)[0]
    blocks = re.findall(r'^```\w*\n(.*?)^```', section, re.S | re.M)
    quotes = re.findall(r'^> `\.\.\.(.*)`$', section, re.M)
    return blocks, quotes


def test_section_6_wording_is_in_place_verbatim():
    import tomllib
    blocks, quotes = _section_6()
    assert len(blocks) == 2 and len(quotes) == 2
    job = (vd.REPO / 'prompts/roles/diviner-job.md').read_text(encoding='utf-8')
    # Pilot 7 §9.5 replaced the whole job file, the D1a `kind` and `where` lines with it
    # (test_job_file_is_the_section_9_5_drop_in); the old tie-ins stay out.
    old_tie, new_tie = quotes
    assert new_tie not in job
    assert old_tie not in job
    drafts = (vd.REPO / 'docs/post-pilot-prompt-drafts.md').read_text(encoding='utf-8')
    section21_2 = drafts.split('### 21.2 ', 1)[1].split('### 21.3 ', 1)[0]
    budget = re.search(r'^```markdown\n([^\n]+)\n```', section21_2, re.M)[1]
    assert budget not in job  # Superseded by the shared-reach instructions in §23.1.
    labels = vd.vctx.load_block_text()['diviner_story']
    for key, value in tomllib.loads(blocks[1]).items():
        assert labels[key] == value
    block_text = (vd.REPO / 'prompts/block-text.toml').read_text(encoding='utf-8')
    assert all(block_text.count(line) == 1 for line in blocks[1].strip().splitlines())


def test_kind_is_a_required_string_before_name():
    places = ['Porch', 'Shore']
    happening = vd.build_schema(places)['properties']['happenings']['items']
    assert happening['properties']['kind'] == {'type': 'string'}
    assert happening['properties']['where'] == {'type': 'string', 'enum': places}
    order = list(happening['properties'])
    assert happening['required'] == order
    assert order[:10] == ['kind', 'where', 'how_it_moves', 'name', 'carries', *vd.WOVEN, 'what_begins']
    assert happening['properties']['how_it_moves'] == {'type': 'string'}


def test_old_starting_place_block_is_retired():
    assert 'diviner_starting_places' not in vd.vctx.load_block_text()
    context_map = (vd.REPO / 'prompts/context-map.toml').read_text(encoding='utf-8')
    assert 'diviner_starting_places' not in context_map and "This episode's rolled starting place" not in context_map


def test_sensing_schema_and_placeholder_stripping_leave_compact_reaches():
    places = {"_reaches": {"sky": "open sky"},
              "The Shore": {"reaches": [{"id": "sky", "quality": "direct"}]},
              "The Toolshed": {"reaches": []}}
    properties = vd.build_schema(list(places)[1:], reaches=places["_reaches"])["properties"]["happenings"]["items"]["properties"]
    assert properties["where"]["enum"] == ["The Shore", "The Toolshed"]
    assert properties["how_it_can_be_sensed"]["items"]["properties"]["from"]["enum"] == [
        "The Shore", "The Toolshed", "sky"]
    real = {"from": "sky", "what": "A flash crosses the air.", "edge": "A flicker."}
    empty_what = [{"from": "The Toolshed", "what": f" {absence} ", "edge": "a tick"}
                  for absence in ("", "None", "Null", "Nothing is perceptible here", "Nothing can be sensed",
                                  "Nothing reaches this room", "not perceptible", "cannot be sensed", "imperceptible")]
    empty_edge = [{"from": "The Toolshed", "what": "A flash.", "edge": f" {absence} "}
                  for absence in ("", "Null", "NONE", "N/A", "Nothing", "-")]
    both = {"from": "The Toolshed", "what": "nothing is perceptible", "edge": "null"}
    output = {"happenings": [
        {"name": "Flash", "how_it_can_be_sensed": [*empty_what, *empty_edge, real]},
        {"name": "Empty", "how_it_can_be_sensed": [both]},
        {"name": "Other", "how_it_can_be_sensed": [real]},
    ]}
    sensing = vd.resolve_sensing(output, places)
    assert output["happenings"][0]["how_it_can_be_sensed"] == [real]
    assert output["happenings"][1]["how_it_can_be_sensed"] == []
    assert sensing["expanded_reaches"] == {"sky": ["The Shore"]}
    assert sensing["stripped_unsensed_places"] == [
        *({"happening": "Flash", **row} for row in [*empty_what, *empty_edge]),
        {"happening": "Empty", **both},
    ]
    checks = vd.check({}, output, {"done_reason": "stop"}, 1000, set(), expected_count=3)
    assert checks["sensed_from_nowhere"] == ["Empty"]
    assert checks["problems"] == ["sensed_from_nowhere"]


def test_recent_starting_places_reads_only_recent_world_episodes(tmp_path):
    episodes = [{"details": {"divination": {"happenings": [{"where": place} for place in places]}}}
                for places in (["Older"], ["First", "Second"], ["First", ""])]
    episodes[1]["details"]["divination"]["happenings"][1]["returning_thread"] = {"id": "earlier"}
    episodes[2]["details"]["divination"]["happenings"].append({"where": "Carried", "carried_from": 2})
    episodes.append({"details": {"divination": {"happenings": [{"name": "Legacy"}]}}})
    ledger = tmp_path / "state" / "ledger.json"
    ledger.parent.mkdir()
    ledger.write_text(json.dumps({"continuity_format": "stage2-v1", "continuity": {"world": {"episodes": episodes}}}),
                      encoding="utf-8")
    assert vd.recent_starting_places(tmp_path, 3) == ["First", "Second"]
    assert vd.recent_starting_places(tmp_path, 2) == ["First"]
    assert vd.recent_starting_places(tmp_path, 1) == []
    assert vd.recent_starting_places(tmp_path, 0) == []
    assert vd.recent_starting_places(tmp_path / "absent", 2) == []


def test_missed_rolled_places_are_informational():
    checks = vd.check(READING, good_output(), {"done_reason": "stop"}, 32768, set(),
                      rolled_places=["Porch", "Shore"])
    assert checks["rolled_places"] == {"rolled": ["Porch", "Shore"], "matched": ["Shore"], "missed": ["Porch"]}
    assert checks["problems"] == []


def test_cli_dry_run_logs_sky_and_starting_places(tmp_path, monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("Called a model during dry run")
    monkeypatch.setattr(vd.vc, "call_ollama", forbidden)
    monkeypatch.setattr(vd, "OUTPUT", tmp_path / "output")
    monkeypatch.setattr(vd, "DIAGNOSTICS", tmp_path / "diagnostics")
    assert vd.main(["--quiet", "--seed", "7", "--rolled-places", "1", "--dry-run"], story_dir=tmp_path) == 0
    diagnostics = vd.DIAGNOSTICS / "quiet_dry-run"
    run = json.loads((diagnostics / "run.json").read_text(encoding="utf-8"))
    dice = json.loads((diagnostics / "dice-rolls.json").read_text(encoding="utf-8"))
    assert run["dice_seed"] == dice["seed"] == 7
    assert run["dice_rolls"] == dice["rolls"]
    kinds = [roll["kind"] for roll in dice["rolls"]]
    assert kinds[kinds.index("starting_place"):] == ["starting_place", *["temper", "motion", "theme"] * 2, "currents_order"]
    assert run["rolled_places"] == [next(r["outcome"] for r in dice["rolls"] if r["kind"] == "starting_place")]
    assert [item["place"] for item in run["cues"]["fresh"]] == [run["rolled_places"][0], None]
    model_input = (diagnostics / "run.json").read_text(encoding="utf-8")
    assert vd.vctx.load_block_text()["diviner_rolls"]["heading"] in model_input


def test_kind_is_checked_for_leaks_like_the_other_text_fields():
    terms = vd.reading_terms(PACKET, SEED_LINE, 'Alex')
    out = good_output()
    out['happenings'] = [dict(out['happenings'][0], name='k', kind='Obsidian-ish')] + out['happenings'][1:]
    checks = vd.check(READING, out, {'prompt_eval_count': 1, 'done_reason': 'stop'}, 32768, terms)
    assert checks['possible_leaks'] == [{'in': 'happening: k', 'terms': ['Obsidian']}]


def _kinds_story(tmp_path, episodes):
    import json
    story = tmp_path / 'story'
    (story / 'state').mkdir(parents=True)
    ledger = {'continuity_format': 'stage2-v1', 'active_deep_signal': 'A deep pulse.',
              'world_state': {'world_entries': [], 'open_mysteries': [], 'emerging_themes': []},
              'continuity': {'world': {'episodes': episodes}, 'residents': {}}}
    (story / 'state' / 'ledger.json').write_text(json.dumps(ledger), encoding='utf-8')
    return story


def _record(n, kinds):
    happenings = [{'name': f'H{n}{i}', **({} if kind is None else {'kind': kind})} for i, kind in enumerate(kinds)]
    return {'id': f'episode-{n:03d}', 'episode': n, 'text': f'Digest {n}.', 'perspective_mode': 'multinatural',
            'details': {'divination': {'happenings': happenings}}}


def test_recent_kinds_are_listed_for_the_configured_window(tmp_path, monkeypatch):
    labels = vd.vctx.load_block_text()['diviner_story']
    # Episode 2 was saved before D1a: no `kind` on its happenings, and a legacy record with no details at all.
    episodes = [_record(1, ['eerie']), _record(2, [None, None]), _record(3, ['tender', 'quietly funny']),
                {'id': 'episode-004', 'episode': 4, 'text': 'Digest 4.', 'perspective_mode': 'multinatural'},
                _record(5, ['small and homely', 'already living', 'eerie'])]
    episodes[-1]['details']['divination']['happenings'][1]['carried_from'] = 4
    story = _kinds_story(tmp_path, episodes)

    def prompt(n):
        monkeypatch.setattr(vd.config, 'continuity_settings', lambda: {'recent_episodes': 1, 'recent_kinds_episodes': n})
        return vd.assemble_diviner_system(story_dir=story, handle='the Human', perspective_mode='multinatural').verbatim

    three = prompt(3)
    expected = (labels['recent_kinds'] + '\n\n' + labels['recent_kinds_intro'] + '\n'
                + '- Episode 3: tender; quietly funny\n- Episode 5: small and homely; eerie')
    assert expected in three
    assert '- Episode 1:' not in three and '- Episode 2:' not in three and '- Episode 4:' not in three
    assert 'A deep pulse.' not in three and labels['recent'] not in three
    assert '- Episode 1: eerie' in prompt(5)
    assert '- Episode 3:' not in prompt(1) and '- Episode 5: small and homely; eerie' in prompt(1)


def test_no_kinds_section_when_the_window_holds_only_older_episodes(tmp_path, monkeypatch):
    labels = vd.vctx.load_block_text()['diviner_story']
    story = _kinds_story(tmp_path, [_record(1, [None]), {'id': 'episode-002', 'episode': 2, 'text': 'Digest 2.'}])
    monkeypatch.setattr(vd.config, 'perspective_mode', lambda: 'multinatural')
    text = vd.assemble_diviner_system(story_dir=story, handle='the Human', perspective_mode='multinatural').verbatim
    assert labels['recent_kinds'] not in text and labels['recent_kinds_intro'] not in text
    assert 'Digest 2.' not in text


def test_recent_kinds_episodes_default_and_validation(monkeypatch):
    import pytest
    monkeypatch.setattr(vd.config, '_merged_section', lambda section: {})
    assert vd.config.continuity_settings()['recent_kinds_episodes'] == 3
    for bad in (0, -1, True, '3'):
        monkeypatch.setattr(vd.config, '_merged_section', lambda section, bad=bad: {'recent_kinds_episodes': bad})
        with pytest.raises(ValueError, match='recent_kinds_episodes'):
            vd.config.continuity_settings()

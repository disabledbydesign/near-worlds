import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import venus_measures as m


def test_lines():
    fields = {'x': ['A bird can fly.', 'When rain falls, you wait.', 'Whenever it rains, you sing.', 'If it snows, you sleep.', 'A bird flies.']}
    assert len(m.can_lines(fields)['x']) == 1
    assert len(m.conditional_lines(fields)['x']) == 3


def test_tense_and_stale():
    entries = [{'id': 'a', 'text': 'The light shines.', 'experiences': [{'episode_id': 'episode-001'}]}, {'id': 'b', 'text': 'The light faded.', 'experiences': [{'episode_id': 'episode-004'}]}, {'id': 'c', 'text': 'The light has faded.', 'active': False}]
    tense = m.present_states(entries)
    assert 'a' in tense['present'] and 'b' in tense['past']
    assert [x['id'] for x in m.stale_entries(entries, 4)] == ['a']


def test_sheet_changes_and_citations():
    changes = m.sheet_changes({'world_knowledge': ['old', 'gone']}, {'world_knowledge': ['new']})
    assert changes['world_knowledge']['revised'] == [{'before': 'old', 'after': 'new'}]
    assert changes['world_knowledge']['removed'] == ['gone']
    added = m.sheet_changes({'emergent_traits': []}, {'emergent_traits': ['line']})
    growth = [{'field': 'emergent_traits', 'episode_id': 'episode-002', 'change': {'text': 'line', 'experiences': [{'episode_id': 'episode-001'}]}}]
    assert len(m.single_episode_additions(added, growth, 2)) == 1
    growth[0]['change']['experiences'].append({'episode_id': 'episode-002'})
    assert not m.single_episode_additions(added, growth, 2)


def test_world_and_notes():
    ledger = {'world_state': {'world_entries': [{'active': True}, {'active': False}], 'open_mysteries': [{'text': 'Whether rain or snow?'}, {'text': 'Why rain?'}]}, 'continuity': {'residents': {'a': {'developing_notes': [{'status': 'quiet', 'experiences': [{'episode_id': 'episode-001'}, {'episode_id': 'episode-002'}]}]}}}}
    assert m.world_counts(ledger)['world_entries'] == {'active': 1, 'inactive': 1}
    assert m.either_or(ledger['world_state']['open_mysteries']) == ['Whether rain or snow?']
    assert m.resident_notes(ledger)['total'] == {'started': 1, 'quieted': 1, 'extended': 1}


def test_holding_leak_and_repeats():
    view = {'resident': 'a', 'happening_id': 'h', 'experience': ' Bright  light ', 'what_remains_open': 'one two three four five six'}
    ep = {'rounds': [{'round': 1, 'judgments': {'holding_checks': [{}, {}]}, 'roll_lines': ['holding (a): -> **held**', 'holding (b): -> **reaction**'], 'resident_happening_views': [view]}, {'round': 2, 'resident_happening_views': [{**view, 'experience': 'bright light'}]}]}
    assert (m.holding_checks(ep)['checks'], m.holding_checks(ep)['failed']) == (2, 1)
    leak = m.question_leakage(ep, {'happenings': [{'name': 'h', 'what_it_leaves_open': 'zero one two three four five six seven'}]})
    assert leak[0]['words'] == 6 and leak[0]['hit']
    assert len(m.repeated_views(ep)) == 1


def test_voice():
    assert m.voice_images(['It fluttered like a moth.'])['moth'] == 1
    phrases = m.recurring_phrases({'1': ['A silver moth flew.'], '2': ['The silver moth returned.']})
    assert any(x['phrase'] == 'silver moth' for x in phrases)
    vocab = m.vocabulary(['The moth flew. The moth flew. The moth flew. The moth flew. The moth flew.'])
    assert vocab and vocab[0]['count'] == 5


def test_report_fixture(tmp_path):
    root = tmp_path
    def put(path, data):
        path = root / path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data), encoding='utf8')
    put('world/story/state/ledger.json', {'last_episode': 1, 'world_state': {'world_entries': [], 'open_mysteries': [], 'emerging_themes': []}, 'continuity': {'residents': {}}})
    put('world/story/archive/episode-001/before/manifest.json', {'files': []})
    put('runs/episode-001-test/episode/episode.json', {'episode': 1, 'residents': {}, 'rounds': []})
    put('runs/episode-001-test/diviner/divination.json', {'happenings': []})
    report = m.build_report(root)
    assert m.headlines(report)['holding checks'] == 0
    assert '## Voice' in m.markdown(report)


def test_leak_triage_reports_every_note_once_with_provenance(tmp_path, monkeypatch, capsys):
    def put(path, data):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data), encoding="utf-8")

    run = tmp_path / "replay"
    legacy = tmp_path / "legacy"
    put(run / "world/story/state/ledger.json", {"last_episode": 2})
    put(legacy / "world/story/state/ledger.json", {"last_episode": 0})

    weather = "Passing rain left no mark."
    passing = "The echo faded before dawn."
    resident = "The cat glanced at **glass**.\nA  second line with two spaces."
    episode_one = {
        "episode": 1,
        "set_aside": {
            "world_record": [{"bucket": "sky_or_weather", "note": weather}],
            "world_growth": [{"bucket": "passing_detail", "note": passing}],
            "resident_growth": {},
        },
    }
    put(run / "world/story/archive/episode-001/before/manifest.json", {"files": []})
    put(run / "world/story/archive/episode-001/chronicler-summary.json", episode_one)
    put(run / "runs/episode-001-test/episode/chronicler-summary.json", episode_one)
    put(run / "runs/episode-002-test/episode/chronicler-summary.json", {
        "episode": 2,
        "set_aside": {"world_record": [], "world_growth": [],
                      "resident_growth": {"cat": [{"bucket": "other", "note": resident}]}},
    })

    report = m.build_report(run)
    assert report["set_aside"] == {
        "world_record": {"sky_or_weather": [{"episode": 1, "note": weather}]},
        "world_growth": {"passing_detail": [{"episode": 1, "note": passing}]},
        "resident_growth": {"other": [{"episode": 2, "resident": "cat", "note": resident}]},
    }
    assert m.build_report(legacy)["set_aside"] == {}

    monkeypatch.setattr(sys, "argv", ["venus_measures.py", "compare", str(legacy), str(run)])
    m.main()
    comparison = capsys.readouterr().out
    for output in (m.markdown(report), comparison):
        assert "## Set-aside / Leak Triage" in output
        assert output.count(f"> {weather}") == 1
        assert output.count(f"> {passing}") == 1
        assert "\n".join(f"> {line}" for line in resident.splitlines()) in output


def test_either_or_catches_paired_explanations():
    texts = [
        "Objects wash up on the Dock, suggesting a deliberate placement or a fragmented assembly.",
        "It is unclear if this is a permanent shift in the lake or a passing veil.",
        "The glass sharpened; whether this is weather or watching remains unseen.",
        "A pale light pulses under the planks after the lantern dims.",
        "Reeds bend toward the house or the water at dusk.",
    ]
    found = m.either_or([{"text": x} for x in texts])
    assert found == texts[:3]



def test_report_and_compare_load_legacy_entry_check_files_and_new_archive_summaries(tmp_path, monkeypatch, capsys):
    def put(root, path, data):
        path = root / path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data), encoding="utf-8")

    old, new = tmp_path / "old", tmp_path / "new"
    for root in (old, new):
        put(root, "world/story/state/ledger.json", {"last_episode": 1})
    old_report = {"status": "checked", "threshold": 0.92, "comparisons": []}
    new_report = {"status": "checked", "threshold": 0.88, "comparisons": [{"outcome": "retry_required", "cosine": 0.897}]}
    put(old, "runs/episode-001-test/episode/chronicler/chronicler-record-world-entry-checks.json",
        {"confirmed": [{"status": "shown"}], "counts": {"shown": 1}, "near_duplicates": old_report})
    put(old, "runs/episode-002-test/episode/chronicler/chronicler-record-world-entry-checks.json",
        {"confirmed": [], "counts": {"shown": 0}})
    legacy_record = {"world_entries": {"append": [], "revise": [], "fade": [],
                                       "attach_experience": [{"index": 1, "experiences": [
                                           {"episode_id": "episode-001", "experience": "The glow persisted."}
                                       ]}]}}
    put(old, "runs/episode-001-test/episode/chronicler-summary.json", {"world_record_reply": legacy_record})
    put(old, "runs/episode-001-test/episode/chronicler/chronicler-record-world-reply.json", legacy_record)
    put(new, "world/story/archive/episode-001/before/manifest.json", {"files": []})
    put(new, "world/story/archive/episode-001/chronicler-summary.json",
        {"world_entry_checks": {"near_duplicates": new_report}})

    assert m.build_report(old)["world"]["near_duplicates"] == {"1": old_report}
    assert m.build_report(new)["world"]["near_duplicates"] == {"1": new_report}
    monkeypatch.setattr(sys, "argv", ["venus_measures.py", "compare", str(old), str(new)])
    m.main()
    assert "| Logged near-duplicate comparisons | 0 | 1 |" in capsys.readouterr().out

import http.client
import datetime as dt
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import venus_pilot as pilot
import venus_diviner as diviner


@pytest.fixture
def setup_pilot(tmp_path, monkeypatch):
    repo = tmp_path / 'machinery'
    repo.mkdir()
    real = tmp_path / 'world'
    for name in ('worldbuilding', 'story'):
        (real / name).mkdir(parents=True)
        (real / name / 'marker').write_text(name)
    monkeypatch.setattr(pilot.config, 'REPO', repo)
    monkeypatch.setattr(pilot, 'PILOTS', repo / 'private' / 'pilot')
    monkeypatch.setattr(pilot.config, 'story_paths', lambda: {'worldbuilding': real / 'worldbuilding', 'story': real / 'story'})
    pilot.new('test')
    return real, repo / 'private' / 'pilot' / 'test'


def test_new_copies_and_refuses_existing(setup_pilot):
    real, root = setup_pilot
    (root / 'world' / 'story' / 'marker').write_text('changed')
    assert (real / 'story' / 'marker').read_text() == 'story'
    with pytest.raises(FileExistsError):
        pilot.new('test')
    with pytest.raises(ValueError):
        pilot._pilot('../world')


def stub_steps(monkeypatch, root, mode='applied'):
    monkeypatch.setattr(pilot.vctx, 'require_ready_prompts', lambda: None)
    called = []
    monkeypatch.setattr(pilot.chronicler, 'next_episode_number', lambda story: 1)
    monkeypatch.setattr(pilot, 'collect_day', lambda day, out, strict=True: {'items': []})
    def current(record, day, out, dry):
        called.append('currents')
        pilot._write(out / 'input.json', {})
        return {}
    monkeypatch.setattr(pilot, 'run_currents', current)
    def divine(reading, packet, out, wb, story, dry, *, perspective_mode):
        assert wb.is_relative_to(root) and story.is_relative_to(root)
        called.append('diviner')
        return {}
    monkeypatch.setattr(pilot, 'run_diviner', divine)
    monkeypatch.setattr(pilot.narrator, '_default_ollama_caller', lambda *a: None)
    monkeypatch.setattr(pilot.chronicler, '_default_ollama_caller', lambda *a: None)
    def narr(**kwargs):
        assert kwargs['worldbuilding'].is_relative_to(root)
        assert kwargs['story_dir'].is_relative_to(root)
        called.append('narrator')
        return {'episode': 1}
    def chron(**kwargs):
        assert kwargs['apply'] and kwargs['story_dir'].is_relative_to(root)
        called.append('chronicler')
        return {'mode': mode, 'validation': {'passed': mode == 'applied'}}
    monkeypatch.setattr(pilot.narrator, 'run_episode', narr)
    monkeypatch.setattr(pilot.chronicler, 'run_chronicler', chron)
    return called


def test_run_isolated_and_day_cannot_repeat(setup_pilot, monkeypatch):
    real, root = setup_pilot
    calls = stub_steps(monkeypatch, root)
    pilot.run('test', '2026-01-01')
    assert calls == ['currents', 'diviner', 'narrator', 'chronicler']
    assert json.loads((root / 'pilot.json').read_text()) == {'days': ['2026-01-01'], 'episodes': [1]}
    assert (real / 'story' / 'marker').read_text() == 'story'
    with pytest.raises(ValueError, match='already used'):
        pilot.run('test', '2026-01-01')


def test_hold_and_failure_stop(setup_pilot, monkeypatch):
    _, root = setup_pilot
    calls = stub_steps(monkeypatch, root, 'rehearsal')
    with pytest.raises(RuntimeError, match='held'):
        pilot.run('test', '2026-01-01')
    assert calls[-1] == 'chronicler'
    assert json.loads((root / 'pilot.json').read_text())['episodes'] == []
    monkeypatch.setattr(pilot, 'run_diviner', lambda *args, **kwargs: (_ for _ in ()).throw(ValueError('invalid JSON')))
    calls.clear()
    with pytest.raises(ValueError, match='invalid JSON'):
        pilot.run('test', '2026-01-02')
    assert calls == ['currents']
    data = json.loads((root / 'pilot.json').read_text())
    assert data['days'] == ['2026-01-01']
    assert data['failed_attempts'][0]['day'] == '2026-01-02'
    assert data['failed_attempts'][0]['error'] == 'invalid JSON'
    assert (root / data['failed_attempts'][0]['folder']).name.startswith('failed-')
    with pytest.raises(ValueError, match='already used'):
        pilot.run('test', '2026-01-01')
    stub_steps(monkeypatch, root)
    pilot.run('test', '2026-01-02')
    assert json.loads((root / 'pilot.json').read_text())['days'] == ['2026-01-01', '2026-01-02']


def test_diviner_forwards_paths(monkeypatch, tmp_path):
    received = {}
    class Prompt:
        verbatim = 'example'
    def assemble(name, **kwargs):
        received.update(kwargs)
        return Prompt()
    monkeypatch.setattr(diviner.vctx, 'assemble_context', assemble)
    monkeypatch.setattr(diviner.va, 'load_settings', lambda: {'handle': 'the Human'})
    diviner.build_messages({}, worldbuilding=tmp_path / 'wb', story_dir=tmp_path / 'story')
    assert received['worldbuilding'] == tmp_path / 'wb'
    assert received['story_dir'] == tmp_path / 'story'


def test_dry_run_assembles_without_models_or_consuming_day(tmp_path, monkeypatch):
    import shutil
    source = pilot.config.story_paths()['worldbuilding']
    repo = tmp_path / 'machinery'
    repo.mkdir()
    real = tmp_path / 'world'
    shutil.copytree(source, real / 'worldbuilding')
    (real / 'story').mkdir()
    monkeypatch.setattr(pilot.config, 'REPO', repo)
    monkeypatch.setattr(pilot, 'PILOTS', repo / 'private' / 'pilot')
    monkeypatch.setattr(pilot.config, 'story_paths', lambda: {'worldbuilding': real / 'worldbuilding', 'story': real / 'story'})
    monkeypatch.setattr(pilot, 'collect_day', lambda day, out, strict=True: {'items': [], 'standing_context': {}})
    monkeypatch.setattr(pilot.currents, 'call_ollama', lambda *a, **kw: pytest.fail('model called'))
    pilot.new('preview')
    pilot.run('preview', '2026-01-01', dry_run=True)
    root = repo / 'private' / 'pilot' / 'preview'
    assert json.loads((root / 'pilot.json').read_text())['days'] == []
    run = next((root / 'runs').iterdir())
    assert (run / 'currents' / pilot.currents.INPUT_FILE).exists()
    assert (run / 'diviner' / 'model-input.txt').exists()
    assert (run / 'episode' / 'narrator-system-verbatim.txt').exists()
    assert (run / 'episode' / 'chronicler' / 'chronicler-record-world-prompt.txt').exists()
    assert (run / 'episode' / 'chronicler' / 'chronicler-growth-world-prompt.txt').exists()


def test_diviner_reads_copied_seed_places_and_story(tmp_path, monkeypatch):
    import shutil
    source = pilot.config.story_paths()['worldbuilding']
    wb = tmp_path / 'copy' / 'worldbuilding'
    shutil.copytree(source, wb)
    seed = wb / 'seed.md'
    text = seed.read_text(encoding='utf-8')
    seed.write_text(text.replace('## 1.', '## 1.', 1).replace('\n', '\nPILOT_SEED_MARKER\n', 1), encoding='utf-8')
    story = tmp_path / 'copy' / 'story'
    (story / 'state').mkdir(parents=True)
    (story / 'state' / 'ledger.json').write_text(json.dumps({'continuity_format': 'stage2-v1', 'world_state': {'world_entries': [{'text': 'PILOT_STORY_MARKER', 'where': []}]}, 'continuity': {'world': {'episodes': [{'text': 'A ripple.'}]}}}), encoding='utf-8')
    seen = []
    original = diviner.vctx.load_places
    def places(path):
        seen.append(path)
        return original(path)
    monkeypatch.setattr(diviner.vctx, 'load_places', places)
    result = diviner.assemble_diviner_system(worldbuilding=wb, story_dir=story, handle='the Human')
    assert 'PILOT_SEED_MARKER' in result.verbatim
    assert 'PILOT_STORY_MARKER' in result.verbatim
    assert seen == [wb]


def test_report_handles_unreadable_diagnostics(setup_pilot, tmp_path, capsys):
    _, root = setup_pilot
    path = tmp_path / 'diagnostics' / 'continuity' / 'test' / 'episode-001-diviner.json'
    path.parent.mkdir(parents=True)
    path.write_text('{broken')
    pilot.report('test', diagnostics_root=tmp_path / 'diagnostics')
    assert 'unreadable' in capsys.readouterr().out


def test_chronicler_exception_after_a_completed_episode_is_a_hold(setup_pilot, monkeypatch):
    _, root = setup_pilot
    stub_steps(monkeypatch, root)
    monkeypatch.setattr(pilot.chronicler, 'run_chronicler',
                        lambda **kwargs: (_ for _ in ()).throw(RuntimeError('draft failed validation')))
    with pytest.raises(RuntimeError, match='draft failed validation'):
        pilot.run('test', '2026-01-01')
    data = json.loads((root / 'pilot.json').read_text())
    assert data['days'] == ['2026-01-01'] and data['episodes'] == []
    assert data['held'][0]['episode'] == 1 and 'failed_attempts' not in data
    assert (root / data['held'][0]['folder']).is_dir() and not (root / data['held'][0]['folder']).name.startswith('failed-')
    with pytest.raises(ValueError, match='already used'):
        pilot.run('test', '2026-01-01')


def test_migration_reminder_prints_until_canonical_world_is_migrated(tmp_path, monkeypatch, capsys):
    import shutil
    import migrate_resident_maps as migrate
    source = pilot.config.story_paths()['worldbuilding']
    repo = tmp_path / 'machinery'
    repo.mkdir()
    real = tmp_path / 'world'
    shutil.copytree(source, real / 'worldbuilding')
    (real / 'story').mkdir()
    monkeypatch.setattr(pilot.config, 'REPO', repo)
    monkeypatch.setattr(pilot, 'PILOTS', repo / 'private' / 'pilot')
    monkeypatch.setattr(pilot.config, 'story_paths', lambda: {'worldbuilding': real / 'worldbuilding', 'story': real / 'story'})
    pilot.new('remind')
    capsys.readouterr()

    pilot.status('remind')
    out_status = capsys.readouterr().out
    assert 'canonical world/ still uses legacy string resident maps' in out_status
    assert 'migrate_resident_maps.py' in out_status

    pilot.report('remind', diagnostics_root=tmp_path / 'diagnostics')
    assert 'canonical world/ still uses legacy string resident maps' in capsys.readouterr().out

    # Once canonical world/ is migrated, the reminder disappears.
    preview_dir = tmp_path / 'migration-preview'
    migrate.preview(real / 'worldbuilding', preview_dir)
    migrate.apply(real / 'worldbuilding', preview_dir)
    pilot.status('remind')
    assert 'legacy string resident maps' not in capsys.readouterr().out



def test_live_pilot_is_blocked_before_opening_the_pilot(tmp_path, monkeypatch):
    (tmp_path / "block-text.toml").write_text("PENDING-GEMINI", encoding="utf-8")
    monkeypatch.setattr(pilot.vctx, "PROMPTS", tmp_path)
    monkeypatch.setattr(pilot, "_pilot", lambda name: pytest.fail("pilot opened before prompt guard"))
    with pytest.raises(RuntimeError, match="PENDING-GEMINI.*block-text.toml"):
        pilot.run("saved", "2026-01-01")


def test_what_was_taken_up_is_counted_in_the_run_and_status(setup_pilot, monkeypatch, capsys):
    _, root = setup_pilot
    stub_steps(monkeypatch, root)
    taken = {'resident': 'cat', 'round': 1, 'place': 'somewhere_else', 'open_mystery': 'A step too many.'}
    monkeypatch.setattr(pilot.narrator, 'run_episode', lambda **kwargs: {'episode': 1, 'taken_up': [taken]})
    pilot.run('test', '2026-01-01')
    line = '1 (cat, round 1: somewhere_else, left a mystery open)'
    assert f'Taken up by the Narrator: {line}' in capsys.readouterr().out
    pilot.status('test')
    assert f'Taken up by the Narrator in episode 1: {line}' in capsys.readouterr().out


def _cut_off_night(monkeypatch, root, error):
    """A night that changes the world, then stops with `error` in the chronicler."""
    stub_steps(monkeypatch, root)
    def collect(day, out, strict=True):
        pilot._write(out / 'record.json', {'items': ['first reading']})
        return {'items': ['first reading']}
    monkeypatch.setattr(pilot, 'collect_day', collect)
    def chron(**kwargs):
        (root / 'world' / 'story' / 'marker').write_text('half changed')
        raise error
    monkeypatch.setattr(pilot.chronicler, 'run_chronicler', chron)
    with pytest.raises(type(error)):
        pilot.run('test', '2026-01-01')


@pytest.mark.parametrize('error', [KeyboardInterrupt(), pilot.currents.urllib.error.URLError('refused'), TimeoutError('timed out'),
                                   http.client.IncompleteRead(b'{')])
def test_a_cut_off_night_is_continued_by_the_same_command(setup_pilot, monkeypatch, error):
    _, root = setup_pilot
    _cut_off_night(monkeypatch, root, error)
    data = json.loads((root / 'pilot.json').read_text())
    assert data['running']['day'] == '2026-01-01' and 'held' not in data and 'failed_attempts' not in data
    with pytest.raises(ValueError, match='was cut off'):
        pilot.run('test', '2026-01-02')

    calls = stub_steps(monkeypatch, root)
    monkeypatch.setattr(pilot, 'collect_day', lambda *a, **k: pytest.fail('the day was already collected'))
    seen = []
    current = pilot.run_currents
    def currents(record, *args):
        seen.append((record, (root / 'world' / 'story' / 'marker').read_text()))
        return current(record, *args)
    monkeypatch.setattr(pilot, 'run_currents', currents)
    pilot.run('test', '2026-01-01')
    assert seen == [({'items': ['first reading']}, 'story')]  # the same day, and the world as the night found it
    assert calls == ['currents', 'diviner', 'narrator', 'chronicler']
    assert json.loads((root / 'pilot.json').read_text()) == {'days': ['2026-01-01'], 'episodes': [1]}
    assert not (root / 'running').exists()
    aside = root / 'runs' / 'cut-off-episode-001-2026-01-01'
    assert (aside / 'world-when-cut-off' / 'story' / 'marker').read_text() == 'half changed'
    with pytest.raises(ValueError, match='already used'):
        pilot.run('test', '2026-01-01')


def test_a_lost_connection_reported_as_another_error_is_still_a_cut_off():
    wrapped = RuntimeError('Ollama connection failed')
    wrapped.__cause__ = pilot.currents.urllib.error.URLError('refused')
    assert pilot._was_cut_off(wrapped) and not pilot._was_cut_off(RuntimeError('draft failed validation'))


def test_a_night_cut_off_twice_still_starts_from_the_world_it_found(setup_pilot, monkeypatch):
    _, root = setup_pilot
    _cut_off_night(monkeypatch, root, KeyboardInterrupt())
    _cut_off_night(monkeypatch, root, KeyboardInterrupt())
    stub_steps(monkeypatch, root)
    pilot.run('test', '2026-01-01')
    assert (root / 'world' / 'story' / 'marker').read_text() == 'story'


def test_only_one_night_runs_at_a_time(setup_pilot, monkeypatch):
    _, root = setup_pilot
    stub_steps(monkeypatch, root)
    with pilot._only_one(root), pytest.raises(ValueError, match='already running'):
        pilot.run('test', '2026-01-01')
    pilot.run('test', '2026-01-01')


def test_each_night_ends_with_what_to_look_for_in_it(setup_pilot, monkeypatch, capsys, tmp_path):
    page = tmp_path / 'watch.md'
    page.write_text('## Before night 1\n- [ ] NOT_THIS\n## Night 1\nA line.\n- [ ] **Arms:** LOOK\n- [x] SEEN\n## Before night 2\n- [ ] MERGE\n## Night 2\n- [ ] STORY\n## Nights 4 and 5\n- [ ] SAME\n', encoding='utf-8')
    assert pilot.look_for(1, page) == ['Arms: LOOK', 'Before night 2: MERGE'] and pilot.look_for(2, page) == ['STORY'] and pilot.look_for(4, page) == pilot.look_for(5, page) == ['SAME']
    assert pilot.look_for(3, page) == [] == pilot.look_for(1, tmp_path / 'none.md')
    assert all(pilot.look_for(n) for n in (1, 2, 3, 4, 5))   # the real page has something for every night of the pilot
    _, root = setup_pilot
    stub_steps(monkeypatch, root)
    monkeypatch.setattr(pilot, 'WATCH_LIST', page)
    pilot.run('test', '2026-01-01')
    assert '  - Arms: LOOK\n' in capsys.readouterr().out
    left = list(root.rglob(pilot.LOOK_FOR))
    assert len(left) == 1 and '- [ ] Arms: LOOK\n' in left[0].read_text(encoding='utf-8') and 'STORY' not in left[0].read_text(encoding='utf-8')
    pilot.status('test')
    said = capsys.readouterr().out
    assert '  - Arms: LOOK\n' in said and 'STORY' not in said and 'NOT_THIS' not in said


def test_a_rerun_gets_the_nights_two_rolls_back(monkeypatch, tmp_path):
    kept, seen = {}, []
    monkeypatch.setattr(pilot.currents, 'keep', lambda label, make: kept.setdefault(label, make()))
    monkeypatch.setattr(pilot.currents, 'build_packet', lambda record, day: {'items': [1]})
    monkeypatch.setattr(pilot.currents, 'shape_messages', lambda packet: [])
    monkeypatch.setattr(pilot.currents, 'run_steps', lambda packet, **kw: (seen.append(('currents', kw['seed'])), {'handoff': {}})[1])
    monkeypatch.setattr(pilot.diviner, 'seed_text', lambda path: '')
    monkeypatch.setattr(pilot.vctx, 'load_places', lambda wb: {})
    monkeypatch.setattr(pilot.chronicler, 'load_ledger', lambda story: {})
    def night(*args, seed, **kwargs):
        seen.append(('dice', seed))
        raise KeyboardInterrupt
    monkeypatch.setattr(pilot.diviner, 'prepare_night', night)
    for _ in range(2):
        pilot.run_currents({'items': []}, dt.date(2026, 1, 1), tmp_path / 'a' / 'currents', False)
        with pytest.raises(KeyboardInterrupt):
            pilot.run_diviner({}, {}, tmp_path / 'd', tmp_path, tmp_path, False, match_threads=False)
    assert seen[:2] == seen[2:] and None not in [value for _, value in seen]

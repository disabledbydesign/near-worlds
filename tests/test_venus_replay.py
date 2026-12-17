import json
import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import venus_replay as replay  # noqa: E402


def write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding='utf-8')


def ledger(n):
    return json.dumps({'continuity_format': 'stage2-v1', 'last_episode': n})


@pytest.fixture
def pilot(tmp_path):
    root = tmp_path / 'pilot'
    story = root / 'world' / 'story'
    wb = root / 'world' / 'worldbuilding'
    write(root / 'pilot.json', json.dumps({'episodes': [1, 2], 'days': ['a', 'b']}))
    write(story / 'state' / 'ledger.json', ledger(2))
    write(wb / 'seed.md', 'after two')
    write(story / 'new-one.txt', 'created one')
    write(story / 'new-two.txt', 'created two')
    for n in (1, 2):
        before = story / 'archive' / f'episode-{n:03d}' / 'before'
        files = [{'root': 'story', 'rel_path': 'state/ledger.json', 'existed_before': True},
                 {'root': 'worldbuilding', 'rel_path': 'seed.md', 'existed_before': True},
                 {'root': 'story', 'rel_path': f'new-{["one", "two"][n-1]}.txt', 'existed_before': False}]
        write(before / 'manifest.json', json.dumps({'episode': n, 'created_memory_file': True, 'files': files}))
        write(before / 'story' / 'state' / 'ledger.json', ledger(n-1))
        write(before / 'worldbuilding' / 'seed.md', ['before one', 'after one'][n-1])
        write(story / 'memories' / f'episode-{n:03d}.jsonl', 'memory')
        run = root / 'runs' / f'episode-{n:03d}-day'
        write(run / 'diviner' / 'divination.json', json.dumps({'number': n}))
        write(run / 'episode' / 'episode.json', json.dumps({'episode': n}))
        write(run / 'episode' / 'chronicler' / 'old.txt', 'old')
        write(run / 'episode' / 'chronicler-summary.json', '{}')
    return root


def tree(root):
    return {str(p.relative_to(root)): p.read_bytes() for p in root.rglob('*') if p.is_file()}


def test_rebuild_undoes_two_episodes_without_touching_source(pilot, tmp_path):
    original = tree(pilot)
    dest = tmp_path / 'out'
    replay.rebuild_world(pilot, dest, 1)
    assert (dest / 'worldbuilding' / 'seed.md').read_text() == 'before one'
    assert json.loads((dest / 'story/state/ledger.json').read_text())['last_episode'] == 0
    assert not (dest / 'story/new-one.txt').exists()
    assert not (dest / 'story/new-two.txt').exists()
    for n in (1, 2):
        assert not (dest / f'story/memories/episode-{n:03d}.jsonl').exists()
        assert not (dest / f'story/archive/episode-{n:03d}').exists()
    assert tree(pilot) == original


def test_rebuild_missing_manifest_and_snapshot(pilot, tmp_path):
    manifest = pilot / 'world/story/archive/episode-002/before/manifest.json'
    content = manifest.read_bytes()
    manifest.unlink()
    with pytest.raises(FileNotFoundError, match='manifest.*episode 2'):
        replay.rebuild_world(pilot, tmp_path / 'out1', 1)
    manifest.write_bytes(content)
    (manifest.parent / 'worldbuilding/seed.md').unlink()
    with pytest.raises(FileNotFoundError, match='snapshot file.*episode 2'):
        replay.rebuild_world(pilot, tmp_path / 'out2', 1)


def test_chronicle_chains_and_stops_on_hold(pilot, tmp_path, monkeypatch):
    out = tmp_path / 'replay'
    calls = []
    monkeypatch.setattr(replay.chronicler, 'check_mode_change', lambda *a, **k: None)
    def fake(**kw):
        calls.append(kw)
        assert kw['story_dir'] == out / 'world/story'
        assert kw['worldbuilding'] == out / 'world/worldbuilding'
        assert not (kw['ep_dir'] / 'chronicler').exists()
        assert not (kw['ep_dir'] / 'chronicler-summary.json').exists()
        assert kw['no_embed'] and kw['apply'] and not kw['dry_run']
        assert kw['caller'] == 'caller'
        return {'mode': 'applied' if len(calls) == 1 else 'held', 'validation': {'passed': len(calls) == 1}}
    monkeypatch.setattr(replay.chronicler, 'run_chronicler', fake)
    result = replay.chronicle(pilot, out, [1, 2], dry_run=False, caller_factory=lambda: 'caller')
    assert [c['divination']['number'] for c in calls] == [1, 2]
    assert [r['status'] for r in result['results']] == ['applied', 'held']
    assert json.loads((out / 'replay.json').read_text()) == result
    assert result['git']['commit']


def test_dry_run_never_constructs_caller(pilot, tmp_path, monkeypatch):
    monkeypatch.setattr(replay.chronicler, 'check_mode_change', lambda *a, **k: None)
    def fake(**kw):
        assert kw['caller'] is None and kw['dry_run'] and not kw['apply'] and kw['no_embed']
        return {'dry_run': True}
    monkeypatch.setattr(replay.chronicler, 'run_chronicler', fake)
    def forbidden():
        raise AssertionError('caller constructed during dry run')
    result = replay.chronicle(pilot, tmp_path / 'out', [1, 2], dry_run=True, caller_factory=forbidden)
    assert [r['status'] for r in result['results']] == ['dry_run']


@pytest.mark.parametrize('args', [ ['--pilot', '../../outside', '--name', 'safe'], ['--pilot', 'safe', '--name', '../../outside'] ])
def test_cli_rejects_outside_paths(tmp_path, monkeypatch, args):
    monkeypatch.setattr(replay.config, 'REPO', tmp_path)
    with pytest.raises(SystemExit) as exc:
        replay.main(['chronicle', *args])
    assert exc.value.code == 2


def test_message_round_trip():
    messages = [{'role': 'system', 'content': 'first\n\nsecond'}, {'role': 'user', 'content': 'hi\n'}]
    assert replay.parse_messages(replay.currents.model_input_text(messages)) == messages


def test_diff_groups_and_apply():
    diff = '''diff --git a/prompts/a b/prompts/a
--- a/prompts/a
+++ b/prompts/a
@@ -1,5 +1,6 @@
 anchor
-old one
-old two
+new one
+new two
 context
+inserted
 end
'''
    groups = replay.parse_diff(diff)
    assert len(groups) == 2 and groups[1]['anchor'] == 'context'
    messages, report = replay.apply_hunks([{'role': 'system', 'content': 'anchor\nold one\nold two\ncontext\nend'}], groups)
    assert messages[0]['content'] == 'anchor\nnew one\nnew two\ncontext\ninserted\nend'
    assert [x['status'] for x in report] == ['applied', 'applied']
    assert all(x['status'] == 'skipped' for x in replay.apply_hunks([{'role': 'user', 'content': 'unrelated'}], groups)[1])
    with pytest.raises(ValueError, match='Partial or duplicate'):
        replay.apply_hunks([{'role': 'user', 'content': 'old one'}], groups)
    with pytest.raises(ValueError, match='Partial or duplicate'):
        replay.apply_hunks([{'role': 'user', 'content': 'context\ncontext'}], [groups[1]])
    with pytest.raises(ValueError, match='Partial or duplicate'):
        replay.apply_hunks([{'role': 'user', 'content': 'old one\nold one\nold two'}], [groups[0]])
    with pytest.raises(ValueError, match='no preceding context'):
        replay.apply_hunks([{'role': 'user', 'content': 'x'}], [{'file': 'p', 'removed': [], 'added': ['a'], 'anchor': None}])


def test_swap_dry_run_and_no_applied(pilot, tmp_path, monkeypatch):
    run = pilot / 'runs/episode-001-day/episode/chronicler'
    write(run / 'chronicler-story-prompt-verbatim.txt', 'old\n')
    write(run / 'chronicler-story-reply.json', '{}')
    diff = 'diff --git a/prompts/p b/prompts/p\n--- a/prompts/p\n+++ b/prompts/p\n@@ -1 +1 @@\n-old\n+new\n'
    monkeypatch.setattr(replay.subprocess, 'check_output', lambda args, **kw: diff if 'diff' in args else 'revision')
    def forbidden(*args, **kwargs):
        raise AssertionError('caller constructed')
    monkeypatch.setattr(replay.narrator, '_default_ollama_caller', forbidden)
    out = tmp_path / 'swap'
    report = replay.swap(pilot, out, 1, 'story', dry_run=True)
    assert report[0]['status'] == 'applied'
    assert 'new' in (out / 'model-input.txt').read_text(encoding='utf-8')
    assert {p.name for p in out.iterdir()} == {'model-input.txt', 'original-input.txt', 'original-reply.json', 'settings.json', 'swap-report.json'}
    monkeypatch.setattr(replay.subprocess, 'check_output', lambda args, **kw: diff.replace('-old', '-missing') if 'diff' in args else 'revision')
    with pytest.raises(ValueError, match='No prompt hunks applied'):
        replay.swap(pilot, tmp_path / 'zero', 1, 'story', dry_run=True)


def test_narrate_wiring(pilot, tmp_path, monkeypatch):
    run = pilot / 'runs/episode-001-day'
    write(run / 'episode/episode.json', json.dumps({'dice_seed': 123}))
    write(run / 'currents/input.json', json.dumps({'late_night': True}))
    write(run / 'diviner/continuity-check-diviner.json', json.dumps({'check': True}))
    calls = []
    monkeypatch.setattr(replay.narrator, 'run_episode', lambda **kw: calls.append(kw))
    monkeypatch.setattr(replay.chronicler, 'run_chronicler', lambda **kw: pytest.fail('chronicler called'))
    monkeypatch.setattr(replay.narrator, '_default_ollama_caller', lambda *args: pytest.fail('caller constructed'))
    out = tmp_path / 'narrate'
    result = replay.narrate(pilot, out, 1, dry_run=True)
    assert result['status'] == 'dry_run'
    assert calls[0]['seed'] == 123 and calls[0]['tired'] is True
    assert calls[0]['worldbuilding'] == out / 'world/worldbuilding'
    assert calls[0]['story_dir'] == out / 'world/story'
    assert calls[0]['out_dir'] == out / 'runs/episode-001-day/episode'
    assert calls[0]['diviner_check'] == {'check': True}
    assert calls[0]['no_embed'] and calls[0]['dry_run'] and calls[0]['caller'] is None

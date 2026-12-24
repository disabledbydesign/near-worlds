import json
import re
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


@pytest.fixture
def openings_pilot(pilot, monkeypatch):
    wb = replay.config.story_paths()['worldbuilding']
    world = pilot / 'world'
    shutil.copytree(wb, world / 'worldbuilding', dirs_exist_ok=True)
    seed = (wb / 'seed.md').read_text(encoding='utf-8')
    for n in (1, 2):
        before = world / 'story/archive' / f'episode-{n:03d}' / 'before'
        write(before / 'worldbuilding/seed.md', seed)
        previous = json.loads(ledger(n - 1))
        if n == 2:
            previous['residents'] = {
                r: {'last_physical_place': 'The Study'} for r in replay.narrator.CORE_RESIDENTS
            }
            previous['residents']['octopus']['conditions'] = [
                {'name': 'absorbed', 'frame': 'Your arms keep to their slow work.', 'future_episodes': 1},
            ]
        write(before / 'story/state/ledger.json', json.dumps(previous))
        record = replay.narrator.vm.journal_record(n, 'octopus', {'entry': 'Saved journal.', 'what_lingers': ''},
                                                 place='The Study')
        write(world / 'story/memories' / f'episode-{n:03d}.jsonl', json.dumps(record) + '\n')
        run = pilot / 'runs' / f'episode-{n:03d}-day'
        order = ['inkblob', 'cat', 'octopus'] if n == 1 else ['octopus', 'inkblob', 'cat']
        write(run / 'episode/episode.json', json.dumps({
            'episode': n, 'dice_seed': 70 + n, 'opening_order': order, 'no_embed': n == 1,
            'residents': {
                rid: {'starting_mood': 'curious', 'opening_resolved_place': 'The Study',
                      'opening': {'my_opening': f'Old {rid}.', 'parting_gesture': 'Old wave.'},
                      'resident_episode_transcript': [
                          {'kind': 'opening', 'input': '**Before you chose:** No one else has left yet.\n\nNight.'},
                      ]} for rid in order
            },
        }))
        write(run / 'currents/input.json', json.dumps({'late_night': n == 2}))
        write(run / 'diviner/divination.json', json.dumps({
            'venus_message': f'Saved Venus {n}.', 'sky_and_weather': f'Saved weather {n}.', 'happenings': [],
        }))
    monkeypatch.setattr(replay, '_git_revision', lambda: {'commit': 'revision', 'dirty': True})
    return pilot


@pytest.fixture
def glimpse_pilot(openings_pilot):
    for path in (openings_pilot / 'world').rglob('seed.md'):
        seed = path.read_text(encoding='utf-8')
        seed = re.sub(
            r'^(\d+)\. \*\*([^\n]+):\*\* .+$',
            lambda m: f'{m[1]}. **{m[2]}:** Overview only, with no clauses after it.' if m[2] == 'The Grotto' else
            f'{m[1]}. **{m[2]}:** Overview {m[1]}; overview clause. clause {m[1]}A; clause {m[1]}B. clause {m[1]}C...',
            seed, flags=re.M,
        )
        write(path, seed)
    return openings_pilot


GLIMPSE_HEADING = replay.vctx.load_block_text()['evening']['places_glimpse_heading']


@pytest.mark.parametrize(('known', 'origin', 'expected'), [
    (['The Study', 'Porch', 'The Forest', 'The Grotto', 'Unmapped'], 'The Study', {'Porch', 'The Forest'}),
    (['The Study', 'Porch', 'The Grotto', 'Unmapped'], 'The Study', {'Porch'}),
    (['The Study', 'The Grotto', 'Unmapped'], 'The Study', set()),
    (['The Study', 'Porch'], None, {'The Study', 'Porch'}),
    (['The Study', 'Porch'], 'The Porch', {'The Study'}),
])
def test_opening_glimpse_uses_known_places_and_seed_clauses(glimpse_pilot, known, origin, expected, monkeypatch):
    # The rolled wandering hint follows the glimpses when shown; this test is about the glimpses alone.
    monkeypatch.setattr(replay.vctx.venus_wandering, 'roll_hint', lambda *args, **kwargs: None)
    wb = glimpse_pilot / 'world/worldbuilding'
    _, characters = replay.vctx.load_characters(wb)
    characters['cat']['world']['known_places'] = replay.narrator.resident_map.baseline_map('cat', known)
    dice = replay.vdice.Dice(seed=71)
    prompt = replay.vctx.assemble_context(
        'resident.opening', resident_id='cat', worldbuilding=wb, story_dir=glimpse_pilot / 'world/story',
        characters_override=characters, opening_origin=origin, opening_dice=dice, episode_num=2,
    )
    block = next(b for b in prompt.blocks if b.block_id == 'evening_situation')
    picks = block.meta['places_glimpsed']
    assert {item['place'] for item in picks} == expected
    assert len(picks) == len(expected)
    described = {'The Study': 1, 'Porch': 2, 'The Forest': 3}
    for item in picks:
        assert item['glimpse'] in [f"Clause {described[item['place']]}{letter}." for letter in 'ABC']
        assert item['line'] == f"- **{item['place']}:** {item['glimpse']}"
    places_line = f"**Places you know of:** {'; '.join(known)}."
    suffix = [places_line, '', GLIMPSE_HEADING, *(item['line'] for item in picks)] if picks else [places_line]
    assert block.text.endswith('\n'.join(suffix))
    assert (GLIMPSE_HEADING in prompt.verbatim) == bool(expected)
    assert 'Overview' not in block.text
    assert dice.log[-1]['who'] == 'cat'
    assert dice.log[-1]['inputs']['places_glimpsed'] == [
        {'place': item['place'], 'clause': item['glimpse']} for item in picks
    ]


def test_opening_glimpse_uses_seed_episode_and_resident_without_advancing_dice(glimpse_pilot, monkeypatch):
    # A shown wandering hint trims the glimpses to one (brief 24 §1); this test is about the glimpse seeding.
    monkeypatch.setattr(replay.vctx.venus_wandering, 'roll_hint', lambda *args, **kwargs: None)
    wb = glimpse_pilot / 'world/worldbuilding'
    _, characters = replay.vctx.load_characters(wb)
    known = ['The Study', 'Porch', 'The Forest', 'The Dock']
    for resident in ('cat', 'octopus'):
        characters[resident]['world']['known_places'] = known

    def glimpses(dice, resident='cat', episode=2):
        prompt = replay.vctx.assemble_context(
            'resident.opening', resident_id=resident, worldbuilding=wb, story_dir=glimpse_pilot / 'world/story',
            characters_override=characters, opening_dice=dice, episode_num=episode,
        )
        return next(b.meta['places_glimpsed'] for b in prompt.blocks if b.block_id == 'evening_situation')

    dice, control = replay.vdice.Dice(seed=71), replay.vdice.Dice(seed=71)
    assert dice.d20() == control.d20()
    picks = glimpses(dice)
    assert picks == glimpses(replay.vdice.Dice(seed=71))
    assert picks != glimpses(replay.vdice.Dice(seed=71), resident='octopus')
    assert picks != glimpses(replay.vdice.Dice(seed=71), episode=3)
    assert picks != glimpses(replay.vdice.Dice(seed=72))
    assert [dice.d20() for _ in range(20)] == [control.d20() for _ in range(20)]


def test_a_shown_wandering_hint_leaves_one_glimpse_and_the_count_is_kept(glimpse_pilot, monkeypatch):
    """Brief 24 §1: one familiar glimpse on a night a wandering hint is shown, two otherwise."""
    wb = glimpse_pilot / 'world/worldbuilding'
    _, characters = replay.vctx.load_characters(wb)
    characters['cat']['world']['known_places'] = ['The Study', 'Porch', 'The Forest']
    shown = {'chance': 1.0, 'eligible': ['The Grotto'], 'shown': True, 'place': 'The Grotto',
             'from_place': 'The Forest', 'from_label': 'The Forest', 'hint': 'A velvety echo.'}

    def evening(roll):
        monkeypatch.setattr(replay.vctx.venus_wandering, 'roll_hint', lambda *args, **kwargs: roll)
        dice = replay.vdice.Dice(seed=71)
        prompt = replay.vctx.assemble_context(
            'resident.opening', resident_id='cat', worldbuilding=wb, story_dir=glimpse_pilot / 'world/story',
            characters_override=characters, opening_origin=None, opening_dice=dice, episode_num=2)
        return next(b.meta for b in prompt.blocks if b.block_id == 'evening_situation'), dice

    hinted, dice = evening(shown)
    assert hinted['places_glimpse_count'] == 1 and len(hinted['places_glimpsed']) == 1 and hinted['wandering_hint']
    assert [r['kind'] for r in dice.log] == ['place glimpse', 'wandering hint']
    assert dice.log[0]['inputs']['count'] == 1
    plain, _ = evening({**shown, 'shown': False})
    assert plain['places_glimpse_count'] == 2 and len(plain['places_glimpsed']) == 2 and not plain['wandering_hint']
    assert evening(None)[0]['places_glimpse_count'] == 2


def test_openings_replays_only_housemates_with_saved_setup_and_preserves_pilot(glimpse_pilot, tmp_path, monkeypatch):
    wb = glimpse_pilot / 'world/worldbuilding'
    destination = replay.vctx.load_places(wb)['The Study']['neighbours'][0]
    calls = []
    embeddings = []

    def embed(self, texts):
        embeddings.append((self.num_gpu, self.cache_path))
        return [[1.0, 0.0] for text in texts]

    monkeypatch.setattr(replay.narrator.vm.OllamaEmbedder, '_call_ollama', embed)
    monkeypatch.setattr(replay.narrator.vdice.Dice, 'mood', lambda *a: pytest.fail('Re-rolled a saved mood'))
    monkeypatch.setattr(replay.narrator.vdice.Dice, 'evening_order', lambda *a: pytest.fail('Re-rolled the saved order'))
    monkeypatch.setattr(replay.narrator, 'roll_supporting_cast', lambda *a, **kw: pytest.fail('Rolled supporting cast'))
    settings = replay.config.embedding_settings()
    monkeypatch.setattr(replay.config, 'embedding_settings', lambda: {**settings, 'num_gpu': 8})

    def caller(label, messages, schema):
        calls.append(label)
        if label.startswith('narrator.navigation.opening.'):
            data = json.loads(messages[-1]['content'].split('\n\n', 1)[1])
            listed = schema['properties']['fitting_places']['items']['enum']
            if data['resident'] == 'octopus' and data['current_place'] == 'The Study':
                assert data['where_i_go'] == 'The next room.'
                want = destination
            else:
                want = data['current_place'] or 'The Study'
            reply = {'pull': 'Next door.', 'fitting_places': [want if want in listed else listed[0]],
                     'reason': 'It fits.'}
        elif label.startswith('narrator.parting.octopus.'):
            reply = {'what_they_did': 'An arm rose briefly.'}
        elif label.endswith('.opening'):
            text = messages[-1]['content']
            assert '**How this evening finds your body:**' in text and 'Mood: curious' not in text   # what the mood does, not its name
            assert ('Saved Venus 1.' in text) != ('Saved Venus 2.' in text)
            if label == 'octopus.opening' and 'Saved Venus 2.' in text:
                assert 'Your arms keep to their slow work.' in text and 'absorbed' not in text
            reply = {'where_i_go': 'The next room.', 'my_opening': f'New {label}.',
                     'parting_gesture': 'One arm rises.' if label == 'octopus.opening' else None}
        else:
            pytest.fail(f'Unexpected call {label}')
        return {'parsed': reply, 'raw': {'message': {'content': '  ' + json.dumps(reply) + '\n'}}}

    output = tmp_path / 'openings'
    # Give one chooser an outdoor origin while keeping the saved departures scenario.
    before = glimpse_pilot / 'world/story/archive/episode-002/before/story/state/ledger.json'
    previous = replay._read_json(before)
    previous['residents']['inkblob']['last_physical_place'] = destination
    write(before, json.dumps(previous))
    original = tree(glimpse_pilot)
    report = replay.openings(glimpse_pilot, output, [1, 2], samples=2, caller_factory=lambda: caller)
    assert tree(glimpse_pilot) == original
    assert all(r['status'] == 'completed' for r in report['results']), [r.get('error') for r in report['results']]
    assert [(r['episode'], r['sample'], r['departure_seed']) for r in report['results']] == [
        (1, 1, 71), (1, 2, 72), (2, 1, 72), (2, 2, 73),
    ]
    assert [r['label'] for result in report['results'] for r in result['calls']] == calls
    reading = (output / 'reading.md').read_text(encoding='utf-8')
    assert 'Replay · Places glimpsed' in reading
    assert 'Replay · Places glimpsed (2 to show)' in reading or 'Replay · Places glimpsed (1 to show, wandering-hint night)' in reading
    for result in report['results']:
        number, sample = result['episode'], result['sample']
        sample_dir = output / f'episode-{number:03d}' / f'sample-{sample:03d}'
        expected = ['inkblob', 'cat', 'octopus'] if number == 1 else ['octopus', 'inkblob', 'cat']
        assert [c['label'].split('.')[0] for c in result['calls'] if c['label'].endswith('.opening')] == expected
        for rid, row in result['replayed']['residents'].items():
            input_file = next(c['input'] for c in result['calls'] if c['label'] == f'{rid}.opening')
            prompt = (sample_dir / input_file).read_text(encoding='utf-8')
            picks = row['places_glimpsed']
            assert len(picks) == row['places_glimpse_count'] == (1 if row.get('wandering_hint') else 2)
            assert row['opening_origin'] not in {item['canonical_place'] for item in picks}
            assert GLIMPSE_HEADING in prompt
            assert all(item['line'] in prompt and item['line'] in reading for item in picks)
        assert [r['who'] for r in result['replayed']['place_glimpse_rolls']] == expected
        for call in result['calls']:
            assert (sample_dir / call['input']).is_file()
            assert (sample_dir / call['reply']).read_bytes().startswith(b'  {')
        if number == 2:
            octopus = result['replayed']['residents']['octopus']
            assert octopus['opening_origin'] == 'The Study' and octopus['opening_resolved_place'] == destination
            assert result['replayed']['residents']['inkblob']['opening_origin'] == destination
            assert [c['label'] for c in result['calls'] if c['label'].startswith('narrator.parting.')] == [
                'narrator.parting.octopus.inkblob', 'narrator.parting.octopus.cat',
            ]
            for watcher in ('inkblob', 'cat'):
                cue = result['replayed']['residents'][watcher]['departure_lines'][-1]
                assert 'As they went: An arm rose briefly.' in cue
                prompt = next(c['input'] for c in result['calls'] if c['label'] == f'{watcher}.opening')
                assert cue in (sample_dir / prompt).read_text(encoding='utf-8')
    assert embeddings and all(settings == (0, None) for settings in embeddings)
    assert not list(output.rglob('memory-records.jsonl'))
    assert not (output / 'episode-001/world/story/memories/episode-001.jsonl').exists()
    assert (output / 'episode-002/world/story/memories/episode-001.jsonl').is_file()
    assert replay._read_json(output / 'replay.json') == report
    for first, second in zip(report['results'][::2], report['results'][1::2]):
        assert first['replayed']['place_glimpse_rolls'] != second['replayed']['place_glimpse_rolls']
    assert 'Started at The Study.' in reading and 'Old octopus.' in reading and 'New octopus.opening.' in reading
    assert 'Old wave.' in reading and 'One arm rises.' in reading and 'As they went: An arm rose briefly.' in reading


def test_openings_cli_dry_run_assembles_first_chooser_on_each_night(openings_pilot, tmp_path, monkeypatch):
    original = tree(openings_pilot)
    repo = replay.config.REPO
    sandbox_pilot = tmp_path / 'private/pilot/saved'
    shutil.copytree(openings_pilot, sandbox_pilot)
    shutil.copy2(repo / 'config.toml', tmp_path / 'config.toml')
    monkeypatch.setattr(replay.config, 'REPO', tmp_path)
    monkeypatch.setattr(replay.narrator, '_default_ollama_caller', lambda *a, **kw: pytest.fail('Constructed model caller'))
    monkeypatch.setattr(replay.narrator.vm.OllamaEmbedder, '_call_ollama', lambda *a: pytest.fail('Called embedder'))
    cmd = ['openings', '--pilot', 'saved', '--name', 'preview', '--episodes', '1-2', '--dry-run']
    assert replay.main(cmd) == 0
    output = tmp_path / 'private/replays/preview'
    assert [r['status'] for r in replay._read_json(output / 'replay.json')['results']] == ['dry_run', 'dry_run']
    assert sorted(p.name for p in output.rglob('*-input.txt')) == ['inkblob-opening-input.txt', 'octopus-opening-input.txt']
    assert not list(output.rglob('*-reply.txt'))
    assert tree(sandbox_pilot) == original


def test_openings_keep_a_broken_reply_and_take_it_up(openings_pilot, tmp_path, monkeypatch):
    monkeypatch.setattr(replay.narrator.vm.OllamaEmbedder, '_call_ollama', lambda *a: [[1.0, 0.0]])

    def caller(label, messages, schema):
        if label.endswith('.opening'):
            return {'parsed': None, 'raw': {'message': {'content': 'broken JSON'}}}
        assert label.startswith('narrator.taken_up.opening.') and '"what_they_sent": "broken JSON"' in messages[-1]['content']
        return {'parsed': {'what_they_are_doing': 'Staying.', 'what_comes_of_it': 'You settle.', 'place': 'The Study',
                           'somewhere': None, 'open_mystery': None}}

    output = tmp_path / 'broken'
    [row] = replay.openings(openings_pilot, output, [1], samples=1, caller_factory=lambda: caller)['results']
    assert row['status'] == 'completed'
    assert (output / 'episode-001/sample-001' / row['calls'][0]['reply']).read_text(encoding='utf-8') == 'broken JSON'


def test_openings_records_failed_call_and_continues_with_next_night(openings_pilot, tmp_path, monkeypatch):
    original = tree(openings_pilot)
    monkeypatch.setattr(replay.narrator.vm.OllamaEmbedder, '_call_ollama', lambda *a: [[1.0, 0.0]])

    def caller(label, messages, schema):
        if label.endswith('.opening'):
            if 'Saved Venus 1.' in messages[-1]['content']:
                raise RuntimeError('the model stopped answering')
            return {'parsed': {'where_i_go': 'The Study', 'my_opening': 'A quiet room.'}}
        return {'parsed': {'pull': 'Home.', 'fitting_places': ['The Study'], 'reason': 'They stayed.'}}

    output = tmp_path / 'partial'
    report = replay.openings(openings_pilot, output, [1, 2], samples=2, caller_factory=lambda: caller)
    assert [(row['episode'], row['status']) for row in report['results']] == [
        (1, 'failed'), (2, 'completed'), (2, 'completed'),
    ]
    failed = report['results'][0]
    assert 'the model stopped answering' in failed['error']
    assert failed['calls'][0]['error'] == failed['error']
    assert (output / 'episode-001/sample-001' / failed['calls'][0]['reply']).read_text(encoding='utf-8') == ''
    assert 'Failed:' in (output / 'reading.md').read_text(encoding='utf-8')
    assert tree(openings_pilot) == original


def current(name, unresolved):
    """An older (Pilot 6) handoff's current, as saved pilots still hold them."""
    return {'name': name, 'intensity': 'faint', 'description': 'Cool mist by the shore.',
            'movement': 'Along the bank.', 'strength': 'Brief.', 'unresolved': unresolved, 'from_work': []}


@pytest.fixture
def currents_pilot(tmp_path, monkeypatch):
    monkeypatch.setattr(replay.config, 'REPO', tmp_path)
    monkeypatch.setattr(replay, '_git_revision', lambda: {'commit': 'revision', 'dirty': True})
    monkeypatch.setattr(replay.currents, 'call_ollama', lambda *a, **k: pytest.fail('Unexpected model call'))
    root = tmp_path / 'private/pilot/synthetic'
    write(root / 'pilot.json', json.dumps({'episodes': [1, 2, 3]}))
    for n in (1, 2, 3):
        day = root / 'runs' / f'episode-{n:03d}-day' / 'currents'
        packet = {'day': f'2000-01-0{n}', 'background': {'projects': [{'name': 'Secret Orchard'}]},
                  'items': [{'id': 'i01', 'where': 'desk', 'text': 'a café visit', 'record_ref': 'hidden'}]}
        day.mkdir(parents=True)
        (day / 'input.json').write_bytes(json.dumps(packet, ensure_ascii=False, indent=1).encode('utf-8'))
        write(day / 'day-on-venus.json', json.dumps({'venus_currents': [current('Old mist', 'Still pooling.')]}))
    return root


def metaphor_reply(messages, schema):
    """A stand-in for the three step-2 calls, answering by the schema's top-level key."""
    key = next(iter(schema['properties']))
    if key == 'stretches':
        reply = {'stretches': [{'item_ids': ['i01'], 'movement_family': 'wandering_or_browsing',
                                'the_pattern': ['drift', 'pause', 'drift on'], 'how_it_ended': 'thinned out',
                                'scale': 'steady'}]}
    elif key == 'vehicles':
        pattern = json.loads(messages[1]['content'].split('\n\n', 1)[1])[0]
        places = pattern['places_the_dice_turned_up']
        reply = {'vehicles': [{'pattern': 1, 'candidates': [{'place': p, 'where_it_happens': 'Here.'} for p in places],
                               'chosen': places[0], 'sensory_palette': ['cool mist', 'wet reeds', 'a low hum'],
                               'beats': ['mist gathers', 'it lifts', 'it thins'], 'the_scene': 'Cool mist by the shore.',
                               'leftover_trace': None}]}
    else:
        scene = json.loads(messages[1]['content'].split('\n\n', 1)[1])[0]
        reply = {'venus_currents': [{'told_as': scene['chosen'], 'name': 'New mist', 'what_happens': 'Cool mist by the shore.',
                                     'small_details': ['a reed bends', 'a drip'], 'left_behind': None}]}
    return {'message': {'content': json.dumps(reply)}, 'done_reason': 'stop'}


def test_currents_dry_run_only_writes_inputs(currents_pilot, tmp_path, monkeypatch):
    monkeypatch.setattr(replay, '_ollama_currents_caller', lambda *a: pytest.fail('Dry run constructed a caller'))
    assert replay.main(['currents', '--pilot', 'synthetic', '--name', 'dry', '--episodes', '2', '--dry-run']) == 0
    out = tmp_path / 'private/replays/dry'
    day = Path('runs/episode-002-day/currents')
    assert set(tree(out)) == {str(day / 'input.json'), str(day / replay.currents.INPUT_FILE), 'replay.json'}
    assert (out / day / 'input.json').read_bytes() == (currents_pilot / day / 'input.json').read_bytes()
    model_input = (out / day / replay.currents.INPUT_FILE).read_text(encoding='utf-8')
    assert 'a café visit' in model_input and 'record_ref' not in model_input
    assert 'Secret Orchard' not in model_input and '2000-01-02' not in model_input
    meta = replay._read_json(out / 'replay.json')
    assert meta['dry_run'] and meta['episodes'] == [2]
    assert [r['status'] for r in meta['results']] == ['dry_run']


@pytest.mark.parametrize('flags, expected', [
    ([], ('gemma4:26b', 65536, 0.7, False)),
    (['--model', 'stub', '--num-ctx', '4096', '--temperature', '0.3'], ('stub', 4096, 0.3, False)),
])
def test_currents_cli_writes_reading_and_comparison(currents_pilot, tmp_path, monkeypatch, flags, expected):
    original = tree(currents_pilot)
    calls = []

    def call(model, messages, num_ctx, temperature, think, *, schema):
        calls.append((model, num_ctx, temperature, think))
        return metaphor_reply(messages, schema)

    monkeypatch.setattr(replay.currents, 'call_ollama', call)
    assert replay.main(['currents', '--pilot', 'synthetic', '--name', 'read', '--episodes', '1', *flags]) == 0
    assert calls == [expected] * 3
    out = tmp_path / 'private/replays/read'
    day = Path('runs/episode-001-day/currents')
    steps = [f'{call}-{part}' for call in ('1-shape', '2-vehicle', '3-telling')
             for part in ('input.txt', 'reply.json', 'attempts.json', 'raw-response.json')]
    assert {p.name for p in (out / day).iterdir()} == {
        'input.json', *steps, 'domain-rolls.json', 'state.json', 'checks.json', 'day-on-venus.json',
        'currents-metadata.json', 'original-day-on-venus.json', 'comparison.md',
    }
    assert (out / day / 'input.json').read_bytes() == original[str(day / 'input.json')]
    assert (out / day / 'original-day-on-venus.json').read_bytes() == original[str(day / 'day-on-venus.json')]
    checks = replay._read_json(out / day / 'checks.json')
    assert checks['problems'] == [] and checks['context_size'] == expected[1]
    reading = replay._read_json(out / day / 'day-on-venus.json')
    assert reading == {'venus_currents': [{'told_as': reading['venus_currents'][0]['told_as'], 'name': 'New mist',
                                           'what_happens': 'Cool mist by the shore.',
                                           'small_details': ['a reed bends', 'a drip'], 'left_behind': None}]}
    metadata = replay._read_json(out / day / 'currents-metadata.json')
    assert metadata['venus_currents'] == [{'name': 'New mist', 'item_ids': ['i01'], 'scale': 'steady',
                                           'movement_family': 'wandering_or_browsing',
                                           'domain': reading['venus_currents'][0]['told_as']}]
    comparison = (out / day / 'comparison.md').read_text(encoding='utf-8')
    assert comparison.index('## Original') < comparison.index('Old mist') < comparison.index('## New')
    assert all(text in comparison for text in ('New mist', 'Intensity: faint', 'Cool mist by the shore.',
                                               'Movement: Along the bank.', 'Unresolved: Still pooling.',
                                               'Small details: a reed bends; a drip', 'Left behind: (null)'))
    meta = replay._read_json(out / 'replay.json')
    assert meta['source_pilot'] == str(currents_pilot) and meta['episodes'] == [1] and not meta['dry_run']
    assert meta['git'] == {'commit': 'revision', 'dirty': True}
    assert meta['settings'] == dict(zip(('model', 'num_ctx', 'temperature', 'think'), expected))
    assert meta['results'] == [{'episode': 1, 'run': 'episode-001-day', 'status': 'completed',
                                'seconds': meta['results'][0]['seconds'], 'error': None}]
    assert meta['results'][0]['seconds'] >= 0
    assert tree(currents_pilot) == original


def test_currents_records_a_failure_and_continues(currents_pilot, tmp_path, monkeypatch):
    calls = []

    def caller(messages, schema):
        calls.append(messages)
        broken = len(calls) in (4, 5)  # the second night's shape call and its retry
        return {'message': {'content': 'invalid JSON'}, 'done_reason': 'stop'} if broken else metaphor_reply(messages, schema)

    monkeypatch.setattr(replay, '_ollama_currents_caller', lambda settings: caller)
    assert replay.main(['currents', '--pilot', 'synthetic', '--name', 'partial']) == 1
    out = tmp_path / 'private/replays/partial'
    results = replay._read_json(out / 'replay.json')['results']
    assert [r['status'] for r in results] == ['completed', 'failed', 'completed']
    assert 'JSONDecodeError' in results[1]['error'] and '1-shape' in results[1]['error']
    assert len(calls) == 3 + 2 + 3  # the second night's shape call and its one parse retry
    failed = out / 'runs/episode-002-day/currents'
    assert (failed / '1-shape-raw-response.json').is_file()
    assert not (failed / 'day-on-venus.json').exists()
    assert 'No reading saved.' in (failed / 'comparison.md').read_text(encoding='utf-8')
    third = out / 'runs/episode-003-day/currents'
    assert (third / 'day-on-venus.json').is_file()
    # the third night's dice saw the first night's chosen place as cooling down
    first = replay._read_json(out / 'runs/episode-001-day/currents/currents-metadata.json')
    rolls = replay._read_json(third / 'domain-rolls.json')
    assert rolls['cooled_domains'] == [first['venus_currents'][0]['domain']]


def test_currents_quiet_day_without_original_or_caller(currents_pilot, tmp_path):
    day = Path('runs/episode-001-day/currents')
    write(currents_pilot / day / 'input.json', '{"items": []}')
    (currents_pilot / day / 'day-on-venus.json').unlink()
    out = tmp_path / 'quiet'
    result = replay.replay_currents(currents_pilot, out, [1], dry_run=False,
                                   caller_factory=lambda: pytest.fail('Quiet day constructed a caller'))
    assert result['results'][0]['status'] == 'completed'
    assert replay._read_json(out / day / 'day-on-venus.json') == replay.diviner.QUIET_DAY
    assert {p.name for p in (out / day).iterdir()} == {
        'input.json', replay.currents.INPUT_FILE, 'day-on-venus.json', 'comparison.md',
    }


def test_currents_refuses_nonempty_or_overlapping_output(currents_pilot, tmp_path):
    out = tmp_path / 'occupied'
    write(out / 'existing.txt', 'keep')
    for dest, error in ((out, 'not empty'), (currents_pilot / 'new', 'must not overlap'),
                        (currents_pilot.parent, 'must not overlap')):
        with pytest.raises(ValueError, match=error):
            replay.replay_currents(currents_pilot, dest, [1], dry_run=True,
                                   caller_factory=lambda: pytest.fail('Unexpected caller'))
    assert tree(out) == {'existing.txt': b'keep'}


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
    monkeypatch.setattr(replay.vctx, 'require_ready_prompts', lambda: None)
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
        assert not kw['embed_world_entries']
        assert kw['caller'] == 'caller'
        return {'mode': 'applied' if len(calls) == 1 else 'held', 'validation': {'passed': len(calls) == 1}}
    monkeypatch.setattr(replay.chronicler, 'run_chronicler', fake)
    result = replay.chronicle(pilot, out, [1, 2], dry_run=False, caller_factory=lambda: 'caller')
    assert [c['divination']['number'] for c in calls] == [1, 2]
    assert [r['status'] for r in result['results']] == ['applied', 'held']
    assert json.loads((out / 'replay.json').read_text()) == result
    assert result['git']['commit']


def test_chronicle_can_enable_world_entry_embeddings_without_resident_embeddings(pilot, tmp_path, monkeypatch):
    monkeypatch.setattr(replay.vctx, 'require_ready_prompts', lambda: None)
    monkeypatch.setattr(replay.chronicler, 'check_mode_change', lambda *a, **k: None)

    def fake(**kwargs):
        assert kwargs['no_embed'] and kwargs['embed_world_entries']
        return {'mode': 'applied', 'validation': {'passed': True}}

    monkeypatch.setattr(replay.chronicler, 'run_chronicler', fake)
    result = replay.chronicle(pilot, tmp_path / 'out', [1], dry_run=False, caller_factory=lambda: 'caller',
                              embed_world_entries=True)
    assert result['embed_world_entries']
    assert result['results'][0]['status'] == 'applied'


def test_dry_run_never_constructs_caller(pilot, tmp_path, monkeypatch):
    monkeypatch.setattr(replay.chronicler, 'check_mode_change', lambda *a, **k: None)
    def fake(**kw):
        assert kw['caller'] is None and kw['dry_run'] and not kw['apply'] and kw['no_embed']
        episode = replay.chronicler.next_episode_number(kw['story_dir'])
        return {'dry_run': True, 'world_prompt_chars': {replay.PRESENCE_LABEL: 250} if episode == 2 else {}}
    monkeypatch.setattr(replay.chronicler, 'run_chronicler', fake)
    def forbidden():
        raise AssertionError('caller constructed during dry run')
    result = replay.chronicle(pilot, tmp_path / 'out', [1, 2], dry_run=True, caller_factory=forbidden)
    assert [r['status'] for r in result['results']] == ['dry_run', 'dry_run']
    assert [r['presence_check'] for r in result['results']] == ['skipped', 'prepared']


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
    sky = replay.vdice.Dice(seed=123).roll_episode_sky(late_night=True)
    assert replay.vdice.episode_sky(result) == replay.vdice.episode_sky(calls[0]['divination']) == sky
    assert result['divination_sky_text_predates_roll'] is True
    assert calls[0]['worldbuilding'] == out / 'world/worldbuilding'
    assert calls[0]['story_dir'] == out / 'world/story'
    assert calls[0]['out_dir'] == out / 'runs/episode-001-day/episode'
    assert calls[0]['diviner_check'] == {'check': True}
    assert calls[0]['no_embed'] and calls[0]['dry_run'] and calls[0]['caller'] is None


def test_narrate_recovers_carry_from_an_older_pilot(pilot, tmp_path, monkeypatch):
    old = {'name': 'The soft knock', 'where': 'The Porch',
           'how_it_can_be_sensed': [{'from': 'The Porch', 'what': 'A soft knock.', 'edge': 'A faint tapping.'}]}
    first = pilot / 'runs/episode-001-day'
    second = pilot / 'runs/episode-002-day'
    write(first / 'diviner/divination.json', json.dumps({'happenings': [old]}))
    write(first / 'episode/episode.json', json.dumps({
        'episode': 1, 'dice_seed': 5, 'unengaged_closing_turns': {old['name']: 'fades'}}))
    write(second / 'episode/episode.json', json.dumps({'episode': 2, 'dice_seed': 6}))
    write(second / 'currents/input.json', '{}')
    monkeypatch.setattr(replay.vctx, 'load_places', lambda path: {'_reaches': {}, 'The Porch': {'reaches': []}})
    original = tree(pilot)

    def narrator(**kwargs):
        assert kwargs['dry_run'] and kwargs['seed'] == 6
        [h] = replay.chronicler.load_ledger(kwargs['story_dir'])['live_happenings']
        assert h['happening_id'] == 'episode-001/happening-1' and h['name'] == old['name']
        assert h['resumed']['edge_only'] is True

    monkeypatch.setattr(replay.narrator, 'run_episode', narrator)
    result = replay.narrate(pilot, tmp_path / 'narrate-carry', 2, dry_run=True)
    assert result['status'] == 'dry_run', result['error']
    assert result['carried_happenings'] == [old['name']]
    assert tree(pilot) == original


# ---------- Diviner-only replay (D1a kinds) ----------

KIND_SEED = """# The World Seed

## 1. Premise
A lake under Venus.

### Narrative Themes

* **Slow Light:** light that takes its time.
* **Small Company:** quiet company kept.

## 5. The Map
1. **The Dock:** planks over water.
2. **The Shore:** wet sand.

## 6. Residents
None here.

## 7. Guardrails
Keep it open.

## 8. Visual & Mockup Spec
Palette.
"""


def place_map(names):
    return '[_reaches]\n' + ''.join(f'\n[{json.dumps(name)}]\nreaches = []\n' for name in names)


def kinds_ledger(n):
    records = [{'id': f'episode-{k:03d}', 'episode': k, 'text': f'Pilot digest {k}.', 'perspective_mode': 'multinatural',
                'details': {'divination': {'happenings': [{'name': f'Pilot happening {k}', 'where': 'The Shore'}]}}}
               for k in range(1, n + 1)]
    return json.dumps({'continuity_format': 'stage2-v1', 'last_episode': n,
                       'world_state': {'world_entries': [], 'open_mysteries': [], 'emerging_themes': []},
                       'continuity': {'world': {'episodes': records}, 'residents': {}}})


@pytest.fixture
def kinds_pilot(tmp_path):
    root = tmp_path / 'kpilot'
    story, wb = root / 'world' / 'story', root / 'world' / 'worldbuilding'
    write(root / 'pilot.json', json.dumps({'episodes': [1, 2, 3], 'days': ['a', 'b', 'c']}))
    write(story / 'state' / 'ledger.json', kinds_ledger(3))
    write(wb / 'seed.md', KIND_SEED)
    write(wb / 'places.toml', place_map(['The Dock', 'The Shore']))
    write(wb / 'characters' / '_shared.toml', '')
    for n in (1, 2, 3):
        before = story / 'archive' / f'episode-{n:03d}' / 'before'
        write(before / 'manifest.json', json.dumps({'episode': n, 'created_memory_file': False,
                                                    'files': [{'root': 'story', 'rel_path': 'state/ledger.json', 'existed_before': True}]}))
        write(before / 'story' / 'state' / 'ledger.json', kinds_ledger(n - 1))
        run = root / 'runs' / f'episode-{n:03d}-day'
        # An older handoff's Layer 1 keys and card fields, which the Diviner never sees (Pilot 7 A2).
        write(run / 'currents' / 'day-on-venus.json', json.dumps({'note': 'LAYER_ONE_NOTE', 'day_summary': 'LAYER_ONE_SUMMARY', 'venus_currents': [
            {'told_as': 'drift', 'name': f'READING_{n}', 'what_happens': 'Mist pools.', 'small_details': ['a reed'],
             'left_behind': None, 'intensity': 'faint', 'item_ids': ['i01'], 'scale': 'passing'}]}))
        write(run / 'currents' / 'input.json', json.dumps({'items': []}))
        write(run / 'diviner' / 'model-input.txt', f'original input {n}\n')
        write(run / 'diviner' / 'divination.json', json.dumps({'original': n}))
        write(run / 'episode' / 'episode.json', json.dumps({'dice_seed': 100 + n}))
    return root


def replay_divination(n, kinds):
    return {'episode_weave': 'w', 'venus_message': 'm', 'sky_and_weather': 's',
            'happenings': [{'name': f'Replay H{n}{i}', 'kind': kind, 'carries': [], 'what_begins': 'b', 'where': 'The Dock',
                            'how_it_can_be_sensed': [{'from': 'The Dock', 'what': 'a hum', 'edge': 'a buzz'}],
                            'what_it_leaves_open': 'o'} for i, kind in enumerate(kinds)]}


@pytest.fixture
def real_assembly(monkeypatch):
    """Assemble with the real context code over the isolated synthetic world."""
    monkeypatch.setattr(replay.vctx, 'require_ready_prompts', lambda: None)
    monkeypatch.setattr(replay.config, 'perspective_mode', lambda: 'multinatural')
    monkeypatch.setattr(replay.subprocess, 'check_output', lambda *a, **k: 'revision')


def stub_caller(replies, calls):
    def call(messages, schema):
        calls.append(messages)
        reply = replies[len(calls) - 1]
        return {'message': {'content': reply if isinstance(reply, str) else json.dumps(reply)}, 'done_reason': 'stop'}
    return call


def test_divine_chains_replay_kinds_into_later_inputs(kinds_pilot, tmp_path, real_assembly, monkeypatch):
    labels = replay.vctx.load_block_text()['diviner_story']
    monkeypatch.setattr(replay.config, 'continuity_settings', lambda: {'recent_episodes': 3, 'recent_kinds_episodes': 2})
    original = tree(kinds_pilot)
    calls = []
    replies = [replay_divination(1, ['tender', 'comic']), replay_divination(2, ['eerie']), replay_divination(3, ['small'])]
    out = tmp_path / 'div'
    meta = replay.divine(kinds_pilot, out, [1, 2, 3], dry_run=False, settings={'model': 'stub'},
                         caller_factory=lambda: stub_caller(replies, calls))
    assert [r['status'] for r in meta['chained']] == ['completed'] * 3
    assert [r['kinds'] for r in meta['chained']] == [['tender', 'comic'], ['eerie'], ['small']]
    systems = [m[0]['content'] for m in calls]
    assert labels['recent_kinds'] not in systems[0]
    assert labels['recent_kinds_intro'] + '\n- Episode 1: tender; comic\n\n' in systems[1]
    # The configured window (2) holds Episodes 1 and 2 before Episode 3.
    assert labels['recent_kinds_intro'] + '\n- Episode 1: tender; comic\n- Episode 2: eerie\n\n' in systems[2]
    assert 'Pilot digest 1.' not in systems[1] and 'Pilot digest 2.' not in systems[2]
    assert 'Pilot digest 1.' in (out / 'ep002-diviner/diviner-record-full.txt').read_text(encoding='utf-8')
    assert 'Pilot digest 2.' in (out / 'ep003-diviner/diviner-record-full.txt').read_text(encoding='utf-8')
    readings = [json.loads(m[1]['content'].split('\n\n', 1)[1]) for m in calls]
    assert [[card['name'] for card in r['venus_currents']] for r in readings] == [['READING_1'], ['READING_2'], ['READING_3']]
    assert all(list(r) == ['venus_currents'] and list(r['venus_currents'][0]) == list(replay.diviner.CARD_FIELDS) for r in readings)
    assert not any('LAYER_ONE' in m[1]['content'] or 'faint' in m[1]['content'] for m in calls)
    ep2 = out / 'ep002-diviner'
    handoff = json.loads((ep2 / 'divination.json').read_text(encoding='utf-8'))
    assert {key: handoff[key] for key in replies[1] if key != 'venus_message'} == {
        key: value for key, value in replies[1].items() if key != 'venus_message'}
    assert handoff['venus_message'] == (replies[1]['venus_message'] if handoff['venus_visible'] else None)
    assert handoff['sky_weather'] != json.loads((out / 'ep001-diviner/divination.json').read_text(encoding='utf-8'))['sky_weather']
    assert handoff['dice_seed'] == 102
    assert meta['chained'][1]['rolled_places'] == ['The Shore']
    place_roll = next(roll for roll in json.loads((ep2 / 'dice-rolls.json').read_text(encoding='utf-8'))['rolls']
                      if roll['kind'] == 'starting_place')
    assert place_roll['inputs']['recent_places'] == ['The Dock']  # replay, not the pilot's original Shore
    assert place_roll['inputs']['weights'] == {'The Shore': 1}
    assert json.loads((ep2 / 'raw-response.json').read_text(encoding='utf-8'))['message']['content'] == json.dumps(replies[1])
    assert (ep2 / 'model-input.txt').read_text(encoding='utf-8') == replay.currents.model_input_text(calls[1])
    assert (ep2 / 'original-input.txt').read_text(encoding='utf-8') == 'original input 2\n'
    assert json.loads((ep2 / 'original-divination.json').read_text(encoding='utf-8')) == {'original': 2}
    run = json.loads((out / 'ep003-diviner' / 'run.json').read_text(encoding='utf-8'))
    assert run['injected_kinds'] == [{'episode': 1, 'kinds': ['tender', 'comic']}, {'episode': 2, 'kinds': ['eerie']}]
    assert run['model'] == 'stub' and run['temperature'] == 0.5 and run['num_ctx'] == replay.pilot.NUM_CTX
    assert (out / 'ep001-diviner' / 'checks.json').is_file()
    assert json.loads((out / 'replay.json').read_text(encoding='utf-8')) == meta
    assert {p.name for p in out.iterdir()} == {'ep001-diviner', 'ep002-diviner', 'ep003-diviner', 'replay.json'}
    assert tree(kinds_pilot) == original


def test_injected_record_matches_what_the_chronicler_keeps(kinds_pilot, tmp_path):
    world = tmp_path / 'w'
    replay.rebuild_world(kinds_pilot, world, 3)
    div = replay_divination(1, ['tender', 'comic'])
    injected = replay.inject_kinds(world / 'story', world / 'worldbuilding', {1: div})
    assert injected == [{'episode': 1, 'kinds': ['tender', 'comic']}]
    records = json.loads((world / 'story/state/ledger.json').read_text(encoding='utf-8'))['continuity']['world']['episodes']
    clean = replay.chronicler._sanitize_divination_for_world_chronicler(div, {'The Dock', 'The Shore'})
    clean.pop('episode_weave')
    expected = replay.chronicler._keep_happening_kinds({'divination': clean}, div)['divination']
    assert records[0]['details']['divination'] == expected
    assert [h['kind'] for h in expected['happenings']] == ['tender', 'comic'] and 'carries' not in expected['happenings'][0]
    assert records[1]['details']['divination'] == {'happenings': [{'name': 'Pilot happening 2', 'where': 'The Shore'}]}
    with pytest.raises(RuntimeError, match='episode 9'):
        replay.inject_kinds(world / 'story', world / 'worldbuilding', {9: div})


def test_divine_stops_chain_on_failure_and_runs_unchained_days(kinds_pilot, tmp_path, real_assembly):
    labels = replay.vctx.load_block_text()['diviner_story']
    old = tmp_path / 'old' / 'currents' / 'day-on-venus.json'
    write(old, json.dumps({'note': 'OLD_NOTE', 'venus_currents': [{'name': 'OLD_READING', 'intensity': 'faint'}]}))
    write(tmp_path / 'old' / 'diviner' / 'divination.json', json.dumps({'old': True}))
    calls = []
    replies = [replay_divination(1, ['tender']), 'not json', replay_divination(9, ['wondrous'])]
    out = tmp_path / 'div'
    meta = replay.divine(kinds_pilot, out, [1, 2, 3], dry_run=False, settings={},
                         extra_days=[{'label': 'older-a', 'reading': old, 'originals': [tmp_path / 'old/diviner/divination.json']}],
                         caller_factory=lambda: stub_caller(replies, calls))
    assert [r['status'] for r in meta['chained']] == ['completed', 'failed']
    assert 'valid JSON' in meta['chained'][1]['error']
    assert not (out / 'ep003-diviner').exists()
    assert meta['unchained'][0]['status'] == 'completed' and meta['unchained'][0]['kinds'] == ['wondrous']
    older = out / 'unchained' / 'older-a-diviner'
    # Unchained: the world before Episode 1, so the agreed start and no kinds from the chain.
    assert labels['recent_kinds'] not in calls[2][0]['content'] and 'Pilot digest' not in calls[2][0]['content']
    assert 'OLD_READING' in calls[2][1]['content'] and 'OLD_NOTE' not in calls[2][1]['content']
    assert json.loads((older / 'run.json').read_text(encoding='utf-8'))['world_before_episode'] == 1
    assert json.loads((older / 'original-divination.json').read_text(encoding='utf-8')) == {'old': True}


def test_divine_dry_run_chains_stub_kinds_without_a_caller(kinds_pilot, tmp_path, real_assembly):
    def forbidden():
        raise AssertionError('caller constructed during dry run')
    out = tmp_path / 'dry'
    meta = replay.divine(kinds_pilot, out, [1, 2, 3], dry_run=True, settings={}, caller_factory=forbidden)
    assert [r['status'] for r in meta['chained']] == ['dry_run'] * 3
    text = (out / 'ep003-diviner' / 'model-input.txt').read_text(encoding='utf-8')
    assert '- Episode 1: DRY-RUN STUB KIND 1 OF EPISODE 1; DRY-RUN STUB KIND 2 OF EPISODE 1' in text
    assert '- Episode 2: DRY-RUN STUB KIND 1 OF EPISODE 2' in text
    for n in (1, 2, 3):
        names = {p.name for p in (out / f'ep{n:03d}-diviner').iterdir()}
        assert 'divination.json' not in names and 'raw-response.json' not in names
        assert 'dry-run-stub-divination.json' in names


def test_chained_and_unchained_diviner_replay_strip_placeholders(kinds_pilot, tmp_path, real_assembly):
    medium = 'lake_air'
    wb = kinds_pilot / 'world/worldbuilding'
    write(wb / 'places.toml', f'''[_reaches]
{medium} = "open air"
["The Dock"]
reaches = [{{id = "{medium}", quality = "direct"}}]
["The Shore"]
reaches = []
''')
    old = tmp_path / 'old.json'
    write(old, json.dumps({'venus_currents': []}))
    sample = replay_divination(1, ['tender'])
    real = {'from': medium, 'what': 'a breeze', 'edge': 'a breath'}
    placeholder = {'from': 'The Shore', 'what': 'Nothing is perceptible here.', 'edge': ' null '}
    sample['happenings'][0]['how_it_can_be_sensed'] = [real, placeholder]

    def caller(messages, schema):
        fields = schema['properties']['happenings']['items']['properties']
        assert fields['where']['enum'] == ['The Dock', 'The Shore']
        assert fields['how_it_can_be_sensed']['items']['properties']['from']['enum'] == [
            'The Dock', 'The Shore', medium]
        assert f'**`{medium}`**' in messages[0]['content']
        return {'message': {'content': json.dumps(sample)}, 'done_reason': 'stop'}

    out = tmp_path / 'replay'
    meta = replay.divine(kinds_pilot, out, [1], dry_run=False, settings={}, caller_factory=lambda: caller,
                         extra_days=[{'label': 'older', 'reading': old}])
    assert meta['chained'][0]['status'] == meta['unchained'][0]['status'] == 'completed'
    for directory in (out / 'ep001-diviner', out / 'unchained/older-diviner'):
        handoff = json.loads((directory / 'divination.json').read_text(encoding='utf-8'))
        assert handoff['happenings'][0]['how_it_can_be_sensed'] == [real]
        checks = json.loads((directory / 'checks.json').read_text(encoding='utf-8'))
        assert checks['stripped_unsensed_places'] == [{'happening': 'Replay H10', **placeholder}]
        assert checks['expanded_reaches'] == {medium: ['The Dock']}


def test_cli_diviner_keeps_sky_fixed_across_maps_and_place_counts(kinds_pilot, tmp_path, real_assembly, monkeypatch):
    def forbidden(*args):
        pytest.fail('Dry run constructed a caller')
    monkeypatch.setattr(replay, '_ollama_diviner_caller', forbidden)
    monkeypatch.setattr(replay.config, 'REPO', tmp_path)
    pilot = tmp_path / 'private/pilot/synthetic'
    shutil.copytree(kinds_pilot, pilot)
    monkeypatch.setattr(replay.config, 'story_paths', lambda: {
        'worldbuilding': pilot / 'world/worldbuilding', 'story': pilot / 'world/story'})
    overlay = tmp_path / 'overlay'
    write(overlay / 'seed.md', KIND_SEED.replace('planks over water', 'overlay test planks'))
    write(overlay / 'places.toml', place_map(['The Dock', 'The Shore', 'The Bank']))
    original = tree(pilot), tree(overlay)
    skies = []
    for worldbuilding in (None, overlay):
        for count in (0, 1):
            name = f'{"overlay" if worldbuilding else "baseline"}-{count}'
            flags = ['--worldbuilding', str(worldbuilding)] if worldbuilding else []
            assert replay.main(['diviner', '--pilot', 'synthetic', '--name', name, '--episodes', '1-2', '--seed', '7',
                                '--rolled-places', str(count), '--dry-run', *flags]) == 0
            out = tmp_path / 'private/replays' / name
            episodes = json.loads((out / 'replay.json').read_text(encoding='utf-8'))['chained']
            skies.append([(episode['time_of_day'], episode['sky_weather']) for episode in episodes])
            for n, episode in enumerate(episodes, 1):
                assert episode['dice_seed'] == 6 + n
                assert len(episode['rolled_places']) == count
                episode_dir = out / f'ep{n:03d}-diviner'
                system = (episode_dir / 'model-input.txt').read_text(encoding='utf-8')
                assert ('overlay test planks' in system) == bool(worldbuilding)
                assert ('The Bank' in system) == bool(worldbuilding)
                rolls = replay.vctx.load_block_text()['diviner_rolls']
                no_place = rolls['fresh_item_no_place'].split('{label}', 1)[1].split('{temper}', 1)[0]
                assert rolls['heading'] in system and system.count(no_place) == 2 - count
    assert skies[0] == skies[1] == skies[2] == skies[3]
    assert (tree(pilot), tree(overlay)) == original


def test_diviner_saves_wide_sensing_and_catching_stays_place_specific(kinds_pilot, tmp_path, real_assembly, monkeypatch):
    import venus_night as night

    reached = [f'Vantage {i}' for i in range(8)]
    outside = 'Next door'
    names = [*reached, outside]
    overlay = tmp_path / 'overlay'
    write(overlay / 'seed.md', KIND_SEED)
    write(overlay / 'places.toml', place_map(names) + f'neighbours = {json.dumps(reached[:2])}\n')
    reply = replay_divination(1, ['wide'])
    happening = reply['happenings'][0]
    cues = [{'from': place, 'what': f'cue {i % 5}', 'edge': f'edge {i % 5}'} for i, place in enumerate(reached)]
    happening.update(where=reached[0], how_it_can_be_sensed=[*cues, dict(cues[0])])

    def caller(messages, schema):
        fields = schema['properties']['happenings']['items']['properties']
        assert fields['where']['enum'] == names
        assert fields['how_it_can_be_sensed']['items']['properties']['from']['enum'] == names
        return {'message': {'content': json.dumps(reply)}, 'done_reason': 'stop'}

    out = tmp_path / 'wide'
    meta = replay.divine(kinds_pilot, out, [1], dry_run=False, caller_factory=lambda: caller, settings={},
                         worldbuilding=overlay, rolled_places=0, seed=7)
    assert meta['chained'][0]['status'] == 'completed', meta
    saved = json.loads((out / 'ep001-diviner/divination.json').read_text(encoding='utf-8'))
    assert saved['happenings'][0]['how_it_can_be_sensed'] == cues
    places = replay.vctx.load_places(overlay)
    dice = replay.vdice.Dice(seed=7, characters={'watcher': {'stats': {'perception': {'value': 2}}}})
    monkeypatch.setattr(dice, 'd20', lambda: 20)
    for cue in cues:
        notices, details = night.roll_catching_for_place(dice, 'watcher', cue['from'], saved, places)
        [roll] = details
        assert (roll['from'], roll['from_neighbour'], roll['outcome']) == (cue['from'], False, 'full')
        assert [notice['text'] for notice in notices] == [cue['what']]
    notices, details = night.roll_catching_for_place(dice, 'watcher', outside, saved, places)
    [roll] = details
    assert (roll['from'], roll['from_neighbour'], roll['outcome']) == (reached[0], True, 'edge')
    assert [(notice['caught'], notice['text']) for notice in notices] == [('edge', cues[0]['edge'])]
    assert [roll['inputs']['from_neighbour'] for roll in dice.log] == [False] * len(reached) + [True]


def test_divine_rejects_bad_extra_days(kinds_pilot, tmp_path):
    with pytest.raises(ValueError, match='labels'):
        replay.divine(kinds_pilot, tmp_path / 'a', [1], dry_run=True, settings={}, caller_factory=None,
                      extra_days=[{'label': 'x/y', 'reading': tmp_path}])
    with pytest.raises(FileNotFoundError):
        replay.divine(kinds_pilot, tmp_path / 'b', [1], dry_run=True, settings={}, caller_factory=None,
                      extra_days=[{'label': 'x', 'reading': tmp_path / 'missing.json'}])


def test_cli_diviner_rejects_extra_day_outside_private(tmp_path, monkeypatch):
    monkeypatch.setattr(replay.config, 'REPO', tmp_path)
    with pytest.raises(SystemExit) as exc:
        replay.main(['diviner', '--pilot', 'safe', '--name', 'safe', '--extra-day', 'old=../../outside/day-on-venus.json'])
    assert exc.value.code == 2

def test_chronicle_reuses_each_skipped_pass_from_the_matching_episode(tmp_path, monkeypatch):
    monkeypatch.setattr(replay.vctx, 'require_ready_prompts', lambda: None)
    from test_venus_chronicler import _copy_world_sandbox, _stage_structured_maps, _synthetic_episode_dir
    from test_world_passes import DOCK_ENTRY, empty_growth, empty_record, resident_and_story_reply, scripted, source

    pilot = tmp_path / "p"
    wb, story = _copy_world_sandbox(pilot / "world")
    _stage_structured_maps(wb)
    write(pilot / "pilot.json", json.dumps({"episodes": [1, 2]}))

    def diagnostics(number, role, selected=False):
        prefix = "selected" if selected else "full"
        buckets = {"world_record": "sky_or_weather", "world_growth": "resident_behavior",
                   "resident_growth": "familiar_seed_reflex"}
        return [{"bucket": buckets[role], "note": f"Triage sentinel for {prefix} {role}, passage {number}."}]

    def replies(number, calls=None, allowed=replay.CHRONICLE_PASSES, original_pilot=False):
        entry = dict(DOCK_ENTRY, text=f"Faint ripples under the dock, passage {number}.",
                     experiences=source(f"episode-{number:03d}"))
        selected = allowed != replay.CHRONICLE_PASSES
        record = empty_record()
        record["world_entries"]["append"].append(entry)
        record["set_aside"] = diagnostics(number, "world_record", selected)
        growth = empty_growth()
        growth["set_aside"] = diagnostics(number, "world_growth", selected)

        def override(label):
            group = "world" if ".world" in label else "story" if label == "chronicler.story" else \
                "places" if label == "chronicler.places" else "resident"
            assert group in allowed, label
            if label == "chronicler.resident.cat":
                reply = resident_and_story_reply(label)
                piling = "first" if original_pilot else "third"
                reply["world_knowledge"]["append"] = [
                    {"text": f"The {piling} piling stirred in passage {number}.", "experiences": source(f"episode-{number:03d}")}
                ]
                reply["set_aside"] = diagnostics(number, "resident_growth", selected)
                return reply
            if label == "chronicler.story":
                return {"episode_story": f"Ripples rose under the dock, passage {number}."}
            return None

        model = scripted(record=record, growth=growth, calls=calls, override=override)

        def caller(label, messages, schema):
            prompt = json.dumps(messages)
            if label.startswith("chronicler.growth.world"):
                assert diagnostics(number, "world_record", selected)[0]["note"] in prompt
            else:
                assert "Triage sentinel" not in prompt
            return model(label, messages, schema)

        return caller

    for n in (1, 2):
        run = pilot / "runs" / f"episode-{n:03d}-day"
        ep_dir = run / "episode"
        synthetic, div = _synthetic_episode_dir(run, wb)
        episode = json.loads((synthetic / "episode.json").read_text(encoding="utf-8"))
        episode["episode"] = n
        write(ep_dir / "episode.json", json.dumps(episode))
        write(run / "diviner" / "divination.json", json.dumps(div))
        summary = replay.chronicler.run_chronicler(
            ep_dir=ep_dir, story_dir=story, worldbuilding=wb, divination=div,
            apply=True, no_embed=True, verbose=False, caller=replies(n, original_pilot=True),
        )
        assert summary["mode"] == "applied"

    def run(out, passes=replay.CHRONICLE_PASSES, reuse=None, *, reuse_pilot=False):
        numbers = iter((1, 2))
        calls = []
        result = replay.chronicle(
            pilot, out, [1, 2], dry_run=False, passes=passes, reuse=reuse, reuse_pilot=reuse_pilot,
            caller_factory=lambda: replies(next(numbers), calls=calls, allowed=passes),
        )
        assert [row["status"] for row in result["results"]] == ["applied", "applied"], result["results"]
        return result, calls

    base = tmp_path / "base"
    run(base)
    previous = tree(base)
    expected_state = tree(base / "world/story/state")
    expected_ledger = json.loads(expected_state.pop("ledger.json"))
    expected_sheets = tree(base / "world/worldbuilding/characters")
    for passes in (("world",), ("resident",), ("story",), ("world", "story")):
        subset = tmp_path / "-".join(passes)
        result, calls = run(subset, passes, base)
        assert calls and result["passes"] == list(passes) and result["reuse"] == str(base)
        state = tree(subset / "world/story/state")
        assert json.loads(state.pop("ledger.json")) == expected_ledger
        assert state == expected_state
        assert tree(subset / "world/worldbuilding/characters") == expected_sheets
        for n in (1, 2):
            summary_path = Path("runs") / f"episode-{n:03d}-day" / "episode/chronicler-summary.json"
            summary = replay._read_json(subset / summary_path)
            source_summary = replay._read_json(base / summary_path)
            archived_summary = replay._read_json(
                subset / "world/story/archive" / f"episode-{n:03d}" / "chronicler-summary.json"
            )
            assert summary["episode_digest"] == f"Ripples rose under the dock, passage {n}."
            if "world" not in passes:
                for key in ("world_entry_checks", "world_code_fades"):
                    assert summary[key] == archived_summary[key] == source_summary[key]
            assert summary["set_aside"] == archived_summary["set_aside"] == {
                "world_record": diagnostics(n, "world_record", "world" in passes),
                "world_growth": diagnostics(n, "world_growth", "world" in passes),
                "resident_growth": {"cat": diagnostics(n, "resident_growth", "resident" in passes)},
            }
            ledger_path = (subset / "runs" / f"episode-{n:03d}-day" /
                           "episode/chronicler/chronicler-preview/state/ledger.json")
            ledger = replay._read_json(ledger_path)
            assert "Triage sentinel" not in json.dumps(ledger)
            resident_history = ledger["continuity"]["residents"]["cat"]["episodes"]
            assert [episode["episode"] for episode in resident_history] == list(range(1, n + 1))
    assert tree(base) == previous
    original_bytes = tree(pilot)
    pilot_reuse = tmp_path / "pilot-reuse"
    result, calls = run(pilot_reuse, ("world",), reuse_pilot=True)
    assert result["reuse_pilot"] and calls
    assert all(".world" in label for label in calls)
    assert tree(pilot) == original_bytes
    with pytest.raises(ValueError, match="mutually exclusive"):
        run(tmp_path / "two-sources", ("world",), base, reuse_pilot=True)

    bad = tmp_path / "bad"
    other_mode = "situated_knowledge" if replay.config.perspective_mode() == "multinatural" else "multinatural"
    with monkeypatch.context() as m:
        m.setattr(replay.config, "perspective_mode", lambda: other_mode)
        with pytest.raises(ValueError, match="current perspective mode"):
            replay.chronicle(pilot, bad, [1, 2], dry_run=False, passes=["world"], reuse=base,
                             caller_factory=lambda: pytest.fail("preflight should reject the perspective mismatch"))
    summary = base / "runs/episode-002-day/episode/chronicler-summary.json"
    summary.unlink()
    with pytest.raises(ValueError, match="Cannot reuse episode 2"):
        replay.chronicle(pilot, bad, [1, 2], dry_run=False, passes=["world"], reuse=base,
                         caller_factory=lambda: pytest.fail("preflight should run before constructing a caller"))
    assert not bad.exists()



@pytest.mark.parametrize("command", ["chronicle", "divine", "narrate", "swap"])
def test_live_replay_is_blocked_before_opening_the_pilot(tmp_path, monkeypatch, command):
    (tmp_path / "block-text.toml").write_text("PENDING-GEMINI", encoding="utf-8")
    monkeypatch.setattr(replay.vctx, "PROMPTS", tmp_path)

    def forbidden():
        pytest.fail("caller constructed despite unfinished prompts")

    missing, out = tmp_path / "missing", tmp_path / "out"
    calls = {
        "chronicle": lambda: replay.chronicle(missing, out, [1], dry_run=False, caller_factory=forbidden),
        "divine": lambda: replay.divine(missing, out, [1], dry_run=False, caller_factory=forbidden, settings={}),
        "narrate": lambda: replay.narrate(missing, out, 1),
        "swap": lambda: replay.swap(missing, out, 1, "story"),
    }
    with pytest.raises(RuntimeError, match="PENDING-GEMINI.*block-text.toml"):
        calls[command]()
    assert not out.exists()


def test_chronicle_cli_dry_run_assembles_saved_pilot_with_unfinished_prompt_labels(tmp_path, monkeypatch):
    from test_venus_chronicler import _copy_world_sandbox, _stage_structured_maps, _synthetic_episode_dir
    from test_world_passes import run, scripted

    root = tmp_path / "private" / "pilot" / "saved"
    wb, story = _copy_world_sandbox(root / "world")
    _stage_structured_maps(wb)
    run_dir = root / "runs" / "episode-001-day"
    synthetic, div = _synthetic_episode_dir(run_dir, wb)
    ep_dir = run_dir / "episode"
    synthetic.rename(ep_dir)
    write(run_dir / "diviner" / "divination.json", json.dumps(div))
    assert run((wb, story, ep_dir, div), scripted())["validation"]["passed"]
    write(root / "pilot.json", json.dumps({"episodes": [1]}))
    original = tree(root)

    def forbidden(*args, **kwargs):
        pytest.fail("caller constructed during dry run")

    revision = replay._git_revision()
    shutil.copyfile(replay.config.REPO / "config.toml", tmp_path / "config.toml")
    monkeypatch.setattr(replay.config, "REPO", tmp_path)
    monkeypatch.setattr(replay, "_git_revision", lambda: revision)
    monkeypatch.setattr(replay.chronicler, "_default_ollama_caller", forbidden)
    prompts = tmp_path / "prompts"
    shutil.copytree(replay.vctx.PROMPTS, prompts)
    (prompts / "unfinished.md").write_text("PENDING-GEMINI", encoding="utf-8")
    monkeypatch.setattr(replay.vctx, "PROMPTS", prompts)
    assert replay.main(["chronicle", "--pilot", "saved", "--name", "preview", "--dry-run"]) == 0
    out = tmp_path / "private" / "replays" / "preview"
    assert json.loads((out / "replay.json").read_text(encoding="utf-8"))["results"][0]["status"] == "dry_run"
    chron = out / "runs" / run_dir.name / "episode" / "chronicler"
    for role in ("record", "growth"):
        stem = f"chronicler-{role}-world"
        assert next(iter(json.loads((chron / f"{stem}-schema.json").read_text(encoding="utf-8"))["properties"])) == "set_aside"
        assert (chron / f"{stem}-prompt.txt").is_file()
    assert tree(root) == original

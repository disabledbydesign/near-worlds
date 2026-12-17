"""Replay saved episodes through the current chronicler on an isolated world."""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import time
import tempfile
from pathlib import Path

import config
import venus_chronicler as chronicler
import venus_currents as currents
import venus_diviner as diviner
import venus_narrator as narrator
import venus_pilot as pilot


def _inside(path, root):
    path, root = Path(path).resolve(), Path(root).resolve()
    if not path.is_relative_to(root):
        raise ValueError(f"Path outside allowed directory: {path}")
    return path


def _check_tree(root):
    for path in [root, *root.rglob('*')]:
        if path.is_symlink() or (hasattr(path, 'is_junction') and path.is_junction()):
            raise ValueError(f"Links are not allowed: {path}")


def rebuild_world(pilot_dir, dest, before_episode):
    """Copy the pilot world and undo applied episodes, newest first."""
    pilot_dir, dest = Path(pilot_dir).resolve(), Path(dest).resolve()
    source = pilot_dir / 'world'
    if dest.is_relative_to(pilot_dir) or pilot_dir.is_relative_to(dest):
        raise ValueError('Source and destination must not overlap')
    if not isinstance(before_episode, int) or isinstance(before_episode, bool) or before_episode < 1:
        raise ValueError('before_episode must be a positive integer')
    _check_tree(source)
    last = chronicler.next_episode_number(source / 'story') - 1
    if before_episode > last + 1:
        raise ValueError('Requested episode is beyond the last applied episode')
    shutil.copytree(source, dest)
    story, wb = dest / 'story', dest / 'worldbuilding'
    for number in range(last, before_episode - 1, -1):
        archive = story / 'archive' / f'episode-{number:03d}'
        before = archive / 'before'
        manifest_path = before / 'manifest.json'
        if not manifest_path.is_file():
            raise FileNotFoundError(f'Missing snapshot manifest for episode {number}: {manifest_path}')
        manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
        if manifest.get('episode') != number:
            raise ValueError(f'Wrong episode in snapshot manifest: {manifest_path}')
        for item in manifest['files']:
            root_name = item['root']
            if root_name not in ('story', 'worldbuilding'):
                raise ValueError(f'Invalid snapshot root: {root_name}')
            target = _inside((story if root_name == 'story' else wb) / item['rel_path'], story if root_name == 'story' else wb)
            if item['existed_before']:
                snapshot = _inside(before / root_name / item['rel_path'], before / root_name)
                if not snapshot.is_file():
                    raise FileNotFoundError(f'Missing snapshot file for episode {number}: {snapshot}')
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(snapshot, target)
            elif target.exists():
                target.unlink()
        if manifest['created_memory_file']:
            (story / 'memories' / f'episode-{number:03d}.jsonl').unlink(missing_ok=True)
        shutil.rmtree(archive)
    actual = chronicler.next_episode_number(story)
    if actual != before_episode:
        raise RuntimeError(f'Rebuilt world expects episode {actual}, not {before_episode}')


def _git_revision():
    def git(*args):
        return subprocess.check_output(['git', '-C', str(config.REPO), *args], text=True, stderr=subprocess.PIPE).strip()
    return {'commit': git('rev-parse', 'HEAD'), 'dirty': bool(git('status', '--porcelain', '--untracked-files=normal'))}


def _runs(pilot_dir, episodes):
    data = json.loads((pilot_dir / 'pilot.json').read_text(encoding='utf-8'))
    available = data['episodes']
    if not episodes or any(not isinstance(n, int) or isinstance(n, bool) for n in episodes):
        raise ValueError('Episodes must be a non-empty list of episode numbers')
    if episodes != list(range(episodes[0], episodes[-1] + 1)):
        raise ValueError('Episodes must be consecutive and in ascending order')
    runs = []
    for n in episodes:
        if n not in available:
            raise ValueError(f'Episode {n} is not an applied pilot episode')
        matches = [p for p in (pilot_dir / 'runs').glob(f'episode-{n:03d}-*') if p.is_dir() and '-dry-run-' not in p.name]
        if len(matches) != 1:
            raise ValueError(f'Expected one run for episode {n}, found {len(matches)}')
        _check_tree(matches[0])
        runs.append(matches[0])
    return runs


def chronicle(pilot_dir, out_dir, episodes, *, dry_run, caller_factory, settings=None):
    """Replay consecutive episodes, stopping at the first hold or preview.

    An episode that applied with contained failures (a call's own changes dropped, its
    failure dossier written) does not stop the chain.
    """
    pilot_dir, out_dir = Path(pilot_dir).resolve(), Path(out_dir).resolve()
    if out_dir.is_relative_to(pilot_dir) or pilot_dir.is_relative_to(out_dir):
        raise ValueError('Source and destination must not overlap')
    if out_dir.exists() and (not out_dir.is_dir() or any(out_dir.iterdir())):
        raise ValueError('Replay output directory is not empty')
    episodes = list(episodes)
    runs = _runs(pilot_dir, episodes)
    if not dry_run:
        _inside(config.embedding_settings()['cache_dir'], config.REPO / 'private')
    out_dir.mkdir(parents=True, exist_ok=True)
    metadata = {'source_pilot': str(pilot_dir), 'episodes': episodes, 'git': _git_revision(), 'dry_run': dry_run,
                'perspective_mode': config.perspective_mode(), 'settings': settings or {}, 'results': []}
    def save():
        (out_dir / 'replay.json').write_text(json.dumps(metadata, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    try:
        rebuild_world(pilot_dir, out_dir / 'world', episodes[0])
        for number, run in zip(episodes, runs):
            started = time.monotonic()
            entry = {'episode': number, 'status': 'held', 'seconds': None, 'error': None}
            metadata['results'].append(entry)
            try:
                story = out_dir / 'world' / 'story'
                chronicler.check_mode_change(story, confirm_mode_change=False)
                ep_dir = out_dir / 'runs' / run.name / 'episode'
                ep_dir.parent.mkdir(parents=True, exist_ok=True)
                shutil.copytree(run / 'episode', ep_dir, ignore=shutil.ignore_patterns('chronicler', 'chronicler-summary.json'))
                div = json.loads((run / 'diviner' / 'divination.json').read_text(encoding='utf-8'))
                result = chronicler.run_chronicler(ep_dir=ep_dir, divination=div, worldbuilding=out_dir / 'world' / 'worldbuilding', story_dir=story, apply=not dry_run, dry_run=dry_run, no_embed=True, caller=None if dry_run else caller_factory(), confirm_mode_change=False)
                if dry_run:
                    entry['status'] = 'dry_run'
                elif isinstance(result, dict) and result.get('mode') == 'applied' and result.get('validation', {}).get('passed'):
                    contained = result.get('contained_failures') or []
                    entry['status'] = 'applied_with_contained_failures' if contained else 'applied'
                    if contained:
                        # Each contained call dropped only its own changes; the chain goes on.
                        entry['contained_failures'] = [{k: item.get(k) for k in ('label', 'dropped', 'dossier', 'errors')} for item in contained]
                else:
                    entry['error'] = 'Chronicler held the episode'
            except Exception as exc:
                entry['error'] = f'{type(exc).__name__}: {exc}'
            finally:
                entry['seconds'] = round(time.monotonic() - started, 3)
                save()
            if entry['status'] not in ('applied', 'applied_with_contained_failures'):
                break
    finally:
        save()
    return metadata


def parse_messages(text):
    pattern = re.compile(r"(?:\A|\n\n)===== (system|user|assistant) =====\n")
    matches = list(pattern.finditer(text))
    if not matches or matches[0].start() != 0 or not text.endswith("\n"):
        raise ValueError('Invalid saved model input format')
    messages = [{'role': m.group(1), 'content': text[m.end():matches[i + 1].start() if i + 1 < len(matches) else -1]}
                for i, m in enumerate(matches)]
    if currents.model_input_text(messages) != text:
        raise ValueError('Ambiguous saved model input format')
    return messages


def parse_diff(diff):
    groups, filename, previous, current = [], None, None, None
    def finish():
        nonlocal current
        if current is not None:
            groups.append(current)
            current = None
    for line in diff.splitlines():
        if line.startswith('+++ b/'):
            filename = line[6:]
        elif line.startswith('@@ '):
            finish()
            previous = None
        elif line.startswith(('diff --git ', '--- ', '+++ ')):
            finish()
        elif line.startswith(' '):
            finish()
            previous = line[1:]
        elif line.startswith(('-', '+')) and filename:
            if current is None:
                current = {'file': filename, 'removed': [], 'added': [], 'anchor': previous}
            current['removed' if line[0] == '-' else 'added'].append(line[1:])
        elif line.startswith('\\ No newline'):
            continue
    finish()
    return groups


def apply_hunks(messages, groups):
    messages = [dict(m) for m in messages]
    report = []
    for group in groups:
        removed, added = group['removed'], group['added']
        sought = removed if removed else [group['anchor']]
        if sought == [None]:
            raise ValueError(f"Addition in {group['file']} has no preceding context anchor")
        lines = [m['content'].split('\n') for m in messages]
        locations = [[(i, j) for i, row in enumerate(lines) for j, line in enumerate(row) if line == needle] for needle in sought]
        counts = [len(x) for x in locations]
        if all(n == 0 for n in counts):
            status = 'skipped'
        elif any(n != 1 for n in counts):
            raise ValueError(f"Partial or duplicate match in {group['file']}: {counts}")
        else:
            start = locations[0][0]
            if removed:
                if any(locations[j][0] != (start[0], start[1] + j) for j in range(len(removed))):
                    raise ValueError(f"Removed lines are not a contiguous block in {group['file']}")
                lines[start[0]][start[1]:start[1] + len(removed)] = added
            else:
                lines[start[0]][start[1] + 1:start[1] + 1] = added
            for message, row in zip(messages, lines):
                message['content'] = '\n'.join(row)
            status = 'applied'
        report.append({'file': group['file'], 'first_removed_line': removed[0] if removed else None, 'status': status})
    return messages, report


def _write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def swap(pilot_dir, out_dir, episode, role, *, round_num=None, base='HEAD', target=None, dry_run=False, repeat=1):
    pilot_dir, out_dir = Path(pilot_dir).resolve(), Path(out_dir).resolve()
    if out_dir.is_relative_to(pilot_dir) or pilot_dir.is_relative_to(out_dir):
        raise ValueError('Source and destination must not overlap')
    if repeat < 1 or (role == 'first_contact' and (round_num is None or round_num < 1)) or (role != 'first_contact' and round_num is not None):
        raise ValueError('Use a positive repeat and specify a positive round only for first_contact')
    run = _runs(pilot_dir, [episode])[0]
    if role == 'diviner':
        source, reply = run / 'diviner/model-input.txt', run / 'diviner/raw-response.json'
    elif role == 'story':
        source, reply = run / 'episode/chronicler/chronicler-story-prompt-verbatim.txt', run / 'episode/chronicler/chronicler-story-reply.json'
    elif role == 'first_contact':
        source = run / f'episode/narrator-first-contact-r{round_num}-input.txt'
        reply = run / f'episode/narrator-first-contact-r{round_num}-reply.txt'
    else:
        raise ValueError('Unknown role')
    original = source.read_text(encoding='utf-8')
    messages = ([{'role': 'system', 'content': original.strip()}, {'role': 'user', 'content': f'Write the full multi-paragraph story of Episode {episode} as JSON.'}]
                if role == 'story' else parse_messages(original))
    if base.startswith('-') or (target and target.startswith('-')):
        raise ValueError('Git revisions must not be options')
    command = ['git', '-C', str(config.REPO), 'diff', '--no-ext-diff', '--no-color', base]
    if target:
        command.append(target)
    diff = subprocess.check_output([*command, '--', 'prompts/'], text=True, encoding='utf-8', stderr=subprocess.PIPE)
    messages, report = apply_hunks(messages, parse_diff(diff))
    if out_dir.exists() and (not out_dir.is_dir() or any(out_dir.iterdir())):
        raise ValueError('Replay output directory is not empty')
    out_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, out_dir / 'original-input.txt')
    shutil.copy2(reply, out_dir / ('original-reply' + reply.suffix))
    (out_dir / 'model-input.txt').write_text(currents.model_input_text(messages), encoding='utf-8')
    _write_json(out_dir / 'swap-report.json', report)
    settings = {'model': 'gemma4:26b', 'num_ctx': pilot.NUM_CTX, 'temperature': 0.5 if role == 'story' else 0.8, 'think': False,
                'role': role, 'episode': episode, 'round': round_num, 'base': base, 'target': target, 'repeat': repeat, 'dry_run': dry_run, 'git': _git_revision()}
    _write_json(out_dir / 'settings.json', settings)
    if not any(h['status'] == 'applied' for h in report):
        raise ValueError('No prompt hunks applied; refusing model call')
    if role == 'diviner':
        with tempfile.TemporaryDirectory(dir=out_dir) as temporary:
            world = Path(temporary) / 'world'
            rebuild_world(pilot_dir, world, episode)
            seed = diviner.seed_text(world / 'worldbuilding/seed.md')
            schema = diviner.build_schema(diviner.seed_places(seed))
    elif role == 'story':
        schema = chronicler.story_chronicler_schema()
    else:
        ep = json.loads((run / 'episode/episode.json').read_text(encoding='utf-8'))
        rounds = [r for r in ep['rounds'] if r['round'] == round_num]
        if len(rounds) != 1 or not isinstance(rounds[0].get('notices'), dict):
            raise ValueError('Cannot reconstruct first-contact catches for this round')
        catches = []
        prompt = parse_messages(original)[1]['content']
        for resident, notices in rounds[0]['notices'].items():
            for notice in notices:
                if not all(isinstance(notice.get(k), str) and notice[k] for k in ('happening', 'caught', 'source_text')) or notice['caught'] not in ('full', 'edge'):
                    raise ValueError('Cannot reconstruct first-contact catches exactly')
                # The notice place can be a neighbouring source, not the resident's
                # location. Recover the actual location from the verbatim call and
                # validate it against the saved round instead of guessing.
                marker = re.compile(r'^### ' + re.escape(resident) + r' \([^\n]*\)\nPlace: ([^\n]+)\nHappening: ' + re.escape(notice['happening']) + r'\nStrength: ' + re.escape(notice['caught']) + r'\nCaught text: ' + re.escape(notice['source_text']) + r'(?=\n)', re.MULTILINE)
                matches = list(marker.finditer(prompt))
                if len(matches) != 1:
                    raise ValueError('Cannot reconstruct first-contact catch location exactly')
                catches.append({'resident': resident, 'place': matches[0].group(1), 'happening': notice['happening'], 'strength': notice['caught'], 'text': notice['source_text']})
        if not catches:
            raise ValueError('No saved first-contact catches')
        schema = narrator.first_contact_schema(catches)
    if not dry_run:
        caller = narrator._default_ollama_caller(settings['model'], settings['num_ctx'], settings['temperature'], settings['think'])
        for k in range(1, repeat + 1):
            _write_json(out_dir / f'reply-{k}.json', caller(role, messages, schema))
    return report


def narrate(pilot_dir, out_dir, episode, *, dry_run=False):
    pilot_dir, out_dir = Path(pilot_dir).resolve(), Path(out_dir).resolve()
    if out_dir.is_relative_to(pilot_dir) or pilot_dir.is_relative_to(out_dir):
        raise ValueError('Source and destination must not overlap')
    run = _runs(pilot_dir, [episode])[0]
    if out_dir.exists() and (not out_dir.is_dir() or any(out_dir.iterdir())):
        raise ValueError('Replay output directory is not empty')
    saved = json.loads((run / 'episode/episode.json').read_text(encoding='utf-8'))
    packet = json.loads((run / 'currents/input.json').read_text(encoding='utf-8'))
    div = json.loads((run / 'diviner/divination.json').read_text(encoding='utf-8'))
    check = run / 'diviner/continuity-check-diviner.json'
    settings = {'model': 'gemma4:26b', 'num_ctx': pilot.NUM_CTX, 'temperature': 0.8, 'continuity_temperature': 0.2, 'think': False, 'no_embed': True}
    meta = {'episode': episode, 'seed': saved['dice_seed'], 'tired': bool(packet.get('late_night')), 'git': _git_revision(), 'settings': settings, 'status': 'held', 'seconds': None, 'error': None}
    out_dir.mkdir(parents=True, exist_ok=True)
    start = time.monotonic()
    try:
        rebuild_world(pilot_dir, out_dir / 'world', episode)
        ep_dir = out_dir / 'runs' / run.name / 'episode'
        narrator.run_episode(divination=div, source_label=str(run / 'diviner'), episode_num=episode, seed=meta['seed'], tired=meta['tired'],
            worldbuilding=out_dir / 'world/worldbuilding', story_dir=out_dir / 'world/story', out_dir=ep_dir, dry_run=dry_run, no_embed=True,
            caller=None if dry_run else narrator._default_ollama_caller('gemma4:26b', pilot.NUM_CTX, 0.8, False),
            continuity_caller=None if dry_run else narrator._default_ollama_caller('gemma4:26b', pilot.NUM_CTX, 0.2, False),
            diviner_check=json.loads(check.read_text(encoding='utf-8')) if check.exists() else None,
            diagnostics_root=out_dir / 'diagnostics', confirm_mode_change=False)
        meta['status'] = 'dry_run' if dry_run else 'completed'
    except Exception as exc:
        meta['error'] = f'{type(exc).__name__}: {exc}'
    finally:
        meta['seconds'] = round(time.monotonic() - start, 3)
        _write_json(out_dir / 'narrate.json', meta)
    return meta


def _episode_range(value):
    match = re.fullmatch(r'(\d+)(?:-(\d+))?', value)
    if not match:
        raise argparse.ArgumentTypeError('Use an episode number or range such as 1-5')
    first, last = int(match[1]), int(match[2] or match[1])
    if first < 1 or last < first:
        raise argparse.ArgumentTypeError('Episode range must be positive and ascending')
    return list(range(first, last + 1))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    p = sub.add_parser('chronicle', help='replay the chronicler')
    p.add_argument('--pilot', required=True)
    p.add_argument('--name', required=True)
    p.add_argument('--episodes', type=_episode_range)
    p.add_argument('--dry-run', action='store_true')
    p.add_argument('--model', default='gemma4:26b')
    p.add_argument('--num-ctx', type=int, default=65536)
    p.add_argument('--temperature', type=float, default=0.5)
    s = sub.add_parser('swap', help='replay a saved model input with prompt edits')
    s.add_argument('--pilot', required=True)
    s.add_argument('--episode', type=int, required=True)
    s.add_argument('--role', choices=['diviner', 'story', 'first_contact'], required=True)
    s.add_argument('--round', type=int)
    s.add_argument('--name', required=True)
    s.add_argument('--base', default='HEAD')
    s.add_argument('--target')
    s.add_argument('--dry-run', action='store_true')
    s.add_argument('--repeat', type=int, default=1)
    n = sub.add_parser('narrate', help='replay an episode narrator')
    n.add_argument('--pilot', required=True)
    n.add_argument('--episode', type=int, required=True)
    n.add_argument('--name', required=True)
    n.add_argument('--dry-run', action='store_true')
    args = parser.parse_args(argv)
    try:
        private = (config.REPO / 'private').resolve()
        pilot = _inside(private / 'pilot' / args.pilot, private)
        output = _inside(private / 'replays' / args.name, private)
        _inside(pilot, private / 'pilot')
        _inside(output, private / 'replays')
        if pilot == (private / 'pilot').resolve() or output == (private / 'replays').resolve():
            raise ValueError('Pilot and replay names must identify individual folders')
        if args.command == 'swap':
            suffix = f"ep{args.episode:03d}-{args.role}" + (f"-r{args.round}" if args.round is not None else '')
            destination = _inside(output / suffix, private / 'replays')
            report = swap(pilot, destination, args.episode, args.role, round_num=args.round, base=args.base, target=args.target, dry_run=args.dry_run, repeat=args.repeat)
            print(f"Swap: {sum(h['status'] == 'applied' for h in report)} applied, {sum(h['status'] == 'skipped' for h in report)} skipped; output: {destination}")
            return 0
        if args.command == 'narrate':
            result = narrate(pilot, output, args.episode, dry_run=args.dry_run)
            print(f"Narrate: {result['status']}; output: {output}")
            if result['error']:
                print(result['error'])
            return 1 if result['status'] == 'held' else 0
        episodes = args.episodes or json.loads((pilot / 'pilot.json').read_text(encoding='utf-8'))['episodes']
        result = chronicle(pilot, output, episodes, dry_run=args.dry_run,
                           settings={'model': args.model, 'num_ctx': args.num_ctx, 'temperature': args.temperature}, caller_factory=lambda: chronicler._default_ollama_caller(args.model, args.num_ctx, args.temperature, False))
        print(f"Replay: {len(result['results'])} episode(s); output: {output}")
        for r in result['results']:
            for item in r.get('contained_failures') or []:
                print(f"  Episode {r['episode']}: contained failure in {item['label']} (dropped {item['dropped']}; dossier {item['dossier']})")
            if r['status'] == 'held':
                print(f"  Episode {r['episode']}: held: {r['error']}")
        return 1 if any(r['status'] == 'held' for r in result['results']) else 0
    except (ValueError, OSError, RuntimeError, subprocess.SubprocessError) as exc:
        parser.exit(2, f'Error: {exc}\n')


if __name__ == '__main__':
    raise SystemExit(main())

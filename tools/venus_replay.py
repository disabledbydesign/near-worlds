"""Replay saved Currents packets, saved model inputs, or episode stages on an isolated world."""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import time
import tempfile
from contextlib import ExitStack
from pathlib import Path

import config
import venus_cast as vcast
import venus_chronicler as chronicler
import venus_carry as carry
import venus_context as vctx
import venus_currents as currents
import venus_diviner as diviner
import venus_dice as vdice
import venus_narrator as narrator
import venus_pilot as pilot
import venus_links as vlinks
import venus_relationships as vrel
import venus_places as vplaces
from venus_world_passes import PRESENCE_LABEL

# The Diviner's context size in a live pilot run (venus_pilot.run_diviner).
DIVINER_NUM_CTX = pilot.NUM_CTX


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


CHRONICLE_PASSES = ("world", "places", "resident", "story")
APPLIED = ("applied", "applied_with_contained_failures")


def _read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _reused_episodes(reuse, pilot_dir, episodes, runs, skipped, *, reuse_pilot=False):
    """Load each skipped pass's applied state before any live work starts."""
    try:
        meta = _read_json(_inside(reuse / ("pilot.json" if reuse_pilot else "replay.json"), reuse))
        if "perspective_mode" in meta and meta["perspective_mode"] != config.perspective_mode():
            raise ValueError("Reuse needs an applied source in the current perspective mode")
        if reuse_pilot:
            applied = set(meta["episodes"])
        else:
            if (meta.get("dry_run") is not False or Path(meta["source_pilot"]).resolve() != pilot_dir
                    or meta["episodes"][:len(episodes)] != episodes):
                raise ValueError("Reuse needs an applied replay of the same pilot starting at the same episode")
            applied = {item["episode"] for item in meta["results"] if item["status"] in APPLIED}
    except (KeyError, TypeError, OSError, ValueError) as exc:
        raise ValueError(f"Cannot open reuse source {reuse.name}: {exc}") from exc

    def load_episode(number, run):
        archived = _inside(reuse / "world" / "story" / "archive" / f"episode-{number:03d}", reuse)
        if number not in applied:
            raise ValueError("No applied result")
        state_source = _inside(reuse / "runs" / run.name / "episode", reuse)
        _check_tree(state_source)
        _check_tree(archived)
        if _read_json(state_source / "episode.json")["episode"] != number:
            raise ValueError("Saved episode.json belongs to another episode")
        for name in ("episode.json", "memory-records.jsonl"):
            original, saved = run / "episode" / name, state_source / name
            if original.exists() != saved.exists() or (original.exists() and original.read_bytes() != saved.read_bytes()):
                raise ValueError(f"Saved {name} does not match the pilot")
        summary = _read_json(state_source / "chronicler-summary.json")
        arch_summary = _read_json(_inside(archived / "chronicler-summary.json", reuse))
        if (summary["mode"] != "applied" or summary["episode"] != number or arch_summary["episode"] != number
                or not summary["validation"]["passed"] or not arch_summary["validation"]["passed"]):
            raise ValueError("Chronicler did not apply the saved result")
        if reuse_pilot and arch_summary.get("world_state") != summary["world_state"]:
            raise ValueError("Archived world state does not match the applied summary")
        manifest = _read_json(_inside(archived / "before" / "manifest.json", reuse))
        if manifest["episode"] != number:
            raise ValueError("Saved archive manifest belongs to another episode")

        chron_dir = state_source / "chronicler"
        preview = chron_dir / "chronicler-preview"
        ledger = _read_json(preview / "state" / "ledger.json")
        if ledger["last_episode"] != number or ledger["world_state"] != summary["world_state"]:
            raise ValueError("Saved ledger does not match the applied summary")
        if "perspective_mode" in ledger and ledger["perspective_mode"] != config.perspective_mode():
            raise ValueError("Saved ledger uses a different perspective mode")
        scopes = ledger["cap_monitor"]["scopes"]
        if not isinstance(scopes, dict):
            raise ValueError("Saved cap monitor is invalid")

        result = {}
        prefixes = {
            "resident": ("chronicler-record-resident-", "chronicler-resident-", "chronicler-growth-resident-",
                         "chronicler-consolidate-"),
            "world": ("chronicler-record-world-", "chronicler-growth-world-"),
            "places": ("chronicler-places-",),
            "story": ("chronicler-story-", "storyteller-"),
        }
        failure_prefixes = {"world": "world_", "places": "places", "resident": "resident_", "story": "story"}
        for group in skipped:
            result[group] = {
                "summary": summary,
                "ledger": ledger,
                "artifacts": {
                    p.name: p.read_bytes() for p in chron_dir.iterdir()
                    if p.is_file() and p.name.startswith(prefixes[group])
                },
                "contained_failures": [
                    failure for failure in summary.get("contained_failures", [])
                    if failure["scope"].startswith(failure_prefixes[group])
                ],
            }
        if "world" in skipped:
            if (not {"world_record_reply", "world_reply", "proposals"}.issubset(summary)
                    or not {"active_deep_signal", "pending_deep_reply"}.issubset(ledger)
                    or "world" not in ledger["continuity"]):
                raise ValueError("Saved world state or replies are incomplete")
            result["world"]["world_md"] = (preview / "state" / "world.md").read_text(encoding="utf-8")
        if "story" in skipped and ("story_reply" not in summary or not isinstance(summary["episode_digest"], str)):
            raise ValueError("Saved Storyteller outcome is missing")
        if "resident" in skipped:
            if (not {"resident_overview", "resident_replies", "resident_record_replies"}.issubset(summary)
                    or "residents" not in ledger or "residents" not in ledger["continuity"]):
                raise ValueError("Saved resident state or replies are incomplete")
            written_sheets = [Path(item["rel_path"]) for item in manifest["files"]
                              if item["root"] == "worldbuilding"]
            written_resident_states = [Path(item["rel_path"]) for item in manifest["files"]
                                       if item["root"] == "story" and item["rel_path"].startswith("state/")
                                       and item["rel_path"] not in ("state/ledger.json", "state/world.md", vplaces.STATE_PATH, vlinks.STATE_PATH, vrel.STATE_PATH)]
            if any(p.parent != Path("characters") or p.suffix != ".toml" for p in written_sheets):
                raise ValueError("Saved archive contains unexplained worldbuilding changes")
            if any(p.parent != Path("state") or p.suffix != ".md" for p in written_resident_states):
                raise ValueError("Saved archive contains unexplained resident state changes")
            result["resident"].update(
                character_tomls={p.stem: (preview / p).read_text(encoding="utf-8") for p in written_sheets},
                resident_md={p.stem: (preview / p).read_text(encoding="utf-8") for p in written_resident_states},
                evolution_events=[
                    record for record in evolution
                    if record.get("episode") == number and record.get("resident")
                ],
            )
        return result

    evolution = []
    if "resident" in skipped:
        evolution_path = _inside(reuse / "world" / "story" / "archive" / "evolution-log.jsonl", reuse)
        if evolution_path.is_file():
            evolution = [json.loads(line) for line in evolution_path.read_text(encoding="utf-8").splitlines() if line.strip()]

    saved = {}
    for number, run in zip(episodes, runs):
        try:
            saved[number] = load_episode(number, run)
        except (KeyError, TypeError, OSError, ValueError) as exc:
            raise ValueError(f"Cannot reuse episode {number}: {exc}") from exc
    return saved


def chronicle(pilot_dir, out_dir, episodes, *, dry_run, caller_factory, settings=None,
              passes=CHRONICLE_PASSES, reuse=None, reuse_pilot=False, embed_world_entries=False):
    """Replay consecutive episodes, stopping at the first hold.

    An episode that applied with contained failures (a call's own changes dropped, its
    failure dossier written) does not stop the chain. Dry runs preview each
    episode against its original starting state.
    """
    if not dry_run:
        vctx.require_ready_prompts()
    pilot_dir, out_dir = Path(pilot_dir).resolve(), Path(out_dir).resolve()
    if out_dir.is_relative_to(pilot_dir) or pilot_dir.is_relative_to(out_dir):
        raise ValueError('Source and destination must not overlap')
    if out_dir.exists() and (not out_dir.is_dir() or any(out_dir.iterdir())):
        raise ValueError('Replay output directory is not empty')
    episodes = list(episodes)
    runs = _runs(pilot_dir, episodes)
    passes = tuple(passes)
    if (not passes or not set(passes).issubset(CHRONICLE_PASSES) or len(set(passes)) != len(passes)):
        raise ValueError("Passes must be a nonempty selection from world, places, resident, story, without duplicates")
    passes = [group for group in CHRONICLE_PASSES if group in passes]
    skipped = [group for group in CHRONICLE_PASSES if group not in passes]
    if reuse is not None and reuse_pilot:
        raise ValueError("--reuse and --reuse-pilot are mutually exclusive")
    if bool(skipped) != (reuse is not None or reuse_pilot):
        raise ValueError("A selective chronicle replay requires --reuse or --reuse-pilot, and a full replay does not use either")
    reused = {}
    if reuse_pilot:
        reused = _reused_episodes(pilot_dir, pilot_dir, episodes, runs, skipped, reuse_pilot=True)
    elif reuse is not None:
        reuse = Path(reuse).resolve()
        if out_dir.is_relative_to(reuse) or reuse.is_relative_to(out_dir):
            raise ValueError("Reuse and destination must not overlap")
        reused = _reused_episodes(reuse, pilot_dir, episodes, runs, skipped)
    if not dry_run:
        _inside(config.embedding_settings()['cache_dir'], config.REPO / 'private')
    out_dir.mkdir(parents=True, exist_ok=True)
    metadata = {'source_pilot': str(pilot_dir), 'episodes': episodes, 'git': _git_revision(), 'dry_run': dry_run,
                'perspective_mode': config.perspective_mode(), 'settings': settings or {}, 'passes': passes,
                'reuse': str(reuse) if reuse is not None else None,
                'reuse_pilot': reuse_pilot,
                'embed_world_entries': embed_world_entries, 'results': []}
    def save():
        (out_dir / 'replay.json').write_text(json.dumps(metadata, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    try:
        rebuild_world(pilot_dir, out_dir / 'world', episodes[0])
        for number, run in zip(episodes, runs):
            started = time.monotonic()
            entry = {'episode': number, 'status': 'held', 'seconds': None, 'error': None}
            metadata['results'].append(entry)
            try:
                with ExitStack() as preview:
                    world = out_dir / 'world'
                    if dry_run and number != episodes[0]:
                        # A model-free preview cannot advance the replay's ledger.
                        world = Path(preview.enter_context(tempfile.TemporaryDirectory(dir=out_dir))) / 'world'
                        rebuild_world(pilot_dir, world, number)
                    story = world / 'story'
                    chronicler.check_mode_change(story, confirm_mode_change=False)
                    ep_dir = out_dir / 'runs' / run.name / 'episode'
                    ep_dir.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copytree(run / 'episode', ep_dir, ignore=shutil.ignore_patterns('chronicler', 'chronicler-summary.json'))
                    div = json.loads((run / 'diviner' / 'divination.json').read_text(encoding='utf-8'))
                    reuse_options = {'reuse': reused[number]} if reused else {}
                    result = chronicler.run_chronicler(
                        ep_dir=ep_dir, divination=div, worldbuilding=world / 'worldbuilding',
                        story_dir=story, apply=not dry_run, dry_run=dry_run, no_embed=True,
                        embed_world_entries=embed_world_entries,
                        caller=None if dry_run else caller_factory(), confirm_mode_change=False, **reuse_options,
                        diviner_run=run / 'diviner' / 'run.json',
                    )
                if dry_run:
                    entry['status'] = 'dry_run'
                    if 'world' in passes:
                        entry['presence_check'] = ('prepared' if PRESENCE_LABEL in result.get('world_prompt_chars', {})
                                                   else 'skipped')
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
            if entry['status'] not in (*APPLIED, 'dry_run'):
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


def _currents_comparison(original, reading):
    lines = ['# Currents comparison']
    for heading, version in (('Original', original), ('New', reading)):
        lines.extend(('', f'## {heading}', ''))
        if version is None:
            lines.append('(No reading saved.)')
        elif not version.get('venus_currents'):
            lines.append('(No currents.)')
        else:
            for current in version['venus_currents']:
                lines.extend((f"### {current.get('name')}", ''))
                # Pilot 7's current cards, or an older handoff's currents.
                fields = currents.CARD_FIELDS if 'what_happens' in current else (
                    'intensity', 'description', 'movement', 'unresolved')
                for key in fields:
                    if key != 'name':
                        value = current.get(key)
                        if isinstance(value, list):
                            value = '; '.join(map(str, value))
                        lines.append(f"- {key.replace('_', ' ').capitalize()}: {'(null)' if value is None else value}")
                lines.append('')
    return '\n'.join(lines).rstrip() + '\n'


def _ollama_currents_caller(settings):
    def call(messages, schema):
        return currents.call_ollama(settings['model'], messages, settings['num_ctx'], settings['temperature'],
                                    settings['think'], schema=schema)
    return call


def replay_currents(pilot_dir, out_dir, episodes, *, dry_run, caller_factory, settings=None):
    """Read each saved day packet independently and save a handoff and comparison."""
    pilot_dir, out_dir = Path(pilot_dir).resolve(), Path(out_dir).resolve()
    if out_dir.is_relative_to(pilot_dir) or pilot_dir.is_relative_to(out_dir):
        raise ValueError('Source and destination must not overlap')
    if out_dir.exists() and (not out_dir.is_dir() or any(out_dir.iterdir())):
        raise ValueError('Replay output directory is not empty')
    episodes = list(episodes)
    runs = _runs(pilot_dir, episodes)
    settings = {'model': 'gemma4:26b', 'num_ctx': DIVINER_NUM_CTX, 'temperature': 0.7,
                **(settings or {}), 'think': False}
    metadata = {'source_pilot': str(pilot_dir), 'episodes': episodes, 'git': _git_revision(), 'dry_run': dry_run,
                'settings': settings, 'results': []}
    out_dir.mkdir(parents=True, exist_ok=True)
    metadata_path = out_dir / 'replay.json'
    metadata_path.touch(exist_ok=False)
    caller = None
    for number, run in zip(episodes, runs):
        entry = {'episode': number, 'run': run.name, 'status': 'failed', 'seconds': None, 'error': None}
        metadata['results'].append(entry)
        started = time.monotonic()
        source = run / 'currents'
        ep_out = out_dir / 'runs' / run.name / 'currents'
        original = reading = None
        try:
            ep_out.mkdir(parents=True)
            try:
                if not dry_run and (source / currents.HANDOFF_FILE).is_file():
                    saved = ep_out / 'original-day-on-venus.json'
                    shutil.copyfile(source / currents.HANDOFF_FILE, saved)
                    original = _read_json(saved)
                shutil.copyfile(source / 'input.json', ep_out / 'input.json')
                packet = _read_json(ep_out / 'input.json')
                messages = currents.shape_messages(packet)
                (ep_out / currents.INPUT_FILE).write_text(currents.model_input_text(messages), encoding='utf-8')
                if not dry_run:
                    if packet['items']:
                        if caller is None:
                            caller = caller_factory()
                        # Domain cooldown: the nights this replay has already read.
                        result = currents.run_steps(packet, caller=caller, out=ep_out, diag=ep_out,
                                                    history_roots=[out_dir / 'runs'], num_ctx=settings['num_ctx'])
                        currents.print_checks(result['checks'])
                        reading = result['handoff']
                    else:
                        reading = diviner.QUIET_DAY
                    _write_json(ep_out / currents.HANDOFF_FILE, reading)
            finally:
                if not dry_run:
                    (ep_out / 'comparison.md').write_text(_currents_comparison(original, reading), encoding='utf-8')
            entry['status'] = 'dry_run' if dry_run else 'completed'
        except Exception as exc:
            entry['error'] = f'{type(exc).__name__}: {exc}'
        finally:
            entry['seconds'] = round(time.monotonic() - started, 3)
            _write_json(metadata_path, metadata)
    return metadata


def swap(pilot_dir, out_dir, episode, role, *, round_num=None, base='HEAD', target=None, dry_run=False, repeat=1):
    if not dry_run:
        vctx.require_ready_prompts()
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
            places_data = vctx.load_places(world / 'worldbuilding')
            places = [name for name in places_data if not name.startswith('_')]
            saved_div = json.loads((run / 'diviner/divination.json').read_text(encoding='utf-8'))
            saved_setup = run / 'diviner/run.json'
            setup = json.loads(saved_setup.read_text(encoding='utf-8')) if saved_setup.is_file() else {}
            schema = diviner.build_schema(places, reaches=places_data.get('_reaches', {}),
                                          venus_visible=vdice.episode_sky(saved_div).get('venus_visible'),
                                          allowed_places=setup.get('allowed_places'), expected_count=setup.get('expected_count'))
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
    if not dry_run:
        vctx.require_ready_prompts()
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
        story, wb = out_dir / 'world/story', out_dir / 'world/worldbuilding'
        ledger = chronicler.load_ledger(story)
        ledger_path = story / 'state/ledger.json'
        if episode > 1 and "live_happenings" not in _read_json(ledger_path):
            prior = _runs(pilot_dir, [episode - 1])[0]
            played = _read_json(prior / 'episode/episode.json')
            prior_div = _read_json(prior / 'diviner/divination.json')
            places = vctx.load_places(wb)
            happenings = played.get('happenings', prior_div.get('happenings', []))
            happenings, _ = carry.link_entries(
                happenings, carry.happening_endings(played), (ledger.get('world_state') or {}).get('world_entries') or [],
                places, {rid: row.get('ending_place') for rid, row in (played.get('residents') or {}).items()},
                f'episode-{episode - 1:03d}')
            ledger['live_happenings'], _ = carry.next_live_happenings(
                {**played, 'happenings': happenings}, prior_div, [], places, rules=vdice.load_rules())
            chronicler._write_json(ledger_path, ledger)
        setup_path = run / 'diviner/run.json'
        if setup_path.is_file() and not div.get('returning_thread'):
            div['returning_thread'] = _read_json(setup_path).get('returning_thread')
        meta['carried_happenings'] = [h['name'] for h in ledger.get('live_happenings') or []]
        ep_dir = out_dir / 'runs' / run.name / 'episode'
        sky = vdice.episode_sky(div)
        meta['divination_sky_text_predates_roll'] = not bool(sky)
        if not sky:
            sky = vdice.episode_sky(saved)
            if not sky:
                sky_dice, sky = diviner.roll_episode_sky(out_dir / 'world/story', seed=meta['seed'], late_night=meta['tired'])
                sky_dice.save(out_dir / 'sky-dice-rolls.json', sky=sky)
        div, normalizations = diviner.add_episode_sky(div, sky)
        meta.update(sky, episode_sky_normalizations=normalizations)
        narrator.run_episode(divination=div, source_label=str(run / 'diviner'), episode_num=episode, seed=meta['seed'], tired=meta['tired'],
            worldbuilding=wb, story_dir=story, out_dir=ep_dir, dry_run=dry_run, no_embed=True,
            caller=None if dry_run else narrator._default_ollama_caller('gemma4:26b', pilot.NUM_CTX, 0.8, False),
            continuity_caller=None if dry_run else narrator._default_ollama_caller('gemma4:26b', pilot.NUM_CTX, 0.2, False),
            diviner_check=json.loads(check.read_text(encoding='utf-8')) if check.exists() else None,
            diagnostics_root=out_dir / 'diagnostics', confirm_mode_change=False)
        ep_dir.mkdir(parents=True, exist_ok=True)
        _write_json(ep_dir / 'divination.json', div)
        meta['status'] = 'dry_run' if dry_run else 'completed'
    except Exception as exc:
        meta['error'] = f'{type(exc).__name__}: {exc}'
    finally:
        meta['seconds'] = round(time.monotonic() - start, 3)
        _write_json(out_dir / 'narrate.json', meta)
    return meta


def _saved_departure_lines(resident, evening):
    if 'departure_lines' in resident:
        return resident['departure_lines']
    opening = next((turn for turn in resident.get('resident_episode_transcript') or []
                    if turn.get('kind') == 'opening'), {})
    if not isinstance(opening.get('input'), str):
        return None
    lines = opening['input'].splitlines()
    if evening['no_leavers'] in lines:
        return [evening['no_leavers']]
    if evening['leavers_heading'] in lines:
        start = lines.index(evening['leavers_heading'])
        end = lines.index('', start) if '' in lines[start:] else len(lines)
        return lines[start:end]
    return []


def _openings_reading(results):
    lines = ['# Openings replay', '']
    for result in results:
        lines += [f"## Night {result['episode']} · sample {result['sample']}", '']
        if result['error']:
            lines += [f"Failed: {result['error']}", '']
        saved = result.get('pilot_openings', {})
        replayed = result.get('replayed', {}).get('residents', {})
        for resident_id, original in saved.items():
            current = replayed.get(resident_id, {})
            lines += [f"### {original['name']}", '', f"Started at {original['origin'] or '(unknown)'}.", '']
            for label, row in [('Pilot', original), ('Replay', current)]:
                opening = row.get('opening') or {}
                departure_lines = row.get('departure_lines')
                lines.extend([
                    f"{label} · What they were told about departures", '',
                    *(['(input unavailable)'] if departure_lines is None else departure_lines or ['(no departure lines)']),
                    '',
                ])
                if label == 'Replay' or row.get('places_glimpsed') is not None:
                    glimpses = row.get('places_glimpsed')
                    count = row.get('places_glimpse_count')
                    hinted = ', wandering-hint night' if row.get('wandering_hint') else ''
                    lines.extend([
                        f"{label} · Places glimpsed" + (f" ({count} to show{hinted})" if count is not None else ''), '',
                        *(['(input unavailable)'] if glimpses is None else [item['line'] for item in glimpses] or ['(none)']),
                        '',
                    ])
                lines.extend([
                    f"{label} · Where they went", '', row.get('opening_resolved_place') or '(unavailable)', '',
                    f"{label} · my_opening", '', opening.get('my_opening') or '(unavailable)', '',
                    f"{label} · Parting gesture", '',
                    (opening.get('parting_gesture') or '(none)') if opening else '(unavailable)', '',
                ])
    return '\n'.join(lines)


def openings(pilot_dir, out_dir, episodes, *, samples=1, dry_run=False, caller_factory=None):
    """Replay saved housemate Openings on independent pre-episode snapshots."""
    if type(samples) is not int or samples < 1:
        raise ValueError('Samples must be a positive integer')
    pilot_dir, out_dir = Path(pilot_dir).resolve(), Path(out_dir).resolve()
    if out_dir.is_relative_to(pilot_dir) or pilot_dir.is_relative_to(out_dir):
        raise ValueError('Source and destination must not overlap')
    if out_dir.exists() and (not out_dir.is_dir() or any(out_dir.iterdir())):
        raise ValueError('Replay output directory is not empty')
    _check_tree(pilot_dir)
    runs = _runs(pilot_dir, episodes)
    settings = {'model': 'gemma4:26b', 'num_ctx': DIVINER_NUM_CTX, 'temperature': 0.8, 'think': False}
    if not dry_run and caller_factory is None:
        vctx.require_ready_prompts()
        caller_factory = lambda: narrator._default_ollama_caller(**settings, keep_invalid=True)
    meta = {'command': 'openings', 'pilot': pilot_dir.name, 'episodes': episodes, 'samples': samples,
            'dry_run': dry_run, 'settings': settings, 'git': _git_revision(), 'results': []}
    evening = vctx.load_block_text()['evening']
    out_dir.mkdir(parents=True, exist_ok=True)
    for number, run in zip(episodes, runs):
        ep_dir = out_dir / f'episode-{number:03d}'
        pilot_openings = {}
        setup_error = None
        try:
            saved = _read_json(run / 'episode/episode.json')
            div = _read_json(run / 'diviner/divination.json')
            sky = vdice.episode_sky(saved)
            if sky and not vdice.episode_sky(div):
                div = {**div, **sky}
            packet = _read_json(run / 'currents/input.json')
            rebuild_world(pilot_dir, ep_dir / 'world', number)
            story, wb = ep_dir / 'world/story', ep_dir / 'world/worldbuilding'
            prior = chronicler.load_ledger(story).get('residents') or {}
            places = vctx.load_places(wb)
            saved_seed = saved['dice_seed']
            no_embed = saved.get('no_embed', False)  # Older completed pilots enabled recall embeddings.
            for rid in saved['opening_order']:
                original = saved['residents'][rid]
                origin = (prior.get(rid) or {}).get('last_physical_place')
                pilot_openings[rid] = {
                    'name': original.get('name', rid),
                    'origin': original.get('opening_origin', origin if origin in places else None),
                    'opening_resolved_place': narrator._opening_place(original),
                    'opening': original.get('opening'),
                    'departure_lines': _saved_departure_lines(original, evening),
                    'places_glimpsed': original.get('places_glimpsed'),
                    'places_glimpse_count': original.get('places_glimpse_count'),
                    'wandering_hint': original.get('wandering_hint'),
                }
        except Exception as exc:
            setup_error = f'{type(exc).__name__}: {exc}'

        for sample in range(1, samples + 1):
            sample_dir = ep_dir / f'sample-{sample:03d}'
            calls = []
            result = {'episode': number, 'sample': sample, 'status': 'failed', 'error': setup_error,
                      'pilot_openings': pilot_openings, 'calls': calls}
            meta['results'].append(result)
            if setup_error:
                break
            result.update(departure_seed=saved_seed + sample - 1, no_embed=no_embed)
            sample_dir.mkdir(parents=True, exist_ok=True)
            try:
                caller = None if dry_run else caller_factory()

                def recorded_call(label, messages, schema):
                    stem = f'{len(calls) + 1:02d}-{label}'
                    artifacts = {'label': label, 'input': f'{stem}-input.txt', 'reply': f'{stem}-reply.txt'}
                    calls.append(artifacts)
                    (sample_dir / artifacts['input']).write_text(currents.model_input_text(messages), encoding='utf-8', newline='')
                    raw = ''
                    try:
                        reply = caller(label, messages, schema)
                        content = (reply.get('raw') or {}).get('message', {}).get('content')
                        raw = content if isinstance(content, str) else json.dumps(reply.get('parsed'), ensure_ascii=False, indent=1)
                    except Exception as exc:
                        artifacts['error'] = f'{type(exc).__name__}: {exc}'
                        raise
                    finally:
                        (sample_dir / artifacts['reply']).write_text(raw, encoding='utf-8', newline='')
                    return reply

                replayed = narrator.run_episode(
                    divination=div, source_label=str(run / 'diviner'), episode_num=number, seed=result['departure_seed'],
                    tired=bool(packet.get('late_night')), no_embed=no_embed, caller=None if dry_run else recorded_call,
                    out_dir=sample_dir, worldbuilding=wb, story_dir=story, dry_run=dry_run, verbose=False,
                    opening_replay=saved,
                )
                result.update(replayed=replayed, error=replayed['error'])
                if not result['error']:
                    result['status'] = 'dry_run' if dry_run else 'completed'
            except Exception as exc:
                result['error'] = f'{type(exc).__name__}: {exc}'
            if result['error']:
                if calls:
                    calls[-1].setdefault('error', result['error'])
                break
    _write_json(out_dir / 'replay.json', meta)
    (out_dir / 'reading.md').write_text(_openings_reading(meta['results']), encoding='utf-8')
    return meta


def _loop_reading(number, setup, episode, before, after, result, injection=None):
    def show(value):
        return value or "none"

    def item_text(item):
        return (item.get('question') or item.get('text') or '') if isinstance(item, dict) else item

    thread = setup.get('returning_thread') or {}
    lines = [f"## Episode {number}", "",
             "- Carried: " + show(", ".join(h['name'] for h in setup['carried'])),
             "- Rolled starting place: " + show(", ".join(setup['rolled_places'])),
             "- Returning thread: " + (f"{thread['text']} ({thread['place']})" if thread else "none"),
             "- Signal in the record before tonight: " + show(before.get('active_deep_signal')),
             "- Signal beside Venus's light: " + show(setup.get('deep_signal')),
             "- Venus's light tonight: " + show(episode.get('venus_message')), "", "### Happenings", ""]
    for h in episode['happenings']:
        turn = episode['unengaged_closing_turns'].get(h['name'])
        text = carry.sensed_text(h) if h.get('carried_from') else h.get('what_begins')
        lines.append(f"- **{h['name']}** ({show(h.get('kind'))}, {h['where']}, {show(turn)}). {show(text)}")
    if not result or result.get('dry_run'):
        lines.extend(("", "The world record was not applied.", ""))
        return lines
    before_state, after_state = (ledger.get('world_state') or {} for ledger in (before, after))
    old_entries = {e['id']: e for e in before_state.get('world_entries') or []}
    lines.extend(("", "### What changed in the world record", ""))
    for entry in after_state.get('world_entries') or []:
        old = old_entries.get(entry['id'])
        if old is None:
            lines.append(f"- Added {entry['id']}: {entry['text']}")
        elif old.get('active', True) and not entry.get('active', True):
            into = entry.get('merged_into')
            change = f"Woven into {into}" if into else "Faded"
            lines.append(f"- {change} ({entry['id']}): {old['text']}")
        elif not old.get('active', True) and entry.get('active', True):
            lines.append(f"- Woke {entry['id']} (revived): {old['text']} → {entry['text']}")
        elif (old.get('text'), old.get('where'), old.get('kind')) != (
                entry.get('text'), entry.get('where'), entry.get('kind')):
            lines.append(f"- Revised {entry['id']}: {old['text']} → {entry['text']}")
    for label, state in (("Mysteries before tonight", before_state), ("Mysteries after tonight", after_state)):
        mysteries = [item_text(item) for item in state.get('open_mysteries') or []
                     if not isinstance(item, dict) or item.get('active', True)]
        lines.extend([f"- {label}:", *[f"  - {text}" for text in mysteries or ["none"]]])
    for link in result.get('happening_entry_links') or []:
        lines.append(f"- {link['name']} links to {link['world_entry_id'] or 'no standing entry'}.")
    lines.extend(("- Waiting signal after the world passes: " + show(after.get('active_deep_signal')),
                  "- Reply waiting for the Anglerfish: " + show(after.get('pending_deep_reply'))))
    if injection:
        lines.append(f"- Placed by this test from the pilot's Episode {number} Anglerfish journal: {injection}")
    lines.extend(("", "### What stays live", ""))
    for item in after.get('live_happenings') or []:
        resumed = item['resumed']
        lines.append(f"- {item['name']} at {resumed['where']}: {carry.sensed_text(item['happening'] | resumed)}")
    return [*lines, ""]


def loop(pilot_dir, out_dir, episodes, *, currents_replay, dry_run=False, signal_after=None,
         embed_world_entries=False, diviner_caller=None, world_caller=None):
    """Run the Diviner and the two world passes on one evolving, resident-free world."""
    if not dry_run:
        vctx.require_ready_prompts()
    pilot_dir, out_dir, currents_replay = (Path(path).resolve() for path in (pilot_dir, out_dir, currents_replay))
    for source in (pilot_dir, currents_replay):
        if out_dir.is_relative_to(source) or source.is_relative_to(out_dir):
            raise ValueError('Source and destination must not overlap')
    if out_dir.exists() and (not out_dir.is_dir() or any(out_dir.iterdir())):
        raise ValueError('Replay output directory is not empty')
    episodes = list(episodes)
    runs = _runs(pilot_dir, episodes)
    currents_meta = _read_json(currents_replay / 'replay.json')
    if Path(currents_meta['source_pilot']).resolve() != pilot_dir or currents_meta.get('dry_run') is not False:
        raise ValueError('Loop needs a completed Currents replay of the same pilot')
    completed = {r['episode']: r['run'] for r in currents_meta['results'] if r['status'] == 'completed'}
    selected = list(zip(episodes, runs))[:1] if dry_run else list(zip(episodes, runs))
    for number, run in selected:
        if completed.get(number) != run.name:
            raise ValueError(f'Missing completed Currents replay for episode {number}')
    signal = None
    if signal_after is not None:
        if signal_after not in episodes:
            raise ValueError('--signal-after must name one of the selected episodes')
        signal_run = runs[episodes.index(signal_after)]
        saved = _read_json(signal_run / 'episode/episode.json')
        signal = ((((saved.get('residents') or {}).get(vcast.signaller(saved.get('residents') or {})) or {}).get('journal') or {})
                  .get('deep_signal') or '').strip()
        if not signal:
            raise ValueError(f'The pilot Anglerfish journal has no signal in episode {signal_after}')
    settings = {'model': 'gemma4:26b', 'num_ctx': DIVINER_NUM_CTX, 'diviner_temperature': 0.8,
                'world_temperatures': dict(chronicler.vworld.TEMPERATURES), 'think': False}
    if not dry_run and world_caller is None:
        world_caller = chronicler._default_ollama_caller(
            settings['model'], DIVINER_NUM_CTX, 0.5, False)
    out_dir.mkdir(parents=True, exist_ok=True)
    story, wb = out_dir / 'world/story', out_dir / 'world/worldbuilding'
    metadata = {'command': 'loop', 'source_pilot': str(pilot_dir), 'source_currents': str(currents_replay),
                'episodes': episodes, 'settings': settings, 'git': _git_revision(), 'dry_run': dry_run,
                'embed_world_entries': embed_world_entries, 'signal_after': signal_after, 'results': []}
    reading = ["# Diviner and world record replay", ""]
    try:
        rebuild_world(pilot_dir, out_dir / 'world', episodes[0])
        places = vctx.load_places(wb)
        mode = chronicler.check_mode_change(story, confirm_mode_change=False)
        for number, run in selected:
            started = time.monotonic()
            entry = {'episode': number, 'run': run.name, 'status': 'held', 'seconds': None, 'error': None}
            metadata['results'].append(entry)
            setup = episode = result = injection = after = None
            before = chronicler.load_ledger(story)
            try:
                run_out = out_dir / 'runs' / run.name
                source = _inside(currents_replay / 'runs' / run.name / 'currents', currents_replay)
                _check_tree(source)
                shutil.copytree(source, run_out / 'currents')
                packet = _read_json(run_out / 'currents/input.json')
                day = _read_json(run_out / 'currents' / currents.HANDOFF_FILE)
                seed = _read_json(run / 'episode/episode.json')['dice_seed']
                div = pilot.run_diviner(day, packet, run_out / 'diviner', wb, story, dry_run,
                                        dice_seed=seed, perspective_mode=mode, caller=diviner_caller,
                                        check_continuity=False, match_threads=embed_world_entries,
                                        diagnostics_root=out_dir / 'diagnostics')
                setup = _read_json(run_out / 'diviner/run.json')
                div_check = _read_json(run_out / 'diviner/continuity-check-diviner.json')
                carry_diagnostics = []
                happenings = carry.play_happenings(div, setup['carried'], number, diagnostics=carry_diagnostics)
                dice = vdice.Dice(seed=seed)
                turns, effects = ({}, {}) if dry_run else narrator.unattended_turns(dice, happenings, places)
                episode = {'episode': number, 'no_residents': True, 'perspective_mode': mode, 'dice_seed': seed,
                           'source': str(run_out / 'diviner'), 'active_residents': [], 'away_residents': [],
                           'opening_order': [], 'residents': {}, 'rounds': [], 'happenings': happenings,
                           'unengaged_closing_turns': turns, 'closing_turn_effects': effects, 'memory_record_count': 0,
                           'continuity_checks': {'diviner': div_check, 'narrator': None},
                           **vdice.episode_sky(div), 'venus_message': div.get('venus_message')}
                if carry_diagnostics:
                    episode['carry_diagnostics'] = carry_diagnostics
                ep_dir = run_out / 'episode'
                ep_dir.mkdir()
                _write_json(ep_dir / 'episode.json', episode)
                (ep_dir / 'memory-records.jsonl').touch()
                dice.save(ep_dir / 'dice-rolls.json', sky=vdice.episode_sky(div))
                _write_json(ep_dir / diviner.HANDOFF_FILE, div)
                result = chronicler.run_chronicler(
                    ep_dir=ep_dir, divination=div, worldbuilding=wb, story_dir=story, apply=not dry_run,
                    dry_run=dry_run, no_embed=True, embed_world_entries=embed_world_entries, caller=world_caller)
                after = chronicler.load_ledger(story)
                if dry_run:
                    entry['status'] = 'dry_run'
                elif result.get('mode') == 'applied' and result['validation']['passed']:
                    entry['status'] = 'applied_with_contained_failures' if result.get('contained_failures') else 'applied'
                    if number == signal_after:
                        ledger = {**after, 'active_deep_signal': signal}
                        chronicler._write_json(story / 'state/ledger.json', ledger)
                        injection = signal
                        entry['test_signal'] = {'source': 'pilot Anglerfish journal', 'episode': number, 'signal': signal}
                else:
                    entry['error'] = 'Chronicler held the episode'
            except Exception as exc:
                entry['status'] = 'held'
                entry['error'] = f'{type(exc).__name__}: {exc}'
            finally:
                entry['seconds'] = round(time.monotonic() - started, 3)
                if setup is not None and episode is not None:
                    reading.extend(_loop_reading(number, setup, episode, before, after or before,
                                                 result if entry['status'] != 'held' else None, injection))
                if entry['error']:
                    reading.extend([f"Episode {number} held. {entry['error']}", ""])
                _write_json(out_dir / 'replay.json', metadata)
                (out_dir / 'reading.md').write_text("\n".join(reading), encoding='utf-8')
            if entry['status'] == 'held':
                break
    finally:
        _write_json(out_dir / 'replay.json', metadata)
        (out_dir / 'reading.md').write_text("\n".join(reading), encoding='utf-8')
    return metadata


def _divination_for_record(divination, worldbuilding):
    """The divination as a live run's Chronicler stores it in the world episode record:
    the world slice's sanitised happenings, weave dropped, each D1a `kind` kept by position."""
    places = set(vctx.seed_places_list((Path(worldbuilding) / 'seed.md').read_text(encoding='utf-8')))
    clean = chronicler._sanitize_divination_for_world_chronicler(divination, places)
    for key in ('episode_weave', 'tonights_weave'):
        clean.pop(key, None)
    return chronicler._keep_happening_kinds({'divination': clean}, divination)['divination']


def inject_kinds(story_dir, worldbuilding, replayed):
    """Put the replay Diviner's own divinations into the isolated world record of earlier episodes.

    `replayed` maps episode number to the divination the replay produced for it. A Diviner-only
    replay runs no Chronicler, so the record's divination details are replaced where
    `_keep_happening_kinds` would have written them; the record's digest text stays the pilot's,
    since no episode was played. The Diviner's kind history and starting-place cooldown
    read these details.
    """
    path = Path(story_dir) / 'state' / 'ledger.json'
    if not replayed:
        return []
    ledger = json.loads(path.read_text(encoding='utf-8'))
    records = ((ledger.get('continuity') or {}).get('world') or {}).get('episodes') or []
    injected = []
    for number in sorted(replayed):
        matches = [r for r in records if r.get('episode') == number or r.get('id') == f'episode-{number:03d}']
        if len(matches) != 1:
            raise RuntimeError(f'Expected one world record for episode {number}, found {len(matches)}')
        details = matches[0].setdefault('details', {})
        if not isinstance(details, dict):
            raise RuntimeError(f'World record for episode {number} has no details object')
        details['divination'] = _divination_for_record(replayed[number], worldbuilding)
        injected.append({'episode': number, 'kinds': [h['kind'] for h in details['divination']['happenings'] if h.get('kind')]})
    path.write_text(json.dumps(ledger, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    return injected


def _dry_run_divination(label):
    """A clearly marked stand-in for a divination: two happenings carrying stub kinds, so a dry
    run shows how later inputs list earlier kinds. Never written as divination.json."""
    return {'episode_weave': '', 'venus_message': '', 'sky_and_weather': 'Dry-run placeholder; no divination was generated.',
            'happenings': [{'name': f'Dry-run placeholder happening {i}', 'kind': f'DRY-RUN STUB KIND {i} OF {label}', 'where': ''}
                           for i in (1, 2)]}


def _divine_one(pilot_dir, before_episode, reading, packet, ep_out, replayed, *, label, caller, settings, dry_run,
                dice_seed, overlay, rolled_place_count, embedder=None):
    """One Diviner call on an isolated world rebuilt to just before `before_episode`."""
    ep_out.mkdir(parents=True)
    with tempfile.TemporaryDirectory(dir=ep_out.parent) as temporary:
        world = Path(temporary) / 'world'
        rebuild_world(pilot_dir, world, before_episode)
        wb, story = world / 'worldbuilding', world / 'story'
        for path in overlay:
            shutil.copy2(path, wb / path.name)
        injected = inject_kinds(story, wb, replayed)
        mode = chronicler.check_mode_change(story, confirm_mode_change=False)
        seed = diviner.seed_text(wb / 'seed.md')
        places_data = vctx.load_places(wb)
        ledger = chronicler.load_ledger(story)
        night, model_reading = diviner.prepare_night(
            ledger, places_data, reading, world_seed=seed, seed=dice_seed,
            late_night=bool((packet or {}).get('late_night')), previous_sky=replayed.get(before_episode - 1),
            rolled_place_count=rolled_place_count, episode=before_episode, embedder=embedder)
        dice, sky = night.dice, night.sky
        assembled = diviner.assemble_diviner_system(worldbuilding=wb, story_dir=story, perspective_mode=mode,
                                                    night=night)
        diviner.save_diviner_records(assembled, worldbuilding=wb, story_dir=story, out_dir=ep_out, mode=mode)
        manifest = assembled.manifest
    messages = diviner.night_messages(assembled, model_reading)
    (ep_out / diviner.INPUT_FILE).write_text(currents.model_input_text(messages), encoding='utf-8')
    _write_json(ep_out / 'manifest.json', manifest)
    dice.save(ep_out / 'dice-rolls.json', sky=night.audit())
    episode_dice = {**sky, 'dice_seed': dice.seed, 'rolled_places': night.rolled_places}
    _write_json(ep_out / 'run.json', {**settings, 'perspective_mode': mode, 'world_before_episode': before_episode,
                                      'injected_kinds': injected, 'dry_run': dry_run, **night.audit(), 'dice_rolls': dice.log,
                                      **diviner.prompt_size(messages)})
    if dry_run:
        result, _ = diviner.add_episode_sky(_dry_run_divination(label), sky)
        result['dice_seed'] = dice.seed
        result['rolled_cues'] = diviner.handoff_cues(night.cues)
        _write_json(ep_out / 'dry-run-stub-divination.json', result)
        return result, episode_dice
    response = caller(messages, diviner.night_schema(places_data, night))
    _write_json(ep_out / 'raw-response.json', response)
    try:
        result = json.loads(response.get('message', {}).get('content', ''))
    except ValueError as exc:
        raise RuntimeError(f'The Diviner did not return valid JSON; see {ep_out / "raw-response.json"}') from exc
    sensing_checks = diviner.resolve_sensing(result, places_data)
    result, normalizations = diviner.add_episode_sky(result, sky)
    checks = diviner.check_night(model_reading, result, response, settings['num_ctx'], night)
    result['dice_seed'] = dice.seed
    result['rolled_cues'] = diviner.handoff_cues(night.cues)
    _write_json(ep_out / 'checks.json', {**checks, **sensing_checks, **diviner.prompt_size(messages),
                                       'episode_sky_normalizations': normalizations,
                                       'novelty': diviner.novelty_log(result, ledger, embedder)})
    _write_json(ep_out / diviner.HANDOFF_FILE, result)
    return result, episode_dice


def _ollama_diviner_caller(settings):
    def call(messages, schema):
        return currents.call_ollama(settings['model'], messages, settings['num_ctx'], settings['temperature'], False, schema=schema)
    return call


def divine(pilot_dir, out_dir, episodes, *, dry_run, caller_factory, settings, extra_days=(),
           worldbuilding=None, rolled_places=None, seed=None, embedder=None):
    """Replay the Diviner alone over saved day readings, with the current code and prompts.

    Chained set: each pilot episode runs from its saved day reading on an isolated copy of the
    pilot world rebuilt to its saved pre-episode snapshot, with the replay's own earlier
    divinations injected into the world record for kind history and place cooldown. The chain stops at the
    first failure. Unchained set (`extra_days`): each older day runs alone on the pilot world as
    it stood before Episode 1, with no kinds. Each extra day is a dict with `label`, `reading`
    (path), and optional `packet` (path) and `originals` (paths of the original divinations).
    `worldbuilding` can replace the rebuilt world's seed and place map for these calls.
    """
    if not dry_run:
        vctx.require_ready_prompts()
    pilot_dir, out_dir = Path(pilot_dir).resolve(), Path(out_dir).resolve()
    if out_dir.is_relative_to(pilot_dir) or pilot_dir.is_relative_to(out_dir):
        raise ValueError('Source and destination must not overlap')
    if out_dir.exists() and (not out_dir.is_dir() or any(out_dir.iterdir())):
        raise ValueError('Replay output directory is not empty')
    episodes = list(episodes)
    runs = _runs(pilot_dir, episodes)
    worldbuilding = Path(worldbuilding).resolve() if worldbuilding is not None else None
    overlay = ()
    if worldbuilding is not None:
        overlay = tuple(worldbuilding / name for name in ('seed.md', 'places.toml'))
        for path in overlay:
            if not path.is_file():
                raise FileNotFoundError(f'Missing worldbuilding overlay file: {path}')
    extra_days = list(extra_days)
    labels = [d['label'] for d in extra_days]
    if len(set(labels)) != len(labels) or any(not re.fullmatch(r'[A-Za-z0-9._-]+', l) for l in labels):
        raise ValueError('Extra day labels must be unique and use only letters, digits, dot, dash or underscore')
    for day in extra_days:
        for path in [day['reading'], *([day['packet']] if day.get('packet') else []), *day.get('originals', [])]:
            if not Path(path).is_file():
                raise FileNotFoundError(f'Missing extra-day file: {path}')
    out_dir.mkdir(parents=True, exist_ok=True)
    settings = {'model': 'gemma4:26b', 'num_ctx': DIVINER_NUM_CTX, 'temperature': 0.5, 'think': False, **(settings or {})}
    metadata = {'source_pilot': str(pilot_dir), 'episodes': episodes, 'git': _git_revision(), 'dry_run': dry_run,
                'perspective_mode': config.perspective_mode(), 'settings': settings,
                'world_source': "the pilot's own world, rebuilt to its saved pre-episode snapshot",
                'worldbuilding': str(worldbuilding) if worldbuilding is not None else None,
                'rolled_places': rolled_places, 'seed': seed,
                'chained': [], 'unchained': []}
    def save():
        _write_json(out_dir / 'replay.json', metadata)
    caller = None if dry_run else caller_factory()
    def attempt(entry, ep_out, **kw):
        started = time.monotonic()
        try:
            result, episode_dice = _divine_one(
                pilot_dir, reading=json.loads(Path(kw.pop('reading')).read_text(encoding='utf-8')), ep_out=ep_out,
                caller=caller, settings=settings, dry_run=dry_run, overlay=overlay, rolled_place_count=rolled_places,
                embedder=embedder,
                **kw)
            entry.update(episode_dice)
            entry['status'] = 'dry_run' if dry_run else 'completed'
            entry['kinds'] = [h.get('kind') for h in result.get('happenings') or []]
            return result
        except Exception as exc:
            entry['error'] = f'{type(exc).__name__}: {exc}'
            return None
        finally:
            entry['seconds'] = round(time.monotonic() - started, 3)
            save()
    try:
        replayed = {}
        for number, run in zip(episodes, runs):
            entry = {'episode': number, 'run': run.name, 'status': 'failed', 'seconds': None, 'error': None}
            metadata['chained'].append(entry)
            ep_out = out_dir / f'ep{number:03d}-diviner'
            packet = run / 'currents' / 'input.json'
            episode_file = run / 'episode/episode.json'
            saved_seed = _read_json(episode_file).get('dice_seed') if episode_file.is_file() else None
            dice_seed = seed + number - 1 if seed is not None else (saved_seed if saved_seed is not None else number)
            result = attempt(entry, ep_out, before_episode=number, reading=run / 'currents' / currents.HANDOFF_FILE,
                             packet=json.loads(packet.read_text(encoding='utf-8')) if packet.is_file() else None,
                             replayed=dict(replayed), label=f'EPISODE {number}',
                             dice_seed=dice_seed)
            if ep_out.is_dir():
                for name, original in (('original-input.txt', run / 'diviner' / diviner.INPUT_FILE),
                                       ('original-divination.json', run / 'diviner' / diviner.HANDOFF_FILE)):
                    if original.is_file():
                        shutil.copy2(original, ep_out / name)
            if result is None:
                break
            replayed[number] = result
        for index, day in enumerate(extra_days):
            entry = {'label': day['label'], 'reading': str(day['reading']), 'status': 'failed', 'seconds': None, 'error': None}
            metadata['unchained'].append(entry)
            ep_out = out_dir / 'unchained' / f"{day['label']}-diviner"
            ep_out.parent.mkdir(exist_ok=True)
            attempt(entry, ep_out, before_episode=1, reading=day['reading'],
                    packet=json.loads(Path(day['packet']).read_text(encoding='utf-8')) if day.get('packet') else None,
                    replayed={}, label=day['label'].upper(), dice_seed=(seed if seed is not None else 1) + index)
            if ep_out.is_dir():
                originals = day.get('originals') or []
                for i, original in enumerate(originals, start=1):
                    shutil.copy2(original, ep_out / ('original-divination.json' if len(originals) == 1 else f'original-divination-{i}.json'))
    finally:
        save()
    return metadata


def _extra_day(value):
    label, sep, path = value.partition('=')
    if not sep or not label or not path:
        raise argparse.ArgumentTypeError('Use LABEL=PATH to a saved day-on-venus.json')
    return label, path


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
    p.add_argument('--passes', nargs='+', metavar='PASS', default=CHRONICLE_PASSES,
                   help='world (both passes), places, resident (including consolidation), and/or story; default all')
    reuse_source = p.add_mutually_exclusive_group()
    reuse_source.add_argument('--reuse', metavar='NAME', help='applied replay folder in private/replays for skipped passes')
    reuse_source.add_argument('--reuse-pilot', action='store_true', help='use the source pilot for skipped passes')
    p.add_argument('--embed-world-entries', action='store_true',
                   help='check for near-duplicate world entries with the local CPU embedding model')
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
    o = sub.add_parser('openings', help='replay only the housemates’ saved Opening turns')
    o.add_argument('--pilot', required=True)
    o.add_argument('--name', required=True)
    o.add_argument('--episodes', type=_episode_range)
    o.add_argument('--samples', type=int, default=1)
    o.add_argument('--dry-run', action='store_true')
    c = sub.add_parser('currents', help='replay Currents alone over saved pilot day packets')
    c.add_argument('--pilot', required=True)
    c.add_argument('--name', required=True)
    c.add_argument('--episodes', type=_episode_range)
    c.add_argument('--dry-run', action='store_true')
    c.add_argument('--model', default='gemma4:26b')
    c.add_argument('--num-ctx', type=int, default=DIVINER_NUM_CTX)
    c.add_argument('--temperature', type=float, default=0.7)
    d = sub.add_parser('diviner', help='replay the Diviner alone over saved day readings, chaining its happening kinds')
    d.add_argument('--pilot', required=True)
    d.add_argument('--name', required=True)
    d.add_argument('--episodes', type=_episode_range)
    d.add_argument('--worldbuilding', type=Path, help='overlay seed.md and places.toml from this directory')
    d.add_argument('--rolled-places', type=int, help='starting place count (0 disables the roll)')
    d.add_argument('--seed', type=int, help='dice seed for episode 1, incremented by episode number minus one')
    d.add_argument('--extra-day', type=_extra_day, action='append', default=[], metavar='LABEL=PATH',
                   help='an older saved day-on-venus.json (inside private/), replayed alone on the pre-Episode-1 world')
    d.add_argument('--dry-run', action='store_true')
    d.add_argument('--model', default='gemma4:26b')
    d.add_argument('--num-ctx', type=int, default=DIVINER_NUM_CTX)
    d.add_argument('--temperature', type=float, default=0.5)
    l = sub.add_parser('loop', help='replay the Diviner and world record together without residents')
    l.add_argument('--pilot', required=True)
    l.add_argument('--name', required=True)
    l.add_argument('--currents', required=True, help='completed Currents replay under private/replays')
    l.add_argument('--episodes', type=_episode_range)
    l.add_argument('--signal-after', type=int)
    l.add_argument('--embed-world-entries', action='store_true')
    l.add_argument('--dry-run', action='store_true')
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
        if args.command == 'currents':
            episodes = args.episodes or _read_json(pilot / 'pilot.json')['episodes']
            settings = {'model': args.model, 'num_ctx': args.num_ctx, 'temperature': args.temperature, 'think': False}
            result = replay_currents(pilot, output, episodes, dry_run=args.dry_run, settings=settings,
                                     caller_factory=lambda: _ollama_currents_caller(settings))
            print(f"Currents replay: {len(result['results'])} episode(s). Output {output}")
            failed = [r for r in result['results'] if r['status'] == 'failed']
            for r in failed:
                print(f"  Episode {r['episode']} failed. {r['error']}")
            return 1 if failed else 0
        if args.command == 'diviner':
            extra = []
            for label, path in args.extra_day:
                reading = _inside(private / path, private)
                packet = reading.parent / 'input.json'
                original = reading.parent.parent / 'diviner' / diviner.HANDOFF_FILE
                extra.append({'label': label, 'reading': reading, 'packet': packet if packet.is_file() else None,
                              'originals': [original] if original.is_file() else []})
            episodes = args.episodes or json.loads((pilot / 'pilot.json').read_text(encoding='utf-8'))['episodes']
            settings = {'model': args.model, 'num_ctx': args.num_ctx, 'temperature': args.temperature, 'think': False}
            result = divine(pilot, output, episodes, dry_run=args.dry_run, settings=settings, extra_days=extra,
                            worldbuilding=args.worldbuilding, rolled_places=args.rolled_places, seed=args.seed,
                            embedder=None if args.dry_run else diviner.thread_embedder(),
                            caller_factory=lambda: _ollama_diviner_caller(settings))
            print(f"Diviner replay: {len(result['chained'])} chained, {len(result['unchained'])} unchained; output: {output}")
            failed = [r for r in result['chained'] + result['unchained'] if r['status'] == 'failed']
            for r in failed:
                print(f"  {r.get('episode') or r.get('label')}: failed: {r['error']}")
            return 1 if failed else 0
        episodes = args.episodes or json.loads((pilot / 'pilot.json').read_text(encoding='utf-8'))['episodes']
        if args.command == 'openings':
            result = openings(pilot, output, episodes, samples=args.samples, dry_run=args.dry_run)
            failed = [r for r in result['results'] if r['status'] == 'failed']
            print(f"Openings replay: {len(result['results'])} night sample(s). Output {output}")
            for r in failed:
                print(f"  Episode {r['episode']}, sample {r['sample']} failed. {r['error']}")
            return 1 if failed else 0
        if args.command == 'loop':
            source = _inside(private / 'replays' / args.currents, private / 'replays')
            result = loop(pilot, output, episodes, currents_replay=source, dry_run=args.dry_run,
                          signal_after=args.signal_after, embed_world_entries=args.embed_world_entries)
            print(f"Loop: {len(result['results'])} episode(s); output: {output}")
            for item in result['results']:
                if item['error']:
                    print(f"  Episode {item['episode']}: held: {item['error']}")
            return 1 if any(item['status'] == 'held' for item in result['results']) else 0
        reuse = _inside(private / 'replays' / args.reuse, private / 'replays') if args.reuse else None
        passes = [group for part in args.passes for group in part.split(',')]
        result = chronicle(pilot, output, episodes, dry_run=args.dry_run, passes=passes, reuse=reuse,
                           reuse_pilot=args.reuse_pilot,
                           embed_world_entries=args.embed_world_entries,
                           settings={'model': args.model, 'num_ctx': args.num_ctx, 'temperature': args.temperature}, caller_factory=lambda: chronicler._default_ollama_caller(args.model, args.num_ctx, args.temperature, False))
        print(f"Replay: {len(result['results'])} episode(s); output: {output}")
        for r in result['results']:
            if 'presence_check' in r:
                print(f"  Episode {r['episode']}: {PRESENCE_LABEL} {r['presence_check']}")
            for item in r.get('contained_failures') or []:
                print(f"  Episode {r['episode']}: contained failure in {item['label']} (dropped {item['dropped']}; dossier {item['dossier']})")
            if r['status'] == 'held':
                print(f"  Episode {r['episode']}: held: {r['error']}")
        return 1 if any(r['status'] == 'held' for r in result['results']) else 0
    except (ValueError, OSError, RuntimeError, subprocess.SubprocessError) as exc:
        parser.exit(2, f'Error: {exc}\n')


if __name__ == '__main__':
    with currents.resumable():
        raise SystemExit(main())

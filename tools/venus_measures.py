"""Read-only diagnostic flags for finished pilot and replay runs.

Diagnostic flags only—never pass/fail proof. venus_measures.py uses narrow pattern
counts (regexes, verb-tense heuristics, word frequencies, and set_aside tallies) to
point a reviewer toward passages worth reading. Never treat a lower count as proof that
an underlying creative or continuity problem is fixed, and never tune prompts just to
push a metric down: models routinely satisfy a surface count while keeping the real
failure intact (for example, Test 1 dropped "can" counts while preserving the same rigid
one-night laws without the word "can"). Likewise, a high set_aside count can mean
genuine discoveries are being discarded, while a low count can mean leaks moved
elsewhere. Close reading of the actual generated texts and full inputs/outputs always
governs.
"""
from __future__ import annotations
import argparse
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from functools import lru_cache
from itertools import combinations
import json
from pathlib import Path
import re
import tomllib

import venus_developing_notes as vnotes
import venus_mysteries
import venus_world_passes as vworld

WORDS = re.compile(r"[\w]+(?:['’][\w]+)?", re.UNICODE)
SET_ASIDE_ROLES = {
    "world_record": "World Pass 1",
    "world_growth": "World Pass 2",
    "resident_growth": "Resident Growth",
}

def words(text):
    return WORDS.findall((text or "").lower())

def active(item):
    return item.get('active', True) and item.get('status', 'active') not in ('faded', 'merged', 'quiet', 'inactive', 'closed')

def text_of(item):
    return item if isinstance(item, str) else item.get('text', '')

def can_lines(fields):
    return {field: [text_of(x) for x in items if re.search(r'\bcan\s+\w+', text_of(x), re.I)] for field, items in fields.items()}

def conditional_lines(fields):
    return {field: [text_of(x) for x in items if re.search(r'\b(?:when|whenever|if)\b[^.!?]*[,—]\s*you(?:r)?\b', text_of(x), re.I)] for field, items in fields.items()}

@lru_cache(maxsize=1)
def language():
    import spacy
    return spacy.load('en_core_web_sm')

def present_states(entries, nlp=None):
    nlp = nlp or language()
    result = {'present': [], 'past': [], 'mixed': [], 'unknown': []}
    for entry in entries:
        if not active(entry):
            continue
        doc = nlp(text_of(entry))
        # Main clauses and coordinated predicates; a finite auxiliary supplies tense.
        predicates = [t for t in doc if t.dep_ == 'ROOT' or (t.dep_ == 'conj' and t.pos_ in ('VERB', 'AUX'))]
        tags = []
        for token in predicates:
            aux = [c for c in token.children if c.dep_ in ('aux', 'auxpass') and c.tag_ in ('VBP', 'VBZ', 'VBD')]
            tags.extend([a.tag_ for a in aux] or [token.tag_])
        present = any(t in ('VBP', 'VBZ') for t in tags)
        past = 'VBD' in tags
        category = 'mixed' if present and past else 'present' if present else 'past' if past else 'unknown'
        result[category].append(entry.get('id'))
    return result

def episode_number(value):
    match = re.search(r'(\d+)', str(value))
    return int(match.group(1)) if match else None

def stale_entries(entries, last_episode):
    result = []
    for entry in entries:
        eps = [episode_number(x.get('episode_id', '')) for x in entry.get('experiences', [])]
        eps = [x for x in eps if x is not None]
        if active(entry) and eps and last_episode - max(eps) >= 2:
            result.append({'id': entry.get('id'), 'newest_episode': max(eps), 'text': text_of(entry)})
    return result

def sheet_fields(sheet):
    fields = {'world_knowledge': sheet.get('world', {}).get('knowledge', []), 'emergent_traits': sheet.get('personality', {}).get('emergent_traits', [])}
    for other, relationship in sheet.get('relationships', {}).items():
        fields[f'relationships.{other}.ways'] = relationship.get('ways', [])
        if 'regard' in relationship:
            value = relationship['regard']
            fields[f'relationships.{other}.regard'] = value if isinstance(value, list) else [value]
    return fields

def sheet_changes(before, after):
    result = {}
    for field in sorted(set(before) | set(after)):
        a, b = before.get(field, []), after.get(field, [])
        a = [text_of(x) for x in a]; b = [text_of(x) for x in b]
        changes = {'added': [], 'revised': [], 'removed': []}
        for op, i, j, k, m in SequenceMatcher(a=a, b=b, autojunk=False).get_opcodes():
            if op == 'replace':
                count = min(j-i, m-k)
                changes['revised'].extend({'before': x, 'after': y} for x, y in zip(a[i:i+count], b[k:k+count]))
                changes['removed'].extend(a[i+count:j]); changes['added'].extend(b[k+count:m])
            elif op == 'delete': changes['removed'].extend(a[i:j])
            elif op == 'insert': changes['added'].extend(b[k:m])
        if any(changes.values()): result[field] = changes
    return result

def single_episode_additions(changes, growth, episode):
    result = []
    for field, change in changes.items():
        for line in change['added']:
            for record in growth:
                name = record.get('field', '').replace('relationship_updates.', 'relationships.')
                data = record.get('change', {})
                if name == field and isinstance(data, dict) and data.get('text') == line and episode_number(record.get('episode_id')) == episode:
                    ids = {x.get('episode_id') for x in data.get('experiences', []) if x.get('episode_id')}
                    if len(ids) == 1: result.append({'field': field, 'text': line, 'episode_id': next(iter(ids))})
    return result

def world_counts(ledger):
    world = ledger.get('world_state', {})
    result = {}
    for key in ('world_entries', 'open_mysteries', 'emerging_themes', 'world_developing_notes'):
        if key in world:
            items = world[key]
            result[key] = {'active': sum(active(x) for x in items), 'inactive': sum(not active(x) for x in items)}
    return result

EITHER_OR = re.compile(
    r"\b(?:whether|if|either|suggest\w*|unclear|perhaps|possibly|might|could|maybe|seem\w*|appear\w*)\b"
    r"[^.?!;]{0,120}?\bor\b",
    re.I,
)


def either_or(items):
    """Mysteries framed as a choice between two explanations ("whether X or Y", "a X or a Y")."""
    return [text_of(x) for x in items if active(x) and EITHER_OR.search(text_of(x))]

def resident_notes(ledger):
    result = {}
    for resident, data in ledger.get('continuity', {}).get('residents', {}).items():
        notes = data.get('developing_notes', [])
        result[resident] = {'started': len(notes), 'quieted': sum(n.get('status') == 'quiet' for n in notes), 'extended': sum(len({e.get('episode_id') for e in n.get('experiences', []) if e.get('episode_id')}) >= 2 for n in notes)}
    result['total'] = {k: sum(v[k] for v in result.values()) for k in ('started', 'quieted', 'extended')}
    return result

def holding_checks(episode, dice=None):
    rounds = []
    for r in episode.get('rounds', []):
        lines = [x for x in r.get('roll_lines', []) if re.search(r'^holding\s*\(', x, re.I)]
        held = sum(bool(re.search(r'\bheld\b', x, re.I)) for x in lines)
        failed = sum(bool(re.search(r'\breaction\b|\bfailed\b', x, re.I)) for x in lines)
        rounds.append({'round': r.get('round'), 'checks': len(r.get('judgments', {}).get('holding_checks', [])), 'held': held, 'failed': failed, 'unclassified': len(lines)-held-failed})
    totals = {k: sum(r[k] for r in rounds) for k in ('checks', 'held', 'failed', 'unclassified')}
    if dice is not None:
        rolls = [r for r in dice.get('rolls', []) if r.get('kind') == 'holding']
        totals.update(rolls=len(rolls), held=sum(r.get('outcome') == 'held' for r in rolls), failed=sum(r.get('outcome') in ('reaction', 'failed') for r in rolls), unclassified=sum(r.get('outcome') not in ('held', 'reaction', 'failed') for r in rolls))
    else:
        totals['rolls'] = totals['held'] + totals['failed'] + totals['unclassified']
    return {'rounds': rounds, **totals}

def shared_run(a, b):
    a, b = words(a), words(b)
    match = SequenceMatcher(None, a, b, autojunk=False).find_longest_match(0, len(a), 0, len(b))
    return ' '.join(a[match.a:match.a+match.size])

def question_leakage(episode, divination):
    result = []
    for r in episode.get('rounds', []):
        for view in r.get('resident_happening_views', []):
            question = view.get('what_remains_open', '')
            candidates = [(shared_run(question, h.get('what_it_leaves_open', '')), h.get('name')) for h in divination.get('happenings', [])]
            run, source = max(candidates, key=lambda x: len(words(x[0])), default=('', None))
            result.append({'round': r.get('round'), 'resident': view.get('resident'), 'happening': view.get('happening'), 'text': question, 'shared': run, 'source_happening': source, 'words': len(words(run)), 'hit': len(words(run)) >= 5})
    return result

def repeated_views(episode):
    result = []
    previous = {}
    for r in episode.get('rounds', []):
        current = {}
        for v in r.get('resident_happening_views', []):
            key = (v.get('resident'), v.get('happening_id') or v.get('happening'))
            experience = ' '.join((v.get('experience') or '').split()).casefold()
            if experience and previous.get(key) == experience:
                result.append({'round': r.get('round'), 'resident': key[0], 'happening': key[1], 'experience': v['experience']})
            current[key] = experience
        previous = current
    return result

def resident_texts(episode):
    result = defaultdict(list)
    for resident, data in episode.get('residents', {}).items():
        # Transcript responses include opening, rounds, exchanges and journal once each.
        transcript = data.get('resident_episode_transcript', [])
        if transcript:
            def strings(obj):
                if isinstance(obj, str): yield obj
                elif isinstance(obj, list):
                    for v in obj: yield from strings(v)
                elif isinstance(obj, dict):
                    for v in obj.values(): yield from strings(v)
            for turn in transcript:
                if turn.get('kind') in ('opening', 'round', 'exchange', 'journal'):
                    result[resident].extend(strings(turn.get('response', {})))
        else:
            journal = data.get('journal', {})
            if journal.get('entry'): result[resident].append(journal['entry'])
            for r in episode.get('rounds', []):
                reply = r.get('resident_replies', {}).get(resident, {})
                result[resident].extend(v for v in reply.values() if isinstance(v, str))
    return dict(result)

def voice_images(texts, nlp=None):
    nlp = nlp or language()
    counts = Counter()
    for text in texts:
        doc = nlp(text)
        for i, tok in enumerate(doc):
            if tok.lower_ != 'like' and not (tok.lower_ == 'as' and i+1 < len(doc) and doc[i+1].lower_ in ('if', 'though', 'a', 'an')): continue
            end = min(len(doc), i+9)
            for candidate in doc[i+1:end]:
                if candidate.is_punct and candidate.text not in ('-',): break
                if candidate.pos_ in ('NOUN', 'PROPN'):
                    counts[candidate.lemma_.lower()] += 1; break
                if candidate.pos_ == 'VERB': break
    return dict(counts.most_common())

def recurring_phrases(episodes, nlp=None):
    nlp = nlp or language()
    stop = nlp.Defaults.stop_words
    counts = Counter(); seen = defaultdict(set)
    for ep, texts in episodes.items():
        for text in texts:
            tokens = words(text)
            for n in (2, 3, 4):
                for i in range(len(tokens)-n+1):
                    phrase = tuple(tokens[i:i+n])
                    if all(w in stop for w in phrase): continue
                    counts[phrase] += 1; seen[phrase].add(ep)
    return [{'phrase': ' '.join(p), 'count': c, 'episodes': sorted(seen[p])} for p, c in counts.most_common() if len(seen[p]) >= 2]

def vocabulary(texts, nlp=None):
    from wordfreq import word_frequency
    nlp = nlp or language()
    count = Counter(); total = 0
    for doc in nlp.pipe(texts):
        for token in doc:
            if token.is_alpha:
                total += 1
                if not token.is_stop and token.pos_ in ('NOUN', 'VERB', 'ADJ', 'ADV'):
                    count[token.text.lower()] += 1
    result = []
    for word, n in count.items():
        if n < 5: continue
        rate = n * 1_000_000 / total
        baseline = word_frequency(word, 'en') * 1_000_000
        result.append({'word': word, 'count': n, 'per_million': rate, 'english_per_million': baseline, 'ratio': rate / baseline if baseline else None})
    return sorted(result, key=lambda x: (x['ratio'] is None, x['ratio'] or 0), reverse=True)[:20]

def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def chronicler_summaries(archives, runs):
    """Read one Chronicler summary per episode, preferring the applied archive."""
    summaries = {}
    for directory, relative_path in ((archives, 'chronicler-summary.json'),
                                     (runs, 'episode/chronicler-summary.json')):
        for episode_dir in directory:
            number = episode_number(episode_dir.name)
            path = episode_dir / relative_path
            if number is not None and number not in summaries and path.is_file():
                summaries[number] = read_json(path)
    return dict(sorted(summaries.items()))


def near_duplicate_reports(archives, runs, summaries):
    """The original entry-checks artifact and archive key also carry near-duplicate diagnostics."""
    reports = {}
    for number, summary in summaries.items():
        if (report := (summary.get('world_entry_checks') or {}).get('near_duplicates')) is not None:
            reports[number] = report
    filename = 'chronicler-record-world-entry-checks.json'
    for directories, relative in ((archives, 'chronicler'), (runs, 'episode/chronicler')):
        for directory in directories:
            number = episode_number(directory.name)
            path = directory / relative / filename
            if number is None or number in reports or not path.is_file():
                continue
            if (report := read_json(path).get('near_duplicates')) is not None:
                reports[number] = report
    return {str(number): report for number, report in sorted(reports.items())}


def set_aside_entries(summaries):
    grouped = {}
    for number, summary in summaries.items():
        log = summary.get('set_aside', {})
        for role in SET_ASIDE_ROLES:
            records = log.get(role, {} if role == 'resident_growth' else [])
            groups = sorted(records.items()) if role == 'resident_growth' else [(None, records)]
            for resident, entries in groups:
                for item in entries:
                    entry = {'episode': number, 'note': item['note']}
                    if resident is not None:
                        entry['resident'] = resident
                    grouped.setdefault(role, {}).setdefault(item['bucket'], []).append(entry)
    return grouped


def note_groups(ledger):
    return {
        None: vworld.normalize_notes((ledger.get('world_state') or {}).get('world_developing_notes')),
        **{resident: scope.get('developing_notes') or [] for resident, scope in
           ((ledger.get('continuity') or {}).get('residents') or {}).items()},
    }


def promotion_review(ledgers, summaries):
    """Follow eligible notes across saved states, including notes quieted by promotion."""
    review = {}

    def observe(resident, note, number, count, promoted=False):
        if count is None:
            return
        entry = review.setdefault((resident, note['id']), {
            'resident': resident, 'note_id': note['id'], 'text': note.get('text', ''),
            'first_eligible_episode': number, 'episode_count': count, 'promoted_episode': None,
        })
        entry['episode_count'] = max(entry['episode_count'], count)
        if promoted and entry['promoted_episode'] is None:
            entry['promoted_episode'] = number

    for number, (before, after) in sorted(ledgers.items()):
        summary = summaries.get(number, {})
        replies = {None: summary.get('world_reply'), **(summary.get('resident_replies') or {})}
        before_groups, after_groups = note_groups(before), note_groups(after)
        for resident, notes in after_groups.items():
            field = 'world_developing_notes' if resident is None else 'developing_notes'
            ready_count = vworld.ready_count if resident is None else vnotes.ready_count
            promoted_ids = {item['id'] for item in
                            ((replies.get(resident) or {}).get(field) or {}).get('promote', [])}
            if resident is not None:
                scope = after.get('continuity', {}).get('residents', {}).get(resident, {})
                for item in scope.get('growth_history') or []:
                    if item.get('episode_id') == f'episode-{number:03d}' and item.get('field') == field:
                        promoted_ids.update(op['id'] for op in item.get('change', {}).get('promote', []))
            for note in before_groups.get(resident, []):
                observe(resident, note, number, ready_count(note))
            active_before = {note['id'] for note in before_groups.get(resident, []) if note.get('status') == 'active'}
            for note in notes:
                promoted = note['id'] in promoted_ids and note.get('status') == 'quiet'
                count = ready_count({**note, 'status': 'active'} if promoted or note['id'] in active_before else note)
                observe(resident, note, number, count, promoted)
    return [{**entry, 'promoted': entry['promoted_episode'] is not None} for entry in review.values()]


def note_extension_reports(summaries, ledgers, episodes, call_dirs):
    from venus_chronicler import residents_met_tonight

    flags = []
    for number, summary in summaries.items():
        recorded = summary.get('resident_note_extension_flags')
        if recorded is not None:
            flags.extend({'episode': number, 'resident': resident, **flag}
                         for resident, items in sorted(recorded.items()) for flag in items)
            continue

        # Older pilots may have only the confirmed reply or a failure dossier.
        # A successful retry's rejected first reply was not always saved.
        if number not in ledgers:
            continue
        before, _ = ledgers[number]
        old_notes = note_groups(before)
        saved = [(resident, reply, True, None) for resident, reply in (summary.get('resident_replies') or {}).items()]
        dossier_files = {}
        for directory in call_dirs.get(number, []):
            for path in sorted(directory.glob('chronicler-growth-resident-*-failure-attempt-*-reply.json')):
                dossier_files.setdefault(path.name, path)
        for filename, path in dossier_files.items():
            resident = filename.removeprefix('chronicler-growth-resident-').split('-failure-attempt-')[0].split('-attachments-')[0]
            try:
                reply = read_json(path)
            except json.JSONDecodeError:
                continue
            saved.append((resident, reply, False, filename))
        for resident, reply, accepted, call in saved:
            if not isinstance(reply, dict):
                continue
            episode = episodes.get(number)
            met = residents_met_tonight(episode, resident) if episode is not None and resident in (episode.get('residents') or {}) else None
            flags.extend({'episode': number, 'resident': resident, **flag, 'call': call,
                          'dropped': False, 'reply_accepted': accepted}
                         for _, flag in vnotes.extension_flags(old_notes.get(resident, []), reply.get('developing_notes'), met))
    return flags


# Set from 24 real pairs in Pilots 5 and 6: the two repeats scored 0.47 and 0.39, the rest 0.30 or less.
SIMILAR_WAYS = 0.35


def near_duplicate_ways(resident, sheet):
    """Lines in one bond that share wording, for close reading. A scene retold in new words is not caught."""
    for companion, bond in sorted((sheet.get('relationships') or {}).items()):
        ways = [text_of(item) for item in (bond.get('ways') or [])]
        for (i, a), (j, b) in combinations(enumerate(ways, 1), 2):
            left, right = words(a), words(b)
            if left and right and SequenceMatcher(None, left, right, autojunk=False).ratio() >= SIMILAR_WAYS:
                yield {'resident': resident, 'companion': companion, 'lines': [i, j], 'text': [a, b]}


def build_report(root):
    root = Path(root); world = root/'world'; archive = world/'story/archive'
    final = read_json(world/'story/state/ledger.json')
    archives = sorted(archive.glob('episode-*'))
    snapshots = {}
    for a in archives:
        num = episode_number(a.name); before = a/'before'
        manifest = read_json(before/'manifest.json')
        snapshots[num] = {(x['root'], x['rel_path']): before/x['root']/x['rel_path'] if x.get('existed_before') else None for x in manifest['files']}
    numbers = sorted(snapshots)
    def after_file(num, key):
        for later in numbers:
            if later > num and key in snapshots[later]: return snapshots[later][key]
        return world/key[0]/key[1]
    def load_sheet(path):
        if path is None or not path.exists(): return {}
        with path.open('rb') as f: return tomllib.load(f)
    sheets = {p.stem: load_sheet(p) for p in (world/'worldbuilding/characters').glob('*.toml')}
    fields = {'world_entries': [x for x in final.get('world_state', {}).get('world_entries', []) if active(x)], 'open_mysteries': [x for x in final.get('world_state', {}).get('open_mysteries', []) if active(x)], 'world_knowledge': [], 'emergent_traits': [], 'ways': []}
    for sheet in sheets.values():
        for name, items in sheet_fields(sheet).items():
            if name in fields: fields[name].extend(items)
            elif name.endswith('.ways'): fields['ways'].extend(items)
    changes = {}; singles = {}; world_history = {}; ledgers = {}
    for num in numbers:
        ledger_key = ('story', 'state/ledger.json')
        prior_path = snapshots[num].get(ledger_key)
        ledger_path = after_file(num, ledger_key)
        after = read_json(ledger_path) if ledger_path and ledger_path.exists() else {}
        if after:
            world_history[str(num)] = world_counts(after)
        ledgers[num] = (read_json(prior_path) if prior_path and prior_path.is_file() else {}, after)
        changes[str(num)] = {}; singles[str(num)] = {}
        for key, path in snapshots[num].items():
            if key[0] != 'worldbuilding' or not key[1].startswith('characters/') or not key[1].endswith('.toml'): continue
            resident = Path(key[1]).stem
            diff = sheet_changes(sheet_fields(load_sheet(path)), sheet_fields(load_sheet(after_file(num, key))))
            if diff: changes[str(num)][resident] = diff
            growth = final.get('continuity', {}).get('residents', {}).get(resident, {}).get('growth_history', [])
            found = single_episode_additions(diff, growth, num)
            if found: singles[str(num)][resident] = found
    runs = sorted((root/'runs').glob('episode-*'))
    holding = {}; leakage = {}; repeats = {}; resident_episodes = defaultdict(dict)
    episodes = {}
    for run in runs:
        epfile = run/'episode/episode.json'; divfile = run/'diviner/divination.json'
        if not epfile.exists(): continue
        ep = read_json(epfile); num = str(ep.get('episode', episode_number(run.name)))
        if num.isdigit():
            episodes[int(num)] = ep
        if not divfile.exists(): continue
        if num in holding: raise ValueError('Multiple completed runs for episode ' + num)
        dicefile = run/'episode/dice-rolls.json'
        holding[num] = holding_checks(ep, read_json(dicefile) if dicefile.exists() else None); leakage[num] = question_leakage(ep, read_json(divfile)); repeats[num] = repeated_views(ep)
        for resident, texts in resident_texts(ep).items(): resident_episodes[resident][num] = texts
    voice = {}
    for resident, eps in resident_episodes.items():
        voice[resident] = {'images': voice_images([t for texts in eps.values() for t in texts]), 'phrases': recurring_phrases(eps)}
    summaries = chronicler_summaries(archives, runs)
    call_dirs = defaultdict(list)
    for directories, relative in ((archives, 'chronicler'), (runs, 'episode/chronicler')):
        for directory in directories:
            call_dirs[episode_number(directory.name)].append(directory / relative)
    for directory in archives:
        number = episode_number(directory.name)
        path = directory / 'episode.json'
        if number not in episodes and path.is_file():
            episodes[number] = read_json(path)
    visions = defaultdict(list)
    for _, ep in sorted(episodes.items()):
        for resident, told in venus_mysteries.tally(ep).items(): visions[resident].append(told)
    review_ledgers = ledgers or {final.get('last_episode', 0): ({}, final)}
    resident_review = {
        'note_extensions': note_extension_reports(summaries, ledgers, episodes, call_dirs),
        'near_duplicate_ways': [flag for resident, sheet in sheets.items() for flag in near_duplicate_ways(resident, sheet)],
        'eligible_notes': promotion_review(review_ledgers, summaries),
    }
    return {'visions': dict(visions), 'generalization': {'can': can_lines({k: fields[k] for k in ('world_entries','world_knowledge','emergent_traits','open_mysteries')}), 'conditional': conditional_lines({k: fields[k] for k in ('emergent_traits','ways','world_knowledge')}), 'present_states': present_states(fields['world_entries']), 'stale': stale_entries(fields['world_entries'], final.get('last_episode', 0)), 'sheet_changes': changes, 'single_episode_additions': singles}, 'world': {'episode_counts': world_history, 'either_or': either_or(fields['open_mysteries']),
            'near_duplicates': near_duplicate_reports(archives, runs, summaries)}, 'notes': resident_notes(final),
            'resident_review': resident_review, 'narrator': {'holding': holding, 'leakage': leakage, 'repeated_views': repeats}, 'voice': {'residents': voice, 'vocabulary': vocabulary([t for eps in resident_episodes.values() for texts in eps.values() for t in texts])}, 'set_aside': set_aside_entries(summaries)}

def headlines(report):
    g=report['generalization']; w=report['world']; n=report['narrator']; notes=report['notes']['total']
    counts=Counter()
    for residents in g['sheet_changes'].values():
        for fields in residents.values():
            for field, change in fields.items():
                for op, lines in change.items(): counts[(field,op)] += len(lines)
    return {'holding checks': sum(x['checks'] for x in n['holding'].values()), 'holding rolls': sum(x['rolls'] for x in n['holding'].values()), 'holding failed': sum(x['failed'] for x in n['holding'].values()), 'world active by episode': ', '.join(str(v.get('world_entries', {}).get('active', '?')) for v in w['episode_counts'].values()), 'world inactive at end': list(w['episode_counts'].values())[-1].get('world_entries', {}).get('inactive', 0) if w['episode_counts'] else 0, 'open mysteries at end': list(w['episode_counts'].values())[-1].get('open_mysteries', {}).get('active', 0) if w['episode_counts'] else 0, 'emerging themes at end': list(w['episode_counts'].values())[-1].get('emerging_themes', {}).get('active', 0) if w['episode_counts'] else 0, 'notes started': notes['started'], 'notes quieted': notes['quieted'], 'notes extended': notes['extended'], 'world knowledge added / revised / removed': ' / '.join(str(counts[('world_knowledge', op)]) for op in ('added','revised','removed')), 'emergent traits added': counts[('emergent_traits','added')], 'active entries present / past / mixed / unknown': ' / '.join(str(len(g['present_states'][k])) for k in ('present','past','mixed','unknown'))}


MEASURES_GUIDANCE = (
    "**Diagnostic flags only.** Read the generated passages and their inputs before drawing conclusions."
)
SET_ASIDE_HEADING = "## Set-aside / Leak Triage"
RESIDENT_REVIEW_HEADING = "## Notes and bonds for close reading"


def resident_review_markdown(review):
    lines = []
    for flag in review.get('note_extensions', []):
        details = []
        if flag['no_active_notes']:
            details.append('attempted with no active notes')
        if flag['residents_not_met']:
            details.append('residents absent from this resident’s night — ' + ', '.join(flag['residents_not_met']))
        if flag['dropped']:
            details.append('extension dropped')
        elif flag['reply_accepted']:
            details.append('reply accepted')
        else:
            details.append('reply rejected')
        call = f" (`{flag['call']}`)" if flag.get('call') else ''
        note = f"`{flag['note_id']}`" if flag['note_id'] else 'missing note ID'
        lines.append(f"- Episode {flag['episode']:03d}, {flag['resident']}, {note}{call} — "
                     + ', '.join(details))
    for pair in review.get('near_duplicate_ways', []):
        a, b = pair['lines']
        first, second = pair['text']
        lines.append(f"- {pair['resident']} with {pair['companion']}, ways {a} and {b} — “{first}” / “{second}”")
    for note in review.get('eligible_notes', []):
        outcome = (f"promoted in episode {note['promoted_episode']:03d}" if note['promoted']
                   else 'no recorded promotion')
        lines.append(f"- {note['resident'] or 'world'}, `{note['note_id']}` — "
                     f"{note['episode_count']} distinct episodes, {outcome}. {note['text']}")
    return '\n'.join(lines) if lines else 'No notes or bonds flagged in the saved material.'


def set_aside_markdown(grouped, *, heading_level=3):
    if not grouped:
        return "No recorded set-aside entries."

    sections = []
    for role, title in SET_ASIDE_ROLES.items():
        if role not in grouped:
            continue
        sections.append(f"{'#' * heading_level} {title}")
        for bucket, entries in sorted(grouped[role].items()):
            sections.append(f"{'#' * (heading_level + 1)} `{bucket}`")
            for entry in entries:
                location = f"**Episode {entry['episode']:03d}**"
                if 'resident' in entry:
                    location += f" · {entry['resident']}"
                quote = '\n'.join(f"> {line}" for line in entry['note'].split('\n'))
                sections.extend((location, quote))
    return '\n\n'.join(sections)


def markdown(report):
    h=headlines(report); g=report['generalization']; n=report['narrator']
    comparisons = sum(len(item.get('comparisons', [])) for item in report['world'].get('near_duplicates', {}).values())
    out=['## Generalization', f"- Can lines: {sum(map(len,g['can'].values()))}; conditional lines: {sum(map(len,g['conditional'].values()))}; stale entries: {len(g['stale'])}.", f"- World knowledge added / revised / removed: {h['world knowledge added / revised / removed']}; emergent traits added: {h['emergent traits added']}.", f"- Active entry tense (present / past / mixed / unknown): {h['active entries present / past / mixed / unknown']}.", f"- Single-episode additions: {sum(len(lines) for residents in g['single_episode_additions'].values() for lines in residents.values())}.", '## World chronicler', f"- Active world entries by episode: {h['world active by episode']}; inactive at end: {h['world inactive at end']}.", f"- Final open mysteries: {h['open mysteries at end']}; emerging themes: {h['emerging themes at end']}; either/or matches: {len(report['world']['either_or'])}.", f"- Logged near-duplicate comparisons: {comparisons}.", '## Resident notes', f"- Started: {h['notes started']}; quieted: {h['notes quieted']}; extended: {h['notes extended']}.", '## Narrator', f"- Holding checks: {h['holding checks']}; recorded rolls: {h['holding rolls']}; failed: {h['holding failed']}; held: {sum(x['held'] for x in n['holding'].values())}.", f"- Question overlap of at least five words: {sum(x['hit'] for items in n['leakage'].values() for x in items)}; repeated views: {sum(map(len,n['repeated_views'].values()))}.", '## Voice', f"- Residents measured: {len(report['voice']['residents'])}; vocabulary candidates: {len(report['voice']['vocabulary'])}. Full matches and per-episode details are available in JSON."]
    for told in (report.get('visions') or {}).values():
        out += [f"## Visions from Venus: {told[0]['name']} ({len(told)} night(s))", *venus_mysteries.tally_lines(told)]
    return '\n\n'.join((MEASURES_GUIDANCE, '\n'.join(out), SET_ASIDE_HEADING,
                        set_aside_markdown(report.get('set_aside', {})), RESIDENT_REVIEW_HEADING,
                        resident_review_markdown(report.get('resident_review', {}))))


def compare_markdown(report_a, report_b):
    a, b = headlines(report_a), headlines(report_b)
    rows = ['| Measure | A | B |', '|---|---:|---:|']
    rows.extend(f'| {key} | {a[key]} | {b[key]} |' for key in a)
    pairs = [sum(len(item.get('comparisons', [])) for item in report['world'].get('near_duplicates', {}).values())
             for report in (report_a, report_b)]
    rows.append(f'| Logged near-duplicate comparisons | {pairs[0]} | {pairs[1]} |')
    return '\n\n'.join((
        MEASURES_GUIDANCE, '\n'.join(rows), SET_ASIDE_HEADING,
        '### Run A', set_aside_markdown(report_a.get('set_aside', {}), heading_level=4),
        '### Run B', set_aside_markdown(report_b.get('set_aside', {}), heading_level=4),
        RESIDENT_REVIEW_HEADING,
        '### Run A', resident_review_markdown(report_a.get('resident_review', {})),
        '### Run B', resident_review_markdown(report_b.get('resident_review', {})),
    ))

def main():
    parser=argparse.ArgumentParser(description=__doc__); sub=parser.add_subparsers(dest='command',required=True)
    r=sub.add_parser('report'); r.add_argument('run'); r.add_argument('--json',dest='output')
    c=sub.add_parser('compare'); c.add_argument('run_a'); c.add_argument('run_b')
    args=parser.parse_args()
    if args.command == 'report':
        report=build_report(args.run); print(markdown(report))
        if args.output: Path(args.output).write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    else:
        print(compare_markdown(build_report(args.run_a), build_report(args.run_b)))

if __name__ == '__main__': main()



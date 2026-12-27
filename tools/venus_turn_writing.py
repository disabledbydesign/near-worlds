"""Build a director's notes and a creature's page from the pieces of a turn."""
from __future__ import annotations

import json
import string
import tomllib
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

import venus_context as vctx
import venus_steps as steps

ROOT = Path(__file__).resolve().parent.parent / 'prompts' / 'turn-writing'
with (ROOT / 'labels.toml').open('rb') as source:
    LABELS = tomllib.load(source)
TURN, SMALL, LEADS = 'turn', 'small', 'leads'


def join(*parts: Any) -> str:
    return '\n\n'.join(str(part).strip() for part in parts if part and str(part).strip())


def fill(template: str, **values: Any) -> str:
    """Fill named slots, omitting a paragraph or list line with an empty required value."""
    formatter = string.Formatter()
    def line(text: str) -> str:
        parsed = list(formatter.parse(text))
        for _, name, _, _ in parsed:
            if name is not None and name.rstrip('?') not in values:
                raise KeyError(name.rstrip('?'))
        if any(name is not None and not name.endswith('?') and not values[name] for _, name, _, _ in parsed):
            return ''
        out = ''
        for literal, name, _, _ in parsed:
            out += literal
            if name is not None:
                value = values[name.rstrip('?')]
                if value:
                    out += (' ' if name in ('question?', 'fast?') else '') + str(value)
        return out
    paragraphs = []
    for paragraph in template.strip().split('\n\n'):
        if paragraph.startswith('- '):
            result = '\n'.join(filter(None, (line(item) for item in paragraph.split('\n'))))
        else:
            result = line(paragraph)
        if result:
            paragraphs.append(result)
    return '\n\n'.join(paragraphs)


def told(pieces: list, opening: bool = False) -> str:
    """Tell named pieces in the order of the shared labels."""
    order = {key: (i, row) for i, row in enumerate(LABELS['piece']) for key in row['from']}
    for key, _ in pieces:
        if key not in order:
            raise ValueError(f'No label for piece {key!r}')
    out = []
    for key, body in sorted(pieces, key=lambda item: order[item[0]][0]):
        row = order[key][1]
        label = row['label'] or (row.get('opening', '') if opening else '')
        if not label or not body.strip():
            continue
        body = body.strip()
        if body.startswith('- '):
            body = '\n' + body if '\n- ' in body else body[2:]
        if body[:1].islower():
            body = body[0].upper() + body[1:]
        out.append(f'**{label}:** {body}')
    return join(*out)


@dataclass(frozen=True)
class Given:
    """What a conversation message gave, apart from its question."""
    pieces: list
    memories: list = field(default_factory=list)
    kind: str = TURN

    def __post_init__(self) -> None:
        if self.kind not in (TURN, SMALL, LEADS):
            raise ValueError(f'Unknown kind: {self.kind}')


@dataclass
class Turn:
    """The facts, history and voice needed to write one turn."""
    old: Any
    character: dict
    raw_card: dict
    name: str
    mood: str
    sudden: bool = False
    question: str | None = None
    before: str | None = None
    notes: dict = field(default_factory=dict)
    calls: list = field(default_factory=list)
    trouble: Counter = field(default_factory=Counter)

    def __post_init__(self) -> None:
        self.standing, self.given = self.old.standing, self.old.given
        self.messages, self.situations = self.old.messages, self.old.situations
        self.where, self.card, self.feeling = self.old.where, self.old.card, self.old.feeling
        self.asked = self.old.asked
        self.meeting = self.where.block_id == 'exchange_situation'

    def block(self, *ids: str) -> str:
        text = join(*(b.text for b in self.standing if b.block_id in ids))
        for row in LABELS['heading']:
            text = text.replace(row['engine'], row['plain'].replace('{whose}', self.name + "'s"))
        original = vctx.load_block_text()['world_knowledge']['intro']
        return text.replace(original, LABELS['words']['world_knowledge.intro'])

    def plain(self, text: str) -> str:
        for row in LABELS['phrase']:
            text = text.replace(row['engine'], row['plain'])
        return text

    def earlier(self, opening: bool = False) -> str:
        sources = [g.memories for g in self.situations if g]
        if opening:
            sources = sources[:1]
        else:
            sources += [b.parts.get('memories', []) for b in self.given if b.block_id == 'recalled_memories']
        seen, lines = set(), []
        for group in sources:
            for item in group:
                key = (item['episode'], item['when'], item['text'])
                if key not in seen:
                    seen.add(key)
                    lines.append(LABELS['memories']['item'].format(**item))
        return join(LABELS['memories']['heading'], LABELS['memories']['intro'], '\n'.join(lines)) if lines else ''

    def sofar(self) -> str:
        words, n = [], 0
        for i, message in enumerate(self.messages):
            if message['role'] == 'system':
                continue
            if message['role'] == 'user':
                given = self.situations[i]
                if given is None:
                    raise ValueError('A conversation message has no saved pieces')
                # A small call that leads into its turn stands under that turn's heading. One that stands alone has none, and is no turn.
                led = i >= 2 and self.situations[i - 2] and self.situations[i - 2].kind == LEADS
                begins = n == 0 and given.kind == TURN
                head = '' if led or given.kind == SMALL else LABELS['so_far']['opening'] if n == 0 else LABELS['so_far']['turn'].format(n=n)
                mood = LABELS['so_far']['mood'].format(mood=self.plain(self.mood), tone=LABELS['so_far']['tone']) if begins else ''
                n += given.kind == TURN
                lead = ''
                if given.kind == LEADS and any(key == 'body_first.ask' for key, _ in given.pieces):
                    lead = vctx.load_block_text(steps=True)['body_first']['ask'].partition('\n\n')[2].strip()
                pieces = [list(piece) for piece in given.pieces]
                for piece in pieces:
                    if piece[0] == 'body_first.then':
                        ending = vctx.load_block_text()['body_first']['then'].partition('\n\n')[2]
                        if ending and not piece[1].endswith(ending):
                            piece[1] += '\n\n' + ending
                words.append(join(head, told(pieces), lead, mood))
            elif i and self.situations[i - 1] and self.situations[i - 1].kind != LEADS:
                try:
                    reply = json.loads(message['content'])
                except ValueError:
                    reply = message['content']
                text = steps.said(reply, self.old.say, self.old.off_page, self.old.says_whose)
                words.append(LABELS['so_far']['wrote_opening' if n == 1 and self.situations[i - 1].kind == TURN else 'wrote'].format(words=text))
        return join(LABELS['so_far']['heading'], *words)

    def now(self, places: bool = False) -> str:
        pieces = [list(piece) for piece in self.where.parts.get('pieces', [])]
        for key, body in self.card.get('pieces', []):
            if key != 'voice_card.carrying' or self.meeting:
                pieces.append([key, body])
        unseen_keys = {key for row in LABELS['piece'] if row['label'] in LABELS['unseen']['labels'] for key in row['from']}
        before = told([p for p in pieces if p[0] not in unseen_keys])
        after = told([p for p in pieces if p[0] in unseen_keys])
        feeling = LABELS['now']['feeling'].format(feeling=self.feeling) if self.plain(self.feeling) != self.plain(self.mood) else ''
        maps = next((b.text for b in self.standing if b.block_id in steps.MAPS), '') if places else ''
        if maps:
            maps = maps.replace(vctx.load_block_text()['evening']['places'].split('{places}')[0].strip(), LABELS['now']['places'])
        return join(LABELS['now']['heading'], feeling, before, maps, after)

    def written(self) -> str:
        lines = [self.old.say('of_a_part', Part=steps._capital(q.part), ask=q.answer) if q.box not in self.old.says_whose else q.answer for q in self.asked if q.part and q.answer]
        return join(LABELS['now']['written'], *lines) if lines else ''

    def sees(self, register: bool = True) -> str:
        phrases = LABELS['phrases']
        normal = (self.character.get('misreading') or {}).get('normal_for_me') or []
        items = '\n'.join('- ' + item for item in normal)
        takes = phrases['takes_for_granted'].format(items=items)
        metaphor = (self.character.get('turn_writing') or {}).get('metaphors', '')
        return join(takes, phrases['metaphors'].format(metaphors=metaphor) if register and metaphor else '')

    def _director(self, opening: bool) -> list[dict]:
        kind = 'opening' if opening else 'turn'
        if opening:
            first = next(g for g in self.situations if g and g.kind == TURN)
            before_this = join(self.earlier(True), LABELS['begins']['heading'], told(first.pieces, opening=True), LABELS['begins']['mood'].format(mood=self.plain(self.mood), tone=LABELS['so_far']['tone']), LABELS['begins']['about_to'].format(Name=self.name[0].upper() + self.name[1:]))
        else:
            last = LABELS['so_far']['last_notes'].format(name=self.name, feels=self.before) if self.before else ''
            before_this = join(self.earlier(), self.sofar(), last, self.now(), self.written())
        phrases, what = LABELS['phrases'], LABELS['what']
        values = dict(name=self.name, Name=self.name[0].upper() + self.name[1:], world=self.block('seed_vibe_tone', 'seed_tone_guardrails'), self=self.block('character_self', 'character_personality', 'character_body_vocab', 'character_known_others'), how_it_sees=self.sees(), voice=(self.character.get('turn_writing') or {}).get('voice') or self.card.get('own_voice', ''), moves=self.card.get('moves', ''), paragraphs=(self.character.get('storytelling') or {}).get('paragraphs', ''), misreads=(self.character.get('misreading') or {}).get('root', ''), before_this=before_this, what=what[kind], met=what[kind + '_met'], mood_so_far=what[kind + '_mood'], misread_ask='' if opening else phrases['misread_ask'].format(name=self.name))
        return self._template('director.md', values)

    def opening_director(self) -> list[dict]:
        return self._director(True)

    def director(self) -> list[dict]:
        return self._director(False)

    def writer(self) -> list[dict]:
        phrases = LABELS['phrases']
        now = self.now(places=True)
        unseen = phrases['or'].join(f'**{label}**' for label in LABELS['unseen']['labels'] if f'**{label}:**' in now)
        personality = self.block('character_personality').partition('\n')[2]
        lens = join(personality, self.sees(False), phrases['understands'])
        guidance = self.notes.get('writing_guidance', '')
        if isinstance(guidance, list):
            guidance = '\n'.join('- ' + note for note in guidance)
        notes = fill((ROOT / 'notes.md').read_text(), feels=self.notes.get('how_they_feel', ''), drives=self.notes.get('what_drives_them', ''), guidance=guidance) if self.notes else ''
        values = dict(name=self.name, world=self.block('seed_vibe_tone', 'seed_lakeside_environment', 'seed_sky_deep_conversation', 'seed_tone_guardrails'), self=self.block('character_self', 'character_body_vocab'), knows=self.block('character_world_knowledge'), others_and_story=self.block('character_known_others', 'resident_story_so_far'), before_this=join(self.earlier(), self.sofar(), now, self.written()), lens=lens, voice=(self.character.get('turn_writing') or {}).get('voice') or self.card.get('own_voice', ''), notes=notes, takes_things=self.card.get('takes_things', ''), attitude=self.raw_card.get('attitude', ''), habit=self.raw_card.get('habit', ''), fast=phrases['fast'] if self.sudden else '', sees=phrases['sees_a_meeting' if self.meeting else 'sees_a_round'], question=self.question if not self.meeting and not self.sudden else '', unseen=unseen)
        return self._template('writer.md', values)

    def _template(self, filename: str, values: dict) -> list[dict]:
        text = (ROOT / filename).read_text()
        standing, turn = text.split('<<turn>>')
        return steps._messages(fill(standing.removeprefix('<<standing>>'), **values), fill(turn, **values))

    def _ask(self, caller: Callable, label: str, messages: list, schema: dict | None) -> Any:
        got = caller(label, messages, schema)
        self.calls.append({'label': label, 'seconds': got.get('seconds') or 0, 'messages': messages, 'reply': got['parsed']})
        return got['parsed']

    def _direct(self, caller: Callable, label: str, opening: bool = False) -> dict:
        shape = {'type': 'object', 'properties': {'how_they_feel': {'type': 'string'}, 'what_drives_them': {'type': 'string'}, 'writing_guidance': {'type': 'array', 'minItems': 10, 'maxItems': 12, 'items': {'type': 'string'}}}, 'required': ['how_they_feel', 'what_drives_them', 'writing_guidance']}
        for suffix in ('', '.again'):
            got = self._ask(caller, label + '.director' + suffix, self.opening_director() if opening else self.director(), shape)
            if isinstance(got, dict) and all(isinstance(got.get(k), str) and got[k].strip() for k in ('how_they_feel', 'what_drives_them')) and isinstance(got.get('writing_guidance'), list) and 10 <= len(got['writing_guidance']) <= 12 and all(isinstance(x, str) and x.strip() for x in got['writing_guidance']):
                self.notes = self.old.let_through(got)   # the notes may have picked up something from above the water
                return self.notes
            self.trouble['written without the director' if suffix else 'director asked again'] += 1
        self.notes = {}
        return self.notes

    def direct_opening(self, caller: Callable, label: str) -> dict:
        return self._direct(caller, label, opening=True)

    def small_questions(self) -> None:
        """The choices asked after the page belong here in the next piece."""

    def write(self, caller: Callable, label: str) -> dict:
        self._direct(caller, label)
        page = ''
        for suffix in ('', '.again'):
            got = self._ask(caller, label + '.writer' + suffix, self.writer(), None)
            page = got.strip() if isinstance(got, str) else ''
            if page:
                break
            self.trouble['page left empty' if suffix else 'page asked again'] += 1
        return {'parsed': {'what_i_do': page}, 'raw': {}, 'seconds': round(sum(c['seconds'] for c in self.calls), 1)}


def begin(state: dict, character: dict, turn: dict, own: list[dict], schema: dict, let_through: Callable = lambda value: value, *, sudden: bool = False, question: str | None = None, before: str | None = None) -> Turn:
    """Prepare a turn without changing the engine's existing writing path."""
    old = steps.begin(state, character, turn, own, schema, let_through)
    mood = next(b.parts['starts_as'] for b in state['standing'] if b.block_id == 'character_tonight')
    return Turn(old, character, turn.get('card') or {}, vctx.display_name(state['name']), mood, sudden, question, before)

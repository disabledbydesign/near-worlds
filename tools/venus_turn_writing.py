"""Build a director's notes and a creature's page from the pieces of a turn."""
from __future__ import annotations

import json
import string
import tomllib
from collections import Counter
from dataclasses import dataclass, field, replace
from itertools import groupby
from pathlib import Path
from typing import Any, Callable

import venus_context as vctx

import venus_own_parts as vown
import venus_sheets as vsheets
import venus_voice as vvoice


ROOT = Path(__file__).resolve().parent.parent / 'prompts' / 'turn-writing'
HOW_MANY_NOTES = (10, 12, 'ten to twelve')   # what a director is asked for, besides the boxes of its own a turn may have
ITS_OWN_BOX = (2, 3)
with (ROOT / 'labels.toml').open('rb') as source:
    LABELS = tomllib.load(source)
# The same, for a body that notices in parts with no single "I" inside it: its own lines stand in for the ones that say "you".
IN_PARTS = {**LABELS, **{table: {**LABELS.get(table, {}), **lines} for table, lines in LABELS['gathers'].items()}, 'in_parts': True}
TURN, SMALL, LEADS = 'turn', 'small', 'leads'
# Small answers about what reached the creature, which can only be given with that in front of it.
ABOUT_WHAT_CAME = {'notices', 'how_i_read_it', 'do_i_follow', 'what_venus_showed_me'}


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


def words_for(character: dict) -> dict:
    """The shared words around a creature's turn: a body in parts has its own."""
    return IN_PARTS if vctx._gathers(character) else LABELS


def label_of(row: dict, words: dict) -> str:
    return words.get('in_parts') and row.get('gathers') or row['label']


def told(pieces: list, opening: bool = False, words: dict = LABELS) -> str:
    """Tell named pieces in the order of the shared labels."""
    order = {key: (i, row) for i, row in enumerate(LABELS['piece']) for key in row['from']}
    for key, _ in pieces:
        if key not in order:
            raise ValueError(f'No label for piece {key!r}')
    out = []
    for key, body in sorted(pieces, key=lambda item: order[item[0]][0]):
        row = order[key][1]
        label = label_of(row, words) or (words.get('in_parts') and row.get('gathers_opening') or row.get('opening', '') if opening else '')
        if not label or not body.strip():
            continue
        body = body.strip()
        if row.get('as_it_is'):
            out.append(body)
            continue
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


ACT = "what_i_do"
AWAKE = "awake_parts"   # the one box that holds several: a question for each part that is awake
# What a part is at by itself is told in whole sentences that say themselves which part they mean, so no name goes before them.
SAYS_WHOSE = ("thread",)

# ---- which steps see each piece of the standing prompt, by its block's name in context-map.toml ----
# Boxes of an evening that are not prose: choices, and what only code reads.
NOT_PROSE = frozenset({"where_i_go", "move_to", "pulling_away", "do_i_follow", "journey_choice", vvoice.MEANS, vown.INQUIRE, vown.HOLD, vown.SEES, "part", "gathering"})


WONDERED = 'wondered_on_page'   # copied from the page, for memory: the page itself already tells it

# ---- the questions of one turn ----

@dataclass
class Question:
    """One thing asked of the creature: a box, or its share of a box that holds several answers."""
    box: str
    ask: str
    may_be_empty: bool = False
    part: str | None = None       # whose answer it is, in `awake_parts`
    for_all: str | None = None    # the question asked once for every part, where the sheet has it in those words too
    answer: str | None = None


def questions(schema: dict, own: list[dict], asks: dict[str, str], catches: list[str], say: Callable) -> list[Question]:
    """The turn's boxes in today's order, each sent to its step. `asks`: the shared questions, as the turn's own instructions word them."""
    mine, out = {q["key"]: q for q in own}, []
    for name, value in schema["properties"].items():
        if name == AWAKE:
            fields = value["items"]["properties"]
            parts, keys = fields["part"]["enum"], [key for key in fields if key != "part"]
            # Part by part; but one question asked once for all of them needs them side by side.
            pairs = [(p, k) for k in keys for p in parts] if any(mine[k].get("ask_for_all") for k in keys) else [(p, k) for p in parts for k in keys]
            out += [Question(key, mine[key]["ask"], _may_be_empty(fields[key], mine[key]["ask"]), part,
                             for_all=mine[key].get("ask_for_all")) for part, key in pairs]
            continue
        q = mine.get(name)
        if name == "notices":
            if value.get("minItems", 0) != len(catches):
                raise ValueError(f"{len(catches)} things were caught, and the reply has room for {value.get('minItems', 0)}")
            if len(catches) == 1:
                out.append(Question("how_i_read_it", asks["how_i_read_it"]))
            elif catches:   # each thing is read for itself, or it would be remembered by a reading made of another
                out.append(Question("notices", "\n  ".join([asks["notices"], *(f"- `{key}`: {asks[key]}" for key in ("notice", "how_i_read_it"))])))
            continue
        if name not in {"how_i_read_it", "move_to", "do_i_follow", "journey_choice", "pulling_away", "what_i_mean_by_it", "what_this_place_is_to_me", "what_venus_showed_me", "how_it_feels_in_me", "how_my_body_shows_it"}:
            continue
        if not q and name not in asks:
            continue
        ask = q["ask"] if q else asks[name]
        out.append(Question(name, ask, _may_be_empty(value, ask)))
    return out


def _may_be_empty(shape: dict, ask: str) -> bool:
    return "null" in shape["type"] if isinstance(shape.get("type"), list) else vvoice.may_come_to_nothing(ask)


def _capital(text: str) -> str:
    return text[:1].upper() + text[1:]


def _numbered(line: str) -> tuple[str, str] | None:
    """Read a numbered answer at the start of a line."""
    text = line.lstrip(" \t")
    text = text.lstrip("*")
    n = 0
    while n < len(text) and text[n].isdigit():
        n += 1
    if not n or n == len(text) or text[n] not in ".)":
        return None
    number, rest = text[:n], text[n + 1:].lstrip("*")
    if rest and rest[0].isdigit():
        return None
    return number, rest.lstrip(" \t")


def answers_in(text: Any, many: int) -> list[str] | None:
    """Read answers numbered in order; a single answer may be unnumbered."""
    if not isinstance(text, str):
        return None
    text = text.strip()
    lines = text.splitlines()
    if many == 1:
        first = _numbered(lines[0]) if lines else None
        return ["\n".join([first[1], *lines[1:]]).strip() if first and first[0] == "1" else text]
    answers = []
    for line in lines:
        numbered = _numbered(line)
        if numbered:
            if numbered[0] != str(len(answers) + 1):
                return None
            answers.append([numbered[1]])
        elif answers:
            answers[-1].append(line)
        elif line:
            return None
    return ["\n".join(answer).strip() for answer in answers] if len(answers) == many else None


def is_nothing(text: str) -> bool:
    return " ".join("".join(c if "a" <= c <= "z" else " " for c in text.lower()).split()) == vvoice.NOTHING

def _plainly(text: str) -> str:
    """For asking whether copied words are on a page: spacing, emphasis marks and curled quotes do not count."""
    for curled, straight in (('\u2019', "'"), ('\u2018', "'"), ('\u201c', '"'), ('\u201d', '"'), ('*', ''), ('_', '')):
        text = text.replace(curled, straight)
    return ' '.join(text.split()).strip('"').casefold()


def _fits(value: Any, shape: dict) -> bool:
    if "enum" in shape:
        return value in shape["enum"]
    kinds = shape.get("type", [])
    kinds = kinds if isinstance(kinds, list) else [kinds]
    if isinstance(value, list) and "array" in kinds:
        return (len(value) >= shape.get("minItems", 0) and len(value) <= shape.get("maxItems", len(value))
                and all(_fits(item, shape.get("items", {})) for item in value))
    if isinstance(value, dict) and "object" in kinds:
        properties = shape.get("properties", {})
        return all(key in value for key in shape.get("required", [])) and all(
            key not in value or _fits(value[key], subshape) for key, subshape in properties.items())
    return any((kind == "string" and isinstance(value, str)) or (kind == "null" and value is None)
               or (kind == "boolean" and isinstance(value, bool))
               or (kind == "integer" and isinstance(value, int) and not isinstance(value, bool)) for kind in kinds)


def said(reply: Any, say: Callable, off_page: frozenset[str] = frozenset(), says_whose: frozenset[str] = frozenset()) -> str:
    """A saved reply in the creature's own words, in order, with what was only for code left out. `says_whose`: its boxes whose
    answers need no part's name before them."""
    out: list[str] = []
    def gather(value: Any) -> None:
        if isinstance(value, str) and value.strip():
            out.append(value.strip())
        elif isinstance(value, list):
            for x in value:
                gather(x)
        elif isinstance(value, dict) and isinstance(value.get("part"), str) and "place" not in value:
            if words := said({k: v for k, v in value.items() if k != "part" and k not in says_whose}, say, off_page):
                out.append(say("of_a_part", Part=_capital(value["part"]), ask=words))
            gather({k: v for k, v in value.items() if k in says_whose})
        elif isinstance(value, dict):
            for key, x in value.items():
                if key == "own_boxes":   # a reply kept as it was settled: only what is not already there under a shared name
                    gather([b["text"] for b in x if b.get("on_page", True) and not any(b["text"].strip() in have for have in out)])
                elif key not in NOT_PROSE and key not in off_page:
                    gather(x)
    gather(reply)
    return " ".join(out)



def plain(text: str) -> str:
    for row in LABELS['phrase']:
        text = text.replace(row['engine'], row['plain'])
    return text


def lived(messages: list[dict], situations: list[Any], mood: str, say: Callable, off: frozenset[str] = frozenset(), whose: frozenset[str] = frozenset(),
          shared: dict = LABELS) -> list[str]:
    """A creature's evening as it met it: what it was given each time, in the plain labels, and what it wrote. `situations`: the pieces
    kept for each message, at the same positions. `off` and `whose`: `off_page` and `says_whose` of its sheet. `shared`: `words_for` it."""
    so_far, answered = shared['so_far'], '_gathers' if shared.get('in_parts') else ''
    words, n = [], 0
    for i, message in enumerate(messages):
        if message['role'] == 'system':
            continue
        if message['role'] == 'user':
            given = situations[i]
            if given is None:
                raise ValueError('A conversation message has no saved pieces')
            # A small call that leads into its turn stands under that turn's heading. One that stands alone has none, and is no turn.
            led = i >= 2 and situations[i - 2] and situations[i - 2].kind == LEADS
            begins = n == 0 and given.kind == TURN
            head = '' if led or given.kind == SMALL else so_far['opening'] if n == 0 else so_far['turn'].format(n=n)
            began = so_far['mood'].format(mood=plain(mood), tone=so_far['tone']) if begins else ''
            n += given.kind == TURN
            lead = ''
            if given.kind == LEADS and any(key == 'body_first.ask' for key, _ in given.pieces):
                lead = vctx.load_block_text(steps=True)['body_first']['ask' + answered].partition('\n\n')[2].strip()
            pieces = [list(piece) for piece in given.pieces]
            for piece in pieces:
                if piece[0] == 'body_first.then':
                    ending = vctx.load_block_text()['body_first']['then' + answered].partition('\n\n')[2]
                    if ending and not piece[1].endswith(ending):
                        piece[1] += '\n\n' + ending
            words.append(join(head, told(pieces, words=shared), lead, began))
        elif i and situations[i - 1] and situations[i - 1].kind != LEADS:
            try:
                reply = json.loads(message['content'])
            except ValueError:
                reply = message['content']
            text = said(reply, say, off, whose)
            if text:   # a choice from a list says nothing on the page: what came of it is told next
                words.append(so_far['wrote_opening' if n == 1 and situations[i - 1].kind == TURN else 'wrote'].format(words=text))
    return words


def night(state: dict, character: dict) -> str:
    """A creature's evening so far from its own side, for the Narrator. `state` as for `begin`."""
    name = vctx.display_name(state['name'])
    say = lambda key, **v: vctx.block_text_line(f'writing_steps.{key}', name=name, whose=f"{name}'s", **v)
    mood = next(b.parts['starts_as'] for b in state['standing'] if b.block_id == 'character_tonight')
    return join(*lived(state['messages'], state['situations'], mood, say, off_page(character), says_whose(character), words_for(character)))


def situation_of(blocks: list) -> Given:
    """What a turn was given, from the blocks its prompt was assembled from."""
    return Given([piece for b in blocks for piece in b.parts.get('pieces', []) if b.block_id in ('round_situation', 'exchange_situation')],
                 [memory for b in blocks if b.block_id == 'recalled_memories' for memory in b.parts.get('memories', [])])


def begin(state: dict, character: dict, turn: dict, own: list[dict], schema: dict, let_through: Callable = lambda value: value, *, sudden: bool = False, question: str | None = None, before: str | None = None,
          arriving: dict | None = None, how_it_unfolds: list[str] = (), amiss: str | None = None) -> Turn:
    """One turn, ready to write. `state`: the creature's evening so far (`name`, `messages` before this turn, `standing`, `situations`,
    `feels_now`). `turn`: what the turn's prompt is assembled from. `own` and `schema`: the boxes the one form would have."""
    text = vctx.load_block_text(turn.get("prompts_dir"), steps=True)
    ctx = {"block_text": text, "block_text_used": set(), "own_wording": text["gathers"] if vctx._gathers(character) else {}}
    name = vctx.display_name(state["name"])
    # Before it has said how it feels, what it feels is how the evening found it. A thing clean forgotten is gone from the feeling too.
    felt = state.get("feels_now") or next(b.parts["starts_as"] for b in state["standing"] if b.block_id == "character_tonight")
    say = lambda key, **v: vctx._t(ctx, key if "." in key else f"writing_steps.{key}", **{"name": name, "whose": f"{name}'s", **v})
    standing = [replace(b, text=_map(b, say) if turn.get("round_data") else "") if b.block_id.startswith("places_for_") else b for b in state["standing"]]
    mood = next(b.parts['starts_as'] for b in state['standing'] if b.block_id == 'character_tonight')
    return Turn(
        standing=standing, given=vctx.assemble_context(**turn, steps=True).blocks, messages=state["messages"], situations=state["situations"], schema=schema,
        own=[{**q, "ask": vctx._t(ctx, "voice_card.habit_asked", habit=turn["card"]["habit"]) if q["key"] == vvoice.HABIT else vvoice.in_this_way(q["ask"], steps=True),
              **({"ask_for_all": vvoice.in_this_way(q["ask_for_all"], steps=True)} if q.get("ask_for_all") else {})} for q in own],
        feeling=let_through(state.get("felt_without_it", {}).get(felt, felt)), let_through=let_through, off_page=off_page(character), says_whose=says_whose(character), say=say,
        together=frozenset(p for p in (turn["card"].get("body") or {}).get("awake") or [] if len(vvoice.members(turn["card"], p)) > 1),
        character=character, raw_card=turn.get('card') or {}, name=name, mood=mood, sudden=sudden, question=question, before=before, arriving=arriving, how_it_unfolds=list(how_it_unfolds), amiss=amiss)


def _map(block: Any, say: Callable) -> str:
    """The places it knows, for a turn that can end somewhere else: all by name in one line, then only those it has something written of."""
    names, drawn = block.parts["names"], block.parts["drawn"]
    return drawn if block.parts["all_drawn"] else _join(say("evening.places", places="; ".join(names)), drawn)


def own_of(character: dict) -> list[dict]:
    """Every question on its sheet."""
    return [q for asked in (character.get("questions") or {}).values() for q in asked]


def off_page(character: dict) -> frozenset[str]:
    """A creature's own boxes that are for code and never for the page."""
    return frozenset(q["key"] for q in own_of(character) if q.get("on_page") is False)


def says_whose(character: dict) -> frozenset[str]:
    """A creature's own boxes whose answers need no part's name before them."""
    return frozenset(q["key"] for q in own_of(character) if q["kind"] in SAYS_WHOSE)


def _join(*pieces: str | None) -> str:
    return "\n\n".join(p.strip() for p in pieces if p and p.strip())


def _boxes(asked: list[Question]) -> str:
    return "\n".join(f"- `{q.box}`: {q.ask}" for q in asked)


def _messages(system: str, user: str) -> list[dict]:
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def summary(turns: list[dict]) -> str:
    """One line for the night's report. Nothing a creature wrote."""
    trouble = sum((Counter(t["trouble"]) for t in turns), Counter())
    return f"{len(turns)} turns, {sum(len(t['calls']) for t in turns)} calls; " + ("; ".join(f"{what}: {n}" for what, n in sorted(trouble.items())) or "every step was read the first time")


@dataclass
class Turn:
    """Everything one turn is written from. `standing`: the blocks of the creature's standing prompt. `given`: this turn's blocks,
    assembled for steps. `say(key, **values)` fills a line of block-text.toml [writing_steps]."""
    standing: list[Any]
    given: list[Any]
    messages: list[dict]              # the conversation before this turn
    situations: list[Any]    # what each of those was given, at the same positions
    schema: dict
    own: list[dict]
    feeling: str
    say: Callable
    off_page: frozenset[str] = frozenset()
    says_whose: frozenset[str] = frozenset()
    together: frozenset[str] = frozenset()   # the names that stand for several parts at one thing
    let_through: Callable = lambda value: value
    asked: list[Question] = field(default_factory=list)
    notes: dict = field(default_factory=dict)
    calls: list[dict] = field(default_factory=list)
    trouble: Counter = field(default_factory=Counter)
    character: dict = field(default_factory=dict)
    raw_card: dict = field(default_factory=dict)
    name: str = ''
    mood: str = ''
    sudden: bool = False
    question: str | None = None
    before: str | None = None
    arriving: dict | None = None      # it has only just come into a place: `place`, `first`, and what is known of it (`own` or `like`)
    how_it_unfolds: list[str] = field(default_factory=list)   # how what reached it came, in the Narrator's words. For the director alone.

    amiss: str | None = None          # what it now sees the answer to did not go as it meant: a `gesture`, or a `try`. For the director alone.

    def __post_init__(self) -> None:
        blocks = {b.block_id: b for b in self.given}
        self.where = blocks.get("round_situation") or blocks.get("exchange_situation") or blocks.get("journal_situation") or blocks["evening_situation"]
        self.card = blocks["turn_recap"].parts
        self.words = words_for(self.character)
        self.in_parts = bool(self.words.get('in_parts'))
        self.meeting = self.where.block_id == 'exchange_situation'
        self.looking_back = self.where.block_id == 'journal_situation'
        asks = next((b.parts["asks"] for b in self.given if "asks" in b.parts), {})
        self.asked = questions(self.schema, self.own, asks, self.where.parts.get("catches") or [], self.say) if self.schema else []

    def writing(self, asked: list[Question]) -> list[dict]:
        many = Counter(q.for_all for q in asked if q.for_all)
        lines = []
        for once, group in groupby(enumerate(asked, 1), lambda item: item[1].for_all if many[item[1].for_all] > 1 else None):
            group = list(group)
            if once:
                lines.append(vvoice.only_where(once, **{vvoice.NOTHING: group[0][1].may_be_empty, vvoice.TOGETHER: any(q.part in self.together for _, q in group)}))
            for n, q in group:
                ask = vvoice.only_where(q.ask, **{vvoice.NOTHING: q.may_be_empty, vvoice.TOGETHER: q.part in self.together})
                word = self.say('a_part', Part=_capital(q.part)) if once else self.say('of_a_part', Part=_capital(q.part), ask=ask)
                lines.append(f'{n}. {word}')
        question = self.say('several') if len(asked) > 1 else self.say('one')
        voice = (self.character.get('turn_writing') or {}).get('voice') or self.card.get('own_voice', '')
        heading = vctx.block_text_line('voice_card.heading', name=self.name)
        line = vctx.block_text_line('voice_card.voice_one', steps=True, voice=voice)
        return _messages(self.writer()[0]['content'], join(self.earlier(), self.sofar(), self.now(), heading, line, question, '\n'.join(lines)))

    def form(self, asked: list[Question] | str, page: str, about: set[str] = frozenset()) -> list[dict]:
        """`asked` may come already written out, and `about` then says which boxes it holds."""
        boxes = {q.box for q in asked} if not isinstance(asked, str) else set(about)
        system = _join(*(b.text for b in self.standing if b.block_id in ('character_self', 'character_personality', 'character_body_vocab') or not self.meeting and b.block_id.startswith('places_for_')))
        return _messages(system, _join(
            self.say('form', place=self.where.parts['where']), told([p for p in self.where.parts.get('pieces', []) if p[0] == 'exchange.who'], words=self.words),
            self.noticed('notices' in boxes) if ABOUT_WHAT_CAME & boxes else '',
            self.say('form_box', box=ACT, text=page),
            self.say('form_ask'), asked if isinstance(asked, str) else _boxes(asked)))

    def block(self, *ids: str) -> str:
        text = join(*(b.text for b in self.standing if b.block_id in ids))
        for row in LABELS['heading']:
            text = text.replace(row['engine'], row['plain'].replace('{whose}', self.name + "'s"))
        block_text = vctx.load_block_text()
        original = (block_text['gathers'] if self.in_parts else block_text)['world_knowledge']['intro']
        return join(*text.replace(original, self.words['words']['world_knowledge.intro']).split('\n\n')) if self.in_parts else text.replace(original, self.words['words']['world_knowledge.intro'])

    def plain(self, text: str) -> str:
        return plain(text)

    def earlier(self, opening: bool = False) -> str:
        sources = [g.memories for g in self.situations if g]
        if opening:
            sources = sources[:1]
        else:
            sources += [b.parts.get('memories', []) for b in self.given if b.block_id == 'recalled_memories']
        seen = {}
        for group in sources:
            for item in group:
                key = (item['episode'], item['when'], item['text'])
                if key not in seen or item.get('changed'):   # once its place has changed it is past, whichever turn first brought it back
                    seen[key] = item
        told_places, lines = set(), []
        for item in seen.values():
            if not (past := item.get('changed')):
                lines.append(LABELS['memories']['item'].format(**item))
                continue
            lines += past['again' if past['place'] in told_places else 'whole']   # the place is told whole once, as in the one form
            told_places.add(past['place'])
        return join(self.words['memories']['heading'], self.words['memories']['intro'], '\n'.join(lines)) if lines else ''

    def sofar(self) -> str:
        return join(LABELS['so_far']['heading'], *lived(self.messages, self.situations, self.mood, self.say, self.off_page, self.says_whose, self.words))

    def _told_now(self, unseen: bool, numbered: bool = False) -> str:
        """This moment's pieces: the ones a reader has not seen yet, or all the others."""
        keys = {key for row in LABELS['piece'] if row['label'] in LABELS['unseen']['labels'] for key in row['from']}
        pieces = [*self.where.parts.get('pieces', []), *(p for p in self.card.get('pieces', []) if p[0] != 'voice_card.carrying' or self.meeting)]
        return told([[p[0], self._numbered_catches(p[1]) if numbered and p[0] == 'round.caught' else p[1]] for p in pieces if (p[0] in keys) == unseen], words=self.words)

    def _numbered_catches(self, body: str) -> str:
        done = ''
        for n, text in enumerate(self.where.parts.get('catches') or [], 1):
            before, found, body = body.partition(text)   # one that met a part keeps the part's name in front
            done += before + vctx.block_text_line('round.caught_item', number=n, text=text)
        return done + body

    def noticed(self, numbered: bool = False) -> str:
        return self._told_now(True, numbered)

    def now(self, places: bool = False) -> str:
        """This moment, including the creature's own last feeling."""
        before, after = self._told_now(False), self.noticed()
        feeling = self.words['now']['feeling'].format(feeling=self.feeling) if self.plain(self.feeling) != self.plain(self.mood) else ''
        maps = next((b.text for b in self.standing if b.block_id.startswith('places_for_')), '') if places else ''
        if maps:
            maps = maps.replace(vctx.load_block_text()['evening']['places'].split('{places}')[0].strip(), self.words['now']['places'])
        return join(LABELS['now']['heading'], feeling, before, maps, after)

    def written(self) -> str:
        lines = [self.say('of_a_part', Part=_capital(q.part), ask=q.answer) if q.box not in self.says_whose else q.answer for q in self.asked if q.part and q.answer]
        return join(LABELS['now']['written'], *lines) if lines else ''

    def sees(self, register: bool = True) -> str:
        phrases, whose = self.words['phrases'], dict(name=self.name)
        normal = (self.character.get('misreading') or {}).get('normal_for_me') or []
        items = '\n'.join('- ' + item for item in normal)
        takes = phrases['takes_for_granted'].format(items=items, **whose)
        metaphor = (self.character.get('turn_writing') or {}).get('metaphors', '')
        return join(takes, phrases['metaphors'].format(metaphors=metaphor, **whose) if register and metaphor else '')

    def _director(self, opening: bool) -> list[dict]:
        kind = 'opening' if opening else 'journal' if self.looking_back else 'turn'
        if opening:
            first = next(g for g in self.situations if g and g.kind == TURN)
            begins = self.words['begins']
            before_this = join(self.earlier(True), begins['heading'], told(first.pieces, opening=True, words=self.words), begins['mood'].format(mood=self.plain(self.mood), tone=self.words['so_far']['tone']), begins['about_to'].format(Name=self.name[0].upper() + self.name[1:]))
        else:
            last = LABELS['so_far']['last_notes'].format(name=self.name, feels=self.before) if self.before else ''
            to_write = LABELS['journal']['about_to'].format(name=self.name, Name=_capital(self.name)) if self.looking_back else ''
            comes = self.how_it_unfolds if len(self.how_it_unfolds) < 2 else ['\n' + '\n'.join('- ' + text for text in self.how_it_unfolds)]
            before_this = join(self.earlier(), self.sofar(), last, self.now(), *(LABELS['how_it_unfolds']['label'].format(text=text) for text in comes),
                               self.the_place(), self.written(), to_write)
        phrases, what = self.words['phrases'], LABELS['what']
        there = self.arriving
        arriving = LABELS['arriving']['first' if there['first'] else 'back'].format(name=self.name, Name=_capital(self.name), place=there['place'], episode=there['episode'],
                                                                                    have='have' if there['read_of'] else 'have not') if there else ''
        pace = join(*(LABELS['pace'][key].format(name=self.name) for key, asked in (('note', self.how_it_unfolds), ('sudden', self.sudden)) if asked and kind == 'turn'))
        amiss = LABELS['amiss'][self.amiss].format(name=self.name, Name=_capital(self.name)) if self.amiss and kind == 'turn' else ''
        its_own = [LABELS['its_own_box'][box].format(name=self.name) for box in self.its_own_boxes(opening)]
        values = dict(name=self.name, Name=self.name[0].upper() + self.name[1:], arriving=arriving, pace=pace, amiss=amiss, begins_with=LABELS['begins_with']['ask'].format(name=self.name) if opening else '', how_many=HOW_MANY_NOTES[2], its_own_boxes='\n'.join(its_own), world=self.block('seed_vibe_tone', 'seed_tone_guardrails'), self=self.block('character_self', 'character_personality', 'character_body_vocab', 'character_known_others'), how_it_sees=self.sees(), voice=(self.character.get('turn_writing') or {}).get('voice') or self.card.get('own_voice', ''), moves=self.card.get('moves', ''), paragraphs=(self.character.get('storytelling') or {}).get('paragraphs', ''), misreads=(self.character.get('misreading') or {}).get('root', ''), before_this=before_this, what=what[kind], met=what[kind + '_met'], mood_so_far=what[kind + '_mood'], misread_ask='' if kind != 'turn' else phrases['misread_ask'].format(name=self.name), **self.in_its_parts())
        return self._template('director.md', values, LABELS['looking_back'] if self.looking_back else ())

    def the_place(self) -> str:
        """For the director, when a creature has just come somewhere: how the place is, then what the creature remembers of it,
        each said to be what it is."""
        if not self.arriving:
            return ''
        there = []
        for key in ('like', 'changed', 'memory', 'before'):
            lines = self.arriving.get('now' if key == 'changed' else key) or []
            if lines:
                body = lines[0] if len(lines) == 1 else '\n' + '\n'.join('- ' + line for line in lines)
                there.append(LABELS['arriving'][key].format(lines=body, name=self.name, place=self.arriving['place']))
        return self.let_through(join(*there))

    def in_its_parts(self) -> dict:
        """What only the prompts of a body in parts have a place for. Blocks under a heading of the prompt's own lose theirs."""
        if not self.in_parts:
            return {}
        under = lambda *ids: self.block(*ids).partition('\n')[2].strip()
        once = (self.raw_card.get('body') or {}).get('gathering') == 'i'
        return dict(vibe=under('seed_vibe_tone'), quiet=under('seed_tone_guardrails'), body_written=self.block('resident_part', 'resident_mode_multinatural', 'resident_mode_situated_knowledge'),
                    who_speaks=self.words['phrases']['who_speaks_once' if once else 'who_speaks'])

    def understands(self) -> str:
        return self.words['phrases']['understands'].format(name=self.name, Name=_capital(self.name))

    def opening_director(self) -> list[dict]:
        return self._director(True)

    def director(self) -> list[dict]:
        return self._director(False)

    def unadvised(self, build: Callable) -> Any:
        """What `build` makes without the director's notes, for the saved turn. The creature's own Chronicler reads that as what happened,
        and the notes are only a guess at it. What was really sent is kept with the night's steps."""
        notes, self.notes = self.notes, {}
        try:
            return build()
        finally:
            self.notes = notes

    def writer(self) -> list[dict]:
        phrases = self.words['phrases']
        now = self.now(places=not self.looking_back)
        seen_last = [label_of(row, self.words) for label in LABELS['unseen']['labels'] for row in LABELS['piece'] if row['label'] == label]
        unseen = phrases['or'].join(f'**{label}**' for label in dict.fromkeys(seen_last) if f'**{label}:**' in now)
        if self.written():   # nor has a reader seen what its parts are doing
            busy = LABELS['now']['written'].replace(':**', '**')
            unseen = phrases['or'].join(x for x in (unseen, busy) if x)
        personality = self.block('character_personality').partition('\n')[2] if not self.in_parts else ''   # a body in parts has it with the rest of itself
        lens = join(personality, self.sees(False), self.understands())
        guidance = self.notes.get('writing_guidance', '')
        if isinstance(guidance, list):
            guidance = '\n'.join('- ' + note for note in guidance)
        notes = fill(self._read('notes.md'), name=self.name, feels=self.notes.get('how_they_feel', ''), drives=self.notes.get('what_drives_them', ''), guidance=guidance) if self.notes else ''
        values = dict(name=self.name, world=self.block('seed_vibe_tone', 'seed_lakeside_environment', 'seed_sky_deep_conversation', *([] if self.in_parts else ['seed_tone_guardrails'])), self=self.block('character_self', *(['character_personality'] if self.in_parts else []), 'character_body_vocab'), knows=self.block('character_world_knowledge'), others_and_story=self.block('character_known_others', 'resident_story_so_far'), before_this=join(self.earlier(), self.sofar(), now, self.written()), lens=lens, voice=(self.character.get('turn_writing') or {}).get('voice') or self.card.get('own_voice', ''), notes=notes, takes_things='' if self.looking_back else self.card.get('takes_things', ''), attitude='' if self.looking_back else self.raw_card.get('attitude', ''), habit='' if self.looking_back else self.raw_card.get('habit', ''), fast=phrases['fast'] if self.sudden else '', sees=phrases['sees_a_meeting' if self.meeting else 'sees_a_round'].replace('{name}', self.name), question=self.question if not self.sudden and not self.meeting else '', unseen=unseen, **self.in_its_parts())
        return self._template('writer.md', values)

    def _template(self, filename: str, values: dict, looking_back: Any = ()) -> list[dict]:
        text = self._read(filename)
        if '<<turn>>' not in text:   # only the standing part is its own
            text += '\n<<turn>>' + (ROOT / filename).read_text().split('<<turn>>')[1]
        standing, turn = text.split('<<turn>>')
        for row in looking_back:
            if row['turn'] not in turn:
                raise ValueError(f"Not found in {filename}: {row['turn']!r}")
            turn = turn.replace(row['turn'], row['journal'])
        if self.looking_back and filename == 'writer.md':
            turn = turn.partition('# Write the moment')[0] + self._read('journal.md')
        return _messages(fill(standing.removeprefix('<<standing>>'), **values), fill(turn, **values))

    def _read(self, filename: str) -> str:
        """A template, or the one of its own that a body in parts has."""
        own = ROOT / filename.replace('.md', '-gathers.md')
        return (own if self.in_parts and own.exists() else ROOT / filename).read_text()

    def _ask(self, caller: Callable, label: str, messages: list, schema: dict | None) -> Any:
        got = caller(label, messages, schema)
        self.calls.append({'label': label, 'seconds': got.get('seconds') or 0, 'messages': messages, 'reply': got['parsed']})
        return got['parsed']

    def its_own_boxes(self, opening: bool = False) -> list[str]:
        """What this turn asks its director for apart from the rest: a question asked only further up is passed over (the first run on Venus)."""
        if opening:
            return ['where_they_begin']
        return [box for box, asked in (('setting_the_scene', self.arriving), ('what_did_not_fit', self.amiss)) if asked and not self.looking_back]

    def _direct(self, caller: Callable, label: str, opening: bool = False) -> dict:
        fewest, most, _ = HOW_MANY_NOTES
        lists = {'writing_guidance': (fewest, most), **{box: ITS_OWN_BOX for box in self.its_own_boxes(opening)}}
        shape = {'type': 'object', 'properties': {'how_they_feel': {'type': 'string'}, 'what_drives_them': {'type': 'string'}, **{box: {'type': 'array', 'minItems': low, 'maxItems': high, 'items': {'type': 'string'}} for box, (low, high) in lists.items()}}}
        shape['required'] = list(shape['properties'])
        good = lambda got, box: isinstance(got.get(box), list) and lists[box][0] <= len(got[box]) <= lists[box][1] and all(isinstance(x, str) and x.strip() for x in got[box])
        messages, asked, first = self.opening_director() if opening else self.director(), shape, None
        for suffix in ('', '.again'):
            got = self._ask(caller, label + '.director' + suffix, messages, asked)
            if first is not None:   # what was good in the first answer stays, and only the lists asked for again are taken
                got = {**first, **{box: got[box] for box in asked['properties'] if isinstance(got, dict) and good(got, box)}}
            if isinstance(got, dict) and all(isinstance(got.get(k), str) and got[k].strip() for k in ('how_they_feel', 'what_drives_them')) and good(got, 'writing_guidance'):
                usable = [box for box in lists if good(got, box)]
                if len(usable) == len(lists) or suffix:   # asked twice, a box of its own that is still no use is left out, and the rest kept
                    if len(usable) < len(lists):
                        self.trouble['box of its own left out'] += 1
                    # Its own boxes are only a way of being sure of an answer. The creature reads one list.
                    self.notes = self.let_through({'how_they_feel': got['how_they_feel'], 'what_drives_them': got['what_drives_them'],
                                                   'writing_guidance': [note for box in usable for note in got[box]]})
                    return self.notes
            self.trouble['written without the director' if suffix else 'director asked again'] += 1
            if not suffix and isinstance(got, dict) and all(isinstance(got.get(k), str) and got[k].strip() for k in ('how_they_feel', 'what_drives_them')):
                first, again = got, [box for box in lists if not good(got, box)]
                asked = {'type': 'object', 'properties': {box: shape['properties'][box] for box in again}, 'required': again}
                words = LABELS['director_again']
                boxes = '\n'.join(words['box'].format(box=box, low=lists[box][0], high=lists[box][1]) for box in again)
                messages = [*messages, {'role': 'assistant', 'content': json.dumps(got, ensure_ascii=False)},
                            {'role': 'user', 'content': words['boxes'].format(boxes=boxes)}]
            elif not suffix:
                self.trouble['director asked for all of it again'] += 1
        self.notes = {}
        return self.notes

    def direct_opening(self, caller: Callable, label: str) -> dict:
        return self._direct(caller, label, opening=True)

    def small_questions(self, caller: Callable, label: str, page: str) -> dict:
        """Ask only the small answers that the current form makes available."""
        if self.in_parts:
            return self.answers_in_parts(caller, label, page)
        wanted = {'notices', 'how_i_read_it', 'move_to', 'do_i_follow', 'journey_choice',
                  'pulling_away', 'what_i_mean_by_it', 'what_this_place_is_to_me', 'what_venus_showed_me',
                  'how_it_feels_in_me', 'how_my_body_shows_it'}
        asked = [q for q in self.asked if q.box in wanted and not q.part]
        if not asked:
            return {}
        # The creature's sheet can replace these form boxes. Their shared instructions
        # still provide the two small answers requested after every page.
        role = 'resident-exchange.md' if self.meeting else 'resident-round.md'
        instructions = (ROOT.parent / 'roles' / role).read_text()
        for key in ('how_it_feels_in_me', 'how_my_body_shows_it'):
            if not any(q.box == key for q in asked):
                line = next(line for line in instructions.splitlines() if f'- `{key}`:' in line)
                asked.append(Question(key, line.split(':', 1)[1].strip()))
        asked.append(Question(WONDERED, LABELS['after_page']['wondered']))
        properties = self.schema['properties']
        shapes = {q.box: properties.get(q.box, {'type': 'string'}) for q in asked}
        result = self._small(caller, label, self.form(asked, page), shapes,
                             lambda missing: self.form([q for q in asked if q.box in missing], page))
        if not (copied := result.pop(WONDERED, '').strip()):
            pass
        elif _plainly(copied) in _plainly(page):
            result[WONDERED] = copied
        else:
            self.trouble['wondering not on the page'] += 1
        if 'notices' in properties and 'how_i_read_it' in result:
            reading = result.pop('how_i_read_it')
            result['notices'] = [{'notice': n, 'how_i_read_it': reading} for n in range(1, len(self.where.parts.get('catches') or []) + 1)]
        return result

    def answers_in_parts(self, caller: Callable, label: str, page: str) -> dict:
        """The same small call for a body that notices in parts: the questions on its own sheet, asked once the page is there. Only the
        parts that something reached are asked, since each keeps what it met as its own memory. In a meeting, what a part did is on the page."""
        body = self.raw_card.get('body') or {}
        met = body.get('awake') or [] if self.meeting else [p for p in body.get('awake') or [] if p in (body.get('reached') or {}).values()]
        arrival = {q['key'] for q in (self.character.get('questions') or {}).get('arrival') or []}
        own = [q for q in self.own if q['key'] not in arrival and (q.get('per') != 'part' or met and not (self.meeting and q['kind'] == 'action'))]
        card = {**self.raw_card, 'body': {**body, 'awake': met}}
        shared = [q for q in self.asked if not q.part and q.box in {'move_to', 'do_i_follow', 'journey_choice', 'pulling_away', 'what_this_place_is_to_me'}]
        shapes = {**vvoice.with_boxes({'properties': {}}, [], card)['properties']}
        for place in vsheets.PLACES:
            shapes.update(vvoice._properties([q for q in own if q.get('place', 'before_action') == place], card))
        shapes.update({q.box: self.schema['properties'][q.box] for q in shared})
        say = lambda key, **v: vctx.block_text_line(f'voice_card.{key}', steps=True, **v)
        def form(boxes: dict) -> list[dict]:
            mine = [q for q in own if ('awake_parts' if q.get('per') == 'part' and met else q['key']) in boxes]
            asked = ''.join(vvoice.ask_lines(say, mine, place, card) for place in vsheets.PLACES) + _boxes([q for q in shared if q.box in boxes])
            return self.form(asked.strip(), page, ABOUT_WHAT_CAME if met else set())
        result = self._small(caller, label, form(shapes), shapes, form)
        # What it says of the whole body goes by the names everyone's does: how it feels, and what somebody beside it could see.
        for q in own:
            name = 'how_it_feels_in_me' if q['kind'] == 'feeling' else 'how_my_body_shows_it' if ACT in vvoice.stands_for(q) else None
            if name and q.get('per') != 'part' and q['key'] in result:
                result[name] = result.pop(q['key'])
        return result

    def _small(self, caller: Callable, label: str, messages: list[dict], shapes: dict, rebuild: Callable | None = None) -> dict:
        result = {}
        for suffix in ('', '.again'):
            missing = {key: value for key, value in shapes.items() if key not in result}
            shape = {'type': 'object', 'properties': missing, 'required': list(missing)}
            if suffix and rebuild:
                messages = rebuild(missing)
            got = self._ask(caller, label + '.small' + suffix, messages, shape)
            if isinstance(got, dict):
                for key, value in got.items():
                    if key in missing and _fits(value, shapes[key]):
                        result[key] = value
            if all(key in result for key in shapes):
                break
            self.trouble['small answers left out' if suffix else 'small answers asked again'] += 1
        for key, value in (('pulling_away', False), ('do_i_follow', 'stay'), ('move_to', None)):
            if key in shapes:
                result.setdefault(key, value)
        return result

    def write_journal(self, caller: Callable, label: str, asks: str) -> dict | None:
        """The journal, written whole from a director's notes, and then the smaller things that go with it. `asks`: their questions, as
        the creature's own form words them. None when no page came: the form can still be sent as it was."""
        self._direct(caller, label)
        page, messages = self._page(caller, label)
        if not page:
            return None
        # Asked with the evening, the notes and the journal itself in front of it, since these are for the story too.
        lead = LABELS['journal']['the_rest_gathers' if self.in_parts else 'the_rest'].format(name=self.name)
        shapes = {key: shape for key, shape in self.schema['properties'].items() if key != 'entry'}
        rest = self._small(caller, label, [*messages, {'role': 'assistant', 'content': page}, {'role': 'user', 'content': join(lead, asks)}], shapes)
        for key, value in (('thoughts_on_others', []), ('what_lingers', '')):
            rest.setdefault(key, value)
        return {'entry': page, **rest}

    def _page(self, caller: Callable, label: str) -> tuple[str, list[dict]]:
        page, messages = '', self.writer()
        for suffix in ('', '.again'):
            got = self._ask(caller, label + '.writer' + suffix, messages, None)
            page = got.strip() if isinstance(got, str) else ''
            if page:
                break
            self.trouble['page left empty' if suffix else 'page asked again'] += 1
        return page, messages

    def write(self, caller: Callable, label: str) -> dict:
        parts = [q for q in self.asked if q.part] if not self.in_parts else []   # those of a body in parts are asked afterwards
        if parts:
            missing = parts
            for suffix in ('', '.again'):
                got = self._ask(caller, label + '.arms' + suffix, self.writing(missing), None)
                answers = answers_in(got, len(missing))
                if answers and all(answers):
                    for q, answer in zip(missing, answers):
                        q.answer = None if q.may_be_empty and is_nothing(answer) else answer
                    break
                if answers is not None:
                    # A complete count identifies the answers that can be kept.
                    for q, answer in zip(missing, answers):
                        if answer:
                            q.answer = None if q.may_be_empty and is_nothing(answer) else answer
                    missing = [q for q, answer in zip(missing, answers) if not answer]
                self.trouble['parts left out' if suffix else 'parts asked again'] += 1
        self._direct(caller, label)
        page, _ = self._page(caller, label)
        reply = {'what_i_do': page, **self.small_questions(caller, label, page)} if page else {'what_i_do': page}
        if parts:
            reply['awake_parts'] = [{'part': part, **{q.box: q.answer if q.may_be_empty else q.answer or '' for q in parts if q.part == part}}
                                    for part in dict.fromkeys(q.part for q in parts)]
        return {'parsed': reply, 'raw': {}, 'seconds': round(sum(c['seconds'] for c in self.calls), 1)}


def journal_asks(blocks: list) -> str:
    """The smaller questions of a journal, as its own form words them: all of it from the first box on, but for the entry itself."""
    kept = []
    for block in blocks:
        if block.block_id == 'turn_journal_instructions':
            lines = block.text.splitlines()
            first = next(i for i, line in enumerate(lines) if line.startswith('- `'))
            kept.append('\n'.join(line for line in lines[first:] if not line.startswith('- `entry`')))
        elif block.block_id == 'anglerfish_journal_signal':
            kept.append(block.text.partition('\n')[2])   # its heading is the form's
    return join(*kept)


def opening_turn(state: dict, character: dict, standing: list, given: list, card: dict,
                 let_through: Callable = lambda value: value) -> Turn:
    """Prepare the director's opening from the same pieces used by the opening form."""
    where = next(b for b in given if b.block_id == 'evening_situation')
    memories = next((b.parts.get('memories', []) for b in given if b.block_id == 'recalled_memories'), [])
    situation = Given(where.parts.get('pieces', []), memories)
    mood = next(b.parts['starts_as'] for b in standing if b.block_id == 'character_tonight')
    name = vctx.display_name(state['name'])
    say = lambda key, **v: vctx.block_text_line('writing_steps.' + key, name=name, **v)
    return Turn(standing=standing, given=given, messages=[], situations=[situation], schema={}, own=[], feeling=mood,
                say=say, let_through=let_through, character=character, raw_card=card, name=name, mood=mood)


def opening_form(turn: Turn, system: str, blocks: list, own: list, card: dict,
                 prompts_dir: Path | None = None) -> list[dict]:
    """Build the opening form from its named blocks, the sheet and the director's notes."""
    import venus_sheets as sheets
    import venus_voice as voice
    root = prompts_dir or vctx.PROMPTS
    instruction = (root / 'roles' / f"resident-evening{'-gathers' if turn.in_parts else ''}.md").read_text(encoding='utf-8').strip()
    instruction = voice.only_what_is_asked(voice.without_replaced(instruction, own), (), steps=True)
    say = lambda key, **values: vctx.block_text_line('voice_card.' + key, prompts_dir, **values)
    own = [{**q, 'ask': voice.in_this_way(q['ask'], steps=True)} for q in own]
    fills = {'{name}': turn.name, **{'{%s_fields}' % place: voice.ask_lines(say, own, place, card) for place in sheets.PLACES}}
    fills['{before_notices_fields}'] = voice.ask_lines(str, own, voice.FIRST, card) + fills['{before_notices_fields}']
    instruction = vctx.fill_placeholders(instruction, fills)
    recap = next(b for b in blocks if b.block_id == 'turn_recap').parts
    personality = turn.block('character_personality').partition('\n')[2] if not turn.in_parts else ''
    lens = join(personality, turn.sees(False), turn.understands())
    lens_heading = turn.words['now']['lens'].format(name=turn.name)
    notes = turn.notes
    guidance = notes.get('writing_guidance', '')
    if isinstance(guidance, list):
        guidance = '\n'.join('- ' + item for item in guidance)
    notes_text = fill(turn._read('notes.md'), name=turn.name, feels=notes.get('how_they_feel', ''),
                      drives=notes.get('what_drives_them', ''), guidance=guidance) if notes else ''
    voice_line = say('voice_gathers' if turn.in_parts else 'voice_one', voice=(turn.character.get('turn_writing') or {}).get('voice') or recap.get('own_voice', ''))
    card_text = '\n'.join(filter(None, (recap.get('heading'), voice_line, *(recap.get(k) for k in
                         ('mood', 'ready', 'takes_things', 'attitude', 'habit', 'busy', 'carrying', 'status')))))
    before = vctx.load_block_text(prompts_dir)['gathers']['turn_recap']['checklist_heading'] if turn.in_parts else vctx.block_text_line('turn_recap.checklist_heading', prompts_dir)
    checklist = '\n'.join(filter(None, (before, recap.get('checklist'))))
    parts = []
    for block in blocks:
        if block.block_id == 'turn_recap':
            parts.append(join(lens_heading, lens, card_text, notes_text, checklist))
        elif block.block_id == 'turn_evening_instructions':
            heading = block.text.partition('\n')[0]
            parts.append(join(heading, instruction))
        else:
            parts.append(block.text)
    return [{'role': 'system', 'content': system}, {'role': 'user', 'content': join(*parts)}]

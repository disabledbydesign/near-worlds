"""A round or a meeting written in small steps of prose, the feeling first, instead of one form filled in all at once.

Filling in a form flattens the prose: every box comes out in the same few even sentences. Here a novelist first says how this
moment would bend this creature's own way of writing; then the creature writes what reached it, what it thinks, what it feels,
and what it wants and does. A choice, and where the turn leaves the body, are still small forms. At the end every answer goes
back under the name its box has always had, so whoever reads a night reads nothing new. Why it is so: docs/writing-loop.md.

Two tables say everything about where things go, and a test reads the same two: HOMES sends each box to a step, and BLOCKS says
which steps see each piece of a prompt. Splitting a step in two is a row in STEPS and a change of step in HOMES.

No creature is named here, and no wording is kept here: the questions come from the same lines the form uses, and the rest from
block-text.toml [writing_steps]. Every call goes through the `caller` it is given.
"""
from __future__ import annotations

import json
import re
from collections import Counter
from dataclasses import dataclass, field, replace
from itertools import groupby
from typing import Any, Callable

import venus_context as vctx
import venus_own_parts as vown
import venus_sheets as sheets
import venus_voice as vvoice

# ---- the steps, in the order they are asked ----
PROSE, CHOICE, FORM = "prose", "choice", "form"
NOVELIST = "1"
STEPS: tuple[tuple[str, str], ...] = (
    ("2", PROSE),    # what reached me
    ("3", PROSE),    # what I think
    ("3b", CHOICE),  # which way I go, only when there is something to choose
    ("4", PROSE),    # what I feel
    ("5", PROSE),    # what I want, and what I do, in one reply: asked apart, every act began by refusing the want
    ("6", FORM),     # where it leaves the body
)

# ---- which step each box is answered in ----
# Each row: the step, and what must be so of a box that goes there. A box everybody has goes by its name (`box`). A creature's own
# goes by how its question stands on its sheet, never by its name. A box with fixed answers goes only to a row that says `choices`,
# whoever owns it. Every box must meet exactly one row: home() stops at none and at two.
HOMES: tuple[tuple[str, dict[str, Any]], ...] = (
    ("2", {"place": (vvoice.FIRST,)}),
    ("2", {"box": ("what_this_place_is_to_me", "meanwhile", "notices", "how_i_read_it")}),
    ("2", {"place": ("before_notices",)}),
    ("3", {"box": ("what_crosses_my_mind", "from_elsewhere", "what_i_wonder")}),
    ("3", {"place": ("before_action",), "kind": ("reading", "wondering", "thread")}),
    ("3b", {"choices": True}),
    ("4", {"place": ("before_action",), "kind": ("feeling", "action")}),
    ("4", {"box": sheets.FELT[:2]}),
    ("5", {"box": (sheets.FELT[2], "what_i_do")}),
    ("5", {"place": ("after_action",), "on_page": (True,)}),
    ("6", {"place": ("after_action",), "on_page": (False,)}),
    ("6", {"box": ("move_to", "pulling_away")}),
)
ACT = "what_i_do"
AWAKE = "awake_parts"   # the one box that holds several: a question for each part that is awake
# What a part is at by itself is told in whole sentences that say themselves which part they mean, so no name goes before them.
SAYS_WHOSE = ("thread",)

# ---- which steps see each piece of the standing prompt, by its block's name in context-map.toml ----
MAPS = ("places_for_resident", "places_for_anglerfish")
WRITING = "writing"   # every step of prose, in what they all open with
WHO = (NOVELIST, WRITING, "3b", "6")
BLOCKS: dict[str, tuple[str, ...]] = {
    **dict.fromkeys(("character_self", "character_personality", "character_body_vocab"), WHO),
    **dict.fromkeys(("seed_vibe_tone", "seed_tone_guardrails"), (NOVELIST, WRITING)),
    **dict.fromkeys(("resident_part", "resident_mode_multinatural", "resident_mode_situated_knowledge", "seed_lakeside_environment",
                     "seed_sky_deep_conversation", "character_world_knowledge", "character_known_others", "resident_story_so_far"), (WRITING,)),
    # Only the act needs its map, so it comes there after all that the steps share, where it costs the others nothing.
    **dict.fromkeys(MAPS, (ACT, "6")),
    # Not for the writing: how the dice, the sheets and the evening work. The opening mood is told once, as the feeling it comes in with.
    **dict.fromkeys(("world_opening", "roles_overview", "explain_character_sheets", "character_stats", "character_tonight",
                     "explain_dice_resident", "resident_how_night_goes"), ()),
}
# What a turn was given, apart from what it was asked.
SITUATIONS = ("evening_situation", "anglerfish_deep_sight", "round_situation", "exchange_situation", "recalled_memories")
# Boxes of an evening that are not prose: choices, and what only code reads.
NOT_PROSE = frozenset({"where_i_go", "move_to", "pulling_away", "do_i_follow", "journey_choice", vvoice.MEANS, vown.INQUIRE, vown.HOLD, vown.SEES, "part", "gathering"})


def box_of(name: str, value: dict, own: dict[str, dict]) -> dict[str, Any]:
    """What HOMES asks about one box."""
    q = own.get(name)
    return {"box": name, "choices": "enum" in value,
            **({"place": q.get("place", "before_action"), "kind": q["kind"], "on_page": q.get("on_page", True)} if q else {})}


def home(box: dict[str, Any]) -> str:
    """The one step a box is answered in."""
    def meets(row: dict[str, Any]) -> bool:
        if box["choices"] or "choices" in row:
            return box["choices"] and "choices" in row
        return ("box" in row) == ("place" not in box) and all(box[k] in v for k, v in row.items())
    steps = [step for step, row in HOMES if meets(row)]
    if len(steps) != 1:
        raise ValueError(f"the box {box['box']!r} is at home in {len(steps)} steps ({', '.join(steps) or 'none'}): venus_steps.HOMES must send it to exactly one")
    return steps[0]


# ---- the questions of one turn ----

@dataclass
class Question:
    """One thing asked of the creature: a box, or its share of a box that holds several answers."""
    box: str
    step: str
    ask: str
    may_be_empty: bool = False
    part: str | None = None       # whose answer it is, in `awake_parts`
    number: int | None = None     # which of the things it caught, in `notices`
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
            out += [Question(key, home(box_of(key, fields[key], mine)), mine[key]["ask"], _may_be_empty(fields[key], mine[key]["ask"]), part,
                             for_all=mine[key].get("ask_for_all")) for part, key in pairs]
            continue
        step, q = home(box_of(name, value, mine)), mine.get(name)
        if name == "notices":
            if value.get("minItems", 0) != len(catches):
                raise ValueError(f"{len(catches)} things were caught, and the reply has room for {value.get('minItems', 0)}")
            out += [Question(name, step, say("of_a_catch", caught=text, ask=_capital(asks["how_i_read_it"])), number=n) for n, text in enumerate(catches, 1)]
            continue
        ask = q["ask"] if q else asks[name]
        out.append(Question(name, step, ask, _may_be_empty(value, ask)))
    return out


def _may_be_empty(shape: dict, ask: str) -> bool:
    return "null" in shape["type"] if isinstance(shape.get("type"), list) else vvoice.may_come_to_nothing(ask)


def _capital(text: str) -> str:
    return text[:1].upper() + text[1:]


# ---- reading what came back ----
_NUMBER = r"^[ \t]*\**(\d+)[.)]\**(?!\d)[ \t]*"


def answers_in(text: Any, many: int) -> list[str] | None:
    """The numbered answers, or None unless they are numbered exactly 1 to `many`, in order, with nothing before them. The answer
    to a single question needs no number, so it can always be read."""
    if not isinstance(text, str):
        return None
    text = text.strip()
    if many == 1:
        lone = re.match(_NUMBER, text)
        return [text[lone.end():] if lone and lone[1] == "1" else text]
    before, *rest = re.split(_NUMBER, text, flags=re.MULTILINE)
    return None if before or rest[::2] != [str(n) for n in range(1, many + 1)] else [x.strip() for x in rest[1::2]]


def is_nothing(text: str) -> bool:
    """Whether the whole answer is the one word asked for when there is nothing to say."""
    return re.sub(r"[^a-z]+", " ", text.lower()).strip() == vvoice.NOTHING


def _fits(value: Any, shape: dict) -> bool:
    if "enum" in shape:
        return value in shape["enum"]
    kinds = shape["type"] if isinstance(shape["type"], list) else [shape["type"]]
    return any({"string": isinstance(value, str), "null": value is None, "boolean": isinstance(value, bool)}[k] for k in kinds)


# ---- what the night has been, as prose ----

@dataclass(frozen=True)
class Given:
    """What one message of the conversation gave a creature to go on, without what it was then asked."""
    text: str
    kind: str = "turn"


TURN, SMALL, LEADS = "turn", "small", "leads"   # LEADS: a small call just before its turn, and the turn itself tells what was answered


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


def night(messages: list[dict], situations: list[Given | None], say: Callable, off_page: frozenset[str] = frozenset(),
          says_whose: frozenset[str] = frozenset(), last: int | None = None) -> str:
    """The conversation so far as prose, made afresh from the messages every time and never kept in their place. `situations` holds
    what each turn and each small call was given, at the same positions. `last`: only that many turns."""
    situations = [*situations[:len(messages)], *[None] * (len(messages) - len(situations))]
    began, led = [], None
    for i, given in enumerate(situations):
        if given and given.kind == LEADS:
            led = i
        elif given and given.kind == TURN:   # it begins with the small call that led into it
            began.append(i if led is None else led)
            led = None
    start = began[-last] if last and len(began) >= last else 0
    out = []
    for i, m in enumerate(messages):
        if i < start or m["role"] == "system":
            continue
        if m["role"] == "user":
            out.append(situations[i].text if situations[i] else m["content"])
            continue
        if situations[i - 1] and situations[i - 1].kind == LEADS:
            continue
        try:
            words = said(json.loads(m["content"]), say, off_page, says_whose)
        except ValueError:
            words = m["content"].strip()
        if words:
            out.append(f"{say('said')} {words}")
    return _join(*out)


def situation(blocks: list[Any]) -> str:
    """What a turn was given: its situation and the memories that came with it, and none of what it was asked."""
    return _join(*(b.parts["body"] for b in blocks if b.block_id in SITUATIONS))


def who_it_is(blocks: list[Any], step: str) -> str:
    """The pieces of the standing prompt a step sees, in the order they stand there."""
    if strange := [b.block_id for b in blocks if b.block_id not in BLOCKS]:
        raise ValueError(f"nothing says which steps see {', '.join(strange)}: add it to venus_steps.BLOCKS")
    return _join(*(b.text for b in blocks if step in BLOCKS[b.block_id]))


# ---- one turn ----

@dataclass
class Turn:
    """Everything one turn is written from. `standing`: the blocks of the creature's standing prompt. `given`: this turn's blocks,
    assembled for steps. `say(key, **values)` fills a line of block-text.toml [writing_steps]."""
    standing: list[Any]
    given: list[Any]
    messages: list[dict]              # the conversation before this turn
    situations: list[Given | None]    # what each of those was given, at the same positions
    schema: dict
    own: list[dict]
    feeling: str
    say: Callable
    off_page: frozenset[str] = frozenset()
    says_whose: frozenset[str] = frozenset()
    together: frozenset[str] = frozenset()   # the names that stand for several parts at one thing
    let_through: Callable = lambda value: value
    asked: list[Question] = field(default_factory=list)
    formed: dict[str, Any] = field(default_factory=dict)   # what was chosen, and what the last form came to, by box
    notes: list[str] = field(default_factory=list)
    calls: list[dict] = field(default_factory=list)
    trouble: Counter = field(default_factory=Counter)

    def __post_init__(self) -> None:
        blocks = {b.block_id: b for b in self.given}
        self.where = blocks.get("round_situation") or blocks["exchange_situation"]
        self.card = blocks["turn_recap"].parts
        self.memories = blocks["recalled_memories"].parts["body"] if "recalled_memories" in blocks else ""
        asks = next(b.parts["asks"] for b in self.given if "asks" in b.parts)
        self.asked = questions(self.schema, self.own, asks, self.where.parts.get("catches") or [], self.say)

    # ---- what each prompt is made of ----
    def _moment(self, busy: bool = True) -> str:
        """This moment, ending on what has just reached it: whatever stands nearest the question is what gets written about."""
        return _join(self.say("moment_heading"), self.feeling and self.say("feeling", feeling=self.feeling), self.memories,
                     busy and self.card.get("busy"), self.where.parts["body"])

    def _before(self, heading: str, last: int | None = None) -> str:
        before = night(self.messages, self.situations, self.say, self.off_page, self.says_whose, last)
        return before and _join(self.say(heading), before)

    def opening(self) -> str:
        """What every step of prose begins with, the same to the letter, so that it is read once and not four times."""
        # In a round the situation already says what it is carrying; a meeting says it only on the card.
        carrying = self.card.get("carrying") if self.where.block_id == "exchange_situation" else None
        return _join(self._before("night_heading"), self.say("how_heading"), self.say("you_are"), self.card.get("voice"),
                     self.notes and self.say("notes", notes="\n".join(f"- {x}" for x in self.notes)), self.card.get("takes_things"),
                     self.card.get("plainly") or self.card.get("comparison"), carrying, self.card["checklist"], self._moment())

    def written(self) -> str:
        """What it has written so far this turn."""
        texts = [self.say("of_a_part", Part=_capital(q.part), ask=q.answer) if q.part and q.box not in self.says_whose else q.answer for q in self.asked if q.answer]
        return _join(self.say("written"), *texts) if texts else ""

    def _just_above(self) -> list[str | None]:
        """What leans on the act, close above the question."""
        means = self.formed.get(vvoice.MEANS)
        return [self.card.get("attitude"), self.card.get("habit"), means and self.say("meaning", meaning=means)]

    def _word(self, q: Question) -> str:
        """The question as this moment asks it: with the way out when it may be left empty, and with what has been chosen."""
        text = vvoice.only_where(q.ask, **{vvoice.NOTHING: q.may_be_empty}, **{c: c in self.formed.values() for c in vvoice.CHOSEN})
        return self.say("of_parts_together" if q.part in self.together else "of_a_part", Part=_capital(q.part), ask=text) if q.part else _capital(text)

    def _listed(self, asked: list[Question]) -> str:
        """The step's questions, numbered. One that several parts are asked in the same words stands once above them, and each part
        after it by its name alone."""
        many = Counter(q.for_all for q in asked if q.for_all)
        out = []
        for once, some in groupby(enumerate(asked, 1), lambda x: x[1].for_all if many[x[1].for_all] > 1 else None):
            some = list(some)
            lines = [f"{n}. {self.say('a_part', Part=_capital(q.part)) if once else self._word(q)}" for n, q in some]
            if once:
                lines.insert(0, vvoice.only_where(once, **{vvoice.NOTHING: some[0][1].may_be_empty, vvoice.TOGETHER: any(q.part in self.together for _, q in some)}))
            out.append("\n".join(lines))
        return "\n\n".join(out)

    def writing(self, asked: list[Question]) -> list[dict]:
        ask = [self.say("several"), self._listed(asked)] if len(asked) > 1 else [self.say("one"), self._word(asked[0])]
        acts = any(q.box == ACT for q in asked)   # what only the act needs comes after everything the steps share
        return _messages(who_it_is(self.standing, WRITING), _join(
            self.opening(), acts and who_it_is(self.standing, ACT), self.written(), *(self._just_above() if acts else ()), *ask))

    def novelist(self) -> list[dict]:
        voice, moves = self.card.get("own_voice"), self.card.get("moves")
        return _messages(who_it_is(self.standing, NOVELIST), _join(
            self._before("just_before_heading", last=2), self._moment(), self.say("novelist"), voice and self.say("novelist_voice", voice=voice),
            moves and self.say("novelist_moves", moves=moves), self.say("novelist_ask")))

    def choice(self, asked: list[Question]) -> list[dict]:
        return _messages(who_it_is(self.standing, asked[0].step), _join(self._moment(busy=False), self.written(), self.say("choose"), _boxes(asked)))

    def form(self, asked: list[Question]) -> list[dict]:
        """Where the act left the body, in the form's own words, so what it is shown goes by the names those words use."""
        shown = {ACT: next(q.answer for q in self.asked if q.box == ACT), **{k: v for k, v in self.formed.items() if k != vvoice.MEANS}}
        return _messages(who_it_is(self.standing, asked[0].step), _join(
            self.say("form", place=self.where.parts["where"]), *(self.say("form_box", box=k, text=v) for k, v in shown.items()), self.say("form_ask"), _boxes(asked)))

    # ---- asking ----
    def asking(self, caller: Callable, label: str) -> Callable:
        """How a step is asked, by its number, and kept. The novelist and each step of prose can also be used alone: direct(ask), write_step(ask, step)."""
        def ask(step: str, messages: list[dict], schema: dict | None = None, again: str = "") -> Any:
            name = f"{label}.step{step}{again}"
            got = caller(name, messages, schema)
            self.calls.append({"label": name, "seconds": got.get("seconds") or 0, "messages": messages, "reply": got["parsed"]})
            return got["parsed"]
        return ask

    def write(self, caller: Callable, label: str) -> dict[str, Any]:
        """The whole turn: the same reply the one form would have brought, in the same shape."""
        ask = self.asking(caller, label)
        self.direct(ask)
        for step, kind in STEPS:
            if not (asked := [q for q in self.asked if q.step == step]):
                continue
            if kind == PROSE:
                self.write_step(ask, step)
            elif kind == CHOICE:
                self._small_form(ask, step, asked, self.choice(asked), kind)
            elif any(q.box == ACT and q.answer for q in self.asked):   # with no act there is nothing to go by, and the Narrator takes the turn up
                self._small_form(ask, step, asked, self.form(asked), kind)
        return {"parsed": self.reply(), "raw": {}, "seconds": round(sum(c["seconds"] for c in self.calls), 1)}

    def direct(self, ask: Callable) -> list[str]:
        """The novelist's notes, for every step after this one."""
        shape = {"type": "object", "properties": {"what_changes": {"type": "array", "minItems": 6, "maxItems": 8, "items": {"type": "string"}}}, "required": ["what_changes"]}
        for again in ("", ".again"):
            got = ask(NOVELIST, self.novelist(), shape, again)
            notes = got.get("what_changes") if isinstance(got, dict) else None
            if isinstance(notes, list) and (notes := [x.strip() for x in notes if isinstance(x, str) and x.strip()]):
                self.notes = self.let_through(notes)
                break
            self.trouble["written without the novelist" if again else "novelist asked again"] += 1
        return self.notes   # with none, its own voice is still in front of it

    def write_step(self, ask: Callable, step: str) -> None:
        """One step of prose, asked and read until each of its questions has an answer or is left empty."""
        asked = [q for q in self.asked if q.step == step]
        def alone(q: Question, n: int, again: str = "") -> str:
            return (answers_in(ask(step, self.writing([q]), again=f".q{n}{again}"), 1) or [""])[0]

        got = answers_in(ask(step, self.writing(asked)), len(asked))
        if got is None and len(asked) > 1:
            self.trouble["step asked again: answers missing or misnumbered"] += 1
            got = answers_in(ask(step, self.writing(asked), again=".again"), len(asked))
            if got is None:
                self.trouble["step asked one question at a time"] += 1
        for n, q in enumerate(asked, 1):   # one asked alone may lean on the answers before it, as it would among them
            text = got[n - 1] if got else alone(q, n) if len(asked) > 1 else ""
            if not text and not q.may_be_empty:
                self.trouble["question asked again: empty"] += 1
                text = alone(q, n, ".again")
                self.trouble["question left empty"] += not text
            q.answer = None if q.may_be_empty and is_nothing(text) else text or None

    def _small_form(self, ask: Callable, step: str, asked: list[Question], messages: list[dict], what: str) -> None:
        """A choice, or where the turn ended. What cannot be read twice over is left out, and code meets the gap as it always has."""
        shapes = {q.box: self.schema["properties"][q.box] for q in asked}
        for again in ("", ".again"):
            got = ask(step, messages, {"type": "object", "properties": shapes, "required": list(shapes)}, again)
            self.formed.update({k: got[k] for k in shapes if k not in self.formed and isinstance(got, dict) and k in got and _fits(got[k], shapes[k])})
            if all(k in self.formed for k in shapes):
                return
            self.trouble[f"{what} left out" if again else f"{what} asked again"] += 1

    # ---- putting it back ----
    def reply(self) -> dict[str, Any]:
        """Every answer back under the name of its box, in today's order. A small form that could not be read leaves its box out."""
        def answer(q: Question, shape: dict) -> str | None:
            return q.answer or (None if isinstance(shape["type"], list) and "null" in shape["type"] else "")

        out: dict[str, Any] = {}
        small = {step for step, kind in STEPS if kind != PROSE}
        for name, shape in self.schema["properties"].items():
            mine = [q for q in self.asked if q.box == name]
            if name == AWAKE:
                fields = shape["items"]["properties"]
                out[name] = [{"part": part, **{q.box: answer(q, fields[q.box]) for q in self.asked if q.part == part}} for part in fields["part"]["enum"]]
            elif name == "notices":
                out[name] = [{"notice": q.number, "how_i_read_it": q.answer or ""} for q in mine]
            elif mine[0].step not in small:
                out[name] = answer(mine[0], shape)
            elif name in self.formed:
                out[name] = self.formed[name]
        return out


def begin(state: dict, character: dict, turn: dict, own: list[dict], schema: dict, let_through: Callable = lambda value: value) -> Turn:
    """One turn, ready to write. `state`: the creature's evening so far (`name`, `messages` before this turn, `standing`, `situations`,
    `feels_now`). `turn`: what the turn's prompt is assembled from. `own` and `schema`: the boxes the one form would have."""
    ctx = {"block_text": vctx.load_block_text(turn.get("prompts_dir"), steps=True), "block_text_used": set()}
    name = vctx.display_name(state["name"])
    # Before it has said how it feels, what it feels is how the evening found it. A thing clean forgotten is gone from the feeling too.
    felt = state.get("feels_now") or next(b.parts["starts_as"] for b in state["standing"] if b.block_id == "character_tonight")
    say = lambda key, **v: vctx._t(ctx, key if "." in key else f"writing_steps.{key}", **{"name": name, "whose": f"{name}'s", **v})
    standing = [replace(b, text=_map(b, say) if turn.get("round_data") else "") if b.block_id in MAPS else b for b in state["standing"]]
    return Turn(
        standing=standing, given=vctx.assemble_context(**turn, steps=True).blocks, messages=state["messages"], situations=state["situations"], schema=schema,
        own=[{**q, "ask": vctx._t(ctx, "voice_card.habit_asked", habit=turn["card"]["habit"]) if q["key"] == vvoice.HABIT else vvoice.in_this_way(q["ask"], steps=True),
              **({"ask_for_all": vvoice.in_this_way(q["ask_for_all"], steps=True)} if q.get("ask_for_all") else {})} for q in own],
        feeling=let_through(state.get("felt_without_it", {}).get(felt, felt)), let_through=let_through, off_page=off_page(character), says_whose=says_whose(character), say=say,
        together=frozenset(p for p in (turn["card"].get("body") or {}).get("awake") or [] if len(vvoice.members(turn["card"], p)) > 1))


def _map(block: Any, say: Callable) -> str:
    """The places it knows, for a turn that can end somewhere else: all by name in one line, then only those it has something written of."""
    names, drawn = block.parts["names"], block.parts["drawn"]
    return drawn if block.parts["all_drawn"] else _join(say("evening.places", places="; ".join(names)), drawn)


def own_of(character: dict) -> list[dict]:
    """Every question on its sheet."""
    return [q for asked in (character.get("questions") or {}).values() for q in asked]


def writes_in_steps(character: dict) -> bool:
    return bool((character.get("voice") or {}).get("writes_in_steps"))


def check(resident_id: str, character: dict) -> None:
    """Every question on a sheet has a home, found out before the evening begins and not halfway through it."""
    own = {q["key"]: q for q in own_of(character)}
    for key, q in own.items():
        try:
            home(box_of(key, {"enum": q["choices"]} if q.get("choices") else {}, own))
        except ValueError as exc:
            raise ValueError(f"{resident_id}.toml: {exc}") from None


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

"""What makes one creature think and tell unlike another, read from its sheet (tools/venus_sheets.py).

Three pieces, and no creature named in any of them:
  the card    just above the reply: voice, how this mood shows, and what was rolled for this turn (one attitude, one
              habit, where a comparison may come from or that none is wanted, and which parts of the body are awake);
  the boxes   a creature's own questions, beside or in place of the shared ones;
  settling    a reply put into the field names every saved night uses, so whoever reads a night reads old and new alike.

What was rolled is saved with the turn. Nothing rolled comes back while others are waiting to be used.
"""
from __future__ import annotations

import re
from typing import Any, Callable

import venus_sheets as sheets

# How far a pulse goes when it does not take in the whole body, and what a whole body may hold.
HERE, SOME, WHOLE = "here", "some", "whole"


def _rest(dice: Any, kind: str, who: str, lines: list[str], used: dict[str, list[str]]) -> str:
    """One line, never one still resting. Half the list rests at most, so that there is always a choice."""
    resting = used.setdefault(kind, [])
    fresh = [x for x in lines if x not in resting] or lines
    line = dice._pick(kind, who, dict.fromkeys(fresh, 1))
    resting.append(line)
    del resting[:-max(1, len(lines) // 2)]
    return line


_SMALL_WORDS = frozenset("the and one its your this that let then with from into before after when while under over them they".split())


def _restates(line: str, other: str) -> bool:
    """Whether two lines ask for the same bit of business, judged by the longer words they share."""
    a, b = ({w[:5] for w in re.findall(r"[a-z]{3,}", x.lower()) if w not in _SMALL_WORDS} for x in (line, other))
    return len(a & b) >= 3 and len(a & b) >= 0.35 * min(len(a), len(b))


def roll_card(dice: Any, who: str, character: dict, used: dict[str, list[str]], mood: str | None = None, in_water: bool = False) -> dict[str, Any]:
    """What this turn's card holds. Empty for a sheet with none of these settings: no dice are rolled for it."""
    voice, card = character.get("voice") or {}, {}
    if feels := (character.get("mood_feels") or {}).get(mood):   # the same mood sits in the body a new way each turn
        tell = (character.get("mood_tells") or {}).get(mood) or []
        card["mood_feel"] = _rest(dice, "mood in the body", who, [*([tell] if isinstance(tell, str) else tell), *feels], used)
    if voice.get("attitudes"):
        card["attitude"] = _rest(dice, "attitude", who, voice["attitudes"], used)
    if voice.get("habits"):
        # A habit that only says the attitude over again sits this turn out.
        others = [h for h in voice["habits"] if not _restates(h, card.get("attitude", ""))]
        card["habit"] = _rest(dice, "habit", who, others or voice["habits"], used)
    if voice.get("comparison_sources"):
        many = dice._pick("comparison", who, voice.get("comparison_odds") or {"none": 1, "one": 1})
        card["comparisons"] = [_rest(dice, "comparison source", who, voice["comparison_sources"], used)
                               for _ in range({"none": 0, "one": 1, "two": 2}[many])]
    if parts := roll_parts(dice, who, character, in_water):
        card["body"] = parts
    return card


def roll_parts(dice: Any, who: str, character: dict, in_water: bool = False) -> dict[str, Any] | None:
    """Which parts are awake, where a pulse begins and how far it goes. Code decides, so Gemma never has to.
    Afloat, a body that needs fewer parts to hold it up can have more of them busy (`awake_in_water`)."""
    me = character.get("self") or {}
    if me.get("where_the_i_lives", sheets.ONE_CENTRE) == sheets.ONE_CENTRE:
        return None
    many = int(dice._pick("parts awake", who, (in_water and me.get("awake_in_water")) or me.get("awake") or {"1": 1}))
    awake = dice.rng.sample(me["parts"], many)
    out: dict[str, Any] = {"awake": awake, "at_once": many > 1 and dice.rng.random() < 0.5}
    if me["where_the_i_lives"] == sheets.GATHERS:
        whole = float((me.get("whole_chance") or {}).get(str(many), 0))
        rest = (1 - whole) / 2   # shared evenly between staying where it began and reaching some other parts
        out["spread"] = dice._pick("pulse", who, {HERE: rest, SOME: rest, WHOLE: whole}, inputs={"awake": awake})
        if out["spread"] == WHOLE:
            out["gathering"] = dice._pick("gathering", who, me.get("gatherings") or {"no_self": 1})
    return out


def passing(dice: Any, who: str, character: dict, used: dict[str, list[str]], place: str | None = None) -> dict[str, Any]:
    """Something small that brushes past a creature's senses this round, felt without its cause.

    What this creature takes for granted may be set beside it. (A happening caught faintly goes astray in its own ways:
    venus_misreading.choose_thing.) `places` on the sheet says where they can happen. It is never told that the two might not belong together."""
    table, out = character.get("passing") or {}, {}
    if (senses := table.get("senses")) and (not table.get("places") or place in table["places"]):
        chance = float(table.get("chance", 0.4))
        if dice._pick("passing sense", who, {"yes": chance, "no": 1 - chance}) == "yes":
            felt = _rest(dice, "what passes", who, [s["felt"] for s in senses], used)
            out = next(dict(s) for s in senses if s["felt"] == felt)
    normal = (character.get("misreading") or {}).get("normal_for_me")
    if normal and out:
        chance = float(dice.rules["misreading_things"]["chance"])
        if dice._pick("a thing misread", who, {"yes": chance, "no": 1 - chance}) == "yes":
            out["normal_for_me"] = _rest(dice, "what is normal", who, normal, used)
    return out


def reach_parts(dice: Any, card: dict, numbers: list[int]) -> None:
    """Which awake part each thing that was caught reaches. A part answers only what reached it."""
    if "spread" in (card.get("body") or {}):
        card["body"]["reached"] = {str(n): dice.rng.choice(card["body"]["awake"]) for n in numbers}


def part_that_met(card: dict, number: int) -> str | None:
    return ((card.get("body") or {}).get("reached") or {}).get(str(number))


def part_tag(part: str) -> str:
    """Marks a memory as one part's own, so that it surfaces when that part is awake again."""
    return "part:" + re.sub(r"[^a-z0-9]+", "-", part.lower()).strip("-")


def part_tags(card: dict) -> list[str]:
    body = card.get("body") or {}
    return [part_tag(p) for p in body["awake"]] if "spread" in body else []


def within_reach(dice: Any, who: str, card: dict, things: list[str], used: dict[str, list[str]]) -> None:
    """One plain thing in the place for each part that is busy on its own, so that code and not habit says where an arm
    has got to (June, 2026-12-24). Things rest between turns, and no two parts get the same one."""
    body = card.get("body") or {}
    if things and body and "spread" not in body:
        body["near"], left = {}, list(things)
        for part in body["awake"]:
            if left:
                left.remove(thing := _rest(dice, "within reach", who, left, used))
                body["near"][part] = thing


BRUSHED = "brushed"   # marks a part's memory of something that touched it and sprang away


def learned(card: dict, who: str, memories: list[dict]) -> dict[str, int]:
    """How often each awake part has felt something touch it and go. Counted from its own memories, so that it lasts from
    night to night, and one part's lesson is never another's.
    Kept with the card for the record. The creature is not told: each part has its own memories to go by."""
    counts = {p: sum(m.get("perspective") == who and {BRUSHED, part_tag(p)} <= set(m.get("tags") or []) for m in memories)
              for p in ((card.get("body") or {}).get("awake") or [])}
    return {p: n for p, n in counts.items() if n}


def pass_on(dice: Any, who: str, character: dict, card: dict, memories: list[dict]) -> dict | None:
    """Now and then a pulse that gathers the whole body carries what one part has learned to a part that never met it.
    Nothing else moves a lesson about, so parts can go on disagreeing for a long while."""
    body = card.get("body") or {}
    if body.get("spread") != WHOLE or not (knows := sorted(body.get("learned") or {})):
        return None
    chance = float(dice.rules["lessons"]["whole"])
    if dice._pick("a lesson carried on", who, {"yes": chance, "no": 1 - chance}) == "no":
        return None
    have = {t for m in memories if m.get("perspective") == who and BRUSHED in (m.get("tags") or []) for t in m["tags"]}
    lacking = [p for p in character["self"]["parts"] if part_tag(p) not in have]
    if not lacking:
        return None
    body["passed_on"] = {"from": dice.rng.choice(knows), "to": dice.rng.choice(lacking)}
    return body["passed_on"]


def how_it_takes_things(rules: dict, mood: str | None, conditions: list[dict]) -> str | None:
    """`sure` or `testing`, by the mood it is in by now or by what has hold of it. Most moods say nothing of it."""
    how = rules["taking_things"]
    if mood in how["sure_moods"] or any(c.get("name") in how["sure_conditions"] for c in conditions):
        return "sure"
    return "testing" if mood in how["testing_moods"] else None


HABIT = "a_small_habit"


def habit_in_its_box(card: dict, own: list[dict], turn: str) -> dict | None:
    """The rolled habit as a question of its own, after what was noticed and before what is done, since many habits are
    deeds that need a cause. It may go unanswered. A line on the card with no box was passed over. A body with boxes of
    its own in place of `meanwhile` keeps the habit on its card, as how the lines fall."""
    if turn != "round" or not card.get("habit_box") or any("meanwhile" in stands_for(q) for q in own):
        return None
    return {"key": HABIT, "kind": "action", "place": "before_action", "may_be_empty": True, "ask": card["habit_box"]}


def forgotten_part(dice: Any, card: dict, doing: dict[str, dict], round_num: int) -> dict | None:
    """A part that was busy a round or two ago and is not awake now: what it was at comes back, unasked for."""
    awake = (card.get("body") or {}).get("awake") or []
    waiting = {p: d for p, d in doing.items() if p not in awake and 1 <= round_num - d["round"] <= 2}
    if not waiting:
        return None
    part = dice.rng.choice(sorted(waiting))
    doing.pop(part)
    return {"part": part, "was": waiting[part]["text"]}


def _listed(t: Callable, names: list[str]) -> str:
    return t("and").join(x for x in (", ".join(names[:-1]), names[-1]) if x)


def card_lines(t: Callable, name: str, voice: str, mood_shows: str, card: dict, turn: str, moves: list[str] = (),
               ready: str = "", habit_asked: bool = False) -> list[str]:
    """The card as this creature reads it. `t(key, **values)` fills a line of block-text.toml [voice_card]."""
    kind = "gathers" if (card.get("body") or {}).get("spread") else "one"
    def say(key: str, **values: Any) -> str:
        return t(f"{key}_gathers" if kind == "gathers" else key, **values)

    lines = [say("heading", name=name)]
    if voice:
        lines.append(t(f"voice_{kind}", voice=voice))
        lines.append(say("feeling_moves", ways=" ".join(moves)).rstrip())
    # The roll only chooses where the evening begins. After that its own earlier replies are in front of it every turn, and
    # the card says nothing of mood (June, 2026-12-24).
    if turn == "opening" and (mood_shows := card.get("mood_feel") or mood_shows):
        lines.append(t(f"mood_{kind}", mood=mood_shows))
        if ready and kind == "one":
            lines.append(t("ready", ready=ready))
    if card.get("takes_things") and turn != "journal":
        lines.append(say(f"takes_things_{card['takes_things']}"))
    if card.get("attitude") and turn != "journal":
        lines.append(t("attitude", name=name, attitude=card["attitude"]))
    if card.get("habit") and not habit_asked:
        lines.append(say("habit", habit=card["habit"]))
    if "comparisons" in card:
        lines.append(say("comparison", name=name, sources=t("and").join(card["comparisons"])) if card["comparisons"] else t("plainly"))
    if (body := card.get("body")) and turn != "journal":
        lines += _body_lines(t, body)
    return lines


def _body_lines(t: Callable, body: dict) -> list[str]:
    awake = _listed(t, body["awake"])
    if "spread" not in body:   # a centre with parts that act for themselves
        near = body.get("near") or {}
        lines = [t("parts_busy", parts=_listed(t, [t("part_near", part=p, thing=near[p]) if p in near else p for p in body["awake"]]))]
        if back := body.get("forgotten"):
            lines.append(t("part_returns", part=back["part"], was=back["was"]))
        return lines
    lines = [t("awake_one" if len(body["awake"]) == 1 else "awake_at_once" if body["at_once"] else "awake_in_turn", parts=awake)]
    key = f"pulse_{body['gathering']}" if body["spread"] == WHOLE else f"pulse_{body['spread']}"
    return [*lines, t(key, first=body["awake"][0])]


# ---- a creature's own boxes ----

def boxes(character: dict, turn: str, card: dict) -> list[dict]:
    """Its own questions for this turn. One asked `when = "whole"` is there only when the whole body gathers, and one asked
    `when = "returns"` only when a forgotten part comes back: a box that is always there is always filled."""
    body = card.get("body") or {}
    here = {None: True, "whole": body.get("spread") == WHOLE, "returns": bool(body.get("forgotten"))}
    mine = (character.get("questions") or {}).get(turn) or []
    if turn == "round" and card.get("just_arrived"):
        # Asked once it is there, not when it only chose where to go. What meets it first stands in for its usual first look.
        first = [{**q, "place": "before_notices"} for q in (character.get("questions") or {}).get("arrival") or []]
        mine = [*first, *(q for q in mine if not (first and q["kind"] == "reading" and q.get("place") == "before_notices" and q.get("per") != "part"))]
    if habit := habit_in_its_box(card, mine, turn):
        mine = [*mine, habit]
    return [q for q in mine if here[q.get("when")]]


def stands_for(q: dict) -> list[str]:
    """The shared boxes this one stands in for."""
    names = q.get("instead_of") or []
    return names if isinstance(names, list) else [names]


def with_boxes(schema: dict, own: list[dict], card: dict, action: str = "what_i_do", without: tuple[str, ...] = ()) -> dict:
    """The shared reply with a creature's own boxes set in. A box can stand in for a shared one. `without` names shared
    boxes this turn does not ask for."""
    replaced = {*without, *(name for q in own for name in stands_for(q))}
    made = {place: _properties([q for q in own if q.get("place", "before_action") == place], card) for place in sheets.PLACES}
    properties: dict[str, Any] = {}
    for key, value in schema["properties"].items():
        if key == "notices" or (key == action and "notices" not in schema["properties"]):
            properties.update(made.pop("before_notices", {}))
        if key in (sheets.FELT[0], action):   # what it wants leads straight into what it does, with nothing between
            properties.update(made.pop("before_action", {}))
        if key not in replaced:
            properties[key] = value
        if key == action:
            properties.update(made.pop("after_action", {}))
    return {**schema, "properties": properties, "required": list(properties)}


def _properties(own: list[dict], card: dict) -> dict[str, Any]:
    out: dict[str, Any] = {}
    awake = (card.get("body") or {}).get("awake") or []
    for q in own:
        if q.get("per") == "part" and awake:
            # One answer for each part that is awake: its name first, then everything asked of a part.
            entry = out.setdefault("awake_parts", {"type": "array", "minItems": len(awake), "maxItems": len(awake), "items": {
                "type": "object", "properties": {"part": {"type": "string", "enum": awake}}, "required": ["part"]}})["items"]
            entry["properties"][q["key"]] = {"type": "string"}
            entry["required"].append(q["key"])
        else:
            out[q["key"]] = {"type": ["string", "null"] if q.get("may_be_empty") else "string"}
    return out


def ask_lines(t: Callable, own: list[dict], place: str, card: dict) -> str:
    """The lines that explain those boxes, for the instructions above the reply."""
    mine = [q for q in own if q.get("place", "before_action") == place]
    each = [q for q in mine if q.get("per") == "part"] if (card.get("body") or {}).get("awake") else []
    lines = []
    if each:
        lines.append(t("each_part", parts=_listed(t, card["body"]["awake"])))
        lines += [f"  - `{q['key']}`: {q['ask']}" for q in each]
    lines += [f"- `{q['key']}`: {q['ask']}" for q in mine if q not in each]
    return "".join(line + "\n" for line in lines)


def without_replaced(text: str, own: list[dict], without: tuple[str, ...] = ()) -> str:
    """An instruction file without the lines about boxes that one of its own now stands in for."""
    replaced = {*without, *(name for q in own for name in stands_for(q))}
    out, skipping = [], False
    for line in text.splitlines():
        if box := re.match(r"((?:\{\w+\})*)(\s*)- `(\w+)`", line):
            if box[2]:   # a box inside another: gone with it, or on its own
                if skipping or box[3] in replaced:
                    continue
            else:
                skipping = box[3] in replaced
                if skipping and box[1]:
                    out.append(box[1] + "\0")   # its own boxes still open here
        elif not line.startswith("  "):
            skipping = False
        if not skipping:
            out.append(line)
    return "\n".join(out).replace("\0\n", "").replace("\0", "")


# ---- settling ----
def _feeling(reply: dict) -> dict:
    """The three parts of a feeling as one passage, under `why`, the name every saved night uses."""
    parts = [x.strip() for k in sheets.FELT if isinstance(x := reply.get(k), str) and x.strip()]
    return {**{k: v for k, v in reply.items() if k not in sheets.FELT}, **({"why": " ".join(parts)} if parts else {})}


def felt_parts(sent: Any) -> dict[str, str]:
    """The same feeling, still in its parts, kept beside the saved turn so that a storyteller may take one and leave another."""
    return {k: x.strip() for k in sheets.FELT if isinstance(sent, dict) and isinstance(x := sent.get(k), str) and x.strip()}


def feeling_now(sent: Any, own_boxes: list[dict] | None) -> str | None:
    """How a creature just said it felt and how its body showed it, for the card of its next turn; never what it wanted,
    which is over. One with boxes of its own instead gives what it said there of the whole body."""
    sent = sent if isinstance(sent, dict) else {}
    parts = [x.strip() for k in sheets.FELT[:2] if isinstance(x := sent.get(k), str) and x.strip()]
    if not any(k in sent for k in sheets.FELT):
        parts = [b["text"] for b in own_boxes or [] if b["kind"] == "feeling" and not b.get("part")]
    return " ".join(parts) or None


def unasked(exchange: dict | None, round_data: dict | None = None) -> tuple[str, ...]:
    """Shared boxes this turn leaves out. A creature is asked what it wonders once in a meeting, and is asked about
    something from elsewhere, or about a journey, only when there is one."""
    if (exchange or {}).get("wondered_already"):
        return ("what_i_wonder",)
    if round_data is None:
        return ()
    return (*(() if round_data.get("from_elsewhere") else ("from_elsewhere", "do_i_follow")), *(() if round_data.get("journey") else ("journey_choice",)))


ONLY_WHEN = {"elsewhere": "from_elsewhere", "journey": "journey_choice"}   # words about a box, gone when the box is


def only_what_is_asked(text: str, without: tuple[str, ...]) -> str:
    """An instruction may hold words for some turns only, written [[elsewhere:...]] or [[journey:...]]."""
    return re.sub(r"\[\[(\w+):(.*?)\]\]", lambda m: "" if ONLY_WHEN[m[1]] in without else m[2], text)


def settle(reply: Any, own: list[dict], card: dict) -> Any:
    """A reply under the field names of every saved night, with its own boxes kept whole in `own_boxes`.

    A reply that did not come through as asked is returned as it is, for whoever handles that."""
    if not isinstance(reply, dict):
        return reply
    out = _feeling(reply)
    kept, stands_in = [], {}
    asked = {q["key"]: q for q in own}
    for entry in out.pop("awake_parts", None) or []:
        for key, text in entry.items() if isinstance(entry, dict) else ():
            if key in asked and isinstance(text, str) and text.strip():
                kept.append(_kept(asked[key], text, part=entry.get("part")))
    for key, q in asked.items():
        text = out.pop(key, None)
        if isinstance(text, str) and text.strip():
            kept.append(_kept(q, text))
    if any("notices" in stands_for(q) for q in own):
        out["notices"] = []   # answered part by part, in its own boxes
    for q, name in ((q, name) for q in own for name in stands_for(q)):
        if name != "notices" and name not in sheets.FELT:
            if name != "what_i_wonder" or q["kind"] == "wondering":   # an edge that leans is not a question
                stands_in.setdefault(name, []).extend(x["text"] for x in kept if x["key"] == q["key"])
    for name, texts in stands_in.items():
        if texts:
            out[name] = "\n".join(texts)
    if kept:
        out["own_boxes"] = kept
    if gathering := (card.get("body") or {}).get("gathering"):
        out["gathering"] = gathering
    return out


def _kept(q: dict, text: str, part: str | None = None) -> dict[str, Any]:
    return {"key": q["key"], "kind": q["kind"], "text": text.strip(), "place": q.get("place", "before_action"), "on_page": q.get("on_page", True),
            **({"part": part} if part else {})}

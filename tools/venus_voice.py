"""What makes one creature think and tell unlike another, read from its sheet (tools/venus_sheets.py).

Three pieces, and no creature named in any of them:
  the card    just above the reply: voice, how this mood shows, and what was rolled for this turn (one attitude, one
              habit, where a comparison may come from or that none is wanted, and which parts of the body are awake);
  the boxes   a creature's own questions, beside or in place of the shared ones;
  settling    a reply put into the field names every saved night uses, so whoever reads a night reads old and new alike.

What was rolled is saved with the turn. Nothing rolled comes back while others are waiting to be used.
"""
from __future__ import annotations

import json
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


def roll_card(dice: Any, who: str, character: dict, used: dict[str, list[str]], mood: str | None = None, doing: str = "still",
              taken: frozenset[str] = frozenset()) -> dict[str, Any]:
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
    if parts := roll_parts(dice, who, character, doing, taken):
        card["body"] = parts
    return card


def team_name(parts: list[str]) -> str:
    """Parts busy at one thing between them, as one name: "the left arm with the right arm and the back arm"."""
    if len(parts) == 1:
        return parts[0]
    return f"{parts[0]} with " + " and ".join(x for x in (", ".join(parts[1:-1]), parts[-1]) if x)


def roll_teams(dice: Any, who: str, me: dict, awake: list[str]) -> dict[str, list[str]]:
    """The awake parts, shared out over fewer things than there are parts: several may work at one thing together.
    Without `separate_things` on the sheet, each part is at a thing of its own."""
    odds = {n: w for n, w in (me.get("separate_things") or {}).items() if int(n) <= len(awake)}
    if not awake or not any(odds.values()):
        return {p: [p] for p in awake}
    many = int(dice._pick("separate things", who, odds, inputs={"awake": awake}))
    teams = [[p] for p in awake[:many]]
    for part in awake[many:]:
        dice.rng.choice(teams).append(part)
    ordered = [sorted(t, key=me["parts"].index) for t in teams]
    return {team_name(t): t for t in ordered}


def roll_parts(dice: Any, who: str, character: dict, doing: str = "still", taken: frozenset[str] = frozenset()) -> dict[str, Any] | None:
    """Which parts are awake, where a pulse begins and how far it goes. Code decides, so Gemma never has to.
    `doing` is what the body is at (venus_sheets.AWAKE): afloat it needs no parts to hold it up, and swimming takes them all.
    `taken`: parts at something their creature has not noticed, so the card must not say they are anywhere else."""
    me = character.get("self") or {}
    if me.get("where_the_i_lives", sheets.ONE_CENTRE) == sheets.ONE_CENTRE:
        return None
    many = int(dice._pick("parts awake", who, sheets.awake_odds(me, doing) or {"1": 1}))
    free = [p for p in me["parts"] if p not in taken]
    many = min(many, len(free))
    awake = dice.rng.sample(free, many)
    out: dict[str, Any] = {"awake": awake, "at_once": many > 1 and dice.rng.random() < 0.5}
    if me["where_the_i_lives"] == sheets.WITH_PARTS:   # from here on a team of parts goes by one name, and answers once
        out["teams"] = roll_teams(dice, who, me, awake)
        out["awake"] = list(out["teams"])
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


def members(card: dict, name: str) -> list[str]:
    """The single parts behind a name on the card: itself, or every part of a team."""
    return ((card.get("body") or {}).get("teams") or {}).get(name) or [name]


def forgotten_part(dice: Any, card: dict, doing: dict[str, dict], round_num: int) -> dict | None:
    """A part that was busy a round or two ago and is not awake now: what it was at comes back, unasked for."""
    body = card.get("body") or {}
    awake = {p for name in body.get("awake") or [] for p in members(card, name)}
    if not awake:   # every part is taken up with swimming
        return None
    waiting = {p: d for p, d in doing.items() if awake.isdisjoint(d.get("parts") or [p]) and 1 <= round_num - d["round"] <= 2}
    if not waiting:
        return None
    name = dice.rng.choice(sorted(waiting))
    at = doing.pop(name)
    part = dice.rng.choice(at["parts"]) if at.get("parts") else name   # one arm of a team is the one it lost
    return {"part": part, "was": at["text"], **{k: at[k] for k in ("near", "place") if at.get(k)}}


def _asks_after_a_part(q: dict) -> bool:
    return q["kind"] == "thread" and q.get("per") == "part"


def what_parts_are_at(t: Callable, character: dict, card: dict, own_boxes: list[dict] | None) -> dict[str, str]:
    """What each busy part goes on with, for when its creature loses track of it: the creature's own words, or only what the
    part was near, when nothing of it had reached the creature or it was not asked (June, 2026-12-25)."""
    if not any(map(_asks_after_a_part, (character.get("questions") or {}).get("round") or [])):
        return {}
    body = card.get("body") or {}
    said = {x["part"]: x["text"] for x in own_boxes or [] if x["kind"] == "thread" and x.get("part")}
    near = {p: t("part_only_near", thing=thing) for p, thing in (body.get("near") or {}).items()}
    return {p: at for p in body.get("awake") or [] if (at := said.get(p) or near.get(p))}


def small_thing(near: str | None, small: list[str]) -> str | None:
    """The thing itself, when what a part was at is something it could have kept hold of."""
    return next((x for x in small if near and near.startswith(x)), None)


def _speaks_of(thing: str, text: str) -> bool:
    word = re.findall(r"[a-z]+", thing.lower())[-1]
    return bool(re.search(rf"\b{word}(?:s|es)?\b", text.lower()))


DEEDS = ("what_i_do", "my_opening", "move_to", "what_i_do_with_it")   # what it did others saw, and the world answered: it cannot be unknown again


def forget(messages: list[dict], turns: list[dict], name: str, thing: str, t: Callable) -> list[dict] | None:
    """The conversation as it stands for a creature that has clean forgotten one thing a part of it had hold of, or None
    when that thing runs through something it did, or the evening itself has spoken of it to them. Only what is sent to it changes: every saved turn stays whole."""
    cards = {turn["input"]: turn.get("card") or {} for turn in turns if isinstance(turn.get("input"), str)}
    out = []
    for m in messages:
        text = m["content"]
        body = (cards.get(text) or {}).get("body") or {} if m["role"] == "user" else {}
        if name in (body.get("awake") or []) and (body.get("near") or {}).get(name, "").startswith(thing):
            left = [p for p in body["awake"] if p != name]
            if not left:   # a turn that was all about that part has nothing to stand on without it
                return None
            less = {**body, "awake": left}
            for was, now in ((_body_lines(t, body)[0], _body_lines(t, less)[0]), (_listed(t, body["awake"]), _listed(t, left))):
                text = text.replace(was, now)
        if m["role"] == "user" and _speaks_of(thing, text):   # it would still be read there, so it cannot be new again
            return None
        if m["role"] == "assistant" and _speaks_of(thing, text):
            try:
                said = json.loads(text)
            except ValueError:
                return None
            if any(_speaks_of(thing, str(said.get(k) or "")) for k in DEEDS):
                return None
            text = json.dumps(_without(said, thing), ensure_ascii=False, indent=1)
        out.append({**m, "content": text})
    return out


def _without(value: Any, thing: str) -> Any:
    """A saved reply without the sentences that speak of the thing. What is left empty goes with them."""
    if isinstance(value, str):
        return " ".join(s for s in re.split(r"(?<=[.!?…])\s+", value) if not _speaks_of(thing, s))
    if isinstance(value, list):
        return [w for x in value if not (isinstance(x, dict) and "part" in x and any(_speaks_of(thing, str(v)) for v in x.values()))
                if (w := _without(x, thing)) not in ("", {}, [])]
    if isinstance(value, dict):
        kept = {k: (v if v in ("", [], {}, None) else _without(v, thing)) for k, v in value.items()}
        return {k: v for k, v in kept.items() if v != "" or value[k] == ""}
    return value


def comes_back(dice: Any, who: str, character: dict, card: dict, doing: dict[str, dict], round_num: int, *, unseen: list[str] = (),
               finds: list[str] = (), fast: list[str] = (), clean: dict[str, Any] | None = None) -> dict | None:
    """What a part brings back this round. One the creature lost track of a round or two ago; or one with something in its
    grip that the creature has clean forgotten (`clean`: which ones can be, by name); or one with something it was never told
    of, out of the small things that were in reach earlier tonight (`finds`): a part nobody has spoken of (`unseen`), if any is left.
    That part may instead have taken hold of something here that will not come along (`fast`)."""
    me, clean = character.get("self") or {}, clean or {}
    awake = {p for name in (card.get("body") or {}).get("awake") or [] for p in members(card, name)}
    if not awake:   # every part is taken up with swimming
        return None
    waiting = {n: d for n, d in doing.items() if awake.isdisjoint(d.get("parts") or [n])}
    ways = {sheets.LOST_TRACK: any(1 <= round_num - d["round"] <= 2 for d in waiting.values()),
            sheets.FORGOTTEN: (gone := sorted(n for n in waiting if n in clean)),
            sheets.NEVER_KNEW: (free := [p for p in unseen if p not in awake] or [p for p in me.get("parts") or [] if p not in awake]) and (finds or fast)}
    odds = {w: n for w, n in (me.get("comes_back") or {sheets.LOST_TRACK: 1}).items() if n and ways[w]}
    if not odds:
        return None
    way = dice._pick("what comes back", who, odds) if len(odds) > 1 else next(iter(odds))
    if way == sheets.LOST_TRACK:
        return forgotten_part(dice, card, doing, round_num)
    if way == sheets.FORGOTTEN:
        name = dice.rng.choice(gone)
        at = doing.pop(name)
        return {"part": dice.rng.choice(at.get("parts") or [name]), "name": name, "was": at["text"], "held": at["small"], "way": way}
    part = dice.rng.choice(free)
    if fast and (not finds or dice._pick("what it has hold of", who, {"something small": 1, "something fixed": 1}) == "something fixed"):
        return {"part": part, "was": "", "held": dice.rng.choice(list(fast)), "way": way, "fast": True}
    return {"part": part, "was": "", "held": dice.rng.choice(list(finds)), "way": way}


def remembered_here(memories: list[dict], most: int = 2) -> str:
    """What the whole creature last noticed in this place, newest first, in the words it noticed it in."""
    seen: list[str] = []
    for m in reversed(memories):
        for x in m.get("account") or []:
            if (said := (x.get("noticed") or "").strip()) and said not in seen:
                seen.append(said)
    return " ".join(seen[:most])


def part_way(dice: Any, who: str, character: dict, used: dict[str, list[str]], fast: bool) -> str:
    """What a part might get up to with the thing it has, so that code and not habit picks: left to themselves the arms only
    ever pulled a thing closer (June, 2026-12-25). Ways rest between turns. "" for a sheet that lists none."""
    ways = (character.get("self") or {}).get("lost_part_ways_fast" if fast else "lost_part_ways")
    return _rest(dice, "what a part does with a fixed thing" if fast else "what a part does with a thing", who, ways, used) if ways else ""


def lost_part_prompt(character: dict, part: str, near: str | None, felt: str, remembered: str, held: str = "", did: str = "", way: str = "") -> str:
    """The sheet's own words to a part its creature has lost track of. A line with nothing to go in it is left out."""
    values = {"part": part, "near": near or "", "felt": felt.strip(), "remembered": remembered, "held": held.strip(), "did": did.strip(), "way": way}
    kept = [line for line in character["self"]["lost_part_asked"].strip().splitlines()
            if not any(f"{{{k}}}" in line and not v for k, v in values.items())]
    return "\n".join(kept).format(**values)


MEANS = "what_i_mean_by_it"   # what a creature says its gesture is for. Read by code, and never passed on


VISION = "what_venus_showed_me"   # asked only on the turn a vision comes, before anything else. The Storyteller always keeps it
FIRST = "first"                    # where that box stands


def meaning_box(card: dict, character: dict) -> None:
    """What its gesture is for, once Venus has shown it something: sharing some of that, among everyday answers. Never last in the
    list, since Gemma leans toward the last thing it reads."""
    has = character["mysteries"]
    card["means"] = {"ask": has["ask"], "choices": [*has["plain"][:-1], has["share"], has["plain"][-1]], "share": has["share"]}


def shares_a_mystery(card: dict, sent: Any) -> bool:
    means = card.get("means") or {}
    if means:
        means["chosen"] = sent.get(MEANS) if isinstance(sent, dict) else None
        means["shared"] = means["chosen"] == means["share"]
    return bool(means.get("shared"))


def _listed(t: Callable, names: list[str]) -> str:
    return t("and").join(x for x in (", ".join(names[:-1]), names[-1]) if x)


def card_lines(t: Callable, name: str, voice: str, mood_shows: str, card: dict, turn: str, moves: list[str] = (),
               ready: str = "", habit_asked: bool = False) -> list[str]:
    """The card as this creature reads it."""
    return [line for _, line in card_pieces(t, name, voice, mood_shows, card, turn, moves, ready, habit_asked)]


def card_pieces(t: Callable, name: str, voice: str, mood_shows: str, card: dict, turn: str, moves: list[str] = (),
                ready: str = "", habit_asked: bool = False) -> list[tuple[str, str]]:
    """Each line of the card under a name, so that a turn written in steps can take the ones it wants without reading them
    for their words. `t(key, **values)` fills a line of block-text.toml [voice_card]."""
    kind = "gathers" if (card.get("body") or {}).get("spread") else "one"
    def say(key: str, **values: Any) -> str:
        return t(f"{key}_gathers" if kind == "gathers" else key, **values)

    lines = [("heading", say("heading", name=name))]
    if voice:
        lines.append(("voice", t(f"voice_{kind}", voice=voice)))
        lines.append(("feeling_moves", say("feeling_moves", ways=" ".join(moves)).rstrip()))
    # The roll only chooses where the evening begins. After that its own earlier replies are in front of it every turn, and
    # the card says nothing of mood (June, 2026-12-24).
    if turn == "opening" and (mood_shows := card.get("mood_feel") or mood_shows):
        lines.append(("mood", t(f"mood_{kind}", mood=mood_shows)))
        if ready and kind == "one":
            lines.append(("ready", t("ready", ready=ready)))
    if card.get("takes_things") and turn != "journal":
        lines.append(("takes_things", say(f"takes_things_{card['takes_things']}")))
    if card.get("attitude") and turn != "journal":
        lines.append(("attitude", t("attitude", name=name, attitude=card["attitude"])))
    if card.get("habit") and not habit_asked:
        lines.append(("habit", say("habit", habit=card["habit"])))
    if "comparisons" in card:
        lines.append(("comparison", say("comparison", name=name, sources=t("and").join(card["comparisons"]))) if card["comparisons"] else ("plainly", t("plainly")))
    if (body := card.get("body")) and turn != "journal":
        lines += [("busy", line) for line in _body_lines(t, body)]
    return lines


def _body_lines(t: Callable, body: dict) -> list[str]:
    if not body["awake"]:
        return []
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
        # So does it for each part: asked after apart as well, the same arm met the same petals four times in one turn.
        mine = [*first, *(q for q in mine if not (first and (_asks_after_a_part(q) or q["kind"] == "reading" and q.get("place") == "before_notices" and q.get("per") != "part")))]
    if habit := habit_in_its_box(card, mine, turn):
        mine = [*mine, habit]
    if turn == "exchange" and (means := card.get("means")):
        mine = [*mine, {"key": MEANS, "kind": "action", "place": "before_action", "choices": means["choices"],
                        "ask": means["ask"].format(choices=", ".join(f"`{c}`" for c in means["choices"]))}]
    if turn in ("round", "exchange") and (shown := card.get("vision")):
        mine = [{"key": VISION, "kind": "reading", "place": FIRST, "ask": shown["ask"], "vision_of": shown["from"]}, *mine]
    none_awake = "awake" in body and not body["awake"]   # then there is no part to ask
    return [q for q in mine if here[q.get("when")] and not (none_awake and q.get("per") == "part")]


def stands_for(q: dict) -> list[str]:
    """The shared boxes this one stands in for."""
    names = q.get("instead_of") or []
    return names if isinstance(names, list) else [names]


def with_boxes(schema: dict, own: list[dict], card: dict, action: str = "what_i_do", without: tuple[str, ...] = ()) -> dict:
    """The shared reply with a creature's own boxes set in. A box can stand in for a shared one. `without` names shared
    boxes this turn does not ask for."""
    replaced = {*without, *(name for q in own for name in stands_for(q))}
    made = {place: _properties([q for q in own if q.get("place", "before_action") == place], card) for place in sheets.PLACES}
    properties = _properties([q for q in own if q.get("place") == FIRST], card)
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
            entry["properties"][q["key"]] = {"type": ["string", "null"] if q.get("may_be_empty") else "string"}
            entry["required"].append(q["key"])
        elif q.get("choices"):
            out[q["key"]] = {"type": "string", "enum": q["choices"]}
        else:
            out[q["key"]] = {"type": ["string", "null"] if q.get("may_be_empty") else "string"}
    return out


def ask_lines(t: Callable, own: list[dict], place: str, card: dict) -> str:
    """The lines that explain those boxes, for the instructions above the reply."""
    own = [{**q, "ask": in_this_way(q["ask"])} for q in own]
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
# A question can hold different wording for the form and for turn writing. Both come from the same line.
FORM, STEPS = "form", "steps"
# Known only once a step is asked: whether its box may be left empty, whether several parts are at one thing, and what the creature
# has just chosen.
NOTHING, TOGETHER, CHOSEN = "nothing", "together", ("follow", "stay", "continue", "linger", "turn_aside")


def only_where(text: str, **holds: bool) -> str:
    """Prompt wording may hold words for some turns only, written [[elsewhere:...]]. With several words before the colon, all
    must hold. Words marked with something `holds` says nothing of stay marked, for whoever knows."""
    def one(m: re.Match) -> str:
        words = m[1].split()
        if strange := set(words) - {*ONLY_WHEN, FORM, STEPS, NOTHING, TOGETHER, *CHOSEN}:
            raise KeyError(f"prompt wording is marked [[{m[1]}:...]], and nothing says when {', '.join(sorted(strange))} holds")
        if not all(holds.get(w, True) for w in words):
            return ""
        left = [w for w in words if w not in holds]
        return f"[[{' '.join(left)}:{m[2]}]]" if left else m[2]
    return re.sub(r"\[\[([\w ]+):(.*?)\]\]", one, text, flags=re.DOTALL)


def in_this_way(text: str, steps: bool = False) -> str:
    """Wording for a turn answered in this way. The form never shows words kept for a step."""
    return only_where(text, form=False, steps=True) if steps else only_where(text, form=True, **dict.fromkeys((STEPS, NOTHING, TOGETHER, *CHOSEN), False))


def may_come_to_nothing(ask: str) -> bool:
    """Whether a question offers a way to leave it empty: only then is the one word taken for no answer."""
    return only_where(ask, **{NOTHING: True}) != only_where(ask, **{NOTHING: False})


def only_what_is_asked(text: str, without: tuple[str, ...], steps: bool = False) -> str:
    """An instruction file, without the words about boxes this turn does not ask for."""
    return only_where(in_this_way(text, steps), **{word: box not in without for word, box in ONLY_WHEN.items()})


def questions_in(text: str) -> dict[str, str]:
    """What an instruction file asks for in each box, by the box's name."""
    return {m[1]: m[2].strip() for m in re.finditer(r"^ *- `(\w+)`: (.*)$", text, re.MULTILINE)}


def settle(reply: Any, own: list[dict], card: dict) -> Any:
    """A reply under the field names of every saved night, with its own boxes kept whole in `own_boxes`.

    What a body in parts answers after its page looks back on what the page has told, so none of it goes on the page again. What
    limbs say before a page is told by that page, so it is not told a second time either.

    A reply that did not come through as asked is returned as it is, for whoever handles that."""
    if not isinstance(reply, dict):
        return reply
    out = _feeling(reply)
    kept, stands_in = [], {}
    looking_back = bool(reply.get("page") and (card.get("body") or {}).get("spread"))
    asked = {q["key"]: q for q in own}
    in_the_page = looking_back or bool(reply.get("page") and str(reply.get("what_i_do") or "").strip())
    for entry in out.pop("awake_parts", None) or []:
        for key, text in entry.items() if isinstance(entry, dict) else ():
            if key in asked and isinstance(text, str) and text.strip():
                kept.append({**_kept(asked[key], text, part=entry.get("part")), **({"on_page": False} if in_the_page else {})})
    for key, q in asked.items():
        text = out.pop(key, None)
        if isinstance(text, str) and text.strip() and not q.get("choices"):   # a choice is for code, not for the story
            kept.append(_kept(q, text))
    if shown := card.get("vision"):   # its own words for it, kept with the vision in case they are ever given whole
        shown["told"] = next((x["text"] for x in kept if x["key"] == VISION), None)
    if any("notices" in stands_for(q) for q in own):
        out["notices"] = []   # answered part by part, in its own boxes
    for q, name in ((q, name) for q in own for name in stands_for(q)):
        if name != "notices" and name not in sheets.FELT and (name == "how_i_read_it" or not looking_back):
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
            **({"part": part} if part else {}), **({"vision_of": q["vision_of"]} if q.get("vision_of") else {})}

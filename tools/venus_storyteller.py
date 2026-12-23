"""The Storyteller's code that needs no model (docs/storyteller-design-plan.md, §9 first).

It reads one resident's saved nights, puts everything that resident lived in order, decides where new
connecting prose is needed, places the resident's own words unchanged, and chooses whose story comes next.
Nothing here calls a model, and nothing is found by searching the text of a prompt or a reply.

What a night gives, and from where:
  - `state/ledger.json`   the resident's turns, notices, outcomes, journal and continuing views;
  - `episode.json`        what companions visibly did, where the resident was, and which attempts landed.
    When it is missing, whatever only it holds is listed in the night's `unknown`, never guessed.

The Diviner's own wording (`source_text`) and its name for a happening never enter an item. The names are
kept apart in `happening_names`, for the title step. Dice never enter an item either: the only trace of a
roll is `landed_as_written`, one flag for each round.

    python tools/venus_storyteller.py inspect --story <folder> --runs <folder> --resident cat --through 3 [--out <folder>]
"""
from __future__ import annotations

import argparse
import copy
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

sys.path.insert(0, str(Path(__file__).resolve().parent))
import venus_chronicler as vchron  # noqa: E402
import venus_context as vctx  # noqa: E402

STATE_FILE = "storyteller.json"
STATE_BEFORE = "state-before.json"   # beside each installment: the state as it was before that installment

# ============================================================================
# Fields registry
# ============================================================================
# Every field a saved turn can hold, and what the Storyteller does with it:
#   "story"       an item on the timeline;
#   "background"  kept in the night's `background` list, never an item;
#   "ignored"     not kept: prompts, bookkeeping, dice words, the Diviner's own wording.
# A field or kind of turn that is not here is reported in the night's `unhandled`, and
# tests/test_venus_storyteller.py checks this table against the schemas the night really uses.
STORY, BACKGROUND, IGNORED = "story", "background", "ignored"

TURN_FIELDS = {"turn_id": IGNORED, "kind": IGNORED, "response": STORY, "notices": STORY, "outcome": STORY,
               "system_input": IGNORED, "input": IGNORED, "memories_presented": IGNORED}
REPLY_FIELDS: dict[str, dict[str, str]] = {
    "opening": {"my_opening": STORY, "where_i_go": BACKGROUND, "parting_gesture": BACKGROUND},
    "round": {"notices": STORY, "from_elsewhere": STORY, "do_i_follow": BACKGROUND, "journey_choice": BACKGROUND,
              "what_i_do": STORY, "move_to": BACKGROUND, "meanwhile": STORY},
    "exchange": {"how_i_read_it": STORY, "what_i_do": STORY, "pulling_away": BACKGROUND},
    "outcome": {},
    "journal": {"entry": STORY, "thoughts_on_others": STORY, "what_lingers": STORY, "deep_signal": BACKGROUND},
}
# Rows inside those fields.
NOTICE_FIELDS = {"number": IGNORED, "text": STORY, "happening_id": STORY,
                 "happening": IGNORED,   # the Diviner's name: only in `happening_names`
                 "source_text": IGNORED, "caught": IGNORED, "place": IGNORED}
READING_FIELDS = {"notice": IGNORED, "number": IGNORED, "how_i_read_it": STORY, "why": STORY}
THOUGHT_FIELDS = {"who": IGNORED, "impression": STORY}
# A companion's part of an exchange, from episode.json. `how_it_landed` words the result of a roll.
BEAT_FIELDS = {"what_they_did": STORY, "beat": IGNORED, "speaker": IGNORED, "listener": IGNORED,
               "also_present": IGNORED, "comm": IGNORED, "how_it_landed": IGNORED, "triggers_holding": IGNORED,
               "holding_ignored": IGNORED, "listener_reply": IGNORED}

NEVER_OPENS_A_SLOT = frozenset(("witnessed",))


# ============================================================================
# Loading
# ============================================================================

def _read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _residents(ledger: dict) -> dict[str, dict]:
    return (ledger.get("continuity") or {}).get("residents") or {}


def attendance(ledger: dict) -> dict[str, list[int]]:
    """The nights each resident lived, for the scheduler."""
    return {rid: sorted(e["episode"] for e in r.get("episodes") or []) for rid, r in _residents(ledger).items()}


def _find_run(runs: Path | None, episode: int, resident: str, transcript: list | None) -> Path | None:
    """The run folder this saved night came from: the one holding the very same turns. Dry runs and
    abandoned attempts at the same night do not."""
    if runs is None or transcript is None:
        return None
    for path in sorted(Path(runs).glob(f"episode-{episode:03d}-*/episode/episode.json")):
        data = _read_json(path)
        saved = (data.get("residents") or {}).get(resident) or {}
        if data.get("episode") == episode and saved.get("resident_episode_transcript") == transcript:
            return path.parent
    return None


def load_nights(story_dir: Path, resident: str, runs: Path | None = None, through: int | None = None) -> list[dict[str, Any]]:
    """One resident's saved nights, oldest first. `record` (episode.json) and `rolls` are None when missing."""
    known = _residents(vchron.load_ledger(story_dir))
    if resident not in known:
        raise ValueError(f"{resident!r} has no saved nights here; the ledger has: {', '.join(sorted(known)) or 'nobody'}")
    nights = []
    for entry in sorted(known[resident].get("episodes") or [], key=lambda e: e["episode"]):
        if through is not None and entry["episode"] > through:
            continue
        details = entry.get("details") or {}
        transcript = details.get("resident_episode_transcript")
        run = _find_run(runs, entry["episode"], resident, transcript)
        dice = run / "dice-rolls.json" if run else None
        nights.append({"episode": entry["episode"], "resident": resident, "transcript": transcript,
                       "journal": details.get("journal"), "views": details.get("resident_happening_views") or [],
                       "record": _read_json(run / "episode.json") if run else None,
                       "rolls": _read_json(dice).get("rolls") if dice and dice.exists() else None})
    # Older or missing records may lack the name; it is the same resident every night.
    name = next((n["record"]["residents"][resident].get("name") for n in reversed(nights) if n["record"]), None)
    return [{**n, "name": name} for n in nights]


# ============================================================================
# Whether each round's attempt landed (§9.4)
# ============================================================================

# Every outcome tools/venus_dice.py can give these rolls. A contest's names the winner: see _landed.
LANDED = {
    "attempting": {"critical success": True, "works, with something extra": True, "works": True,
                   "partway, or at a price": False, "goes differently": False, "critical failure": False},
    "holding": {"held": True, "reaction": False},
}


def _landed(roll: dict, *, strict: bool) -> bool:
    kind, outcome = roll["kind"], roll.get("outcome")
    values = LANDED.get(kind)
    if kind == "contest":
        values = {f"{roll['who']} wins": True, "partway": False, f"{roll['inputs']['against']} wins": False}
    if values is None or outcome not in values:
        if strict:
            raise ValueError(f"No reading for the outcome {outcome!r} of a {kind!r} roll; add it to LANDED")
        return False
    return values[outcome]


def _expected_rolls(round_: dict, resident: str) -> list[dict]:
    """What this round had this resident roll, as (kind, fields to match in the dice log)."""
    judged = round_.get("judgments") or {}
    wanted = [{"kind": "attempting", "stat": a["stat"], "difficulty": a["difficulty"], "what": a.get("what", "")}
              for a in judged.get("action_judgments") or []
              if a["resident"] == resident and a.get("needs_roll") and a.get("stat") and a.get("difficulty")]
    wanted += [{"kind": "holding", "what": h.get("what", "")}
               for h in judged.get("holding_checks") or [] if h["resident"] == resident]
    for c in judged.get("contests") or []:
        if resident in (c["a"], c["b"]):
            # Two who were not together never rolled it.
            wanted.append({"kind": "contest", "what": c.get("what", ""), "against": c["b"] if resident == c["a"] else c["a"],
                           "optional": True})
    wanted += [{"kind": "holding", "what": f"startled by {b['speaker']}"}
               for ex in round_.get("exchanges") or [] for b in ex["beats"]
               if b["listener"] == resident and b.get("triggers_holding") and not b.get("holding_ignored")]
    return wanted


def landed_as_written(record: dict | None, rolls: list[dict] | None, resident: str, *, strict: bool = False) -> dict[int, bool | None]:
    """For each round, whether what this resident set out to do happened as they wrote it. True when nothing
    was rolled; None when a roll was called for and its result was not saved. An outcome this module does not
    know raises with `strict` (tests) and otherwise counts as not landed. The rolls that only decide how
    clearly a gesture reads to someone else are left out: the gesture itself was still made as written."""
    left = [r for r in rolls or [] if r.get("who") == resident]
    flags: dict[int, bool | None] = {}
    for round_ in (record or {}).get("rounds") or []:
        results: list[bool | None] = []
        for want in _expected_rolls(round_, resident):
            found = next((r for r in left if r["kind"] == want["kind"] and all(
                want[key] == (r.get("stat") if key == "stat" else (r.get("inputs") or {}).get(key))
                for key in ("stat", "difficulty", "what", "against") if key in want)), None)
            if found is not None:
                left.remove(found)
                results.append(_landed(found, strict=strict))
            elif rolls is None or not want.get("optional"):
                results.append(None)
        flags[round_["round"]] = False if False in results else None if None in results else True
    return flags


# ============================================================================
# Timeline
# ============================================================================

def mentions_storyteller(text: str, name: str) -> bool | str:
    """Whether a Narrator line names the resident telling the story, or speaks to them as "you".

    THIS IS A PATTERN (a regex), the one the Human agreed to for the Storyteller. It only marks a line for a
    later mending step; it never drops or refuses one. It misses a line that says only "them", or names the
    resident some other way ("the old hunter"), and it also marks "you" inside words spoken to someone else.
    If it fails, the line is "unknown".
    """
    try:
        return re.search(rf"\b(?:{re.escape(name)}|you|your|yours|yourself|yourselves)\b", text, re.IGNORECASE) is not None
    except Exception:  # noqa: BLE001 - a marking step must never cost the night
        return "unknown"


def _places(record: dict | None, resident: str) -> list[str | None]:
    """Where the resident was as each round began, in its own words for the place; the last is where it ended.
    The opening's place is saved only under its map name, which the resident may not know, so its own name for
    it is taken from a round that ended there."""
    if record is None:
        return [None]
    info = record["residents"][resident]
    stays = []
    for round_ in record.get("rounds") or []:
        landed = next((o.get("new_place") for o in (round_.get("resolved") or {}).get("outcomes") or []
                       if o.get("resident") == resident), None)
        stays.append((landed, (round_.get("places_perceived") or {}).get(resident)))
    own_name = dict([(info.get("ending_place"), info.get("ending_place_perceived")), *reversed(stays)])
    started = info.get("opening_resolved_place")
    return [own_name.get(started) if started else None, *(label for _, label in stays)]


def _arrival(record: dict, resident: str, place: str | None) -> str | None:
    """What the resident was told of getting where its Opening took it, as venus_narrator.py words it."""
    info = record["residents"][resident]
    taken = next((t for t in record.get("taken_up") or [] if t["resident"] == resident and t["round"] == 0), None)
    if taken:
        return taken["what_comes_of_it"]
    if info.get("wander_arrival"):
        return vctx.block_text_line("round.wander_arrival", direction=info["opening"]["where_i_go"].strip().rstrip("."))
    return f"You settled in at {place}." if place else None


class _Night:
    """One night's timeline while it is being put together."""

    def __init__(self, night: dict[str, Any], strict: bool):
        self.n, self.resident, self.name = night["episode"], night["resident"], night.get("name")
        self.record, self.night = night.get("record"), night
        self.places = _places(self.record, self.resident)
        self.round = 0
        self.waiting: list[tuple[dict, dict]] = []   # this round's beats that reached the resident, not yet placed
        self.out: dict[str, Any] = {
            "episode": self.n, "resident": self.resident, "items": [], "background": [],
            "views": [{k: v[k] for k in ("happening_id", "status", "experience", "what_remains_open") if k in v} for v in night["views"]],
            "landed_as_written": landed_as_written(self.record, night.get("rolls"), self.resident, strict=strict),
            "happening_names": {}, "unknown": [], "unhandled": [],
        }
        self.ids: set[str] = set()

    # ---- keeping things ----
    def place(self, *, after: bool = False) -> str | None:
        """Where the resident is in this round, or where the round left it."""
        at = self.round if after else max(self.round - 1, 0)
        return self.places[at] if at < len(self.places) else None

    def unhandled(self, turn_id: Any, field: str) -> None:
        self.out["unhandled"].append({"episode": self.n, "turn_id": turn_id, "field": field})

    def unknown(self, what: str) -> None:
        self.out["unknown"].append(f"ep{self.n}-{what}")

    def add(self, id_: str, by: str, kind: str, text: Any, *, tense: str = "present", answers: str | None = None,
            happening_id: str | None = None, exchange: str | None = None, after: bool = False, **more: Any) -> None:
        """One item. Its text is kept exactly as saved; an empty one is no item."""
        if text is None or text == "":
            return
        if not isinstance(text, str):
            self.unhandled(id_, f"{kind}: not text")
            return
        if not text.strip():
            return
        base = id_ = f"ep{self.n}-{id_}"
        count = 1
        while id_ in self.ids:
            count += 1
            id_ = f"{base}-{count}"
        self.ids.add(id_)
        item = {"id": id_, "episode": self.n, "round": None if kind == "journal" else self.round or None, "by": by, "kind": kind, "text": text, "tense": tense,
                "answers": f"ep{self.n}-{answers}" if answers else None, "place": self.place(after=after),
                "happening_id": happening_id, "exchange_id": f"ep{self.n}-{exchange}" if exchange else None, **more}
        if by == "narrator":
            item["mentions_storyteller"] = mentions_storyteller(text, self.name)
        self.out["items"].append(item)

    def check(self, turn_id: Any, where: str, data: Any, fields: dict[str, str]) -> dict:
        """The data as a dict, with its background kept and anything not in the table reported."""
        if not isinstance(data, dict):
            self.unhandled(turn_id, f"{where}: not an object")
            return {}
        for key, value in data.items():
            if key not in fields:
                self.unhandled(turn_id, f"{where}.{key}")
            elif fields[key] == BACKGROUND and value is not None:
                self.out["background"].append({"turn_id": turn_id, "field": f"{where}.{key}", "value": copy.deepcopy(value)})
        return data

    def rows(self, turn_id: Any, where: str, value: Any, fields: dict[str, str]) -> list[dict]:
        if value is not None and not isinstance(value, list):
            self.unhandled(turn_id, f"{where}: not a list")
            return []
        return [self.check(turn_id, where, row, fields) for row in value or []]

    # ---- the turns ----
    def opening(self, turn: dict, reply: dict) -> None:
        self.add("open", "self", "opening", reply.get("my_opening"))
        self.round = 1   # the arrival is what the first round opens on
        text = _arrival(self.record, self.resident, self.places[0]) if self.record else None
        if text is None:
            self.unknown("arrival")
        self.add("arrival", "narrator", "arrival", text)
        self.round = 0

    def start_round(self, turn: dict, reply: dict) -> None:
        self.witness()
        self.round += 1
        r, turn_id = f"r{self.round}", turn.get("turn_id")
        rounds = (self.record or {}).get("rounds") or []
        if self.round <= len(rounds):
            self.waiting = [(ex, beat) for ex in rounds[self.round - 1].get("exchanges") or [] for beat in ex["beats"]
                            if beat["listener"] == self.resident or self.resident in (beat.get("also_present") or [])]
        happenings = {}
        for n in self.rows(turn_id, "notice", turn.get("notices"), NOTICE_FIELDS):
            happenings[n.get("number")] = n.get("happening_id")
            if n.get("happening_id") and n.get("happening"):
                self.out["happening_names"][n["happening_id"]] = n["happening"]
            notice = f"{r}-notice-{n.get('number')}"
            if n.get("text") and n["text"] == n.get("source_text"):
                self.unknown(f"{notice}-untranslated")   # first contact handed back the Diviner's own line
            else:
                self.add(notice, "narrator", "notice", n.get("text"), happening_id=n.get("happening_id"))
        for n in self.rows(turn_id, "reading", reply.get("notices"), READING_FIELDS):
            number = n["notice"] if n.get("notice") is not None else n.get("number")
            self.add(f"{r}-read-{number}", "self", "reading", n.get("how_i_read_it"),
                     answers=f"{r}-notice-{number}", happening_id=happenings.get(number))
            self.add(f"{r}-felt-{number}", "self", "feeling", n.get("why"), happening_id=happenings.get(number))
        self.elsewhere(turn_id, r, reply)
        self.add(f"{r}-do", "self", "action", reply.get("what_i_do"))
        self.add(f"{r}-body", "self", "body", reply.get("meanwhile"))

    def elsewhere(self, turn_id: Any, r: str, reply: dict) -> None:
        """What came to a resident alone from beyond its place, and how it took that. Whose sign it was stays out."""
        came = next((c for c in (self.record or {}).get("from_elsewhere") or []
                     if c["resident"] == self.resident and c["round"] == self.round and c["came"]), None)
        if came and came.get("text"):
            self.add(f"{r}-came", "narrator", "from_elsewhere", came["text"])
        elif came:   # a wish to look for a friend: a passing thought of the resident's own, with no line saved
            self.out["background"].append({"turn_id": turn_id, "field": "from_elsewhere.wish", "value": came.get("who")})
        elif reply.get("from_elsewhere"):
            self.unknown(f"{r}-came")
        self.add(f"{r}-elsewhere", "self", "from_elsewhere", reply.get("from_elsewhere"),
                 answers=f"{r}-came" if came and came.get("text") else None)

    def witness(self, until: str | None = None) -> None:
        """Place the beats this resident was only present for, up to the one it answered itself (`until`)."""
        while self.waiting:
            ex, beat = self.waiting.pop(0)
            turn_id = f"exchange-{ex['id']}-beat-{beat['beat']}"
            self.check(turn_id, "beat", beat, BEAT_FIELDS)
            mine = beat["listener"] == self.resident
            if mine and turn_id != until:
                continue   # the transcript has no turn of its own for it
            self.add(f"r{self.round}-{ex['id']}-b{beat['beat']}-{'seen' if mine else 'witnessed'}", "narrator",
                     "gesture" if mine else "witnessed", beat.get("what_they_did"), exchange=ex["id"],
                     who=beat["speaker"], toward=beat["listener"])
            if turn_id == until:
                return

    def exchange(self, turn: dict, reply: dict) -> None:
        turn_id = str(turn.get("turn_id"))
        ex_id, _, beat = turn_id.removeprefix("exchange-").partition("-beat-")   # venus_narrator.py's own id
        base = f"r{self.round}-{ex_id}-b{beat}"
        if any(turn_id == f"exchange-{ex['id']}-beat-{b['beat']}" for ex, b in self.waiting):
            self.witness(until=turn_id)
        else:
            self.unknown(f"{base}-seen")
        self.add(f"{base}-read", "self", "reading", reply.get("how_i_read_it"), answers=f"{base}-seen", exchange=ex_id)
        self.add(f"{base}-do", "self", "action", reply.get("what_i_do"), exchange=ex_id)

    def outcome(self, turn: dict, reply: dict) -> None:
        self.witness()
        self.add(f"r{self.round}-outcome", "narrator", "outcome", turn.get("outcome"), after=True)

    def journal(self, turn: dict, reply: dict) -> None:
        self.witness()
        entry = reply.get("entry")
        for p, part in enumerate(entry.split("\n\n") if isinstance(entry, str) else [entry], 1):
            self.add(f"j-p{p}", "self", "journal", part, tense="past", after=True)
        self.add("j-lingers", "self", "journal", reply.get("what_lingers"), tense="past", after=True)
        for t in self.rows(turn.get("turn_id"), "thought", reply.get("thoughts_on_others"), THOUGHT_FIELDS):
            self.add(f"j-other-{vctx.slug(str(t.get('who')))}", "self", "journal", t.get("impression"), tense="past", after=True)

    def build(self) -> dict[str, Any]:
        turns = self.night["transcript"]
        if turns is None:
            self.unknown("transcript")
            turns = []
        if self.record is None:
            for what in ("companions-seen", "witnessed", "places", "landed-as-written"):
                self.unknown(what)
        elif None in self.out["landed_as_written"].values():
            self.unknown("landed-as-written")
        if self.record is not None and self.places[0] is None:
            self.unknown("opening-place")
        if self.night.get("journal") and not any(t.get("kind") == "journal" for t in turns):
            turns = [*turns, {"turn_id": "journal", "kind": "journal", "response": self.night["journal"]}]
        steps = {"opening": self.opening, "round": self.start_round, "exchange": self.exchange,
                 "outcome": self.outcome, "journal": self.journal}
        for turn in turns:
            kind, turn_id = turn.get("kind"), turn.get("turn_id")
            if kind not in REPLY_FIELDS:
                self.unhandled(turn_id, f"turn kind {kind!r}")
                continue
            self.check(turn_id, "turn", turn, TURN_FIELDS)
            reply = {} if kind == "outcome" else self.check(turn_id, kind, turn.get("response"), REPLY_FIELDS[kind])
            steps[kind](turn, reply)
        self.witness()
        return self.out


def timeline(night: dict[str, Any], *, strict: bool = False) -> dict[str, Any]:
    """Everything one resident lived in one night, in order.

    `items`: each with `id`, `episode`, `round`, `by` (self or narrator), `kind`, `text` (exactly as saved),
    `tense`, `answers` (the Narrator item a reading responds to), `place`, `happening_id`, `exchange_id`, and on
    Narrator items `mentions_storyteller`. Beside them: `background`, `views`, `landed_as_written` by round,
    `happening_names`, `unknown` (what the saved files cannot say, or say only in the Diviner's words) and `unhandled` (what this module does not know).
    """
    return _Night(night, strict).build()


# ============================================================================
# Gaps, slots and splicing (§9.1, §9.9)
# ============================================================================

def _placed(items: list[dict], placed: list[str]) -> list[int]:
    at = {item["id"]: i for i, item in enumerate(items)}
    missing = [p for p in placed if p not in at]
    if missing:
        raise ValueError(f"Not on the timeline: {', '.join(missing)}")
    order = [at[p] for p in placed]
    if not order or order != sorted(set(order)):
        raise ValueError("Placed passages must follow the timeline, each once, and there must be at least one")
    return order


def open_slots(items: list[dict], placed: list[str]) -> list[dict[str, Any]]:
    """Where a scene needs connecting prose, and exactly the Narrator items missing there.

    A slot opens after a passage when a Narrator item between it and the next one is neither placed nor
    answered by a placed reading, or when the night or the place changes. A scene that starts with the
    resident's own opening has no `lead_in`. Before the first passage and after the last one, only the round
    that passage belongs to is looked at: the rest of the night is not this scene's.
    """
    order = _placed(items, placed)
    answered = {items[i]["answers"] for i in order}

    def missing(stretch: Iterable[dict]) -> list[dict]:
        return [x for x in stretch if x["by"] == "narrator" and x["kind"] not in NEVER_OPENS_A_SLOT and x["id"] not in answered]

    def same_round(a: dict, b: dict) -> bool:
        return a["round"] is not None and (a["episode"], a["round"]) == (b["episode"], b["round"])

    first, last = items[order[0]], items[order[-1]]
    slots = []
    if first["kind"] != "opening":
        slots.append({"slot": "lead_in", "items": missing(x for x in items[:order[0]] if same_round(x, first)),
                      "night_changes": False, "place_changes": False})
    for q, (a, b) in enumerate(zip(order, [*order[1:], None]), 1):
        if b is None:
            found, night, place = missing(x for x in items[a + 1:] if same_round(x, last)), False, False
        else:
            here, there = items[a], items[b]
            found, night = missing(items[a + 1:b]), here["episode"] != there["episode"]
            place = None not in (here["place"], there["place"]) and here["place"] != there["place"]
        if found or night or place:
            slots.append({"slot": f"after_Q{q}", "items": found, "night_changes": night, "place_changes": place})
    return slots


def slot_schema(slots: list[dict]) -> dict[str, Any]:
    names = [s["slot"] for s in slots]
    return {"type": "object", "properties": {n: {"type": "string"} for n in names}, "required": names,
            "additionalProperties": False}


def splice(items: list[dict], placed: list[str], slots: list[dict], texts: dict[str, str]) -> list[dict[str, Any]]:
    """The scene in order: placed passages exactly as saved, and the text of each open slot between them.
    A slot left blank adds nothing. A text for a slot that is not open, or a missing one, is an error."""
    order, names = _placed(items, placed), [s["slot"] for s in slots]
    if set(texts) != set(names):
        raise ValueError(f"Slot texts must be exactly: {', '.join(names) or 'none'} (got: {', '.join(texts) or 'none'})")

    def woven(name: str) -> list[dict]:
        text = texts.get(name, "").strip()
        return [{"kind": "weave", "text": text, "passage_id": None, "slot": name}] if text else []

    segments = woven("lead_in")
    for q, i in enumerate(order, 1):
        item = items[i]
        segments.append({"kind": "quote", "text": item["text"], "passage_id": item["id"], "by": item["by"], "tense": item["tense"]})
        segments += woven(f"after_Q{q}")
    return segments


# ============================================================================
# Whose story comes next (§6.3 A)
# ============================================================================

def select_pov(episode: int, attendance: dict[str, list[int]], state: dict, settings: dict) -> dict[str, Any] | None:
    """Who tells the story after this night, over which untold nights, and whether a coda closes it.
    Returns {"pov_resident", "untold", "coda": {"resident", "episode"} or None}, or None for no story."""
    if episode < settings["start_at_episode"]:
        return None
    core, told, order = settings["core_residents"], state["last_pov_episode"], state["core_turn_order"]
    untold = {rid: [e for e in sorted(nights) if told.get(rid, 0) < e <= episode] for rid, nights in attendance.items()}
    here = sorted(rid for rid, nights in attendance.items() if episode in nights and untold[rid])
    prior = {rid: sum(i["pov_resident"] == rid for i in state["installments"]) for rid in here}
    pool = [rid for rid in here if len(untold[rid]) >= settings["min_untold"]] or [rid for rid in here if rid in core]
    if not pool:
        return None

    core_prior = min((prior[rid] for rid in pool if rid in core), default=None)
    rare = [rid for rid in pool if rid not in core
            and len(untold[rid]) / max(1, episode - told.get(rid, 0)) < 0.5
            and (core_prior is None or prior[rid] <= core_prior)]
    if rare:
        chosen = min(rare, key=lambda rid: (prior[rid], untold[rid][0], rid))
    else:
        chosen = min(pool, key=lambda rid: (prior[rid], -len(untold[rid]), rid not in core,
                                            order.index(rid) if rid in order else len(order), rid))
    return {"pov_resident": chosen, "untold": untold[chosen], "coda": _select_coda(episode, chosen, here, untold, state, settings)}


def _select_coda(episode: int, chosen: str, here: list[str], untold: dict, state: dict, settings: dict) -> dict[str, Any] | None:
    if not settings["coda_enabled"]:
        return None
    shown = {(i["coda"]["resident"], i["coda"]["episode"]) for i in state["installments"] if i.get("coda")}
    rid = next((r for r in settings["coda_residents"] if r in here and r != chosen
                and len(untold[r]) < settings["min_untold"] and (r, episode) not in shown), None)
    return {"resident": rid, "episode": episode} if rid else None


# ============================================================================
# Overlap with earlier installments (§9.2)
# ============================================================================

@dataclass(frozen=True, repr=False)
class OtherAccounts:
    """How shared moments were for the residents of earlier installments. For the comparison call and the review
    page only. It is not a dict or a list, prints no words and will not turn into JSON, so it cannot slip into
    a prompt by being passed along with everything else."""
    by_installment: dict[int, list[dict]]

    def __repr__(self) -> str:
        return f"OtherAccounts(installments {sorted(self.by_installment)})"


def shown_on_page(items: list[dict], placed: list[str]) -> dict[str, list[str]]:
    """The happenings and exchanges the placed passages show, by id, for an installment's record."""
    on_page = [items[i] for i in _placed(items, placed)]
    return {f"{key}s": sorted({x[key] for x in on_page if x[key]}) for key in ("happening_id", "exchange_id")}


def overlap(nights: list[dict], installments: list[dict], others: dict[str, list[dict]]) -> tuple[list[dict], OtherAccounts]:
    """Moments of these nights (timelines) that readers already met through someone else.

    An installment's record holds `happenings_shown` (each with a `happening_id`) and `exchanges_shown` (ids).
    Returns the shared ids with this resident's own passage ids, and the others' accounts (from `others`:
    their timelines) apart from them.
    """
    mine = [x for night in nights for x in night["items"]]
    me = {night["resident"] for night in nights}
    shared, accounts = [], {}
    for inst in installments:
        if inst["pov_resident"] in me:
            continue
        ids = {"happening_id": {h["happening_id"] for h in inst.get("happenings_shown") or []},
               "exchange_id": set(inst.get("exchanges_shown") or [])}
        own = [x for x in mine if any(x[key] in ids[key] for key in ids)]
        if not own:
            continue
        both = {key: {x[key] for x in own} & ids[key] for key in ids}
        shared.append({"installment": inst["installment"], "pov_resident": inst["pov_resident"],
                       "happening_ids": sorted(both["happening_id"]), "exchange_ids": sorted(both["exchange_id"]),
                       "own_passage_ids": [x["id"] for x in own if x["by"] == "self"]})
        accounts[inst["installment"]] = [
            copy.deepcopy(x) for night in others.get(inst["pov_resident"], []) if night["episode"] in inst["episodes_covered"]
            for x in night["items"] if any(x[key] in both[key] for key in both)]
    return shared, OtherAccounts(accounts)


# ============================================================================
# State (§9.3): <story>/state/storyteller.json
# ============================================================================

def _state_path(story_dir: Path) -> Path:
    return Path(story_dir) / "state" / STATE_FILE


def _settled(installments: list[dict], next_installment: int, settings: dict) -> dict[str, Any]:
    """The whole state from its installments, so that a redone or withdrawn one leaves nothing behind."""
    told = {rid: 0 for rid in settings["core_residents"]}
    order = list(settings["core_residents"])
    for inst in installments:
        rid, coda = inst["pov_resident"], inst.get("coda")
        told[rid] = max(told.get(rid, 0), inst["episode"])
        if coda and settings["coda_uses_up_night"]:
            told[coda["resident"]] = max(told.get(coda["resident"], 0), coda["episode"])
        if rid in order:
            order.remove(rid)
            order.append(rid)
    return {"next_installment": next_installment, "last_pov_episode": told, "core_turn_order": order, "installments": installments}


def load_state(story_dir: Path, settings: dict) -> dict[str, Any]:
    path = _state_path(story_dir)
    saved = _read_json(path) if path.exists() else {"installments": [], "next_installment": 1}
    return _settled(saved["installments"], saved["next_installment"], settings)


def _new_folder(episodes_dir: Path, name: str) -> Path:
    """A folder nothing is in yet: a finished, withdrawn or half-written version is never written over."""
    folder, version = Path(episodes_dir) / name, 1
    while folder.exists():
        version += 1
        folder = Path(episodes_dir) / f"{name}-v{version}"
    folder.mkdir(parents=True)
    return folder


def _save(story_dir: Path, episodes_dir: Path, before: dict, number: int, installment: dict, files: dict[str, str],
          settings: dict) -> dict[str, Any]:
    folder = _new_folder(episodes_dir, f"{number:04d}-{installment['pov_resident']}-{vctx.slug(installment['title']) or 'untitled'}")
    for name, text in files.items():
        vchron._atomic_write_text(folder / name, text)
    vchron._write_json(folder / STATE_BEFORE, before)
    saved = {**copy.deepcopy(installment), "installment": number, "folder": folder.name}
    state = _settled([*before["installments"], saved], max(before["next_installment"], number + 1), settings)
    vchron._write_json(_state_path(story_dir), state)   # last: until here the story was not told
    return saved


def save_installment(story_dir: Path, episodes_dir: Path, installment: dict, files: dict[str, str], settings: dict) -> dict[str, Any]:
    """Write a finished installment's folder (`files`: name to text), then the state that says it was told.
    `installment` holds at least `episode`, `pov_resident`, `title`, `episodes_covered` and `coda`."""
    before = load_state(story_dir, settings)
    return _save(story_dir, episodes_dir, before, before["next_installment"], installment, files, settings)


def redo_latest(story_dir: Path, episodes_dir: Path, installment: dict, files: dict[str, str], settings: dict) -> dict[str, Any]:
    """Replace the latest installment, keeping its number. The earlier version's folder stays, and is named in the record."""
    state = load_state(story_dir, settings)
    if not state["installments"]:
        raise ValueError("There is no installment to redo")
    *kept, latest = state["installments"]
    if installment["episode"] != latest["episode"]:
        raise ValueError(f"The latest installment was told after night {latest['episode']}, not {installment['episode']}")
    before = _settled(kept, state["next_installment"], settings)
    earlier = [*latest.get("earlier_versions", []), latest["folder"]]
    return _save(story_dir, episodes_dir, before, latest["installment"], {**installment, "earlier_versions": earlier}, files, settings)


def state_before_latest(story_dir: Path, settings: dict) -> dict[str, Any]:
    """The state to choose from again when the latest installment is redone."""
    state = load_state(story_dir, settings)
    return _settled(state["installments"][:-1], state["next_installment"], settings)


def _nights_used(inst: dict) -> set[int]:
    coda = inst.get("coda")
    return {inst["episode"], *inst["episodes_covered"], *(inst.get("lookup_episodes_used") or []), *([coda["episode"]] if coda else [])}


def withdraw(story_dir: Path, episode: int, settings: dict) -> list[dict[str, Any]]:
    """Take every installment that used a rolled-back night out of the state, and return them. Their folders stay,
    and their numbers are not given out again."""
    state = load_state(story_dir, settings)
    gone = [i for i in state["installments"] if episode in _nights_used(i)]
    if gone:
        kept = [i for i in state["installments"] if i not in gone]
        vchron._write_json(_state_path(story_dir), _settled(kept, state["next_installment"], settings))
    return gone


# ============================================================================
# Command line
# ============================================================================

def inspection_text(nights: list[dict]) -> str:
    lines = []
    for night in nights:
        lines += [f"=== Night {night['episode']}, {night['resident']} ===", ""]
        for x in night["items"]:
            marks = [x["by"], x["kind"], x["tense"], *(f"{key}: {x[key]}" for key in ("answers", "place", "happening_id") if x[key]),
                     *([f"mentions the storyteller: {x['mentions_storyteller']}"] if x.get("mentions_storyteller") else [])]
            lines += [f"{x['id']}  ({'; '.join(marks)})", f"    {x['text']}"]
        lines += ["", "Landed as written: " + (", ".join(f"round {r}: {v}" for r, v in night["landed_as_written"].items()) or "unknown"),
                  "Unknown: " + (", ".join(night["unknown"]) or "nothing"),
                  "Unhandled: " + (", ".join(f"{u['turn_id']} {u['field']}" for u in night["unhandled"]) or "nothing"), ""]
    return "\n".join(lines)


def cmd_inspect(args) -> int:
    nights = [timeline(n) for n in load_nights(args.story, args.resident, args.runs, args.through)]
    text = inspection_text(nights)
    print(text)
    if args.out:
        name = f"timeline-{args.resident}-through-{args.through}"
        vchron._atomic_write_text(args.out / f"{name}.txt", text)
        vchron._write_json(args.out / f"{name}.json", nights)
        print(f"Saved: {args.out / name}.txt and .json")
    return 0


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("inspect", help="one resident's nights as the Storyteller reads them; no model")
    p.add_argument("--story", type=Path, required=True, help="a story folder, with state/ledger.json in it")
    p.add_argument("--runs", type=Path, help="the folder of saved runs, episode-NNN-*/episode/episode.json")
    p.add_argument("--resident", required=True)
    p.add_argument("--through", type=int, required=True, help="the last night to read")
    p.add_argument("--out", type=Path, help="also save the timeline in this folder")
    return cmd_inspect(parser.parse_args(argv))


if __name__ == "__main__":
    sys.exit(main())

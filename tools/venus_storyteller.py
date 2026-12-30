"""The Storyteller (docs/storyteller-design-plan.md, §9 first): an installment told through one resident.

It reads one resident's saved nights, puts everything that resident lived in order, decides where new
connecting prose is needed, places the resident's own words unchanged, and chooses whose story comes next.
Models choose, arrange and write only the connecting lines ("The calls" below; wording in prompts/roles/
storyteller-*.md and prompts/block-text.toml [storyteller]). Nothing is found by searching the text of a
prompt or a reply.

What a night gives, and from where:
  - `state/ledger.json`   the resident's turns, notices, outcomes, journal and continuing views;
  - `episode.json`        what companions visibly did, where the resident was, and which attempts landed.
    When it is missing, whatever only it holds is listed in the night's `unknown`, never guessed.

The Diviner's own wording (`source_text`) and its name for a happening never enter an item. The names are
kept apart in `happening_names`, for the review record. Dice never enter an item either: the only trace of a
roll is `landed_as_written`, one flag for each round.

    python tools/venus_storyteller.py inspect --story <folder> --runs <folder> --resident cat --through 3 [--out <folder>]
    python tools/venus_storyteller.py tell --story <folder> --runs <folder> --out <folder> [--through 3] [--resident cat] [--no-polish] [--prompts <folder>] [--dry-run]
    python tools/venus_storyteller.py probe --from <folder of one telling> --call weave:2 --samples 3 --out <folder> [--prompt <file>] [--prompts <folder>] [--labels <file>]
"""
from __future__ import annotations

import argparse
import copy
import difflib
import json
import random
import re
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterable

sys.path.insert(0, str(Path(__file__).resolve().parent))
import venus_cast as vcast  # noqa: E402
import config  # noqa: E402
import venus_call_times as call_times  # noqa: E402
import venus_chronicler as vchron  # noqa: E402
import venus_context as vctx  # noqa: E402
import venus_currents as vcurrents  # noqa: E402
import venus_dice as vdice  # noqa: E402
import venus_growth_contract as vgrowth  # noqa: E402
import venus_memory as vmemory  # noqa: E402
import venus_voice as vvoice  # noqa: E402
import venus_words as vwords  # noqa: E402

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

FELT_PARTS = {"how_it_feels_in_me": "", "how_my_body_shows_it": "-body", "what_it_makes_me_want": "-want"}
TURN_FIELDS = {"turn_id": IGNORED, "kind": IGNORED, "response": STORY, "notices": STORY, "outcome": STORY,
               "system_input": IGNORED, "input": IGNORED, "card": IGNORED, "memories_presented": IGNORED, "felt": STORY,
               "page": IGNORED, "held_back": IGNORED}   # a tug from its own arm: its story is in the creature's own words about it
REPLY_FIELDS: dict[str, dict[str, str]] = {
    "opening": {"my_opening": STORY, "own_boxes": STORY, "gathering": STORY, "where_i_go": BACKGROUND, "parting_gesture": BACKGROUND},
    "round": {"page": IGNORED, "notices": STORY, "from_elsewhere": STORY, "do_i_follow": BACKGROUND, "journey_choice": BACKGROUND,
              "what_i_do": STORY, "move_to": BACKGROUND, "meanwhile": STORY,
              "what_crosses_my_mind": STORY, "what_i_wonder": STORY, "why": STORY, "own_boxes": STORY, "gathering": STORY,
              "wondered_on_page": IGNORED},
    "exchange": {"page": IGNORED, "wondered_on_page": IGNORED, "how_i_read_it": STORY, "what_i_wonder": STORY, "why": STORY, "own_boxes": STORY, "gathering": STORY, "what_i_do": STORY, "pulling_away": BACKGROUND},
    "outcome": {},
    "journal": {"entry": STORY, "thoughts_on_others": STORY, "what_lingers": STORY, "deep_signal": STORY},
}
# Rows inside those fields.
NOTICE_FIELDS = {"number": IGNORED, "text": STORY, "happening_id": STORY,
                 "happening": IGNORED,   # the Diviner's name: only in `happening_names`
                 "source_text": IGNORED, "caught": IGNORED, "place": IGNORED, "how_it_unfolds": IGNORED, "all_at_once": IGNORED}
READING_FIELDS = {"notice": IGNORED, "number": IGNORED, "how_i_read_it": STORY, "what_i_wonder": STORY, "why": STORY}
THOUGHT_FIELDS = {"who": IGNORED, "impression": STORY}
# A companion's part of an exchange, from episode.json. `how_it_landed` words the result of a roll.
BEAT_FIELDS = {"what_they_did": STORY, "beat": IGNORED, "speaker": IGNORED, "listener": IGNORED,
               "also_present": IGNORED, "comm": IGNORED, "how_it_landed": IGNORED, "triggers_holding": IGNORED,
               "holding_ignored": IGNORED, "listener_reply": IGNORED,
               "misread": STORY, "mystery": STORY, "what_happened": IGNORED,
               "already_over": IGNORED, "what_came_of_it": IGNORED, "told_first": STORY}   # what somebody was not given: a fact for whoever writes the joins

# Background a slot may show beside its own items, but which opens none and is never placed.
NEVER_OPENS_A_SLOT = frozenset(("witnessed", "room"))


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
        if runs is not None and run is None:
            print(f"  WARNING: no saved run in {runs} matches {resident}'s evening {entry['episode']}, so its places, company "
                  "and what others did are unknown to this story. Runs are looked for as episode-NNN-<name>/episode/episode.json.", file=sys.stderr)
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


def _joined(reply: dict) -> set[str]:
    """What a creature's own boxes came to where they stood in for a shared one (venus_voice.settle joins them)."""
    by_key: dict[str, list[str]] = {}
    for box in reply.get("own_boxes") or []:
        by_key.setdefault(box["key"], []).append(box["text"])
    return {"\n".join(texts) for texts in by_key.values()}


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
            "round_views": {}, "met_as": {}, "meant": {},   # what lay under each turn, by turn: for whoever joins and mends, never for the page
            "landed_as_written": landed_as_written(self.record, night.get("rolls"), self.resident, strict=strict),
            "happening_names": {}, "unknown": [], "unhandled": [], "sky": vdice.episode_sky(self.record or {}),
            "mood": (self.record or {"residents": {}})["residents"].get(self.resident, {}).get("starting_mood"),
            "perspective_mode": (self.record or {}).get("perspective_mode"),
            "names": {rid: r.get("name") or rid for rid, r in ((self.record or {}).get("residents") or {}).items()},
        }
        self.ids: set[str] = set()
        self.turn: str | None = None   # the turn whose passages are being added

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
                "answers": [f"ep{self.n}-{a}" for a in answers] if isinstance(answers, list) else f"ep{self.n}-{answers}" if answers else None, "place": self.place(after=after),
                "happening_id": happening_id, "exchange_id": f"ep{self.n}-{exchange}" if exchange else None, **more}
        item["nearby"] = self.nearby(more)
        if by == "self" and self.turn:
            item["turn"] = f"ep{self.n}-{self.turn}"
        if by == "narrator":
            item["mentions_storyteller"] = mentions_storyteller(text, self.name)
        self.out["items"].append(item)

    def nearby(self, more: dict) -> list[str] | None:
        """Who else was in the same place as this round began, and anyone the line itself is about."""
        if self.record is None:
            return None
        rounds, at = self.record.get("rounds") or [], max(self.round - 1, 0)

        def stood(rid: str) -> str | None:
            place = self.record["residents"][rid].get("opening_resolved_place")
            for rd in rounds[:at]:
                place = next((o.get("new_place") for o in (rd.get("resolved") or {}).get("outcomes") or []
                              if o.get("resident") == rid and o.get("new_place")), place)
            return place

        here = stood(self.resident)
        if not here:
            return None
        company = {rid for rid in self.record["residents"] if here and stood(rid) == here}
        return sorted((company | {more.get("who"), more.get("toward")}) - {self.resident, None})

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
        for d in (self.record or {"residents": {}})["residents"].get(self.resident, {}).get("departures_seen") or []:
            if d.get("shown") and d.get("gesture"):   # a housemate leaving, before this resident chose its own way
                self.add(f"parting-{d['leaver']}", "narrator", "parting", d["gesture"], who=d["leaver"])
        self.turn = "open"
        self.under(turn, reply, mood=self.out["mood"])
        self.own("open", reply, "before_notices", "before_action")
        self.add("open", "self", "opening", self.shared(reply, "my_opening"))
        self.round = 1   # the arrival is what the first round opens on
        text = _arrival(self.record, self.resident, self.places[0]) if self.record else None
        if text is None:
            self.unknown("arrival")
        self.add("arrival", "narrator", "arrival", text)
        self.own("open", reply, "after_action")   # what it meets there, once it is there
        self.round = 0

    def start_round(self, turn: dict, reply: dict) -> None:
        self.witness()
        self.round += 1
        r, turn_id = f"r{self.round}", turn.get("turn_id")
        rounds = (self.record or {}).get("rounds") or []
        if self.round <= len(rounds):
            self.waiting = [(ex, beat) for ex in rounds[self.round - 1].get("exchanges") or [] for beat in ex["beats"]
                            if beat["listener"] == self.resident or self.resident in (beat.get("also_present") or [])]
        self.turn, happenings, reached = r, {}, []
        # Written first since 2026-12-24, and last before then: each stays where it was written.
        body_first = "meanwhile" in reply and "what_i_do" in reply and list(reply).index("meanwhile") < list(reply).index("what_i_do")
        own_reply = self.before_page(reply) if turn.get("page") else reply
        self.own(r, own_reply, "first")   # a vision, before anything else the round holds
        self.own(r, own_reply, "before_notices", jolt=True)   # it came before the body it leaves behind
        if body_first:
            self.add(f"{r}-body", "self", "body", self.shared(reply, "meanwhile"))
        self.own(r, own_reply, "before_notices")
        for n in self.rows(turn_id, "notice", turn.get("notices"), NOTICE_FIELDS):
            happenings[n.get("number")] = n.get("happening_id")
            if n.get("happening_id") and n.get("happening"):
                self.out["happening_names"][n["happening_id"]] = n["happening"]
            notice = f"{r}-notice-{n.get('number')}"
            if n.get("text") and n["text"] == n.get("source_text"):
                self.unknown(f"{notice}-untranslated")   # first contact handed back the Diviner's own line
            else:
                self.add(notice, "narrator", "notice", n.get("text"), happening_id=n.get("happening_id"))
                reached.append(n.get("text"))
        if turn.get("page"):
            self.elsewhere(turn_id, r, {})   # what came to it from beyond its place: the page holds how it took that
            self.own(r, own_reply, "before_action", "after_action")
            met_it = {f"ep{self.n}-{r}-came"} & {x["id"] for x in self.out["items"]}
            self.page(r, turn, reply, [*(f"{r}-notice-{n.get('number')}" for n in turn.get("notices") or [] if n.get("number") is not None),
                                       *([f"{r}-came"] if met_it else [])], went_another_way=False)
            card = turn.get("card") or {}
            astray = (card.get("thing_astray") or {}).get("mechanic") not in (None, "busy_so_it_is_missed")
            self.under(turn, reply, reached=reached, own_way="behind_own_way" if astray or (card.get("passing") or {}).get("normal_for_me") else None)
            return
        for n in self.rows(turn_id, "reading", reply.get("notices"), READING_FIELDS):
            number = n["notice"] if n.get("notice") is not None else n.get("number")
            self.add(f"{r}-read-{number}", "self", "reading", n.get("how_i_read_it"),
                     answers=f"{r}-notice-{number}", happening_id=happenings.get(number))
            self.add(f"{r}-wonder-{number}", "self", "wondering", n.get("what_i_wonder"), happening_id=happenings.get(number))
            self.add(f"{r}-felt-{number}", "self", "feeling", n.get("why"), happening_id=happenings.get(number))
        self.add(f"{r}-mind", "self", "thought", self.shared(reply, "what_crosses_my_mind"))
        self.elsewhere(turn_id, r, reply)
        self.add(f"{r}-wonder", "self", "wondering", self.shared(reply, "what_i_wonder"))
        self.own(r, reply, "before_action")
        self.feeling(r, turn, reply)
        self.add(f"{r}-do", "self", "action", self.shared(reply, "what_i_do"),
                 went_another_way=self.out["landed_as_written"].get(self.round) is False and not self.met_after())
        self.own(r, reply, "after_action")
        if not body_first:
            self.add(f"{r}-body", "self", "body", self.shared(reply, "meanwhile"))
        card = turn.get("card") or {}
        astray = (card.get("thing_astray") or {}).get("mechanic") not in (None, "busy_so_it_is_missed")   # one it never met is under none of its words
        self.under(turn, reply, reached=reached, own_way="behind_own_way" if astray or (card.get("passing") or {}).get("normal_for_me") else None)

    @staticmethod
    def before_page(reply: dict) -> dict:
        """What was asked of a creature or its parts by itself, before it wrote its page. What Venus showed it is on the page, and
        so is what its body did before it knew."""
        on_page = {vvoice.VISION, *([JOLT] if reply.get("what_i_do") else [])}
        return {"own_boxes": [box for box in reply.get("own_boxes") or [] if box.get("key") not in on_page]}

    def page(self, base: str, turn: dict, reply: dict, answers: list[str], **more: Any) -> None:
        """A whole turn as one passage. The small answers given after it only say over again what it holds."""
        card = turn.get("card") or {}
        gathering = reply.get("gathering") or (card.get("body") or {}).get("gathering")
        self.add(f"{base}-do", "self", "action", reply.get("what_i_do"), answers=answers, **more,
                 **({"vision_of": card["vision"].get("from")} if card.get("vision") else {}), **({"gathering": gathering} if gathering else {}),
                 **({"must_keep": True} if card.get("vision") or gathering else {}))

    def under(self, turn: dict, reply: dict, *, mood: str | None = None, reached: Iterable[str | None] = (), own_way: str | None = None, other: str = "") -> None:
        """What lay under this turn's words: what had just reached the creature, what it felt, the habit on its card, whether it
        took something its own way, and any notes on how the moment was to be told (the card's `director_notes`)."""
        key, card = f"ep{self.n}-{self.turn}", turn.get("card") or {}
        felt = [x for x in self.out["items"] if x.get("turn") == key and x["kind"] == "feeling"]
        felt = [x for x in felt if not x.get("own_box")] or felt   # its own box stands in only where it was not asked what it felt
        # A habit asked in a box of its own and left empty had no place in this turn. One said on the card had no answer to give.
        asked = card.get("habit_box") and card["habit_box"] in str(turn.get("input") or "")
        used = any(box["key"] == vvoice.HABIT for box in reply.get("own_boxes") or [])
        said = lambda rows: [" ".join(x.split()) for x in rows if isinstance(x, str) and x.strip()]
        under = {"mood": said([mood]), "reached": said(reached), "felt": said((turn.get("felt") or {}).values()) if turn.get("page") else said(x["text"] for x in felt),
                 "habit": said([card.get("habit")]) if used or not asked else [], "own_way": own_way, "other": other, "notes": said(notes.get("writing_guidance") or [] if isinstance(notes := card.get("director_notes") or [], dict) else notes)}
        if any(under[k] for k in ("mood", "reached", "felt", "habit", "own_way", "notes")):
            self.out["meant"][key] = under

    def own(self, base: str, reply: dict, *places: str, jolt: bool = False) -> None:
        """A creature's answers to its own questions. Of a body that comes together only sometimes, the gathering must stay.
        `jolt`: only what its body did by itself before it knew. A round takes that first, on its own."""
        for n, box in enumerate(reply.get("own_boxes") or [], 1):
            if box["place"] not in places or base.startswith("r") and "-" not in base and (box["key"] == JOLT) != jolt:
                continue
            if not box["on_page"]:
                self.out["background"].append({"turn_id": base, "field": f"own_boxes.{box['key']}", "value": box["text"]})
                continue
            whole = bool(reply.get("gathering")) and not box.get("part")
            text = _with_its_part(box["part"], box["text"]) if box["kind"] == "thread" and box.get("part") else box["text"]
            self.add(f"{base}-own-{n}", "self", box["kind"], text, own_box=box["key"], **({"sets_out": True} if base == "open" and box["place"] != "after_action" else {}), **({"part": box["part"]} if box.get("part") else {}),
                     **({"gathering": reply["gathering"], "must_keep": True} if whole else {}),
                     **({"vision_of": box["vision_of"], "must_keep": True} if box.get("vision_of") else {}))

    def feeling(self, base: str, turn: dict, reply: dict, **more: Any) -> None:
        """What it felt, how its body showed it, and what it wanted: three passages, so one may go without the others.
        Older nights saved them as one."""
        parts = {k: v for k, v in (turn.get("felt") or {}).items() if v.strip()}
        if not parts or " ".join(parts.values()) != reply.get("why"):   # held back or changed since it was sent
            self.add(f"{base}-felt", "self", "feeling", reply.get("why"), **more)
            return
        for key, text in parts.items():
            self.add(f"{base}-felt{FELT_PARTS[key]}", "self", "feeling", text, **more, **({"wants": True} if FELT_PARTS[key] == "-want" else {}))

    @staticmethod
    def shared(reply: dict, name: str) -> Any:
        """A shared box, unless the creature's own boxes stood in for it: those are on the timeline themselves."""
        return None if reply.get(name) in _joined(reply) else reply.get(name)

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

    def met_after(self) -> bool:
        """Whether a meeting followed this round's own turn. An attempt that a meeting cut across stands in its own place:
        told with the outcome, it would come after whatever interrupted it."""
        rounds = (self.record or {}).get("rounds") or []
        return 0 < self.round <= len(rounds) and any(self.resident in (x.get("participants") or []) for x in rounds[self.round - 1].get("exchanges") or [])

    def exchange(self, turn: dict, reply: dict) -> None:
        turn_id = str(turn.get("turn_id"))
        ex_id, _, beat = turn_id.removeprefix("exchange-").partition("-beat-")   # venus_narrator.py's own id
        base = f"r{self.round}-{ex_id}-b{beat}"
        rounds = (self.record or {}).get("rounds") or []
        ex = next((x for x in (rounds[self.round - 1].get("exchanges") or [] if 0 < self.round <= len(rounds) else []) if str(x["id"]) == ex_id), {})
        this = next((b for b in ex.get("beats") or [] if str(b.get("beat")) == beat and b.get("listener") == self.resident), {})
        # Before the other one answers, it is told what came of its own try.
        self.add(f"{base}-came-of-it", "narrator", "outcome", this.get("told_first"), exchange=ex_id)
        if any(turn_id == f"exchange-{ex['id']}-beat-{b['beat']}" for ex, b in self.waiting):
            self.witness(until=turn_id)
        else:
            self.unknown(f"{base}-seen")
        hidden = any((b.get("misread") or {}).get("mechanic") == "effect_without_a_cause" and b.get("listener") == self.resident for b in ex.get("beats") or [])
        self.turn = f"{base}"
        met = [] if hidden else [x for x in ex.get("participants") or [] if x != self.resident]   # nobody it never knew was there
        if turn.get("page"):
            self.own(base, self.before_page(reply), "first", "before_notices", "before_action", "after_action")
            self.page(base, turn, reply, [*([f"{base}-came-of-it"] if this.get("told_first") else []), f"{base}-seen"], exchange=ex_id, met=met)
            astray, speaker = (this.get("misread") or {}).get("mechanic"), this.get("speaker")
            self.under(turn, reply, reached=[this.get("what_they_did")], other=self.out["names"].get(speaker, speaker or ""),
                       own_way="behind_own_way" if hidden else "behind_own_way_other" if astray and this["misread"].get("listener") == self.resident else None)
            return
        self.own(base, reply, "first")
        self.add(f"{base}-read", "self", "reading", reply.get("how_i_read_it"), answers=f"{base}-seen", exchange=ex_id, met=met)
        self.add(f"{base}-wonder", "self", "wondering", self.shared(reply, "what_i_wonder"), exchange=ex_id, met=met)
        self.feeling(base, turn, reply, exchange=ex_id, met=met)
        self.own(base, reply, "before_notices", "before_action")
        self.add(f"{base}-do", "self", "action", self.shared(reply, "what_i_do"), exchange=ex_id, met=met)
        self.own(base, reply, "after_action")
        astray, speaker = (this.get("misread") or {}).get("mechanic"), this.get("speaker")
        self.under(turn, reply, reached=[this.get("what_they_did")], other=self.out["names"].get(speaker, speaker or ""),
                   own_way="behind_own_way" if hidden else "behind_own_way_other" if astray and this["misread"].get("listener") == self.resident else None)

    def outcome(self, turn: dict, reply: dict) -> None:
        self.witness()
        rounds = (self.record or {}).get("rounds") or []
        resolved = (rounds[self.round - 1].get("resolved") or {}) if 0 < self.round <= len(rounds) else {}
        mine = next((o for o in resolved.get("outcomes") or [] if o.get("resident") == self.resident), {})
        self.add(f"r{self.round}-startle", "narrator", "startle", (mine.get("holding_reaction") or {}).get("reaction"))
        # With nothing rolled, the outcome only says again what this resident just did.
        plain = bool(resolved) and not mine.get("holding_reaction") and not _expected_rolls(rounds[self.round - 1], self.resident)
        self.add(f"r{self.round}-outcome", "narrator", "outcome", turn.get("outcome"), after=True, **({"nothing_rolled": True} if plain else {}))
        for event in resolved.get("room_events") or []:
            if mine.get("new_place") and event.get("place") == mine["new_place"]:
                self.add(f"r{self.round}-room", "narrator", "room", event.get("event"), after=True)

    def journal(self, turn: dict, reply: dict) -> None:
        self.witness()
        entry = reply.get("entry")
        for p, part in enumerate(entry.split("\n\n") if isinstance(entry, str) else [entry], 1):
            self.add(f"j-p{p}", "self", "journal", part, tense="past", after=True, journal_part="entry")
        self.add("j-lingers", "self", "journal", reply.get("what_lingers"), tense="past", after=True, journal_part="lingers")
        for t in self.rows(turn.get("turn_id"), "thought", reply.get("thoughts_on_others"), THOUGHT_FIELDS):
            who = t["who"].strip() if isinstance(t.get("who"), str) else ""
            self.add(f"j-other-{vctx.slug(who) or 'unnamed'}", "self", "journal", t.get("impression"), tense="past", after=True, about=who or None, journal_part="impression")
        self.add("j-signal", "self", "journal", reply.get("deep_signal"), tense="past", after=True, journal_part="signal", must_keep=True)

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
            self.turn = None
        self.witness()
        # Attach the saved physical record to the passages from that round. These are
        # context for choosing and joining, never passages to place verbatim.
        if self.record:
            previous = {rid: r.get("opening_resolved_place") for rid, r in self.record["residents"].items()}
            stood: dict[str, tuple] = {}
            round_turns = [t for t in turns if t.get("kind") == "round"]
            for number, rd in enumerate(self.record.get("rounds") or [], 1):
                if view := next((v for v in rd.get("resident_happening_views") or [] if v.get("resident") == self.resident and v.get("experience") and v.get("what_remains_open")), None):
                    self.out["met_as"][number] = {"experience": view["experience"].strip(), "question": view["what_remains_open"].strip()}
                self.out["round_views"][number] = [v["what_remains_open"] for v in rd.get("resident_happening_views") or []
                                                   if v.get("resident") == self.resident and v.get("what_remains_open")]
                outcomes = (rd.get("resolved") or {}).get("outcomes") or []
                ending = {o.get("resident"): o.get("new_place") for o in outcomes}
                here = previous.get(self.resident)
                there = ending.get(self.resident) or here
                facts = []
                for o in outcomes:
                    rid = o.get("resident")
                    if rid != self.resident and not (here and previous.get(rid) == here or there and ending.get(rid) == there):
                        continue
                    who = self.out["names"].get(rid, rid)
                    if o.get("visible_activity"):
                        facts.append({"label": "scene_slot_activity", "who": who, "text": o["visible_activity"]})
                    old, new = previous.get(rid), ending.get(rid)
                    if rid == self.resident:
                        response = (round_turns[number - 1].get("response") or {}) if number <= len(round_turns) else {}
                        response = response if isinstance(response, dict) else {}
                        intent = response.get("move_to")
                    else:
                        intent = None
                    if old and new and old != new or intent:
                        facts.append({"label": "scene_slot_movement", "who": who, "from_place": old or "—", "to_place": new or "—",
                                      "intent": intent or "—", "text": "", "moved": bool(old and new and old != new)})
                known = {str(name).strip().lower(): rid for rid, name in self.out["names"].items()}
                known.update({k.removeprefix("the "): rid for k, rid in list(known.items())})
                who_is = lambda said: known.get(str(said or "").strip().lower(), said)   # the Narrator writes "the Cat" as often as "cat"
                moves = [{**mv, "who_or_what": who_is(mv["who_or_what"]), "now_beside": self.out["names"].get(who_is(mv.get("now_beside")), mv.get("now_beside"))}
                         for mv in (rd.get("resolved") or {}).get("movements") or []]
                stands = dict(stood)   # the spot each one is known to be in as the round opens
                for mv in moves:
                    at = stood.get(mv["who_or_what"])
                    if at and at[0] == mv.get("place"):
                        mv["from_where"] = at[1]
                    stands.setdefault(mv["who_or_what"], (mv.get("place"), mv["from_where"]))
                    stood[mv["who_or_what"]] = (mv.get("place"), mv["to_where"])
                stood = {who: at for who, at in stood.items() if who not in ending or ending[who] in (None, at[0])}
                given_names = {str(u.get("name") or "").casefold() for u in (rd.get("resolved") or {}).get("happening_updates") or []} | {
                    str(n).casefold() for n in self.out["happening_names"].values()}
                for mv in moves:   # within a place this teller was in
                    if str(mv["who_or_what"]).casefold() in given_names:
                        continue   # the Diviner's name for it, which nobody by the lake has heard
                    if mv.get("place") in {here, there} - {None}:
                        beside = (mv.get("now_beside") or "").strip()
                        facts.append({"label": "scene_slot_moved_beside" if beside else "scene_slot_moved", "who": self.out["names"].get(mv["who_or_what"], mv["who_or_what"]), "text": mv["how"].rstrip(" ."),
                                      "how": mv["how"].rstrip(" ."), "from_where": mv["from_where"], "to_where": mv["to_where"], "beside": beside,
                                      "mine": mv["who_or_what"] == self.resident,
                                      "told_by": [x["id"] for x in self.out["items"] if x["round"] == number and x["by"] == "self" and (
                                          x["kind"] == "action" if mv["who_or_what"] == self.resident else mv["who_or_what"] in _company(x))]})
                passed = (((round_turns[number - 1].get("card") or {}) if number <= len(round_turns) else {}).get("passing") or {})
                if passed.get("felt") and passed.get("normal_for_me"):   # a small thing it took for something else
                    facts.append({"label": "scene_slot_passing", "who": self.out["names"].get(self.resident, self.resident), "text": passed["was"], "felt": passed["felt"], "was": passed["was"]})
                thing = ((round_turns[number - 1].get("card") or {}) if number <= len(round_turns) else {}).get("thing_astray") or {}
                if thing:
                    # As with a gesture, what it really was stays out, and is marked only so that nobody sets the teller right. One that
                    # went by unnoticed is still told of.
                    missed = thing["mechanic"] == "busy_so_it_is_missed"
                    facts.append({"label": "scene_slot_thing_unnoticed" if missed else "scene_slot_thing_missed",
                                  "who": self.out["names"].get(self.resident, self.resident), "text": thing["what_was_there"] if missed else ""})
                for ex in rd.get("exchanges") or []:
                    for beat in ex.get("beats") or []:
                        # A reader hears of the world from the teller's side, so what the gesture really was stays out. It is
                        # marked only so that nobody sets the teller right.
                        if (miss := beat.get("misread")) and self.resident == miss["listener"]:
                            facts.append({"label": "scene_slot_missed", "who": self.out["names"].get(miss["listener"], miss["listener"]),
                                          "text": "",   # nobody, where it never knew that anybody was there
                                          "other": "" if miss.get("mechanic") == "effect_without_a_cause" else self.out["names"].get(miss["speaker"], miss["speaker"])})
                        if (gave := beat.get("mystery")) and self.resident in (beat["speaker"], beat["listener"]):
                            # Whoever shares one never learns whether it came across. Whoever missed it is not told what it was.
                            label = "scene_slot_mystery_given" if self.resident == beat["speaker"] else "scene_slot_mystery_met" if gave["came_across"] else "scene_slot_mystery_passed_by"
                            facts.append({"label": label, "who": self.out["names"].get(self.resident, self.resident),
                                          "other": self.out["names"].get(rid := beat["listener"] if self.resident == beat["speaker"] else beat["speaker"], rid),
                                          "text": "" if label.endswith("passed_by") else gave["text"]})
                facts += [{"label": "scene_slot_vision_of_others" if x["vision_of"] == "others" else "scene_slot_vision", "who": self.out["names"].get(self.resident, self.resident), "text": ""}
                          for x in self.out["items"] if x["round"] == number and x.get("vision_of")]
                for x in self.out["items"]:
                    if x["round"] == number:
                        x["facts"], x["stands"] = facts, {who: at[1] for who, at in stands.items() if at[0] == here}
                previous.update({rid: place for rid, place in ending.items() if place})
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


def _with_its_part(part: str, text: str) -> str:
    """What one part is at, as a sentence: the reply names the part apart from the line, so on a page "pressing against
    the rug" would belong to nobody."""
    if part.lower().removeprefix("the ") in text.lower() or not re.match(r"[a-z]", text):
        return text
    if re.match(r"(?:one of )?my ", text):   # its creature has said whose it is
        return text[:1].upper() + text[1:]
    joined = f"{part[:1].upper()}{part[1:]}{' is' if re.match(r'(?:[a-z]+ly )?[a-z]+(?:ing|ed)\b', text) else ','} {text}"
    return joined if re.search(r"[.!?…]$", joined) else joined + "."


def _sets_out(x: dict) -> bool:
    """Whether the resident set its own scene here: its opening, or an answer it gave as it arrived."""
    return x["kind"] == "opening" or bool(x.get("sets_out"))


def _company(x: dict) -> set[str]:
    """Everyone a passage is about or was shared with."""
    return {r for r in (x.get("who"), x.get("toward"), *(x.get("met") or [])) if r}


def _landing(stretch: list[dict], there: dict, found: list[dict]) -> list[dict]:
    """The line that brings the resident to where `there` happens, when nothing in the slot already does.
    Needed when the moment that held the arrival was not kept."""
    if there["place"] is None or _sets_out(there) or there["kind"] in ("outcome", "journal"):   # an opening sets out, an outcome lands, a journal looks back
        return []
    if any(x["kind"] in ("arrival", "outcome") and (x["episode"], x["place"]) == (there["episode"], there["place"]) for x in found):
        return []
    saved = next((x for x in stretch if x["kind"] == "arrival" and (x["episode"], x["place"]) == (there["episode"], there["place"])), None)
    return [saved or {"id": f"{there['id']}-place", "episode": there["episode"], "round": there["round"], "by": "narrator",
                      "kind": "arrival", "text": f"You settled in at {there['place']}.", "place": there["place"],
                      "happening_id": None, "exchange_id": None}]


def _with_attempts(found: list[dict], items: list[dict]) -> list[dict]:
    """The slot's items, with an attempt that went another way directly before how it turned out."""
    out = []
    for x in found:
        if x["kind"] == "outcome":
            out += [{**a, "before": x["id"]} for a in items if a.get("went_another_way") and (a["episode"], a["round"]) == (x["episode"], x["round"])]
        out.append(x)
    return out


ROUND_ENDED = ("scene_slot_activity", "scene_slot_moved", "scene_slot_moved_beside")   # where a round left everyone


def _still_to_come(fact: dict, there: dict) -> bool:
    """Whether a fact of the round `there` belongs to has not happened yet as `there` begins: how the round ends, and
    a move to anywhere but the place `there` is already in. An outcome is where a move lands, so it is led up to."""
    return fact["label"] in ROUND_ENDED or bool(
        fact["label"] == "scene_slot_movement" and fact.get("moved") and there["kind"] != "outcome" and fact["to_place"] != there["place"])


def open_slots(items: list[dict], placed: list[str], *, left_out: Iterable[str] = (), folded: Iterable[str] = (),
               used: Iterable[str] = (), lead: tuple[bool, bool] = (False, False), until: str | None = None,
               before: dict | None = None) -> list[dict[str, Any]]:
    """Where a scene needs connecting prose, and exactly the Narrator items missing there.

    A slot opens after a passage when a Narrator item between it and the next one is neither placed nor
    answered by a placed reading, or when the night or the place changes; never with nothing to show. An arrival counts:
    an opening sets out, and the next passage is often already there. An attempt that went another way comes with its
    outcome. A scene that starts with the resident's own opening has no `lead_in`. Before the first passage and after the last one, only the round
    that passage belongs to is looked at: the rest of the night is not this scene's.

    `left_out`: items of moments that were not kept, which reach a slot only when `folded` in. `used`: items
    another scene already tells. `lead`: whether the night and the place change as the scene opens. `until`:
    the first passage of the next scene. `before`: the last item of the scene before. `around` holds the background of each open slot.
    """
    folded, used, left_out = set(folded), set(used), set(left_out)
    if not placed and folded:
        found = [x for x in items if x["id"] in folded - used]
        return [{"slot": "lead_in", "items": _with_attempts(found, items), "around": [], "night_changes": lead[0], "place_changes": lead[1]}]
    order = _placed(items, placed)
    end = next((i for i, x in enumerate(items) if x["id"] == until), len(items))
    answered = {a for i in order for a in _answers(items[i])}
    first, last = items[order[0]], items[order[-1]]

    def missing(stretch: Iterable[dict]) -> list[dict]:
        return [x for x in stretch if x["by"] == "narrator" and x["id"] not in used and (x["id"] in folded or (
            x["kind"] not in NEVER_OPENS_A_SLOT and x["id"] not in answered and x["id"] not in left_out))]

    def around(stretch: Iterable[dict]) -> list[dict]:
        return [x for x in stretch if x["kind"] == "witnessed" and x["id"] not in left_out | used]   # a room event mostly repeats the page

    def same_round(a: dict, b: dict) -> bool:
        return a["round"] is not None and (a["episode"], a["round"]) == (b["episode"], b["round"])

    def slot(name: str, stretch: list[dict], here: dict | None, there: dict | None, night: bool, place: bool) -> list[dict]:
        found, near = missing(stretch), around(stretch)
        if there and (night or place):
            at = next((i for i, x in enumerate(found) if x["episode"] == there["episode"] and (night or x["round"] == there["round"])), len(found))
            follows = found[at]["id"] if at < len(found) else there["id"]
            found[at:at] = [{**x, "before": follows} for x in _landing([x for x in stretch if x["id"] not in used], there, found)]
        facts, told_before = [], used - set(placed)   # a move another scene tells is not told over again as this one opens
        for side in (here, *stretch, there):
            unfinished = side and there and same_round(side, there)   # how a round ended is not told before its next passage
            for fact in (side or {}).get("facts", []):
                # The teller's own words on the page already tell its own move, or what a companion did as they met; the
                # Narrator's note of how somebody got there may differ. Where everyone ended up is still handed over.
                if fact not in facts and not (unfinished and _still_to_come(fact, there)) and not (set(placed) | told_before) & set(fact.get("told_by") or []):
                    facts.append(fact)
        # Someone or something shifted within the place, between one round's passages and the next. A small call decides
        # whether a reader would lose them without a line.
        shifts = [f for f in (here or {}).get("facts", []) if f["label"].startswith("scene_slot_moved") and (f in facts or not f.get("mine") and not told_before & set(f.get("told_by") or []))] if here and there and not same_round(here, there) else []
        if not (found or night or shifts or place and any(f.get("moved") for f in facts)):
            return []
        return [{"slot": name, "items": _with_attempts(found, items), "around": near, "facts": facts,
                 "fact_episode": (there or here)["episode"] if there or here else None,
                 "night_changes": night, "place_changes": place, **({"shifts": shifts} if shifts and not found else {})}]

    leading = [x for x in items[:order[0]] if same_round(x, first) or x["id"] in folded]
    slots = []
    if not _sets_out(first):
        slots += slot("lead_in", leading, before, first, *lead)
    elif missing(leading):
        slots += slot("lead_in", leading, before, None, lead[0], False)
    for q, (a, b) in enumerate(zip(order, [*order[1:], None]), 1):
        if b is None:
            slots += slot(f"after_Q{q}", [x for i, x in enumerate(items) if i > a and (i < end and same_round(x, last) or x["id"] in folded)], items[a], None, False, False)
        else:
            here, there = items[a], items[b]
            slots += slot(f"after_Q{q}", items[a + 1:b], here, there, *_crossing(here, there))
    return slots


def _crossing(here: dict, there: dict) -> tuple[bool, bool]:
    """Whether the night, and the place, change between two passages."""
    return here["episode"] != there["episode"], None not in (here["place"], there["place"]) and here["place"] != there["place"]


def _answers(item: dict) -> list[str]:
    value = item.get("answers")
    return value if isinstance(value, list) else [value] if value else []


def plan_slots(items: list[dict], scenes: list[dict], left_out: Iterable[str]) -> list[list[dict]]:
    """The open slots of every scene (each with `placed` and `folded` ids), nothing told twice."""
    on_page = [p for s in scenes for p in s["placed"]]
    folded_anywhere = {f for s in scenes for f in s["folded"]}
    answered = {a for x in items if x["id"] in set(on_page) for a in _answers(x)}
    by_id = {x["id"]: x for x in items}
    used, before, plan = {*on_page, *answered} - folded_anywhere, None, []
    for i, scene in enumerate(scenes):
        own = [x for x in items if x["id"] in {*scene["placed"], *scene["folded"]}]
        first = by_id[scene["placed"][0]] if scene["placed"] else own[0]
        lead = _crossing(before, first) if before else (True, False)
        until = next((s["placed"][0] for s in scenes[i + 1:] if s["placed"]), None)
        elsewhere = folded_anywhere - set(scene["folded"])
        slots = open_slots(items, scene["placed"], left_out=left_out, folded=scene["folded"], used=used | elsewhere, lead=lead, until=until, before=before)
        used |= {x["id"] for s in slots for x in [*s["items"], *s["around"]]}
        before = own[-1]
        plan.append(slots)
    return plan


A_WHILE = 4   # evenings after which a reader may be glad of a reminder


def readers_have_met(installments: list[dict], teller: str, through: int) -> dict[str, dict]:
    """What earlier story records say readers met, and through whose senses."""
    met: dict[str, dict] = {}
    for told in (x for x in installments if x["episode"] < through):   # a story told again does not know itself
        things = {_thing_key(h.get("happening_id"), h.get("name")) for h in told.get("happenings_shown", [])}
        for who in {told["pov_resident"], *told.get("companions_seen", []), *told.get("places_visited", []), *things} - {None}:
            entry = met.setdefault(who, {"last": told["episode"], "through_teller": False})
            entry["last"] = max(entry["last"], told["episode"])
            entry["through_teller"] |= told["pov_resident"] == teller
    return {k: {**v, "ago": through - v["last"]} for k, v in met.items()}


def _thing_key(id_: str | None, name: str | None) -> str | None:
    """Names tie a recurring thing together; the saved ID is the fallback."""
    identity = " ".join(name.casefold().split()) if isinstance(name, str) and name.strip() else id_
    return f"happening:{identity}" if identity else None


def _things_in(items: Iterable[dict], nights: dict[int, dict]) -> list[tuple[str, str]]:
    """Point to the teller's own saved words, keeping the Diviner's name out of the prompt."""
    found = {}
    for item in items:
        id_ = item.get("happening_id")
        night = nights.get(item.get("episode"), {})
        key = _thing_key(id_, (night.get("happening_names") or {}).get(id_)) if id_ else None
        if key:
            found.setdefault(key, _first_sentence(item["text"]))
    return list(found.items())


def _first_sentence(text: str) -> str:
    return re.split(r"(?<=[.!?…])\s", text.strip(), maxsplit=1)[0]


def _reader_notes(met: dict[str, dict], entries: Iterable[tuple[str, str]]) -> list[dict]:
    """A plain note for each; nothing for what this very story has already shown."""
    return [{"label": f"scene_readers_{how_known(met, key) or 'seen'}", "who": who, "ago": (met.get(key) or {}).get("ago", 0)}
            for key, who in dict(entries).items() if key not in met or met[key]["ago"] > 0]


def how_known(met: dict[str, dict], who: str) -> str | None:
    """`new`, `new_here` (never through this teller), `a_while`, or None for somebody readers saw lately."""
    if who not in met:
        return "new"
    return "new_here" if not met[who]["through_teller"] else "a_while" if met[who]["ago"] >= A_WHILE else None


def _slot_before(slots: list[dict], order: list[dict], q: int) -> dict:
    """The slot just before the scene's placed passage `q` (or after the last one), opened if the plan had none there."""
    here = "lead_in" if q == 0 else f"after_Q{q}"
    slot = next((s for s in slots if s["slot"] == here), None)
    if slot is None:
        slot = {"slot": here, "items": [], "around": [], "facts": [], "fact_episode": order[min(q, len(order) - 1)]["episode"], "night_changes": False, "place_changes": False}
        slots.append(slot)
        slots.sort(key=lambda s: 0 if s["slot"] == "lead_in" else int(s["slot"].removeprefix("after_Q")))
    return slot


def know_again(items: list[dict], scenes: list[dict], plan: list[list[dict]], lines: Iterable[str]) -> None:
    """Where readers have met a moment through somebody else, open a slot, in place, for one thing anyone there could see,
    so they can tell it is the same moment. `lines` are the Narrator's lines the comparison chose."""
    at, by_id = {x["id"]: i for i, x in enumerate(items)}, {x["id"]: x for x in items}
    for id_ in lines:
        x = by_id[id_]
        for scene, slots in zip(scenes, plan):
            order = [by_id[i] for i in scene["placed"]]
            if id_ in scene["placed"] or not any(_moment_key(y) == _moment_key(x) for y in order):
                continue
            slot = _slot_before(slots, order, sum(at[y["id"]] < at[id_] for y in order))
            slot["facts"] = [*slot.get("facts", []), {"label": "scene_slot_known_again", "text": x["text"].strip()}]
            slot["known_again"] = True
            break


def introduce(items: list[dict], scenes: list[dict], plan: list[list[dict]], looks: dict[str, tuple[str, str]], met: dict[str, dict]) -> None:
    """Open a slot, in place, just before the first passage beside each creature readers have never met, with what anyone
    can see of them. Only somebody who takes part in this story: a neighbour nobody turns to needs no introduction."""
    by_id = {x["id"]: x for x in items}
    part = {r for s in scenes for i in s["placed"] for r in _company(by_id[i])}
    for rid in sorted(r for r in part if r in looks and how_known(met, r) == "new"):
        for scene, slots in zip(scenes, plan):
            order = [by_id[i] for i in scene["placed"]]
            q = next((q for q, x in enumerate(order) if not _sets_out(x)
                      and rid in {*(x.get("nearby") or []), *_company(x)}), None)
            if q is None:
                continue
            name, look = looks[rid]
            spot = (order[q].get("stands") or {}).get(rid)
            fact = {"label": "scene_slot_new_to_readers_at" if spot else "scene_slot_new_to_readers", "who": name, "text": look, **({"spot": spot} if spot else {})}
            slot = _slot_before(slots, order, q)
            if q and _sets_out(order[q - 1]) and order[q - 1].get("place") == order[q].get("place") and all(x["kind"] == "arrival" for x in slot["items"]):
                slot["items"] = []   # it has just set its own scene there: "You settled in" would ask for something to happen
            slot["facts"] = [fact, *slot.get("facts", [])]
            slot["introduces"] = [*slot.get("introduces", []), rid]
            break


def may_stay_empty(slot: dict, follows: dict | None = None) -> bool:
    """Whether the page may do without this slot: it holds only a shift within the place, or it follows a placed passage, in one night and place, and holds only
    an arrival or an outcome that went as the resident meant. The passages around it may already tell it. So may a
    resident's own opening (`follows`) tell the parting that leads into it. Any other parting, a companion's move, a new
    night or place, and an attempt that went another way are always written."""
    if slot.get("introduces") or slot.get("known_again"):
        return False
    if slot["slot"] == "lead_in":
        return bool(follows and _sets_out(follows) and slot["items"] and all(x["kind"] == "parting" for x in slot["items"]))
    if slot.get("shifts") and not slot["night_changes"] and not slot["place_changes"]:
        return True
    return bool(slot["items"] and not slot["night_changes"] and not slot["place_changes"]
                and all(x["by"] == "narrator" and x["kind"] in ("arrival", "outcome") for x in slot["items"]))


PASSAGE_LABEL = re.compile(r"\s*[*`(\[]*\bQ\d+\b[*`)\]]*:?(?=\s*$)|^\s*[*`(\[]*Q\d+\b[*`)\]]*:?\s*")   # our own name for the passage beside a slot, copied along with it
STARTS_ON = "lead_in_starts_on"   # what an opening's first sentence begins on: chosen before it is written, never printed


def opening_angle(dice: vdice.Dice, who: str, used: dict, *, company: bool, goes_on: bool, own: Iterable[str] = ()) -> str:
    """Where this scene's opening starts, so that no two in a row begin the same way. Left to itself, Gemma opened every
    joined scene on the room or its air. `own`: the ways in that this creature's sheet gives it, for a scene that is not
    simply going on."""
    ways = [f"opening_{x}" for x in own if company or x != "companion"]
    if ways and not goes_on:
        return vvoice._rest(dice, "where a scene opens", who, ways, used)
    return vvoice._rest(dice, "where a scene opens", who, ["opening_body", "opening_surface", "opening_glint",
                        *(["opening_companion"] if company else []), *(["opening_shift"] if goes_on else [])], used)


def slot_schema(slots: list[dict], starts_on: bool = False) -> dict[str, Any]:
    names = [*([STARTS_ON] if starts_on else []), *(s["slot"] for s in slots)]
    return {"type": "object", "properties": {n: {"type": "string"} for n in names}, "required": names,
            "additionalProperties": False}


def splice(items: list[dict], placed: list[str], slots: list[dict], texts: dict[str, str]) -> list[dict[str, Any]]:
    """The scene in order: placed passages exactly as saved, and the text of each open slot between them.
    A slot left blank adds nothing. A text for a slot that is not open, or a missing one, is an error."""
    order, names = _placed(items, placed) if placed else [], [s["slot"] for s in slots]
    if set(texts) != set(names):
        raise ValueError(f"Slot texts must be exactly: {', '.join(names) or 'none'} (got: {', '.join(texts) or 'none'})")

    def woven(name: str) -> list[dict]:
        text = texts.get(name, "").strip()
        return [{"kind": "weave", "text": text, "passage_id": None, "slot": name}] if text else []

    segments = woven("lead_in")
    for q, i in enumerate(order, 1):
        item = items[i]
        segments.append({"kind": "quote", "text": item["text"], "passage_id": item["id"], "by": item["by"], "tense": item["tense"], "source_kind": item["kind"], "must_keep": item.get("must_keep", False),
                         **({"about": _about(item)} if item.get("about") else {})})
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
    pool = [rid for rid in here if len(untold[rid]) >= settings.get("nights_needed", {}).get(rid, settings["min_untold"])] or [rid for rid in here if rid in core]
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
# Moments: how `choose` and `arrange` see the nights
# ============================================================================

JOURNAL = "the journal"


def _moment_key(x: dict) -> tuple[int, Any]:
    """An evening's opening, round, or single journal piece. The arrival belongs with the opening that led to it."""
    if x["kind"] in ("parting", "opening", "arrival"):
        return x["episode"], "opening"
    return x["episode"], (x["id"] if x["kind"] == "journal" else x["round"])


def moments(nights: list[dict], first: int = 1) -> list[dict[str, Any]]:
    """The nights (timelines) as numbered moments, in order, each with its items and that night's sky."""
    found: dict[tuple, list[dict]] = {}
    for night in nights:
        for x in night["items"]:
            found.setdefault(_moment_key(x), []).append(x)
    started, out = set(), []
    for number, ((episode, part), items) in enumerate(found.items(), first):
        out.append({"moment": number, "episode": episode, "part": f"round {part}" if type(part) is int else (JOURNAL if items[0]["kind"] == "journal" else f"the {part}"),
                    "place": next((x["place"] for x in items if x["place"]), None) or NO_PLACE, "items": items,
                    "opens_night": episode not in started})
        started.add(episode)
    return out


NO_PLACE = "place not recorded"
FOLD_ONLY = ("arrival", "outcome", "startle", "parting")   # never placed; an attempt that went another way is not either


def _placeable(x: dict) -> bool:
    return x["kind"] not in (*FOLD_ONLY, *NEVER_OPENS_A_SLOT) and not x.get("went_another_way") and not _nameless(x)


def _nameless(x: dict) -> bool:
    """An impression of a companion whose name was not saved: nobody could tell whom it is about."""
    return "about" in x and not x["about"]


def _about(x: dict) -> str:
    return vctx.display_name(x.get("about") or "")


def sky_lines(night: dict) -> tuple[str, str] | None:
    """The night's rolled phase and the rest of its sky, as this resident could know it: no weather in the Deep."""
    text = vctx.episode_phase_text(night["sky"], night["resident"])
    if not text:
        return None
    phase, _, rest = text.partition(" — ")   # both parts are our own wording, block-text.toml [episode_sky]
    if not vcast.knows_only_the_deep(night["resident"]):
        rest += " " + vctx.load_block_text()["episode_sky"]["weather_" + night["sky"]["sky_weather"]]
    return phase, rest


# ============================================================================
# The calls: what each is shown, the shape of its reply, and what code checks
# ============================================================================
# Each call is built from `material`, plain data saved beside the call, so `probe` can build it again with
# other wording. `t` fills a line of block-text.toml [storyteller].

def _list_of(values: Iterable[str], **more: Any) -> dict:
    values = list(values)
    return {"type": "array", "items": {"type": "string", "enum": values}, **more} if values else {"type": "array", "items": {"type": "string"}, "maxItems": 0}


def _object(**properties: Any) -> dict:
    return {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}


YES_NO = {"type": "string", "enum": ["yes", "no"]}
TEXT = {"type": "string"}


def _dates(where: str, *texts: str | None) -> list[str]:
    """The Chronicler's own guard against dates, clock times and personal paths."""
    errors: list[str] = []
    vchron._check_story_dates(where, [x for x in texts if x], errors)
    return errors


def _start_of(text: str) -> str:
    words = text.split()
    return " ".join(words[:12]) + ("…" if len(words) > 12 else "")


# ---- compare ----
def _show_compare(t: Callable, m: dict) -> str:
    return "\n\n".join([t("compare_user_intro"), t("compare_other_heading", other_name=m["other_name"]), *m["theirs"],
                        t("compare_self_heading"), "\n".join(t("compare_passage_item", **p) for p in m["passages"]),
                        *([t("compare_visible_heading"), "\n".join(t("compare_visible_item", **v) for v in m["visible"])] if m["visible"] else [])])


def _shape_compare(m: dict) -> dict:
    return _object(comparison={"type": "string", "enum": ["differ", "much_the_same"]},
                   showing_passages=_list_of(p["letter"] for p in m["passages"]), what_differs={"type": ["string", "null"]},
                   known_again_by={"type": ["integer", "null"], "enum": [*(v["number"] for v in m["visible"]), None]})


def _check_compare(reply: dict, m: dict) -> list[str]:
    if reply["comparison"] == "differ" and not reply["showing_passages"]:
        return ["The accounts are said to differ, but no letter shows where."]
    return []


# ---- choose ----
CHOOSE_LINES = {"parting": "choose_companion_did_line", "gesture": "choose_companion_did_line", "witnessed": "choose_companion_did_line",
                "arrival": "choose_outcome_line", "outcome": "choose_outcome_line", "startle": "choose_startled_line"}


def _show_choose(t: Callable, m: dict) -> str:
    out = [t("choose_lookup_opened_intro" if m["opened"] else "choose_user_intro")]
    for mo in m["moments"]:
        lines = [t("choose_moment_heading", **{k: mo[k] for k in ("moment", "episode", "part", "place")})]
        if mo["sky"]:
            lines.append(t("choose_sky_line", sky_line=mo["sky"]))
        if mo["met"]:
            lines.append(t(f"choose_readers_met_{mo['met']}"))
        lines += [t(x["label"], **{k: v for k, v in x.items() if k != "label"}) for x in mo.get("marks") or []]
        lines += [t(x["label"], **{k: v for k, v in x.items() if k != "label"}) for x in mo["lines"] if x["label"] != "scene_slot_thing_missed"]
        out.append("\n".join(lines))
        out += _beneath_a_moment(t, mo)
    if not m["opened"]:
        out.append(t("choose_older_index_heading") + "\n"
                   + ("\n".join(t("choose_older_index_item", **o) for o in m["older"]) or t("choose_older_index_none")))
    return "\n\n".join(out)


def _shape_choose(m: dict) -> dict:
    numbers, older = [mo["moment"] for mo in m["moments"]], [o["episode"] for o in m["older"]]
    return _object(moments={"type": "array", "minItems": len(numbers), "maxItems": len(numbers), "items": _object(
                       moment={"type": "integer", "enum": numbers}, keep=YES_NO, why=TEXT)},
                   open_older_nights={"type": "array", "items": {"type": "integer", **({"enum": older} if older else {})}, "maxItems": len(older)})


def _check_choose(reply: dict, m: dict) -> list[str]:
    given = [x["moment"] for x in reply["moments"]]
    issues = [f"Moment {mo['moment']} has {'no entry' if mo['moment'] not in given else 'more than one entry'}."
              for mo in m["moments"] if given.count(mo["moment"]) != 1]
    if not issues and not m["opened"] and all(x["keep"] == "no" for x in reply["moments"]):
        issues.append("Every moment is marked `no`, so there would be no story.")
    return issues


# ---- arrange ----
def _show_arrange(t: Callable, m: dict) -> str:
    out = [t("arrange_user_intro")]
    if m.get("recent_openings"):
        out.append(t("scene_recent_openings", openings="\n\n".join(m["recent_openings"])))
    if m.get("for_arranging"):
        out.append(t("arrange_sheet", instruction=m["for_arranging"]))
    if m.get("journal_ending"):
        out.append(t(f"arrange_journal_{m['journal_ending']}"))
    for mo in m["moments"]:
        lines = [t("arrange_moment_heading", **{k: mo[k] for k in ("moment", "episode", "part", "place")})]
        if mo["met"] == "same":
            lines.append(t("arrange_readers_met_same"))
        elif mo["met"]:
            lines.append(t("arrange_readers_met_differ", passage_ids=", ".join(f"`{i}`" for i in mo["differs_in"])))
        if mo.get("readers"):
            lines.extend([t("arrange_readers_heading"), *(t(x["label"], who=x["who"], ago=x["ago"]) for x in mo["readers"])])
        out.append("\n".join([*lines, *(t(x["label"], id=x["id"], text=x["text"], companion=x["about"], kind=x.get("kind", ""), part=x.get("part", "")) for x in mo["items"])]))
        out += _beneath_a_moment(t, mo)
    return "\n\n".join(out)


MOST_LET_GO = 3   # one wondering in this many may go. With no bound the arranger let go of every one (2026-12-24).


def _shape_arrange(m: dict) -> dict:
    items = [x for mo in m["moments"] for x in mo["items"]]
    wondered = [x["id"] for x in items if x.get("kind") == "wondering" and not x.get("must_keep")]
    let_go = {"wonderings_let_go": {"type": "array", "maxItems": max(1, len(wondered) // MOST_LET_GO), "items": _object(
        id={"type": "string", "enum": wondered}, why=TEXT)}} if wondered else {}
    return _object(**let_go, scenes={"type": "array", "minItems": 1, "maxItems": m["most_scenes"], "items": _object(
        tense={"type": "string", "enum": ["present", "past"]}, shape={"type": "string", "enum": ["full_scene", "brief_bridge"]},
        placed_ids=_list_of(x["id"] for x in items if x["placeable"]), fold_in_ids=_list_of(x["id"] for x in items if x["by"] == "narrator"))})


def _check_arrange(reply: dict, m: dict) -> list[str]:
    items = [x for mo in m["moments"] for x in mo["items"]]
    by_id = {x["id"]: x for x in items}
    issues, seen = [], set()
    for n, scene in enumerate(reply["scenes"], 1):
        if not scene["placed_ids"] and not scene["fold_in_ids"]:
            issues.append(f"Scene {n} holds no passage and no Narrator line.")
        for i in [*scene["placed_ids"], *scene["fold_in_ids"]]:
            seen.add(i)
        for i in scene["placed_ids"]:
            if by_id[i]["tense"] != scene["tense"]:
                issues.append(f"`{i}` (“{_start_of(by_id[i]['text'])}”) is in the {by_id[i]['tense']} tense, but scene {n} is in the {scene['tense']}.")
    for mo in m["moments"]:
        # Every moment the chooser kept must reach a scene.
        if mo["items"] and not any(x["id"] in seen for x in mo["items"]):
            issues.append(f"Moment {mo['moment']} was kept, but none of its passages or lines are in a scene.")
    for x in reply.get("wonderings_let_go") or []:
        if x["id"] in seen:
            issues.append(f"`{x['id']}` (“{_start_of(by_id[x['id']]['text'])}”) is let go, and is in a scene too.")
    for x in items:
        if x.get("must_keep") and not any(x["id"] in scene["placed_ids"] for scene in reply["scenes"]):
            issues.append(_labels("")("required_passage_missing", id=x["id"]))
    return issues


# ---- gaps ----
def _show_gaps(t: Callable, m: dict) -> str:
    out = [t("gaps_user_intro")]
    for g in m["gaps"]:
        out.append("\n\n".join([t("gaps_heading", gap=g["gap"]),
                                t("gaps_before", text=g["before"].replace("\n", "\n> ")) if g["before"] else t("gaps_scene_opens"),
                                "\n".join([t("gaps_happened"), *(t("scene_slot_material_item", text=x) for x in g["happened"])]),
                                t("gaps_after", text=g["after"].replace("\n", "\n> ")) if g["after"] else t("gaps_scene_ends")]))
    return "\n\n".join(out)


def _shape_gaps(m: dict) -> dict:
    return _object(gaps={"type": "array", "minItems": len(m["gaps"]), "maxItems": len(m["gaps"]), "items": _object(
        gap={"type": "integer", "enum": [g["gap"] for g in m["gaps"]]}, needed={"type": "string", "enum": ["yes", "no"]}, why=TEXT)})


def _check_gaps(reply: dict, m: dict) -> list[str]:
    given = [g["gap"] for g in reply["gaps"]]
    return [f"Gap {g['gap']} needs exactly one answer." for g in m["gaps"] if given.count(g["gap"]) != 1]


# ---- outcomes ----
def _show_outcomes(t: Callable, m: dict) -> str:
    out = [t("outcomes_user_intro")]
    for x in m["outcomes"]:
        out.append("\n\n".join([t("outcomes_heading", number=x["outcome"]),
                                *(t(f"outcomes_{k}", text=x[k].replace("\n", "\n> ")) for k in ("attempt", "ending", "line"))]))
    return "\n\n".join(out)


def _shape_outcomes(m: dict) -> dict:
    return _object(outcomes={"type": "array", "minItems": len(m["outcomes"]), "maxItems": len(m["outcomes"]), "items": _object(
        outcome={"type": "integer", "enum": [x["outcome"] for x in m["outcomes"]]}, belongs_after={"type": "string", "enum": ["attempt", "ending"]}, why=TEXT)})


def _check_outcomes(reply: dict, m: dict) -> list[str]:
    given = [x["outcome"] for x in reply["outcomes"]]
    return [f"Line {x['outcome']} needs exactly one answer." for x in m["outcomes"] if given.count(x["outcome"]) != 1]


# ---- fit_lines ----


def _show_fit_lines(t: Callable, m: dict) -> str:
    out = [t("fit_lines_user_intro"), *([t("scene_feeling_moves", ways=" ".join(m["feeling_moves"]))] if m.get("feeling_moves") else []), t("fit_lines_heading")]
    for x in m["lines"]:
        doer = "\n" + t("fit_lines_doer", who=x["doer"]) if x.get("doer") else ""
        line = t(f"fit_lines_item{'_partial' if x.get('crooked') else ''}{'_marked' if x['marked'] is True else ''}", line=x["line"], text=x["text"],
                 companions="not recorded" if x["companions"] is None else ", ".join(x["companions"]) or "nobody else")
        met = "\n" + t("fit_lines_met_as", **x["met_as"]) if x.get("met_as") else ""
        hour = "\n" + t("hour_of_line", hour=t(x["hour"])) if x.get("hour", "hour_unknown") != "hour_unknown" else ""
        out.append(line + hour + doer + met + ("\n" + t("fit_lines_context_line", prev_line=x["previous"]) if x["previous"] else "")
                   + ("\n" + t("fit_lines_follows", next_line=x["follows"]) if x.get("follows") else ""))
    return "\n\n".join(out)


def _shape_fit_lines(m: dict) -> dict:
    numbers = [x["line"] for x in m["lines"]]
    return _object(lines={"type": "array", "minItems": len(numbers), "maxItems": len(numbers), "items": _object(
        line={"type": "integer", "enum": numbers}, what_happens=TEXT, retell={"type": "string", "enum": ["yes", "no"]}, told={"type": ["string", "null"]})})


def _line_issue(reply: dict, number: int, line: dict | None = None) -> str | None:
    """What keeps this line's answer from being used, if anything."""
    given = [x for x in reply["lines"] if x["line"] == number]
    if len(given) != 1:
        return f"Line {number} has {'more than one entry' if given else 'no entry'}."
    if given[0]["retell"] == "no":
        return None
    if not (told := (given[0]["told"] or "").strip()):
        return f"Line {number} is to be told afresh, but `told` is empty."
    if line:   # whoever did it is still there, and it has not grown into a scene of its own
        # A body that gathers knows others by glow and edge, so it names nobody.
        lost = [who for who in ([] if line.get("by_glow") else line["companions"] or []) if (short := re.sub(r"^the ", "", who, flags=re.I)).casefold() in line["text"].casefold() and short.casefold() not in told.casefold()]
        if lost:
            return f"Line {number} no longer says it was {' and '.join(lost)}."
        if len(told.split()) > 2 * len(line["text"].split()) + 10:
            return f"Line {number} has grown to more than twice its length."
    return next(iter(_dates(f"Line {number}", told)), None)


def _check_fit_lines(reply: dict, m: dict) -> list[str]:
    return [issue for x in m["lines"] if (issue := _line_issue(reply, x["line"], x))]


# ---- a journal line back in the evening it is about ----
def _show_journal(ask: str) -> Callable:
    def show(t: Callable, m: dict) -> str:
        return "\n\n".join([t("journal_line", text=m["text"]), t(ask, new="\n".join(f"- {x}" for x in m.get("new", []))).strip()])
    return show


def _shape_journal_new(m: dict) -> dict:
    return _object(things={"type": "array", "minItems": 1, "maxItems": 4, "items": _object(
        words=TEXT, thing=TEXT, closest=TEXT, number={"type": "integer", "minimum": 1, "maximum": m["passages"]}, what_it_is={"type": "string", "enum": ["happened", "thought"]}, same=YES_NO)})


def _shape_journal_where(m: dict) -> dict:
    return _object(speaks_of=TEXT, number={"type": "integer", "minimum": 0, "maximum": m["passages"]},
                   all_there_by={"type": "integer", "minimum": 1, "maximum": m["passages"]}, already_after_it=YES_NO)


def where_it_goes(reply: dict) -> int:
    """The passage a thought comes straight after. Wondering what a thing is comes before wondering what to do about it, so
    where that has begun in the passage named, the thought goes one passage up, if everything it speaks of is there by then.
    Asked as a rule in the question itself, Gemma kept to it one time in three, and moved other lines by it."""
    number = reply["number"]
    return number - 1 if reply["already_after_it"] == "yes" and number > reply["all_there_by"] else number


def _show_journal_now(t: Callable, m: dict) -> str:
    return t("journal_now_ask", words=m["words"], about=m["about"].rstrip("."), Name=m["Name"]).strip()


def _shape_journal_now(m: dict) -> dict:
    return _object(now=TEXT, unclear={"type": ["string", "null"]}, in_its_place={"type": ["string", "null"]})


def _check_journal_new(reply: dict, m: dict) -> list[str]:
    """The new part goes into the story in the creature's own words, so those words have to be there."""
    said = _bare(m["text"])
    return [f"“{_start_of(x['words'])}” is not in the journal line. Copy `words` from it exactly." for x in reply["things"] if not _bare(x["words"]) or _bare(x["words"]) not in said]


def _bare(text: str) -> str:
    return " ".join(re.findall(r"\w+", text.casefold().replace("’", "").replace("'", "")))


def _check_journal_now(reply: dict, m: dict) -> list[str]:
    return ([] if reply["now"].strip() else ["`now` is empty."]) + _dates("The thought", reply["now"], reply["in_its_place"])


def in_the_present(reply: dict) -> str:
    """The creature's words in the present, with the one word that only pointed at something made plain."""
    now, word, plain = reply["now"].strip().strip('"“”'), (reply["unclear"] or "").strip(), (reply["in_its_place"] or "").strip().rstrip(".")
    if not word or not plain or not (found := re.search(rf"\b{re.escape(word)}\b", now)):
        return now
    rest = now[found.end():]
    if (after := re.match(r"\s+(\w+)", rest)) and plain.split()[-1].casefold() == after.group(1).casefold():
        rest = rest[after.end():]   # the plain words ran on into the next one
    return now[:found.start()] + (plain[:1].upper() + plain[1:] if word[0].isupper() else plain) + rest


SCRAP = 1 / 3   # a sentence with less than this much in it that is new would mostly tell readers what they know


def whole_sentences(text: str, words: list[str], events: Iterable[str] = ()) -> tuple[str, float]:
    """The sentences of a journal line that hold its new words, and how much of them is new. A scrap of a sentence made
    Gemma invent the rest; whole ones it leaves alone. A sentence that also tells of one of the `events` stays out."""
    held, new = [], 0
    for sentence in re.findall(r"[^.!?;]+(?:[.!?;]+[\"”’']*|$)", text):
        within = lambda w: bool(_bare(sentence) and (_bare(w) in _bare(sentence) or _bare(sentence) in _bare(w))
                                or any(_bare(p) and _bare(p) in _bare(sentence) for p in re.split(r"[.!?;]+", w)))
        here = [w for w in words if within(w)]
        if here and not any(map(within, events)):
            held.append(sentence)
            new += min(len(_bare(sentence).split()), sum(len(_bare(p).split()) for w in here for p in re.split(r"[.!?;]+", w) if _bare(p) and _bare(p) in _bare(sentence)))
    whole = "".join(held).strip()
    return whole, new / max(1, len(_bare(whole).split()))


# ---- told_twice ----
def _show_told_twice(t: Callable, m: dict) -> str:
    return "\n\n".join([t("told_twice_line", who=m["doer"], text=m["text"]), t("told_twice_own", follows=m["follows"])])


def _shape_told_twice(m: dict) -> dict:
    return _object(things_done={"type": "array", "minItems": 1, "maxItems": 4, "items": _object(what=TEXT, told_again={"type": ["string", "null"]})})


NOBODY = "nobody could say"


def _show_who_did_it(t: Callable, m: dict) -> str:
    return "\n\n".join("> " + x.replace("\n", "\n> ") for x in (m["before"], m["follows"]) if x)


def _shape_who_did_it(m: dict) -> dict:
    return _object(what_tells_them={"type": ["string", "null"]}, who={"type": "string", "enum": [*m["company"], NOBODY]})


def tells_it_again(reply: dict, follows: str) -> bool:
    """Whether a creature's own words tell most of what the Narrator's line before them shows, with at most one thing
    untold. Only words that are really there count."""
    plain = lambda s: f" {' '.join(re.findall(r'\w+', s.casefold()))} "
    own = plain(follows)
    told = [any(q.strip() for q in quote) and all(plain(q) in own for q in quote if q.strip())
            for quote in (re.split(r"\.\.\.|…", x["told_again"] or "") for x in reply["things_done"])]
    return told.count(False) <= 1 and told.count(True) > told.count(False)


# ---- weave and coda ----
# Saved facts that help a writer find the way, never passages to copy.
VISION = ("scene_slot_vision_of_others", "scene_slot_vision")   # Venus reached it
MYSTERY = ("scene_slot_mystery_given", "scene_slot_mystery_met", "scene_slot_mystery_passed_by")   # one creature meant to share something it knows
FACT_LABELS = ("scene_slot_already_told", "scene_slot_new_to_readers", "scene_slot_new_to_readers_at", "scene_slot_known_again", "scene_slot_activity", "scene_slot_movement", "scene_slot_moved", "scene_slot_moved_beside", "scene_slot_missed", "scene_slot_passing", "scene_slot_thing_missed", "scene_slot_thing_unnoticed", *MYSTERY, *VISION)


def _hour(sky: dict | None) -> str:
    """The key of the hour code rolled for a night. June, 2026-12-25: every step that writes is told it, by name. The sky's
    own words are still held back where the page has them already (`_weave`), and with nothing at all in their place the
    joining text put an evening breeze into a dawn."""
    return f"hour_{(sky or {}).get('time_of_day') or 'unknown'}"


def _hours_of(scenes: Iterable[dict]) -> list[str]:
    return list(dict.fromkeys(_hour(s) for s in scenes))


def _show_hours(t: Callable, m: dict) -> list[str]:
    return [t("hour_line", hours="; then ".join(t(h) for h in m["hours"]))] if any(h != "hour_unknown" for h in m.get("hours") or []) else []


def beneath(shown: Iterable[tuple[str, dict]], nights: dict[int, dict], *, only: Iterable[str] | None = None) -> list[dict]:
    """What lay under the passages on show: once for each turn, with the names those passages go by here. `shown` is the
    (name, item) pairs in order, `only` the kinds of line wanted where the rest is on show already."""
    out: dict[str, dict] = {}
    for name, x in shown:
        under = (nights.get(x.get("episode")) or {}).get("meant", {}).get(x.get("turn"))
        if under and x["by"] == "self":
            row = out.setdefault(x["turn"], {"where": [], **{k: v for k, v in under.items() if only is None or k in only or k == "other"}})
            if name not in row["where"]:
                row["where"].append(name)
    return [x for x in out.values() if any(x.get(k) for k in BENEATH)]


BENEATH = ("mood", "reached", "felt", "habit", "own_way", "notes")


def _show_beneath(t: Callable, under: dict, heading: bool = True) -> str:
    where = under["where"]
    lines = [t(f"behind_{k}", text=text) for k in ("mood", "reached", "felt", "habit") for text in under.get(k) or []]
    lines += [t(under["own_way"], other=under["other"])] if under.get("own_way") else []
    lines += [t("behind_note", text=text) for text in under.get("notes") or []]
    said = f"{where[0]} to {where[-1]}" if len(where) > 2 else " and ".join(where)   # a turn's passages stand together
    return "\n".join([*([t("behind_heading", where=said)] if heading else []), *lines])


def _beneath_a_moment(t: Callable, mo: dict) -> list[str]:
    """The turns of one moment under one heading, each line once."""
    lines = [line for i, x in enumerate(mo.get("beneath") or []) for line in _show_beneath(t, x, heading=i == 0).split("\n")]
    return ["\n".join(dict.fromkeys(lines))] if lines else []


A_RUN = 4   # this many words in a row are a line copied, not two lines about the same thing [June, 2026-12-27; it was 6]


def _runs(text: str) -> set[tuple]:
    words = re.findall(r"[a-z']+", text.lower().replace("’", "'"))
    return {tuple(words[i:i + A_RUN]) for i in range(len(words) - A_RUN + 1)}


def crossed_over(text: str, under: Iterable[dict], open_to_use: Iterable[str]) -> str | None:
    """What a line has copied out of the words only meant for whoever joins and mends. What the creature wrote itself, and
    whatever else this call was given to tell (`open_to_use`), may be on the page in the same words."""
    said = _runs(text) - {run for x in open_to_use for run in _runs(x)}
    return next((x for u in under for k in ("reached", "habit", "notes") for x in u.get(k) or [] if said & _runs(x)), None)


def without_beneath(text: str, under: list[dict], open_to_use: list[str]) -> tuple[str, list[dict]]:
    """Joining words without any sentence copied out of what lay under the passages, and each sentence that went, with
    what it had copied."""
    gone, paragraphs = [], []
    for p in re.split(r"\n\s*\n", text):
        stays = []
        for s in re.split(r"(?<=[.!?…])\s+", p):
            if note := crossed_over(s, under, open_to_use):
                gone.append({"text": s.strip(), "copied": note})
            else:
                stays.append(s)
        paragraphs.append(" ".join(stays))
    left = "\n\n".join(p for p in paragraphs if p.strip()) if gone else text
    if note := crossed_over(left, under, open_to_use):   # copied across two sentences
        return "", [*gone, {"text": left.strip(), "copied": note}]
    return left, gone


def _show_scene(intro: str) -> Callable:
    def show(t: Callable, m: dict) -> str:
        out = [t(intro)]
        if m.get("recent_openings"):
            out.append(t("scene_recent_openings", openings="\n\n".join(m["recent_openings"])))
        if m["previous"]:
            out.append(t("scene_previous_breath", last_paragraph=m["previous"]))
        out += [t("scene_heading", scene_num=m["scene"], place=m["place"], tense=m["tense"])]
        if "orientation" in m:
            out.append("\n".join([t("scene_orientation", **{**m["orientation"], "hour": t(m["orientation"]["hour"]), "elapsed": t(m["orientation"]["elapsed"], nights=m["orientation"]["nights"])}), *(t(x["label"], who=x["who"], ago=x["ago"]) for x in m.get("readers", []))]))
        if m.get("joining"):
            out.append(t("scene_joining", guidance=m["joining"]))
        if m.get("paragraphs"):
            out.append(t("scene_paragraphs", guidance=m["paragraphs"]))
        if m.get("voice"):
            out.append(t("scene_voice", voice=m["voice"]))
        if m.get("feeling_moves"):
            out.append(t("scene_feeling_moves", ways=" ".join(m["feeling_moves"])))
        card = m.get("voice_card") or {}
        if card.get("habit"):
            out.append(t("scene_voice_habit", habit=card["habit"]))
        if "comparisons" in card:
            out.append(t("scene_voice_comparisons", sources=", ".join(card["comparisons"])) if card["comparisons"] else t("scene_voice_plainly"))
        if m.get("mysteries"):   # said once over the whole scene, so that it is there even when no slot stands beside the meeting
            out.append("\n".join([t("scene_mysteries_heading"), *[t(x["label"], **{k: v for k, v in x.items() if k != "label"}) for x in m["mysteries"]]]))
        if m.get("met_as"):
            out.append(t("scene_met_as", **m["met_as"]))
        if m["sky"]:
            out.append(t("scene_sky_line", phase=m["sky"][0], sky_line=m["sky"][1]))
        if m.get("opens_on"):
            out.append(t("scene_opening_angle", angle=t(m["opens_on"])))
        out.append(t("scene_body_heading"))
        for part in m["parts"]:
            out += [_show_beneath(t, x) for x in m.get("beneath") or [] if x["where"][0] == part.get("label", f"`{part.get('slot')}`")]
            if "slot" not in part:
                out.append(t(f"scene_placed_{part['by']}" + ("_about" if part["about"] else ""), label=part["label"], companion=part["about"], text=part["text"].strip().replace("\n", "\n> ")))
                continue
            out.append(t("scene_slot_heading", slot_name=part["slot"]))
            for stretch in part["stretches"]:   # what was left of one night, then the new sky and what came under it
                sky = [t("scene_slot_new_dusk", phase=stretch["sky"][0], sky_line=stretch["sky"][1])] if stretch["sky"] else []
                facts = [x for x in stretch["material"] if x["label"] in FACT_LABELS and x["label"] not in ("scene_slot_missed", "scene_slot_thing_missed") and x not in (m.get("mysteries") or [])]
                prose = [x for x in stretch["material"] if x["label"] not in FACT_LABELS]
                render = lambda rows: [t(x["label"], **{k: v for k, v in x.items() if k != "label"}) for x in rows]
                told = (["\n".join([t("scene_slot_material_heading"), *render(prose)])] if prose else []) + (["\n".join([t("scene_slot_facts_heading"), *render(facts)])] if facts else [])
                # What happened leads, so the sky stays background; between two nights the sky marks where the new one starts.
                out += told + sky if len(part["stretches"]) == 1 else sky + told
        return "\n\n".join(out)
    return show


def _slot_names(m: dict) -> list[dict]:
    return [part for part in m["parts"] if "slot" in part]


def _shape_scene(m: dict) -> dict:
    return slot_schema(_slot_names(m), starts_on=bool(m.get("opens_on")))


def _check_scene(reply: dict, m: dict) -> list[str]:
    issues = [f"`{s['slot']}` is empty." for s in _slot_names(m) if not PASSAGE_LABEL.sub("", reply[s["slot"]]).strip()]
    issues += [f"`{s['slot']}` has a passage's label ({found[0]}) in its prose; leave only the words a reader would hear." for s in _slot_names(m)
               if (found := re.search(r"\bQ\d+\b", PASSAGE_LABEL.sub("", reply[s["slot"]])))]
    return issues + [e for s in _slot_names(m) for e in _dates(f"`{s['slot']}`", reply[s["slot"]])]


# ---- polish ----
POLISH_SNAGS = ("shape", "jump", "gesture", "image", "impossible", "named_feeling", "vague_body", "trying", "two_events", "softened")


def _show_polish(t: Callable, m: dict) -> str:
    out = [t("polish_user_intro")]
    if m.get("previous"):
        out.append(t("polish_previous", text=m["previous"]))
    if m.get("exceptions"):
        out.append(t("polish_exceptions", text=m["exceptions"]))
    if m.get("voice"):
        out.append(t("scene_voice", voice=m["voice"]))
    if m.get("feeling_moves"):
        out.append(t("scene_feeling_moves", ways=" ".join(m["feeling_moves"])))
    if m.get("meant"):
        out.append(t("polish_meant", text="\n".join(t("polish_" + x["label"].removeprefix("scene_slot_"), **{k: v for k, v in x.items() if k != "label"}) for x in m["meant"])))
    for x in m.get("crowded") or []:
        out.append(t("polish_crowded", habit=x["habit"], times=x["times"], here=", ".join(f"`{i}`" for i in x["here"])))
    if m.get("facts"):
        out.append(t("polish_facts", text="\n".join(t(x["label"], **{k: v for k, v in x.items() if k != "label"}) for x in m["facts"])))
    for n, scene in enumerate(m["scenes"], 1):
        out.append(t("polish_scene_heading", scene_num=n, tense=scene["tense"], hour=t(scene.get("hour") or "hour_unknown")))
        for x in scene["segments"]:
            out += [_show_beneath(t, u) for u in m.get("beneath") or [] if u["where"][0] == f"`{x['id']}`"]
            if x["by"] == "weave":
                out.append(t("polish_weave_segment", segment_id=x["id"], text=x["text"]))
            else:
                out.append(t(f"polish_quote_{x['by']}" + ("_about" if x["about"] else ""), passage_id=x["id"], companion=x["about"], text=x["text"].strip().replace("\n", "\n> ")))
    return "\n\n".join(out)


def _shape_polish(m: dict) -> dict:
    kinds = [*POLISH_SNAGS, *(["habit"] if m.get("crowded") else [])]
    segments = [x for s in m["scenes"] for x in s["segments"]]
    weaves, quotes = [x["id"] for x in segments if x["by"] == "weave"], [x["id"] for x in segments if x["by"] != "weave"]
    return _object(
        snags=_object(**{k: YES_NO for k in kinds}),
        needs_mending=YES_NO,
        weave_revisions={"type": "array", "maxItems": len(weaves), "items": _object(
            segment_id={"type": "string", **({"enum": weaves} if weaves else {})}, issue_kind={"type": "string", "enum": kinds}, issue=TEXT, revised_text=TEXT)},
        quote_edits={"type": "array", "items": _object(passage_id={"type": "string", "enum": quotes}, issue_kind={"type": "string", "enum": kinds}, find=TEXT, replace=TEXT, why=TEXT)})


MEANT = ("scene_slot_missed", "scene_slot_thing_missed", "scene_slot_thing_unnoticed", *MYSTERY, *VISION)   # what the teller took wrongly, never met, or could not say how it knew
MOST_REWOVEN = 0.6   # of a connecting passage, which is nobody's own words and may need a missing step added


OFTEN = 3            # a habit of a sentence may come this many times in any story,
WORDS_FOR_ANOTHER = 400   # and once more for each stretch of this many words


def crowded_habits(scenes: list[dict], habits: Iterable[str]) -> list[dict]:
    """The habits of a sentence that come round too often in this story, with how often and where. Code only counts: which
    of them stay is for the reading. "..." and "…" are one habit."""
    plain = lambda text: text.casefold().replace("…", "...")
    segments = [x for s in scenes for x in s["segments"]]
    may = OFTEN + sum(len(x["text"].split()) for x in segments) // WORDS_FOR_ANOTHER
    return [{"habit": h, "times": times, "where": [x.get("segment_id") or x["passage_id"] for x in segments if plain(h) in plain(x["text"])]}
            for h in habits if (times := sum(plain(x["text"]).count(plain(h)) for x in segments)) > may]


def _same_words(a: str, b: str) -> bool:
    return re.findall(r"\w+", a.casefold()) == re.findall(r"\w+", b.casefold())


def _stutters(text: str) -> set[str]:
    """Words that come twice within a few words of each other."""
    words = re.findall(r"[a-z']{4,}", text.casefold())
    return {w for i, w in enumerate(words) if w in words[i + 1:i + 4]}


def polished(reply: dict, m: dict) -> tuple[dict[str, dict], list[str]]:
    """The mends that can land, by segment id, and what is wrong with the others."""
    texts = {x["id"]: x["text"] for s in m["scenes"] for x in s["segments"]}
    # What happened, what was asked and how a scene ends are never touched; an act may be told better, but only a little of it.
    protected = {x["id"] for scene in m["scenes"] for x in scene["segments"] if x.get("must_keep") or x.get("has_outcome") or x.get("went_astray") or x.get("source_kind") in ("outcome", "startle", "wondering")}
    protected.update(scene["segments"][-1]["id"] for scene in m["scenes"] if scene["segments"])
    exact = {x["id"] for scene in m["scenes"] for x in scene["segments"] if x.get("must_keep")}
    narrators = {x["id"] for scene in m["scenes"] for x in scene["segments"] if x.get("by") == "narrator"}
    done: dict[str, dict] = {}
    issues: list[str] = []
    if reply["needs_mending"] == "no":
        return done, (["Leave both lists empty when nothing needs mending."] if m.get("strict") and (reply["weave_revisions"] or reply["quote_edits"]) else [])
    if m.get("strict"):
        issues += [f"The snag for `{e.get('segment_id') or e.get('passage_id')}` was not found." for e in reply["weave_revisions"] + reply["quote_edits"]
                   if reply["snags"].get(e["issue_kind"]) != "yes"]
    for r in (r for r in reply["weave_revisions"] if r["segment_id"] in texts):
        id_, problems = r["segment_id"], _dates(f"`{r['segment_id']}`", r["revised_text"])
        if id_ in protected and r["revised_text"] != texts[id_]:
            problems.append(_labels("")("protected_beat_revision", id=id_))
        if not r["revised_text"].strip():
            problems.append(f"`{id_}` has an empty `revised_text`.")
        if crossed_over(r["revised_text"], m.get("beneath") or [], texts.values()):
            problems.append(_labels("")("mend_says_what_lay_beneath", id=id_))
        if m.get("strict"):
            change = sum(max(i2 - i1, j2 - j1) for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, texts[id_], r["revised_text"]).get_opcodes() if op != "equal")
            if change > MOST_REWOVEN * len(texts[id_]):
                problems.append(f"The mend to `{id_}` changes too much of it.")
        if id_ in done:
            problems.append(f"`{id_}` is revised more than once.")
        issues += problems
        if not problems:
            done[id_] = {"text": r["revised_text"].strip(), "issue": r["issue"]}
    for e in (e for e in reply["quote_edits"] if e["passage_id"] in texts):
        id_, find, new = e["passage_id"], e["find"], e["replace"]
        now = done.get(id_, {"text": texts[id_], "edits": []})
        changed = sum(max(len(x["find"]), len(x["replace"])) for x in [*now["edits"], e])
        only_dots = e.get("issue_kind") == "habit" and id_ not in exact and _same_words(find, new)   # not a word of it changes
        most = MOST_REWOVEN if id_ in narrators else m["most_changed"]   # its own words are touched least
        problem = (_labels("")("protected_beat_revision", id=id_) if id_ in protected and find != new and not only_dots else
                   f"“{find}” is not in `{id_}` exactly once." if not find or now["text"].count(find) != 1 else
                   _labels("")("mend_names_a_feeling", id=id_) if e.get("issue_kind") == "named_feeling" and id_ not in narrators else
                   _labels("")("mend_says_what_lay_beneath", id=id_) if crossed_over(now["text"].replace(find, new), m.get("beneath") or [], texts.values()) else
                   _labels("")("mend_stutters", id=id_) if _stutters(now["text"].replace(find, new)) - _stutters(now["text"]) else
                   f"The edits to `{id_}` change too much of it." if changed > most * len(texts[id_]) else
                   f"`{id_}` cannot be left empty." if not now["text"].replace(find, new).strip() else
                   next(iter(_dates(f"`{id_}`", new)), None))
        if problem:
            issues.append(problem)
        else:
            done[id_] = {"text": now["text"].replace(find, new), "edits": [*now["edits"], e]}
    return done, issues


# ---- title and record ----
# ---- echoes ----
# Words that carry no picture, so coming back means nothing. Anything else that keeps returning is for the reader to judge.
PLAIN_WORDS = frozenset("""about above across after again against almost along already also always another any around away back because been
before behind being below beneath beside between both came can could did does doing down each edge even ever every feel feels felt few find
first for from gave gently give goes going gone half have here hers hold holds how into itself just keep keeps last leave left less let like little long
look looks made make makes many might more most move moved moves much near nearly never next not nothing now off once one only onto open other others out over own part
past place quite rather reach right same seem seems should since slightly slow slowly small some someone something soft softly still such than that
the their them then there these they thing things this those though through together too toward towards turn turned turns two under until upon
very want wants was way were what when where which while who whole why will with within without would you your""".split())


def _root(word: str) -> str:
    """One shape for a word and its kin: heavy, heavily, heaviness."""
    for ending in ("ically", "iness", "ness", "ily", "ing", "ly", "ic", "ed", "es", "s"):
        if word.endswith(ending) and len(word) - len(ending) >= 4:
            word = word.removesuffix(ending)
            break
    return word.rstrip("eiy") if len(word.rstrip("eiy")) >= 3 else word


def _roots(text: str) -> dict[str, str]:
    """Each word that might carry a picture, by its root."""
    return {_root(w): w for w in re.findall(r"[a-z]{4,}", text.lower()) if w not in PLAIN_WORDS}


def find_echoes(scenes: list[dict], most: int = 8) -> list[dict]:
    """Describing words that come back in several passages, each later one with the text as it reads without it. Only
    candidates; a small call decides."""
    page = [{"id": x.get("segment_id") or x["passage_id"], "text": x["text"], "must_keep": x.get("must_keep", False), "joins": x.get("kind") == "weave"}
            for s in scenes for x in s["segments"]]
    words = {_root(w): w for w in vwords.returning_words()}
    often = []
    for root, word in words.items():
        has = [dict(x) for x in page if root in _roots(x["text"])]
        if own := next((i for i, x in enumerate(has) if not x["joins"]), 0):
            has.insert(0, has.pop(own))   # the creature's own first use is the one that stays, never the joining text's
        for x in has[1:]:
            x["without"] = None if x["must_keep"] else vwords.lighter(x["text"], word)
        if len(has) >= 3 and (can := sum(bool(x["without"]) for x in has[1:])):
            often.append((can, {"image": word, "passages": has}))
    return [{"group": n, **g} for n, (_, g) in enumerate(sorted(often, key=lambda x: -x[0])[:most], 1)]


def _show_echoes(t: Callable, m: dict) -> str:
    out = [t("echoes_user_intro")]
    for g in m["groups"]:
        first, *later = g["passages"]
        out.append("\n\n".join([t("echoes_group", number=g["group"], image=g["image"]), t("echoes_first", text=first["text"].strip()),
                                *[t("echoes_later", passage_id=x["id"], text=x["text"].strip(), without=x["without"]) for x in later if x["without"]]]))
    return "\n\n".join(out)


def _shape_echoes(m: dict) -> dict:
    ids = {"type": "string", "enum": list(dict.fromkeys(x["id"] for g in m["groups"] for x in g["passages"][1:] if x["without"]))}
    return _object(groups={"type": "array", "minItems": len(m["groups"]), "maxItems": len(m["groups"]), "items": _object(
        group={"type": "integer", "enum": [g["group"] for g in m["groups"]]},
        what_it_is={"type": "string", "enum": ["names_a_thing", "colours_a_moment"]},
        strongest={"type": "array", "maxItems": m["fills"]["most_kept"], "items": ids},
        loses_its_sense={"type": "array", "items": ids})})


def _check_echoes(reply: dict, m: dict) -> list[str]:
    given = [g["group"] for g in reply["groups"]]
    return [f"Group {g['group']} needs exactly one answer." for g in m["groups"] if given.count(g["group"]) != 1]


def echoes_lifted(reply: dict, m: dict) -> list[dict]:
    """The passages that let the word go, each as it now reads: all but the first, the strongest few, and any that would lose its sense."""
    first = {x["id"]: x["text"] for g in m["groups"] for x in g["passages"]}
    texts, done, said = dict(first), [], {g["group"]: g for g in reply["groups"]}
    sentences = lambda text: re.split(r"(?<=[.!?])\s+", text)
    for g in m["groups"]:
        answer = said.get(g["group"])
        if not answer or answer["what_it_is"] == "names_a_thing":
            continue
        for x in g["passages"][1:]:
            if x["without"] and x["id"] not in {*answer["strongest"], *answer["loses_its_sense"]} and (now := vwords.lighter(texts[x["id"]], g["image"])):
                was, is_now = sentences(texts[x["id"]]), sentences(now)
                if len(was) != len(is_now) or any(a != b and a not in sentences(first[x["id"]]) for a, b in zip(was, is_now)):
                    continue   # a sentence gives up one word at most: "a steady, rhythmic lick" must not end as "a lick"
                texts[x["id"]] = now
                done.append({"id": x["id"], "image": g["image"], "text": now})
    return done


# ---- paragraphs ----
TURNS = ("runs_on", "attention_moves", "someone_else_acts", "place_or_time_turns", "thought_becomes_act", "interrupted", "lands_alone")


def _show_paragraphs(t: Callable, m: dict) -> str:
    return "\n\n".join([t("paragraphs_user_intro"), *([t("paragraphs_lean", guidance=m["lean"])] if m["lean"] else []),
                        *(line for n, x in enumerate(m["passages"], 1) for line in (
                            *(_show_beneath(t, u) for u in m.get("beneath") or [] if u["where"][0] == f"passage {n}"),
                            t("paragraphs_passage", number=n, text=x.strip().replace("\n", "\n> "))))])


def _shape_paragraphs(m: dict) -> dict:
    count = len(m["passages"]) - 1
    return _object(joins={"type": "array", "minItems": count, "maxItems": count, "items": _object(
        passage={"type": "integer", "enum": list(range(2, count + 2))}, opens_with={"type": "string", "enum": list(TURNS)})})


def _check_paragraphs(reply: dict, m: dict) -> list[str]:
    given = [x["passage"] for x in reply["joins"]]
    return [f"Passage {n} needs exactly one answer." for n in range(2, len(m["passages"]) + 1) if given.count(n) != 1]


def _show_picture_find(t: Callable, m: dict) -> str:
    return t("pictures_page", page="\n\n".join("* * *" if x is None else f"**{x['number']}.** {x['text']}" for x in m["passages"]))


def _shape_picture_find(m: dict) -> dict:
    numbers = [x["number"] for x in m["passages"] if x]
    return _object(pictures={"type": "array", "maxItems": 8, "items": _object(the_thing=TEXT, shown_as=TEXT, places={
        "type": "array", "minItems": 2, "maxItems": 6, "items": _object(passage={"type": "integer", "enum": numbers}, words=TEXT)})})


def _show_picture_choose(t: Callable, m: dict) -> str:
    return "\n\n".join([t("picture_named", thing=m["thing"], shown_as=m["shown_as"]) if m["shown_as"] else t("picture_alike"), *(
        t("picture_showing" + ("_before" if x["old"] else ""), number=n, words=x["words"], text=x["text"]) for n, x in enumerate(m["showings"], 1))])


BESIDE = ("it_has_changed", "it_is_understood_anew", "said_over")


def _shape_picture_choose(m: dict) -> dict:
    count = len(m["showings"])
    showing = {"type": "integer", "enum": list(range(1, count + 1))}
    return _object(strongest=showing, others={"type": "array", "minItems": count - 1, "maxItems": count - 1, "items": _object(
        showing=showing, beside_the_strongest={"type": "string", "enum": list(BESIDE)})})


def _check_picture_choose(reply: dict, m: dict) -> list[str]:
    given = [reply["strongest"], *(x["showing"] for x in reply["others"])]
    return [f"Showing {n} needs exactly one place: the strongest, or among the others." for n in range(1, len(m["showings"]) + 1) if given.count(n) != 1]


def _show_picture_lift(t: Callable, m: dict) -> str:
    return t("picture_lift_before_ask", before=m["before"], text=m["text"]) if m.get("before") else t("picture_lift_ask", words=m["words"], text=m["text"])


def _shape_picture_lift(m: dict) -> dict:
    return _object(only_the_picture=YES_NO, passage=TEXT)


def _words(text: str) -> list[str]:
    return re.sub(r"[^a-z0-9' ]+", " ", text.lower().replace("’", "'")).split()


def only_less(before: str, after: str) -> bool:
    """Whether the words left are ones that were there, in the order they stood, with fewer of them."""
    rest = iter(_words(before))
    return len(_words(after)) < len(_words(before)) and all(w in rest for w in _words(after))


def _reads_whole(before: str, after: str) -> bool:
    """Whether what is left begins and ends as sentences do. A cut once left "is feeling the pull of a cold, thin draft."."""
    starts = lambda text: [x[0] for x in re.split(r"(?<=[.!?…])[\"”’']*\s+", text.strip()) if x]
    small = lambda text: sum(c.islower() for c in starts(text))
    return bool(after.strip()) and small(after) <= small(before) and (after.strip()[-1] in ".!?…\"”’'—" or before.strip()[-1] not in ".!?…\"”’'—")


PLAIN = frozenset("""a an the and or but of to in on at my your their its it i me they them is are was be as with into that this from for so if like
have has had not do am just out then than what how which here there i'm""".split())


def same_words(page: list[dict]) -> list[dict]:
    """Runs of words that stand in two passages: five or more, or four with three that carry something. Gemma misses these
    now and then. This only points: whether a picture is there, and which showing stays, is for the reading."""
    said, runs = [_words(x["text"]) for x in page], {}
    for i, words in enumerate(said):
        for size in range(4, 13):
            for at in range(len(words) - size + 1):
                run = tuple(words[at:at + size])
                carries = sum(w not in PLAIN for w in run)
                if carries >= 3 or size >= 5 and carries >= 2:
                    runs.setdefault(run, set()).add(i)
    out: list[tuple[tuple, set]] = []
    for run in sorted((r for r, where in runs.items() if len(where) > 1), key=lambda r: (-len(r), r)):
        if not any(runs[run] <= where and " ".join(run) in " ".join(longer) or runs[run] == where for longer, where in out):
            out.append((run, runs[run]))
    return [{"the_thing": "the words", "shown_as": f"“{' '.join(run)}”", "places": [{"passage": i + 1, "words": " ".join(run)} for i in sorted(where)]} for run, where in out]


JOLT = "my_body_did"
OMISSION_KINDS = ("a_wondering", "how_another_creature_seems", "a_mood_shaping_an_act", "a_move_or_a_change", "someone_met_or_arriving",
                  "why_something_happens")
AT_A_TIME = 24   # passages in one look: more than this and the later ones get the same answer


def _show_omissions(t: Callable, m: dict) -> str:
    return "\n\n".join([t("omissions_intro"), t("omissions_page", page=m["page"]), t("omissions_heading"),
        *(t("omissions_own" if x["by"] == "self" else "omissions_narrator", number=x["number"], text=x["text"]) for x in m["passages"])])


def _shape_omissions(m: dict) -> dict:
    numbers = [x["number"] for x in m["passages"]]
    return _object(passages={"type": "array", "minItems": len(numbers), "maxItems": len(numbers), "items": _object(
        number={"type": "integer", "enum": numbers}, what_it_holds=TEXT,
        kind={"type": "string", "enum": [*OMISSION_KINDS, "nothing_more"]}, page_already_has_it=YES_NO,
        in_voice={"type": ["string", "null"]})})


def _check_omissions(reply: dict, m: dict) -> list[str]:
    numbers = [x["number"] for x in reply["passages"]]
    issues = [f"Passage {x['number']} needs one answer." for x in m["passages"] if numbers.count(x["number"]) != 1]
    by = {x["number"]: x["by"] for x in m["passages"]}
    return issues + [f"Passage {a['number']} needs `in_voice`." for a in reply["passages"]
                     if by.get(a["number"]) == "narrator" and only_bearer(a) and not (a["in_voice"] or "").strip()]


def only_bearer(answer: dict) -> bool:
    """Whether a passage left out holds something the page has nowhere else."""
    return answer["kind"] != "nothing_more" and answer["page_already_has_it"] == "no"


def _show_ending(t: Callable, m: dict) -> str:
    out = [t("ending_intro")]
    if m["settings"]:
        out.append(t("ending_settings", text=m["settings"]))
    return "\n\n".join([*out, t("ending_scene", text=m["scene"]),
        *(t(f"ending_{x['direction']}", number=x["number"], text=x["text"], tail=x["tail"]) for x in m["options"])])


def _shape_ending(m: dict) -> dict:
    return _object(what_it_leaves=TEXT, lands=YES_NO, choice={"type": "integer", "enum": [0, *(x["number"] for x in m["options"])]},
                   what_goes_with_it=TEXT, can_be_let_go=YES_NO)


def _check_ending(reply: dict, m: dict) -> list[str]:
    return ["Where the ending already lands, `choice` is 0."] if reply["lands"] == "yes" and reply["choice"] != 0 else []


def _show_continuity(t: Callable, m: dict) -> str:
    out = [t("continuity_intro")]
    for x in m["evenings"]:
        out.append(t("continuity_evening", number=x["number"], name=x["name"], episode=x["episode"], page=x["page"]))
        if x["telling"]:
            out.append(t("continuity_telling", name=x["name"], text=x["telling"]))
        saved = [f"- {line}" for line in x["facts"]["saved_lines"]] + [
            t(f["label"], **{"name": x["name"], **{k: v for k, v in f.items() if k != "label"}}) for f in x["facts"]["facts"] if f["label"] != "scene_slot_thing_missed"]
        out.append(t("continuity_saved", text="\n".join(saved)))
    out.append(t("continuity_looks"))
    out += [t(f"continuity_{x['kind'].replace(' ', '_')}", number=x["number"], first=x["first"], second=x["second"]) for x in m["checks"]]
    return "\n\n".join(out)


def _shape_continuity(m: dict) -> dict:
    numbers = [x["number"] for x in m["checks"]]
    unsure = {"type": "string", "enum": ["yes", "no", "cannot_tell"]}
    return _object(checks={"type": "array", "minItems": len(numbers), "maxItems": len(numbers), "items": _object(
        number={"type": "integer", "enum": numbers}, what_disagrees=TEXT, contradiction=unsure, creature_notices=YES_NO,
        what_is_passed_over=TEXT, large=YES_NO, like_them=unsure)})


def _check_continuity(reply: dict, m: dict) -> list[str]:
    numbers = [x["number"] for x in reply["checks"]]
    return [f"Look {x['number']} needs one answer." for x in m["checks"] if numbers.count(x["number"]) != 1]


def _show_title(t: Callable, m: dict) -> str:
    return "\n\n".join([
        t("title_prompt"), *_show_hours(t, m), t("title_story_heading"), m["story"],
        t("title_recent_heading") + "\n" + ("\n".join(t("title_recent_item", title=x) for x in m["recent"]) or t("title_recent_none"))])


def _check_title(reply: dict, m: dict) -> list[str]:
    issues = []
    for key in ("title_one", "title_two"):
        title = reply[key].strip()
        issues.extend(_dates(key, title))
        if not title:
            issues.append(_labels("")("title_missing", field=key))
        elif not 2 <= len(title.split()) <= 5:
            issues.append(_labels("")("title_length", title=title))
        if title.casefold() in {x.casefold() for x in m["recent"]}:
            issues.append(_labels("")("title_duplicate", title=title))
    if reply["title_one"].strip().casefold() == reply["title_two"].strip().casefold():
        issues.append(_labels("")("titles_same"))
    return issues


def _show_record(t: Callable, m: dict) -> str:
    return "\n\n".join([
        t("record_user_intro"), *_show_hours(t, m), t("record_story_heading"), m["story"],
        t("record_happenings_heading") + "\n" + ("\n".join(t("record_happenings_item", **h) for h in m["happenings"]) or t("record_happenings_none"))])


def _shape_record(m: dict) -> dict:
    ids = [h["happening_id"] for h in m["happenings"]]
    return _object(happenings={"type": "array", "minItems": len(ids), "maxItems": len(ids), "items": _object(
        happening_id={"type": "string", **({"enum": ids} if ids else {})}, how_it_appeared=TEXT)}, reader_summary=TEXT)


def _check_record(reply: dict, m: dict) -> list[str]:
    given = [h["happening_id"] for h in reply["happenings"]]
    issues = [f"`{h['happening_id']}` needs exactly one entry." for h in m["happenings"] if given.count(h["happening_id"]) != 1]
    if not reply["reader_summary"].strip():
        issues.append("`reader_summary` is empty.")
    return issues + _dates("The notes", reply["reader_summary"], *(h["how_it_appeared"] for h in reply["happenings"]))


@dataclass(frozen=True)
class Call:
    show: Callable[[Callable, dict], str]
    shape: Callable[[dict], dict]
    check: Callable[[dict, dict], list[str]]
    temperature: float = 0.4   # choosing and checking; the calls that write prose run warmer


CALLS = {
    "compare": Call(_show_compare, _shape_compare, _check_compare),
    "choose": Call(_show_choose, _shape_choose, _check_choose),
    "arrange": Call(_show_arrange, _shape_arrange, _check_arrange),
    "outcomes": Call(_show_outcomes, _shape_outcomes, _check_outcomes),
    "gaps": Call(_show_gaps, _shape_gaps, _check_gaps),
    "told_twice": Call(_show_told_twice, _shape_told_twice, lambda reply, m: [], 0.3),
    "journal_new": Call(_show_journal("journal_new_ask"), _shape_journal_new, _check_journal_new, 0.3),
    "journal_where": Call(_show_journal("journal_where_ask"), _shape_journal_where, lambda reply, m: [], 0.3),
    "journal_now": Call(_show_journal_now, _shape_journal_now, _check_journal_now, 0.4),
    "who_did_it": Call(_show_who_did_it, _shape_who_did_it, lambda reply, m: [], 0.3),
    "fit_lines": Call(_show_fit_lines, _shape_fit_lines, _check_fit_lines),
    "weave": Call(_show_scene("weave_user_intro"), _shape_scene, _check_scene, 0.7),
    "coda": Call(_show_scene("coda_user_intro"), _shape_scene, _check_scene, 0.7),
    "paragraphs": Call(_show_paragraphs, _shape_paragraphs, _check_paragraphs, 0.3),
    "paragraphs_revisit": Call(_show_paragraphs, _shape_paragraphs, _check_paragraphs, 0.3),
    "echoes": Call(_show_echoes, _shape_echoes, _check_echoes),
    "picture_find": Call(_show_picture_find, _shape_picture_find, lambda reply, m: [], 0.3),
    "picture_choose": Call(_show_picture_choose, _shape_picture_choose, _check_picture_choose, 0.3),
    "picture_lift": Call(_show_picture_lift, _shape_picture_lift, lambda reply, m: [], 0.3),
    "omissions": Call(_show_omissions, _shape_omissions, _check_omissions),
    "ending": Call(_show_ending, _shape_ending, _check_ending),
    "continuity": Call(_show_continuity, _shape_continuity, _check_continuity),
    "polish": Call(_show_polish, _shape_polish, lambda reply, m: polished(reply, m)[1]),
    "title": Call(_show_title, lambda m: _object(title_one=TEXT, title_two=TEXT), _check_title, 0.7),
    "record": Call(_show_record, _shape_record, _check_record),
}


# ---- Asking again for only the broken pieces ----
# Each of these gives the smaller form for what is broken, and how its answer joins what is kept. With None for the
# form, code has settled it and nothing is asked. None alone: the trouble is not in any one piece, so all is asked again.
IN_PIECES = {"choose", "arrange", "outcomes", "gaps", "fit_lines", "journal_new", "weave", "coda", "polish", "paragraphs",
             "paragraphs_revisit", "echoes", "picture_choose", "omissions", "continuity", "title", "record"}


def _row_mend(reply: dict, schema: dict, field: str, key: str, wanted: list, bad=None):
    """Keep single usable rows and ask again for the others under their original numbers."""
    rows = reply[field]
    kept = [r for r in rows if r[key] in wanted and sum(x[key] == r[key] for x in rows) == 1
            and not (bad and bad(r))]
    missing = [n for n in wanted if n not in {r[key] for r in kept}]
    if not missing and all(r[key] in wanted for r in rows):
        return None
    if not missing:
        return None, lambda answer: {**reply, field: kept}
    shape = copy.deepcopy(schema["properties"][field])
    shape["minItems"] = shape["maxItems"] = len(missing)
    shape["items"]["properties"][key]["enum"] = missing
    return _object(**{field: shape}), lambda answer: {**reply, field: sorted(kept + answer[field], key=lambda r: wanted.index(r[key]))}


def _mend_polish(reply: dict, m: dict, schema: dict):
    """Keep mends that land in order, including earlier edits to the same passage."""
    kept = {**reply, "weave_revisions": [], "quote_edits": []}
    refused = {"weave_revisions": set(), "quote_edits": set()}
    for field, key in (("weave_revisions", "segment_id"), ("quote_edits", "passage_id")):
        for row in reply[field]:
            if field == "weave_revisions" and any(row[key] == k[key] for k in kept[field]):
                continue   # the first good revision of a passage stands
            proposed = {**kept, field: [*kept[field], row]}
            missing_snag = m.get("strict") and reply["snags"].get(row["issue_kind"]) != "yes"
            if missing_snag or polished(proposed, m)[1]:
                refused[field].add(row[key])
            else:
                kept = proposed
    if not any(refused.values()):
        return None, lambda answer: kept
    fields = {}
    for field, key in (("weave_revisions", "segment_id"), ("quote_edits", "passage_id")):
        shape = copy.deepcopy(schema["properties"][field])
        shape["items"]["properties"][key]["enum"] = sorted(refused[field])
        if refused[field]:
            fields[field] = shape
    def join(answer):
        answer = {"weave_revisions": [], "quote_edits": [], **answer}
        revisions = {r["segment_id"] for r in kept["weave_revisions"]}
        edits = {(r["passage_id"], r["find"]) for r in kept["quote_edits"]}
        return {**kept,
                "weave_revisions": kept["weave_revisions"] + [r for r in answer["weave_revisions"] if r["segment_id"] in refused["weave_revisions"] and r["segment_id"] not in revisions],
                "quote_edits": kept["quote_edits"] + [r for r in answer["quote_edits"] if r["passage_id"] in refused["quote_edits"] and (r["passage_id"], r["find"]) not in edits]}
    return _object(**fields), join


def _mend_arrange(reply: dict, m: dict, schema: dict):
    """Settle empty scenes and conflicting wonderings, then ask where the rest goes."""
    settled = copy.deepcopy(reply)
    items = {x["id"]: x for mo in m["moments"] for x in mo["items"]}
    moments_by_id = {x["id"]: mo["moment"] for mo in m["moments"] for x in mo["items"]}
    wrong, correctly_placed = set(), set()
    for scene in settled["scenes"]:
        wrong.update(i for i in scene["placed_ids"] if items[i]["tense"] != scene["tense"])
        correctly_placed.update(i for i in scene["placed_ids"] if items[i]["tense"] == scene["tense"])
    for scene in settled["scenes"]:
        scene["placed_ids"] = [i for i in scene["placed_ids"] if items[i]["tense"] == scene["tense"]]
    wrong -= correctly_placed
    seen = {i for s in settled["scenes"] for i in [*s["placed_ids"], *s["fold_in_ids"]]}
    if "wonderings_let_go" in settled:
        settled["wonderings_let_go"] = [x for x in settled["wonderings_let_go"] if x["id"] not in seen]
    missing = {x["id"] for x in items.values() if x.get("must_keep") and not any(x["id"] in s["placed_ids"] for s in settled["scenes"])}
    required = wrong | missing
    for mo in m["moments"]:
        if mo["items"] and not any(x["id"] in seen for x in mo["items"]):
            missing.update(x["id"] for x in mo["items"] if x["placeable"] or x["by"] == "narrator")
    wanted = wrong | missing
    for scene in settled["scenes"]:
        scene["fold_in_ids"] = [i for i in scene["fold_in_ids"] if i not in missing]
    numbered = [(n, s) for n, s in enumerate(settled["scenes"], 1) if s["placed_ids"] or s["fold_in_ids"]]
    if not numbered or len(numbered) > m["most_scenes"]:
        return None
    if not wanted:
        return None, lambda answer: {**settled, "scenes": [s for _, s in numbered]}
    choices = [n for n, _ in numbered]
    if len(numbered) < m["most_scenes"]:
        choices.insert(0, 0)
    elif {items[i]["tense"] for i in required if items[i]["placeable"]} - {s["tense"] for _, s in numbered}:
        return None   # no scene is in its tense, and there is no room for another
    row = _object(id={"type": "string", "enum": sorted(wanted)}, scene={"type": "integer", "enum": choices})
    shape = _object(placements={"type": "array", "minItems": max(1, len(required)), "maxItems": len(wanted), "items": row})
    def join(answer):
        ids = [p["id"] for p in answer["placements"] if p["id"] in wanted]
        new_groups = {(moments_by_id[p["id"]], items[p["id"]]["tense"]) for p in answer["placements"] if p["id"] in wanted and p["scene"] == 0}
        if len(ids) != len(set(ids)) or not required <= set(ids) or len(numbered) + len(new_groups) > m["most_scenes"]:
            return reply
        scenes = {n: copy.deepcopy(s) for n, s in numbered}
        new = {}
        for placement in answer["placements"]:
            id_, number = placement["id"], placement["scene"]
            if id_ not in wanted:
                continue
            item = items[id_]
            if number == 0:
                key = (moments_by_id[id_], item["tense"])
                scene = new.setdefault(key, {"tense": item["tense"], "shape": "full_scene", "placed_ids": [], "fold_in_ids": []})
            else:
                scene = scenes[number]
            field = "placed_ids" if item["placeable"] else "fold_in_ids"
            scene[field].append(id_)
        order = {i: n for n, i in enumerate(items)}
        result = list(scenes.values())
        for scene in sorted(new.values(), key=lambda s: min(order[i] for i in s["placed_ids"] + s["fold_in_ids"])):
            at = min(order[i] for i in scene["placed_ids"] + scene["fold_in_ids"])
            index = next((n for n, s in enumerate(result) if min(order[i] for i in s["placed_ids"] + s["fold_in_ids"]) > at), len(result))
            result.insert(index, scene)
        let_go = {"wonderings_let_go": [x for x in settled["wonderings_let_go"] if x["id"] not in ids]} if "wonderings_let_go" in settled else {}
        return {**settled, **let_go, "scenes": result}
    return shape, join


def _mend(kind: str, reply: dict, m: dict, schema: dict):
    rows = {
        "choose": ("moments", "moment", "moments"),
        "outcomes": ("outcomes", "outcome", "outcomes"),
        "gaps": ("gaps", "gap", "gaps"),
        "fit_lines": ("lines", "line", "lines"),
        "omissions": ("passages", "number", "passages"),
        "continuity": ("checks", "number", "checks"),
        "echoes": ("groups", "group", "groups"),
        "paragraphs": ("joins", "passage", None),
        "paragraphs_revisit": ("joins", "passage", None),
        "picture_choose": ("others", "showing", None),
    }
    if kind in rows:
        field, key, source = rows[kind]
        if source:
            wanted = [x[key] for x in m[source]]
        elif kind == "picture_choose":
            wanted = [n for n in range(1, len(m["showings"]) + 1) if n != reply["strongest"]]
        else:
            wanted = list(range(2, len(m["passages"]) + 1))
        bad = None
        if kind == "fit_lines":
            lines = {x["line"]: x for x in m["lines"]}
            bad = lambda r: bool(_line_issue({"lines": [r]}, r["line"], lines[r["line"]]))
        elif kind == "omissions":
            passages = {x["number"]: x for x in m["passages"]}
            bad = lambda r: passages[r["number"]]["by"] == "narrator" and only_bearer(r) and not (r["in_voice"] or "").strip()
        return _row_mend(reply, schema, field, key, wanted, bad)
    if kind in ("weave", "coda", "title"):
        if kind == "title":
            def invalid(key):
                title = reply[key].strip()
                return bool(_dates(key, title) or not 2 <= len(title.split()) <= 5 or title.casefold() in {x.casefold() for x in m["recent"]})
            broken = [k for k in ("title_one", "title_two") if invalid(k)]
            if reply["title_one"].strip().casefold() == reply["title_two"].strip().casefold() and "title_two" not in broken:
                broken.append("title_two")
        else:
            broken = [s["slot"] for s in _slot_names(m) if _check_scene({s["slot"]: reply[s["slot"]]}, {**m, "parts": [s]})]
        if not broken:
            return None
        return _object(**{k: schema["properties"][k] for k in broken}), lambda answer: {**reply, **{k: answer[k] for k in broken}}
    if kind == "journal_new":
        said = _bare(m["text"])
        kept = [x for x in reply["things"] if _bare(x["words"]) and _bare(x["words"]) in said]
        shape = copy.deepcopy(schema["properties"]["things"])
        shape["minItems"], shape["maxItems"] = 0, max(1, shape["maxItems"] - len(kept))   # a thing may simply go
        return _object(things=shape), lambda answer: {**reply, "things": kept + [x for x in answer["things"]
            if not any(x["words"] == k["words"] or x["thing"] == k["thing"] for k in kept)]}
    if kind == "record":
        wanted = [x["happening_id"] for x in m["happenings"]]
        rows = _row_mend(reply, schema, "happenings", "happening_id", wanted,
                         lambda row: bool(_dates("The notes", row["how_it_appeared"])))
        summary = not reply["reader_summary"].strip() or bool(_dates("The notes", reply["reader_summary"]))
        if not rows and not summary:
            return None
        fields = dict(rows[0]["properties"]) if rows and rows[0] else {}
        if summary:
            fields["reader_summary"] = schema["properties"]["reader_summary"]
        def join(answer):
            result = rows[1](answer) if rows else dict(reply)
            if summary:
                result["reader_summary"] = answer["reader_summary"]
            return result
        return _object(**fields) if fields else None, join
    if kind == "polish":
        return _mend_polish(reply, m, schema)
    if kind == "arrange":
        return _mend_arrange(reply, m, schema)
    return None


SCENES_A_NIGHT = 3
BROKEN = "The reply broke off, or did not come as the JSON asked for."


# ============================================================================
# Sending a call
# ============================================================================

@dataclass(frozen=True)
class Teller:
    """Whose story it is, and the world files that say who they are."""
    resident: str
    name: str
    mode: str
    worldbuilding: Path
    story: Path

    @property
    def character(self) -> dict:
        path = self.worldbuilding / "characters" / f"{self.resident}.toml"
        return tomllib.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def _labels(name: str, override: Path | None = None, *, gathers: bool = False) -> Callable:
    """Fills a [storyteller] line of block-text.toml, or of `override` where that file has it."""
    all_text = vctx.load_block_text()
    text = all_text["storyteller"]
    if gathers:
        text = {**text, **all_text.get("gathers", {}).get("storyteller", {})}
    if override:
        text = {**text, **tomllib.loads(override.read_text(encoding="utf-8"))["storyteller"]}
    ctx = {"block_text": {"storyteller": text}, "block_text_used": set()}
    return lambda key, **values: vctx._t(ctx, f"storyteller.{key}", **{"name": vctx.display_name(name), **values})


def _prompt_text(path: Path, name: str) -> str:
    return vctx.fill_placeholders(path.read_text(encoding="utf-8").strip(), {"{name}": vctx.display_name(name)})


def _reworded(blocks: list[dict], name: str, folder: Path) -> list[dict]:
    """The system prompt's blocks, with each one `folder` has a file for (by the same file name) taken from there."""
    return [{**b, "text": _prompt_text(folder / b["file"], name), "from": str(folder)}
            if b["file"] and (folder / b["file"]).is_file() else b for b in blocks]


def _check_prompts_folder(folder: Path | None) -> None:
    if folder and not any(Path(folder).glob("storyteller-*.md")):
        raise ValueError(f"No storyteller-*.md in {folder}")


def _messages(blocks: list[dict], user: str) -> list[dict[str, str]]:
    return [{"role": "system", "content": "\n\n".join(b["text"] for b in blocks)}, {"role": "user", "content": user}]


def _read_reply(response: dict, schema: dict) -> dict | None:
    if response.get("done_reason") == "length":
        return None
    try:
        reply = json.loads(vcurrents._content(response))
    except ValueError:
        return None
    return None if vgrowth.validate_schema(reply, schema) else reply


def _read_mend(response: dict, schema: dict) -> dict | None:
    """Read the requested pieces, ignoring pieces already kept."""
    if response.get("done_reason") == "length":
        return None
    try:
        answer = json.loads(vcurrents._content(response))
    except ValueError:
        return None
    if not isinstance(answer, dict):
        return None
    answer = {k: v for k, v in answer.items() if k in schema["properties"]}
    for key, shape in schema["properties"].items():
        if isinstance(answer.get(key), list):
            props = shape.get("items", {}).get("properties", {})
            identity = next((k for k in ("moment", "outcome", "gap", "line", "number", "group", "passage", "showing", "happening_id", "segment_id", "passage_id", "id")
                             if "enum" in props.get(k, {})), None)
            if identity:
                allowed = props[identity]["enum"]
                answer[key] = [x for x in answer[key] if not isinstance(x, dict) or x.get(identity) in allowed]
    return None if vgrowth.validate_schema(answer, schema) else answer


class Stopped(RuntimeError):
    """A call the story cannot do without had no usable answer, even after its retry."""


class CutOff(Stopped):
    """The model could not be reached. No step may be skipped for it: the next call would only wait as long again."""


class Calls:
    """Sends each call, at most twice, and saves its exact input, schema and every raw reply as it arrives."""

    def __init__(self, caller: Callable, out: Path, prompts: Path | None = None, reuse: Path | None = None, embedder=None, dry_run: bool = False):
        self.caller, self.out, self.prompts, self.log = caller, out, prompts, []
        self.embedder, self.dry_run = embedder, dry_run
        # Replies saved by another telling, by their exact input: a call that has not changed is not sent again.
        self.saved = {self._key(_read_json(p)["messages"], _read_json(p.with_name(p.name.replace("-material", "-schema")))): p.with_name(p.name.replace("-material", "-reply"))
                      for p in sorted(reuse.glob("*-material.json"))} if reuse else {}

    @staticmethod
    def _key(messages: list[dict], schema: dict) -> str:
        return json.dumps([messages, schema], ensure_ascii=False, sort_keys=True)

    def ask(self, name: str, kind: str, teller: Teller, material: dict) -> dict[str, Any]:
        """`name` names the files. Returns `replies` (those of the right shape, the latest last) and the `issues`
        left in the latest; none means it can be used whole."""
        character = tomllib.loads((teller.worldbuilding / "characters" / f"{teller.resident}.toml").read_text(encoding="utf-8"))
        gathers = (character.get("self") or {}).get("where_the_i_lives") == vctx.venus_sheets.GATHERS
        call, t = CALLS[kind], _labels(teller.name, gathers=gathers)
        prompt = vctx.assemble_context(f"storyteller.{kind}", resident_id=teller.resident, perspective_mode=teller.mode,
                                       worldbuilding=teller.worldbuilding, story_dir=teller.story, scene_places=material.get("places"))
        blocks = [{"id": b.block_id, "file": Path(b.source).name if b.kind == "file" else None, "text": b.text, "from": "prompts/"}
                  for b in prompt.blocks]
        if material.get("fills"):
            blocks = [{**b, "text": vctx.fill_placeholders(b["text"], {f"{{{k}}}": str(v) for k, v in material["fills"].items()})} for b in blocks]
        if self.prompts:
            blocks = _reworded(blocks, teller.name, self.prompts)
        return self.ask_prepared(name, kind, material, call, t, blocks, {"name": teller.name, "gathers": gathers})

    def ask_prepared(self, name: str, kind: str, material: dict, call: Call, t: Callable,
                     blocks: list[dict], details: dict | None = None) -> dict[str, Any]:
        """Send a prepared call through the same saving, validation and retry path."""
        schema, first = call.shape(material), _messages(blocks, call.show(t, material))
        base = self.out / f"{len(self.log) + 1:02d}-{name}"
        entry = {"name": name, "kind": kind, "file": base.name, "replies": [], "issues": [], "first_issues": []}
        self.log.append(entry)
        vchron._write_json(base.with_name(base.name + "-schema.json"), schema)
        vchron._write_json(base.with_name(base.name + "-material.json"), {
            "kind": kind, **(details or {}), "temperature": call.temperature, "blocks": blocks, "material": material, "messages": first})
        messages, raw, retry_schema, join = first, [], schema, None
        saved = self.saved.get(self._key(first, schema))
        before = _read_json(saved) if saved and saved.exists() else []
        entry["reused"] = bool(before)
        for attempt in ("", "-retry"):
            vchron._atomic_write_text(base.with_name(f"{base.name}{attempt}-input.txt"), vcurrents.model_input_text(messages))
            try:
                if before and attempt and join and _read_mend(before[0], retry_schema) is None:
                    before.clear()   # what an older telling saved does not answer this
                raw.append(before.pop(0) if before else self.caller({"name": name, "kind": kind, "material": material}, messages, retry_schema, call.temperature))
            except Exception as exc:
                entry["issues"] = [f"The call did not finish: {exc}"]
                if vcurrents.was_cut_off(exc):
                    raise CutOff(f"The model could not be reached during `{base.name}`: {type(exc).__name__}: {exc}") from exc
                break
            vchron._write_json(base.with_name(base.name + "-reply.json"), raw)
            reply = _read_mend(raw[-1], retry_schema) if join else _read_reply(raw[-1], retry_schema)
            if reply is None and not attempt and kind in IN_PIECES:
                # A missing or repeated row can violate the form's count while still naming the trouble.
                loose = copy.deepcopy(schema)
                for prop in loose.get("properties", {}).values():
                    if prop.get("type") == "array":
                        prop.pop("minItems", None)
                        prop.pop("maxItems", None)
                reply = _read_reply(raw[-1], loose)
            if reply is not None and join:
                reply = join(reply)
            issues = [BROKEN] if reply is None else call.check(reply, material)
            if reply is not None and not issues and not join and vgrowth.validate_schema(reply, schema):
                reply, issues = None, [BROKEN]
            mend = _mend(kind, reply, material, schema) if issues and issues != [BROKEN] and not attempt and kind in IN_PIECES else None
            if mend and mend[0] is None:   # code could settle it
                entry["first_issues"], reply = issues, mend[1](None)
                issues, mend = call.check(reply, material), None
            if reply is not None:
                entry["replies"].append(reply)
            entry["issues"] = issues
            if not issues:
                break
            entry["first_issues"] = entry["first_issues"] or issues
            if mend:
                retry_schema, join = mend
            elif not attempt and reply is not None and kind in IN_PIECES:
                entry["asked_for_all"] = True
            prompt = t(f"only_{kind}", issues="\n".join(f"- {i}" for i in issues)) + "\n" + t("kept_rest") if mend else t(f"retry_{kind}", issues="\n".join(f"- {i}" for i in issues))
            messages = [*first, *([{"role": "assistant", "content": vcurrents._content(raw[-1])}] if reply is not None else []),
                        {"role": "user", "content": prompt}]
        return entry

    def must(self, name: str, kind: str, teller: Teller, material: dict) -> dict:
        entry = self.ask(name, kind, teller, material)
        if entry["issues"]:
            self.stop(entry)
        return entry["replies"][-1]

    @staticmethod
    def stop(entry: dict) -> None:
        raise Stopped(f"`{entry['file']}` had no usable answer after its retry:\n" + "\n".join(f"- {i}" for i in entry["issues"]))


# ============================================================================
# The steps
# ============================================================================

def _compare(calls: Calls, teller: Teller, told: list[dict], shared: list[dict], others: OtherAccounts, names: dict[int, str],
             shown: dict[int, set[str]], tag: str) -> tuple[dict[int, dict], list[dict]]:
    """For each moment readers have met: whether this side of it differs, and in which of this resident's passages.
    This is the only step that is handed `others`. What it says in words comes back apart, for the review page."""
    met: dict[int, dict] = {}
    review = []
    for share in shared:
        own = set(share["own_passage_ids"])
        for mo in told:
            mine = [x for x in mo["items"] if x["id"] in own]
            keys = {x[k] for x in mine for k in ("happening_id", "exchange_id")} - {None}
            theirs = [x for x in others.by_installment[share["installment"]] if x["by"] == "self" and {x["happening_id"], x["exchange_id"]} & keys]
            # Their whole account of the same moment if readers saw any of it; or else what readers saw of it at another time.
            here = [x for x in theirs if _moment_key(x) == _moment_key(mo["items"][0])]
            seen = [x for x in theirs if x["id"] in shown[share["installment"]]]
            theirs = here if any(x in seen for x in here) else seen
            if not mine or not theirs:
                continue
            passages = [{"letter": chr(65 + i), "text": x["text"].strip()} for i, x in enumerate(mine)]
            lines = [x for x in mo["items"] if x["by"] == "narrator" and x["kind"] in CHOOSE_LINES and not _nameless(x)]
            entry = calls.ask(f"compare{tag}-moment-{mo['moment']}-story-{share['installment']}", "compare", teller, {
                "other_name": vctx.display_name(names[share["installment"]]), "theirs": [x["text"].strip() for x in theirs], "passages": passages,
                "visible": [{"number": n, "text": x["text"].strip()} for n, x in enumerate(lines, 1)]})
            usable = entry["replies"][-1] if not entry["issues"] else {"comparison": "differ", "showing_passages": [p["letter"] for p in passages], "what_differs": None, "known_again_by": None}
            ids = [x["id"] for x, p in zip(mine, passages) if p["letter"] in usable["showing_passages"]]
            before = met.get(mo["moment"], {"as": "differ", "ids": []})
            same = "same" in (before["as"], "same" if usable["comparison"] == "much_the_same" else "")
            known = lines[usable["known_again_by"] - 1]["id"] if usable["known_again_by"] else before.get("known_again_by")
            met[mo["moment"]] = {"as": "same" if same else "differ", "ids": [] if same else [*before["ids"], *(i for i in ids if i not in before["ids"])], "known_again_by": known}
            review.append({"moment": mo["moment"], "installment": share["installment"], "comparison": usable["comparison"],
                           "passages": ids, "what_differs": usable["what_differs"], "known_again_by": known})
    return met, review


FIRST_TIME = ("choose_mark_new", "choose_mark_new_place")   # a reader needs these, so the moment stays


def _has_a_name(place: str) -> bool:
    """A stretch come upon by wandering is known only by the words that led there. Every one would count as new."""
    text = vctx.load_block_text()
    unnamed = [table["round"][k].split("{")[0] for table in (text, text["gathers"]) for k in ("where_wandered", "where_unfamiliar")]
    return not any(place.startswith(x) for x in unnamed)


def _few_words(text: str, most: int = 7) -> str:
    """Enough of a passage to point at it. The whole sentence is in the moment already, worn words and all."""
    words = text.strip().split()
    return " ".join(words[:most]).rstrip(" .,;:—") + ("…" if len(words) > most else "")


def strong_moments(told: list[dict], nights: dict[int, dict], met_before: dict[str, dict]) -> dict[int, list[dict]]:
    """What code can see of why a moment may matter, by moment: somebody or somewhere readers have not met, a sudden jolt,
    and a thing that comes back in another moment. Said to the chooser; what is new to readers also keeps its moment."""
    marks: dict[int, list[dict]] = {mo["moment"]: [] for mo in told}
    seen, at = set(), {}
    for mo in told:
        names = nights[mo["episode"]].get("names") or {}
        here = [(p, p, "_place") for p in dict.fromkeys(x["place"] for x in mo["items"] if x.get("place")) if _has_a_name(p)]
        here += [(r, vctx.display_name(names.get(r, r)), "") for r in dict.fromkeys(r for x in mo["items"] for r in sorted(_company(x))) if r != nights[mo["episode"]].get("resident")]
        for key, name, kind in here:
            if key not in seen and (known := how_known(met_before, key)) in ("new", "new_here"):
                marks[mo["moment"]].append({"label": f"choose_mark_{known}{kind}", "who": name})
            seen.add(key)
        if any(x["kind"] == "startle" for x in mo["items"]):
            marks[mo["moment"]].append({"label": "choose_mark_jolt"})
        for key, text in _things_in(mo["items"], nights):
            at.setdefault(key, []).append((mo["moment"], text))
    for found in at.values():
        for number, text in found if len(found) > 1 else []:
            others = [str(n) for n, _ in found if n != number]
            marks[number].append({"label": "choose_mark_returns", "text": _few_words(text), "moments": " and ".join(x for x in (", ".join(others[:-1]), others[-1]) if x)})
    return marks


def _choose_material(told: list[dict], nights: dict[int, dict], met: dict[int, dict], older: list[dict], opened: bool,
                     marks: dict[int, list[dict]] | None = None) -> dict:
    def line(x: dict) -> dict:
        if x["by"] == "self":
            label = ("choose_gathering_line" if x.get("gathering") else "choose_own_part_line" if x.get("own_box") and x.get("part") else "choose_own_box_line" if x.get("own_box") else {"wondering": "choose_wondered_line", "thought": "choose_thought_line"}.get(x["kind"])) or {"lingers": "choose_lingers_line", "impression": "choose_impression_line", "signal": "choose_signal_line"}.get(x.get("journal_part")) or ("choose_attempt_went_other_line" if x.get("went_another_way") else "choose_own_words_about_line" if x.get("about") else "choose_own_words_line")
        else:
            label = CHOOSE_LINES.get(x["kind"], "choose_reached_senses_line")
        return {"label": label, "text": x["text"].strip(), "companion": _about(x) or nights[x["episode"]]["names"].get(x.get("who"), ""), "kind": x["kind"], "part": x.get("part", "")}

    def index(night: dict) -> dict:
        places = [p for x in night["items"] if (p := x["place"])]
        note = next((x["text"].strip() for x in night["items"] if x["id"].endswith("-j-lingers")), "")
        return {"episode": night["episode"], "places": ", then ".join(dict.fromkeys(places)) or NO_PLACE, "note": note}

    def lines(mo: dict) -> list[dict]:
        result = [line(x) for x in mo["items"]]
        facts = []
        for x in mo["items"]:
            for fact in x.get("facts", []):
                if fact not in facts:
                    facts.append(fact)
        result += facts
        rounds = {x["round"] for x in mo["items"] if x.get("round") is not None}
        questions = [q for r in rounds for q in nights[mo["episode"]].get("round_views", {}).get(r, [])]
        # Continuing views are the night's record of the resident's unanswered
        # questions, not a quotation of words the resident wrote.
        if mo is next((m for m in reversed(told) if m["episode"] == mo["episode"]), None):
            earlier = {q for values in nights[mo["episode"]].get("round_views", {}).values() for q in values}
            questions += [v["what_remains_open"] for v in nights[mo["episode"]].get("views", [])
                          if v.get("what_remains_open") and v["what_remains_open"] not in earlier]
        result += [{"label": "choose_wondering_line", "text": q, "companion": ""} for q in dict.fromkeys(questions)]
        return result

    return {"opened": opened, "older": [index(n) for n in older], "moments": [
        {**{k: mo[k] for k in ("moment", "episode", "part", "place")}, "met": met.get(mo["moment"], {}).get("as"), "marks": (marks or {}).get(mo["moment"], []),
         "sky": " — ".join(sky) if mo["opens_night"] and (sky := sky_lines(nights[mo["episode"]])) else None,
         "lines": lines(mo), "beneath": _under_a_moment(mo, nights)} for mo in told]}


def _under_a_moment(mo: dict, nights: dict[int, dict]) -> list[dict]:
    """What the moment's own lines do not show already: a habit, something taken its own way, how it was to be told."""
    return beneath(((f"Moment {mo['moment']}", x) for x in mo["items"]), nights, only=("habit", "own_way", "notes"))


def _choose(calls: Calls, teller: Teller, told: list[dict], nights: dict[int, dict], older: list[dict], met: dict[int, dict],
            most_lookups: int, tag: str, met_before: dict[str, dict] | None = None) -> list[dict]:
    """Every moment with `keep` and `why`, those of any older night that was asked for included, in order of nights.
    A moment without a usable decision is kept."""
    closed, batch, out, lookups = {n["episode"]: n for n in older}, told, [], 0
    while True:
        offered = list(closed.values()) if lookups < most_lookups else []
        marks = strong_moments(batch, nights, met_before) if met_before is not None else {}
        first = {n for n, found in marks.items() if any(x["label"] in FIRST_TIME for x in found)}
        entry = calls.ask(f"choose{tag}" + (f"-older-{lookups}" if lookups else ""), "choose", teller,
                          _choose_material(batch, nights, met, offered, opened=lookups > 0, marks=marks))
        decided = {x["moment"]: x for reply in entry["replies"] for x in reply["moments"]}
        batch = [{**mo, "keep": "yes" if mo["moment"] in first or any(x.get("must_keep") for x in mo["items"]) else decided.get(mo["moment"], {}).get("keep", "yes"),
                  "why": decided.get(mo["moment"], {}).get("why", "No usable decision, so it is kept.")} for mo in batch]
        if not lookups and all(mo["keep"] == "no" for mo in batch):
            batch = [{**mo, "keep": "yes", "why": f"Kept, because everything was marked no. {mo['why']}"} for mo in batch]
        out += batch
        wanted = sorted({e for e in (entry["replies"][-1]["open_older_nights"] if entry["replies"] else []) if e in closed}) if offered else []
        if not wanted:
            return sorted(out, key=lambda mo: (mo["episode"], mo["moment"]))
        lookups += 1
        batch = moments([closed.pop(e) for e in wanted], first=len(out) + 1)


def _in_order(reply: dict, m: dict) -> dict:
    """The same scenes with every passage once, in the order of the evening. That order is known, so a slip in it is put
    right here: a passage set down too late joins the scene that holds its neighbours."""
    at = {x["id"]: i for i, x in enumerate(x for mo in m["moments"] for x in mo["items"])}
    when = lambda i: at.get(i, len(at))
    scenes, had, last = [], set(), -1
    for s in reply["scenes"]:
        placed = sorted(dict.fromkeys(i for i in s["placed_ids"] if i not in had), key=when)
        for i in [i for i in placed if when(i) < last]:
            home = next((x for x in scenes if x["placed_ids"] and when(x["placed_ids"][-1]) > when(i)), scenes[-1])
            home["placed_ids"] = sorted([*home["placed_ids"], i], key=when)
            placed.remove(i)
            had.add(i)
        had |= set(placed)
        last = max([last, *(when(i) for i in placed)])
        scenes.append({**s, "placed_ids": placed})
    folded: set[str] = set()
    for s in scenes:
        s["fold_in_ids"] = [i for i in dict.fromkeys(s["fold_in_ids"]) if i not in had | folded]
        folded |= set(s["fold_in_ids"])
    scenes = [s for s in scenes if s["placed_ids"] or s["fold_in_ids"]]
    return {**reply, "scenes": scenes}


def _with_every_moment(reply: dict, m: dict) -> dict:
    """The arrangement, with each kept moment that reached no scene given one of its own, in order. The last resort
    after a retry: a moment left out should not cost the whole installment."""
    at = {x["id"]: i for i, x in enumerate(x for mo in m["moments"] for x in mo["items"])}
    seen, scenes = {i for s in reply["scenes"] for i in [*s["placed_ids"], *s["fold_in_ids"]]}, list(reply["scenes"])
    for mo in m["moments"]:
        if any(x["id"] in seen for x in mo["items"]):
            continue
        tense = next((x["tense"] for x in mo["items"] if x["placeable"] and x["by"] == "self"), "present")
        placed = [x["id"] for x in mo["items"] if x["placeable"] and x["by"] == "self" and x["tense"] == tense]
        folded = [x["id"] for x in mo["items"] if x["by"] == "narrator"]
        if placed or folded:
            scenes.append({"tense": tense, "shape": "full_scene", "placed_ids": placed, "fold_in_ids": folded})
    return {**reply, "scenes": sorted(scenes, key=lambda s: min((at[i] for i in s["placed_ids"] or s["fold_in_ids"]), default=-1))}


def _arrange(calls: Calls, teller: Teller, kept: list[dict], met: dict[int, dict], most_scenes: int, tag: str, journal_ending: str | None = None,
             met_before: dict | None = None, nights: dict[int, dict] | None = None, recent_openings: list[str] | None = None) -> list[dict]:
    def label(x: dict) -> str:
        if x["by"] == "self":
            special = ("arrange_gathering_line" if x.get("gathering") else "arrange_own_part_line" if x.get("own_box") and x.get("part") else "arrange_own_box_line" if x.get("own_box") else "arrange_want_line" if x.get("wants") else {"wondering": "arrange_wondered_line", "thought": "arrange_thought_line"}.get(x["kind"]))
            if special:
                return special
            return {"lingers": "arrange_lingers_line", "impression": "arrange_impression_line", "signal": "arrange_signal_line"}.get(x.get("journal_part")) or ("arrange_passage_attempt_other" if x.get("went_another_way") else f"arrange_passage_{x['tense']}" + ("_about" if x.get("about") else ""))
        return "arrange_narrator_placeable" if _placeable(x) else "arrange_narrator_fold_only"

    def readers(mo: dict) -> list[dict]:
        if met_before is None:
            return []
        night = (nights or {}).get(mo["episode"], {})
        names = night.get("names") or {}
        people = sorted({r for x in mo["items"] for r in (x.get("nearby") or [])} - ({teller.resident} if teller else set()))
        things = _things_in(mo["items"], nights or {})
        entries = ([(mo["place"], mo["place"])] if mo["place"] != NO_PLACE else []) + [(r, names.get(r, r)) for r in people]
        entries += [(key, _labels(teller.name if teller else "")("scene_readers_thing", text=text)) for key, text in things]
        return _reader_notes(met_before, entries)

    material = {"recent_openings": recent_openings or [], "most_scenes": most_scenes, "for_arranging": ((teller.character if teller else {}).get("storytelling") or {}).get("for_arranging"), "journal_ending": journal_ending if any(mo["part"] == JOURNAL for mo in kept) else None, "moments": [
        {**{k: mo[k] for k in ("moment", "episode", "part", "place")}, "met": met.get(mo["moment"], {}).get("as"),
         "differs_in": met.get(mo["moment"], {}).get("ids", []),
         "readers": readers(mo), "beneath": _under_a_moment(mo, nights or {}),
         "items": [{"id": x["id"], "text": x["text"].strip(), "by": x["by"], "tense": x["tense"], "placeable": _placeable(x), "label": label(x), "about": _about(x), "kind": x["kind"], "journal": x["kind"] == "journal", "part": x.get("part", ""), "must_keep": x.get("must_keep", False)}
                   for x in mo["items"] if x["kind"] not in NEVER_OPENS_A_SLOT and not _nameless(x)]} for mo in kept]}
    entry = calls.ask(f"arrange{tag}", "arrange", teller, material)
    reply = _with_every_moment(entry["replies"][-1], material) if entry["issues"] and entry["replies"] and most_scenes > 1 else None
    if entry["issues"] and (reply is None or _check_arrange(reply, material)):
        calls.stop(entry)
    reply = _in_order(reply or entry["replies"][-1], material)
    let_go = {x["id"]: x["why"] for x in reply.get("wonderings_let_go") or []}
    return [{"tense": s["tense"], "shape": s["shape"], "placed": list(s["placed_ids"]), "folded": list(s["fold_in_ids"]),
             **({"let_go": let_go} if n == 0 and let_go else {})} for n, s in enumerate(reply["scenes"])]


def _arrange_each_night(calls: Calls, teller: Teller, kept: list[dict], met: dict[int, dict], coda: bool, tag: str, journal_ending: str | None = None,
                        met_before: dict | None = None, nights: dict[int, dict] | None = None, recent_openings: list[str] | None = None) -> list[dict]:
    """The scenes of every night, one call for each: with all the nights in one call, the first ones used up the
    scenes and the rest were lost. A night is asked for up to two scenes in the moment and one looking back, with room for one for every kept
    moment, since each often gets its own; a coda has one."""
    if coda:
        return _arrange(calls, teller, kept, met, 1, tag, journal_ending, met_before, nights, recent_openings)
    groups: dict[int, list[dict]] = {}
    for mo in kept:
        groups.setdefault(mo["episode"], []).append(mo)
    return [s for episode, some in groups.items() for s in _arrange(calls, teller, some, met, max(SCENES_A_NIGHT, len(some)), f"{tag}-night-{episode}", journal_ending, met_before, nights, recent_openings if episode == next(iter(groups)) else None)]


def _keep_wondering(items: list[dict], scenes: list[dict]) -> dict[str, str]:
    """What a creature wondered goes, in place, wherever the passage that raised it went. (June: wondering stays.) An
    arranger that keeps a scene lean takes it for an extra. One that goes nowhere may be dropped, if the arranger says so
    outright; those come back, each with its reason, for the tally."""
    let_go = {i: why for scene in scenes for i, why in scene.pop("let_go", {}).items()}
    for scene in scenes:
        placed = set(scene["placed"])
        for n, x in enumerate(items):
            here = lambda y: (y["episode"], y["round"], y.get("exchange_id"))
            if x["kind"] == "wondering" and x["id"] not in let_go and any(y["id"] in placed and here(y) == here(x) for y in items[:n]):
                placed.add(x["id"])
        # A part that comes back from being forgotten needs what it was last seen at, or nobody knows what it left.
        for n, x in enumerate(items):
            if x["id"] in placed and x.get("own_box") and not x.get("part"):
                was = next((y for y in reversed(items[:n]) if y.get("part") and y["episode"] == x["episode"]
                            and str(y["part"]).lower().removeprefix("the ") in x["text"].lower()), None)
                if was:   # beside the rest of its own round, when a scene tells that
                    its_round = next((s for s in scenes if s is not scene and any(
                        (y["episode"], y["round"]) == (was["episode"], was["round"]) for y in items if y["id"] in s["placed"])), None)
                    if its_round is None:
                        placed.add(was["id"])
                    elif was["id"] not in its_round["placed"]:
                        its_round["placed"] = [y["id"] for y in items if y["id"] in {*its_round["placed"], was["id"]}]
        # A body still settling from a jolt needs the jolt, or a reader wonders what it is settling from.
        for x in items:
            if x.get("own_box") == JOLT and any(y["id"] in placed and y["kind"] in ("body", "feeling") and (y["episode"], y["round"], y.get("exchange_id")) == (x["episode"], x["round"], x.get("exchange_id")) for y in items):
                placed.add(x["id"])
        # What a companion did stands before the reaction to it, or a reader meets the reaction to nothing.
        for x in items:
            if x["id"] in placed and x.get("exchange_id"):
                placed.update(a for a in _answers(x) if any(y["id"] == a and _placeable(y) for y in items))
        placed -= {i for other in scenes if other is not scene for i in other["placed"]}
        scene["placed"] = [x["id"] for x in items if x["id"] in placed]
        scene["folded"] = [i for i in scene["folded"] if i not in placed]
    return let_go


def _place_outcomes(calls: Calls, teller: Teller, scenes: list[dict], items: list[dict], told_already_by: Iterable[str], tag: str) -> list[dict]:
    """The Narrator writes how a round turned out after everyone has answered. Some of those lines tell what became of the
    resident's first attempt, and told last they reach for it a second time. Ask which each is, and move those up behind
    the attempt, in place. Only asked where a later passage of that round is on the page; with nothing but
    the attempt on the page it moves without asking. A startle in that round goes with it. A call that fails moves nothing."""
    placed, asked = {i for s in scenes for i in s["placed"]}, []

    def move(id_: str, after: str) -> None:
        line = next(x for x in items if x["id"] == id_)
        together = [x for x in items if x["kind"] == "startle" and (x["episode"], x["round"]) == (line["episode"], line["round"])] + [line]
        for x in together:
            items.remove(x)
        at = next(i for i, x in enumerate(items) if x["id"] == after) + 1
        items[at:at] = together

    for x in list(items):
        if x["kind"] != "outcome" or x.get("exchange_id") or x["id"] in told_already_by:   # one told in the middle of a meeting is in its place
            continue
        did = [y for y in items if y["kind"] == "action" and not y.get("own_box") and (y["episode"], y["round"]) == (x["episode"], x["round"])]
        later = [y for y in did if y.get("exchange_id") and y["id"] in placed]
        if not did or did[0].get("exchange_id") or did[0]["place"] != x["place"]:
            continue
        if not later:
            move(x["id"], did[0]["id"])
        else:
            asked.append({"outcome": len(asked) + 1, "id": x["id"], "after": did[0]["id"], "attempt": did[0]["text"].strip(),
                          "ending": later[-1]["text"].strip(), "line": x["text"].strip()})
    if not asked:
        return []
    entry = calls.ask(f"outcomes{tag}", "outcomes", teller, {"outcomes": asked})
    answers = {a["outcome"]: a for a in entry["replies"][-1]["outcomes"]} if not entry["issues"] else {}
    for a in asked:
        a.update({k: answers[a["outcome"]][k] for k in ("belongs_after", "why")} if answers else {"belongs_after": "ending", "why": "not answered"})
        if a["belongs_after"] == "attempt":
            move(a["id"], a["after"])
    return asked


def _facts_once(plan: list[list[dict]]) -> None:
    """Hand each move, and each note of what somebody was doing, to one gap only, in place. Given to every gap of its
    round, a single surfacing was told four times over (2026-12-24)."""
    told: list[dict] = []
    for slot in (s for slots in plan for s in slots):
        slot["facts"] = [f for f in slot.get("facts") or [] if f not in told]
        told += slot["facts"]


def _leave_empty(calls: Calls, teller: Teller, scenes: list[dict], plan: list[list[dict]], by_id: dict[str, dict],
                 mended: dict[str, str], tag: str) -> list[dict]:
    """Ask, before anything is written, which slots the page can do without, and take those out of the plan in place.
    Returns every slot asked about, with its answer. A call that fails leaves them all open."""
    asked, t = [], _labels(teller.name if teller else "")
    for n, (scene, slots) in enumerate(zip(scenes, plan)):
        page = [mended.get(i, by_id[i]["text"]).strip() for i in scene["placed"]]
        for s in slots:
            if may_stay_empty(s, by_id[scene["placed"][0]] if scene["placed"] else None):
                q = 0 if s["slot"] == "lead_in" else int(s["slot"].removeprefix("after_Q"))
                asked.append({"gap": len(asked) + 1, "scene": n, "slot": s["slot"], "before": page[q - 1] if q else None,
                              "happened": [x["text"].strip() for x in s["items"]] or [t(f["label"], **{k: v for k, v in f.items() if k not in ("label", "text")}).removeprefix("- ") for f in s["shifts"]],
                              "extra": not s["items"], "after": page[q] if q < len(page) else None})
    if not asked:
        return []
    entry = calls.ask(f"gaps{tag}", "gaps", teller, {"gaps": asked})
    answers = {g["gap"]: g for g in entry["replies"][-1]["gaps"]} if not entry["issues"] else {}
    for g in asked:
        g.update({k: answers[g["gap"]][k] for k in ("needed", "why")} if answers else {"needed": "no" if g["extra"] else "yes", "why": "not answered"})
        if g["needed"] == "no":
            plan[g["scene"]] = [s for s in plan[g["scene"]] if s["slot"] != g["slot"]]
    return asked


def told_already(items: list[dict], scene: dict) -> dict[str, str]:
    """The Narrator lines this scene's own placed words already tell, each with the passage that tells it: what a
    placed reading answers, a parting the resident had just seen when they wrote their placed opening, and the outcome of a round where nothing was rolled, nobody moved, and the resident's
    last action is on the page. The resident's words stay; the Narrator's would tell the same beat again."""
    placed = set(scene["placed"])
    # A reading of a sound says the sound again. A reaction to what a companion did does not show what they did.
    out = {a: x["id"] for x in items if x["id"] in placed and x["by"] == "self" and not x.get("exchange_id") for a in _answers(x)}
    opened = {x["episode"]: x["id"] for x in items if x["id"] in placed and _sets_out(x)}
    out |= {x["id"]: opened[x["episode"]] for x in items if x["kind"] == "parting" and x["episode"] in opened}
    for x in items:
        if x.get("nothing_rolled"):
            did = [y for y in items if y["kind"] == "action" and not y.get("own_box") and (y["episode"], y["round"]) == (x["episode"], x["round"])]
            if did and did[-1]["id"] in placed and did[-1]["place"] == x["place"]:
                out[x["id"]] = did[-1]["id"]
    return out


def _once_each(items: list[dict], scenes: list[dict]) -> dict[str, str]:
    """Take those lines out of every scene, in place. Returns them, with the passage that tells each."""
    gone: dict[str, str] = {}
    for scene in scenes:
        gone |= told_already(items, scene)
    for scene in scenes:
        scene.update(placed=[i for i in scene["placed"] if i not in gone], folded=[i for i in scene["folded"] if i not in gone])
    scenes[:] = [s for s in scenes if s["placed"] or s["folded"]]
    return gone


SHOWN_AFTER = "left the page: the next words show it"


def _told_twice(calls: Calls, teller: Teller, scenes: list[dict], by_id: dict[str, dict], names: dict[str, str], tag: str) -> list[dict]:
    """Take out each Narrator line whose doing the teller's own next words already tell [June]. Asked alone, one line at a
    time: as one answer among three in the retelling, it was never once given. A gesture that was misread always stays:
    the teller's next words take it for something else, so they do not tell it again.

    Then a reader who has never seen the line is asked, twice, who did it. Only when both name the right one does it go."""
    results = []
    everyone = {vctx.display_name(f"The {f.stem.capitalize()}") for f in (teller.worldbuilding / "characters").glob("[!_]*.toml")} | {vctx.display_name(x) for x in names.values()}
    company = sorted(everyone - {vctx.display_name(teller.name)})
    for scene in scenes:
        for id_, next_id in list(zip(scene["placed"], scene["placed"][1:])):
            x, own = by_id[id_], by_id[next_id]
            if x["by"] != "narrator" or not x.get("exchange_id") or x.get("must_keep") or own["by"] != "self" or id_ not in _answers(own):
                continue
            did = own.get("met") or x["nearby"] or []
            if len(did) != 1 or any(f["label"] == "scene_slot_missed" for f in x.get("facts") or []):
                continue
            doer, follows = vctx.display_name(names.get(did[0], did[0])), own["text"].strip()
            entry = calls.ask(f"told_twice-{id_}{tag}", "told_twice", teller, {"text": x["text"].strip(), "follows": follows, "doer": doer})
            if entry["issues"] or not tells_it_again(entry["replies"][-1], follows):
                continue
            at = scene["placed"].index(id_)
            reading = {"before": by_id[scene["placed"][at - 1]]["text"].strip() if at else None, "follows": follows, "company": company}
            readers = (calls.ask(f"who_did_it-{id_}-{n}{tag}", "who_did_it", teller, reading) for n in (1, 2))
            if not all(not r["issues"] and r["replies"][-1]["who"] == doer for r in readers):
                continue
            scene["placed"].remove(id_)
            results.append({"id": id_, "original": x["text"], "mark": x["mentions_storyteller"], "mended": None, "result": SHOWN_AFTER, "told_by": next_id})
    return results


def _fit_lines(calls: Calls, teller: Teller, scenes: list[dict], by_id: dict[str, dict], names: dict[str, str], tag: str,
               nights: dict[int, dict] | None = None) -> list[dict]:
    """What became of each placed Narrator line. One that cannot be mended leaves the page, and its scene in
    `scenes` gets it as material instead."""
    lines, asked = [], []
    for scene in scenes:
        for i, id_ in enumerate(scene["placed"]):
            if by_id[id_]["by"] == "narrator":
                x = by_id[id_]
                asked.append((scene, id_))
                gone_astray = ("scene_slot_missed",) if x.get("exchange_id") else ("scene_slot_thing_missed", "scene_slot_passing")   # a gesture, or a thing
                crooked = any(f["label"] in gone_astray for f in x.get("facts") or [])
                reaction = next((by_id[j] for j in scene["placed"] if id_ in _answers(by_id[j])), {})
                did = [vctx.display_name(names.get(r, r)) for r in reaction and (reaction.get("met") or x["nearby"]) or []]
                lines.append({"line": len(lines) + 1, "hour": _hour(((nights or {}).get(x["episode"]) or {}).get("sky")), "doer": did[0] if len(did) == 1 and not crooked else None,
                              "follows": next((by_id[j]["text"].strip() for j in scene["placed"][i + 1:] if by_id[j]["by"] == "self"), None), "text": x["text"].strip(), "marked": x["mentions_storyteller"], "by_glow": bool(vctx._gathers(teller.character)),
                              "crooked": crooked, "met_as": None if crooked else _met_as(nights or {}, x),
                              "companions": None if x["nearby"] is None else [vctx.display_name(names.get(r, r)) for r in x["nearby"]],
                              "previous": by_id[scene["placed"][i - 1]]["text"].strip() if i else None})
    if not lines:
        return []
    entry = calls.ask(f"fit_lines{tag}", "fit_lines", teller, {"lines": lines, "feeling_moves": (teller.character.get("voice") or {}).get("feeling_moves")})
    results = []
    for (scene, id_), line in zip(asked, lines):
        reply = next((r for r in reversed(entry["replies"]) if not _line_issue(r, line["line"], line)), None)
        given = next((x for x in reply["lines"] if x["line"] == line["line"]), None) if reply else None
        result = {"id": id_, "original": by_id[id_]["text"], "mark": line["marked"], "mended": None, "result": "left as it was"}
        if given and given["retell"] == "yes":
            result.update(result="told afresh", mended=given["told"].strip())
        elif not given and line["marked"] is True:
            result["result"] = "left the page: no usable mend"
            scene["placed"].remove(id_)
            scene["folded"].append(id_)
        results.append(result)
    return results


def _met_as(nights: dict[int, dict], x: dict) -> dict | None:
    """The strange thing of that evening as the teller had last met it by then, and what was still open to them."""
    known = (nights.get(x["episode"]) or {}).get("met_as") or {}
    return next((known[r] for r in sorted(known, reverse=True) if x["round"] is not None and r <= x["round"]), None)


def _stretches(slot: dict, nights: dict[int, dict], order: dict[str, int], opens: int | None) -> list[dict]:
    """A slot's material by night, each new night under its own sky. `opens`: the night that starts here, if one does."""
    found = sorted([*slot["items"], *slot["around"]], key=lambda x: (x["episode"], order[x["before"]] - 0.5 if "before" in x else order[x["id"]]))
    episodes = sorted({x["episode"] for x in found} | ({opens} if opens else set()) | ({slot["fact_episode"]} if slot.get("facts") and slot.get("fact_episode") else set()))
    # Listed alike, the attempt was copied out and its failure left untold, so each says what it is for.
    met = {x["before"] for x in found if x["by"] == "self"}
    label = lambda x: "scene_slot_attempt" if x["by"] == "self" else "scene_slot_what_met_it" if x["id"] in met else "scene_slot_material_item"
    return [{"sky": sky_lines(nights[e]) if e == opens else None, "material": [
        {"label": label(x), "text": x["text"].strip()}
        for x in found if x["episode"] == e] + (slot.get("facts", []) if e == slot.get("fact_episode") else [])} for e in episodes]


def without_neighbours(text: str, placed: list[str]) -> str:
    """Joining words without any paragraph that is only a placed passage copied out again."""
    plain = lambda s: " ".join(re.findall(r"\w+", s.casefold()))
    saved = [plain(p) for p in placed]
    kept = [p for p in re.split(r"\n\s*\n", text) if not (len(said := plain(p)) > 25 and any(said in s or s and s in said and len(s) > 0.8 * len(said) for s in saved))]
    return "\n\n".join(p.strip() for p in kept) or text


def _weave(calls: Calls, teller: Teller, scenes: list[dict], plan: list[list[dict]], items: list[dict], nights: dict[int, dict],
           mended: dict[str, str], coda: bool, dice: vdice.Dice | None = None, met_before: dict[str, dict] | None = None,
           recent_openings: list[str] | None = None) -> list[dict]:
    """The scenes as segments: placed passages, and the prose written for each open slot."""
    by_id, order, out = {x["id"]: x for x in items}, {x["id"]: i for i, x in enumerate(items)}, []
    # A night whose own opening is on the page has its hour and sky in the resident's words. Given the record as well,
    # the connecting text listed it again.
    opened = {by_id[i]["episode"] for scene in scenes for i in scene["placed"] if _sets_out(by_id[i])}
    dice = dice or vdice.Dice()
    character, used, met_before = teller.character, {}, dict(met_before) if met_before is not None else None
    for n, (scene, slots) in enumerate(zip(scenes, plan), 1):
        on_page = [by_id[i] for i in scene["placed"]]
        shown = on_page or slots[0]["items"]
        slot = {s["slot"]: s for s in slots}

        def open_slot(name: str, there: dict | None) -> list[dict]:
            if name not in slot:
                return []
            opens = there["episode"] if there and slot[name]["night_changes"] and there["episode"] not in opened else None
            stretches = _stretches(slot[name], nights, order, opens)
            if not any(x["sky"] or x["material"] for x in stretches):   # a new night whose sky was not saved
                return []
            return [{"slot": name, "stretches": stretches}]

        def already(name: str, q: int) -> None:
            """What it has just told of its own going, where a slot is handed that same going again. The passage right before the
            slot counts too: it was left out as plain to see, and a doorway crossed in it was crossed again straight after."""
            for stretch in (y for part in parts[-1:] if part.get("slot") == name for y in part["stretches"][:1]):
                if any(m["label"] == "scene_slot_movement" and m.get("moved") for m in stretch["material"]):
                    did = [x for x in on_page[:q] if x["by"] == "self" and x["kind"] == "action" and not x.get("own_box")
                           and (x["episode"], x["round"]) == (on_page[q - 1]["episode"], on_page[q - 1]["round"])]
                    stretch["material"] += [{"label": "scene_slot_already_told", "text": x["text"].strip()} for x in did]

        parts = open_slot("lead_in", shown[0])
        for q, x in enumerate(on_page, 1):
            parts.append({"label": f"Q{q}", "by": x["by"], "about": _about(x), "text": mended.get(x["id"], x["text"])})
            parts += open_slot(f"after_Q{q}", on_page[q] if q < len(on_page) else None)
            already(f"after_Q{q}", q)
        places = list(dict.fromkeys(x["place"] for x in shown if x["place"]))
        slots = [slot[part["slot"]] for part in parts if "slot" in part]
        # The hour and weather a scene in the moment opens under, unless its first slot already brings them in.
        sky = sky_lines(nights[shown[0]["episode"]]) if scene["tense"] == "present" and shown[0]["episode"] not in opened else None
        if any(x["sky"] for x in parts[0].get("stretches", [])):
            sky = None
        # Only the passages on either side of a slot: with the rest of the scene in view, a slot went on and copied it.
        starts = "slot" in parts[0] or len(parts) > 1 and "slot" in parts[1]
        parts = [x for i, x in enumerate(parts) if any("slot" in y for y in parts[max(i - 1, 0):i + 2])]
        episode = shown[0]["episode"]
        previous_episode = out[-1]["episodes"][-1] if out else None
        gone_by = episode - (previous_episode or episode)
        elapsed = "elapsed_first" if previous_episode is None else {0: "elapsed_same", 1: "elapsed_next"}.get(gone_by, "elapsed_more")
        company_ids = {rid for x in shown for rid in (x.get("nearby") or [])}
        names = nights[episode].get("names") or {}
        known_company = any(x.get("nearby") is not None for x in shown)
        company = ", ".join(sorted(names.get(rid, rid) for rid in company_ids)) or ("no one close by" if known_company else "no one is mentioned")
        voice_settings = character.get("voice") or {}
        # Only the cues for joining prose: no attitude or body roll belongs to this call.
        card = vvoice.roll_card(dice, teller.resident, {"voice": {k: voice_settings[k] for k in ("habits", "comparison_sources", "comparison_odds") if k in voice_settings}}, used)
        telling = character.get("storytelling") or {}
        mysteries = []
        for item in [*shown, *(x for s in slots for x in [*s["items"], *s["around"]])]:
            for fact in item.get("facts", []):
                if fact.get("label") in (*MYSTERY, *VISION) and fact not in mysteries:
                    mysteries.append(fact)
        relevant = [*shown, *(x for s in slots for x in s["items"])]
        things = _things_in(relevant, nights)
        entries = [*((p, p) for p in places), *((r, names.get(r, r)) for r in sorted(company_ids))]
        entries += [(key, _labels(teller.name if teller else "")("scene_readers_thing", text=text)) for key, text in things]
        material = {"scene": n, "sky": sky, "place": ", then ".join(places) or NO_PLACE, "places": places, "tense": scene["tense"], "parts": parts,
                    "orientation": {"hour": _hour(nights[episode].get("sky")), "elapsed": elapsed, "nights": gone_by, "place": ", then ".join(places) or "somewhere left unnamed", "company": company},
                    "met_as": next((m for x in reversed(shown) if (m := _met_as(nights, x))), None),
                    "readers": _reader_notes(met_before, entries) if met_before is not None else [],
                    "joining": telling.get("for_joining"), "paragraphs": telling.get("paragraphs"),
                    "voice": (character.get("personality") or {}).get("voice"), "voice_card": card, "mysteries": mysteries,
                    "feeling_moves": voice_settings.get("feeling_moves"),
                    "previous": _page(out[-1]["segments"]).rsplit("\n\n", 1)[-1] if out and starts else None}
        by_label = {f"Q{q}": x for q, x in enumerate(on_page, 1)}
        material["beneath"] = [] if coda else beneath([(name, x) for part in parts for name, xs in (
            [(part["label"], [by_label[part["label"]]])] if "slot" not in part else [(f"`{part['slot']}`", slot[part["slot"]]["items"])]) for x in xs], nights)
        known_already = {p: how_known(met_before or {}, p) not in ("new", "new_here") for p in places}
        if met_before is not None:   # by the next scene, readers know these
            met_before.update({k: {"ago": 0, "through_teller": True} for k in [*places, *company_ids, *(key for key, _ in _things_in(on_page, nights))]})
        if n == 1 and slots and slots[0]["slot"] == "lead_in" and recent_openings:
            material["recent_openings"] = recent_openings
        if slots and slots[0]["slot"] == "lead_in" and not coda:
            last = out[-1] if out else {}
            material["opens_on"] = opening_angle(dice, teller.resident, used, company=bool(company_ids),
                                                 goes_on=previous_episode == episode and last.get("places") == places, own=telling.get("opens_on") or ())
            if material["opens_on"] == "opening_room" and places and all(known_already.values()):   # readers know the room by now
                material["opens_on"] = "opening_room_again"
        texts = calls.must("coda" if coda else f"weave-scene-{n}", "coda" if coda else "weave", teller, material) if slots else {}
        texts = {k: without_neighbours(PASSAGE_LABEL.sub("", v).strip(), [by_id[i]["text"] for i in scene["placed"]]) for k, v in texts.items() if k != STARTS_ON}
        given = [x["text"] for s in slots for x in [*s["items"], *s["around"]]] + [by_id[i]["text"] for i in scene["placed"]]
        copied = []
        for k, v in texts.items():
            left, gone = without_beneath(v, material["beneath"], given)
            # Code can't tell which sentence of a slot tells its outcome, its move or who someone is, so there nothing goes.
            stays = bool(gone) and k in slot and _tells_something(slot[k])
            texts[k] = v if stays else left
            copied += [{"slot": f"s{n}-{k}", **x, "stayed": stays} for x in gone]
        segments = splice(items, scene["placed"], slots, texts)
        for s in segments:
            if s["kind"] == "weave":
                s["segment_id"] = f"s{n}-{s['slot']}"
                s["has_outcome"] = any(x["kind"] in ("outcome", "startle") for x in slot[s["slot"]]["items"])
                around = [*slot[s["slot"]]["items"], *slot[s["slot"]]["around"]]
                s["introduces"] = bool(slot[s["slot"]].get("introduces") or slot[s["slot"]].get("known_again"))
                s["has_move"] = any(x.get("kind") in ("action", "wondering") or any(f.get("label") in ("scene_slot_movement", "scene_slot_moved", "scene_slot_moved_beside") for f in x.get("facts", [])) for x in around)
            elif s["passage_id"] in mended:
                s.update(original=s["text"], text=mended[s["passage_id"]])
        night = nights[shown[0]["episode"]]
        company = {r for x in shown for r in _company(x)} - {teller.resident}
        out.append({"episodes": sorted({x["episode"] for x in shown}), "places": places, "tense": scene["tense"], "shape": scene["shape"],
                    **night["sky"], "mood": night["mood"], "companions": sorted(company), "voice_card": card, "segments": segments, **({"copied": copied} if copied else {})})
    return out


def _tells_something(slot: dict) -> bool:
    """Whether a slot has an outcome, a move or an introduction to tell, which readers would find nowhere else."""
    facts = [*(slot.get("facts") or []), *(f for x in slot["items"] for f in x.get("facts") or [])]
    return bool(slot.get("introduces") or slot.get("known_again") or any(x["kind"] in ("outcome", "startle") for x in slot["items"])
                or any(f["label"].startswith("scene_slot_move") for f in facts))


def _page(segments: list[dict]) -> str:
    """The passages as paragraphs: one that runs on joins the paragraph before it, and verse keeps its lines."""
    out: list[str] = []
    verse = lambda text: re.search(r"[^\s][^\S\n]*\n[^\S\n]*[^\s]", text.split("\n\n")[-1])
    for s in segments:
        text = re.sub(r"\n\s*\n", "\n\n", s["text"].strip())
        if out and s.get("opens_with") == "runs_on":
            out[-1] += ("\n" if verse(text) or verse(out[-1]) else " ") + text
        else:
            out.append(text)
    return "\n\n".join(out)


def _paragraphs(calls: Calls, teller: Teller, scenes: list[dict], tag: str, items: Iterable[dict] = (), nights: dict[int, dict] | None = None) -> None:
    """Where each scene's paragraphs break, following the sheet. No word changes. A call that fails leaves every passage
    its own paragraph; what must be kept whole, and a line meant to land alone, always stand by themselves."""
    lean = (teller.character.get("storytelling") or {}).get("paragraphs")
    by_id = {x["id"]: x for x in items}
    under = lambda parts: beneath([(f"passage {i}", by_id[x["passage_id"]]) for i, x in enumerate(parts, 1) if x.get("passage_id") in by_id], nights or {})
    for n, scene in enumerate(scenes, 1):
        parts = scene["segments"]
        if len(parts) < 2:
            continue
        entry = calls.ask(f"paragraphs-scene-{n}{tag}", "paragraphs", teller, {"lean": lean, "passages": [x["text"] for x in parts], "beneath": under(parts)})
        if entry["issues"]:
            continue
        turns = {x["passage"]: x["opens_with"] for x in entry["replies"][-1]["joins"]}
        for i, x in enumerate(parts[1:], 2):
            before = parts[i - 2]
            alone = x.get("must_keep") or before.get("must_keep") or before.get("opens_with") == "lands_alone"
            turn = turns.get(i, "attention_moves")
            x["opens_with"] = "attention_moves" if alone and turn == "runs_on" else turn
        _breathe(calls, teller, parts, n, tag, under)


FULL = 180  # a second look, not a place to cut


def _breathe(calls: Calls, teller: Teller, parts: list[dict], scene: int, tag: str, under: Callable = lambda parts: []) -> None:
    """Look again at long paragraphs without breaking one merely for its length."""
    starts = [i for i, x in enumerate(parts) if i == 0 or x.get("opens_with") != "runs_on"] + [len(parts)]
    for number, (start, end) in enumerate(zip(starts, starts[1:]), 1):
        paragraph = parts[start:end]
        if len(paragraph) < 2 or sum(len(x["text"].split()) for x in paragraph) <= FULL:
            continue
        passages, last_round = [], None
        for x in paragraph:
            beat = re.match(r"ep\d+-r\d+", x.get("passage_id") or "")
            later = beat and last_round and beat[0] != last_round
            passages.append(("A little later.\n" if later else "") + x["text"])
            if beat:
                last_round = beat[0]
        entry = calls.ask(f"paragraphs-revisit-scene-{scene}-{number}{tag}", "paragraphs_revisit", teller,
                          {"lean": None, "passages": passages, "beneath": under(paragraph)})
        if entry["issues"]:
            continue
        for answer in entry["replies"][-1]["joins"]:
            if answer["opens_with"] != "runs_on":
                paragraph[answer["passage"] - 1]["opens_with"] = answer["opens_with"]
        for before, x in zip(paragraph[1:], paragraph[2:]):   # a line that lands alone has space after it too
            if before["opens_with"] == "lands_alone" and x.get("opens_with") == "runs_on":
                x["opens_with"] = "attention_moves"


def _pages(scenes: list[dict]) -> str:
    return _join_scenes(scenes, lambda s: _page(s["segments"]))


def _join_scenes(scenes: list[dict], render: Callable) -> str:
    out = []
    for i, scene in enumerate(scenes):
        if i:
            previous = scenes[i - 1].get("episodes", [])
            current = scene.get("episodes", [])
            out.append("* * *" if previous and current and previous[-1] != current[0] else "<br>")
        out.append(render(scene))
    return "\n\n".join(out)


def _polish(calls: Calls, teller: Teller, scenes: list[dict], most_changed: float, tag: str,
            items: list[dict] | None = None, plan: list[list[dict]] | None = None, nights: dict[int, dict] | None = None) -> None:
    """Small mends, made in place. Each changed segment keeps its text from before."""
    by_id = {x["id"]: x for x in items or []}
    telling = ((teller.character if teller else {}).get("storytelling") or {})
    exceptions = "\n".join(f"- {x}" for x in telling.get("own_ways") or [])
    character = teller.character if teller else {}
    crowded = crowded_habits(scenes, telling.get("go_easy_on") or ["..."])
    for n, scene in enumerate(scenes, 1):
        ids = {x.get("segment_id") or x["passage_id"] for x in scene["segments"]}
        facts, meant = [], []
        sources = [by_id[s["passage_id"]] for s in scene["segments"] if s.get("passage_id") in by_id]
        if plan and n <= len(plan):
            sources += [x for slot in plan[n - 1] for x in [*slot["items"], *slot["around"]]]
        for item in sources:
            for fact in item.get("facts", []):
                if fact.get("label") in ("scene_slot_movement", "scene_slot_moved", "scene_slot_moved_beside", "scene_slot_activity") and fact not in facts:
                    facts.append(fact)
                if fact.get("label") in MEANT and fact not in meant and not (fact["label"] == "scene_slot_missed" and not fact["other"]):
                    meant.append(fact)
        under = beneath([(f"`{s['passage_id']}`", by_id[s["passage_id"]]) for s in scene["segments"] if s.get("passage_id") in by_id], nights or {})
        material = {"most_changed": most_changed, "strict": True, "beneath": under, "facts": facts, "meant": meant, "exceptions": exceptions,
                    "crowded": [{**x, "here": here} for x in crowded if (here := [i for i in x["where"] if i in ids])],
                    "voice": (character.get("personality") or {}).get("voice"), "feeling_moves": (character.get("voice") or {}).get("feeling_moves"),
                    "previous": _page(scenes[n - 2]["segments"]).rsplit("\n\n", 1)[-1] if n > 1 else None,
                    "scenes": [{"tense": scene["tense"], "hour": _hour(scene), "segments": [
                        {"id": x.get("segment_id") or x["passage_id"], "by": x.get("by", "weave"), "about": x.get("about", ""), "text": x["text"],
                         "source_kind": x.get("source_kind"), "must_keep": x.get("must_keep", False), "has_move": x.get("has_move", False),
                         "has_outcome": x.get("has_outcome", False), "went_astray": bool(by_id.get(x.get("passage_id"), {}).get("went_another_way"))} for x in scene["segments"]]}]}
        try:
            entry = calls.ask(f"polish-scene-{n}{tag}", "polish", teller, material)
        except CutOff:
            raise
        except Exception as exc:
            calls.log.append({"name": f"polish-scene-{n}{tag}", "kind": "polish", "file": "polish", "replies": [], "issues": [str(exc)], "first_issues": []})
            continue
        if not entry["replies"]:
            continue
        done, _ = polished(entry["replies"][-1], material)   # the mends that can land; the others leave their lines as they were
        for x in scene["segments"]:
            mend = done.get(x.get("segment_id") or x["passage_id"])
            if mend:
                x.update(mend, before_polish=x["text"])


MOST_KEPT = 2   # how many later places a returning image may keep, beside the first


def _echoes(calls: Calls, teller: Teller, scenes: list[dict], tag: str) -> list[dict]:
    """A describing word that keeps coming back stays where it does the most and is lifted from the rest. Code takes the
    word out; the call only chooses. Each passage keeps its text from before."""
    groups = find_echoes(scenes)
    if not groups:
        return []
    material = {"groups": groups, "fills": {"most_kept": MOST_KEPT}}
    entry = calls.ask(f"echoes{tag}", "echoes", teller, material)
    done = echoes_lifted(entry["replies"][-1], material) if entry["replies"] and not entry["issues"] else []
    for x in (x for s in scenes for x in s["segments"]):
        for lift in (d for d in done if d["id"] == (x.get("segment_id") or x["passage_id"])):
            x.setdefault("before_echoes", x["text"])
            x["text"] = lift["text"]
    return done


MOST_POINTED = 8   # pictures code points to on one page, beside those Gemma finds: each costs a call or more
NEAR = 0.75         # how alike two passages are before one from an earlier story is laid beside one on this page


def _from_earlier_stories(calls: Calls, page: list[dict], installments: Iterable[dict], recent: int, tag: str) -> list[dict]:
    """The passages of the last few stories that sit nearest to one on this page, as pictures to look at. What is in an
    earlier story stays as it was told."""
    old = []
    for story in list(installments)[-recent:] if recent else []:
        try:
            saved = _read_json(calls.out.parent / "episodes" / story["folder"] / "story.json")
            old += [x["text"] for scene in saved.get("scenes", []) for x in scene.get("segments", []) if x.get("text")]
        except (OSError, ValueError, KeyError, TypeError):
            continue
    if not old or calls.dry_run:
        return []
    try:
        if calls.embedder is None:
            raise ValueError("the image comparison was unavailable")
        vectors = calls.embedder.embed([*old, *(x["text"] for x in page)], use_cache=False)
        if len(vectors) != len(old) + len(page):
            raise ValueError("embedding count did not match the passages")
        near = [(max((vmemory.cosine_similarity(vectors[i], v), i) for i in range(len(old))), n) for n, v in enumerate(vectors[len(old):], 1)]
    except Exception as exc:
        calls.log.append({"name": f"pictures{tag}", "kind": "picture_find", "file": "pictures", "replies": [],
                          "issues": [f"Could not look back at earlier stories: {exc}"], "first_issues": []})
        return []
    return [{"the_thing": "", "shown_as": "", "places": [{"old": old[i], "words": ""}, {"passage": n, "words": ""}]}
            for (score, i), n in sorted(near, reverse=True)[:MOST_POINTED // 2] if score >= NEAR]


def _images(calls: Calls, teller: Teller, scenes: list[dict], installments: Iterable[dict], recent: int, tag: str, *, cut: bool = False) -> list[dict]:
    """A picture that has come round again is kept where it lands hardest, and lifted from where it is only said over.

    Gemma finds the pictures on the whole page, says of each showing how it stands beside the strongest, and gives back a
    passage without its picture. Code points at near word-for-word repeats as well, and refuses any cut that brings a
    word in or leaves half a sentence. An act, a wondering, an outcome and the story's last line are never cut.

    Joining text is cut when `cut` is on. In a creature's own words, or a Narrator line, a cut is only suggested, for June
    to decide [June, 2026-12-25]. A journal line this telling folded in is the exception: it goes back out whole, since it
    still stands in the journal."""
    page = [x for scene in scenes for x in scene["segments"]]
    if len(page) < 2:
        return []
    passages: list[dict | None] = []
    for scene in scenes:
        passages += ([None] if passages else []) + [{"number": len([x for x in passages if x]) + n, "text": s["text"].strip()} for n, s in enumerate(scene["segments"], 1)]

    def ask(name: str, kind: str, material: dict) -> dict | None:
        try:
            entry = calls.ask(f"{name}{tag}", kind, teller, material)
        except CutOff:
            raise
        except Exception as exc:
            calls.log.append({"name": f"{name}{tag}", "kind": kind, "file": name, "replies": [], "issues": [f"The call did not finish: {exc}"], "first_issues": []})
            return None
        return None if entry["issues"] else entry["replies"][-1]

    found = (ask("pictures", "picture_find", {"passages": passages}) or {"pictures": []})["pictures"]
    seen = [{x["passage"] for x in p["places"]} for p in found]
    pointed = [p for p in same_words(page) if not any({x["passage"] for x in p["places"]} <= places for places in seen)]
    found = [*found, *pointed[:MOST_POINTED], *_from_earlier_stories(calls, page, installments, recent, tag)]

    ends = {id(s["segments"][-1]) for s in scenes if s["segments"]}
    joins = lambda x: x.get("kind") == "weave"
    safe = lambda x: (x is page[-1] or x.get("must_keep") or x.get("only_bearer") or not joins(x) and (
        id(x) in ends and not x.get("folded_in") or x.get("has_outcome") or x.get("source_kind") in ("action", "wondering", "outcome", "startle", "arrival", "parting")))
    # Joining text that carries more than its picture may lose the picture, and is never let go whole.
    carries = lambda x: id(x) in ends or any(x.get(k) for k in ("has_move", "has_outcome", "introduces"))
    own = lambda x: x is not None and x.get("by") == "self" and not x.get("folded_in")
    changes = []
    for k, picture in enumerate(found, 1):
        showings, there = [], set()
        for place in picture["places"]:
            segment = None if "old" in place else page[place["passage"] - 1]
            text = place["old"].strip() if segment is None else segment["text"].strip()
            if segment is not None and (not text or place["passage"] in there or " ".join(_words(place["words"])) not in " ".join(_words(text))):
                continue   # words that are not in that passage, or that an earlier cut has already let go
            there.add(place.get("passage"))
            showings.append({"segment": segment, "words": place["words"].strip() or text, "text": text})
        if len(showings) < 2:
            continue
        before_now = next((x["text"] for x in showings if x["segment"] is None), None)
        answer = ask(f"picture-{k}", "picture_choose", {"thing": picture["the_thing"].strip(), "shown_as": picture["shown_as"].strip(), "showings": [{"words": x["words"], "text": x["text"], "old": x["segment"] is None} for x in showings]})
        if answer is None:
            continue
        beside = {x["showing"] - 1: x["beside_the_strongest"] for x in answer["others"]}
        strongest = answer["strongest"] - 1
        given_way = next((i for i in sorted(beside) if own(showings[i]["segment"]) and beside[i] == "said_over"), None)
        if showings[strongest]["segment"] is not None and not own(showings[strongest]["segment"]) and given_way is not None:
            beside[strongest], strongest = beside.pop(given_way), given_way   # joining words give way to the creature's own
        if any(how != "said_over" for how in beside.values()):
            for i in (strongest, *(i for i, how in beside.items() if how != "said_over")):
                if showings[i]["segment"] is not None:
                    showings[i]["segment"]["image_changed" if i in beside else "image_first"] = True
        for i in sorted(i for i, how in beside.items() if how == "said_over"):
            segment = showings[i]["segment"]
            if segment is None or safe(segment):
                continue
            before = segment["text"].strip()
            if cut and segment.get("folded_in"):
                changes.append({"id": segment["passage_id"], "before": before, "after": "", "earlier": showings[strongest]["text"],
                                "picture": showings[i]["words"] if before_now is None else "as in an earlier story", "action": "back to the journal", "made": True})
                segment["text"] = ""
                continue
            reply = ask(f"picture-{k}-lift-{i + 1}", "picture_lift", {"words": showings[i]["words"], "text": before, "before": before_now})
            if reply is None:
                continue
            after = reply["passage"].strip()
            if reply["only_the_picture"] == "yes":
                if carries(segment):
                    continue
                after = ""
            elif not only_less(before, after) or not _reads_whole(before, after):
                continue
            made = bool(cut and joins(segment))
            changes.append({"id": segment.get("segment_id") or segment.get("passage_id"), "before": before, "after": after,
                            "earlier": showings[strongest]["text"], "picture": showings[i]["words"] if before_now is None else "as in an earlier story", "action": "drop" if not after else "trim", "made": made})
            if made:
                segment.setdefault("before_images", before)
                segment["text"] = after
    for scene in scenes:
        scene["segments"][:] = [x for x in scene["segments"] if x["text"].strip()]
    return changes


def _tally(nights: list[dict], items: list[dict], placed: set[str], plan: list[list[dict]], let_go: dict[str, str] | None = None) -> dict:
    """Count quoted material on the page; facts given to a writer cannot be counted as prose kept."""
    let_go = let_go or {}
    def quoted(matches):
        selected = [x for x in items if matches(x)]
        return {"available": len(selected), "kept": sum(x["id"] in placed for x in selected)}
    views = []
    for n in nights:
        round_questions = [q for values in n.get("round_views", {}).values() for q in dict.fromkeys(values)]
        views.extend(round_questions)
        views.extend(v["what_remains_open"] for v in n.get("views", [])
                     if v.get("what_remains_open") and v["what_remains_open"] not in round_questions)
    facts = []
    for n in nights:
        for x in n["items"]:
            for fact in x.get("facts", []):
                key = (n["episode"], x.get("round"), fact.get("who"), fact.get("from_place"), fact.get("to_place"))
                if fact.get("label") == "scene_slot_movement" and fact.get("moved") and key not in facts:
                    facts.append(key)
    dropped = [{"text": x["text"].strip(), "why": let_go[x["id"]]} for x in items if x["id"] in let_go and x["id"] not in placed]
    supplied = set()
    for slots in plan:
        for slot in slots:
            for fact in slot.get("facts", []):
                if fact.get("label") == "scene_slot_movement":
                    supplied.add((fact.get("who"), fact.get("from_place"), fact.get("to_place")))
    return {
        "wondering": {**quoted(lambda x: x["kind"] == "wondering"), "given_to_chooser": len(views), **({"let_go": dropped} if dropped else {})},
        "impressions": quoted(lambda x: x.get("journal_part") == "impression"),
        "moves": {"available": len(facts), "kept": None, "given_to_gap_writer": sum((who, old, new) in supplied for _, _, who, old, new in facts)},
        "live_passages": quoted(lambda x: x["by"] == "self" and x["kind"] != "journal"),
        "journal": quoted(lambda x: x["kind"] == "journal"),
    }


def _looks(teller: Teller, names: dict[str, str]) -> dict[str, tuple[str, str]]:
    """What anyone sees first of each other creature (`look` in the [body] of its own sheet)."""
    out = {}
    for path in sorted((teller.worldbuilding / "characters").glob("*.toml")):
        seen = (tomllib.loads(path.read_text(encoding="utf-8")).get("body") or {}).get("look")
        if seen and path.stem != teller.resident:
            out[path.stem] = (names.get(path.stem, path.stem), seen)
    return out


def _recent_openings(out: Path, installments: Iterable[dict], count: int) -> list[str]:
    """Read the openings that actually appeared on recent pages."""
    openings = []
    for story in list(installments)[-count:] if count else []:
        try:
            saved = _read_json(out / "episodes" / story["folder"] / "story.json")
            scenes = saved.get("scenes") or []
            if scenes:
                opening = _first_sentence(_page(scenes[0].get("segments") or []))
                if opening:
                    openings.append(opening)
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return openings


def _omissions(calls: Calls, parts: list[dict]) -> dict:
    """Read the page against the words left off it. A passage that alone holds something goes back in its place;
    where it has no safe place, it goes on June's sheet. Nothing here stops a story."""
    candidates = []
    for part_no, part in enumerate(parts):
        items, scenes = part["items"], part["scenes"]
        at = {x["id"]: n for n, x in enumerate(items)}
        placed = [(at[s["passage_id"]], n, s) for n, scene in enumerate(scenes) for s in scene["segments"] if s.get("passage_id") in at]
        there = {s["passage_id"] for _, _, s in placed}
        placed = [a for a in placed if not a[2].get("folded_in")]   # it no longer stands where the evening's order would put it
        whole = {x["id"] for mo in part["moments"] if mo.get("keep") == "no" for x in mo["items"]}
        for n, x in enumerate(items):
            # Not what a gap's writer was handed, what another line on the page tells, or what belongs to nobody's telling.
            if x["id"] in there | set(part["material"]) | set(part["once"]) or x["kind"] in NEVER_OPENS_A_SLOT or _nameless(x) or x.get("went_another_way"):
                continue
            candidates.append({"number": len(candidates) + 1, "part": part_no, "item": x, "deliberate": x["id"] in part["let_go"], "moment_left_out": x["id"] in whole,
                               "before": max((a for a in placed if a[0] < n), default=None, key=lambda a: a[0]),
                               "after": min((a for a in placed if a[0] > n), default=None, key=lambda a: a[0])})
    if not candidates:
        return {"status": "nothing omitted", "passages": []}
    page, answers = "\n\n".join(_pages(part["scenes"]) for part in parts), {}
    for first in range(0, len(candidates), AT_A_TIME):
        some = candidates[first:first + AT_A_TIME]
        entry = calls.ask("omissions" + (f"-{first // AT_A_TIME + 1}" if len(candidates) > AT_A_TIME else ""), "omissions", parts[0]["teller"],
                          {"page": page, "passages": [{"number": c["number"], "by": c["item"]["by"], "text": c["item"]["text"].strip()} for c in some]})
        if not entry["issues"]:
            answers.update({x["number"]: x for x in entry["replies"][-1]["passages"]})
    records, filled = [], set()
    for c, unlike in zip(candidates, _unlike_the_page(calls, parts, candidates)):
        a, x, part = answers.get(c["number"]), c["item"], parts[c["part"]]
        alone, gap = bool(a) and only_bearer(a), (c["part"], *(near and near[2]["passage_id"] for near in (c["before"], c["after"])))
        # One for each gap, and none from a moment the chooser left out whole: those are June's to judge, on the sheet.
        back = alone and not c["deliberate"] and not c["moment_left_out"] and gap not in filled and _put_back(part, c, a)
        filled |= {gap} if back else set()
        records.append({"id": x["id"], "part": c["part"], "episode": x["episode"], "text": x["text"].strip(), "answer": a, "only_bearer": alone,
                        "unlike": unlike, "deliberate": c["deliberate"], "moment_left_out": c["moment_left_out"], "restored": back})
    return {"status": "checked" if len(answers) == len(candidates) else "partly checked" if answers else "failed", "passages": records}


def _put_back(part: dict, c: dict, answer: dict) -> bool:
    """Set a passage between its two neighbours, where both stand in one scene and the tense fits."""
    x, before, after = c["item"], c["before"], c["after"]
    if x["kind"] == "arrival" and x["text"].strip() == f"You settled in at {x['place']}.":
        return False   # only the name of the place, which says nothing a reader would miss
    voiced = x["text"] if x["by"] == "self" else (answer["in_voice"] or "").strip()
    if not (before and after and before[1] == after[1]) or not voiced or _dates("restored passage", voiced):
        return False
    scene = part["scenes"][after[1]]
    segments = scene["segments"]
    index = lambda s: next(i for i, y in enumerate(segments) if y is s)
    to = index(after[2])
    if index(before[2]) > to or scene.get("tense", x["tense"]) != x["tense"]:
        return False
    while to and segments[to - 1].get("kind") == "weave":   # the joining words lead into the passage after them
        to -= 1
    segments.insert(to, {"kind": "quote", "by": x["by"], "passage_id": x["id"], "text": voiced, "source_kind": x["kind"], "tense": x["tense"],
                         "only_bearer": True, **({"about": _about(x)} if x.get("about") else {}), **({"original": x["text"]} if x["by"] != "self" else {})})
    part["placed"].add(x["id"])
    part["shown"].append(x)
    return True


def _unlike_the_page(calls: Calls, parts: list[dict], candidates: list[dict]) -> list[float | None]:
    """How far each passage left out is from everything on the page. It only orders June's sheet; it never decides what stays."""
    if calls.dry_run or not calls.embedder:
        return [None] * len(candidates)
    page = [s["text"] for part in parts for scene in part["scenes"] for s in scene["segments"]]
    try:
        vectors = calls.embedder.embed([*page, *(c["item"]["text"] for c in candidates)], use_cache=False)
        return [1 - max(vmemory.cosine_similarity(v, p) for p in vectors[:len(page)]) for v in vectors[len(page):]]
    except Exception as exc:
        calls.log.append({"name": "omissions-similarity", "kind": "omissions", "file": "omissions-similarity", "replies": [], "issues": [str(exc)], "first_issues": []})
        return [None] * len(candidates)


def left_out_sheet(record: dict, parts: list[dict], seed: int) -> str:
    """June's sheet: the likeliest mistakes and three picked at random among the rest, in story order, beside the finished page."""
    if record["status"] == "failed":
        return "# Left out\n\nThe second look did not finish.\n"
    out = [x for x in record["passages"] if not x["restored"] and not any(
        s.get("passage_id") == x["id"] for scene in parts[x["part"]]["scenes"] for s in scene["segments"])]
    safe = [x for x in out if x["answer"] and not x["only_bearer"]]
    picked = random.Random(seed).sample(safe, min(3, len(safe)))
    record["random"] = [x["id"] for x in picked]
    likely = sorted((x for x in out if x not in picked), key=lambda x: (x["only_bearer"], x["unlike"] or 0), reverse=True)[:8]
    lines = ["# Left out", "", "Passages that are not in the story, each between the lines that stand around its place."]
    for n, x in enumerate((x for x in out if x in likely or x in picked), 1):
        at = {y["id"]: i for i, y in enumerate(parts[x["part"]]["items"])}
        page = [s for scene in parts[x["part"]]["scenes"] for s in scene["segments"] if s.get("passage_id") in at and not s.get("folded_in")]
        before = max((s for s in page if at[s["passage_id"]] < at[x["id"]]), default=None, key=lambda s: at[s["passage_id"]])
        after = min((s for s in page if at[s["passage_id"]] > at[x["id"]]), default=None, key=lambda s: at[s["passage_id"]])
        lines += ["", f"## {n}. Evening {x['episode']}", f"<!-- {x['id']} -->", "", f"*Before it:* {before['text'].strip() if before else '(the story opens here)'}", "",
                  f"> {x['text']}".replace("\n", "\n> "), "", f"*After it:* {after['text'].strip() if after else '(the story ends here)'}", "",
                  "- [ ] right to drop", "- [ ] should have stayed"]
    return "\n".join(lines) + "\n" if out else "# Left out\n\nNothing to look at.\n"


IN_PLACE, SIGNAL, LAST = "in the story", "in the story, word for word", "offered as a last line"
EVENT = "what is new in it is something that happened, and a journal may remember that wrongly"
SAID, MOSTLY, ENDS, NOWHERE, NO_ANSWER = ("the evening already says it", "the evening already says most of its sentence", "it belongs to the evening's last moment, and would give it away",
                                  "nothing comes before the last moment", "no usable answer")


def _fold_journal(calls: Calls, teller: Teller, pages: list[dict], looks_back: list[dict], by_id: dict[str, dict], tag: str) -> list[dict]:
    """Bring what a journal line adds back into the evening, as a thought at the moment it depends on [June, 2026-12-25].
    It is read against the finished page, so what was left out counts as unsaid and nothing is tied to it.

    A line about the evening's last moment is never slipped in just before it: that would give the ending away. On the
    last page it is offered to the ending step. Whatever has no place rests, and June's sheet says why.

    The journal's lines are also read against each other: one that has come in already counts as said, so that no thought
    comes into a story twice [June, 2026-12-27]."""
    out = []
    on_the_page = lambda words: bool(_bare(words)) and any(f" {_bare(words)} " in f" {_bare(told)} " for told in [
        *(seg["text"] for scene in pages for seg in scene["segments"]), *(r["line"] or "" for r in out)])
    for x in (x for mo in looks_back for x in mo["items"] if _placeable(x)):
        record = {"id": x["id"], "episode": x["episode"], "journal": x["text"].strip(), "new": [], "after": None, "line": None}
        out.append(record)
        there = [(scene, seg) for scene in pages for seg in scene["segments"] if not seg.get("folded_in") and by_id.get(seg.get("passage_id"), {}).get("episode") == x["episode"]]
        said = [(scene, seg) for scene, seg in there if seg["by"] == "self"]
        if x.get("must_keep"):
            scene = there[-1][0] if there else pages[-1]
            _set_after(scene, there[-1][1] if there else scene["segments"][-1], _journal_segment(x, x["text"], x["tense"]))
            record.update(result=SIGNAL, line=x["text"].strip())
            continue
        if not said:
            record["result"] = NOWHERE
            continue
        told = "\n".join(f"{n}. {seg['text'].strip()}" for n, (_, seg) in enumerate(said, 1))
        shown = {"text": x["text"].strip(), "passages": len(said), "fills": {"told": told, "Name": teller.name[:1].upper() + teller.name[1:]}}
        ask = lambda kind, more: calls.ask(f"{kind}-{x['id']}{tag}", kind, teller, {**shown, **more})
        earlier = [r["line"].strip() for r in out if r["line"]]
        entry = ask("journal_new", {"passages": len(said) + len(earlier), "fills": {**shown["fills"], "told": "\n".join(
            [told, *(f"{n}. {line}" for n, line in enumerate(earlier, len(said) + 1))])}} if earlier else {})
        if entry["issues"]:
            record["result"] = NO_ANSWER
            continue
        record["things"] = entry["replies"][-1]["things"]
        if not record["things"]:   # none of them could be found in the line, and all were let go
            record["result"] = NO_ANSWER
            continue
        record["new"] = new = [t["thing"].strip() for t in record["things"] if t["same"] == "no"]
        record["words"] = [t["words"].strip() for t in record["things"] if t["same"] == "no"]
        if not new:
            record["result"] = SAID
            continue
        # A journal may remember an event wrongly, which is a pleasure in a journal. Told as happening now it would be a fact.
        words, share = whole_sentences(x["text"], [t["words"] for t in record["things"] if t["same"] == "no" and t["what_it_is"] == "thought"],
                                       [t["words"] for t in record["things"] if t["what_it_is"] == "happened"])
        if not words:
            record["result"] = EVENT
            continue
        if on_the_page(words):   # word for word, whatever Gemma made of it
            record["result"] = SAID
            continue
        if share < SCRAP:
            record["result"] = MOSTLY
            continue
        entry = ask("journal_where", {"new": [t["thing"].strip() for t in record["things"] if t["same"] == "no" and t["what_it_is"] == "thought"]})
        if entry["issues"]:
            record["result"] = NO_ANSWER
            continue
        number, about = where_it_goes(entry["replies"][-1]), entry["replies"][-1]["speaks_of"].strip()
        last_moment = _last_moment([by_id[seg["passage_id"]] for _, seg in said])
        at = number or last_moment - 1   # what is about the whole evening comes just before its last moment begins
        if at < 1:
            record["result"] = NOWHERE
            continue
        scene, anchor = said[at - 1]
        record.update(about=about, after=anchor["text"].strip())
        ends = number and (number == len(said) or number >= last_moment and by_id[said[-1][1]["passage_id"]].get("exchange_id"))
        if ends and scene is not pages[-1]:
            record["result"] = ENDS
            continue
        # An impression is of one companion. Shown the others there too, Gemma gave its "they" to all of them.
        entry = calls.ask(f"journal_now-{x['id']}{tag}", "journal_now", teller, {"words": words.rstrip(";"), "about": _about(x) or about, "Name": shown["fills"]["Name"]})
        if entry["issues"]:
            record["result"] = NO_ANSWER
            continue
        line = in_the_present(entry["replies"][-1])
        if on_the_page(line):
            record["result"] = SAID
            continue
        record["line"] = line
        record["segment"] = _journal_segment(x, record["line"], scene["tense"])
        if ends:
            record["result"] = LAST
            continue
        _set_after(scene, anchor, record["segment"])
        record["result"] = IN_PLACE
    return out


def _set_after(scene: dict, anchor: dict, segment: dict) -> None:
    segments = scene["segments"]
    at = next(i for i, x in enumerate(segments) if x is anchor) + 1
    while at < len(segments) and segments[at].get("folded_in"):   # two thoughts at one moment keep the journal's order
        at += 1
    segments.insert(at, segment)


def _last_moment(said: list[dict]) -> int:
    """The number of the passage where the evening's last moment begins: its last exchange, or its last round alone."""
    key, n = lambda x: (x["round"], x.get("exchange_id")), len(said)
    while n > 1 and key(said[n - 2]) == key(said[-1]):
        n -= 1
    return n


def _journal_segment(x: dict, text: str, tense: str) -> dict:
    return {"kind": "quote", "by": "self", "passage_id": x["id"], "text": text, "source_kind": "journal", "tense": tense, "folded_in": True, "must_keep": x.get("must_keep", False),
            **({"about": _about(x)} if x.get("about") else {}), **({"original": x["text"]} if text != x["text"] else {})}


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?…])\s+|\n+", text) if _words(s)]


def _nearest_told(calls: Calls, part: dict, resting: list[dict]) -> None:
    """For each journal line left out, its sentence that is least like anything in the story, and the closest thing to it
    there. It only orders June's sheet: June's marks will say whether likeness or the count of new words is the better
    guide [June, 2026-12-25: "an empirical question"]."""
    page = [s for scene in part["scenes"] for seg in scene["segments"] for s in _sentences(seg["text"])]
    asked = [(r, s) for r in resting for s in _sentences(r["journal"])]
    if calls.dry_run or not calls.embedder or not page or not asked:
        return
    try:
        vectors = calls.embedder.embed([*page, *(s for _, s in asked)], use_cache=False)
        if len(vectors) != len(page) + len(asked):
            raise ValueError("embedding count did not match the sentences")
        for (r, sentence), v in zip(asked, vectors[len(page):]):
            alike, told = max(((vmemory.cosine_similarity(v, p), s) for p, s in zip(vectors, page)), key=lambda x: x[0])
            if "nearest" not in r or alike < r["nearest"]["alike"]:
                r["nearest"] = {"sentence": sentence, "alike": round(alike, 2), "told": told}
    except Exception as exc:
        calls.log.append({"name": "journal-nearest", "kind": "journal_new", "file": "journal-nearest", "replies": [], "issues": [str(exc)], "first_issues": []})


def _marked_new(r: dict) -> str:
    """The journal line with its new words in bold."""
    text = r["journal"]
    for words in sorted({w.strip(" .,;:!?") for w in r.get("words", [])} - {""}, key=len, reverse=True):
        text = re.sub(rf"(?<!\*)\b{re.escape(words)}(?!\w)", lambda m: f"**{m[0]}**", text, count=1, flags=re.I)
    return text


def journal_sheet(calls: Calls, parts: list[dict]) -> str:
    """June's sheet: the journal lines that came into the story, then those that did not, the least like it first."""
    came, stayed = [], []
    for part in parts:
        page = {s.get("passage_id"): s["text"].strip() for scene in part["scenes"] for s in scene["segments"]}
        lines, who = part.get("journal_lines", []), part["teller"].name[:1].upper() + part["teller"].name[1:]
        _nearest_told(calls, part, [r for r in lines if not page.get(r["id"])])
        back = {x["id"]: x["earlier"] for x in part.get("images") or [] if x["made"] and x["action"] == "back to the journal"}
        for r in lines:
            head = ["", f"### {who}, evening {r['episode']}", f"<!-- {r['id']} -->", ""]
            if on_page := page.get(r["id"]):
                where = "the story's last line" if r["result"] == LAST else f"straight after “{r['after']}”" if r["after"] else "the end of the evening"
                came += [*head, f"In the journal: {_marked_new(r)}", "", f"In the story: {on_page}", "", f"Where: {where}"]
                continue
            why = (f"it went in, and came back out because it only said over again what stands in “{back[r['id']]}”. It read: {r['line']}" if r["id"] in back else
                   f"a later step took it out again. It read: {r['line']}" if r["result"] in (IN_PLACE, SIGNAL) else
                   f"it belongs to the last moment, and the ending was left as it was. It would have read: {r['line']}" if r["result"] == LAST else f"{r['result']}.")
            near = r.get("nearest")
            stayed.append((near["alike"] if near else 2, [*head, f"In the journal: {_marked_new(r)}", "", f"Why it stayed there: {why}", "", *(
                [f"Closest in the story ({near['alike']:.2f} alike): “{near['told']}”" + (f", to its “{near['sentence']}”" if len(_sentences(r["journal"])) > 1 else ""), ""] if near else []),
                "- [ ] right to leave out", "- [ ] should have come in"]))
    if not came and not stayed:
        return "# Journal lines\n\nNo journal line was folded in.\n"
    out = ["# Journal lines", "", "New words are in **bold**."]
    out += ["", "## Came into the story", *came] if came else []
    if stayed:
        out += ["", "## Stayed in the journal", "", "The ones least like anything in the story come first. The likeness decides nothing: your marks will show whether it can be trusted.",
                *(line for _, lines in sorted(stayed, key=lambda x: x[0]) for line in lines)]
    return "\n".join(out) + "\n"


def _tell_one(calls: Calls, teller: Teller, nights: list[dict], older: list[dict], told_before: tuple[list, OtherAccounts, dict, dict],
              settings: dict, polish: bool, coda: bool, dice: vdice.Dice | None = None, journal_ending: str | None = None,
              installments: Iterable[dict] = (), through: int = 0) -> dict[str, Any]:
    """One resident's pages, from the nights to the finished scenes. A coda is one scene, told the same way."""
    tag, told = "-coda" if coda else "", moments(nights)
    met, review = _compare(calls, teller, told, *told_before, tag)
    by_night = {n["episode"]: n for n in [*older, *nights]}
    met_before = readers_have_met(installments, teller.resident, through)
    told = _choose(calls, teller, told, by_night, older, met, settings["max_lookup_rounds"], tag, met_before)
    kept, items = [mo for mo in told if mo["keep"] == "yes"], [x for mo in told for x in mo["items"]]
    by_id = {x["id"]: x for x in items}
    names = {rid: name for n in by_night.values() for rid, name in n["names"].items()}
    recent_openings = _recent_openings(calls.out.parent, installments, settings["recent_ledger_installments"])
    # A woven journal waits for the finished page. An evening that kept nothing else has only its journal to tell.
    lived = {mo["episode"] for mo in kept if mo["part"] != JOURNAL}
    looks_back = [mo for mo in kept if journal_ending == "woven" and mo["part"] == JOURNAL and mo["episode"] in lived]
    scenes = _arrange_each_night(calls, teller, [mo for mo in kept if not any(mo is x for x in looks_back)], met, coda, tag,
                                 "alone" if journal_ending else None, met_before, by_night, recent_openings)
    let_go = _keep_wondering(items, scenes)
    once = _once_each(items, scenes)
    lines = _told_twice(calls, teller, scenes, by_id, names, tag)
    lines += _fit_lines(calls, teller, scenes, by_id, names, tag, by_night)
    outcomes = _place_outcomes(calls, teller, scenes, items, once, tag)
    shown_after = {x["id"] for x in lines if x["result"] == SHOWN_AFTER}
    plan = plan_slots(items, scenes, {x["id"] for mo in told if mo["keep"] == "no" for x in mo["items"]} | set(once) | shown_after)
    introduce(items, scenes, plan, _looks(teller, names), met_before)
    know_again(items, scenes, plan, [m["known_again_by"] for m in met.values() if m.get("known_again_by")])
    mended = {x["id"]: x["mended"] for x in lines if x["mended"]}
    once |= {x["id"]: x["told_by"] for x in lines if x["id"] in shown_after}
    gaps = _leave_empty(calls, teller, scenes, plan, by_id, mended, tag)
    _facts_once(plan)
    pages = _weave(calls, teller, scenes, plan, items, by_night, mended, coda, dice, met_before,
                   recent_openings)
    journal_lines = _fold_journal(calls, teller, pages, looks_back, by_id, tag)
    placed = {i for s in scenes for i in s["placed"]} | {x["id"] for x in journal_lines if x["result"] in (IN_PLACE, SIGNAL)}
    material = {x["id"] for slots in plan for s in slots for x in [*s["items"], *s["around"]]}
    return {"teller": teller, "scenes": pages, "journal_lines": journal_lines, "moments": told, "lines": lines, "review": review, "nights": by_night, "once": once, "gaps": gaps, "outcomes": outcomes,
            "plan": plan, "items": items, "let_go": let_go, "tag": tag,
            "tally": _tally([n for n in by_night.values() if n["episode"] in {x["episode"] for x in items}], items, placed, plan, let_go), "placed": placed, "material": material, "shown": [x for x in items if x["id"] in placed | material]}


def _finish_part(calls: Calls, part: dict, settings: dict, polish: bool, installments: list[dict]) -> None:
    teller, pages, tag = part["teller"], part["scenes"], part["tag"]
    part["echoes"] = _echoes(calls, teller, pages, tag) if settings["echo_pass"] and vwords.lifting() else []
    part["images"] = _images(calls, teller, pages, installments, settings["recent_ledger_installments"], tag, cut=settings["image_cuts"]) if settings["echo_pass"] else []
    for x in (x for x in part["items"] if x.get("must_keep")):
        if not any(seg.get("passage_id") == x["id"] and seg["text"] == x["text"] for scene in pages for seg in scene["segments"]):
            raise Stopped(f"Required passage `{x['id']}` is missing or changed on the finished page.")
    page_ids = {s.get("passage_id") for scene in pages for s in scene["segments"]}
    part["placed"] = {x["id"] for x in part["items"] if x["id"] in page_ids}
    part["shown"] = [x for x in part["items"] if x["id"] in part["placed"] | part["material"]]
    part["tally"] = _tally([n for n in part["nights"].values() if n["episode"] in {x["episode"] for x in part["items"]}],
                           part["items"], part["placed"], part["plan"], part["let_go"])


def _how_they_tell(character: dict) -> str:
    telling = character.get("storytelling") or {}
    return "\n".join(f"- {telling[k]}" for k in ("for_arranging", "for_joining") if telling.get(k))


def _ending(calls: Calls, part: dict, *, can_cut: bool = True) -> dict:
    """Choose only among saved passages belonging to the last scene."""
    if not part["scenes"] or not part["scenes"][-1]["segments"]:
        return {"status": "no scene", "choice": "leave"}
    scene = part["scenes"][-1]
    segments = scene["segments"]
    items, positions = part["items"], {x["id"]: i for i, x in enumerate(part["items"])}
    present = {s.get("passage_id") for sc in part["scenes"] for s in sc["segments"]}
    options, targets = [], {}
    def add(direction, text, tail, target):
        number = len(options) + 1
        options.append({"number": number, "direction": direction, "text": text, "tail": tail})
        targets[number] = (direction, target)
    def protected(s):
        return any(s.get(k) for k in ("must_keep", "only_bearer", "has_outcome", "has_move", "image_changed", "image_first", "dependency", "holds_later")) or s.get("source_kind") in ("action", "wondering", "outcome", "startle", "arrival", "parting")
    if can_cut:
        for i, segment in enumerate(segments[:-1]):
            if segment.get("passage_id") not in positions or any(protected(s) for s in segments[i + 1:]):
                continue
            add("earlier", segment["text"], "\n\n".join(s["text"] for s in segments[i + 1:]), i)
    last_id = segments[-1].get("passage_id")
    if last_id in positions:
        for mo in part["moments"]:
            if not any(x["id"] == last_id for x in mo["items"]):
                continue
            for x in mo["items"]:
                if positions[x["id"]] > positions[last_id] and x["id"] not in present and x["by"] == "self" and x["tense"] == scene["tense"] and _placeable(x):
                    add("later", x["text"], "", {"kind": "quote", "text": x["text"], "passage_id": x["id"], "by": x["by"], "tense": x["tense"],
                                                 "source_kind": x["kind"], "must_keep": x.get("must_keep", False), **({"about": _about(x)} if x.get("about") else {})})
            break
    for x in part.get("journal_lines", []):
        if x["result"] == LAST and x["segment"]["passage_id"] not in present:
            add("later", x["line"], "", x["segment"])
    material = {"scene": _page(segments), "settings": _how_they_tell(part["teller"].character), "options": options}
    try:
        entry = calls.ask("ending", "ending", part["teller"], material)
    except CutOff:
        raise
    except Exception as exc:
        calls.log.append({"name": "ending", "kind": "ending", "file": "ending", "replies": [], "issues": [str(exc)], "first_issues": []})
        return {"status": "failed", "choice": "leave"}
    if entry["issues"] or not entry["replies"]:
        return {"status": "failed", "choice": "leave"}
    reply = entry["replies"][-1]
    number, said = reply["choice"], {k: reply[k] for k in ("what_it_leaves", "lands", "what_goes_with_it")}
    if number == 0 or reply["can_be_let_go"] == "no":
        return {"status": "checked", "choice": "leave", **said}
    direction, target = targets[number]
    removed = []
    if direction == "earlier":
        removed = [{"id": x.get("passage_id") or x.get("segment_id"), "text": x["text"]} for x in segments[target + 1:]]
        del segments[target + 1:]
    else:
        segments.append(target)
    page_ids = {s.get("passage_id") for sc in part["scenes"] for s in sc["segments"]}
    part["placed"] = {x["id"] for x in items if x["id"] in page_ids}
    part["shown"] = [x for x in items if x["id"] in part["placed"] | part["material"]]
    part["tally"] = _tally([n for n in part["nights"].values() if n["episode"] in {x["episode"] for x in items}], items, part["placed"], part["plan"], part["let_go"])
    selected = segments[-1].get("passage_id") or segments[-1].get("segment_id")
    return {"status": "checked", "choice": direction, **said, "selected": selected, "removed": removed}


def _continuity_facts(night: dict | None) -> dict | None:
    """Use the saved evening's movements and lines, with missing records left unknown."""
    if not night or any(str(x).endswith(("-places", "-transcript")) for x in night.get("unknown", [])):
        return None
    facts, lines = [], []
    for x in night.get("items", []):
        if x.get("by") == "narrator":
            lines.append(x["text"])
        for fact in x.get("facts", []):
            if fact not in facts:
                facts.append(fact)
    return {"saved_lines": lines, "facts": facts, "unknown": night.get("unknown", [])}


def _continuity(calls: Calls, parts: list[dict], installments: Iterable[dict], prior_timelines: dict[str, list[dict]]) -> dict:
    """One read of the finished story against its evenings and any earlier tellings."""
    units, missing, checks = [], [], []
    for part in parts:
        episodes = sorted({ep for scene in part["scenes"] for ep in scene.get("episodes", [])})
        for ep in episodes:
            pages = [s for s in part["scenes"] if ep in s.get("episodes", [])]
            unit = {"episode": ep, "resident": part["teller"].resident, "name": part["teller"].name,
                    "page": _pages(pages), "facts": _continuity_facts(part["nights"].get(ep)),
                    "telling": _how_they_tell(part["teller"].character)}
            units.append(unit)
            if unit["facts"] is None:
                missing.append({"episode": ep, "resident": unit["resident"], "reason": "The saved evening is missing."})
    shown = []
    def number(unit):
        if not any(x is unit for x in shown):
            shown.append(unit)
        return next(n for n, x in enumerate(shown, 1) if x is unit)
    def add(kind, first, second, source=None):
        checks.append({"number": len(checks) + 1, "kind": kind, "first": number(first), "second": number(second),
                       "episodes": [first["episode"], second["episode"]], "source": source})
    for i, first in enumerate(units):
        for second in units[i + 1:]:
            if first["episode"] != second["episode"] and first["facts"] is not None and second["facts"] is not None:
                a, b = sorted((first, second), key=lambda x: x["episode"])
                add("between evenings", a, b)
    root = calls.out.parent / "episodes"
    for prior in installments:
        try:
            story = _read_json(root / prior["folder"] / "story.json")
        except (OSError, ValueError, KeyError, TypeError):
            if any((u["episode"] in [*prior.get("episodes_covered", []), *prior.get("lookup_episodes_used", [])] and u["resident"] != prior.get("pov_resident")) or
                   (u["episode"] == (prior.get("coda") or {}).get("episode") and u["resident"] != (prior.get("coda") or {}).get("resident")) for u in units):
                missing.append({"story": prior.get("folder"), "reason": "The earlier pages are missing."})
            continue
        accounts = [(prior.get("pov_resident"), prior.get("pov_name") or prior.get("pov_resident"), story.get("scenes") or [])]
        if prior.get("coda"):
            accounts.append((prior["coda"].get("resident"), prior["coda"].get("resident"), story.get("coda_scenes") or []))
        for who, name, scenes in accounts:
            for unit in units:
                if who == unit["resident"]:
                    continue
                ep = unit["episode"]
                prior_scenes = [s for s in scenes if ep in s.get("episodes", [])]
                if not prior_scenes:
                    if (ep in [*prior.get("episodes_covered", []), *prior.get("lookup_episodes_used", [])] and who == prior.get("pov_resident")) or (ep == (prior.get("coda") or {}).get("episode") and who == (prior.get("coda") or {}).get("resident")):
                        missing.append({"story": prior.get("folder"), "episode": ep, "reason": "The earlier scene is missing."})
                    continue
                prior_night = next((n for n in prior_timelines.get(who, []) if n["episode"] == ep), None)
                prior_facts = _continuity_facts(prior_night)
                if prior_facts is None or unit["facts"] is None:
                    missing.append({"story": prior.get("folder"), "episode": ep, "reason": "The saved evening is missing."})
                    continue
                sheet = parts[0]["teller"].worldbuilding / "characters" / f"{who}.toml"
                try:
                    telling = _how_they_tell(tomllib.loads(sheet.read_text(encoding="utf-8")))
                except (OSError, ValueError):
                    telling = ""
                first = {"episode": ep, "resident": who, "name": name, "page": _pages(prior_scenes), "facts": prior_facts, "telling": telling}
                add("same evening", first, unit, prior.get("folder"))
    if not checks:
        return {"status": "unknown" if missing else "nothing to compare", "findings": [], "unknown": missing}
    material = {"evenings": [{"number": n, **{k: x[k] for k in ("name", "episode", "page", "facts", "telling")}} for n, x in enumerate(shown, 1)], "checks": checks}
    try:
        entry = calls.ask("continuity", "continuity", parts[0]["teller"], material)
    except CutOff:
        raise
    except Exception as exc:
        calls.log.append({"name": "continuity", "kind": "continuity", "file": "continuity", "replies": [], "issues": [str(exc)], "first_issues": []})
        return {"status": "failed", "findings": [], "unknown": missing}
    if entry["issues"] or not entry["replies"]:
        return {"status": "failed", "findings": [], "unknown": missing}
    reply = entry["replies"][-1]
    answers = {x["number"]: x for x in reply["checks"]}
    return {"status": "checked", "unknown": missing, "findings": [
        {"kind": x["kind"], "episodes": x["episodes"], "source": x["source"], **answers[x["number"]]} for x in checks]}


# ============================================================================
# Telling an installment
# ============================================================================

def _evenings(episodes: list[int]) -> str:
    if len(episodes) == 1:
        return f"Evening {episodes[0]}"
    if len(episodes) > 2 and episodes == list(range(episodes[0], episodes[-1] + 1)):
        return f"Evenings {episodes[0]} to {episodes[-1]}"
    return f"Evenings {', '.join(map(str, episodes[:-1]))} and {episodes[-1]}"


def _happenings(told: dict) -> list[dict]:
    """The happenings on these pages, with this resident's line and the saved name for the record."""
    names = {k: v for n in told["nights"].values() for k, v in n["happening_names"].items()}
    first = {}
    for x in told["shown"]:
        if x["happening_id"]:
            first.setdefault(x["happening_id"], x["text"].strip())
    return [{"happening_id": id_, "hint": text, "name": names.get(id_)} for id_, text in first.items()]


def _title_and_record(calls: Calls, told: dict, recent: list[str], episodes: list[int]) -> dict[str, Any]:
    story, happenings = _pages(told["scenes"]), _happenings(told)
    entry = calls.ask("title", "title", told["teller"], {"story": story, "recent": recent, "hours": _hours_of(told["scenes"])})
    if entry["issues"]:
        calls.stop(entry)
    titles = [entry["replies"][-1][key].strip() for key in ("title_one", "title_two")]
    title = titles[0]
    entry = calls.ask("record", "record", told["teller"], {
        "story": story, "hours": _hours_of(told["scenes"]), "happenings": [{k: h[k] for k in ("happening_id", "hint")} for h in happenings]})
    record = entry["replies"][-1] if not entry["issues"] else None
    how = {h["happening_id"]: h["how_it_appeared"] for h in record["happenings"]} if record else {}
    return {"title": title, "title_one": titles[0], "title_two": titles[1], "record_missing": record is None, "reader_summary": record["reader_summary"] if record else None,
            "happenings_shown": [{"happening_id": h["happening_id"], "name": h["name"], "how_it_appeared": how.get(h["happening_id"])} for h in happenings]}


def _world_of(story: Path) -> Path:
    """The world files beside this story folder (a pilot has its own), or else the configured ones."""
    beside = Path(story).resolve().parent / "worldbuilding"
    return beside if beside.is_dir() else config.story_paths()["worldbuilding"]


def _with_the_household(story: Path, settings: dict) -> dict:
    """An empty `core_residents` means whoever lives in the house, by the sheets beside this story."""
    if settings["core_residents"]:
        return settings
    sheets = {p.stem: tomllib.loads(p.read_text(encoding="utf-8")) for p in sorted((_world_of(story) / "characters").glob("*.toml")) if not p.name.startswith("_")}
    return {**settings, "core_residents": [rid for rid, sheet in sheets.items() if vcast.nature_of(sheet)["lives_here"]]}


def _whose_turn(story: Path, through: int, state: dict, settings: dict, resident: str | None) -> dict[str, Any] | None:
    nights = attendance(vchron.load_ledger(story))
    if resident is None:
        characters_dir = _world_of(story) / "characters"
        needed = {}
        for rid in nights:
            sheet = characters_dir / f"{rid}.toml"
            if sheet.is_file():
                data = tomllib.loads(sheet.read_text(encoding="utf-8"))
                value = (data.get("storytelling") or {}).get("nights_needed")
                if value is not None:
                    if type(value) is not int or value < 1:
                        raise ValueError(f"{sheet}: storytelling.nights_needed must be a positive integer")
                    needed[rid] = value
        return select_pov(through, nights, state, {**settings, "nights_needed": needed})
    untold = {rid: [e for e in seen if state["last_pov_episode"].get(rid, 0) < e <= through] for rid, seen in nights.items()}
    if not untold.get(resident):
        raise ValueError(f"{resident!r} has no untold nights through {through}")
    here = sorted(rid for rid, seen in nights.items() if through in seen and untold[rid])
    return {"pov_resident": resident, "untold": untold[resident], "coda": _select_coda(through, resident, here, untold, state, settings)}


def tell(story: Path, runs: Path | None, out: Path, through: int, settings: dict, caller: Callable, *, resident: str | None = None,
         polish: bool = True, prompts: Path | None = None, reuse: Path | None = None, dry_run: bool = False, seed: int | None = None) -> tuple[Path | None, dict | None]:
    """Tell the installment that falls after night `through`. Returns the folder of its calls and its record;
    the record is None when the story had to stop, and both are None when it is nobody's turn.

    `out` keeps its own state (`state/storyteller.json`), so telling night after night into one folder lets each
    installment know the ones before it. Telling the latest night again redoes that installment.
    """
    story, out = Path(story).resolve(), Path(out).resolve()
    if any(out == Path(p).resolve() or Path(p).resolve() in out.parents for p in (story, runs) if p):
        raise ValueError("--out must be outside the story and runs folders")
    _check_prompts_folder(prompts)
    settings = _with_the_household(story, settings)
    state = load_state(out, settings)
    if any(i["dry_run"] != dry_run for i in state["installments"]):
        raise ValueError(f"{out} holds {'real' if dry_run else 'dry-run'} installments; use another --out")
    latest = max((i["episode"] for i in state["installments"]), default=0)
    if latest > through:
        raise ValueError(f"{out} already holds an installment told after night {latest}")
    redo = latest == through
    if redo:
        if seed is None:
            seed = state["installments"][-1].get("seed")
        state = state_before_latest(out, settings)
    turn = _whose_turn(story, through, state, settings, resident)
    if turn is None:
        return None, None

    def lines_of(rid: str) -> list[dict]:
        return [timeline(n) for n in load_nights(story, rid, runs, through)]

    rid, coda, installments = turn["pov_resident"], turn["coda"], state["installments"]
    dice = vdice.Dice(seed)
    sheet = _world_of(story) / "characters" / f"{rid}.toml"
    character = tomllib.loads(sheet.read_text(encoding="utf-8")) if sheet.exists() else {}
    odds = (character.get("storytelling") or {}).get("journal_ending")
    journal_ending = dice._pick("journal ending", rid, odds) if odds else None
    names = {i["installment"]: i["pov_name"] for i in installments}
    shown = {i["installment"]: set(i["passages_shown"]) for i in installments}
    other_ids = {i["pov_resident"] for i in installments} | {i["coda"]["resident"] for i in installments if i.get("coda")}
    others = {who: lines_of(who) for who in other_ids}
    folder = _new_folder(out, f"night-{through:03d}-{rid}")
    emb = config.embedding_settings()
    embedder = vmemory.OllamaEmbedder(model=emb["model"], url=emb["url"], num_gpu=0) if caller is ollama and not dry_run else None
    calls = Calls(caller, folder, prompts, reuse, embedder=embedder, dry_run=dry_run)
    vchron._write_json(folder / "run.json", {"model": MODEL, "num_ctx": NUM_CTX, "through": through, "turn": turn, "polish": polish, "dry_run": dry_run,
                                            "prompts": str(prompts) if prompts else "prompts/", "reuse": str(reuse) if reuse else None, "settings": settings, "seed": dice.seed})

    def pages(who: str, episodes: list[int], as_coda: bool) -> dict:
        everything = lines_of(who)
        nights = [n for n in everything if n["episode"] in episodes]
        name = next((r["name"] for r in load_nights(story, who, runs, through) if r["name"]), None) or \
            vctx.extract_cast_entries((_world_of(story) / "seed.md").read_text(encoding="utf-8"))[who]["name"]
        mode = next((n["perspective_mode"] for n in reversed(nights) if n["perspective_mode"]), None) or config.perspective_mode()
        shared, accounts = overlap(nights, installments, others)
        older = [] if as_coda else [n for n in everything if n["episode"] not in episodes]
        return _tell_one(calls, Teller(who, name, mode, _world_of(story), story), nights, older, (shared, accounts, names, shown), settings, polish, as_coda, dice, journal_ending if not as_coda else None, installments, through)

    def not_told(stop: Stopped) -> tuple[Path, None]:
        again = (f"\n\nThe answers it had are saved here. To go on from them, tell it again with `--reuse` and this folder, and `--seed {dice.seed}`."
                 if isinstance(stop, CutOff) else "")
        vchron._atomic_write_text(folder / "failure.md", f"# No installment after night {through} ({rid})\n\n{stop}\n\nThe state is as it was.{again}\n")
        return folder, None

    try:
        told = pages(rid, turn["untold"], False)
    except Stopped as stop:
        return not_told(stop)
    closing, coda_failure = None, None
    if coda:
        try:
            closing = pages(coda["resident"], [coda["episode"]], True)
        except CutOff as stop:
            return not_told(stop)
        except Stopped as stop:   # the story stands without its closing scene, and that night stays untold
            coda_failure = str(stop)

    try:
        parts = [told] + ([closing] if closing else [])
        omission_record = _omissions(calls, parts)
        if polish:   # after a passage has gone back in, so a jump beside it can be mended
            for part in parts:
                _polish(calls, part["teller"], part["scenes"], settings["max_quote_edit_ratio"], part["tag"], part["items"], part["plan"], part["nights"])
        for part in parts:
            _finish_part(calls, part, settings, polish, installments)
        ending_record = _ending(calls, parts[-1])
        if settings.get("paragraph_pass"):
            for part in parts:
                _paragraphs(calls, part["teller"], part["scenes"], part["tag"], part["items"], part["nights"])
        left_out, journal_lines = left_out_sheet(omission_record, parts, dice.seed), journal_sheet(calls, parts)
        continuity = _continuity(calls, parts, installments, others)
        notes = _title_and_record(calls, told, [title for i in installments[-settings["recent_ledger_installments"]:] for title in (i.get("title_one", i["title"]), i.get("title_two")) if title] if settings["recent_ledger_installments"] else [], turn["untold"])
    except Stopped as stop:
        return not_told(stop)

    installment = {
        "episode": through, "pov_resident": rid, "pov_name": told["teller"].name, "episodes_covered": turn["untold"],
        "lookup_episodes_used": sorted({x["episode"] for x in told["shown"]} - set(turn["untold"])), **notes,
        "perspective_mode": told["teller"].mode, "places_visited": list(dict.fromkeys(p for s in told["scenes"] for p in s["places"])),
        "companions_seen": sorted({c for s in told["scenes"] for c in s["companions"]}),
        "passages_shown": [x["id"] for x in told["shown"] if x["id"] in told["placed"]],
        "exchanges_shown": sorted({x["exchange_id"] for x in told["shown"] if x["exchange_id"]}),
        "coda": coda if closing else None, "polished": polish, "dry_run": dry_run, "tally": told["tally"], "seed": dice.seed, "journal_ending": journal_ending,
        "image_changes": told["images"] + (closing["images"] if closing else []), "omissions": omission_record, "ending": ending_record, "did_not_run": did_not_run(calls.log),
        "continuity": continuity}
    story_md = story_text(installment, told, closing)
    files = {"story.md": story_md, "left-out.md": left_out, "story.json": json.dumps({**installment, "scenes": told["scenes"], "coda_scenes": closing["scenes"] if closing else []},
                                                            ensure_ascii=False, indent=1) + "\n"}
    times = "" if dry_run else call_times.report(folder)
    for name, text in {**files, "journal-lines.md": journal_lines, **({call_times.REPORT: times} if times else {}), "reading.md": reading_text(installment, told, closing, calls.log, coda_failure)}.items():
        vchron._atomic_write_text(folder / name, text)
    save = redo_latest if redo else save_installment
    return folder, save(out, out / "episodes", installment, files, settings)


# ============================================================================
# The pages, for readers and for review
# ============================================================================

def story_text(installment: dict, told: dict, closing: dict | None, pages: Callable[[list[dict]], str] = _pages) -> str:
    out = [f"# {installment['title']}", *([f"# {installment['title_two']}"] if installment.get("title_two") else []), f"*{told['teller'].name}, {_evenings(installment['episodes_covered']).lower()}*", pages(told["scenes"])]
    if closing:
        last = told["scenes"][-1].get("episodes", []) if told["scenes"] else []
        first = closing["scenes"][0].get("episodes", []) if closing["scenes"] else []
        out += ["* * *" if last and first and last[-1] != first[0] else "<br>", f"*{closing['teller'].name}*", pages(closing["scenes"])]
    return "\n\n".join(out) + "\n"


def _marked(scenes: list[dict]) -> str:
    def show(x: dict) -> str:
        text = x["text"].strip()
        if x["kind"] == "weave":
            was = f"\n\n**[before polish ({x['issue']}): {x['before_polish']}]**" if "before_polish" in x else ""
            was += f"\n\n**[before an image was eased: {x['before_echoes']}]**" if "before_echoes" in x else ""
            was += f"\n\n**[before the image changed: {x['before_images']}]**" if "before_images" in x else ""
            return f"**[woven]** {text}{was}"
        notes = [f"**[mended: {x['original'].strip()}]**"] if "original" in x else []
        notes += [f"**[an image eased: {x['before_echoes'].strip()}]**"] if "before_echoes" in x else []
        notes += [f"**[before the image changed: {x['before_images'].strip()}]**"] if "before_images" in x else []
        notes += [f"**[quote edit: {x['before_polish'].strip()}]**"] if "before_polish" in x else []
        return " ".join([*(["**[Narrator]**"] if x["by"] == "narrator" else []), text, *notes])
    return _join_scenes(scenes, lambda s: "\n\n".join(show(x) for x in s["segments"]))


def _left_out(told: dict) -> list[str]:
    """Every moment and passage that is not on the page, in full, and why."""
    out = []
    texts = {x["id"]: x["text"] for mo in told["moments"] for x in mo["items"]}
    rests = {x["id"]: x["result"] for x in told.get("journal_lines", [])}
    for mo in told["moments"]:
        gone = [x for x in mo["items"] if x["id"] not in told["placed"] | told["material"]]
        if not gone:
            continue
        rows = [f"### Moment {mo['moment']}, evening {mo['episode']}, {mo['part']} ({mo['place']})\n",
                f"**Not kept.** {mo['why']}\n" if mo["keep"] == "no" else f"**Kept, but without these.** {mo['why']}\n"]
        for x in gone:
            why = "" if mo["keep"] == "no" else (
                f" ({rests[x['id']]})" if x["id"] in rests else
                " (the attempt went another way)" if x.get("went_another_way") else
                " (no name saved for whom it is about)" if _nameless(x) else
                " (background)" if x["kind"] in NEVER_OPENS_A_SLOT else
                f" (`{told['once'][x['id']]}` already tells it)" if x["id"] in told["once"] else
                " (not placed by `arrange`)" if x["by"] == "self" else " (not placed or folded in, and no open slot reached it)")
            rows.append(f"- `{x['id']}` {x['by']}, {x['kind']}{why}: {x['text'].strip()}")
            if mo["keep"] == "yes" and x["id"] in told["once"]:   # side by side: would a reader still know what happened?
                rows.append(f"  - on the page instead: {texts[told['once'][x['id']]].strip()}")
        out.append("\n".join(rows))
    return out or ["Nothing."]


def _choices(entry: dict) -> str:
    out = [f"### {entry['file']}"]
    if entry["first_issues"]:
        out.append("Retried, because:\n" + "\n".join(f"- {i}" for i in entry["first_issues"]))
    if entry["issues"]:
        out.append("Still wrong after the retry:\n" + "\n".join(f"- {i}" for i in entry["issues"]))
    out.append("```json\n" + json.dumps(entry["replies"][-1] if entry["replies"] else None, ensure_ascii=False, indent=1) + "\n```")
    return "\n\n".join(out)


READING_MISSED = "> **These steps did not run, so nothing below shows what they would have found:**\n\n{steps}"


def did_not_run(log: list[dict]) -> list[dict]:
    """Steps that gave no answer at all. What they were to look for was never looked for, which is not the same as finding nothing."""
    return [{"step": x["name"], "why": x["issues"][0]} for x in log if x["issues"] and not x["replies"]]


def _shared_in_bold(text: str, note: str) -> str:
    """A sentence with the words it has in a row with the note in bold, so that a reader can see at once what was copied."""
    found = list(re.finditer(r"[A-Za-z'’]+", text))
    said, runs = [w[0].lower().replace("’", "'") for w in found], _runs(note)
    marked = {i + k for i in range(len(said) - A_RUN + 1) if tuple(said[i:i + A_RUN]) in runs for k in range(A_RUN)}
    for i in sorted(marked, reverse=True):
        if i + 1 not in marked:
            text = text[:found[i].end()] + "**" + text[found[i].end():]
        if i - 1 not in marked:
            text = text[:found[i].start()] + "**" + text[found[i].start():]
    return text


def _cut_for_repeating(part: dict, who: str) -> list[str]:
    """What stayed out of the story, or was taken out, because it copied a private note or said a thing again [June, 2026-12-27:
    "i want to see what gets cut"]. It is there when nothing was, so that silence is never mistaken for a step not run."""
    copied = [x for scene in part["scenes"] for x in scene.get("copied", [])]
    out = [f"## Joining sentences that copied a private note: {who}", f"The rule: {A_RUN} words in a row. The words they share are in **bold**." if copied else
           f"None. The rule: {A_RUN} words in a row."]
    out += ["\n\n".join(f"`{x['slot']}` ({'still in the story: its place also had an outcome, a move or an introduction to tell' if x['stayed'] else 'taken out'})\n\n"
                        f"The sentence: {_shared_in_bold(x['text'], x['copied'])}\n\nThe note: {_shared_in_bold(x['copied'], x['text'])}" for x in copied)] if copied else []
    if lines := part.get("journal_lines"):
        again = [r for r in lines if r["result"] in (SAID, MOSTLY)]
        out += [f"## Journal lines left out for saying a thing again: {who}", "\n".join(f"- {_marked_new(r)} ({r['result']})" for r in again) if again else "None.",
                "Every journal line, and where it went, is in [journal-lines.md](journal-lines.md)."]
    return out


def reading_text(installment: dict, told: dict, closing: dict | None, log: list[dict], coda_failure: str | None) -> str:
    """The review page: the story with its seams showing, what is missing from it, and what every call chose."""
    out = [*([READING_MISSED.format(steps="\n".join(f"- `{x['step']}`: {x['why']}" for x in installment["did_not_run"]))] if installment.get("did_not_run") else []),
           story_text(installment, told, closing, _marked).rstrip()]
    if coda_failure:
        out.append(f"**The closing scene was left out.** {coda_failure}")
    if installment["record_missing"]:
        out.append("**The notes for our records are missing** (`record` had no usable answer).")
    if continuity := installment.get("continuity"):
        out += ["## Evenings together", f"Status: {continuity['status']}."]
        for f in continuity["findings"]:
            out.append(f"- {f['kind']}, evenings {', '.join(map(str, f['episodes']))}: do they disagree? {f['contradiction']}. {f['what_disagrees']} "
                       f"(The creature notices: {f['creature_notices']}.) Passed over: {f['what_is_passed_over'] or 'nothing'} "
                       f"(large: {f['large']}; like them: {f['like_them']}.)")
        out += [f"- Unknown: {x.get('story', '')} {x.get('episode', '')} {x['reason']}" for x in continuity["unknown"]]
    for part in (told, closing):
        if not part:
            continue
        who = part["teller"].name
        tally = part["tally"]
        rows = [f"- {kind.replace('_', ' ')}: {v['kept'] if v['kept'] is not None else 'unknown'} kept / {v['available']} available" for kind, v in tally.items()]
        out += [f"## Tally: {who}", "\n".join(rows), "Wondering counts passages placed; open questions in the saved facts are separate inputs. Code cannot verify whether a writer conveyed a move. "
                f"Open questions given to the chooser: {tally['wondering']['given_to_chooser']}; moves given to a gap writer: {tally['moves']['given_to_gap_writer']}.",
                *(f"Wondering let go: “{x['text']}” ({x['why']})" for x in tally["wondering"].get("let_go", []))]
        out += [f"## Left out: {who}", "\n\n".join(_left_out(part))]
        if part.get("images"):
            out += [f"## Images revisited: {who}", "\n\n".join(
                f"`{x['id']}` ({x['action']}, {'made' if x['made'] else 'only suggested: the page is as it was'})\n\n"
                f"The picture: {x['picture']}\n\nWhere it stays: {x['earlier']}\n\nBefore: {x['before']}\n\nAfter: {x['after'] or '(left out)'}"
                for x in part["images"])]
        out += _cut_for_repeating(part, who)
        unclear = [f"evening {n['episode']}: {', '.join(n['unknown'])}" for n in part["nights"].values() if n["unknown"]]
        if unclear:
            out.append("The saved files cannot say: " + "; ".join(unclear))
        out += [f"## To raise: {who}", "Names the Diviner gave these evenings' happenings, and every Narrator line used, to read against them. "
                "Code does not compare them; a line that uses a name has been left as it is.",
                "\n".join(f"- name: {name}" for n in part["nights"].values() for name in dict.fromkeys(n["happening_names"].values())),
                "\n".join(f"- `{x['id']}`: {x['text'].strip()}" for x in part["shown"] if x["by"] == "narrator")]
        if part["review"]:
            out += [f"## Moments readers had met: {who}", "\n".join(
                f"- Moment {r['moment']}, against installment {r['installment']}: {r['comparison']} ({', '.join(r['passages']) or 'no passages'}). {r['what_differs'] or ''}"
                for r in part["review"])]
    return "\n\n".join([*out, "## What each call chose", *(_choices(e) for e in log)]) + "\n"


# ============================================================================
# Callers, and trying one call again
# ============================================================================

MODEL, NUM_CTX = "gemma4:26b", 65536   # the context every other call uses, so the model is not loaded again


def ollama(call: dict, messages: list[dict], schema: dict, temperature: float) -> dict:
    print(f"  {call['name']} ...", flush=True)
    return vcurrents.call_ollama(MODEL, messages, NUM_CTX, temperature, False, schema=schema)


def stand_in(call: dict, messages: list[dict], schema: dict, temperature: float) -> dict:
    """A plausible reply without a model, so a dry run shows every prompt with real material."""
    kind, m = call["kind"], call["material"]
    if kind == "compare":
        reply = {"comparison": "differ", "showing_passages": [m["passages"][-1]["letter"]], "what_differs": "(stand-in)", "known_again_by": m["visible"][0]["number"] if m["visible"] else None}
    elif kind == "choose":   # leaves out each second round and every journal but the last
        last = max(mo["moment"] for mo in m["moments"])
        reply = {"moments": [{"moment": mo["moment"], "keep": "no" if mo["part"] == "round 2" or mo["part"] == "the journal" and mo["moment"] != last else "yes",
                              "why": "(stand-in)"} for mo in m["moments"]], "open_older_nights": []}
    elif kind == "arrange":   # a scene for each night, one Narrator line in each, and the last journal alone
        scenes: dict[tuple, dict] = {}
        for mo in m["moments"]:
            for x in mo["items"]:
                scene = scenes.setdefault((mo["episode"], x["tense"]), {"tense": x["tense"], "shape": "full_scene", "placed_ids": [], "fold_in_ids": []})
                first_line = x["by"] == "narrator" and not any("-seen" in i or "-notice-" in i for i in scene["placed_ids"])
                if x["placeable"] and (x["by"] == "self" or first_line):
                    scene["placed_ids"].append(x["id"])
        reply = {**({"wonderings_let_go": []} if "wonderings_let_go" in (schema or {}).get("properties", {}) else {}), "scenes": list(scenes.values())[:m["most_scenes"]]}
    elif kind == "outcomes":
        reply = {"outcomes": [{"outcome": x["outcome"], "belongs_after": "attempt" if x["outcome"] % 2 else "ending", "why": "(stand-in)"} for x in m["outcomes"]]}
    elif kind == "gaps":   # keeps every second one
        reply = {"gaps": [{"gap": g["gap"], "needed": "no" if g["gap"] % 2 else "yes", "why": "(stand-in)"} for g in m["gaps"]]}
    elif kind == "told_twice":
        reply = {"things_done": [{"what": "(stand-in)", "told_again": None}]}
    elif kind == "journal_new":
        reply = {"things": [{"words": m["text"], "thing": "(stand-in)", "closest": "", "number": 1, "what_it_is": "thought", "same": "no"}]}
    elif kind == "journal_where":
        reply = {"speaks_of": "(stand-in)", "number": 1, "all_there_by": 1, "already_after_it": "no"}
    elif kind == "journal_now":
        reply = {"now": "(stand-in thought)", "unclear": None, "in_its_place": None}
    elif kind == "who_did_it":
        reply = {"what_tells_them": None, "who": NOBODY}
    elif kind == "fit_lines":
        reply = {"lines": [{"line": x["line"], "what_happens": "", "retell": "yes" if x["marked"] is True else "no",
                            "told": f"(stand-in telling) {x['text']}" if x["marked"] is True else None} for x in m["lines"]]}
    elif kind in ("paragraphs", "paragraphs_revisit"):   # joins every second one
        reply = {"joins": [{"passage": n, "opens_with": "attention_moves" if n % 2 else "runs_on"} for n in range(2, len(m["passages"]) + 1)]}
    elif kind == "echoes":
        reply = {"groups": [{"group": g["group"], "what_it_is": "names_a_thing", "strongest": [], "loses_its_sense": []} for g in m["groups"]]}
    elif kind == "picture_find":
        reply = {"pictures": []}
    elif kind == "picture_choose":
        reply = {"strongest": 1, "others": [{"showing": n, "beside_the_strongest": "it_has_changed"} for n in range(2, len(m["showings"]) + 1)]}
    elif kind == "picture_lift":
        reply = {"only_the_picture": "no", "passage": m["text"]}
    elif kind == "omissions":   # puts the first of its own back
        reply = {"passages": [{"number": p["number"], "what_it_holds": "", "kind": "a_wondering" if p["number"] == 1 and p["by"] == "self" else "nothing_more",
                               "page_already_has_it": "no", "in_voice": None} for p in m["passages"]]}
    elif kind == "ending":
        reply = {"what_it_leaves": "", "lands": "yes", "choice": 0, "what_goes_with_it": "", "can_be_let_go": "no"}
    elif kind == "continuity":
        reply = {"checks": [{"number": x["number"], "what_disagrees": "", "contradiction": "cannot_tell", "creature_notices": "no",
                             "what_is_passed_over": "", "large": "no", "like_them": "cannot_tell"} for x in m["checks"]]}
    elif kind == "polish":
        reply = {"snags": {k: "no" for k in schema["properties"]["snags"]["properties"]}, "needs_mending": "no", "weave_revisions": [], "quote_edits": []}
    elif kind == "title":
        reply = {"title_one": f"Stand-In Title {len(m['recent']) + 1}", "title_two": f"Another Stand-In Title {len(m['recent']) + 1}"}
    elif kind == "record":
        reply = {"happenings": [{"happening_id": h["happening_id"], "how_it_appeared": "(stand-in)"} for h in m["happenings"]], "reader_summary": "(stand-in)"}
    else:
        reply = {name: f"(stand-in prose for {name})" for name in schema["required"]}
    return {"message": {"content": json.dumps(reply, ensure_ascii=False)}, "done_reason": "stop"}


def _saved_call(folder: Path, which: str) -> Path:
    """The material file of one call: `choose`, `arrange:2` (evening 2), `weave:2` (scene 2), `compare:5` (moment 5), or its number, `07`."""
    kind, _, part = which.partition(":")
    found = [p for p in sorted(Path(folder).glob("*-material.json"))
             if (stem := p.name.removesuffix("-material.json").partition("-"))[0] == which or stem[2] == kind and not part
             or part and (stem[2] in (f"{kind}-scene-{part}", f"{kind}-night-{part}") or stem[2].startswith(f"{kind}-moment-{part}-"))]
    if not found and not part:
        found = [p for p in sorted(Path(folder).glob("*-material.json")) if p.name.partition("-")[2].startswith(f"{kind}-")]
    if len(found) != 1:
        there = ", ".join(p.name.removesuffix("-material.json") for p in sorted(Path(folder).glob("*-material.json")))
        raise ValueError(f"--call {which} matches {len(found)} calls; this folder has: {there or 'none'}")
    return found[0]


def probe(source: Path, which: str, samples: int, out: Path, caller: Callable, *, prompt: Path | None = None, prompts: Path | None = None,
          labels: Path | None = None) -> Path:
    """Send one saved call again, with the same material and, if given, other wording. Without other wording the
    input is exactly the one that was sent. Samples already in `out` are kept, and only missing ones are asked for."""
    path = _saved_call(source, which)
    saved, schema = _read_json(path), _read_json(path.with_name(path.name.replace("-material.json", "-schema.json")))
    blocks, kind = saved["blocks"], saved["kind"]
    _check_prompts_folder(prompts)
    if prompts:
        blocks = _reworded(blocks, saved["name"], prompts)
    if prompt:
        blocks = [{**b, "text": _prompt_text(prompt, saved["name"]), "from": str(prompt)} if b["id"] == f"storyteller_{kind}" else b for b in blocks]
    user = CALLS[kind].show(_labels(saved["name"], labels, gathers=saved.get("gathers", False)), saved["material"]) if labels else saved["messages"][1]["content"]
    messages = _messages(blocks, user)
    text, given = vcurrents.model_input_text(messages), out / "input.txt"
    if given.exists() and given.read_text(encoding="utf-8") != text:
        raise ValueError(f"{out} holds samples of another input; use another --out")
    vchron._atomic_write_text(given, text)
    vchron._write_json(out / "probe.json", {"from": path.name, "folder": str(source), "prompt": str(prompt) if prompt else None,
                                          "prompts": str(prompts) if prompts else None, "labels": str(labels) if labels else None,
                                          "blocks": {b["id"]: b["from"] for b in blocks}})
    page = [f"# {path.name.removesuffix('-material.json')}, tried again"]
    before = path.with_name(path.name.replace("-material.json", "-reply.json"))
    replies = [("As it was told", _read_json(before)[-1])] if before.exists() else []
    for n in range(1, samples + 1):
        sample = out / f"sample-{n}.json"
        if not sample.exists():
            vchron._write_json(sample, caller({"name": f"{which} sample {n}", "kind": kind, "material": saved["material"]}, messages, schema, saved["temperature"]))
        replies.append((f"Sample {n}", _read_json(sample)))
    for heading, response in replies:
        reply = _read_reply(response, schema)
        issues = [BROKEN] if reply is None else CALLS[kind].check(reply, saved["material"])
        body = f"```\n{vcurrents._content(response)}\n```" if reply is None or kind not in ("weave", "coda") else "\n\n".join(f"**{k}**\n\n{v}" for k, v in reply.items())
        page += [f"## {heading}", *(["Would be sent back: " + " ".join(issues)] if issues else []), body]
    vchron._atomic_write_text(out / "samples.md", "\n\n".join(page) + "\n")
    return out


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


def cmd_tell(args) -> int:
    settings = config.storyteller_settings()
    through = args.through or max((e for nights in attendance(vchron.load_ledger(args.story)).values() for e in nights), default=0)

    def run(caller: Callable) -> tuple[Path | None, dict | None]:
        return tell(args.story, args.runs, args.out, through, settings, caller, resident=args.resident, prompts=args.prompts, reuse=args.reuse,
                    polish=settings["polish_pass"] and not args.no_polish, dry_run=args.dry_run, seed=args.seed)

    if args.dry_run:
        folder, record = run(stand_in)
    else:
        with vcurrents.resumable():
            folder, record = run(ollama)
    if folder is None:
        print(f"Nobody has a story to tell after night {through}.")
        return 0
    print(f"{record['title']}: {folder / 'reading.md'}" if record else f"No installment: {folder / 'failure.md'}")
    return 0 if record else 1


def cmd_probe(args) -> int:
    with vcurrents.resumable():
        out = probe(args.source, args.call, args.samples, args.out, ollama, prompt=args.prompt, prompts=args.prompts, labels=args.labels)
    print(f"Saved: {out / 'samples.md'}")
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
    p.set_defaults(run=cmd_inspect)
    p = sub.add_parser("tell", help="tell the next installment; never writes into the story or runs folders")
    p.add_argument("--story", type=Path, required=True, help="a story folder, with state/ledger.json in it")
    p.add_argument("--runs", type=Path, help="the folder of saved runs, episode-NNN-*/episode/episode.json")
    p.add_argument("--out", type=Path, required=True, help="where installments and their state are kept, night after night")
    p.add_argument("--through", type=int, help="the night the story is told after (default: the latest)")
    p.add_argument("--resident", help="tell it through this resident, whoever's turn it is")
    p.add_argument("--no-polish", action="store_true")
    p.add_argument("--prompts", type=Path, help="read storyteller-*.md from this folder first; files it lacks come from prompts/")
    p.add_argument("--reuse", type=Path, help="another telling's night-NNN-<resident> folder: calls with exactly the same input take their replies from it")
    p.add_argument("--dry-run", action="store_true", help="stand-in replies instead of a model, to read every prompt")
    p.add_argument("--seed", type=int, help="seed for this installment's rolls")
    p.set_defaults(run=cmd_tell)
    p = sub.add_parser("probe", help="send one saved call again, with the same material")
    p.add_argument("--from", dest="source", type=Path, required=True, help="the night-NNN-<resident> folder of one telling")
    p.add_argument("--call", required=True, help="arrange, weave:2 (scene 2), compare:5 (moment 5), or a call's number, such as 07")
    p.add_argument("--samples", type=int, default=3)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--prompt", type=Path, help="another role prompt for this call")
    p.add_argument("--prompts", type=Path, help="a folder of other storyteller-*.md files")
    p.add_argument("--labels", type=Path, help="a TOML file with a [storyteller] table; lines it lacks stay as they are")
    p.set_defaults(run=cmd_probe)
    args = parser.parse_args(argv)
    return args.run(args)


if __name__ == "__main__":
    sys.exit(main())

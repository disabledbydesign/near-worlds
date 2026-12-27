"""The optional settings on a character sheet that make one creature think, misread and tell unlike another.

Nothing here names a creature: a new world gets all of this by writing its own sheets. Every table and key is
optional, and a sheet without them plays as sheets always have. Layout and reasons: docs/character-sheets.md.

This module says what a sheet may hold and catches mistakes when it loads. A misspelled key would otherwise look
like a creature that simply has no voice, and nobody would know why.
"""
from __future__ import annotations

from typing import Any

from venus_cast import NATURE
import venus_moments as vmoments

TABLES = ("voice", "questions", "misreading", "passing", "mood_feels", "moments", "self", "rolls", "mysteries", "storytelling", "recall", "turn_writing")   # written back whole by the Chronicler
# In [body]: what it looks like, what others learn by meeting it that it does not know about itself, and what comes of
# its own way of acting (for the Narrator, who has to let it lead somewhere).
BODY_LINES = ("look", "others_find", "in_play")
MECHANICS = ("effect_without_a_cause", "details_without_the_whole", "the_wrong_moment", "body_first",
             "the_body_says_something_extra", "busy_so_it_is_missed", "sure_it_landed", "what_is_normal_for_me")
# These two are about the one who signals: what their body lets slip, or what they never learn. The rest are about the one who reads.
SPEAKERS_MECHANICS = ("the_body_says_something_extra", "sure_it_landed")
KINDS = ("reading", "wondering", "feeling", "action", "thread")          # how the Storyteller treats an answer
PLACES = ("before_notices", "before_action", "after_action")   # where its box stands in the reply
FELT = ("how_it_feels_in_me", "how_my_body_shows_it", "what_it_makes_me_want")   # one feeling, in three parts
SHARED_BOXES = ("what_i_do", "meanwhile", "what_crosses_my_mind", "notices", "how_i_read_it", "what_i_wonder", *FELT, "my_opening")   # one of its own can stand in for these, or for several
ONE_CENTRE, WITH_PARTS, GATHERS = WHERE_THE_I_LIVES = ("one_centre", "centre_with_parts", "gathers_and_scatters")
GATHERINGS = ("no_self", "hint", "i")
# How many parts are free to be busy, by what the body is doing. One the sheet leaves out falls back to the next: see awake_odds().
AWAKE = {"still": ("awake",), "moving": ("awake_moving", "awake"), "floating": ("awake_in_water", "awake"),
         "on_the_bed": ("awake_on_the_bed", "awake_in_water", "awake"), "swimming": ("awake_swimming", "awake_in_water", "awake")}
AWAKE_KEYS = ("awake", "awake_moving", "awake_in_water", "awake_on_the_bed", "awake_swimming")
# The rolls code makes without asking the Narrator, and the stat each one uses. A sheet names its own phrases that always bear on one.
ALWAYS_BEARS = {"startled": "nerve", "being_understood": "rapport", "noticing_its_own_parts": "perception", "knowing_by_touch": "perception", "noticing_someone_leave": "perception"}
# What a creature that Venus can reach with a vision needs, all together: how each kind of vision is told to it (`vision_of_...`), the
# box for what it was to be shown it (`showed`), and what it has always known (`knows`), for a night with nothing else to show. Then a
# box, asked in a meeting only while it has a vision to share: what its gesture is for (`ask`), with everyday answers (`plain`) and the one
# that means sharing some of the vision (`share`); and what it is asked once it has chosen that (`tell`).
MYSTERIES = ("ask", "plain", "share", "knows", "tell", "showed", "vision_of_others", "vision_of_a_moment", "vision_of_what_is_known")
VISION_ROOM = {"vision_of_others": ("{reading}",), "vision_of_a_moment": ("{ordinarily}", "{instead}"), "vision_of_what_is_known": ("{known}",)}
COMES_BACK = LOST_TRACK, FORGOTTEN, NEVER_KNEW = ("lost_track", "forgotten", "never_knew")   # how a part's doings can come back


def awake_odds(me: dict, doing: str = "still") -> dict | None:
    return next((me[key] for key in AWAKE[doing] if me.get(key)), None)


def _lines(where: str, value: Any) -> None:
    if not isinstance(value, list) or not value or not all(isinstance(x, str) and x.strip() for x in value):
        raise ValueError(f"{where} must be a list of written lines, none of them empty")


def _line(where: str, value: Any) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{where} must be a written line")


def _yes_no(where: str, value: Any) -> None:
    if not isinstance(value, bool):
        raise ValueError(f"{where} must be true or false")


def _count(where: str, value: Any) -> None:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"{where} must be a whole number of 1 or more")


def _chance(where: str, value: Any) -> None:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= 1:
        raise ValueError(f"{where} must be from 0 to 1, not {value!r}")


def _passing_senses(where: str, value: Any) -> None:
    """What it feels, beside what that really was. The creature is given only the first."""
    if not isinstance(value, list) or not value or not all(isinstance(x, dict) and set(x) == {"felt", "was"} for x in value):
        raise ValueError(f"{where} must be a list of tables, each with 'felt' and 'was'")
    for n, x in enumerate(value, 1):
        _line(f"{where} {n}: felt", x["felt"])
        _line(f"{where} {n}: was", x["was"])


def _odds(*names: str, chance: bool = False, none: bool = False):
    def check(where: str, value: Any) -> None:
        if not isinstance(value, dict) or not value:
            raise ValueError(f"{where} must be a table of odds")
        for key, n in value.items():
            if names and key not in names:
                raise ValueError(f"{where}: {key!r} is not one of {', '.join(names)}")
            if not names and not (key.isdigit() and (int(key) > 0 or none)):
                raise ValueError(f"{where}: {key!r} should be a number of parts")
            if isinstance(n, bool) or not isinstance(n, (int, float)) or n < 0 or (chance and n > 1):
                raise ValueError(f"{where}.{key} must be {'from 0 to 1' if chance else '0 or more'}, not {n!r}")
        if not chance and not any(value.values()):
            raise ValueError(f"{where} gives everything odds of 0")
    return check


def _kinds(which: str):
    return lambda where, value: _odds(*vmoments.kinds(which))(where, value)   # the kinds are whatever prompts/moments.toml lists


def _one_of(*names: str):
    def check(where: str, value: Any) -> None:
        if value not in names:
            raise ValueError(f"{where}: {value!r} is not one of {', '.join(names)}")
    return check


def _some_of(*names: str):
    def check(where: str, value: Any) -> None:
        for x in value if isinstance(value, list) else [value]:
            _one_of(*names)(where, x)
    return check


def _questions(where: str, value: Any) -> None:
    if not isinstance(value, list):
        raise ValueError(f"{where} must be a list of questions")
    seen = set()
    for n, q in enumerate(value, 1):
        if not isinstance(q, dict):
            raise ValueError(f"{where} {n} must be a table")
        _keys(f"{where} {n}", q, {"key": _line, "kind": _one_of(*KINDS), "place": _one_of(*PLACES), "ask": _line,
                                  "instead_of": _some_of(*SHARED_BOXES), "per": _one_of("part"), "when": _one_of("whole", "returns"), "on_page": _yes_no, "may_be_empty": _yes_no, "ask_for_all": _line})
        for needed in ("key", "kind", "ask"):
            if needed not in q:
                raise ValueError(f"{where} {n} has no {needed!r}")
        if "ask_for_all" in q and q.get("per") != "part":
            raise ValueError(f"{where} {n}: ask_for_all is for a question asked of each part (per = \"part\")")
        if not q["key"].isidentifier():
            raise ValueError(f"{where} {n}: {q['key']!r} cannot name a reply box (letters, numbers and underscores only)")
        if q["key"] in seen:
            raise ValueError(f"{where}: {q['key']!r} is asked twice")
        seen.add(q["key"])


def _keys(where: str, table: Any, allowed: dict[str, Any]) -> None:
    if not isinstance(table, dict):
        raise ValueError(f"{where} must be a table")
    for key, value in table.items():
        if key not in allowed:
            raise ValueError(f"{where}: {key!r} is not a setting here (there are: {', '.join(allowed)})")
        allowed[key](f"{where} {key}", value)


OPENINGS = ("body", "surface", "companion", "glint", "shift", "room", "watched")   # block-text.toml [storyteller] opening_*


SETTINGS: dict[str, dict[str, Any]] = {
    "voice": {"attitudes": _lines, "feeling_moves": _lines, "wonders": _line, "comparison_sources": _lines, "comparison_odds": _odds("none", "one", "two"), "habits": _lines,
              "writes_in_steps": _yes_no},
    "questions": {"round": _questions, "exchange": _questions, "arrival": _questions, "opening": _questions},
    "misreading": {"root": _line, "normal_for_me": _lines, "leans": _odds(*MECHANICS)},
    "self": {"where_the_i_lives": _one_of(*WHERE_THE_I_LIVES), "parts": _lines, **{key: _odds(none=key != "awake") for key in AWAKE_KEYS}, "separate_things": _odds(), "brushed": _lines,
             "lost_part_feels": _line, "lost_part_asked": _line, "lost_part_ways": _lines, "lost_part_ways_fast": _lines, "comes_back": _odds(*COMES_BACK),
             "whole_chance": _odds(chance=True), "gatherings": _odds(*GATHERINGS)},
    "rolls": {**dict.fromkeys(ALWAYS_BEARS, _lines), "every_gesture": _yes_no},
    "mysteries": {"ask": _line, "plain": _lines, "share": _line, "knows": _lines, "tell": _line, "showed": _line, **dict.fromkeys(VISION_ROOM, _line)},
    "storytelling": {"nights_needed": _count, "journal_ending": _odds("woven", "alone"), "for_arranging": _line,
                     "for_joining": _line, "paragraphs": _line, "own_ways": _lines, "opens_on": _some_of(*OPENINGS), "go_easy_on": _lines},
    "passing": {"chance": _chance, "senses": _passing_senses, "places": _lines},
    "moments": {"tried": _kinds("tried"), "read": _kinds("read")},
    "recall": {"prefer": _lines, "slots": _count},
    "turn_writing": {"metaphors": _line, "own_questions": _lines, "voice": _line},
}


def check(resident_id: str, character: dict) -> None:
    """Stop at the first setting a sheet gets wrong, naming the file and the key."""
    for mood, lines in (character.get("mood_feels") or {}).items():   # keyed by mood, so it has no fixed settings
        _lines(f"{resident_id}.toml [mood_feels] {mood}", lines)
        if mood not in (character.get("mood_tells") or {}):
            raise ValueError(f"{resident_id}.toml [mood_feels]: {mood!r} has no line in [mood_tells]")
    for table in TABLES:
        if table in character and table != "mood_feels":
            _keys(f"{resident_id}.toml [{table}]", character[table], SETTINGS[table])
    for key in BODY_LINES:
        if key in (character.get("body") or {}):
            _line(f"{resident_id}.toml [body] {key}", character["body"][key])
    if "nature" in character:   # not one of TABLES: the engine reads it, and no one rewrites it
        _keys(f"{resident_id}.toml [nature]", character["nature"], dict.fromkeys(NATURE, _yes_no))
    me = character.get("self") or {}
    if me.get("where_the_i_lives", ONE_CENTRE) != ONE_CENTRE and not me.get("parts"):
        raise ValueError(f"{resident_id}.toml [self]: {me['where_the_i_lives']!r} needs `parts`, the named parts that act for themselves")
    if me.get("where_the_i_lives") == GATHERS and (character.get("voice") or {}).get("writes_in_steps"):
        raise ValueError(f"{resident_id}.toml [voice] writes_in_steps: the steps speak to a \"you\", and have no words yet for a body that only sometimes comes together")
    if unknown := set(me.get("brushed") or []) - set(me.get("parts") or []):
        raise ValueError(f"{resident_id}.toml [self] brushed names {', '.join(sorted(unknown))}, which `parts` does not")
    if ("lost_part_feels" in me) != ("lost_part_asked" in me):
        raise ValueError(f"{resident_id}.toml [self]: lost_part_feels and lost_part_asked go together, or neither")
    if ("lost_part_ways" in me or "lost_part_ways_fast" in me) and "{way}" not in me.get("lost_part_asked", ""):
        raise ValueError(f"{resident_id}.toml [self]: lost_part_ways needs a line with {{way}} in lost_part_asked")
    if "comes_back" in me and "lost_part_asked" not in me:
        raise ValueError(f"{resident_id}.toml [self]: comes_back needs lost_part_feels and lost_part_asked")
    if (mysteries := character.get("mysteries")) is not None:
        if missing := [k for k in MYSTERIES if k not in mysteries]:
            raise ValueError(f"{resident_id}.toml [mysteries] has no {', '.join(missing)}")
        if "{choices}" not in mysteries["ask"]:
            raise ValueError(f"{resident_id}.toml [mysteries] ask must say where its {{choices}} go")
        for key, needed in VISION_ROOM.items():
            if missing := [x for x in needed if x not in mysteries[key]]:
                raise ValueError(f"{resident_id}.toml [mysteries] {key} must say where its {' and '.join(missing)} go")
        if sum("{reading}" in line for line in mysteries["vision_of_others"].splitlines()) < 2:
            raise ValueError(f"{resident_id}.toml [mysteries] vision_of_others needs two or more lines with {{reading}}, one for each body")
        if len(mysteries["plain"]) < 2:
            raise ValueError(f"{resident_id}.toml [mysteries] plain needs two or more everyday answers")
        if mysteries["share"] in mysteries["plain"]:
            raise ValueError(f"{resident_id}.toml [mysteries] share must not be one of the everyday answers")
    most = len(me.get("parts") or [])
    for key in (*AWAKE_KEYS, "separate_things", "whole_chance"):
        if any(int(n) > most for n in me.get(key) or {}):
            raise ValueError(f"{resident_id}.toml [self] {key} counts more parts than the {most} in `parts`")
    counts = {n for key in AWAKE_KEYS for n in me.get(key) or {}}
    if missing := counts - set(me.get("whole_chance") or counts):
        raise ValueError(f"{resident_id}.toml [self] whole_chance says nothing for {', '.join(sorted(missing))} awake")
    for roll, stat in ALWAYS_BEARS.items():
        block = character.get("stats", {}).get(stat) or {}
        on_sheet = {x for kind in ("very_good_at", "good_at", "poor_at", "very_poor_at") for x in block.get(kind) or []}
        if unknown := set((character.get("rolls") or {}).get(roll) or []) - on_sheet:
            raise ValueError(f"{resident_id}.toml [rolls] {roll} names {', '.join(map(repr, sorted(unknown)))}, which [stats.{stat}] does not")

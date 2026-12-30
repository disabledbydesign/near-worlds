"""Pieces 3, 4 & 7: Narrator, Exchanges, and full-cast episode orchestration.

Runs a complete multi-resident episode from a divination through:
  1. Supporting-cast whereabouts & draw-in rolls + mood rolls + housemate opening order
  2. Sealed Opening turns (`resident.opening`) for every active resident
       - Seen departures, with any parting gesture translated per watcher (`narrator.parting.<leaver>.<watcher>`)
  3. Rounds (`min_rounds`..`max_rounds`):
       - Catching rolls (`venus_dice.py`)
       - Sealed Round turns (`resident.round`)
       - Narrator Step A (`narrator.judge`): decide uncertain rolls, Holding checks, Exchanges, Contests, keen_on
       - Code rolls every die (Attempting w/ critical success & failure prose, Holding, Contests, Happening turns)
       - Piece 4 Exchange sub-loop (`narrator.exchange` + `resident.exchange`, capped at 4 beats)
       - Narrator Step C (`narrator.resolve`): per-resident sensory outcomes, outward visible activities, happening updates
  4. Sealed private Journals (`resident.journal`, including Anglerfish's optional `deep_signal`)
  5. Readable `EPISODE-TRANSCRIPT.md`, `narrator-system.md`, `dice-rolls.json`, `memory-records.jsonl`, and `episode.json`

Usage (from machinery/):
    python tools/venus_narrator.py --day 2026-11-29 --seed 7
    python tools/venus_narrator.py --sample --seed 7 --residents cat,octopus,inkblob
    python tools/venus_narrator.py --day 2026-11-29 --seed 7 --dry-run
"""
import argparse
import copy
import json
import random
import re
import shutil
import sys
import time
from dataclasses import replace
from pathlib import Path
from typing import Any, Callable, Iterable

sys.path.insert(0, str(Path(__file__).resolve().parent))
import venus_cast as vcast  # noqa: E402
import config  # noqa: E402
import venus_chronicler as vchron  # noqa: E402
import venus_carry as vcarry  # noqa: E402
import venus_continuity_checks as continuity_checks
import venus_context as vctx  # noqa: E402
import venus_currents as vc  # noqa: E402
import venus_elsewhere as elsewhere
import venus_dice as vdice  # noqa: E402
import venus_diviner as vd  # noqa: E402
import venus_mysteries as vmys
import venus_doorway as doorway  # noqa: E402
import venus_misreading as vmis
import venus_moments as vmom  # noqa: E402
import venus_own_parts as vown
import venus_voice as vvoice
import venus_sheets as vsheets  # noqa: E402
import venus_turn_writing as vtw  # noqa: E402
import venus_wandering as vwand  # noqa: E402
import venus_words as vwords  # noqa: E402
import venus_memory as vm  # noqa: E402
import venus_night as vn  # noqa: E402
import venus_navigation as navigation  # noqa: E402
import venus_journeys as journeys  # noqa: E402
import venus_links as vlinks  # noqa: E402
import venus_meeting as vmeet  # noqa: E402
import venus_places as vplaces  # noqa: E402
import venus_relationships as vrel  # noqa: E402
import venus_reach as vreach
import venus_resident_map as resident_map  # noqa: E402
import venus_taken_up as tu  # noqa: E402

REPO = config.REPO
OUTPUT = REPO / "private" / "night" / "episode"

STATS = ["perception", "nimbleness", "wits", "rapport", "nerve"]
DIFFICULTIES = list(vdice.load_rules()["attempt"]["ladder"])


def _earlier_thing(state: dict, happening_id: str) -> str | None:
    glimpse = (state.get("met_things") or {}).get(happening_id)
    return glimpse["text"] if glimpse and glimpse["place"] == state["place"] else None


def _active_continuing_views_at_contact(resident_id: str, views: dict) -> list:
    """Return only this resident's live encounters, detached from mutable state."""
    return copy.deepcopy([view for (resident, _), view in views.items() if resident == resident_id])


def _apply_happening_views(items: Any, views: dict, active_ids: list[str], happenings: list[dict], encountered: set) -> tuple[list, list]:
    """Validate untrusted deltas and apply the first valid occurrence of each pair."""
    names = {h["name"]: h["id"] for h in happenings}
    accepted, rejected, seen = [], [], set()
    if not isinstance(items, list):
        return [], [items] if items is not None else []
    for item in items:
        if not isinstance(item, dict):
            rejected.append(item)
            continue
        resident, name = item.get("resident"), item.get("happening")
        if not isinstance(resident, str) or not isinstance(name, str):
            rejected.append(item)
            continue
        pair = (resident, name)
        duplicate = pair in seen
        seen.add(pair)
        status, experience, question = item.get("status"), item.get("experience"), item.get("what_remains_open")
        valid_value = (status == "continue" and isinstance(experience, str) and bool(experience.strip())
                       and (question is None or isinstance(question, str))) or (status == "end" and experience is None and question is None)
        if duplicate or resident not in active_ids or name not in names or (resident, names.get(name)) not in encountered or not valid_value or "experience" not in item or "what_remains_open" not in item:
            rejected.append(copy.deepcopy(item))
            continue
        key = (resident, names[name])
        view = {**item, "happening_id": names[name]}
        accepted.append(copy.deepcopy(view))
        if status == "continue":
            views[key] = view
        else:
            views.pop(key, None)
    return accepted, rejected


# ============================================================================
# Helpers: divination normalization, dice prose, exception matching
# ============================================================================

def _journal_episode_notes(records: list[dict], resident_id: str) -> list[str]:
    """Select only this resident's own episode perceptions and exchange memories."""
    return [
        str(r["text"]).strip()
        for r in records
        if r.get("kind") in ("perceived", "exchange")
        and r.get("perspective") == resident_id
        and resident_id in (r.get("visible_to") or [])
        and str(r.get("text") or "").strip()
    ]


def normalize_divination_places(divination: dict, valid_places: set[str], *, reaches=()) -> dict:
    """Return a deep copy of `divination` with legacy place names mapped onto current seed §5 names."""
    out = copy.deepcopy(divination)
    for h in out.get("happenings") or []:
        if h.get("where"):
            h["where"] = resident_map.normalize_place(h["where"], valid_places)
        for s in h.get("how_it_can_be_sensed") or []:
            if s.get("from") and s["from"] not in reaches:
                s["from"] = resident_map.normalize_place(s["from"], valid_places)
    return out


def format_roll_for_narrator(roll: vdice.Roll) -> str:
    """Format one Roll with explicit critical success / critical failure prose for the Narrator."""
    parts = [f"{roll.kind} ({roll.who}"]
    if roll.stat:
        parts.append(f", {roll.stat}")
    parts.append("): ")
    what = (roll.inputs or {}).get("what", "")
    prefix = f"{''.join(parts)}{what} -> " if what else "".join(parts)
    detail = f"d20({roll.natural}) total {roll.total}"
    if roll.target is not None:
        detail += f" vs {roll.target}"
    outcome_str = f"**{roll.outcome}**"
    if roll.note:
        outcome_str += f" ({roll.note})"
    return f"{prefix}{outcome_str} [{detail}]"


def filter_valid_applies(
    character: dict,
    stat: str,
    requested: list[str],
    conditions: list[dict] | None = None,
) -> list[str]:
    """Keep only `applies` phrases that match an actual good_at/poor_at on the sheet or active conditions.

    The Narrator often copies a line as the sheet prints it, label and all ("good at: counting; method"). Each phrase
    is tried whole, then without its label, then in its parts, so a real skill is never dropped for how it was copied.
    """
    valid: list[str] = []
    for phrase in requested or []:
        if not isinstance(phrase, str) or not phrase.strip():
            continue
        bare = re.sub(r"^\s*(?:very )?(?:good|poor)[ _]at\s*:\s*", "", phrase, flags=re.I).strip()
        for tried in ([phrase], [bare], [part.strip() for part in bare.split(";") if part.strip()]):
            found = []
            for one in tried:
                try:
                    vdice.find_applies(character, stat, [one], conditions)
                    found.append(one)
                except ValueError:
                    continue
            if found:
                valid += [one for one in found if one not in valid]
                break
    return valid


# In a meeting: the rolls code makes, and the judge's box that says what bears on each.
MEETING_BEARS = {"being_understood": "on_being_understood", "startled": "on_staying_steady"}


def bearing(character: dict, stat: str, judged: dict | None, conditions: list[dict], *, key: str = "applies", mood: str = "mood_bears",
            always: list[str] = ()) -> list[str]:
    """What bears on one roll: what always does by the sheet, and what the judge named, kept only where it is really there."""
    judged = judged or {}
    named = with_mood(filter_valid_applies(character, stat, judged.get(key) or [], conditions), {"mood_bears": judged.get(mood)}, conditions)
    return list(dict.fromkeys([*always, *named]))


def bearing_in_meeting(character: dict, roll: str, judged: dict | None, conditions: list[dict]) -> list[str]:
    box = MEETING_BEARS[roll]
    return bearing(character, vsheets.ALWAYS_BEARS[roll], judged, conditions, key=box, mood=f"mood_{box}", always=always_bears(character, roll))


def bearing_at_first(caller: Any, base: dict, ask: str, pairs: list[tuple[str, str]], moods: bool) -> dict[tuple[str, str], dict]:
    """What bears on sensing each happening in the first round, before the Narrator has judged anything. `pairs`: each creature
    with a happening that reaches it. Nothing bears when the reply cannot be read."""
    if not pairs:
        return {}
    row = {"resident": {"type": "string", "enum": list(dict.fromkeys(r for r, _ in pairs))},
           "happening": {"type": "string", "enum": list(dict.fromkeys(h for _, h in pairs))},
           "applies": {"type": "array", "items": {"type": "string"}},
           **({"mood_bears": {"type": "string", "enum": list(MOOD_BEARS)}} if moods else {})}
    got = caller("narrator.sensing.first", [base, {"role": "user", "content": ask}],
                 {"type": "object", "required": ["what_bears"], "properties": {"what_bears": {
                     "type": "array", "items": {"type": "object", "properties": row, "required": list(row)}}}})["parsed"]
    rows = got.get("what_bears") if isinstance(got, dict) else None
    return {(x.get("resident"), x.get("happening")): x for x in rows or [] if isinstance(x, dict) and (x.get("resident"), x.get("happening")) in pairs}


def always_bears(character: dict, roll: str) -> list[str]:
    """What on a sheet bears on a roll that code makes by itself, with no Narrator to name it ([rolls] on the sheet)."""
    return list((character.get("rolls") or {}).get(roll) or [])


def body_doing(zone: str | None, moving: bool) -> str:
    """What a body is at, for how many of its parts are free (venus_sheets.AWAKE). `moving`: partway along a journey."""
    if zone in (vwand.OPEN_WATER, vwand.UNDERWATER):
        return "swimming" if moving else "on_the_bed" if zone == vwand.UNDERWATER else "floating"
    return "moving" if moving else "still"


def standing_condition_key(name: str) -> str:
    """A condition name as the narrator's standing list is matched: case, spaces and hyphens set
    aside, so "At ease", "at-ease" and "at_ease" (or "drawn to") all meet the file's underscored name."""
    return re.sub(r"[\s_-]+", "_", name.strip().casefold()).strip("_")


def _in_its_own_words(added: Any, others: list[str | None]) -> Any:
    """A feeling copied word for word from what another resident carries loses its frame: it speaks of that one's body.
    A standing condition then takes the file's plain frame; any other is refused for having none."""
    if isinstance(added, dict) and isinstance(added.get("frame"), str) and added["frame"].strip() in {o.strip() for o in others if o}:
        return {**added, "frame": ""}
    return added


def _with_standing_condition(added: Any, cond_defs: dict[str, dict], standing: dict[str, str]) -> Any:
    """A narrator's `conditions_add` item that names one of its standing conditions (conditions.toml
    `set_by` includes "narrator") takes the file's name, and its frame and good_at / poor_at where the
    narrator left them empty. Any other item, including a growth- or code-only name, is unchanged.
    Names match by standing_condition_key()."""
    if not isinstance(added, dict) or not isinstance(added.get("name"), str):
        return added
    keyed = {standing_condition_key(k): v for k, v in standing.items()}
    name = keyed.get(standing_condition_key(added["name"]))
    if not name:
        return added
    spec = cond_defs[name]
    filled = dict(added, name=name)
    if not (isinstance(added.get("frame"), str) and added["frame"].strip()) and spec.get("frame"):
        filled["frame"] = spec["frame"]
    if not any(isinstance(added.get(k), str) and added[k].strip() for k in ("good_at", "poor_at")):
        filled.update({k: spec.get(k) for k in ("good_at", "poor_at")})
    return filled


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


# ============================================================================
# Narrator JSON Schemas
# ============================================================================

MOOD_BEARS = {"helps": "good_at", "gets_in_the_way": "poor_at", "neither": None}


def with_mood(applies: list[str], judged: dict, conditions: list[dict]) -> list[str]:
    """The phrases that bear on a roll, with the side of the present mood the Narrator chose. Asked for a phrase, it gave
    the mood's name, which says nothing about which way it bears (2026-12-24)."""
    mood, kind = next((c for c in conditions if c.get("_mood")), {}), MOOD_BEARS.get(judged.get("mood_bears"))
    return [*applies, mood[kind]] if kind and mood.get(kind) and mood[kind] not in applies else applies


def judge_schema(active_residents: list[str], active_happenings: list[str], valid_places: list[str], moods: list[str] = ()) -> dict:
    """`moods`: the board. The Narrator first names the one each creature is nearest to now, so that a mood's edge follows it."""
    res_enum = list(active_residents)
    hap_enum = list(active_happenings) if active_happenings else [""]
    phrases = {"type": "array", "items": {"type": "string"}}
    mood_side = {"type": "string", "enum": list(MOOD_BEARS)}
    bears = {"mood_bears": mood_side} if moods else {}
    in_meeting = {"resident": {"type": "string", "enum": res_enum}, **{key: value for what in MEETING_BEARS.values()
                  for key, value in ((what, phrases), *(((f"mood_{what}", mood_side),) if moods else ()))}, "every_gesture": {"type": "boolean"}}
    sides = {f"{side}_{key}": value for side in ("a", "b") for key, value in (("applies", phrases), *((("mood_bears", mood_side),) if moods else ()))}
    return {
        "type": "object",
        "properties": {
            **({"moods_now": {"type": "object", "required": res_enum, "properties": {
                r: {"type": ["string", "null"], "enum": [*moods, None]} for r in res_enum}}} if moods else {}),
            "action_judgments": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "resident": {"type": "string", "enum": res_enum},
                        "needs_roll": {"type": "boolean"},
                        "stat": {"type": ["string", "null"], "enum": STATS + [None]},
                        "difficulty": {"type": ["string", "null"], "enum": DIFFICULTIES + [None]},
                        "applies": {"type": "array", "items": {"type": "string"}},
                        **bears,
                        "toward": {"type": ["string", "null"], "enum": res_enum + [None]},
                        "what": {"type": "string"},
                    },
                    "required": ["resident", "needs_roll", "stat", "difficulty", "applies", *bears, "toward", "what"],
                },
            },
            "holding_checks": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "resident": {"type": "string", "enum": res_enum},
                        "applies": {"type": "array", "items": {"type": "string"}},
                        **bears,
                        "touched": {"type": "string"},
                        "what": {"type": "string"},
                    },
                    "required": ["resident", "applies", *bears, "touched", "what"],
                },
            },
            "exchanges": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "participants": {
                            "type": "array",
                            "minItems": 2,
                            "items": {"type": "string", "enum": res_enum},
                        },
                        "place": {"type": "string", "enum": valid_places},
                        "focus": {"type": "string"},
                        "why": {"type": "string"},
                        "what_bears": {"type": "array", "items": {"type": "object", "properties": in_meeting, "required": list(in_meeting)}},
                    },
                    "required": ["participants", "place", "focus", "why", "what_bears"],
                },
            },
            "contests": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "a": {"type": "string", "enum": res_enum},
                        "a_stat": {"type": "string", "enum": STATS},
                        "b": {"type": "string", "enum": res_enum},
                        "b_stat": {"type": "string", "enum": STATS},
                        "what": {"type": "string"},
                        **sides,
                    },
                    "required": ["a", "a_stat", "b", "b_stat", "what", *sides],
                },
            },
            "keen_on": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "resident": {"type": "string", "enum": res_enum},
                        "happening": {"type": "string", "enum": hap_enum},
                        "level": {"type": "string", "enum": ["yes", "somewhat", "no"]},
                        "applies": phrases,
                        **bears,
                    },
                    "required": ["resident", "happening", "level", "applies", *bears],
                },
            },
        },
        "required": [*(["moods_now"] if moods else []), "action_judgments", "holding_checks", "exchanges", "contests", "keen_on"],
    }


def resolve_schema(active_residents: list[str], valid_places: list[str], active_happenings: list[str] | None = None, perspective_mode: str = "situated_knowledge", eligible_residents: list[str] | None = None, *, reaches=(), somewhere_else: bool = False) -> dict:
    """`somewhere_else`: someone is off the map right now, so it is offered as where a resident may be left."""
    res_enum = list(active_residents)
    resident_places = [*valid_places, *([tu.SOMEWHERE_ELSE] if somewhere_else else [])]
    # Constrain update names to the active happenings so a name slip cannot reach the ID resolver.
    happening_name = {"type": "string", "enum": list(active_happenings)} if active_happenings else {"type": "string"}
    updates_bound = {} if active_happenings else {"maxItems": 0}
    schema = {
        "type": "object",
        "properties": {
            "outcomes": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "resident": {"type": "string", "enum": res_enum},
                        "new_place": {"type": "string", "enum": resident_places},
                        "outcome": {"type": "string"},
                        "holding_reaction": {
                            "type": ["object", "null"],
                            "properties": {
                                "reaction": {"type": "string"},
                                "touched": {"type": "string"},
                            },
                            "required": ["reaction", "touched"],
                        },
                        "visible_activity": {"type": "string"},
                        "conditions_add": {"type": "array", "items": {"type": "object", "properties": {
                            "name": {"type": "string"}, "frame": {"type": "string"},
                            "good_at": {"type": ["string", "null"]}, "poor_at": {"type": ["string", "null"]},
                            "future_episodes": {"type": "integer", "minimum": 0},
                        }, "required": ["name", "frame", "good_at", "poor_at", "future_episodes"]}},
                        "conditions_clear": {"type": "array", "items": {"type": "string"}},
                    },
                    "required": [
                        "resident", "new_place", "outcome", "holding_reaction",
                        "visible_activity", "conditions_add", "conditions_clear",
                    ],
                },
            },
            "happening_updates": {
                "type": "array",
                **updates_bound,
                "items": {
                    "type": "object",
                    "properties": {
                        "name": happening_name,
                        "still_active": {"type": "boolean"},
                        "sensed_by_place": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "from": {"type": "string", "enum": [*valid_places, *reaches]},
                                    "what": {"type": "string"},
                                    "edge": {"type": "string"},
                                },
                                "required": ["from", "what", "edge"],
                            },
                        },
                    },
                    "required": ["name", "still_active", "sensed_by_place"],
                },
            },
            "room_events": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "place": {"type": "string", "enum": list(valid_places)},
                        "event": {"type": "string"},
                    },
                    "required": ["place", "event"],
                },
            },
            "movements": {   # for the Storyteller: how anyone or anything got from one spot to another inside a place
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "who_or_what": {"type": "string"},
                        "place": {"type": "string", "enum": list(valid_places)},
                        "from_where": {"type": "string"},
                        "to_where": {"type": "string"},
                        "how": {"type": "string"},
                        "now_beside": {"type": ["string", "null"]},
                    },
                    "required": ["who_or_what", "place", "from_where", "to_where", "how", "now_beside"],
                },
            },
            "scene_summary": {"type": "string"},
            "episode_settled": {"type": "boolean"},
            "settled_reason": {"type": "string"},
        },
        "required": ["outcomes", "happening_updates", "room_events", "movements", "scene_summary", "episode_settled", "settled_reason"],
    }
    if perspective_mode == "multinatural":
        eligible = eligible_residents if eligible_residents is not None else res_enum
        schema["properties"]["resident_happening_views"] = {
            "type": "array", **({} if eligible and active_happenings else {"maxItems": 0}),
            "items": {"type": "object", "properties": {
                "resident": {"type": "string", "enum": eligible} if eligible else {"type": "string"},
                "happening": happening_name,
                "status": {"type": "string", "enum": ["continue", "end"]},
                "experience": {"type": ["string", "null"]},
                "what_remains_open": {"type": ["string", "null"]},
            }, "required": ["resident", "happening", "status", "experience", "what_remains_open"]},
        }
        schema["required"].append("resident_happening_views")
    return schema



# How each result of a roll is told where a gesture is described from a whole page (block-text.toml [meeting_outcome]).
CAME_OF_IT = {"critical success": "grace", "works, with something extra": "extra", "works": "works", "partway, or at a price": "partway",
              "goes differently": "missed", "critical failure": "mishap", "held": "steady", "reaction": "startle"}
WENT_AMISS = ("goes differently", "critical failure")   # a try that did not go as it was meant to


def exchange_mediation_schema(first: list[str] | None = None, brushed: list[str] | None = None, how_it_unfolds: bool = False) -> dict:
    """`first`: boxes settled before the rest, such as the one for a gesture that goes astray (venus_misreading.ANSWERED_FIRST).
    `brushed`: the parts of the speaker that others can come up against, so that a touch is recorded only where one happened."""
    return {
        "type": "object",
        "properties": {
            **{key: {"type": "string"} for key in first or ()},
            "what_they_did": {"type": "string"},
            **({"how_it_unfolds": {"type": "string"}} if how_it_unfolds else {}),
            "how_it_landed": {"type": "string"},
            "triggers_holding": {"type": "boolean"},
            "holding_touched": {"type": ["string", "null"]},
            **({"what_was_brushed": {"type": ["string", "null"], "enum": [*brushed, None]}} if brushed else {}),
        },
        "required": [*(first or ()), "what_they_did", *(["how_it_unfolds"] if how_it_unfolds else []), "how_it_landed", "triggers_holding", "holding_touched", *(["what_was_brushed"] if brushed else [])],
    }


NATURAL_1_HOLDING_IGNORED = "the speaker's communication roll was a natural 1 (a harmless comic mishap), so no holding roll"


def exchange_holding_ignored(mediation: dict, comm_roll: "vdice.Roll | None") -> str | None:
    """S-1: why an exchange beat's `triggers_holding` is not acted on, or None to roll as asked.

    A natural 1 on the speaker's communication roll is a harmless comic mishap. Whatever the
    narrator says, it never becomes a holding roll for the listener; the request is kept on record.
    """
    if mediation.get("triggers_holding") and comm_roll is not None and comm_roll.natural_1:
        return NATURAL_1_HOLDING_IGNORED
    return None


def _exchange_relationship(characters: dict, speaker: str, listener: str) -> tuple[str, list[str], bool]:
    """How two residents stand, for one exchange beat: the relationship line, the ways learned between them, and whether
    they know each other well (housemates, or ways learned together). Everyone rolls to be understood, close friends too:
    `Dice.signal` gives them an easier target, and closeness adds to the roll."""
    rel_sp = characters[speaker].get("relationships", {}).get(listener)
    rel_ls = characters[listener].get("relationships", {}).get(speaker)
    learned_ways = list((rel_sp or {}).get("ways") or [])
    housemates = any(r and r.get("group") == "housemate" for r in (rel_sp, rel_ls))
    closeness = int((rel_sp or {}).get("closeness", 0))
    if housemates:
        summary = f"housemates (closeness {closeness:+d})"
    elif rel_sp:
        summary = f"{'close companions' if closeness >= 2 else 'acquaintances'} (closeness {closeness:+d})"
    else:
        summary = "strangers (unfamiliar species)"
    return summary, learned_ways, housemates or bool(learned_ways)


def translate_parting_gesture(
    *,
    leaver: str,
    watcher: str,
    gesture: str,
    place: str | None,
    characters: dict,
    names: dict[str, str],
    caller: "ModelCaller",
    system: dict,
    ctx_paths: dict,
    active_ids: list[str],
    divination: dict,
    out_dir: Path | None,
) -> dict:
    """D6 parting gesture: one narrator call translating a leaver's gesture into what one watcher saw.

    Reuses the exchange mediation input with the leaver as speaker and the watcher as listener.
    There is no communication roll, and `triggers_holding` is recorded but never acted on.
    Only `what_they_did` is used; after one retry an invalid reply shows no gesture, never the
    leaver's own words. Returns the record kept in episode.json.
    """
    label = f"narrator.parting.{leaver}.{watcher}"
    rel_summary, learned_ways, _ = _exchange_relationship(characters, leaver, watcher)
    data = {
        "speaker": leaver,
        "speaker_name": names[leaver],
        "listener": watcher,
        "listener_name": names[watcher],
        "also_present": [],
        "focus": "each other",
        "relationship_summary": rel_summary,
        "learned_ways": learned_ways,
        "speaker_action": gesture,
        "parting": True,
        "place_view": {"call": "exchange", "here": {leaver: place, watcher: place}},
        **({"place": place} if place else {}),
    }
    prompt = vctx.assemble_context("narrator.exchange", **ctx_paths, active_residents=active_ids,
                                   divination=divination, narrator_data=data)
    messages = [system, {"role": "user", "content": prompt.verbatim.strip()}]
    record: dict[str, Any] = {"leaver": leaver, "watcher": watcher, "label": label, "place": place,
                              "gesture_written": gesture, "attempts": 0, "reply": None, "shown": None}
    for attempt in (1, 2):
        stem = f"narrator-parting-{leaver}-{watcher}" + ("-retry" if attempt == 2 else "")
        if out_dir:
            out_dir.mkdir(parents=True, exist_ok=True)
            (out_dir / f"{stem}-input.txt").write_text(vc.model_input_text(messages), encoding="utf-8")
        started = time.monotonic()
        try:
            result = caller(label, messages, exchange_mediation_schema())
            reply = result.get("parsed")
            seconds = result.get("seconds", time.monotonic() - started)
            raw_content = (result.get("raw") or {}).get("message", {}).get("content")
        except (ValueError, RuntimeError) as exc:
            reply, raw_content, seconds = None, str(exc), time.monotonic() - started
        if out_dir:
            (out_dir / f"{stem}-reply.txt").write_text(raw_content if isinstance(raw_content, str) else json.dumps(reply, ensure_ascii=False, indent=1), encoding="utf-8")
            _write_json(out_dir / f"{stem}-timing.json", {"seconds": seconds})
        record["attempts"] = attempt
        record["reply"] = copy.deepcopy(reply) if isinstance(reply, dict) else reply
        what = reply.get("what_they_did") if isinstance(reply, dict) else None
        if isinstance(what, str) and what.strip():
            record["shown"] = what.strip()
            break
    if record["shown"] is None:
        record["fallback"] = "no valid translation after retry; no gesture shown"
    if isinstance(record["reply"], dict) and record["reply"].get("triggers_holding"):
        record["holding_ignored"] = True  # a parting gesture never calls for a holding roll
    return record


# ============================================================================
# Supporting Cast Whereabouts & Draw-in (Piece 7)
# ============================================================================

def roll_supporting_cast(
    dice: vdice.Dice,
    characters: dict[str, dict],
    divination: dict,
    core_places: dict[str, str],
    supporting_ids: list[str],
    drawn_in_out: set[str] | None = None,
    *,
    places: dict | None = None,
) -> tuple[dict[str, str], list[str]]:
    """Roll whereabouts (doubled where happenings reach) and optional draw-in for supporting cast.

    When a supporting resident already has `closeness >= 1` toward an active resident and passes
    a `draw_in` roll, they earn their own Evening choice (recorded in `drawn_in_out`) rather than
    being forced to a single place. Otherwise they are placed by their `[whereabouts]` weights.

    Returns ({resident_id: starting_place}, [away_resident_ids]).
    """
    if places is None:
        places = {place: {} for res_id in supporting_ids for place in characters[res_id].get("whereabouts", {})}
    happening_places: set[str] = set()
    for h in divination.get("happenings") or []:
        if h.get("where"):
            happening_places.add(h["where"])
        happening_places.update(_sensed_places(h, places))

    active_places: dict[str, str] = {}
    away: list[str] = []
    for res_id in supporting_ids:
        ch = characters[res_id]
        wb = ch.get("whereabouts") or {}
        if not wb:
            # Subjective place names do not establish an authoritative location.
            away.append(res_id)
            continue

        # Once a relationship has grown (closeness >= 1), roll draw-in first; if drawn in, they get an Evening choice.
        drawn_toward_place = None
        for other, rel in sorted((ch.get("relationships") or {}).items()):
            if int(rel.get("closeness", 0)) >= 1 and other in core_places:
                candidate = core_places[other]
                if candidate in wb and dice.draw_in(res_id, other):
                    drawn_toward_place = candidate
                    break

        if drawn_toward_place is not None:
            active_places[res_id] = drawn_toward_place
            if drawn_in_out is not None:
                drawn_in_out.add(res_id)
            continue

        calling = [p for p in wb if p != "away" and p in happening_places]
        chosen = dice.whereabouts(res_id, calling=calling)
        if chosen == "away":
            away.append(res_id)
        else:
            active_places[res_id] = chosen
    return active_places, away


# ============================================================================
# Episode Runner (Pieces 3, 4 & 7)
# ============================================================================

ModelCaller = Callable[[str, list[dict], dict], dict]


def first_contact_schema(catches: list[dict], how_it_unfolds: bool = False) -> dict:
    fields = {"resident": {"type": "string", "enum": sorted({c["resident"] for c in catches})},
              "happening": {"type": "string", "enum": sorted({c["happening"] for c in catches})},
              "strength": {"type": "string", "enum": ["full", "edge"]},
              # Answered first, for the one catch whose line asks for it: named here, it stays out of `text`.
              **{vmis.ANSWERED_FIRST[c["astray"]]: {"type": ["string", "null"]} for c in catches if c.get("astray") in vmis.ANSWERED_FIRST},
              **({"how_it_unfolds": {"type": "string"}, "hits_all_at_once": {"type": "string", "enum": ["yes", "no"]}} if how_it_unfolds else {}),
              "text": {"type": "string"}}
    return {"type": "object", "properties": {"translations": {"type": "array", "items": {
        "type": "object", "properties": fields, "required": list(fields)}}}, "required": ["translations"]}


def validate_first_contact(reply: Any, catches: list[dict]) -> tuple[bool, dict[tuple[str, str], str]]:
    expected = {(c["resident"], c["happening"]): c["strength"] for c in catches}
    rows = reply.get("translations") if isinstance(reply, dict) else None
    if not isinstance(rows, list):
        return False, {}
    valid: dict[tuple[str, str], str] = {}
    invalid: set[tuple[str, str]] = set()
    seen: set[tuple[str, str]] = set()
    errors = False
    extras = False
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("resident"), str) or not isinstance(row.get("happening"), str):
            errors = True
            extras = True
            continue
        key = (row["resident"], row["happening"])
        if key not in expected:
            extras = True
        if key in seen:
            invalid.add(key)
            errors = True
        seen.add(key)
        if key not in expected or row.get("strength") != expected.get(key) or not isinstance(row.get("text"), str) or not row["text"].strip():
            invalid.add(key)
            errors = True
        elif key not in invalid:
            valid[key] = row["text"]
    for key in invalid:
        valid.pop(key, None)
    if extras:
        valid.clear()
    return not errors and set(valid) == set(expected), valid


def _shared_words(text):
    return re.findall(r"[^\W_]+", str(text).casefold(), flags=re.UNICODE)


def _shared_spans(text):
    words = _shared_words(text)
    return {tuple(words[i:i+8]) for i in range(max(0, len(words)-7))}


def _copies_private(text, established, notices, replies) -> bool:
    """Whether a line others will be given repeats a creature's private words (`_withhold_private_shared_cues`)."""
    return bool(_withhold_private_shared_cues({"room_events": [{"event": text}]}, established, notices, replies))


def _withhold_private_shared_cues(resolved, established, notices, replies, public=()):
    """Remove shared text containing an eight-word private span before delivery.

    Spans that also occur in public material (the happenings' own outward text, which a
    translation may repeat) are not private and never cause a cue to be withheld."""
    words = _shared_words
    def strings(value):
        if isinstance(value, str):
            yield value
        elif isinstance(value, dict):
            for item in value.values():
                yield from strings(item)
        elif isinstance(value, list):
            for item in value:
                yield from strings(item)
    public_spans = {tuple(w[i:i+8]) for text in strings(list(public)) for w in [words(text)] for i in range(max(0, len(w)-7))}
    private = {}
    for resident, records in established.items():
        texts = list(strings(records)) + [n.get("text", "") for n in notices.get(resident, [])]
        reply = replies.get(resident, {})
        texts += [n.get("how_i_read_it", "") for n in reply.get("notices", []) if isinstance(n, dict)]
        if reply.get("page"):
            texts += list(strings(reply))
        action = "" if reply.get("page") else reply.get("what_i_do", "")
        outward = set(tuple(words(action)[i:i+8]) for i in range(max(0, len(words(action)) - 7)))
        private[resident] = {tuple(w[i:i+8]) for text in texts for w in [words(text)] for i in range(max(0, len(w)-7))} - outward - public_spans
    withheld = []
    def allowed(text, kind, cue):
        w = words(text)
        spans = {tuple(w[i:i+8]) for i in range(max(0, len(w)-7))}
        owners = [rid for rid, known in private.items() if spans & known]
        if owners:
            withheld.append({"kind": kind, "cue": copy.deepcopy(cue), "residents": owners})
            return False
        return True
    resolved["room_events"] = [cue for cue in resolved.get("room_events") or [] if allowed(cue.get("event", ""), "room_event", cue)]
    for update in resolved.get("happening_updates") or []:
        update["sensed_by_place"] = [cue for cue in update.get("sensed_by_place") or [] if allowed(" ".join(str(cue.get(k) or "") for k in ("what", "edge")), "sensed_by_place", cue)]
    return withheld


def translate_first_contact(catches: list[dict], *, round_num: int, caller: ModelCaller,
                            system: dict, ctx_paths: dict, out_dir: Path | None, views: dict | None = None, how_it_unfolds: bool = False) -> tuple[dict, list[dict]]:
    """`how_it_unfolds`: also ask how each thing came, for those who write whole pages. It is kept with its catch."""
    intro = vctx.assemble_context("narrator.first_contact_system", **ctx_paths)
    valid, kept_rows = {}, {}
    for attempt in (1, 2):
        missing = [c for c in catches if (c["resident"], c["happening"]) not in valid]
        prompt = vctx.assemble_context("narrator.first_contact", **ctx_paths, narrator_data={"catches": missing, "views": views or {}})
        messages = [{"role": "system", "content": intro.verbatim.strip()}, {"role": "user", "content": "\n\n".join([
            prompt.verbatim.strip(), *([vctx.block_text_line("first_contact.how_it_unfolds", ctx_paths.get("prompts_dir"))] if how_it_unfolds else [])])}]
        stem = f"narrator-first-contact-r{round_num}" + ("-retry" if attempt == 2 else "")
        if out_dir:
            out_dir.mkdir(parents=True, exist_ok=True)
            (out_dir / f"{stem}-input.txt").write_text(vc.model_input_text(messages), encoding="utf-8")
        started = time.monotonic()
        try:
            result = caller(f"narrator.first_contact.r{round_num}", messages, first_contact_schema(missing, how_it_unfolds))
            reply = result.get("parsed")
            seconds = result.get("seconds", time.monotonic() - started)
            raw_content = (result.get("raw") or {}).get("message", {}).get("content")
        except (ValueError, RuntimeError) as exc:
            reply, raw_content, seconds = None, str(exc), time.monotonic() - started
        if out_dir:
            (out_dir / f"{stem}-reply.txt").write_text(raw_content if isinstance(raw_content, str) else json.dumps(reply, ensure_ascii=False, indent=1), encoding="utf-8")
            _write_json(out_dir / f"{stem}-timing.json", {"seconds": seconds})
        if valid and isinstance(reply, dict) and isinstance(reply.get("translations"), list):   # one already kept, sent again, spoils nothing
            reply = {**reply, "translations": [r for r in reply["translations"] if not (isinstance(r, dict) and any((r.get("resident"), r.get("happening")) == k for k in valid))]}
        ok, accepted = validate_first_contact(reply, missing)
        valid.update(accepted)
        # Keep the other answers from the same row as the translation.
        for row in (reply.get("translations") or []) if isinstance(reply, dict) and isinstance(reply.get("translations"), list) else []:
            if (isinstance(row, dict) and isinstance(row.get("resident"), str) and isinstance(row.get("happening"), str)
                    and (row["resident"], row["happening"]) in accepted):
                kept_rows[(row["resident"], row["happening"])] = row
        if ok:
            break
    for catch in catches:
        box = vmis.ANSWERED_FIRST.get(catch.get("astray"))
        rows = (reply or {}).get("translations") if isinstance(reply, dict) else None
        key = (catch["resident"], catch["happening"])
        row = kept_rows.get(key, next((r for r in rows or [] if isinstance(r, dict) and (r.get("resident"), r.get("happening")) == key), {}))
        if box and _usable_text(row, box):
            catch["said_first"] = row[box].strip()
        if how_it_unfolds and _usable_text(row, "how_it_unfolds"):
            catch["how_it_unfolds"] = row["how_it_unfolds"].strip()
            # What it only caught the edge of has left it room, whatever the answer.
            catch["all_at_once"] = row.get("hits_all_at_once") == "yes" and catch["strength"] == "full"
    fallbacks = [{"round": round_num, "resident": c["resident"], "happening": c["happening"],
                  "strength": c["strength"], "source_text": c["text"]}
                 for c in catches if (c["resident"], c["happening"]) not in valid]
    return valid, fallbacks


def _takes_unreadable(label: str) -> bool:
    """Calls whose caller has its own way on from a reply that cannot be read: a resident's Opening, round or
    exchange goes to the Narrator to take up (`venus_taken_up`), and these Narrator calls retry in their own words."""
    who, _, stage = label.partition(".")
    return (label.startswith(("narrator.first_contact.", "narrator.parting.", "narrator.navigation.", "narrator.taken_up.", "narrator.sensing.", doorway.LABEL, doorway.AFTER, "continuity_check."))
            or who != "narrator" and (stage == "opening" or stage.startswith(("opening.", "round", "exchange.", "lost_part.", "journal."))))   # a journal's steps; the one form it falls back on is plain "journal"


def _default_ollama_caller(model: str, num_ctx: int, temperature: float, think: bool, *, keep_invalid: bool = False) -> ModelCaller:
    def call(label: str, messages: list[dict], schema: dict | None) -> dict:
        if schema is None:   # prose, for a turn written in steps, which has its own way on from a reply that broke off
            vc.about_to_ask(label)
            resp = vc.call_ollama(model, messages, num_ctx, temperature, think, schema=vc.PROSE)
            text = None if resp.get("done_reason") == "length" else resp.get("message", {}).get("content", "").strip()
            return {"parsed": text, "raw": resp, "seconds": round((resp.get("total_duration") or 0) / 1e9, 1)}
        sec, tolerant = 0.0, keep_invalid or _takes_unreadable(label)
        # A reply that broke off or came garbled is simply asked for once more. (The private Narrator calls that
        # take an unreadable reply have their own retry, in their own words, and so do a turn's steps and its director.)
        asks = 1 if tolerant and (keep_invalid or any(part in label for part in (".step", ".director", ".arms", ".small")) or label.startswith(("narrator.", "continuity_check."))) else 2
        for ask in range(asks):
            vc.about_to_ask(label)
            resp = vc.call_ollama(model, messages, num_ctx, temperature, think, schema=schema)
            content = resp.get("message", {}).get("content", "")
            sec = round(sec + (resp.get("total_duration") or 0) / 1e9, 1)
            try:
                parsed = json.loads(content)
                break
            except ValueError as exc:
                if ask + 1 < asks:
                    print(f"  [{label}: reply could not be read; asking once more]", flush=True)
                    continue
                if tolerant:
                    return {"parsed": None, "raw": resp, "seconds": sec}
                raise RuntimeError(f"{label} did not return valid JSON ({sec}s): {content[:300]!r}") from exc
        return {"parsed": parsed, "raw": resp, "seconds": sec}
    return call


def _eligible_places_for(res_id: str, characters: dict, cast: dict, all_places: list[str], forced_place: str | None = None) -> list[str]:
    return resident_map.names(characters[res_id])


def _subjective_place(character: dict, physical: str, somewhere: str | None = None) -> str:
    if physical == tu.SOMEWHERE_ELSE:
        return vctx.somewhere_label(somewhere)
    return vctx.place_label(character, physical) or "an unfamiliar place"


def _engrossed(rules: dict, mood: str, conditions: list[dict]) -> bool:
    """An absorbed mood or condition, as listed in rules/dice.toml [departures]."""
    moods = set(vdice.rule(rules, "departures.engrossed_moods"))
    names = set(vdice.rule(rules, "departures.engrossed_conditions"))
    return mood in moods or any(c.get("name") in names for c in conditions or [])


def _left(origin: str | None, dest: str | None, places: dict) -> bool:
    """Count a resolved move, including a first-night choice with no recorded origin."""
    return dest in places and not dest.startswith("_") and origin != dest


# A departure record's reason when the leaver had no known origin; handled like "stayed put".
UNKNOWN_ORIGIN = "origin unknown"
NOT_A_DEPARTURE = ("stayed put", UNKNOWN_ORIGIN)


def seen_departures(
    dice: vdice.Dice,
    places: dict,
    *,
    watcher: str,
    watcher_origin: str | None,
    mood: str,
    conditions: list[dict],
    earlier: list[dict],
) -> tuple[list[tuple[str, str, str]], list[dict]]:
    """Which earlier choosers a later chooser saw leave, and what they learned of where (D6 Step 1).

    `earlier` holds {"id", "name", "origin", "place"} per earlier chooser, with canonical places.
    An earlier chooser who stayed in a known place is recorded without a roll. So is one with
    no known origin (a world's first night): everyone arrives, nobody is seen leaving anyone,
    and their parting gesture stays in their own saved Opening only. A departure
    is seen when it set out from the watcher's place or a neighbour of it; a watcher with
    no known origin counts as setting out together. An engrossed watcher notices it only on an
    edge-strength Catching roll (from a neighbouring place when the leaver set out from one).
    A destination in view gives the place; otherwise the first place on the leaver's route.
    Returns (prompt leavers, record for episode.json).
    """
    absorbed = _engrossed(dice.rules, mood, conditions)
    leavers: list[tuple[str, str, str]] = []
    record: list[dict] = []
    for e in earlier:
        dest, origin = e.get("place"), e.get("origin")
        if dest not in places or dest.startswith("_"):
            continue
        if dest == origin:
            record.append({"leaver": e["id"], "shown": None, "place": None,
                           "engrossed_roll": None, "reason": "stayed put"})
            continue
        if origin is None:
            record.append({"leaver": e["id"], "shown": None, "place": None,
                           "engrossed_roll": None, "reason": UNKNOWN_ORIGIN})
            continue
        together = watcher_origin is None
        if not together and not navigation.in_view(places, watcher_origin, origin):
            continue
        roll = None
        if absorbed:
            r = dice.catch(watcher, keen_on="no", from_neighbour=not together and origin != watcher_origin,
                           applies=always_bears(dice.characters.get(watcher) or {}, "noticing_someone_leave"),
                           conditions=conditions, what=f"{e['name']} leaving", departure_of=e["id"])
            roll = {"seq": dice.log[-1]["seq"], "total": r.total, "outcome": r.outcome}
            if r.outcome == "nothing":
                record.append({"leaver": e["id"], "shown": None, "place": None, "engrossed_roll": roll})
                continue
        watch_from = watcher_origin or origin
        route_from = origin or watcher_origin
        step = None if watch_from is None or navigation.in_view(places, watch_from, dest) else navigation.first_step(places, route_from, dest)
        shown, place = ("direction", step) if step else ("place", dest)
        leavers.append((e["name"], place, shown))
        record.append({"leaver": e["id"], "shown": shown, "place": place, "engrossed_roll": roll})
    return leavers, record


def _sensed_places(happening: dict, places: dict, *, vantage=None) -> dict:
    return {sense["from"]: sense for sense in vreach.expand_sensing(
        happening.get("how_it_can_be_sensed") or [], places, vantage=vantage, home=happening.get("where"))}


def _compact_sensing(happening: dict) -> dict:
    return {sense["from"]: sense for sense in happening.get("how_it_can_be_sensed") or []}


def _answer_destinations(origin: str, current: set[str], places: dict) -> set[str] | None:
    # A happening carries through the lake only when it is already sensed on the
    # water route. A reach tag alone (such as the Forest's distant lake view)
    # describes what a place can sense, not what this particular happening does.
    surface = {"The Water's Surface", "The Dock"}
    deep = {"The Deep"}
    if ("The Grotto" in places.get("The Deep", {}).get("neighbours", [])
            or "The Deep" in places.get("The Grotto", {}).get("neighbours", [])):
        deep.add("The Grotto")
    if origin == "The Deep" and current & (surface | (deep - {"The Deep"})):
        return ((surface | deep | {"The Porch"}) & places.keys()) - current
    if origin != "The Deep" and current & (surface | deep):
        return (deep & places.keys()) - current
    return None


def roll_happening_turn(dice: vdice.Dice, happening: dict, places: dict, engaged_places=(), *,
                       previous: str | None = None, round_num: int | None = None,
                       shared_footprint: bool = False) -> dict:
    """Roll and fix a happening's footprint before the narrator writes its sensory text."""
    origin = happening["where"]
    compact = set(_compact_sensing(happening))
    current = set(_sensed_places(happening, places))
    shared_footprint = shared_footprint or bool(compact & places.get("_reaches", {}).keys())
    engaged = set(engaged_places) - {tu.SOMEWHERE_ELSE}  # a happening never reaches off the map
    unexposed = engaged - current
    neighbours = {nb for place in current for nb in places.get(place, {}).get("neighbours", [])}
    neighbours = (neighbours & places.keys()) - current
    crossing = _answer_destinations(origin, current, places)
    local_answers = {
        place for place in neighbours
        if any(place in places.get(source, {}).get("neighbours", [])
               and {source, place} != {"The Deep", "The Water's Surface"} for source in current)
    }
    excluded = {vdice.canonical_turn(previous)} if previous else set()
    rerolls = []
    while True:
        turn = dice.turn(happening["name"], exclude=excluded, round_num=round_num)
        destinations = ()
        if turn in ("echoes", "is shared", "shifts", "answers"):
            if turn == "answers":
                destinations = local_answers if crossing is None else crossing
            else:
                destinations = neighbours
            reason = None if destinations else "no_eligible_destination"
        elif turn == "turns toward whoever approached" and shared_footprint:
            destinations = unexposed
            reason = None if destinations else "no_eligible_destination" if engaged else "no_engaged_resident"
        elif turn in ("turns toward whoever approached", "plays along"):
            reason = None if engaged else "no_engaged_resident"
        else:
            reason = None
        if reason is None:
            break
        dice.log[-1]["inputs"]["rejected"] = reason
        rerolls.append({"turn": turn, "reason": reason})
        excluded.add(turn)

    targets = set()
    if destinations:
        targets.add(dice.rng.choice(sorted(destinations)))
    elif turn in ("turns toward whoever approached", "plays along"):
        targets = engaged
    elif turn == "offers itself":
        targets.add(dice.rng.choice(sorted(engaged)) if engaged else origin)
    elif turn == "reveals" and not shared_footprint:
        targets.add(origin)

    centers = turn == "shifts" or (turn == "offers itself" and shared_footprint)
    required = targets if centers else compact | targets
    if turn == "plays along":
        required = compact
    effect = {
        "turn": turn, "origin": origin,
        "previous_places": sorted(compact), "target_places": sorted(targets), "places": sorted(required),
        "edge_only": turn == "hides" or (bool(happening.get("edge_only")) and
                                         turn not in ("deepens", "reveals", "offers itself")),
        "still_active": turn != "fades",
        "rerolls": rerolls,
    }
    if turn == "answers":
        effect["crosses_lake"] = crossing is not None
    dice.log[-1]["inputs"].update(effect)
    return effect


def enforce_happening_updates(happenings: list[dict], updates: list[dict], effects: dict,
                              origins: dict, sensing_history: dict | None = None) -> tuple[list[dict], list[dict], list[dict]]:
    """Keep the narrator's sensing text within the footprint and activity fixed by the dice."""
    rejected, duplicates, accepted = [], [], []
    by_name = {}
    for update in updates:
        if not isinstance(update, dict):
            rejected.append({"reason": "invalid_update", "update": update})
            continue
        name = update.get("name")
        if name not in effects:
            rejected.append(update)
        elif name in by_name:
            duplicates.append(update)
            rejected.append({"name": name, "reason": "duplicate_update", "update": update})
        else:
            by_name[name] = update

    for happening in happenings:
        name = happening["name"]
        effect = effects[name]
        origin = origins[name]
        initial = _compact_sensing(origin)
        prior = {**initial, **((sensing_history or {}).get(name) or {}), **_compact_sensing(happening)}
        origin_edge = prior.get(origin["where"], next(iter(initial.values()), {})).get("edge", "")
        update = by_name.get(name, {})
        if not update:
            rejected.append({"name": name, "reason": "missing_update"})
        if update.get("still_active") is not effect["still_active"]:
            rejected.append({"name": name, "reason": "still_active", "received": update.get("still_active"),
                             "used": effect["still_active"]})
        if "edge_only" in update and update["edge_only"] is not effect["edge_only"]:
            rejected.append({"name": name, "reason": "edge_only", "received": update["edge_only"],
                             "used": effect["edge_only"]})
        model_senses = {}
        for sense in update.get("sensed_by_place") or []:
            if not isinstance(sense, dict):
                rejected.append({"name": name, "reason": "invalid_sensing", "sense": sense})
                continue
            place = sense.get("from")
            if place not in effect["places"]:
                rejected.append({"name": name, "reason": "unexpected_place", "sense": sense})
            elif place in model_senses:
                rejected.append({"name": name, "reason": "duplicate_place", "sense": sense})
            elif not all(isinstance(sense.get(key), str) and sense[key].strip() for key in ("what", "edge")):
                rejected.append({"name": name, "reason": "missing_sensing_text", "sense": sense})
            else:
                model_senses[place] = sense
        senses = []
        for place in effect["places"]:
            if place in model_senses:
                senses.append(model_senses[place])
                continue
            fallback = prior.get(place, {"from": place, "what": origin_edge, "edge": origin_edge})
            senses.append(fallback)
            rejected.append({"name": name, "reason": "restored_place", "place": place,
                             "source": "previous_sensing" if place in prior else "origin_edge"})
        accepted.append({**update, "name": name, "happening_id": happening["id"],
                         "sensed_by_place": senses, "edge_only": effect["edge_only"],
                         "still_active": effect["still_active"]})
    return accepted, rejected, duplicates


def _judge_exchange_group(request: dict, resident_state: dict) -> tuple[list[str], dict | None]:
    raw = request.get("participants") or [request.get("initiator"), request.get("responder")]
    groups: dict[str, list[str]] = {}
    for resident in dict.fromkeys(raw):
        if resident in resident_state:
            groups.setdefault(resident_state[resident]["place"], []).append(resident)
    largest = max(groups.values(), key=len, default=[])
    kept = largest if len(largest) >= 2 else []
    rejection = None
    if len(groups) > 1:
        rejection = {
            "request": request,
            "reason": "participants_in_different_places",
            "places": {r: place for place, residents in groups.items() for r in residents},
            "kept_participants": kept,
            "dropped_participants": [r for r in dict.fromkeys(raw) if r in resident_state and r not in kept],
        }
    return kept, rejection


def unattended_turns(dice: vdice.Dice, happenings: list[dict], places: dict, *,
                     caught=(), prior_turns=None, shared=()) -> tuple[dict, dict]:
    turns, effects = {}, {}
    prior_turns = prior_turns or {}
    for happening in happenings:
        name = happening["name"]
        if name in caught:
            continue
        if name not in prior_turns:
            effects[name] = roll_happening_turn(dice, happening, places, shared_footprint=name in shared)
        turns[name] = prior_turns.get(name) or effects[name]["turn"]
    return turns, effects


# ---- Brief 24 §3: journeys during a night. ----

def _navigate_move(*, resident_id: str, resident_name: str | None, character: dict, places: dict,
                   descriptions: dict[str, str], current_place: str | None, move_to: str, what_i_do: str | None,
                   round_num: int, others: list[dict], caller: "ModelCaller", dice: vdice.Dice,
                   hint: dict | None = None) -> dict[str, Any]:
    """Where a round's `move_to` heads: the Narrator reads the resident's words against the places it
    could reach (where it is, its neighbours and its known places, within the body) and dice pick
    among those that fit. A neighbour is then a one-step move; a known place farther away, a journey.
    From somewhere else it is read as an Opening with no starting place: the known places and those next to them."""
    here = tu.on_map(current_place)

    def candidates(include: tuple = ()) -> list[dict]:
        return navigation.reachable_places(character, places, here, descriptions=descriptions,
                                           mode="round" if here else "opening", include=include)

    return navigation.interpret_wander(
        caller, dice, resident_id=resident_id, resident_name=resident_name, character=character, places=places,
        current_place=here, where_i_go=move_to, opening_or_action=what_i_do, wandering_hint=hint,
        may_be_away=False, others=others, label=f"narrator.navigation.round{round_num}.{resident_id}",
        candidates=candidates(), beyond=lambda passed: candidates(tuple(navigation.neighbours_of(places, passed))))


def _usable_text(reply: Any, key: str) -> bool:
    return isinstance(reply, dict) and isinstance(reply.get(key), str) and bool(reply[key].strip())


def _as_sent(response: dict) -> Any:
    """What a resident sent, as it came: its parsed reply, or its raw words when that could not be read."""
    return response["parsed"] if response.get("parsed") is not None else navigation._reply_content(response)


def _together(a: dict, b: dict) -> bool:
    """Whether two residents are in the same place. Whoever is somewhere else is there alone."""
    return a["place"] == b["place"] and a["place"] != tu.SOMEWHERE_ELSE


def _run_core_openings(
    opening_order, *, resident_state, dice, places_toml, origin_for, run_opening,
    characters, caller, ctx_paths, div, out_dir, parting_gestures, verbose,
    stop_on_parting_failure,
):
    """Play housemate Openings in order, including each watcher's view of earlier departures."""
    earlier_choosers: list[dict] = []
    parting_system: dict | None = None
    for res_id in opening_order:
        st = resident_state[res_id]
        seen, st["departures_seen"] = seen_departures(
            dice, places_toml, watcher=res_id, watcher_origin=origin_for(res_id), mood=st["mood"],
            conditions=st["conditions"], earlier=earlier_choosers,
        )
        # D6 parting gesture: for each departure this resident saw, the leaver's gesture (if any)
        # reaches them only as the narrator's translation, one call per watcher, before they choose.
        seen_entries = [d for d in st["departures_seen"] if d.get("shown")]
        assert len(seen_entries) == len(seen)
        for d in st["departures_seen"]:
            d["gesture"] = None
        shown_leavers: list[tuple[str, ...]] = []
        for d, leaver_line in zip(seen_entries, seen):
            written = (resident_state[d["leaver"]].get("opening") or {}).get("parting_gesture")
            if isinstance(written, str) and written.strip():
                if parting_system is None:
                    # Built once for every parting call: the core cast, before anyone's place is settled.
                    parting_system = {"role": "system", "content": vctx.assemble_context(
                        "narrator.system", **ctx_paths, active_residents=opening_order, divination=div).verbatim.strip()}
                leaver_origin = next(e["origin"] for e in earlier_choosers if e["id"] == d["leaver"])
                rec = translate_parting_gesture(
                    leaver=d["leaver"], watcher=res_id, gesture=written.strip(),
                    place=leaver_origin or origin_for(res_id), characters=characters,
                    names={r: resident_state[r]["name"] for r in opening_order}, caller=caller,
                    system=parting_system, ctx_paths=ctx_paths, active_ids=opening_order, divination=div,
                    out_dir=None if stop_on_parting_failure else out_dir,
                )
                parting_gestures.append(rec)
                d["gesture"] = rec["shown"]
                if stop_on_parting_failure and rec["shown"] is None:
                    raise RuntimeError(f"{rec['label']}: {rec['fallback']}")
                if verbose and rec["shown"] is None:
                    print(f"  [Parting] {rec['label']}: {rec['fallback']}")
            shown_leavers.append((*leaver_line, d["gesture"]))
        # A housemate that went somewhere else did set out, though nobody can say where to.
        any_left = any(_left(e["origin"], e["place"], places_toml) or e["place"] == tu.SOMEWHERE_ELSE for e in earlier_choosers)
        run_opening(res_id, leavers=shown_leavers, departures_unnoticed=any_left and not seen)
        earlier_choosers.append({"id": res_id, "name": st["name"], "origin": st["opening_origin"], "place": st["place"]})

    return earlier_choosers


def run_episode(
    *,
    divination: dict,
    source_label: str,
    episode_num: int | None = None,
    seed: int | None = None,
    tired: bool = False,
    residents_override: list[str] | None = None,
    min_rounds: int = 2,
    max_rounds: int = 3,
    max_exchange_beats: int = 4,
    no_embed: bool = False,
    caller: ModelCaller | None = None,
    out_dir: Path | None = None,
    worldbuilding: Path | None = None,
    story_dir: Path | None = None,
    dry_run: bool = False,
    verbose: bool = True,
    confirm_mode_change: bool = False,
    continuity_caller: ModelCaller | None = None,
    diviner_check: dict | None = None,
    diagnostics_root: Path | None = None,
    opening_replay: dict | None = None,
) -> dict[str, Any]:
    """Run a full episode, or stop after the housemates' saved setup and replayed Openings."""
    if verbose and hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(line_buffering=True)
        except Exception:
            pass
    paths = config.story_paths()
    wb = Path(worldbuilding or paths["worldbuilding"])
    story_dir = Path(story_dir or paths["story"])
    replaying_openings = opening_replay is not None
    if replaying_openings and "perspective_mode" in opening_replay:
        perspective_mode = config.validate_perspective_mode(opening_replay["perspective_mode"])
    else:
        perspective_mode = vchron.check_mode_change(story_dir, confirm_mode_change=confirm_mode_change)
    if episode_num is None:
        episode_num = vchron.next_episode_number(story_dir)
    if diviner_check is None and not dry_run and not replaying_openings and out_dir:
        check_path = Path(out_dir).parent / "diviner" / "continuity-check-diviner.json"
        if check_path.exists():
            diviner_check = json.loads(check_path.read_text(encoding="utf-8"))
    shared, characters = vctx.load_characters(wb)
    seed_text = (wb / "seed.md").read_text(encoding="utf-8")
    cast = vctx.extract_cast_entries(seed_text)
    all_places = vctx.seed_places_list(seed_text)
    valid_places = set(all_places)
    places_toml = vctx.load_places(wb)
    place_descriptions = vctx.seed_place_descriptions(seed_text)
    place_lines = vrel.described(wb, place_descriptions)   # one idea per line, for a director
    cond_defs = vctx.load_conditions()
    narrator_standing = {standing_condition_key(n): n for n in vctx.condition_names_set_by("narrator")}
    mood_defs = vctx.load_moods(board=shared.get("board"))

    def _roll_conditions(st: dict[str, Any]) -> list[dict[str, Any]]:
        """Active conditions, plus what the mood it is in now is good or poor at. The rolled mood only opened the evening
        (June, 2026-12-24), so it is the Narrator who says, each round, which mood that has become."""
        # Before the Narrator has said it once, the evening is still where that roll began it.
        mood_cond = vctx.mood_as_condition(mood_defs, st["mood_now"] if "mood_now" in st else st.get("mood"))
        return [*st["conditions"], *([mood_cond] if mood_cond else [])]

    def _starting_conditions(res_id: str) -> list[dict[str, Any]]:
        conds: list[dict[str, Any]] = [dict(cond_defs["tired"])] if tired else []
        for cond in conds:
            cond.update({"id": f"condition-{res_id}-tired-{episode_num}", "future_episodes": 0, "_carried": False})
        existing = {c["name"] for c in conds}
        for c in vchron.active_conditions_for_episode(story_dir, res_id, cond_defs):
            if c["name"] not in existing:
                conds.append(c)
                existing.add(c["name"])
        return conds

    ctx_paths = dict(worldbuilding=wb, story_dir=story_dir, characters_override=characters, perspective_mode=perspective_mode)

    reaches = places_toml.get("_reaches", {})
    vantage = vctx.load_block_text()["reach_vantage"]
    div = normalize_divination_places(divination, valid_places, reaches=reaches)
    # Worn words rest tonight, in what the Diviner hands over and then in the Narrator's own lines, or they go round:
    # into what a creature senses, what it carries, and the evening after. Counted apart: the Diviner's text is read whole.
    from_diviner, resting = vwords.Resting(most=1, lift=vwords.lifting()), vwords.Resting(lift=vwords.lifting())
    div = from_diviner.fields(div, "venus_message", "sky_and_weather")
    div["happenings"] = [{**from_diviner.fields(h, "what_begins"), **({"how_it_can_be_sensed": [from_diviner.fields(x, "what", "edge") for x in h["how_it_can_be_sensed"]]}
                          if isinstance(h.get("how_it_can_be_sensed"), list) else {})} for h in div.get("happenings") or []]
    carry_diagnostics = []
    div["happenings"] = vcarry.play_happenings(
        div, vchron.load_ledger(story_dir).get("live_happenings") or [], episode_num,
        diagnostics=carry_diagnostics)
    div = normalize_divination_places(div, valid_places, reaches=reaches)
    deep_place = vctx.load_context_map()["blocks"]["anglerfish_deep_sight"]["place"]
    topside_cues = {}
    for h in div.get("happenings") or []:
        topside_cues.update(vreach.topside_sensing(h.get("how_it_can_be_sensed") or [], places_toml, deep_place))
    happening_ids = {h["name"]: h["id"] for h in div["happenings"]}
    carried_ids = {h["id"] for h in div["happenings"] if h.get("carried_from")}
    slugs = [vctx.slug(h["name"]) for h in div["happenings"] if h["id"] not in carried_ids]
    duplicate_slugs = {slug for slug in slugs if slugs.count(slug) > 1}
    sky = vdice.episode_sky(div)
    if sky:
        div, sky_normalizations = vd.add_episode_sky(div, sky)
    else:
        sky_normalizations = []
    dice = vdice.Dice(seed=seed if seed is not None else div.get("dice_seed"), characters=characters)

    # Determine core + supporting cast
    if residents_override:
        core_ids = [r for r in residents_override if r in characters]
        supporting_ids: list[str] = []
    else:
        core_ids = [r for r in characters if vcast.lives_here(r)]
        supporting_ids = [r for r in characters if not vcast.lives_here(r)]

    # Memory store + optional embedder
    stored_memories = vm.load_memory_store(story_dir)
    place_details = vplaces.load(story_dir)
    ecfg, mcfg = config.embedding_settings(), config.memory_settings()
    skip_embed = no_embed or dry_run or not stored_memories
    if replaying_openings:
        embedder, embed_status = vn._try_embedder(skip_embed, settings={**ecfg, "num_gpu": 0, "cache_dir": None})
    else:
        embedder, embed_status = vn._try_embedder(skip_embed)
    recalled_by_resident: dict[str, dict[str, dict[str, Any]]] = {}
    # A resident's turn prompts are already visibility-filtered. Preserve them in
    # the order actually sent, including repeated recall, for their Chroniclers.
    resident_episode_transcripts: dict[str, list[dict[str, Any]]] = {}

    def record_resident_turn(res_id: str, turn_id: str, kind: str, prompt: str,
                             reply: dict, memory_result: vm.RetrievalResult | None = None,
                             system_input: str | None = None, card: dict | None = None, felt: dict[str, str] | None = None) -> None:
        memories: list[dict[str, Any]] = []
        for memory in memory_result.memories if memory_result is not None else []:
            record = memory.record
            if res_id not in (record.get("visible_to") or []):
                raise RuntimeError(f"Memory recall returned a record not visible to {res_id}")
            memories.append({key: copy.deepcopy(record[key]) for key in ("id", "episode", "kind", "text", "visible_to") if key in record})
        turn = {"turn_id": turn_id, "kind": kind}
        if system_input is not None:
            turn["system_input"] = system_input
        if vcast.knows_only_the_deep(res_id):
            memories = vreach.withhold_topside(memories, topside_cues)
        turn.update({"input": prompt, "memories_presented": memories, "response": copy.deepcopy(reply)})
        if reply.get("page"):
            turn["page"] = True
        if card:
            turn["card"] = copy.deepcopy(card)
        if felt:
            turn["felt"] = dict(felt)
        resident_episode_transcripts.setdefault(res_id, []).append(turn)

    candidate_memories: list[dict] = []
    cards_used: dict[str, dict[str, list[str]]] = {}   # what each resident's cards have shown tonight, so that it rests
    parts_doing: dict[str, dict[str, dict]] = {}       # what each part of a body was last at
    parts_met: dict[str, dict[str, Any]] = {}          # which parts have been awake tonight, what they were near, and where the body has been

    unnoticed: dict[str, dict[str, Any]] = {}          # a part at something its creature has not noticed, kept from round to round
    writing_loop = config.turn_writing_settings()["on"]
    feeling_visible_overlaps: list[dict[str, Any]] = []
    turns_in_steps: list[dict[str, Any]] = []          # each turn written in steps: its calls, and which had to be asked again

    def new_card(res_id: str, round_num: int | None = None, meeting: bool = False) -> dict[str, Any]:
        state = resident_state.get(res_id) or {}
        zone = vwand.zone_for(places_toml, tu.on_map(state["place"]) if state.get("place") else None, vwand.body_zones(characters[res_id], places_toml))
        doing = body_doing(zone, moving=bool(state.get("journey")))
        if (arm := unnoticed.get(res_id)) and arm.get("fast") and arm["place"] != state.get("place"):   # carried off some other way
            unnoticed.pop(res_id)
        taken = frozenset({unnoticed[res_id]["part"]} if res_id in unnoticed else ())
        card = vvoice.roll_card(dice, res_id, characters[res_id], cards_used.setdefault(res_id, {}), None if state.get("feels_now") else state.get("mood"), doing, taken)
        if card.get("habit"):
            card["habit_box"] = vctx.block_text_line("voice_card.habit_asked", habit=card["habit"])
        if "spread" in (card.get("body") or {}) and (met := vvoice.learned(card, res_id, [*stored_memories, *candidate_memories])):
            card["body"]["learned"] = met
        if round_num and "spread" not in (card.get("body") or {"spread": None}):
            here = vmeet.in_reach(characters[res_id], state.get("place"), places_toml)
            vvoice.within_reach(dice, res_id, card, here.get("within_reach") or [], cards_used[res_id])
            met = parts_met.setdefault(res_id, {"awake": set(), "near": set(), "places": {}})
            # Only a round asks what a returning part brought back, so in a meeting it waits for the next one.
            # One thing at a time: while a part is at something unnoticed, nothing else comes back.
            if not meeting and res_id not in unnoticed and (body := card.get("body")):
                doing_now, small = parts_doing.setdefault(res_id, {}), lambda p: vmeet.in_reach(characters[res_id], p, places_toml)["small_things"]
                # What it could clean forget, each with the conversation as it would then stand.
                say = lambda key, **v: vctx.block_text_line(f"voice_card.{key}", ctx_paths.get("prompts_dir"), **v)
                # A memory shown beside the conversation keeps a thing known, just as the conversation does.
                recalled = json.dumps([g.memories for g in state.get("situations") or [] if g], ensure_ascii=False, default=str)
                clean = {n: c for n, d in doing_now.items() if d.get("small") and not vvoice._speaks_of(d["small"], recalled) and
                         (c := vvoice.forget(state["messages"], resident_episode_transcripts.get(res_id) or [], n, d["small"], say))} if (characters[res_id]["self"].get("comes_back")) else {}
                finds = [x for p, since in met["places"].items() if since < round_num for x in small(p) if not any(n.startswith(x) for n in met["near"])]
                fast = [] if state.get("journey") else [x for x in here.get("holds_fast") or [] if x not in met["near"] and x not in (body.get("near") or {}).values()]
                back = vvoice.comes_back(dice, res_id, characters[res_id], card, doing_now, round_num, finds=finds, fast=fast, clean=clean,
                                         unseen=[p for p in characters[res_id]["self"]["parts"] if p not in met["awake"]])
                if back:
                    if back.get("name") in clean:
                        state["messages"] = clean[back["name"]]
                        # The feeling it comes in with may speak of the thing too. The Narrator goes on knowing it.
                        if felt := state.get("feels_now"):
                            state["felt_without_it"] = {felt: vvoice._without(felt, back["held"])}
                        if notes := state.get("director_before"):   # and so may the last director's
                            state["director_before"] = vvoice._without(notes, back["held"])
                    if back.get("held"):
                        unnoticed[res_id] = {**back, "place": state.get("place"), "since": round_num, "turns": []}
                    else:
                        body["forgotten"] = back
                    met["awake"].add(back["part"])
                    met["near"].update(x for x in (back.get("held"),) if x)
                met["places"].setdefault(state.get("place"), round_num)
            if body := card.get("body"):
                met["awake"].update(p for name in body["awake"] for p in vvoice.members(card, name))
                met["near"].update((body.get("near") or {}).values())
        return card

    def own_part_catch(res_id: str, arm: dict) -> dict:
        return {"resident": res_id, "place": resident_state[res_id]["place"], "happening": arm["held"], "strength": "full", "text": arm["held"], "astray": None, "lost_part": arm["part"]}

    def remembered_at_place(res_id: str) -> str:
        """What the whole creature remembers of where it is now, for one of its parts."""
        place = tu.on_map(resident_state[res_id]["place"])
        return vvoice.remembered_here([m for m in [*stored_memories, *candidate_memories] if res_id in (m.get("visible_to") or [])
                                       and m.get("kind") == "perceived" and place in (m.get("places") or [])
                                       and not (perspective_mode == "multinatural" and vmeet.changed_since(m, characters[res_id]))])

    def part_goes_on(res_id: str, card: dict, round_num: int) -> None:
        """A part's next turn at whatever it has hold of, and the roll for whether its creature notices. Kept with the card,
        for the record: the creature hears of it only once it notices, and the Storyteller only from the creature."""
        arm = unnoticed[res_id]
        arm.setdefault("felt", vctx.block_text_line("own_part.only_felt", ctx_paths.get("prompts_dir")))
        way = vvoice.part_way(dice, res_id, characters[res_id], cards_used[res_id], bool(arm.get("fast")))
        asked = vvoice.lost_part_prompt(characters[res_id], arm["part"], None, "", remembered_at_place(res_id), arm["felt"], arm.get("did", ""), way)
        quick = caller(f"{res_id}.lost_part.r{round_num}", [{"role": "user", "content": asked}], vown.ARM_REPLY)["parsed"]
        if _usable_text(quick, "what_i_do"):
            arm.update(did=quick["what_i_do"].strip(), feels=quick["what_i_feel"].strip() if _usable_text(quick, "what_i_feel") else arm["felt"],
                       in_the_beak=quick.get("in_the_beak") is True)
        turn = {"round": round_num, "asked": asked, **{k: arm.get(k) for k in ("feels", "did", "in_the_beak")}}
        if arm.get("did") and not arm["in_the_beak"]:   # its own mouth it notices without a roll
            conds = _roll_conditions(resident_state[res_id])
            rolled = dice.notice_own_part(res_id, applies=always_bears(characters[res_id], "noticing_its_own_parts"), conditions=conds, what=arm["part"])
            turn["roll"] = rolled.total
        arm["noticed"] = bool(arm.get("did")) and (arm["in_the_beak"] or rolled.outcome == "noticed")
        arm["turns"].append({**turn, "noticed": arm["noticed"]})
        card["body"]["unnoticed"] = copy.deepcopy({k: v for k, v in arm.items() if k not in ("feels", "did", "in_the_beak", "was")})

    def turns_to_it(res_id: str, arm: dict, round_num: int, *, tug: bool = False) -> dict[str, Any] | None:
        """The creature notices, inquires, and only then says what it makes of the thing and what it does. It all stays in its
        conversation. None, with nothing kept, when it cannot be read: the part then simply goes on."""
        messages, label = resident_state[res_id]["messages"], f"{res_id}.lost_part.r{round_num}" + (".tug" if tug else "")
        before, name = len(messages), cast[res_id]["name"]
        say = lambda key, **v: vctx.block_text_line(f"own_part.{key}", ctx_paths.get("prompts_dir"), **v)

        def ask(met: str, asked: str, schema: dict, stage: str) -> Any:
            messages.append({"role": "user", "content": "\n\n".join(x for x in (met, asked) if x)})
            keep_situation(res_id, vtw.Given([('round.caught', met)] if met else [], kind=vtw.SMALL), len(messages) - 1)
            got = caller(f"{label}.{stage}", messages, schema)["parsed"]
            got = vreach.withhold_topside(got, topside_cues) if vcast.knows_only_the_deep(res_id) else got
            messages.append({"role": "assistant", "content": json.dumps(got, ensure_ascii=False, indent=1)})
            return got

        ways = vown.chosen(ask(vown.noticed_text(say, arm, tug), say("inquire"), vown.INQUIRE_REPLY, "inquire"))
        if ways is None:
            del messages[before:]
            return None
        out: dict[str, Any] = {"inquired": ways, "met": {}, "answers": []}
        if not ways and not tug:
            return out
        if senses := [w for w in ways if w != vown.LOOK]:
            shown = {"catches": [own_part_catch(res_id, arm)], "views": {}}
            closer = say("closer", name=name, part=arm["part"], felt=arm["felt"], feels=arm.get("feels") or arm["felt"], did=arm.get("did") or "", boxes=" and ".join(f"`{x}`" for x in senses))
            got = caller(f"narrator.first_contact.r{round_num}.closer", [
                {"role": "system", "content": vctx.assemble_context("narrator.first_contact_system", **ctx_paths).verbatim.strip()},
                {"role": "user", "content": vctx.assemble_context("narrator.first_contact", **ctx_paths, narrator_data=shown).verbatim.strip() + "\n\n" + closer}],
                vown.texts(*senses))["parsed"]
            out["met"] = {w: resting.line(got[w].strip()) for w in senses if _usable_text(got, w)} or {senses[0]: arm["felt"]}
        looked = vown.LOOK in ways
        known = False
        if senses and not looked:   # its eyes would tell it anyway
            known = dice.know_by_touch(res_id, len(senses), applies=always_bears(characters[res_id], "knowing_by_touch"),
                                       conditions=_roll_conditions(resident_state[res_id]), what=arm["held"]).outcome == "known"
            out["known_by_touch"] = known
        asked, schema = vown.then_asked(say, looked=looked or known, tug=tug)
        found = vown.found_text(say, arm["held"], ways, out["met"], known)
        answer = ask(found, asked, schema, "then")
        if not _usable_text(answer, vown.DOES):
            del messages[before:]
            return None
        out["answers"].append(answer)
        if not (looked or known) and answer.get(vown.SEES) is True:   # it lifted the thing to its eyes after all, so it sees it
            asked, schema = vown.then_asked(say, looked=True, tug=tug)
            seen = ask(vown.found_text(say, arm["held"], [vown.LOOK], {}), asked, schema, "seen")
            if _usable_text(seen, vown.DOES):
                out["answers"].append(seen)
            else:
                del messages[-2:]
        if tug:
            out["hold"] = next((a[vown.HOLD] for a in reversed(out["answers"]) if a.get(vown.HOLD) in (vown.LET_GO, vown.STAY, vown.PULL)), vown.LET_GO)
        return out

    def held_back(res_id: str, mv: dict[str, Any], round_num: int) -> dict[str, Any]:
        """A creature sets off while one of its parts has hold of something that stays where it is. It always feels the pull."""
        arm = unnoticed.get(res_id)
        if not arm or not arm.get("fast") or not arm.get("did") or not mv.get("step_target") or mv["step_target"] == arm["place"]:
            return mv
        unnoticed.pop(res_id)
        # An answer that can't be read doesn't undo the pull: the part lets go, as it does whenever nothing says otherwise, and it is told.
        met = turns_to_it(res_id, arm, round_num, tug=True) or {"inquired": [], "met": {}, "answers": [], "hold": vown.LET_GO}
        said = vown.own_words(met["answers"], "after_action")
        for reply in (resident_episode_transcripts[res_id][-1]["response"], round_replies[res_id]):
            reply["own_boxes"] = [*(reply.get("own_boxes") or []), *copy.deepcopy(said)]
        resident_episode_transcripts[res_id][-1]["held_back"] = {"part": arm["part"], "held": arm["held"], **copy.deepcopy(met)}
        note = vctx.block_text_line(f"own_part.narrator_{met['hold']}", ctx_paths.get("prompts_dir"), name=cast[res_id]["name"], part=arm["part"], thing=arm["held"])
        out = {**mv, "notes": [*mv.get("notes", []), note], "held_back": met["hold"]}
        if met["hold"] == vown.STAY:
            resident_state[res_id]["journey"] = None
            out.update(kind="linger", step_target=None, destination=None, narrator_line=None)
        return out

    def lost_part_catch(res_id: str, card: dict, details: list[dict], senses: dict) -> dict | None:
        """What a part its creature has lost track of is touching: something here the creature itself failed to catch, or else
        the plain thing it was left at. The Narrator turns it into touch and taste, with the rest of this round's catches."""
        back, place = (card.get("body") or {}).get("forgotten"), resident_state[res_id]["place"]
        if (arm := unnoticed.get(res_id)) and not arm.get("felt"):   # told once what is in its grip; after that it goes by itself
            return own_part_catch(res_id, arm)
        if not back or not (characters[res_id].get("self") or {}).get("lost_part_asked"):
            return None
        if back.get("place") != place or not back.get("near"):   # the creature has moved on, and the part with it
            things = vmeet.in_reach(characters[res_id], place, places_toml)["within_reach"]
            taken = set((card["body"].get("near") or {}).values())
            if left := [x for x in things if x not in taken] or things:
                back["near"] = dice.rng.choice(left)
            else:
                back.pop("near", None)
        missed = [d["happening"] for d in details if d["outcome"] == "nothing" and not d["from_neighbour"]]
        name = dice.rng.choice(missed) if missed else back.get("near")
        text = (senses[name][0][place].get("what") or senses[name][0][place].get("edge")) if missed else back.get("near")
        return name and {"resident": res_id, "place": place, "happening": name, "strength": "full", "text": text, "astray": None, "lost_part": back["part"]}

    def lost_part_answers(res_id: str, card: dict, felt: str, round_num: int) -> None:
        """The lost part's own small call: it is told only what is near it, what it touches, and what its creature remembers of
        this place. What it does goes on its creature's card and nowhere else, so the Storyteller has only what the creature
        makes of it."""
        back = card["body"]["forgotten"]
        way = vvoice.part_way(dice, res_id, characters[res_id], cards_used[res_id], True)   # what it touches may not be a thing it could lift
        asked = vvoice.lost_part_prompt(characters[res_id], back["part"], back.get("near"), felt, remembered_at_place(res_id), way=way)
        back["felt"] = felt
        quick = caller(f"{res_id}.lost_part.r{round_num}", [{"role": "user", "content": asked}], vown.ARM_REPLY)["parsed"]
        back["asked"] = asked
        if _usable_text(quick, "what_i_do"):
            back["was_before"], back["was"] = back["was"], quick["what_i_do"].strip()

    def how_sure(res_id: str, card: dict, mechanic: str | None) -> None:
        """Only when a reading goes astray does a mood have a say in how sure of it a creature is."""
        st = resident_state[res_id]
        if mechanic and mechanic != "busy_so_it_is_missed" and (takes := vvoice.how_it_takes_things(dice.rules, st.get("mood_now"), st["conditions"])):
            card["takes_things"] = takes

    def thing_astray(res_id: str, notices: list[dict]) -> dict | None:
        """The first thing a creature caught only faintly this round, if it goes astray, with what was really there."""
        faint = next((n for n in notices if n["caught"] == "edge"), None)
        if faint is None:
            return None
        st = resident_state[res_id]
        earlier = _earlier_thing(st, faint["happening_id"])
        busy = len(notices) > 1 or any(c["name"] == "absorbed" for c in st["conditions"])
        out = vmis.choose_thing(dice, res_id, characters[res_id], earlier, busy)
        return out and {**out, "happening_id": faint["happening_id"], "what_was_there": faint["text"]}

    def venus_may_reach(res_id: str, card: dict) -> None:
        """Rolled at each turn of a creature Venus can reach, until it lands once that night. What it is shown is on this turn's card."""
        st, has = resident_state[res_id], characters[res_id].get("mysteries")
        if not has or st.get("vision"):
            return
        conds = _roll_conditions(st)
        if dice.venus_reaches(res_id, conditions=conds, applies=bearing_in_meeting(characters[res_id], "being_understood", None, conds)).outcome != "reached":
            return
        shown = vmys.vision(dice, res_id, has, tonight=[m for m in candidate_memories if m.get("kind") == "perceived"],
                            night_before=[m for m in stored_memories if m.get("kind") == "perceived" and m.get("episode") == episode_num - 1],
                            left_open=(vchron.load_ledger(story_dir).get("world_state") or {}).get("open_mysteries") or [],
                            used=cards_used.setdefault(res_id, {}))
        card["vision"] = st["vision"] = {**shown, "ask": has["showed"].strip()}
        if verbose:
            print(f"  [Venus] reaches {st['name']} with a vision ({shown['from']})")

    def let_through(res_id: str, value: Any, vision: bool = False) -> Any:
        """A creature that knows only the deep hears nothing plainly from above it, except in what it says of a vision."""
        if not vcast.knows_only_the_deep(res_id):
            return value
        kept = vreach.withhold_topside(value, topside_cues)
        if isinstance(value, dict) and kept is not value:
            if vvoice.VISION in value:
                kept[vvoice.VISION] = value[vvoice.VISION]
            if vision and value.get("page") and "what_i_do" in value:
                kept["what_i_do"] = value["what_i_do"]
            for was, now in zip(value.get("own_boxes") or [], kept.get("own_boxes") or []):
                if was["key"] == vvoice.VISION:
                    now["text"] = was["text"]
        return kept

    def what_it_knows(res_id: str, stage: str) -> str | None:
        """The piece of its vision a creature has just chosen to share, in its own words. Both stay in its conversation."""
        messages, tell = resident_state[res_id]["messages"], characters[res_id]["mysteries"]["tell"].strip()
        messages.append({"role": "user", "content": vvoice.in_this_way(tell)})
        keep_situation(res_id, vtw.Given([], kind=vtw.SMALL), len(messages) - 1)
        got = caller(f"{res_id}.{stage}", messages, {"type": "object", "properties": {"what_i_know": {"type": "string"}}, "required": ["what_i_know"]})["parsed"]
        if not _usable_text(got, "what_i_know"):
            messages.pop()
            return None
        messages.append({"role": "assistant", "content": json.dumps(got, ensure_ascii=False, indent=1)})
        return got["what_i_know"].strip()

    def body_answers(res_id: str, instant: str, stage: str) -> str | None:
        """A body answers one bare instant, before it is told what it met. Both stay in its conversation."""
        messages, key = resident_state[res_id]["messages"], "body_first.ask_gathers" if vctx._gathers(characters[res_id]) else "body_first.ask"
        messages.append({"role": "user", "content": vctx.block_text_line(key, instant=instant.strip())})
        keep_situation(res_id, vtw.Given([('body_first.ask', instant.strip())], kind=vtw.LEADS), len(messages) - 1)
        quick = caller(f"{res_id}.{stage}", messages,
                       {"type": "object", "properties": {"my_body_did": {"type": "string"}}, "required": ["my_body_did"]})["parsed"]
        if not _usable_text(quick, "my_body_did"):
            messages.pop()
            return None
        quick = vreach.withhold_topside(quick, topside_cues) if vcast.knows_only_the_deep(res_id) else quick
        messages.append({"role": "assistant", "content": json.dumps(quick, ensure_ascii=False)})
        return quick["my_body_did"].strip()

    def how_it_is(res_id: str) -> str:
        """For the Narrator: the last a creature said of how it feels, or the mood its evening began in."""
        st = resident_state[res_id]
        return f"feels: {st['feels_now'].rstrip('.')}" if st.get("feels_now") else f"began the evening {st['mood']}"

    def keep_feeling(res_id: str, sent: Any, reply: dict) -> None:
        """How it feels now and how its body shows it, for its next turn. After a page, only when it gave both. A body in parts is not
        asked the first in a meeting, so there its last pulse stays, beside where its body is by now."""
        st = resident_state[res_id]
        felt, shown = ((sent.get(k) if isinstance(sent, dict) and isinstance(sent.get(k), str) else "").strip() for k in ("how_it_feels_in_me", "how_my_body_shows_it"))
        if not reply.get("page") or felt and shown:
            st["feels_now"] = vvoice.feeling_now(sent, reply.get("own_boxes")) or st.get("feels_now")
            st["last_pulse"] = felt
        elif shown and vctx._gathers(characters[res_id]) and "how_it_feels_in_me" not in sent:
            st["feels_now"] = " ".join(x for x in (st.get("last_pulse"), shown) if x)

    def keep_situation(res_id: str, given: vtw.Given, at: int) -> None:
        """What a turn or a small call was given, kept beside the conversation at the same position, for the night as prose
        from named pieces. Whatever was kept there for a call that came to nothing goes."""
        if writing_loop:
            kept = resident_state[res_id].setdefault("situations", [])
            kept[at:] = [None] * (at - len(kept)) + [given]

    def arrived_at(res_id: str, here: dict) -> dict:
        """A place a creature has just come into, for its director: whether its own map already had it, how it is, and apart from that
        what the creature remembers of it. How it is: the place's description, or what it has become for this creature, never both.
        One it has no name for is not named.
        `read_of`: whether readers have been there with this creature in an earlier episode."""
        character, place = characters[res_id], tu.on_map(resident_state[res_id]["place"])
        entry = resident_map.entry_at(character, place) if place else None
        version = resident_map.version_at(character, place) if place and not here.get("place_version") else None
        named = place if place and any(name.casefold() == place.casefold() for name in resident_map.names(character)) else None
        # A place that has become something else for it: only what it noted since is still how things are, and the old description is not.
        changed = bool(place) and perspective_mode == "multinatural" and resident_map.version_at(character, place) is not None
        since, before = vmeet.remembered(entry) if changed and entry else ([], [])
        noted = (since if changed else [line for part in vplaces.resident_view(character, place) for line in part]) if entry else []
        return {"place": named or vtw.LABELS["arriving"]["unnamed"], "first": bool(here.get("wander_arrival")) or not (named or entry),
                "now": vmeet.own_words(version) if version else [], "memory": noted, "before": before,
                "like": [] if changed else place_lines.get(place) or [],
                "episode": episode_num, "read_of": bool(place) and any(m.get("perspective") == res_id and place in (m.get("places") or []) and m.get("episode", episode_num) < episode_num for m in stored_memories)}

    def in_its_own_way(res_id: str, stage: str, turn: dict[str, Any], own: list[dict], schema: dict, *, sudden: bool = False,
                       how_it_unfolds: list[str] = (), amiss: str | None = None) -> dict:
        """A creature's reply to a round or a meeting, its prompt already last in its conversation: the one form filled in at once, or, where
        its sheet says so, small steps of prose that come to the same reply. `turn` is what that prompt was assembled from."""
        st, card = resident_state[res_id], turn["card"]
        if not writing_loop:
            return caller(f"{res_id}.{stage}", st["messages"], schema)
        arrival = (characters[res_id].get("questions") or {}).get("arrival") or []
        question = arriving = None
        if stage.startswith("round"):
            if card.get("just_arrived"):
                # One who stayed where the evening found it has not arrived anywhere. On a first evening nobody has said where that
                # was, but a creature with a single place on its map was there.
                found_at = st.get("opening_origin") or (known[0] if len(known := resident_map.names(characters[res_id])) == 1 else None)
                st["page_arrival_pending"] = None if stage == "round1" and st["place"] == found_at else arrived_at(res_id, turn["round_data"])
        if stage.startswith("round") and not sudden:
            if st.get("page_arrival_pending"):
                question = next((q.get("in_page") for q in arrival if q.get("in_page")), None)
                arriving, st["page_arrival_pending"] = st["page_arrival_pending"], None
            elif choices := (characters[res_id].get("turn_writing") or {}).get("own_questions"):
                # A turn with none is one of the choices, so that a creature with a single question is not asked it every time.
                question = vvoice._rest(dice, "own question", res_id, [*choices, ""], cards_used.setdefault(res_id, {})) or None
                card["own_question"] = question
        writer = vtw.begin({**st, "messages": st["messages"][:-1]}, characters[res_id], turn, own, schema,
                           lambda value: let_through(res_id, value), sudden=sudden, question=question, before=st.get("director_before"),
                           arriving=arriving, how_it_unfolds=how_it_unfolds, amiss=amiss)
        res = writer.write(caller, f"{res_id}.{stage}")
        res["parsed"]["page"] = True
        st["page_input"] = writer.unadvised(lambda: writer.writer()[-1]["content"])
        given = vtw.situation_of(writer.given)
        keep_situation(res_id, given, len(st["messages"]) - 1)
        st["messages"][-1]["content"] = vtw.told(given.pieces, words=writer.words)
        if writer.notes:
            card["director_notes"] = writer.notes
            st["director_before"] = writer.notes["how_they_feel"]
        keep_steps(res_id, stage, writer)
        return res

    def keep_steps(res_id: str, stage: str, writer: vtw.Turn) -> None:
        """Every call of one piece of writing, for the night's report and, in full, in its folder."""
        turns_in_steps.append({"resident": res_id, "turn": stage, "trouble": {k: n for k, n in writer.trouble.items() if n},
                               "calls": [{"label": c["label"], "seconds": c["seconds"]} for c in writer.calls]})
        if out_dir:
            (out_dir / "steps").mkdir(exist_ok=True)
            for c in writer.calls:
                reply = c["reply"] if isinstance(c["reply"], str) else json.dumps(c["reply"], ensure_ascii=False, indent=1)
                number = len(list((out_dir / "steps").glob("*.txt"))) + 1
                (out_dir / "steps" / f"{number:03d}-{c['label']}.txt").write_text(
                    vc.model_input_text([*c["messages"], {"role": "reply", "content": reply}]), encoding="utf-8")

    def own_words_message(res_id: str, sent: Any, settled: Any, vision: bool = False) -> dict[str, str]:
        """A resident's own reply as it stays in its conversation: the boxes it was asked for, in the words it sent."""
        own = let_through(res_id, sent, vision=vision)
        if writing_loop and isinstance(own, dict) and "what_i_do" in own:
            # Arms are asked before their page and are part of it. The parts of a body in parts only look back on theirs.
            arms = "awake_parts" in own and not vctx._gathers(characters[res_id])
            own = {**({"awake_parts": own["awake_parts"]} if arms else {}), "what_i_do": own["what_i_do"]}
        return {"role": "assistant", "content": json.dumps(own if isinstance(own, dict) and own else settled, ensure_ascii=False, indent=1)}

    def recall_for(res_id: str, place: str | None, others: list[str], texts: list[str],
                   happening_tags=()) -> vm.RetrievalResult:
        recall_settings = characters[res_id].get("recall") or {}
        q_text, q_tags = vm.turn_query(place=tu.on_map(place), others_here=others,
                                      texts=[*texts, *(recall_settings.get("prefer") or [])])
        limits = vm.recall_limits(stored_memories, res_id, ecfg)
        slots = recall_settings.get("slots")
        if slots is not None:
            limits["max_items"] = min(limits["max_items"], slots)
        result = vm.recall(
            stored_memories, resident_id=res_id, mode=mcfg["mode"], recent_count=mcfg["recent_count"],
            query_text=q_text, query_tags=[*q_tags, *happening_tags], embedder=embedder,
            min_score=ecfg["min_score"] if embedder else 0.25,
            **limits,
        )
        # Recent and combined recall may return more than max_items; the sheet caps
        # the final set in every recall mode, before it reaches a resident.
        if slots is not None:
            result = replace(result, memories=result.memories[:slots])
        for memory in result.memories:
            record = memory.record
            if res_id not in (record.get("visible_to") or []):
                raise RuntimeError(f"Memory recall returned a record not visible to {res_id}")
        if vcast.knows_only_the_deep(res_id) and topside_cues:
            result = replace(result, memories=[replace(memory, record={
                **memory.record, "text": vreach.withhold_topside(memory.record["text"], topside_cues),
            }) for memory in result.memories])
        for memory in result.memories:
            record = memory.record
            recalled_by_resident.setdefault(res_id, {})[record["id"]] = {
                key: record[key] for key in ("id", "episode", "kind", "text", "visible_to")
            }
        return result

    def others_for(res_id: str) -> list[dict]:
        """Where everyone else awake tonight is, and where this resident last saw them (brief 32). Before
        someone has chosen where to go, they are still where last night left them."""
        st = resident_state[res_id]
        seen = {d["leaver"]: d["place"] for d in st.get("departures_seen") or [] if d.get("shown")}
        seen.update(st.get("last_seen") or {})
        rows = [{"resident": o, "name": other["name"], "place": other.get("place") or origin_for(o),
                 "last_seen": tu.on_map(seen.get(o))} for o, other in resident_state.items() if o != res_id]
        return [row for row in rows if tu.on_map(row["place"]) and row["place"] != "away"]

    def keep_wandered_place(res_id: str, words: str) -> None:
        """Decision 5: a place found by wandering joins this resident's own map, under its own words."""
        st = resident_state[res_id]
        entry = resident_map.wandered_entry(res_id, episode=episode_num, where_i_go=words, canonical=st["place"])
        if resident_map.add_wandered(characters[res_id], res_id, entry):
            st.setdefault("wandered_places", []).append(
                {"place": entry["place"], "canonical_place": entry["canonical_place"], "id": entry["id"]})

    def own_words(mv: dict[str, Any], *, arrived: bool) -> str | None:
        """What a resident calls a place its map does not hold: its words for where it is heading, or, for the
        place it is already in, for the journey that brought it there. The Narrator reads these, not the real name."""
        journey = mv.get("journey_before") or {}
        return (mv["tried"] if mv.get("navigation") and not arrived
                else journey.get("words") or journey.get("destination_label"))

    # Multinatural mode: what a place becomes for a resident the first time they are in it (venus_meeting).
    named_places = vrel.load(story_dir) if perspective_mode == "multinatural" and episode_num >= vmeet.config.place_meeting_settings()["from_episode"] else None
    meetings_missed: list[dict[str, Any]] = []

    def meet_place(res_id: str, round_num: int, event: dict | None = None) -> dict[str, Any] | None:
        """The version written now, or None when the resident has one already, nothing can be written, or the call failed:
        then the night goes on with the place as it is. An arrival first rolls for it; when that
        roll left the place as it is, `event`, something happening there, rolls again. A lost connection is not a failed call: it cuts the night off. Tried once a night for each resident and place."""
        st, place = resident_state[res_id], tu.on_map(resident_state[res_id]["place"])
        still = st.setdefault("places_still_as_they_are", set())
        if named_places is None or not place or (place not in still if event else place in st.setdefault("places_met", set())):
            return None
        st["places_met"].add(place)
        missed = {"resident": res_id, "place": place, "round": round_num}
        why = vmeet.wants_meeting(characters[res_id], place, named_places)
        if why == "changed":  # an update must start from what is already there, and has no wording yet
            meetings_missed.append({**missed, "reason": "changed, waiting on wording"})
            return None
        if why is None:
            if not resident_map.version_at(characters[res_id], place):
                meetings_missed.append({**missed, "reason": "not on their map" if resident_map.entry_at(characters[res_id], place) is None
                                        else "its relationships have not been named yet"})
            return None
        needs = vmeet.config.place_meeting_settings()["event_needs" if event else "arrival_needs"]
        if not dice.place_becomes(res_id, place, episode_num, needs, event=event["name"] if event else ""):
            still.add(place)
            return None
        still.discard(place)
        try:
            version = vmeet.meet(
                caller=caller, label=f"narrator.meet.{res_id}.r{round_num}", system=vrel.system_prompt(wb), resident=res_id,
                name=vctx.display_name(st["name"]), character=characters[res_id], place=place, relationships=named_places,
                links=vlinks.load(story_dir), memories=[*stored_memories, *candidate_memories],
                entries=(vchron.load_ledger(story_dir).get("world_state") or {}).get("world_entries") or [], details=place_details,
                places_toml=places_toml, block_text=vctx.load_block_text(),
                residents={r: entry["name"] for r, entry in cast.items() if r in characters},
                company=[o for o in active_ids if o != res_id and _together(resident_state[o], st)],
                mood=", ".join([(st.get("feels_now") or st["mood"]).rstrip("."), *(c["name"] for c in st["conditions"])]) + ".",
                episode=episode_num, round_num=round_num, out_dir=out_dir)
        except vrel.CallFailed as exc:
            meetings_missed.append({**missed, "reason": str(exc)})
            return None
        if event:
            version["event"] = event["name"]
        if vcast.knows_only_the_deep(res_id):
            version = resident_map.entry_at(characters[res_id], place)[resident_map.VERSION_KEY] = vreach.withhold_topside(version, topside_cues)
        st.setdefault("place_versions", []).append({"place": place, "why": why, "version": version})
        told_again(res_id)
        if verbose:
            print(f"  [Meeting] {st['name']:14} @ {place} ({why})")
        return version

    # The same for a happening, the first time a resident catches it in full, and for a thing, the first time they are where it is.
    found_met = vmeet.load_met(story_dir)["residents"] if perspective_mode == "multinatural" else {}
    things = vmeet.load_things(wb) if perspective_mode == "multinatural" else []
    ctx_paths["found_versions"] = found_met
    TOLD_AT_FIRST = ("places_for_resident", "places_for_anglerfish", "character_world_knowledge")   # what a change makes out of date

    def told_again(res_id: str) -> None:
        """Bring the instructions a resident was given at the evening's opening up to date with what has just changed for them, so that
        what a place or thing was is never still told as what it is. Everything else in them stays as it was sent."""
        st = resident_state[res_id]
        first, fresh = st["messages"][0], vctx.assemble_context("resident.system", **ctx_paths, resident_id=res_id, mood=st["mood"], conditions=st["conditions"], divination=div)
        text = first["content"]
        for block in fresh.blocks:
            was = st["told_at_first"].get(block.block_id)
            if was is None or was == block.text:
                continue
            if text.count(was) != 1:
                raise RuntimeError(f"{res_id}: the {block.block_id} block of tonight's instructions could not be found again")
            text, st["told_at_first"][block.block_id] = text.replace(was, block.text), block.text
            st["standing"] = [block if b.block_id == block.block_id else b for b in st["standing"]]   # turn writing builds each page from these
        st["messages"][0] = {**first, "content": text}


    def meet_found(res_id: str, kind: str, found: dict, round_num: int) -> dict[str, Any] | None:
        """What this happening or thing is for a resident who has just met it, before their turn. None when they have met it already, its roll was too low, or it
        failed: then it is told as it is, and not tried again tonight. Like a place, nothing starts until the world's relationships have been named."""
        st, ident = resident_state[res_id], found["id"]
        if not (named_places or {}).get("records") or ident in found_met.get(res_id, {}) or ident in st.setdefault("found_tried", set()):
            return None
        st["found_tried"].add(ident)
        if not dice.meeting_becomes(res_id, kind, found["name"], ident, episode_num,
                                    vmeet.config.place_meeting_settings()["event_needs" if kind == "happening" else "arrival_needs"]):
            return None
        try:
            version = vmeet.meet_found(
                kind, found, caller=caller, label=f"narrator.meet_{kind}.{res_id}.r{round_num}.{vctx.slug(found['name'])}", system=vrel.system_prompt(wb),
                resident=res_id, name=vctx.display_name(st["name"]), character=characters[res_id], relationships=named_places,
                links=vlinks.load(story_dir), memories=[*stored_memories, *candidate_memories],
                entries=(vchron.load_ledger(story_dir).get("world_state") or {}).get("world_entries") or [], details=place_details,
                places_toml=places_toml, block_text=vctx.load_block_text(),
                residents={r: entry["name"] for r, entry in cast.items() if r in characters},
                company=[o for o in active_ids if o != res_id and _together(resident_state[o], st)],
                mood=", ".join([(st.get("feels_now") or st["mood"]).rstrip("."), *(c["name"] for c in st["conditions"])]) + ".",
                episode=episode_num, round_num=round_num, out_dir=out_dir)
        except vrel.CallFailed as exc:
            meetings_missed.append({"resident": res_id, kind: found["name"], "round": round_num, "reason": str(exc)})
            return None
        if vcast.knows_only_the_deep(res_id):
            version = vreach.withhold_topside(version, topside_cues)
        found_met.setdefault(res_id, {})[ident] = version
        if version.get("met"):
            told_again(res_id)
        st.setdefault("met_versions", []).append({"id": ident, "kind": kind, "name": found["name"], "version": version})
        if verbose:
            print(f"  [Meeting] {st['name']:14} ~ {found['name']}")
        return version

    def meet_happenings(res_id: str, notices: list[dict], happenings: list[dict], round_num: int) -> list[dict[str, Any]]:
        by_id = {h["id"]: h for h in happenings}
        made = [meet_found(res_id, "happening", by_id[n["happening_id"]], round_num) for n in notices if n["caught"] == "full" and n["happening_id"] in by_id]
        return [version for version in made if version]

    def found_for(residents: Iterable[str], happenings: list[dict]) -> dict[str, list[dict[str, str]]]:
        """For the Narrator: what the happenings still going on, and the things where each resident is, are for them."""
        return {r: [{"name": held["name"], "text": found_met[r][held["id"]]["what_it_has_become"]}
                    for held in [*happenings, *(thing for thing in things if thing["where"] == resident_state[r]["place"])]
                    if held["id"] in found_met.get(r, {})] for r in residents}

    from_elsewhere: list[dict[str, Any]] = []

    def something_from_elsewhere(res_id: str, round_num: int, *, alone: bool) -> dict | None:
        """Brief 39: what a resident who is alone catches from beyond its place this round, as its turn shows it.
        Not on a journey, not off the map, and not while startled."""
        st = resident_state[res_id]
        st["from_elsewhere"] = None
        if not alone or st.get("journey") or st.get("holding_reaction") or not tu.on_map(st["place"]):
            return None
        used = st.setdefault("elsewhere_used", set())
        record = elsewhere.roll(res_id, st["place"], characters=characters, signs=shared.get(elsewhere.SIGNS_KEY) or {},
                                places=places_toml, others=others_for(res_id),
                                used=used, seed=dice.seed, episode=episode_num, round_num=round_num)
        if record is None:
            return None
        from_elsewhere.append({"resident": res_id, **record})
        if not record["came"]:
            return None
        elsewhere.mark_used(used, record)
        st["from_elsewhere"] = record
        text = record["text"]
        if record["kind"] == elsewhere.WISH:
            text = resident_state[record["who"]]["name"]
            text = "the " + text[4:] if text.startswith("The ") else text  # it stands mid-sentence
        return {"kind": record["kind"], "text": vreach.withhold_topside(text, topside_cues) if vcast.knows_only_the_deep(res_id) else text}

    taken_up: list[dict[str, Any]] = []

    def take_it_up(res_id: str, *, stage: str, round_num: int, sent: Any, words: Any = None, earlier: list = (),
                   landed: str | None = None) -> dict[str, Any]:
        """Whatever a resident sent that could not be used in the ordinary way is what it does: the Narrator
        tells what comes of it, and the resident is wherever that leaves it from here on. The place is one step
        away at most, where it is, or somewhere else (off the map). `words` are its own for a place it set out to."""
        st = resident_state[res_id]
        character, here = characters[res_id], st["place"] if stage != "opening" else st["opening_origin"]
        there = tu.on_map(here)
        near = navigation.reachable_places(character, places_toml, there, descriptions=place_descriptions,
                                           mode="round" if there and stage != "opening" else "opening")
        if there and stage != "opening":
            near = [c for c in near if c["place"] == there or journeys.plan_toward(
                c["place"], character=character, places=places_toml, current_place=there)["kind"] == "step"]
        if landed:  # a step that did not land: nowhere further than the step itself
            near = [c for c in near if c["place"] in (there, landed)]
        t = tu.take_up(
            caller, label=f"narrator.taken_up.{stage}.{res_id}", words=vctx.load_block_text()["taken_up"], resident_id=res_id,
            resident_name=st["name"], character=character, places=places_toml, current_place=here, somewhere=st.get("somewhere"),
            what_they_sent={k: v for k, v in sent.items() if k != "page"} if isinstance(sent, dict) else sent, earlier_readings=list(earlier), candidates=near, others=others_for(res_id), round_num=round_num)
        if vcast.knows_only_the_deep(res_id):
            t.update(vreach.withhold_topside({k: t[k] for k in ("what_comes_of_it", "somewhere")}, topside_cues))
        taken_up.append(t)
        if t["place"] not in (here, landed):
            st["journey"] = None
        st["place"], st["somewhere"] = t["place"], t["somewhere"]
        if isinstance(sent, dict) and sent.get("page") and t.get("open_mystery"):
            if _copies_private(t["open_mystery"], {res_id: {}}, {}, {res_id: sent}):
                t["open_mystery"] = None
        if (isinstance(words, str) and words.strip() and t["place"] != here
                and navigation.is_new_to(character, places_toml, t["place"], here, st["opening_origin"])):
            keep_wandered_place(res_id, words)
            st["wander_arrival_round"] = round_num + 1
        if verbose:
            print(f"  [Taken up] {st['name']} ({stage}) -> {t['place']}" + (", left a mystery open" if t["open_mystery"] else "")
                  + (f" (unusable: {t['unusable']})" if t.get("unusable") else ""))
        return t

    def taken_up_note(res_id: str, t: dict) -> list[str]:
        """For Judge and Resolve: what already came of it."""
        return [] if not t["what_comes_of_it"] else [vctx.block_text_line(
            "taken_up.narrator_note", name=resident_state[res_id]["name"], what_comes_of_it=t["what_comes_of_it"])]

    def narrator_place(res_id: str) -> str:
        """Where a resident is, as Judge and Resolve read it: off the map, with the phrase that keeps it one spot."""
        st = resident_state[res_id]
        return f"{tu.SOMEWHERE_ELSE} ({st['somewhere']})" if st["place"] == tu.SOMEWHERE_ELSE else st["place"]

    def journey_line(key: str, **values: Any) -> str:
        return vctx.block_text_line(f"journey.{key}", **values)

    def drifted(res_id: str, here: str, round_num: int) -> str | None:
        """Where the water takes a creature that chose to go nowhere (`[drift] one_in` on its sheet), or None."""
        one_in = (characters[res_id].get("drift") or {}).get("one_in")
        if not one_in or not tu.on_map(here):
            return None
        beside = navigation.neighbours_of(places_toml, here)
        within_reach = [c["place"] for c in navigation.reachable_places(characters[res_id], places_toml, here, mode="round")
                        if c["place"] in beside]
        return dice.drift(res_id, here, within_reach, episode_num, round_num, one_in)

    def plan_round_movement(res_id: str, reply: dict, round_num: int) -> dict[str, Any]:
        """Brief 24 §3: where this resident's step goes this round. Updates its journey record
        (started, lingered, turned aside) and returns the movement, with the narrator line."""
        st = resident_state[res_id]
        character = characters[res_id]
        here = st["place"]
        journey = st.get("journey")  # never held somewhere else
        lines: list[str] = []
        move_to = reply.get("move_to")
        came = st.get("from_elsewhere")
        if came and reply.get("do_i_follow") == "follow" and not _usable_text(reply, "move_to"):
            # It sets out without saying where: what it follows stands in, and the Narrator reads that as usual.
            move_to = came["text"] or resident_state[came["who"]]["name"]
        record: dict[str, Any] = {"tried": move_to,
                                  "journey_before": copy.deepcopy(journey) if journey else None}

        def plan_words(words: Any) -> dict:
            if not isinstance(words, str) or not words.strip():
                return {"kind": "stay"}
            nav = _navigate_move(resident_id=res_id, resident_name=st["name"], character=character, places=places_toml,
                                 descriptions=place_descriptions, current_place=here, move_to=words,
                                 what_i_do=None if reply.get("page") else reply.get("what_i_do"), round_num=round_num, others=others_for(res_id),
                                 hint=elsewhere.for_navigation(st.get("from_elsewhere"), here),
                                 caller=caller, dice=dice)
            if nav.get("impasse"):
                return {"kind": "impasse", "destination": None, "reason": nav["impasse"], "navigation": nav}
            if here == tu.SOMEWHERE_ELSE:
                # Back onto the lakeside: one step straight to where the dice landed, never a journey.
                return {"kind": "step", "destination": nav["resolved_place"], "step_target": nav["resolved_place"],
                        "navigation": nav}
            return {**journeys.plan_toward(nav["resolved_place"], character=character, places=places_toml,
                                           current_place=here), "navigation": nav}

        if journey:
            choice = reply.get(journeys.CHOICE_KEY)
            if choice not in journeys.CHOICES:
                record["journey_choice_given"] = choice
                choice = "continue"
            record["journey_choice"] = choice
            words = reply.get("move_to")
            if choice == "continue":
                plan = journeys.continue_plan(journey, character=character, places=places_toml, current_place=here)
                if plan["kind"] == "journey_step":
                    key = "narrator_arriving" if plan["step_target"] == journey["destination"] else "narrator_passing_through"
                    lines.append(journey_line(key, place=here, destination=journey["destination"], step_target=plan["step_target"]))
            elif choice == "linger" or not (isinstance(words, str) and words.strip()):
                st["journey"] = None
                plan = {"kind": "linger"}
                lines.append(journey_line("narrator_lingering", destination=journey["destination"], place=here))
            else:
                st["journey"] = None
                plan = plan_words(words)
                lines.append(journey_line("narrator_turning_aside", destination=journey["destination"], place=here,
                                          new_aim=plan.get("destination") or words.strip()))
        else:
            plan = plan_words(move_to)
            if plan["kind"] == "stay" and (carried_to := drifted(res_id, here, round_num)):
                return {**record, "kind": "step", "destination": carried_to, "step_target": carried_to, "carried": True,
                        "narrator_line": journey_line("narrator_carried", name=st["name"], origin=here, step_target=carried_to)}
        if plan["kind"] == "impasse":
            nav = plan.get("navigation") or {}
            wander = nav.get("wander") or {}
            tries = [wander.get("reply"), (wander.get("retried") or {}).get("first_reply"), (wander.get("retried") or {}).get("second_reply")]
            st["journey"] = None
            t = take_it_up(res_id, stage=f"round{round_num}", round_num=round_num, sent=reply, words=move_to,
                           earlier=[x for x in tries if x] if nav.get("impasse")
                           else [{"pull": nav.get("pull"), "place": plan.get("destination")}])
            return {**record, "kind": "taken_up", "reason": plan.get("reason"), "navigation": nav or None, "place": t["place"],
                    "narrator_line": None, "notes": taken_up_note(res_id, t)}
        if plan["kind"] == "journey":
            st["journey"] = journeys.new_journey(plan, character=character, places=places_toml,
                                                 current_place=here, round_num=round_num, words=move_to)
        if plan["kind"] in ("step", "journey"):
            lines.append(journey_line("narrator_setting_out", origin=here, destination=plan["destination"],
                                      step_target=plan["step_target"]))
        return {**record, **plan, "narrator_line": " ".join(lines) or None}

    # ---- Phase 0: Core opening order, supporting cast whereabouts, moods ----
    if replaying_openings:
        opening_order = list(opening_replay["opening_order"])
        if not opening_order or len(set(opening_order)) != len(opening_order) or set(opening_order) - set(core_ids):
            raise ValueError("Saved opening order must list distinct housemates")
    else:
        opening_order = dice.evening_order(core_ids) if len(core_ids) > 1 else list(core_ids)
    # Roll moods for core first; supporting cast rolls moods if they arrive
    resident_state: dict[str, dict[str, Any]] = {}
    for res_id in opening_order:
        if replaying_openings:
            saved = opening_replay["residents"][res_id]
            mood = saved["starting_mood"]
            conds = (copy.deepcopy(saved["starting_conditions"]) if "starting_conditions" in saved
                     else _starting_conditions(res_id))
        else:
            mood = dice.mood(res_id, characters[res_id]["moods"], shared["tired_moods"] if tired else None)["mood"]
            conds = _starting_conditions(res_id)
        resident_state[res_id] = {
            "id": res_id,
            "name": cast[res_id]["name"],
            "mood": mood,
            "conditions": conds,
            "place": None,
            "visible_activity": "",
            "last_outcome": "",
            "holding_reaction": None,
            "messages": [],
            "opening": None,
            "journal": None,
        }

    prior_residents = vchron.load_ledger(story_dir).get("residents") or {}

    def after_somewhere(res_id: str) -> str | None:
        return (prior_residents.get(res_id) or {}).get(tu.AFTER_KEY)

    def origin_for(res_id: str, forced_place: str | None = None) -> str | None:
        prior_physical = (prior_residents.get(res_id) or {}).get("last_physical_place")
        return forced_place or (prior_physical if prior_physical in all_places else None)

    # For dry-run, also roll supporting cast now so we can inspect the full Narrator system prompt
    if dry_run and not replaying_openings:
        sup_places, away_ids = roll_supporting_cast(dice, characters, div, {}, supporting_ids, places=places_toml)
        for res_id, place in sup_places.items():
            rolled_mood = dice.mood(res_id, characters[res_id]["moods"], shared["tired_moods"] if tired else None)
            conds = _starting_conditions(res_id)
            resident_state[res_id] = {
                "id": res_id, "name": cast[res_id]["name"], "mood": rolled_mood["mood"],
                "conditions": conds, "place": place, "visible_activity": "", "last_outcome": "",
                "holding_reaction": None, "messages": [], "opening": None, "journal": None,
            }
        active_ids = opening_order + list(sup_places)
        narr_sys = vctx.assemble_context("narrator.system", **ctx_paths, active_residents=active_ids, divination=div,
                                         resident_places={rid: resident_state[rid]["place"] for rid in active_ids})
        sample_catches = []
        if active_ids:
            for h in div.get("happenings") or []:
                rid = active_ids[0]
                place = resident_state[rid]["place"]
                sense = _sensed_places(h, places_toml, vantage=vantage).get(place)
                if sense:
                    edge_only = h.get("edge_only") or place in vreach.edge_only_places(
                        h.get("how_it_can_be_sensed") or [], places_toml, h.get("where"))
                    sample_catches.append({"resident": rid, "place": place, "happening": h["name"],
                                           "strength": "edge" if edge_only else "full",
                                           "text": sense["edge"] if h.get("edge_only") else sense["what"]})
                    break
        if active_ids and not sample_catches:
            sample_catches.append({"resident": active_ids[0], "place": "Example place", "happening": "Example happening",
                                   "strength": "edge", "text": "A faint sound."})
        first_contact = vctx.assemble_context("narrator.first_contact", **ctx_paths, narrator_data={"catches": sample_catches})
        if out_dir:
            vn._prepare_dir(out_dir)
            (out_dir / "narrator-system.md").write_text(narr_sys.render_annotated(base_dir=out_dir), encoding="utf-8")
            (out_dir / "narrator-system-verbatim.txt").write_text(narr_sys.verbatim, encoding="utf-8")
            (out_dir / "narrator-first-contact-r1-input.txt").write_text(vc.model_input_text([{"role": "system", "content": vctx.assemble_context("narrator.first_contact_system", **ctx_paths).verbatim.strip()}, {"role": "user", "content": first_contact.verbatim.strip()}]), encoding="utf-8")
            for rid in active_ids:
                st = resident_state[rid]
                opening = vctx.assemble_context("resident.opening", **ctx_paths, resident_id=rid, mood=st["mood"],
                                                conditions=st["conditions"], divination=div, opening_dice=dice,
                                                episode_num=episode_num, opening_origin=origin_for(rid, sup_places.get(rid)),
                                                after_somewhere=after_somewhere(rid))
                (out_dir / f"{rid}-opening-input.txt").write_text(opening.verbatim, encoding="utf-8")
            dice.save(out_dir / "dice-rolls.json", sky=sky)
        if verbose:
            print(f"Dry-run ready ({source_label}); seed={dice.seed}")
            print(f"  Active cast: {', '.join(active_ids)}" + (f" | Away: {', '.join(away_ids)}" if away_ids else ""))
            print(f"  Narrator system prompt: {len(narr_sys.verbatim):,} chars (~{round(len(narr_sys.verbatim)/4):,} tok)")
            if out_dir:
                print(f"  Output: {out_dir}")
        check = continuity_checks.run_check("narrator", worldbuilding=wb, story_dir=story_dir, episode=episode_num, mode=perspective_mode, out_dir=out_dir, caller=None, rounds=[], residents=active_ids, dry_run=True, diagnostics_root=diagnostics_root)
        return {"dry_run": True, **sky, "episode_sky_normalizations": sky_normalizations, "active": active_ids, "away": away_ids, "narrator_system_chars": len(narr_sys.verbatim), "continuity_checks": {"diviner": diviner_check, "narrator": check}}

    assert dry_run or caller is not None, "caller is required when dry_run=False"
    if out_dir:
        if replaying_openings:
            out_dir.mkdir(parents=True, exist_ok=True)
        else:
            vn._prepare_dir(out_dir)

    if verbose:
        print(f"=== Episode {episode_num} ({source_label}) · seed={dice.seed} · RAG={embed_status} ===")

    # ---- Phase 1: Opening Turns (core housemates in rolled order, then supporting cast) ----
    def run_opening(
        res_id: str,
        forced_place: str | None = None,
        leavers: list[tuple[str, ...]] = (),
        allow_away: bool = False,
        departures_unnoticed: bool = False,
        drawn_toward: str | None = None,
    ) -> str | None:
        st = resident_state[res_id]
        origin = origin_for(res_id, forced_place)
        st["opening_origin"] = origin
        st["starting_conditions"] = copy.deepcopy(st["conditions"])
        eligible = _eligible_places_for(res_id, characters, cast, all_places, forced_place=forced_place)
        common = dict(**ctx_paths, resident_id=res_id, mood=st["mood"], conditions=st["conditions"], divination=div)
        sys_p = vctx.assemble_context("resident.system", **common)
        mem_open = recall_for(res_id, None, [], vm.opening_query_texts(
            mood=st["mood"], venus_message=div.get("venus_message"), sky_and_weather=div.get("sky_and_weather"),
            phase_text=vctx.episode_phase_text(div, res_id)))
        open_p = vctx.assemble_context(
            "resident.opening", **common, card=(card := new_card(res_id)), prior_leavers=list(leavers), departures_unnoticed=departures_unnoticed,
            eligible_places=eligible, memory_result=mem_open, opening_origin=origin, opening_dice=dice,
            episode_num=episode_num, after_somewhere=after_somewhere(res_id),
        )
        msgs = [
            {"role": "system", "content": sys_p.verbatim.strip()},
            {"role": "user", "content": open_p.verbatim.strip()},
        ]
        evening_meta = next(
            (block.meta for block in open_p.blocks if block.block_id == "evening_situation"), {},
        )
        st["departure_lines"] = evening_meta.get("departure_lines", [])
        st["places_glimpsed"] = evening_meta.get("places_glimpsed", [])
        st["places_glimpse_count"] = evening_meta.get("places_glimpse_count")
        st["wandering_hint"] = evening_meta.get("wandering_hint")
        if dry_run:
            if out_dir:
                (out_dir / f"{res_id}-opening-input.txt").write_text(vc.model_input_text(msgs), encoding="utf-8")
            return None
        own = vvoice.boxes(characters[res_id], "opening", card)
        opening_writer, kept_prompt = None, None
        if writing_loop:
            opening_writer = vtw.opening_turn(st, characters[res_id], sys_p.blocks, open_p.blocks, card,
                                              lambda value: let_through(res_id, value))
            opening_writer.direct_opening(caller, f"{res_id}.opening")
            form = lambda: vtw.opening_form(opening_writer, sys_p.verbatim.strip(), open_p.blocks, own, card, ctx_paths.get("prompts_dir"))
            msgs, kept_prompt = form(), opening_writer.unadvised(form)[1]["content"]
            if opening_writer.notes:
                st["director_before"] = opening_writer.notes["how_they_feel"]
                card["director_notes"] = opening_writer.notes
            keep_steps(res_id, "opening", opening_writer)
        res = caller(f"{res_id}.opening", msgs, vvoice.with_boxes(vn.evening_schema(eligible), own, card, action="my_opening"))
        res = {**res, "as_sent": res["parsed"], "parsed": vvoice.settle(res["parsed"], own, card)}
        reply = res["parsed"]
        if vcast.knows_only_the_deep(res_id):
            reply = vreach.withhold_topside(reply, topside_cues)
        t = None
        if not _usable_text(reply, "where_i_go"):
            t = take_it_up(res_id, stage="opening", round_num=0, sent=_as_sent(res))
            nav = {"intention": None, "how": "taken up", "resolved_place": t["place"], "pull": None, "reason": None, "wander": {}}
            reply = {**(reply if isinstance(reply, dict) else {}), "where_i_go": ""}
            for key in ("my_opening", "parting_gesture"):
                reply[key] = reply[key] if _usable_text(reply, key) else None
            reply["my_opening"] = reply["my_opening"] or ""
        else:
            nav = navigation.resolve_opening(
                caller, dice, resident_id=res_id, character=characters[res_id], places=places_toml,
                current_place=origin, where_i_go=reply["where_i_go"], opening_or_action=reply.get("my_opening"),
                wandering_hint=navigation.navigation_hint(st["wandering_hint"]), may_be_away=allow_away,
                descriptions=place_descriptions, drawn_toward=drawn_toward, resident_name=st["name"],
                others=others_for(res_id),
            )
            if nav.get("impasse"):
                wander = nav["wander"]
                tries = [wander.get("reply"), (wander.get("retried") or {}).get("first_reply"), (wander.get("retried") or {}).get("second_reply")]
                t = take_it_up(res_id, stage="opening", round_num=0, sent=reply, words=reply["where_i_go"], earlier=[x for x in tries if x])
                nav["resolved_place"] = t["place"]
        st["opening"] = reply
        continued = navigation.opening_for_continuation(reply, origin, nav["resolved_place"])
        record_resident_turn(res_id, "opening", "opening", kept_prompt or msgs[1]["content"], continued, mem_open,
                             system_input=msgs[0]["content"], card=card if opening_writer else None)
        if opening_writer:
            msgs[1]["content"] = vtw.join(vtw.told(opening_writer.situations[0].pieces, opening=True, words=opening_writer.words), opening_writer.earlier(True))
        msgs.append({"role": "assistant", "content": json.dumps(continued, ensure_ascii=False, indent=1)})
        st["messages"], st["standing"] = msgs, sys_p.blocks
        keep_situation(res_id, opening_writer.situations[0] if opening_writer else vtw.Given(
            [piece for block in open_p.blocks for piece in block.parts.get("pieces", []) if block.block_id == "evening_situation"],
            [memory for block in open_p.blocks if block.block_id == "recalled_memories" for memory in block.parts.get("memories", [])]), 1)
        st["told_at_first"] = {b.block_id: b.text for b in sys_p.blocks if b.block_id in TOLD_AT_FIRST}
        st["place"] = nav["resolved_place"]
        st["opening_navigation"] = nav
        st["opening_resolved_place"] = st["place"]
        wander = nav.get("wander") or {}
        st["wander_arrival"] = bool(wander.get("new_to_resident"))
        if st["wander_arrival"]:
            st["wander_arrival_round"] = 1
            keep_wandered_place(res_id, reply["where_i_go"])
        if st["place"] != "away":
            if t:
                # Round 1 tells what came of setting out; there is nothing else to settle into.
                st["untold_taken_up"] = t["what_comes_of_it"]
                st["taken_up_notes"] = taken_up_note(res_id, t)
            elif st["wander_arrival"]:
                st["last_outcome"] = vctx.block_text_line(
                    "round.wander_arrival", direction=reply["where_i_go"].strip().rstrip("."))
                st["wander_direction"] = reply["where_i_go"].strip().rstrip(".")
            else:
                st["last_outcome"] = f"You settled in at {_subjective_place(characters[res_id], st['place'])}."
            st["visible_activity"] = "Settling in."
        if verbose:
            print(f"  [Opening] {st['name']:14} ({st['mood']:13}) -> {st['place']} ({res['seconds']}s)")
            if wander:
                print(f"  [Way] {st['name']} -> {wander['landed'] or st['place']} (rolled among {', '.join(wander['fitting_places']) or 'nothing'})"
                      + (", new to them" if wander.get("new_to_resident") else ""))
        return st["place"]

    parting_gestures: list[dict] = []
    opening_error = None
    try:
        earlier_choosers = _run_core_openings(
            opening_order[:1] if dry_run else opening_order, resident_state=resident_state,
            dice=dice, places_toml=places_toml, origin_for=origin_for, run_opening=run_opening,
            characters=characters, caller=caller, ctx_paths=ctx_paths, div=div, out_dir=out_dir,
            parting_gestures=parting_gestures, verbose=verbose,
            stop_on_parting_failure=replaying_openings,
        )
    except Exception as exc:
        if not replaying_openings:
            raise
        opening_error = f"{type(exc).__name__}: {exc}"
    if replaying_openings:
        return {
            "opening_order": opening_order, "parting_gestures": parting_gestures,
            "departure_rolls": [roll for roll in dice.log if roll["kind"] not in ("place glimpse", "wandering hint", "wander landing")],
            "wandering_hint_rolls": [roll for roll in dice.log if roll["kind"] == "wandering hint"],
            "wander_landing_rolls": [roll for roll in dice.log if roll["kind"] == "wander landing"],
            "place_glimpse_rolls": [roll for roll in dice.log if roll["kind"] == "place glimpse"],
            "recall": embed_status, "error": opening_error,
            "residents": {
                r: {key: st[key] for key in ("name", "mood", "conditions", "opening_origin",
                    "opening", "opening_resolved_place", "departure_lines", "departures_seen",
                    "places_glimpsed", "places_glimpse_count", "wandering_hint", "opening_navigation",
                    "wandered_places", "somewhere") if key in st}
                for r, st in resident_state.items()
            },
        }

    core_chosen_places = {e["id"]: e["place"] for e in earlier_choosers}
    core_leavers = {e["id"]: e["place"] for e in earlier_choosers
                    if _left(e["origin"], e["place"], places_toml)}
    # Drawn-in residents are told of departures by place; one gone somewhere else has none to tell.
    core_slipped = any(place == tu.SOMEWHERE_ELSE for place in core_chosen_places.values())
    drawn_in_ids: set[str] = set()
    sup_places, away_ids = roll_supporting_cast(
        dice, characters, div, core_chosen_places, supporting_ids, drawn_in_out=drawn_in_ids, places=places_toml
    )
    active_sup_ids: list[str] = []
    for res_id, start_place in sup_places.items():
        rolled_mood = dice.mood(res_id, characters[res_id]["moods"], shared["tired_moods"] if tired else None)
        conds = _starting_conditions(res_id)
        resident_state[res_id] = {
            "id": res_id, "name": cast[res_id]["name"], "mood": rolled_mood["mood"],
            "conditions": conds, "place": start_place, "visible_activity": "", "last_outcome": "",
            "holding_reaction": None, "messages": [], "opening": None, "journal": None,
        }
        if res_id in drawn_in_ids:
            known_friends = [
                (cast[o]["name"], core_leavers[o])
                for o, r in sorted((characters[res_id].get("relationships") or {}).items())
                if int(r.get("closeness", 0)) >= 1 and o in core_leavers
            ]
            resident_state[res_id]["last_seen"] = {  # what the Opening tells it of its friends' ways out
                o: core_leavers[o] for o, r in (characters[res_id].get("relationships") or {}).items()
                if int(r.get("closeness", 0)) >= 1 and o in core_leavers}
            chosen_pl = run_opening(res_id, leavers=known_friends, allow_away=True,
                                    departures_unnoticed=bool(core_leavers or core_slipped) and not known_friends,
                                    drawn_toward=start_place)
            if chosen_pl == "away":
                away_ids.append(res_id)
                del resident_state[res_id]
                continue
        else:
            run_opening(res_id, forced_place=start_place, leavers=())
        active_sup_ids.append(res_id)

    active_ids = opening_order + active_sup_ids
    if verbose and away_ids:
        print(f"  [Whereabouts] Sitting this episode out (away): {', '.join(away_ids)}")

    # Assemble Narrator system prompt once for the episode
    narr_sys = vctx.assemble_context("narrator.system", **ctx_paths, active_residents=active_ids, divination=div,
                                         resident_places={rid: resident_state[rid]["place"] for rid in active_ids})
    narrator_base_msg = {"role": "system", "content": narr_sys.verbatim.strip()}

    # Track live happenings, visible room events, and generated memory records
    active_happenings = copy.deepcopy(div.get("happenings") or [])
    happening_origins = {h["name"]: h for h in div.get("happenings") or []}
    sensing_history = {name: _compact_sensing(h) for name, h in happening_origins.items()}
    shared_happenings = {name for name, sensing in sensing_history.items() if sensing.keys() & reaches.keys()}
    last_rolled_turns: dict[str, str] = {}
    continuing_views: dict[tuple[str, str], dict] = {}
    encountered: set[tuple[str, str]] = set()
    rolled_for_event: set[tuple[str, str]] = set()   # each happening gives a place one roll for each resident
    keen_map: dict[tuple[str, str], str] = {}
    sensing_bears: dict[tuple[str, str], dict] = {}   # what the judge last said bears on sensing each happening

    def sensing_roll(res_id: str, h_name: str) -> dict[str, Any]:
        conds = _roll_conditions(resident_state[res_id])
        return {"conditions": conds, "applies": bearing(characters[res_id], "perception", sensing_bears.get((res_id, h_name)), conds)}
    room_events_by_place: dict[str, list[str]] = {}
    rounds_log: list[dict[str, Any]] = []
    first_contact_fallbacks: list[dict] = []
    exchange_counter = 0
    met_tonight: set[tuple[str, str]] = set()   # (who, whom): described to them tonight, as a first meeting

    def has_met(who: str, whom: str) -> bool:
        """Whether `who` knows `whom`: from its sheet, from an earlier night's exchange, or because they were described to it tonight."""
        return (whom in (characters[who].get("relationships") or {}) or (who, whom) in met_tonight
                or any(m.get("kind") == "exchange" and m.get("perspective") == who and whom in (m.get("characters") or []) for m in stored_memories))


    # ---- Phase 2: Rounds ----
    for round_num in range(1, max_rounds + 1):
        if verbose:
            print(f"\n--- Round {round_num} ---")

        # 2-. What each place becomes for whoever is in it for the first time (multinatural mode).
        just_met = {res_id: meet_place(res_id, round_num) for res_id in active_ids}
        for res_id in active_ids:
            for thing in things:
                if thing["where"] == tu.on_map(resident_state[res_id]["place"]):
                    meet_found(res_id, "thing", thing, round_num)

        # 2a. Catching rolls for every active resident
        round_notices: dict[str, list[dict]] = {}
        round_catch_details: dict[str, list[dict]] = {}
        things_astray: dict[str, dict | None] = {}
        round_sensing = {
            h["name"]: (
                {place: sense for place, sense in _sensed_places(h, places_toml, vantage=vantage).items()
                 if sense.get("what") or sense.get("edge")},
                vreach.edge_only_places(h.get("how_it_can_be_sensed") or [], places_toml, h.get("where")),
            )
            for h in active_happenings
        }
        if round_num == 1:   # afterwards the judge says it with everything else
            near = lambda r: {resident_state[r]["place"], *(places_toml.get(resident_state[r]["place"]) or {}).get("neighbours", [])}
            pairs = [(r, name) for r in active_ids for name, (sensed, _) in round_sensing.items() if near(r) & set(sensed)]
            sensing_bears.update(bearing_at_first(caller, narrator_base_msg, vctx.block_text_line(
                "sensing_first.ask" if mood_defs else "sensing_first.ask_plain", ctx_paths.get("prompts_dir"),
                pairs="\n".join(f"- `{r}` ({how_it_is(r)}), `{h}`" for r, h in pairs)), pairs, bool(mood_defs)))
        for res_id in active_ids:
            st = resident_state[res_id]
            # Use Narrator's prior keen_on judgment when available
            notices: list[dict] = []
            details: list[dict] = []
            place = st["place"]
            neighbours = places_toml.get(place, {}).get("neighbours", [])
            for h in active_happenings:
                h_name = h.get("name", "happening")
                keen = keen_map.get((res_id, h_name), "no")
                sensed_by_place, edge_places = round_sensing[h_name]
                if place in sensed_by_place:
                    r = dice.catch(res_id, keen_on=keen, from_neighbour=False, **sensing_roll(res_id, h_name), what=h_name)
                    entry = sensed_by_place[place]
                    outcome = "edge" if (h.get("edge_only") or place in edge_places) and r.outcome == "full" else r.outcome
                    if outcome != r.outcome:
                        dice.log[-1]["inputs"]["edge_only"] = True
                        dice.log[-1]["outcome"] = outcome
                    details.append({"happening": h_name, "happening_id": h["id"], "from": place, "from_neighbour": False, "outcome": outcome, "total": r.total, "natural": r.natural})
                    if outcome in ("full", "edge"):
                        txt = entry["what"] if outcome == "full" or (
                            place in edge_places and r.outcome == "full" and not h.get("edge_only")) else entry["edge"]
                        notices.append({"number": len(notices) + 1, "happening": h_name, "happening_id": h["id"], "caught": outcome, "text": txt, "place": place})
                else:
                    adj = next((nb for nb in sorted(neighbours) if nb in sensed_by_place), None)
                    if adj:
                        r = dice.catch(res_id, keen_on=keen, from_neighbour=True, **sensing_roll(res_id, h_name), what=f"{h_name} (from {adj})")
                        entry = sensed_by_place[adj]
                        details.append({"happening": h_name, "happening_id": h["id"], "from": adj, "from_neighbour": True, "outcome": r.outcome, "total": r.total, "natural": r.natural})
                        if r.outcome != "nothing":
                            notices.append({"number": len(notices) + 1, "happening": h_name, "happening_id": h["id"], "caught": "edge", "text": entry["edge"], "place": adj})
            if vcast.knows_only_the_deep(res_id):
                for notice in notices:
                    notice["text"] = vreach.withhold_topside(notice["text"], topside_cues)
            round_notices[res_id] = notices
            round_catch_details[res_id] = details
            things_astray[res_id] = astray = thing_astray(res_id, notices)
            if astray and astray["mechanic"] == "busy_so_it_is_missed":   # it was there, and what else held it had all of it
                round_notices[res_id] = [{**n, "number": i} for i, n in enumerate((n for n in notices if n["happening_id"] != astray["happening_id"]), 1)]

        encountered.update((rid, n["happening_id"]) for rid, notices in round_notices.items() for n in notices)
        # Something happening where a resident is can turn the place into something for them. The place comes first, so that the
        # happening grows from what it became.
        by_id = {h["id"]: h for h in active_happenings}
        for rid, notices in round_notices.items():
            for n in notices:
                if (n["caught"] == "full" and n["place"] == resident_state[rid]["place"] and n["happening_id"] in by_id
                        and (things_astray.get(rid) or {}).get("happening_id") != n["happening_id"] and (rid, n["happening_id"]) not in rolled_for_event):
                    rolled_for_event.add((rid, n["happening_id"]))
                    just_met[rid] = just_met[rid] or meet_place(rid, round_num, event=by_id[n["happening_id"]])
        # A thing that went astray for a resident this round is not met yet: what they were given of it is not what is there.
        just_happened = {rid: meet_happenings(rid, [n for n in notices if (things_astray.get(rid) or {}).get("happening_id") != n["happening_id"]],
                                              active_happenings, round_num) for rid, notices in round_notices.items()}
        if perspective_mode == "multinatural":   # a hint of it earlier tonight, and now the whole
            for rid, notices in round_notices.items():
                hinted, whole = (resident_state[rid].setdefault(key, set()) for key in ("hinted_at", "caught_whole"))
                for n in notices:
                    ident, astray = n["happening_id"], (things_astray.get(rid) or {}).get("happening_id") == n["happening_id"]
                    if n["caught"] == "full" and not astray:
                        n["hinted_before"] = ident in hinted and ident not in whole
                        whole.add(ident)
                    else:
                        hinted.add(ident)
        catches = [{"resident": rid, "place": resident_state[rid]["place"], "happening": n["happening"],
                    "strength": n["caught"], "text": n["text"],
                    "astray": astray["mechanic"] if (astray := things_astray[rid]) and astray["happening_id"] == n["happening_id"]
                    and astray["mechanic"] in vmis.THINGS_NARRATED else None}
                   for rid, notices in round_notices.items() for n in notices]
        # A creature that can lose track of a part gets its card now, so that the Narrator can say what the part is touching.
        cards = {r: new_card(r, round_num) for r in active_ids if (characters[r].get("self") or {}).get("lost_part_asked")}
        lost = {r: c for r, card in cards.items() if (c := lost_part_catch(r, card, round_catch_details[r], round_sensing))}
        catches += lost.values()
        if catches:
            translations, fallbacks = translate_first_contact(catches, round_num=round_num, caller=caller,
                                                              system=narrator_base_msg, ctx_paths=ctx_paths, out_dir=out_dir,
                                                              views={r: [*_active_continuing_views_at_contact(r, continuing_views),
                                                                         *({"experience": v["what_it_has_become"]} for v in just_happened.get(r, []))] for r in active_ids},
                                                              how_it_unfolds=writing_loop)
            first_contact_fallbacks.extend(fallbacks)
            for rid, c in lost.items():
                # When the Narrator's words for it could not be read, a thing nobody has noticed is still not named.
                felt = resting.line(translations.get((rid, c["happening"]), vctx.block_text_line("own_part.only_felt", ctx_paths.get("prompts_dir")) if rid in unnoticed else c["text"]))
                if rid in unnoticed:
                    unnoticed[rid]["felt"] = felt
                else:
                    lost_part_answers(rid, cards[rid], felt, round_num)
            for rid, notices in round_notices.items():
                for notice in notices:
                    notice["source_text"] = notice["text"]
                    notice["text"] = resting.line(translations.get((rid, notice["happening"]), notice["source_text"]))
                    if vcast.knows_only_the_deep(rid):
                        notice["text"] = vreach.withhold_topside(notice["text"], topside_cues)
                    # Its own truest glimpse of the thing, never an old one handed back, so the same words can't come round for good.
                    resident_state[rid].setdefault("met_things", {})[notice["happening_id"]] = {"text": notice["text"], "place": resident_state[rid]["place"]}
                    astray = things_astray[rid]
                    came_as = next((c for c in catches if (c["resident"], c["happening"]) == (rid, notice["happening"]) and "how_it_unfolds" in c), None)
                    if came_as and not (astray and astray["happening_id"] == notice["happening_id"] and astray["mechanic"] == "the_wrong_moment"):
                        notice.update(how_it_unfolds=let_through(rid, came_as["how_it_unfolds"]), all_at_once=came_as["all_at_once"])
                    if astray and astray["happening_id"] == notice["happening_id"]:
                        astray["said_first"] = next((c.get("said_first") for c in catches if (c["resident"], c["happening"]) == (rid, notice["happening"])), None)
                        if astray["mechanic"] == "the_wrong_moment":
                            notice["text"] = astray["given_instead"]
                        astray["was_given"] = notice["text"]

        for rid, card in cards.items():
            if rid in unnoticed:
                part_goes_on(rid, card, round_num)

        # 2b. Sealed Resident Round turns
        round_replies: dict[str, dict] = {}
        established_by_resident: dict[str, dict] = {}
        private_page_replies: dict[str, list] = {}
        taken_this_round: dict[str, dict] = {}
        for res_id in active_ids:
            st = resident_state[res_id]
            place = st["place"]
            neighbours = []
            others_here_ids = [o for o in active_ids if o != res_id and _together(resident_state[o], st)]
            st["seen_doing"] = {o: resident_state[o]["visible_activity"] for o in others_here_ids if resident_state[o]["visible_activity"]}
            st.setdefault("last_seen", {}).update(dict.fromkeys(others_here_ids, place))
            others_here = [
                {"who": resident_state[o]["name"], "doing": resident_state[o]["visible_activity"]}
                for o in others_here_ids
            ]
            place_events = list(room_events_by_place.get(place, []))
            # Whose doings its page may live over again. Nobody has done anything before the first round; after it, what somebody did may
            # have reached it only as something that happened in the place, which names nobody.
            st["saw_act"] = {o for o in others_here_ids if round_num > 1 and (resident_state[o]["visible_activity"] or place_events)}
            came = something_from_elsewhere(res_id, round_num, alone=not others_here_ids)
            rd_data = {
                "place": place,
                "continuing_views": _active_continuing_views_at_contact(res_id, continuing_views),
                "neighbours": neighbours,
                "others_here": others_here,
                "previous_outcome": st["last_outcome"],
                "wander_arrival": st.get("wander_arrival_round") == round_num,
                "wander_direction": st.get("wander_direction") if st.get("wander_arrival_round") == round_num else None,
                "room_events": place_events,
                "holding_reaction": st["holding_reaction"],
                "notices": [{"number": n["number"], "text": n["text"], **({"hinted_before": True} if n.get("hinted_before") else {})} for n in round_notices[res_id]],
                "journey": (journeys.round_view(st["journey"], character=characters[res_id], places=places_toml)
                            if st.get("journey") else None),
                "taken_up": st.pop("untold_taken_up", None),
                "from_elsewhere": came,
                "somewhere": st.get("somewhere"),
                "place_version": just_met[res_id],
            }
            card = cards.get(res_id) or new_card(res_id, round_num)
            if st.get("asked_on_arriving") != place:
                card["just_arrived"], st["asked_on_arriving"] = True, place
            if astray := things_astray.get(res_id):
                card["thing_astray"] = astray
                how_sure(res_id, card, astray["mechanic"])
                rd_data["normal_for_me"] = astray.get("normal_for_me")
                if astray["mechanic"] == "body_first" and astray.get("said_first"):
                    rd_data["body_did"] = astray["body_did"] = body_answers(res_id, astray["said_first"], f"round{round_num}.first")
            vvoice.reach_parts(dice, card, [n["number"] for n in round_notices[res_id]])
            mem_rnd = recall_for(
                res_id, place,
                others_here_ids,
                [n["text"] for n in round_notices[res_id]]
                + ([st["last_outcome"]] if st["last_outcome"] else [])
                + place_events,
                happening_tags=[*(n["happening_id"] for n in round_notices[res_id] if n["happening_id"] in carried_ids),
                                *vvoice.part_tags(card)],   # what these same parts met before
            )
            established_by_resident[res_id] = {
                "memories": [memory.record["text"] for memory in mem_rnd.memories],
                "knowledge": copy.deepcopy(characters[res_id].get("world", {}).get("knowledge") or []),
                **({"views": _active_continuing_views_at_contact(res_id, continuing_views)} if perspective_mode == "multinatural" else {}),
            }
            common = dict(**ctx_paths, resident_id=res_id, mood=st["mood"], conditions=st["conditions"],
                          divination=div, topside_cues=topside_cues)
            if passed := vvoice.passing(dice, res_id, characters[res_id], cards_used.setdefault(res_id, {}), st["place"]):
                card["passing"] = rd_data["passing"] = passed
            found = None
            if (arm := unnoticed.get(res_id)) and arm.get("noticed") and (found := turns_to_it(res_id, arm, round_num)):
                unnoticed.pop(res_id)   # known now, like anything else it has hold of
                card["body"]["unnoticed"]["found"] = found
            venus_may_reach(res_id, card)
            own = vvoice.boxes(characters[res_id], "round", card)
            turn = dict(context_name="resident.round", **common, card=card, round_data=rd_data, memory_result=mem_rnd)
            rnd_p = vctx.assemble_context(**turn)
            st["messages"].append({"role": "user", "content": rnd_p.verbatim.strip()})
            res = in_its_own_way(res_id, f"round{round_num}", turn, own, vvoice.with_boxes(
                vn.round_schema(len(round_notices[res_id]), neighbours, journey=bool(st.get("journey")), elsewhere=bool(came),
                                place_answer=bool(just_met[res_id])), own, card), sudden=any(n.get("all_at_once") for n in round_notices[res_id]),
                how_it_unfolds=[n["how_it_unfolds"] for n in round_notices[res_id] if n.get("how_it_unfolds")],
                amiss=st.pop("went_amiss", None))
            as_sent, reply = res["parsed"], vvoice.settle(res["parsed"], own, card)
            tell = lambda key, **v: vctx.block_text_line(f"voice_card.{key}", ctx_paths.get("prompts_dir"), **v)
            for part, at in vvoice.what_parts_are_at(tell, characters[res_id], card, reply.get("own_boxes")).items() if isinstance(reply, dict) else ():
                parts_doing.setdefault(res_id, {})[part] = {"text": at, "round": round_num, "parts": vvoice.members(card, part), "place": place, "near": (near := (card["body"].get("near") or {}).get(part)),
                                                                         "small": vvoice.small_thing(near, vmeet.in_reach(characters[res_id], place, places_toml)["small_things"])}
            said = reply.get(vmeet.ANSWER) if isinstance(reply, dict) and just_met[res_id] else None
            if not _usable_text(reply, "what_i_do"):
                # Whatever came is what it does. What is left of the reply still counts (its notices, its mood).
                t = take_it_up(res_id, stage=f"round{round_num}", round_num=round_num, sent=_as_sent(res),
                               words=reply.get("move_to") if isinstance(reply, dict) else None)
                taken_this_round[res_id] = {"tried": None, "kind": "taken_up", "place": t["place"], "narrator_line": None,
                                            "journey_before": None, "notes": taken_up_note(res_id, t)}
                kept = reply if isinstance(reply, dict) else {}
                reply = {"notices": kept.get("notices") if isinstance(kept.get("notices"), list) else [], "what_i_do": "",
                         "move_to": None, "meanwhile": kept["meanwhile"] if _usable_text(kept, "meanwhile") else "",
                         **({"page": True} if kept.get("page") else {})}
            if vcast.knows_only_the_deep(res_id):
                reply = let_through(res_id, reply, vision=bool(card.get("vision")))
                said = vreach.withhold_topside(said, topside_cues) if isinstance(said, str) else said
            if isinstance(said, str) and said.strip():
                just_met[res_id][vmeet.ANSWER] = said.strip()  # their own answer stays, on their own map
            if rd_data.get("body_did"):   # its own words, for its story
                reply["own_boxes"] = [{"key": "my_body_did", "kind": "action", "text": rd_data["body_did"], "place": "before_notices", "on_page": True},
                                      *(reply.get("own_boxes") or [])]
            if found and found["answers"]:
                reply["own_boxes"] = [*vown.own_words(found["answers"], "before_notices"), *(reply.get("own_boxes") or [])]
            if not reply.get("page"):
                st["last_doing"] = reply["what_i_do"]
            keep_feeling(res_id, as_sent, reply)
            record_resident_turn(res_id, f"round-{round_num}", "round", (st.get("page_input") if reply.get("page") else rnd_p.verbatim.strip()), reply, mem_rnd, card=card, felt=vvoice.felt_parts(as_sent) if reply.get("why") else None)
            resident_episode_transcripts[res_id][-1]["notices"] = copy.deepcopy(round_notices[res_id])
            st["messages"].append(own_words_message(res_id, as_sent, reply, vision=bool(card.get("vision"))))
            st["holding_reaction"] = None  # consumed this round
            round_replies[res_id] = reply
            if lesson := vvoice.pass_on(dice, res_id, characters[res_id], card, [*stored_memories, *candidate_memories]):
                candidate_memories.append({
                    "id": f"ep{episode_num:03d}-r{round_num}-passed-on-{res_id}", "episode": episode_num, "kind": "perceived",
                    "perspective": res_id, "visible_to": [res_id], "places": [p for p in [tu.on_map(place)] if p], "characters": [res_id],
                    "tags": [vvoice.BRUSHED, vvoice.part_tag(lesson["to"]), "passed-on"],
                    "text": vctx.block_text_line("part_memory.passed_on", ctx_paths.get("prompts_dir"), part=lesson["to"],
                                                 place=_subjective_place(characters[res_id], place, rd_data["somewhere"]))})

            # Record enriched perceived memories now that we have the resident's own reading
            reply_notices_by_num = {
                (rn.get("notice") if rn.get("notice") is not None else rn.get("number")): rn
                for rn in (reply.get("notices") or []) if isinstance(rn, dict)
            }
            for n in round_notices[res_id]:
                rn = reply_notices_by_num.get(n["number"]) or {}
                reading = (rn.get("how_i_read_it") or "").strip()
                # Wondered and felt once for the whole round, after everything caught: it goes with the last of them.
                why = (rn.get("why") or (reply.get("why") if n is round_notices[res_id][-1] else "") or "").strip()
                wonder = (rn.get("what_i_wonder") or ((reply.get("what_i_wonder") or reply.get("wondered_on_page")) if n is round_notices[res_id][-1] else "") or "").strip()
                mem_parts = [f"At {_subjective_place(characters[res_id], place, rd_data['somewhere'])}, I noticed: {n['text'].strip()}"]
                if reading:
                    mem_parts.append(f"How I made sense of it: {reading}")
                if wonder:
                    mem_parts.append(f"What I wondered: {wonder}")
                if why:
                    mem_parts.append(f"How it felt: {why}")
                part = vvoice.part_that_met(card, n["number"])
                if part:   # one part's own memory: what it met, what it took that for, and how it moved
                    of_part = {k: " ".join(b["text"] for b in reply.get("own_boxes") or [] if b.get("part") == part and b["kind"] == k)
                               for k in ("reading", "action")}
                    reading, why = of_part["reading"], of_part["action"]
                    mem_parts = [vctx.block_text_line("part_memory.met", ctx_paths.get("prompts_dir"), part=part, text=n["text"].strip(),
                                                      place=_subjective_place(characters[res_id], place, rd_data["somewhere"]))]
                    mem_parts += [vctx.block_text_line(f"part_memory.{key}", ctx_paths.get("prompts_dir"), text=text)
                                  for key, text in (("took_it_for", reading), ("moved", why)) if text]
                slug = vctx.slug(n["happening"])
                memory_key = (n["happening_id"]
                              if n["happening_id"] in carried_ids or slug in duplicate_slugs else slug)
                candidate_memories.append({
                    "id": f"ep{episode_num:03d}-r{round_num}-{memory_key}-{res_id}",
                    "episode": episode_num,
                    "kind": "perceived",
                    "perspective": res_id,
                    "visible_to": [res_id],
                    "places": [p for p in [tu.on_map(place)] if p],
                    "characters": sorted({res_id, *others_here_ids}),
                    "tags": [f"caught:{n['caught']}", vctx.slug(n["happening"]), n["happening_id"], *([vvoice.part_tag(part)] if part else [])],
                    "happening_id": n["happening_id"],
                    "caught": n["caught"],
                    "source": n["happening"],
                    "source_text": n["source_text"],
                    **({"reading": reading} if reading else {}),   # its own words alone, for a vision (venus_mysteries.py)
                    "account": [{"noticed": n["text"].strip(), "how_i_took_it": " ".join(x for x in (reading, why) if x)}],
                    "text": " ".join(mem_parts),
                })
            if not round_notices[res_id] and (wonder := (reply.get("wondered_on_page") or "").strip()):
                candidate_memories.append({   # nothing reached it, so there is no catch for the wondering to go with
                    "id": f"ep{episode_num:03d}-r{round_num}-wondered-{res_id}",
                    "episode": episode_num,
                    "kind": "perceived",
                    "perspective": res_id,
                    "visible_to": [res_id],
                    "places": [p for p in [tu.on_map(place)] if p],
                    "characters": sorted({res_id, *others_here_ids}),
                    "tags": ["wondered"],
                    "text": f"At {_subjective_place(characters[res_id], place, rd_data['somewhere'])}. What I wondered: {wonder}",
                })

            if verbose:
                mv = f" -> move_to={reply['move_to']}" if reply.get("move_to") else ""
                print(f"  [Resident] {st['name']:14} @ {place} ({len(round_notices[res_id])} caught){mv} ({res['seconds']}s)")

        # 2b'. Brief 24 §3: this round's step for each resident (journeys kept between rounds).
        movements = {r: taken_this_round.get(r) or plan_round_movement(r, round_replies[r], round_num) for r in active_ids}
        movements = {r: held_back(r, mv, round_num) for r, mv in movements.items()}
        # What was already taken up, told once to the Narrator: this round's Judge and Resolve.
        taken_notes = {r: resident_state[r].pop("taken_up_notes", []) + movements[r].get("notes", []) for r in active_ids}
        if verbose:
            for r, mv in movements.items():
                if mv.get("step_target") or mv["kind"] == "linger":
                    print(f"  [Journey] {resident_state[r]['name']}: {mv['kind']}"
                          + (f" -> {mv['step_target']}" if mv.get("step_target") else "")
                          + (f" (toward {mv['destination']})" if mv.get("destination") else ""))

        # 2c. Narrator Step A — Judge what needs rolls
        judge_data = {
            "round_num": round_num,
            "max_rounds": max_rounds,
            "active_happenings": active_happenings,
            "moods_lend": mood_defs,
            "residents": {
                r: {
                    "place": narrator_place(r),
                    "mood": how_it_is(r),
                    "conditions": resident_state[r]["conditions"],
                    "reply": {k: v for k, v in round_replies[r].items() if k != "page"},
                    "movement": movements[r]["narrator_line"],
                    "taken_up": taken_notes[r],
                }
                for r in active_ids
            },
            "place_view": {"call": "judge", "here": {r: resident_state[r]["place"] for r in active_ids}},
        }
        judge_p = vctx.assemble_context("narrator.judge", **ctx_paths, active_residents=active_ids, divination=div, narrator_data=judge_data)
        judge_messages = [narrator_base_msg, {"role": "user", "content": judge_p.verbatim.strip()}]
        if out_dir:
            (out_dir / f"narrator-judge-r{round_num}-input.txt").write_text(vc.model_input_text(judge_messages), encoding="utf-8")
        judge_res = caller(
            f"narrator.judge.r{round_num}",
            judge_messages,
            judge_schema(active_ids, [h["name"] for h in active_happenings], all_places, list(mood_defs)),
        )
        judgments = judge_res["parsed"]
        if verbose:
            print(f"  [Narrator Judge] ({judge_res['seconds']}s): "
                  f"{sum(1 for a in judgments['action_judgments'] if a['needs_roll'])} roll(s), "
                  f"{len(judgments['holding_checks'])} holding, {len(judgments['exchanges'])} exchange(s)")

        for r in active_ids:
            resident_state[r]["mood_now"] = (judgments.get("moods_now") or {}).get(r)

        # Update keen_on map for next round
        for k in judgments.get("keen_on") or []:
            keen_map[(k["resident"], k["happening"])] = k["level"]
            sensing_bears[(k["resident"], k["happening"])] = k

        # 2d. Code rolls ALL requested dice
        roll_lines: list[str] = []
        own_rolls: dict[str, list[str]] = {}  # each resident's results, for the gesture its round's own act opens a meeting with
        own_tries: dict[str, list[dict]] = {}   # the same, for a meeting told from whole pages
        holding_results: list[dict] = []
        action_outcomes: dict[str, list[str]] = {}

        for aj in judgments.get("action_judgments") or []:
            r_id = aj["resident"]
            if not aj.get("needs_roll") or not aj.get("stat") or not aj.get("difficulty"):
                roll_lines.append(f"{r_id}: {aj.get('what', 'ordinary action')} -> **no roll needed (simply happens)**")
                continue
            ch = characters[r_id]
            conds = _roll_conditions(resident_state[r_id])
            applies = with_mood(filter_valid_applies(ch, aj["stat"], aj.get("applies") or [], conds), aj, conds)
            toward = aj.get("toward")
            if toward and (aj["stat"] != "rapport" or toward not in ch.get("relationships", {})):
                toward = None
            r = dice.attempt(r_id, aj["stat"], aj["difficulty"], applies=applies, conditions=conds, toward=toward, what=aj.get("what", ""))
            action_outcomes.setdefault(r_id, []).append(r.outcome)
            turned = None if r.natural_1 or r.natural_20 else vmom.roll(dice, r_id, "tried", ch, cards_used.setdefault(r_id, {}),
                                                                              vmom.kinds("tried", alone=not any(o != r_id and _together(resident_state[r_id], resident_state[o]) for o in active_ids)))
            roll_lines.append(format_roll_for_narrator(r) + (f" — {turned['line']}" if turned else ""))
            own_rolls.setdefault(r_id, []).append(roll_lines[-1])
            own_tries.setdefault(r_id, []).append({"kind": "attempt", "what": aj.get("what"), "outcome": CAME_OF_IT[r.outcome], "turn": turned["line"] if turned else None})

        for hc in judgments.get("holding_checks") or []:
            r_id = hc["resident"]
            ch = characters[r_id]
            conds = _roll_conditions(resident_state[r_id])
            applies = with_mood(filter_valid_applies(ch, "nerve", hc.get("applies") or [], conds), hc, conds)
            r = dice.hold(r_id, applies=applies, conditions=conds, what=hc.get("what", ""))
            roll_lines.append(format_roll_for_narrator(r) + f" [touched: {hc.get('touched', '')}]")
            own_rolls.setdefault(r_id, []).append(roll_lines[-1])
            own_tries.setdefault(r_id, []).append({"kind": "hold", "what": hc.get("what"), "outcome": CAME_OF_IT[r.outcome]})
            holding_results.append({"resident": r_id, "touched": hc.get("touched", "their nerve"), "outcome": r.outcome})

        for ct in judgments.get("contests") or []:
            a_id, b_id = ct["a"], ct["b"]
            if not _together(resident_state[a_id], resident_state[b_id]):
                continue
            sides = []
            for side, who in (("a", a_id), ("b", b_id)):
                conds, stat = _roll_conditions(resident_state[who]), ct[f"{side}_stat"]
                sides.append({"who": who, "stat": stat, "conditions": conds,
                              "applies": bearing(characters[who], stat, ct, conds, key=f"{side}_applies", mood=f"{side}_mood_bears")})
            cres = dice.contest(
                *sides,
                what=ct.get("what", ""),
            )
            roll_lines.append(f"contest ({a_id} vs {b_id}): {ct.get('what', '')} -> **{cres['outcome']}** (gap {cres['gap']})")
            for party, other in ((a_id, b_id), (b_id, a_id)):
                own_rolls.setdefault(party, []).append(roll_lines[-1])
                own_tries.setdefault(party, []).append({"kind": "contest", "what": ct.get("what"), "other": cast[other]["name"],
                                                        "outcome": {party: "ahead", other: "behind"}.get(cres["winner"], "even")})
        # Kept until it hears what came of it, in a meeting now or on its next turn: then its director is asked what it makes of that.
        for r_id in active_ids:
            if (any(o in WENT_AMISS for o in action_outcomes.get(r_id, []))
                    or any(t["kind"] == "contest" and t["outcome"] == "behind" for t in own_tries.get(r_id, []))):
                resident_state[r_id]["went_amiss"] = "try"

        # 2e. Piece 4 — Exchanges sub-loop (2+ participants, or group inquiry around a shared focus)
        exchange_summaries: list[str] = []
        round_exchanges_log: list[dict] = []
        rejected_judge_exchanges: list[dict] = []
        exchange_retreats: dict[str, list[str]] = {}
        seen_groups: set[tuple[str, ...]] = set()
        exchanges = []
        # Judge's focus ratings and accepted exchanges identify engagement this round.
        engaged = {}
        for interest in judgments.get("keen_on") or []:
            if interest.get("level") in ("yes", "somewhat") and interest.get("resident") in resident_state:
                engaged.setdefault(interest["happening"], set()).add(interest["resident"])
        for ex_req in judgments.get("exchanges") or []:
            participants, rejection = _judge_exchange_group(ex_req, resident_state)
            if rejection:
                rejected_judge_exchanges.append(rejection)
            if not participants:
                continue
            ex_place = resident_state[participants[0]]["place"]
            group_key = tuple(sorted(participants))
            if group_key in seen_groups:
                continue
            seen_groups.add(group_key)

            focus = (ex_req.get("focus") or "each other").strip()
            if any(reply.get("page") for reply in round_replies.values()):
                if _copies_private(focus, established_by_resident, round_notices, round_replies):
                    focus = "each other"
            engaged.setdefault(focus, set()).update(participants)
            exchanges.append((ex_req, participants, ex_place, focus))

        happening_effects = {
            h["name"]: roll_happening_turn(
                dice, h, places_toml, {resident_state[r]["place"] for r in engaged.get(h["name"], ())},
                previous=last_rolled_turns.get(h["name"]), round_num=round_num,
                shared_footprint=h["name"] in shared_happenings,
            )
            for h in active_happenings
        }
        happening_turns = {name: effect["turn"] for name, effect in happening_effects.items()}
        last_rolled_turns.update(happening_turns)

        for ex_req, participants, ex_place, focus in exchanges:
            exchange_counter += 1
            ex_id = f"ex{exchange_counter}"

            beats_by_resident: dict[str, list[dict]] = {p: [] for p in participants}
            ex_transcript_beats: list[dict] = []
            active_participants = list(participants)
            speaker_idx = 0
            speaker = active_participants[0]
            speaker_page = bool(round_replies[speaker].get("page"))
            speaker_action = round_replies[speaker].get("what_i_do") or ex_req.get("why", "")
            rounds_own_act = True   # until somebody answers: dice are told only with the act they were rolled for
            came_of_it: dict[str, Any] = {}   # who tried something, what came of it, and whether they have been told
            # Record initiator's opening action once (no duplicate "I responded:" lines!)
            if speaker_page:
                round_turn = next((t for t in reversed(resident_episode_transcripts.get(speaker, []))
                                   if t.get("turn_id") == f"round-{round_num}"), {})
                body = (round_turn.get("felt") or {}).get("how_my_body_shows_it")
                if body:
                    beats_by_resident[speaker].append({"i_began": body})
            else:
                beats_by_resident[speaker].append({"i_began": speaker_action})

            misread = None
            judged_bears = {b.get("resident"): b for b in ex_req.get("what_bears") or [] if isinstance(b, dict)}

            def meeting_roll(who: str, roll: str) -> dict[str, Any]:
                conds = _roll_conditions(resident_state[who])
                return {"conditions": conds, "applies": bearing_in_meeting(characters[who], roll, judged_bears.get(who), conds)}
            # One roll for the exchange, on the first gesture one of them makes; a coin says whose (tools/venus_misreading.py).
            # One whose sheet says `every_gesture`, or of whom the judge says so for this meeting, is rolled for each time it signals, besides.
            each_time = {p for p in active_participants if (characters[p].get("rolls") or {}).get("every_gesture") or (judged_bears.get(p) or {}).get("every_gesture") is True}
            rolled_beat = int(dice._pick("whose gesture is rolled", speaker, {"1": 1, "2": 1})) if max_exchange_beats > 1 else 1
            missed: dict[str, str] = {}   # whose gesture was not taken as it was meant, and by whom, until that one answers them
            sharing: dict[str, str] = {}   # who has just made a gesture meant to share a mystery, and what it was
            for beat_idx in range(1, max_exchange_beats + 1):
                if len(active_participants) < 2:
                    break
                listener_idx = (speaker_idx + 1) % len(active_participants)
                listener = active_participants[listener_idx]
                also_present_ids = [p for p in active_participants if p not in (speaker, listener)]
                also_present_names = [resident_state[p]["name"] for p in also_present_ids]

                rel_summary, learned_ways, known_well = _exchange_relationship(characters, speaker, listener)
                comm_roll, mystery = None, sharing.pop(speaker, None)
                rolled_now = beat_idx == rolled_beat or bool(mystery) or speaker in each_time
                if rolled_now:
                    comm_roll = dice.signal(speaker, listener, known_well=known_well, **meeting_roll(speaker, "being_understood"),
                                            what=f"non-verbal signal to {listener}", mystery=mystery)
                    misread = vmis.choose(dice, comm_roll, characters, speaker, listener, (resident_state[listener].get("seen_doing") or {}).get(speaker),
                                          answered=beat_idx > 1)
                    if misread:
                        if not (round_replies[speaker].get("page") if beat_idx == 1 else speaker_page):
                            misread["what_was_meant"] = speaker_action
                    # One left sure that it landed has nothing to wonder about.
                    if comm_roll.natural_1 or misread and not misread["sure_it_landed"]:
                        missed[speaker] = listener
                sits = None   # how a gesture that came across sits with whoever took it in
                came_across = bool(mystery and not misread and not comm_roll.natural_1)
                if came_across and comm_roll.outcome in vmys.WHOLE_ON:
                    mystery = vmys.whole(resident_state[speaker].get("vision"), [c["name"] for c in cast.values()]) or mystery
                if comm_roll and not misread and not comm_roll.natural_1 and not came_across:
                    sits = vmom.roll(dice, listener, "read", characters[listener], cards_used.setdefault(listener, {}),
                                     vmom.kinds("read", gathers=vctx._gathers(characters[listener])))
                # The record keeps the roll. The Narrator is told how the gesture reaches them, never that it was unclear.
                comm_summary = format_roll_for_narrator(comm_roll) if comm_roll else "no roll: the exchange goes on"
                how = vmis.narrators_line(misread, speaker, opening=rolled_now, outcome=comm_roll.outcome if comm_roll else None)
                # A page is private, so what was really done has to come from the Narrator, for the world's record.
                keeps_the_act = writing_loop and how == "effect_without_a_cause"

                brushed = (characters[speaker].get("self") or {}).get("brushed")
                # A gesture that goes astray is not how a creature first gets described: the next one that comes across is.
                first_meeting = not misread and not has_met(listener, speaker)
                ex_med_data = {
                    "first_meeting": first_meeting,
                    "place": ex_place,
                    "speaker": speaker,
                    "speaker_name": resident_state[speaker]["name"],
                    "listener": listener,
                    "listener_name": resident_state[listener]["name"],
                    "also_present": also_present_names,
                    "focus": focus,
                    "relationship_summary": rel_summary,
                    "learned_ways": learned_ways,
                    "how_it_reaches_them": vctx.block_text_line(f"misreading.{how}" + ("_kept" if keeps_the_act else ""), speaker=vctx.display_name(resident_state[speaker]["name"]),
                                                                listener=vctx.display_name(resident_state[listener]["name"]),
                                                                normal=(misread or {}).get("normal_for_me", "").rstrip(".")),
                    "could_be_brushed": brushed,
                    "sender_unknown": how == "effect_without_a_cause",
                    "speaker_action": speaker_action,
                    "speaker_rolls": own_rolls.get(speaker, []) if rounds_own_act else [],
                    "place_view": {"call": "exchange", "here": {speaker: ex_place, listener: ex_place},
                                   "found": found_for((speaker, listener), active_happenings),
                                   "here_words": {r: own_words(movements[r], arrived=True) for r in (speaker, listener)}},
                }
                if writing_loop:
                    tried = own_tries.get(speaker, []) if rounds_own_act else []
                    ex_med_data.update(
                        listener_night=vtw.night(resident_state[listener], characters[listener]), stranger=not has_met(listener, speaker),
                        saw_them=rounds_own_act and listener in resident_state[speaker].get("saw_act", ()),
                        answering=bool(ex_transcript_beats) and ex_transcript_beats[-1]["speaker"] == listener and ex_transcript_beats[-1]["listener"] == speaker,
                        tried=tried, came_of_it=not came_of_it and any(roll["kind"] != "hold" for roll in tried), goes_astray=how in vmis.NARRATED)
                med_p = vctx.assemble_context("narrator.meeting" if writing_loop else "narrator.exchange", **ctx_paths, active_residents=active_ids, divination=div, narrator_data=ex_med_data)
                med_res = caller(
                    f"narrator.exchange.{ex_id}.b{beat_idx}",
                    [narrator_base_msg, {"role": "user", "content": med_p.verbatim.strip()}],
                    exchange_mediation_schema([*(["already_over"] if ex_med_data.get("answering") or ex_med_data.get("saw_them") else []), *(["what_came_of_it"] if ex_med_data.get("came_of_it") else []),
                                               *([vmis.ANSWERED_FIRST[how]] if how in vmis.ANSWERED_FIRST else []), *([vmis.ANSWERED_FIRST["details_without_the_whole"]] if keeps_the_act else [])], brushed, writing_loop and how != "effect_without_a_cause"),
                )
                settled = {key: med_res["parsed"][key].strip() for key in ("already_over", "what_came_of_it") if _usable_text(med_res["parsed"], key)}
                if "what_came_of_it" in settled:   # only ever told to the one whose act it was
                    settled["what_came_of_it"] = let_through(speaker, settled["what_came_of_it"])
                    came_of_it = {"who": speaker, "text": settled["what_came_of_it"], "told": False}
                    if not beats_by_resident[speaker]:
                        beats_by_resident[speaker].append({})
                    beats_by_resident[speaker][0]["came_of_it"] = came_of_it["text"]
                med = resting.fields(med_res["parsed"], "what_they_did")
                if vcast.knows_only_the_deep(listener):
                    med = vreach.withhold_topside(med, topside_cues)
                mechanic = misread["mechanic"] if misread and rolled_now else None
                if mechanic == "the_body_says_something_extra" and _usable_text(med, "what_slips_out"):
                    # The listener sees it with the rest. Whoever let it slip is never told; the record keeps it.
                    misread["what_slipped_out"] = med["what_slips_out"].strip()
                    med = {**med, "what_they_did": f"{med['what_they_did'].strip()} {misread['what_slipped_out']}"}
                if mechanic in ("details_without_the_whole", "effect_without_a_cause") and _usable_text(med, "the_plain_main_thing"):
                    misread["what_was_held_back"] = med["the_plain_main_thing"].strip()
                if first_meeting:
                    met_tonight.add((listener, speaker))
                what_happened = med["what_they_did"]
                if mechanic == "what_is_normal_for_me" and _usable_text(med, "what_catches_them"):
                    # Only the piece it would judge by reaches it. The whole gesture stays with the record and anyone looking on.
                    med = {**med, "what_they_did": med["what_catches_them"].strip()}
                if mechanic == "the_wrong_moment":
                    med = {**med, "what_they_did": misread["given_instead"], "triggers_holding": False}
                if speaker_page:
                    previous_turn = next((t for t in reversed(resident_episode_transcripts.get(speaker, []))
                                          if t.get("page")), {})
                    feeling = (previous_turn.get("felt") or {}).get("how_it_feels_in_me", "")
                    if _shared_spans(feeling) & _shared_spans(med.get("what_they_did", "")):
                        feeling_visible_overlaps.append({"round": round_num, "resident": speaker, "kind": "what_they_did", "text": med["what_they_did"], "feeling": feeling})
                if mechanic == "busy_so_it_is_missed":
                    # It really happened, and nobody who was busy is told. The record and the Storyteller keep it.
                    ex_transcript_beats.append({
                        "beat": beat_idx, "speaker": speaker, "listener": listener, "also_present": also_present_ids, "comm": comm_summary,
                        "what_they_did": what_happened, "how_it_landed": med["how_it_landed"], "triggers_holding": False, "misread": misread, **settled,
                        **({"mystery": {"text": mystery, "came_across": False}} if mystery else {}),
                        "listener_reply": {"how_i_read_it": "", "what_i_do": "", "pulling_away": False}})
                    for obs in also_present_ids:
                        seen = {"other_did": f"{resident_state[speaker]['name']} toward {resident_state[listener]['name']}: {what_happened}"}
                        beats_by_resident[obs].append(vreach.withhold_topside(seen, topside_cues) if vcast.knows_only_the_deep(obs) else seen)
                    break

                # Optional Holding check on listener if gesture was startling. A speaker's natural 1
                # is a harmless comic mishap (S-1): it never becomes the listener's holding roll.
                ex_holding = None
                holding_ignored = exchange_holding_ignored(med, comm_roll)
                if med.get("triggers_holding") and not holding_ignored:
                    hr = dice.hold(listener, **meeting_roll(listener, "startled"), what=f"startled by {speaker}")
                    if hr.outcome == "reaction":
                        ex_holding = {
                            "reaction": vctx.block_text_line("holding.exchange_reaction", speaker=resident_state[speaker]["name"]),
                            "touched": med.get("holding_touched") or "your nerve",
                        }

                # What the one who was touched knows of it: something met one part, and then was gone.
                if med.get("triggers_holding") and not holding_ignored and (part := med.get("what_was_brushed")) in (brushed or []):
                    candidate_memories.append({
                        "id": f"ep{episode_num:03d}-{ex_id}-b{beat_idx}-brushed-{speaker}", "episode": episode_num, "kind": "perceived",
                        "perspective": speaker, "visible_to": [speaker], "places": [p for p in [tu.on_map(ex_place)] if p], "characters": [speaker],
                        "tags": [vvoice.BRUSHED, vvoice.part_tag(part)],
                        "text": vctx.block_text_line("part_memory.brushed", ctx_paths.get("prompts_dir"), part=part,
                                                     place=_subjective_place(characters[speaker], ex_place, resident_state[speaker].get("somewhere")))})

                # Listener responds via resident.exchange
                lst = resident_state[listener]
                body_did = None
                if mechanic == "body_first" and _usable_text(med, "first_instant"):
                    body_did = body_answers(listener, med["first_instant"], f"exchange.{ex_id}.b{beat_idx}.first")
                    if body_did:
                        misread["body_did"], misread["first_instant"] = body_did, med["first_instant"].strip()
                hears_of_it = came_of_it.get("who") == listener and not came_of_it["told"]
                came_of_it.update({"told": True} if hears_of_it else {})
                ex_turn_data = {
                    "came_of_it": came_of_it["text"] if hears_of_it else None,
                    "place": ex_place,
                    "with_who": None if misread and misread["mechanic"] == "effect_without_a_cause" and listener == misread["listener"] else resident_state[speaker]["name"],
                    "normal_for_me": misread.get("normal_for_me") if mechanic else None,
                    "sits": sits["line"] if sits else None,
                    "mystery": mystery if came_across else None,
                    "wondered_already": any(b["listener"] == listener for b in ex_transcript_beats),
                    "also_present": also_present_names,
                    "focus": focus,
                    "active_happenings": active_happenings,
                    "continuing_views": _active_continuing_views_at_contact(listener, continuing_views),
                    "what_they_did": med["what_they_did"],
                    "holding_reaction": ex_holding,
                    "body_did": body_did,
                }
                mem_ex = recall_for(listener, ex_place, [speaker, *also_present_ids], [med["what_they_did"]])
                common_l = dict(**ctx_paths, resident_id=listener, mood=lst["mood"], conditions=lst["conditions"],
                                divination=div, topside_cues=topside_cues)
                card = new_card(listener, round_num, meeting=True)
                how_sure(listener, card, mechanic)
                venus_may_reach(listener, card)
                if lst.get("vision") and not lst.get("has_shared"):   # only a vision gives it something to share, once a night
                    vvoice.meaning_box(card, characters[listener])
                # Asked at the first answer it can set beside what it meant. It is never told what the other took it for.
                amiss = "gesture" if missed.get(listener) == speaker else lst.get("went_amiss") if hears_of_it else None
                if amiss == "gesture":
                    missed.pop(listener)
                if hears_of_it:
                    lst.pop("went_amiss", None)
                own = vvoice.boxes(characters[listener], "exchange", card)
                turn = dict(context_name="resident.exchange", **common_l, card=card, exchange_data=ex_turn_data, memory_result=mem_ex)
                ex_p = vctx.assemble_context(**turn)
                lst["messages"].append({"role": "user", "content": ex_p.verbatim.strip()})
                l_res = in_its_own_way(listener, f"exchange.{ex_id}.b{beat_idx}", turn, own,
                                       vvoice.with_boxes(vn.exchange_schema(), own, card, without=vvoice.unasked(ex_turn_data)),
                                       # An older gesture given in its place came in a way of its own.
                                       how_it_unfolds=[med["how_it_unfolds"].strip()] if _usable_text(med, "how_it_unfolds") and mechanic != "the_wrong_moment" else [],
                                       amiss=amiss)
                l_sent, l_reply = l_res["parsed"], vvoice.settle(l_res["parsed"], own, card)
                if isinstance(l_reply, dict) and l_reply.get("page"):
                    private_page_replies.setdefault(listener, []).append(copy.deepcopy(l_reply))
                means_to_share = vvoice.shares_a_mystery(card, l_sent)
                taken = None
                if not (_usable_text(l_reply, "what_i_do") and isinstance(l_reply.get("pulling_away"), bool)):
                    # The moment closes here; Resolve tells the others what they could see of it.
                    taken = take_it_up(listener, stage=f"exchange.{ex_id}.b{beat_idx}", round_num=round_num, sent=_as_sent(l_res))
                    movements[listener] = {**movements[listener], "kind": "taken_up", "place": taken["place"], "step_target": None}
                    taken_notes[listener] = taken_notes[listener] + taken_up_note(listener, taken)
                    kept = l_reply if isinstance(l_reply, dict) else {}
                    l_reply = {"how_i_read_it": kept["how_i_read_it"] if _usable_text(kept, "how_i_read_it") else "",
                               "what_i_do": "", "pulling_away": True, **({"page": True} if kept.get("page") else {})}
                if body_did:   # its own words, for its story
                    l_reply["own_boxes"] = [{"key": "my_body_did", "kind": "action", "text": body_did, "place": "before_notices", "on_page": True},
                                            *(l_reply.get("own_boxes") or [])]
                l_reply = let_through(listener, l_reply, vision=bool(card.get("vision")))
                record_resident_turn(listener, f"exchange-{ex_id}-beat-{beat_idx}", "exchange", (lst.get("page_input") if l_reply.get("page") else ex_p.verbatim.strip()), l_reply, mem_ex, card=card, felt=vvoice.felt_parts(l_sent) if l_reply.get("why") else None)
                lst["messages"].append(own_words_message(listener, l_sent, l_reply, vision=bool(card.get("vision"))))
                keep_feeling(listener, l_sent, l_reply)
                # Asked only once it has chosen to share one, and only when somebody is still there to meet the gesture.
                if means_to_share and beat_idx < max_exchange_beats and not l_reply.get("pulling_away"):
                    if told := what_it_knows(listener, f"exchange.{ex_id}.b{beat_idx}.mystery"):
                        sharing[listener] = told
                        lst["has_shared"] = True

                beats_by_resident[listener].append({
                    "other_did": f"{resident_state[speaker]['name']}: {med['what_they_did']}" if len(participants) > 2 and ex_turn_data["with_who"] else med["what_they_did"],
                    "i_read": l_reply.get("how_i_read_it", ""),
                    "i_wondered": l_reply.get("wondered_on_page", ""),
                    "i_did": (l_sent.get("how_my_body_shows_it", "") if l_reply.get("page") else " ".join(x for x in (body_did, l_reply["what_i_do"]) if x)),
                })
                for obs in also_present_ids:
                    observed = {
                        "other_did": f"{resident_state[speaker]['name']} toward {resident_state[listener]['name']}: {what_happened}",
                    }
                    beats_by_resident[obs].append(vreach.withhold_topside(observed, topside_cues)
                                                  if vcast.knows_only_the_deep(obs) else observed)
                ex_transcript_beats.append({
                    "beat": beat_idx,
                    "speaker": speaker,
                    "listener": listener,
                    "also_present": also_present_ids,
                    "comm": comm_summary,
                    "what_they_did": med["what_they_did"],
                    "how_it_landed": med["how_it_landed"],
                    **({"misread": misread, "what_happened": what_happened} if mechanic else {}),
                    **settled,
                    **({"told_first": came_of_it["text"]} if hears_of_it else {}),
                    **({"kind_of_moment": sits["kind"]} if sits else {}),
                    **({"mystery": {"text": mystery, "came_across": came_across}} if mystery else {}),
                    "triggers_holding": bool(med.get("triggers_holding")),
                    **({"holding_ignored": holding_ignored} if holding_ignored else {}),
                    "listener_reply": l_reply,
                })
                if verbose:
                    print(f"    [Exchange {ex_id} beat {beat_idx}] {speaker} -> {listener} "
                          f"(pulling_away={l_reply['pulling_away']}) ({med_res['seconds']}+{l_res['seconds']}s)")

                if l_reply.get("pulling_away"):
                    if not taken:
                        exchange_retreats.setdefault(ex_place, []).append(
                            f"{resident_state[listener]['name']} pulled away and broke off the exchange at {ex_place}."
                        )
                    active_participants.pop(listener_idx)
                    if len(active_participants) < 2:
                        break
                    # Keep speaker index valid after removing listener; speaker continues to next remaining participant
                    speaker_idx = active_participants.index(speaker)
                else:
                    speaker, rounds_own_act = listener, False
                    speaker_page = bool(l_reply.get("page"))
                    speaker_idx = listener_idx
                    speaker_action = " ".join(x for x in (body_did, l_reply["what_i_do"]) if x)

            # Save per-resident exchange memory records
            for participant in participants:
                others = [p for p in participants if p != participant]
                if beats_by_resident[participant]:
                    candidate_memories.append(vm.exchange_record(
                        episode_num, participant,
                        exchange_id=ex_id, place=ex_place, with_who=others,
                        beats=beats_by_resident[participant],
                        words=vctx.load_block_text()["gathers"]["meeting_memory"] if vctx._gathers(characters[participant]) else None,
                    ))

            for who in missed:   # the meeting was over before anything came back, or nobody noticed at all: asked on its next turn
                resident_state[who]["went_amiss"] = "gesture"

            def what_came(beat: dict) -> str:
                """What came of a try, in its own place among what happened."""
                if not beat.get("what_came_of_it"):
                    return ""
                say = lambda key, **v: vctx.block_text_line(f"meeting.{key}", ctx_paths.get("prompts_dir"), **v)
                untold = "" if came_of_it["told"] else say("settled_untold", speaker=vctx.display_name(resident_state[beat["speaker"]]["name"])) + " "
                return say("settled", text=beat["what_came_of_it"]) + " " + untold

            beat_notes = []
            for b in ex_transcript_beats:
                lr = b["listener_reply"]
                end_tag = " [pulled away / left the exchange — describe their visible retreat in room_events for anyone still here]" if lr.get("pulling_away") else ""
                beat_notes.append(
                    f"beat {b['beat']}: {b['speaker']}->{b['listener']}, as it met {b['listener']} (any \"you\" in it is {b['listener']}'s body): "
                    f"({b.get('what_happened', b['what_they_did'])}) {what_came(b)}"
                    f"=> {b['listener']} responded: {lr.get('what_i_do', '')}{end_tag}"
                )
            focus_tag = f" [focus: {focus}]" if focus and focus.lower() != "each other" else ""
            exchange_summaries.append(
                f"{ex_id} at {ex_place} among {', '.join(participants)}{focus_tag} ({len(ex_transcript_beats)} beat(s)): "
                + "; ".join(beat_notes)
            )
            round_exchanges_log.append({
                "id": ex_id,
                "place": ex_place,
                "participants": list(participants),
                "focus": focus,
                "beats": ex_transcript_beats,
            })

        # 2f. Narrator Step C — Resolve round
        scene_places = {r: resident_state[r]["place"] for r in active_ids}
        scene_ids, scene_texts = [], []
        scene_ledger = vchron.load_ledger(story_dir)
        entries = (scene_ledger.get("world_state") or {}).get("world_entries") or []
        world_episodes = ((scene_ledger.get("continuity") or {}).get("world") or {}).get("episodes") or []
        for entry in entries:
            rendered = vchron.render_world_entries_prose(
                [entry], places_toml, audience="narrator", active_places=scene_places.values(),
                resident_places=scene_places, resident_names={r: cast[r]["name"] for r in active_ids},
                world_episodes=world_episodes,
            )
            if rendered:
                scene_ids.append(entry["id"])
                scene_texts.append(rendered)
        scene_world_entries = {"ids": scene_ids, "text": "\n\n".join(scene_texts)}
        resolve_data = {
            "round_num": round_num,
            "max_rounds": max_rounds,
            "residents": {
                r: {
                    "place": narrator_place(r),
                    "conditions": resident_state[r]["conditions"],
                    "reply": {k: v for k, v in round_replies[r].items() if k != "page"},
                    "movement": movements[r]["narrator_line"],
                    "taken_up": taken_notes[r],
                    "established": established_by_resident[r],
                }
                for r in active_ids
            },
            "roll_lines": roll_lines,
            "exchange_summaries": exchange_summaries,
            "happening_turns": happening_turns,
            "happening_turn_effects": happening_effects,
            "scene_world_entries": scene_world_entries,
            "place_view": {"call": "resolve", "here": scene_places, "found": found_for(scene_places, active_happenings),
                           "toward": {r: movements[r].get("step_target") for r in active_ids},
                           "here_words": {r: own_words(movements[r], arrived=True) for r in active_ids},
                           "toward_words": {r: own_words(movements[r], arrived=False) for r in active_ids}},
        }
        res_p = vctx.assemble_context("narrator.resolve", **ctx_paths, active_residents=active_ids, divination=div, narrator_data=resolve_data)
        resolve_messages = [narrator_base_msg, {"role": "user", "content": res_p.verbatim.strip()}]
        if out_dir:
            (out_dir / f"narrator-resolve-r{round_num}-input.txt").write_text(vc.model_input_text(resolve_messages), encoding="utf-8")
        round_resolve_schema = resolve_schema(
            active_ids, all_places, [h["name"] for h in active_happenings], perspective_mode,
            [r for r in active_ids if any((r, h["id"]) in encountered for h in active_happenings)],
            reaches=reaches, somewhere_else=any(resident_state[r]["place"] == tu.SOMEWHERE_ELSE for r in active_ids))
        res_call = caller(f"narrator.resolve.r{round_num}", resolve_messages, round_resolve_schema)
        resolved = copy.deepcopy(res_call["parsed"])
        for update in resolved.get("happening_updates") or []:
            effect = happening_effects.get(update.get("name"), {})
            cues = [cue for cue in update.get("sensed_by_place") or [] if isinstance(cue, dict)
                    and cue.get("from") in effect.get("places", ())]
            topside_cues.update(vreach.topside_sensing(cues, places_toml, deep_place))
        for key in ("resident_happening_views", "outcomes"):
            if key in resolved:
                resolved[key] = [vreach.withhold_topside(item, topside_cues)
                                 if isinstance(item, dict) and vcast.knows_only_the_deep(item.get("resident"))
                                 else item for item in resolved[key] or []]
        if "room_events" in resolved:
            resolved["room_events"] = [vreach.withhold_topside(item, topside_cues) if item.get("place") == deep_place
                                       else item for item in resolved["room_events"] or []]
        public_texts = [[h.get("what_begins"), h.get("how_it_can_be_sensed")] for h in active_happenings]
        public_texts += [n.get("source_text") for ns in round_notices.values() for n in ns if isinstance(n, dict)]
        if any(reply.get("page") for reply in round_replies.values()):
            public_texts += [o.get("visible_activity") for o in resolved.get("outcomes") or []]
            public_texts += [b.get("what_they_did") for ex in round_exchanges_log for b in ex.get("beats") or []]
        if writing_loop:
            for outcome in resolved.get("outcomes") or []:
                resident = outcome.get("resident")
                turn = next((t for t in reversed(resident_episode_transcripts.get(resident, []))
                             if t.get("turn_id") == f"round-{round_num}" and t.get("page")), {})
                feeling = (turn.get("felt") or {}).get("how_it_feels_in_me", "")
                if _shared_spans(feeling) & _shared_spans(outcome.get("visible_activity", "")):
                    feeling_visible_overlaps.append({"round": round_num, "resident": resident, "kind": "visible_activity", "text": outcome["visible_activity"], "feeling": feeling})
        withheld_shared_cues = _withhold_private_shared_cues(resolved, {r: {**record, "page_replies": private_page_replies.get(r, [])} for r, record in established_by_resident.items()} if private_page_replies else established_by_resident, round_notices, round_replies, public=public_texts)
        if verbose:
            print(f"  [Narrator Resolve] ({res_call['seconds']}s): settled={resolved['episode_settled']} — {resolved['settled_reason']}")

        rejected_views = []
        if perspective_mode == "multinatural":
            accepted_views, rejected_views = _apply_happening_views(resolved.get("resident_happening_views", []), continuing_views, active_ids, active_happenings, encountered)
            resolved["resident_happening_views"] = accepted_views
        else:
            resolved.pop("resident_happening_views", None)

        # Collect visible room_events for next round and end-of-episode journals
        next_room_events: dict[str, list[str]] = {}
        for ev in resolved.get("room_events") or []:
            pl = ev.get("place")
            txt = (ev.get("event") or "").strip()
            if pl and txt:
                next_room_events.setdefault(pl, []).append(txt)
        for pl, retreats in exchange_retreats.items():
            if not next_room_events.get(pl):
                next_room_events.setdefault(pl, []).extend(retreats)
        room_events_by_place = next_room_events

        # A reaction stands if any of the resident's holding rolls this round failed;
        # it is dropped only when every holding roll they made held.
        failed_residents = {h["resident"] for h in holding_results if h["outcome"] == "reaction"}

        # Brief 24 §3: a step is held back only by a failed action roll, a failed Holding roll, or
        # an exchange the resident stayed in to its end. Any other resident with a step this round
        # whose new_place came back as where they already were is caught: Resolve is asked once
        # more for them, then the Narrator takes it up.
        pulled_away = {b["listener"] for ex in round_exchanges_log for b in ex["beats"]
                       if (b.get("listener_reply") or {}).get("pulling_away")}
        step_blocked = ({r for r, outs in action_outcomes.items() if any(o in journeys.BLOCKING_ROLL_OUTCOMES for o in outs)}
                        | failed_residents
                        | ({p for ex in round_exchanges_log for p in ex["participants"]} - pulled_away))
        missed_move_retries: list[dict] = []
        for r_id in active_ids:
            mv = movements[r_id]
            target, here = mv.get("step_target"), resident_state[r_id]["place"]
            out_idx = next((i for i, o in enumerate(resolved.get("outcomes") or [])
                            if isinstance(o, dict) and o.get("resident") == r_id), None)
            if not target or r_id in step_blocked or out_idx is None or resolved["outcomes"][out_idx].get("new_place") != here:
                continue
            retry_messages = [*resolve_messages,
                              {"role": "assistant", "content": json.dumps(res_call["parsed"], ensure_ascii=False, indent=1)},
                              {"role": "user", "content": journey_line(
                                  "missed_carried_retry" if mv.get("carried") else "missed_move_retry", name=resident_state[r_id]["name"], resident=r_id,
                                  step_target=target, destination=mv.get("destination") or target, place=here)}]
            if out_dir:
                (out_dir / f"narrator-resolve-r{round_num}-missed-move-{r_id}-input.txt").write_text(
                    vc.model_input_text(retry_messages), encoding="utf-8")
            # Only this resident's entry is used, so only it is asked for.
            one = copy.deepcopy(round_resolve_schema["properties"]["outcomes"])
            one["items"]["properties"]["resident"]["enum"] = [r_id]
            one.update(minItems=1, maxItems=1)
            retry_call = caller(f"narrator.resolve.r{round_num}.missed_move.{r_id}", retry_messages,
                                {"type": "object", "properties": {"outcomes": one}, "required": ["outcomes"]})
            retried = next((o for o in ((retry_call.get("parsed") or {}).get("outcomes") or [])
                            if isinstance(o, dict) and o.get("resident") == r_id), None)
            entry = {"resident": r_id, "place": here, "step_target": target,
                     "retry_new_place": (retried or {}).get("new_place"), "retry_reply": retry_call.get("parsed")}
            if retried and retried.get("new_place") == target and isinstance(retried.get("outcome"), str):
                if vcast.knows_only_the_deep(r_id):
                    retried = vreach.withhold_topside(retried, topside_cues)
                resolved["outcomes"][out_idx] = copy.deepcopy(retried)
                entry["moved"] = True
            else:
                # Twice the step did not land: what it sent goes to the Narrator to take up.
                settled = resolved["outcomes"][out_idx]
                t = take_it_up(r_id, stage=f"step{round_num}", round_num=round_num, sent=round_replies[r_id], landed=target,
                               words=(round_replies[r_id].get("move_to") or (mv.get("journey_before") or {}).get("words"))
                               if target == mv.get("destination") else None,
                               earlier=[{k: o.get(k) for k in ("new_place", "outcome")} for o in (settled, retried) if o])
                entry.update(moved=t["place"] == target, taken_up=t["place"])
                movements[r_id] = {**mv, "kind": "taken_up", "place": t["place"]}
                if not t.get("unusable"):
                    entry["outcome_replaced"] = settled.get("outcome")
                    settled["outcome"] = t["what_comes_of_it"]
                    if t["place"] != here:
                        settled["visible_activity"] = ""  # it was written for the place they have now left
            missed_move_retries.append(entry)
            if verbose:
                print(f"  [Missed move] {resident_state[r_id]['name']} -> {target}: "
                      + (f"taken up, now at {entry['taken_up']}" if "taken_up" in entry else "moved on the retry"))

        # Apply outcomes to resident_state. A local model's slip in one item is kept on record
        # (rejected_outcome_items) and not applied; it never ends the episode.
        rejected_outcome_items: list[dict] = []
        movement_corrections: list[dict] = []
        told_once: dict[str, dict] = {}
        held_residents = {h["resident"] for h in holding_results if h["outcome"] == "held"} - failed_residents
        for out in resolved.get("outcomes") or []:
            r_id = out.get("resident")
            if r_id in held_residents and out.get("holding_reaction"):
                rejected_outcome_items.append({"resident": r_id, "holding_reaction": out["holding_reaction"], "reason": "holding roll held"})
                out["holding_reaction"] = None
            elif r_id not in failed_residents and out.get("holding_reaction"):
                # A reaction needs a failed holding roll this round; one written without any roll is not shown.
                rejected_outcome_items.append({"resident": r_id, "holding_reaction": out["holding_reaction"], "reason": "no holding roll this round"})
                out["holding_reaction"] = None
            if r_id not in resident_state or not isinstance(out.get("outcome"), str):
                rejected_outcome_items.append({"item": out, "reason": "unknown resident or missing outcome"})
                continue
            st = resident_state[r_id]
            set_out_from = st["place"]
            destination = out.get("new_place")
            mv = movements[r_id]
            target = mv.get("step_target")
            if mv["kind"] == "taken_up":
                # Already told, and already there.
                if destination != mv["place"] and not mv.get("step_target"):
                    movement_corrections.append({"resident": r_id, "new_place": destination, "corrected_to": mv["place"], "kind": mv["kind"]})
                destination = mv["place"]
            elif target and destination not in (st["place"], target):
                # Brief 24 §3: a stray landing goes to the step when nothing held it back, else stays.
                fixed = st["place"] if r_id in step_blocked else target
                movement_corrections.append({"resident": r_id, "new_place": destination, "corrected_to": fixed,
                                             "step_target": target, "step_blocked": r_id in step_blocked})
                destination = fixed
            elif not target and (mv["kind"] == "linger" or tu.SOMEWHERE_ELSE in (st["place"], destination)) \
                    and destination != st["place"]:
                # Nobody is put off the map by an outcome, and nobody drifts back onto it without setting out.
                movement_corrections.append({"resident": r_id, "new_place": destination, "corrected_to": st["place"],
                                             "kind": mv["kind"]})
                destination = st["place"]
            elif not target and (destination not in all_places or (destination != st["place"] and destination not in (places_toml.get(st["place"], {}).get("neighbours") or []))):
                rejected_outcome_items.append({"resident": r_id, "new_place": destination,
                                               "reason": "move to an unknown or non-neighbouring place; resident stays put"})
                destination = st["place"]
            out["new_place"] = destination
            # A round's wander that arrives somewhere the resident did not know (not a place merely passed
            # through on a journey) is an arrival like an Opening's: kept on its map, unnamed at first.
            led_by = mv["tried"] if mv.get("navigation") else (mv.get("journey_before") or {}).get("words")
            if mv.get("carried"):   # it set out with no words of its own, so what drifts from that place stands for them
                led_by = next(iter((places_toml.get(destination) or {}).get("wandering_hints") or []), None)
            found = bool(led_by) and destination == mv.get("destination") and navigation.is_new_to(
                characters[r_id], places_toml, destination, st["place"], st["opening_origin"])
            st["place"] = out["new_place"]
            if st["place"] != tu.SOMEWHERE_ELSE:
                st["somewhere"] = None
            if found:
                keep_wandered_place(r_id, led_by)
                st["wander_arrival_round"] = round_num + 1
            # A doorway its own words have already been through is not told again. One the Narrator took up is left alone:
            # its words were answered there.
            if mv["kind"] != "taken_up" and (once := doorway.told_once(
                    caller, resident=r_id, name=vctx.display_name(cast[r_id]["name"]), before=set_out_from, now=st["place"], outcome=out["outcome"], round_num=round_num,
                    did=doorway.words_that_stand(r_id, round_replies[r_id], round_exchanges_log, any(o in journeys.BLOCKING_ROLL_OUTCOMES for o in action_outcomes.get(r_id, []))))):
                told_once[r_id] = once
                out["outcome"] = once["outcome"]
            out.update(resting.fields(out, "outcome", "visible_activity", "holding_reaction"))
            st["last_outcome"] = out["outcome"]
            st.pop("wander_direction", None)
            st["visible_activity"] = out.get("visible_activity") or ""
            if round_replies[r_id].get("page"):
                st["last_doing"] = st["visible_activity"]
            st["holding_reaction"] = out.get("holding_reaction")
            resident_episode_transcripts.setdefault(r_id, []).append({
                "turn_id": f"round-{round_num}-outcome", "kind": "outcome",
                "outcome": out["outcome"],
            })
            # Condition updates
            existing_names = {c["name"] for c in st["conditions"]}
            existing_ids = {c.get("id") for c in st["conditions"]}
            for idx, added in enumerate(out.get("conditions_add") or [], 1):
                added = _in_its_own_words(added, [c.get("frame") for r, other in resident_state.items() if r != r_id for c in other["conditions"]])
                added = resting.fields(_with_standing_condition(added, cond_defs, narrator_standing), "frame")
                problem = None
                if not isinstance(added, dict) or not isinstance(added.get("name"), str) or not added["name"].strip() or not isinstance(added.get("frame"), str) or not added["frame"].strip():
                    problem = "name and frame are required"
                elif not any(isinstance(added.get(key), str) and added[key].strip() for key in ("good_at", "poor_at")):
                    problem = "a good-at or poor-at is required"
                elif type(added.get("future_episodes")) is not int or added["future_episodes"] < 0:
                    problem = "invalid duration"
                elif added["name"] in existing_names:
                    problem = "duplicate active condition"
                if problem:
                    rejected_outcome_items.append({"resident": r_id, "condition_add": added, "reason": problem})
                    continue
                condition = {key: added.get(key) for key in ("name", "frame", "good_at", "poor_at", "future_episodes")}
                condition.update({"id": f"condition-{r_id}-{episode_num:03d}-{round_num:02d}-{idx:02d}", "_carried": False})
                st["conditions"].append(condition)
                existing_names.add(added["name"])
            to_clear = {c for c in out.get("conditions_clear") or [] if isinstance(c, str)}
            if to_clear - existing_ids:
                rejected_outcome_items.append({"resident": r_id, "conditions_clear": sorted(to_clear - existing_ids), "reason": "unknown condition ID"})
                to_clear &= existing_ids
            # Conditions carried in from earlier episodes last until their count runs out;
            # the narrator may clear only conditions added during this episode.
            carried = {c.get("id") for c in st["conditions"] if c.get("_carried")} & to_clear
            if carried:
                rejected_outcome_items.append({"resident": r_id, "conditions_clear": sorted(carried), "reason": "carried in from an earlier episode"})
                to_clear -= carried
            if to_clear:
                st["conditions"] = [c for c in st["conditions"] if c.get("id") not in to_clear]

        # Brief 24 §3: each journey moves one place along, ends on arrival, or keeps its next step.
        for r_id in active_ids:
            mv = movements[r_id]
            if resident_state[r_id].get("journey") and mv.get("step_target"):
                resident_state[r_id]["journey"], mv["journey_progress"] = journeys.advance(
                    resident_state[r_id]["journey"], resident_state[r_id]["place"])
            mv["ended_at"] = resident_state[r_id]["place"]
            mv["journey_after"] = copy.deepcopy(resident_state[r_id].get("journey"))
        travelling = [r for r in active_ids if resident_state[r].get("journey")]
        settled_held_for_journeys = []
        if resolved.get("episode_settled") and travelling and round_num < max_rounds:
            settled_held_for_journeys = travelling
            resolved["episode_settled"] = False

        missing_holding_reactions = [
            {"resident": h["resident"], "touched": h["touched"]}
            for h in holding_results if h["outcome"] == "reaction"
            and not any(o.get("resident") == h["resident"] and o.get("holding_reaction")
                        for o in resolved.get("outcomes") or [])
        ]

        updates, rejected_updates, duplicate_updates = enforce_happening_updates(
            active_happenings, resolved.get("happening_updates") or [], happening_effects, happening_origins, sensing_history,
        )
        for update in updates:
            sensing_history[update["name"]].update({sense["from"]: sense for sense in update["sensed_by_place"]})
        resolved["happening_updates"] = updates
        active_happenings = [
            {**h, "how_it_can_be_sensed": update["sensed_by_place"], "edge_only": update["edge_only"]}
            for h, update in zip(active_happenings, updates) if update["still_active"]
        ]

        rounds_log.append({
            "round": round_num,
            **({"taken_up": rows} if (rows := [t for t in taken_up if t["round"] == round_num]) else {}),
            "established_by_resident": established_by_resident,
            "scene_world_entries": scene_world_entries,
            "places_perceived": {r: _subjective_place(characters[r], resident_state[r]["place"])
                                 for r in active_ids},
            "catching": round_catch_details,
            "notices": round_notices,
            "resident_replies": round_replies,
            "judgments": judgments,
            "roll_lines": roll_lines,
            "exchanges": round_exchanges_log,
            "rejected_judge_exchanges": rejected_judge_exchanges,
            "happening_turns": happening_turns,
            "happening_turn_effects": happening_effects,
            "happening_turn_ids": {name: happening_ids[name] for name in happening_turns},
            "withheld_shared_cues": withheld_shared_cues,
            **({"feeling_visible_overlap_count": sum(x["round"] == round_num for x in feeling_visible_overlaps)} if writing_loop else {}),
            "duplicate_happening_updates": duplicate_updates,
            "rejected_outcome_items": rejected_outcome_items,
            "movements": movements,
            "movement_corrections": movement_corrections,
            "missed_move_retries": missed_move_retries,
            **({"settled_held_for_journeys": settled_held_for_journeys} if settled_held_for_journeys else {}),
            "missing_holding_reactions": missing_holding_reactions,
            "rejected_happening_updates": rejected_updates,
            **({"rejected_happening_views": rejected_views, "resident_happening_views": copy.deepcopy(list(continuing_views.values()))} if perspective_mode == "multinatural" else {}),
            "resolved": resolved,
            "resolve_reply": res_call["parsed"],
            "doorways_told_once": told_once,
        })

        if round_num >= min_rounds and resolved.get("episode_settled"):
            break

    # Record closing turns for any happening that went completely unnoticed across all rounds
    caught_happening_names = {
        n["happening"]
        for rlog in rounds_log
        for nlist in (rlog.get("notices") or {}).values()
        for n in (nlist or [])
        if n.get("happening")
    }
    unengaged_closing_turns, closing_turn_effects = unattended_turns(
        dice, div["happenings"], places_toml, caught=caught_happening_names,
        prior_turns=last_rolled_turns, shared=shared_happenings)

    narrator_check = continuity_checks.run_check("narrator", worldbuilding=wb, story_dir=story_dir, episode=episode_num, mode=perspective_mode, out_dir=out_dir, caller=continuity_caller or caller, rounds=continuity_checks.narrator_rounds(rounds_log, perspective_mode), residents=active_ids, diagnostics_root=diagnostics_root, record_modes=[{"episode": episode_num, "mode": perspective_mode}])

    # ---- Phase 3: Sealed Private Journals ----
    if verbose:
        print("\n--- Private Journals ---")
    for res_id in active_ids:
        st = resident_state[res_id]
        others_here_end = [
            {"who": resident_state[o]["name"], "doing": resident_state[o]["visible_activity"]}
            for o in active_ids if o != res_id and _together(resident_state[o], st)
        ]
        common = dict(**ctx_paths, resident_id=res_id, mood=st["mood"], conditions=st["conditions"],
                      divination=div, topside_cues=topside_cues)
        turn = dict(
            context_name="resident.journal", **common, card=(card := new_card(res_id)),
            journal_data={
                "ending_place": st["place"],
                "conditions": st["conditions"],
                "last_outcome": st["last_outcome"],
                "holding_reaction": st["holding_reaction"],
                "room_events": list(room_events_by_place.get(st["place"], [])),
                "others_here": others_here_end,
                "continuing_views": _active_continuing_views_at_contact(res_id, continuing_views),
                "episode_notes": _journal_episode_notes(candidate_memories, res_id),
                "journey": ({"destination_label": st["journey"]["destination_label"]} if st.get("journey") else None),
                "taken_up": st.pop("untold_taken_up", None),
                "somewhere": st.get("somewhere"),
            },
        )
        jrn_p = vctx.assemble_context(**turn)
        link_choices = [] if perspective_mode != "multinatural" else vlinks.resident_choices(
            characters[res_id], res_id, {r: entry["name"] for r, entry in cast.items() if r in characters}, all_places,
            place_details, met=st.get("last_seen") or ())
        journal_input = jrn_p.verbatim.strip()
        if link_choices:
            journal_input += "\n\n" + vlinks.choices_text(link_choices, vctx.load_block_text())
        j_schema, j_reply, told = vn.journal_schema(res_id, link_choices), None, jrn_p.verbatim.strip()
        if writing_loop:
            began = time.monotonic()
            writer = vtw.begin(st, characters[res_id], turn, [], j_schema, lambda value: let_through(res_id, value), before=st.get("director_before"))
            asks = vtw.join(vtw.journal_asks(jrn_p.blocks), vlinks.choices_text(link_choices, vctx.load_block_text()) if link_choices else "")
            j_reply = writer.write_journal(caller, f"{res_id}.journal", asks)
            if writer.notes:
                card["director_notes"] = writer.notes
            keep_steps(res_id, "journal", writer)
            if j_reply:
                told = writer.unadvised(lambda: writer.writer()[-1]["content"])
                j_res = {"seconds": round(time.monotonic() - began, 1)}
        st["messages"].append({"role": "user", "content": journal_input})
        if j_reply is None:
            j_res = caller(f"{res_id}.journal", st["messages"], j_schema)
            j_reply = dict(j_res["parsed"])
        links = vlinks.picked(j_reply.pop(vlinks.FIELD, None), link_choices)
        if vcast.knows_only_the_deep(res_id):
            j_reply = vreach.withhold_topside(j_reply, topside_cues)
        record_resident_turn(res_id, "journal", "journal", told, j_reply, card=card)
        st["messages"].append({"role": "assistant", "content": json.dumps(j_reply, ensure_ascii=False, indent=1)})
        st["journal"] = j_reply
        if verbose:
            sig = f" [deep_signal!]" if j_reply.get("deep_signal") else ""
            print(f"  [Journal] {st['name']:14} @ {st['place']}{sig} ({j_res['seconds']}s)")

        # Build journal memory record
        mentioned = [vctx.slug(t["who"]) for t in j_reply.get("thoughts_on_others") or [] if t.get("who")]
        candidate_memories.append(vm.journal_record(
            episode_num, res_id, j_reply, place=st["place"], characters=mentioned
        ) | ({vlinks.FIELD: links} if link_choices else {}))

    for (res_id, happening_id), view in continuing_views.items():
        text = view["experience"]
        if view.get("what_remains_open"):
            text += " " + view["what_remains_open"]
        memory_key = (happening_id.replace("/", "-") if happening_id in carried_ids
                      else happening_id.rsplit("/", 1)[-1])
        candidate_memories.append({
            "id": f"ep{episode_num:03d}-continuing-{memory_key}-{res_id}",
            "episode": episode_num, "kind": "continuing", "perspective": res_id,
            "visible_to": [res_id], "places": [p for p in [tu.on_map(resident_state[res_id]["place"])] if p],
            "characters": [res_id], "tags": [vctx.slug(view["happening"]), happening_id],
            "happening_id": happening_id, "source": view["happening"], "text": text,
        })

    # ---- Phase 4: Save Readable Transcript & Artifacts ----
    episode_data = {
        "episode": episode_num,
        "perspective_mode": perspective_mode,
        "happenings": copy.deepcopy(div.get("happenings") or []),
        **({"carry_diagnostics": carry_diagnostics} if carry_diagnostics else {}),
        "source": source_label,
        "dice_seed": dice.seed,
        "no_embed": no_embed,
        **sky,
        **({"episode_sky_normalizations": sky_normalizations} if sky_normalizations else {}),
        "active_residents": active_ids,
        "away_residents": away_ids,
        "opening_order": opening_order,
        "residents": {
            r: {
                "name": resident_state[r]["name"],
                "starting_mood": resident_state[r]["mood"],
                "starting_conditions": resident_state[r]["starting_conditions"],
                "opening_origin": resident_state[r]["opening_origin"],
                "departure_lines": resident_state[r]["departure_lines"],
                "places_glimpsed": resident_state[r]["places_glimpsed"],
                **({"places_glimpse_count": resident_state[r]["places_glimpse_count"]}
                   if resident_state[r].get("places_glimpse_count") is not None else {}),
                **({"wandering_hint": resident_state[r]["wandering_hint"]} if resident_state[r].get("wandering_hint") else {}),
                **({"wander_arrival": True} if resident_state[r].get("wander_arrival") else {}),
                **({"wandered_places": resident_state[r]["wandered_places"]} if resident_state[r].get("wandered_places") else {}),
                **({"place_versions": copy.deepcopy(resident_state[r]["place_versions"])} if resident_state[r].get("place_versions") else {}),
                **({"met_versions": copy.deepcopy(resident_state[r]["met_versions"])} if resident_state[r].get("met_versions") else {}),
                "ending_place": resident_state[r]["place"],
                "ending_place_perceived": _subjective_place(characters[r], resident_state[r]["place"], resident_state[r].get("somewhere")),
                **({"somewhere": resident_state[r]["somewhere"]} if resident_state[r].get("somewhere") else {}),
                "ending_conditions": [c["name"] for c in resident_state[r]["conditions"]],
                "condition_carryover": [
                    {key: value for key, value in {**c, "future_episodes": c.get("future_episodes", 0) - (1 if c.get("_carried") else 0)}.items() if key != "_carried"}
                    for c in resident_state[r]["conditions"]
                    if c.get("future_episodes", 0) - (1 if c.get("_carried") else 0) > 0
                ],
                "opening": resident_state[r]["opening"],
                "opening_resolved_place": resident_state[r].get("opening_resolved_place"),
                "opening_navigation": resident_state[r].get("opening_navigation"),
                **({"departures_seen": resident_state[r].get("departures_seen", [])} if r in opening_order else {}),
                "journal": resident_state[r]["journal"],
                "journey": copy.deepcopy(resident_state[r].get("journey")),
                "recalled_memories": list(recalled_by_resident.get(r, {}).values()),
                "resident_episode_transcript": resident_episode_transcripts.get(r, []),
            }
            for r in active_ids
        },
        "rounds": rounds_log,
        **({"places_not_met": meetings_missed} if meetings_missed else {}),
        "from_elsewhere": from_elsewhere,
        "taken_up": taken_up,
        **({"feeling_visible_overlaps": feeling_visible_overlaps} if writing_loop else {}),
        **({"writing_steps": turns_in_steps} if turns_in_steps else {}),
        "rejected_judge_exchanges": [
            {"round": rlog["round"], **rejection}
            for rlog in rounds_log for rejection in rlog["rejected_judge_exchanges"]
        ],
        **({"resident_happening_views": copy.deepcopy(list(continuing_views.values()))} if perspective_mode == "multinatural" else {}),
        "first_contact_fallbacks": first_contact_fallbacks,
        "worn_words_rested": from_diviner.lifted + resting.lifted,
        "parting_gestures": parting_gestures,
        "unengaged_closing_turns": unengaged_closing_turns,
        "closing_turn_effects": closing_turn_effects,
        "memory_record_count": len(candidate_memories),
        "continuity_checks": {"diviner": diviner_check, "narrator": narrator_check},
    }

    if verbose and writing_loop:
        print(f"  [Shared cues] withheld={sum(len(r.get('withheld_shared_cues') or []) for r in rounds_log)}; feeling overlaps={len(feeling_visible_overlaps)}")

    if verbose:
        print(f"\n  [Taken up] {tu.summary(taken_up)}")
        if turns_in_steps:
            print(f"  [Written in steps] {vtw.summary(turns_in_steps)}")

    if out_dir:
        (out_dir / "narrator-system.md").write_text(narr_sys.render_annotated(base_dir=out_dir), encoding="utf-8")
        dice.save(out_dir / "dice-rolls.json", sky=sky)
        (out_dir / "memory-records.jsonl").write_text(
            "\n".join(json.dumps(r, ensure_ascii=False) for r in candidate_memories) + "\n",
            encoding="utf-8",
        )
        _write_json(out_dir / "episode.json", episode_data)
        (out_dir / "EPISODE-TRANSCRIPT.md").write_text(
            render_transcript(
                episode_data,
                div,
                dice_log=dice.log,
                memory_records=candidate_memories,
            ),
            encoding="utf-8",
        )
        if verbose:
            print(f"\nSaved episode transcript -> {out_dir / 'EPISODE-TRANSCRIPT.md'}")

    return episode_data


def _json_block(obj: Any) -> list[str]:
    return ["```json", json.dumps(obj, ensure_ascii=False, indent=2), "```"]


def _format_code_roll(r: dict) -> str:
    """Human-readable explanation of a single logged roll from dice-rolls.json."""
    seq = r.get("seq", "?")
    kind = r.get("kind", "?")
    who = r.get("who", "?")
    outcome = r.get("outcome", "?")
    note = f" — _{r['note']}_" if r.get("note") else ""
    if kind == "evening order":
        return f"**#{seq} · Opening order (`all`):** shuffled housemates → **`{outcome}`**"
    if kind == "place glimpse":
        picks = (r.get("inputs") or {}).get("places_glimpsed") or []
        details = " ".join(f"**{item['place']}:** {item['clause']}" for item in picks)
        return f"**#{seq} · Opening place glimpse (`{who}`):** {details or '(none)'}"
    if kind == "wandering hint":
        inp = r.get("inputs") or {}
        shown = f" — from **{inp.get('place')}**, beside **{inp.get('from_place')}**: {inp.get('hint')}" if outcome == "shown" else ""
        return f"**#{seq} · Opening wandering hint (`{who}`):** chance {inp.get('chance')} among {', '.join(inp.get('eligible') or [])} → **`{outcome}`**{shown}"
    if kind == "mood":
        tired_tag = " (tired weights applied)" if r.get("note") == "tired" else ""
        return f"**#{seq} · Mood roll (`{who}`):** weighted pick from `[moods]`{tired_tag} → **`{outcome}`**"
    if kind == "whereabouts":
        calling = (r.get("inputs") or {}).get("calling") or []
        call_note = f" (2× weight on {', '.join(calling)} because happenings reach there)" if calling else ""
        return f"**#{seq} · Whereabouts roll (`{who}`):** weighted pick{call_note} → **`{outcome}`**"
    if kind == "draw-in":
        inp = r.get("inputs") or {}
        return f"**#{seq} · Draw-in roll (`{who}` → `{inp.get('toward')}`):** closeness `{inp.get('closeness', 0):+d}` (chance {inp.get('chance')}) → **`{outcome}`**"
    if kind == "turn":
        return f"**#{seq} · Happening turn (`{who}`):** rolled from `[turns]` → **`{outcome}`**"
    if kind == "wander landing":
        fitting = (r.get("inputs") or {}).get("fitting_places") or []
        return f"**#{seq} · Wander landing (`{who}`):** even pick among {', '.join(fitting)} → **`{outcome}`**"
    # d20 stat roll
    stat = r.get("stat") or ""
    nat = r.get("natural")
    base = r.get("base")
    used = r.get("stat_used")
    mods = r.get("modifiers") or {}
    mod_str = "".join(f" {v:+d} ({k})" for k, v in mods.items())
    applies = r.get("applies") or []
    app_str = ""
    if applies:
        app_str = " [override: " + ", ".join(f"{a['kind']} '{a['text']}' ({a['source']}) -> {used:+d}" for a in applies) + "]"
    what = (r.get("inputs") or {}).get("what", "")
    what_str = f" — *{what}*" if what else ""
    return (
        f"**#{seq} · {kind.title()} (`{who}`, `{stat}`):**{what_str} "
        f"`d20({nat}) + {used}{mod_str} = {r.get('total')}` vs target `{r.get('target')}` "
        f"(margin `{r.get('margin', 0):+d}`){app_str} → **`{outcome}`**{note}"
    )


_OUTCOME_MEANING = {
    "full": "clear catch (full description delivered)",
    "edge": "faint/ambiguous impression only",
    "nothing": "missed (silently withheld)",
    "critical success": "natural 20 — stroke of grace",
    "works, with something extra": "clean success + extra flair",
    "with grace": "clean success + extra flair",
    "works": "happens as meant",
    "succeeds": "happens as meant",
    "partway, or at a price": "partial success or complication",
    "goes differently": "doesn't go as meant",
    "critical failure": "natural 1 — harmless comic mishap",
    "holds": "keeps composure",
    "held": "keeps composure",
    "reaction": "body reacts before choosing",
    "continues": "happening stays steady",
    "deepens": "grows stronger or more intricate",
    "shifts": "changes character or place",
    "turns": "shifts or deepens",
    "fades": "begins easing",
    "hides": "slips out of plain sight",
    "reveals": "opens a new detail",
    "misleads": "reads like something else",
    "echoes": "repeats across another threshold",
    "turns toward whoever approached": "responds to the approaching creature",
    vdice.LINGER_TURN: "leaves a trace that endures",
    "a wins": "first resident carries the moment",
    "b wins": "second resident carries the moment",
    "deadlock": "neither prevails cleanly",
}


def _td(text: Any, max_len: int = 160) -> str:
    """Escape text for a single Markdown table cell."""
    s = " ".join(str(text or "").split()).replace("|", "\\|")
    if len(s) > max_len:
        s = s[: max_len - 1].rstrip() + "…"
    return s


def _outcome_cell(outcome: str, note: str = "") -> str:
    meaning = _OUTCOME_MEANING.get(vdice.canonical_turn(outcome), "")
    base = f"`{outcome}`"
    if meaning:
        base += f" — {meaning}"
    if note and note not in base and note != "tired":
        base += f" ({note})"
    return _td(base, 110)


def _opening_place(info: dict) -> str:
    return (info.get("opening_resolved_place")
            or (info.get("opening_navigation") or {}).get("resolved_place")
            or (info.get("opening") or {}).get("where_i_go", "?"))


def _render_roll_summary_tables(ep: dict, rolls: list[dict]) -> list[str]:
    """Build grouped Markdown audit tables tying every dice roll to its outcome category and narrative impact."""
    if not rolls:
        return []

    # Map rounds so we can attribute each roll to its round and narrative outcome.
    # Rolls occur in exact deterministic sequence: Setup -> Round 1 (catch, attempt/hold/contest, turn, exchange comm/hold) -> Round 2 ...
    rounds = ep.get("rounds") or []
    setup_rows: list[str] = []
    catch_rows: list[str] = []
    action_rows: list[str] = []
    turn_rows: list[str] = []

    # Build lookup helpers for narrative impact
    opening_places = {
        r: _opening_place(ep["residents"][r])
        for r in ep.get("active_residents") or []
    }

    # Walk rolls in sequence, advancing current_round whenever we finish a round's happening turns / next catching wave
    # Better yet: count exact catches & turns per round from `rounds`!
    round_catch_counts = [
        sum(len((rl.get("catching") or {}).get(r) or []) for r in ep.get("active_residents") or [])
        for rl in rounds
    ]
    round_turn_counts = [len(rl.get("happening_turns") or {}) for rl in rounds]

    cur_round = 1
    catches_seen_in_round = 0
    turns_seen_in_round = 0
    # Track exchange beat lookup per round
    ex_beat_cursors: dict[int, int] = {}

    def _round_obj(rnum: int) -> dict:
        if 1 <= rnum <= len(rounds):
            return rounds[rnum - 1]
        return {}

    def _resident_outcome(rnum: int, who: str) -> str:
        res = (_round_obj(rnum).get("resolved") or {}).get("outcomes") or []
        for o in res:
            if o.get("resident") == who:
                return o.get("outcome") or o.get("visible_activity") or ""
        return ""

    def _resident_holding_impact(rnum: int, who: str) -> str:
        res = (_round_obj(rnum).get("resolved") or {}).get("outcomes") or []
        for o in res:
            if o.get("resident") == who and o.get("holding_reaction"):
                hr = o["holding_reaction"]
                return f"{hr.get('reaction', '')} (touched: {hr.get('touched', '')})"
        return _resident_outcome(rnum, who)

    def _catch_impact(rnum: int, who: str, what_h: str, outcome: str) -> str:
        if outcome == "nothing":
            return "Withheld silently; resident did not perceive it."
        rl = _round_obj(rnum)
        notices = (rl.get("notices") or {}).get(who) or []
        rep_notices = {
            (n.get("notice") if n.get("notice") is not None else n.get("number")): n
            for n in ((rl.get("resident_replies") or {}).get(who) or {}).get("notices") or []
            if isinstance(n, dict)
        }
        base_h = what_h.split(" (from ")[0]
        for n in notices:
            if n.get("happening") == base_h:
                rn = rep_notices.get(n.get("number")) or {}
                if rn.get("how_i_read_it"):
                    reply = ((rl.get("resident_replies") or {}).get(who) or {})
                    return " ".join(x for x in (rn["how_i_read_it"], reply.get("why") if reply.get("page") else None) if x)
                return n.get("text", "")
        catch = next((c for c in (rl.get("catching") or {}).get(who) or [] if c.get("happening") == base_h), {})
        turns = (ep.get("residents", {}).get(who) or {}).get("resident_episode_transcript") or []
        turn = next((t for t in turns if t.get("turn_id") == f"round-{rnum}"), {})
        astray = (turn.get("card") or {}).get("thing_astray") or {}
        if catch.get("happening_id") and astray.get("happening_id") == catch["happening_id"] and astray.get("mechanic") == "busy_so_it_is_missed":
            return "Missed: something else had all of its attention."
        return "No notice recorded."

    def _turn_impact(rnum: int, h_name: str) -> str:
        res = _round_obj(rnum).get("resolved") or {}
        for u in res.get("happening_updates") or []:
            if u.get("name") == h_name:
                status = "remains active" if u.get("still_active", True) else "faded / ended"
                places = ", ".join(s.get("from", "?") for s in u.get("sensed_by_place") or [])
                return f"{status}" + (f" (reaches: {places})" if places else "")
        return res.get("scene_summary", "")

    for r in rolls:
        seq = r.get("seq", "?")
        kind = r.get("kind", "?")
        who = r.get("who", "?")
        outcome = str(r.get("outcome", "?"))
        note = r.get("note") or ""
        inp = r.get("inputs") or {}

        if kind in ("evening order", "mood", "whereabouts", "draw-in"):
            if kind == "evening order":
                details = "Shuffled core housemates"
                impact = f"Opening choice sequence: {outcome}"
            elif kind == "mood":
                details = "Tired mood weights applied" if note == "tired" else "Base `[moods]` weights"
                pl = opening_places.get(who, "")
                impact = f"Opened `{outcome}`" + (f" at **{pl}**" if pl else "")
            elif kind == "whereabouts":
                calling = inp.get("calling") or []
                details = f"2× weight on {', '.join(calling)}" if calling else "Base `[whereabouts]` weights"
                impact = "Sat this episode out" if outcome == "away" else f"Entered episode at **{outcome}**"
            else:
                details = f"Toward `{inp.get('toward')}` (closeness {inp.get('closeness', 0):+d}, chance {inp.get('chance')})"
                impact = "Pulled into episode" if outcome == "drawn in" else "Stayed away"
            setup_rows.append(
                f"| #{seq} | `{kind}` | `{who}` | {_td(details, 90)} | {_td(f'`{outcome}`', 60)} | {_td(impact, 140)} |"
            )
            continue

        if kind in ("catch", "catching") and inp.get("departure_of"):
            mods = r.get("modifiers") or {}
            mod_str = "".join(f" {v:+d} ({k})" for k, v in mods.items())
            stat_val = r.get("stat_used") if r.get("stat_used") is not None else (r.get("base") or 0)
            details = f"Engrossed; noticing `{inp['departure_of']}` leave: d20({r.get('natural')}) + {stat_val}{mod_str} = **{r.get('total')}**"
            impact = "Saw them go" if outcome != "nothing" else "Did not notice them go"
            setup_rows.append(
                f"| #{seq} | `{kind}` | `{who}` | {_td(details, 90)} | {_td(f'`{outcome}`', 60)} | {_td(impact, 140)} |"
            )
            continue

        if kind in ("catch", "catching"):
            # Advance round counter once we've finished the previous round's catches and turns
            if cur_round <= len(round_catch_counts) and catches_seen_in_round >= round_catch_counts[cur_round - 1] and turns_seen_in_round >= round_turn_counts[cur_round - 1]:
                if cur_round < len(rounds):
                    cur_round += 1
                    catches_seen_in_round = 0
                    turns_seen_in_round = 0
            catches_seen_in_round += 1
            what_h = inp.get("what", "")
            mods = r.get("modifiers") or {}
            mod_str = "".join(f" {v:+d} ({k})" for k, v in mods.items())
            stat_val = r.get("stat_used") if r.get("stat_used") is not None else (r.get("base") or 0)
            roll_str = f"d20({r.get('natural')}) + {stat_val}{mod_str} = **{r.get('total')}**"
            impact = _catch_impact(cur_round, who, what_h, outcome)
            catch_rows.append(
                f"| #{seq} | R{cur_round} | `{who}` | {_td(what_h, 80)} | {_td(roll_str, 70)} | {_outcome_cell(outcome, note)} | {_td(impact, 150)} |"
            )
            continue

        if kind == "turn":
            if inp.get("rejected"):
                continue
            cur_round = inp.get("round") or cur_round
            turns_seen_in_round += 1
            impact = _turn_impact(cur_round, who)
            turn_rows.append(
                f"| #{seq} | R{cur_round} | {_td(who, 70)} | {_outcome_cell(outcome, note)} | {_td(impact, 160)} |"
            )
            continue

        # attempting / holding / contest (including exchange communication & startled holding rolls)
        what = inp.get("what", "")
        stat = r.get("stat") or ""
        mods = r.get("modifiers") or {}
        mod_str = "".join(f" {v:+d} ({k})" for k, v in mods.items())
        stat_val = r.get("stat_used") if r.get("stat_used") is not None else (r.get("base") or 0)
        roll_str = (
            f"d20({r.get('natural')}) + {stat_val}{mod_str} = **{r.get('total')}** vs {r.get('target')}"
            if r.get("natural") is not None else "—"
        )
        # Check if this is an exchange communication roll or startled exchange holding check
        is_comm = "non-verbal signal to " in what
        is_ex_hold = kind in ("hold", "holding") and "startled by " in what
        if is_comm:
            impact = ""
            all_beats = [b for ex in (_round_obj(cur_round).get("exchanges") or []) for b in ex.get("beats") or []]
            cursor = ex_beat_cursors.get(cur_round, 0)
            for idx in range(cursor, len(all_beats)):
                if all_beats[idx].get("speaker") == who:
                    impact = f"Landed: {all_beats[idx].get('how_it_landed', '')}"
                    ex_beat_cursors[cur_round] = idx + 1
                    break
            kind_label = "exchange comm"
        elif is_ex_hold:
            impact = ""
            all_beats = [b for ex in (_round_obj(cur_round).get("exchanges") or []) for b in ex.get("beats") or []]
            for b in all_beats:
                if b.get("listener") == who:
                    lr = b.get("listener_reply") or {}
                    impact = " ".join(x for x in (lr.get("how_i_read_it"), lr.get("why")) if x) if lr.get("page") else lr.get("what_i_do") or lr.get("how_i_read_it") or ""
                    break
            if not impact:
                impact = _resident_holding_impact(cur_round, who)
            kind_label = "exchange hold"
        elif kind in ("hold", "holding"):
            impact = _resident_holding_impact(cur_round, who)
            kind_label = "holding (nerve)"
        else:
            impact = _resident_outcome(cur_round, who)
            kind_label = kind

        action_rows.append(
            f"| #{seq} | R{cur_round} | `{kind_label}` | `{who}` | {_td(f'`{stat}` — {what}' if stat else what, 85)} "
            f"| {_td(roll_str, 75)} | {_outcome_cell(outcome, note)} | {_td(impact, 150)} |"
        )

    out = [
        "---",
        "",
        "## Roll Summary (Audit Tables)",
        "",
        "> [!note] Author: Python code (`tools/venus_narrator.py` · audit index of `dice-rolls.json`)",
        "> Every roll in the episode grouped by roll type, with its mechanical outcome category and how it played out in the narrative below.",
        "",
    ]
    if setup_rows:
        out += [
            "### Setup Rolls (Opening Order, Moods & Supporting Whereabouts)",
            "",
            "| # | Roll Type | Resident | Modifiers / Weights | Outcome | Narrative Impact |",
            "|---|---|---|---|---|---|",
            *setup_rows,
            "",
        ]
    if catch_rows:
        out += [
            "### Catching Rolls (Perception)",
            "",
            "| # | Round | Resident | Happening & Place | Roll | Outcome Category | Narrative Impact |",
            "|---|---|---|---|---|---|---|",
            *catch_rows,
            "",
        ]
    if action_rows:
        out += [
            "### Attempting, Holding & Communication Rolls",
            "",
            "| # | Round | Type | Resident | Stat & What | Roll | Outcome Category | Narrative Impact |",
            "|---|---|---|---|---|---|---|---|",
            *action_rows,
            "",
        ]
    for told in vmys.tally(ep).values():
        out += [f"### Visions from Venus: {told['name']}", "", *vmys.tally_lines([told]), ""]
    if turn_rows:
        out += [
            "### Happening Turns",
            "",
            "| # | Round | Happening | Outcome Category | Narrative Impact |",
            "|---|---|---|---|---|",
            *turn_rows,
            "",
        ]
    return out


def _render_chronicler_top_overview(chronicler_summary: dict | None) -> list[str]:
    """Render the showrunner's Chronicler & Episode Overview right at the top of EPISODE-TRANSCRIPT.md."""
    if not chronicler_summary:
        return [
            "**Quick Jump:** [Roll Summary ↓](#roll-summary-audit-tables) · "
            "[1. Divination ↓](#1-divination-input-to-the-episode) · "
            "[3. Openings ↓](#3-opening-turns-sealed-per-resident-conversations) · "
            "[5. Private Journals ↓](#5-private-journals-sealed-end-of-episode-reflections)  ",
            "*Chronicler has not been run on this episode folder yet (`python tools/venus_chronicler.py --episode-dir <folder>`).*",
            "",
        ]

    mode = chronicler_summary.get("mode", "rehearsal")
    val = chronicler_summary.get("validation") or {}
    hard_errs = val.get("hard_errors") or []
    soft_adj = val.get("soft_adjustments") or []
    props = chronicler_summary.get("proposals") or []
    diffs = chronicler_summary.get("file_diffs") or {}
    w_rep = chronicler_summary.get("world_reply") or {}

    mode_badge = (
        "Applied to `world/`"
        if mode == "applied"
        else ("HELD on Hard Error (`world/` untouched)" if mode == "held_on_hard_error" else "Rehearsal (`world/` untouched)")
    )
    out = [
        "**Quick Jump:** [Chronicler Overview ↓](#chronicler-and-episode-overview) · "
        "[Roll Summary ↓](#roll-summary-audit-tables) · "
        "[1. Divination ↓](#1-divination-input-to-the-episode) · "
        "[5. Private Journals ↓](#5-private-journals-sealed-end-of-episode-reflections) · "
        "[6. Chronicler Verbatim & File Diffs ↓](#6-chronicler-verbatim-replies-and-file-diffs)",
        "",
        "---",
        "",
        "## Chronicler and Episode Overview",
        "",
        f"> [!abstract] Author: Chronicler (`{chronicler_summary.get('model', 'gemma4:26b')}`) + Python rule checks (`tools/venus_chronicler.py`) · Status: **{mode_badge}**",
        "> High-level showrunner summary for reviewing and tuning how this episode played out and what carries forward into Episode N+1. "
        "[Jump to Section 6 for verbatim Chronicler JSON replies, rule-check details, and unified file diffs ↓](#6-chronicler-verbatim-replies-and-file-diffs)",
        "",
    ]

    contained = chronicler_summary.get("contained_failures") or []
    if contained:
        out += [f"> [!warning] Contained Chronicler failures: {len(contained)} call(s) stayed invalid after their retry. "
                "Their changes were dropped and the rest of the episode applied."]
        for item in contained:
            if item.get("outcome") == "partly contained":
                # Only this part (or item) went; the rest of that reply applied.
                out.append(f"> - `{item.get('label')}`: partly contained, dropped {item.get('dropped')} "
                           f"({item.get('reason')}). Dropped verbatim: `{json.dumps(item.get('item'), ensure_ascii=False)}`"
                           + (f"; staged changes withdrawn with it: `{json.dumps(item['withdrawn_staged'], ensure_ascii=False)}`"
                              if item.get("withdrawn_staged") else "")
                           + f". Dossier: `chronicler/{item.get('dossier')}`.")
                continue
            out.append(f"> - `{item.get('label')}`: dropped {item.get('dropped')}. "
                       f"Dossier: `chronicler/{item.get('dossier')}`. First error: {(item.get('errors') or ['?'])[0]}")
        if any(item.get("outcome") == "partly contained" for item in contained):
            out.append("> Partly contained: for the rows marked so, only the named part was dropped and the rest of that reply applied.")
        out.append("")

    digest = (chronicler_summary.get("episode_digest") or "").strip()
    if digest:
        out += ["### Episode Story", "", digest, ""]

    res_rows = chronicler_summary.get("resident_overview") or []
    if res_rows:
        out += [
            "### Resident Arcs & Carry-Forward State",
            "",
            "| Resident | Start Mood | Path | Journal & What Lingers | Carry-Forward (Pulls, Conditions & Sheet Updates) |",
            "|---|---|---|---|---|",
        ]
        for row in res_rows:
            carry_bits: list[str] = []
            if row.get("active_conditions"):
                carry_bits.append("Conditions: " + ", ".join(row["active_conditions"]))
            if row.get("sheet_changes"):
                carry_bits.append("Sheet: " + "; ".join(row["sheet_changes"]))
            if row.get("lingering_pulls"):
                carry_bits.append(f"Pulls ({len(row['lingering_pulls'])}): " + " / ".join(row["lingering_pulls"]))
            carry_str = " · ".join(carry_bits) if carry_bits else "Steady (no sheet changes)"
            path_str = f"{row.get('opening_place', '?')} → {row.get('ending_place', '?')}"
            arc_txt = str(row.get("episode_experience") or row.get("story_arc") or "").strip()
            lingers_txt = str(row.get("what_lingers") or "").strip()
            arc_cell = f"{arc_txt} *(Lingers: {lingers_txt})*" if (arc_txt and lingers_txt) else (arc_txt or lingers_txt)
            out.append(
                f"| **{row.get('name', row.get('id'))}** (`{row.get('id')}`) "
                f"| `{row.get('starting_mood', '?')}` "
                f"| {_td(path_str, 65)} "
                f"| {_td(arc_cell, 240)} "
                f"| {_td(carry_str, 240)} |"
            )
        out.append("")

    # World carry-forward bullets (prefer merged world_state; fall back to raw world_reply for older summaries)
    ws = chronicler_summary.get("world_state") if isinstance(chronicler_summary.get("world_state"), dict) else {}
    raw_traces = ws.get("threads_and_traces") if "threads_and_traces" in ws else w_rep.get("lingering_traces_and_threads")
    raw_mysteries = ws.get("open_mysteries") if "open_mysteries" in ws else w_rep.get("open_mysteries")
    raw_themes = ws.get("emerging_themes") if "emerging_themes" in ws else w_rep.get("emerging_themes")
    traces = raw_traces if isinstance(raw_traces, list) else (raw_traces.get("append", []) if isinstance(raw_traces, dict) else [])
    traces = [e.get("text", "") for e in ws.get("world_entries") or [] if isinstance(e, dict) and e.get("active", True)] + traces
    mysteries = raw_mysteries if isinstance(raw_mysteries, list) else (raw_mysteries.get("append", []) if isinstance(raw_mysteries, dict) else [])
    themes = raw_themes if isinstance(raw_themes, list) else (raw_themes.get("append", []) if isinstance(raw_themes, dict) else [])
    # Stage 2 items are {"text", "experiences", "history"}; older summaries hold strings.
    mysteries = [m.get("text", "") if isinstance(m, dict) else m for m in mysteries
                 if not isinstance(m, dict) or m.get("active", True) is not False]
    themes = [t.get("text", "") if isinstance(t, dict) else t for t in themes]
    dsu = w_rep.get("deep_signal_update") or {}
    out += ["### What Carries Forward in World & Files", ""]
    out.append(
        f"- **Files staged / modified ({len(diffs)}):** "
        + (", ".join(f"`{p}`" for p in sorted(diffs)) if diffs else "none")
        + f" · **Memory records:** `{chronicler_summary.get('memory_record_count', 0)}` "
        + (f"(committed `{chronicler_summary.get('memory_records_committed', 0)}`)" if mode == "applied" else "(staged)")
    )
    if ws.get("world_arc"):
        out.append(f"- **World arc so far:** {ws['world_arc']}")
    for t in traces:
        out.append(f"- **World entry:** {t}")
    for m in mysteries:
        out.append(f"- **Open mystery:** {m}")
    if dsu.get("active_signal_for_diviner"):
        out.append(f"- **Anglerfish `deep_signal` carried to next Diviner:** {dsu['active_signal_for_diviner']}")
    if dsu.get("pending_reply_for_away_anglerfish"):
        out.append(f"- **Queued `pending_deep_reply` for away Anglerfish:** {dsu['pending_reply_for_away_anglerfish']}")
    if int(chronicler_summary.get("episode", 1)) >= 3:
        for th in themes:
            out.append(f"- **Emerging theme:** {th}")
    out.append("")

    if hard_errs:
        out.append("> [!danger] Hard Rule-Check Errors (`world/` was NOT modified)")
        for e in hard_errs:
            out.append(f"> - {e}")
        out.append("")
    if soft_adj:
        out.append("> [!warning] Soft Rule-Check Adjustments Applied by Python")
        for a in soft_adj:
            out.append(f"> - {a}")
        out.append("")
    if props:
        out.append("> [!important] Flagged Showrunner Proposals (Held for Human Review)")
        for p in props:
            nm = f" `{p['name']}`" if p.get("name") else ""
            out.append(f"> - **[{p.get('scope', '?')} · `{p.get('kind', '?')}`]{nm}:** {p.get('proposal', '')} *(Why: {p.get('why', '')})*")
        out.append("")
    if not hard_errs and not soft_adj and not props:
        out += [
            "> [!success] Rule Checks Clean",
            "> All Chronicler outputs passed validation with zero adjustments or flagged proposals.",
            "",
        ]
    return out


def _render_chronicler_detail_section(chronicler_summary: dict) -> list[str]:
    """Render Section 6: verbatim per-resident & world Chronicler JSON replies, validation, and unified file diffs."""
    out = [
        "---",
        "",
        "## 6. Chronicler Verbatim Replies and File Diffs",
        "",
        f"> [!info] Author: Chronicler model (`{chronicler_summary.get('model', 'gemma4:26b')}`) + Python validation (`tools/venus_chronicler.py`)",
        "> Complete JSON replies from each sealed `chronicler.resident` call and the confirmed world passes (`chronicler.record.world`, `chronicler.growth.world`; every call's verbatim input and reply is saved in the run's `chronicler/` folder), followed by `chronicler-validation.json` and unified before/after diffs.",
        "",
        "### Episode Record Pass (Verbatim JSON)",
        "",
    ]
    for res_id, rep in (chronicler_summary.get("resident_record_replies") or {}).items():
        out += [f"#### `{res_id}` record", "", *_json_block(rep), ""]
    if chronicler_summary.get("world_record_reply") is not None:
        out += ["#### World record pass, confirmed (`chronicler-record-world-reply.json`)", "", *_json_block(chronicler_summary["world_record_reply"]), ""]
    if (entry_diagnostics := chronicler_summary.get("world_entry_checks")) is not None:
        heading = ("World entry checks" if "counts" in entry_diagnostics else "World entry near-duplicate diagnostics")
        out += [f"#### {heading} (`chronicler-record-world-entry-checks.json`)", "",
                *_json_block(entry_diagnostics), ""]
    if chronicler_summary.get("world_code_fades") is not None:
        out += ["#### Unseen phenomena faded by code (`chronicler-world-code-fades.json`)", "",
                *_json_block(chronicler_summary["world_code_fades"]), ""]
    out += [
        "### 6A. Per-Resident Chronicler Replies (Verbatim JSON)",
        "",
    ]
    for res_id, rep in (chronicler_summary.get("resident_replies") or {}).items():
        out += [
            f"#### `{res_id}` (`chronicler-resident-{res_id}-reply.json`)",
            "",
            *_json_block(rep),
            "",
        ]
    out += [
        "### 6B. World Growth Pass, Confirmed (`chronicler-growth-world-reply.json`)",
        "",
        *_json_block(chronicler_summary.get("world_reply") or {}),
        "",
    ]
    if chronicler_summary.get("story_reply") is not None:
        out += [
            "### 6C. Storyteller Reply (`chronicler-story-reply.json`)",
            "",
            *_json_block(chronicler_summary.get("story_reply") or {}),
            "",
        ]
    if any((chronicler_summary.get("place_worlds") or {}).values()):
        out += ["### What places have become for residents (versions in use tonight, and what was missed or is out of date)", "",
                *_json_block(chronicler_summary["place_worlds"]), ""]
    val_hdr = "6D" if chronicler_summary.get("story_reply") is not None else "6C"
    diff_hdr = "6E" if chronicler_summary.get("story_reply") is not None else "6D"
    out += [
        f"### {val_hdr}. Python Rule-Check Validation (`chronicler-validation.json`)",
        "",
        *_json_block(chronicler_summary.get("validation") or {}),
        "",
    ]
    diffs = chronicler_summary.get("file_diffs") or {}
    if diffs:
        out += [f"### {diff_hdr}. Unified File Diffs (`world.md`, `<char>.md`, `<char>.toml`)", ""]
        for rel_path, diff_txt in sorted(diffs.items()):
            out += [
                f"#### `{rel_path}`",
                "",
                "```diff",
                diff_txt.rstrip(),
                "```",
                "",
            ]
    return out


def _render_taken_up(taken: list[dict] | None, names: dict[str, dict], heading: str) -> list[str]:
    """What the Narrator took up, for the transcript's reader, under `heading`; nothing when there was none."""
    if not taken:
        return []
    lines = [heading, "", "> [!note] Author: `gemma4:26b` as Narrator (`narrator-takes-it-up.md`)", ""]
    for t in taken:
        where = t["place"] + (f" ({t['somewhere']})" if t.get("somewhere") else "")
        lines.append(f"- **{(names.get(t['resident']) or {}).get('name', t['resident'])}** ({t['label']}), left at **{where}**. "
                     f"Sent: `{json.dumps(t['what_they_sent'], ensure_ascii=False)}`. "
                     + (f"The Narrator's reply could not be used ({t['unusable']})." if t.get("unusable")
                        else f"What came of it: {t['what_comes_of_it']}")
                     + (f" Left open: {t['open_mystery']}" if t.get("open_mystery") else ""))
    return [*lines, ""]


def render_transcript(
    ep: dict,
    div: dict,
    *,
    dice_log: list[dict] | None = None,
    memory_records: list[dict] | None = None,
    chronicler_summary: dict | None = None,
    model_name: str = "gemma4:26b",
) -> str:
    """Render a full, unabridged, author-labelled trace of the episode (literal model JSON + code steps)."""
    rolls = list(dice_log or [])
    if ep.get("no_residents"):
        lines = [f"# Episode {ep['episode']} — Diviner and world record", "",
                 f"**Source divination:** `{ep['source']}` · **Dice seed:** `{ep['dice_seed']}`",
                 "", "No residents played this episode. Every happening received an unattended closing turn.",
                 "", "## Diviner handoff and carried happenings", "", *_json_block(div),
                 "", "## Unattended closing turns", "", *_json_block(ep["closing_turn_effects"])]
        if chronicler_summary:
            lines += ["", "## World record", "", *_render_chronicler_detail_section(chronicler_summary)]
        if rolls:
            lines += ["", "## Dice log", "", *[f"- {_format_code_roll(roll)}" for roll in rolls]]
        return "\n".join(lines) + "\n"
    lines = [
        f"# Episode {ep['episode']} — Full Author-Labelled Transcript",
        "",
        f"**Source divination:** `{ep['source']}` · **Dice seed:** `{ep['dice_seed']}` · **Model:** `{ep.get('model', model_name)}`  ",
        f"**Active cast:** {', '.join(ep['residents'][r]['name'] for r in ep['active_residents'])}  ",
    ]
    if "feeling_visible_overlaps" in ep:
        withheld = sum(len(r.get("withheld_shared_cues") or []) for r in ep.get("rounds") or [])
        lines.append(f"**Shared cues withheld:** {withheld} · **Feeling overlaps logged:** {len(ep['feeling_visible_overlaps'])}  ")
    if ep.get("away_residents"):
        lines.append(f"**Sitting this episode out (away):** {', '.join(ep['away_residents'])}  ")
    lines += [
        f"**Housemate opening order:** {' → '.join(ep['opening_order'])}  ",
        f"**Taken up by the Narrator:** {tu.summary(ep.get('taken_up') or [])}",
        *([f"**Written in steps:** {vtw.summary(ep['writing_steps'])}"] if ep.get("writing_steps") else []),
        "",
        *_render_taken_up(ep.get("taken_up"), ep["residents"], "## Taken Up by the Narrator"),
        "> [!quote] How to read this transcript",
        "> Every block is labelled with its exact **Author** (Diviner model, Python code, a specific Resident model, Narrator model, or Chronicler model). Every model section shows the **literal, complete JSON output** returned by that model, and every Python code section explains what the deterministic code rolled or enforced.",
        "",
        *_render_chronicler_top_overview(chronicler_summary),
        *_render_roll_summary_tables(ep, rolls),
        "---",
        "",
        "## 1. Divination (Input to the Episode)",
        "",
        f"> [!abstract] Author: Diviner model · Source: `{ep['source']}`",
        "> The Diviner translated the day's abstract currents into in-world weather, Venus's light, and happenings before any resident acted. Residents never see `tonights_weave`/`episode_weave` or un-caught happenings; the Narrator sees all in-world fields below (stripped of host-PC current names).",
        "",
        *_json_block(div),
        "",
        "---",
        "",
        "## 2. Phase 0 — Cast Setup & Starting Rolls",
        "",
        "> [!note] Author: Python code (`tools/venus_dice.py` + `tools/venus_narrator.py`)",
        "> Deterministic code shuffled the core housemates' opening order, rolled each active resident's starting mood from their `[moods]` weights (multiplying by `tired_moods` when the previous day had a late-night flag), and rolled supporting-cast `[whereabouts]` (with `2×` weight on places reached by tonight's happenings).",
        "",
    ]
    setup_rolls = [r for r in rolls if r.get("kind") in ("evening order", "mood", "whereabouts", "draw-in")
                   or (r.get("inputs") or {}).get("departure_of")]
    if setup_rolls:
        for r in setup_rolls:
            lines.append(f"- {_format_code_roll(r)}")
    else:
        lines.append(f"- Opening order: `{' → '.join(ep['opening_order'])}`")
        for r_id in ep["active_residents"]:
            lines.append(f"- `{r_id}` starting mood: `{ep['residents'][r_id]['starting_mood']}`")
    lines += ["", "---", "", "## 3. Opening Turns (Sealed Per-Resident Conversations)", ""]

    for idx, r in enumerate(ep["active_residents"]):
        info = ep["residents"][r]
        op = info["opening"] or {}
        place = _opening_place(info)
        if r in ep["opening_order"]:
            pos = ep["opening_order"].index(r)
            earlier = ep["opening_order"][:pos]
            stayed = {d["leaver"] for d in info.get("departures_seen", []) if d.get("reason") in NOT_A_DEPARTURE}
            earlier = [leaver for leaver in earlier if leaver not in stayed]
            saw = ([d["leaver"] for d in info["departures_seen"] if d.get("shown")]
                   if "departures_seen" in info else earlier)
            if saw:
                note = f"Saw earlier leaver(s) {', '.join(saw)} heading out before choosing."
            elif earlier:
                note = f"Noticed none of the earlier leavers ({', '.join(earlier)}) before choosing."
            elif pos:
                note = "Chose before any other housemate left."
            else:
                note = "Chose first before any other housemate left."
        else:
            note = f"Supporting resident's opening resolved to **{place}**."
        lines += [
            f"### {info['name']} (`{r}.opening`) — `{info['starting_mood']}` → **{place}**",
            "",
        ]
        if info.get("places_glimpsed"):
            lines += ["Places glimpsed in the opening prompt", "",
                      *(item["line"] for item in info["places_glimpsed"]), ""]
        if info.get("wandering_hint"):
            lines += ["Wandering hint in the opening prompt", "", info["wandering_hint"]["line"], ""]
        came = [x for x in ep.get("from_elsewhere") or [] if x["resident"] == r and x["came"]]
        if came:
            lines += ["From elsewhere, in the round prompts: " + "; ".join(
                f"round {x['round']}, {x['kind']}" + (f" ({x['who']})" if x["who"] else f" ({x['from_place']})") for x in came), ""]
        for pg in [p for p in ep.get("parting_gestures") or [] if p.get("watcher") == r]:
            lv = pg["leaver"]
            lv_nm = (ep["residents"].get(lv) or {}).get("name", lv)
            lines += [
                f"#### Parting gesture (`{lv}` → `{r}`)",
                "",
                "> [!note] Author: Python code (`tools/venus_narrator.py`) · Communication check",
                f"> No roll for a parting gesture; `{r}` saw `{lv}` leave, and `{lv}` wrote a `parting_gesture` (in its opening JSON above). Any `triggers_holding` is recorded only, never rolled.",
                "",
                f"> [!info] Author: Narrator model (`{pg['label']}`)",
                f"> Translated **{lv_nm}**'s parting gesture into strictly what **{info['name']}** visibly saw as they left. Literal output"
                + (f" (attempt {pg['attempts']}):" if pg.get("attempts", 1) > 1 else ":"),
                "",
                *_json_block(pg.get("reply")),
                "",
            ]
            if pg.get("shown") is None:
                lines += [f"> [!warning] {pg.get('fallback', 'No valid translation; no gesture shown.')}", ""]
        lines += [
            f"> [!tip] Author: Resident model — **{info['name']}** (`{r}.opening`, sealed thread)",
            f"> {note} Literal verbatim JSON returned by the model:",
            "",
            *_json_block(op),
            "",
        ]

    # Separate round-phase dice rolls for reference if dice_log was provided
    for rlog in ep["rounds"]:
        rnum = rlog["round"]
        lines += ["---", "", f"## 4.{rnum} Round {rnum}", ""]

        # 4.x.1 Catching rolls (Python code)
        lines += [
            f"### Round {rnum}A — Perception / Catching Rolls",
            "",
            "> [!note] Author: Python code (`tools/venus_dice.py` · `catch`)",
            "> For each active resident, Python rolled `d20 + perception` against every active happening reaching their current place (`full >= 14`, `edge >= 8`, else `nothing`) or a neighbouring place (`-4` penalty, capped at `edge`). Missed happenings are silently withheld from the resident.",
            "",
        ]
        for r in ep["active_residents"]:
            nm = ep["residents"][r]["name"]
            details = (rlog.get("catching") or {}).get(r) or []
            if not details:
                lines.append(f"- **{nm} (`{r}`):** no active happening in range.")
            for d in details:
                nb = f" [neighbour: {d['from']}, -4]" if d.get("from_neighbour") else f" [at {d['from']}]"
                lines.append(
                    f"- **{nm} (`{r}`)** vs *{d['happening']}*{nb}: `d20({d['natural']}) -> total {d['total']}` → **`{d['outcome']}`**"
                )
        lines.append("")

        # 4.x.2 Resident Round turns (verbatim JSON)
        lines += [f"### Round {rnum}B — Resident Turns (Sealed Conversations)", ""]
        for r in ep["active_residents"]:
            nm = ep["residents"][r]["name"]
            rep = rlog["resident_replies"][r]
            caught = (rlog.get("notices") or {}).get(r) or []
            caught_note = (
                "Received " + ", ".join(f"notice #{n['number']} (`{n['caught']}` of *{n['happening']}*)" for n in caught) + "."
                if caught else "Received 0 notices (nothing unusual reached their senses)."
            )
            lines += [
                f"#### {nm} (`{r}.round{rnum}`)",
                "",
                f"> [!tip] Author: Resident model — **{nm}** (`{r}.round{rnum}`, sealed thread)",
                f"> {caught_note} Literal verbatim JSON returned by the model:",
                "",
                *_json_block(rep),
                "",
            ]

        lines += _render_taken_up(rlog.get("taken_up"), ep["residents"], f"### Round {rnum} — Taken Up by the Narrator")

        # 4.x.3 Narrator Judge (verbatim JSON)
        lines += [
            f"### Round {rnum}C — Narrator Step A: Judge What Needs Rolls",
            "",
            f"> [!info] Author: Narrator model (`narrator.judge.r{rnum}`)",
            "> The Narrator read every resident's intention and decided which actions are genuinely uncertain, whether anything triggers a Holding (Nerve) roll, and whether any pair in the same place starts a direct Exchange (without rolling any dice itself). Literal verbatim JSON returned by the Narrator:",
            "",
            *_json_block(rlog.get("judgments") or {}),
            "",
        ]

        # 4.x.4 Python Code Dice Rolls & Happening Turns
        lines += [
            f"### Round {rnum}D — Dice Rolls & Happening Turns",
            "",
            "> [!note] Author: Python code (`tools/venus_dice.py`)",
            "> Python executed every roll requested by `narrator.judge` (applying exact `good_at`/`poor_at` overrides and conditions from `rules/dice.toml`), plus rolled how each active happening turns this round.",
            "",
        ]
        for rl in rlog.get("roll_lines") or ["(No uncertain rolls requested.)"]:
            lines.append(f"- {rl}")
        for hn, ht in (rlog.get("happening_turns") or {}).items():
            lines.append(f"- **Happening turn** (*{hn}*): rolled **`{ht}`**")
        lines.append("")

        # 4.x.5 Exchanges (if any)
        if rlog.get("exchanges"):
            lines += [f"### Round {rnum}E — Direct Exchanges (Turn-Taking Sub-Loop)", ""]
            for ex in rlog["exchanges"]:
                ex_focus = (ex.get("focus") or "").strip()
                focus_hdr = f" — *focus: {ex_focus}*" if ex_focus and ex_focus.lower() != "each other" else ""
                lines += [
                    f"#### Exchange `{ex['id']}` at **{ex['place']}** ({' ↔ '.join(ex['participants'])}){focus_hdr}",
                    "",
                ]
                for b in ex["beats"]:
                    sp, ls = b["speaker"], b["listener"]
                    sp_nm = (ep["residents"].get(sp) or {}).get("name", sp)
                    ls_nm = (ep["residents"].get(ls) or {}).get("name", ls)
                    med_obj = {
                        "what_they_did": b["what_they_did"],
                        "how_it_landed": b["how_it_landed"],
                    }
                    lines += [
                        f"##### Beat {b['beat']} (`{sp}` → `{ls}`)",
                        "",
                        "> [!note] Author: Python code (`tools/venus_narrator.py` + `venus_dice.py`) · Communication check",
                        f"> {b['comm']}",
                        *([f"> `triggers_holding` was not acted on: {b['holding_ignored']}."] if b.get("holding_ignored") else []),
                        "",
                        f"> [!info] Author: Narrator model (`narrator.exchange.{ex['id']}.b{b['beat']}`)",
                        f"> Translated **{sp_nm}**'s outward gesture into strictly what **{ls_nm}** visibly perceived (withholding private thoughts). Literal output:",
                        "",
                        *_json_block(med_obj),
                        "",
                        f"> [!tip] Author: Resident model — **{ls_nm}** (`{ls}.exchange.{ex['id']}.b{b['beat']}`, sealed thread)",
                        "> Literal verbatim JSON returned by the listener:",
                        "",
                        *_json_block(b["listener_reply"]),
                        "",
                    ]

        # 4.x.6 Narrator Resolve (verbatim JSON)
        res = rlog.get("resolved") or {}
        lines += [
            f"### Round {rnum}F — Narrator Step C: Resolve Round",
            "",
            f"> [!info] Author: Narrator model (`narrator.resolve.r{rnum}`)",
            "> Given the exact dice outcomes, exchange summaries, and rolled happening turns, the Narrator wrote each resident's sensory outcome, outward `visible_activity`, happening updates, and whether the episode has settled. Literal verbatim JSON returned by the Narrator:",
            "",
            *_json_block(rlog.get("resolve_reply", res)),
            "",
        ]

    # 5. Private Journals (verbatim JSON)
    lines += ["---", "", "## 5. Private Journals (Sealed End-of-Episode Reflections)", ""]
    for r in ep["active_residents"]:
        info = ep["residents"][r]
        j = info["journal"] or {}
        lines += [
            f"### {info['name']} (`{r}.journal`) — ending at **{info['ending_place']}**",
            "",
            f"> [!tip] Author: Resident model — **{info['name']}** (`{r}.journal`, private sealed thread)",
            "> No other resident ever sees this journal. Literal verbatim JSON returned by the model:",
            "",
            *_json_block(j),
            "",
        ]

    # 6. Chronicler (when run) + Complete Dice Log & Candidate Memory Records (Python code)
    next_sec = 6
    if chronicler_summary is not None:
        lines += _render_chronicler_detail_section(chronicler_summary)
        next_sec = 7

    if rolls:
        lines += [
            "---",
            "",
            f"## {next_sec}. Complete Seeded Dice Log (Python Code Audit)",
            "",
            "> [!note] Author: Python code (`tools/venus_dice.py` · `dice-rolls.json`)",
            f"> Every single random roll in this episode in exact sequence (`seed = {ep['dice_seed']}`), reproducible bit-for-bit:",
            "",
        ]
        for r in rolls:
            lines.append(f"- {_format_code_roll(r)}")
        lines.append("")
        next_sec += 1

    if memory_records is not None:
        lines += [
            "---",
            "",
            f"## {next_sec}. Candidate Memory Records Produced (Python Code Audit)",
            "",
            "> [!note] Author: Python code (`tools/venus_memory.py` · `memory-records.jsonl`)",
            f"> Built **{len(memory_records)}** visibility-gated memory records (`journal`, `perceived`, `exchange`), each strictly locked to `visible_to: [perspective]` so no resident can ever recall another's private record:",
            "",
            *_json_block(memory_records),
            "",
        ]

    return "\n".join(lines) + "\n"


def rerender_episode_dir(ep_dir: Path) -> Path:
    """Re-render EPISODE-TRANSCRIPT.md from an existing saved episode folder without calling Ollama."""
    ep = json.loads((ep_dir / "episode.json").read_text(encoding="utf-8"))
    div = vchron._resolve_divination_for_episode(ep, ep_dir)
    dice_path = ep_dir / "dice-rolls.json"
    dice_log = json.loads(dice_path.read_text(encoding="utf-8")).get("rolls", []) if dice_path.exists() else []
    mem_path = ep_dir / "memory-records.jsonl"
    mem_records = (
        [json.loads(l) for l in mem_path.read_text(encoding="utf-8").splitlines() if l.strip()]
        if mem_path.exists() else None
    )
    chron_path = ep_dir / "chronicler-summary.json"
    chron_summary = json.loads(chron_path.read_text(encoding="utf-8")) if chron_path.exists() else None
    out = ep_dir / "EPISODE-TRANSCRIPT.md"
    out.write_text(
        render_transcript(ep, div, dice_log=dice_log, memory_records=mem_records, chronicler_summary=chron_summary),
        encoding="utf-8",
    )
    return out


# ============================================================================
# CLI
# ============================================================================

def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--day", help="YYYY-MM-DD: use the latest diviner run for that day")
    src.add_argument("--divination", help="folder name under private/diviner/")
    src.add_argument("--sample", action="store_true", help="use world/fixtures/sample-divination.json")
    src.add_argument("--rerender", help="folder name under private/night/episode/ to re-render EPISODE-TRANSCRIPT.md")
    parser.add_argument("--episode", type=int, default=None, help="episode number (default: ledger last_episode + 1, or 1)")
    parser.add_argument("--seed", type=int, help="dice seed for reproducible rolls")
    parser.add_argument("--tired", action="store_true", help="apply late-night tiredness")
    parser.add_argument("--residents", help="comma-separated resident slugs (omit for full cast with supporting whereabouts)")
    parser.add_argument("--min-rounds", type=int, default=2)
    parser.add_argument("--max-rounds", type=int, default=3)
    parser.add_argument("--max-exchange-beats", type=int, default=4)
    parser.add_argument("--model", default="gemma4:26b")
    parser.add_argument("--num-ctx", type=int, default=65536)
    parser.add_argument("--temperature", type=float, default=0.8)
    parser.add_argument("--think", action="store_true")
    parser.add_argument("--no-embed", action="store_true")
    parser.add_argument("--dry-run", action="store_true", help="roll cast & assemble Narrator prompt without calling Ollama")
    parser.add_argument("--snapshot", action="store_true", help="keep a timestamped copy instead of refreshing in place")
    parser.add_argument("--chronicle", action="store_true", help="run venus_chronicler after the episode completes (rehearsal unless --apply)")
    parser.add_argument("--apply", action="store_true", help="when used with --chronicle, commit Chronicler updates to world/")
    parser.add_argument("--confirm-mode-change", action="store_true")
    args = parser.parse_args(argv)

    if args.rerender:
        target = Path(args.rerender)
        ep_dir = target if target.is_dir() else OUTPUT / args.rerender
        out = rerender_episode_dir(ep_dir)
        print(f"Re-rendered full author-labelled transcript -> {out}")
        return 0

    if args.sample:
        divination, source_label, tag_prefix, late = vn.sample_divination(), "world/fixtures/sample-divination.json", "sample", False
    else:
        div_run = vd.OUTPUT / args.divination if args.divination else vn._latest_divination(args.day)
        divination = json.loads((div_run / vd.HANDOFF_FILE).read_text(encoding="utf-8"))
        source_label, tag_prefix = str(div_run.relative_to(REPO)), div_run.name.split("_")[0]
        late = vn._divination_late_night(div_run)

    ep_num = args.episode if args.episode is not None else vchron.next_episode_number(config.story_paths()["story"])
    residents_override = [r.strip() for r in args.residents.split(",") if r.strip()] if args.residents else None
    base_name = f"ep{ep_num:03d}-{tag_prefix}" + ("-dry-run" if args.dry_run else "")
    run_name = f"{base_name}_{time.strftime('%Y%m%d-%H%M%S')}" if args.snapshot else base_name
    out_dir = OUTPUT / run_name

    caller = None if args.dry_run else _default_ollama_caller(args.model, args.num_ctx, args.temperature, args.think)
    run_episode(
        divination=divination,
        source_label=source_label,
        episode_num=ep_num,
        seed=args.seed,
        tired=bool(args.tired or late),
        residents_override=residents_override,
        min_rounds=args.min_rounds,
        max_rounds=args.max_rounds,
        max_exchange_beats=args.max_exchange_beats,
        no_embed=args.no_embed,
        caller=caller,
        continuity_caller=None if args.dry_run else _default_ollama_caller("gemma4:26b", 65536, 0.2, False),
        out_dir=out_dir,
        dry_run=args.dry_run,
        confirm_mode_change=args.confirm_mode_change,
    )
    if args.chronicle:
        chron_caller = None if args.dry_run else vchron._default_ollama_caller(args.model, args.num_ctx, 0.5, args.think)
        vchron.run_chronicler(
            ep_dir=out_dir,
            divination=divination,
            apply=args.apply,
            dry_run=args.dry_run,
            no_embed=args.no_embed,
            caller=chron_caller,
            model_name=args.model,
            confirm_mode_change=args.confirm_mode_change,
        )
    return 0


if __name__ == "__main__":
    with vc.resumable():
        sys.exit(main())

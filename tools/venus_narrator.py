"""Pieces 3, 4 & 7: Narrator, Exchanges, and full-cast episode orchestration.

Runs a complete multi-resident episode from a divination through:
  1. Supporting-cast whereabouts & draw-in rolls + mood rolls + housemate opening order
  2. Sealed Opening turns (`resident.opening`) for every active resident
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
import shutil
import sys
import time
from pathlib import Path
from typing import Any, Callable

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config  # noqa: E402
import venus_context as vctx  # noqa: E402
import venus_currents as vc  # noqa: E402
import venus_dice as vdice  # noqa: E402
import venus_diviner as vd  # noqa: E402
import venus_memory as vm  # noqa: E402
import venus_night as vn  # noqa: E402

REPO = config.REPO
OUTPUT = REPO / "private" / "night" / "episode"

CORE_RESIDENTS = ["cat", "octopus", "inkblob"]
SUPPORTING_RESIDENTS = ["axolotl", "anglerfish", "jellyfish"]
STATS = ["perception", "nimbleness", "wits", "rapport", "nerve"]
DIFFICULTIES = list(vdice.load_rules()["attempt"]["ladder"])
TEMP_CONDITIONS = ["soaked", "shaken"]


# ============================================================================
# Helpers: divination normalization, dice prose, exception matching
# ============================================================================

def normalize_divination_places(divination: dict, valid_places: set[str]) -> dict:
    """Return a deep copy of `divination` with legacy place names mapped onto current seed §5 names."""
    out = copy.deepcopy(divination)
    for h in out.get("happenings") or []:
        if h.get("where"):
            h["where"] = vn._normalize_place(h["where"], valid_places)
        for s in h.get("how_it_can_be_sensed") or []:
            if s.get("from"):
                s["from"] = vn._normalize_place(s["from"], valid_places)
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
    """Keep only `applies` phrases that match an actual good_at/poor_at on the sheet or active conditions."""
    valid: list[str] = []
    for phrase in requested or []:
        if not isinstance(phrase, str) or not phrase.strip():
            continue
        try:
            vdice.find_applies(character, stat, [phrase], conditions)
            if phrase not in valid:
                valid.append(phrase)
        except ValueError:
            continue
    return valid


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


# ============================================================================
# Narrator JSON Schemas
# ============================================================================

def judge_schema(active_residents: list[str], active_happenings: list[str], valid_places: list[str]) -> dict:
    res_enum = list(active_residents)
    hap_enum = list(active_happenings) if active_happenings else [""]
    return {
        "type": "object",
        "properties": {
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
                        "toward": {"type": ["string", "null"], "enum": res_enum + [None]},
                        "what": {"type": "string"},
                    },
                    "required": ["resident", "needs_roll", "stat", "difficulty", "applies", "toward", "what"],
                },
            },
            "holding_checks": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "resident": {"type": "string", "enum": res_enum},
                        "applies": {"type": "array", "items": {"type": "string"}},
                        "touched": {"type": "string"},
                        "what": {"type": "string"},
                    },
                    "required": ["resident", "applies", "touched", "what"],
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
                    },
                    "required": ["participants", "place", "focus", "why"],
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
                    },
                    "required": ["a", "a_stat", "b", "b_stat", "what"],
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
                    },
                    "required": ["resident", "happening", "level"],
                },
            },
        },
        "required": ["action_judgments", "holding_checks", "exchanges", "contests", "keen_on"],
    }


def resolve_schema(active_residents: list[str], valid_places: list[str]) -> dict:
    res_enum = list(active_residents)
    return {
        "type": "object",
        "properties": {
            "outcomes": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "resident": {"type": "string", "enum": res_enum},
                        "new_place": {"type": "string", "enum": valid_places},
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
                        "conditions_add": {"type": "array", "items": {"type": "string", "enum": TEMP_CONDITIONS}},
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
                "items": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string"},
                        "still_active": {"type": "boolean"},
                        "sensed_by_place": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "from": {"type": "string", "enum": valid_places},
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
                        "place": {"type": "string", "enum": valid_places},
                        "event": {"type": "string"},
                    },
                    "required": ["place", "event"],
                },
            },
            "scene_summary": {"type": "string"},
            "episode_settled": {"type": "boolean"},
            "settled_reason": {"type": "string"},
        },
        "required": ["outcomes", "happening_updates", "room_events", "scene_summary", "episode_settled", "settled_reason"],
    }


def exchange_mediation_schema() -> dict:
    return {
        "type": "object",
        "properties": {
            "what_they_did": {"type": "string"},
            "how_it_landed": {"type": "string"},
            "triggers_holding": {"type": "boolean"},
            "holding_touched": {"type": ["string", "null"]},
        },
        "required": ["what_they_did", "how_it_landed", "triggers_holding", "holding_touched"],
    }


# ============================================================================
# Supporting Cast Whereabouts & Draw-in (Piece 7)
# ============================================================================

def roll_supporting_cast(
    dice: vdice.Dice,
    characters: dict[str, dict],
    divination: dict,
    core_places: dict[str, str],
    supporting_ids: list[str],
) -> tuple[dict[str, str], list[str]]:
    """Roll whereabouts (doubled where happenings reach) and optional draw-in for supporting cast.

    Returns ({resident_id: starting_place}, [away_resident_ids]).
    """
    happening_places: set[str] = set()
    for h in divination.get("happenings") or []:
        if h.get("where"):
            happening_places.add(h["where"])
        for s in h.get("how_it_can_be_sensed") or []:
            if s.get("from"):
                happening_places.add(s["from"])

    active_places: dict[str, str] = {}
    away: list[str] = []
    for res_id in supporting_ids:
        ch = characters[res_id]
        wb = ch.get("whereabouts") or {}
        if not wb:
            known = ch.get("world", {}).get("known_places") or []
            if known:
                active_places[res_id] = known[0]
            continue
        calling = [p for p in wb if p != "away" and p in happening_places]
        chosen = dice.whereabouts(res_id, calling=calling)

        # Draw-in check if this supporting resident already has closeness >= 1 with an active resident
        drawn_place = None
        for other, rel in sorted((ch.get("relationships") or {}).items()):
            if int(rel.get("closeness", 0)) >= 1 and other in core_places:
                candidate = core_places[other]
                if candidate in wb and dice.draw_in(res_id, other):
                    drawn_place = candidate
                    break
        final_place = drawn_place or chosen
        if final_place == "away":
            away.append(res_id)
        else:
            active_places[res_id] = final_place
    return active_places, away


# ============================================================================
# Episode Runner (Pieces 3, 4 & 7)
# ============================================================================

ModelCaller = Callable[[str, list[dict], dict], dict]


def _default_ollama_caller(model: str, num_ctx: int, temperature: float, think: bool) -> ModelCaller:
    def call(label: str, messages: list[dict], schema: dict) -> dict:
        resp = vc.call_ollama(model, messages, num_ctx, temperature, think, schema=schema)
        content = resp.get("message", {}).get("content", "")
        sec = round((resp.get("total_duration") or 0) / 1e9, 1)
        try:
            parsed = json.loads(content)
        except ValueError as exc:
            raise RuntimeError(f"{label} did not return valid JSON ({sec}s): {content[:300]!r}") from exc
        return {"parsed": parsed, "raw": resp, "seconds": sec}
    return call


def _eligible_places_for(res_id: str, characters: dict, cast: dict, all_places: list[str], forced_place: str | None = None) -> list[str]:
    if forced_place:
        return [forced_place]
    known = characters[res_id].get("world", {}).get("known_places")
    wb_places = [p for p in characters[res_id].get("whereabouts", {}) if p != "away"]
    if wb_places and known:
        return [p for p in wb_places if p in known] or list(known)
    if known:
        return list(known)
    return wb_places or vctx.resolve_home_places(cast[res_id]["zones"], all_places)


def run_episode(
    *,
    divination: dict,
    source_label: str,
    episode_num: int = 1,
    seed: int | None = None,
    tired: bool = False,
    residents_override: list[str] | None = None,
    min_rounds: int = 2,
    max_rounds: int = 3,
    max_exchange_beats: int = 4,
    no_embed: bool = False,
    caller: ModelCaller | None = None,
    out_dir: Path | None = None,
    dry_run: bool = False,
    verbose: bool = True,
) -> dict[str, Any]:
    """Run a full multi-resident episode with Narrator, Exchanges, Dice, and Journals."""
    if verbose and hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(line_buffering=True)
        except Exception:
            pass
    paths = config.story_paths()
    wb, story_dir = paths["worldbuilding"], paths["story"]
    shared, characters = vctx.load_characters(wb)
    seed_text = (wb / "seed.md").read_text(encoding="utf-8")
    cast = vctx.extract_cast_entries(seed_text)
    all_places = vctx.seed_places_list(seed_text)
    valid_places = set(all_places)
    places_toml = vctx.load_places(wb)
    cond_defs = vctx.load_conditions()

    div = normalize_divination_places(divination, valid_places)
    dice = vdice.Dice(seed=seed, characters=characters)

    # Determine core + supporting cast
    if residents_override:
        core_ids = [r for r in residents_override if r in characters]
        supporting_ids: list[str] = []
    else:
        core_ids = [r for r in CORE_RESIDENTS if r in characters]
        supporting_ids = [r for r in SUPPORTING_RESIDENTS if r in characters]

    # Memory store + optional embedder
    stored_memories = vm.load_memory_store(story_dir)
    embedder, embed_status = vn._try_embedder(no_embed or not stored_memories)
    ecfg, mcfg = config.embedding_settings(), config.memory_settings()

    def recall_for(res_id: str, place: str | None, others: list[str], texts: list[str]) -> vm.RetrievalResult:
        q_text, q_tags = vm.turn_query(place=place, others_here=others, texts=texts)
        return vm.recall(
            stored_memories, resident_id=res_id, mode=mcfg["mode"], recent_count=mcfg["recent_count"],
            query_text=q_text, query_tags=q_tags, embedder=embedder,
            min_score=ecfg["min_score"] if embedder else 0.25,
            max_items=ecfg["max_items"], max_chars=ecfg["max_chars"],
        )

    # ---- Phase 0: Core opening order, supporting cast whereabouts, moods ----
    opening_order = dice.evening_order(core_ids) if len(core_ids) > 1 else list(core_ids)
    # Roll moods for core first; supporting cast rolls moods if they arrive
    resident_state: dict[str, dict[str, Any]] = {}
    for res_id in opening_order:
        rolled_mood = dice.mood(res_id, characters[res_id]["moods"], shared["tired_moods"] if tired else None)
        conds = [dict(cond_defs["tired"])] if tired else []
        resident_state[res_id] = {
            "id": res_id,
            "name": cast[res_id]["name"],
            "mood": rolled_mood["mood"],
            "conditions": conds,
            "place": None,
            "visible_activity": "",
            "last_outcome": "",
            "holding_reaction": None,
            "messages": [],
            "opening": None,
            "journal": None,
        }

    # For dry-run, also roll supporting cast now so we can inspect the full Narrator system prompt
    if dry_run:
        sup_places, away_ids = roll_supporting_cast(dice, characters, div, {}, supporting_ids)
        for res_id, place in sup_places.items():
            rolled_mood = dice.mood(res_id, characters[res_id]["moods"], shared["tired_moods"] if tired else None)
            conds = [dict(cond_defs["tired"])] if tired else []
            resident_state[res_id] = {
                "id": res_id, "name": cast[res_id]["name"], "mood": rolled_mood["mood"],
                "conditions": conds, "place": place, "visible_activity": "", "last_outcome": "",
                "holding_reaction": None, "messages": [], "opening": None, "journal": None,
            }
        active_ids = opening_order + list(sup_places)
        narr_sys = vctx.assemble_context("narrator.system", active_residents=active_ids, divination=div)
        if out_dir:
            vn._prepare_dir(out_dir)
            (out_dir / "narrator-system.md").write_text(narr_sys.render_annotated(base_dir=out_dir), encoding="utf-8")
            (out_dir / "narrator-system-verbatim.txt").write_text(narr_sys.verbatim, encoding="utf-8")
            dice.save(out_dir / "dice-rolls.json")
        if verbose:
            print(f"Dry-run ready ({source_label}); seed={dice.seed}")
            print(f"  Active cast: {', '.join(active_ids)}" + (f" | Away: {', '.join(away_ids)}" if away_ids else ""))
            print(f"  Narrator system prompt: {len(narr_sys.verbatim):,} chars (~{round(len(narr_sys.verbatim)/4):,} tok)")
            if out_dir:
                print(f"  Output: {out_dir}")
        return {"dry_run": True, "active": active_ids, "away": away_ids, "narrator_system_chars": len(narr_sys.verbatim)}

    assert caller is not None, "caller is required when dry_run=False"

    if verbose:
        print(f"=== Episode {episode_num} ({source_label}) · seed={dice.seed} · RAG={embed_status} ===")

    # ---- Phase 1: Opening Turns (core housemates in rolled order, then supporting cast) ----
    prior_leavers: list[tuple[str, str]] = []
    core_chosen_places: dict[str, str] = {}

    def run_opening(res_id: str, forced_place: str | None = None, leavers: list[tuple[str, str]] = ()) -> None:
        st = resident_state[res_id]
        eligible = _eligible_places_for(res_id, characters, cast, all_places, forced_place=forced_place)
        common = dict(resident_id=res_id, mood=st["mood"], conditions=st["conditions"], divination=div)
        sys_p = vctx.assemble_context("resident.system", **common)
        mem_open = recall_for(res_id, None, [], [div.get("venus_message", ""), div.get("sky_and_weather", "")])
        open_p = vctx.assemble_context(
            "resident.opening", **common, prior_leavers=list(leavers), eligible_places=eligible, memory_result=mem_open
        )
        msgs = [
            {"role": "system", "content": sys_p.verbatim.strip()},
            {"role": "user", "content": open_p.verbatim.strip()},
        ]
        res = caller(f"{res_id}.opening", msgs, vn.evening_schema(eligible))
        reply = res["parsed"]
        msgs.append({"role": "assistant", "content": json.dumps(reply, ensure_ascii=False, indent=1)})
        st["messages"] = msgs
        st["opening"] = reply
        st["place"] = reply["where_i_go"]
        st["last_outcome"] = f"You settled in at {st['place']}."
        st["visible_activity"] = f"Settling into {st['place']}."
        if verbose:
            print(f"  [Opening] {st['name']:14} ({st['mood']:13}) -> {st['place']} ({res['seconds']}s)")

    for res_id in opening_order:
        run_opening(res_id, leavers=prior_leavers)
        core_chosen_places[res_id] = resident_state[res_id]["place"]
        prior_leavers.append((resident_state[res_id]["name"], resident_state[res_id]["place"]))

    sup_places, away_ids = roll_supporting_cast(dice, characters, div, core_chosen_places, supporting_ids)
    for res_id, start_place in sup_places.items():
        rolled_mood = dice.mood(res_id, characters[res_id]["moods"], shared["tired_moods"] if tired else None)
        conds = [dict(cond_defs["tired"])] if tired else []
        resident_state[res_id] = {
            "id": res_id, "name": cast[res_id]["name"], "mood": rolled_mood["mood"],
            "conditions": conds, "place": start_place, "visible_activity": "", "last_outcome": "",
            "holding_reaction": None, "messages": [], "opening": None, "journal": None,
        }
        run_opening(res_id, forced_place=start_place, leavers=())

    active_ids = opening_order + list(sup_places)
    if verbose and away_ids:
        print(f"  [Whereabouts] Sitting this episode out (away): {', '.join(away_ids)}")

    # Assemble Narrator system prompt once for the episode
    narr_sys = vctx.assemble_context("narrator.system", active_residents=active_ids, divination=div)
    narrator_base_msg = {"role": "system", "content": narr_sys.verbatim.strip()}

    # Track live happenings, visible room events, and generated memory records
    active_happenings = copy.deepcopy(div.get("happenings") or [])
    keen_map: dict[tuple[str, str], str] = {}
    room_events_by_place: dict[str, list[str]] = {}
    rounds_log: list[dict[str, Any]] = []
    candidate_memories: list[dict] = []
    exchange_counter = 0

    # ---- Phase 2: Rounds ----
    for round_num in range(1, max_rounds + 1):
        if verbose:
            print(f"\n--- Round {round_num} ---")

        # 2a. Catching rolls for every active resident
        round_notices: dict[str, list[dict]] = {}
        round_catch_details: dict[str, list[dict]] = {}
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
                sensed_by_place = {s["from"]: s for s in h.get("how_it_can_be_sensed") or []}
                if place in sensed_by_place:
                    r = dice.catch(res_id, keen_on=keen, from_neighbour=False, conditions=st["conditions"], what=h_name)
                    entry = sensed_by_place[place]
                    details.append({"happening": h_name, "from": place, "from_neighbour": False, "outcome": r.outcome, "total": r.total, "natural": r.natural})
                    if r.outcome in ("full", "edge"):
                        txt = entry["what"] if r.outcome == "full" else entry["edge"]
                        notices.append({"number": len(notices) + 1, "happening": h_name, "caught": r.outcome, "text": txt, "place": place})
                else:
                    adj = next((nb for nb in sorted(neighbours) if nb in sensed_by_place), None)
                    if adj:
                        r = dice.catch(res_id, keen_on=keen, from_neighbour=True, conditions=st["conditions"], what=f"{h_name} (from {adj})")
                        entry = sensed_by_place[adj]
                        details.append({"happening": h_name, "from": adj, "from_neighbour": True, "outcome": r.outcome, "total": r.total, "natural": r.natural})
                        if r.outcome != "nothing":
                            notices.append({"number": len(notices) + 1, "happening": h_name, "caught": "edge", "text": entry["edge"], "place": adj})
            round_notices[res_id] = notices
            round_catch_details[res_id] = details

        # 2b. Sealed Resident Round turns
        round_replies: dict[str, dict] = {}
        for res_id in active_ids:
            st = resident_state[res_id]
            place = st["place"]
            known_set = set(characters[res_id].get("world", {}).get("known_places") or all_places)
            neighbours = [nb for nb in places_toml.get(place, {}).get("neighbours", []) if nb in known_set or res_id == "anglerfish"]
            others_here_ids = [o for o in active_ids if o != res_id and resident_state[o]["place"] == place]
            others_here = [
                {"who": resident_state[o]["name"], "doing": resident_state[o]["visible_activity"]}
                for o in others_here_ids
            ]
            place_events = list(room_events_by_place.get(place, []))
            rd_data = {
                "place": place,
                "neighbours": neighbours,
                "others_here": others_here,
                "previous_outcome": st["last_outcome"],
                "room_events": place_events,
                "holding_reaction": st["holding_reaction"],
                "notices": [{"number": n["number"], "text": n["text"]} for n in round_notices[res_id]],
            }
            mem_rnd = recall_for(
                res_id, place,
                others_here_ids,
                [n["text"] for n in round_notices[res_id]]
                + ([st["last_outcome"]] if st["last_outcome"] else [])
                + place_events,
            )
            common = dict(resident_id=res_id, mood=st["mood"], conditions=st["conditions"], divination=div)
            rnd_p = vctx.assemble_context("resident.round", **common, round_data=rd_data, memory_result=mem_rnd)
            st["messages"].append({"role": "user", "content": rnd_p.verbatim.strip()})
            res = caller(f"{res_id}.round{round_num}", st["messages"], vn.round_schema(len(round_notices[res_id]), neighbours))
            reply = res["parsed"]
            st["messages"].append({"role": "assistant", "content": json.dumps(reply, ensure_ascii=False, indent=1)})
            st["holding_reaction"] = None  # consumed this round
            round_replies[res_id] = reply

            # Record enriched perceived memories now that we have the resident's own reading
            reply_notices_by_num = {
                (rn.get("notice") if rn.get("notice") is not None else rn.get("number")): rn
                for rn in (reply.get("notices") or []) if isinstance(rn, dict)
            }
            for n in round_notices[res_id]:
                rn = reply_notices_by_num.get(n["number"]) or {}
                reading = (rn.get("how_i_read_it") or "").strip()
                why = (rn.get("why") or "").strip()
                mem_parts = [f"At {place}, I noticed: {n['text'].strip()}"]
                if reading:
                    mem_parts.append(f"How I made sense of it: {reading}")
                if why:
                    mem_parts.append(f"How it felt: {why}")
                candidate_memories.append({
                    "id": f"ep{episode_num:03d}-r{round_num}-{vctx.slug(n['happening'])}-{res_id}",
                    "episode": episode_num,
                    "kind": "perceived",
                    "perspective": res_id,
                    "visible_to": [res_id],
                    "places": [place],
                    "characters": sorted({res_id, *others_here_ids}),
                    "tags": [f"caught:{n['caught']}", vctx.slug(n["happening"])],
                    "caught": n["caught"],
                    "source": n["happening"],
                    "text": " ".join(mem_parts),
                })

            if verbose:
                mv = f" -> move_to={reply['move_to']}" if reply.get("move_to") else ""
                print(f"  [Resident] {st['name']:14} @ {place} ({len(round_notices[res_id])} caught){mv} ({res['seconds']}s)")

        # 2c. Narrator Step A — Judge what needs rolls
        judge_data = {
            "round_num": round_num,
            "max_rounds": max_rounds,
            "active_happenings": active_happenings,
            "residents": {
                r: {
                    "place": resident_state[r]["place"],
                    "mood": resident_state[r]["mood"],
                    "conditions": resident_state[r]["conditions"],
                    "reply": round_replies[r],
                }
                for r in active_ids
            },
        }
        judge_p = vctx.assemble_context("narrator.judge", active_residents=active_ids, divination=div, narrator_data=judge_data)
        judge_res = caller(
            f"narrator.judge.r{round_num}",
            [narrator_base_msg, {"role": "user", "content": judge_p.verbatim.strip()}],
            judge_schema(active_ids, [h["name"] for h in active_happenings], all_places),
        )
        judgments = judge_res["parsed"]
        if verbose:
            print(f"  [Narrator Judge] ({judge_res['seconds']}s): "
                  f"{sum(1 for a in judgments['action_judgments'] if a['needs_roll'])} roll(s), "
                  f"{len(judgments['holding_checks'])} holding, {len(judgments['exchanges'])} exchange(s)")

        # Update keen_on map for next round
        for k in judgments.get("keen_on") or []:
            keen_map[(k["resident"], k["happening"])] = k["level"]

        # 2d. Code rolls ALL requested dice
        roll_lines: list[str] = []
        failed_holdings: dict[str, str] = {}

        for aj in judgments.get("action_judgments") or []:
            r_id = aj["resident"]
            if not aj.get("needs_roll") or not aj.get("stat") or not aj.get("difficulty"):
                roll_lines.append(f"{r_id}: {aj.get('what', 'ordinary action')} -> **no roll needed (simply happens)**")
                continue
            ch = characters[r_id]
            conds = resident_state[r_id]["conditions"]
            applies = filter_valid_applies(ch, aj["stat"], aj.get("applies") or [], conds)
            toward = aj.get("toward")
            if toward and (aj["stat"] != "rapport" or toward not in ch.get("relationships", {})):
                toward = None
            r = dice.attempt(r_id, aj["stat"], aj["difficulty"], applies=applies, conditions=conds, toward=toward, what=aj.get("what", ""))
            roll_lines.append(format_roll_for_narrator(r))

        for hc in judgments.get("holding_checks") or []:
            r_id = hc["resident"]
            ch = characters[r_id]
            conds = resident_state[r_id]["conditions"]
            applies = filter_valid_applies(ch, "nerve", hc.get("applies") or [], conds)
            r = dice.hold(r_id, applies=applies, conditions=conds, what=hc.get("what", ""))
            roll_lines.append(format_roll_for_narrator(r) + f" [touched: {hc.get('touched', '')}]")
            if r.outcome == "reaction":
                failed_holdings[r_id] = hc.get("touched", "their nerve")

        for ct in judgments.get("contests") or []:
            a_id, b_id = ct["a"], ct["b"]
            if resident_state[a_id]["place"] != resident_state[b_id]["place"]:
                continue
            cres = dice.contest(
                {"who": a_id, "stat": ct["a_stat"], "conditions": resident_state[a_id]["conditions"]},
                {"who": b_id, "stat": ct["b_stat"], "conditions": resident_state[b_id]["conditions"]},
                what=ct.get("what", ""),
            )
            roll_lines.append(f"contest ({a_id} vs {b_id}): {ct.get('what', '')} -> **{cres['outcome']}** (gap {cres['gap']})")

        happening_turns: dict[str, str] = {}
        for h in active_happenings:
            happening_turns[h["name"]] = dice.turn(h["name"])

        # 2e. Piece 4 — Exchanges sub-loop (2+ participants, or group inquiry around a shared focus)
        exchange_summaries: list[str] = []
        round_exchanges_log: list[dict] = []
        exchange_retreats: dict[str, list[str]] = {}
        seen_groups: set[tuple[str, ...]] = set()
        for ex_req in judgments.get("exchanges") or []:
            raw_parts = ex_req.get("participants")
            if not raw_parts:
                # Backwards-compatible fallback for pair-shaped requests
                raw_parts = [p for p in (ex_req.get("initiator"), ex_req.get("responder")) if p]
            dedup_parts: list[str] = []
            for p in raw_parts:
                if p in resident_state and p not in dedup_parts:
                    dedup_parts.append(p)
            if len(dedup_parts) < 2:
                continue
            ex_place = resident_state[dedup_parts[0]]["place"]
            participants = [p for p in dedup_parts if resident_state[p]["place"] == ex_place]
            if len(participants) < 2:
                continue
            group_key = tuple(sorted(participants))
            if group_key in seen_groups:
                continue
            seen_groups.add(group_key)

            focus = (ex_req.get("focus") or "each other").strip()
            exchange_counter += 1
            ex_id = f"ex{exchange_counter}"

            beats_by_resident: dict[str, list[dict]] = {p: [] for p in participants}
            ex_transcript_beats: list[dict] = []
            active_participants = list(participants)
            speaker_idx = 0
            speaker = active_participants[0]
            speaker_action = round_replies[speaker].get("what_i_do", ex_req.get("why", ""))
            # Record initiator's opening action once (no duplicate "I responded:" lines!)
            beats_by_resident[speaker].append({"i_began": speaker_action})

            for beat_idx in range(1, max_exchange_beats + 1):
                if len(active_participants) < 2:
                    break
                listener_idx = (speaker_idx + 1) % len(active_participants)
                listener = active_participants[listener_idx]
                also_present_ids = [p for p in active_participants if p not in (speaker, listener)]
                also_present_names = [resident_state[p]["name"] for p in also_present_ids]

                # Communication roll: housemates read everyday cues with no roll; strangers roll Fairly Hard Rapport
                rel_sp = characters[speaker].get("relationships", {}).get(listener)
                rel_ls = characters[listener].get("relationships", {}).get(speaker)
                is_housemates = bool((rel_sp and rel_sp.get("group") == "housemate") or (rel_ls and rel_ls.get("group") == "housemate"))
                if is_housemates:
                    rel_summary = f"housemates (closeness {rel_sp.get('closeness', 0):+d}; everyday cues clear without a roll)"
                    comm_summary = "clear housemate cue (no roll needed)"
                else:
                    toward_arg = listener if listener in characters[speaker].get("relationships", {}) else None
                    rel_summary = (
                        f"acquaintances (closeness {rel_sp.get('closeness', 0):+d})"
                        if rel_sp else "strangers (unfamiliar species; Fairly Hard Rapport)"
                    )
                    comm_roll = dice.attempt(
                        speaker, "rapport", "fairly hard",
                        conditions=resident_state[speaker]["conditions"],
                        toward=toward_arg,
                        what=f"non-verbal signal to {listener}",
                    )
                    comm_summary = format_roll_for_narrator(comm_roll)

                ex_med_data = {
                    "place": ex_place,
                    "speaker": speaker,
                    "speaker_name": resident_state[speaker]["name"],
                    "listener": listener,
                    "listener_name": resident_state[listener]["name"],
                    "also_present": also_present_names,
                    "focus": focus,
                    "relationship_summary": rel_summary,
                    "roll_summary": comm_summary,
                    "speaker_action": speaker_action,
                }
                med_p = vctx.assemble_context("narrator.exchange", active_residents=active_ids, divination=div, narrator_data=ex_med_data)
                med_res = caller(
                    f"narrator.exchange.{ex_id}.b{beat_idx}",
                    [narrator_base_msg, {"role": "user", "content": med_p.verbatim.strip()}],
                    exchange_mediation_schema(),
                )
                med = med_res["parsed"]

                # Optional Holding check on listener if gesture was startling
                ex_holding = None
                if med.get("triggers_holding"):
                    hr = dice.hold(listener, conditions=resident_state[listener]["conditions"], what=f"startled by {speaker}")
                    if hr.outcome == "reaction":
                        ex_holding = {
                            "reaction": f"Startled by the sudden movement from {resident_state[speaker]['name']}, your body recoiled before you could choose.",
                            "touched": med.get("holding_touched") or "your nerve",
                        }

                # Listener responds via resident.exchange
                lst = resident_state[listener]
                ex_turn_data = {
                    "place": ex_place,
                    "with_who": resident_state[speaker]["name"],
                    "also_present": also_present_names,
                    "focus": focus,
                    "what_they_did": med["what_they_did"],
                    "how_it_landed": med["how_it_landed"],
                    "holding_reaction": ex_holding,
                }
                mem_ex = recall_for(listener, ex_place, [speaker, *also_present_ids], [med["what_they_did"], med["how_it_landed"]])
                common_l = dict(resident_id=listener, mood=lst["mood"], conditions=lst["conditions"], divination=div)
                ex_p = vctx.assemble_context("resident.exchange", **common_l, exchange_data=ex_turn_data, memory_result=mem_ex)
                lst["messages"].append({"role": "user", "content": ex_p.verbatim.strip()})
                l_res = caller(f"{listener}.exchange.{ex_id}.b{beat_idx}", lst["messages"], vn.exchange_schema())
                l_reply = l_res["parsed"]
                lst["messages"].append({"role": "assistant", "content": json.dumps(l_reply, ensure_ascii=False, indent=1)})

                beats_by_resident[listener].append({
                    "other_did": f"{resident_state[speaker]['name']}: {med['what_they_did']}" if len(participants) > 2 else med["what_they_did"],
                    "i_read": l_reply.get("how_i_read_it", ""),
                    "i_did": l_reply["what_i_do"],
                })
                for obs in also_present_ids:
                    beats_by_resident[obs].append({
                        "other_did": f"{resident_state[speaker]['name']} toward {resident_state[listener]['name']}: {med['what_they_did']}",
                        "landed": med["how_it_landed"],
                    })
                ex_transcript_beats.append({
                    "beat": beat_idx,
                    "speaker": speaker,
                    "listener": listener,
                    "also_present": also_present_ids,
                    "comm": comm_summary,
                    "what_they_did": med["what_they_did"],
                    "how_it_landed": med["how_it_landed"],
                    "listener_reply": l_reply,
                })
                if verbose:
                    print(f"    [Exchange {ex_id} beat {beat_idx}] {speaker} -> {listener} "
                          f"(pulling_away={l_reply['pulling_away']}) ({med_res['seconds']}+{l_res['seconds']}s)")

                if l_reply.get("pulling_away"):
                    exchange_retreats.setdefault(ex_place, []).append(
                        f"{resident_state[listener]['name']} pulled away and broke off the exchange at {ex_place}."
                    )
                    active_participants.pop(listener_idx)
                    if len(active_participants) < 2:
                        break
                    # Keep speaker index valid after removing listener; speaker continues to next remaining participant
                    speaker_idx = active_participants.index(speaker)
                else:
                    speaker = listener
                    speaker_idx = listener_idx
                    speaker_action = l_reply["what_i_do"]

            # Save per-resident exchange memory records
            for participant in participants:
                others = [p for p in participants if p != participant]
                if beats_by_resident[participant]:
                    candidate_memories.append(vm.exchange_record(
                        episode_num, participant,
                        exchange_id=ex_id, place=ex_place, with_who=others,
                        beats=beats_by_resident[participant],
                    ))
            beat_notes = []
            for b in ex_transcript_beats:
                lr = b["listener_reply"]
                end_tag = " [pulled away / left the exchange — describe their visible retreat in room_events for anyone still here]" if lr.get("pulling_away") else ""
                beat_notes.append(
                    f"beat {b['beat']}: {b['speaker']}->{b['listener']} ({b['what_they_did']} | landed: {b['how_it_landed']}) "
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
        resolve_data = {
            "round_num": round_num,
            "max_rounds": max_rounds,
            "residents": {
                r: {
                    "place": resident_state[r]["place"],
                    "conditions": resident_state[r]["conditions"],
                    "reply": round_replies[r],
                }
                for r in active_ids
            },
            "roll_lines": roll_lines,
            "exchange_summaries": exchange_summaries,
            "happening_turns": happening_turns,
        }
        res_p = vctx.assemble_context("narrator.resolve", active_residents=active_ids, divination=div, narrator_data=resolve_data)
        res_call = caller(
            f"narrator.resolve.r{round_num}",
            [narrator_base_msg, {"role": "user", "content": res_p.verbatim.strip()}],
            resolve_schema(active_ids, all_places),
        )
        resolved = res_call["parsed"]
        if verbose:
            print(f"  [Narrator Resolve] ({res_call['seconds']}s): settled={resolved['episode_settled']} — {resolved['settled_reason']}")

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

        # Apply outcomes to resident_state
        for out in resolved.get("outcomes") or []:
            r_id = out["resident"]
            st = resident_state[r_id]
            st["place"] = out["new_place"]
            st["last_outcome"] = out["outcome"]
            st["visible_activity"] = out["visible_activity"]
            st["holding_reaction"] = out.get("holding_reaction")
            # Condition updates
            existing_names = {c["name"] for c in st["conditions"]}
            for cname in out.get("conditions_add") or []:
                if cname in cond_defs and cname not in existing_names:
                    st["conditions"].append(dict(cond_defs[cname]))
                    existing_names.add(cname)
            to_clear = set(out.get("conditions_clear") or [])
            if to_clear:
                st["conditions"] = [c for c in st["conditions"] if c["name"] not in to_clear]

        # Apply happening updates
        updates_by_name = {u["name"]: u for u in resolved.get("happening_updates") or []}
        next_happenings = []
        for h in active_happenings:
            upd = updates_by_name.get(h["name"])
            if upd is None:
                next_happenings.append(h)
                continue
            if upd.get("still_active", True):
                h2 = dict(h)
                if upd.get("sensed_by_place"):
                    h2["how_it_can_be_sensed"] = upd["sensed_by_place"]
                next_happenings.append(h2)
        active_happenings = next_happenings

        rounds_log.append({
            "round": round_num,
            "catching": round_catch_details,
            "notices": round_notices,
            "resident_replies": round_replies,
            "judgments": judgments,
            "roll_lines": roll_lines,
            "exchanges": round_exchanges_log,
            "happening_turns": happening_turns,
            "resolved": resolved,
        })

        if round_num >= min_rounds and resolved.get("episode_settled"):
            break

    # ---- Phase 3: Sealed Private Journals ----
    if verbose:
        print("\n--- Private Journals ---")
    for res_id in active_ids:
        st = resident_state[res_id]
        others_here_end = [
            {"who": resident_state[o]["name"], "doing": resident_state[o]["visible_activity"]}
            for o in active_ids if o != res_id and resident_state[o]["place"] == st["place"]
        ]
        common = dict(resident_id=res_id, mood=st["mood"], conditions=st["conditions"], divination=div)
        jrn_p = vctx.assemble_context(
            "resident.journal", **common,
            journal_data={
                "ending_place": st["place"],
                "conditions": st["conditions"],
                "last_outcome": st["last_outcome"],
                "holding_reaction": st["holding_reaction"],
                "room_events": list(room_events_by_place.get(st["place"], [])),
                "others_here": others_here_end,
            },
        )
        st["messages"].append({"role": "user", "content": jrn_p.verbatim.strip()})
        j_res = caller(f"{res_id}.journal", st["messages"], vn.journal_schema(res_id))
        j_reply = j_res["parsed"]
        st["messages"].append({"role": "assistant", "content": json.dumps(j_reply, ensure_ascii=False, indent=1)})
        st["journal"] = j_reply
        if verbose:
            sig = f" [deep_signal!]" if j_reply.get("deep_signal") else ""
            print(f"  [Journal] {st['name']:14} @ {st['place']}{sig} ({j_res['seconds']}s)")

        # Build journal memory record
        mentioned = [vctx.slug(t["who"]) for t in j_reply.get("thoughts_on_others") or [] if t.get("who")]
        candidate_memories.append(vm.journal_record(
            episode_num, res_id, j_reply, place=st["place"], characters=mentioned
        ))

    # ---- Phase 4: Save Readable Transcript & Artifacts ----
    episode_data = {
        "episode": episode_num,
        "source": source_label,
        "dice_seed": dice.seed,
        "active_residents": active_ids,
        "away_residents": away_ids,
        "opening_order": opening_order,
        "residents": {
            r: {
                "name": resident_state[r]["name"],
                "starting_mood": resident_state[r]["mood"],
                "ending_place": resident_state[r]["place"],
                "ending_conditions": [c["name"] for c in resident_state[r]["conditions"]],
                "opening": resident_state[r]["opening"],
                "journal": resident_state[r]["journal"],
            }
            for r in active_ids
        },
        "rounds": rounds_log,
        "memory_record_count": len(candidate_memories),
    }

    if out_dir:
        vn._prepare_dir(out_dir)
        (out_dir / "narrator-system.md").write_text(narr_sys.render_annotated(base_dir=out_dir), encoding="utf-8")
        dice.save(out_dir / "dice-rolls.json")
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
    "answers": "the other side of Sky↔Deep replies",
    "echoes": "repeats across another threshold",
    "turns toward whoever approached": "responds to the approaching creature",
    "lingers past dawn": "leaves a trace that endures",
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
    meaning = _OUTCOME_MEANING.get(outcome, "")
    base = f"`{outcome}`"
    if meaning:
        base += f" — {meaning}"
    if note and note not in base and note != "tired":
        base += f" ({note})"
    return _td(base, 110)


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
        r: (ep["residents"][r].get("opening") or {}).get("where_i_go", "?")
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
                    return rn["how_i_read_it"]
                return n.get("text", "")
        return "Delivered to resident."

    def _turn_impact(rnum: int, h_name: str) -> str:
        res = _round_obj(rnum).get("resolved") or {}
        for u in res.get("happening_updates") or []:
            if u.get("name") == h_name:
                status = "remains active" if u.get("still_active", True) else "faded / ended"
                places = ", ".join(s.get("from", "?") for s in u.get("sensed_by_place") or [])
                return f"{status}" + (f" (sensed at: {places})" if places else "")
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
                    impact = lr.get("what_i_do") or lr.get("how_i_read_it") or ""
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


def render_transcript(
    ep: dict,
    div: dict,
    *,
    dice_log: list[dict] | None = None,
    memory_records: list[dict] | None = None,
    model_name: str = "gemma4:26b",
) -> str:
    """Render a full, unabridged, author-labelled trace of the episode (literal model JSON + code steps)."""
    rolls = list(dice_log or [])
    lines = [
        f"# Episode {ep['episode']} — Full Author-Labelled Transcript",
        "",
        f"**Source divination:** `{ep['source']}` · **Dice seed:** `{ep['dice_seed']}` · **Model:** `{ep.get('model', model_name)}`  ",
        f"**Active cast:** {', '.join(ep['residents'][r]['name'] for r in ep['active_residents'])}  ",
    ]
    if ep.get("away_residents"):
        lines.append(f"**Sitting this episode out (away):** {', '.join(ep['away_residents'])}  ")
    lines += [
        f"**Housemate opening order:** {' → '.join(ep['opening_order'])}",
        "",
        "> [!quote] How to read this transcript",
        "> Every block is labelled with its exact **Author** (Diviner model, Python code, a specific Resident model, or Narrator model). Every model section shows the **literal, complete JSON output** returned by that model, and every Python code section explains what the deterministic code rolled or enforced.",
        "",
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
    setup_rolls = [r for r in rolls if r.get("kind") in ("evening order", "mood", "whereabouts", "draw-in")]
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
        if r in ep["opening_order"]:
            pos = ep["opening_order"].index(r)
            saw = ep["opening_order"][:pos]
            note = (
                f"Saw earlier leaver(s) {', '.join(saw)} heading out before choosing."
                if saw else "Chose first before any other housemate left."
            )
        else:
            note = f"Supporting resident placed by whereabouts roll at **{op.get('where_i_go', '?')}**."
        lines += [
            f"### {info['name']} (`{r}.opening`) — `{info['starting_mood']}` → **{op.get('where_i_go', '?')}**",
            "",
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
                    sp_nm, ls_nm = ep["residents"][sp]["name"], ep["residents"][ls]["name"]
                    med_obj = {
                        "what_they_did": b["what_they_did"],
                        "how_it_landed": b["how_it_landed"],
                    }
                    lines += [
                        f"##### Beat {b['beat']} (`{sp}` → `{ls}`)",
                        "",
                        "> [!note] Author: Python code (`tools/venus_narrator.py` + `venus_dice.py`) · Communication check",
                        f"> {b['comm']}",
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
            *_json_block(res),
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

    # 6. Complete Dice Log & Candidate Memory Records (Python code)
    if rolls:
        lines += [
            "---",
            "",
            "## 6. Complete Seeded Dice Log (Python Code Audit)",
            "",
            "> [!note] Author: Python code (`tools/venus_dice.py` · `dice-rolls.json`)",
            f"> Every single random roll in this episode in exact sequence (`seed = {ep['dice_seed']}`), reproducible bit-for-bit:",
            "",
        ]
        for r in rolls:
            lines.append(f"- {_format_code_roll(r)}")
        lines.append("")

    if memory_records is not None:
        lines += [
            "---",
            "",
            "## 7. Candidate Memory Records Produced (Python Code Audit)",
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
    src = ep["source"]
    src_path = (REPO / src / vd.HANDOFF_FILE) if (REPO / src / vd.HANDOFF_FILE).exists() else (REPO.parent / src)
    div = json.loads(src_path.read_text(encoding="utf-8"))
    dice_path = ep_dir / "dice-rolls.json"
    dice_log = json.loads(dice_path.read_text(encoding="utf-8")).get("rolls", []) if dice_path.exists() else []
    mem_path = ep_dir / "memory-records.jsonl"
    mem_records = (
        [json.loads(l) for l in mem_path.read_text(encoding="utf-8").splitlines() if l.strip()]
        if mem_path.exists() else None
    )
    out = ep_dir / "EPISODE-TRANSCRIPT.md"
    out.write_text(render_transcript(ep, div, dice_log=dice_log, memory_records=mem_records), encoding="utf-8")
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
    parser.add_argument("--episode", type=int, default=1, help="episode number for memory record IDs (default 1)")
    parser.add_argument("--seed", type=int, help="dice seed for reproducible rolls")
    parser.add_argument("--tired", action="store_true", help="apply late-night tiredness")
    parser.add_argument("--residents", help="comma-separated resident slugs (omit for full cast with supporting whereabouts)")
    parser.add_argument("--min-rounds", type=int, default=2)
    parser.add_argument("--max-rounds", type=int, default=3)
    parser.add_argument("--max-exchange-beats", type=int, default=4)
    parser.add_argument("--model", default="gemma4:26b")
    parser.add_argument("--num-ctx", type=int, default=32768)
    parser.add_argument("--temperature", type=float, default=0.8)
    parser.add_argument("--think", action="store_true")
    parser.add_argument("--no-embed", action="store_true")
    parser.add_argument("--dry-run", action="store_true", help="roll cast & assemble Narrator prompt without calling Ollama")
    parser.add_argument("--snapshot", action="store_true", help="keep a timestamped copy instead of refreshing in place")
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

    residents_override = [r.strip() for r in args.residents.split(",") if r.strip()] if args.residents else None
    base_name = f"ep{args.episode:03d}-{tag_prefix}" + ("-dry-run" if args.dry_run else "")
    run_name = f"{base_name}_{time.strftime('%Y%m%d-%H%M%S')}" if args.snapshot else base_name
    out_dir = OUTPUT / run_name

    caller = None if args.dry_run else _default_ollama_caller(args.model, args.num_ctx, args.temperature, args.think)
    run_episode(
        divination=divination,
        source_label=source_label,
        episode_num=args.episode,
        seed=args.seed,
        tired=bool(args.tired or late),
        residents_override=residents_override,
        min_rounds=args.min_rounds,
        max_rounds=args.max_rounds,
        max_exchange_beats=args.max_exchange_beats,
        no_embed=args.no_embed,
        caller=caller,
        out_dir=out_dir,
        dry_run=args.dry_run,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

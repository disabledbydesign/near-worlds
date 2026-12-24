"""The residents' night: single-source prompt assembly, turn schemas, and inspection tools.

Every prompt is assembled from prompts/context-map.toml through tools/venus_context.py so
documentation, visibility rules, and running code cannot drift.

Usage:
    python tools/venus_night.py inspect cat                              # Night-1 suite (verbatim + annotated)
    python tools/venus_night.py inspect all --seed 7                     # Night-1 suite for all 6 characters
    python tools/venus_night.py inspect cat --fixture night-n --seed 7   # Night-5 fixture with chronicler state + RAG
    python tools/venus_night.py inspect diviner-diff                     # Compare legacy diviner.md vs single-source
    python tools/venus_night.py try cat --sample --dry-run               # Build Evening input + dice log, call no model
    python tools/venus_night.py try cat --day 2026-11-29 --seed 7        # Live Evening + Catching rolls + Round 1 on Ollama
    python tools/venus_night.py sheet cat --seed 7                       # Build system prompt & sheet only

Writes reviewable verbatim + annotated files and manifests to private/night/ (git-ignored).
"""
from __future__ import annotations

import argparse
import copy
import difflib
import json
import random
import shutil
import sys
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import venus_cast as vcast  # noqa: E402
import config  # noqa: E402
import venus_activity as va  # noqa: E402
import venus_context as vctx  # noqa: E402
import venus_currents as vc  # noqa: E402
import venus_dice as vdice  # noqa: E402
import venus_diviner as vd  # noqa: E402
import venus_memory as vm  # noqa: E402
import venus_navigation as navigation  # noqa: E402
import venus_reach as vreach
import venus_resident_map as resident_map  # noqa: E402
import venus_taken_up as tu  # noqa: E402
from venus_resident_map import normalize_place as _normalize_place  # noqa: E402

REPO = config.REPO
OUTPUT = REPO / "private" / "night"
DIAGNOSTICS = REPO / "private" / "diagnostics" / "night"

# Conditions a resident can carry (prompts/conditions.toml: frame + temporary good-at / poor-at).
CONDITIONS = vctx.load_conditions()
TIRED = CONDITIONS["tired"]

# The dice live in tools/venus_dice.py; these names stay here for older callers.
roll_mood = vdice.roll_mood
effective_stat_modifier = vdice.effective_stat_modifier

# ============================================================================
# Characters
# ============================================================================

def load_characters(folder: Path | None = None) -> tuple[dict, dict[str, dict]]:
    wb = folder.parent if folder is not None else config.story_paths()["worldbuilding"]
    if folder is not None and folder.name != "characters":
        wb = folder
    return vctx.load_characters(wb)


# ============================================================================
# Four Resident Turn JSON Schemas
# ============================================================================

def evening_schema(eligible_places: list[str]) -> dict:
    return {
        "type": "object",
        "properties": {
            "where_i_go": {"type": "string"},
            "my_opening": {"type": "string"},
            # D6: what later choosers could see as this resident left (null if they slipped off quietly).
            # Shared by every opening; only core housemates' gestures reach anyone (via the narrator).
            "parting_gesture": {"type": ["string", "null"]},
        },
        "required": ["where_i_go", "my_opening", "parting_gesture"],
    }


# One feeling in three parts (June, 2026-12-24), ending in what it makes a creature want. Each has a box of its own: folded
# into one, Gemma answered the first part and passed over the last.
from venus_sheets import FELT  # noqa: E402


def round_schema(notice_count: int, neighbouring_places: list[str], journey: bool = False, elsewhere: bool = False,
                 place_answer: bool = False) -> dict:
    """A round's reply. While a journey is under way (brief 24 §3) `journey_choice` sits after
    `notices` and before `what_i_do`, so the resident reacts to what met it, then commits.
    When something came from elsewhere (never on a journey), the same place holds how it takes that and
    whether it follows (brief 42): a line with no field to answer it was passed over.
    How the mood feels in the body comes first, so that it can reach what is noticed and done. The feeling of the moment
    comes last before the action, quiet rounds too: what it is, how the body shows it, and what it makes them want.
    With `place_answer` (multinatural mode, a place just written for them) they first say what it is to them."""
    if notice_count > 0:
        notices_prop: dict[str, Any] = {
            "type": "array",
            "minItems": notice_count,
            "maxItems": notice_count,
            "items": {
                "type": "object",
                "properties": {
                    "notice": {"type": "integer", "enum": list(range(1, notice_count + 1))},
                    "how_i_read_it": {"type": "string"},
                },
                "required": ["notice", "how_i_read_it"],
            },
        }
    else:
        notices_prop = {"type": "array", "maxItems": 0}

    move_prop: dict[str, Any] = {"type": ["string", "null"]}
    properties: dict[str, Any] = {**({"what_this_place_is_to_me": {"type": "string"}} if place_answer else {}),
                                  "meanwhile": {"type": "string"}, "notices": notices_prop}
    # Its surroundings, beside whatever was caught. A quiet round always has a thought in it; a busy one may not.
    properties["what_crosses_my_mind"] = {"type": ["string", "null"] if notice_count else "string"}
    if journey:
        properties["journey_choice"] = {"type": "string", "enum": ["continue", "linger", "turn_aside"]}
    if elsewhere:
        properties["from_elsewhere"] = {"type": "string"}
        properties["do_i_follow"] = {"type": "string", "enum": ["follow", "stay"]}
    properties.update({
        "what_i_wonder": {"type": ["string", "null"]},   # once a round, and only if something does (June, 2026-12-24)
        **{key: {"type": "string"} for key in FELT},
        "what_i_do": {"type": "string"},
        "move_to": move_prop,
    })
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
    }


def exchange_schema() -> dict:
    return {
        "type": "object",
        "properties": {
            "how_i_read_it": {"type": "string"},
            "what_i_wonder": {"type": ["string", "null"]},
            **{key: {"type": "string"} for key in FELT},
            "what_i_do": {"type": "string"},
            "pulling_away": {"type": "boolean"},
        },
        "required": ["how_i_read_it", "what_i_wonder", *FELT, "what_i_do", "pulling_away"],
    }


def journal_schema(resident_id: str | None = None, link_choices: list[dict] = ()) -> dict:
    props: dict[str, Any] = {
        "entry": {"type": "string"},
        "thoughts_on_others": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "who": {"type": "string"},
                    "impression": {"type": "string"},
                },
                "required": ["who", "impression"],
            },
        },
        "what_lingers": {"type": "string"},
    }
    required = ["entry", "thoughts_on_others", "what_lingers"]
    if vcast.sends_signals(resident_id):
        props["deep_signal"] = {"type": ["string", "null"]}
        required.append("deep_signal")
    schema = {
        "type": "object",
        "properties": props,
        "required": required,
    }
    if link_choices:  # multinatural mode: what this journal is joined to (venus_links)
        import venus_links
        venus_links.add_field(schema, link_choices)
    return schema


# ============================================================================
# Synthetic Inspection Fixtures (Night 1 & Night N)
# ============================================================================
#
# The fixtures are story-shaped text, so they live in the world repository (world/fixtures/),
# marked as not canon. These helpers load them and fill in what depends on the resident.

def fixtures_dir() -> Path:
    return config.story_paths()["root"] / "fixtures"


def _load_fixture(name: str) -> dict:
    return json.loads((fixtures_dir() / name).read_text(encoding="utf-8"))


def sample_divination() -> dict:
    """A sample diviner reply with every hidden field marked, for testing what residents see."""
    return _load_fixture("sample-divination.json")


def _resolve_notices(notices: list[dict], divination: dict) -> list[dict]:
    """Look up the literal cue keys in the built-in concrete-only fixture."""
    out = []
    for n in notices:
        sensed = next(s for s in divination["happenings"][n["happening"]]["how_it_can_be_sensed"] if s["from"] == n["from"])
        out.append({"number": n["number"], "text": sensed[n["part"]]})
    return out


def build_night_n_fixture(resident_id: str, base_characters: dict[str, dict]) -> dict[str, Any]:
    """Synthetic Night-5 fixture (world/fixtures/night-n.json): chronicler standing state, evolved
    relationships, active conditions, a holding reaction, and visibility-gated memory records."""
    fx = _load_fixture("night-n.json")
    chars = copy.deepcopy(base_characters)
    for other, rel in fx["relationships"].get(resident_id, {}).items():
        chars[resident_id]["relationships"][other].update(rel)
    round_data = dict(fx["round_data"], notices=_resolve_notices(fx["round_data"]["notices"], sample_divination()))
    return {
        "characters": chars,
        "standing_state": fx["standing_state"],
        "conditions": [CONDITIONS[c] for c in fx["conditions"]],
        "memory_records": fx["memory_records"],
        "prior_leavers": [tuple(x) for x in fx["prior_leavers"]],
        "round_data": round_data,
        "exchange_data": fx["exchange_data"],
    }


def build_night_1_fixture(resident_id: str, home_places: list[str]) -> dict[str, Any]:
    fx = _load_fixture("night-1.json")
    ov = fx.get("resident_overrides", {}).get(resident_id, {})
    place = ov.get("place") or ("The Porch" if "The Porch" in home_places else home_places[0])
    prior = ov["prior_leavers"] if "prior_leavers" in ov else fx["prior_leavers"]
    prev_tpl = ov.get("previous_outcome", fx["previous_outcome"])
    raw_notices = ov.get("notices", fx["notices"])
    exchange = dict(fx["exchange"], **ov.get("exchange", {}))
    return {
        "prior_leavers": [tuple(x) for x in prior],
        "round_data": {
            "place": place,
            "others_here": [],
            "previous_outcome": vctx.fill_placeholders(prev_tpl, {"{place}": place}),
            "notices": _resolve_notices(raw_notices, sample_divination()),
        },
        "exchange_data": dict(exchange, place=place),
    }


# ============================================================================
# CLI Commands
# ============================================================================

def _write_json(path: Path, data: Any) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def _try_embedder(no_embed: bool, *, settings: dict | None = None) -> tuple[vm.OllamaEmbedder | None, str]:
    if no_embed:
        return None, "disabled (--no-embed)"
    cfg = config.embedding_settings() if settings is None else settings
    embedder = vm.OllamaEmbedder(
        model=cfg["model"],
        url=cfg["url"],
        num_gpu=cfg["num_gpu"],
        cache_dir=cfg["cache_dir"],
    )
    try:
        # Lightweight probe to see if Ollama is reachable with this model; otherwise fall back cleanly
        embedder.embed(["probe"], use_cache=False)
        return embedder, f"ollama CPU-pinned ({cfg['model']}, num_gpu={cfg['num_gpu']})"
    except Exception as exc:
        return None, f"lexical/tag fallback (Ollama unavailable: {exc})"


def _prepare_dir(path: Path) -> None:
    """Clear and recreate a preview output directory so repeated inspect runs never pile up duplicates."""
    if path.exists():
        shutil.rmtree(path)
    path.mkdir(parents=True)


def cmd_inspect_diviner_diff(snapshot: bool = False) -> int:
    """Compare the legacy flat prompts/diviner.md against the single-source context-map assembly."""
    handle = va.load_settings()["handle"]
    seed = vd.seed_text()
    legacy = (
        vd.PROMPT.read_text(encoding="utf-8")
        .replace("{seed}", seed)
        .replace("{story_so_far}", vd.STORY_START)
        .replace("{handle}", handle)
    )
    assembled = vd.assemble_diviner_system(story_so_far=vd.STORY_START, handle=handle)
    diff_lines = list(difflib.unified_diff(
        legacy.splitlines(keepends=True),
        assembled.verbatim.splitlines(keepends=True),
        fromfile="legacy:prompts/diviner.md",
        tofile="assembled:context-map.toml (diviner.system)",
        n=2,
    ))
    folder = f"diviner-diff_{time.strftime('%Y%m%d-%H%M%S')}" if snapshot else "diviner-diff"
    run_dir = OUTPUT / "inspect" / folder
    _prepare_dir(run_dir)
    (run_dir / "legacy.txt").write_text(legacy, encoding="utf-8")
    (run_dir / "diviner-verbatim.txt").write_text(assembled.verbatim, encoding="utf-8")
    (run_dir / "diviner-annotated.md").write_text(assembled.render_annotated(base_dir=run_dir), encoding="utf-8")
    (run_dir / "diff.patch").write_text("".join(diff_lines), encoding="utf-8")
    _write_json(run_dir / "manifest.json", assembled.manifest)
    print(f"Diviner before/after diff written to {run_dir}")
    print(f"  legacy chars:    {len(legacy):,}")
    print(f"  assembled chars: {len(assembled.verbatim):,} ({len(assembled.blocks)} blocks)")
    print(f"  diff lines:      {len(diff_lines)}")
    return 0


def _inspect_one_resident(
    resident_id: str,
    args,
    *,
    run_dir: Path,
    dice_seed: int,
    embedder: vm.OllamaEmbedder | None,
    embed_status: str,
) -> dict[str, Any]:
    wb = config.story_paths()["worldbuilding"]
    shared, characters = vctx.load_characters(wb)
    seed_text = (wb / "seed.md").read_text(encoding="utf-8")
    cast = vctx.extract_cast_entries(seed_text)
    all_places = vctx.seed_places_list(seed_text)
    places_toml = vctx.load_places(wb)

    if resident_id not in cast or resident_id not in characters:
        raise SystemExit(f"Unknown resident {resident_id!r}; available: {', '.join(sorted(characters))}")

    is_night_n = args.fixture == "night-n"
    tired = args.tired or is_night_n
    if args.mood:
        if args.mood not in shared["board"]:
            raise SystemExit(f"'{args.mood}' is not on the mood board: {', '.join(shared['board'])}")
        rolled = {"mood": args.mood, "set_by_hand": True, "tired": tired}
    else:
        rolled = roll_mood(characters[resident_id]["moods"], shared["tired_moods"] if tired else None, random.Random(dice_seed))

    home_places = resident_map.names(characters[resident_id])
    conditions = [TIRED] if args.tired else []
    characters_override = None
    resident_story_override = None
    resident_story_source = None
    memory_records: list[dict] = []

    if is_night_n:
        fx = build_night_n_fixture(resident_id, characters)
        characters_override = fx["characters"]
        resident_story_override = fx["standing_state"]
        resident_story_source = "synthetic Night-5 chronicler state fixture"
        conditions = fx["conditions"]
        memory_records = fx["memory_records"]
        prior_leavers = fx["prior_leavers"]
        round_data = fx["round_data"]
        exchange_data = fx["exchange_data"]
    else:
        fx = build_night_1_fixture(resident_id, home_places)
        prior_leavers = fx["prior_leavers"]
        round_data = fx["round_data"]
        exchange_data = fx["exchange_data"]

    ecfg = config.embedding_settings()
    mcfg = config.memory_settings()

    def run_recall(place: str | None, others: list[str], texts: list[str]) -> vm.RetrievalResult:
        query_text, tags = vm.turn_query(place=place, others_here=others, texts=texts)
        return vm.recall(
            memory_records,
            resident_id=resident_id,
            mode=mcfg["mode"],
            recent_count=mcfg["recent_count"],
            query_text=query_text,
            query_tags=tags,
            embedder=embedder,
            min_score=ecfg["min_score"] if embedder else 0.25,
            **vm.recall_limits(memory_records, resident_id, ecfg),
        )

    divination = sample_divination()
    mem_evening = run_recall(None, [], vm.opening_query_texts(
        mood=rolled["mood"], venus_message=divination["venus_message"], sky_and_weather=divination["sky_and_weather"]))
    mem_round = run_recall(
        round_data["place"],
        [vctx.slug(o["who"]) for o in round_data.get("others_here", [])],
        [n["text"] for n in round_data["notices"]] + [round_data.get("holding_reaction", {}).get("reaction", "")],
    )
    mem_exchange = run_recall(
        exchange_data["place"],
        [vctx.slug(exchange_data["with_who"])],
        [exchange_data["what_they_did"], exchange_data.get("how_it_landed", "")],
    )

    common = dict(
        resident_id=resident_id,
        mood=rolled["mood"],
        conditions=conditions,
        characters_override=characters_override,
        resident_story_override=resident_story_override,
        resident_story_source=resident_story_source,
        divination=divination,
    )

    parts = {
        "1-system": vctx.assemble_context("resident.system", **common),
        "2-opening": vctx.assemble_context(
            "resident.opening", **common, prior_leavers=prior_leavers, eligible_places=home_places,
            memory_result=mem_evening, opening_dice=vdice.Dice(seed=dice_seed), episode_num=5 if is_night_n else 1,
        ),
        "3-round": vctx.assemble_context(
            "resident.round", **common, round_data=round_data, memory_result=mem_round
        ),
        "4-exchange": vctx.assemble_context(
            "resident.exchange", **common, exchange_data=exchange_data, memory_result=mem_exchange
        ),
        "5-journal": vctx.assemble_context(
            "resident.journal", **common, journal_data={"ending_place": round_data["place"], "conditions": conditions}
        ),
    }

    neighbours = places_toml.get(round_data["place"], {}).get("neighbours", [])
    schemas = {
        "opening": evening_schema(home_places),
        "round": round_schema(len(round_data["notices"]), neighbours),
        "exchange": exchange_schema(),
        "journal": journal_schema(resident_id),
    }

    _prepare_dir(run_dir)

    prefix = resident_id if args.fixture == "night-1" else f"{resident_id}-{args.fixture}"
    index_name = f"{prefix}-INDEX.md"

    manifests = {}
    index_lines = [
        f"# Inspection Bundle — {cast[resident_id]['name']} (`{args.fixture}`)",
        "",
        f"Mood: `{rolled['mood']}` · Audience: `{', '.join(parts['1-system'].effective_audience)}` · Dice seed: `{dice_seed}` · Memory: `{mcfg['mode']}` · RAG: `{embed_status}`",
        "",
        "| Part | Annotated (Obsidian links) | Verbatim (exact model input) | Blocks | Size |",
        "|---|---|---|---|---|",
    ]
    for label, assembled in parts.items():
        md_name = f"{prefix}-{label}.md"
        txt_name = f"{prefix}-{label}-verbatim.txt"
        (run_dir / txt_name).write_text(assembled.verbatim, encoding="utf-8")
        (run_dir / md_name).write_text(assembled.render_annotated(base_dir=run_dir), encoding="utf-8")
        manifests[label] = assembled.manifest
        index_lines.append(
            f"| `{label}` | [{md_name}]({md_name}) | "
            f"[{txt_name}]({txt_name}) | {len(assembled.blocks)} | "
            f"{len(assembled.verbatim):,} chars (~{round(len(assembled.verbatim)/4):,} tok) |"
        )
    index_lines += [
        "",
        "Also in this folder: [schemas.json](schemas.json) · [manifest.json](manifest.json)",
        "",
        "Edit any linked source file, then rebuild from `machinery/`:",
        "```powershell",
        f"python tools/venus_night.py inspect {resident_id} --fixture {args.fixture} --seed {dice_seed}",
        "```",
    ]
    (run_dir / index_name).write_text("\n".join(index_lines) + "\n", encoding="utf-8")

    _write_json(run_dir / "schemas.json", schemas)
    _write_json(run_dir / "manifest.json", {
        "resident": resident_id,
        "fixture": args.fixture,
        "dice_seed": dice_seed,
        "mood_roll": rolled,
        "conditions": conditions,
        "embed_mode": embed_status,
        "memory_mode": mcfg["mode"],
        "parts": manifests,
    })

    return {
        "resident": resident_id,
        "prefix": prefix,
        "index_name": index_name,
        "name": cast[resident_id]["name"],
        "mood": rolled["mood"],
        "tired": tired,
        "audience": parts["1-system"].effective_audience,
        "known_others": sorted(characters[resident_id].get("relationships", {})),
        "system_chars": len(parts["1-system"].verbatim),
        "system_blocks": len(parts["1-system"].blocks),
        "opening_blocks": len(parts["2-opening"].blocks),
        "parts": parts,
    }


def cmd_inspect_resident(args) -> int:
    dice_seed = args.seed if args.seed is not None else vc.keep("dice_seed", lambda: random.randrange(10 ** 6))
    embedder, embed_status = _try_embedder(args.no_embed or args.fixture != "night-n")
    base_name = f"{args.target}-{args.fixture}"
    run_name = f"{base_name}_{time.strftime('%Y%m%d-%H%M%S')}" if args.snapshot else base_name
    run_dir = OUTPUT / "inspect" / run_name
    summary = _inspect_one_resident(
        args.target, args, run_dir=run_dir, dice_seed=dice_seed,
        embedder=embedder, embed_status=embed_status,
    )
    print(f"{summary['name']} ({args.fixture}): mood={summary['mood']}{' (tired)' if summary['tired'] else ''}; dice seed={dice_seed}")
    print(f"  Output:   {run_dir}")
    for label, assembled in summary["parts"].items():
        print(f"    {label:12} {len(assembled.verbatim):>6,} chars (~{round(len(assembled.verbatim)/4):>4,} tokens) | {len(assembled.blocks)} blocks")
    return 0


def cmd_inspect_all(args) -> int:
    wb = config.story_paths()["worldbuilding"]
    _, characters = vctx.load_characters(wb)
    order = sorted(characters, key=lambda rid: (not vcast.lives_here(rid), rid))
    residents = [r for r in order if r in characters] + sorted(r for r in characters if r not in order)

    dice_seed = args.seed if args.seed is not None else vc.keep("dice_seed", lambda: random.randrange(10 ** 6))
    embedder, embed_status = _try_embedder(args.no_embed or args.fixture != "night-n")
    base_name = "all" if args.fixture == "night-1" else f"all-{args.fixture}"
    run_name = f"{base_name}_{time.strftime('%Y%m%d-%H%M%S')}" if args.snapshot else base_name
    root_dir = OUTPUT / "inspect" / run_name
    _prepare_dir(root_dir)

    hub = [
        f"# All Residents — Inspection Hub (`{args.fixture}`)",
        "",
        f"Dice seed: `{dice_seed}` · RAG: `{embed_status}`",
        "",
        "| Character | Hub | System Prompt | Opening Turn | Audience | Known Others | Mood | Size |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for idx, res_id in enumerate(residents):
        summary = _inspect_one_resident(
            res_id, args,
            run_dir=root_dir / res_id,
            dice_seed=dice_seed + idx,
            embedder=embedder,
            embed_status=embed_status,
        )
        known = ", ".join(summary["known_others"]) or "*(stranger)*"
        aud = ", ".join(a for a in summary["audience"] if a not in ("all_roles", "resident")) or "base"
        p = summary["prefix"]
        hub.append(
            f"| **{summary['name']}** | [{summary['index_name']}]({res_id}/{summary['index_name']}) | "
            f"[{p}-1-system.md]({res_id}/{p}-1-system.md) | "
            f"[{p}-2-opening.md]({res_id}/{p}-2-opening.md) | "
            f"`{aud}` | {known} | `{summary['mood']}` | "
            f"{summary['system_chars']:,} chars (~{round(summary['system_chars']/4):,} tok) |"
        )
        print(f"  {summary['name']:15} mood={summary['mood']:13} audience={aud:15} {summary['system_chars']:>6,} chars ({summary['system_blocks']} sys / {summary['opening_blocks']} open blocks)")

    hub += [
        "",
        "Rebuild all six in place after editing any source file (from `machinery/`):",
        "```powershell",
        f"python tools/venus_night.py inspect all --fixture {args.fixture} --seed {dice_seed}",
        "```",
    ]
    (root_dir / "ALL-INDEX.md").write_text("\n".join(hub) + "\n", encoding="utf-8")
    print(f"All-residents hub: {root_dir / 'ALL-INDEX.md'}")
    return 0


def cmd_sheet(args) -> int:
    wb = config.story_paths()["worldbuilding"]
    shared, characters = vctx.load_characters(wb)
    seed_text = (wb / "seed.md").read_text(encoding="utf-8")
    cast = vctx.extract_cast_entries(seed_text)
    if args.resident not in cast or args.resident not in characters:
        raise SystemExit(f"Unknown resident {args.resident!r}; available: {', '.join(sorted(characters))}")

    dice_seed = args.seed if args.seed is not None else vc.keep("dice_seed", lambda: random.randrange(10 ** 6))
    if args.mood:
        if args.mood not in shared["board"]:
            raise SystemExit(f"'{args.mood}' is not on the mood board: {', '.join(shared['board'])}")
        rolled = {"mood": args.mood, "set_by_hand": True, "tired": args.tired}
    else:
        rolled = roll_mood(characters[args.resident]["moods"], shared["tired_moods"] if args.tired else None, random.Random(dice_seed))
    conditions = [TIRED] if args.tired else []

    assembled = vctx.assemble_context(
        "resident.system", resident_id=args.resident, mood=rolled["mood"], conditions=conditions
    )
    sheet_ids = {"character_stats", "character_known_others", "character_tonight", "character_sheet"}
    sheet_text = "\n\n".join(b.text for b in assembled.blocks if b.block_id in sheet_ids)
    run = f"{args.resident}_{time.strftime('%Y%m%d-%H%M%S')}" if args.snapshot else args.resident
    out = OUTPUT / "sheets" / run
    _prepare_dir(out)
    md_name = f"{args.resident}-sheet-system.md"
    (out / f"{args.resident}-sheet.txt").write_text(sheet_text + "\n", encoding="utf-8")
    (out / f"{args.resident}-system.txt").write_text(assembled.verbatim, encoding="utf-8")
    (out / md_name).write_text(assembled.render_annotated(base_dir=out), encoding="utf-8")
    _write_json(out / "rolls.json", dict(rolled, dice_seed=dice_seed, conditions=conditions))
    _write_json(out / "manifest.json", assembled.manifest)
    print(f"{cast[args.resident]['name']}: tonight {rolled['mood']}{' (tired)' if args.tired else ''}; dice seed {dice_seed}")
    print(f"  sheet:     {out / f'{args.resident}-sheet.txt'} ({len(sheet_text):,} characters)")
    print(f"  system:    {out / f'{args.resident}-system.txt'} ({len(assembled.verbatim):,} characters)")
    print(f"  annotated: {out / md_name}")
    return 0


def _latest_divination(day: str) -> Path:
    runs = [p for p in vd.OUTPUT.glob(f"{day}_*") if "dry-run" not in p.name and (p / vd.HANDOFF_FILE).exists()]
    if not runs:
        raise SystemExit(f"No diviner run for {day}. Run tools/venus_diviner.py --day {day} first, or pass --sample.")
    return max(runs, key=lambda p: p.stat().st_mtime)


def _divination_late_night(div_run: Path) -> bool:
    run_file = vd.DIAGNOSTICS / div_run.name / "run.json"
    if not run_file.exists():
        return False
    source = json.loads(run_file.read_text(encoding="utf-8")).get("currents", "")
    if not source or source == "quiet day":
        return False
    currents_run = REPO / source
    packet_file = vc.DIAGNOSTICS / currents_run.name / "input.json"
    if not packet_file.exists():
        return False
    return bool(json.loads(packet_file.read_text(encoding="utf-8")).get("late_night", False))


def roll_catching_for_place(
    dice: vdice.Dice,
    resident_id: str,
    place: str,
    divination: dict,
    places_toml: dict,
    *,
    conditions: list[dict] | None = None,
    keen_on: str = "no",
) -> tuple[list[dict], list[dict]]:
    """Roll catching (perception) for happenings reaching `place` and neighbouring places (-4, edge max).

    Returns (notices_for_resident, detailed_roll_summary). Missed happenings are omitted from notices.
    """
    valid = {name for name in places_toml if not name.startswith("_")}
    reaches = places_toml.get("_reaches", {})
    vantage = vctx.load_block_text()["reach_vantage"]
    neighbours = set(places_toml.get(place, {}).get("neighbours", []))
    notices: list[dict] = []
    details: list[dict] = []

    for h in divination.get("happenings", []):
        h_name = h.get("name", "unnamed happening")
        entries = [{**s, "from": s["from"] if s["from"] in reaches else _normalize_place(s["from"], valid)}
                   for s in h.get("how_it_can_be_sensed", []) if isinstance(s, dict) and s.get("from")]
        home = _normalize_place(h["where"], valid) if h.get("where") else None
        sensed_by_place = {s["from"]: s for s in vreach.expand_sensing(entries, places_toml, vantage=vantage, home=home)}
        edge_places = vreach.edge_only_places(entries, places_toml, home)
        if place in sensed_by_place:
            r = dice.catch(resident_id, keen_on=keen_on, from_neighbour=False, conditions=conditions, what=h_name)
            entry = sensed_by_place[place]
            edge_only = h.get("edge_only") or place in edge_places
            outcome = "edge" if edge_only and r.outcome == "full" else r.outcome
            if outcome != r.outcome:
                dice.log[-1]["inputs"]["edge_only"] = True
                dice.log[-1]["outcome"] = outcome
            details.append({"happening": h_name, "from": place, "from_neighbour": False, "outcome": outcome, "total": r.total, "natural": r.natural})
            if outcome != "nothing":
                text = entry["what"] if r.outcome == "full" and not h.get("edge_only") else entry["edge"]
                notices.append({"number": len(notices) + 1, "happening": h_name, "caught": outcome, "text": text})
        else:
            # Keyed-in neighbour edge check: at most one neighbour roll per happening
            adj_hit = next((nb for nb in sorted(neighbours) if nb in sensed_by_place), None)
            if adj_hit:
                r = dice.catch(resident_id, keen_on=keen_on, from_neighbour=True, conditions=conditions, what=f"{h_name} (from {adj_hit})")
                entry = sensed_by_place[adj_hit]
                details.append({"happening": h_name, "from": adj_hit, "from_neighbour": True, "outcome": r.outcome, "total": r.total, "natural": r.natural})
                if r.outcome != "nothing":
                    notices.append({"number": len(notices) + 1, "happening": h_name, "caught": "edge", "text": entry["edge"]})
    return notices, details


def cmd_try(args) -> int:
    """Piece 2: Run one resident's real Evening turn, real Catching rolls, and Round 1 against Ollama."""
    paths = config.story_paths()
    wb, story_dir = paths["worldbuilding"], paths["story"]
    shared, characters = vctx.load_characters(wb)
    seed_text = (wb / "seed.md").read_text(encoding="utf-8")
    cast = vctx.extract_cast_entries(seed_text)
    all_places = vctx.seed_places_list(seed_text)
    places_toml = vctx.load_places(wb)

    resident_id = args.resident
    if resident_id not in cast or resident_id not in characters:
        raise SystemExit(f"Unknown resident {resident_id!r}; available: {', '.join(sorted(characters))}")

    if args.sample:
        divination, source_label, tag_prefix, late = sample_divination(), "world/fixtures/sample-divination.json", "sample", False
    else:
        div_run = vd.OUTPUT / args.divination if args.divination else _latest_divination(args.day)
        divination = json.loads((div_run / vd.HANDOFF_FILE).read_text(encoding="utf-8"))
        source_label, tag_prefix = str(div_run.relative_to(REPO)), div_run.name.split("_")[0]
        late = _divination_late_night(div_run)

    tired = bool(args.tired or late)
    dice = vdice.Dice(seed=args.seed, characters=characters)
    if args.mood:
        if args.mood not in shared["board"]:
            raise SystemExit(f"'{args.mood}' is not on the mood board: {', '.join(shared['board'])}")
        rolled = {"mood": args.mood, "set_by_hand": True, "tired": tired}
    else:
        rolled = dice.mood(resident_id, characters[resident_id]["moods"], shared["tired_moods"] if tired else None)

    import venus_chronicler as vchron
    conditions = [TIRED] if tired else []
    existing_c = {c["name"] for c in conditions}
    for c in vchron.active_conditions_for_episode(story_dir, resident_id, CONDITIONS):
        if c["name"] not in existing_c:
            conditions.append(c)
            existing_c.add(c["name"])
    eligible_places = resident_map.names(characters[resident_id])
    ledger = vchron.load_ledger(story_dir)
    previous = (ledger.get("residents") or {}).get(resident_id) or {}
    origin = previous.get("last_physical_place")
    origin = origin if origin in all_places else None

    records = vm.load_memory_store(story_dir)
    embedder, embed_status = _try_embedder(args.no_embed or not records)
    ecfg, mcfg = config.embedding_settings(), config.memory_settings()

    def run_recall(place: str | None, others: list[str], texts: list[str]) -> vm.RetrievalResult:
        q_text, q_tags = vm.turn_query(place=place, others_here=others, texts=texts)
        return vm.recall(
            records, resident_id=resident_id, mode=mcfg["mode"], recent_count=mcfg["recent_count"],
            query_text=q_text, query_tags=q_tags, embedder=embedder,
            min_score=ecfg["min_score"] if embedder else 0.25,
            **vm.recall_limits(records, resident_id, ecfg),
        )

    mem_eve = run_recall(None, [], vm.opening_query_texts(
        mood=rolled["mood"], venus_message=divination.get("venus_message"), sky_and_weather=divination.get("sky_and_weather"),
        phase_text=vctx.episode_phase_text(divination, resident_id)))
    common = dict(resident_id=resident_id, mood=rolled["mood"], conditions=conditions, divination=divination)
    sys_prompt = vctx.assemble_context("resident.system", **common)
    eve_prompt = vctx.assemble_context(
        "resident.opening", **common, prior_leavers=[], eligible_places=eligible_places, memory_result=mem_eve,
        opening_origin=origin, opening_dice=dice, episode_num=int(ledger.get("last_episode", 0)) + 1,
        after_somewhere=previous.get(tu.AFTER_KEY),
    )

    model_tag = "dry-run" if args.dry_run else args.model.replace(":", "-").replace("/", "-")
    base_name = f"{resident_id}-{tag_prefix}" if not args.dry_run else f"{resident_id}-dry-run"
    run_name = f"{base_name}_{model_tag}_{time.strftime('%Y%m%d-%H%M%S')}" if args.snapshot else base_name
    run_dir = OUTPUT / "try" / run_name
    _prepare_dir(run_dir)

    messages = [
        {"role": "system", "content": sys_prompt.verbatim.strip()},
        {"role": "user", "content": eve_prompt.verbatim.strip()},
    ]
    (run_dir / f"try-{resident_id}-1-system.md").write_text(sys_prompt.render_annotated(base_dir=run_dir), encoding="utf-8")
    (run_dir / f"try-{resident_id}-1-evening.md").write_text(eve_prompt.render_annotated(base_dir=run_dir), encoding="utf-8")
    (run_dir / "1-evening-input.txt").write_text(vc.model_input_text(messages), encoding="utf-8")

    print(f"{cast[resident_id]['name']} try ({source_label}): mood={rolled['mood']}{' (tired)' if tired else ''}; dice seed={dice.seed}")
    print(f"  Memory: {len(records)} archived record(s) · RAG {embed_status}")
    print(f"  Output: {run_dir}")

    if args.dry_run:
        dice.save(run_dir / "dice-rolls.json")
        _write_json(run_dir / "run.json", {
            "resident": resident_id, "divination": source_label, "dice_seed": dice.seed,
            "dry_run": True, "mood": rolled, "conditions": conditions, "eligible_places": eligible_places,
        })
        print("  dry-run: Evening input saved; pass without --dry-run to call Ollama.")
        return 0

    # ---- Call 1: Evening ----
    eve_schema = evening_schema(eligible_places)
    eve_resp = vc.call_ollama(args.model, messages, args.num_ctx, args.temperature, args.think, schema=eve_schema)
    _write_json(run_dir / "1-evening-raw.json", eve_resp)
    try:
        eve_reply = json.loads(eve_resp.get("message", {}).get("content", ""))
    except ValueError:
        print(f"  Evening reply was not valid JSON; see {run_dir / '1-evening-raw.json'}")
        dice.save(run_dir / "dice-rolls.json")
        return 1
    _write_json(run_dir / "1-evening-reply.json", eve_reply)
    def call_navigation(label: str, nav_messages: list[dict], schema: dict) -> dict:
        response = vc.call_ollama(args.model, nav_messages, args.num_ctx, args.temperature, args.think, schema=schema)
        return {"parsed": json.loads(response.get("message", {}).get("content", "")), "seconds": 0}
    nav_result = navigation.resolve_opening(
        call_navigation, dice, resident_id=resident_id, character=characters[resident_id], places=places_toml,
        current_place=origin, where_i_go=eve_reply["where_i_go"], opening_or_action=eve_reply.get("my_opening"),
        wandering_hint=navigation.navigation_hint(next(
            (b.meta for b in eve_prompt.blocks if b.block_id == "evening_situation"), {}).get("wandering_hint")),
        descriptions=vctx.seed_place_descriptions(seed_text), resident_name=cast[resident_id]["name"],
    )
    _write_json(run_dir / "1-opening-navigation.json", nav_result)
    chosen_place = nav_result["resolved_place"]
    eve_sec = round((eve_resp.get("total_duration") or 0) / 1e9, 1)
    print(f"  Evening -> {chosen_place} ({eve_sec} s)")

    # ---- Real Catching Rolls ----
    notices, catch_details = roll_catching_for_place(
        dice, resident_id, chosen_place, divination, places_toml, conditions=conditions
    )
    for d in catch_details:
        nb_tag = f" [neighbour: {d['from']}]" if d["from_neighbour"] else ""
        print(f"    catch {d['happening']}{nb_tag}: nat {d['natural']} -> total {d['total']} -> {d['outcome']}")

    # ---- Call 2: Round 1 ----
    neighbours = places_toml.get(chosen_place, {}).get("neighbours", [])
    round_data = {
        "place": chosen_place,
        "others_here": [],
        "previous_outcome": f"You arrived at {chosen_place}.",
        "notices": [{"number": n["number"], "text": n["text"]} for n in notices],
    }
    mem_rnd = run_recall(chosen_place, [], [n["text"] for n in notices])
    rnd_prompt = vctx.assemble_context("resident.round", **common, round_data=round_data, memory_result=mem_rnd)
    round_messages = messages + [
        {"role": "assistant", "content": json.dumps(eve_reply, ensure_ascii=False, indent=1)},
        {"role": "user", "content": rnd_prompt.verbatim.strip()},
    ]
    (run_dir / f"try-{resident_id}-2-round.md").write_text(rnd_prompt.render_annotated(base_dir=run_dir), encoding="utf-8")
    (run_dir / "2-round-input.txt").write_text(vc.model_input_text(round_messages), encoding="utf-8")

    rnd_schema = round_schema(len(notices), neighbours)
    rnd_resp = vc.call_ollama(args.model, round_messages, args.num_ctx, args.temperature, args.think, schema=rnd_schema)
    _write_json(run_dir / "2-round-raw.json", rnd_resp)
    try:
        rnd_reply = json.loads(rnd_resp.get("message", {}).get("content", ""))
    except ValueError:
        print(f"  Round 1 reply was not valid JSON; see {run_dir / '2-round-raw.json'}")
        dice.save(run_dir / "dice-rolls.json")
        return 1
    _write_json(run_dir / "2-round-reply.json", rnd_reply)
    rnd_sec = round((rnd_resp.get("total_duration") or 0) / 1e9, 1)
    print(f"  Round 1 -> {len(notices)} notice(s), move_to={rnd_reply.get('move_to')!r} ({rnd_sec} s)")

    dice.save(run_dir / "dice-rolls.json")
    _write_json(run_dir / "run.json", {
        "resident": resident_id, "divination": source_label, "model": args.model, "num_ctx": args.num_ctx,
        "temperature": args.temperature, "think": args.think, "dice_seed": dice.seed, "mood": rolled,
        "conditions": conditions, "chosen_place": chosen_place, "catching": catch_details,
    })
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="piece", required=True)

    p_ins = sub.add_parser("inspect", help="inspect verbatim + annotated prompts and schemas for a resident, 'all', or 'diviner-diff'")
    p_ins.add_argument("target", help="resident slug (cat, octopus, inkblob, axolotl, anglerfish, jellyfish), 'all', or 'diviner-diff'")
    p_ins.add_argument("--fixture", choices=["night-1", "night-n"], default="night-1", help="Night-1 baseline or Night-N multi-episode fixture")
    p_ins.add_argument("--tired", action="store_true", help="apply late-night tiredness")
    p_ins.add_argument("--seed", type=int, help="dice seed for repeatable mood roll")
    p_ins.add_argument("--mood", help="set tonight's starting mood directly")
    p_ins.add_argument("--no-embed", action="store_true", help="skip Ollama embeddings and use lexical/tag scoring only")
    p_ins.add_argument("--snapshot", action="store_true", help="keep a timestamped copy instead of refreshing in place")

    p_try = sub.add_parser("try", help="run a resident's real Evening turn, Catching rolls, and Round 1 via Ollama")
    p_try.add_argument("resident", help="cat, octopus, inkblob, axolotl, anglerfish or jellyfish")
    src_group = p_try.add_mutually_exclusive_group(required=True)
    src_group.add_argument("--day", help="YYYY-MM-DD: use the latest diviner run for that day")
    src_group.add_argument("--divination", help="a diviner run folder name under private/diviner/")
    src_group.add_argument("--sample", action="store_true", help="use world/fixtures/sample-divination.json")
    p_try.add_argument("--tired", action="store_true", help="force late-night tiredness")
    p_try.add_argument("--seed", type=int, help="dice seed for repeatable mood and catching rolls")
    p_try.add_argument("--mood", help="set tonight's starting mood instead of rolling")
    p_try.add_argument("--model", default="gemma4:26b")
    p_try.add_argument("--num-ctx", type=int, default=65536)
    p_try.add_argument("--temperature", type=float, default=0.8)
    p_try.add_argument("--think", action="store_true")
    p_try.add_argument("--no-embed", action="store_true", help="skip Ollama embeddings and use lexical/tag scoring only")
    p_try.add_argument("--dry-run", action="store_true", help="build Evening input and dice log only, call no model")
    p_try.add_argument("--snapshot", action="store_true", help="keep a timestamped copy instead of refreshing in place")

    p_sheet = sub.add_parser("sheet", help="build a resident's character sheet and full system prompt")
    p_sheet.add_argument("resident", help="cat, octopus, inkblob, axolotl, anglerfish or jellyfish")
    p_sheet.add_argument("--tired", action="store_true", help="as after one of the owner's late nights")
    p_sheet.add_argument("--seed", type=int, help="seed for the dice, to repeat a roll")
    p_sheet.add_argument("--mood", help="set tonight's mood instead of rolling it")
    p_sheet.add_argument("--snapshot", action="store_true", help="keep a timestamped copy instead of refreshing in place")

    args = parser.parse_args(argv)
    if args.piece == "inspect":
        if args.target == "diviner-diff":
            return cmd_inspect_diviner_diff(snapshot=args.snapshot)
        if args.target == "all":
            return cmd_inspect_all(args)
        return cmd_inspect_resident(args)
    if args.piece == "try":
        return cmd_try(args)
    return cmd_sheet(args)


if __name__ == "__main__":
    with vc.resumable():
        sys.exit(main())

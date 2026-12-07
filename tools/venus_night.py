"""The residents' night: single-source prompt assembly, turn schemas, and inspection tools.

Every prompt is assembled from prompts/context-map.toml through tools/venus_context.py so
documentation, visibility rules, and running code cannot drift.

Usage:
    python tools/venus_night.py inspect cat                              # Night-1 suite (verbatim + annotated)
    python tools/venus_night.py inspect cat --tired --seed 7             # Night-1 while tired
    python tools/venus_night.py inspect cat --fixture night-n --seed 7   # Night-5 fixture with chronicler state + RAG
    python tools/venus_night.py inspect diviner-diff                     # Compare legacy diviner.md vs single-source
    python tools/venus_night.py sheet cat --seed 7                       # Build system prompt & sheet only

Writes reviewable verbatim + annotated files and manifests to private/night/ (git-ignored).
"""
from __future__ import annotations

import argparse
import copy
import difflib
import json
import random
import sys
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config  # noqa: E402
import venus_activity as va  # noqa: E402
import venus_context as vctx  # noqa: E402
import venus_diviner as vd  # noqa: E402
import venus_memory as vm  # noqa: E402

REPO = config.REPO
OUTPUT = REPO / "private" / "night"
DIAGNOSTICS = REPO / "private" / "diagnostics" / "night"

# Agreed conditions (docs/story-machinery.md): each is a narrative frame + temporary modifier.
TIRED = {
    "name": "tired",
    "frame": "Heavy-lidded and slower to rouse; warm quiet spots pull harder than usual.",
    "poor_at": "staying alert",
}
SOAKED = {
    "name": "soaked",
    "frame": "Wet fur or slick limbs make you chilled, prickly, and keen to dry off.",
    "poor_at": "keeping still in the cold",
}
SHAKEN = {
    "name": "shaken",
    "frame": "Something unsettled you earlier; your nerves stay taut.",
    "poor_at": "keeping your composure",
}
EMBOLDENED = {
    "name": "emboldened",
    "frame": "Something went well on a recent night; you feel steadier than usual.",
    "good_at": "pressing on toward something uncertain",
}

# Agreed named difficulty ladder for Attempting rolls (docs/story-machinery.md).
DIFFICULTY_LADDER = {
    "very easy": 5,
    "easy": 8,
    "fairly easy": 10,
    "ordinary": 12,
    "fairly hard": 14,
    "hard": 16,
    "very hard": 18,
    "all but impossible": 20,
}


# ============================================================================
# Mechanics Helpers (Moods & Stat Overrides)
# ============================================================================

def load_characters(folder: Path | None = None) -> tuple[dict, dict[str, dict]]:
    wb = folder.parent if folder is not None else config.story_paths()["worldbuilding"]
    if folder is not None and folder.name != "characters":
        wb = folder
    return vctx.load_characters(wb)


def roll_mood(weights: dict, tired_moods: dict | None, rng: random.Random) -> dict:
    """Roll tonight's starting mood by weight; after a late night, tired_moods tilts the weights first."""
    tired = bool(tired_moods)
    used = {mood: w * (tired_moods.get(mood, 1) if tired else 1) for mood, w in weights.items()}
    moods = [m for m in used if used[m] > 0]
    mood = rng.choices(moods, weights=[used[m] for m in moods])[0]
    return {"mood": mood, "weights": used, "tired": tired}


def effective_stat_modifier(base_value: int, exception: str | None = None) -> int:
    """Apply the agreed exception override rule (docs/story-machinery.md).

    An exception is a strong override, not a small dent:
      - good_at:      max(base + 2, +2)
      - very_good_at: max(base + 4, +4)
      - poor_at:      min(base - 2, -2)
      - very_poor_at: min(base - 4, -4)
    """
    if exception == "good_at":
        return max(base_value + 2, 2)
    if exception == "very_good_at":
        return max(base_value + 4, 4)
    if exception == "poor_at":
        return min(base_value - 2, -2)
    if exception == "very_poor_at":
        return min(base_value - 4, -4)
    if exception is None:
        return base_value
    raise ValueError(f"Unknown stat exception kind: {exception!r}")


# ============================================================================
# Four Resident Turn JSON Schemas
# ============================================================================

def evening_schema(eligible_places: list[str]) -> dict:
    return {
        "type": "object",
        "properties": {
            "where_i_go": {"type": "string", "enum": list(eligible_places)},
            "my_evening": {"type": "string"},
        },
        "required": ["where_i_go", "my_evening"],
    }


def round_schema(notice_count: int, neighbouring_places: list[str]) -> dict:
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
                    "why": {"type": "string"},
                },
                "required": ["notice", "how_i_read_it", "why"],
            },
        }
    else:
        notices_prop = {"type": "array", "maxItems": 0}

    move_prop: dict[str, Any] = (
        {"type": ["string", "null"], "enum": list(neighbouring_places) + [None]}
        if neighbouring_places
        else {"type": "null"}
    )
    return {
        "type": "object",
        "properties": {
            "notices": notices_prop,
            "what_i_do": {"type": "string"},
            "move_to": move_prop,
            "meanwhile": {"type": "string"},
        },
        "required": ["notices", "what_i_do", "move_to", "meanwhile"],
    }


def exchange_schema() -> dict:
    return {
        "type": "object",
        "properties": {
            "how_i_read_it": {"type": "string"},
            "what_i_do": {"type": "string"},
            "pulling_away": {"type": "boolean"},
        },
        "required": ["how_i_read_it", "what_i_do", "pulling_away"],
    }


def journal_schema() -> dict:
    return {
        "type": "object",
        "properties": {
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
        },
        "required": ["entry", "thoughts_on_others", "what_lingers"],
    }


# ============================================================================
# Synthetic Inspection Fixtures (Night 1 & Night N)
# ============================================================================

SAMPLE_DIVINATION = {
    "tonights_weave": "[DIVINER-ONLY WEAVE: must never appear in resident prompts]",
    "venus_message": (
        "Low above the lake, Venus hangs heavy and rose-amber through slow lavender cloud bands. "
        "Its reflection does not settle into one steady bar on the water; it breaks into wide, "
        "patient pulses that brighten, pause, and dim again."
    ),
    "sky_and_weather": (
        "Damp still air over the house and woods. Thin pink-violet mist curls low over the porch steps "
        "and gathers along the dock planks; the sky above the treeline is clear enough for sparse stars."
    ),
    "happenings": [
        {
            "name": "The Lantern Moth's Shadow",
            "carries": ["A lingering restlessness"],
            "woven_into_the_currents": "[HIDDEN CURRENT STRAND]",
            "woven_into_the_soul": "[HIDDEN SOUL STRAND]",
            "woven_into_the_cosmology": "A pale flicker between the porch lantern and the pink reflection on the water.",
            "woven_into_places_and_residents": "[HIDDEN PLACES STRAND]",
            "what_begins": "[HIDDEN FULL HAPPENING]",
            "where": "Porch",
            "how_it_can_be_sensed": [
                {
                    "from": "Porch",
                    "what": "Beneath the porch eaves, the hanging lantern dims twice in slow rhythm; tiny dry wingbeats brush the glass, leaving a faint trail of silver-violet dust on the railing.",
                    "edge": "A dry, papery flutter somewhere above the porch railing, gone when you look up.",
                },
                {
                    "from": "Underwater (The Deep)",
                    "what": "Two faint rose rings answer the lantern flicker from below the dark weeds.",
                    "edge": "A brief pale ring drifting up from the dark weeds.",
                },
            ],
            "what_it_leaves_open": "[HIDDEN OPEN QUESTIONS]",
        }
    ],
}


def build_night_n_fixture(resident_id: str, base_characters: dict[str, dict]) -> dict[str, Any]:
    """Synthetic Night-5 fixture proving chronicler standing state, evolved relationships,
    active conditions, Holding reactions, and visibility-gated RAG recall."""
    chars = copy.deepcopy(base_characters)
    if resident_id == "cat":
        chars["cat"]["relationships"]["octopus"]["regard"] = (
            "You share a home with the Octopus and are warm with one another. Three nights ago it "
            "pushed a dry cedar plank onto the dock steps so your paws would not get wet while watching the water."
        )
        chars["cat"]["relationships"]["octopus"]["ways"] = [
            "sitting side by side on the Study windowsill while it clicks the telescope wheel",
            "batting at the small dry stones it leaves in neat rows on the floorboards",
        ]
        chars["cat"]["relationships"]["inkblob"]["regard"] = (
            "You share a home with the Inkblob and are warm with one another, though its sudden mimicry "
            "of your tail silhouette startled you once on the porch."
        )
        chars["cat"]["relationships"]["inkblob"]["ways"] = [
            "trading slow blinks when it curls into a matching shadow beside the warm monitor",
            "keeping half a room's distance when it ripples too fast",
        ]

    standing_state = (
        "### Where things stand for you\n"
        "Four nights have passed since you began keeping track. The potted seedling on the Study windowsill "
        "tilted noticeably toward the lake two nights ago, and the Porch lantern has begun humming softly whenever mist rolls in.\n\n"
        "### Threads and curiosities on your mind\n"
        "- A pale papery wing-sound near the Porch eaves on Night 2 that vanished before you could pounce.\n"
        "- The Octopus's growing row of flat wet stones by the Study door—one of them smelled faintly of ozone.\n\n"
        "### Recent nights\n"
        "- **Night 3:** You followed the Octopus to the Shore / Dock, tested a cold ripple with one paw, and retreated to the warm monitor after a sudden splash.\n"
        "- **Night 4:** You spent a quiet evening on the Porch watching violet mist pool along the railing; the Inkblob sat beside you in a small curled shape."
    )

    memory_records = [
        {
            "id": "ep002-cat-journal-porch",
            "episode": 2,
            "kind": "your journal",
            "perspective": "cat",
            "visible_to": ["cat"],
            "places": ["Porch"],
            "characters": ["cat"],
            "tags": ["porch", "lantern", "wingbeats", "dust", "mist"],
            "text": (
                "On the Porch under the eaves I heard a dry papery flutter beside the lantern glass. "
                "When I leaped onto the railing, only a smudge of pale violet dust remained, smelling faintly of rain and warm paper."
            ),
        },
        {
            "id": "ep004-cat-journal-inkblob",
            "episode": 4,
            "kind": "your journal",
            "perspective": "cat",
            "visible_to": ["cat"],
            "places": ["Porch"],
            "characters": ["cat", "inkblob"],
            "tags": ["porch", "inkblob", "mimicry", "startled"],
            "text": (
                "The Inkblob came onto the Porch and copied my crouched shape down to the twitch at the tip of my tail. "
                "It startled me so badly I puffed up and hissed before I realized it was only trying to sit beside me."
            ),
        },
        {
            "id": "ep001-cat-journal-keyboard",
            "episode": 1,
            "kind": "your journal",
            "perspective": "cat",
            "visible_to": ["cat"],
            "places": ["Indoors (The Study)"],
            "characters": ["cat"],
            "tags": ["study", "monitor", "sleep", "seedling"],
            "text": (
                "Curled up across the warm desk keyboard until my chin rested on the edge. "
                "The Study monitor hummed softly and the potted seedling stayed completely still all night."
            ),
        },
        {
            "id": "ep002-octopus-private-secret",
            "episode": 2,
            "kind": "octopus journal",
            "perspective": "octopus",
            "visible_to": ["octopus"],
            "places": ["Porch", "Shore / Dock"],
            "characters": ["octopus"],
            "tags": ["porch", "lantern", "wingbeats", "dust", "secret"],
            "text": (
                "SECRET OCTOPUS PRIVATE JOURNAL: I hid a glowing dock stone under the porch lantern "
                "and counted seventeen wingbeats—this must NEVER leak into the Cat's prompt."
            ),
        },
    ]

    return {
        "characters": chars,
        "standing_state": standing_state,
        "conditions": [TIRED, SOAKED],
        "memory_records": memory_records,
        "prior_leavers": [("The Octopus", "Shore / Dock")],
        "round_data": {
            "place": "Porch",
            "others_here": [
                {"who": "The Inkblob", "doing": "Resting near the porch step, its dark-ink edges rippling softly into a small crouched shape with a twitching tail."}
            ],
            "previous_outcome": "You padded quietly out onto the damp porch boards, shaking cold dew from your front paws.",
            "holding_reaction": {
                "reaction": "A sudden gust rattled the hanging lantern overhead; before you could choose, your back arched, your fur puffed, and you hissed softly, skittering two paces toward the railing.",
                "touched": "your nerve's poor-at: being startled",
            },
            "notices": [
                {
                    "number": 1,
                    "text": SAMPLE_DIVINATION["happenings"][0]["how_it_can_be_sensed"][0]["what"],
                }
            ],
        },
        "exchange_data": {
            "place": "Porch",
            "with_who": "The Inkblob",
            "what_they_did": "It flattens slightly after your hiss, softens its neon rim to a low steady pink, and slowly blinks two wide pale eye-spots in your direction from a respectful pace away.",
            "how_it_landed": "Unmistakably gentle and apologetic—not a rush, an offering of calm space.",
        },
    }


def build_night_1_fixture(resident_id: str, home_places: list[str]) -> dict[str, Any]:
    place = "Porch" if "Porch" in home_places else home_places[0]
    return {
        "prior_leavers": [("The Octopus", "Shore / Dock")] if resident_id != "octopus" else [],
        "round_data": {
            "place": place,
            "others_here": [],
            "previous_outcome": f"You settled into {place}, taking in the quiet dusk air.",
            "notices": [
                {
                    "number": 1,
                    "text": SAMPLE_DIVINATION["happenings"][0]["how_it_can_be_sensed"][0]["edge"],
                }
            ],
        },
        "exchange_data": {
            "place": place,
            "with_who": "The Octopus" if resident_id != "octopus" else "The Cat",
            "what_they_did": (
                "It sets a damp, flat shore stone down on the planks a paw's length from you, its skin rippling with slow pale-teal bands."
                if resident_id != "octopus"
                else "It sits a pace away, tucks its paws under its chest, and gives you one long, deliberate slow blink."
            ),
            "how_it_landed": "Quiet, unhurried, and friendly.",
        },
    }


# ============================================================================
# CLI Commands
# ============================================================================

def _write_json(path: Path, data: Any) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def _try_embedder(no_embed: bool) -> tuple[vm.OllamaEmbedder | None, str]:
    if no_embed:
        return None, "disabled (--no-embed)"
    cfg = config.embedding_settings()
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


def cmd_inspect_diviner_diff() -> int:
    """Compare the legacy flat prompts/diviner.md against the single-source context-map assembly."""
    handle = va.load_settings()["handle"]
    seed = vd.seed_text()
    legacy = (
        vd.PROMPT.read_text(encoding="utf-8")
        .replace("{seed}", seed)
        .replace("{story_so_far}", vd.STORY_START)
        .replace("{handle}", handle)
    )
    assembled = vd.assemble_diviner_system(handle=handle)
    diff_lines = list(difflib.unified_diff(
        legacy.splitlines(keepends=True),
        assembled.verbatim.splitlines(keepends=True),
        fromfile="legacy:prompts/diviner.md",
        tofile="assembled:context-map.toml (diviner.system)",
        n=2,
    ))
    run_dir = OUTPUT / "inspect" / f"diviner-diff_{time.strftime('%Y%m%d-%H%M%S')}"
    run_dir.mkdir(parents=True)
    (run_dir / "legacy.txt").write_text(legacy, encoding="utf-8")
    (run_dir / "assembled-verbatim.txt").write_text(assembled.verbatim, encoding="utf-8")
    (run_dir / "assembled-annotated.md").write_text(assembled.render_annotated(base_dir=run_dir), encoding="utf-8")
    (run_dir / "diff.patch").write_text("".join(diff_lines), encoding="utf-8")
    _write_json(run_dir / "manifest.json", assembled.manifest)
    print(f"Diviner before/after diff written to {run_dir}")
    print(f"  legacy chars:    {len(legacy):,}")
    print(f"  assembled chars: {len(assembled.verbatim):,} ({len(assembled.blocks)} blocks)")
    print(f"  diff lines:      {len(diff_lines)}")
    return 0


def cmd_inspect_resident(args) -> int:
    wb = config.story_paths()["worldbuilding"]
    shared, characters = vctx.load_characters(wb)
    seed_text = (wb / "seed.md").read_text(encoding="utf-8")
    cast = vctx.extract_cast_entries(seed_text)
    all_places = vctx.seed_places_list(seed_text)
    places_toml = vctx.load_places(wb)

    resident_id = args.target
    if resident_id not in cast or resident_id not in characters:
        raise SystemExit(f"Unknown resident {resident_id!r}; available: {', '.join(sorted(characters))}")

    dice_seed = args.seed if args.seed is not None else random.randrange(10 ** 6)
    is_night_n = args.fixture == "night-n"
    tired = args.tired or is_night_n
    if args.mood:
        if args.mood not in shared["board"]:
            raise SystemExit(f"'{args.mood}' is not on the mood board: {', '.join(shared['board'])}")
        rolled = {"mood": args.mood, "set_by_hand": True, "tired": tired}
    else:
        rolled = roll_mood(characters[resident_id]["moods"], shared["tired_moods"] if tired else None, random.Random(dice_seed))

    home_places = vctx.resolve_home_places(cast[resident_id]["zones"], all_places)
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

    embedder, embed_status = _try_embedder(args.no_embed or not memory_records)
    ecfg = config.embedding_settings()

    # Run RAG queries for Evening, Round, and Exchange (gracefully empty on Night 1)
    def run_rag(query_text: str, tags: list[str]) -> vm.RetrievalResult:
        return vm.retrieve(
            memory_records,
            resident_id=resident_id,
            query_text=query_text,
            query_tags=tags,
            embedder=embedder,
            min_score=ecfg["min_score"] if embedder else 0.25,
            max_items=ecfg["max_items"],
            max_chars=ecfg["max_chars"],
        )

    mem_evening = run_rag(
        SAMPLE_DIVINATION["venus_message"] + " " + SAMPLE_DIVINATION["sky_and_weather"],
        ["porch", "mist", rolled["mood"]],
    )
    mem_round = run_rag(
        " ".join(n["text"] for n in round_data["notices"]) + " " + round_data.get("holding_reaction", {}).get("reaction", ""),
        [round_data["place"].lower(), "lantern", "wingbeats", "dust"],
    )
    mem_exchange = run_rag(
        exchange_data["what_they_did"] + " " + exchange_data.get("how_it_landed", ""),
        [exchange_data["place"].lower(), vctx.slug(exchange_data["with_who"]), "mimicry"],
    )

    common = dict(
        resident_id=resident_id,
        mood=rolled["mood"],
        conditions=conditions,
        characters_override=characters_override,
        resident_story_override=resident_story_override,
        resident_story_source=resident_story_source,
        divination=SAMPLE_DIVINATION,
    )

    parts = {
        "1-system": vctx.assemble_context("resident.system", **common),
        "2-evening": vctx.assemble_context(
            "resident.evening", **common, prior_leavers=prior_leavers, eligible_places=home_places, memory_result=mem_evening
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
        "evening": evening_schema(home_places),
        "round": round_schema(len(round_data["notices"]), neighbours),
        "exchange": exchange_schema(),
        "journal": journal_schema(),
    }

    run_name = f"{resident_id}_{args.fixture}_{time.strftime('%Y%m%d-%H%M%S')}"
    run_dir = OUTPUT / "inspect" / run_name
    diag_dir = DIAGNOSTICS / "inspect" / run_name
    run_dir.mkdir(parents=True)
    diag_dir.mkdir(parents=True)

    manifests = {}
    index_lines = [
        f"# Inspection Bundle — {cast[resident_id]['name']} (`{args.fixture}`)",
        "",
        f"Mood: `{rolled['mood']}` · Dice seed: `{dice_seed}` · RAG: `{embed_status}`",
        "",
        "| Part | Annotated (Obsidian links) | Verbatim (exact model input) | Blocks | Size |",
        "|---|---|---|---|---|",
    ]
    for label, assembled in parts.items():
        (run_dir / f"verbatim-{label}.txt").write_text(assembled.verbatim, encoding="utf-8")
        (run_dir / f"annotated-{label}.md").write_text(assembled.render_annotated(base_dir=run_dir), encoding="utf-8")
        manifests[label] = assembled.manifest
        index_lines.append(
            f"| `{label}` | [annotated-{label}.md](annotated-{label}.md) | "
            f"[verbatim-{label}.txt](verbatim-{label}.txt) | {len(assembled.blocks)} | "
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
    (run_dir / "INDEX.md").write_text("\n".join(index_lines) + "\n", encoding="utf-8")

    _write_json(run_dir / "schemas.json", schemas)
    _write_json(run_dir / "manifest.json", {
        "resident": resident_id,
        "fixture": args.fixture,
        "dice_seed": dice_seed,
        "mood_roll": rolled,
        "conditions": conditions,
        "embed_mode": embed_status,
        "parts": manifests,
    })
    _write_json(diag_dir / "rolls.json", dict(rolled, dice_seed=dice_seed, conditions=conditions))

    print(f"{cast[resident_id]['name']} ({args.fixture}): mood={rolled['mood']}{' (tired)' if tired else ''}; dice seed={dice_seed}")
    print(f"  RAG mode: {embed_status}")
    print(f"  Output:   {run_dir}")
    for label, assembled in parts.items():
        print(f"    {label:12} {len(assembled.verbatim):>6,} chars (~{round(len(assembled.verbatim)/4):>4,} tokens) | {len(assembled.blocks)} blocks")
    return 0


def cmd_sheet(args) -> int:
    wb = config.story_paths()["worldbuilding"]
    shared, characters = vctx.load_characters(wb)
    seed_text = (wb / "seed.md").read_text(encoding="utf-8")
    cast = vctx.extract_cast_entries(seed_text)
    if args.resident not in cast or args.resident not in characters:
        raise SystemExit(f"Unknown resident {args.resident!r}; available: {', '.join(sorted(characters))}")

    dice_seed = args.seed if args.seed is not None else random.randrange(10 ** 6)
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
    sheet_block = next(b for b in assembled.blocks if b.block_id == "character_sheet")
    run = f"{args.resident}_{time.strftime('%Y%m%d-%H%M%S')}"
    out, data = OUTPUT / "sheets" / run, DIAGNOSTICS / "sheets" / run
    out.mkdir(parents=True)
    data.mkdir(parents=True)
    (out / "sheet.txt").write_text(sheet_block.text + "\n", encoding="utf-8")
    (out / "system.txt").write_text(assembled.verbatim, encoding="utf-8")
    (out / "system-annotated.md").write_text(assembled.render_annotated(base_dir=out), encoding="utf-8")
    _write_json(data / "rolls.json", dict(rolled, dice_seed=dice_seed, conditions=conditions))
    _write_json(data / "manifest.json", assembled.manifest)
    print(f"{cast[args.resident]['name']}: tonight {rolled['mood']}{' (tired)' if args.tired else ''}; dice seed {dice_seed}")
    print(f"  sheet:     {out / 'sheet.txt'} ({len(sheet_block.text):,} characters)")
    print(f"  system:    {out / 'system.txt'} ({len(assembled.verbatim):,} characters)")
    print(f"  annotated: {out / 'system-annotated.md'}")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="piece", required=True)

    p_ins = sub.add_parser("inspect", help="inspect verbatim + annotated prompts and schemas for a resident or diviner-diff")
    p_ins.add_argument("target", help="resident slug (e.g. cat, octopus, inkblob, anglerfish) or 'diviner-diff'")
    p_ins.add_argument("--fixture", choices=["night-1", "night-n"], default="night-1", help="Night-1 baseline or Night-N multi-episode fixture")
    p_ins.add_argument("--tired", action="store_true", help="apply late-night tiredness")
    p_ins.add_argument("--seed", type=int, help="dice seed for repeatable mood roll")
    p_ins.add_argument("--mood", help="set tonight's starting mood directly")
    p_ins.add_argument("--no-embed", action="store_true", help="skip Ollama embeddings and use lexical/tag scoring only")

    p_sheet = sub.add_parser("sheet", help="build a resident's character sheet and full system prompt")
    p_sheet.add_argument("resident", help="cat, octopus, inkblob, axolotl, anglerfish or jellyfish")
    p_sheet.add_argument("--tired", action="store_true", help="as after one of the owner's late nights")
    p_sheet.add_argument("--seed", type=int, help="seed for the dice, to repeat a roll")
    p_sheet.add_argument("--mood", help="set tonight's mood instead of rolling it")

    args = parser.parse_args(argv)
    if args.piece == "inspect":
        if args.target == "diviner-diff":
            return cmd_inspect_diviner_diff()
        return cmd_inspect_resident(args)
    return cmd_sheet(args)


if __name__ == "__main__":
    sys.exit(main())

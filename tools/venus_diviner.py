"""Step 3 of the episode pipeline: the diviner.

Reads one day's reading from step 2 (`day-on-venus.json`) and the world seed, and sets
things in motion in the world: Venus's message as images, the sky and weather, and a few
happenings that begin. It resolves nothing. One local model call.

    python tools/venus_diviner.py --day 2026-11-29             # uses the latest step-2 run for that day
    python tools/venus_diviner.py --currents <step-2 run name>
    python tools/venus_diviner.py --quiet                       # a day with nothing on Venus
    python tools/venus_diviner.py --day 2026-11-29 --dry-run    # build the input only

The seed's sections 1 to 7 go into the prompt verbatim (section 8 is the visual spec).
Writes to private/diviner/<run>/ (git-ignored):
  model-input.txt     exactly what the model received
  divination.json     the model reply with code-rolled sky metadata: what step 4 receives
Checks and raw data go to private/diagnostics/diviner/<run>/.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config  # noqa: E402
import venus_activity as va  # noqa: E402
import venus_dice as vdice  # noqa: E402
import venus_context as vctx  # noqa: E402
import venus_currents as vc  # noqa: E402
import venus_chronicler as chronicler  # noqa: E402
import venus_continuity_checks as continuity_checks  # noqa: E402
import venus_reach

REPO = va.REPO
PROMPT = REPO / "prompts" / "diviner.md"  # legacy flat prompt kept for before/after diffing
OUTPUT = REPO / "private" / "diviner"
DIAGNOSTICS = REPO / "private" / "diagnostics" / "diviner"
INPUT_FILE, ANNOTATED_FILE, HANDOFF_FILE = "model-input.txt", "annotated-input.md", "divination.json"
SEED_STOP = "## 8."  # the visual spec starts here; the diviner gets everything before it

# Until a chronicler keeps the story's state, the story stands at its agreed start
# (docs/story-machinery.md, "Direction the owner has agreed"); the wording is in prompts/block-text.toml.
STORY_START = vctx.load_block_text()["story_start"]["diviner"]
QUIET_DAY = {"note": "Nothing happened on Venus today: the PC was not used, or nothing was recorded. "
                     "Venus sensed no currents.", "venus_currents": []}

WOVEN = ("woven_into_the_currents", "woven_into_the_soul", "woven_into_the_cosmology", "woven_into_places_and_residents")
# Choose the kind and place before naming or drafting the happening, as in diviner-job.md.
HAPPENING_FIELDS = (
    ("kind", "where", "name", "carries")
    + WOVEN
    + ("what_begins", "how_it_can_be_sensed", "what_it_leaves_open")
)


def build_schema(places: list, *, reaches=(), venus_visible: bool | None = None) -> dict:
    """The reply's shape. Each happening says what can be sensed of it from which of the seed's
    places, so code can tell each resident only what reaches it where it is."""
    place = {"type": "string", "enum": places}
    field = lambda f: (place if f == "where" else
                       {"type": "array", "items": {"type": "string"}} if f == "carries" else
                       {"type": "array", "items": {"type": "object", "properties": {
                           "from": {"type": "string", "enum": [*places, *reaches]}, "what": {"type": "string"},
                           "edge": {"type": "string"}},
                           "required": ["from", "what", "edge"]}} if f == "how_it_can_be_sensed" else {"type": "string"})
    venus_message = {"type": ["string", "null"]}
    if venus_visible is True:
        venus_message = {"type": "string", "minLength": 1, "pattern": r"\S"}
    elif venus_visible is False:
        venus_message = {"type": "null"}
    return {
        "type": "object",
        "properties": {
            "episode_weave": {"type": "string"},
            "venus_message": venus_message,
            "sky_and_weather": {"type": "string"},
            "happenings": {"type": "array", "items": {"type": "object", "properties": {
                f: field(f) for f in HAPPENING_FIELDS}, "required": list(HAPPENING_FIELDS)}},
        },
        "required": ["episode_weave", "venus_message", "sky_and_weather", "happenings"],
    }


TEXT_FIELDS = tuple(f for f in HAPPENING_FIELDS if f != "carries")


def recent_starting_places(story_dir: Path, window: int) -> list[str]:
    """Read the places that centered happenings in the last `window` world episodes."""
    if window <= 0:
        return []
    ledger = chronicler.load_ledger(story_dir)
    episodes = ((ledger.get("continuity") or {}).get("world") or {}).get("episodes") or []
    places = {}
    for record in episodes[-window:]:
        happenings = ((record.get("details") or {}).get("divination") or {}).get("happenings") or []
        for happening in happenings:
            where = happening.get("where") if isinstance(happening, dict) else None
            if isinstance(where, str) and where.strip():
                places[where.strip()] = None
    return list(places)


def map_places(worldbuilding: Path) -> list[str]:
    """Use the same place names as the Diviner's map block."""
    return [name for name in vctx.load_places(worldbuilding) if not name.startswith("_")]


def roll_starting_places(dice: vdice.Dice, places: list[str], story_dir: Path, *,
                         count: int | None = None) -> list[str]:
    if count is None:
        count = vdice.rule(dice.rules, "starting_places.count")
    if count <= 0:
        return []
    window = vdice.rule(dice.rules, "starting_places.cooldown_episodes")
    return dice.starting_places(places, recent_places=recent_starting_places(story_dir, window), count=count)


def roll_episode_sky(story_dir: Path, *, seed: int | None = None, late_night: bool = False,
                     previous_sky: dict | None = None) -> tuple[vdice.Dice, dict]:
    if previous_sky is None:
        ledger = chronicler.load_ledger(story_dir)
        episodes = ((ledger.get("continuity") or {}).get("world") or {}).get("episodes") or []
        previous_sky = ((episodes[-1].get("details") or {}).get("divination") or {}) if episodes else {}
    dice = vdice.Dice(seed=seed)
    return dice, dice.roll_episode_sky(late_night=late_night, previous_weather=previous_sky.get("sky_weather"))


def add_episode_sky(reply: dict, sky: dict) -> tuple[dict, list[dict]]:
    """Keep the raw reply separately and normalize stray values in the handoff."""
    output = {**reply, **sky}
    message = reply.get("venus_message")
    if sky["venus_visible"] and isinstance(message, str) and message.strip():
        return output, []
    output["venus_message"] = None
    if not sky["venus_visible"] and "venus_message" in reply and message is None:
        return output, []
    return output, [{"field": "venus_message", "received": message, "used": None,
                     "reason": "visible_message_missing" if sky["venus_visible"] else "venus_below_horizon"}]


def resolve_sensing(reply: dict, places_data: dict | None = None) -> dict:
    """Strip placeholders, keep compact cues, and return sensing diagnostics."""
    places_data = places_data or {}
    reaches = places_data.get("_reaches", {})
    stripped, expanded = [], {}
    for happening in reply.get("happenings") or []:
        cues = happening.get("how_it_can_be_sensed")
        if not isinstance(cues, list):
            continue
        by_place = {}
        for index, cue in enumerate(cues):
            place = cue.get("from") if isinstance(cue, dict) else None
            if isinstance(cue, dict):
                edge = str(cue.get("edge") or "").strip().casefold()
                what = str(cue.get("what") or "").strip().casefold()
                if edge in {"", "null", "none", "n/a", "nothing", "-"} or what in {"", "null", "none"} or re.search(
                    r"\b(?:nothing is perceptible|nothing can be sensed|nothing reaches|not perceptible|cannot be sensed|imperceptible)\b",
                    what,
                ):
                    stripped.append({"happening": happening.get("name"), **cue})
                    continue
            if isinstance(place, str) and place in reaches:
                by_place.pop(place, None)
                expanded[place] = [entry["from"] for entry in venus_reach.expand_sensing([cue], places_data)]
            by_place[place if isinstance(place, str) else index] = cue
        happening["how_it_can_be_sensed"] = list(by_place.values())
    return {"stripped_unsensed_places": stripped, "expanded_reaches": expanded}


# ---------- input ----------

def seed_text(path: Path | None = None) -> str:
    """The seed's sections 1 to 7, verbatim."""
    text = (path or config.story_paths()["worldbuilding"] / "seed.md").read_text(encoding="utf-8")
    cut = text.find(SEED_STOP)
    if cut < 0:
        raise SystemExit(f"The seed has no '{SEED_STOP}' heading; check where the visual spec starts.")
    return text[:cut].rstrip().removesuffix("---").rstrip()


def seed_places(seed: str) -> list:
    """The places of the map, as the seed's section 5 names them (e.g. "Indoors (The Study)")."""
    section = seed[seed.index("## 5."):seed.index("## 6.")]
    return re.findall(r"^\d+\.\s+\*\*(.+?):\*\*", section, re.M)


def assemble_diviner_system(
    story_so_far: str | None = None,
    *,
    seed_override: str | None = None,
    handle: str | None = None,
    story_dir: Path | None = None,
    worldbuilding: Path | None = None,
    perspective_mode: str | None = None,
    sky: dict | None = None,
    rolled_places: list[str] | None = None,
) -> vctx.AssembledPrompt:
    """Assemble the diviner system prompt from prompts/context-map.toml (single source of truth).

    When `story_so_far` is None, uses the world ledger, or the agreed start before episode 1.
    """
    resolved_handle = handle if handle is not None else va.load_settings()["handle"]
    return vctx.assemble_context(
        "diviner.system",
        worldbuilding=worldbuilding,
        story_dir=story_dir,
        handle=resolved_handle,
        story_so_far=story_so_far,
        seed_override=seed_override,
        perspective_mode=perspective_mode,
        divination=sky,
        rolled_places=rolled_places,
    )


def check_divination(assembled, divination, *, worldbuilding, story_dir, out_dir, mode, dry_run=False, caller=None, diagnostics_root=None):
    record = next(b.text for b in assembled.blocks if b.block_id == "diviner_story_so_far")
    ledger = chronicler.load_ledger(story_dir)
    episodes = ((ledger.get("continuity") or {}).get("world") or {}).get("episodes") or []
    draft = [{k: h[k] for k in ("name", "where", "what_begins", "what_it_leaves_open", "how_it_can_be_sensed") if k in h}
             for h in divination.get("happenings", [])]
    if caller is None and not dry_run and episodes:
        import venus_narrator as narrator
        caller = narrator._default_ollama_caller("gemma4:26b", 65536, 0.2, False)
    return continuity_checks.run_check("diviner", worldbuilding=worldbuilding, story_dir=story_dir,
        episode=chronicler.next_episode_number(story_dir), mode=mode, out_dir=out_dir, caller=caller,
        record=record, draft=draft, dry_run=dry_run, diagnostics_root=diagnostics_root,
        record_modes=[{"episode": e.get("episode") or e.get("id") or i, "mode": e.get("perspective_mode")} for i, e in enumerate(episodes[-config.continuity_settings()["recent_episodes"]:], start=max(1, len(episodes) - config.continuity_settings()["recent_episodes"] + 1))],
        skip_reason=None if episodes else "No world record yet (first episode)")


def build_messages(reading: dict, seed: str | None = None, story_so_far: str | None = None, *,
                   worldbuilding: Path | None = None, story_dir: Path | None = None,
                   rolled_places: list[str] | None = None) -> list:
    assembled = assemble_diviner_system(story_so_far=story_so_far, seed_override=seed,
                                        worldbuilding=worldbuilding, story_dir=story_dir, rolled_places=rolled_places)
    return [{"role": "system", "content": assembled.verbatim.strip()},
            {"role": "user", "content": "The day on Venus:\n\n" + json.dumps(reading, ensure_ascii=False, indent=1)}]


def prompt_size(messages: list[dict]) -> dict:
    chars = sum(len(message["content"]) for message in messages)
    return {"prompt_chars": chars, "prompt_tokens_approx": round(chars / 4)}


# ---------- checks ----------

def reading_terms(reading: dict, step2_packet: dict | None, seed: str, handle: str) -> set:
    """Names from the day that must not enter the world: capitalised words and acronyms from
    the step-1 items and the plain account, minus words the seed itself uses."""
    terms = vc.record_terms(step2_packet) if step2_packet else set()
    plain = [reading.get("the_life_around_the_work") or "", reading.get("day_summary") or ""]
    for piece in reading.get("work", []):
        plain += [str(v) for v in piece.values()]
    for text in plain:
        for word in re.findall(r"\b[A-Z][A-Za-z'’\-]{3,}\b|\b[A-Z]{2,}\b", text):
            if word.lower() not in vc.COMMON:
                terms.add(word)
    if handle and not handle.lower().startswith("the "):
        terms.add(handle)
    seed_words = {w.lower() for w in re.findall(r"[A-Za-z'’\-]+", seed)}
    return {t for t in terms if t.lower() not in seed_words}


def check(reading: dict, output: dict, response: dict, num_ctx: int, terms: set,
          rolled_places: list[str] = ()) -> dict:
    currents = {c.get("name") for c in reading.get("venus_currents", [])}
    happenings = output.get("happenings", [])
    texts = {k: output.get(k) or "" for k in ("episode_weave", "venus_message", "sky_and_weather")}
    for h in happenings:
        sensed = [s.get(k, "") for s in h.get("how_it_can_be_sensed", []) if isinstance(s, dict) for k in ("what", "edge")]
        texts[f"happening: {h.get('name')}"] = " ".join([str(h.get(k, "")) for k in TEXT_FIELDS
                                                         if k != "how_it_can_be_sensed"] + sensed)
    leaks, numbers = [], []
    for where, text in texts.items():
        found = sorted({t for t in terms if re.search(rf"\b{re.escape(t)}\b", text)})
        if found:
            leaks.append({"in": where, "terms": found})
        if re.search(r"\b\d{1,2}[:.]\d{2}\b|\b\d{1,2}\s?(am|pm)\b|\b20\d\d\b|\b\d+\s+hours?\b", text, re.I):
            numbers.append(where)
    prompt_tokens = response.get("prompt_eval_count") or 0
    results = {
        "happening_count": len(happenings),
        "unknown_currents_carried": sorted({c for h in happenings for c in h.get("carries", [])} - currents),
        "currents_not_carried": sorted(currents - {c for h in happenings for c in h.get("carries", [])}),
        "possible_leaks": leaks,
        "times_or_numbers": numbers,
        "lengths": {where: len(text.split()) for where, text in texts.items()},
        "prompt_tokens": prompt_tokens,
        "output_tokens": response.get("eval_count"),
        "context_size": num_ctx,
        "finished_normally": response.get("done_reason") == "stop",
        "seconds": round((response.get("total_duration") or 0) / 1e9, 1),
    }
    problems = [k for k in ("unknown_currents_carried", "possible_leaks", "times_or_numbers") if results[k]]
    results["sensed_from_nowhere"] = [h.get("name") for h in happenings if not h.get("how_it_can_be_sensed")]
    if results["sensed_from_nowhere"]:
        problems.append("sensed_from_nowhere")
    if not 3 <= len(happenings) <= vdice.MAX_HAPPENINGS:
        problems.append("happening_count")
    if prompt_tokens >= num_ctx * 0.9:
        problems.append("prompt_near_context_limit")
    if not results["finished_normally"]:
        problems.append("did_not_finish_normally")
    results["problems"] = problems
    centers = {h.get("where") for h in happenings}
    results["rolled_places"] = {"rolled": list(rolled_places),
                                "matched": [place for place in rolled_places if place in centers],
                                "missed": [place for place in rolled_places if place not in centers]}
    return results


def print_checks(checks: dict):
    print(f"checks: {'all passed' if not checks['problems'] else ', '.join(checks['problems'])} "
          f"({checks['seconds']} s, prompt {checks['prompt_tokens']} of {checks['context_size']} tokens)")
    for key in checks["problems"]:
        if checks.get(key) not in (None, [], 0):
            print(f"  {key}: {checks[key]}")
    if checks.get("currents_not_carried"):
        print(f"  (note) currents no happening carries: {checks['currents_not_carried']}")


# ---------- run ----------

def latest_currents(day: str) -> Path:
    runs = sorted(p for p in vc.OUTPUT.glob(f"{day}_*") if "dry-run" not in p.name and (p / vc.HANDOFF_FILE).exists())
    if not runs:
        raise SystemExit(f"No step-2 run for {day}. Run tools/venus_currents.py --day {day}, or pass --quiet.")
    return max(runs, key=lambda p: p.stat().st_mtime)


def main(argv=None, *, worldbuilding: Path | None = None, story_dir: Path | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--day", help="YYYY-MM-DD: use the latest step-2 run for this day")
    source.add_argument("--currents", help="a step-2 run folder name")
    source.add_argument("--quiet", action="store_true", help="a day with nothing on Venus")
    parser.add_argument("--model", default="gemma4:26b")
    parser.add_argument("--num-ctx", type=int, default=65536)
    parser.add_argument("--temperature", type=float, default=0.8)
    parser.add_argument("--think", action="store_true")
    parser.add_argument("--seed", type=int, help="episode dice seed")
    parser.add_argument("--rolled-places", type=int, help="starting place count (0 disables the roll)")
    parser.add_argument("--dry-run", action="store_true", help="build and save the input, call no model")
    parser.add_argument("--snapshot", action="store_true", help="keep a timestamped copy instead of refreshing this day's folder in place")
    parser.add_argument("--confirm-mode-change", action="store_true")
    args = parser.parse_args(argv)

    story_dir = Path(story_dir) if story_dir is not None else config.story_paths()["story"]
    worldbuilding = Path(worldbuilding) if worldbuilding is not None else config.story_paths()["worldbuilding"]
    perspective_mode = chronicler.check_mode_change(story_dir, confirm_mode_change=args.confirm_mode_change)

    step2_packet = None
    if args.quiet:
        reading, source_name, label = QUIET_DAY, "quiet day", "quiet"
    else:
        run = vc.OUTPUT / args.currents if args.currents else latest_currents(args.day)
        reading = json.loads((run / vc.HANDOFF_FILE).read_text(encoding="utf-8"))
        packet_file = vc.DIAGNOSTICS / run.name / "input.json"
        step2_packet = json.loads(packet_file.read_text(encoding="utf-8")) if packet_file.exists() else None
        source_name, label = str(run.relative_to(REPO)), run.name.split("_")[0]

    seed = seed_text(worldbuilding / "seed.md")
    places = map_places(worldbuilding)
    dice, sky = roll_episode_sky(story_dir, seed=args.seed, late_night=bool((step2_packet or {}).get("late_night")))
    rolled_places = roll_starting_places(dice, places, story_dir, count=args.rolled_places)
    assembled = assemble_diviner_system(worldbuilding=worldbuilding, story_dir=story_dir, perspective_mode=perspective_mode,
                                        sky=sky, rolled_places=rolled_places)
    messages = [{"role": "system", "content": assembled.verbatim.strip()},
                {"role": "user", "content": "The day on Venus:\n\n" + json.dumps(reading, ensure_ascii=False, indent=1)}]
    tag = "dry-run" if args.dry_run else re.sub(r"[^A-Za-z0-9.\-]+", "-", args.model)
    base_name = f"{label}_{tag}"
    name = f"{base_name}_{time.strftime('%H%M%S')}" if args.snapshot else base_name
    run_dir, data = OUTPUT / name, DIAGNOSTICS / name
    if not args.snapshot:
        import shutil
        for d in (run_dir, data):
            if d.exists():
                shutil.rmtree(d)
    run_dir.mkdir(parents=True, exist_ok=True)
    data.mkdir(parents=True, exist_ok=True)
    (run_dir / INPUT_FILE).write_text(vc.model_input_text(messages), encoding="utf-8")
    (run_dir / ANNOTATED_FILE).write_text(assembled.render_annotated(base_dir=run_dir), encoding="utf-8")
    dice.save(run_dir / "dice-rolls.json", sky=sky)
    dice.save(data / "dice-rolls.json", sky=sky)
    (data / "manifest.json").write_text(json.dumps(assembled.manifest, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (data / "run.json").write_text(json.dumps({"currents": source_name, "model": args.model, "num_ctx": args.num_ctx,
                                               "temperature": args.temperature, "think": args.think, "messages": messages,
                                               "dice_seed": dice.seed, "dice_rolls": dice.log, "rolled_places": rolled_places,
                                               **prompt_size(messages)},
                                              ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"reading: {source_name}; {len(reading.get('venus_currents', []))} currents -> {run_dir}")
    if args.dry_run:
        check_divination(assembled, {}, worldbuilding=worldbuilding, story_dir=story_dir, out_dir=run_dir, mode=perspective_mode, dry_run=True)
        return 0

    places_data = vctx.load_places(worldbuilding)
    response = vc.call_ollama(args.model, messages, args.num_ctx, args.temperature, args.think,
                              schema=build_schema(places, reaches=places_data.get("_reaches", {}), venus_visible=sky["venus_visible"]))
    (data / "raw-response.json").write_text(json.dumps(response, ensure_ascii=False, indent=1), encoding="utf-8")
    content = response.get("message", {}).get("content", "")
    try:
        output = json.loads(content)
    except ValueError:
        print(f"The model did not return valid JSON; see {data / 'raw-response.json'}")
        return 1
    terms = reading_terms(reading, step2_packet, seed, va.load_settings()["handle"])
    sensing_checks = resolve_sensing(output, places_data)
    output, normalizations = add_episode_sky(output, sky)
    checks = check(reading, output, response, args.num_ctx, terms, rolled_places=rolled_places)
    checks.update(prompt_size(messages), sensing_checks, episode_sky_normalizations=normalizations)
    (data / "checks.json").write_text(json.dumps(checks, ensure_ascii=False, indent=1), encoding="utf-8")
    (run_dir / HANDOFF_FILE).write_text(json.dumps({**output, "dice_seed": dice.seed}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    check_divination(assembled, output, worldbuilding=worldbuilding, story_dir=story_dir, out_dir=run_dir, mode=perspective_mode)
    print_checks(checks)
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Step 3 of the episode pipeline: the diviner.

Reads the current cards from step 2 (`day-on-venus.json`; only `venus_currents`, each card cut
to CARD_FIELDS and shuffled with the episode dice) and the world seed, rolls a place, temper,
motion and theme for each fresh beginning (and a theme for a returning thread), and sets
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
import tomllib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config  # noqa: E402
import venus_activity as va  # noqa: E402
import venus_carry as carry  # noqa: E402
import venus_context as vctx  # noqa: E402
import venus_currents as vc  # noqa: E402
import venus_chronicler as chronicler  # noqa: E402
import venus_continuity_checks as continuity_checks  # noqa: E402
import venus_dice as vdice  # noqa: E402
import venus_world_passes as vworld  # noqa: E402
from venus_memory import OllamaEmbedder, cosine_similarity  # noqa: E402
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
# A day with nothing on Venus: no cards. Its lead-in is [diviner_currents] quiet_day.
QUIET_DAY = {"venus_currents": []}
# The only fields of a step-2 Scenario Card the Diviner sees (Pilot 7 A2). Item IDs, scale and
# every other key stay in code and saved metadata.
# Gemini brief 21: the Diviner sees only the movement; `told_as` (the far setting) and `left_behind`
# (which it copied into `what_it_leaves_open`) stay in step 2's own files.
CARD_FIELDS = ("name", "what_happens", "small_details")
TEMPERS_FILE, MOTIONS_FILE = REPO / "prompts" / "diviner-tempers.toml", REPO / "prompts" / "diviner-motions.toml"
FRESH_LABELS = ("fresh_label_1", "fresh_label_2")  # [diviner_rolls] keys, one per fresh beginning

WOVEN = ("woven_into_the_currents", "woven_into_the_soul", "woven_into_the_cosmology", "woven_into_places_and_residents")
# The rolled temper, the place and the rolled motion come before naming or drafting the happening,
# as in diviner-job.md.
HAPPENING_FIELDS = (
    ("kind", "where", "how_it_moves", "name", "carries")
    + WOVEN
    + ("what_begins", "how_it_can_be_sensed", "what_it_leaves_open")
)


def build_schema(places: list, *, reaches=(), venus_visible: bool | None = None,
                 allowed_places: list | None = None, expected_count: int | None = 2) -> dict:
    """The reply's shape. Each happening says what can be sensed of it from which of the seed's
    places, so code can tell each resident only what reaches it where it is."""
    place = {"type": "string", "enum": places if allowed_places is None else allowed_places}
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
    bounds = {"minItems": expected_count, "maxItems": expected_count} if expected_count is not None else {}
    return {
        "type": "object",
        "properties": {
            "first_noticed": {"type": "string"},
            "episode_weave": {"type": "string"},
            "venus_message": venus_message,
            "sky_and_weather": {"type": "string"},
            "happenings": {"type": "array", **bounds,
                           "items": {"type": "object", "properties": {
                f: field(f) for f in HAPPENING_FIELDS}, "required": list(HAPPENING_FIELDS)}},
        },
        "required": ["first_noticed", "episode_weave", "venus_message", "sky_and_weather", "happenings"],
    }


TEXT_FIELDS = tuple(f for f in HAPPENING_FIELDS if f != "carries")


def recent_starting_places(story_dir: Path, window: int) -> list[str]:
    """Read the places that centered happenings in the last `window` world episodes."""
    if window <= 0:
        return []
    return carry.recent_starting_places(carry.world_episodes(chronicler.load_ledger(story_dir)), window)


def map_places(worldbuilding: Path) -> list[str]:
    """Use the same place names as the Diviner's map block."""
    return [name for name in vctx.load_places(worldbuilding) if not name.startswith("_")]


def roll_episode_sky(story_dir: Path, *, seed: int | None = None, late_night: bool = False,
                     previous_sky: dict | None = None):
    episodes = carry.world_episodes(chronicler.load_ledger(story_dir)) if previous_sky is None else []
    return carry.roll_sky(episodes, seed=seed, late_night=late_night, previous_sky=previous_sky)


def thread_embedder() -> OllamaEmbedder:
    settings = config.embedding_settings()
    return OllamaEmbedder(model=settings["model"], url=settings["url"], num_gpu=0)


# ---------- the Diviner's input (A2) and rolled cues (A3) ----------

def diviner_reading(reading: dict | None) -> dict:
    """Only the step-2 cards, each cut to CARD_FIELDS. Every other key of the handoff (an older
    handoff's day_summary, work, the_life_around_the_work, a note) and every other card field
    (from_work, intensity, scale, item_ids, ...) is dropped here, so no call site can pass it on."""
    cards = (reading or {}).get("venus_currents") or []
    return {"venus_currents": [{k: card[k] for k in CARD_FIELDS if k in card} for card in cards if isinstance(card, dict)]}


def shuffle_currents(cards: list[dict], dice: vdice.Dice) -> list[dict]:
    """Shuffle the cards with the episode's dice, so the loudest card is not always first. Logged."""
    received = [card.get("name") for card in cards]
    shuffled = list(cards)
    dice.rng.shuffle(shuffled)
    dice._record(vdice.Roll(kind="currents_order", who="diviner", stat=None, natural=None,
                            outcome=" | ".join(str(card.get("name")) for card in shuffled),
                            inputs={"received_order": received}))
    return shuffled


def user_message(model_reading: dict) -> str:
    """The Diviner's user turn: the [diviner_currents] lead-in, then the cards as JSON."""
    labels = vctx.load_block_text()["diviner_currents"]
    intro = labels["user_intro"] if model_reading.get("venus_currents") else labels["quiet_day"]
    return intro + "\n\n" + json.dumps(model_reading, ensure_ascii=False, indent=1)


def night_messages(assembled, model_reading: dict) -> list[dict]:
    return [{"role": "system", "content": assembled.verbatim.strip()},
            {"role": "user", "content": user_message(model_reading)}]


def load_cue_list(path: Path, key: str) -> list[dict]:
    """A rolled list from its prompt file: [[<key>]] tables with `text` and `group`."""
    entries = tomllib.loads(Path(path).read_text(encoding="utf-8"))[key]
    for entry in entries:
        if not isinstance(entry.get("text"), str) or not entry["text"].strip() or not isinstance(entry.get("group"), str):
            raise ValueError(f"{path}: every [[{key}]] needs a nonempty text and a group")
    return entries


def seed_themes(seed: str, rules: dict | None = None) -> list[str]:
    """The seed's Narrative Themes bullets ("**Name:** what it is"), as the Pilot 6 trials rolled them."""
    rules = rules if rules is not None else vdice.load_rules()
    heading = vdice.rule(rules, "diviner_cues.seed_theme_section")
    skip = set(rules.get("diviner_cues", {}).get("seed_theme_skip", []))
    if heading not in seed:
        raise ValueError(f"The seed has no {heading!r} section to roll themes from")
    section = re.split(r"\n#{1,3} |\n---", seed.split(heading, 1)[1], maxsplit=1)[0]
    themes = [(m.group(1), m.group(0)[2:].strip()) for m in re.finditer(r"^\* \*\*([^*]+?):\*\*.*$", section, re.M)]
    return [text for name, text in themes if name.strip() not in skip]


def emerging_themes(ledger: dict) -> list[str]:
    """Active emerging themes that World Pass 2 has promoted into the world state."""
    items = vworld.active_items((ledger.get("world_state") or {}).get("emerging_themes"))
    return [text for text in (vworld.item_text(item).strip() for item in items) if text]


def recent_cues(episodes: list[dict], window: int) -> dict[str, list[str]]:
    """Tempers and motions rolled in the last `window` world episodes (kept in each record's divination)."""
    recent = {"tempers": [], "motions": []}
    for record in episodes[-window:] if window > 0 else []:
        cues = ((record.get("details") or {}).get("divination") or {}).get("rolled_cues") or {}
        for item in cues.get("fresh") or []:
            for kind, key in (("tempers", "temper"), ("motions", "motion")):
                if isinstance(item.get(key), str) and item[key] not in recent[kind]:
                    recent[kind].append(item[key])
    return recent


def _roll_cue(dice: vdice.Dice, kind: str, who: str, pool: list[dict], recent: list[str],
              avoid_groups: set[str]) -> dict:
    """One temper or motion: a group the other fresh beginning does not have, off cooldown.
    The cooldown is lifted, and then the group rule, only if it would leave nothing to roll."""
    other_groups = [entry for entry in pool if entry["group"] not in avoid_groups] or pool
    eligible = [entry for entry in other_groups if entry["text"] not in recent] or other_groups
    text = dice._pick(kind, who, {entry["text"]: 1 for entry in eligible},
                      inputs={"cooling_down": [t for t in recent if any(e["text"] == t for e in pool)],
                              "avoided_groups": sorted(avoid_groups)})
    return next(entry for entry in eligible if entry["text"] == text)


def roll_cues(night: carry.NightSetup, ledger: dict, seed: str, *, tempers_file: Path | None = None,
              motions_file: Path | None = None) -> dict:
    """Each fresh beginning's rolled place, temper, motion and theme, and the returning thread's theme.
    Every roll goes into the night's dice log; the lists live in prompt files."""
    dice = night.dice
    tempers = load_cue_list(tempers_file or TEMPERS_FILE, "tempers")
    motions = load_cue_list(motions_file or MOTIONS_FILE, "motions")
    window = vdice.rule(dice.rules, "diviner_cues.cooldown_episodes")
    recent = recent_cues(carry.world_episodes(ledger), window)
    themes = list(dict.fromkeys(seed_themes(seed, dice.rules) + emerging_themes(ledger)))
    if not themes:
        raise ValueError("No themes to roll: the seed's theme section is empty and no emerging theme is active")
    fresh, used_themes = [], []
    for index, label_key in enumerate(FRESH_LABELS):
        who = f"fresh_{index + 1}"
        temper = _roll_cue(dice, "temper", who, tempers, recent["tempers"], {i["temper_group"] for i in fresh})
        motion = _roll_cue(dice, "motion", who, motions, recent["motions"], {i["motion_group"] for i in fresh})
        theme = dice._pick("theme", who, dict.fromkeys([t for t in themes if t not in used_themes] or themes, 1))
        used_themes.append(theme)
        fresh.append({"label_key": label_key,
                      "place": night.rolled_places[index] if index < len(night.rolled_places) else None,
                      "temper": temper["text"], "temper_group": temper["group"],
                      "motion": motion["text"], "motion_group": motion["group"], "theme": theme})
    returning = None
    if night.returning_thread:
        returning = {"place": night.returning_thread["place"],
                     "theme": dice._pick("theme", "returning_thread", dict.fromkeys(themes, 1))}
    return {"fresh": fresh, "returning": returning}


def assign_currents(cues: dict, cards: list[dict], dice: vdice.Dice) -> None:
    """Toggle `assign_currents_to_happenings`: hand each fresh beginning one or two of the shuffled
    cards in turn (first card to the first beginning, second to the second, and so on), so the
    quieter cards also drive a happening. With a single card, both carry it."""
    names = [card["name"] for card in cards if isinstance(card.get("name"), str) and card["name"].strip()]
    fresh = cues["fresh"]
    for index, item in enumerate(fresh):
        item["currents"] = names[index::len(fresh)][:2] or names[:1]
    dice._record(vdice.Roll(kind="currents_assignment", who="diviner", stat=None, natural=None,
                            outcome=" / ".join(", ".join(item["currents"]) for item in fresh),
                            inputs={"shuffled_order": names}))


def prepare_night(ledger: dict, places_data: dict, reading: dict | None, *, world_seed: str,
                  assign: bool | None = None, **night_args) -> tuple[carry.NightSetup, dict]:
    """The night's dice for the Diviner: sky, starting places and returning thread (venus_carry,
    which takes `night_args` such as the dice `seed`), then the rolled cues, then the shuffled
    cards. Returns the night and the model's reading. `world_seed` is the seed text (themes)."""
    night = carry.prepare_night(ledger, places_data, **night_args)
    night.cues = roll_cues(night, ledger, world_seed)
    cards = shuffle_currents(diviner_reading(reading)["venus_currents"], night.dice)
    if assign if assign is not None else config.diviner_settings()["assign_currents_to_happenings"]:
        assign_currents(night.cues, cards, night.dice)
    return night, {"venus_currents": cards}


def handoff_cues(cues: dict | None) -> dict | None:
    """The rolled cues kept with the divination (and so in the world record) for the cooldowns."""
    return None if cues is None else json.loads(json.dumps(cues))


def novelty_log(output: dict, ledger: dict, embedder, *, window: int | None = None) -> dict:
    """A5, log only: each new happening's closest match (kind + what_begins) among the happenings
    of the last few world episodes. Never a retry or a block; a failure is written down, not raised."""
    window = config.diviner_settings()["novelty_recent_episodes"] if window is None else window
    if embedder is None or window <= 0:
        return {"skipped": "no embedder (dry run or embedding off)" if embedder is None else "window is 0"}
    text = lambda h: " ".join(str(h.get(k) or "").strip() for k in ("kind", "what_begins")).strip()
    try:
        past = []
        for record in carry.world_episodes(ledger)[-window:]:
            for h in ((record.get("details") or {}).get("divination") or {}).get("happenings") or []:
                if isinstance(h, dict) and not h.get("carried_from") and text(h):
                    past.append({"episode": record.get("episode") or record.get("id"), "name": h.get("name"), "text": text(h)})
        new = [h for h in output.get("happenings") or [] if isinstance(h, dict) and text(h)]
        result = {"window_episodes": window, "compared_with": len(past), "happenings": []}
        if not new:
            return result
        vectors = embedder.embed([text(h) for h in new] + [p["text"] for p in past], use_cache=True)
        for h, vector in zip(new, vectors):
            scored = [(cosine_similarity(vector, other), p) for other, p in zip(vectors[len(new):], past)]
            best = max(scored, key=lambda pair: pair[0], default=None)
            result["happenings"].append({"name": h.get("name"), "closest": None if best is None else {
                "episode": best[1]["episode"], "name": best[1]["name"], "score": round(best[0], 4)}})
        return result
    except Exception as exc:  # the night goes on without its novelty note
        return {"error": f"{type(exc).__name__}: {exc}"}


def night_schema(places: dict, night: carry.NightSetup) -> dict:
    return build_schema([name for name in places if not name.startswith("_")],
                        reaches=places.get("_reaches", {}), venus_visible=night.sky["venus_visible"],
                        allowed_places=night.allowed_places, expected_count=night.expected_count)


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
    night: carry.NightSetup | None = None,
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
        divination=night.sky if night else sky,
        rolled_places=night.rolled_places if night else None,
        night_setup=night.audit() if night else None,
    )


def save_diviner_records(assembled, *, worldbuilding, story_dir, out_dir, mode):
    trimmed = next((b.text for b in assembled.blocks if b.block_id == "diviner_story_so_far"), "")
    full = vctx.assemble_context("diviner.continuity_record", worldbuilding=worldbuilding,
                                story_dir=story_dir, perspective_mode=mode).verbatim.strip()
    if out_dir is not None:
        out_dir = Path(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "diviner-record-trimmed.txt").write_text(trimmed + "\n", encoding="utf-8")
        (out_dir / "diviner-record-full.txt").write_text(full + "\n", encoding="utf-8")
    return full


def check_divination(assembled, divination, *, worldbuilding, story_dir, out_dir, mode, dry_run=False, caller=None,
                     diagnostics_root=None, skip_reason=None):
    record = save_diviner_records(assembled, worldbuilding=worldbuilding, story_dir=story_dir, out_dir=out_dir, mode=mode)
    ledger = chronicler.load_ledger(story_dir)
    episodes = ((ledger.get("continuity") or {}).get("world") or {}).get("episodes") or []
    draft = [{k: h[k] for k in ("name", "where", "what_begins", "what_it_leaves_open", "how_it_can_be_sensed") if k in h}
             for h in divination.get("happenings", [])]
    if caller is None and not dry_run and episodes and not skip_reason:
        import venus_narrator as narrator
        caller = narrator._default_ollama_caller("gemma4:26b", 65536, 0.2, False)
    return continuity_checks.run_check("diviner", worldbuilding=worldbuilding, story_dir=story_dir,
        episode=chronicler.next_episode_number(story_dir), mode=mode, out_dir=out_dir, caller=caller,
        record=record, draft=draft, dry_run=dry_run, diagnostics_root=diagnostics_root,
        record_modes=[{"episode": e.get("episode") or e.get("id") or i, "mode": e.get("perspective_mode")} for i, e in enumerate(episodes[-config.continuity_settings()["recent_episodes"]:], start=max(1, len(episodes) - config.continuity_settings()["recent_episodes"] + 1))],
        skip_reason=skip_reason or (None if episodes else "No world record yet (first episode)"))


def build_messages(reading: dict, seed: str | None = None, story_so_far: str | None = None, *,
                   worldbuilding: Path | None = None, story_dir: Path | None = None) -> list:
    """The messages without a night's dice (no dice block); the cards are cut but not shuffled."""
    assembled = assemble_diviner_system(story_so_far=story_so_far, seed_override=seed,
                                        worldbuilding=worldbuilding, story_dir=story_dir)
    return night_messages(assembled, diviner_reading(reading))


def prompt_size(messages: list[dict]) -> dict:
    chars = sum(len(message["content"]) for message in messages)
    return {"prompt_chars": chars, "prompt_tokens_approx": round(chars / 4)}


# ---------- checks ----------

def reading_terms(step1_packet: dict | None, seed: str, handle: str) -> set:
    """Names from the day that must not enter the world: capitalised words and acronyms from
    the whole day's step-1 items, and the handle, minus words the seed itself uses."""
    terms = vc.record_terms(step1_packet) if step1_packet and step1_packet.get("items") else set()
    if handle and not handle.lower().startswith("the "):
        terms.add(handle)
    seed_words = {w.lower() for w in re.findall(r"[A-Za-z'’\-]+", seed)}
    return {t for t in terms if t.lower() not in seed_words}


def check(reading: dict, output: dict, response: dict, num_ctx: int, terms: set,
          rolled_places: list[str] = (), *, expected_count: int = 2, live_places=(), returning_thread=None) -> dict:
    currents = {c.get("name") for c in reading.get("venus_currents", [])}
    happenings = output.get("happenings", [])
    texts = {k: output.get(k) or "" for k in ("first_noticed", "episode_weave", "venus_message", "sky_and_weather")}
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
        "expected_happening_count": expected_count,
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
    if len(happenings) != expected_count:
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
    thread_indices = carry.returning_indices(happenings, returning_thread)
    returning_place = returning_thread["place"] if returning_thread else None
    fresh = [h.get("where") for i, h in enumerate(happenings) if i not in thread_indices[:1]]
    results["placement"] = {
        "shared_new_places": list(dict.fromkeys(p for p in fresh if p and fresh.count(p) > 1)),
        "returning_thread_missing": returning_place if not thread_indices else None,
        "returning_thread_multiple": returning_place if len(thread_indices) > 1 else None,
        "live_places": [place for place in live_places if place in centers],
        "rolled_places_missed": results["rolled_places"]["missed"],
    }
    return results


def check_night(reading, output, response, num_ctx, terms, night):
    checks = check(reading, output, response, num_ctx, terms, night.rolled_places,
                   expected_count=night.expected_count, live_places=night.live_places,
                   returning_thread=night.returning_thread)
    diagnostics = []
    carry.tonights_happenings(output, night.carried, returning_thread=night.returning_thread, diagnostics=diagnostics)
    checks["merge_diagnostics"] = diagnostics
    return checks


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
    places_data = vctx.load_places(worldbuilding)
    ledger = chronicler.load_ledger(story_dir)
    embedder = None if args.dry_run else thread_embedder()
    night, model_reading = prepare_night(ledger, places_data, reading, world_seed=seed, rolled_place_count=args.rolled_places,
                                         seed=args.seed, late_night=bool((step2_packet or {}).get("late_night")),
                                         embedder=embedder)
    dice, sky = night.dice, night.sky
    assembled = assemble_diviner_system(worldbuilding=worldbuilding, story_dir=story_dir, perspective_mode=perspective_mode,
                                        night=night)
    messages = night_messages(assembled, model_reading)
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
    dice.save(run_dir / "dice-rolls.json", sky=night.audit())
    dice.save(data / "dice-rolls.json", sky=night.audit())
    (data / "manifest.json").write_text(json.dumps(assembled.manifest, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    run_record = {"currents": source_name, "model": args.model, "num_ctx": args.num_ctx,
                  "temperature": args.temperature, "think": args.think, "dice_rolls": dice.log,
                  **night.audit(), **prompt_size(messages)}
    (run_dir / "run.json").write_text(json.dumps(run_record, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (data / "run.json").write_text(json.dumps({**run_record, "messages": messages}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"reading: {source_name}; {len(model_reading['venus_currents'])} currents -> {run_dir}")
    if args.dry_run:
        check_divination(assembled, {}, worldbuilding=worldbuilding, story_dir=story_dir, out_dir=run_dir, mode=perspective_mode, dry_run=True)
        return 0

    response = vc.call_ollama(args.model, messages, args.num_ctx, args.temperature, args.think,
                              schema=night_schema(places_data, night))
    (data / "raw-response.json").write_text(json.dumps(response, ensure_ascii=False, indent=1), encoding="utf-8")
    content = response.get("message", {}).get("content", "")
    try:
        output = json.loads(content)
    except ValueError:
        print(f"The model did not return valid JSON; see {data / 'raw-response.json'}")
        return 1
    import venus_shows_through as shows_through
    output, _ = shows_through.read_and_reshape(
        output, step2_packet, messages=messages, out=data,
        reader=lambda m, s: vc.call_ollama(args.model, m, args.num_ctx, shows_through.TEMPERATURE, False, schema=s),
        diviner=lambda m: vc.call_ollama(args.model, m, args.num_ctx, args.temperature, args.think, schema=night_schema(places_data, night)))
    terms = reading_terms(step2_packet, seed, va.load_settings()["handle"])
    sensing_checks = resolve_sensing(output, places_data)
    output, normalizations = add_episode_sky(output, sky)
    checks = check_night(model_reading, output, response, args.num_ctx, terms, night)
    checks.update(prompt_size(messages), sensing_checks, episode_sky_normalizations=normalizations,
                  novelty=novelty_log(output, ledger, embedder))
    (data / "checks.json").write_text(json.dumps(checks, ensure_ascii=False, indent=1), encoding="utf-8")
    handoff = {**output, "dice_seed": dice.seed, "rolled_cues": handoff_cues(night.cues)}
    if night.returning_thread:
        handoff["returning_thread"] = night.returning_thread
    (run_dir / HANDOFF_FILE).write_text(json.dumps(handoff, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    check_divination(assembled, output, worldbuilding=worldbuilding, story_dir=story_dir, out_dir=run_dir, mode=perspective_mode)
    print_checks(checks)
    return 0


if __name__ == "__main__":
    sys.exit(main())

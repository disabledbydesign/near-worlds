"""Steps 4 and 5 of the episode pipeline: arrival, and the residents' night.

Step 4, arrival (code, dice): each happening from the diviner, and each one still waiting from
earlier nights, either arrives tonight or does not arrive yet. One that does not arrive waits.
Step 5, the residents (two model calls each, with a perception roll between):
  a. Evening: each resident chooses where it spends the night, knowing only what anyone can see
     of the sky. A resident not yet in the story may wander in by chance.
  b. Perception (code, dice): for each happening that reaches a resident's place, the resident
     rolls with its perception: it catches it fully, catches only its edge, or misses it.
  c. What reaches you: each resident is told what it caught, reads it in its own way (rightly or
     not), and chooses what it does about it.
Resolution, the narrator and journals come after this step.

    python tools/venus_residents.py --day 2026-11-29           # the latest diviner run for that day
    python tools/venus_residents.py --divination <diviner run name>
    python tools/venus_residents.py --day 2026-11-29 --dry-run # roll and build the first inputs, call no model
    python tools/venus_residents.py --day 2026-11-29 --seed 7  # repeat a set of rolls
    python tools/venus_residents.py --day 2026-11-29 --waiting <things-in-motion.json from an earlier night>

Writes to private/residents/<run>/ (git-ignored):
  arrival.json                      step 4: what arrives tonight, and the rolls
  things-in-motion.json             what still waits, for the next night
  <resident>/1-evening-input.txt    exactly what the resident's model received, first call
  <resident>/1-evening.json         its reply, verbatim
  <resident>/2-notice-input.txt     second call (the first call and reply are part of it)
  <resident>/2-notice.json          its reply, verbatim
  tonight.json                      where everyone is, and every perception roll
Checks and raw data go to private/diagnostics/residents/<run>/.
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
import time
import tomllib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config  # noqa: E402
import venus_activity as va  # noqa: E402
import venus_currents as vc  # noqa: E402
import venus_diviner as vd  # noqa: E402
import venus_reach as vreach

REPO = va.REPO
PROMPTS = REPO / "prompts"
OUTPUT = REPO / "private" / "residents"
DIAGNOSTICS = REPO / "private" / "diagnostics" / "residents"

# Until the chronicler keeps the story's state: who is in the story (the agreed start), and their story so far.
STARTING_CAST = ["The Cat", "The Octopus", "The Inkblob"]
FIRST_NIGHT = "Nothing yet: tonight is your first night in the story."
# Kinds of rare happening with their own conditions: they never wander in by chance.
NOT_BY_CHANCE = {"The Late-Night Moth", "The Venusian Alien"}

# ---------- dice (all d20; first numbers, to tune) ----------
SIDES = 20
ARRIVES_AT = 8                  # roll + modifiers: 8 or more arrives tonight (65% with no modifier)
INTENSITY_MODIFIER = {"faint": -2, "steady": 0, "strong": 2}   # strongest current the happening carries
WAITED_MODIFIER = 2             # per night a happening has already waited
SINKS_AFTER = 4                 # nights waited without arriving: it sinks into the world's mysteries
CATCHES_AT, EDGE_AT = 12, 6     # perception roll: 12+ catches it fully, 6 to 11 only its edge, below 6 misses it
TIRED_MODIFIER = -2             # after a late night, on every resident's perception
VISITS_AT, MAX_VISITORS = 19, 1  # natural roll for a resident not yet in the story to wander in; at most one a night
# A natural 20 always succeeds and a natural 1 always fails.


# ---------- the world's material ----------

def cast(seed: str) -> dict:
    """The seed's section 6 cast: each resident's entry, verbatim, and the places it keeps to."""
    start = seed.index("## 6.")
    end = seed.index("## 7.") if "## 7." in seed else len(seed)
    residents, current = {}, None
    for line in seed[start:end].splitlines():
        found = re.match(r"^\* \*\*(The [^*]+)\*\*\s*\*\((.+?)\)\*", line)
        if found:
            current = found.group(1).strip()
            residents[current] = {"entry": [line], "zones": [z.strip() for z in found.group(2).split(",")]}
        elif line.startswith("* ") or line.startswith("#") or line.strip() == "---":
            current = None
        elif current:
            residents[current]["entry"].append(line)
    return {name: {"entry": "\n".join(r["entry"]).rstrip(), "zones": r["zones"]} for name, r in residents.items()}


def home_places(zones: list, places: list) -> list:
    """Which of the map's places a resident keeps to, matching the first word of each of its zones."""
    found = []
    for zone in zones:
        words = [w for w in re.findall(r"[a-z]+", zone.lower()) if w not in ("the", "and", "damp")]
        if words and words[0] == "all":
            return list(places)
        for place in places:
            if words and words[0].rstrip("s") in place.lower() and place not in found:
                found.append(place)
    return found


def appearance(name: str, guide: str) -> str:
    """The resident's section of the visual kit's character guide, verbatim, if it has one."""
    if "## 4." not in guide:
        return ""
    section = guide[guide.index("## 4."):guide.index("## 5.") if "## 5." in guide else len(guide)]
    key = name.split()[-1]
    for part in re.split(r"(?m)^(?=### )", section):
        if part.startswith("### ") and key in part.splitlines()[0]:
            return part.strip().rstrip("-").strip()
    return ""


def load_guide() -> str:
    path = config.story_paths()["root"] / "visual-kit" / "guides" / "characters-and-animation.md"
    return path.read_text(encoding="utf-8") if path.exists() else ""


def load_stats(folder: Path | None = None) -> dict:
    """Each character's stats, from its file in the world's worldbuilding/characters/ folder."""
    folder = folder or config.story_paths()["worldbuilding"] / "characters"
    return {f.stem: tomllib.loads(f.read_text(encoding="utf-8")).get("stats", {})
            for f in sorted(folder.glob("*.toml")) if not f.name.startswith("_")}


def stats_text(stats: dict) -> str:
    """Stats as in a character file: a value per stat, with what the resident is good and poor at."""
    if not stats:
        return "all 0"
    parts = []
    for name, s in stats.items():
        s = s if isinstance(s, dict) else {"value": s}
        extra = [f"{label} {', '.join(s[key])}" for key, label in
                 (("very_good_at", "very good at"), ("good_at", "good at"), ("poor_at", "poor at"),
                  ("very_poor_at", "very poor at")) if s.get(key)]
        parts.append(f"{name} {s.get('value', 0):+d}" + (f" ({'; '.join(extra)})" if extra else ""))
    return "; ".join(parts)


# ---------- dice ----------

def roll(rng: random.Random) -> int:
    return rng.randint(1, SIDES)


def succeeds(natural: int, total: int, target: int) -> bool:
    return natural == SIDES or (natural != 1 and total >= target)


def arrival(happening: dict, intensity: dict, rng: random.Random, nights_waited: int = 0) -> dict:
    levels = [INTENSITY_MODIFIER[intensity[c]] for c in happening.get("carries", []) if intensity.get(c) in INTENSITY_MODIFIER]
    modifier = max(levels, default=0) + WAITED_MODIFIER * nights_waited
    natural = roll(rng)
    total = natural + modifier
    return {"happening": happening.get("name"), "nights_waited": nights_waited, "roll": natural, "modifier": modifier,
            "total": total, "needs": ARRIVES_AT, "arrives": succeeds(natural, total, ARRIVES_AT)}


def still_waiting(candidates: list, arrivals: list) -> tuple[list, list]:
    """What waits for the next night, and what has waited too long and sinks into the mysteries."""
    waiting, sunk = [], []
    for (happening, nights), a in zip(candidates, arrivals):
        if a["arrives"]:
            continue
        if nights + 1 >= SINKS_AFTER:
            sunk.append(happening)
        else:
            waiting.append({"nights_waited": nights + 1, "happening": happening})
    return waiting, sunk


def perceive(perception: int, tired: bool, rng: random.Random) -> dict:
    modifier = perception + (TIRED_MODIFIER if tired else 0)
    natural = roll(rng)
    total = natural + modifier
    caught = ("full" if succeeds(natural, total, CATCHES_AT) else
              "edge" if succeeds(natural, total, EDGE_AT) else "missed")
    return {"roll": natural, "modifier": modifier, "total": total, "caught": caught}


def chance_visitors(residents: dict, present: list, places: list, reaching: dict, rng: random.Random) -> list:
    """Residents not yet in the story may wander into a place that something reaches tonight."""
    rolls = []
    for name, r in residents.items():
        if name in present or name in NOT_BY_CHANCE:
            continue
        options = [p for p in home_places(r["zones"], places) if reaching.get(p)]
        if not options:
            continue
        natural = roll(rng)
        place = rng.choice(options)
        visits = natural >= VISITS_AT and sum(v["visits"] for v in rolls) < MAX_VISITORS
        rolls.append({"resident": name, "roll": natural, "needs": VISITS_AT, "place": place, "visits": visits})
    return rolls


def reaching_places(arrived: list, places: dict, *, vantage=None) -> dict:
    """For each place, the arrived happenings that reach it, with what reaches it fully and at the edge."""
    reaching = {}
    for h in arrived:
        for s in vreach.expand_sensing(h.get("how_it_can_be_sensed") or [], places, vantage=vantage, home=h.get("where")):
            reaching.setdefault(s.get("from"), []).append({"happening": h.get("name"), "what": s.get("what", ""),
                                                           "edge": s.get("edge", "")})
    return reaching


# ---------- the model calls ----------

def display_name(name: str) -> str:
    return name[0].lower() + name[1:] if name.startswith("The ") else name


def system_prompt(name: str, seed: str, entry: str, look: str, stats: dict, your_story: str,
                  story_so_far: str = vd.STORY_START) -> str:
    look_text = ("How you look and move, from the world's art direction (the pixel sizes and colour codes are for "
                 "the artists; the behaviour is yours):\n\n" + look) if look else ""
    return ((PROMPTS / "resident.md").read_text(encoding="utf-8")
            .replace("{seed}", seed).replace("{cast_entry}", entry).replace("{appearance}", look_text)
            .replace("{stats}", stats_text(stats)).replace("{your_story}", your_story)
            .replace("{story_so_far}", story_so_far).replace("{name}", display_name(name)))


def evening_message(divination: dict, tired: bool, homes: list, wandered_to: str | None) -> str:
    lines = ["Tonight, as anyone can see it:", "",
             f"The evening star: {divination.get('venus_message', '')}", "",
             f"The sky and the weather: {divination.get('sky_and_weather', '')}", ""]
    if tired:
        lines += ["You are tired tonight.", ""]
    if wandered_to:
        lines += [f"Tonight you have wandered in to {wandered_to}, which is where you are.", ""]
    else:
        lines += ["The places you keep to: " + "; ".join(homes) + ".", ""]
    return "\n".join(lines) + "\n" + (PROMPTS / "resident-evening.md").read_text(encoding="utf-8")


def evening_schema(homes: list) -> dict:
    return {"type": "object", "properties": {"where_i_go": {"type": "string", "enum": homes},
                                             "my_evening": {"type": "string"}},
            "required": ["where_i_go", "my_evening"]}


def notice_message(place: str, others_here: list, notices: list) -> str:
    lines = [f"You are in: {place}.",
             ("Also here: " + ", ".join(display_name(o) for o in others_here) + ".") if others_here
             else "Nobody else is here.", ""]
    if notices:
        lines.append("What your senses catch tonight (numbered, so you can answer each one):")
        lines += [f"{n['number']}. {n['text']}" for n in notices]
    else:
        lines.append("Nothing out of the ordinary reaches you tonight, so `notices` is empty.")
    return "\n".join(lines) + "\n\n" + (PROMPTS / "resident-notice.md").read_text(encoding="utf-8")


def notice_schema(count: int) -> dict:
    item = {"type": "object", "properties": {
        "notice": {"type": "integer", "enum": list(range(1, count + 1))},
        "how_i_read_it": {"type": "string"}, "what_i_do": {"type": "string"}, "why": {"type": "string"},
    }, "required": ["notice", "how_i_read_it", "what_i_do", "why"]}
    notices = {"type": "array", "items": item} if count else {"type": "array", "maxItems": 0}
    return {"type": "object", "properties": {"notices": notices, "meanwhile": {"type": "string"}},
            "required": ["notices", "meanwhile"]}


def checks(response: dict, num_ctx: int, reply: dict | None = None, notices: list | None = None) -> dict:
    prompt_tokens = response.get("prompt_eval_count") or 0
    results = {"prompt_tokens": prompt_tokens, "output_tokens": response.get("eval_count"), "context_size": num_ctx,
               "finished_normally": response.get("done_reason") == "stop",
               "seconds": round((response.get("total_duration") or 0) / 1e9, 1)}
    problems = []
    if notices is not None and reply is not None:
        answered = [a.get("notice") for a in reply.get("notices", [])]
        expected = [n["number"] for n in notices]
        results["notices_unanswered"] = [n for n in expected if n not in answered]
        results["notices_unknown_or_repeated"] = sorted({n for n in answered if n not in expected or answered.count(n) > 1})
        problems += [k for k in ("notices_unanswered", "notices_unknown_or_repeated") if results[k]]
    if prompt_tokens >= num_ctx * 0.9:
        problems.append("prompt_near_context_limit")
    if not results["finished_normally"]:
        problems.append("did_not_finish_normally")
    results["problems"] = problems
    return results


# ---------- run ----------

def latest_divination(day: str) -> Path:
    runs = [p for p in vd.OUTPUT.glob(f"{day}_*") if "dry-run" not in p.name and (p / vd.HANDOFF_FILE).exists()]
    if not runs:
        raise SystemExit(f"No diviner run for {day}. Run tools/venus_diviner.py --day {day} first.")
    return max(runs, key=lambda p: p.stat().st_mtime)


def day_context(divination_run: Path) -> tuple[dict, bool]:
    """The currents' intensities and the late-night flag, from the step-2 run the diviner read."""
    run_file = vd.DIAGNOSTICS / divination_run.name / "run.json"
    source = json.loads(run_file.read_text(encoding="utf-8")).get("currents", "") if run_file.exists() else ""
    if not source or source == "quiet day":
        return {}, False
    currents_run = REPO / source
    reading = json.loads((currents_run / vc.HANDOFF_FILE).read_text(encoding="utf-8"))
    # Pilot 7's current cards carry no intensity: they count as steady (no arrival modifier).
    intensity = {c.get("name"): c.get("intensity") or "steady" for c in reading.get("venus_currents", [])}
    packet_file = vc.DIAGNOSTICS / currents_run.name / "input.json"
    late = json.loads(packet_file.read_text(encoding="utf-8")).get("late_night", False) if packet_file.exists() else False
    return intensity, bool(late)


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower().removeprefix("the ")).strip("-")


def write_json(path: Path, data) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def call(args, messages: list, schema: dict, raw: Path, label: str) -> tuple[dict | None, dict]:
    response = vc.call_ollama(args.model, messages, args.num_ctx, args.temperature, args.think, schema=schema)
    write_json(raw / f"{label}-raw-response.json", response)
    try:
        return json.loads(response.get("message", {}).get("content", "")), response
    except ValueError:
        return None, response


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--day", help="YYYY-MM-DD: use the latest diviner run for this day")
    source.add_argument("--divination", help="a diviner run folder name")
    parser.add_argument("--waiting", help="things-in-motion.json from an earlier night")
    parser.add_argument("--seed", type=int, help="seed for the dice, to repeat a set of rolls")
    parser.add_argument("--model", default="gemma4:26b")
    parser.add_argument("--num-ctx", type=int, default=32768)
    parser.add_argument("--temperature", type=float, default=0.8)
    parser.add_argument("--think", action="store_true")
    parser.add_argument("--dry-run", action="store_true", help="roll and build the first inputs, call no model")
    args = parser.parse_args(argv)

    div_run = vd.OUTPUT / args.divination if args.divination else latest_divination(args.day)
    divination = json.loads((div_run / vd.HANDOFF_FILE).read_text(encoding="utf-8"))
    happenings = divination.get("happenings", [])
    sensed = [s for h in happenings for s in h.get("how_it_can_be_sensed", [])]
    if any(not isinstance(s, dict) or "edge" not in s for s in sensed):
        raise SystemExit(f"{div_run.name} is from before the diviner wrote what reaches each place; rerun the diviner.")
    intensity, tired = day_context(div_run)
    seed = vd.seed_text()
    places, residents, guide, all_stats = vd.seed_places(seed), cast(seed), load_guide(), load_stats()
    missing = [n for n in STARTING_CAST if n not in residents]
    if missing:
        raise SystemExit(f"The seed's cast has no entry for {missing}.")
    dice_seed = args.seed if args.seed is not None else vc.keep("dice_seed", lambda: random.randrange(10 ** 6))
    rng = random.Random(dice_seed)

    tag = "dry-run" if args.dry_run else re.sub(r"[^A-Za-z0-9.\-]+", "-", args.model)
    name = f"{div_run.name.split('_')[0]}_{tag}_{time.strftime('%H%M%S')}"
    run_dir, data = OUTPUT / name, DIAGNOSTICS / name
    run_dir.mkdir(parents=True)
    data.mkdir(parents=True)
    settings = {"model": args.model, "num_ctx": args.num_ctx, "temperature": args.temperature, "think": args.think}
    write_json(data / "run.json", dict(settings, divination=div_run.name, dice_seed=dice_seed, waiting=args.waiting))
    print(f"divination: {div_run.name}; dice seed {dice_seed}; tired: {tired} -> {run_dir}")

    # ---- step 4: arrival ----
    earlier = json.loads(Path(args.waiting).read_text(encoding="utf-8")).get("waiting", []) if args.waiting else []
    candidates = [(h, 0) for h in happenings] + [(w["happening"], w["nights_waited"]) for w in earlier]
    arrivals = [arrival(h, intensity, rng, nights) for h, nights in candidates]
    arrived = [h for (h, _), a in zip(candidates, arrivals) if a["arrives"]]
    waiting, sunk = still_waiting(candidates, arrivals)
    write_json(run_dir / "arrival.json", {"divination": div_run.name, "dice_seed": dice_seed, "arrivals": arrivals})
    write_json(run_dir / "things-in-motion.json", {"waiting": waiting, "sunk_into_the_mysteries": sunk})
    for a in arrivals:
        print(f"  arrival: {a['happening']}: {a['roll']}{a['modifier']:+d} = {a['total']} (needs {a['needs']}) -> "
              f"{'arrives tonight' if a['arrives'] else 'not yet'}")

    # ---- step 5a: who is in the world tonight ----
    reaching = reaching_places(arrived, vd.vctx.load_places(config.story_paths()["worldbuilding"]),
                              vantage=vd.vctx.load_block_text()["reach_vantage"])
    visit_rolls = chance_visitors(residents, STARTING_CAST, places, reaching, rng)
    for v in visit_rolls:
        print(f"  wander-in: {v['resident']} to {v['place']}: {v['roll']} (needs {v['needs']}) -> {'visits' if v['visits'] else 'no'}")
    present = {n: None for n in STARTING_CAST}
    present.update({v["resident"]: v["place"] for v in visit_rolls if v["visits"]})

    people = {}
    for resident, wandered_to in present.items():
        homes = [wandered_to] if wandered_to else home_places(residents[resident]["zones"], places)
        system = system_prompt(resident, seed, residents[resident]["entry"], appearance(resident, guide),
                               all_stats.get(slug(resident), {}), FIRST_NIGHT)
        messages = [{"role": "system", "content": system},
                    {"role": "user", "content": evening_message(divination, tired, homes, wandered_to)}]
        folder, raw = run_dir / slug(resident), data / slug(resident)
        folder.mkdir()
        raw.mkdir()
        (folder / "1-evening-input.txt").write_text(vc.model_input_text(messages), encoding="utf-8")
        people[resident] = {"messages": messages, "folder": folder, "raw": raw, "homes": homes,
                            "by_chance": bool(wandered_to), "place": wandered_to}
        if args.dry_run:
            continue
        reply, response = call(args, messages, evening_schema(homes), raw, "1-evening")
        write_json(raw / "1-evening-checks.json", checks(response, args.num_ctx))
        if reply is None:
            print(f"  {resident}: no valid reply to the evening call; see {raw}")
            continue
        write_json(folder / "1-evening.json", reply)
        people[resident].update(place=reply["where_i_go"], evening=reply)
        print(f"  {resident} goes to {reply['where_i_go']} ({checks(response, args.num_ctx)['seconds']} s)")
    if args.dry_run:
        print("  dry run: evening inputs written; places are chosen by the model, so the rest needs a real run.")
        return 0

    # ---- step 5b: perception ----
    record = []
    for resident, p in people.items():
        if not p.get("evening"):
            continue
        rolls, notices = [], []
        for item in reaching.get(p["place"], []):
            r = perceive(all_stats.get(slug(resident), {}).get("perception", {}).get("value", 0), tired, rng)
            rolls.append(dict(r, happening=item["happening"]))
            if r["caught"] != "missed":
                notices.append({"number": len(notices) + 1, "happening": item["happening"], "caught": r["caught"],
                                "text": item["what"] if r["caught"] == "full" else item["edge"]})
        p["notices"] = notices
        record.append({"resident": resident, "place": p["place"], "by_chance": p["by_chance"], "tired": tired,
                       "perception": rolls, "notices": [{k: n[k] for k in ("number", "happening", "caught")} for n in notices]})
        for r in rolls:
            print(f"  perception: {resident}, {r['happening']}: {r['roll']}{r['modifier']:+d} = {r['total']} -> {r['caught']}")

    # ---- step 5c: what reaches each resident ----
    for resident, p in people.items():
        if not p.get("evening"):
            continue
        others = [o for o, q in people.items() if q.get("place") == p["place"] and o != resident and q.get("evening")]
        messages = p["messages"] + [
            {"role": "assistant", "content": json.dumps(p["evening"], ensure_ascii=False, indent=1)},
            {"role": "user", "content": notice_message(p["place"], others, p["notices"])}]
        (p["folder"] / "2-notice-input.txt").write_text(vc.model_input_text(messages), encoding="utf-8")
        reply, response = call(args, messages, notice_schema(len(p["notices"])), p["raw"], "2-notice")
        result = checks(response, args.num_ctx, reply, p["notices"])
        write_json(p["raw"] / "2-notice-checks.json", result)
        if reply is None:
            print(f"  {resident}: no valid reply to the notice call; see {p['raw']}")
            continue
        write_json(p["folder"] / "2-notice.json", reply)
        status = "all passed" if not result["problems"] else ", ".join(result["problems"])
        print(f"  {resident}: {len(p['notices'])} notices; checks: {status} ({result['seconds']} s)")

    write_json(run_dir / "tonight.json", {"divination": div_run.name, "dice_seed": dice_seed, "tired": tired,
                                          "arrived": [h.get("name") for h in arrived], "wander_in_rolls": visit_rolls,
                                          "residents": record})
    return 0


if __name__ == "__main__":
    with vc.resumable():
        sys.exit(main())

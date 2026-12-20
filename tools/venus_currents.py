"""Step 2 of the episode pipeline: read one day of activity into Venus's currents.

    python tools/venus_currents.py --day 2026-11-29                  # latest step-1 record
    python tools/venus_currents.py --day 2026-11-29 --model qwen3.6:35b-a3b
    python tools/venus_currents.py --day 2026-11-29 --dry-run        # build the input only
    python tools/venus_currents.py --rerender <run folder name>      # redo the handoff and checks

Takes one day (05:00 to 05:00) from a step-1 record, builds a structured input packet,
and asks a local model through Ollama for two layers, both as JSON:
  - work: a plain account of each piece of work, citing the items it came from
  - venus_currents: the day's patterns as forces and weathers, with no names or times

Code then checks the output against the input: every cited item exists, every input item
is accounted for, the currents name nothing from the record, and the prompt fitted the
model's context. Each run folder in private/venus-currents/ (git-ignored) holds only
what passes between steps:
  model-input.txt   exactly what the model received
  day-on-venus.json exactly what step 3 receives: the model's reply without item IDs
Checks and raw data go to private/diagnostics/venus-currents/ and are printed when it runs.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import venus_activity as va  # noqa: E402

REPO = va.REPO
PROMPT = REPO / "prompts" / "venus-currents.md"
OUTPUT = REPO / "private" / "venus-currents"          # what is passed on: for review
DIAGNOSTICS = REPO / "private" / "diagnostics" / "venus-currents"  # checks and raw data: for code
INPUT_FILE, HANDOFF_FILE = "model-input.txt", "day-on-venus.json"
DAY_STARTS = 5  # hour: work after midnight belongs to the day before

WORK_FIELDS = ["label", "item_ids", "project", "goal", "why_it_matters",
               "who_was_involved", "what_happened", "turning_points", "how_it_went", "what_it_felt_like", "evidence"]
NO_MATCH = "none that fits"

EQUIPMENT_WORDS = (
    r"monitors?", r"screens?", r"computers?", r"laptops?", r"keyboards?", r"cables?", r"servers?", r"dis[ck]s?",
    # A drive only counts with a modifier that identifies the device.
    r"(?:(?<=\bhard[ -])|(?<=\bflash[ -])|(?<=\bthumb[ -])|(?<=\bexternal[ -])|(?<=\bUSB[ -])|"
    r"(?<=\bdisk[ -])|(?<=\bstorage[ -])|(?<=\bsolid-state[ -]))drives?",
    r"hardware", r"software", r"machines?", r"machinery", r"engines?", r"gears?", r"motors?", r"circuits?",
    r"circuitry", r"batter(?:y|ies)", r"cod(?:e[sd]?|ing)", r"digital(?:ly)?", r"files?", r"pixels?", r"pixelated",
    r"motherboards?", r"processors?", r"modems?", r"routers?",
)
EQUIPMENT_RE = re.compile(r"\b(?:" + "|".join(EQUIPMENT_WORDS) + r")\b", re.I)

SCHEMA = {
    "type": "object",
    "properties": {
        "day_summary": {"type": "string"},
        "work": {"type": "array", "items": {"type": "object", "properties": {
            "label": {"type": "string"},
            "item_ids": {"type": "array", "items": {"type": "string"}},
            "project": {"type": "string"},
            "goal": {"type": "string"},
            "why_it_matters": {"type": "string"},
            "who_was_involved": {"type": "string"},
            "what_happened": {"type": "string"},
            "turning_points": {"type": "array", "items": {"type": "object", "properties": {
                "moment": {"type": "string"}, "why_it_mattered": {"type": "string"}},
                "required": ["moment", "why_it_mattered"]}},
            "how_it_went": {"type": "string"},
            "what_it_felt_like": {"type": "string"},
            "evidence": {"type": "string"},
        }, "required": WORK_FIELDS}},
        # Written after the work, so the wider life follows what the day actually touched.
        "the_life_around_the_work": {"type": "string"},
        "venus_currents": {"type": "array", "items": {"type": "object", "properties": {
            "name": {"type": "string"},
            "description": {"type": "string"},
            "strength": {"type": "string"},
            "intensity": {"type": "string", "enum": ["faint", "steady", "strong"]},
            "movement": {"type": "string"},
            "unresolved": {"type": ["string", "null"]},
            "from_work": {"type": "array", "items": {"type": "string"}},
            "item_ids": {"type": "array", "items": {"type": "string"}},
        }, "required": ["name", "description", "strength", "intensity", "movement", "unresolved", "from_work", "item_ids"]}},
        "items_not_used": {"type": "array", "items": {"type": "object", "properties": {
            "id": {"type": "string"}, "reason": {"type": "string"}}, "required": ["id", "reason"]}},
    },
    "required": ["day_summary", "work", "the_life_around_the_work", "venus_currents", "items_not_used"],
}

# Words that may appear capitalised in the record but name nothing.
COMMON = set("""
title opening request final reply draft review check prepare proofread find build make update add fix
done ready active blocked parked the this that these those with from into about after before when what
where which while your their there here they them then than also just only very more most some each
every other another could would should will have been were being does done doing please thanks okay
yes venus memory changed task tasks project projects session sessions note notes plan plans step steps
first second third next last today tomorrow monday tuesday wednesday thursday friday saturday sunday
january february march april may june july august september october november december
""".split())


# ---------- input packet ----------

SOURCE_NAMES = {"claude_code": "Claude (in Claude Code)", "codex": "Codex",
                "antigravity": "Gemini (in Antigravity)", "claude_memory": "Claude's memory notes",
                "git": "git", "controlled_drift": "Controlled Drift (planning system)"}


def day_window(day: dt.date):
    start = dt.datetime.combine(day, dt.time(DAY_STARTS)).astimezone()
    return start, start + dt.timedelta(days=1)


def short_thread(thread: str) -> str:
    parts = [p for p in re.split(r"[\\/]", thread) if p and p not in ("~", "C:")]
    return "/".join(parts[-2:]) if parts else "home folder"


def build_packet(record: dict, day: dt.date) -> dict:
    start, end = day_window(day)
    items, late = [], False
    chosen = [i for i in record["items"] if start <= va.parse_time(i["time"]) < end]
    for n, item in enumerate(chosen, 1):
        t = va.parse_time(item["time"])
        meta = item.get("meta", {})
        automated = bool(meta.get("automated"))
        if t.hour < DAY_STARTS and not automated:
            late = True
        entry = {"id": f"i{n:02d}", "time": t.strftime("%H:%M"), "source": SOURCE_NAMES.get(item["source"], item["source"]), "kind": item["kind"],
                 "where": short_thread(item["thread"]), "text": item["text"]}
        if item["kind"] == "work_session":
            entry.update(automated=automated, messages_typed=meta.get("owner_messages"),
                         replies=meta.get("assistant_messages"))
        if item["kind"] == "commit":
            entry["files_changed"] = len(meta.get("files", []))
        entry["record_ref"] = item["ref"]
        items.append(entry)
    standing = record.get("standing_context", {})
    keep = lambda row, keys: {k: row.get(k) for k in keys if row.get(k) not in (None, "", [])}
    background = {
        "goals": [keep(g, ("name", "status", "engagement", "horizon", "reaching_for", "context", "barriers", "resolution"))
                  for g in standing.get("goals", []) if g.get("name")],
        "projects": [keep(p, ("name", "engagement", "parent", "goals", "context"))
                     for p in standing.get("projects", []) if p.get("name") and p.get("engagement") != "Done"],
        "strategies": [keep(s, ("name", "status", "what_for")) for s in standing.get("strategies", [])],
        "focus_period": standing.get("focus_period", []),
    }
    # background first: the model reads what the work is part of before the day's items
    return {"day": day.isoformat(), "day_runs": f"{DAY_STARTS:02d}:00 to {DAY_STARTS:02d}:00 the next morning",
            "background": background, "late_night": late, "item_count": len(items), "items": items}


def model_view(packet: dict) -> dict:
    """What the model sees: the packet without the record references (those are for checking)."""
    view = json.loads(json.dumps(packet))
    for item in view["items"]:
        item.pop("record_ref", None)
    return view


def build_messages(packet: dict) -> list:
    handle = va.load_settings()["handle"]
    return [{"role": "system", "content": PROMPT.read_text(encoding="utf-8").replace("{handle}", handle)},
            {"role": "user", "content": "The day:\n\n" + json.dumps(model_view(packet), ensure_ascii=False, indent=1)}]


# ---------- model call ----------

# A constrained reply can fall into a repetition loop inside a JSON string and run until the whole
# context is full (pilot5 episode 3: 52,000 tokens, 31 minutes, cut-off JSON). Real replies seen so
# far stay under about 3,500 tokens, so this is generous headroom, not a style limit.
MAX_OUTPUT_TOKENS = 12288
MAX_LENGTH_RETRIES = 2


def call_ollama(model: str, messages: list, num_ctx: int, temperature: float, think: bool,
                host: str = "http://127.0.0.1:11434", schema: dict | None = None) -> dict:
    body = {"model": model, "messages": messages, "format": schema or SCHEMA, "stream": False, "think": think,
            "truncate": False, "shift": False,
            "options": {"num_ctx": num_ctx, "temperature": temperature, "num_predict": MAX_OUTPUT_TOKENS}}
    request = urllib.request.Request(f"{host}/api/chat", data=json.dumps(body).encode("utf-8"),
                                     headers={"Content-Type": "application/json"})
    for attempt in range(MAX_LENGTH_RETRIES + 1):
        with urllib.request.urlopen(request, timeout=3600) as response:
            result = json.loads(response.read().decode("utf-8"))
        if result.get("done_reason") != "length":
            return result
        print(f"  [model reply hit the {MAX_OUTPUT_TOKENS}-token cap (attempt {attempt + 1}); "
              + ("retrying]" if attempt < MAX_LENGTH_RETRIES else "giving up]"), flush=True)
    return result  # still cut off: callers see invalid JSON and handle it as before


# ---------- checks ----------

def record_terms(packet: dict) -> set:
    """Distinctive words from the day's items: names that must not appear in the currents."""
    terms = set()
    for item in packet["items"]:
        for text in (item["where"], item["text"]):
            for word in re.findall(r"\b[A-Z][A-Za-z'’\-]{3,}\b|\b[A-Z]{2,}\b", text):
                if word.lower() not in COMMON:
                    terms.add(word)
    return terms


def unmatched_but_related(packet: dict, output: dict) -> list:
    """Pieces given no project although their items come from the same place as a piece that has one."""
    where = {i["id"]: i["where"] for i in packet["items"]}
    places = lambda w: {where.get(i) for i in w.get("item_ids", [])} - {None}
    matched = [w for w in output.get("work", []) if w.get("project") != NO_MATCH]
    flagged = []
    for w in output.get("work", []):
        if w.get("project") == NO_MATCH:
            shared = sorted({m.get("project") for m in matched if places(m) & places(w)})
            if shared:
                flagged.append({"piece": w.get("label"), "same_place_as": shared})
    return flagged


def check(packet: dict, output: dict, response: dict, num_ctx: int) -> dict:
    ids = {i["id"] for i in packet["items"]}
    cited = {i for w in output.get("work", []) for i in w.get("item_ids", [])}
    not_used = {u.get("id") for u in output.get("items_not_used", [])}
    current_ids = {i for c in output.get("venus_currents", []) for i in c.get("item_ids", [])}
    labels = {w.get("label") for w in output.get("work", [])}
    terms = record_terms(packet)
    projects = {p["name"] for p in packet["background"].get("projects", [])} | {NO_MATCH}
    goals = {g["name"] for g in packet["background"].get("goals", [])} | {NO_MATCH}
    leaks, numbers, lengths, equipment = [], [], [], []
    for c in output.get("venus_currents", []):
        text = " ".join(c.get(k) or "" for k in ("name", "description", "strength", "movement", "unresolved"))
        found = sorted({t for t in terms if re.search(rf"\b{re.escape(t)}\b", text)})
        if found:
            leaks.append({"current": c.get("name"), "terms": found})
        words = sorted({word.lower() for word in EQUIPMENT_RE.findall(text)})
        if words:
            equipment.append({"current": c.get("name"), "words": words})
        if re.search(r"\b\d{1,2}[:.]\d{2}\b|\b\d{1,2}\s?(am|pm)\b|\b20\d\d\b|\b\d+\s+hours?\b", text, re.I):
            numbers.append(c.get("name"))
        description = c.get("description") or ""
        lengths.append({"current": c.get("name"), "description_words": len(description.split()),
                        "sentences": len(re.findall(r"[.!?](\s|$)", description))})
    prompt_tokens = response.get("prompt_eval_count") or 0
    results = {
        "unknown_ids_in_work": sorted(cited - ids),
        "unknown_ids_in_currents": sorted(current_ids - ids),
        "unknown_ids_in_not_used": sorted(not_used - ids),
        "items_unaccounted_for": sorted(ids - cited - not_used),
        "currents_citing_unknown_work": sorted({f for c in output.get("venus_currents", [])
                                               for f in c.get("from_work", [])} - labels),
        "unknown_projects": sorted({w.get("project") for w in output.get("work", [])} - projects),
        "unknown_goals": sorted({w.get("goal") for w in output.get("work", [])} - goals),
        "unmatched_but_related": unmatched_but_related(packet, output),
        "possible_leaks_in_currents": leaks,
        "times_or_numbers_in_currents": numbers,
        "equipment_words_in_currents": equipment,
        "current_lengths": lengths,
        "prompt_tokens": prompt_tokens,
        "output_tokens": response.get("eval_count"),
        "context_size": num_ctx,
        "finished_normally": response.get("done_reason") == "stop",
        "seconds": round((response.get("total_duration") or 0) / 1e9, 1),
    }
    problems = [k for k in ("unknown_ids_in_work", "unknown_ids_in_currents", "unknown_ids_in_not_used",
                            "items_unaccounted_for", "currents_citing_unknown_work", "unknown_projects",
                            "unknown_goals", "unmatched_but_related",
                            "possible_leaks_in_currents", "times_or_numbers_in_currents") if results[k]]
    if prompt_tokens >= num_ctx * 0.9:
        problems.append("prompt_near_context_limit")
    if not results["finished_normally"]:
        problems.append("did_not_finish_normally")
    results["problems"] = problems
    return results


# ---------- pages ----------

def model_input_text(messages) -> str:
    return "\n\n".join(f"===== {m['role']} =====\n{m['content']}" for m in messages) + "\n"


def handoff(output: dict) -> dict:
    """What step 3 receives: the model's reply with the item IDs taken out. The IDs are for
    checking against the input; they mean nothing to the next step. Nothing else changes."""
    strip = lambda rows: [{k: v for k, v in row.items() if k != "item_ids"} for row in rows]
    return {"day_summary": output.get("day_summary"), "work": strip(output.get("work", [])),
            "the_life_around_the_work": output.get("the_life_around_the_work"),
            "venus_currents": strip(output.get("venus_currents", []))}


def write_handoff(name: str) -> dict:
    """Write the handoff and the checks from the saved run (the verbatim reply stays in diagnostics)."""
    diag = DIAGNOSTICS / name
    packet = json.loads((diag / "input.json").read_text(encoding="utf-8"))
    response = json.loads((diag / "raw-response.json").read_text(encoding="utf-8"))
    meta = json.loads((diag / "run.json").read_text(encoding="utf-8"))
    content = response.get("message", {}).get("content", "")
    output = json.loads(content)
    checks = check(packet, output, response, meta["num_ctx"])
    (diag / "checks.json").write_text(json.dumps(checks, ensure_ascii=False, indent=1), encoding="utf-8")
    (OUTPUT / name / HANDOFF_FILE).write_text(json.dumps(handoff(output), ensure_ascii=False, indent=1) + "\n",
                                              encoding="utf-8")
    return checks


def print_checks(checks: dict):
    print(f"checks: {'all passed' if not checks['problems'] else ', '.join(checks['problems'])} "
          f"({checks['seconds']} s, prompt {checks['prompt_tokens']} of {checks['context_size']} tokens)")
    for key in checks["problems"]:
        if checks.get(key):
            print(f"  {key}: {checks[key]}")
    if checks.get("equipment_words_in_currents"):
        print(f"  (note) equipment words in currents: {checks['equipment_words_in_currents']}")


# ---------- run ----------

def latest_record() -> Path:
    runs = sorted((REPO / va.load_settings()["output"]).glob("*/record.json"))
    if not runs:
        raise SystemExit("No step-1 record found. Run tools/venus_activity.py first.")
    return runs[-1]


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--day", help="YYYY-MM-DD")
    parser.add_argument("--record", type=Path, help="step-1 record.json (default: the latest)")
    parser.add_argument("--model", default="gemma4:26b")
    parser.add_argument("--num-ctx", type=int, default=32768)
    parser.add_argument("--temperature", type=float, default=0.7)
    parser.add_argument("--think", action="store_true", help="let the model reason before answering")
    parser.add_argument("--dry-run", action="store_true", help="build and save the input, call no model")
    parser.add_argument("--snapshot", action="store_true", help="keep a timestamped copy instead of refreshing this day's folder in place")
    parser.add_argument("--rerender", help="rewrite the handoff and checks of an existing run (its folder name), calling no model")
    args = parser.parse_args(argv)

    if args.rerender:
        print_checks(write_handoff(Path(args.rerender).name))
        return 0
    if not args.day:
        parser.error("--day is required")

    record_path = args.record or latest_record()
    record = json.loads(record_path.read_text(encoding="utf-8"))
    packet = build_packet(record, dt.date.fromisoformat(args.day))
    messages = build_messages(packet)
    tag = "dry-run" if args.dry_run else re.sub(r"[^A-Za-z0-9.\-]+", "-", args.model)
    base_name = f"{args.day}_{tag}"
    name = f"{base_name}_{time.strftime('%H%M%S')}" if args.snapshot else base_name
    run_dir, data = OUTPUT / name, DIAGNOSTICS / name
    if not args.snapshot:
        import shutil
        for d in (run_dir, data):
            if d.exists():
                shutil.rmtree(d)
    run_dir.mkdir(parents=True, exist_ok=True)
    data.mkdir(parents=True, exist_ok=True)
    (run_dir / INPUT_FILE).write_text(model_input_text(messages), encoding="utf-8")
    (data / "input.json").write_text(json.dumps({"record": str(record_path.relative_to(REPO)), **packet},
                                                ensure_ascii=False, indent=1), encoding="utf-8")
    (data / "run.json").write_text(json.dumps({"model": args.model, "num_ctx": args.num_ctx, "temperature": args.temperature,
                                               "think": args.think, "messages": messages}, ensure_ascii=False, indent=1),
                                   encoding="utf-8")
    print(f"{packet['item_count']} items, {sum(len(i['text']) for i in packet['items']):,} characters, "
          f"late night: {packet['late_night']} -> {run_dir}")
    if args.dry_run or not packet["items"]:
        return 0

    response = call_ollama(args.model, messages, args.num_ctx, args.temperature, args.think)
    (data / "raw-response.json").write_text(json.dumps(response, ensure_ascii=False, indent=1), encoding="utf-8")
    try:
        checks = write_handoff(name)
    except ValueError:
        print(f"The model did not return valid JSON; see {data / 'raw-response.json'}")
        return 1
    print_checks(checks)
    return 0


if __name__ == "__main__":
    sys.exit(main())

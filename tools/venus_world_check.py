"""Cold check of the drafts in docs/world-building-prompts/.

Each draft goes to the local model with only the inputs code would supply and no other context, so a
reader can judge whether the wording alone is enough. Nothing live is read or changed. The scenes are
story material and live in private/replays/world-check/cases.json.

Every reply is saved as soon as it is complete and skipped on a rerun, so a halted check continues.

Usage (from machinery/):
    python tools/venus_world_check.py --dry-run          # write the inputs only
    python tools/venus_world_check.py --samples 3
    python tools/venus_world_check.py --sheet            # rebuild reading-sheet.md from saved replies
"""
import argparse
import json
import sys
import time
import tomllib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config  # noqa: E402
import venus_currents as vc  # noqa: E402

REPO = config.REPO
WORLD = REPO.parent / "world" / "worldbuilding"
DRAFTS = REPO / "docs" / "world-building-prompts"
OUT = REPO / "private" / "replays" / "world-check"
STEP_FIELDS = ["relationships_felt", "how_they_turn", "way_it_turns", "how_it_turns_toward_them"]


def fill(text: str, values: dict) -> str:
    for key, value in values.items():
        text = text.replace("{" + key + "}", value)
    return text


def system_prompt() -> str:
    seed = (WORLD / "seed.md").read_text(encoding="utf-8")
    tone = seed.split("### Vibe and Tone\n", 1)[1].split("\n#", 1)[0].strip()
    shared = REPO / "prompts" / "shared"
    return "\n\n".join([(shared / "world-opening.md").read_text(encoding="utf-8").strip(),
                        (shared / "ontology-multinatural.md").read_text(encoding="utf-8").strip(),
                        "## The world you live in\n\n" + tone])


def sheet(slug: str) -> dict:
    return tomllib.loads((WORLD / "characters" / f"{slug}.toml").read_text(encoding="utf-8"))


def body_lines(slug: str) -> str:
    ch = sheet(slug)
    lines = ch["body"].get("physical_vocabulary") or ch["body"].get("form_vocabulary")
    senses = ch["stats"]["perception"]
    return "\n".join(f"- {line}" for line in [*lines, *(f"senses well: {g}" for g in senses["good_at"]),
                                              *(f"senses poorly: {p}" for p in senses["poor_at"])])


def person(slug: str, name: str, case: dict, cues: dict, heading: str, others: list, values: dict) -> list[str]:
    m, about = cues["narrator_meeting"], case["people"][slug]
    v = {**values, "name": name}
    out = [fill(m[heading], v), "", m["body_and_signals"], body_lines(slug), "", m["feelings_tonight"], about["mood"],
           "", fill(m["own_place_entry"], v), about.get("place_notes", "No notes of their own yet.")]
    if about.get("line"):
        out += ["", fill(m["own_meeting_line"], {**v, "text": about["line"]})]
    regards = [r["regard"] for o in others if (r := sheet(slug).get("relationships", {}).get(o))]
    regards += about.get("bonds", [])
    if regards:
        out += ["", fill(m["relationships"], v), *(f"- {r}" for r in regards)]
    return [*out, "", fill(m["doing_now"], v), about["doing"], ""]


def without_steps(prompt: str, keep: list[str]) -> str:
    """Leave out whole numbered steps by field name (each step is one line of the draft)."""
    lines = []
    for line in prompt.split("\n"):
        dropped = [f for f in STEP_FIELDS if f not in keep and line[:3] in ("1. ", "2. ", "3. ", "4. ")
                   and line[3:].startswith(f"**`{f}`**")]
        if not dropped:
            lines.append(line)
    text = "\n".join(lines)
    for f in STEP_FIELDS:
        if f not in keep:
            text = text.replace(f'"{f}": "...", ', "")
    return text


def build(case: dict, cues: dict) -> tuple[str, list[str] | dict]:
    """(user message, string fields in order, or a full schema)."""
    kind, names = case["test"], case.get("names", {})
    values = {k: str(v) for k, v in case.get("values", {}).items()}
    if kind in ("world", "meeting"):
        m = cues["narrator_meeting"]
        whose, arrives = case.get("whose"), case["arrives"]
        values |= {"who_arrives": names[arrives], "whose_world": names.get(whose, "")}
        parts = [fill(m["meeting_heading"], values), case["met"], ""]
        if whose:
            parts += person(whose, names[whose], case, cues, "whose_world_heading", [arrives], values)
        parts += person(arrives, names[arrives], case, cues, "who_arrives_heading",
                        [p for p in ([whose] if whose else []) + case.get("others", [])], values)
        if case.get("sharing"):
            parts += [m["sharing_heading"], fill(m[case["via"]], values), fill(m[case["sharing"]], values)]
            if case.get("borrowed"):
                parts.append(fill(m["sharing_borrowed_shape"], values))
            parts.append("")
        prompt = (DRAFTS / ("narrator-meeting.md" if whose else "turning-toward-steps.md")).read_text(encoding="utf-8")
        keep = case.get("steps", STEP_FIELDS)
        if not case.get("card") and "way_it_turns" in keep:
            keep = [f for f in keep if f != "way_it_turns"]
        prompt = without_steps(prompt, keep)
        card = fill(cues["turning_deck"][case["card"]], values) if case.get("card") else ""
        prompt = fill(prompt, {**values, "drawn_turn_line": card})
        return "\n".join([*parts, "## What to write", "", prompt]), (["how_it_lives_there"] if whose else []) + keep
    if kind == "outcome":
        cue = fill(cues["narrator_resolve"][case["cue"]], values)
        lines = []
        for slug in case["bodies"]:
            lines += [f"## {names[slug]}", "", body_lines(slug), ""]
        lines += ["## What happened this round", "", case["happened"], "", "## What to write", "", cue, "",
                  "`outcome`: 2–3 sentences in second person (`You...`), strictly from that resident's own senses. "
                  "Leave what they feel and what they make of it to them.", "",
                  'Return only valid JSON: `{"outcome": "..."}`']
        return "\n".join(lines), ["outcome"]
    if kind == "comparisons":
        saved = json.loads((REPO / case["episode"]).read_text(encoding="utf-8"))
        this, last = saved["rounds"][case["round"] - 1], saved["rounds"][case["round"] - 2]
        lines = [cues["narrator_judge"]["last_round_exchanges_heading"]]
        for ex in last["exchanges"]:
            lines += [f"- `{b['listener']}`: {json.dumps(b['listener_reply'], ensure_ascii=False)}" for b in ex["beats"]]
        lines += ["", "### Residents' intentions this round"]
        lines += [f"- `{r}`: {json.dumps(reply, ensure_ascii=False)}" for r, reply in this["resident_replies"].items()]
        judge = (DRAFTS / "narrator-judge-multinatural.md").read_text(encoding="utf-8")
        field = judge[judge.index("- `comparisons_acted_on`"):]
        item = {k: {"type": "string"} for k in ("resident", "what_they_did", "comparison")}
        schema = {"type": "object", "required": ["comparisons_acted_on"], "properties": {"comparisons_acted_on": {
            "type": "array", "items": {"type": "object", "properties": item, "required": list(item)}}}}
        return "\n".join([*lines, "", "Return JSON with:", "", field]), schema
    raise ValueError(f"unknown test {kind!r}")


def schema_for(fields) -> dict:
    if isinstance(fields, dict):
        return fields
    return {"type": "object", "properties": {f: {"type": "string"} for f in fields}, "required": list(fields)}


def write_sheet(cases: list[dict]) -> None:
    lines = ["# World-building prompts: what Gemma wrote", ""]
    for case in cases:
        lines += [f"## {case['id']}: {case['title']}", ""]
        for path in sorted((OUT / case["id"]).glob("sample-*.json")):
            reply = json.loads(path.read_text(encoding="utf-8"))
            lines.append(f"**{path.stem}** ({reply['seconds']}s)")
            lines += [f"- `{k}`: {v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)}"
                      for k, v in reply["parsed"].items()]
            lines.append("")
    (OUT / "reading-sheet.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--samples", type=int, default=3)
    parser.add_argument("--only", help="comma-separated case ids")
    parser.add_argument("--model", default="gemma4:26b")
    parser.add_argument("--num-ctx", type=int, default=65536)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--sheet", action="store_true")
    args = parser.parse_args()
    cases = json.loads((OUT / "cases.json").read_text(encoding="utf-8"))
    if not args.sheet:
        cues = tomllib.loads((DRAFTS / "cues.toml").read_text(encoding="utf-8"))
        system = system_prompt()
        wanted = args.only.split(",") if args.only else [c["id"] for c in cases]
        for case in (c for c in cases if c["id"] in wanted):
            user, fields = build(case, cues)
            messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
            folder = OUT / case["id"]
            folder.mkdir(parents=True, exist_ok=True)
            (folder / "input.txt").write_text(vc.model_input_text(messages), encoding="utf-8")
            for n in range(1, 0 if args.dry_run else args.samples + 1):
                target = folder / f"sample-{n}.json"
                if target.exists():
                    continue
                began = time.time()
                resp = vc.call_ollama(args.model, messages, args.num_ctx, 0.8, False, schema=schema_for(fields))
                try:
                    parsed = json.loads(resp["message"]["content"])
                except ValueError:
                    (folder / f"invalid-{n}.txt").write_text(resp["message"]["content"], encoding="utf-8")
                    print(f"{case['id']} {n}: invalid JSON, kept as invalid-{n}.txt", flush=True)
                    continue
                target.write_text(json.dumps({"parsed": parsed, "seconds": round(time.time() - began, 1)},
                                             ensure_ascii=False, indent=1), encoding="utf-8")
                print(f"{case['id']} {n}: {time.time() - began:.0f}s", flush=True)
    write_sheet(cases)


if __name__ == "__main__":
    main()

"""Cold check of the drafts in docs/world-building-prompts/.

Each draft goes to the local model with only the inputs code would supply and no other context, so a
reader can judge whether the wording alone is enough. Nothing live is read or changed. The scenes are
story material and live in private/replays/world-check/<round>/cases.json.

Every reply is saved as soon as it is complete and skipped on a rerun, so a halted check continues.

Usage (from machinery/):
    python tools/venus_world_check.py --dry-run          # write the inputs only
    python tools/venus_world_check.py --samples 3
    python tools/venus_world_check.py --sheet            # rebuild reading-sheet.md from saved replies
"""
import argparse
import json
import random
import sys
import time
import tomllib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config  # noqa: E402
import venus_currents as vc  # noqa: E402
import venus_memory as vm  # noqa: E402
import venus_context as vr  # noqa: E402

REPO = config.REPO
WORLD = REPO.parent / "world" / "worldbuilding"
DRAFTS = REPO / "docs" / "world-building-prompts"
OLD = REPO / "private" / "world-building-old-prompts"  # wording since dropped, kept only so old rounds can be rerun
OUT = REPO / "private" / "replays" / "world-check"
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


def life_lines(slug: str) -> str:
    ch = sheet(slug)
    return "\n".join(f"- {line}" for line in [*ch["personality"]["temperament"],
                                              *ch["personality"]["emergent_traits"], *ch["world"]["knowledge"]])


def resident_block(case: dict, m: dict, v: dict) -> list[str]:
    slug, about = case["arrives"], case["about"]
    out = [fill(m["resident_heading"], v), "", m["body_and_signals"], body_lines(slug), ""]
    if case.get("borrowed"):
        out += [fill(m["borrowed_shape_heading"], v), body_lines(case["borrowed"]), ""]
    out += [m["temperament_and_knowledge"], life_lines(slug), "", m["feelings_tonight"], about["mood"], "",
            fill(m["own_place_entry"], v), about.get("place_notes", "No notes of their own yet."), ""]
    regards = [r["regard"] for r in sheet(slug).get("relationships", {}).values()]
    if regards:
        out += [fill(m["relationships"], v), *(f"- {r}" for r in regards), ""]
    return [*out, fill(m["doing_now"], v), about["doing"], ""]


def pair_values(case: dict, m: dict) -> dict:
    names = case["names"]
    v = {"who_arrives": names[case["arrives"]], "whose_world": names.get(case.get("whose"), ""),
         "place": case["place"], "shape_owner": names.get(case.get("borrowed"), "")}
    return v | {"body_rule_line": fill(m["body_rule_borrowed" if case.get("borrowed") else "body_rule_own"], v)}


def met_description(case: dict) -> str:
    """The saved description of what is met: a place's from its one source, a happening's from the case."""
    if case.get("description"):
        return case["description"]
    neighbours = tomllib.loads((WORLD / "places.toml").read_text(encoding="utf-8"))[case["place"]]["neighbours"]
    return f"{vr.seed_place_descriptions((WORLD / 'seed.md').read_text(encoding='utf-8'))[case['place']]} Opens onto: {', '.join(neighbours)}."


def saved_blocks(case: dict, m: dict, v: dict) -> list[str]:
    """The resident's saved records that bear on this moment, looked up with no model call. Empty ones are left out."""
    slug, place, names, saved = case["arrives"], case["place"], case["names"], REPO / case["records"]
    ch = tomllib.loads((saved / "worldbuilding" / "characters" / f"{slug}.toml").read_text(encoding="utf-8"))
    neighbours = tomllib.loads((WORLD / "places.toml").read_text(encoding="utf-8"))[place]["neighbours"]
    known = {p["place"]: [k["description"] for k in p["knowledge"]] for p in ch["world"]["known_places"]}
    known |= case.get("map_notes", {})
    lines = [json.loads(line) for f in sorted((saved / "story" / "memories").glob("*.jsonl"))
             for line in f.read_text(encoding="utf-8").splitlines()]
    here = [x for x in lines if x["perspective"] == slug and slug in x["visible_to"] and place in x["places"]]
    company = {who for x in here for who in x["characters"]} | set(case.get("present", []))
    blocks = {
        "temperament_and_knowledge": [*ch["personality"]["temperament"], *ch["world"]["knowledge"]],
        "own_place_entry": known.get(place, []),
        "neighbours_known": [f"{n}: {' '.join(known[n]) or 'familiar ground'}" for n in neighbours if n in known],
        "memories_here": [x["text"] for x in here if x["kind"] == "continuing"][-2:],
        "relationships": [f"{names[o]}: {t}" for o, r in ch.get("relationships", {}).items() if o in company
                          for t in [r["regard"], *r["ways"][-2:]]]}
    out = []
    for key, rows in blocks.items():
        if rows:
            out += [fill(m[key], v), *(f"- {r}" for r in rows), ""]
    return out


def find_message(case: dict, cues: dict) -> tuple[str, dict]:
    m, slug, about = cues["narrator_find"], case["arrives"], case["about"]
    v = pair_values(case, cues["narrator_meeting"])
    is_place, cue = case.get("is_place", False), case.get("sharing")
    v["find_cue_line"] = fill(m.get(f"find_{cue}", ""), v)
    v["place_inside_field"] = fill(m["place_inside_field"], v) if is_place else ""
    v["place_inside_json"] = m["place_inside_json"] if is_place else ""
    parts = [fill(m["what_has_come_heading"], v), met_description(case), "", fill(m["resident_heading"], v), "",
             m["body_and_signals"], body_lines(slug), "", m["feelings_tonight"], about["mood"], "",
             *saved_blocks(case, m, v), fill(m["doing_now"], v), about["doing"], "", "## What to write", "",
             fill((OLD / "narrator-find.md").read_text(encoding="utf-8"), v)]
    text = {"type": "string"}

    def rows(low: int, props: dict) -> dict:
        return {"type": "array", "minItems": low, "maxItems": 3,
                "items": {"type": "object", "properties": props, "required": list(props)}}
    item = {"from_relationship": {"type": "integer", "minimum": 1, "maximum": 3}, "what_it_is": text,
            "parts_and_habits": text}
    if is_place:
        item["can_a_body_be_inside"] = {"type": "string", "enum": ["yes", "no"]}
    return "\n".join(parts), {"type": "object", "required": ["relationships", "candidates"], "properties": {
        "relationships": rows(2, {"between": text, "what_passes": text}), "candidates": rows(3, item)}}


def meet_message(case: dict, cues: dict, thing: dict, card: str | None) -> tuple[str, dict]:
    m, cue = cues["narrator_meeting"], case.get("sharing")
    v = pair_values(case, m) | {"what_it_is": thing["what_it_is"], "passing_quality": case.get("passing_quality", "")}
    line = cues["turning_deck"][card] if card else m[f"sharing_{cue}"]
    here = [thing["what_it_is"]]
    if thing.get("relationship"):
        here += [fill(m["relationship_line"], {f"relationship_{k}": t for k, t in thing["relationship"].items()}),
                 fill(m["parts_and_habits_line"], {"parts_and_habits": thing["parts_and_habits"]})]
    else:
        here.append(fill(m["what_is_here_description_line"], {"description": case["thing_description"]}))
    if cue in ("works", "extra"):
        here += [fill(m["how_it_lives_shared_line"], v | {"text": case["lives_there"]}), fill(m["sharing_via_moving"], v)]
    prompt = fill((OLD / "narrator-meet.md").read_text(encoding="utf-8"), {"turn_or_sharing_line": line})
    parts = [fill(m["what_is_here_heading"], v), *here, "", *resident_block(case, m, v), "## What to write", "",
             fill(prompt, v)]
    return "\n".join(parts), schema_for(["how_they_turn", "how_it_answers", "how_it_meets_them"])


def closest_readings(earlier: list[dict], replies: dict) -> list[dict]:
    """Pair each earlier comparison with the two readings of that resident closest in meaning. The judge decides."""
    embedder, pairs = vm.OllamaEmbedder(), []
    for e in earlier:
        notices = (replies.get(e["resident"]) or {}).get("notices") or []
        texts = [f"{x['how_i_read_it']} {x['why']}" for x in notices]
        if not texts:
            continue
        target, *rest = embedder.embed([e["comparison"], *texts])
        ranked = sorted(zip(rest, texts), key=lambda p: -vm.cosine_similarity(target, p[0]))[:2]
        pairs.append({**e, "reading": " / ".join(text for _, text in ranked)})
    return [{"n": n, **p} for n, p in enumerate(pairs, 1)]


def build(case: dict, cues: dict) -> tuple[str, list[str] | dict]:
    """(user message, string fields in order, or a full schema)."""
    kind, names = case["test"], case.get("names", {})
    values = {k: str(v) for k, v in case.get("values", {}).items()}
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
        if case.get("earlier"):
            lines += ["", cues["narrator_judge"]["earlier_comparisons_heading"]]
            lines += [fill(cues["narrator_judge"]["earlier_pair_line"], {k: str(v) for k, v in p.items()})
                      for p in closest_readings(case["earlier"], this["resident_replies"])]
        lines += ["", "### Residents' intentions this round"]
        lines += [f"- `{r}`: {json.dumps(reply, ensure_ascii=False)}" for r, reply in this["resident_replies"].items()]
        judge = (DRAFTS / "narrator-judge-multinatural.md").read_text(encoding="utf-8")
        field = judge[judge.index("- `passing_comparisons`"):]
        if case.get("earlier"):
            field = judge[judge.index("- `comparisons_returned`"):]
        text = {"type": "string"}

        def rows(**props) -> dict:
            return {"type": "array", "items": {"type": "object", "properties": props, "required": list(props)}}
        fields = {"comparisons_returned": rows(
            pair_number={"type": "integer"}, resident=text, new_likeness={"type": ["string", "null"]},
            answer={"type": "string", "enum": ["only_same_subject", "neither", "same_likeness"]})} \
            if case.get("earlier") else {}
        fields |= {"passing_comparisons": rows(resident=text, comparison=text),
                   "comparisons_kept": rows(resident=text, comparison=text, what_they_did=text,
                                            what_needed_the_likeness=text)}
        schema = {"type": "object", "properties": fields, "required": list(fields)}
        return "\n".join([*lines, "", "Return JSON with:", "", field]), schema
    raise ValueError(f"unknown test {kind!r}")


def schema_for(fields) -> dict:
    if isinstance(fields, dict):
        return fields
    return {"type": "object", "properties": {f: {"type": "string"} for f in fields}, "required": list(fields)}


def write_sheet(cases: list[dict], out: Path) -> None:
    lines = ["# World-building prompts: what Gemma wrote", ""]
    for case in cases:
        lines += [f"## {case['id']}: {case['title']}", ""]
        for path in sorted((out / case["id"]).glob("sample-*.json")):
            reply = json.loads(path.read_text(encoding="utf-8"))
            lines.append(f"**{path.stem}** ({reply['seconds']}s)")
            lines += [f"- `{k}`: {v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)}"
                      for k, v in reply["parsed"].items()]
            lines.append("")
    (out / "reading-sheet.md").write_text("\n".join(lines), encoding="utf-8")


def ask(messages: list, schema: dict, args) -> dict:
    for attempt in (1, 2):
        try:
            resp = vc.call_ollama(args.model, messages, args.num_ctx, 0.8, False, schema=schema)
            return json.loads(resp["message"]["content"])
        except (ValueError, OSError) as exc:  # a broken reply or a passing server error: once more, then stop
            if attempt == 2:
                raise
            print(f"  trying once more: {exc}", flush=True)


def run_pair(case: dict, cues: dict, system: str, folder: Path, args) -> None:
    """Find (unless the thing is already shared), let code pick, then meet. Each reply is saved as it lands."""
    cards = [c for c in cues["turning_deck"] if c != "borrowed_presence" or sheet(case["arrives"]).get("relationships")]
    for n in range(1, args.samples + 1):
        rng = random.Random(f"{case['id']}-{n}")
        card = rng.choice(cards)
        if case.get("sharing") in ("works", "extra", "partway", "comic_mishap"):
            card = None
        target = folder / f"sample-{n}.json"
        if target.exists():
            continue
        began, thing, found = time.time(), case.get("thing"), None
        if thing is None:
            user, schema = find_message(case, cues)
            messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
            (folder / f"find-{n}-input.txt").write_text(vc.model_input_text(messages), encoding="utf-8")
            saved = folder / f"find-{n}.json"
            if args.dry_run:
                found = {"relationships": [{"between": "<between>", "what_passes": "<what_passes>"}], "candidates": [
                    {"from_relationship": 1, "what_it_is": "<what_it_is>", "parts_and_habits": "<parts_and_habits>"}]}
            elif saved.exists():
                found = json.loads(saved.read_text(encoding="utf-8"))
            else:
                found = ask(messages, schema, args)
                saved.write_text(json.dumps(found, ensure_ascii=False, indent=1), encoding="utf-8")
            offered = [c for c in found["candidates"] if c.get("can_a_body_be_inside") != "no"]
            thing = rng.choice(offered or found["candidates"])  # the live build retries once when none is a somewhere
            grew = min(thing["from_relationship"], len(found["relationships"])) - 1
            thing = thing | {"relationship": found["relationships"][grew]}
        user, schema = meet_message(case, cues, thing, card)
        messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        (folder / f"meet-{n}-input.txt").write_text(vc.model_input_text(messages), encoding="utf-8")
        if args.dry_run:
            continue
        parsed = {"card": card, "found": found, "picked": thing, **ask(messages, schema, args)}
        target.write_text(json.dumps({"parsed": parsed, "seconds": round(time.time() - began, 1)},
                                     ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{case['id']} {n}: {time.time() - began:.0f}s", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--samples", type=int, default=3)
    parser.add_argument("--only", help="comma-separated case ids")
    parser.add_argument("--model", default="gemma4:26b")
    parser.add_argument("--num-ctx", type=int, default=16384)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--sheet", action="store_true")
    parser.add_argument("--round", default="round-6", help="folder holding cases.json and the replies")
    args = parser.parse_args()
    out = OUT / args.round
    cases = json.loads((out / "cases.json").read_text(encoding="utf-8"))
    if not args.sheet:
        cues = tomllib.loads((DRAFTS / "cues.toml").read_text(encoding="utf-8"))
        system = system_prompt()
        wanted = args.only.split(",") if args.only else [c["id"] for c in cases]
        for case in (c for c in cases if c["id"] in wanted):
            if case["test"] == "pair":
                (out / case["id"]).mkdir(parents=True, exist_ok=True)
                run_pair(case, cues, system, out / case["id"], args)
                continue
            user, fields = build(case, cues)
            messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
            folder = out / case["id"]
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
    write_sheet(cases, out)


if __name__ == "__main__":
    with vc.resumable():
        main()

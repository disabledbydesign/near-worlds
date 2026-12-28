"""Step 1: name a place's (or a happening's) own relationships, then check that they do not give away what it is
made of (docs/world-building-build-plan.md, "Current design" 3). Multinatural mode only reads the result.

One record per place or happening in `story/state/relationships.json`, keyed as venus_links names things
(`place:The Dock`, `entry:we-001`), each with the lines it was made from and their fingerprint. Step 2
(venus_meeting.py) gets the answers without `how_you_know` and `how_it_is_sensed`; both stay in the record.

GAP, on purpose: there is no approved prompt for *updating* a record. When its source changes, the old list is
kept and marked `out_of_date` (`mark_out_of_date`, once a night after the Chronicler), and the night's report says so.

    python tools/venus_relationships.py run --out private/relationships            # all places; saved ones are skipped
    python tools/venus_relationships.py run --out private/relationships --dry-run  # write step 1's inputs only
    python tools/venus_relationships.py apply --out private/relationships          # after the Human has read them
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import tomllib
from pathlib import Path
from typing import Any, Callable

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config  # noqa: E402
import venus_context as vctx  # noqa: E402
import venus_currents as vc  # noqa: E402
import venus_grammar  # noqa: E402
import venus_growth_contract as vgrowth  # noqa: E402
import venus_links as vlinks  # noqa: E402
import venus_memory as vm  # noqa: E402
import venus_places as vplaces  # noqa: E402

STATE_PATH = "state/relationships.json"
PROMPTS = config.REPO / "prompts" / "world-building"
FIELDS = ("how_you_know", "relationship", "how_it_is_sensed", "affordances", "mattering", "what_remains_true")
NO_MATCH = "none of these"
Caller = Callable[[str, list[dict], dict], dict]
TEXT = {"type": "string"}


class CallFailed(RuntimeError):
    """A call gave nothing usable twice. Whoever asked carries on without it and records why."""


def prompt(name: str) -> str:
    return (PROMPTS / name).read_text(encoding="utf-8").strip()


def fill(text: str, values: dict[str, str]) -> str:
    for key, value in values.items():
        text = text.replace("{" + key + "}", value)
    return text


def obj(props: dict) -> dict:
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


def rows(props: dict, **limits: int) -> dict:
    return {"type": "array", "items": obj(props), **limits}


def system_prompt(worldbuilding: Path) -> str:
    """The opening these prompts were tested with: the world, its ontology, and its tone."""
    seed = (Path(worldbuilding) / "seed.md").read_text(encoding="utf-8")
    tone = seed.split("### Vibe and Tone\n", 1)[1].split("\n#", 1)[0].strip()
    shared = config.REPO / "prompts" / "shared"
    return "\n\n".join([(shared / "world-opening.md").read_text(encoding="utf-8").strip(),
                        (shared / "ontology-multinatural.md").read_text(encoding="utf-8").strip(),
                        "## The world you live in\n\n" + tone])


def _good_rows(reply: Any, schema: dict, check: Callable[[dict], list[str]]) -> tuple[str, list[dict], list[int]] | None:
    """For a reply with one numbered answer to each thing: that list's name, the answers that can stay, and the numbers
    still to answer. None when the trouble is elsewhere, or the form has no such list."""
    lists = [key for key, shape in schema["properties"].items() if "enum" in shape.get("items", {}).get("properties", {}).get("number", {})
             and shape.get("minItems") == len(shape["items"]["properties"]["number"]["enum"])]
    if len(lists) != 1 or not isinstance(reply, dict) or not isinstance(reply.get(lists[0]), list):
        return None
    key, item = lists[0], schema["properties"][lists[0]]["items"]
    numbers = item["properties"]["number"]["enum"]
    given = [row.get("number") for row in reply[key] if isinstance(row, dict)]
    good = sorted((row for row in reply[key] if not vgrowth.validate_schema(row, item) and given.count(row["number"]) == 1
                   and all(value.strip() for value in row.values() if isinstance(value, str))), key=lambda row: row["number"])
    # With every number answered by words that are there, is the rest of the reply sound?
    filler = {name: "…" for name in item["properties"]}
    whole = {**reply, key: [next((row for row in good if row["number"] == n), {**filler, "number": n}) for n in numbers]}
    if vgrowth.validate_schema(whole, schema) or check(whole):
        return None
    return key, good, [n for n in numbers if n not in {row["number"] for row in good}]


def ask(caller: Caller, label: str, system: str | None, user: str, schema: dict,
        check: Callable[[dict], list[str]] = lambda reply: []) -> dict:
    """One call, asked once more if it gives nothing usable. Of a numbered list, only the answers that were missing or
    empty are asked for again, and the others stay as they were."""
    messages = [*([{"role": "system", "content": system}] if system else []), {"role": "user", "content": user}]
    first, asked = None, schema
    for name in (label, f"{label}.retry"):
        reply = None
        try:
            reply = caller(name, messages, asked)["parsed"]
            if first is not None:
                kept, key, good, left = first
                rows_now = [row for row in reply[key] if isinstance(row, dict) and row.get("number") in left]
                reply = {**kept, key: sorted([*good, *rows_now], key=lambda row: row["number"])}
            errors = vgrowth.validate_schema(reply, schema) or check(reply)
        except (ValueError, RuntimeError, OSError, KeyError, TypeError) as exc:
            if vc.was_cut_off(exc):
                raise  # the model could not be reached: the run stops here and is resumed, as in every other call
            errors = [f"{type(exc).__name__}: {exc}"]
        if not errors:
            return reply
        if name == label:
            if part := _good_rows(reply, schema, check):
                key, good, left = part
                if not left:   # they were all there, only out of order
                    return {**reply, key: good}
                first, shape = (reply, *part), schema["properties"][key]
                item = {**shape["items"], "properties": {**shape["items"]["properties"], "number": {"type": "integer", "enum": left}}}
                asked = obj({key: {**shape, "items": item, "minItems": len(left), "maxItems": len(left)}})
                messages = [*messages, {"role": "assistant", "content": json.dumps(reply, ensure_ascii=False)},
                            {"role": "user", "content": vctx.load_block_text()["world_building"]["rows_part"].format(numbers=", ".join(map(str, left)))}]
            else:
                print(f"  [{label}] asked for all of it again: {'; '.join(errors)}")
    raise CallFailed(f"{label}: {'; '.join(errors)}")


# ---- State and sources ----

def load(story_dir: Path) -> dict[str, Any]:
    path = Path(story_dir) / STATE_PATH
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"version": 1, "records": {}}


def dump(state: dict) -> str:
    return json.dumps(state, ensure_ascii=False, indent=1) + "\n"


def described(worldbuilding: Path, descriptions: dict[str, str]) -> dict[str, list[str]]:
    """Each place as `place-lines.toml` writes it: one meaningful relationship, pattern or thing per line. A place
    with no lines there yet is given whole, as one line: a full stop or a semicolon is never taken for a unit."""
    path = Path(worldbuilding) / "place-lines.toml"
    written = tomllib.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    return {place: written.get(place) or [text] for place, text in descriptions.items()}


def cut(worldbuilding: Path) -> dict[str, list[str]] | None:
    """Every place's description in seed.md, cut into lines afresh. None when the grammar helper is not set up here."""
    grammar = venus_grammar.open()
    if grammar is None:
        return None
    seed = (Path(worldbuilding) / "seed.md").read_text(encoding="utf-8")
    return {place: grammar.lines(place, text, "place") for place, text in vctx.seed_place_descriptions(seed).items()}


def write_cut(worldbuilding: Path) -> list[str]:
    """Write `place-lines.toml` again from seed.md, keeping the note at its top. Returns the places whose lines changed."""
    path = Path(worldbuilding) / "place-lines.toml"
    now = cut(worldbuilding)
    if now is None:
        raise venus_grammar.GrammarFailed("the grammar helper is not set up here ([place_meeting] grammar_python in config.toml)")
    before = path.read_text(encoding="utf-8") if path.exists() else ""
    held = tomllib.loads(before)
    note = "".join(line for line in before.splitlines(keepends=True) if line.startswith("#"))
    says = lambda text: json.dumps(text, ensure_ascii=False)  # noqa: E731
    path.write_text(note + "".join(f"\n{says(place)} = [\n" + "".join(f"  {says(line)},\n" for line in lines) + "]\n"
                                   for place, lines in now.items()), encoding="utf-8")
    return [place for place, lines in now.items() if held.get(place) != lines]


def drifted(worldbuilding: Path, state: dict) -> list[str]:
    """Where the copies made from seed.md no longer say what it says: seed.md -> place-lines.toml -> the named relationships.
    What play adds to a place comes after its own lines, so it is not drift (`mark_out_of_date` sees to that). Without
    the grammar helper the first step cannot be looked at, and only the second is."""
    seed = (Path(worldbuilding) / "seed.md").read_text(encoding="utf-8")
    held, amiss = described(worldbuilding, vctx.seed_place_descriptions(seed)), []
    if (Path(worldbuilding) / "place-lines.toml").exists() and (now := cut(worldbuilding)) is not None:
        amiss += [f"{place}: its lines in place-lines.toml are not what seed.md now says" for place in now if now[place] != held[place]]
    for place, lines in held.items():
        record = state["records"].get(vlinks.key("place", place))
        if record and record["lines"][:len(lines)] != lines:
            amiss.append(f"{place}: its relationships were named from other lines than place-lines.toml now holds")
    return amiss


def place_lines(place: str, descriptions: dict[str, list[str]], details: dict, entries: list[dict], names: dict[str, str]) -> list[str]:
    """A place's own lines (`described`), then its lasting changes, then what play added to it."""
    return [*descriptions[place],
            *(entry["text"] for entry in vlinks.entries_at(place, entries) if entry.get("kind") == "lasting_change"),
            *(f"{names.get(line['resident'], line['resident'])}: {line['as_met']}"
              for addition in vplaces.additions_at(details, place) for line in addition["lines"])]


def sources(places: list[str], descriptions: dict, details: dict, entries: list[dict], names: dict, *,
            happenings: bool = False) -> dict[str, dict]:
    """{key: {"kind", "entity", "lines"}} for every place, and with `happenings` every standing world entry."""
    found = {vlinks.key("place", place): {"kind": "place", "entity": place,
                                          "lines": place_lines(place, descriptions, details, entries, names)} for place in places}
    if happenings:
        # Still to do (build plan): step 1's wording is to be adapted for things and happenings. An entry has no name.
        for entry in vlinks.active_entries(entries):
            found[vlinks.key("entry", entry["id"])] = {"kind": "happening", "entity": "this happening", "lines": [entry["text"]]}
    return found


def fingerprint(lines: list[str]) -> str:
    return vm.sha256_text("\n".join(lines))


def for_step_two(record: dict) -> list[dict[str, str]]:
    """What may leave the record: never `how_you_know`, never `how_it_is_sensed`."""
    return [{field: item[field] for field in FIELDS if field not in ("how_you_know", "how_it_is_sensed")}
            for item in record["items"]]


def named(state: dict, target: str) -> list[str]:
    """How a linked thing is shown when it has become nothing yet for a resident (venus_links.connected)."""
    record = state["records"].get(target)
    return [f"{item['relationship']} {item['what_remains_true']}" for item in record["items"]] if record else []


def mark_out_of_date(state: dict, found: dict[str, dict], episode: int) -> list[str]:
    """After the Chronicler: note each record whose source has changed. Its list is kept as it is (see GAP above)."""
    stale = []
    for key, record in state["records"].items():
        if key not in found:
            continue
        now = fingerprint(found[key]["lines"])
        if now == record["fingerprint"]:
            record.pop("out_of_date", None)
            continue
        if (record.get("out_of_date") or {}).get("fingerprint") != now:
            record["out_of_date"] = {"episode": episode, "fingerprint": now,
                                     "new_lines": [line for line in found[key]["lines"] if line not in record["lines"]]}
        stale.append(key)
    return stale


# ---- The calls ----

def asked_as(source: dict) -> str:
    """What step 1 calls the thing: its name, or with [place_meeting] step_1_unnamed only "this place"."""
    return f"this {source['kind']}" if config.place_meeting_settings()["step_1_unnamed"] else source["entity"]


def relationships_message(source: dict) -> tuple[str, dict]:
    lines = source["lines"]
    text = fill(prompt("name-relationships.md"), {
        "kind": source["kind"], "entity": asked_as(source),
        "numbered_description": "\n".join(f"{number}. {line}" for number, line in enumerate(lines, 1))})
    numbers = {"type": "array", "items": {"type": "integer", "enum": list(range(1, len(lines) + 1))}}
    return text, obj({"items": rows({field: numbers if field == "how_you_know" else TEXT for field in FIELDS}, minItems=1)})


def name_relationships(source: dict, *, caller: Caller, system: str, label: str) -> dict[str, Any]:
    text, schema = relationships_message(source)
    items = ask(caller, label, system, text, schema)["items"]
    used = {number for item in items for number in item["how_you_know"]}
    return {**source, "asked_as": asked_as(source), "fingerprint": fingerprint(source["lines"]), "items": items,
            "unused_lines": [number for number in range(1, len(source["lines"]) + 1) if number not in used]}


def _sentences(items: list[dict]) -> list[tuple[int, str, list[str]]]:
    """(item index, field, pieces) with sentences at even places and the spaces between them at odd ones, so
    joining the pieces gives back the exact text. A cut in the wrong spot only makes a sentence shorter."""
    return [(index, field, re.split(r"(?<=[.!?])(\s+)", item[field].strip()))
            for index, item in enumerate(items) for field in FIELDS if field != "how_you_know"]


def literalism_check(record: dict, place: str, places: list[str], *, caller: Caller, system: str, label: str) -> dict[str, Any]:
    """Guess, match, revise: once. Changes `record["items"]` only when the first guess matches this very place."""
    if record["kind"] != "place":
        return {"status": "skipped", "reason": f"the check is for places only; this is a {record['kind']}"}
    pieces = _sentences(record["items"])
    where = [(field_at, at) for field_at, (_, _, parts) in enumerate(pieces) for at in range(0, len(parts), 2) if parts[at]]
    texts = {number: pieces[field_at][2][at] for number, (field_at, at) in enumerate(where, 1)}

    def numbered(numbers: Any) -> str:
        return "\n".join(f"{number}. {texts[number]}" for number in numbers)

    number_field = {"type": "integer", "enum": list(texts)}
    guess = ask(caller, f"{label}.guess", None,
                fill(prompt("literalism-guess.md"), {"kind": "place", "numbered_sentences": numbered(texts)}),
                obj({"guesses": {"type": "array", "items": TEXT, "minItems": 1}, "gave_it_away": {"type": "array", "items": number_field}}))
    match = ask(caller, f"{label}.match", None,
                fill(prompt("literalism-match.md"), {"kind": "place", "guess": guess["guesses"][0], "names": "\n".join(f"- {name}" for name in places)}),
                obj({"match": {"type": "string", "enum": [*places, NO_MATCH]}}))["match"]
    told = list(dict.fromkeys(guess["gave_it_away"]))
    check = {"status": "passed", "guesses": guess["guesses"], "match": match, "gave_it_away": told, "revised": []}
    if match != place or not told:
        return check
    revised = ask(caller, f"{label}.revise", system,
                  fill(prompt("literalism-revise.md"), {"kind": "place", "numbered_sentences": numbered(told)}),
                  obj({"sentences": rows({"number": {"type": "integer", "enum": told}, "rewritten": TEXT})}))["sentences"]
    for number, text in {row["number"]: row["rewritten"].strip() for row in revised if row["rewritten"].strip()}.items():
        field_at, at = where[number - 1]
        check["revised"].append({"number": number, "before": texts[number], "after": text})
        pieces[field_at][2][at] = text
    for index, field, parts in pieces:
        record["items"][index][field] = "".join(parts)
    check["status"] = "revised"
    return check


# ---- The command: every place once, for the Human to read first ----

def world(worldbuilding: Path, story: Path) -> dict[str, Any]:
    seed = (worldbuilding / "seed.md").read_text(encoding="utf-8")
    ledger = story / "state" / "ledger.json"
    entries = ((json.loads(ledger.read_text(encoding="utf-8")).get("world_state") or {}).get("world_entries") or []) if ledger.exists() else []
    return {"places": vctx.seed_places_list(seed), "descriptions": described(worldbuilding, vctx.seed_place_descriptions(seed)),
            "details": vplaces.load(story), "entries": entries,
            "names": {slug: entry["name"] for slug, entry in vctx.extract_cast_entries(seed).items()}}


def _file(key: str) -> str:
    return vctx.slug(key) + ".json"


def run(worldbuilding: Path, story: Path, out: Path, caller: Caller | None, *, only: str | None = None,
        happenings: bool = False) -> dict[str, list[str]]:
    """Step 1 and its check for each source, saved as it completes. A saved one is skipped while its source is
    unchanged; one whose check failed has only its check asked again. Without a caller, writes the inputs only."""
    (out / "records").mkdir(parents=True, exist_ok=True)
    found, system = world(worldbuilding, story), system_prompt(worldbuilding)
    all_sources = sources(**found, happenings=happenings)
    report: dict[str, list[str]] = {"done": [], "kept": [], "failed": []}
    for key, source in all_sources.items():
        if only and source["entity"] != only:
            continue
        path = out / "records" / _file(key)
        label = f"world.relationships.{vctx.slug(key)}"
        if caller is None:
            text, _ = relationships_message(source)
            (out / f"{vctx.slug(key)}-input.txt").write_text(
                vc.model_input_text([{"role": "system", "content": system}, {"role": "user", "content": text}]), encoding="utf-8")
            continue

        def save(record: dict) -> None:
            part = path.with_suffix(".part")
            part.write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8")
            part.replace(path)

        record = json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
        if record and (record["fingerprint"], record["asked_as"]) != (fingerprint(source["lines"]), asked_as(source)):
            record = None  # its source or the way it was asked has changed
        if record and record["check"]["status"] not in ("waiting", "failed"):
            report["kept"].append(key)
            continue
        try:
            if not record:
                record = {"key": key, **name_relationships(source, caller=caller, system=system, label=label), "check": {"status": "waiting"}}
                save(record)
            record["check"] = literalism_check(record, source["entity"], found["places"], caller=caller, system=system, label=label)
            save(record)
            report["done"].append(key)
        except CallFailed as exc:
            if record and record["check"]["status"] == "waiting":
                record["check"] = {"status": "failed", "reason": str(exc)}
                save(record)
            report["failed"].append(f"{key}: {exc}")
        write_page(out, list(all_sources))
    return report


def saved_records(out: Path) -> dict[str, dict]:
    records = [json.loads(path.read_text(encoding="utf-8")) for path in sorted((out / "records").glob("*.json"))]
    return {record.pop("key"): record for record in records}


def write_page(out: Path, order: list[str]) -> Path:
    records = saved_records(out)
    lines = ["# What each place is made of: its relationships", "",
             f"{len(records)} of {len(order)} done. `how_you_know` and `how_it_is_sensed` stay in the record; the next step never sees them."]
    for key in [key for key in order if key in records]:
        record, check = records[key], records[key]["check"]
        lines += ["", f"## {record['entity'] if record['kind'] == 'place' else key}", ""]
        lines += [f"{number}. {line}" + (" **(no relationship used this line)**" if number in record["unused_lines"] else "")
                  for number, line in enumerate(record["lines"], 1)]
        for number, item in enumerate(record["items"], 1):
            lines += ["", f"### {number}. {item['relationship']}", "",
                      f"- `how_you_know`: lines {', '.join(map(str, item['how_you_know'])) or 'none'}",
                      *(f"- `{field}`: {item[field]}" for field in FIELDS[2:])]
        lines += ["", f"**Check: {check['status']}.** " + (check.get("reason") or "")]
        if check.get("guesses"):
            lines += [f"- Guessed: {'; '.join(check['guesses'])}", f"- The first guess matched: {check['match']}"]
        for row in check.get("revised") or []:
            lines += [f"- Sentence {row['number']} was: {row['before']}", f"  - Now: {row['after']}"]
    page = out / "relationships.md"
    page.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return page


def apply(story: Path, out: Path) -> tuple[int, list[str]]:
    """Copy the saved records into the story's own state. Returns how many, and those left out because their
    literalism check failed or never finished (a check skipped by design is fine)."""
    state, saved = load(story), saved_records(out)
    records = {key: record for key, record in saved.items() if record["check"]["status"] in ("passed", "revised", "skipped")}
    state["records"].update(records)
    path = story / STATE_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(dump(state), encoding="utf-8")
    return len(records), [key for key in saved if key not in records]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("action", choices=["run", "apply", "cut"], help="cut: write place-lines.toml again from seed.md")
    parser.add_argument("--out", type=Path, help="where each record and the readable page are saved")
    parser.add_argument("--only", help="one place, by its name")
    parser.add_argument("--happenings", action="store_true", help="also the standing world entries (their wording is still to be adapted)")
    parser.add_argument("--dry-run", action="store_true", help="write the inputs only")
    parser.add_argument("--worldbuilding", type=Path, default=config.story_paths()["worldbuilding"])
    parser.add_argument("--story", type=Path, default=config.story_paths()["story"])
    parser.add_argument("--model", default="gemma4:26b")
    args = parser.parse_args(argv)
    if args.action == "cut":
        changed = write_cut(args.worldbuilding)
        print("Lines changed: " + (", ".join(changed) or "none"))
        return 0
    if args.out is None:
        parser.error("--out is needed")
    if args.action == "apply":
        copied, left_out = apply(args.story, args.out)
        print(f"Copied {copied} record(s) into {args.story / STATE_PATH}")
        for key in left_out:
            print(f"  left out, its literalism check has not succeeded (run again): {key}")
        return 1 if left_out else 0
    caller = None
    if not args.dry_run:
        import venus_narrator
        vctx.require_ready_prompts()
        caller = venus_narrator._default_ollama_caller(args.model, 65536, 0.8, False)
    report = run(args.worldbuilding, args.story, args.out, caller, only=args.only, happenings=args.happenings)
    for name, keys in report.items():
        print(f"{name}: {len(keys)}" + ("" if name != "failed" else "".join(f"\n  {line}" for line in keys)))
    return 1 if report["failed"] else 0


if __name__ == "__main__":
    raise SystemExit(main())

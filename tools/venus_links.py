"""Links: which saved records belong together (world-building-build-plan.md, "Links"). Multinatural mode only.

The Human has not confirmed the details, so all of it is here and in config.toml [links].

A record and a thing a record can point to are both named by one key, `<kind>:<id>`:
  place:The Dock   resident:cat   thread:venus   addition:<id in place-details.json>   entry:we-001
  knowledge:<resident>:<hash of the line>   memory:<record id>          (records only, never pointed to)

Whoever writes a record picks its links in the same reply, from a list code supplies (`world_choices`,
`resident_choices`). Code adds only what a record already states by id: a map line's place, a memory's place,
company and happening, a map's neighbours. It never reads links out of the wording. The picks are kept in
`story/state/links.json`; `connected` looks them up, one step from the thing being met.

Records from before links are tagged once, one small call each, into a folder for the Human to read:
    python tools/venus_links.py tag --out private/links            # every reply is saved; a rerun skips them
    python tools/venus_links.py tag --out private/links --dry-run  # write the inputs only
    python tools/venus_links.py apply --out private/links          # after reading: copy the picks into links.json
"""
from __future__ import annotations

import argparse
import copy
import json
import sys
from pathlib import Path
from typing import Any, Callable, Iterable

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config  # noqa: E402
import venus_context as vctx  # noqa: E402
import venus_currents as vc  # noqa: E402
import venus_memory as vm  # noqa: E402
import venus_places as vplaces  # noqa: E402
import venus_resident_map as resident_map  # noqa: E402

STATE_PATH = "state/links.json"
FIELD = "links"
TAG_PROMPT = "world-building/link-record.md"


# ---- Keys and state ----

def key(kind: str, ident: str) -> str:
    return f"{kind}:{ident}"


def split(target: str) -> tuple[str, str]:
    kind, _, ident = target.partition(":")
    return kind, ident


def knowledge_key(resident: str, line: str) -> str:
    """A line of `world.knowledge` has no id of its own, so its exact text stands for it."""
    return key("knowledge", f"{resident}:{vm.sha256_text(line.strip())[:16]}")


def load(story_dir: Path) -> dict[str, Any]:
    path = Path(story_dir) / STATE_PATH
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"version": 1, "records": {}}


def dump(state: dict) -> str:
    return json.dumps(state, ensure_ascii=False, indent=1) + "\n"


def put(state: dict, record: str, targets: Iterable[str], *, add: bool = False) -> None:
    """Save a record's links. An empty list is kept: it says the writer was asked and picked none."""
    before = state["records"].get(record, []) if add else []
    state["records"][record] = [t for t in dict.fromkeys([*before, *targets]) if t != record]


# ---- What can be linked: the choices a writer is shown ----

def _short(text: str) -> str:
    words, most = str(text).split(), config.links_settings()["label_words"]
    return " ".join(words[:most]) + (" ..." if len(words) > most else "")


def _choice(choice: str, label: str, target: str) -> dict[str, str]:
    return {"choice": choice, "label": label, "target": target}


def active_entries(entries: list[dict]) -> list[dict]:
    return [entry for entry in entries if entry.get("active", True) and entry.get("id")]


def entries_at(place: str, entries: list[dict]) -> list[dict]:
    """The standing world entries anchored in a place."""
    return [entry for entry in active_entries(entries)
            if any(anchor.get("type") == "place" and anchor.get("id") == place for anchor in entry.get("where") or [])]


def things_at(place: str, details: dict, entries: list[dict]) -> list[dict[str, str]]:
    """A place's own things, as fixed choices: each addition and standing entry, with its id and a plain label."""
    return [*(_choice(f"{place} {number}", _short(addition["lines"][0]["as_met"]), key("addition", addition["id"]))
              for number, addition in enumerate(vplaces.additions_at(details, place), 1)),
            *(_choice(entry["id"], _short(entry["text"]), key("entry", entry["id"])) for entry in entries_at(place, entries))]


def _threads() -> list[dict[str, str]]:
    return [_choice(label, "", key("thread", ident)) for ident, label in config.links_settings()["threads"].items()]


def world_choices(places: Iterable[str], residents: dict[str, str], details: dict, entries: list[dict]) -> list[dict[str, str]]:
    """For whoever keeps the world's records: every place, resident and thread, then each thing under its place.
    `residents` is {slug: name}."""
    places = list(places)
    things = [thing for place in places for thing in things_at(place, details, entries)]
    placed = {thing["target"] for thing in things}
    things += [_choice(entry["id"], _short(entry["text"]), key("entry", entry["id"])) for entry in active_entries(entries)
               if key("entry", entry["id"]) not in placed]
    return [*(_choice(place, "", key("place", place)) for place in places),
            *(_choice(name, "", key("resident", slug)) for slug, name in residents.items()), *_threads(),
            *{thing["target"]: thing for thing in things}.values()]


def resident_choices(character: dict, resident: str, residents: dict[str, str], places: Iterable[str], details: dict,
                     *, met: Iterable[str] = ()) -> list[dict[str, str]]:
    """Only what this resident knows, by the words they know it by: the places on their map under their own
    names for them, residents they have a tie to or have `met`, threads, and additions they met themselves."""
    known = [r for r in residents if r != resident and (r in (character.get("relationships") or {}) or r in set(met))]
    labels = {place: resident_map.label_for(character, place) for place in places}
    own = []
    for place, label in labels.items():
        for number, addition in enumerate(vplaces.additions_at(details, place), 1):
            line = next((line for line in addition["lines"] if line["resident"] == resident and not line.get("held_back")), None)
            if label and line:
                own.append(_choice(f"{label} {number}", _short(line["as_met"]), key("addition", addition["id"])))
    return [*(_choice(label, "", key("place", place)) for place, label in labels.items() if label),
            *(_choice(residents[r], "", key("resident", r)) for r in known), *_threads(), *own]


def reply_field(choices: list[dict]) -> dict:
    return {"type": "array", "items": {"type": "string", "enum": [c["choice"] for c in choices]}} if choices else {"type": "array", "maxItems": 0}


def add_field(item: dict, choices: list[dict]) -> None:
    """Add the links field to one item of a reply schema."""
    item["properties"][FIELD] = reply_field(choices)
    item["required"] = [*item["required"], FIELD]


def picked(reply_links: Any, choices: list[dict]) -> list[str]:
    """The keys a writer's picks stand for."""
    targets = {c["choice"]: c["target"] for c in choices}
    return list(dict.fromkeys(targets[c] for c in reply_links or [] if isinstance(c, str) and c in targets))


def choices_text(choices: list[dict], block_text: dict) -> str:
    """The list and how to pick from it, as the writer reads it."""
    words = block_text["links"]
    return "\n".join([words["choices_heading"], "", words["choices_intro"], "",
                      *(f"- `{c['choice']}`" + (f": {c['label']}" if c["label"] else "") for c in choices)])


# ---- What the writers picked ----

def entry_picks(before: list[dict], ops: dict, after: list[dict], choices: list[dict]) -> dict[str, list[str]]:
    """{entry key: links} for the world record's appended, revised and revived entries."""
    out = {}
    active = active_entries(before)
    for item in ops.get("revise") or []:
        ids = {active[i - 1]["id"] for i in item["replace"]}
        kept = next(entry["id"] for entry in after if entry["id"] in ids and not entry.get("merged_into"))
        out[key("entry", kept)] = picked(item.get(FIELD), choices)
    for item in ops.get("revive") or []:
        out[key("entry", item["id"])] = picked(item.get(FIELD), choices)
    old = {entry["id"] for entry in before}
    for item, entry in zip(ops.get("append") or [], [entry for entry in after if entry["id"] not in old]):
        out[key("entry", entry["id"])] = picked(item.get(FIELD), choices)
    return out


def memory_links(record: dict, state: dict) -> list[str]:
    """A memory's links: its place, company and happening by id, then its writer's picks."""
    entry = (state.get("happenings") or {}).get(record.get("happening_id"))
    return list(dict.fromkeys([
        *(key("place", place) for place in record.get("places") or []),
        *(key("resident", who) for who in record.get("characters") or [] if who != record["perspective"]),
        *([key("entry", entry)] if entry else []),
        *(record.get(FIELD) or []), *state["records"].get(key("memory", record["id"]), [])]))


def note_happenings(state: dict, live: list[dict]) -> None:
    """Remember which standing entry a happening became, so memories of the happening are linked to it."""
    for happening in live:
        if happening.get("world_entry_id"):
            state.setdefault("happenings", {})[happening["happening_id"]] = happening["world_entry_id"]


# ---- The lookup ----

def standing(target: str, entries: dict[str, dict]) -> str | None:
    """The thing a link stands for now: a merged entry's successor; None once an entry has faded."""
    kind, ident = split(target)
    if kind != "entry":
        return target
    seen = set()
    while ident not in seen and (entries.get(ident) or {}).get("merged_into"):
        seen.add(ident)
        ident = entries[ident]["merged_into"]
    entry = entries.get(ident)
    return key("entry", ident) if entry and entry.get("active", True) else None


def own_records(resident: str, character: dict, places: Iterable[str], state: dict, memories: list[dict],
                entries: dict[str, dict]) -> list[dict[str, Any]]:
    """Every record of this resident's own that carries links: {"kind", "text", "targets"}, memories newest first."""
    places = set(places)
    out = [{"kind": "knowledge", "text": line, "targets": state["records"].get(knowledge_key(resident, line), [])}
           for line in (character.get("world") or {}).get("knowledge") or []]
    held = {label: place for label, place in resident_map.labelled_places(character, places) if place}
    for entry in resident_map.entries(character, resident):
        here = held.get(entry["place"])
        for part in ("knowledge", "spatial_relationships"):
            for item in entry.get(part) or []:
                targets = [here, held.get(item.get("other_place"))]
                out.append({"kind": "map", "text": item["description"], "targets": [
                    *(key("place", place) for place in targets if place),
                    *(key("addition", ident) for ident in item.get(resident_map.DETAILS_KEY) or [])]})
    labels = {place: label for label, place in held.items()}
    for record in sorted(memories, key=lambda r: -r["episode"]):
        if resident not in record["visible_to"]:
            continue
        if record["kind"] == "journal":
            # A journal tells a whole night, so it belongs only with what its writer joined it to.
            out.append({"kind": "memory", "text": record["text"], "targets": [
                *(record.get(FIELD) or []), *state["records"].get(key("memory", record["id"]), [])]})
            continue
        text = vm.own_account(record)
        for place in record.get("places") or []:  # code's own opening words name the place
            text = text.removeprefix(f"At {labels.get(place, place)}, I noticed: ")
        out.append({"kind": "memory", "text": text, "targets": memory_links(record, state)})
    for record in out:
        record["targets"] = {t for t in (standing(target, entries) for target in record["targets"]) if t}
    return [record for record in out if record["targets"] and str(record["text"]).strip()]


def _ties(records: list[dict], target: str, *, apart_from: str | None = None) -> list[str]:
    """This resident's own lines about a thing, the newest few of the memories. Those that also belong to
    `apart_from` are shown with it, so they are given here only when there is nothing else."""
    mine = [record for record in records if target in record["targets"]]
    mine = [record for record in mine if apart_from not in record["targets"]] or mine
    shown = config.links_settings()["memories_shown"]
    return [r["text"].strip() for r in mine if r["kind"] != "memory"] + [r["text"].strip() for r in mine if r["kind"] == "memory"][:shown]


def linked_targets(target: str, records: list[dict], state: dict, details: dict, entries: list[dict],
                   places_toml: dict) -> list[str]:
    """Everything one step from `target`: a record names both, or the map makes them neighbours."""
    kind, ident = split(target)
    by_id = {entry["id"]: entry for entry in entries if entry.get("id")}
    found: list[str] = []
    if kind == "place":
        found += [key("place", n) for n in (places_toml.get(ident) or {}).get("neighbours") or []]
        for addition in vplaces.additions_at(details, ident):
            found += state["records"].get(key("addition", addition["id"]), [])
        found += [key("entry", entry["id"]) for entry in entries_at(ident, entries)]
    # The world's own records that point here, and what this record itself points to.
    found += [record for record, targets in state["records"].items() if target in targets and split(record)[0] in ("addition", "entry")]
    found += state["records"].get(target, [])
    for record in records:
        if target in record["targets"]:
            found += sorted(record["targets"])
    here = {key("addition", addition["id"]) for addition in vplaces.additions_at(details, ident)} if kind == "place" else set()
    found = [t for t in (standing(t, by_id) for t in found) if t]
    # A place's own additions are part of the place, not something it is joined to.
    return [t for t in dict.fromkeys(found) if t != target and t not in here]


def connected(target: str, *, resident: str, character: dict, state: dict, memories: list[dict], entries: list[dict],
              details: dict, places_toml: dict, block_text: dict, residents: dict[str, str],
              become: Callable[[str], list[str]] = lambda target: [], named: Callable[[str], list[str]] = lambda target: [],
              present: Iterable[str] = ()) -> dict[str, list[str]]:
    """What this resident already knows that `target` is joined to, as lines: `places`, `residents`, `other`,
    and their own ties to the target itself (`here`).

    For each linked thing: what it has `become` for this resident; if nothing, the relationships step 1 `named`
    and this resident's own ties to it. Never its literal description. With none of these it is left out, and so
    is a place that is not on their map. Another resident is this resident's ties to them.
    """
    records = own_records(resident, character, [p for p in places_toml if not p.startswith("_")], state, memories,
                          {entry["id"]: entry for entry in entries if entry.get("id")})
    neighbours = set((places_toml.get(split(target)[1]) or {}).get("neighbours") or [])
    out: dict[str, list[str]] = {"places": [], "residents": [], "other": [], "here": _ties(records, target)}
    words = block_text["links"]
    found = linked_targets(target, records, state, details, entries, places_toml)
    for linked in dict.fromkeys([*found, *(key("resident", r) for r in present)]):
        kind, ident = split(linked)
        if kind == "resident":
            tie = (character.get("relationships") or {}).get(ident) or {}
            lines = [line for line in (tie.get("regard"), *(tie.get("ways") or [])) if line]
            if lines and ident != resident:
                out["residents"].append(f"- {residents[ident]}: {' '.join(lines)}")
            continue
        lines = become(linked) or [*named(linked), *_ties(records, linked, apart_from=target)]
        if not lines:
            continue
        if kind == "place":
            label = resident_map.label_for(character, ident)
            if label:
                line = words["neighbour_line"] if ident in neighbours else words["place_line"]
                out["places"].append(line.format(place=label, text=" ".join(lines)))
        elif kind == "thread":
            out["other"].append(f"- {config.links_settings()['threads'].get(ident, ident)}: {' '.join(lines)}")
        else:  # a thing has no name of its own yet
            out["other"].append(f"- {' '.join(lines)}")
    return out


# ---- Tagging the records that already exist ----

def untagged(characters: dict[str, dict], details: dict, entries: list[dict], memories: list[dict], state: dict
             ) -> list[dict[str, Any]]:
    """Every record that no writer has been asked about: {"key", "resident" (None for the world's own), "text"}."""
    rows = [{"key": key("addition", addition["id"]), "resident": None, "text": "\n".join(line["as_met"] for line in addition["lines"])}
            for held in details["places"].values() for addition in held["additions"]]
    rows += [{"key": key("entry", entry["id"]), "resident": None, "text": entry["text"]} for entry in active_entries(entries)]
    rows += [{"key": knowledge_key(resident, line), "resident": resident, "text": line}
             for resident, character in characters.items() for line in (character.get("world") or {}).get("knowledge") or []]
    rows += [{"key": key("memory", record["id"]), "resident": record["perspective"], "text": record["text"]}
             for record in memories if FIELD not in record]
    return [row for row in rows if row["key"] not in state["records"]]


def _world(worldbuilding: Path, story: Path) -> dict[str, Any]:
    ledger = story / "state" / "ledger.json"
    seed = (worldbuilding / "seed.md").read_text(encoding="utf-8")
    characters = vctx.load_characters(worldbuilding)[1]
    cast = vctx.extract_cast_entries(seed)
    return {"places": vctx.seed_places_list(seed), "characters": characters,
            "names": {slug: cast[slug]["name"] for slug in characters if slug in cast}, "details": vplaces.load(story),
            "entries": ((json.loads(ledger.read_text(encoding="utf-8")).get("world_state") or {}).get("world_entries") or []
                        if ledger.exists() else []),
            "memories": vm.load_memory_store(story), "state": load(story)}


def tag_messages(row: dict, choices: list[dict], block_text: dict) -> list[dict[str, str]]:
    prompt = (vctx.PROMPTS / TAG_PROMPT).read_text(encoding="utf-8").strip()
    return [{"role": "user", "content": prompt.replace("{record}", row["text"].strip())
             .replace("{choices}", choices_text(choices, block_text))}]


def tag(worldbuilding: Path, story: Path, out: Path, caller: Callable | None, *, limit: int | None = None) -> dict[str, int]:
    """One small call for each untagged record. A reply is saved as it lands, and a saved one is never asked for again."""
    world, block_text = _world(worldbuilding, story), vctx.load_block_text()
    out.mkdir(parents=True, exist_ok=True)
    done = {"asked": 0, "kept": 0, "failed": 0, "inputs": 0}
    for row in untagged(world["characters"], world["details"], world["entries"], world["memories"], world["state"])[:limit]:
        stem = vm.sha256_text(row["key"])[:20]
        path = out / f"{stem}.json"
        if path.exists():
            done["kept"] += 1
            continue
        choices = (resident_choices(world["characters"][row["resident"]], row["resident"], world["names"], world["places"], world["details"])
                   if row["resident"] else world_choices(world["places"], world["names"], world["details"], world["entries"]))
        choices = [c for c in choices if c["target"] != row["key"]]
        messages = tag_messages(row, choices, block_text)
        if caller is None:
            (out / f"{stem}-input.txt").write_text(messages[0]["content"], encoding="utf-8")
            done["inputs"] += 1
            continue
        schema = {"type": "object", "properties": {FIELD: reply_field(choices)}, "required": [FIELD]}
        try:
            reply = caller("links.tag", messages, schema)["parsed"]
            if not isinstance(reply, dict) or not isinstance(reply.get(FIELD), list):
                raise ValueError("the reply holds no list of links")
        except (RuntimeError, ValueError) as exc:
            if vc.was_cut_off(exc):
                raise  # a rerun goes on from here
            print(f"  not tagged, asked again on a rerun: {row['key']} ({exc})", flush=True)
            done["failed"] += 1
            continue
        targets = picked(reply[FIELD], choices)
        partial = path.with_suffix(".tmp")
        partial.write_text(json.dumps({**row, "reply": reply, "targets": targets}, ensure_ascii=False, indent=1), encoding="utf-8")
        partial.replace(path)
        done["asked"] += 1
    write_page(out)
    return done


def write_page(out: Path) -> None:
    """One page for the Human: every tagged record with what it was linked to."""
    lines = ["# Links given to records that already existed", ""]
    for path in sorted(out.glob("*.json")):
        row = json.loads(path.read_text(encoding="utf-8"))
        lines += [f"**{row['resident'] or 'the world'}** ({split(row['key'])[0]}): {row['text'].strip()}", "",
                  f"-> {', '.join(row['targets']) or 'nothing'}", ""]
    (out / "links.md").write_text("\n".join(lines), encoding="utf-8")


def apply_tags(story: Path, out: Path) -> int:
    """Copy the saved picks into links.json, never over links a writer has given since."""
    state, added = load(story), 0
    for path in sorted(out.glob("*.json")):
        row = json.loads(path.read_text(encoding="utf-8"))
        if row["key"] not in state["records"]:
            put(state, row["key"], row["targets"])
            added += 1
    (story / STATE_PATH).parent.mkdir(parents=True, exist_ok=True)
    (story / STATE_PATH).write_text(dump(state), encoding="utf-8")
    return added


def main(argv: list[str] | None = None) -> int:
    paths = config.story_paths()
    parser = argparse.ArgumentParser(description="Give links to records that were saved before links existed")
    parser.add_argument("action", choices=["tag", "apply"])
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--worldbuilding", type=Path, default=paths["worldbuilding"])
    parser.add_argument("--story", type=Path, default=paths["story"])
    parser.add_argument("--limit", type=int, help="tag only this many, to read a few first")
    parser.add_argument("--dry-run", action="store_true", help="write the inputs and ask nothing")
    parser.add_argument("--model", default="gemma4:26b")
    args = parser.parse_args(argv)
    if args.action == "apply":
        print(f"{apply_tags(args.story, args.out)} record(s) linked in {args.story / STATE_PATH}")
        return 0
    caller = None
    if not args.dry_run:
        import venus_chronicler as vchron
        vctx.require_ready_prompts()
        caller = vchron._default_ollama_caller(args.model, 65536, 0.2, False)
    print(tag(args.worldbuilding, args.story, args.out, caller, limit=args.limit))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""A blind reader's bearings, checked against saved scenes and available evening records."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import venus_context as vctx
import venus_currents as currents
import venus_storyteller as teller

SURE = ["the_page_says", "i_am_guessing", "left_open_on_purpose", "i_am_lost"]
TEXT = {"type": "string"}


def answer(value=TEXT):
    return teller._object(quote=TEXT, how_sure={"type": "string", "enum": SURE}, answer=value)


def shape(_material):
    item = teller._object(quote=TEXT, how_sure={"type": "string", "enum": SURE}, who=TEXT, answer=TEXT)
    return teller._object(place=answer(), companions=answer({"type": "array", "items": TEXT}),
                          bodies={"type": "array", "items": item}, happenings={"type": "array", "items": item},
                          wanting=answer(), evening=answer(), movement=answer(),
                          never_introduced={"type": "array", "maxItems": 5, "items": teller._object(quote=TEXT, answer=TEXT)})


def show(t, material):
    return t("user_intro") + "\n\n" + material["pages"]


def labels(key, **values):
    return vctx.load_block_text()["reader"][key].format(**values)


COMPARED = ("bodies", "happenings", "movement", "evening", "wanting")   # place and company are compared by code, in check()
AGREES = ["agrees", "differs", "nothing_kept"]


def to_compare(reply, counts):
    """The reader's answers worth laying beside the evening, the kinds that have gone wrong most often first. What the
    reader left open, or was lost in, is not an answer."""
    often = lambda field: sum(n for kind, n in counts.items() if kind.startswith(f"{field}:") and "left open" not in kind)
    found = []
    for field in sorted(COMPARED, key=often, reverse=True):
        for entry in reply[field] if isinstance(reply[field], list) else [reply[field]]:
            if entry["how_sure"] in SURE[:2] and entry["answer"].strip():
                found.append({"number": len(found) + 1, "field": field, "who": entry.get("who") or "", "answer": entry["answer"], "quote": entry["quote"]})
    return found


def shape_compare(m):
    n = len(m["answers"])
    return teller._object(answers={"type": "array", "minItems": n, "maxItems": n, "items": teller._object(
        number={"type": "integer", "enum": [x["number"] for x in m["answers"]]}, what_differs=TEXT, verdict={"type": "string", "enum": AGREES})})


def show_compare(t, m):
    out = [t("compare_answers_heading")]
    out += [t("compare_answer", number=x["number"], about=t(f"compare_{x['field']}"), who=f"{x['who']}: " if x["who"] else "", answer=x["answer"]) for x in m["answers"]]
    out += ["", t("compare_kept_heading"), t("compare_before", before=m["before"]) if m["before"] else t("compare_first")]
    for r in m["rounds"]:
        out.append(t("compare_round", evening=r["episode"], place=r["place"] or t("compare_no_place"), company=", ".join(r["companions"]) or t("compare_nobody")))
        out += [f"- {line}" for line in [*r["narrator_lines"], *r.get("own", [])]]
    return "\n".join(out)


def compare_issues(reply, m):
    got = sorted(x["number"] for x in reply["answers"])
    return [] if got == [x["number"] for x in m["answers"]] else [labels("compare_missing")]


def disagreements(reply, m, page):
    """What differs, as faults beside the ones code finds."""
    asked, faults = {x["number"]: x for x in m["answers"]}, []
    for x in reply["answers"]:
        if x["verdict"] == "differs" and x["what_differs"].strip():
            a = asked[x["number"]]
            at = page.find(a["quote"]) if a["quote"] else -1
            faults.append({"field": a["field"], "issue": x["what_differs"].strip(), "reader": f"{a['who']}: {a['answer']}" if a["who"] else a["answer"],
                           "record": [line for r in m["rounds"] for line in [*r["narrator_lines"], *r.get("own", [])]],
                           "nearest_lines": page[-600:] if at < 0 else page[max(0, at - 200):at + len(a["quote"]) + 200], "source_quote": a["quote"]})
    return faults


def stand_in(_call, _messages, _schema, _temperature):
    if "answers" in _schema["properties"]:
        numbers = _schema["properties"]["answers"]["items"]["properties"]["number"]["enum"]
        return {"message": {"content": json.dumps({"answers": [{"number": n, "what_differs": "", "verdict": "agrees"} for n in numbers]})}}
    def blank(value=""):
        return {"quote": "", "how_sure": "i_am_lost", "answer": value}
    reply = {"place": blank(), "companions": blank([]), "bodies": [], "happenings": [],
             "wanting": blank(), "evening": blank(), "movement": blank(), "never_introduced": []}
    return {"message": {"content": json.dumps(reply)}}


def normal(text):
    return " ".join(text.casefold().split())


def name(text):
    return re.sub(r"^the\s+", "", normal(text).strip(" .,!?:;"))


def scene_rounds(scene):
    found = []
    for segment in scene.get("segments", []):
        match = re.match(r"ep(\d+)-r(\d+)(?:-|$)", segment.get("passage_id") or "")
        if match:
            pair = (int(match[1]), int(match[2]))
            if pair not in found:
                found.append(pair)
    return found


def episode_records(folder, episodes, scenes, resident):
    """Accept a nearby record; otherwise find identical candidates under the shared trial root."""
    records, notes = {}, {}
    local = folder / "episode.json"
    roots = [folder, *folder.parents]
    trial_root = next((p.parent for p in roots if p.name == "trials"), None)
    paths = [local] if local.is_file() else []
    if not paths and trial_root:
        paths = list((trial_root / "run").glob("**/episode/episode.json")) if (trial_root / "run").is_dir() else []
    candidates = {}
    for path in paths:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            continue
        ep = data.get("episode")
        if ep in episodes:
            transcript = ((data.get("residents") or {}).get(resident) or {}).get("resident_episode_transcript")
            texts = []
            def collect(value):
                if isinstance(value, str):
                    texts.append(value.strip())
                elif isinstance(value, dict):
                    for item in value.values():
                        collect(item)
                elif isinstance(value, list):
                    for item in value:
                        collect(item)
            collect(transcript)
            saved = {normal(t) for t in texts if len(t.strip()) >= 20}
            passages = [s.get("text", "") for scene in scenes for s in scene.get("segments", [])
                        if (s.get("passage_id") or "").startswith(f"ep{ep}-") and s.get("by") == "self"]
            if path == local or any(normal(p) in saved for p in passages if p.strip()):
                candidates.setdefault(ep, []).append((path, data))
    for ep in episodes:
        choices = candidates.get(ep, [])
        unique = {json.dumps(data, sort_keys=True, ensure_ascii=False) for _, data in choices}
        if len(unique) == 1:
            records[ep] = choices[0][1]
            notes[ep] = str(choices[0][0])
        else:
            notes[ep] = "No evening record found" if not choices else "Several different evening records found; source is uncertain"
    return records, notes


def reference(scene, records, resident):
    rounds = []
    shown_exchanges = set()
    for segment in scene.get("segments", []):
        match = re.match(r"ep(\d+)-r\d+-(ex\d+)(?:-|$)", segment.get("passage_id") or "")
        if match:
            shown_exchanges.add((int(match[1]), match[2]))
    for ep, number in scene_rounds(scene):
        record = records.get(ep, {})
        r = next((x for x in record.get("rounds", []) if x.get("round") == number), None)
        if not r:
            continue
        outcomes = (r.get("resolved") or {}).get("outcomes") or []
        own = next((o for o in outcomes if o.get("resident") == resident), {})
        place = (r.get("movements", {}).get(resident) or {}).get("ended_at") or own.get("new_place")
        names = {rid: info.get("name", rid) for rid, info in record.get("residents", {}).items()}
        people = []
        for exchange in r.get("exchanges") or []:
            if resident in exchange.get("participants", []) and (ep, exchange.get("id")) in shown_exchanges:
                people.extend(names.get(x, x) for x in exchange["participants"] if x != resident)
        lines = [o.get("outcome") for o in outcomes if o.get("resident") == resident and o.get("outcome")]
        lines += [o.get("visible_activity") for o in outcomes if o.get("visible_activity") and
                  (o.get("resident") == resident or names.get(o.get("resident")) in people)]
        for exchange in r.get("exchanges") or []:
            if resident in exchange.get("participants", []):
                for b in exchange.get("beats", []):
                    truth, felt = b.get("what_happened"), b.get("what_they_did")
                    if truth and felt and truth != felt:
                        lines.append(labels("compare_crooked", truth=truth, felt=felt, name=names.get(b.get("listener"), b.get("listener"))))
                    elif felt:
                        lines.append(felt)
        for event in (r.get("resolved") or {}).get("room_events") or []:
            if event.get("place") == place and event.get("event"):
                lines.append(event["event"])
        said = next((t.get("response") or {} for t in (record.get("residents", {}).get(resident) or {}).get("resident_episode_transcript") or []
                     if t.get("turn_id") == f"round-{number}"), {})
        own = [labels(key, name=names.get(resident, resident), said=said[k]) for k, key in (("why", "compare_own"), ("move_to", "compare_headed")) if isinstance(said.get(k), str) and said[k].strip()]
        if said.get("page"):
            own += [labels("compare_own", name=names.get(resident, resident), said=n["how_i_read_it"])
                    for n in said.get("notices") or [] if isinstance(n, dict) and n.get("how_i_read_it")]
        rounds.append({"episode": ep, "round": number, "place": place, "own": own,
                       "companions": list(dict.fromkeys(people)), "narrator_lines": lines})
    companions = scene.get("companions") or list(dict.fromkeys(person for r in rounds for person in r["companions"]))
    return {"places": scene.get("places") or [], "companions": companions, "rounds": rounds}


def check(reply, pages, scene, ref):
    faults, quotes = [], []
    page = teller._page(scene["segments"])
    def nearby(quote=""):
        at = page.find(quote) if quote else -1
        if at < 0:
            return page[-600:]
        return page[max(0, at - 200):min(len(page), at + len(quote) + 200)]
    for thing in reply["never_introduced"]:
        faults.append({"field": "something never introduced", "issue": thing["answer"], "nearest_lines": nearby(thing["quote"]), "source_quote": thing["quote"]})
    for field, value in reply.items():
        if field == "never_introduced":
            continue
        for entry in value if isinstance(value, list) else [value]:
            quote = entry["quote"]
            on_page = all(normal(bit).strip(" .") in normal(pages) for bit in re.split(r"\.\.\.|…", quote))
            quotes.append({"field": field, "who": entry.get("who"), "quote": quote, "on_page": on_page})
            first_scene = field == "evening" and normal(pages) == normal(page)   # nothing came before it to be the same evening as
            if entry["how_sure"] == "i_am_lost" and not first_scene:
                faults.append({"field": field, "issue": "Reader is lost", "nearest_lines": nearby(quote), "source_quote": quote})
    place = reply["place"]
    expected = ref["places"]
    if place["how_sure"] not in ("left_open_on_purpose", "i_am_lost") and place["answer"].strip() and expected:
        if not any(name(p) in normal(place["answer"]) for p in expected):
            faults.append({"field": "place", "issue": "The reader did not name the place", "reader": place["answer"],
                           "record": expected, "nearest_lines": nearby(place["quote"]), "source_quote": place["quote"]})
    # A reader may add a description, or count the teller in; what matters is whether somebody was missed.
    companions, seen = reply["companions"], " ".join(reply["companions"]["answer"]).casefold()
    if companions["how_sure"] not in ("left_open_on_purpose", "i_am_lost"):
        if missed := [who for who in ref["companions"] if name(who) not in seen]:
            faults.append({"field": "companions", "issue": "The reader missed somebody who was there",
                           "reader": companions["answer"], "record": missed, "nearest_lines": nearby(companions["quote"]), "source_quote": companions["quote"]})
    return faults, quotes


def report(data):
    def describe(entry):
        value = entry["answer"]
        if isinstance(value, list):
            value = ", ".join(value) or "None named"
        who = (entry.get("who") + ": ") if entry.get("who") else ""
        quote = f' — “{entry["quote"]}”' if entry["quote"] else ""
        sure = entry.get("how_sure", "never introduced").replace("_", " ")
        return f"{who}{value or 'No answer'} ({sure}){quote}"
    lines = ["# A reader's bearings", "", "## Places to look again", ""]
    for scene in data["scenes"]:
        for fault in scene["faults"]:
            lines += [f"### Scene {scene['number']}: {fault['field']} — {fault['issue']}"]
            if "reader" in fault:
                lines.append(f"Reader: {fault['reader']}  |  Record: {fault['record']}")
            if fault.get("quote"):
                lines.append(f"Reader's quotation: {fault['quote']}")
            lines += ["", "Nearby on the page:", "", fault["nearest_lines"], ""]
    if not any(s["faults"] for s in data["scenes"]):
        lines += ["No places flagged by this reading.", ""]
    # A page can't show what its teller meant, so these are for a person to judge, not faults and not cleared.
    gaps = [f"- Scene {scene['number']}, {key.replace('_', ' ')}: {describe(entry)}" for scene in data["scenes"] for key, value in scene["reader"].items()
            for entry in (value if isinstance(value, list) else [value]) if entry.get("how_sure") == "left_open_on_purpose"]
    lines += ["## Gaps the reader took as meant: are they?", "", *(gaps or ["- None."]), ""]
    lines += ["## Scene by scene", ""]
    for scene in data["scenes"]:
        lines += [f"### Scene {scene['number']}", "", "**Reader's answers**", ""]
        for key, value in scene["reader"].items():
            entries = value if isinstance(value, list) else [value]
            rendered = "; ".join(describe(entry) for entry in entries) or "None listed"
            lines.append(f"- {key.replace('_', ' ').capitalize()}: {rendered}")
        for quote in scene["quotations"]:
            if not quote["on_page"]:
                lines.append(f"- Quotation not found on the pages ({quote['field']}): “{quote['quote']}”")
        lines += ["", "**Saved scene and Narrator's lines**", "", f"Places: {', '.join(scene['record']['places']) or 'not recorded'}",
                  f"Companions in scene record: {', '.join(scene['record']['companions']) or 'not established'}", ""]
        if not scene["record"]["rounds"]:
            lines += ["No matching round available for this scene.", ""]
        for rnd in scene["record"]["rounds"]:
            lines += [f"Evening {rnd['episode']}, round {rnd['round']} (place: {rnd['place'] or 'not recorded'}):", ""]
            lines += [f"- {line}" for line in rnd["narrator_lines"]] or ["- No Narrator lines saved."]
            lines.append("")
    lines += ["## Evening records", ""] + [f"- {ep}: {note}" for ep, note in data["episode_records"].items()]
    return "\n".join(lines) + "\n"


CATALOGUE = "reader-catalogue.json"


def catalogue_path(folder):
    """Keep all installments together; standalone stories share their parent."""
    folder = Path(folder).resolve()
    root = next((p for p in (folder, *folder.parents) if (p / "state" / "storyteller.json").is_file()), None)
    if root is None:
        root = folder.parent.parent if folder.parent.name == "episodes" else folder.parent
    return root / CATALOGUE


def prompt_version(role):
    source = json.dumps({"role": role, "labels": vctx.load_block_text()["reader"], "schema": shape({})},
                        ensure_ascii=False, sort_keys=True)
    return "sha256:" + hashlib.sha256(source.encode("utf-8")).hexdigest()


def _night_for(scene, quote):
    if quote:
        for segment in scene.get("segments", []):
            if normal(quote) in normal(segment.get("text", "")):
                match = re.match(r"ep(\d+)-", segment.get("passage_id") or "")
                if match:
                    return int(match[1])
        if normal(quote) not in normal(teller._page(scene.get("segments", []))):
            return None
    episodes = set(scene.get("episodes") or []) | {ep for ep, _ in scene_rounds(scene)}
    return next(iter(episodes)) if len(episodes) == 1 else None


def catalogue_findings(story, data, folder, version):
    scenes = (story.get("scenes") or []) + (story.get("coda_scenes") or [])
    main_count = len(story.get("scenes") or [])
    identity = hashlib.sha256(json.dumps(story, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
    today = datetime.now(timezone.utc).date().isoformat()
    found = []
    for result, scene in zip(data["scenes"], scenes):
        creature = story.get("pov_resident") if result["number"] <= main_count else (story.get("coda") or {}).get("resident")
        def add(kind, field, finding, quote, passage, spotted):
            nights = sorted(set(scene.get("episodes") or []) | {ep for ep, _ in scene_rounds(scene)})
            found.append({"story": str(folder), "story_fingerprint": identity, "scene": result["number"], "kind": kind,
                          "field": field, "finding": finding, "passage": passage, "quote": quote,
                          "creature": creature, "night": _night_for(scene, quote), "night_candidates": nights, "date": today,
                          "prompt_version": version, "who_spotted_it": spotted, "what_fixed_it": ""})
        for fault in result["faults"]:
            field, issue, quote = fault["field"], fault["issue"], fault.get("source_quote", "")
            kind = "never introduced" if field == "something never introduced" else f"{field}: " + ("reader lost" if issue == "Reader is lost" else "differs from saved record")
            if "record" in fault and field in COMPARED:
                issue = f"{fault['reader']} / {issue}"
            add(kind, field, issue, quote, fault["nearest_lines"], "saved record comparison" if "record" in fault else "reader")
        for quote in result["quotations"]:
            if not quote["on_page"]:
                add(f"{quote['field']}: quotation not found", quote["field"], "Quotation not found on the pages",
                    quote["quote"], teller._page(scene["segments"]), "quotation check")
        for field, value in result["reader"].items():
            for item in value if isinstance(value, list) else [value]:
                if item.get("how_sure") == "left_open_on_purpose":
                    answer_ = item.get("answer")
                    add(f"{field}: left open", field, answer_, item.get("quote", ""), teller._page(scene["segments"]), "reader")
    return found


def ticked(root):
    """What June ticked on each story's left-out.md, beside what the check had said of the same passage."""
    found = []
    for sheet in sorted(Path(root).glob("**/left-out.md")):
        saved = sheet.with_name("story.json")
        if not saved.is_file():
            continue
        story = json.loads(saved.read_text(encoding="utf-8"))
        said = {x["id"]: x for x in (story.get("omissions") or {}).get("passages", [])}
        for part in sheet.read_text(encoding="utf-8").split("\n## ")[1:]:
            id_, x = re.search(r"<!-- (\S+) -->", part), None
            boxes = [name for name in ("right to drop", "should have stayed") if re.search(rf"- \[[xX]\] {name}", part)]
            if id_ and len(boxes) == 1 and (x := said.get(id_[1])):
                found.append({"story": str(sheet.parent), "story_fingerprint": sheet.parent.name, "scene": None, "kind": f"left out: {boxes[0]}", "field": "left out",
                              "finding": "the check thought it was needed" if x["only_bearer"] else "the check thought it was safe to drop",
                              "passage": x["text"], "quote": id_[1], "creature": story.get("pov_resident"), "night": x.get("episode"), "night_candidates": [],
                              "date": datetime.now(timezone.utc).date().isoformat(), "prompt_version": "", "who_spotted_it": "June", "what_fixed_it": ""})
    return found


def update_catalogue(path, findings):
    path = Path(path)
    catalog = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"findings": []}
    existing = {x["id"]: x for x in catalog["findings"]}
    occurrences = {}
    for finding in findings:
        key = [finding[k] for k in ("story_fingerprint", "scene", "kind", "field", "finding", "quote", "passage", "creature", "night", "prompt_version", "who_spotted_it")]
        base = json.dumps(key, sort_keys=True, ensure_ascii=False)
        occurrences[base] = occurrences.get(base, 0) + 1
        id_ = hashlib.sha256(f"{base}\n{occurrences[base]}".encode("utf-8")).hexdigest()
        if id_ in existing and finding["field"] == "left out":
            continue   # a tick is read again every time, and counts once
        if id_ in existing:
            entry = existing[id_]
            entry["last_seen"] = finding["date"]
            entry["sightings"] = entry.get("sightings", 1) + 1
        else:
            entry = {"id": id_, **finding, "last_seen": finding["date"], "sightings": 1}
            catalog["findings"].append(entry)
            existing[id_] = entry
    counts, sightings = {}, {}
    for entry in catalog["findings"]:
        kind = entry["kind"]
        counts[kind] = counts.get(kind, 0) + 1
        sightings[kind] = sightings.get(kind, 0) + entry.get("sightings", 1)
    catalog["counts"], catalog["sightings"] = counts, sightings
    teller.vchron._write_json(path, catalog)
    return catalog


def run(folder, out, caller, *, dry_run=False):
    story = json.loads((folder / "story.json").read_text(encoding="utf-8"))
    main_scenes, coda_scenes = story.get("scenes", []), story.get("coda_scenes", [])
    scenes = main_scenes + coda_scenes
    def find_records(part, resident):
        episodes = {ep for s in part for ep, _ in scene_rounds(s)}
        return episode_records(folder, episodes, part, resident)
    records, main_notes = find_records(main_scenes, story.get("pov_resident"))
    coda_resident = (story.get("coda") or {}).get("resident")
    coda_records, coda_notes = find_records(coda_scenes, coda_resident)
    notes = {**{f"Story, evening {k}": v for k, v in main_notes.items()},
             **{f"Closing, evening {k}": v for k, v in coda_notes.items()}}
    out.mkdir(parents=True, exist_ok=True)
    calls = teller.Calls(caller, out)
    role = (vctx.PROMPTS / "roles" / "reader.md").read_text(encoding="utf-8").strip()
    call = teller.Call(show, shape, lambda _reply, _material: [])
    compare_role = (vctx.PROMPTS / "roles" / "reader-compare.md").read_text(encoding="utf-8").strip()
    compare = teller.Call(show_compare, shape_compare, compare_issues)
    known = catalogue_path(folder)
    counts = json.loads(known.read_text(encoding="utf-8")).get("counts", {}) if known.is_file() else {}
    data = {"story": str(folder), "episode_records": notes, "scenes": []}
    for i, scene in enumerate(scenes):
        pages = teller._pages(scenes[:i + 1])
        entry = calls.ask_prepared(f"scene-{i + 1}", "reader", {"pages": pages}, call, labels,
                                   [{"id": "reader", "file": "reader.md", "text": role, "from": "prompts/"}])
        if entry["issues"]:
            calls.stop(entry)
        reply = entry["replies"][-1]
        is_coda = i >= len(main_scenes)
        ref = reference(scene, coda_records if is_coda else records,
                        coda_resident if is_coda else story.get("pov_resident"))
        faults, quotes = check(reply, pages, scene, ref)
        compared = None
        if ref["rounds"] and (answers := to_compare(reply, counts)):
            earlier = scene_rounds(scenes[i - 1]) if i else []
            m = {"answers": answers, "rounds": ref["rounds"], "before": earlier[-1][0] if earlier else None}
            entry = calls.ask_prepared(f"scene-{i + 1}-compared", "compare", m, compare, labels,
                                       [{"id": "reader_compare", "file": "reader-compare.md", "text": compare_role, "from": "prompts/"}])
            if not entry["issues"]:   # one that would not settle leaves only what code could check
                compared = entry["replies"][-1]["answers"]
                faults += disagreements(entry["replies"][-1], m, teller._page(scene["segments"]))
        data["scenes"].append({"number": i + 1, "pages": pages, "reader": reply, "record": ref, "faults": faults, "quotations": quotes, "compared": compared})
    (out / "reader.json").write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (out / "reader.md").write_text(report(data), encoding="utf-8")
    if not (dry_run or caller is stand_in or story.get("dry_run")):
        path = catalogue_path(folder)
        update_catalogue(path, catalogue_findings(story, data, folder, prompt_version(role)) + ticked(path.parent))
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("story_folder", type=Path)
    parser.add_argument("--host", default="http://127.0.0.1:11434")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--out", type=Path, help="default: a `reader` folder inside the story's own")
    args = parser.parse_args()
    out = (args.out or args.story_folder / "reader").resolve()
    def caller(call, messages, schema, temperature):
        return currents.call_ollama(teller.MODEL, messages, teller.NUM_CTX, temperature, False, host=args.host, schema=schema)
    run(args.story_folder.resolve(), out, stand_in if args.dry_run else caller, dry_run=args.dry_run)
    print(f"Reader's notes: {out / 'reader.md'}")


if __name__ == "__main__":
    main()

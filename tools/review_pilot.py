"""Build a private, self-contained browser reader from an existing pilot archive."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import tempfile
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock


MACHINERY = Path(__file__).resolve().parents[1]
TEMPLATE = Path(__file__).with_name("pilot_review.html")
RUN_NAME = re.compile(r"(failed-)?episode-(\d+)(?:-|$)")
MESSAGE = re.compile(r"^===== ([a-z]+) =====\n", re.M)
ANNOTATION = re.compile(r"^> \[!info\] Block \d+ · `([^`]+)` · (.*?) · visibility: .*\n\n", re.M)
MARKDOWN_LINK = re.compile(r"\[([^\]\n]+)\]\([^)\n]+\)")


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def read_json(path: Path):
    raw = read_text(path)
    return json.loads(raw) if raw else None


def title(key: str) -> str:
    return key.replace("_", " ").replace("-", " ").capitalize()


def excerpt(label: str, text: str, detail: str = "") -> dict:
    return {"label": label, "text": text, "detail": detail}


def input_record(saved: str = "", note: str = "", sources=(), sections=()) -> dict:
    return {
        "options": [excerpt("Exact input", saved)] if saved else [],
        "note": note or ("" if saved else "The exact input for this turn was not saved."),
        "sources": list(sources),
        "sections": list(sections),
        "history": [],
    }


def split_messages(saved: str) -> list[tuple[str, str]]:
    markers = list(MESSAGE.finditer(saved))
    return [
        (marker[1], saved[marker.end():markers[i + 1].start() if i + 1 < len(markers) else len(saved)])
        for i, marker in enumerate(markers)
    ]


def prompt_sections(saved: str) -> list[dict]:
    """Offer jump targets inside large inputs, even when file attribution is unknown."""
    sections = []
    for role, body in split_messages(saved) or [("", saved)]:
        headings = list(re.finditer(r"^#{1,3} ([^\n]+)\n", body, re.M))
        for i, heading in enumerate(headings):
            end = headings[i + 1].start() if i + 1 < len(headings) else len(body)
            sections.append(excerpt(heading[1], body[heading.start():end], title(role) if role else "Saved prompt"))
    return sections


def diviner_input(folder: Path) -> dict:
    saved = read_text(folder / "model-input.txt")
    manifest = read_json(folder / "manifest.json") or {}
    messages = split_messages(saved)
    system = next((body for role, body in messages if role == "system"), "")
    cursor = 0
    sources = []
    for block in manifest.get("blocks", []):
        body = system[cursor:cursor + block["chars"]]
        if hashlib.sha256(body.encode("utf-8")).hexdigest() != block["sha256"]:
            break
        source = block.get("source") or ""
        if " + " not in source and re.search(r"\(L\d+(?:-L\d+)?\)", source):
            sources.append(excerpt(source, body, title(block["id"])))
        cursor += block["chars"] + 2  # The assembler joins the blocks with a blank line.
    user_message = next((body for role, body in messages if role == "user"), "")
    if user_message:
        sources.append(excerpt("Currents handoff", user_message, "Saved user message"))
    return input_record(saved, sources=sources, sections=prompt_sections(saved))


def annotated_sources(annotation: str, actual_prompt: str) -> list[dict]:
    """Link only single-source passages that survive verbatim in the actual pass."""
    markers = list(ANNOTATION.finditer(annotation))
    sources = []
    for i, marker in enumerate(markers):
        links = MARKDOWN_LINK.findall(marker[2])
        if len(links) != 1 or not re.search(r"\(L\d+(?:-L\d+)?\)", links[0]):
            continue
        end = markers[i + 1].start() if i + 1 < len(markers) else len(annotation)
        body = annotation[marker.end():end]
        if i + 1 < len(markers):
            body = body.removesuffix("\n\n---\n\n")
        else:
            body = body.removesuffix("\n")
        if body and actual_prompt.count(body) == 1:
            sources.append(excerpt(links[0], body, title(marker[1])))
    return sources


def resident_input(turn: dict, conversation: dict, system: str, memories: dict) -> dict:
    current = turn.get("input", "")
    sources = []
    for memory in turn.get("memories_presented", []):
        archived = memories.get(memory["id"], {})
        if memory.get("text") and archived.get("text") == memory["text"]:
            detail = f"Episode {memory['episode']} · {memory['id']}"
            sources.append(excerpt(f"Recalled {memory.get('kind', 'memory').replace('_', ' ')}", memory["text"], detail))
    record = input_record(
        current,
        "The current user message is saved verbatim. Earlier turns were also part of the conversation." if current else "",
        sources,
        prompt_sections(current),
    )
    if system:
        record["options"].append(excerpt("Opening system input", system, "Saved for this resident's conversation"))
    for previous in conversation.values():
        if previous is turn:
            break
        if "input" in previous:
            detail = title(previous["turn_id"])
            record["history"].append(excerpt("User message", previous["input"], detail))
        if "response" in previous:
            reply = json.dumps(previous["response"], ensure_ascii=False, indent=1)
            record["history"].append(excerpt("Assistant reply", reply, title(previous["turn_id"])))
    return record


class PilotRun:
    def __init__(self, folder: Path, number: int, partial: bool, memories: dict, failure: str):
        self.folder = folder
        self.number = number
        self.partial = partial
        self.memories = memories
        self.entries = {}
        self.sections = []
        self.residents = {}
        self.turns = {}
        self.systems = {}
        self.failure = failure

    def person(self, key: str) -> str:
        return self.residents.get(key, {}).get("name", title(key))

    def add(self, key, label, kind, author, value=None, inputs=None, *, tags=(), children=(), browse=True, note=""):
        self.entries[key] = {
            "id": key, "title": label, "kind": kind, "author": author, "value": value,
            "input": inputs, "tags": sorted({author, *tags}), "children": list(children),
            "browse": browse, "note": note,
        }
        return key

    def phase(self, key, label, entries):
        if entries:
            self.sections.append({"id": key, "label": label, "entries": entries})

    def resident(self, key, person, turn_id, label, kind, value, *, browse=True, note=""):
        conversation = self.turns.get(person, {})
        turn = conversation.get(turn_id, {})
        return self.add(
            key, label, kind, self.person(person), value,
            resident_input(turn, conversation if turn else {}, self.systems.get(person, ""), self.memories),
            browse=browse, note=note,
        )

    def first_contact(self, folder, rnum, round_data):
        stem = f"narrator-first-contact-r{rnum}"
        saved = read_text(folder / f"{stem}-input.txt")
        reply = read_text(folder / f"{stem}-reply.txt")
        if not saved and not reply:
            return None
        sources = []
        for person, notices in round_data.get("notices", {}).items():
            for notice in notices:
                original = notice.get("source_text")
                if original and original in saved:
                    name = notice.get("happening", "catch")
                    sources.append(excerpt(f"Original catch · {self.person(person)}", original, name))
        try:
            value = json.loads(reply) if reply else None
            if isinstance(value, dict) and isinstance(value.get("message"), dict):
                value = json.loads(value["message"]["content"])
        except (json.JSONDecodeError, KeyError, TypeError):
            value = reply
        return self.add(
            f"first-contact-{rnum}", f"Round {rnum} · First contact", "Narrator output", "Narrator",
            value, input_record(saved, sources=sources, sections=prompt_sections(saved)),
            note="" if reply else "The request was saved. A reply was not archived.",
        )

    def exchange(self, exchange, rnum):
        ex_id = exchange["id"]
        key = f"round-{rnum}-exchange-{ex_id}"
        people = [self.person(person) for person in exchange["participants"]]
        children = []
        for beat in exchange["beats"]:
            num = beat["beat"]
            speaker, listener = beat["speaker"], beat["listener"]
            prefix = f"{key}-{num}"
            children.append(self.add(
                f"{prefix}-mediation", f"Beat {num} · {self.person(speaker)} → {self.person(listener)}",
                "Narrator output", "Narrator",
                {"what_they_did": beat["what_they_did"], "how_it_landed": beat["how_it_landed"]},
                input_record(), tags=(self.person(speaker), self.person(listener)), note=beat.get("comm", ""),
            ))
            children.append(self.resident(
                f"{prefix}-response", listener, f"exchange-{ex_id}-beat-{num}",
                f"{self.person(listener)} responds", "Character interactions", beat["listener_reply"], browse=False,
            ))
        focus = exchange.get("focus", "")
        note = exchange.get("place", "")
        if focus and focus.lower() != "each other":
            note = f"{note} · {focus}" if note else focus
        return self.add(
            key, " ↔ ".join(people), "Character interactions", "Exchange", children=children,
            tags=(*people, "Narrator"), note=note,
        )

    def chroniclers(self, folder):
        entries = []
        for stage in ("record", "growth"):
            for call in read_json(folder / f"chronicler-{stage}-world-calls.json") or []:
                num = call["call"]
                stem = f"chronicler-{stage}-world-call-{num:02}"
                saved = read_text(folder / f"{stem}-input.txt")
                reply = read_json(folder / f"{stem}-reply.json")
                entries.append(self.add(
                    f"world-{stage}-{num}", f"World {stage} · {title(call['label'])}",
                    "Chronicler outputs", "World Chronicler",
                    reply if reply is not None else call.get("reply"),
                    input_record(saved or call.get("input", ""), sections=prompt_sections(saved or call.get("input", ""))),
                ))
            final = read_json(folder / f"chronicler-{stage}-world-reply.json")
            if final is not None:
                entries.append(self.add(
                    f"world-{stage}-final", f"World {stage} · Saved result",
                    "Chronicler outputs", "World Chronicler", final,
                    note="Result after the checks for this pass.",
                ))
        for person in self.residents:
            label = f"{self.person(person)}'s Chronicler"
            annotation = read_text(folder / f"chronicler-resident-{person}-prompt.md")
            for stage, reply_stem in (("record", f"chronicler-record-resident-{person}"), ("growth", f"chronicler-resident-{person}")):
                reply = read_json(folder / f"{reply_stem}-reply.json")
                saved = read_text(folder / f"chronicler-{stage}-resident-{person}-prompt.txt")
                if reply is None and not saved:
                    continue
                entries.append(self.add(
                    f"chronicler-{person}-{stage}", f"{self.person(person)} · {title(stage)}",
                    "Chronicler outputs", label, reply,
                    input_record(
                        saved, "Saved system prompt for this pass. Retry messages may be missing.",
                        annotated_sources(annotation, saved), prompt_sections(saved),
                    ),
                    tags=(self.person(person),),
                ))
        return entries

    def storyteller(self, folder):
        value = read_json(folder / "chronicler-story-reply.json")
        if value is None:
            return []
        saved = read_text(folder / "chronicler-story-prompt-verbatim.txt")
        annotation = read_text(folder / "chronicler-story-prompt.md")
        return [self.add(
            "storyteller", "Episode prose draft", "Storyteller draft", "Storyteller", value.get("episode_story", value),
            input_record(saved, "Saved Storyteller system prompt. Retry messages may be missing.",
                         annotated_sources(annotation, saved), prompt_sections(saved)),
        )]

    def collect(self) -> dict:
        root = self.folder
        episode_dir = root / "episode"
        episode = read_json(episode_dir / "episode.json") or {}
        self.residents = episode.get("residents", {})
        active = episode.get("active_residents", list(self.residents))
        for key, resident in self.residents.items():
            turns = resident.get("resident_episode_transcript", [])
            self.turns[key] = {turn["turn_id"]: turn for turn in turns}
            self.systems[key] = next((t["system_input"] for t in turns if t.get("system_input")), "")

        diviner_dir = root / "diviner"
        divination = read_json(diviner_dir / "divination.json")
        if divination is not None or (diviner_dir / "model-input.txt").is_file():
            self.phase("divination", "Divination", [
                self.add("diviner", "The Diviner sets the night in motion", "Divinations", "Diviner",
                         divination, diviner_input(diviner_dir),
                         note="" if divination is not None else "The input was saved. A completed divination was not archived.")
            ])
        openings = list(episode.get("opening_order", []))
        openings = [key for key in openings if key in active] + [key for key in active if key not in openings]
        self.phase("openings", "Opening turns", [
            self.resident(f"opening-{key}", key, "opening", self.person(key), "Opening turns",
                          self.residents[key].get("opening"), note=self.residents[key].get("opening_resolved_place", ""))
            for key in openings
        ])
        rounds = {r["round"]: r for r in episode.get("rounds", [])}
        for file in episode_dir.glob("narrator-first-contact-r*-input.txt"):
            match = re.fullmatch(r"narrator-first-contact-r(\d+)-input\.txt", file.name)
            if match:
                rounds.setdefault(int(match[1]), {})
        for rnum, round_data in sorted(rounds.items()):
            entries = []
            first = self.first_contact(episode_dir, rnum, round_data)
            if first:
                entries.append(first)
            for key, reply in round_data.get("resident_replies", {}).items():
                entries.append(self.resident(
                    f"round-{rnum}-{key}", key, f"round-{rnum}", self.person(key), "Resident turns", reply,
                ))
            if "judgments" in round_data:
                entries.append(self.add(
                    f"judge-{rnum}", "Narrator judgment", "Narrator output", "Narrator",
                    round_data["judgments"], input_record(),
                ))
            if round_data.get("roll_lines") or round_data.get("happening_turns"):
                entries.append(self.add(
                    f"dice-{rnum}", "Dice rolls and happening turns", "Mechanics", "Story engine",
                    {"rolls": round_data.get("roll_lines", []), "happening_turns": round_data.get("happening_turns", {})},
                    browse=False,
                ))
            for exchange in round_data.get("exchanges", []):
                entries.append(self.exchange(exchange, rnum))
            if "resolved" in round_data:
                entries.append(self.add(
                    f"resolve-{rnum}", "What happened in the room", "Narrator output", "Narrator",
                    round_data["resolved"], input_record(), note="Saved resolution",
                ))
            self.phase(f"round-{rnum}", f"Round {rnum}", entries)
        self.phase("journals", "Journals", [
            self.resident(f"journal-{key}", key, "journal", f"{self.person(key)}'s journal",
                          "Journal entries", self.residents[key]["journal"])
            for key in active if self.residents[key].get("journal") is not None
        ])
        chronicler_dir = episode_dir / "chronicler"
        self.phase("continuity", "Chroniclers", self.chroniclers(chronicler_dir))
        self.phase("storyteller", "Storyteller", self.storyteller(chronicler_dir))
        upstream = []
        currents = read_json(root / "currents/day-on-venus.json")
        if currents is not None:
            # Pilot 7 on: the shape call's input (step 2's first call); older pilots: model-input.txt.
            saved = read_text(root / "currents/1-shape-input.txt") or read_text(root / "currents/model-input.txt")
            upstream.append(self.add("currents", "Currents reading", "Currents", "Currents",
                                     currents, input_record(saved, sections=prompt_sections(saved))))
        transcript = read_text(episode_dir / "EPISODE-TRANSCRIPT.md")
        if transcript:
            self.add("transcript", "Full chronological transcript", "Episode transcripts", "Episode",
                     tags=("Narrator", *(self.person(key) for key in active)))
            upstream.append(self.add(
                "original", "Original author-labelled transcript", "Archive", "Episode",
                note="The original archive includes dice rolls, code steps, and saved structured responses.",
                browse=False,
            ))
        self.phase("archive", "Archive and upstream material", upstream)
        return {
            "id": root.name, "number": self.number, "partial": self.partial,
            "cast": [self.person(key) for key in active], "sections": self.sections,
            "entries": self.entries, "original": transcript, "failure": self.failure,
        }


def load_pilot(root: Path) -> list[dict]:
    manifest = read_json(root / "pilot.json") or {}
    failures = {Path(attempt["folder"]).name: attempt.get("error", "") for attempt in manifest.get("failed_attempts", [])}
    memory_dir = root / "world/story/memories"
    memories = {}
    for path in sorted(memory_dir.glob("episode-*.jsonl")):
        for line in read_text(path).splitlines():
            if line.strip():
                record = json.loads(line)
                memories[record["id"]] = record
    runs = []
    for folder in sorted((root / "runs").iterdir()):
        match = RUN_NAME.match(folder.name)
        if folder.is_dir() and match:
            number = int(match[2])
            partial = bool(match[1]) or not (folder / "episode/episode.json").is_file()
            runs.append(PilotRun(folder, number, partial, memories, failures.get(folder.name, "")).collect())
    return sorted(runs, key=lambda run: (run["number"], run["partial"], run["id"]))


def review_data(runs: list[dict], pilot: str = "") -> str:
    """Store repeated prompts and conversation messages once in the portable HTML."""
    texts = {}
    for run in runs:
        for entry in run["entries"].values():
            if not entry["input"]:
                continue
            for group in ("options", "sources", "sections", "history"):
                for item in entry["input"][group]:
                    index = texts.setdefault(item["text"], len(texts))
                    item["text"] = index
    data = {"runs": runs, "texts": list(texts), "pilot": pilot}
    # A literal closing script tag in a saved model message must stay inside the data element.
    return json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")


def write_atomic(path: Path, content: str) -> None:
    pending = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, suffix=".tmp", delete=False) as stream:
            pending = Path(stream.name)
            stream.write(content)
        pending.replace(path)
    finally:
        if pending is not None:
            pending.unlink(missing_ok=True)


def serve_review(html: str, port: int, open_browser: bool, notes_path: Path, entries: dict) -> None:
    body = html.encode("utf-8")
    notes_lock = Lock()

    class ReviewHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            if not self.local_request():
                return
            if self.path == "/notes":
                try:
                    with notes_lock:
                        notes = read_json(notes_path) or {}
                except (OSError, ValueError):
                    self.send_error(500, "Notes could not be read.")
                    return
                self.send_json(200, notes)
            else:
                self.send_review()

        def do_HEAD(self):
            if self.local_request():
                self.send_review()

        def do_PUT(self):
            if not self.local_request():
                return
            if self.path != "/notes":
                self.send_error(404)
                return
            try:
                size = int(self.headers.get("Content-Length", 0))
                if not 0 < size <= 512_000 or self.headers.get_content_type() != "application/json":
                    raise ValueError
                data = json.loads(self.rfile.read(size))
                run, entry, previous, text = (data[key] for key in ("run", "entry", "previous", "text"))
                if not all(isinstance(value, str) for value in (run, entry, previous, text)):
                    raise ValueError
                if run not in entries or entry not in entries[run] or len(text) > 20_000:
                    raise ValueError
            except (KeyError, TypeError, ValueError):
                self.send_error(400, "Invalid note.")
                return
            try:
                with notes_lock:
                    notes = read_json(notes_path) or {}
                    episode = notes.setdefault(run, {})
                    current = episode.get(entry, "")
                    if previous != current and text != current:
                        status = 409
                    else:
                        if text:
                            episode[entry] = text
                        else:
                            episode.pop(entry, None)
                        if not episode:
                            notes.pop(run, None)
                        write_atomic(notes_path, json.dumps(notes, ensure_ascii=False, indent=2) + "\n")
                        current, status = text, 200
            except (OSError, ValueError):
                self.send_error(500, "Notes could not be saved.")
                return
            self.send_json(status, {"text": current})

        def local_request(self):
            port = self.server.server_port
            hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
            host = self.headers.get("Host")
            origin = self.headers.get("Origin")
            if host not in hosts or (origin is not None and origin != f"http://{host}"):
                self.send_error(400)
                return False
            return True

        def send_json(self, status, payload):
            self.send_content(status, "application/json", json.dumps(payload).encode("utf-8"))

        def send_review(self):
            if self.path not in ("/", "/review.html"):
                self.send_error(404)
                return
            self.send_content(200, "text/html; charset=utf-8", body)

        def send_content(self, status, content_type, content):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(content)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Cross-Origin-Resource-Policy", "same-origin")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(content)

    with ThreadingHTTPServer(("127.0.0.1", port), ReviewHandler) as server:
        url = f"http://127.0.0.1:{server.server_port}/"
        print(url, flush=True)
        if open_browser and not webbrowser.open(url):
            print("Could not launch the default browser. Open the URL shown above.", file=sys.stderr)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pilot", type=Path, default=MACHINERY / "private/pilot/pilot5")
    parser.add_argument("--open", action="store_true", help="Open the reader in the default browser.")
    parser.add_argument("--serve", type=int, metavar="PORT", nargs="?", const=8765,
                        help="Serve only the reader on this computer (default port: 8765).")
    args = parser.parse_args(argv)
    root = args.pilot.resolve()
    if not (root / "pilot.json").is_file() or not (root / "runs").is_dir():
        parser.error(f"No pilot archive at {root}")
    runs = load_pilot(root)
    if not runs:
        parser.error(f"No saved episode runs at {root}")
    output = root / "review.html"
    html = read_text(TEMPLATE).replace("/* REVIEW_DATA */", review_data(runs, root.name), 1)
    write_atomic(output, html)
    if args.serve is not None:
        entries = {run["id"]: {"episode", *run["entries"]} for run in runs}
        serve_review(html, args.serve, args.open, root / "review-notes.json", entries)
        return 0
    print(output)
    if args.open and not webbrowser.open(output.as_uri()):
        print("Could not launch the default browser. Open the HTML file shown above.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

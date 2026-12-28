"""Does the Human's real day show through? (briefs 40 and 41.) This replaced matching the day's words
in the cards and the Diviner's text.

After the Diviner writes, a model reads one piece of the finished text at a time beside the day's items and
answers whether someone who knew the day could point to a real event in it. One call per piece, never one
question per day item: Gemma fills every box it is given, and would find each item a match.

When a piece shows the day, the Diviner is asked once for its reply again. It is given only its own piece,
never the day or the reason. Code takes the reshaped piece and keeps everything else from the first reply,
then has the changed pieces read once more. Every reading is saved in shows-through.json, which holds the
day beside the story: it stays with the run's private files and no later step may read it.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any, Callable

PROMPT = Path(__file__).resolve().parent.parent / "prompts" / "roles" / "shows-through.md"
RECORD_FILE = "shows-through.json"
TEMPERATURE = 0.2

LINES = ("first_noticed", "episode_weave", "venus_message", "sky_and_weather")
WEAVE = "episode_weave"
# What the dice, the map and the carry logic settled for a happening: a reshaped one keeps these.
SETTLED = ("kind", "where", "how_it_moves", "carries")

SCHEMA = {
    "type": "object",
    "properties": {
        "what_happens": {"type": "string"},
        "would_be_recognised": {"type": "boolean"},
        "nearest_item": {"anyOf": [{"type": "integer"}, {"type": "null"}]},
        "what_shows": {"anyOf": [{"type": "string"}, {"type": "null"}]},
    },
    "required": ["what_happens", "would_be_recognised", "nearest_item", "what_shows"],
    "additionalProperties": False,
}

Key = Any  # a name from LINES, or a happening's index


def block_text() -> dict:
    import venus_context as vctx
    return vctx.load_block_text()["shows_through"]


def pieces(reply: dict) -> dict[Key, str]:
    """The prose of each piece of a Diviner reply: one per happening, then one per single line."""
    out: dict[Key, str] = {}
    for i, happening in enumerate(reply.get("happenings") or []):
        prose = []
        for key, value in happening.items():
            if key == "how_it_can_be_sensed":
                prose += [str(s.get(k)) for s in value or [] if isinstance(s, dict) for k in ("what", "edge") if s.get(k)]
            elif key not in SETTLED and isinstance(value, str) and value.strip():
                prose.append(value.strip())
        out[i] = "\n".join(prose)
    out.update({key: reply[key].strip() for key in LINES if isinstance(reply.get(key), str)})
    return {key: text for key, text in out.items() if text}


def day_items(packet: dict | None) -> list[str]:
    """The day's items as numbered lines. Times and record references say nothing about what happened."""
    return [f"{n}. " + " — ".join(str(item[k]).strip() for k in ("where", "text") if item.get(k))
            for n, item in enumerate((packet or {}).get("items") or [], 1)]


def messages_for(piece: str, items: list[str], text: dict | None = None) -> list[dict]:
    text = text or block_text()
    return [{"role": "system", "content": PROMPT.read_text(encoding="utf-8").strip()},
            {"role": "user", "content": "\n\n".join([text["user_intro"], text["piece_heading"], piece,
                                                     text["day_heading"], "\n".join(items)])}]


def _parsed(response: dict) -> dict | None:
    try:
        reply = json.loads((response.get("message") or {}).get("content") or "")
    except ValueError:
        return None
    return reply if isinstance(reply, dict) else None


def read_piece(piece: str, items: list[str], caller: Callable, text: dict | None = None) -> dict | None:
    """The reading of one piece, asked for once more if unusable; None when both are."""
    for _ in range(2):
        reply = _parsed(caller(messages_for(piece, items, text), SCHEMA))
        if reply and isinstance(reply.get("would_be_recognised"), bool):
            return reply
    return None


def part_schema(schema: dict, flagged: list[Key]) -> dict:
    """The Diviner's form with only the flagged pieces in it: those happenings, in order, without what is settled about
    them, those lines, and the weave when a happening is among them."""
    fields, numbers = schema["properties"], [key for key in flagged if isinstance(key, int)]
    out = {key: fields[key] for key in flagged if key in fields}
    if numbers:
        item = fields["happenings"]["items"]
        out["happenings"] = {**fields["happenings"], "minItems": len(numbers), "maxItems": len(numbers), "items": {
            **item, "properties": {k: v for k, v in item["properties"].items() if k not in SETTLED},
            "required": [k for k in item.get("required", []) if k not in SETTLED]}}
        out[WEAVE] = fields[WEAVE]
    return {**schema, "properties": out, "required": list(out)}


def _spliced(first: dict, again: dict, flagged: list[Key]) -> tuple[dict, list[Key]]:
    """The first reply with only the flagged pieces taken from the second, and which pieces changed."""
    out, changed = copy.deepcopy(first), []
    old, new = first.get("happenings") or [], again.get("happenings") or []
    numbers = [key for key in flagged if isinstance(key, int)]
    for key in flagged:
        if isinstance(key, int):
            if len(new) == len(numbers) and isinstance(mended := new[numbers.index(key)], dict):
                out["happenings"][key] = {k: v if k in SETTLED else mended.get(k, v) for k, v in old[key].items()}
        elif isinstance(again.get(key), str) and again[key].strip():
            out[key] = again[key]
    if any(isinstance(key, int) for key in flagged) and isinstance(again.get(WEAVE), str) and again[WEAVE].strip():
        out[WEAVE] = again[WEAVE]  # the weave speaks of the happenings
    before = pieces(first)
    changed = [key for key, text in pieces(out).items() if before.get(key) != text]
    return out, changed


def read_and_reshape(reply: dict, packet: dict | None, *, messages: list[dict], reader: Callable, diviner: Callable,
                     schema: dict, out: Path | None = None) -> tuple[dict, dict]:
    """(the reply to use, the record). `reader(messages, schema)` reads; `diviner(messages, schema)` asks the Diviner again,
    for only the pieces that show. `schema` is the form the reply was written in."""
    items = day_items(packet)
    record: dict[str, Any] = {"outcome": "nothing_to_read", "readings": []}
    if items:
        text = block_text()

        def read(keys: dict[Key, str], stage: str) -> list[Key]:
            shows = []
            for key, piece in keys.items():
                reading = read_piece(piece, items, reader, text)
                record["readings"].append({"piece": key, "stage": stage, "text": piece, "reading": reading})
                if reading and reading["would_be_recognised"]:
                    shows.append(key)
            return shows

        first = pieces(reply)
        flagged = read(first, "first")
        record["outcome"] = "clear"
        if flagged:
            retry = text["diviner_part"].replace("{pieces}", "\n\n".join(f'"{first[key]}"' for key in flagged))
            again = _parsed(diviner(messages + [{"role": "assistant", "content": json.dumps(reply, ensure_ascii=False)},
                                                {"role": "user", "content": retry}], part_schema(schema, flagged)))
            reply, changed = _spliced(reply, again, flagged) if again else (reply, [])
            left = [key for key in flagged if key not in changed]
            left += read({key: piece for key, piece in pieces(reply).items() if key in changed}, "reshaped")
            record.update(flagged=flagged, changed=changed, still_showing=left,
                          outcome="still_showing" if left else "clear_after_reshaping")
        if any(r["reading"] is None for r in record["readings"]):
            record["unread"] = [r["piece"] for r in record["readings"] if r["reading"] is None]
    if out is not None:
        (Path(out) / RECORD_FILE).write_text(json.dumps(record, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    if record["outcome"] not in ("clear", "nothing_to_read") or record.get("unread"):
        print(f"  [The day showing through] {record['outcome']}; flagged {record.get('flagged', [])}, unread {record.get('unread', [])}")
    return reply, record

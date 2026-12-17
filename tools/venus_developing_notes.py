"""Private, resident-scoped developing notes for the growth Chronicler.

The caller supplies only one resident's ledger collection. All functions are pure apart
from an optional embedder's own cache. No notes are written to resident-visible state.
"""
from __future__ import annotations

import base64
import copy
import hashlib
import json
import re
from typing import Any, Iterable

import venus_memory as memory

# Fields a new note may tag. `world_knowledge` no longer uses developing notes
# (tuning plan D-ii.5); notes already tagged with it stay readable and usable.
FIELDS = frozenset({"emergent_traits", "relationship_updates"})
OPERATIONS = ("start", "append_experience", "set_status")
STATUSES = ("active", "quiet")
PAGE_SIZE = 5
PREVIEW_LENGTH = 240


def _experience_schema() -> dict:
    return {"type": "object", "properties": {"episode_id": {"type": "string"}, "experience": {"type": "string"}},
            "required": ["episode_id", "experience"], "additionalProperties": False}


def edit_schema() -> dict:
    """Schema for the three note operations: start, append_experience and set_status."""
    fields = {"type": "array", "items": {"type": "string", "enum": sorted(FIELDS)}, "minItems": 1, "uniqueItems": True}
    residents = {"type": "array", "items": {"type": "string"}, "uniqueItems": True}
    experiences = {"type": "array", "items": _experience_schema(), "minItems": 1}
    start = {"type": "object", "properties": {"text": {"type": "string"}, "related_fields": fields,
                                              "related_residents": residents, "experiences_append": experiences},
             "required": ["text", "related_fields", "related_residents", "experiences_append"],
             "additionalProperties": False}
    append = {"type": "object", "properties": {"id": {"type": "string"}, "experiences_append": experiences,
                                               "related_fields": fields, "related_residents": residents},
              "required": ["id", "experiences_append"], "additionalProperties": False}
    status = {"type": "object", "properties": {"id": {"type": "string"}, "status": {"type": "string", "enum": list(STATUSES)}},
              "required": ["id", "status"], "additionalProperties": False}
    return {"type": "object", "properties": {"start": {"type": "array", "items": start},
                                                "append_experience": {"type": "array", "items": append},
                                                "set_status": {"type": "array", "items": status}},
            "required": list(OPERATIONS), "additionalProperties": False}


def search_schema() -> dict:
    """Three disjoint request shapes, all within one array."""
    query = {"type": "object", "properties": {"query": {"type": "string"},
              "cursor": {"anyOf": [{"type": "string"}, {"type": "null"}]}},
             "required": ["query", "cursor"], "additionalProperties": False}
    direct = {"type": "object", "properties": {"id": {"type": "string"}},
              "required": ["id"], "additionalProperties": False}
    recall = {"type": "object", "properties": {"recall_cursor": {"type": "string"}},
              "required": ["recall_cursor"], "additionalProperties": False}
    return {"type": "array", "items": {"anyOf": [query, direct, recall]}}


def _check_text(value: Any, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a nonempty string")
    return value.strip()


def _check_fields(fields: Any) -> list[str]:
    if not isinstance(fields, list) or not fields or any(not isinstance(x, str) or x not in FIELDS for x in fields) or len(set(fields)) != len(fields):
        raise ValueError(f"related_fields must be a nonempty distinct list chosen from {sorted(FIELDS)}")
    return list(fields)


def _check_residents(residents: Any, eligible: set[str]) -> list[str]:
    if not isinstance(residents, list) or any(not isinstance(x, str) or x not in eligible for x in residents) or len(set(residents)) != len(residents):
        raise ValueError("related_residents must contain distinct eligible resident slugs")
    return list(residents)


def _check_pairing(fields: list[str], residents: list[str]) -> None:
    if "relationship_updates" in fields and not residents:
        raise ValueError("relationship notes require at least one related resident")
    if residents and "relationship_updates" not in fields:
        raise ValueError("related_residents must be [] unless related_fields lists relationship_updates")


def _check_experiences(items: Any, allowed: set[str]) -> list[dict]:
    if not isinstance(items, list) or not items:
        raise ValueError("experiences_append must be a nonempty list")
    clean = []
    for item in items:
        if not isinstance(item, dict) or set(item) != {"episode_id", "experience"}:
            raise ValueError("each experience requires episode_id and experience")
        ep = _check_text(item["episode_id"], "episode_id")
        if ep not in allowed:
            raise ValueError(f"episode_id {ep!r} was not supplied to this resident")
        clean.append({"episode_id": ep, "experience": _check_text(item["experience"], "experience")})
    return clean


def _union(old: Any, new: list[str]) -> list[str]:
    kept = [x for x in old if isinstance(x, str)] if isinstance(old, list) else []
    return kept + [x for x in new if x not in kept]


def apply_edits(notes: list[dict], edits: dict, *, allowed_episodes: set[str],
                eligible_residents: set[str], visible_quiet_ids: set[str]) -> list[dict]:
    """Apply one complete draft of note operations to a copy of the original collection.

    ``start`` adds a note with the next code-assigned ID. ``append_experience`` adds
    experiences (and may extend related tags) without changing a note's text.
    ``set_status`` quiets or reactivates a note. A quiet note must already have been
    read in full (``visible_quiet_ids``), not just matched by a preview. Repeated
    append_experience items on one note are merged in order; one note takes at most
    one set_status per draft.
    Notes tagged ``world_knowledge`` before D-ii.5 keep that tag and stay usable.
    """
    if not isinstance(notes, list) or not isinstance(edits, dict) or set(edits) != set(OPERATIONS):
        raise ValueError("developing_notes requires start, append_experience and set_status arrays")
    if any(not isinstance(edits[op], list) for op in OPERATIONS):
        raise ValueError("developing_notes requires start, append_experience and set_status arrays")
    result = copy.deepcopy(notes)
    by_id = {}
    for note in result:
        if not isinstance(note, dict) or not isinstance(note.get("id"), str) or note["id"] in by_id:
            raise ValueError("stored note has a missing or duplicate ID")
        by_id[note["id"]] = note

    def target(change: Any, operation: str, keys: set[str], seen: set[str] | None) -> dict:
        if not isinstance(change, dict) or not set(change) <= keys or "id" not in change:
            raise ValueError(f"invalid developing_notes.{operation} item")
        ident = _check_text(change.get("id"), "note id")
        if ident not in by_id:
            shown = sorted(n for n, item in by_id.items() if item.get("status") == "active" or n in visible_quiet_ids)
            raise ValueError(f"developing_notes.{operation}: note ID {ident!r} is not one of this resident's notes; "
                             f"the note IDs supplied so far are {shown}.")
        if seen is not None and ident in seen:
            raise ValueError(f"developing note ID {ident!r} appears more than once in {operation}")
        if seen is not None:
            seen.add(ident)
        note = by_id[ident]
        if note.get("status") == "quiet" and ident not in visible_quiet_ids:
            raise ValueError(f"quiet note {ident!r} must be read in full with search_quiet_notes before {operation}")
        return note

    # Repeated append_experience items on one note are merged in order.
    for change in edits["append_experience"]:
        note = target(change, "append_experience", {"id", "experiences_append", "related_fields", "related_residents"}, None)
        additions = _check_experiences(change.get("experiences_append"), allowed_episodes)
        if not isinstance(note.get("experiences"), list):
            raise ValueError("stored note has invalid experiences")
        if "related_fields" in change or "related_residents" in change:
            fields = _union(note.get("related_fields"), _check_fields(change["related_fields"])) if "related_fields" in change else list(note.get("related_fields") or [])
            residents = _union(note.get("related_residents"), _check_residents(change["related_residents"], eligible_residents)) if "related_residents" in change else list(note.get("related_residents") or [])
            if "relationship_updates" in fields and not residents:
                raise ValueError("relationship notes require at least one related resident")
            # Only the residents named now must pair with relationship_updates, so an
            # older note whose tags predate this rule can still be extended.
            if change.get("related_residents") and "relationship_updates" not in fields:
                raise ValueError("related_residents must be [] unless related_fields lists relationship_updates")
            note["related_fields"], note["related_residents"] = fields, residents
        note["experiences"].extend(additions)
    statused: set[str] = set()
    for change in edits["set_status"]:
        note = target(change, "set_status", {"id", "status"}, statused)
        if change.get("status") not in STATUSES:
            raise ValueError("set_status requires id and a status of active or quiet")
        if note.get("status") == change["status"]:
            raise ValueError(f"developing note {note['id']!r} is already {change['status']}")
        note["status"] = change["status"]
    number = max((int(m.group(1)) for ident in by_id if (m := re.fullmatch(r"note-(\d+)", ident))), default=0)
    for addition in edits["start"]:
        if not isinstance(addition, dict) or set(addition) != {"text", "related_fields", "related_residents", "experiences_append"}:
            raise ValueError("start requires text, related_fields, related_residents and experiences_append")
        text = _check_text(addition["text"], "note text")
        fields = _check_fields(addition["related_fields"])
        residents = _check_residents(addition["related_residents"], eligible_residents)
        _check_pairing(fields, residents)
        experiences = _check_experiences(addition["experiences_append"], allowed_episodes)
        number += 1
        result.append({"id": f"note-{number:03d}", "status": "active", "text": text,
                       "related_fields": fields, "related_residents": residents, "experiences": experiences})
    return result


def active_notes(notes: list[dict]) -> list[dict]:
    return copy.deepcopy([n for n in notes if n.get("status") == "active"])


def soft_guides(notes: list[dict]) -> dict:
    active = active_notes(notes)
    traits = sum("emergent_traits" in n.get("related_fields", []) for n in active)
    relationships: dict[str, int] = {}
    for note in active:
        if "relationship_updates" in note.get("related_fields", []):
            for resident in note.get("related_residents", []):
                relationships[resident] = relationships.get(resident, 0) + 1
    return {"emergent_traits": {"count": traits, "guide": 8},
            "relationships": {who: {"count": count, "guide": 3} for who, count in sorted(relationships.items())}}


def _fingerprint(notes: list[dict]) -> str:
    return hashlib.sha256(json.dumps(notes, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def _cursor(resident: str, mode: str, key: str, offset: int, snapshot: str) -> str:
    raw = json.dumps({"r": resident, "m": mode, "k": key, "o": offset, "s": snapshot}, separators=(",", ":"), sort_keys=True).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def _offset(cursor: str | None, resident: str, mode: str, key: str, snapshot: str) -> int:
    if cursor is None:
        return 0
    try:
        obj = json.loads(base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4)))
        if set(obj) != {"r", "m", "k", "o", "s"} or obj["r"] != resident or obj["m"] != mode or obj["k"] != key or obj["s"] != snapshot or type(obj["o"]) is not int or obj["o"] < 0:
            raise ValueError
        return obj["o"]
    except (ValueError, TypeError, KeyError, UnicodeDecodeError) as exc:
        raise ValueError("invalid, stale or mismatched quiet-note cursor") from exc


def _page(items: list[dict], *, resident: str, mode: str, key: str, snapshot: str,
          cursor: str | None, page_size: int) -> tuple[list[dict], str | None]:
    if type(page_size) is not int or page_size < 1:
        raise ValueError("page_size must be positive")
    offset = _offset(cursor, resident, mode, key, snapshot)
    if cursor is not None and offset >= len(items):
        raise ValueError("quiet-note cursor is past the end")
    end = offset + page_size
    return copy.deepcopy(items[offset:end]), _cursor(resident, mode, key, end, snapshot) if end < len(items) else None


def recall_matches(notes: list[dict], *, resident: str, recalled_episode_ids: Iterable[str],
                   cursor: str | None = None, page_size: int = PAGE_SIZE) -> dict:
    """Compact previews linked to recalled episodes; caller has already scoped notes."""
    episodes = sorted(set(recalled_episode_ids))
    key = json.dumps(episodes, separators=(",", ":"))
    quiet = sorted((n for n in notes if n.get("status") == "quiet"), key=lambda n: n["id"])
    matched = []
    for note in quiet:
        ids = sorted({e.get("episode_id") for e in note.get("experiences", []) if isinstance(e, dict) and isinstance(e.get("episode_id"), str)})
        if not set(ids).intersection(episodes):
            continue
        value = str(note.get("text", ""))
        matched.append({"id": note["id"], "preview": value[:PREVIEW_LENGTH],
                        "related_fields": note.get("related_fields", []), "related_residents": note.get("related_residents", []),
                        "episode_ids": ids, "matched_by": ["recalled_episode"], "truncated": len(value) > PREVIEW_LENGTH})
    items, next_cursor = _page(matched, resident=resident, mode="recall", key=key,
                               snapshot=_fingerprint(quiet), cursor=cursor, page_size=page_size)
    return {"quiet_note_matches": items, "next_cursor": next_cursor}


def _search_text(note: dict) -> str:
    return "\n".join([str(note.get("text", "")), *[str(e.get("experience", "")) for e in note.get("experiences", []) if isinstance(e, dict)]])


def search_quiet(notes: list[dict], requests: list[dict], *, resident: str,
                 recalled_episode_ids: Iterable[str], visible_note_ids: set[str],
                 embedder: Any = None, page_size: int = PAGE_SIZE) -> list[dict]:
    """Retrieve full quiet notes by semantic query or supplied ID, or page recall previews.

    `visible_note_ids` holds IDs actually supplied in active notes or earlier previews/results;
    the caller updates it after each result. No full note is truncated.
    """
    if not isinstance(requests, list):
        raise ValueError("search_quiet_notes must be a list")
    quiet = sorted((n for n in notes if n.get("status") == "quiet"), key=lambda n: n["id"])
    fingerprint = _fingerprint(quiet)
    results = []
    for request in requests:
        if not isinstance(request, dict):
            raise ValueError("quiet-note request must be an object")
        if set(request) == {"id"}:
            ident = _check_text(request["id"], "quiet note ID")
            matches = [n for n in quiet if n["id"] == ident]
            if ident not in visible_note_ids or not matches:
                raise ValueError("quiet note ID is unavailable to this resident")
            results.append({"id": ident, "notes": copy.deepcopy(matches), "next_cursor": None, "mode": "id"})
        elif set(request) == {"recall_cursor"}:
            cur = _check_text(request["recall_cursor"], "recall_cursor")
            results.append({"mode": "recalled_episode", **recall_matches(notes, resident=resident, recalled_episode_ids=recalled_episode_ids, cursor=cur, page_size=page_size)})
        elif set(request) == {"query", "cursor"}:
            query = _check_text(request["query"], "query")
            cursor = request["cursor"]
            if cursor is not None and not isinstance(cursor, str):
                raise ValueError("query cursor must be a string or null")
            texts = [_search_text(n) for n in quiet]
            lexical = memory._bm25_scores(memory.tokenize(query), [memory.tokenize(t) for t in texts])
            semantic = [0.0] * len(quiet)
            mode = "lexical_only"
            if embedder is not None and texts:
                try:
                    qvec = embedder.embed([query], use_cache=False)[0]
                    vectors = embedder.embed(texts, use_cache=True)
                    if len(vectors) != len(texts):
                        raise ValueError("invalid embedding count")
                    semantic = [memory.cosine_similarity(qvec, v) for v in vectors]
                    mode = "hybrid_embeddings"
                except (RuntimeError, ValueError, OSError, IndexError, TypeError):
                    mode = "lexical_only"
            scores = [(0.8 * sem + 0.2 * lex if mode == "hybrid_embeddings" else lex, n)
                      for n, sem, lex in zip(quiet, semantic, lexical)]
            scores = [(score, n) for score, n in scores if score > 0]
            scores.sort(key=lambda pair: (-pair[0], pair[1]["id"]))
            ordered = [n for _, n in scores]
            # A cursor is not portable across a change in search mode or ranking.
            key = json.dumps({"query": query, "mode": mode, "ids": [n["id"] for n in ordered]}, sort_keys=True)
            items, nxt = _page(ordered, resident=resident, mode="query", key=key,
                               snapshot=fingerprint, cursor=cursor, page_size=page_size)
            results.append({"query": query, "notes": items, "next_cursor": nxt, "mode": mode})
        else:
            raise ValueError("quiet-note request must contain query/cursor, id or recall_cursor")
    return results

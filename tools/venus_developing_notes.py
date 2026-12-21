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
from venus_numbered_targets import reply_item
from venus_growth_contract import TRAIT_MIN_EPISODES

# Fields a new note may tag. `world_knowledge` no longer uses developing notes
# (tuning plan D-ii.5); notes already tagged with it stay readable and usable.
PROMOTION_FIELDS = {"emergent_traits": "emergent_traits", "world_hunch": "world_knowledge"}
FIELDS = frozenset((*PROMOTION_FIELDS, "relationship_updates"))
MIXED_PROMOTION_TAGS = "never combine `emergent_traits` and `world_hunch` on the same note"
OPERATIONS = ("append_experience", "start", "promote", "set_status")
# A reply saved before `promote` existed has only these three.
LEGACY_OPERATIONS = ("start", "append_experience", "set_status")
STATUSES = ("active", "quiet")
PAGE_SIZE = 5
# Added to an unknown-ID append_experience error when the same draft starts a note.
STARTED_NOTE_FACT = (" A note started in this reply has no ID until code assigns one after the reply, so no item in the "
                     "reply can name it: a started note takes all of tonight's experiences in its own start item's "
                     "experiences_append list. append_experience targets only note IDs listed under the supplied active "
                     "notes, or quiet notes read in full with search_quiet_notes.")
PREVIEW_LENGTH = 240


def _experience_schema() -> dict:
    return {"type": "object", "properties": {"episode_id": {"type": "string"}, "experience": {"type": "string"}},
            "required": ["episode_id", "experience"], "additionalProperties": False}


def edit_schema() -> dict:
    """Schema for the note operations, in reply order: promote, append_experience, start and set_status."""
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
    promote = {"type": "object", "properties": {"id": {"type": "string"}, "text": {"type": "string"}},
               "required": ["id", "text"], "additionalProperties": False}
    # `promote` is written first, so a ready note's whole trail is weighed before tonight's moments.
    # Code still applies append_experience before promote (see apply_edits_with_promotions).
    properties = {"promote": {"type": "array", "items": promote},
                  "append_experience": {"type": "array", "items": append},
                  "start": {"type": "array", "items": start},
                  "set_status": {"type": "array", "items": status}}
    return {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}


def distinct_episodes(note: dict) -> list[str]:
    """The distinct episode IDs a note's experiences cite, sorted."""
    return sorted({e["episode_id"] for e in note.get("experiences") or []
                   if isinstance(e, dict) and isinstance(e.get("episode_id"), str)})


def promotion_field(fields: list[str]) -> str | None:
    matches = PROMOTION_FIELDS.keys() & set(fields)
    return PROMOTION_FIELDS[next(iter(matches))] if len(matches) == 1 else None


def _check_promotion_tags(fields: list[str], where: str) -> None:
    if PROMOTION_FIELDS.keys() <= set(fields):
        raise ValueError(f"{where}: {MIXED_PROMOTION_TAGS}")


def ready_count(note: dict) -> int | None:
    """The episode count to show in a ready mark, or None.

    A note is ready to promote when it is active, has one promotable tag, and its
    experiences cite enough distinct episodes.
    """
    if note.get("status") != "active" or not promotion_field(note.get("related_fields") or []):
        return None
    count = len(distinct_episodes(note))
    return count if count >= TRAIT_MIN_EPISODES else None


def with_ready_marks(notes: list[dict], mark: str, world_hunch_mark: str) -> list[dict]:
    """Copies of the notes with ``ready_mark`` (the filled ``mark`` label) right after the ID of each ready note."""
    out = []
    for note in notes:
        count = ready_count(note) if isinstance(note, dict) and "id" in note else None
        if count is None:
            out.append(copy.deepcopy(note))
            continue
        template = world_hunch_mark if promotion_field(note["related_fields"]) == "world_knowledge" else mark
        marked = {"id": note["id"], "ready_mark": template.replace("{count}", str(count))}
        marked.update({key: copy.deepcopy(value) for key, value in note.items() if key not in marked})
        out.append(marked)
    return out


def review_cue(marked_notes: list[dict], cue: str) -> str:
    """``cue`` when a note from ``with_ready_marks`` carries a ready mark, else nothing; readiness is not re-judged."""
    return cue if any(isinstance(note, dict) and "ready_mark" in note for note in marked_notes) else ""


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


def extension_flags(notes: list[dict], edits: Any, met_tonight: set[str] | None):
    """Yield each flagged attempt with its position in append_experience (zero-based)."""
    if not isinstance(edits, dict) or not isinstance(edits.get("append_experience"), list):
        return
    by_id = {note["id"]: note for note in notes if isinstance(note.get("id"), str)}
    no_active = not any(note.get("status") == "active" for note in notes)
    for position, change in enumerate(edits["append_experience"]):
        change = change if isinstance(change, dict) else {}
        ident = change.get("id") if isinstance(change.get("id"), str) else None
        note = by_id.get(ident, {})
        stored = set(note.get("related_residents") or [])
        supplied = change.get("related_residents")
        named = stored | {r for r in supplied if isinstance(r, str)} if isinstance(supplied, list) else stored
        is_bond = "relationship_updates" in (note.get("related_fields") or [])
        added_fields = change.get("related_fields")
        adds_bond = isinstance(added_fields, list) and "relationship_updates" in added_fields
        missing = sorted(named - met_tonight) if (is_bond or adds_bond) and met_tonight is not None else []
        unmet_bond = is_bond and met_tonight is not None and not stored.intersection(met_tonight)
        if no_active or missing or unmet_bond:
            yield position, {
                "note_id": ident, "no_active_notes": no_active, "residents_not_met": missing,
                "unmet_bond": unmet_bond, "experiences": change.get("experiences_append"),
            }


def drop_unmet_extensions(reply: dict, notes: list[dict], met_tonight: set[str] | None,
                          visible_note_ids: set[str]) -> tuple[dict, set[int]]:
    """Leave unknown or unread IDs to normal validation, even on nights with no encounters."""
    edits = reply.get("developing_notes")
    dropped = {i for i, flag in extension_flags(notes, edits, met_tonight)
               if flag["unmet_bond"] and flag["note_id"] in visible_note_ids}
    if not dropped:
        return reply, dropped
    return {**reply, "developing_notes": {**edits, "append_experience": [
        change for i, change in enumerate(edits["append_experience"]) if i not in dropped
    ]}}, dropped


def apply_edits(notes: list[dict], edits: dict, *, allowed_episodes: set[str],
                eligible_residents: set[str], visible_quiet_ids: set[str]) -> list[dict]:
    """Apply one complete draft of note operations to a copy of the original collection.

    ``start`` adds a note with the next code-assigned ID. ``append_experience`` adds
    experiences (and may extend related tags) without changing a note's text.
    ``promote`` turns a ready active note into a standing line (see
    ``apply_edits_with_promotions``) and quiets it. ``set_status`` quiets or
    reactivates a note. A quiet note must already have been read in full
    (``visible_quiet_ids``), not just matched by a preview. Repeated
    append_experience items on one note are merged in order; one note takes at most
    one set_status or one promote per draft, not both.
    Notes tagged ``world_knowledge`` before D-ii.5 keep that tag and stay usable.
    """
    return apply_edits_with_promotions(notes, edits, allowed_episodes=allowed_episodes,
                                       eligible_residents=eligible_residents, visible_quiet_ids=visible_quiet_ids)[0]


def apply_edits_with_promotions(notes: list[dict], edits: dict, *, allowed_episodes: set[str],
                                eligible_residents: set[str], visible_quiet_ids: set[str],
                                soft_adjustments: list[str] | None = None) -> tuple[list[dict], list[dict]]:
    """``apply_edits``, also returning standing lines built by ``promote``.

    Each promoted line includes its target field and ``{"text", "experiences", "note_id"}``: the model's text and
    the note's full experience trail, including this draft's ``append_experience``
    items on that note, which apply first. A note is ready when, after those appends,
    its experiences cite ``TRAIT_MIN_EPISODES`` or more distinct episodes.
    """
    if isinstance(edits, dict) and set(edits) == set(LEGACY_OPERATIONS):
        edits = {**edits, "promote": []}
    if not isinstance(notes, list) or not isinstance(edits, dict) or set(edits) != set(OPERATIONS):
        raise ValueError("developing_notes requires start, append_experience, promote and set_status arrays")
    if any(not isinstance(edits[op], list) for op in OPERATIONS):
        raise ValueError("developing_notes requires start, append_experience, promote and set_status arrays")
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
            message = (f"developing_notes.{operation}: note ID {ident!r} is not one of this resident's notes; "
                       f"the note IDs supplied so far are {shown}.")
            if operation == "append_experience" and edits.get("start"):
                message += STARTED_NOTE_FACT
            raise ValueError(message)
        if seen is not None and ident in seen:
            raise ValueError(f"developing note ID {ident!r} appears more than once in {operation}")
        if seen is not None:
            seen.add(ident)
        note = by_id[ident]
        if note.get("status") == "quiet" and ident not in visible_quiet_ids:
            raise ValueError(f"quiet note {ident!r} must be read in full with search_quiet_notes before {operation}")
        return note

    def paired_residents(fields: list[str], supplied: list[str], where: str, previous: Any = None) -> list[str]:
        if "relationship_updates" in fields:
            residents = _union(previous, supplied)
            if not residents:
                raise ValueError("relationship notes require at least one related resident")
            return residents
        if supplied and soft_adjustments is not None:
            soft_adjustments.append(f"{where}: cleared related_residents {supplied!r} because related_fields omit relationship_updates")
        # Ignore only the newly supplied slugs. Older notes can still carry legacy tags.
        return _union(previous, [])

    # Repeated append_experience items on one note are merged in order.
    for pos, change in enumerate(edits["append_experience"], 1):
        note = target(change, "append_experience", {"id", "experiences_append", "related_fields", "related_residents"}, None)
        additions = _check_experiences(change.get("experiences_append"), allowed_episodes)
        if not isinstance(note.get("experiences"), list):
            raise ValueError("stored note has invalid experiences")
        fields = _union(note.get("related_fields"), _check_fields(change["related_fields"]) if "related_fields" in change else [])
        where = reply_item("developing_notes.append_experience", pos, change)
        _check_promotion_tags(fields, where)
        if "related_fields" in change or "related_residents" in change:
            supplied = _check_residents(change.get("related_residents", []), eligible_residents)
            residents = paired_residents(fields, supplied, where, note.get("related_residents"))
            note["related_fields"], note["related_residents"] = fields, residents
        note["experiences"].extend(additions)
    promoted: list[dict] = []
    promoting: set[str] = set()
    for pos, change in enumerate(edits["promote"], 1):
        if not isinstance(change, dict) or set(change) != {"id", "text"}:
            raise ValueError("developing_notes.promote requires id and text")
        note = target(change, "promote", {"id", "text"}, promoting)
        ident = note["id"]
        if note.get("status") != "active":
            raise ValueError(f"developing_notes.promote: note {ident!r} is quiet; promote applies only to active notes")
        fields = note.get("related_fields") or []
        _check_promotion_tags(fields, reply_item("developing_notes.promote", pos, change))
        field = promotion_field(fields)
        if not field:
            raise ValueError(f"developing_notes.promote: note {ident!r} is tagged {note.get('related_fields')}; "
                             "promote applies only to notes tagged emergent_traits or world_hunch")
        cited = distinct_episodes(note)
        if len(cited) < TRAIT_MIN_EPISODES:
            raise ValueError(f"developing_notes.promote: note {ident!r} cites {len(cited)} distinct episode ID(s) {cited}, "
                             f"counting this reply's append_experience; promote needs {TRAIT_MIN_EPISODES} or more")
        promoted.append({"text": _check_text(change["text"], "promote text"),
                         "experiences": copy.deepcopy(note["experiences"]), "note_id": ident,
                         "field": field})
    statused: set[str] = set()
    for change in edits["set_status"]:
        note = target(change, "set_status", {"id", "status"}, statused)
        if note["id"] in promoting:
            raise ValueError(f"developing_notes.set_status: note {note['id']!r} is promoted in this reply, "
                             "and promote quiets it; one note takes promote or set_status, not both")
        if change.get("status") not in STATUSES:
            raise ValueError("set_status requires id and a status of active or quiet")
        if note.get("status") == change["status"]:
            raise ValueError(f"developing note {note['id']!r} is already {change['status']}")
        note["status"] = change["status"]
    for ident in promoting:
        by_id[ident]["status"] = "quiet"
    number = max((int(m.group(1)) for ident in by_id if (m := re.fullmatch(r"note-(\d+)", ident))), default=0)
    for pos, addition in enumerate(edits["start"], 1):
        if not isinstance(addition, dict) or set(addition) != {"text", "related_fields", "related_residents", "experiences_append"}:
            raise ValueError("start requires text, related_fields, related_residents and experiences_append")
        text = _check_text(addition["text"], "note text")
        fields = _check_fields(addition["related_fields"])
        where = reply_item("developing_notes.start", pos, addition)
        _check_promotion_tags(fields, where)
        residents = paired_residents(fields, _check_residents(addition["related_residents"], eligible_residents), where)
        experiences = _check_experiences(addition["experiences_append"], allowed_episodes)
        number += 1
        result.append({"id": f"note-{number:03d}", "status": "active", "text": text,
                       "related_fields": fields, "related_residents": residents, "experiences": experiences})
    return result, promoted


def active_notes(notes: list[dict]) -> list[dict]:
    return copy.deepcopy([n for n in notes if n.get("status") == "active"])


def soft_guides(notes: list[dict]) -> dict:
    active = active_notes(notes)
    guides = {tag: {"count": sum(tag in note.get("related_fields", []) for note in active), "guide": 8}
              for tag in PROMOTION_FIELDS}
    relationships: dict[str, int] = {}
    for note in active:
        if "relationship_updates" in note.get("related_fields", []):
            for resident in note.get("related_residents", []):
                relationships[resident] = relationships.get(resident, 0) + 1
    return {**guides, "relationships": {who: {"count": count, "guide": 3} for who, count in sorted(relationships.items())}}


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

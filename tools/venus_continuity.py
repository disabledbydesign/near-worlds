"""Small deterministic helpers for episode history and continuity diagnostics."""
from __future__ import annotations

from copy import deepcopy
from typing import Any, Iterable, Mapping, Sequence


def recent_resident_journals(ledger: Mapping[str, Any], resident_id: str, *, limit: int,
                             current: Mapping[str, Any] | None = None,
                             prior_journals: Sequence[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    """Recover a resident's own recent journals from their archive and standing state."""
    by_episode: dict[int, dict[str, Any]] = {}
    records = (((ledger.get("continuity") or {}).get("residents") or {}).get(resident_id) or {}).get("episodes") or []
    for record in records:
        detail = record.get("details") or {}
        journal = detail.get("journal") or {}
        entry = journal.get("entry")
        if isinstance(entry, str) and entry.strip():
            number = int(record.get("episode", 0))
            by_episode[number] = {"episode": number, "place": str(detail.get("ending_place") or "?"),
                                  "entry": entry.strip(), "what_lingers": str(journal.get("what_lingers") or "").strip()}
    state = (ledger.get("residents") or {}).get(resident_id) or {}
    previous = prior_journals if prior_journals is not None else (state.get("recent_journals") or state.get("recent_episodes") or [])
    for record in previous:
        by_episode[int(record.get("episode", 0))] = dict(record)
    if current:
        by_episode[int(current["episode"])] = dict(current)
    return recent_history(list(by_episode.values()), limit=limit)


def render_recent_journals(block_text: Mapping[str, Any], records: Sequence[dict[str, Any]]) -> str:
    """Render journal entries with their paragraph breaks preserved."""
    sr = block_text["state_render"]
    lines = [sr["resident_recent_heading"], ""]
    for rec in records:
        entry = str(rec.get("entry") or rec.get("text") or "").strip()
        if not entry:
            continue
        lingers = str(rec.get("what_lingers") or "").strip()
        template = sr["resident_recent_item"] if lingers else sr["resident_recent_item_no_lingers"]
        values = {"{episode}": str(rec.get("episode", "?")), "{place}": str(rec.get("place") or "the lakeside").strip(),
                  "{entry}": "\n  ".join(entry.splitlines()), "{what_lingers}": "\n  ".join(lingers.splitlines())}
        for key, value in values.items():
            template = template.replace(key, value)
        lines.append(template)
    return "\n".join(lines).strip() if len(lines) > 2 else ""


def recent_history(records: Sequence[dict[str, Any]], *, limit: int = 3) -> list[dict[str, Any]]:
    """Return the latest records in episode order, without modifying their contents."""
    if limit < 0:
        raise ValueError("history limit cannot be negative")
    if not limit:
        return []
    ordered = sorted(records, key=lambda record: int(record["episode"]))
    return deepcopy(ordered[-limit:])


def apply_history_edits(
    current: Sequence[dict[str, Any]],
    *,
    append: Sequence[dict[str, Any]] | None,
    revise: Sequence[dict[str, Any]] | None,
    allowed_evidence: Iterable[Any],
) -> tuple[list[dict[str, Any]], list[str]]:
    """Apply evidence-backed 1-based arc edits, or return the untouched input on error.

    A revision can merge entries using ``replace``. Its evidence is combined with
    the evidence already attached to every replaced entry, without duplicates.
    """
    original = deepcopy(list(current))
    allowed = list(allowed_evidence)
    errors: list[str] = []
    used: set[int] = set()
    revisions: list[tuple[list[int], str, list[Any]]] = []
    additions: list[tuple[str, list[Any]]] = []

    def read_edit(item: Any, label: str) -> tuple[str, list[Any]] | None:
        if not isinstance(item, dict):
            errors.append(f"{label}: expected an object")
            return None
        text = item.get("text")
        evidence = item.get("evidence")
        if not isinstance(text, str) or not text.strip():
            errors.append(f"{label}: text must be a nonempty string")
        if not isinstance(evidence, list) or not evidence:
            errors.append(f"{label}: evidence must be a nonempty list")
            return None
        if any(ref not in allowed for ref in evidence):
            errors.append(f"{label}: evidence contains an unavailable or unauthorized reference")
        if not isinstance(text, str) or not text.strip():
            return None
        return text.strip(), list(evidence)

    for number, item in enumerate(revise or [], 1):
        label = f"revise[{number}]"
        edit = read_edit(item, label)
        targets = item.get("replace") if isinstance(item, dict) else None
        if not isinstance(targets, list) or not targets:
            errors.append(f"{label}: replace must be a nonempty list of 1-based indices")
            continue
        if any(not isinstance(index, int) or isinstance(index, bool) or index < 1 or index > len(original) for index in targets):
            errors.append(f"{label}: replacement index out of range")
            continue
        if len(set(targets)) != len(targets) or used.intersection(targets):
            errors.append(f"{label}: repeated or overlapping replacement indices")
            continue
        used.update(targets)
        if edit is not None:
            revisions.append((sorted(targets), edit[0], edit[1]))

    for number, item in enumerate(append or [], 1):
        edit = read_edit(item, f"append[{number}]")
        if edit is not None:
            additions.append(edit)

    if errors:
        return original, errors

    slots: list[dict[str, Any] | None] = deepcopy(original)
    for targets, text, evidence in revisions:
        sources: list[Any] = []
        for index in targets:
            for ref in original[index - 1].get("evidence", []):
                if ref not in sources:
                    sources.append(ref)
        for ref in evidence:
            if ref not in sources:
                sources.append(ref)
        slots[targets[0] - 1] = {"text": text, "evidence": sources}
        for index in targets[1:]:
            slots[index - 1] = None
    result = [entry for entry in slots if entry is not None]
    for text, evidence in additions:
        unique: list[Any] = []
        for ref in evidence:
            if ref not in unique:
                unique.append(ref)
        result.append({"text": text, "evidence": unique})
    return result, []


def observe_soft_cap(previous: Mapping[str, Any] | None, *, count: int, threshold: int) -> dict[str, int]:
    """Track consecutive observations above a soft cap without changing content."""
    if count < 0 or threshold < 0:
        raise ValueError("count and threshold must be nonnegative")
    previous = previous or {}
    prior_streak = int(previous.get("consecutive_over", 0))
    return {
        "count": count,
        "threshold": threshold,
        "consecutive_over": prior_streak + 1 if count > threshold else 0,
        "peak": max(count, int(previous.get("peak", 0))),
    }

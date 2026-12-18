"""Validation, storage and input rendering for the standing world record."""
from __future__ import annotations

import copy
import math
import re

from venus_memory import OllamaEmbedder, cosine_similarity
import venus_numbered_targets as vtargets


ENTRY_CHECK_STATUSES = ("shown", "not_shown")
# G6: the kind of a world entry decides how long it lasts. Code fades an unseen
# phenomenon; a lasting change stays until an event changes it. An entry stored
# before kinds existed has no kind and is never faded by code.
ENTRY_KINDS = ("lasting_change", "phenomenon")
ENTRY_FIELDS = ("kind", "fade_after_unseen", "text", "where", "experiences")
MAX_DISTINCTION_CHARS = 240
# Straight and curly quote marks compare equal when a quote is checked against
# tonight's slice; nothing else but whitespace is normalised.
_QUOTE_MARKS = str.maketrans({"\u2018": "'", "\u2019": "'", "\u201a": "'", "\u201b": "'", "\u2032": "'",
                              "\u201c": '"', "\u201d": '"', "\u201e": '"', "\u201f": '"', "\u2033": '"'})


def active_world_entries(entries: list[dict]) -> list[dict]:
    return [entry for entry in entries if entry.get("active", True)]


class NearDuplicateEntries:
    """Compare appended text against the original numbered list for this pass."""

    def __init__(self, active: list[dict], embedder: OllamaEmbedder | None, threshold: float,
                 note_threshold: float, retry_text: str) -> None:
        self.active = [(index, entry.get("text", "")) for index, entry in enumerate(active, 1) if entry.get("text")]
        self.embedder = embedder
        self.retry_text = retry_text
        self.vectors: dict[str, list[float]] = {}
        self.report = {
            "status": "not_needed", "threshold": threshold, "note_threshold": note_threshold, "comparisons": [],
        }
        self.threshold = threshold
        self.note_threshold = note_threshold

    def _embed_missing(self, texts: list[str], embedder: OllamaEmbedder) -> None:
        missing = [text for text in dict.fromkeys(texts) if text not in self.vectors]
        if not missing:
            return
        vectors = embedder.embed(missing)
        if len(vectors) != len(missing):
            raise ValueError("Embedding model returned the wrong number of vectors")
        dimension = len(next(iter(self.vectors.values()))) if self.vectors else len(vectors[0])
        if not dimension or any(
            len(vector) != dimension or not all(math.isfinite(value) for value in vector) or not any(vector)
            for vector in vectors
        ):
            raise ValueError("Embedding model returned invalid vectors")
        self.vectors.update(zip(missing, vectors))

    def check(self, appends: list[dict]) -> list[str]:
        if not self.active or not appends or self.report["status"] == "skipped":
            return []
        if self.embedder is None:
            self.report.update(status="skipped", reason="Embeddings disabled for this run")
            return []
        try:
            self._embed_missing([text for _, text in self.active] + [item["text"] for item in appends], self.embedder)
        except Exception as exc:
            self.report.update(status="skipped", reason=str(exc) or type(exc).__name__)
            return []
        self.report["status"] = "checked"
        errors = []
        for item in appends:
            new = item["text"]
            comparisons = [(cosine_similarity(self.vectors[new], self.vectors[text]), index, text)
                           for index, text in self.active]
            best_score, best_index, best_text = max(comparisons, key=lambda comparison: comparison[0])
            proposed = item.get("differs_from") or {}
            distinguished = proposed.get("index") == best_index and bool(proposed.get("difference", "").strip())
            for score, index, text in comparisons:
                if score < self.note_threshold:
                    continue
                attempt = {"new": new, "index": index, "close": text, "cosine": score,
                           "outcome": "noted"}
                if index == best_index and score >= self.threshold:
                    attempt["outcome"] = "distinguished" if distinguished else "retry_required"
                    if distinguished:
                        attempt["difference"] = proposed["difference"]
                if attempt not in self.report["comparisons"]:
                    self.report["comparisons"].append(attempt)
            if best_score >= self.threshold and not distinguished:
                close = f"{best_index}. {best_text}"
                # Gemini brief 12 §4 will supply the retry wording.
                template = self.retry_text or (
                    "The proposed entry {new} is very close in meaning to {close}. Revise that numbered entry "
                    'or set differs_from to {"index": NUMBER, "difference": "one short phrase"} to explain the distinction.'
                )
                errors.append(re.sub(r"\{(new|close)\}", lambda match: {"new": new, "close": close}[match[1]], template))
        return errors


def normalize_quote_text(text: str) -> str:
    """Whitespace runs become one space and curly quotes become straight; case is kept."""
    return re.sub(r"\s+", " ", str(text).translate(_QUOTE_MARKS)).strip()


def quote_in_slice(quote: str, tonight_slice: str) -> bool:
    """Whether a quote appears word for word in tonight's episode slice."""
    needle = normalize_quote_text(quote)
    return bool(needle) and needle in normalize_quote_text(tonight_slice)


_ELLIPSES = ("...", "\u2026")


def _check_label(pos: int, check, entry_texts: list[str] | None) -> str:
    """Name one entry check by its place among the checks sent and the entry it checks."""
    label = f"entry_checks, the {vtargets.ordinal(pos)} item you sent"
    index = check.get("index") if isinstance(check, dict) else None
    if type(index) is int and entry_texts and 1 <= index <= len(entry_texts):
        return f"{label} (index {index}, entry text {vtargets.quote(entry_texts[index - 1])})"
    return f"{label} (index {index!r})" if isinstance(check, dict) and "index" in check else label


def _quote_not_found(label: str, quote: str) -> str:
    """The whole failed quote, and a plain note when it ends with an ellipsis."""
    flat = " ".join(quote.split())
    message = (f'{label}: evidence_quote "{flat}" does not appear word for word in tonight\'s episode slice; '
               "copy the words exactly as they stand there, or mark the entry not_shown with evidence_quote null.")
    tail = next((mark for mark in _ELLIPSES if flat.endswith(mark)), None)
    if tail:
        message += (f' The quote ends with "{tail}", and the episode text has no ellipsis there; '
                    "a quote can stop partway through a sentence without one.")
    return message


def check_entry_checks(checks, active_count: int, tonight_slice: str | None,
                       entry_texts: list[str] | None = None) -> tuple[list[str], list[dict]]:
    """Validate ``entry_checks`` (G5, show the line) and say what each check came to.

    Returns ``(errors, outcomes)``. Each outcome is the check as given plus an
    ``outcome``: ``verified`` (shown, quote found), ``not_shown``, or the reason it
    failed, with that check's ``errors``. Entries left unchecked are allowed.
    ``entry_texts`` (the numbered active entries' texts) lets a message quote the
    entry a check names.
    """
    if not isinstance(checks, list):
        return ["entry_checks: expected a list"], []
    errors: list[str] = []
    outcomes: list[dict] = []
    used: set[int] = set()
    for pos, check in enumerate(checks, 1):
        label = _check_label(pos, check, entry_texts)
        if not isinstance(check, dict):
            message = f"{label}: expected an object"
            errors.append(message)
            outcomes.append({"check": check, "outcome": "invalid", "errors": [message]})
            continue
        index, status, quote = check.get("index"), check.get("status"), check.get("evidence_quote")
        failed = None
        own: list[str] = []
        if type(index) is not int or not 1 <= index <= active_count:
            failed = "unknown_index"
            own.append(f"{label}: index {index!r} is not a numbered active entry"
                       + (f" (1..{active_count})" if active_count else " (there are no numbered active entries)"))
        elif index in used:
            failed = "duplicate_index"
            own.append(f"{label}: entry {index} is checked more than once; give one check per entry")
        else:
            used.add(index)
        if status not in ENTRY_CHECK_STATUSES:
            failed = failed or "invalid_status"
            own.append(f"{label}: status must be one of {list(ENTRY_CHECK_STATUSES)}")
        elif status == "not_shown":
            if quote is not None:
                failed = failed or "not_shown_with_quote"
                own.append(f"{label}: a not_shown check must have evidence_quote null")
        elif not isinstance(quote, str) or not quote.strip():
            failed = failed or "missing_quote"
            own.append(f"{label}: a shown check needs an evidence_quote copied word for word from tonight's episode slice")
        elif tonight_slice is None or not quote_in_slice(quote, tonight_slice):
            failed = failed or "quote_not_found"
            own.append(_quote_not_found(label, quote))
        errors.extend(own)
        outcome = {"index": index, "status": status, "evidence_quote": quote,
                   "outcome": failed or ("verified" if status == "shown" else "not_shown")}
        if own:
            outcome["errors"] = own
        outcomes.append(outcome)
    return errors, outcomes


_EPISODE_NUMBER = re.compile(r"(\d+)$")


def _episode_number(value) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    match = _EPISODE_NUMBER.search(str(value or ""))
    return int(match.group(1)) if match else None


def entry_age_nights(entry: dict, world_episodes: list[dict]) -> int | None:
    """Nights since an entry was last seen, counted in world episodes (G2).

    `world_episodes` is the ledger's ordered world episode list; the episode
    being made comes right after it. The entry's newest `experiences` episode
    is located in that sequence (an ID missing from it is placed by its
    number), and the age is how many world episodes later the current one is:
    1 means last night. An entry citing the current episode counts as 1.
    Returns None when no cited episode can be placed (legacy entries).
    """
    order = {str(record.get("id")): index for index, record in enumerate(world_episodes or [])
             if isinstance(record, dict) and record.get("id")}
    numbers = [_episode_number(record.get("episode", record.get("id"))) if isinstance(record, dict) else None
               for record in world_episodes or []]
    positions = []
    for experience in entry.get("experiences") or []:
        if not isinstance(experience, dict):
            continue
        episode_id = str(experience.get("episode_id") or "")
        if episode_id in order:
            positions.append(order[episode_id])
            continue
        number = _episode_number(episode_id)
        if number is not None:
            positions.append(sum(1 for n in numbers if n is not None and n < number))
    if not positions:
        return None
    return max(1, len(world_episodes or []) - max(positions))


def validate_world_entries_reply(reply: dict, world_entries: list[dict], places, reaches, residents,
                                 authorized_episode_ids, check_story_dates, *, sky_only_phenomenon: str = "") -> list[str]:
    """Validate operations against the original active list and caller-supplied vocabularies."""
    errors = []
    ops = reply.get("world_entries") if isinstance(reply, dict) else None
    if not isinstance(ops, dict):
        return ["world_entries: expected an operations object"]
    vocab = {"place": set(places), "reach": set(reaches), "resident": set(residents), "unknown": {"unknown"}}
    authorized = set(authorized_episode_ids)
    used: dict[int, str] = {}
    count = len(active_world_entries(world_entries))
    for operation in ("append", "revise", "fade"):
        items = ops.get(operation)
        if not isinstance(items, list):
            errors.append(f"world_entries.{operation}: expected a list")
            continue
        for pos, item in enumerate(items, 1):
            label = vtargets.reply_item(f"world_entries.{operation}", pos, item)
            if not isinstance(item, dict):
                errors.append(f"{label}: expected an object")
                continue
            if operation == "revise":
                target_errors = vtargets.check_targets(label, "replace", item.get("replace"), count, used,
                                                       list_name="The numbered `world_entries` list")
                errors.extend(target_errors)
                if not target_errors:
                    errors.extend(vtargets.duplicate_errors(label, item.get("text"), item.get("replace"),
                                                            [str(e.get("text") or "") for e in active_world_entries(world_entries)],
                                                            list_name="The numbered `world_entries` list"))
            elif operation == "fade":
                errors.extend(vtargets.check_targets(label, "index", item.get("index"), count, used,
                                                     list_name="The numbered `world_entries` list", single=True))
            texts = []
            distinction = item.get("differs_from")
            if operation == "append" and distinction is not None:
                if not isinstance(distinction, dict) or not (
                    type(distinction.get("index")) is int and 1 <= distinction["index"] <= count
                ):
                    errors.append(f"{label}: differs_from.index must name an active numbered world entry")
                else:
                    difference = distinction.get("difference")
                    phrase = difference.strip() if isinstance(difference, str) else ""
                    if not phrase or len(phrase) > MAX_DISTINCTION_CHARS or len(phrase.splitlines()) != 1:
                        errors.append(f"{label}: differs_from.difference must be a short, nonempty phrase")
                    else:
                        texts.append(phrase)
            if operation != "fade":
                kind = item.get("kind")
                if kind not in ENTRY_KINDS:
                    errors.append(f"{label}: kind must be one of {list(ENTRY_KINDS)}")
                span = item.get("fade_after_unseen", "missing")
                if span is not None and not (type(span) is int and span == 1):
                    errors.append(f"{label}: fade_after_unseen must be 1 or null")
                elif kind == "lasting_change" and span is not None:
                    errors.append(f"{label}: fade_after_unseen must be null for a lasting_change (code never fades lasting changes)")
                value = item.get("text")
                if not isinstance(value, str) or not value.strip():
                    errors.append(f"{label}: text must be nonempty")
                else:
                    texts.append(value)
                anchors = item.get("where")
                if not isinstance(anchors, list):
                    errors.append(f"{label}: where must be a list")
                else:
                    seen = set()
                    for anchor in anchors:
                        if not isinstance(anchor, dict) or not isinstance(anchor.get("type"), str) or not isinstance(anchor.get("id"), str):
                            errors.append(f"{label}: invalid anchor")
                            continue
                        kind, ident = anchor["type"], anchor["id"]
                        if kind not in vocab or ident not in vocab[kind]:
                            errors.append(f"{label}: unknown anchor {kind}:{ident}")
                        if (kind, ident) in seen:
                            errors.append(f"{label}: duplicate anchor {kind}:{ident}")
                        seen.add((kind, ident))
                        texts.extend([kind, ident])
                    if item.get("kind") == "phenomenon" and seen and seen <= {("place", "sky"), ("reach", "sky")}:
                        # Gemini brief 12 §5 will supply the retry wording.
                        message = sky_only_phenomenon or "A phenomenon cannot be anchored only to the sky."
                        errors.append(f"{label}: {message.replace('{text}', str(value))}")
            experiences = item.get("experiences")
            if not isinstance(experiences, list) or not experiences:
                errors.append(f"{label}: experiences must be a nonempty list")
            else:
                for exp in experiences:
                    if not isinstance(exp, dict):
                        errors.append(f"{label}: invalid experience")
                        continue
                    eid, experience = exp.get("episode_id"), exp.get("experience")
                    if not isinstance(eid, str) or eid not in authorized:
                        errors.append(vtargets.uncitable_episode(label, eid, authorized))
                    if not isinstance(experience, str) or not experience.strip():
                        errors.append(f"{label}: experience must be nonempty")
                    else:
                        texts.append(experience)
            check_story_dates(label, texts, errors)
    errors.extend(vtargets.append_duplicate_errors(
        "world_entries", ops, [str(e.get("text") or "") for e in active_world_entries(world_entries)],
        list_name="The numbered `world_entries` list"))
    return errors


def apply_world_entries_ops(world_entries: list[dict], ops: dict, checks: list[dict] | None = None,
                            episode_id: str | None = None) -> list[dict]:
    """Apply previously validated operations without mutating inputs or reusing IDs.

    A verified ``shown`` entry check (G5) adds tonight's quote to that entry's
    experiences, after any revise in the same reply, so a revised or woven-together
    entry receives it; an identical experience is not added twice.
    """
    result = copy.deepcopy(world_entries)
    active = active_world_entries(result)
    for item in ops["revise"]:
        targets = [active[i - 1] for i in item["replace"]]
        target = min(targets, key=lambda entry: int(entry["id"].split("-")[1]))
        for old in targets:
            snapshot = {key: copy.deepcopy(old.get(key, [] if key != "text" else "")) for key in ("text", "where", "experiences")}
            snapshot.update({key: old[key] for key in ("kind", "fade_after_unseen") if key in old})
            old.setdefault("history", []).append(snapshot)
            if old is not target:
                old["active"] = False
                old["merged_into"] = target["id"]
        for key in ENTRY_FIELDS:
            if key in item:
                target[key] = copy.deepcopy(item[key])
    for item in ops["fade"]:
        target = active[item["index"] - 1]
        target.setdefault("history", []).append({"fade": copy.deepcopy(item["experiences"])})
        target["active"] = False
    by_id = {entry.get("id"): entry for entry in result}
    for check in checks or []:
        if check.get("status") != "shown":
            continue
        target = active[check["index"] - 1]
        if target.get("merged_into") in by_id:
            target = by_id[target["merged_into"]]
        experience = {"episode_id": episode_id, "experience": check["evidence_quote"]}
        if experience not in target.setdefault("experiences", []):
            target["experiences"].append(experience)
    max_id = max((int(m.group(1)) for entry in result if (m := re.fullmatch(r"we-(\d+)", entry.get("id", "")))), default=0)
    for item in ops["append"]:
        max_id += 1
        result.append({"id": f"we-{max_id:03d}", **{key: copy.deepcopy(item[key]) for key in ENTRY_FIELDS if key in item},
                       "history": [], "active": True})
    return result


def last_seen_episode(entry: dict) -> int | None:
    """The newest episode number among an entry's experiences (its last-seen night), if any."""
    numbers = [int(m.group(1)) for exp in entry.get("experiences") or []
               if isinstance(exp, dict) and (m := re.fullmatch(r"episode-(\d+)", str(exp.get("episode_id") or "")))]
    return max(numbers, default=None)


def unseen_phenomena(world_entries: list[dict], *, episode_numbers, tonight: int, default_span: int) -> list[dict]:
    """Active phenomena that code fades tonight (G6), without changing anything.

    An entry's unseen nights are the episodes in the sequence after its newest
    experience, up to and including tonight. A phenomenon fades once those reach
    its span: its own ``fade_after_unseen`` when set, otherwise ``default_span``.
    Lasting changes and entries without a kind are never faded here.
    """
    sequence = sorted({int(n) for n in episode_numbers} | {int(tonight)})
    fades = []
    for entry in active_world_entries(world_entries):
        if entry.get("kind") != "phenomenon":
            continue
        last = last_seen_episode(entry)
        if last is None:
            continue
        unseen = sum(1 for n in sequence if last < n <= tonight)
        own = entry.get("fade_after_unseen")
        span = own if type(own) is int and own >= 1 else int(default_span)
        if unseen >= span:
            fades.append({"id": entry["id"], "text": entry.get("text"), "last_seen_episode": f"episode-{last:03d}",
                          "unseen_nights": unseen, "fade_after_unseen": span,
                          "span_from": "entry" if span == own else "default"})
    return fades


def apply_code_fades(world_entries: list[dict], fades: list[dict] | None, episode_id: str) -> list[dict]:
    """Fade the listed entries the usual way (inactive, history kept) with a code-authored marker."""
    result = copy.deepcopy(world_entries)
    by_id = {entry.get("id"): entry for entry in result}
    for fade in fades or []:
        target = by_id.get(fade["id"])
        if target is None or not target.get("active", True):
            continue
        target.setdefault("history", []).append({
            "fade": [], "faded_by": "code", "episode_id": episode_id, "last_seen_episode": fade["last_seen_episode"],
            "unseen_nights": fade["unseen_nights"], "fade_after_unseen": fade["fade_after_unseen"]})
        target["active"] = False
    return result


def render_numbered_world_entries(world_entries: list[dict], block_text: dict | None = None) -> str:
    import venus_context as vctx
    ctx = {"block_text": block_text if block_text is not None else vctx.load_block_text(), "block_text_used": set()}
    lines = []
    kind_labels = ctx["block_text"].get("world_passes", {})
    for number, entry in enumerate(active_world_entries(world_entries), 1):
        kind = entry.get("kind")
        kind_label = kind_labels.get(f"entry_kind_{kind}", "").strip() if kind in ENTRY_KINDS else ""
        header = f"{number}. {entry['text']}"
        if kind_label:
            header += f" {kind_label}"
        anchors = ", ".join(f"{a['type']}: {a['id']}" for a in entry.get("where", [])) or vctx._t(ctx, "world_entry_labels.none")
        citations = "; ".join(f"{e['episode_id']}: {e['experience']}" for e in entry.get("experiences", [])) or vctx._t(ctx, "world_entry_labels.none")
        lines.append(header + "\n" + vctx._t(ctx, "world_entry_labels.where", anchors=anchors) + "\n" + vctx._t(ctx, "world_entry_labels.episodes", citations=citations))
    return "\n".join(lines)


def render_anchor_vocabulary(places: dict, residents: dict, block_text: dict | None = None) -> str:
    """Render places.toml and a mapping of resident slugs to display names."""
    import venus_context as vctx
    ctx = {"block_text": block_text if block_text is not None else vctx.load_block_text(), "block_text_used": set()}
    place_names = sorted(name for name in places if name != "_reaches" and not name.startswith("_"))
    reaches = places.get("_reaches", {})
    lines = [vctx._t(ctx, "world_entry_labels.places"), *(f"- {name}" for name in place_names), vctx._t(ctx, "world_entry_labels.reaches")]
    lines.extend(f"- {key}: {value}" for key, value in sorted(reaches.items()))
    lines.append(vctx._t(ctx, "world_entry_labels.residents"))
    lines.extend(f"- {key}: {value}" for key, value in sorted(residents.items()))
    lines.append(vctx._t(ctx, "world_entry_labels.unknown"))
    return "\n".join(lines)

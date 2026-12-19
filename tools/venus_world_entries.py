"""Validation, storage and input rendering for the standing world record."""
from __future__ import annotations

import copy
import math
import re

import venus_context as vctx
from venus_memory import OllamaEmbedder, cosine_similarity
import venus_numbered_targets as vtargets


# G6: the kind of a world entry decides how long it lasts. Code fades an unseen
# phenomenon; a lasting change stays until an event changes it. An entry stored
# before kinds existed has no kind and is never faded by code.
ENTRY_KINDS = ("lasting_change", "phenomenon")
ENTRY_FIELDS = ("text", "where", "experiences")
DURATION_KINDS = {
    "seconds_or_minutes": None,
    "by_dawn": None,
    "a_few_nights": "phenomenon",
    "until_changed": "lasting_change",
}
PASSING_REVISE = ("To retire an existing entry that has genuinely ended or mended, use `world_entries.fade` "
                  "(never `revise` with `seconds_or_minutes` or `by_dawn`).")
PASSING_DURATIONS = ("seconds_or_minutes", "by_dawn")
MAX_DISTINCTION_CHARS = 240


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
                errors.append(self.retry_text.format(new=new, close=close))
        return errors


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
                                 authorized_episode_ids, check_story_dates, *, labels: dict | None = None,
                                 reserved_targets: dict[int, str] | None = None) -> list[str]:
    """Validate operations against the original active list and caller-supplied vocabularies."""
    errors = []
    ops = reply.get("world_entries") if isinstance(reply, dict) else None
    if not isinstance(ops, dict):
        return ["world_entries: expected an operations object"]
    vocab = {"place": set(places), "reach": set(reaches), "resident": set(residents), "unknown": {"unknown"}}
    authorized = set(authorized_episode_ids)
    used = dict(reserved_targets or {})
    active_texts = [str(entry.get("text") or "") for entry in active_world_entries(world_entries)]
    count = len(active_texts)
    labels = labels if labels is not None else vctx.load_block_text()["world_passes"]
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
                                                            active_texts,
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
            if operation in ("append", "revise"):
                gone_in = item.get("gone_in")
                if not isinstance(gone_in, str) or gone_in not in DURATION_KINDS:
                    errors.append(f"{label}: gone_in must be one of {list(DURATION_KINDS)}")
                elif operation == "revise" and gone_in in PASSING_DURATIONS:
                    errors.append(f"{label}: {PASSING_REVISE}")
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
                    if gone_in == "a_few_nights" and seen and seen <= {("place", "sky"), ("reach", "sky")}:
                        errors.append(f"{label}: {labels['sky_only_phenomenon'].format(text=value)}")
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
        "world_entries", ops, active_texts,
        list_name="The numbered `world_entries` list"))
    return errors


def apply_world_entries_ops(world_entries: list[dict], ops: dict, *, episode_id: str | None = None,
                            linger_places: set[str] | None = None, places: dict | None = None,
                            presence_checks: tuple[dict, ...] | list[dict] = ()) -> list[dict]:
    """Apply confirmed standing edits without mutating inputs or reusing IDs."""
    result = copy.deepcopy(world_entries)
    active = active_world_entries(result)
    revised = set()
    for item in ops["revise"]:
        revised.update(item["replace"])
        targets = [active[i - 1] for i in item["replace"]]
        target = min(targets, key=lambda entry: int(entry["id"].split("-")[1]))
        for old in targets:
            snapshot = {key: copy.deepcopy(old.get(key, [] if key != "text" else "")) for key in ("text", "where", "experiences")}
            snapshot.update({key: old[key] for key in ("kind", "fade_after_unseen") if key in old})
            if episode_id is not None:
                snapshot["episode_id"] = episode_id
            old.setdefault("history", []).append(snapshot)
            if old is not target:
                old["active"] = False
                old["merged_into"] = target["id"]
        for key in ENTRY_FIELDS:
            target[key] = copy.deepcopy(item[key])
        target["kind"] = DURATION_KINDS[item["gone_in"]]
        target.pop("fade_after_unseen", None)
        if target["kind"] != "phenomenon":
            target.pop("linger_grace_nights", None)
            target.pop("linger_grace_used_since", None)
    for item in ops["fade"]:
        target = active[item["index"] - 1]
        target.setdefault("history", []).append({"fade": copy.deepcopy(item["experiences"])})
        target["active"] = False
    confirmed = []
    for check in presence_checks:
        index, outcome = check["index"], check["outcome"]
        if outcome == "not_present" or index in revised:
            continue
        target = active[index - 1]
        experience = {"episode_id": episode_id, "experience": check["tonight_evidence"]}
        if outcome == "explicitly_ended":
            target.setdefault("history", []).append({"fade": [experience]})
            target["active"] = False
        else:
            confirmed.append(target)
            experiences = target.setdefault("experiences", [])
            if experience not in experiences:
                experiences.append(experience)
    max_id = max((int(m.group(1)) for entry in result if (m := re.fullmatch(r"we-(\d+)", entry.get("id", "")))), default=0)
    for item in ops["append"]:
        max_id += 1
        entry = {"id": f"we-{max_id:03d}", "kind": DURATION_KINDS[item["gone_in"]],
                 **{key: copy.deepcopy(item[key]) for key in ENTRY_FIELDS}, "history": [], "active": True}
        result.append(entry)
        confirmed.append(entry)
    if linger_places:
        reachable = {reach["id"] for place in linger_places for reach in (places or {}).get(place, {}).get("reaches", [])}
        for entry in confirmed:
            if entry.get("kind") == "phenomenon" and any(
                (anchor["type"] == "place" and anchor["id"] in linger_places) or
                (anchor["type"] == "reach" and anchor["id"] in reachable)
                for anchor in entry.get("where") or []
            ):
                entry["linger_grace_nights"] = 1
                entry.pop("linger_grace_used_since", None)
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
        # A consumed grace night counts once for the current run of unseen nights.
        grace = bool(entry.get("linger_grace_nights") or entry.get("linger_grace_used_since") == last)
        if unseen >= span + int(grace):
            fades.append({"id": entry["id"], "text": entry.get("text"), "last_seen_episode": f"episode-{last:03d}",
                          "unseen_nights": unseen, "fade_after_unseen": span,
                          "span_from": "entry" if span == own else "default"})
    return fades


def apply_code_fades(world_entries: list[dict], fades: list[dict] | None, episode_id: str) -> list[dict]:
    """Fade the listed entries the usual way (inactive, history kept) with a code-authored marker."""
    result = copy.deepcopy(world_entries)
    by_id = {entry.get("id"): entry for entry in result}
    tonight = _episode_number(episode_id)
    for entry in active_world_entries(result):
        if entry.get("kind") == "phenomenon" and entry.get("linger_grace_nights"):
            last = last_seen_episode(entry)
            if last is not None and tonight is not None and last < tonight:
                entry.pop("linger_grace_nights")
                entry["linger_grace_used_since"] = last
    for fade in fades or []:
        target = by_id.get(fade["id"])
        if target is None or not target.get("active", True):
            continue
        target.setdefault("history", []).append({
            "fade": [], "faded_by": "code", "episode_id": episode_id, "last_seen_episode": fade["last_seen_episode"],
            "unseen_nights": fade["unseen_nights"], "fade_after_unseen": fade["fade_after_unseen"]})
        target["active"] = False
    return result


def world_entry_anchor_line(entry: dict, ctx: dict) -> str:
    anchors = ", ".join(f"{a['type']}: {a['id']}" for a in entry.get("where", [])) or vctx._t(ctx, "world_entry_labels.none")
    return vctx._t(ctx, "world_entry_labels.where", anchors=anchors)


def render_numbered_world_entries(world_entries: list[dict], block_text: dict | None = None,
                                  *, max_inline_experiences: int = 3) -> str:
    ctx = {"block_text": block_text if block_text is not None else vctx.load_block_text(),
           "block_text_used": set(), "max_inline_experiences": max_inline_experiences}
    lines = []
    kind_labels = ctx["block_text"].get("world_passes", {})
    for number, entry in enumerate(active_world_entries(world_entries), 1):
        kind = entry.get("kind")
        kind_label = kind_labels.get(f"entry_kind_{kind}", "").strip() if kind in ENTRY_KINDS else ""
        header = f"{number}. {entry['text']}"
        if kind_label:
            header += f" {kind_label}"
        revisions = [old for old in entry.get("history") or [] if old.get("text")]
        revision = revisions[-1] if revisions else {}
        recent, earlier, omitted = vctx.chronicler_evidence(
            ctx, entry.get("experiences") or [], earlier=revision.get("experiences") or [],
            history=[exp for old in revisions[:-1] for exp in old.get("experiences") or []])
        citations = vctx.chronicler_citations(recent) or vctx._t(ctx, "world_entry_labels.none")
        lines.extend([header, world_entry_anchor_line(entry, ctx),
                      vctx._t(ctx, "world_entry_labels.episodes", citations=citations)])
        if revision:
            lines.append(vctx.chronicler_revision_highlight(ctx, revision))
            if earlier:
                lines.append(vctx._t(ctx, "world_entry_labels.episodes", citations=vctx.chronicler_citations(earlier)))
        if omitted:
            lines.append(omitted)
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

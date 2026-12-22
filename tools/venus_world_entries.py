"""Validation, storage and input rendering for the standing world record."""
from __future__ import annotations

import copy
import math
import re
from typing import Any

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


def _fill(template: str, **values) -> str:
    """Fill named placeholders in block-text wording; wording without them is left as it is."""
    for name, value in values.items():
        template = template.replace("{" + name + "}", str(value))
    return template


def active_world_entries(entries: list[dict]) -> list[dict]:
    return [entry for entry in entries if entry.get("active", True)]


def faded_world_entries(entries: list[dict]) -> list[dict]:
    """Inactive entries that faded (by the model, the presence check or code) and can be revived.

    An entry woven into another by a revise (``merged_into``) did not fade: its text lives on
    in the entry it joined, so it is neither compared nor revivable.
    """
    return [entry for entry in entries
            if not entry.get("active", True) and not entry.get("merged_into") and entry.get("id") and entry.get("text")]


def _resident_name_patterns(residents: dict[str, str] | None) -> dict[str, re.Pattern]:
    """A resident is named in prose by its display name, with or without its leading "The"
    ("The Cat", "the Cat's", "Cat"). Matched case-sensitively, so the common noun does not count."""
    patterns = {}
    for slug, name in (residents or {}).items():
        core = re.sub(r"^the\s+", "", str(name or slug).strip(), flags=re.IGNORECASE)
        if core:
            patterns[slug] = re.compile(rf"\b{re.escape(core)}\b")
    return patterns


class NearDuplicateEntries:
    """A1: compare each proposed append with the standing entries, before Pass 1 confirms.

    Two entries are *in the same place* when they share a ``place`` or ``reach`` anchor, or
    share a resident: each entry anchors it or carries its name in its text. Shared objects
    are not matched (a shared noun phrase is too loose a signal; an open question for Pilot 7).

    - An active entry retries at ``same_place_threshold`` in the same place and at
      ``different_place_threshold`` elsewhere (``retry_text``, by its list number).
    - A faded entry joins the same-place check only; a close one retries with
      ``faded_retry_text``, which offers ``world_entries.revive`` by the entry's ID.
    - Any compared pair at or above ``note_threshold`` is logged without a retry.

    Each retry is kept in ``report["retries"]``; ``resolve`` records what the confirmed
    reply did about it.
    """

    def __init__(self, entries: list[dict], embedder: OllamaEmbedder | None, *, same_place_threshold: float,
                 different_place_threshold: float, note_threshold: float, retry_text: str, faded_retry_text: str,
                 residents: dict[str, str] | None = None) -> None:
        self.active = [(index, entry) for index, entry in enumerate(active_world_entries(entries), 1)
                       if entry.get("text")]
        self.faded = faded_world_entries(entries)
        self.embedder = embedder
        self.retry_text = retry_text
        self.faded_retry_text = faded_retry_text
        self.names = _resident_name_patterns(residents)
        self.vectors: dict[str, list[float]] = {}
        self.report = {
            "status": "not_needed", "same_place_threshold": same_place_threshold,
            "different_place_threshold": different_place_threshold, "note_threshold": note_threshold,
            "comparisons": [], "retries": [],
        }
        self.same_place_threshold = same_place_threshold
        self.different_place_threshold = different_place_threshold
        self.note_threshold = note_threshold

    def _marks(self, entry: dict) -> set[str]:
        """What an entry is tied to, for the same-place test: shared places, reaches and residents."""
        marks = set()
        for anchor in entry.get("where") or []:
            if isinstance(anchor, dict) and anchor.get("type") in ("place", "reach", "resident"):
                marks.add(f"{anchor['type']}:{anchor.get('id')}")
        text = str(entry.get("text") or "")
        marks.update(f"resident:{slug}" for slug, pattern in self.names.items() if pattern.search(text))
        return marks

    def shared(self, first: dict, second: dict) -> list[str]:
        """The places, reaches and residents two entries share (empty when they are in different places)."""
        return sorted(self._marks(first) & self._marks(second))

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

    def _candidates(self, item: dict) -> list[dict]:
        """Standing entries this append is compared with: every active entry, and faded ones in the same place."""
        out = []
        for index, entry in self.active:
            shared = self.shared(item, entry)
            out.append({"index": index, "entry": entry, "shared": shared,
                        "threshold": self.same_place_threshold if shared else self.different_place_threshold})
        for entry in self.faded:
            if shared := self.shared(item, entry):
                out.append({"faded_id": entry["id"], "entry": entry, "shared": shared,
                            "threshold": self.same_place_threshold})
        return out

    @staticmethod
    def _target(candidate: dict) -> int | str:
        """A candidate's list number, or a faded entry's ID."""
        return candidate["index"] if "index" in candidate else candidate["faded_id"]

    @staticmethod
    def _named(distinction: Any) -> int | str | None:
        """What ``differs_from`` names: ``index`` (an active entry's number) or ``id`` (a faded entry's ID)."""
        if not isinstance(distinction, dict):
            return None
        return distinction["index"] if "index" in distinction else distinction.get("id")

    def check(self, appends: list[dict]) -> list[str]:
        if not appends or self.report["status"] == "skipped":
            return []
        pairs = [(item, self._candidates(item)) for item in appends]
        if not any(candidates for _, candidates in pairs):
            return []
        if self.embedder is None:
            self.report.update(status="skipped", reason="Embeddings disabled for this run")
            return []
        try:
            self._embed_missing([item["text"] for item, candidates in pairs if candidates]
                                + [c["entry"]["text"] for _, candidates in pairs for c in candidates], self.embedder)
        except Exception as exc:
            self.report.update(status="skipped", reason=str(exc) or type(exc).__name__)
            return []
        self.report["status"] = "checked"
        errors = []
        for item, candidates in pairs:
            if not candidates:
                continue
            new = item["text"]
            for candidate in candidates:
                candidate["cosine"] = cosine_similarity(self.vectors[new], self.vectors[candidate["entry"]["text"]])
            triggered = [c for c in candidates if c["cosine"] >= c["threshold"]]
            best = max(triggered, key=lambda c: c["cosine"]) if triggered else None
            proposed = item.get("differs_from") or {}
            distinguished = (best is not None and self._named(proposed) == self._target(best)
                             and bool(str(proposed.get("difference") or "").strip()))
            for candidate in candidates:
                if candidate["cosine"] < self.note_threshold:
                    continue
                key = {"index": candidate["index"]} if "index" in candidate else {"faded_id": candidate["faded_id"]}
                attempt = {"new": new, **key, "close": candidate["entry"]["text"], "cosine": candidate["cosine"],
                           "same_place": bool(candidate["shared"]), "shared": candidate["shared"], "outcome": "noted"}
                if candidate is best:
                    attempt["outcome"] = "distinguished" if distinguished else "retry_required"
                    if distinguished:
                        attempt["difference"] = proposed["difference"]
                if attempt not in self.report["comparisons"]:
                    self.report["comparisons"].append(attempt)
            if best is None or distinguished:
                continue
            if "faded_id" in best:
                errors.append(self.faded_retry_text.format(new=new, close=best["entry"]["text"],
                                                           faded_id=best["faded_id"]))
                retry = {"new": new, "faded_id": best["faded_id"]}
            else:
                errors.append(self.retry_text.format(new=new, close=f"{best['index']}. {best['entry']['text']}"))
                retry = {"new": new, "index": best["index"]}
            if not any(all(old.get(k) == v for k, v in retry.items()) for old in self.report["retries"]):
                self.report["retries"].append({**retry, "close": best["entry"]["text"], "cosine": best["cosine"],
                                               "same_place": bool(best["shared"]), "shared": best["shared"],
                                               "outcome": "unresolved"})
        return errors

    def resolve(self, ops: dict) -> None:
        """Record what the confirmed Pass 1 reply did about each retry (A1 diagnostics).

        ``revived``: it woke the faded entry; ``revised``: it revised the active entry;
        ``distinguished``: an append names the entry in ``differs_from``; ``appended_anyway``:
        an append still sits at or above the note threshold beside the entry, reworded under
        its retry threshold; ``dropped``: none of these, so the append was left out.
        A pass that never confirmed leaves its retries ``unresolved``.
        """
        appends = [item for item in ops.get("append") or [] if isinstance(item, dict)]
        revived = {item.get("id") for item in ops.get("revive") or [] if isinstance(item, dict)}
        revised = {index for item in ops.get("revise") or [] if isinstance(item, dict)
                   for index in item.get("replace") or []}
        for retry in self.report["retries"]:
            target = retry.get("index", retry.get("faded_id"))
            close = self.vectors.get(retry["close"])
            if "faded_id" in retry and target in revived:
                outcome = "revived"
            elif "index" in retry and target in revised:
                outcome = "revised"
            elif any(self._named(item.get("differs_from")) == target for item in appends):
                outcome = "distinguished"
            elif close is not None and any(
                    item.get("text") in self.vectors and
                    cosine_similarity(self.vectors[item["text"]], close) >= self.note_threshold
                    for item in appends):
                outcome = "appended_anyway"
            else:
                outcome = "dropped"
            retry["outcome"] = outcome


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
    faded_ids = {entry["id"] for entry in faded_world_entries(world_entries)}
    numbers = {entry.get("id"): number for number, entry in enumerate(active_world_entries(world_entries), 1)}
    merged_ids = {entry.get("id") for entry in world_entries if not entry.get("active", True) and entry.get("merged_into")}
    known_ids = {entry.get("id") for entry in world_entries if entry.get("id")}
    revived_ids: set[str] = set()
    labels = labels if labels is not None else vctx.load_block_text()["world_passes"]

    def revive_says(key: str, ident, **values) -> str:
        """A revive retry line (Gemini brief 20 §4) naming the entry the reply tried to wake."""
        return _fill(labels[key], id=ident, **values)

    for operation in ("append", "revise", "revive", "fade"):
        # A reply saved before `revive` existed carries no revive list; the schema requires it live.
        items = ops.get(operation, [] if operation == "revive" else None)
        if not isinstance(items, list):
            errors.append(f"world_entries.{operation}: expected a list")
            continue
        for pos, item in enumerate(items, 1):
            label = vtargets.reply_item(f"world_entries.{operation}", pos, item)
            if not isinstance(item, dict):
                errors.append(f"{label}: expected an object")
                continue
            revive = operation == "revive"
            revive_id = item.get("id") if revive else None
            if revive:
                if not isinstance(revive_id, str) or revive_id not in known_ids:
                    errors.append(f"{label}: {revive_says('revive_unknown_id', revive_id)}")
                elif revive_id in merged_ids:
                    errors.append(f"{label}: {revive_says('revive_merged', revive_id)}")
                elif revive_id in numbers:
                    errors.append(f"{label}: {revive_says('revive_not_faded_numbered', revive_id, index=numbers[revive_id])}")
                elif revive_id not in faded_ids:
                    errors.append(f"{label}: {revive_says('revive_not_faded', revive_id)}")
                elif revive_id in revived_ids:
                    errors.append(f"{label}: {revive_says('revive_duplicate_id', revive_id)}")
                if isinstance(revive_id, str):
                    revived_ids.add(revive_id)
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
                # Exactly one of `index` (an active entry's list number) or `id` (a faded entry's
                # ID, which the faded near-duplicate retry offers).
                shape = distinction if isinstance(distinction, dict) else {}
                index, faded = shape.get("index"), shape.get("id")
                if not (("index" in shape) != ("id" in shape)
                        and ((type(index) is int and 1 <= index <= count) or (isinstance(faded, str) and faded in faded_ids))):
                    errors.append(f"{label}: differs_from.index must name an active numbered world entry")
                else:
                    difference = distinction.get("difference")
                    phrase = difference.strip() if isinstance(difference, str) else ""
                    if not phrase or len(phrase) > MAX_DISTINCTION_CHARS or len(phrase.splitlines()) != 1:
                        errors.append(f"{label}: differs_from.difference must be a short, nonempty phrase")
                    else:
                        texts.append(phrase)
            if operation in ("append", "revise", "revive"):
                gone_in = item.get("gone_in")
                if revive and gone_in in PASSING_DURATIONS:
                    errors.append(f"{label}: {revive_says('revive_passing_duration', revive_id)}")
                elif not isinstance(gone_in, str) or gone_in not in DURATION_KINDS:
                    errors.append(f"{label}: {revive_says('revive_missing_gone_in', revive_id)}" if revive
                                  else f"{label}: gone_in must be one of {list(DURATION_KINDS)}")
                elif operation == "revise" and gone_in in PASSING_DURATIONS:
                    errors.append(f"{label}: {PASSING_REVISE}")
                value = item.get("text")
                if not isinstance(value, str) or not value.strip():
                    errors.append(f"{label}: {revive_says('revive_missing_text', revive_id)}" if revive
                                  else f"{label}: text must be nonempty")
                else:
                    texts.append(value)
                anchors = item.get("where")
                if not isinstance(anchors, list):
                    errors.append(f"{label}: {revive_says('revive_missing_where', revive_id)}" if revive
                                  else f"{label}: where must be a list")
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
                errors.append(f"{label}: {revive_says('revive_missing_experiences', revive_id)}" if revive
                              else f"{label}: experiences must be a nonempty list")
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
    by_id = {entry.get("id"): entry for entry in result}
    for item in ops.get("revive") or []:
        # A faded entry wakes as it was before, by ID: its old wording and sources go to
        # history the way a revise keeps them, and tonight's text, place and sources take over.
        target = by_id[item["id"]]
        snapshot = {key: copy.deepcopy(target.get(key, [] if key != "text" else "")) for key in ENTRY_FIELDS}
        snapshot.update({key: target[key] for key in ("kind", "fade_after_unseen") if key in target})
        snapshot["revived"] = True
        if episode_id is not None:
            snapshot["episode_id"] = episode_id
        target.setdefault("history", []).append(snapshot)
        for key in ENTRY_FIELDS:
            target[key] = copy.deepcopy(item[key])
        target["kind"] = DURATION_KINDS[item["gone_in"]]
        target["active"] = True
        for key in ("fade_after_unseen", "linger_grace_nights", "linger_grace_used_since"):
            target.pop(key, None)
        confirmed.append(target)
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

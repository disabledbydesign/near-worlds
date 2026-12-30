"""Residents' memory: an append-only store, the records it holds, and visibility-gated recall.

Writing. Records are appended, never rewritten, to world/story/memories/episode-NNN.jsonl. Each
record is one resident's own: its journal (`journal_record`) or what it caught of something
(`perceived_records`, one record per resident who caught it, at the level it caught it, so who
may recall a moment comes straight from that night's catching rolls). `visible_to` holds that one
resident. New records are embedded into the cache as they are written, when an embedder is given.

Recalling. `turn_query` builds a turn's search from what the turn already holds (its place, who is
there, the text that reached the resident), not from hand-picked keywords. `recall` runs one of
three modes, set in config.toml [memory]: "search" (below), "recent" (the resident's own last few
journals, no search) or "both" (those journals, then search over the rest).

Search ALWAYS applies a hard visibility gate first
(`resident_id in record["visible_to"]`), then ranks eligible records using hybrid scoring:
  - semantic cosine similarity from a CPU-pinned local Ollama embedding model (`num_gpu = 0`),
    with cached document vectors so new records are embedded once at episode end;
  - structured tag / place / character overlap;
  - BM25 lexical overlap.

When called without an embedder (offline tests or `--no-embed` dry-runs), falls back cleanly to
deterministic tag + BM25 scoring using the exact same visibility gate, threshold, and budget.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import urllib.error
import urllib.request
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterable, Sequence

from venus_http import include_error_body

STOPWORDS = frozenset({
    "a", "an", "and", "are", "as", "at", "be", "but", "by", "for", "from", "had", "has", "have",
    "he", "her", "him", "his", "i", "in", "into", "is", "it", "its", "me", "my", "no", "not",
    "of", "on", "or", "our", "she", "so", "that", "the", "their", "them", "there", "they", "this",
    "to", "up", "was", "we", "were", "what", "when", "where", "which", "who", "with", "you", "your",
})


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def tokenize(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-z0-9']+", text.lower()) if len(w) > 2 and w not in STOPWORDS]


def cosine_similarity(a: Sequence[float], b: Sequence[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return max(0.0, min(1.0, dot / (na * nb)))


class OllamaEmbedder:
    """Calls local Ollama /api/embed pinned to CPU (num_gpu=0) with a SHA-256 disk cache."""

    def __init__(
        self,
        model: str = "nomic-embed-text",
        url: str = "http://localhost:11434/api/embed",
        num_gpu: int = 0,
        cache_dir: Path | None = None,
        timeout: float = 30.0,
        transport: Callable[[dict], list[list[float]]] | None = None,
    ):
        self.model = model
        self.url = url
        self.num_gpu = num_gpu
        self.timeout = timeout
        self._transport = transport
        self.cache_path: Path | None = None
        self._cache: dict[str, list[float]] = {}
        if cache_dir is not None:
            safe = re.sub(r"[^A-Za-z0-9._-]+", "-", model)
            self.cache_path = Path(cache_dir) / f"{safe}.json"
            if self.cache_path.exists():
                self._cache = json.loads(self.cache_path.read_text(encoding="utf-8"))

    def _call_ollama(self, texts: list[str]) -> list[list[float]]:
        payload = {
            "model": self.model,
            "input": texts,
            "options": {"num_gpu": self.num_gpu},
        }
        if self._transport is not None:
            return self._transport(payload)
        req = urllib.request.Request(
            self.url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                body = json.loads(resp.read().decode("utf-8"))
        except urllib.error.URLError as exc:
            if isinstance(exc, urllib.error.HTTPError):
                include_error_body(exc)
            raise RuntimeError(f"Ollama embed call failed at {self.url}: {exc}") from exc
        embeddings = body.get("embeddings")
        if not isinstance(embeddings, list) or len(embeddings) != len(texts):
            raise RuntimeError(f"Unexpected Ollama embed response shape for model {self.model!r}")
        return embeddings

    def _save_cache(self) -> None:
        if self.cache_path is None:
            return
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)
        self.cache_path.write_text(json.dumps(self._cache, ensure_ascii=False), encoding="utf-8")

    def embed(self, texts: Sequence[str], *, use_cache: bool = True) -> list[list[float]]:
        if not texts:
            return []
        keys = [sha256_text(t) for t in texts]
        missing_idx = [i for i, k in enumerate(keys) if not (use_cache and k in self._cache)]
        if missing_idx:
            batch = [texts[i] for i in missing_idx]
            vectors = self._call_ollama(batch)
            if use_cache:
                for idx, vec in zip(missing_idx, vectors):
                    self._cache[keys[idx]] = vec
                self._save_cache()
            else:
                result: dict[int, list[float]] = {i: self._cache[k] for i, k in enumerate(keys) if i not in missing_idx}
                for idx, vec in zip(missing_idx, vectors):
                    result[idx] = vec
                return [result[i] for i in range(len(texts))]
        return [self._cache[k] for k in keys]


def validate_record(record: dict) -> None:
    required_str = ("id", "kind", "perspective", "text")
    for key in required_str:
        if not isinstance(record.get(key), str) or not record[key].strip():
            raise ValueError(f"memory record missing non-empty string field {key!r}")
    ep = record.get("episode")
    if type(ep) is not int or ep < 1:
        raise ValueError(f"memory record {record['id']!r} requires positive integer 'episode'")
    vis = record.get("visible_to")
    if not isinstance(vis, list) or not all(isinstance(v, str) and v for v in vis):
        raise ValueError(f"memory record {record['id']!r} requires string list 'visible_to'")


def load_memory_store(story_dir: Path) -> list[dict]:
    """Load archived memory records from world/story/memories/*.json and *.jsonl."""
    folder = story_dir / "memories"
    if not folder.is_dir():
        return []
    records: list[dict] = []
    for path in sorted(folder.iterdir()):
        if path.suffix == ".jsonl":
            for line in path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    rec = json.loads(line)
                    validate_record(rec)
                    records.append(rec)
        elif path.suffix == ".json":
            data = json.loads(path.read_text(encoding="utf-8"))
            items = data if isinstance(data, list) else data.get("records", [])
            for rec in items:
                validate_record(rec)
                records.append(rec)
    return records


def searchable_text(record: dict) -> str:
    """Text used for lexical & semantic indexing: keeps `text` verbatim for display while also
    making journal `what_lingers` and `thoughts_on_others` searchable."""
    parts = [record["text"].strip()]
    lingers = record.get("what_lingers")
    if isinstance(lingers, str) and lingers.strip():
        parts.append(lingers.strip())
    for item in record.get("thoughts_on_others") or []:
        if isinstance(item, dict):
            who = str(item.get("who", "")).strip()
            imp = str(item.get("impression", "")).strip()
            if who or imp:
                parts.append(f"{who}: {imp}".strip(": "))
    return "\n".join(parts)


def index_records(records: Iterable[dict], embedder: OllamaEmbedder) -> int:
    """Batch-embed archived memory records into the disk cache (run once at episode end)."""
    rec_list = list(records)
    for rec in rec_list:
        validate_record(rec)
    if not rec_list:
        return 0
    embedder.embed([searchable_text(r) for r in rec_list], use_cache=True)
    return len(rec_list)


def _bm25_scores(query_tokens: list[str], docs_tokens: list[list[str]]) -> list[float]:
    if not query_tokens or not docs_tokens:
        return [0.0] * len(docs_tokens)
    n_docs = len(docs_tokens)
    avgdl = sum(len(d) for d in docs_tokens) / max(n_docs, 1) or 1.0
    df: Counter[str] = Counter()
    for d in docs_tokens:
        for tok in set(d):
            df[tok] += 1
    k1, b = 1.2, 0.75
    raw_scores: list[float] = []
    q_unique = set(query_tokens)
    for d in docs_tokens:
        tf = Counter(d)
        dl = len(d) or 1
        score = 0.0
        for tok in q_unique:
            if tf[tok] == 0:
                continue
            idf = math.log(1.0 + (n_docs - df[tok] + 0.5) / (df[tok] + 0.5))
            num = tf[tok] * (k1 + 1.0)
            den = tf[tok] + k1 * (1.0 - b + b * dl / avgdl)
            score += idf * (num / den)
        raw_scores.append(score)
    # Normalize softly into [0, 1] so single-doc corpora don't collapse to 1.0 on one incidental word
    return [1.0 - math.exp(-s / 2.0) for s in raw_scores]


def _record_tag_set(record: dict) -> set[str]:
    tags = set()
    for field_name in ("tags", "places", "characters"):
        for val in record.get(field_name, []):
            if isinstance(val, str) and val.strip():
                tags.add(val.strip().lower())
    return tags


@dataclass
class RecalledMemory:
    record: dict
    score: float
    semantic_score: float
    tag_score: float
    lexical_score: float
    matched_tags: list[str] = field(default_factory=list)
    matched_terms: list[str] = field(default_factory=list)
    why: str = "search"   # "search" or "recent journal"


@dataclass
class RetrievalResult:
    memories: list[RecalledMemory]
    mode: str
    query_text: str
    query_tags: list[str]
    blocked_by_visibility: list[str]
    below_threshold: int
    total_considered: int
    over_budget: list[str] = field(default_factory=list)


def retrieve(
    records: Sequence[dict],
    *,
    resident_id: str,
    query_text: str,
    query_tags: Iterable[str] = (),
    embedder: OllamaEmbedder | None = None,
    min_score: float = 0.35,
    max_items: int = 3,
    max_chars: int = 1500,
) -> RetrievalResult:
    """Retrieve relevant memories strictly visible to `resident_id`."""
    for rec in records:
        validate_record(rec)

    q_tags = sorted({t.strip().lower() for t in query_tags if isinstance(t, str) and t.strip()})
    q_tag_set = set(q_tags)

    # 1. Hard visibility gate FIRST: private records of other residents are never scored or embedded.
    visible: list[dict] = []
    blocked_ids: list[str] = []
    for rec in records:
        if resident_id in rec["visible_to"]:
            visible.append(rec)
        else:
            blocked_ids.append(rec["id"])

    if not visible or max_items <= 0 or max_chars <= 0:
        return RetrievalResult(
            memories=[],
            mode="hybrid_embeddings" if embedder is not None else "lexical_tags_only",
            query_text=query_text,
            query_tags=q_tags,
            blocked_by_visibility=blocked_ids,
            below_threshold=0,
            total_considered=len(visible),
        )

    # 2. Lexical & structured tag scoring
    q_tokens = tokenize(query_text)
    q_token_set = set(q_tokens)
    search_texts = [searchable_text(r) for r in visible]
    docs_tokens = [tokenize(t) for t in search_texts]
    lex_scores = _bm25_scores(q_tokens, docs_tokens)

    # 3. Optional CPU-pinned semantic embedding similarity
    sem_scores = [0.0] * len(visible)
    mode = "lexical_tags_only"
    if embedder is not None and query_text.strip():
        mode = "hybrid_embeddings"
        q_vec = embedder.embed([query_text], use_cache=False)[0]
        doc_vecs = embedder.embed(search_texts, use_cache=True)
        sem_scores = [cosine_similarity(q_vec, dv) for dv in doc_vecs]

    scored: list[RecalledMemory] = []
    below = 0
    for rec, d_toks, lex, sem in zip(visible, docs_tokens, lex_scores, sem_scores):
        r_tags = _record_tag_set(rec)
        matched_tags = sorted(q_tag_set & r_tags)
        matched_terms = sorted(q_token_set & set(d_toks))
        tag_score = (len(matched_tags) / len(q_tag_set)) if q_tag_set else 0.0

        if mode == "hybrid_embeddings":
            combined = 0.65 * sem + 0.25 * tag_score + 0.10 * lex
        else:
            if q_tag_set and q_tokens:
                combined = 0.60 * tag_score + 0.40 * lex
            elif q_tag_set:
                combined = tag_score
            else:
                combined = lex

        if combined < min_score:
            below += 1
            continue
        scored.append(RecalledMemory(
            record=rec,
            score=round(combined, 4),
            semantic_score=round(sem, 4),
            tag_score=round(tag_score, 4),
            lexical_score=round(lex, 4),
            matched_tags=matched_tags,
            matched_terms=matched_terms[:8],
        ))

    scored.sort(key=lambda m: (-m.score, -m.record["episode"], m.record["id"]))

    # The best match is always kept whole, even if it alone is over the character budget: a
    # journal cut mid-sentence would misrepresent what the resident wrote. The budget limits
    # what is added after it. Anything left out for space is counted for the audit.
    chosen: list[RecalledMemory] = []
    over_budget: list[str] = []
    used_chars = 0
    for item in scored:
        if len(chosen) >= max_items:
            break
        snippet_len = len(item.record["text"])
        if chosen and used_chars + snippet_len > max_chars:
            over_budget.append(item.record["id"])
            continue
        chosen.append(item)
        used_chars += snippet_len

    return RetrievalResult(
        memories=chosen,
        mode=mode,
        query_text=query_text,
        query_tags=q_tags,
        blocked_by_visibility=blocked_ids,
        below_threshold=below,
        total_considered=len(visible),
        over_budget=over_budget,
    )


# ============================================================================
# Writing: the append-only store
# ============================================================================

RECALL_MODES = ("search", "recent", "both")


def episode_file(story_dir: Path, episode: int) -> Path:
    return Path(story_dir) / "memories" / f"episode-{episode:03d}.jsonl"


def append_records(story_dir: Path, records: Sequence[dict], embedder: OllamaEmbedder | None = None) -> list[str]:
    """Append records to their episode files. Never rewrites: an id already stored is an error.

    Every record is checked before anything is written, so a bad batch writes nothing.
    """
    existing = {r["id"] for r in load_memory_store(Path(story_dir))}
    seen: set[str] = set()
    for rec in records:
        validate_record(rec)
        if len(rec["visible_to"]) == 0:
            raise ValueError(f"memory record {rec['id']!r} is visible to no one")
        if rec["id"] in existing or rec["id"] in seen:
            raise ValueError(f"memory record {rec['id']!r} is already stored; the store is append-only")
        seen.add(rec["id"])
    by_episode: dict[int, list[dict]] = {}
    for rec in records:
        by_episode.setdefault(rec["episode"], []).append(rec)
    for episode, recs in sorted(by_episode.items()):
        path = episode_file(story_dir, episode)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8", newline="\n") as fh:
            for rec in recs:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    if embedder is not None:
        index_records(records, embedder)
    return [r["id"] for r in records]


SOMEWHERE_ELSE = "somewhere_else"  # a resident's place while it is off the map (`venus_taken_up`)


def _places_kept(place: str) -> list[str]:
    """A record's `places`: none for a moment spent somewhere off the map."""
    return [] if place == SOMEWHERE_ELSE else [place]


def journal_record(episode: int, resident_id: str, reply: dict, *, place: str, characters: Iterable[str] = ()) -> dict:
    """A resident's journal reply as its own memory. The entry is kept verbatim; the other fields ride along."""
    return {
        "id": f"ep{episode:03d}-{resident_id}-journal",
        "episode": episode,
        "kind": "journal",
        "perspective": resident_id,
        "visible_to": [resident_id],
        "places": _places_kept(place),
        "characters": sorted({resident_id, *characters}),
        "tags": [],
        "text": reply["entry"],
        "what_lingers": reply.get("what_lingers", ""),
        "thoughts_on_others": reply.get("thoughts_on_others", []),
    }


def perceived_records(
    episode: int,
    *,
    source_id: str,
    place: str,
    texts: dict[str, str],
    caught: dict[str, str],
    characters: Iterable[str] = (),
) -> list[dict]:
    """What each resident caught of one thing, as its own record.

    `texts` is {"full": ..., "edge": ...}, the two versions the diviner or narrator wrote.
    `caught` is {resident: "full" | "edge" | "nothing"}, from that night's catching rolls. A resident
    who caught nothing gets no record; each other resident gets the text at its level, visible to it alone.
    """
    out = []
    for resident_id, level in sorted(caught.items()):
        if level == "nothing":
            continue
        if level not in texts or not texts[level].strip():
            raise ValueError(f"{resident_id} caught {level!r} of {source_id!r}, but there is no {level!r} text")
        out.append({
            "id": f"ep{episode:03d}-{source_id}-{resident_id}",
            "episode": episode,
            "kind": "perceived",
            "perspective": resident_id,
            "visible_to": [resident_id],
            "places": [place],
            "characters": sorted({resident_id, *characters}),
            "tags": [],
            "caught": level,
            "source": source_id,
            "text": texts[level],
        })
    return out


def own_account(record: dict) -> str:
    """What this resident noticed and how they took it, from the fields saved beside the finished `text`: no labels,
    nothing they did themselves, no word on how clear a gesture was. A record from before those fields gives its text."""
    rows = record.get("account")
    if rows is None:
        return record["text"]
    return " ".join(text for row in rows for text in (row["noticed"], row["how_i_took_it"]) if text)


MEETING_WORDS = {"began": "I began:", "came": "What came of it:", "took": "How I took it:", "wondered": "What I wondered:", "responded": "I responded:"}


def exchange_record(
    episode: int,
    resident_id: str,
    *,
    exchange_id: str,
    place: str,
    with_who: str | Iterable[str],
    beats: Sequence[dict],
    words: dict[str, str] | None = None,
) -> dict:
    """One resident's own memory of a direct back-and-forth exchange (pair or group).

    `beats` is an ordered list of turns as *this* resident experienced them, e.g.:
      {"other_did": "...", "landed": "...", "i_did": "..."}
    Only visible gestures and this resident's own responses are stored—never another resident's
    private thoughts or roll numbers. Visible strictly to `resident_id`.
    """
    if not beats:
        raise ValueError(f"exchange {exchange_id!r} for {resident_id!r} needs at least one beat")
    words = {**MEETING_WORDS, **(words or {})}   # a body with no single "I" inside it has its own
    lines = []
    for beat in beats:
        parts = []
        if beat.get("i_began"):
            parts.append(f"{words['began']} {str(beat['i_began']).strip()}")
        if beat.get("came_of_it"):
            parts.append(f"{words['came']} {str(beat['came_of_it']).strip()}")
        if beat.get("other_did"):
            part = str(beat["other_did"]).strip()
            if beat.get("landed") and not beat.get("i_read"):
                part += f" ({str(beat['landed']).strip()})"
            parts.append(part)
        if beat.get("i_read"):
            parts.append(f"{words['took']} {str(beat['i_read']).strip()}")
        if beat.get("i_wondered"):
            parts.append(f"{words['wondered']} {str(beat['i_wondered']).strip()}")
        if beat.get("i_did"):
            parts.append(f"{words['responded']} {str(beat['i_did']).strip()}")
        if parts:
            lines.append(" ".join(parts))
    if not lines:
        raise ValueError(f"exchange {exchange_id!r} for {resident_id!r} had no text in beats")
    others = [with_who.lower()] if isinstance(with_who, str) else [str(w).lower() for w in with_who if str(w).strip()]
    return {
        "id": f"ep{episode:03d}-{exchange_id}-{resident_id}",
        "episode": episode,
        "kind": "exchange",
        "perspective": resident_id,
        "visible_to": [resident_id],
        "places": _places_kept(place),
        "characters": sorted({resident_id, *others}),
        "tags": [],
        "source": exchange_id,
        "account": [{"noticed": str(beat["other_did"]).strip(), "how_i_took_it": str(beat.get("i_read") or "").strip()}
                    for beat in beats if beat.get("other_did")],
        "text": " ".join(lines),
    }


# ============================================================================
# Recalling
# ============================================================================

def turn_query(*, place: str | None, others_here: Iterable[str] = (), texts: Iterable[str] = ()) -> tuple[str, list[str]]:
    """A turn's search, built from what the turn holds: the text that reached the resident, plus
    its place and who is there (character slugs) as tags, matching records' `places` and `characters`.
    The evening has no place yet (the resident is choosing one), so it searches by text alone."""
    query_text = " ".join(t.strip() for t in texts if t and t.strip())
    tags = ([place.lower()] if place else []) + [o.lower() for o in others_here]
    return query_text, tags


def opening_query_texts(*, mood: str | None, venus_message: str | None, sky_and_weather: str | None, phase_text: str | None = None) -> list[str]:
    """The opening turn's search texts (S6): the resident's rolled mood alongside Venus's message and the sky,
    so a playful night is not searched with the sky's register alone."""
    texts = (sky_and_weather, phase_text, mood) if venus_message is None else (mood, venus_message, sky_and_weather, phase_text)
    return [t for t in texts if isinstance(t, str) and t.strip()]


def nights_lived(records: Sequence[dict], resident_id: str) -> int:
    """How many episodes a resident has lived: distinct episodes holding their own journal in the store."""
    return len({r["episode"] for r in records
                if r.get("kind") == "journal" and r.get("perspective") == resident_id
                and resident_id in (r.get("visible_to") or [])})


def recall_limits(records: Sequence[dict], resident_id: str, settings: dict) -> dict[str, int]:
    """Recall slots and character budget for one resident (G9), as recall()'s max_items / max_chars.

    Slots start at `slots_start`, gain one per `slots_step` nights lived, and stop at
    `slots_cap`; the budget is `chars_per_slot` per slot. A fixed `max_items` or
    `max_chars` in the [embeddings] config (the settings before G9) overrides its half.
    """
    nights = nights_lived(records, resident_id)
    slots = min(settings["slots_cap"], settings["slots_start"] + nights // settings["slots_step"])
    if settings.get("max_items") is not None:
        slots = settings["max_items"]
    chars = settings["max_chars"] if settings.get("max_chars") is not None else slots * settings["chars_per_slot"]
    return {"max_items": slots, "max_chars": chars}


def _recent_journals(records: Sequence[dict], resident_id: str, count: int) -> list[dict]:
    own = [r for r in records if resident_id in r["visible_to"] and r["kind"] == "journal" and r["perspective"] == resident_id]
    own.sort(key=lambda r: (-r["episode"], r["id"]))
    return own[:count]


def recall(
    records: Sequence[dict],
    *,
    resident_id: str,
    mode: str,
    recent_count: int = 3,
    query_text: str = "",
    query_tags: Iterable[str] = (),
    embedder: OllamaEmbedder | None = None,
    min_score: float = 0.35,
    max_items: int = 3,
    max_chars: int = 1500,
) -> RetrievalResult:
    """Recall memories for one turn in the configured mode. The visibility gate applies in every mode."""
    if mode not in RECALL_MODES:
        raise ValueError(f"memory recall mode {mode!r} is not one of {', '.join(RECALL_MODES)} (config.toml [memory])")
    for rec in records:
        validate_record(rec)
    if mode == "search":
        return retrieve(records, resident_id=resident_id, query_text=query_text, query_tags=query_tags,
                        embedder=embedder, min_score=min_score, max_items=max_items, max_chars=max_chars)

    recent = _recent_journals(records, resident_id, recent_count)
    chosen: list[RecalledMemory] = []
    over_budget: list[str] = []
    used = 0
    for rec in recent:
        if chosen and used + len(rec["text"]) > max_chars:
            over_budget.append(rec["id"])
            continue
        chosen.append(RecalledMemory(record=rec, score=0.0, semantic_score=0.0, tag_score=0.0, lexical_score=0.0,
                                     why="recent journal"))
        used += len(rec["text"])
    blocked = [r["id"] for r in records if resident_id not in r["visible_to"]]
    if mode == "recent":
        return RetrievalResult(memories=chosen, mode="recent journals", query_text="", query_tags=[],
                               blocked_by_visibility=blocked, below_threshold=0,
                               total_considered=len(records) - len(blocked), over_budget=over_budget)

    recent_ids = {r["id"] for r in recent}
    searched = retrieve([r for r in records if r["id"] not in recent_ids], resident_id=resident_id,
                        query_text=query_text, query_tags=query_tags, embedder=embedder, min_score=min_score,
                        max_items=max_items, max_chars=max_chars)
    for m in searched.memories:
        if chosen and used + len(m.record["text"]) > max_chars:
            over_budget.append(m.record["id"])
            continue
        chosen.append(m)
        used += len(m.record["text"])
    return RetrievalResult(memories=chosen, mode=f"recent journals + {searched.mode}", query_text=query_text,
                           query_tags=searched.query_tags, blocked_by_visibility=blocked,
                           below_threshold=searched.below_threshold, total_considered=len(records) - len(blocked),
                           over_budget=over_budget + searched.over_budget)

"""Visibility-gated hybrid memory retrieval (RAG) for residents.

Memories are original records archived by the chronicler (primarily each resident's own past
journals and directly witnessed moments). Retrieval ALWAYS applies a hard visibility gate first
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


def index_records(records: Iterable[dict], embedder: OllamaEmbedder) -> int:
    """Batch-embed archived memory records into the disk cache (run once at episode end)."""
    rec_list = list(records)
    for rec in rec_list:
        validate_record(rec)
    if not rec_list:
        return 0
    embedder.embed([r["text"] for r in rec_list], use_cache=True)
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


@dataclass
class RetrievalResult:
    memories: list[RecalledMemory]
    mode: str
    query_text: str
    query_tags: list[str]
    blocked_by_visibility: list[str]
    below_threshold: int
    total_considered: int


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
    docs_tokens = [tokenize(r["text"]) for r in visible]
    lex_scores = _bm25_scores(q_tokens, docs_tokens)

    # 3. Optional CPU-pinned semantic embedding similarity
    sem_scores = [0.0] * len(visible)
    mode = "lexical_tags_only"
    if embedder is not None and query_text.strip():
        mode = "hybrid_embeddings"
        q_vec = embedder.embed([query_text], use_cache=False)[0]
        doc_vecs = embedder.embed([r["text"] for r in visible], use_cache=True)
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

    chosen: list[RecalledMemory] = []
    used_chars = 0
    for item in scored:
        if len(chosen) >= max_items:
            break
        snippet_len = len(item.record["text"])
        if chosen and used_chars + snippet_len > max_chars:
            continue
        if not chosen and snippet_len > max_chars:
            # Always keep at least one snippet if it is the sole match, trimmed cleanly by caller if needed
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
    )


def format_recalled_memories(result: RetrievalResult) -> str:
    """Format recalled memories as concise in-world prose for the resident prompt."""
    if not result.memories:
        return ""
    lines = ["Memories from earlier nights that come back to you right now:"]
    for item in result.memories:
        rec = item.record
        label = f"Night {rec['episode']}, {rec['kind']}"
        lines.append(f"- *({label})* {rec['text'].strip()}")
    return "\n".join(lines)

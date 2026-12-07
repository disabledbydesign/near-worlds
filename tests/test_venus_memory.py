"""Automated tests for tools/venus_memory.py (visibility-gated hybrid RAG)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import venus_memory as vm  # noqa: E402


RECORDS = [
    {
        "id": "ep002-cat-porch",
        "episode": 2,
        "kind": "your journal",
        "perspective": "cat",
        "visible_to": ["cat"],
        "places": ["Porch"],
        "characters": ["cat"],
        "tags": ["porch", "lantern", "dust"],
        "text": "Heard dry papery wings brushing the porch lantern glass, leaving pale violet dust.",
    },
    {
        "id": "ep001-cat-sleep",
        "episode": 1,
        "kind": "your journal",
        "perspective": "cat",
        "visible_to": ["cat"],
        "places": ["Indoors (The Study)"],
        "characters": ["cat"],
        "tags": ["study", "sleep", "monitor"],
        "text": "Curled up asleep across the warm desk keyboard beside the humming monitor.",
    },
    {
        "id": "ep002-octopus-secret",
        "episode": 2,
        "kind": "octopus journal",
        "perspective": "octopus",
        "visible_to": ["octopus"],
        "places": ["Porch"],
        "characters": ["octopus"],
        "tags": ["porch", "lantern", "dust"],
        "text": "Heard dry papery wings brushing the porch lantern glass, leaving pale violet dust. SECRET.",
    },
]


def _make_fake_embedder(tmp_path: Path):
    """Deterministic toy embedder mapping semantic concepts onto 3D vectors and recording payloads."""
    calls: list[dict] = []

    def vector_for(text: str) -> list[float]:
        low = text.lower()
        # Axis 0: porch/wings/lantern/flutter/dust; Axis 1: sleep/keyboard/warm; Axis 2: water/stone
        v0 = 1.0 if any(w in low for w in ("wing", "flutter", "lantern", "dust", "moth", "papery")) else 0.05
        v1 = 1.0 if any(w in low for w in ("sleep", "curled", "keyboard", "warm", "monitor")) else 0.05
        v2 = 1.0 if any(w in low for w in ("stone", "dock", "water")) else 0.05
        return [v0, v1, v2]

    def transport(payload: dict) -> list[list[float]]:
        calls.append(payload)
        return [vector_for(t) for t in payload["input"]]

    embedder = vm.OllamaEmbedder(
        model="nomic-embed-text",
        num_gpu=0,
        cache_dir=tmp_path / "cache",
        transport=transport,
    )
    return embedder, calls


def test_visibility_gate_blocks_private_records_before_scoring(tmp_path):
    embedder, calls = _make_fake_embedder(tmp_path)
    result = vm.retrieve(
        RECORDS,
        resident_id="cat",
        query_text="Heard dry papery wings brushing the porch lantern glass, leaving pale violet dust.",
        query_tags=["porch", "lantern", "dust"],
        embedder=embedder,
        min_score=0.35,
    )
    returned_ids = [m.record["id"] for m in result.memories]
    assert "ep002-cat-porch" in returned_ids
    assert "ep002-octopus-secret" not in returned_ids
    assert result.blocked_by_visibility == ["ep002-octopus-secret"]
    # Verify the private Octopus record text was NEVER even sent to the embedder
    embedded_inputs = [t for c in calls for t in c["input"]]
    assert all("SECRET" not in t for t in embedded_inputs)


def test_ollama_payload_pins_num_gpu_zero_and_uses_disk_cache(tmp_path):
    embedder, calls = _make_fake_embedder(tmp_path)
    # Index once at episode end
    indexed = vm.index_records([RECORDS[0], RECORDS[1]], embedder)
    assert indexed == 2
    assert len(calls) == 1
    assert calls[0]["options"] == {"num_gpu": 0}
    assert calls[0]["model"] == "nomic-embed-text"

    # Re-create embedder pointing at the same disk cache; querying should ONLY embed the query text, not cached docs
    embedder2, calls2 = _make_fake_embedder(tmp_path)
    result = vm.retrieve(
        [RECORDS[0], RECORDS[1]],
        resident_id="cat",
        query_text="A silent flutter of wings near the dark porch eaves",
        query_tags=["porch"],
        embedder=embedder2,
        min_score=0.40,
    )
    assert len(calls2) == 1
    assert calls2[0]["input"] == ["A silent flutter of wings near the dark porch eaves"]
    assert [m.record["id"] for m in result.memories] == ["ep002-cat-porch"]
    assert result.below_threshold == 1  # ep001-cat-sleep filtered out below threshold


def test_semantic_match_surfaces_poetic_echo_without_exact_words(tmp_path):
    embedder, _ = _make_fake_embedder(tmp_path)
    # Query uses "moth" and "flutter" (neither word is literally in ep002-cat-porch)
    result = vm.retrieve(
        [RECORDS[0], RECORDS[1]],
        resident_id="cat",
        query_text="A faint moth fluttered softly above me.",
        query_tags=[],
        embedder=embedder,
        min_score=0.40,
    )
    assert [m.record["id"] for m in result.memories] == ["ep002-cat-porch"]
    assert result.memories[0].semantic_score > 0.9


def test_lexical_fallback_works_offline_and_respects_budget():
    result = vm.retrieve(
        RECORDS,
        resident_id="cat",
        query_text="dry papery wings porch lantern dust",
        query_tags=["porch", "lantern"],
        embedder=None,
        min_score=0.25,
        max_items=1,
        max_chars=200,
    )
    assert result.mode == "lexical_tags_only"
    assert [m.record["id"] for m in result.memories] == ["ep002-cat-porch"]
    assert result.blocked_by_visibility == ["ep002-octopus-secret"]
    formatted = vm.format_recalled_memories(result)
    assert "Night 2, your journal" in formatted
    assert "SECRET" not in formatted

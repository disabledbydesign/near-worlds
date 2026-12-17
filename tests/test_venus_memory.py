"""Automated tests for tools/venus_memory.py (visibility-gated hybrid RAG)."""
import sys

import pytest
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
    assert all("SECRET" not in m.record["text"] for m in result.memories)


def test_best_match_is_kept_whole_even_if_over_budget():
    long_journal = dict(RECORDS[0], id="ep003-cat-long", episode=3, text="Porch lantern dust. " * 120)
    assert len(long_journal["text"]) > 1500
    kwargs = dict(resident_id="cat", query_text="porch lantern dust", query_tags=["porch", "lantern", "dust"],
                  embedder=None, min_score=0.25, max_items=3, max_chars=1500)

    alone = vm.retrieve([long_journal], **kwargs)
    assert [m.record["id"] for m in alone.memories] == ["ep003-cat-long"]
    assert alone.memories[0].record["text"] == long_journal["text"]  # whole, not cut

    both = vm.retrieve([long_journal, RECORDS[0]], **kwargs)
    ids = [m.record["id"] for m in both.memories]
    # The first-ranked is always kept; anything left out for space is counted, never silently lost.
    assert len(ids) >= 1
    assert set(ids) | set(both.over_budget) == {"ep003-cat-long", "ep002-cat-porch"}


# ---- The store, its records, and recall modes ----

JOURNAL_REPLY = {"entry": "I sat on the porch rail and watched the mist.", "what_lingers": "the mist", "thoughts_on_others": []}


def test_store_is_append_only_and_checks_the_whole_batch_first(tmp_path):
    rec = vm.journal_record(3, "cat", JOURNAL_REPLY, place="The Porch")
    assert vm.append_records(tmp_path, [rec]) == ["ep003-cat-journal"]
    assert vm.episode_file(tmp_path, 3).name == "episode-003.jsonl"
    bad = dict(vm.journal_record(4, "cat", JOURNAL_REPLY, place="The Porch"))
    with pytest.raises(ValueError, match="already stored"):
        vm.append_records(tmp_path, [bad, rec])
    assert not vm.episode_file(tmp_path, 4).exists()  # nothing from the failed batch was written
    assert [r["id"] for r in vm.load_memory_store(tmp_path)] == ["ep003-cat-journal"]


def test_perceived_records_follow_the_catching_rolls(tmp_path):
    recs = vm.perceived_records(
        5, source_id="h2", place="The Porch",
        texts={"full": "A moth's dry wingbeats by the lantern.", "edge": "A faint papery sound."},
        caught={"cat": "full", "inkblob": "edge", "octopus": "nothing"},
    )
    by = {r["perspective"]: r for r in recs}
    assert set(by) == {"cat", "inkblob"}
    assert by["cat"]["visible_to"] == ["cat"] and "wingbeats" in by["cat"]["text"]
    assert by["inkblob"]["text"] == "A faint papery sound."
    vm.append_records(tmp_path, recs)
    stored = vm.load_memory_store(tmp_path)
    octo = vm.recall(stored, resident_id="octopus", mode="search", query_text="moth wingbeats lantern", min_score=0.0)
    assert octo.memories == [] and len(octo.blocked_by_visibility) == 2
    with pytest.raises(ValueError, match="no 'edge' text"):
        vm.perceived_records(5, source_id="h3", place="The Porch", texts={"full": "x"}, caught={"cat": "edge"})


def test_turn_query_uses_the_turns_own_place_people_and_text():
    text, tags = vm.turn_query(place="The Porch", others_here=["inkblob"], texts=["dry wingbeats", "", "mist"])
    assert text == "dry wingbeats mist" and tags == ["the porch", "inkblob"]
    assert vm.turn_query(place=None, texts=["sky"]) == ("sky", [])


def test_recall_modes():
    recs = [vm.journal_record(n, "cat", dict(JOURNAL_REPLY, entry=f"Night {n}: the mist on the porch."), place="The Porch")
            for n in range(1, 6)]
    recs.append(vm.journal_record(2, "octopus", dict(JOURNAL_REPLY, entry="My secret stone by the dock."), place="The Dock"))
    recent = vm.recall(recs, resident_id="cat", mode="recent", recent_count=2)
    assert [m.record["episode"] for m in recent.memories] == [5, 4]
    assert all(m.why == "recent journal" for m in recent.memories)
    both = vm.recall(recs, resident_id="cat", mode="both", recent_count=2, query_text="mist porch",
                     query_tags=["the porch"], min_score=0.0, max_items=1)
    assert [m.why for m in both.memories] == ["recent journal", "recent journal", "search"]
    assert both.memories[2].record["episode"] not in (5, 4)
    assert "ep002-octopus-journal" in both.blocked_by_visibility
    with pytest.raises(ValueError, match="config.toml"):
        vm.recall(recs, resident_id="cat", mode="dreams")


def test_exchange_record_stores_back_and_forth_for_one_resident_only(tmp_path):
    rec = vm.exchange_record(
        4, "cat",
        exchange_id="ex1",
        place="The Dock",
        with_who="octopus",
        beats=[
            {
                "other_did": "Octopus slid two smooth river stones onto the wet plank.",
                "landed": "clear invitation to look closer",
                "i_did": "I tapped the brighter stone once with a front paw and stepped back.",
            },
            {
                "other_did": "Octopus nudged the stone closer and flicked water toward the lantern.",
                "i_did": "I sat down on my tail and watched.",
            },
        ],
    )
    assert rec["id"] == "ep004-ex1-cat"
    assert rec["kind"] == "exchange"
    assert rec["visible_to"] == ["cat"]
    assert rec["places"] == ["The Dock"]
    assert rec["characters"] == ["cat", "octopus"]
    assert "two smooth river stones" in rec["text"]
    assert "(clear invitation to look closer)" in rec["text"]
    assert "I responded: I tapped the brighter stone" in rec["text"]

    vm.append_records(tmp_path, [rec])
    stored = vm.load_memory_store(tmp_path)

    # Cat recalls the exchange when back at The Dock with Octopus
    q_text, q_tags = vm.turn_query(place="The Dock", others_here=["octopus"], texts=["smooth stone"])
    cat_hit = vm.recall(stored, resident_id="cat", mode="search", query_text=q_text, query_tags=q_tags, min_score=0.2)
    assert [m.record["id"] for m in cat_hit.memories] == ["ep004-ex1-cat"]
    assert set(cat_hit.memories[0].matched_tags) == {"the dock", "octopus"}

    # Octopus CANNOT see Cat's exchange memory
    octo_hit = vm.recall(stored, resident_id="octopus", mode="search", query_text=q_text, query_tags=q_tags, min_score=0.0)
    assert octo_hit.memories == []
    assert octo_hit.blocked_by_visibility == ["ep004-ex1-cat"]

    with pytest.raises(ValueError, match="at least one beat"):
        vm.exchange_record(4, "cat", exchange_id="ex2", place="The Dock", with_who="octopus", beats=[])


def test_searchable_text_indexes_thoughts_on_others_and_what_lingers_without_altering_text(tmp_path):
    embedder, _ = _make_fake_embedder(tmp_path)
    reply = {
        "entry": "A quiet night on the floorboards.",
        "what_lingers": "the faint flutter of papery moth wings",
        "thoughts_on_others": [{"who": "octopus", "impression": "seemed oddly watchful by the wet stones"}],
    }
    rec = vm.journal_record(3, "cat", reply, place="The Study", characters=["octopus"])
    assert rec["text"] == "A quiet night on the floorboards."

    # Semantic search matches what_lingers ("moth wings") even though entry doesn't mention it
    hit_sem = vm.retrieve(
        [rec],
        resident_id="cat",
        query_text="A moth fluttered softly overhead",
        embedder=embedder,
        min_score=0.4,
    )
    assert [m.record["id"] for m in hit_sem.memories] == ["ep003-cat-journal"]
    assert hit_sem.memories[0].record["text"] == "A quiet night on the floorboards."

    # Lexical search matches thoughts_on_others ("watchful", "stones")
    hit_lex = vm.retrieve(
        [rec],
        resident_id="cat",
        query_text="watchful by the stones",
        query_tags=["octopus"],
        embedder=None,
        min_score=0.2,
    )
    assert [m.record["id"] for m in hit_lex.memories] == ["ep003-cat-journal"]
    assert "watchful" in hit_lex.memories[0].matched_terms


# G9: recall grows with the nights a resident has lived.

def _journals(resident_id, episodes):
    return [vm.journal_record(n, resident_id, {"entry": f"Night {n}."}, place="The Study") for n in episodes]


G9_SETTINGS = {"slots_start": 3, "slots_step": 20, "slots_cap": 8, "chars_per_slot": 800}


def test_nights_lived_counts_own_journal_episodes_only():
    records = _journals("cat", [1, 2, 2, 5]) + _journals("octopus", range(1, 30))
    records.append({**_journals("cat", [9])[0], "kind": "perceived"})
    records.append({**_journals("octopus", [40])[0], "visible_to": ["octopus", "cat"]})
    assert vm.nights_lived(records, "cat") == 3
    assert vm.nights_lived(records, "octopus") == 30
    assert vm.nights_lived([], "cat") == 0


@pytest.mark.parametrize("nights, slots", [(0, 3), (19, 3), (20, 4), (59, 5), (100, 8), (400, 8)])
def test_recall_limits_scale_with_nights_lived(nights, slots):
    limits = vm.recall_limits(_journals("cat", range(1, nights + 1)), "cat", G9_SETTINGS)
    assert limits == {"max_items": slots, "max_chars": slots * 800}


def test_recall_limits_fixed_keys_override_their_half():
    records = _journals("cat", range(1, 41))  # 40 nights: 5 slots
    assert vm.recall_limits(records, "cat", {**G9_SETTINGS, "max_items": 3}) == {"max_items": 3, "max_chars": 2400}
    assert vm.recall_limits(records, "cat", {**G9_SETTINGS, "max_chars": 1500}) == {"max_items": 5, "max_chars": 1500}
    assert vm.recall_limits(records, "cat", {**G9_SETTINGS, "max_items": 3, "max_chars": 1500}) == {"max_items": 3, "max_chars": 1500}


def test_embedding_settings_defaults_and_validation(monkeypatch):
    import config
    monkeypatch.setattr(config, "_merged_section", lambda section: {})
    settings = config.embedding_settings()
    assert {k: settings[k] for k in G9_SETTINGS} == G9_SETTINGS
    assert "max_items" not in settings and "max_chars" not in settings
    monkeypatch.setattr(config, "_merged_section", lambda section: {"max_items": 3, "max_chars": 1500})
    assert vm.recall_limits([], "cat", config.embedding_settings()) == {"max_items": 3, "max_chars": 1500}
    for bad in ({"slots_step": 0}, {"chars_per_slot": "800"}, {"slots_cap": 2}):
        monkeypatch.setattr(config, "_merged_section", lambda section, bad=bad: bad)
        with pytest.raises(ValueError):
            config.embedding_settings()


def test_recall_uses_scaled_limits():
    records = _journals("cat", range(1, 21))  # 20 nights: 4 slots
    result = vm.recall(records, resident_id="cat", mode="recent", recent_count=10, **vm.recall_limits(records, "cat", G9_SETTINGS))
    assert len(result.memories) == 10  # recent mode keeps its own count; short entries fit the 3200-char budget
    result = vm.recall(records, resident_id="cat", mode="search", query_text="Night", query_tags=[], embedder=None,
                       min_score=0.0, **vm.recall_limits(records, "cat", G9_SETTINGS))
    assert len(result.memories) == 4

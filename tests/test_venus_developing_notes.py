"""Lifecycle, visibility and retrieval contracts for private developing notes."""
import copy
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import venus_developing_notes as dn  # noqa: E402
import venus_memory as vm  # noqa: E402


def note(number, text="hesitation by water", *, status="quiet", episode="episode-001"):
    return {"id": f"note-{number:03d}", "status": status, "text": text,
            "related_fields": ["emergent_traits"], "related_residents": [],
            "experiences": [{"episode_id": episode, "experience": "You paused by water."}]}


def test_note_lifecycle_retains_experience_and_applies_only_to_copy():
    before = [note(1, status="active")]
    original = copy.deepcopy(before)
    edits = {"append": [{"text": "You draw closer.", "related_fields": ["emergent_traits", "relationship_updates"],
                         "related_residents": ["moth"], "experiences_append": [{"episode_id": "episode-002", "experience": "You approached together."}]}],
             "revise": [{"id": "note-001", "text": "You now pause less.", "status": "quiet",
                         "experiences_append": [{"episode_id": "episode-002", "experience": "You approached."}]}]}
    after = dn.apply_edits(before, edits, allowed_episodes={"episode-001", "episode-002"}, eligible_residents={"moth"}, visible_quiet_ids=set())
    assert before == original
    assert after[0]["status"] == "quiet"
    assert [e["episode_id"] for e in after[0]["experiences"]] == ["episode-001", "episode-002"]
    assert after[1]["id"] == "note-002"
    assert dn.soft_guides(after)["relationships"]["moth"]["count"] == 1
    with pytest.raises(ValueError, match="shown in full"):
        dn.apply_edits(after, {"append": [], "revise": [{"id": "note-001", "status": "active"}]},
                       allowed_episodes={"episode-002"}, eligible_residents={"moth"}, visible_quiet_ids=set())
    revived = dn.apply_edits(after, {"append": [], "revise": [{"id": "note-001", "status": "active"}]},
                             allowed_episodes={"episode-002"}, eligible_residents={"moth"}, visible_quiet_ids={"note-001"})
    assert revived[0]["experiences"] == after[0]["experiences"]


def test_world_knowledge_notes_share_lifecycle_and_count_in_each_guide():
    addition = {"text": "You wonder where the path leads.",
                "related_fields": ["world_knowledge", "emergent_traits", "relationship_updates"],
                "related_residents": ["moth"],
                "experiences_append": [{"episode_id": "episode-001", "experience": "You followed the path together."}]}
    fields_schema = dn.edit_schema()["properties"]["append"]["items"]["properties"]["related_fields"]
    assert "world_knowledge" in fields_schema["items"]["enum"]
    active = dn.apply_edits([], {"append": [addition], "revise": []},
                            allowed_episodes={"episode-001"}, eligible_residents={"moth"}, visible_quiet_ids=set())
    assert dn.soft_guides(active) == {"world_knowledge": {"count": 1, "guide": 8},
                                      "emergent_traits": {"count": 1, "guide": 8},
                                      "relationships": {"moth": {"count": 1, "guide": 3}}}
    quiet = dn.apply_edits(active, {"append": [], "revise": [{"id": "note-001", "status": "quiet"}]},
                           allowed_episodes={"episode-001"}, eligible_residents={"moth"}, visible_quiet_ids=set())
    assert dn.soft_guides(quiet)["world_knowledge"]["count"] == 0
    matches = dn.recall_matches(quiet, resident="cat", recalled_episode_ids={"episode-001"})
    assert matches["quiet_note_matches"][0]["related_fields"] == addition["related_fields"]
    revived = dn.apply_edits(quiet, {"append": [], "revise": [{"id": "note-001", "status": "active"}]},
                             allowed_episodes={"episode-001"}, eligible_residents={"moth"}, visible_quiet_ids={"note-001"})
    assert dn.soft_guides(revived)["world_knowledge"]["count"] == 1


def test_rejects_unsupported_sources_and_missing_relationship_target():
    base = {"text": "You wait.", "related_fields": ["relationship_updates"], "related_residents": [],
            "experiences_append": [{"episode_id": "episode-001", "experience": "You waited."}]}
    with pytest.raises(ValueError, match="at least one related resident"):
        dn.apply_edits([], {"append": [base], "revise": []}, allowed_episodes={"episode-001"}, eligible_residents={"moth"}, visible_quiet_ids=set())
    base["related_residents"] = ["moth"]
    with pytest.raises(ValueError, match="not supplied"):
        dn.apply_edits([], {"append": [base], "revise": []}, allowed_episodes=set(), eligible_residents={"moth"}, visible_quiet_ids=set())


def test_recall_previews_pagination_and_ids_are_scoped():
    notes = [note(i) for i in range(1, 8)] + [note(8, status="active")]
    first = dn.recall_matches(notes, resident="cat", recalled_episode_ids={"episode-001"})
    assert [x["id"] for x in first["quiet_note_matches"]] == [f"note-{i:03d}" for i in range(1, 6)]
    second = dn.recall_matches(notes, resident="cat", recalled_episode_ids={"episode-001"}, cursor=first["next_cursor"])
    assert [x["id"] for x in second["quiet_note_matches"]] == ["note-006", "note-007"]
    with pytest.raises(ValueError, match="cursor"):
        dn.recall_matches(notes, resident="moth", recalled_episode_ids={"episode-001"}, cursor=first["next_cursor"])
    with pytest.raises(ValueError, match="cursor"):
        dn.recall_matches(notes, resident="cat", recalled_episode_ids={"episode-002"}, cursor=first["next_cursor"])
    with pytest.raises(ValueError, match="unavailable"):
        dn.search_quiet(notes, [{"id": "note-001"}], resident="cat", recalled_episode_ids=set(), visible_note_ids=set())
    full = dn.search_quiet(notes, [{"id": "note-001"}], resident="cat", recalled_episode_ids=set(), visible_note_ids={"note-001"})
    assert full[0]["notes"] == [notes[0]]


def test_semantic_search_ranks_by_meaning_and_pages(tmp_path):
    calls = []
    def transport(payload):
        calls.append(payload)
        return [[1, 0] if ("water" in text or "lake" in text) else [0, 1] for text in payload["input"]]
    embedder = vm.OllamaEmbedder(cache_dir=tmp_path, transport=transport)
    notes = [note(1, "You wait by the lake."), note(2, "You rest in a tree.")]
    first = dn.search_quiet(notes, [{"query": "water", "cursor": None}], resident="cat", recalled_episode_ids=set(), visible_note_ids=set(), embedder=embedder, page_size=1)[0]
    assert first["mode"] == "hybrid_embeddings"
    assert first["notes"][0]["id"] == "note-001"
    assert all(call["options"]["num_gpu"] == 0 for call in calls)


def test_search_fallback_and_stale_query_cursor():
    class Unavailable:
        def embed(self, *args, **kwargs):
            raise RuntimeError("offline")
    notes = [note(i) for i in range(1, 7)]
    first = dn.search_quiet(notes, [{"query": "water", "cursor": None}], resident="cat", recalled_episode_ids=set(), visible_note_ids=set(), embedder=Unavailable())[0]
    assert first["mode"] == "lexical_only"
    changed = copy.deepcopy(notes)
    changed[0]["text"] = "A changed note by water"
    with pytest.raises(ValueError, match="cursor"):
        dn.search_quiet(changed, [{"query": "water", "cursor": first["next_cursor"]}], resident="cat", recalled_episode_ids=set(), visible_note_ids=set(), embedder=Unavailable())

"""Lifecycle, visibility and retrieval contracts for private developing notes."""
import copy
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import venus_developing_notes as dn  # noqa: E402
import venus_memory as vm  # noqa: E402


def test_resident_note_schema_emits_promote_first_and_append_experience_before_start():
    schema = json.loads(json.dumps(dn.edit_schema()))
    assert list(schema["properties"]) == schema["required"] == [
        "promote", "append_experience", "start", "set_status"]


def note(number, text="hesitation by water", *, status="quiet", episode="episode-001"):
    return {"id": f"note-{number:03d}", "status": status, "text": text,
            "related_fields": ["emergent_traits"], "related_residents": [],
            "experiences": [{"episode_id": episode, "experience": "You paused by water."}]}


def ops(start=(), append=(), status=()):
    return {"start": list(start), "append_experience": list(append), "set_status": list(status)}


def apply(notes, edits, *, allowed=("episode-001", "episode-002"), eligible=("moth",), full=()):
    return dn.apply_edits(notes, edits, allowed_episodes=set(allowed), eligible_residents=set(eligible),
                          visible_quiet_ids=set(full))


EP2 = [{"episode_id": "episode-002", "experience": "You paused again."}]


def test_note_lifecycle_retains_experience_and_applies_only_to_copy():
    before = [note(1, status="active")]
    original = copy.deepcopy(before)
    edits = ops(start=[{"text": "You drew closer.", "related_fields": ["emergent_traits", "relationship_updates"],
                        "related_residents": ["moth"], "experiences_append": [{"episode_id": "episode-002", "experience": "You approached together."}]}],
                append=[{"id": "note-001", "experiences_append": EP2}],
                status=[{"id": "note-001", "status": "quiet"}])
    after = apply(before, edits)
    assert before == original
    assert after[0]["status"] == "quiet"
    assert after[0]["text"] == before[0]["text"]
    assert [e["episode_id"] for e in after[0]["experiences"]] == ["episode-001", "episode-002"]
    assert after[1]["id"] == "note-002" and after[1]["status"] == "active"
    assert dn.soft_guides(after)["relationships"]["moth"]["count"] == 1
    with pytest.raises(ValueError, match="read in full"):
        apply(after, ops(status=[{"id": "note-001", "status": "active"}]))
    revived = apply(after, ops(status=[{"id": "note-001", "status": "active"}]), full={"note-001"})
    assert revived[0]["status"] == "active"
    assert revived[0]["experiences"] == after[0]["experiences"]


def test_append_experience_keeps_text_and_unions_tags():
    before = [note(1, status="active")]
    after = apply(before, ops(append=[{"id": "note-001", "experiences_append": EP2,
                                       "related_fields": ["emergent_traits", "relationship_updates"],
                                       "related_residents": ["moth"]}]))
    assert after[0]["text"] == "hesitation by water"
    assert after[0]["related_fields"] == ["emergent_traits", "relationship_updates"]
    assert after[0]["related_residents"] == ["moth"]
    assert after[0]["experiences"][-1] == EP2[0]
    plain = apply(before, ops(append=[{"id": "note-001", "experiences_append": EP2}]))
    assert plain[0]["related_fields"] == ["emergent_traits"] and plain[0]["related_residents"] == []
    with pytest.raises(ValueError, match="nonempty"):
        apply(before, ops(append=[{"id": "note-001", "experiences_append": []}]))
    with pytest.raises(ValueError, match="invalid"):
        apply(before, ops(append=[{"id": "note-001", "text": "Rewritten.", "experiences_append": EP2}]))
    with pytest.raises(ValueError, match="at least one related resident"):
        apply(before, ops(append=[{"id": "note-001", "experiences_append": EP2, "related_fields": ["relationship_updates"]}]))
    stray = apply(before, ops(append=[{"id": "note-001", "experiences_append": EP2, "related_residents": ["moth"]}]))
    assert stray == plain


def test_quiet_note_needs_full_read_for_append_and_reactivation():
    quiet = [note(1, status="quiet")]
    for edits in (ops(append=[{"id": "note-001", "experiences_append": EP2}]),
                  ops(status=[{"id": "note-001", "status": "active"}])):
        with pytest.raises(ValueError, match="read in full"):
            apply(quiet, edits)
    both = apply(quiet, ops(append=[{"id": "note-001", "experiences_append": EP2}],
                            status=[{"id": "note-001", "status": "active"}]), full={"note-001"})
    assert both[0]["status"] == "active" and len(both[0]["experiences"]) == 2
    with pytest.raises(ValueError, match="already quiet"):
        apply(quiet, ops(status=[{"id": "note-001", "status": "quiet"}]), full={"note-001"})


def test_unknown_and_duplicate_ids_are_rejected():
    active = [note(1, status="active"), note(2, status="active")]
    with pytest.raises(ValueError, match="is not one of this resident.s notes"):
        apply(active, ops(append=[{"id": "note-009", "experiences_append": EP2}]))
    with pytest.raises(ValueError, match="is not one of this resident.s notes"):
        apply(active, ops(status=[{"id": "note-009", "status": "quiet"}]))
    # Repeated append_experience items on one note merge in order.
    twice = apply(active, ops(append=[{"id": "note-001", "experiences_append": EP2}] * 2))
    assert len(twice[0]["experiences"]) == len(active[0]["experiences"]) + 2 * len(EP2)
    assert twice[0]["text"] == active[0]["text"]
    with pytest.raises(ValueError, match="more than once"):
        apply(active, ops(status=[{"id": "note-001", "status": "quiet"}] * 2))
    # Different notes, or one append_experience plus one set_status on the same note, are fine.
    fine = apply(active, ops(append=[{"id": "note-001", "experiences_append": EP2}, {"id": "note-002", "experiences_append": EP2}],
                             status=[{"id": "note-001", "status": "quiet"}]))
    assert [n["status"] for n in fine] == ["quiet", "active"]


def test_old_append_and_revise_shape_is_rejected():
    with pytest.raises(ValueError, match="start, append_experience, promote and set_status"):
        apply([note(1, status="active")], {"append": [], "revise": [{"id": "note-001", "status": "quiet"}]})
    schema = dn.edit_schema()
    assert set(schema["properties"]) == {"start", "append_experience", "promote", "set_status"}
    assert "text" not in schema["properties"]["append_experience"]["items"]["properties"]
    assert "revise" not in json.dumps(schema)


def test_world_knowledge_is_no_longer_a_note_field():
    addition = {"text": "You wondered where the path led.", "related_fields": ["world_knowledge"],
                "related_residents": [], "experiences_append": [{"episode_id": "episode-001", "experience": "You followed the path."}]}
    fields_schema = dn.edit_schema()["properties"]["start"]["items"]["properties"]["related_fields"]
    assert fields_schema["items"]["enum"] == ["emergent_traits", "relationship_updates", "world_hunch"]
    with pytest.raises(ValueError, match="related_fields"):
        apply([], ops(start=[addition]))
    with pytest.raises(ValueError, match="related_fields"):
        apply([note(1, status="active")], ops(append=[{"id": "note-001", "experiences_append": EP2, "related_fields": ["world_knowledge"]}]))
    guides = dn.soft_guides([note(1, status="active")])
    assert guides == {"emergent_traits": {"count": 1, "guide": 8}, "world_hunch": {"count": 0, "guide": 8}, "relationships": {}}


def test_legacy_world_knowledge_note_stays_readable_and_usable():
    legacy = {"id": "note-001", "status": "active", "text": "You suspected the lake listened back.",
              "related_fields": ["world_knowledge"], "related_residents": ["moth"],
              "experiences": [{"episode_id": "episode-001", "experience": "The lake hummed."}]}
    notes = [legacy, note(2, status="quiet")]
    assert dn.active_notes(notes) == [legacy]
    assert "world_knowledge" not in dn.soft_guides(notes)
    json.dumps(dn.active_notes(notes))
    extended = apply(notes, ops(append=[{"id": "note-001", "experiences_append": EP2, "related_fields": ["emergent_traits"]}]))
    assert extended[0]["text"] == legacy["text"]
    assert extended[0]["related_fields"] == ["world_knowledge", "emergent_traits"]
    assert extended[0]["related_residents"] == ["moth"]
    quieted = apply(extended, ops(status=[{"id": "note-001", "status": "quiet"}]))
    assert quieted[0]["status"] == "quiet"
    matches = dn.recall_matches(quieted, resident="cat", recalled_episode_ids={"episode-001"})
    assert matches["quiet_note_matches"][0]["related_fields"] == ["world_knowledge", "emergent_traits"]
    found = dn.search_quiet(quieted, [{"query": "lake", "cursor": None}], resident="cat",
                            recalled_episode_ids=set(), visible_note_ids=set())
    assert found[0]["notes"][0]["id"] == "note-001"
    revived = apply(quieted, ops(status=[{"id": "note-001", "status": "active"}]), full={"note-001"})
    assert revived[0]["status"] == "active"


def test_rejects_unsupported_sources_and_missing_relationship_target():
    base = {"text": "You waited.", "related_fields": ["relationship_updates"], "related_residents": [],
            "experiences_append": [{"episode_id": "episode-001", "experience": "You waited."}]}
    with pytest.raises(ValueError, match="at least one related resident"):
        apply([], ops(start=[base]))
    base["related_residents"] = ["moth"]
    with pytest.raises(ValueError, match="not supplied"):
        apply([], ops(start=[base]), allowed=())
    stray = {**base, "related_fields": ["emergent_traits"]}
    assert apply([], ops(start=[stray]))[0]["related_residents"] == []
    with pytest.raises(ValueError, match="eligible"):
        apply([], ops(start=[{**base, "related_residents": ["stranger"]}]))
    with pytest.raises(ValueError, match="eligible"):
        apply([], ops(start=[{**stray, "related_residents": ["stranger"]}]))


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


# ---------------------------------------------------------------------------
# promote and ready marks (plan §4.7, drafts §10.2-10.3)
# ---------------------------------------------------------------------------

def promote_ops(promote=(), append=(), status=(), start=()):
    return {**ops(start=start, append=append, status=status), "promote": list(promote)}


def two_episode_note(number=1, fields=("emergent_traits",), residents=(), status="active"):
    item = note(number, status=status)
    item["related_fields"], item["related_residents"] = list(fields), list(residents)
    item["experiences"] = item["experiences"] + EP2
    return item


def test_promote_builds_a_trait_with_the_notes_experiences_and_quiets_the_note():
    before = [two_episode_note(1), note(2, status="active")]
    original = copy.deepcopy(before)
    after, promoted = dn.apply_edits_with_promotions(
        before, promote_ops(promote=[{"id": "note-001", "text": " You waited by water. "}]),
        allowed_episodes={"episode-001", "episode-002"}, eligible_residents=set(), visible_quiet_ids=set())
    assert before == original
    assert promoted == [{"text": "You waited by water.", "experiences": original[0]["experiences"], "note_id": "note-001", "field": "emergent_traits"}]
    assert after[0] == {**original[0], "status": "quiet"}  # text and experiences kept
    assert after[1] == original[1]
    # apply_edits gives the same notes.
    assert apply(before, promote_ops(promote=[{"id": "note-001", "text": "You waited by water."}])) == after


def test_promote_and_append_experience_on_one_note_in_one_reply():
    """Decision: allowed. The append applies first; readiness and the carried trail include it."""
    before = [note(1, status="active")]  # one episode: not ready on its own
    after, promoted = dn.apply_edits_with_promotions(
        before, promote_ops(append=[{"id": "note-001", "experiences_append": EP2}],
                            promote=[{"id": "note-001", "text": "You waited by water."}]),
        allowed_episodes={"episode-001", "episode-002"}, eligible_residents=set(), visible_quiet_ids=set())
    assert [e["episode_id"] for e in promoted[0]["experiences"]] == ["episode-001", "episode-002"]
    assert after[0]["status"] == "quiet" and after[0]["experiences"] == promoted[0]["experiences"]


def test_append_experience_still_applies_before_promote_in_the_new_reply_order():
    """The reply now writes promote first; code still applies the append first, so it counts toward readiness."""
    before = [note(1, status="active")]  # one episode: ready only with this reply's append
    edits = json.loads(json.dumps({key: [] for key in dn.edit_schema()["properties"]}))
    edits["promote"] = [{"id": "note-001", "text": "You waited by water."}]
    edits["append_experience"] = [{"id": "note-001", "experiences_append": EP2}]
    assert list(edits) == ["promote", "append_experience", "start", "set_status"]
    after, promoted = dn.apply_edits_with_promotions(
        before, edits, allowed_episodes={"episode-001", "episode-002"}, eligible_residents=set(), visible_quiet_ids=set())
    assert [e["episode_id"] for e in promoted[0]["experiences"]] == ["episode-001", "episode-002"]
    assert after[0]["status"] == "quiet" and after[0]["experiences"] == promoted[0]["experiences"]


def test_promote_review_cue_only_when_a_note_carries_the_ready_mark():
    import venus_context as vctx
    labels = vctx.load_block_text()["chronicler"]
    cue = labels["promote_review_cue"]
    assert cue.startswith("Any developing note carrying the mark below has gathered enough nights to stand on its own")
    marks = (labels["note_ready_mark"], labels["note_ready_mark_world_hunch"])
    ready, early = two_episode_note(1), note(2, status="active")
    hunch = two_episode_note(3, fields=("world_hunch",))
    assert dn.review_cue(dn.with_ready_marks([early, ready], *marks), cue) == cue
    assert dn.review_cue(dn.with_ready_marks([hunch], *marks), cue) == cue
    assert dn.review_cue(dn.with_ready_marks([early], *marks), cue) == ""
    relationship = two_episode_note(4, fields=("relationship_updates",), residents=("moth",))
    assert dn.review_cue(dn.with_ready_marks([relationship], *marks), cue) == ""  # relationship notes never promote
    assert dn.review_cue([], cue) == ""


def test_promote_rejects_unready_unknown_quiet_untagged_and_double_use():
    ready = two_episode_note(1)
    with pytest.raises(ValueError, match=r"note 'note-001' cites 1 distinct episode ID\(s\) \['episode-001'\].*promote needs 2 or more"):
        apply([note(1, status="active")], promote_ops(promote=[{"id": "note-001", "text": "Too early."}]))
    with pytest.raises(ValueError, match="is not one of this resident.s notes"):
        apply([ready], promote_ops(promote=[{"id": "note-009", "text": "Unknown."}]))
    quiet = two_episode_note(1, status="quiet")
    with pytest.raises(ValueError, match="read in full"):
        apply([quiet], promote_ops(promote=[{"id": "note-001", "text": "Quiet."}]))
    with pytest.raises(ValueError, match="is quiet; promote applies only to active notes"):
        apply([quiet], promote_ops(promote=[{"id": "note-001", "text": "Quiet."}]), full={"note-001"})
    relationship = two_episode_note(1, fields=("relationship_updates",), residents=("moth",))
    with pytest.raises(ValueError, match="promote applies only to notes tagged emergent_traits"):
        apply([relationship], promote_ops(promote=[{"id": "note-001", "text": "Bond."}]))
    with pytest.raises(ValueError, match="more than once in promote"):
        apply([ready], promote_ops(promote=[{"id": "note-001", "text": "A."}, {"id": "note-001", "text": "B."}]))
    with pytest.raises(ValueError, match="promote or set_status, not both"):
        apply([ready], promote_ops(promote=[{"id": "note-001", "text": "A."}], status=[{"id": "note-001", "status": "quiet"}]))
    with pytest.raises(ValueError, match="nonempty"):
        apply([ready], promote_ops(promote=[{"id": "note-001", "text": " "}]))
    with pytest.raises(ValueError, match="requires id and text"):
        apply([ready], promote_ops(promote=[{"id": "note-001"}]))
    schema = dn.edit_schema()["properties"]["promote"]["items"]
    assert schema["required"] == ["id", "text"] and schema["additionalProperties"] is False


def test_ready_marks_show_only_on_active_trait_notes_with_two_episodes():
    import venus_context as vctx
    label = vctx.load_block_text()["chronicler"]["note_ready_mark"]
    assert label == "[eligible to review for promotion to emergent_traits — {count} episodes]"
    ready = two_episode_note(1)
    three = two_episode_note(2)
    three["experiences"].append({"episode_id": "episode-003", "experience": "You paused a third time."})
    one = note(3, status="active")
    repeated = note(4, status="active")
    repeated["experiences"] = repeated["experiences"] * 2  # one episode cited twice is still one episode
    relationship = two_episode_note(5, fields=("relationship_updates",), residents=("moth",))
    quiet = two_episode_note(6, status="quiet")
    world_hunch_label = vctx.load_block_text()["chronicler"]["note_ready_mark_world_hunch"]
    marked = dn.with_ready_marks([ready, three, one, repeated, relationship, quiet], label, world_hunch_label)
    assert list(marked[0])[:2] == ["id", "ready_mark"]
    assert marked[0]["ready_mark"] == "[eligible to review for promotion to emergent_traits — 2 episodes]"
    assert marked[1]["ready_mark"] == "[eligible to review for promotion to emergent_traits — 3 episodes]"
    assert all("ready_mark" not in item for item in marked[2:])
    assert {k: v for k, v in marked[0].items() if k != "ready_mark"} == ready  # nothing else changes
    assert dn.with_ready_marks([], label, world_hunch_label) == []


def test_a_reply_saved_before_promote_still_applies():
    before = [note(1, status="active")]
    legacy = {"start": [], "append_experience": [{"id": "note-001", "experiences_append": EP2}], "set_status": []}
    assert apply(before, legacy)[0]["experiences"][-1] == EP2[0]
    with pytest.raises(ValueError, match="start, append_experience, promote and set_status"):
        apply(before, {"start": [], "promote": []})

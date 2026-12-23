from pathlib import Path
import sys
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import venus_growth_contract as growth
import venus_resident_map as resident_map
import venus_chronicler as chronicler


SOURCE = [{"episode_id": "episode-001", "experience": "You tried again."}]


def _response():
    return {"world_knowledge": {"append": [], "attach_experience": [], "revise": [], "remove": []},
            "emergent_traits": {"append": [], "attach_experience": [], "revise": [], "remove": []},
            "form_vocabulary": {"append": [], "revise": []}, "relationship_updates": []}


def test_starting_home_line_cannot_take_attachments_but_can_be_revised():
    import venus_context as context

    line = "You share the sill with a seedling."
    character = {"world": {"knowledge": [line]}}
    labels = context.load_block_text()
    ctx = {"block_text": labels, "block_text_used": set()}
    evidence = [{"episode_id": "episode-002", "experience": "You saw a leaf unfurl."}]
    attachment = {"index": 1, "experiences": evidence}
    draft = _response()
    draft["world_knowledge"]["attach_experience"] = [attachment]
    retry = labels["chronicler"]["attach_baseline_home_fact"].format(index=1, text=line, name="the Cat")
    legacy = {"field": "world_knowledge", "operation": "attach_experience",
              "before": [line], "change": attachment}
    for history in (None, [], [legacy]):
        assert growth.validate_growth(draft, {"episode-002"}, character, "cat", set(),
                                      history=history, name="the Cat") == [retry]
        assert growth.sheet_with_evidence(character, history, ctx)["world"]["knowledge"] == [
            {"text": line, "note": labels["chronicler"]["baseline_home_fact_label"]}]
        with pytest.raises(ValueError, match="steady starting fact"):
            growth.preview(character, [], draft, resident="cat", episode=2, allowed={"episode-002"},
                           targets=set(), visible_quiet_ids=set(), history=history, name="the Cat")
    draft["world_knowledge"]["attach_experience"] = []
    draft["world_knowledge"]["revise"] = [{"replace": [1], "text": "The seedling unfurled a leaf.", "experiences": evidence}]
    assert growth.validate_growth(draft, {"episode-002"}, character, "cat", set()) == []
    draft["world_knowledge"]["revise"] = []
    draft["world_knowledge"]["remove"] = [attachment]
    assert growth.validate_growth(draft, {"episode-002"}, character, "cat", set()) == [
        "cannot remove foundational seedling knowledge"]


@pytest.mark.parametrize("operation", ["append", "promote", "revise"])
def test_episode_acquired_world_knowledge_can_take_attachments(operation):
    line = "You thought the rail held the warmth."
    character = {"world": {"knowledge": ["You share the sill with a seedling.", line]}}
    evidence = [{"episode_id": "episode-002", "experience": "You touched the warm rail."}]
    history = [{"field": "world_knowledge", "operation": operation,
                "before": ["You thought the rail always cooled."] if operation == "revise" else [],
                "change": {"text": line, "experiences": evidence}}]
    draft = _response()
    draft["known_places"] = {"append": [], "revise": []}
    draft["developing_notes"] = {op: [] for op in ("append_experience", "start", "promote", "set_status")}
    draft["world_knowledge"]["attach_experience"] = [{"index": 2, "experiences": evidence}]
    assert growth.validate_growth(draft, {"episode-002"}, character, "cat", set(), history=history) == []
    assert growth.preview(character, [], draft, resident="cat", episode=2, allowed={"episode-002"},
                          targets=set(), visible_quiet_ids=set(), history=history)["character"]["world"]["knowledge"][1] == line


def test_remove_is_supported_by_original_number_and_requires_visible_source():
    obj = _response()
    obj["emergent_traits"]["remove"] = [{"index": 1, "experiences": SOURCE}]
    character = {"personality": {"emergent_traits": ["You hesitate.", "You notice."]}}
    assert growth.validate_growth(obj, {"episode-001"}, character, "cat", set()) == []
    assert growth.validate_growth(obj, set(), character, "cat", set())
    edited, _ = chronicler.apply_numbered_edits(character["personality"]["emergent_traits"], remove=obj["emergent_traits"]["remove"], label="test", soft_adjustments=[])
    assert edited == ["You notice."]
    history = growth.change_history(character, obj, episode=1)
    assert history[0]["before"] == ["You hesitate."]
    assert history[0]["change"]["experiences"] == SOURCE


def test_overlapping_removal_and_revision_is_invalid():
    obj = _response()
    obj["emergent_traits"]["remove"] = [{"index": 1, "experiences": SOURCE}]
    obj["emergent_traits"]["revise"] = [{"replace": [1], "text": "You approach.", "experiences": SOURCE}]
    assert growth.validate_growth(obj, {"episode-001"}, {"personality": {"emergent_traits": ["You hesitate."]}}, "cat", set())


def test_form_revision_cannot_merge_away_another_learned_form():
    obj = _response()
    obj["form_vocabulary"]["revise"] = [{"replace": [1, 2], "text": "A blended form.", "experiences": SOURCE}]
    character = {"body": {"form_vocabulary": ["a curl", "a hollow"]}}
    assert growth.validate_growth(obj, {"episode-001"}, character, "inkblob", set())
    schema = growth.numbered_schema(single_revision=True)
    assert growth.validate_schema(obj["form_vocabulary"], schema)


def test_map_stores_nested_experience_and_keeps_source_in_history():
    edits = {"append": [{"place": "the shore", "knowledge": [{"kind": "visited", "description": "A calm place.", "experiences": SOURCE}], "spatial_relationships": []}], "revise": []}
    result, history = resident_map.apply_edits([], edits, resident="cat", episode=1, allowed={"episode-001"}, known_residents=set())
    assert result[0]["knowledge"][0]["experiences"] == SOURCE
    assert any(entry["episode_ids"] == ["episode-001"] for entry in history)


def test_preview_uses_original_state_and_does_not_mutate_inputs():
    character = {"personality": {"emergent_traits": ["You hesitate."]}, "world": {"knowledge": []}}
    obj = _response()
    obj.update({"known_places": {"append": [], "revise": []}, "developing_notes": {"start": [], "append_experience": [], "promote": [], "set_status": []}})
    obj["emergent_traits"]["append"] = [{"text": "You try again.", "experiences": SOURCE + [{"episode_id": "episode-002", "experience": "You tried once more."}]}]
    preview = growth.preview(character, [], obj, resident="cat", episode=2, allowed={"episode-001", "episode-002"}, targets=set(), visible_quiet_ids=set())
    assert preview["character"]["personality"]["emergent_traits"] == ["You hesitate.", "You try again."]
    assert character["personality"]["emergent_traits"] == ["You hesitate."]


def test_schema_checker_rejects_extra_note_fields_and_duplicate_tags():
    import venus_developing_notes as notes
    schema = notes.edit_schema()
    obj = {"start": [{"text": "You pause.", "related_fields": ["emergent_traits", "emergent_traits"], "related_residents": [], "experiences_append": SOURCE, "unexpected": True}], "append_experience": [], "promote": [], "set_status": []}
    assert growth.validate_schema(obj, schema)


def test_note_schema_has_no_text_rewrite_and_append_needs_new_experience():
    import venus_developing_notes as notes
    schema = notes.edit_schema()
    empty = {"start": [], "append_experience": [], "promote": [], "set_status": []}
    assert growth.validate_schema({**empty, "append_experience": [{"id": "note-001", "text": "Changed.", "experiences_append": SOURCE}]}, schema)
    assert growth.validate_schema({**empty, "append_experience": [{"id": "note-001", "experiences_append": []}]}, schema)
    assert growth.validate_schema({**empty, "set_status": [{"id": "note-001", "status": "quiet", "text": "Changed."}]}, schema)
    assert growth.validate_schema({"append": [], "revise": [{"id": "note-001", "status": "quiet"}]}, schema)
    assert not growth.validate_schema({**empty, "set_status": [{"id": "note-001", "status": "quiet"}]}, schema)
    assert not growth.validate_schema({**empty, "append_experience": [{"id": "note-001", "experiences_append": SOURCE}]}, schema)


def test_relationship_schema_restricts_first_meeting_closeness():
    schema = growth.relationship_schema(["newcomer", "friend"], existing={"friend"})
    item = {"who": "newcomer", "regard": None, "ways_append": [], "ways_revise": [], "ways_attach_experience": [], "ways_remove": [],
            "closeness_delta": {"value": 1, "experiences": SOURCE}}
    assert growth.validate_schema([item], schema)
    item["closeness_delta"] = None
    assert not growth.validate_schema([item], schema)
    item["who"] = "friend"
    item["closeness_delta"] = {"value": 1, "experiences": SOURCE}
    assert not growth.validate_schema([item], schema)


def test_map_rename_uses_episode_experience_and_preserves_history():
    import pytest
    old = resident_map.baseline_map("cat", ["the beach"])
    edit = {"append": [], "revise": [{"replace": [1], "place": "the shore", "experiences": SOURCE}]}
    result, history = resident_map.apply_edits(old, edit, resident="cat", episode=1, allowed={"episode-001"}, known_residents=set())
    assert result[0]["place"] == "the shore"
    assert history[-1]["before"][0]["place"] == "the beach"
    assert history[-1]["episode_ids"] == ["episode-001"]
    with pytest.raises(ValueError):
        resident_map.apply_edits(old, edit, resident="cat", episode=1, allowed=set(), known_residents=set())


def test_map_rename_may_rest_on_the_details_added_with_it():
    import pytest
    old = resident_map.baseline_map("cat", ["past the reeds"])
    visited = {"kind": "visited", "description": "You found warm moss.", "experiences": SOURCE}
    edit = {"append": [], "revise": [{"replace": [1], "place": "the warm hollow", "knowledge": {"append": [visited], "revise": []}}]}
    result, history = resident_map.apply_edits(old, edit, resident="cat", episode=1, allowed={"episode-001"}, known_residents=set())
    assert result[0]["place"] == "the warm hollow" and history[-1]["episode_ids"] == ["episode-001"]
    with pytest.raises(ValueError, match="on the place revision itself"):  # a bare rename still needs evidence
        resident_map.apply_edits(old, {"append": [], "revise": [{"replace": [1], "place": "x"}]}, resident="cat", episode=1,
                                 allowed={"episode-001"}, known_residents=set())


TWO = SOURCE + [{"episode_id": "episode-002", "experience": "You tried once more."}]


def test_emergent_trait_append_needs_two_distinct_episodes():
    character = {"personality": {"emergent_traits": ["You hesitate."]}}
    allowed = {"episode-001", "episode-002"}
    one = _response()
    one["emergent_traits"]["append"] = [{"text": "You try again.", "experiences": SOURCE}]
    assert growth.validate_growth(one, allowed, character, "cat", set()) == [
        'emergent_traits.append, the 1st item you sent (text "You try again."): an emergent trait must cite 2 or more distinct episode IDs in experiences '
        "(found 1: ['episode-001']); request a scrolled-out episode in lookup_episodes before citing it, "
        "or keep the thread in developing_notes"]
    same_twice = _response()
    same_twice["emergent_traits"]["append"] = [{"text": "You try again.", "experiences": SOURCE * 2}]
    assert any("found 1" in e for e in growth.validate_growth(same_twice, allowed, character, "cat", set()))
    two = _response()
    two["emergent_traits"]["append"] = [{"text": "You try again.", "experiences": TWO}]
    assert growth.validate_growth(two, allowed, character, "cat", set()) == []
    # An episode the call has not been given (or has not looked up) is still unavailable.
    assert growth.validate_growth(two, {"episode-002"}, character, "cat", set())
    # Revise and remove keep their one-source rule.
    revise = _response()
    revise["emergent_traits"]["revise"] = [{"replace": [1], "text": "You hesitate less.", "experiences": SOURCE}]
    assert growth.validate_growth(revise, allowed, character, "cat", set()) == []
    # Other fields are unaffected.
    knowledge = _response()
    knowledge["world_knowledge"]["append"] = [{"text": "The path bends.", "experiences": SOURCE}]
    assert growth.validate_growth(knowledge, allowed, {}, "cat", set()) == []


def test_preview_and_history_carry_a_promoted_trait():
    character = {"personality": {"emergent_traits": ["You hesitate."]}, "world": {"knowledge": []}}
    notes = [{"id": "note-001", "status": "active", "text": "You paused by water.", "related_fields": ["emergent_traits"],
              "related_residents": [], "experiences": TWO}]
    obj = _response()
    obj.update({"known_places": {"append": [], "revise": []},
                "developing_notes": {"start": [], "append_experience": [], "set_status": [],
                                     "promote": [{"id": "note-001", "text": "You wait out the water's pause."}]}})
    preview = growth.preview(character, notes, obj, resident="cat", episode=2, allowed={"episode-001", "episode-002"},
                             targets=set(), visible_quiet_ids=set())
    assert preview["character"]["personality"]["emergent_traits"] == ["You hesitate.", "You wait out the water's pause."]
    assert preview["developing_notes"][0]["status"] == "quiet"
    assert preview["promotions"] == [{"text": "You wait out the water's pause.", "experiences": TWO, "note_id": "note-001", "field": "emergent_traits"}]
    history = growth.change_history(character, obj, episode=2, promoted=preview["promotions"])
    assert history == [{"episode_id": "episode-002", "field": "emergent_traits", "operation": "promote", "before": [],
                        "change": {"text": "You wait out the water's pause.", "experiences": TWO, "note_id": "note-001"}}]
    assert growth.change_history(character, obj, episode=2) == []

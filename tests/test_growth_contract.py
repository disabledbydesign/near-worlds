from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import venus_growth_contract as growth
import venus_resident_map as resident_map
import venus_chronicler as chronicler


SOURCE = [{"episode_id": "episode-001", "experience": "You tried again."}]


def _response():
    return {"world_knowledge": {"append": [], "revise": [], "remove": []},
            "emergent_traits": {"append": [], "revise": [], "remove": []},
            "form_vocabulary": {"append": [], "revise": []}, "relationship_updates": []}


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
    obj.update({"known_places": {"append": [], "revise": []}, "developing_notes": {"start": [], "append_experience": [], "set_status": []}})
    obj["emergent_traits"]["append"] = [{"text": "You try again.", "experiences": SOURCE}]
    preview = growth.preview(character, [], obj, resident="cat", episode=1, allowed={"episode-001"}, targets=set(), visible_quiet_ids=set())
    assert preview["character"]["personality"]["emergent_traits"] == ["You hesitate.", "You try again."]
    assert character["personality"]["emergent_traits"] == ["You hesitate."]


def test_schema_checker_rejects_extra_note_fields_and_duplicate_tags():
    import venus_developing_notes as notes
    schema = notes.edit_schema()
    obj = {"start": [{"text": "You pause.", "related_fields": ["emergent_traits", "emergent_traits"], "related_residents": [], "experiences_append": SOURCE, "unexpected": True}], "append_experience": [], "set_status": []}
    assert growth.validate_schema(obj, schema)


def test_note_schema_has_no_text_rewrite_and_append_needs_new_experience():
    import venus_developing_notes as notes
    schema = notes.edit_schema()
    empty = {"start": [], "append_experience": [], "set_status": []}
    assert growth.validate_schema({**empty, "append_experience": [{"id": "note-001", "text": "Changed.", "experiences_append": SOURCE}]}, schema)
    assert growth.validate_schema({**empty, "append_experience": [{"id": "note-001", "experiences_append": []}]}, schema)
    assert growth.validate_schema({**empty, "set_status": [{"id": "note-001", "status": "quiet", "text": "Changed."}]}, schema)
    assert growth.validate_schema({"append": [], "revise": [{"id": "note-001", "status": "quiet"}]}, schema)
    assert not growth.validate_schema({**empty, "set_status": [{"id": "note-001", "status": "quiet"}]}, schema)
    assert not growth.validate_schema({**empty, "append_experience": [{"id": "note-001", "experiences_append": SOURCE}]}, schema)


def test_relationship_schema_restricts_first_meeting_closeness():
    schema = growth.relationship_schema(["newcomer", "friend"], existing={"friend"})
    item = {"who": "newcomer", "regard": None, "ways_append": [], "ways_revise": [], "ways_remove": [],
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

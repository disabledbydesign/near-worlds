"""Integration tests for the resident-scoped growth lookup and review flow."""
import copy
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import venus_chronicler as chronicler  # noqa: E402
import venus_growth_contract as growth  # noqa: E402
import venus_context as context  # noqa: E402


# An emergent trait must cite two distinct episodes (plan §4.7).
TWO_EPISODES = [{"episode_id": "episode-004", "experience": "You held back."},
                {"episode_id": "episode-005", "experience": "You approached."}]


def empty_reply():
    return {
        "set_aside": [],
        "developing_notes": {"append_experience": [], "start": [], "promote": [], "set_status": []},
        "world_knowledge": {"append": [], "attach_experience": [], "revise": [], "remove": []},
        "known_places": {"append": [], "revise": []},
        "relationship_updates": [],
        "emergent_traits": {"append": [], "attach_experience": [], "revise": [], "remove": []},
        "form_vocabulary": {"append": [], "revise": []},
        "search_quiet_notes": [], "lookup_episodes": [], "lookup_map_history": [],
    }


def setup_resident(monkeypatch):
    # Two recent episodes are visible, so a trait can cite the two distinct episodes it needs.
    monkeypatch.setattr(chronicler, "_recent_window", lambda: 2)
    character = {"personality": {"emergent_traits": []}, "world": {"knowledge": [], "known_places": []}}
    notes = [{"id": "note-001", "status": "quiet", "text": "CAT_PRIVATE_QUIET water",
              "related_fields": ["emergent_traits"], "related_residents": [],
              "experiences": [{"episode_id": "episode-001", "experience": "You waited by the water."}]}]
    scope = {"episodes": [{"id": f"episode-{i:03d}", "episode": i,
                            "text": f"CAT_EPISODE_{i}"} for i in range(1, 6)]}
    schema = chronicler._growth_schema(chronicler.resident_chronicler_schema(
        resident_id="cat", eligible_relationship_targets=[], valid_places=[], addable_places=[]), resident=True)
    opts = {"resident": "cat", "episode": 6, "character": character, "notes": notes,
            "targets": set(), "recalled_ids": set(), "embedder": None,
            "set_aside_hint": context.load_block_text()["world_passes"]["verify_set_aside_hint"],
            "visible_note_ids": set(), "full_note_ids": set()}
    return character, notes, scope, schema, opts


def run(caller, scope, schema, opts):
    return chronicler._growth_with_history(
        caller, "growth.cat", [{"role": "system", "content": "CAT_CONTEXT"},
                               {"role": "user", "content": "Return JSON."}], schema, scope,
        lambda obj, allowed: growth.validate_growth(obj, allowed, opts["character"], "cat", opts["targets"],
                                                    history=scope.get("growth_history"), name=opts.get("name")),
        resident_options=opts)


def scripted(*responses):
    answers = iter(responses)
    calls = []
    def caller(label, messages, schema):
        calls.append((label, copy.deepcopy(messages)))
        return {"parsed": copy.deepcopy(next(answers)), "seconds": 0.1}
    return caller, calls


def test_mixed_lookup_and_incremental_review(monkeypatch):
    character, notes, scope, schema, opts = setup_resident(monkeypatch)
    original = copy.deepcopy((character, notes))
    first = empty_reply()
    first["emergent_traits"]["append"] = [{"text": "You approach slowly.", "experiences": TWO_EPISODES}]
    first["lookup_episodes"] = ["episode-001"]
    first["search_quiet_notes"] = [{"query": "water", "cursor": None}]
    next_changes = empty_reply()
    next_changes["developing_notes"]["set_status"] = [{"id": "note-001", "status": "active"}]
    caller, calls = scripted(first, next_changes, empty_reply())
    result, _, _ = run(caller, scope, schema, opts)
    assert result["emergent_traits"] == first["emergent_traits"]
    assert result["developing_notes"] == next_changes["developing_notes"]
    assert len(calls) == 3 and calls[-1][0].endswith(".verify")
    assert "CAT_PRIVATE_QUIET" not in json.dumps(calls[0][1])
    assert "CAT_PRIVATE_QUIET" in json.dumps(calls[1][1])
    assert "CAT_EPISODE_1" in json.dumps(calls[1][1])
    assert "You approach slowly." in json.dumps(calls[1][1])
    assert opts["result"]["character"]["personality"]["emergent_traits"] == ["You approach slowly."]
    assert opts["result"]["developing_notes"][0]["status"] == "active"
    assert (character, notes) == original


def test_verify_rejects_attachment_to_starting_fact_and_preserves_the_draft(monkeypatch):
    character, _, scope, schema, opts = setup_resident(monkeypatch)
    line = "You share the sill with a seedling."
    character["world"]["knowledge"] = [line]
    opts["name"] = "the Cat"
    first = empty_reply()
    first["world_knowledge"]["append"] = [{"text": "You noticed the rail went quiet.", "experiences": TWO_EPISODES[1:]}]
    invalid = empty_reply()
    invalid["world_knowledge"]["attach_experience"] = [{"index": 1, "experiences": TWO_EPISODES[1:]}]
    caller, calls = scripted(first, invalid, empty_reply())
    result, _, _ = run(caller, scope, schema, opts)
    retry = context.load_block_text()["chronicler"]["attach_baseline_home_fact"].format(
        index=1, text=line, name=opts["name"])
    assert retry in calls[-1][1][-1]["content"]
    assert result["world_knowledge"] == first["world_knowledge"]


def test_legacy_world_knowledge_note_can_be_quieted_after_promotion_in_review(monkeypatch):
    """A note tagged world_knowledge before D-ii.5 still validates, renders and quiets."""
    _, notes, scope, schema, opts = setup_resident(monkeypatch)
    notes[0]["status"] = "active"
    notes[0]["related_fields"] = ["world_knowledge"]
    opts["full_note_ids"] = {"note-001"}
    draft = empty_reply()
    draft["world_knowledge"]["append"] = [{"text": "You think the water may be welcoming.",
        "experiences": [{"episode_id": "episode-005", "experience": "You approached the water."}]}]
    draft["developing_notes"]["append_experience"] = [{"id": "note-001", "experiences_append": [
        {"episode_id": "episode-005", "experience": "You approached the water."}]}]
    draft["developing_notes"]["set_status"] = [{"id": "note-001", "status": "quiet"}]
    caller, calls = scripted(draft, empty_reply())
    result, _, _ = run(caller, scope, schema, opts)
    assert result == draft
    assert len(calls) == 2 and calls[-1][0].endswith(".verify")
    assert opts["result"]["character"]["world"]["knowledge"] == ["You think the water may be welcoming."]
    saved = opts["result"]["developing_notes"][0]
    assert saved["status"] == "quiet" and saved["text"] == "CAT_PRIVATE_QUIET water"
    assert saved["related_fields"] == ["world_knowledge"]
    assert [e["episode_id"] for e in saved["experiences"]] == ["episode-001", "episode-005"]
    assert "CAT_PRIVATE_QUIET water" in json.dumps(calls[1][1])


def test_append_experience_to_read_quiet_note_and_rejected_ops_are_reported(monkeypatch):
    _, notes, scope, schema, opts = setup_resident(monkeypatch)
    blind = empty_reply()
    blind["developing_notes"]["append_experience"] = [{"id": "note-001", "experiences_append": [
        {"episode_id": "episode-005", "experience": "You waited by the water again."}]}]
    search = empty_reply()
    search["search_quiet_notes"] = [{"id": "note-001"}]
    opts["visible_note_ids"].add("note-001")
    caller, calls = scripted(blind, search, blind, empty_reply())
    result, _, _ = run(caller, scope, schema, opts)
    assert "must be read in full" in json.dumps(calls[1][1])
    assert result["developing_notes"]["append_experience"] == blind["developing_notes"]["append_experience"]
    saved = opts["result"]["developing_notes"][0]
    assert saved["status"] == "quiet" and saved["text"] == notes[0]["text"]
    assert [e["episode_id"] for e in saved["experiences"]] == ["episode-001", "episode-005"]


def test_growth_prompt_carries_the_three_note_operations():
    prompt = (Path(__file__).resolve().parent.parent / "prompts" / "roles" / "chronicler-growth-resident.md").read_text(encoding="utf-8")
    drafts = (Path(__file__).resolve().parent.parent / "docs" / "post-pilot-prompt-drafts.md").read_text(encoding="utf-8")
    fragments = drafts.split("### Equal-prominence JSON fragments for `developing_notes`", 1)[1].split("```markdown\n", 1)[1].split("\n```", 1)[0].splitlines()
    assert len(fragments) == 3
    # Drafts §13.5 relabels the quieting example (a promoted note is quieted by `promote` itself).
    fragments = [line.replace("Quieting a promoted or spent note", "Quieting a spent or relationship note") for line in fragments]
    for line in fragments:
        assert line in prompt.splitlines()
    assert "**`developing_notes`** (`append_experience`, `start`, `promote`, `set_status`)" in prompt
    assert "(`append`, `revise`): Your private working notes" not in prompt
    assert "developing_notes.revise" not in prompt and "Quieting a note (`revise`" not in prompt
    # Pilot 7 prep: the empty example follows the schema, which now writes `promote` first.
    assert '"developing_notes":{"promote":[],"append_experience":[],"start":[],"set_status":[]}' in prompt
    assert '"developing_notes":{"append":[],"revise":[]}' not in prompt
    assert "8 `world_knowledge`" not in prompt


def test_incremental_corrections_keep_earlier_changes_after_rejected_response(monkeypatch):
    _, _, scope, schema, opts = setup_resident(monkeypatch)
    first = empty_reply()
    first["emergent_traits"]["append"] = [{"text": "A lasting habit.", "experiences": TWO_EPISODES}]
    first["lookup_episodes"] = ["episode-001"]
    invalid = empty_reply()
    invalid["withdraw_staged_changes"] = ["change-999"]
    extra = empty_reply()
    extra["world_knowledge"]["append"] = [{"text": "The path curves.", "experiences": [
        {"episode_id": "episode-001", "experience": "You followed the bend."}]}]
    caller, calls = scripted(first, invalid, empty_reply(), extra, empty_reply())   # something new comes in the look over, not the mending
    result, _, _ = run(caller, scope, schema, opts)
    assert len(calls) == 5
    assert result["emergent_traits"] == first["emergent_traits"]
    assert result["world_knowledge"] == extra["world_knowledge"]
    assert "unknown staged change ID" in json.dumps(calls[2][1])
    assert "change-001" in json.dumps(calls[2][1])


def test_invalid_later_map_edit_can_be_retried_without_losing_staged_change(monkeypatch):
    _, _, scope, schema, opts = setup_resident(monkeypatch)
    first = empty_reply()
    first["emergent_traits"]["append"] = [{"text": "A lasting habit.", "experiences": TWO_EPISODES}]
    first["lookup_episodes"] = ["episode-001"]
    invalid = empty_reply()
    invalid["known_places"]["revise"] = [{"replace": [1], "place": "Unknown place",
        "knowledge": {"append": [], "revise": []}, "spatial_relationships": {"append": [], "revise": []}}]
    caller, calls = scripted(first, invalid, empty_reply(), empty_reply())
    result, _, _ = run(caller, scope, schema, opts)
    assert len(calls) == 4
    assert result["emergent_traits"] == first["emergent_traits"]
    assert result["known_places"] == empty_reply()["known_places"]
    assert "did not quite line up with the record" in json.dumps(calls[2][1])


def test_relationship_components_from_different_turns_are_combined(monkeypatch):
    character, _, scope, _, opts = setup_resident(monkeypatch)
    character["relationships"] = {"moth": {"regard": "Old regard", "ways": [], "closeness": 0}}
    opts["targets"] = {"moth"}
    schema = chronicler._growth_schema(chronicler.resident_chronicler_schema(
        resident_id="cat", eligible_relationship_targets=["moth"], valid_places=[], addable_places=[]), resident=True)
    source = [{"episode_id": "episode-005", "experience": "You waited together."}]
    first = empty_reply()
    first["lookup_episodes"] = ["episode-001"]
    first["relationship_updates"] = [{"who": "moth", "regard": {"text": "You trust them.", "experiences": source},
        "ways_append": [], "ways_revise": [], "ways_attach_experience": [], "ways_remove": [], "closeness_delta": None}]
    second = empty_reply()
    second["relationship_updates"] = [{"who": "moth", "regard": None,
        "ways_append": [{"text": "You wait together.", "experiences": source}],
        "ways_revise": [], "ways_attach_experience": [], "ways_remove": [], "closeness_delta": None}]
    caller, _ = scripted(first, second, empty_reply())
    result, _, _ = run(caller, scope, schema, opts)
    assert len(result["relationship_updates"]) == 1
    assert result["relationship_updates"][0]["regard"]["text"] == "You trust them."
    assert result["relationship_updates"][0]["ways_append"][0]["text"] == "You wait together."


def test_empty_relationship_update_is_skipped_without_model_message(monkeypatch):
    _, _, scope, _, opts = setup_resident(monkeypatch)
    opts["targets"] = {"moth"}
    schema = chronicler._growth_schema(chronicler.resident_chronicler_schema(
        resident_id="cat", eligible_relationship_targets=["moth"], valid_places=[], addable_places=[]), resident=True)
    draft = empty_reply()
    draft["relationship_updates"] = [{"who": "moth", "regard": None, "ways_append": [],
                                       "ways_revise": [], "ways_attach_experience": [], "ways_remove": [], "closeness_delta": None}]
    caller, _ = scripted(draft, empty_reply())
    result, _, _ = run(caller, scope, schema, opts)
    assert result["relationship_updates"] == []
    assert "moth" not in opts["result"]["character"]["relationships"]
    assert opts["skipped_relationships"] == ["moth"]


def test_lookups_do_not_authorize_sources_before_result(monkeypatch):
    _, _, scope, schema, opts = setup_resident(monkeypatch)
    invalid = empty_reply()
    invalid["lookup_episodes"] = ["episode-001"]
    invalid["emergent_traits"]["append"] = [{"text": "Too early.", "experiences": [
        {"episode_id": "episode-001", "experience": "An unseen source."}]}]
    caller, calls = scripted(invalid, invalid)
    with pytest.raises(RuntimeError, match="experiences cite episode 'episode-001', which is not an episode ID this call can cite"):
        run(caller, scope, schema, opts)
    assert len(calls) == 2  # one correction attempt; no lookup was resolved
    assert "CAT_EPISODE_1" not in json.dumps(calls)
    assert "result" not in opts


def test_quiet_note_id_requires_prior_visible_match(monkeypatch):
    _, _, scope, schema, opts = setup_resident(monkeypatch)
    request = empty_reply()
    request["search_quiet_notes"] = [{"id": "note-001"}]
    caller, _ = scripted(request)
    with pytest.raises(RuntimeError, match="unavailable") as exc:
        run(caller, scope, schema, opts)
    assert "CAT_PRIVATE_QUIET" not in str(exc.value)
    assert "result" not in opts


def test_clear_draft_requires_review_against_unchanged_sheet(monkeypatch):
    character, _, scope, schema, opts = setup_resident(monkeypatch)
    first = empty_reply()
    first["emergent_traits"]["append"] = [{"text": "A tentative change.", "experiences": TWO_EPISODES}]
    clear = empty_reply()
    clear["withdraw_staged_changes"] = ["change-001"]
    caller, calls = scripted(first, clear, empty_reply())
    result, _, _ = run(caller, scope, schema, opts)
    assert result == empty_reply() and len(calls) == 3
    assert "A tentative change." in json.dumps(calls[1][1])
    assert "A tentative change." not in json.dumps(calls[2][1])
    assert opts["result"]["character"]["personality"]["emergent_traits"] == []
    assert character["personality"]["emergent_traits"] == []


def test_resident_episode_context_keeps_order_and_marks_legacy_unknown():
    turns = [{"turn_id": "opening", "kind": "opening", "input": "FIRST CAT MEMORY", "response": {}},
             {"turn_id": "round-1", "kind": "round", "input": "NEXT CAT MEMORY", "response": {}}]
    rendered = chronicler._resident_episode_context({"episode": 7, "resident_episode_transcript": turns})
    assert "Current episode 7" in rendered
    assert rendered.index("FIRST CAT MEMORY") < rendered.index("NEXT CAT MEMORY")
    legacy = chronicler._resident_episode_context({"episode": 2, "opening": {"text": "OLD OPENING"},
                                                    "rounds": [], "journal": {}})
    assert "exact memory presentation order is unavailable" in legacy
    assert "OLD OPENING" in legacy


def test_resident_history_preserves_captured_opening_system_input_verbatim():
    episode = {"episode": 3, "resident_id": "cat", "journal": {},
               "resident_episode_transcript": [{"turn_id": "opening", "kind": "opening",
                    "system_input": "The water carries a familiar weight.",
                    "input": "A calm opening.", "response": {}}]}
    allowed = chronicler._source_for_history(episode, world=False)
    assert allowed["resident_episode_transcript"][0]["system_input"] == "The water carries a familiar weight."


def test_quiet_note_outside_search_is_not_in_any_prompt_but_is_preserved(monkeypatch):
    _, notes, scope, schema, opts = setup_resident(monkeypatch)
    notes.append({"id": "note-002", "status": "quiet", "text": "UNMATCHED_SECRET forest",
                  "related_fields": ["emergent_traits"], "related_residents": [],
                  "experiences": [{"episode_id": "episode-002", "experience": "You climbed the tree."}]})
    request = empty_reply()
    request["search_quiet_notes"] = [{"query": "water", "cursor": None}]
    final = empty_reply()
    caller, calls = scripted(request, final, final)
    run(caller, scope, schema, opts)
    assert "CAT_PRIVATE_QUIET" in json.dumps(calls[1][1])
    assert "UNMATCHED_SECRET" not in json.dumps(calls)
    assert "UNMATCHED_SECRET" in json.dumps(opts["result"]["developing_notes"])


def test_model_visible_preview_excludes_internal_state(monkeypatch):
    character, _, scope, schema, opts = setup_resident(monkeypatch)
    character["whereabouts"] = {"HIDDEN_WHEREABOUTS": 7}
    character["relationships"] = {"moth": {"closeness": 42, "regard": "My friend", "ways": []}}
    draft = empty_reply()
    draft["emergent_traits"]["append"] = [{"text": "VISIBLE_TRAIT", "experiences": TWO_EPISODES}]
    caller, calls = scripted(draft, empty_reply())
    run(caller, scope, schema, opts)
    verification = json.dumps(calls[1][1])
    assert "VISIBLE_TRAIT" in verification
    assert "HIDDEN_WHEREABOUTS" not in verification
    assert 'closeness' not in verification and '42' not in verification


def test_unordered_legacy_recall_and_filtered_history_lookup(monkeypatch):
    _, _, scope, schema, opts = setup_resident(monkeypatch)
    details = {"opening": {"where_i_go": "HERE"},
               "recalled_memories": [{"id": "m1", "episode": 1, "kind": "journal", "text": "OLD_RECALL"}],
               "rounds": [{"round": 1, "place": "HERE", "caught_notices": [], "reply": {},
                           "outcome": {"outcome": "OWN_OUTCOME", "visible_activity": "NARRATOR_ONLY_ACTIVITY",
                                       "conditions_add": ["NARRATOR_ONLY_CONDITION"]},
                           "exchanges": ["THIRD_PARTY_PRIVATE_BEAT"]}], "journal": {}}
    legacy = chronicler._resident_episode_context({"episode": 1, **details})
    assert "unordered set" in legacy and "OLD_RECALL" in legacy and "OWN_OUTCOME" in legacy
    assert "THIRD_PARTY_PRIVATE_BEAT" not in legacy
    assert "NARRATOR_ONLY_ACTIVITY" not in legacy and "NARRATOR_ONLY_CONDITION" not in legacy
    scope["episodes"][0]["details"] = details
    request = empty_reply()
    request["lookup_episodes"] = ["episode-001"]
    final = empty_reply()
    caller, calls = scripted(request, final, final)
    run(caller, scope, schema, opts)
    looked_up = json.dumps(calls[1][1])
    assert "OLD_RECALL" in looked_up and "OWN_OUTCOME" in looked_up
    assert "THIRD_PARTY_PRIVATE_BEAT" not in looked_up
    assert "NARRATOR_ONLY_ACTIVITY" not in looked_up and "NARRATOR_ONLY_CONDITION" not in looked_up


def test_third_party_exchange_is_excluded_from_resident_slice():
    characters = {name: {"world": {"known_places": []}} for name in ("cat", "moth", "bird")}
    cast = {name: {"name": name.title()} for name in characters}
    residents = {name: {"opening": {"where_i_go": "Room"}, "journal": {}} for name in characters}
    residents["cat"]["resident_episode_transcript"] = [
        {"turn_id": "round-1", "kind": "round", "input": "CAT_INPUT", "response": {}}]
    episode = {"episode": 3, "active_residents": list(characters), "residents": residents,
               "rounds": [{"round": 1, "notices": {}, "resident_replies": {},
                           "exchanges": [{"participants": ["cat", "moth", "bird"], "focus": "together",
                                          "beats": [{"speaker": "moth", "listener": "bird",
                                                     "what_they_did": "UNSEEN_THIRD_PARTY_BEAT"}]}],
                           "resolved": {"outcomes": [], "room_events": []}}]}
    scoped = chronicler.build_resident_chronicler_slice(episode, "cat", characters, cast, {})
    assert "UNSEEN_THIRD_PARTY_BEAT" not in chronicler._resident_episode_context(scoped)
    scoped["resident_episode_transcript"] = None
    assert "UNSEEN_THIRD_PARTY_BEAT" not in chronicler._resident_episode_context(scoped)


def test_resident_story_override_strips_only_legacy_pulls(tmp_path):
    original = ("### Earlier in your story\n\nSTORY_KEEP\n\n"
                "### Unfinished pulls on your mind\n\nOVERRIDE_LEGACY_PULL\n\n"
                "### Your recent journals\n\nJOURNAL_KEEP\n")
    assembled = context.assemble_context("resident.system", resident_id="cat", mood="calm",
                                         story_dir=tmp_path, resident_story_override=original)
    assert "STORY_KEEP" in assembled.verbatim and "JOURNAL_KEEP" in assembled.verbatim
    assert "OVERRIDE_LEGACY_PULL" not in assembled.verbatim


@pytest.mark.parametrize("unknown_location", ["root", "nested", "item", "source"])
def test_growth_schema_rejects_map_removal_and_unknown_keys(monkeypatch, unknown_location):
    _, _, _, schema, _ = setup_resident(monkeypatch)
    draft = empty_reply()
    experience = {"episode_id": "episode-005", "experience": "You visited."}
    entry = {"kind": "visited", "description": "A place", "experiences": [experience]}
    draft["known_places"]["revise"] = [{"replace": [1], "place": "A place",
                                        "knowledge": {"append": [entry], "revise": []},
                                        "spatial_relationships": {"append": [], "revise": []}}]
    if unknown_location == "root":
        draft["known_places"]["remove"] = [1]
    elif unknown_location == "nested":
        draft["known_places"]["revise"][0]["knowledge"]["remove"] = [1]
    elif unknown_location == "item":
        entry["remove"] = True
    else:
        experience["remove"] = True
    assert any("unknown field remove" in error for error in growth.validate_schema(draft, schema))
def test_proposed_note_preview_has_no_id_and_replacement_edits_addition(monkeypatch):
    _, _, scope, schema, opts = setup_resident(monkeypatch)
    first = empty_reply()
    first["developing_notes"]["start"] = [{"text": "First note", "related_fields": ["emergent_traits"],
                                             "related_residents": [], "experiences_append": [
        {"episode_id": "episode-005", "experience": "You paused."}]}]
    replacement = copy.deepcopy(first)
    replacement["developing_notes"]["start"][0]["text"] = "Revised note"
    replacement["withdraw_staged_changes"] = ["change-001"]
    caller, calls = scripted(first, replacement, empty_reply())
    result, _, _ = run(caller, scope, schema, opts)
    first_review = json.dumps(calls[1][1])
    assert "draft_start_index" in first_review and 'note-002' not in first_review
    assert result["developing_notes"]["start"][0]["text"] == "Revised note"
    assert opts["result"]["developing_notes"][-1]["id"] == "note-002"
    assert opts["result"]["developing_notes"][-1]["text"] == "Revised note"


@pytest.mark.parametrize("operation", ["append", "revise"])
def test_form_that_is_empty_after_normalization_is_rejected(operation):
    draft = empty_reply()
    item = {"text": "category: description:", "experiences": [
        {"episode_id": "episode-005", "experience": "You shaped yourself."}]}
    if operation == "revise":
        item["replace"] = [1]
    draft["form_vocabulary"][operation] = [item]
    character = {"personality": {"emergent_traits": []}, "world": {"knowledge": []},
                 "body": {"form_vocabulary": ["a form"]}}
    errors = growth.validate_growth(draft, {"episode-005"}, character, "inkblob", set())
    assert errors and any("form_vocabulary" in error for error in errors)


@pytest.mark.parametrize("with_changes", [False, True])
def test_preview_matches_apply_and_preserves_duplicate_slots(with_changes):
    character = {
        "personality": {"emergent_traits": ["same trait", "same trait", " spaced trait "]},
        "world": {"knowledge": ["the seedling is familiar", "same knowledge", "same knowledge", " spaced knowledge "], "known_places": []},
        "body": {"form_vocabulary": ["same form", "same form", " spaced form "]},
        "relationships": {"cat": {"regard": "A friend", "closeness": 2, "ways": ["same way", "same way", " spaced way "]}},
    }
    draft = empty_reply()
    if with_changes:
        exp = [{"episode_id": "episode-005", "experience": "You shaped a new gesture."}]
        draft["form_vocabulary"]["append"] = [{"text": "category: description: a lantern", "experiences": exp}]
        draft["relationship_updates"] = [{"who": "cat", "regard": {"text": "A closer friend", "experiences": exp},
            "ways_append": [], "ways_revise": [], "ways_attach_experience": [], "ways_remove": [], "closeness_delta": {"value": 1, "experiences": exp}}]
    before = copy.deepcopy(character)
    preview = growth.preview(character, [], draft, resident="inkblob", episode=6,
                             allowed={"episode-005"}, targets={"cat"}, visible_quiet_ids=set())["character"]
    reply = {**copy.deepcopy(draft), "_map_allowed": ["episode-005"]}
    prepared = chronicler.validate_and_prepare_updates(
        ep={"episode": 6, "active_residents": ["inkblob"], "residents": {"inkblob": {}}},
        resident_replies={"inkblob": reply},
        resident_slices={"inkblob": {"eligible_relationship_targets": ["cat"], "journal": {},
                                      "ending_place": "HERE", "prior_story_arc": ""}},
        world_reply=None, characters={"inkblob": character, "cat": {}}, original_char_texts={},
        shared_rules={}, valid_places=set(), prior_ledger={}, existing_resident_states={},
        block_text=context.load_block_text())
    actual = prepared["next_characters"]["inkblob"]
    for field in ("emergent_traits",):
        assert preview["personality"][field] == actual["personality"][field]
    assert preview["world"]["knowledge"] == actual["world"]["knowledge"]
    assert preview["body"]["form_vocabulary"] == actual["body"]["form_vocabulary"]
    assert preview["relationships"]["cat"] == actual["relationships"]["cat"]
    assert preview["world"]["knowledge"].count("same knowledge") == 2
    assert preview["personality"]["emergent_traits"].count("same trait") == 2
    assert preview["body"]["form_vocabulary"].count("same form") == 2
    assert preview["relationships"]["cat"]["ways"].count("same way") == 2
    assert " spaced trait " in preview["personality"]["emergent_traits"]
    assert " spaced knowledge " in preview["world"]["knowledge"]
    assert " spaced form " in preview["body"]["form_vocabulary"]
    assert " spaced way " in preview["relationships"]["cat"]["ways"]
    if with_changes:
        assert preview["body"]["form_vocabulary"][-1] == "a lantern"
        assert preview["relationships"]["cat"]["closeness"] == 3
    assert character == before


def test_one_episode_trait_is_rejected_and_a_looked_up_episode_counts(monkeypatch):
    _, _, scope, schema, opts = setup_resident(monkeypatch)
    one = empty_reply()
    one["emergent_traits"]["append"] = [{"text": "You approach slowly.", "experiences": [
        {"episode_id": "episode-005", "experience": "You approached."}]}]
    caller, calls = scripted(one, one)
    with pytest.raises(RuntimeError, match="must cite 2 or more distinct episode IDs"):
        run(caller, scope, schema, opts)
    assert "keep the thread in developing_notes" in json.dumps(calls[1][1])  # the retry names the rule
    # episode-001 has scrolled out; once looked up it can be cited alongside a recent one.
    _, _, scope, schema, opts = setup_resident(monkeypatch)
    lookup = empty_reply()
    lookup["lookup_episodes"] = ["episode-001"]
    trait = empty_reply()
    trait["emergent_traits"]["append"] = [{"text": "You approach slowly.", "experiences": [
        {"episode_id": "episode-001", "experience": "You held back."},
        {"episode_id": "episode-005", "experience": "You approached."}]}]
    caller, calls = scripted(lookup, trait, empty_reply())
    result, _, _ = run(caller, scope, schema, opts)
    assert result["emergent_traits"] == trait["emergent_traits"]
    assert opts["result"]["character"]["personality"]["emergent_traits"] == ["You approach slowly."]


@pytest.mark.parametrize("tag,section,key", [
    ("emergent_traits", "personality", "emergent_traits"), ("world_hunch", "world", "knowledge")])
def test_promote_in_the_growth_loop_and_ready_mark_in_the_preview(monkeypatch, tag, section, key):
    character, notes, scope, schema, opts = setup_resident(monkeypatch)
    label_key = "note_ready_mark_world_hunch" if tag == "world_hunch" else "note_ready_mark"
    label = context.load_block_text()["chronicler"][label_key]
    notes.append({"id": "note-002", "status": "active", "text": "You waited by the sill.",
                  "related_fields": [tag], "related_residents": [],
                  "experiences": [{"episode_id": "episode-004", "experience": "You waited by the sill."}]})
    opts["visible_note_ids"].add("note-002")
    opts["full_note_ids"].add("note-002")
    extend = empty_reply()
    extend["developing_notes"]["append_experience"] = [{"id": "note-002", "experiences_append": [
        {"episode_id": "episode-005", "experience": "You waited by the sill again."}]}]
    promote = empty_reply()
    promote["developing_notes"]["promote"] = [{"id": "note-002", "text": "You wait out a faltering glow by the sill."}]
    caller, calls = scripted(extend, promote, empty_reply())
    result, _, _ = run(caller, scope, schema, opts)
    # The first preview shows the note, now citing two episodes, as ready.
    first_preview = json.dumps(calls[1][1], ensure_ascii=False)
    assert label.replace("{count}", "2") in first_preview
    assert result["developing_notes"]["append_experience"] == extend["developing_notes"]["append_experience"]
    assert result["developing_notes"]["promote"] == promote["developing_notes"]["promote"]
    assert opts["result"]["character"][section][key] == ["You wait out a faltering glow by the sill."]
    assert opts["result"]["promotions"][0]["experiences"] == [
        {"episode_id": "episode-004", "experience": "You waited by the sill."},
        {"episode_id": "episode-005", "experience": "You waited by the sill again."}]
    assert next(n for n in opts["result"]["developing_notes"] if n["id"] == "note-002")["status"] == "quiet"
    # The model-visible preview carries the trait on the sheet, not a separate internal list.
    assert "promotions" not in json.dumps(calls[2][1])
    assert "You wait out a faltering glow by the sill." in json.dumps(calls[2][1])


def _section_10_blocks() -> list[str]:
    """The code blocks of drafts §10 in order, with list indentation removed."""
    import re
    drafts = (Path(__file__).resolve().parent.parent / "docs" / "post-pilot-prompt-drafts.md").read_text(encoding="utf-8")
    lines = drafts.split("## 10. Trait Threshold", 1)[1].split("## 11. ", 1)[0].splitlines()
    blocks, i = [], 0
    while i < len(lines):
        opening = re.match(r"^(\s*)```\w*\s*$", lines[i])
        if opening:
            indent, body, i = len(opening.group(1)), [], i + 1
            while not re.match(r"^\s*```\s*$", lines[i]):
                body.append(lines[i][indent:])
                i += 1
            blocks.append("\n".join(body))
        i += 1
    return blocks


def test_section_10_examples_remain_after_promotion_review_update():
    import re
    root = Path(__file__).resolve().parent.parent / "prompts"
    blocks = _section_10_blocks()
    assert len(blocks) == 11
    resident = (root / "roles" / "chronicler-growth-resident.md").read_text(encoding="utf-8").splitlines()
    world = (root / "roles" / "chronicler-growth-world.md").read_text(encoding="utf-8").splitlines()
    diviner = (root / "roles" / "diviner-job.md").read_text(encoding="utf-8")
    # Section 17 supersedes the promotion instructions, eligibility labels, and adds required `set_aside`.
    assert not any(line.startswith("- **Route tentative first-episode trait") for line in resident)
    expected_promote_example = '{"set_aside":[],' + blocks[7][1:]
    expected_promote_example = expected_promote_example.replace(
        '"world_developing_notes":{"start":[],"append_experience":[]',
        '"world_developing_notes":{"append_experience":[],"start":[]')
    # Pilot 7 prep: the examples follow the schema, which now writes `promote` first.
    expected_promote_example = re.sub(
        r'"world_developing_notes":\{("append_experience":\[.*?\],"start":\[\]),("promote":\[.*?\])(?=,"set_status")',
        r'"world_developing_notes":{\2,\1', expected_promote_example)
    assert expected_promote_example in world
    for index, lines in ((5, world), (9, resident)):
        example = blocks[index].split(": `{", 1)[1]
        assert any(line.endswith(": `{" + example) for line in lines)
    assert any("(`append_experience`, `start`, `promote`, `set_status`)" in line for line in world)
    first = next(line for line in world if '"open_mysteries":{"append":[{"ordinarily":' in line)
    assert '"world_developing_notes":{"promote":[],"append_experience":[' in first and '"start":[],"set_status":[]}' in first
    # 10.4: the Diviner's organic-stillness example no longer offers silt.
    # Pilot 7 §9.5 replaced the whole Diviner job file, this bullet with it; the silt example stays out.
    assert "silt drifting down naturally" not in diviner


def test_section_22_2_mystery_retry_and_example_remain_verbatim():
    import re
    import tomllib

    root = Path(__file__).resolve().parent.parent
    drafts = (root / "docs" / "post-pilot-prompt-drafts.md").read_bytes().replace(b"\r\n", b"\n")
    section = drafts.split(b"\n### 22.2 ", 1)[1].split(b"\n## 23.", 1)[0]
    label, replaced_bullet, example = (block for _, block in re.findall(
        rb"^( +)```(?:toml|markdown|json)\n\1([^\n]+)\n\1```$", section, re.M))
    block_text = (root / "prompts" / "block-text.toml").read_bytes().splitlines()
    assert label in block_text
    assert context.load_block_text()["world_passes"]["mystery_needs_question"] == tomllib.loads(
        label.decode("utf-8"))["mystery_needs_question"]
    prompt = (root / "prompts" / "roles" / "chronicler-growth-world.md").read_bytes().replace(b"\r\n", b"\n")
    assert replaced_bullet not in prompt.splitlines()
    example = re.sub(rb'"world_developing_notes":\{"start":\[\],("append_experience":\[.*?\])(?=,"promote")',
                     rb'"world_developing_notes":{\1,"start":[]', example)
    # Pilot 7 prep: the examples follow the schema, which now writes `promote` first.
    example = re.sub(rb'"world_developing_notes":\{("append_experience":\[.*?\],"start":\[\]),("promote":\[.*?\])(?=,"set_status")',
                     rb'"world_developing_notes":{\2,\1', example)
    # Pilot 7: a mystery says what would ordinarily follow, and what came instead, before it asks (June, 2026-12-25).
    shown = prompt.split(b"\n```json\n", 1)[1].split(b"\n```", 1)[0]
    assert re.sub(rb'"ordinarily":".*?","instead":".*?",', b"", shown) == example


def test_section_17_promotion_review_is_in_place_verbatim():
    import re
    import textwrap
    import tomllib

    root = Path(__file__).resolve().parent.parent
    drafts = (root / "docs" / "post-pilot-prompt-drafts.md").read_text(encoding="utf-8")
    review = drafts.split("### 17.4 ", 1)[1].split("### 17.5 ", 1)[0]
    blocks = re.findall(r"^[ \t]*```(?:toml|markdown)\n(.*?)^[ \t]*```[ \t]*$", review, re.M | re.S)
    world_mark, _, themes, world_rule, _ = map(textwrap.dedent, blocks)
    labels = context.load_block_text()
    assert labels["world_passes"]["note_ready_mark"] == tomllib.loads(world_mark)["note_ready_mark"]
    assert labels["world_passes"]["themes_rule"] == tomllib.loads(themes)["themes_rule"]
    prompt = (root / "prompts" / "roles" / "chronicler-growth-world.md").read_text(encoding="utf-8")
    assert world_rule.strip() in prompt


def test_resident_growth_schema_and_fake_reply_emit_set_aside_then_notes(monkeypatch):
    _, _, scope, schema, opts = setup_resident(monkeypatch)
    order = ["set_aside", "developing_notes", "world_knowledge", "known_places", "relationship_updates",
             "emergent_traits", "form_vocabulary", "search_quiet_notes", "lookup_episodes",
             "lookup_map_history", "withdraw_staged_changes"]
    assert list(json.loads(json.dumps(schema))["properties"]) == order
    calls = []

    def caller(label, messages, schema):
        emitted = json.loads(json.dumps(schema))
        if len(calls) == 1:   # the second ask has only the box to mend
            assert list(emitted["properties"]) == emitted["required"] == ["developing_notes"]
        else:
            assert list(emitted["properties"]) == order
            assert emitted["required"] == order[:-1]  # Withdrawal remains optional.
        reply = json.loads(json.dumps({**empty_reply(), "withdraw_staged_changes": []}))
        assert list(reply) == order
        calls.append(messages)
        if len(calls) == 1:
            reply["developing_notes"]["append_experience"] = [
                {"id": "note-999", "experiences_append": TWO_EPISODES[1:]}]
        return {"parsed": reply, "seconds": 0}

    parsed, _, _ = run(caller, scope, schema, opts)
    assert list(parsed) == order[:-1]
    assert parsed["world_knowledge"] == empty_reply()["world_knowledge"]
    hint = opts["set_aside_hint"]
    assert hint not in calls[0][-1]["content"]
    assert "note-999" in calls[1][-1]["content"]
    assert opts["note_extension_flags"][0]["no_active_notes"]
    assert not opts["note_extension_flags"][0]["reply_accepted"]
    assert calls[2][-1] == {"role": "user",
                            "content": chronicler.vdrafts.RESIDENT_VERIFY_INSTRUCTION + f" ({hint})"}


@pytest.mark.parametrize(("where", "related", "met", "kept", "missing"), [
    ("Porch", ["octopus"], {"octopus"}, True, []),
    ("Porch", ["octopus", "moth"], {"octopus"}, True, ["moth"]),
    ("Dock", ["octopus"], set(), False, ["octopus"]),
    ("Dock", ["moth"], set(), False, ["moth"]),
])
def test_bond_note_extension_uses_tonights_encounters(monkeypatch, where, related, met, kept, missing):
    character, notes, scope, schema, opts = setup_resident(monkeypatch)
    character["relationships"] = {"octopus": {}}
    # Octopus is a standing companion, and moth is eligible only through the remembered note.
    notes[0].update(status="active", related_fields=["relationship_updates"], related_residents=related)
    residents = {"cat": {"opening_resolved_place": "Porch"}, "octopus": {"opening_resolved_place": where}}
    episode = {"episode": 6, "active_residents": list(residents), "residents": residents}
    characters = {"cat": character, "octopus": {}, "moth": {}}
    sliced = chronicler.build_resident_chronicler_slice(episode, "cat", characters, {}, {})
    assert set(sliced["met_tonight"]) == met
    opts.update(targets=set(sliced["eligible_relationship_targets"]) | set(related),
                met_tonight=set(sliced["met_tonight"]), full_note_ids={"note-001"})
    first = empty_reply()
    first["developing_notes"]["append_experience"] = [{"id": "note-001", "experiences_append": TWO_EPISODES[1:]}]
    first["world_knowledge"]["append"] = [{"text": "You took the damp plank for stone.", "experiences": TWO_EPISODES[1:]}]
    caller, calls = scripted(first, empty_reply())
    result, _, _ = run(caller, scope, schema, opts)
    assert [label for label, _ in calls] == ["growth.cat", "growth.cat.verify"]
    assert bool(result["developing_notes"]["append_experience"]) is kept
    assert result["world_knowledge"] == first["world_knowledge"]
    assert len(opts["result"]["developing_notes"][0]["experiences"]) == (2 if kept else 1)
    assert bool(opts["soft_adjustments"]) is not kept
    if missing:
        [flag] = opts["note_extension_flags"]
        assert flag["residents_not_met"] == missing and flag["dropped"] is not kept
    else:
        assert not opts["note_extension_flags"]


def test_encounters_include_exchanges_and_noticed_departures_but_exclude_unknown_places():
    episode = {
        "active_residents": ["cat", "octopus", "moth", "anglerfish"],
        "residents": {"cat": {"departures_seen": [{"leaver": "inkblob", "shown": "headed out"},
                                                  {"leaver": "jellyfish", "shown": None}]},
                      "octopus": {}, "moth": {}, "anglerfish": {}},
        "rounds": [{"exchanges": [{"participants": ["cat", "octopus"]},
                                 {"participants": ["moth", "anglerfish"]}]}],
    }
    assert chronicler.residents_met_tonight(episode, "cat") == {"octopus", "inkblob"}


@pytest.mark.parametrize(("append", "expected"), [
    ("I held my paws still until the pale shimmer went past.", None),
    ("  I HELD my paws still until the pale shimmer went past. ", None),
    ("I held my paws very still until the pale shimmer went past.", None),
    ("I followed the pale shimmer down to the edge of the water.",
     "I followed the pale shimmer down to the edge of the water."),
    ("I held my paws still until the pale shimmer went past. The pinecone rolled twice.",
     "The pinecone rolled twice."),
    ("I never held my paws still until the pale shimmer went past.",
     "I never held my paws still until the pale shimmer went past."),
])
def test_resident_arc_overlap_keeps_the_revise_and_any_fresh_sentence(append, expected):
    revise = "I stayed by the sill. I held my paws still until the pale shimmer went past."
    scope = {"arc": [{"text": "I stayed by the sill.", "evidence": ["episode-005"]}],
             "episodes": [{"id": "episode-005", "episode": 5, "text": "I stayed by the sill."}]}
    reply = {"arc": {"append": [{"text": append, "evidence": ["episode-006"]}],
                     "revise": [{"replace": [1], "text": revise, "evidence": ["episode-005", "episode-006"]}]},
             "lookup_episodes": [], "withdraw_staged_changes": []}
    caller, calls = scripted(reply)
    adjustments = []
    _, recorded, _, _ = chronicler._record_continuity(caller, "record.cat", "Remember tonight.", scope, 6,
                                                       resident_journal="I stayed by the sill.", soft_adjustments=adjustments)
    assert len(calls) == 1
    assert recorded["arc"]["revise"] == reply["arc"]["revise"]
    assert [item["text"] for item in recorded["arc"]["append"]] == ([] if expected is None else [expected])
    assert bool(adjustments) == (expected != append)


def test_wave4_uses_the_final_plan_wording_verbatim():
    root = Path(__file__).resolve().parent.parent
    plan = (root / "docs" / "pilot6-tuning-plan.md").read_text(encoding="utf-8")
    prefixes = {
        "resident-part.md": ["**Others in this world.**"],
        # The closing "**Before you write:**" paragraph was replaced by brief 24 §5 wording (newly wandered places).
        "chronicler-growth-resident.md": ["`regard`:", "`ways_append`,", "Extend a `relationship_updates` note"],
        "chronicler-record-resident.md": ["Place each of tonight's moments"],
        "chronicler-story-job.md": ["- **Live inside"],
    }
    for filename, starts in prefixes.items():
        prompt = (root / "prompts" / "roles" / filename).read_text(encoding="utf-8")
        for start in starts:
            assert any(line.strip().removeprefix("> ").startswith(start)
                       and line.strip().removeprefix("> ") in prompt for line in plan.splitlines())
        if filename == "chronicler-growth-resident.md":
            assert prompt.index("### Private Growth Chronicler notes") < prompt.index("### Character sheet fields")
            example = json.loads(next(line for line in prompt.splitlines() if line.startswith('{"set_aside":')))
            assert list(example) == [*empty_reply(), "withdraw_staged_changes"]
    cue = next(line.strip().removeprefix("> ") for line in plan.splitlines() if "To add a brand-new line" in line)
    assert context.load_block_text()["chronicler"]["attach_out_of_range"] == cue

@pytest.mark.parametrize("field", ["world_knowledge", "emergent_traits", "ways"])
def test_attachment_uses_original_index_across_rounds(monkeypatch, field):
    character, _, scope, _, opts = setup_resident(monkeypatch)
    character["world"]["knowledge"] = ["You noticed a quiet sill."]
    origin = {"field": "world_knowledge", "operation": "append",
              "change": {"text": character["world"]["knowledge"][0], "experiences": TWO_EPISODES[:1]}}
    scope["growth_history"] = [origin]
    character["personality"]["emergent_traits"] = ["You waited by a quiet sill."]
    character["relationships"] = {"moth": {"regard": "You liked them.", "ways": ["You waited with them."]}}
    opts["targets"] = {"moth"}
    schema = chronicler._growth_schema(chronicler.resident_chronicler_schema(
        resident_id="cat", eligible_relationship_targets=["moth"], valid_places=[], addable_places=[]), resident=True)

    def reply(operation, *items):
        draft = empty_reply()
        if field == "ways":
            rel = {"who": "moth", "regard": None, "closeness_delta": None,
                   **{f"ways_{op}": [] for op in growth.WAYS_OPERATIONS}}
            rel[f"ways_{operation}"] = list(items)
            draft["relationship_updates"] = [rel]
        else:
            draft[field][operation] = list(items)
        return draft

    attach = {"index": 1, "experiences": TWO_EPISODES[1:]}
    changed = {"index": 1, "experiences": TWO_EPISODES[:1]}
    invalid_number = reply("attach_experience", {**attach, "index": 0})
    duplicate = reply("attach_experience", attach, attach)
    for invalid in (invalid_number, duplicate):
        assert growth.validate_growth(invalid, {"episode-005"}, character, "cat", {"moth"})
    first = reply("attach_experience", attach)
    first["lookup_episodes"] = ["episode-001"]
    cue = context.load_block_text()["chronicler"]["attach_out_of_range"].format(count=1)
    for index in (0, 2):
        bad = reply("attach_experience", {**attach, "index": index})
        invalid_caller, invalid_calls = scripted(bad, empty_reply(), empty_reply())
        run(invalid_caller, scope, schema, opts)
        assert cue in invalid_calls[1][1][-1]["content"]
    caller, calls = scripted(first, reply("remove", changed), reply("attach_experience", attach), empty_reply())
    parsed, _, _ = run(caller, scope, schema, opts)
    retry = calls[2][1][-1]["content"]
    assert "Each numbered item can be the target of one edit per draft." in retry
    assert "attach_experience" in retry
    assert growth.resident_visible_sheet(opts["result"]["character"]) == growth.resident_visible_sheet(character)
    [record] = growth.change_history(character, parsed, episode=6)
    assert record["operation"] == "attach_experience" and record["change"] == attach
    [sources] = growth.sheet_line_evidence([origin, record], record["field"], record["before"])
    assert sources["experiences"] == (TWO_EPISODES if field == "world_knowledge" else TWO_EPISODES[1:])
    assert opts["result"]["character"]["relationships"]["moth"]["ways"] == ["You waited with them."]


@pytest.mark.parametrize("operation", ["start", "append_experience"])
def test_mixed_note_tags_get_verbatim_item_label_on_retry(monkeypatch, operation):
    _, notes, scope, schema, opts = setup_resident(monkeypatch)
    notes[0]["status"] = "active"
    opts["full_note_ids"] = {"note-001"}
    bad = empty_reply()
    item = {"experiences_append": TWO_EPISODES[1:], "related_fields": ["world_hunch"]}
    if operation == "start":
        item.update(text="You wondered by the sill.", related_fields=["emergent_traits", "world_hunch"],
                    related_residents=[])
    else:
        item["id"] = notes[0]["id"]
    bad["developing_notes"][operation] = [item]
    caller, calls = scripted(bad, empty_reply(), empty_reply())
    result, _, _ = run(caller, scope, schema, opts)
    retry = calls[1][1][-1]["content"]
    tick = chr(96)
    assert f"developing_notes.{operation}, the 1st item you sent (" in retry
    assert f"never combine {tick}emergent_traits{tick} and {tick}world_hunch{tick} on the same note" in retry
    assert result["developing_notes"][operation] == []


def test_section_18_resident_prompt_matches_approved_blocks():
    import re
    import textwrap
    import tomllib

    root = Path(__file__).resolve().parent.parent
    draft = (root / "docs" / "post-pilot-prompt-drafts.md").read_text(encoding="utf-8")
    section_1, section_2, section_3 = re.split(r"^### 18\.[1234] .*\n", draft, flags=re.M)[1:4]
    prompt = (root / "prompts" / "roles" / "chronicler-growth-resident.md").read_text(encoding="utf-8")

    def blocks(section, kind):
        return [textwrap.dedent(block) for block in re.findall(
            rf"^[ \t]*\x60\x60\x60{kind}\n(.*?)^[ \t]*\x60\x60\x60", section, re.M | re.S)]

    for block in blocks(section_1, "markdown") + blocks(section_2, "markdown") + blocks(section_2, "json"):
        if block.startswith(("- **`world_knowledge`**", "- **Check each existing sheet line", "**Before you write:**")):
            continue  # Replaced after drafts §18.
        if block.startswith(("- `regard`:", "- `ways_append`,")):
            continue  # Pilot 6 P6-4 supplies the replacement bullets.
        if block.startswith("- **`developing_notes`**"):
            block = block[block.index("  - `promote`:"):]
        block = block.replace('"developing_notes":{"start":[],"append_experience":[]',
                              '"developing_notes":{"append_experience":[],"start":[]')
        if block.lstrip().startswith('{"set_aside":'):
            old_example = json.loads(block)
            order = ("set_aside", "developing_notes", *(key for key in old_example if key not in {"set_aside", "developing_notes"}))
            # Pilot 7 prep: the empty example follows the schema, which now writes `promote` first.
            notes = old_example["developing_notes"]
            old_example["developing_notes"] = {"promote": notes["promote"], **{k: v for k, v in notes.items() if k != "promote"}}
            block = json.dumps({key: old_example[key] for key in order}, separators=(",", ":"))
        assert block.strip() in prompt
    for key, value in tomllib.loads(blocks(section_1, "toml")[0] + blocks(section_2, "toml")[0]).items():
        assert context.load_block_text()["chronicler"][key] == value
    for mode, block in zip(("multinatural", "situated-knowledge"), blocks(section_3, "markdown"), strict=True):
        assert (root / "prompts" / "shared" / f"prior-diviner-{mode}.md").read_text(encoding="utf-8") == block

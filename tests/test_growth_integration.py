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
        "world_knowledge": {"append": [], "revise": [], "remove": []},
        "known_places": {"append": [], "revise": []},
        "relationship_updates": [],
        "emergent_traits": {"append": [], "revise": [], "remove": []},
        "form_vocabulary": {"append": [], "revise": []},
        "developing_notes": {"start": [], "append_experience": [], "promote": [], "set_status": []},
        "set_aside": [], "lookup_episodes": [], "lookup_map_history": [], "search_quiet_notes": [],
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
            "visible_note_ids": set(), "full_note_ids": set()}
    return character, notes, scope, schema, opts


def run(caller, scope, schema, opts):
    return chronicler._growth_with_history(
        caller, "growth.cat", [{"role": "system", "content": "CAT_CONTEXT"},
                               {"role": "user", "content": "Return JSON."}], schema, scope,
        lambda obj, allowed: growth.validate_growth(obj, allowed, opts["character"], "cat", opts["targets"]),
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
    assert "**`developing_notes`** (`start`, `append_experience`, `promote`, `set_status`)" in prompt
    assert "(`append`, `revise`): Your private working notes" not in prompt
    assert "developing_notes.revise" not in prompt and "Quieting a note (`revise`" not in prompt
    assert '"developing_notes":{"start":[],"append_experience":[],"promote":[],"set_status":[]}' in prompt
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
    caller, calls = scripted(first, invalid, extra, empty_reply())
    result, _, _ = run(caller, scope, schema, opts)
    assert len(calls) == 4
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
    assert "Rule check failed" in json.dumps(calls[2][1])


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
        "ways_append": [], "ways_revise": [], "ways_remove": [], "closeness_delta": None}]
    second = empty_reply()
    second["relationship_updates"] = [{"who": "moth", "regard": None,
        "ways_append": [{"text": "You wait together.", "experiences": source}],
        "ways_revise": [], "ways_remove": [], "closeness_delta": None}]
    caller, _ = scripted(first, second, empty_reply())
    result, _, _ = run(caller, scope, schema, opts)
    assert len(result["relationship_updates"]) == 1
    assert result["relationship_updates"][0]["regard"]["text"] == "You trust them."
    assert result["relationship_updates"][0]["ways_append"][0]["text"] == "You wait together."


def test_empty_relationship_update_still_creates_record(monkeypatch):
    _, _, scope, _, opts = setup_resident(monkeypatch)
    opts["targets"] = {"moth"}
    schema = chronicler._growth_schema(chronicler.resident_chronicler_schema(
        resident_id="cat", eligible_relationship_targets=["moth"], valid_places=[], addable_places=[]), resident=True)
    draft = empty_reply()
    draft["relationship_updates"] = [{"who": "moth", "regard": None, "ways_append": [],
                                       "ways_revise": [], "ways_remove": [], "closeness_delta": None}]
    caller, _ = scripted(draft, empty_reply())
    result, _, _ = run(caller, scope, schema, opts)
    assert result["relationship_updates"] == draft["relationship_updates"]
    assert opts["result"]["character"]["relationships"]["moth"]["closeness"] == 0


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
            "ways_append": [], "ways_revise": [], "ways_remove": [], "closeness_delta": {"value": 1, "experiences": exp}}]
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


def test_promote_in_the_growth_loop_and_ready_mark_in_the_preview(monkeypatch):
    character, notes, scope, schema, opts = setup_resident(monkeypatch)
    label = context.load_block_text()["chronicler"]["note_ready_mark"]
    opts["ready_mark"] = label
    notes.append({"id": "note-002", "status": "active", "text": "You waited by the sill.",
                  "related_fields": ["emergent_traits"], "related_residents": [],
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
    assert opts["result"]["character"]["personality"]["emergent_traits"] == ["You wait out a faltering glow by the sill."]
    assert opts["result"]["promoted_traits"][0]["experiences"] == [
        {"episode_id": "episode-004", "experience": "You waited by the sill."},
        {"episode_id": "episode-005", "experience": "You waited by the sill again."}]
    assert next(n for n in opts["result"]["developing_notes"] if n["id"] == "note-002")["status"] == "quiet"
    # The model-visible preview carries the trait on the sheet, not a separate internal list.
    assert "promoted_traits" not in json.dumps(calls[2][1])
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
    root = Path(__file__).resolve().parent.parent / "prompts"
    blocks = _section_10_blocks()
    assert len(blocks) == 11
    resident = (root / "roles" / "chronicler-growth-resident.md").read_text(encoding="utf-8").splitlines()
    world = (root / "roles" / "chronicler-growth-world.md").read_text(encoding="utf-8").splitlines()
    diviner = (root / "roles" / "diviner-job.md").read_text(encoding="utf-8")
    # Section 17 supersedes the promotion instructions, eligibility labels, and adds required `set_aside`.
    assert not any(line.startswith("- **Route tentative first-episode trait") for line in resident)
    expected_promote_example = blocks[7].replace(
        '"world_proposals":[],"lookup_episodes":[]',
        '"world_proposals":[],"set_aside":[],"lookup_episodes":[]',
    )
    assert expected_promote_example in world
    for index, lines in ((5, world), (9, resident)):
        example = blocks[index].split(": `{", 1)[1]
        assert any(line.endswith(": `{" + example) for line in lines)
    assert any("(`start`, `append_experience`, `promote`, `set_status`)" in line for line in world)
    first = next(line for line in world if line.startswith('{"open_mysteries":{"append":[{"text":"Pale light'))
    assert '"world_developing_notes":{"start":[],"append_experience":[' in first and '"promote":[],"set_status":[]}' in first
    # 10.4: the Diviner's organic-stillness example no longer offers silt.
    assert blocks[10] in diviner.splitlines() and "silt drifting down naturally" not in diviner


def test_section_17_promotion_review_is_in_place_verbatim():
    import re
    import textwrap
    import tomllib

    root = Path(__file__).resolve().parent.parent
    drafts = (root / "docs" / "post-pilot-prompt-drafts.md").read_text(encoding="utf-8")
    review = drafts.split("### 17.4 ", 1)[1].split("### 17.5 ", 1)[0]
    blocks = re.findall(r"^[ \t]*```(?:toml|markdown)\n(.*?)^[ \t]*```[ \t]*$", review, re.M | re.S)
    world_mark, resident_mark, themes, world_rule, resident_rule = map(textwrap.dedent, blocks)
    labels = context.load_block_text()
    assert labels["world_passes"]["note_ready_mark"] == tomllib.loads(world_mark)["note_ready_mark"]
    assert labels["chronicler"]["note_ready_mark"] == tomllib.loads(resident_mark)["note_ready_mark"]
    assert labels["world_passes"]["themes_rule"] == tomllib.loads(themes)["themes_rule"]
    for role, rule in (("world", world_rule), ("resident", resident_rule)):
        prompt = (root / "prompts" / "roles" / f"chronicler-growth-{role}.md").read_text(encoding="utf-8")
        assert rule.strip() in prompt

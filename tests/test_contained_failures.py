"""Contained Chronicler failures: informative numbered-list errors, containment, dossiers, replay chaining."""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import venus_chronicler as vchron  # noqa: E402
import venus_chronicler_drafts as vdrafts  # noqa: E402
import venus_context as vctx  # noqa: E402
import venus_continuity as vcont  # noqa: E402
import venus_developing_notes as vnotes  # noqa: E402
import venus_growth_contract as vgrowth  # noqa: E402
import venus_replay as replay  # noqa: E402
import venus_resident_map as vrmap  # noqa: E402
import venus_world_entries as ventries  # noqa: E402
from test_venus_replay import pilot  # noqa: E402,F401
from test_world_passes import resident_and_story_reply, run, sandbox, scripted, source  # noqa: E402,F401

APPENDED = " Appended items, including staged appends shown in a preview, have no number."
SRC = [{"episode_id": "episode-001", "experience": "You matched the Octopus's slow pulse."}]
SEVEN_LABEL = 'form_vocabulary.revise, the 1st item you sent (text "ease & warmth, deeper: swelling in time with another\'s...")'
SEVEN = {"text": "ease & warmth, deeper: swelling in time with another's breath.", "experiences": SRC, "replace": [7]}


# ---- 1. Informative messages -------------------------------------------------

def test_form_vocabulary_revise_past_the_list_names_count_and_valid_numbers():
    character = {"body": {"form_vocabulary": [f"form {i}" for i in range(1, 7)]}}
    reply = resident_and_story_reply("chronicler.resident.inkblob")
    reply["form_vocabulary"]["revise"] = [SEVEN]
    errors = vgrowth.validate_growth(reply, {"episode-001"}, character, "inkblob", set())
    assert errors == [SEVEN_LABEL + ": replace contains 7, which is not a numbered item. "
                      "The numbered `form_vocabulary` list has 6 numbered items; valid numbers are 1-6." + APPENDED]


def test_overlap_non_integer_and_empty_lists_are_described():
    character = {"personality": {"emergent_traits": ["one"]}, "world": {"knowledge": []}}
    reply = resident_and_story_reply("chronicler.resident.cat")
    reply["emergent_traits"]["revise"] = [{"text": "One, deeper.", "experiences": SRC, "replace": [1]}]
    reply["emergent_traits"]["remove"] = [{"index": 1, "experiences": SRC}]
    reply["world_knowledge"]["revise"] = [{"text": "X.", "experiences": SRC, "replace": ["2"]}]
    errors = vgrowth.validate_growth(reply, {"episode-001"}, character, "cat", set())
    assert errors == [
        'world_knowledge.revise, the 1st item you sent (text "X."): replace contains "2", which is not a whole number. '
        "The numbered `world.knowledge` list has no numbered items, so no number is valid.",
        'emergent_traits.remove, the 1st item you sent (experience "You matched the Octopus\'s slow pulse."): index is 1, '
        'which is already targeted by emergent_traits.revise, the 1st item you sent (text "One, deeper."). '
        "Each numbered item can be the target of one edit per draft."]


def test_relationship_ways_world_entries_arc_map_and_notes_messages():
    character = {"relationships": {"octopus": {"closeness": 1, "ways": ["a", "b"]}}}
    reply = resident_and_story_reply("chronicler.resident.cat")
    reply["relationship_updates"] = [{"who": "octopus", "regard": None, "ways_append": [], "ways_revise": [],
                                      "ways_attach_experience": [], "ways_remove": [{"index": 3, "experiences": SRC}], "closeness_delta": None}]
    assert vgrowth.validate_growth(reply, {"episode-001"}, character, "cat", {"octopus"}) == [
        'relationship_updates[who=octopus].ways_remove, the 1st item you sent (experience "You matched the Octopus\'s slow pulse."): index is 3, which is not a numbered item. '
        "The numbered `ways` list for octopus has 2 numbered items; valid numbers are 1-2." + APPENDED]

    entries = [{"id": "w1", "text": "A swirl.", "where": [], "experiences": SRC, "active": True}]
    ops = {"world_entries": {"append": [], "revise": [], "fade": [{"index": 4, "experiences": SRC}]}}
    errors = ventries.validate_world_entries_reply(ops, entries, ["The Dock"], [], {}, {"episode-001"}, lambda *a: None)
    assert errors == ['world_entries.fade, the 1st item you sent (experience "You matched the Octopus\'s slow pulse."): index is 4, which is not a numbered item. '
                      "The numbered `world_entries` list has 1 numbered item; the only valid number is 1." + APPENDED]

    _, errors = vcont.apply_history_edits([], append=[], revise=[{"replace": [3], "text": "T.", "evidence": ["e1"]}],
                                          allowed_evidence={"e1"})
    assert errors == ['arc.revise, the 1st item you sent (text "T."): replace contains 3, which is not a numbered item. '
                      "The numbered arc list has no numbered items, so no number is valid." + APPENDED]

    with pytest.raises(ValueError, match=r'known_places.revise, the 1st item you sent \(place "X"\): replace contains 9, which is not a numbered item. '
                                         r"The numbered known_places list has no numbered items"):
        vrmap.apply_edits([], {"append": [], "revise": [{"replace": [9], "place": "X"}]}, resident="cat", episode=1,
                          allowed={"episode-001"}, known_residents=set())

    notes = [{"id": "note-001", "status": "active", "text": "T", "related_fields": ["emergent_traits"],
              "related_residents": [], "experiences": SRC}]
    with pytest.raises(ValueError, match=r"developing_notes.set_status: note ID 'note-009' is not one of this resident's notes; "
                                         r"the note IDs supplied so far are \['note-001'\]"):
        vnotes.apply_edits(notes, {"start": [], "append_experience": [], "set_status": [{"id": "note-009", "status": "quiet"}]},
                           allowed_episodes={"episode-001"}, eligible_residents=set(), visible_quiet_ids=set())


# ---- 1b. Reply items named by place and quote; duplicate revises; started notes --

THRUM = ("A heavy, rhythmic thrumming vibrates through the silt of the lake bed, lending a new density "
         "to the darkness and causing the underwater reeds to stand more rigid.")
SEEDLING = "The potted seedling has settled more deeply into its terracotta base, its stem holding itself with a new, rigid strength."
WHERE = [{"type": "place", "id": "The Deep"}]
DURATION = {"gone_in": "a_few_nights"}


def _world_entries() -> list[dict]:
    texts = [THRUM, *(f"Entry {n}." for n in range(2, 7)), SEEDLING, "Entry 8.", "Entry 9.", "Entry 10."]
    return [{"id": f"we-{n:03d}", "text": text, "where": WHERE, "experiences": source("episode-004"), "active": True}
            for n, text in enumerate(texts, 1)]


def _check_entries(ops: dict) -> list[str]:
    reply = {"world_entries": {"append": [], "revise": [], "fade": [], **ops}}
    return ventries.validate_world_entries_reply(reply, _world_entries(), ["The Deep"], [], {},
                                                 {"episode-004", "episode-005"}, lambda *a: None)


def test_reply_item_error_names_its_place_in_the_reply_and_quotes_it():
    """Test 2 replay, Episode 5: the 7th appended item cited an unsupplied episode; the old
    message said append[7], which the model read as numbered world entry 7 (the seedling)."""
    appends = [{**DURATION, "text": f"New thing {n}.", "where": WHERE, "experiences": source("episode-005")} for n in range(1, 7)]
    # (Not entry 1's own text: an append repeating an active entry is its own error.)
    appends.append({**DURATION, "text": THRUM.replace("heavy", "low"), "where": WHERE,
                    "experiences": source("episode-001", "The Settling began.")})
    assert _check_entries({"append": appends}) == [
        'world_entries.append, the 7th item you sent (text "A low, rhythmic thrumming vibrates through the silt of the..."): '
        "experiences cite episode 'episode-001', which is not an episode ID this call can cite; citable episode IDs: "
        "['episode-004', 'episode-005']. An earlier episode becomes citable once it is requested in lookup_episodes and supplied."]


def test_ordinals_and_quotes():
    import venus_numbered_targets as vtargets
    assert [vtargets.ordinal(n) for n in (1, 2, 3, 4, 11, 12, 13, 21, 22, 23, 101, 111)] == [
        "1st", "2nd", "3rd", "4th", "11th", "12th", "13th", "21st", "22nd", "23rd", "101st", "111th"]
    assert vtargets.item_quote({"id": "note-001", "text": "T"}) == "id 'note-001'"
    assert vtargets.item_quote({"index": 2, "experiences": source()}) == 'experience "Silt clouded the water under the dock post."'
    assert vtargets.item_quote({"index": 2}) == "" and vtargets.reply_item("x.fade", 3, {"index": 2}) == "x.fade, the 3rd item you sent"


def test_schema_errors_count_reply_items_from_one_and_quote_them():
    schema = {"type": "object", "properties": {"world_entries": {"type": "object", "properties": {
        "append": {"type": "array", "items": {"type": "object", "properties": {"text": {"type": "string"}},
                                              "required": ["text", "where"]}}}}}}
    reply = {"world_entries": {"append": [{"text": "Ok.", "where": []}, {"text": "Silt hangs."}]}}
    assert vgrowth.validate_schema(reply, schema) == [
        'response.world_entries.append, the 2nd item you sent (text "Silt hangs.") is missing where']


def test_revise_repeating_an_active_entry_it_does_not_replace_is_rejected():
    """The same replay's retry: revise replace [7] (the seedling) with entry 1's text."""
    revise = {**DURATION, "replace": [7], "text": THRUM, "where": WHERE, "experiences": source("episode-005")}
    assert _check_entries({"revise": [revise]}) == [
        'world_entries.revise, the 1st item you sent (text "A heavy, rhythmic thrumming vibrates through the silt of the..."): '
        'text is the same as item 1 of the numbered `world_entries` list ("A heavy, rhythmic thrumming vibrates through the '
        'silt of the..."), which replace [7] does not include. A revise\'s text may not repeat an active item it does not '
        "replace; to revise item 1, put 1 in replace."]
    # Whitespace and case do not hide the repeat; revising the entry itself, or merging it in, is fine.
    loud = dict(revise, text="  " + THRUM.upper().replace(" ", "   "))
    assert "is the same as item 1" in _check_entries({"revise": [loud]})[0]
    assert _check_entries({"revise": [dict(revise, replace=[1])]}) == []
    assert _check_entries({"revise": [dict(revise, replace=[1, 7])]}) == []
    # A faded entry is no longer active, so it is not compared.
    entries = _world_entries()
    entries[0]["active"] = False
    reply = {"world_entries": {"append": [], "revise": [dict(revise, replace=[6])], "fade": []}}
    assert ventries.validate_world_entries_reply(reply, entries, ["The Deep"], [], {}, {"episode-005"}, lambda *a: None) == []


def test_revise_repeat_check_covers_resident_lists_and_world_items():
    character = {"world": {"knowledge": ["The dock creaks at night.", "The reeds lean."]}}
    reply = resident_and_story_reply("chronicler.resident.cat")
    reply["world_knowledge"]["revise"] = [{"replace": [2], "text": "the dock CREAKS at night.", "experiences": SRC}]
    assert vgrowth.validate_growth(reply, {"episode-001"}, character, "cat", set()) == [
        'world_knowledge.revise, the 1st item you sent (text "the dock CREAKS at night."): text is the same as item 1 of '
        'the numbered `world.knowledge` list ("The dock creaks at night."), which replace [2] does not include. '
        "A revise's text may not repeat an active item it does not replace; to revise item 1, put 1 in replace."]
    import venus_world_passes as vworld
    from test_world_passes import empty_growth
    mysteries = [{"text": "What taps the post?", "experiences": source(), "history": []},
                 {"text": "Why does silt rise?", "experiences": source(), "history": []}]
    growth = empty_growth()
    growth["open_mysteries"]["revise"] = [{"replace": [2], "question": "What taps the post?", "experiences": source()}]
    errors = vworld.validate_growth_reply(growth, mysteries, [], {"episode-001"}, vchron._check_story_dates)
    assert errors == ['open_mysteries.revise, the 1st item you sent (question "What taps the post?"): text is the same as '
                      'item 1 of the numbered `open_mysteries` list ("What taps the post?"), which replace [2] does not '
                      "include. A revise's text may not repeat an active item it does not replace; to revise item 1, put 1 in replace."]


# ---- 1c. Duplicate appends (Test 4 fade2: the Deep hum written twice in identical words) ----

HUM = "A rhythmic, low-frequency hum emanates from the deep silt, causing the underwater reeds to sway in synchronized, mathematical arcs."
HUM_LABEL = 'the 1st item you sent (text "A rhythmic, low-frequency hum emanates from the deep silt...")'


def _entry(text: str, **extra) -> dict:
    return {**DURATION, "text": text, "where": WHERE, "experiences": source("episode-005"), **extra}


def test_an_append_repeating_an_active_entry_is_rejected():
    assert _check_entries({"append": [_entry("  " + THRUM.lower().replace(" ", "  "))]}) == [
        'world_entries.append, the 1st item you sent (text "a heavy, rhythmic thrumming vibrates through the silt of the..."): '
        'text is the same as item 1 of the numbered `world_entries` list ("A heavy, rhythmic thrumming vibrates through '
        'the silt of the..."). An append may not repeat an active item; to change item 1, revise it with 1 in replace instead.']


def test_an_append_repeating_another_append_is_rejected():
    assert _check_entries({"append": [_entry(HUM), _entry(HUM.upper())]}) == [
        'world_entries.append, the 2nd item you sent (text "A RHYTHMIC, LOW-FREQUENCY HUM EMANATES FROM THE DEEP SILT..."): '
        f"text is the same as world_entries.append, {HUM_LABEL}. An append may not repeat another append in this draft; "
        "send the entry once."]


def test_an_append_repeating_a_revise_in_the_same_draft_is_rejected():
    """The fade2 shape: entry 1 revised to the hum, and the hum appended beside it."""
    errors = _check_entries({"revise": [_entry(HUM, replace=[1])], "append": [_entry(HUM)]})
    assert errors == [
        f"world_entries.append, {HUM_LABEL}: text is the same as world_entries.revise, {HUM_LABEL}. An append may not "
        "repeat a revise in this draft; the revise already gives the existing entry this text, so leave the append out."]


def test_near_duplicate_appends_pass():
    near = [_entry(HUM), _entry(HUM.rstrip(".")  + " below the dock."), _entry(THRUM.replace("heavy", "low"))]
    assert _check_entries({"append": near, "revise": [_entry(HUM.replace("hum", "drone"), replace=[1])]}) == []


def test_duplicate_append_check_covers_world_growth_and_resident_lists():
    import venus_world_passes as vworld
    from test_world_passes import empty_growth
    mysteries = [{"text": "What taps the post?", "experiences": source(), "history": []}]
    growth = empty_growth()
    growth["open_mysteries"]["append"] = [{"question": "what taps the  post?", "experiences": source()}]
    assert vworld.validate_growth_reply(growth, mysteries, [], {"episode-001"}, vchron._check_story_dates) == [
        'open_mysteries.append, the 1st item you sent (question "what taps the post?"): text is the same as item 1 of the '
        'numbered `open_mysteries` list ("What taps the post?"). An append may not repeat an active item; to change '
        "item 1, revise it with 1 in replace instead."]
    character = {"world": {"knowledge": ["The dock creaks at night."]},
                 "relationships": {"octopus": {"ways": ["We share the warm stone."]}}}
    reply = resident_and_story_reply("chronicler.resident.cat")
    reply["world_knowledge"]["append"] = [{"text": "The reeds lean.", "experiences": SRC},
                                          {"text": "The reeds  lean.", "experiences": SRC}]
    reply["relationship_updates"] = [{"who": "octopus", "regard": None, "ways_append": [
        {"text": "we share the warm stone.", "experiences": SRC}], "ways_revise": [], "ways_attach_experience": [], "ways_remove": [], "closeness_delta": None}]
    assert vgrowth.validate_growth(reply, {"episode-001"}, character, "cat", {"octopus"}) == [
        'world_knowledge.append, the 2nd item you sent (text "The reeds lean."): text is the same as world_knowledge.append, '
        'the 1st item you sent (text "The reeds lean."). An append may not repeat another append in this draft; send the entry once.',
        'relationship_updates[who=octopus].ways_append, the 1st item you sent (text "we share the warm stone."): text is the '
        'same as item 1 of the numbered `ways` list for octopus ("We share the warm stone."). An append may not repeat an '
        "active item; to change item 1, revise it with 1 in replace instead."]


STARTED = ("A note started in this reply has no ID until code assigns one after the reply, so no item in the reply can "
           "name it: a started note takes all of tonight's experiences in its own start item's experiences_append list. "
           "append_experience targets only note IDs listed under the supplied active notes")


def test_appending_to_a_note_started_in_the_same_reply_says_where_its_experiences_go():
    """Test 2 replay, Episode 2, Anglerfish: start a note and append to it under an invented ID."""
    start = {"text": "You held still in the grit.", "related_fields": ["emergent_traits"], "related_residents": [],
             "experiences_append": SRC}
    append = {"id": "the-electric-grit-tension", "experiences_append": SRC}
    edits = {"start": [start], "append_experience": [append], "promote": [], "set_status": []}
    with pytest.raises(ValueError) as caught:
        vnotes.apply_edits([], edits, allowed_episodes={"episode-001"}, eligible_residents=set(), visible_quiet_ids=set())
    assert str(caught.value) == (
        "developing_notes.append_experience: note ID 'the-electric-grit-tension' is not one of this resident's notes; "
        "the note IDs supplied so far are []. " + STARTED + ", or quiet notes read in full with search_quiet_notes.")
    # Without a start in the reply the message is unchanged.
    with pytest.raises(ValueError) as caught:
        vnotes.apply_edits([], dict(edits, start=[]), allowed_episodes={"episode-001"}, eligible_residents=set(),
                           visible_quiet_ids=set())
    assert "started" not in str(caught.value)

    import venus_world_passes as vworld
    from test_world_passes import NOTE, notes_reply
    world_start = {"text": "Grit hung in the Deep.", "experiences_append": source()}
    errors = vworld.validate_growth_reply(notes_reply(start=[world_start], append_experience=[
        {"id": "wnote-002", "experiences_append": source()}]), [], [], {"episode-001"}, vchron._check_story_dates, notes=[NOTE])
    assert errors == ["world_developing_notes.append_experience, the 1st item you sent (id 'wnote-002'): unknown note ID "
                      "'wnote-002'; use only the supplied active note IDs (['wnote-001']). " + STARTED + "."]
    errors = vworld.validate_growth_reply(notes_reply(append_experience=[{"id": "wnote-002", "experiences_append": source()}]),
                                          [], [], {"episode-001"}, vchron._check_story_dates, notes=[NOTE])
    assert len(errors) == 1 and "started" not in errors[0]


def test_dossier_field_is_the_one_the_label_starts_with():
    import venus_failure_dossier as vdossier
    error = ('world_entries.revise, the 1st item you sent (text "Its arc leans; relationship_updates: none"): '
             "text is the same as item 1")
    assert vdossier.field_of(error) == "world_entries"
    assert vdossier.field_of('revise, the 1st item you sent (text "world_knowledge"): replace must hold 2') == "revise"


# ---- 2 & 3. Containment and the dossier --------------------------------------

def inkblob_revises_its_staged_append(label: str):
    """The pilot replay's failure: Inkblob stages a new form, then at the preview check revises it as number 7."""
    if not label.startswith("chronicler.resident.inkblob"):
        return None
    reply = resident_and_story_reply("chronicler.resident.inkblob")
    reply["withdraw_staged_changes"] = []
    if label == "chronicler.resident.inkblob":
        reply["form_vocabulary"]["append"] = [{"text": "rhythmic synchronization: swelling in time with another.", "experiences": SRC}]
    else:
        reply["form_vocabulary"]["revise"] = [copy.deepcopy(SEVEN)]
    return reply


def test_resident_growth_failure_is_contained_and_dossier_written(sandbox):
    wb, story, ep_dir, _ = sandbox
    sheet = wb / "characters" / "inkblob.toml"
    # The replayed failure had six forms, so keep six however many the sheet holds now.
    lines = sheet.read_text(encoding="utf-8").splitlines(keepends=True)
    first = lines.index("form_vocabulary = [\n") + 1
    last = lines.index("]\n", first)
    sheet.write_text("".join(lines[:min(first + 6, last)] + lines[last:]), encoding="utf-8")
    ink_before = sheet.read_text(encoding="utf-8")
    calls = []
    summary = run(sandbox, scripted(calls=calls, override=inkblob_revises_its_staged_append))
    assert calls.count("chronicler.resident.inkblob.verify") == 1 and "chronicler.resident.inkblob.verify.retry" in calls
    # The episode applied; only the Inkblob's growth was dropped.
    assert summary["mode"] == "applied" and summary["validation"]["passed"]
    [failure] = summary["contained_failures"]
    assert failure["label"] == "chronicler.resident.inkblob" and failure["scope"] == "resident_growth"
    assert failure["dossier"] == "chronicler-growth-resident-inkblob-failure.md"
    assert failure["errors"][0].startswith(SEVEN_LABEL + ": replace contains 7, which is not a numbered item.")
    assert (wb / "characters" / "inkblob.toml").read_text(encoding="utf-8") == ink_before
    ledger = json.loads((story / "state" / "ledger.json").read_text(encoding="utf-8"))
    # Code bookkeeping still ran for the Inkblob: this episode's journal and its record pass.
    assert ledger["residents"]["inkblob"]["recent_journals"][-1]["episode"] == 1
    assert [r["id"] for r in ledger["continuity"]["residents"]["inkblob"]["episodes"]] == ["episode-001"]
    assert "inkblob" not in summary["resident_replies"] and "cat" in summary["resident_replies"]
    assert (ep_dir / "chronicler" / "chronicler-record-resident-inkblob-reply.json").exists()
    saved = json.loads((ep_dir / "chronicler-summary.json").read_text(encoding="utf-8"))
    assert saved["contained_failures"] == summary["contained_failures"] == saved["validation"]["contained_failures"]
    transcript = (ep_dir / "EPISODE-TRANSCRIPT.md").read_text(encoding="utf-8")
    assert "Contained Chronicler failures: 1 call(s)" in transcript
    assert "`chronicler.resident.inkblob`: dropped character sheet and developing_notes changes" in transcript

    chron = ep_dir / "chronicler"
    dossier = (chron / "chronicler-growth-resident-inkblob-failure.md").read_text(encoding="utf-8")
    assert dossier.startswith("# Failure dossier: `chronicler.resident.inkblob`\n")
    assert "- **Episode:** 1" in dossier and "failing round: `chronicler.resident.inkblob.verify`" in dossier
    assert "- **Outcome:** Contained. The Inkblob's growth changes for this episode were dropped" in dossier
    assert "## Attempt 1 (`chronicler.resident.inkblob.verify`)" in dossier
    assert "## Attempt 2 (`chronicler.resident.inkblob.verify.retry`)" in dossier
    assert dossier.count(f"- {SEVEN_LABEL}: replace contains 7, which is not a numbered item.") == 2
    assert dossier.count("Reply field `form_vocabulary`, verbatim:") == 2 and '"replace": [\n    7\n   ]' in dossier
    assert "The field's bullet in the prompt:\n\n- **`form_vocabulary`**" in dossier
    assert "Input section `### Your form vocabulary`:" in dossier
    assert "Input section `### Current numbered `form_vocabulary``:" in dossier and "\n6. " in dossier
    assert "Staged changes for `form_vocabulary` shown in the input" in dossier and '"id": "change-001"' in dossier
    assert "rhythmic synchronization: swelling in time with another." in dossier
    for name in ("chronicler-growth-resident-inkblob-failure-attempt-01-input.txt",
                 "chronicler-growth-resident-inkblob-failure-attempt-02-reply.json",
                 "chronicler-growth-resident-inkblob-held.json", "chronicler-growth-resident-inkblob-prompt.txt"):
        assert f"- `{name}`" in dossier and (chron / name).exists()


@pytest.mark.parametrize("missing_relationship_target", [False, True])
def test_inkblob_growth_with_two_notes_and_first_meeting(sandbox, missing_relationship_target):
    wb, story, ep_dir, _ = sandbox
    ep_path = ep_dir / "episode.json"
    ep = json.loads(ep_path.read_text(encoding="utf-8"))
    ep["residents"]["inkblob"]["opening"]["where_i_go"] = "The Dock"
    ep_path.write_text(json.dumps(ep), encoding="utf-8")

    label = "chronicler.resident.inkblob"
    draft = resident_and_story_reply(label)
    regard = {"text": "You found their quiet company steadying.", "experiences": source()}
    way = {"text": "You matched their even drift.", "experiences": source()}
    draft["relationship_updates"] = [{"who": "axolotl", "regard": regard, "ways_append": [way],
                                      "ways_attach_experience": [], "ways_revise": [], "ways_remove": [],
                                      "closeness_delta": None}]
    trait = {"text": "You learned to slow your ripples.", "related_fields": ["emergent_traits"],
             "related_residents": ["axolotl"], "experiences_append": source()}
    hunch = {"text": "You wondered what stirred the water.", "related_fields": ["world_hunch"],
             "related_residents": [], "experiences_append": source()}
    draft["developing_notes"]["start"] = [trait, hunch]
    if missing_relationship_target:
        hunch["related_fields"] = ["relationship_updates"]

    calls = []
    summary = run(sandbox, scripted(calls=calls, override={label: draft, label + ".retry": draft}.get))
    inkblob_calls = [call for call in calls if call.startswith(label)]
    if missing_relationship_target:
        # Only developing_notes is dropped (partly contained); the first meeting still applies.
        assert inkblob_calls == [label, label + ".retry", label + ".verify"]
        [failure] = summary["contained_failures"]
        assert failure["errors"] == ["relationship notes require at least one related resident"]
        assert failure["outcome"] == "partly contained" and failure["dropped"] == "developing_notes"
        assert failure["item"] == draft["developing_notes"]
        assert not any("cleared related_residents" in message for message in summary["validation"]["soft_adjustments"])
        _, characters = vctx.load_characters(wb)
        assert characters["inkblob"]["relationships"]["axolotl"] == {
            "regard": regard["text"], "ways": [way["text"]], "closeness": 0}
        ledger = json.loads((story / "state" / "ledger.json").read_text(encoding="utf-8"))
        assert not ledger["continuity"]["residents"]["inkblob"].get("developing_notes")
        return

    assert inkblob_calls == [label, label + ".verify"]
    assert summary["validation"]["passed"] and not summary["contained_failures"]
    _, characters = vctx.load_characters(wb)
    assert characters["inkblob"]["relationships"]["axolotl"] == {
        "regard": regard["text"], "ways": [way["text"]], "closeness": 0}
    ledger = json.loads((story / "state" / "ledger.json").read_text(encoding="utf-8"))
    notes = ledger["continuity"]["residents"]["inkblob"]["developing_notes"]
    assert [(note["text"], note["related_fields"], note["related_residents"], note["experiences"]) for note in notes] == [
        (item["text"], item["related_fields"], [], item["experiences_append"]) for item in (trait, hunch)]
    chron = ep_dir / "chronicler"
    validation = json.loads((chron / "chronicler-validation.json").read_text(encoding="utf-8"))
    assert [message for message in validation["soft_adjustments"] if "cleared related_residents" in message] == [
        'inkblob: developing_notes.start, the 1st item you sent (text "You learned to slow your ripples."): '
        "cleared related_residents ['axolotl'] because related_fields omit relationship_updates"]
    saved_reply = json.loads((chron / "chronicler-resident-inkblob-reply.json").read_text(encoding="utf-8"))
    assert saved_reply["developing_notes"] == draft["developing_notes"]
    assert saved_reply["developing_notes"]["start"][0]["related_residents"] == ["axolotl"]


OCTOPUS_GROWTH = "chronicler.resident.octopus"


def _octopus_reply(*attachments):
    reply = resident_and_story_reply(OCTOPUS_GROWTH)
    reply["relationship_updates"] = [{"who": "inkblob", "regard": None, "closeness_delta": None,
                                      "ways_append": [], "ways_attach_experience": list(attachments),
                                      "ways_revise": [], "ways_remove": []}]
    return reply


@pytest.fixture
def octopus_growth(sandbox):
    wb, story, ep_dir, _ = sandbox
    ep_path = ep_dir / "episode.json"
    ep = json.loads(ep_path.read_text(encoding="utf-8"))
    ep["episode"] = 2
    ep_path.write_text(json.dumps(ep), encoding="utf-8")
    shared, characters = vctx.load_characters(wb)
    octopus = characters["octopus"]
    ways = ["You rested by the rail together.", "You kept time with their tapping."]
    octopus["relationships"]["inkblob"]["ways"] = ways
    path = wb / "characters" / "octopus.toml"
    path.write_text(vchron.dump_character_toml(octopus, shared, path.read_text(encoding="utf-8")), encoding="utf-8")
    repeats = [{"index": i, "experiences": source("episode-001", way)} for i, way in enumerate(ways, 1)]
    history = [{"episode_id": "episode-001", "field": "relationship_updates.inkblob.ways", "operation": "append",
                "before": [], "change": {"text": way, "experiences": attach["experiences"]}}
               for way, attach in zip(ways, repeats)]
    notes = [{"id": f"note-{i:03d}", "status": "active", "text": way, "related_fields": ["relationship_updates"],
              "related_residents": ["inkblob"], "experiences": attach["experiences"]}
             for i, (way, attach) in enumerate(zip(ways, repeats), 1)]
    ledger = vchron.default_ledger()
    ledger.update(last_episode=1, continuity={"world": {"episodes": []}, "residents": {
        "octopus": {"episodes": [{"id": "episode-001", "episode": 1, "text": "You waited by the rail."}],
                    "arc": [], "developing_notes": notes, "growth_history": history}}})
    path = story / "state" / "ledger.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(ledger), encoding="utf-8")
    bad = {"index": 3, "experiences": source("episode-002", "You settled as their tapping grew softer.")}
    note_appends = [{"id": note["id"], "experiences_append": source("episode-002", f"You felt the rail shift at spot {i}.")}
                    for i, note in enumerate(notes, 1)]
    return path, repeats, bad, notes, note_appends


def test_appending_with_resident_tags_uses_the_existing_note_fields(sandbox, octopus_growth):
    ledger_path, _, _, notes, appends = octopus_growth
    ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
    notes[0].update(related_fields=["emergent_traits"], related_residents=[])
    ledger["continuity"]["residents"]["octopus"]["developing_notes"] = notes
    ledger_path.write_text(json.dumps(ledger), encoding="utf-8")
    for app in appends:
        app["related_residents"] = ["inkblob"]
    draft = resident_and_story_reply(OCTOPUS_GROWTH)
    draft["developing_notes"]["append_experience"] = appends
    calls = []
    summary = run(sandbox, scripted(calls=calls, override={OCTOPUS_GROWTH: draft}.get))
    assert [call for call in calls if call.startswith(OCTOPUS_GROWTH)] == [OCTOPUS_GROWTH, OCTOPUS_GROWTH + ".verify"]
    assert summary["validation"]["passed"] and not summary["contained_failures"]
    adjustments = summary["validation"]["soft_adjustments"]
    assert [message for message in adjustments if "cleared related_residents" in message] == [
        "octopus: developing_notes.append_experience, the 1st item you sent (id 'note-001'): "
        "cleared related_residents ['inkblob'] because related_fields omit relationship_updates"]
    saved = json.loads(ledger_path.read_text(encoding="utf-8"))
    assert saved["continuity"]["residents"]["octopus"]["developing_notes"] == [
        {**note, "experiences": note["experiences"] + app["experiences_append"]} for note, app in zip(notes, appends)]


def test_octopus_bad_attachment_keeps_both_notes_and_deduplicates_repeats(sandbox, octopus_growth, capsys):
    wb, story, ep_dir, div = sandbox
    ledger_path, repeats, bad, notes, appends = octopus_growth
    first, retry = _octopus_reply(bad), _octopus_reply(*repeats, bad)
    for reply in (first, retry):
        reply["developing_notes"]["append_experience"] = appends
    calls, seen = [], {}
    summary = vchron.run_chronicler(ep_dir=ep_dir, divination=div, worldbuilding=wb, story_dir=story,
        apply=True, no_embed=True, verbose=True,
        caller=scripted(calls=calls, seen=seen, override={OCTOPUS_GROWTH: first, OCTOPUS_GROWTH + ".retry": retry}.get))
    assert summary["validation"]["passed"]
    assert [label for label in calls if label.startswith(OCTOPUS_GROWTH)] == [
        OCTOPUS_GROWTH, OCTOPUS_GROWTH + ".retry", OCTOPUS_GROWTH + ".verify"]
    saved = summary["resident_replies"]["octopus"]["relationship_updates"][0]
    assert saved["ways_attach_experience"] == repeats
    scope = json.loads(ledger_path.read_text(encoding="utf-8"))["continuity"]["residents"]["octopus"]
    assert [note["experiences"] for note in scope["developing_notes"]] == [
        note["experiences"] + edit["experiences_append"] for note, edit in zip(notes, appends)]
    assert [record["operation"] for record in scope["growth_history"] if record["field"].endswith(".ways")] == ["append", "append"]

    [failure] = summary["contained_failures"]
    assert failure["kind"] == "attachment_index" and failure["item"] == bad
    assert failure["errors"][0].startswith("relationship_updates[who=inkblob].ways_attach_experience, the 3rd item you sent")
    assert "has 2 numbered items; valid numbers are 1-2" in failure["errors"][0]
    assert "the 1st item you sent" in seen[OCTOPUS_GROWTH + ".retry"][-1]["content"]
    chron = ep_dir / "chronicler"
    validation = json.loads((chron / "chronicler-validation.json").read_text(encoding="utf-8"))
    persisted = json.loads((ep_dir / "chronicler-summary.json").read_text(encoding="utf-8"))
    assert validation["contained_failures"] == persisted["contained_failures"] == [failure]
    line = next(line for line in capsys.readouterr().out.splitlines() if "[CONTAINED]" in line)
    assert json.dumps(bad, ensure_ascii=False) in line and failure["errors"][0] in line
    dossier = chron / failure["dossier"]
    assert "remaining draft passed validation" in dossier.read_text(encoding="utf-8")
    for number, sent in enumerate((first, retry), 1):
        reply_path = chron / f"{dossier.stem}-attempt-{number:02d}-reply.json"
        assert json.loads(reply_path.read_text(encoding="utf-8")) == sent


@pytest.mark.parametrize("other_error", ["remove", "uncitable", "malformed"])
def test_bad_attach_does_not_hide_another_error(sandbox, octopus_growth, other_error):
    ledger_path, _, bad, notes, appends = octopus_growth
    reply = _octopus_reply(copy.deepcopy(bad))
    reply["developing_notes"]["append_experience"] = appends
    rel = reply["relationship_updates"][0]
    if other_error == "remove":
        rel["ways_remove"] = [bad]
    elif other_error == "uncitable":
        rel["ways_attach_experience"][0]["experiences"] = source("episode-009")
    else:
        rel["ways_attach_experience"][0].update(index=0, unexpected=True)
    summary = run(sandbox, scripted(override={OCTOPUS_GROWTH: reply, OCTOPUS_GROWTH + ".retry": reply}.get))
    # The other error is not an attachment index, so the attachment rule alone does not
    # apply: the whole Inkblob entry goes (not just the attachment), and the notes stay.
    [failure] = summary["contained_failures"]
    assert failure["kind"] == "part" and failure["dropped"] == "relationship_updates[who=inkblob]"
    assert failure["outcome"] == "partly contained" and failure["item"] == reply["relationship_updates"]
    assert len(failure["errors"]) >= 2  # the attachment index and the other error, both kept in the record
    assert summary["resident_replies"]["octopus"]["relationship_updates"] == []
    scope = json.loads(ledger_path.read_text(encoding="utf-8"))["continuity"]["residents"]["octopus"]
    assert scope["developing_notes"] == [
        {**note, "experiences": note["experiences"] + edit["experiences_append"]} for note, edit in zip(notes, appends)]


def test_bad_attach_on_first_attempt_can_be_fixed_by_retry(sandbox, octopus_growth):
    ledger_path, _, bad, _, _ = octopus_growth
    corrected = {**bad, "index": 1}
    summary = run(sandbox, scripted(override={OCTOPUS_GROWTH: _octopus_reply(bad),
                                             OCTOPUS_GROWTH + ".retry": _octopus_reply(corrected)}.get))
    assert summary["contained_failures"] == []
    scope = json.loads(ledger_path.read_text(encoding="utf-8"))["continuity"]["residents"]["octopus"]
    assert scope["growth_history"][-1]["change"] == corrected


def test_bad_attach_in_verification_preserves_staged_changes(sandbox, octopus_growth):
    _, _, bad, _, _ = octopus_growth
    staged_edit = {"text": "You traced a circle near them.", "experiences": source("episode-002")}
    first = _octopus_reply()
    first["relationship_updates"][0]["ways_append"] = [staged_edit]
    verification = _octopus_reply(bad)
    verification["emergent_traits"]["attach_experience"] = [{**bad, "index": 0}]
    verification["world_knowledge"]["attach_experience"] = [{**bad, "index": 999}]
    calls = []
    summary = run(sandbox, scripted(calls=calls, override={OCTOPUS_GROWTH: first,
        OCTOPUS_GROWTH + ".verify": verification, OCTOPUS_GROWTH + ".verify.retry": verification}.get))
    assert [label for label in calls if label.startswith(OCTOPUS_GROWTH)] == [
        OCTOPUS_GROWTH, OCTOPUS_GROWTH + ".verify", OCTOPUS_GROWTH + ".verify.retry"]
    assert {failure["item"]["index"] for failure in summary["contained_failures"]} == {0, 3, 999}
    [rel] = summary["resident_replies"]["octopus"]["relationship_updates"]
    assert rel["ways_append"] == [staged_edit] and rel["ways_attach_experience"] == []


def test_resident_record_failure_keeps_journal_and_runs_growth(sandbox):
    _, story, ep_dir, _ = sandbox

    def bad_arc(label):
        if label.startswith("chronicler.record.resident.cat"):
            return {"arc": {"append": [], "revise": [{"replace": [2], "text": "T.", "evidence": ["episode-001"]}]},
                    "lookup_episodes": [], "withdraw_staged_changes": []}
        return None

    calls = []
    summary = run(sandbox, scripted(calls=calls, override=bad_arc))
    [failure] = summary["contained_failures"]
    assert failure["scope"] == "resident_record" and failure["resident"] == "cat"
    assert 'arc.revise, the 1st item you sent (text "T."): replace contains 2, which is not a numbered item.' in failure["errors"][0]
    assert "chronicler.resident.cat" in calls  # growth still ran
    ledger = json.loads((story / "state" / "ledger.json").read_text(encoding="utf-8"))
    cat = ledger["continuity"]["residents"]["cat"]
    assert cat["arc"] == [] and [r["id"] for r in cat["episodes"]] == ["episode-001"] and cat["episodes"][0]["text"]
    dossier = (ep_dir / "chronicler" / "chronicler-record-resident-cat-failure.md").read_text(encoding="utf-8")
    assert "Contained. The Cat's record pass (arc edits)" in dossier
    assert "Input section `## Historical arc (numbered; revise by number)`:" in dossier


def test_structural_failure_still_holds_and_writes_a_held_dossier(sandbox, monkeypatch):
    _, story, ep_dir, _ = sandbox
    real = vchron._growth_with_history

    def broken(caller, label, *args, **kwargs):
        if label == "chronicler.resident.octopus":
            raise vchron.CallFailure("chronicler.resident.octopus: cannot prepare the draft preview: boom",
                                     label=label, kind="preview", contained=False, errors=["boom"], attempts=[])
        return real(caller, label, *args, **kwargs)

    monkeypatch.setattr(vchron, "_growth_with_history", broken)
    with pytest.raises(vchron.CallFailure, match="cannot prepare the draft preview"):
        run(sandbox, scripted())
    assert not (story / "state" / "ledger.json").exists()
    dossier = (ep_dir / "chronicler" / "chronicler-growth-resident-octopus-failure.md").read_text(encoding="utf-8")
    assert "- **Outcome:** Held." in dossier and "No attempt was recorded for this call." in dossier


def test_only_model_failures_are_containable():
    assert vdrafts.containable(vdrafts.DraftLoopError("x", kind="invalid"))
    assert vdrafts.containable(vdrafts.DraftLoopError("x", kind="verification_limit"))
    assert not vdrafts.containable(vdrafts.DraftLoopError("x", kind="preview"))
    try:
        try:
            raise ConnectionError("embedder down")
        except ConnectionError as cause:
            raise vdrafts.DraftLoopError("lookup failed", kind="lookup") from cause
    except vdrafts.DraftLoopError as exc:
        assert not vdrafts.containable(exc)
    try:
        try:
            raise ValueError("repeated episode request")
        except ValueError as cause:
            raise vdrafts.DraftLoopError("lookup failed", kind="lookup") from cause
    except vdrafts.DraftLoopError as exc:
        assert vdrafts.containable(exc)
    assert not vdrafts.containable(RuntimeError("Ollama connection failed"))


# ---- Replay chaining ------------------------------------------------------------

def test_replay_continues_past_contained_failures_and_stops_on_hold(pilot, tmp_path, monkeypatch):
    root = pilot
    out = tmp_path / "replay"
    monkeypatch.setattr(replay.vctx, "require_ready_prompts", lambda: None)
    monkeypatch.setattr(replay.chronicler, "check_mode_change", lambda *a, **k: None)
    results = iter([
        {"mode": "applied", "validation": {"passed": True},
         "contained_failures": [{"label": "chronicler.resident.inkblob", "dropped": "growth", "dossier": "d.md", "errors": ["e"]}]},
        {"mode": "held", "validation": {"passed": False}},
    ])
    monkeypatch.setattr(replay.chronicler, "run_chronicler", lambda **kw: next(results))
    result = replay.chronicle(root, out, [1, 2], dry_run=False, caller_factory=lambda: "caller")
    assert [r["status"] for r in result["results"]] == ["applied_with_contained_failures", "held"]
    assert result["results"][0]["contained_failures"][0]["dossier"] == "d.md"

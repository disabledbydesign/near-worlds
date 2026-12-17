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
SEVEN = {"text": "ease & warmth, deeper: swelling in time with another's breath.", "experiences": SRC, "replace": [7]}


# ---- 1. Informative messages -------------------------------------------------

def test_form_vocabulary_revise_past_the_list_names_count_and_valid_numbers():
    character = {"body": {"form_vocabulary": [f"form {i}" for i in range(1, 7)]}}
    reply = resident_and_story_reply("chronicler.resident.inkblob")
    reply["form_vocabulary"]["revise"] = [SEVEN]
    errors = vgrowth.validate_growth(reply, {"episode-001"}, character, "inkblob", set())
    assert errors == ["form_vocabulary.revise[1]: replace contains 7, which is not a numbered item. "
                      "The numbered `form_vocabulary` list has 6 numbered items; valid numbers are 1-6." + APPENDED]


def test_overlap_non_integer_and_empty_lists_are_described():
    character = {"personality": {"emergent_traits": ["one"]}, "world": {"knowledge": []}}
    reply = resident_and_story_reply("chronicler.resident.cat")
    reply["emergent_traits"]["revise"] = [{"text": "One, deeper.", "experiences": SRC, "replace": [1]}]
    reply["emergent_traits"]["remove"] = [{"index": 1, "experiences": SRC}]
    reply["world_knowledge"]["revise"] = [{"text": "X.", "experiences": SRC, "replace": ["2"]}]
    errors = vgrowth.validate_growth(reply, {"episode-001"}, character, "cat", set())
    assert errors == [
        "world_knowledge.revise[1]: replace contains \"2\", which is not a whole number. "
        "The numbered `world.knowledge` list has no numbered items, so no number is valid.",
        "emergent_traits.remove[1]: index is 1, which emergent_traits.revise[1] in this draft already targets. "
        "Each numbered item can be the target of one edit per draft."]


def test_relationship_ways_world_entries_arc_map_and_notes_messages():
    character = {"relationships": {"octopus": {"closeness": 1, "ways": ["a", "b"]}}}
    reply = resident_and_story_reply("chronicler.resident.cat")
    reply["relationship_updates"] = [{"who": "octopus", "regard": None, "ways_append": [], "ways_revise": [],
                                      "ways_remove": [{"index": 3, "experiences": SRC}], "closeness_delta": None}]
    assert vgrowth.validate_growth(reply, {"episode-001"}, character, "cat", {"octopus"}) == [
        "relationship_updates[who=octopus].ways_remove[1]: index is 3, which is not a numbered item. "
        "The numbered `ways` list for octopus has 2 numbered items; valid numbers are 1-2." + APPENDED]

    entries = [{"id": "w1", "text": "A swirl.", "where": [], "experiences": SRC, "active": True}]
    ops = {"world_entries": {"append": [], "revise": [], "fade": [{"index": 4, "experiences": SRC}]}}
    errors = ventries.validate_world_entries_reply(ops, entries, ["The Dock"], [], {}, {"episode-001"}, lambda *a: None)
    assert errors == ["world_entries.fade[1]: index is 4, which is not a numbered item. "
                      "The numbered `world_entries` list has 1 numbered item; the only valid number is 1." + APPENDED]

    _, errors = vcont.apply_history_edits([], append=[], revise=[{"replace": [3], "text": "T.", "evidence": ["e1"]}],
                                          allowed_evidence={"e1"})
    assert errors == ["arc.revise[1]: replace contains 3, which is not a numbered item. "
                      "The numbered arc list has no numbered items, so no number is valid." + APPENDED]

    with pytest.raises(ValueError, match=r"known_places.revise\[1\]: replace contains 9, which is not a numbered item. "
                                         r"The numbered known_places list has no numbered items"):
        vrmap.apply_edits([], {"append": [], "revise": [{"replace": [9], "place": "X"}]}, resident="cat", episode=1,
                          allowed={"episode-001"}, known_residents=set())

    notes = [{"id": "note-001", "status": "active", "text": "T", "related_fields": ["emergent_traits"],
              "related_residents": [], "experiences": SRC}]
    with pytest.raises(ValueError, match=r"developing_notes.set_status: note ID 'note-009' is not one of this resident's notes; "
                                         r"the note IDs supplied so far are \['note-001'\]"):
        vnotes.apply_edits(notes, {"start": [], "append_experience": [], "set_status": [{"id": "note-009", "status": "quiet"}]},
                           allowed_episodes={"episode-001"}, eligible_residents=set(), visible_quiet_ids=set())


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
    ink_before = (wb / "characters" / "inkblob.toml").read_text(encoding="utf-8")
    calls = []
    summary = run(sandbox, scripted(calls=calls, override=inkblob_revises_its_staged_append))
    assert calls.count("chronicler.resident.inkblob.verify") == 1 and "chronicler.resident.inkblob.verify.retry" in calls
    # The episode applied; only the Inkblob's growth was dropped.
    assert summary["mode"] == "applied" and summary["validation"]["passed"]
    [failure] = summary["contained_failures"]
    assert failure["label"] == "chronicler.resident.inkblob" and failure["scope"] == "resident_growth"
    assert failure["dossier"] == "chronicler-growth-resident-inkblob-failure.md"
    assert failure["errors"][0].startswith("form_vocabulary.revise[1]: replace contains 7, which is not a numbered item.")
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
    assert dossier.count("- form_vocabulary.revise[1]: replace contains 7, which is not a numbered item.") == 2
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
    assert "arc.revise[1]: replace contains 2, which is not a numbered item." in failure["errors"][0]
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

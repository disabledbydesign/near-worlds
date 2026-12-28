"""Stage 2: the two sequential world Chronicler passes (record, then growth)."""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import venus_chronicler as vchron  # noqa: E402
import venus_context as vctx  # noqa: E402
import venus_world_passes as vworld  # noqa: E402
from test_venus_chronicler import _copy_world_sandbox, _stage_structured_maps, _synthetic_episode_dir, fill_links  # noqa: E402

NO_SIGNAL = {"active_signal_for_diviner": None, "pending_reply_for_away_anglerfish": None}


def empty_record() -> dict:
    return {"set_aside": [], "world_entries": {"append": [], "revise": [], "revive": [], "fade": []},
            "lookup_episodes": [], "withdraw_staged_changes": []}


def empty_growth(signal: dict | None = None) -> dict:
    return {"set_aside": [], "open_mysteries": {"append": [], "revise": [], "fade": []},
            "world_developing_notes": {"start": [], "append_experience": [], "promote": [], "set_status": []},
            "emerging_themes": {"append": [], "revise": []},
            "deep_signal_update": copy.deepcopy(signal or NO_SIGNAL), "world_proposals": [],
            "lookup_episodes": [], "withdraw_staged_changes": []}


def world_pass_reply(label: str, record: dict | None = None, growth: dict | None = None) -> dict | None:
    """Stub both world passes: the first reply stages, every preview check confirms."""
    if label.startswith(vworld.RECORD_LABEL):
        return empty_record() if label.endswith(".verify") else copy.deepcopy(record or empty_record())
    if label.startswith(vworld.GROWTH_LABEL):
        reply = copy.deepcopy(growth or empty_growth())
        return empty_growth(reply["deep_signal_update"]) if label.endswith(".verify") else reply
    return None


def resident_and_story_reply(label: str) -> dict:
    if label.startswith("chronicler.record.resident."):
        return {"arc": {"append": [], "revise": []}, "lookup_episodes": []}
    if label.startswith("chronicler.resident."):
        return {"emergent_traits": {"append": [], "attach_experience": [], "revise": [], "remove": []},
                "world_knowledge": {"append": [], "attach_experience": [], "revise": [], "remove": []}, "relationship_updates": [],
                "known_places": {"append": [], "revise": []}, "form_vocabulary": {"append": [], "revise": []},
                "developing_notes": {"start": [], "append_experience": [], "promote": [], "set_status": []}, "set_aside": [], "search_quiet_notes": [],
                "lookup_episodes": [], "lookup_map_history": []}
    if label.startswith("chronicler.story"):
        return {"episode_story": "Mist lay over the dock."}
    if label == "chronicler.places":
        return {"append": [], "revise": []}
    raise AssertionError(f"Unexpected call: {label}")


def source(episode: str = "episode-001", text: str = "Silt clouded the water under the dock post.") -> list[dict]:
    return [{"episode_id": episode, "experience": text}]


def scripted(record=None, growth=None, seen=None, calls=None, override=None):
    def caller(label, messages, schema):
        if calls is not None:
            calls.append(label)
        if seen is not None:
            seen[label] = copy.deepcopy(messages)
        parsed = override(label) if override else None
        if parsed is None:
            parsed = world_pass_reply(label, record, growth)
        if parsed is None:
            parsed = resident_and_story_reply(label)
        return {"parsed": fill_links(copy.deepcopy(parsed), schema), "raw": {}, "seconds": 0.01}
    return caller


@pytest.fixture
def sandbox(tmp_path):
    wb, story = _copy_world_sandbox(tmp_path)
    _stage_structured_maps(wb)
    ep_dir, div = _synthetic_episode_dir(tmp_path, wb)
    return wb, story, ep_dir, div


def run(sandbox, caller, **kw):
    wb, story, ep_dir, div = sandbox
    return vchron.run_chronicler(ep_dir=ep_dir, divination=div, worldbuilding=wb, story_dir=story,
                                 apply=True, no_embed=True, caller=caller, verbose=False, **kw)


def test_applied_carry_chain_and_archive_rewind(sandbox, tmp_path, monkeypatch):
    import venus_carry as carry
    import venus_dice as dice

    wb, story, _, sample = sandbox
    places = vctx.load_places(wb)
    rules = dice.load_rules()
    rules["returning_threads"]["chance"] = 1
    rules["carry_over"]["second_night_chance"] = 0
    monkeypatch.setattr(dice, "load_rules", lambda: rules)
    lingering_id = "episode-001/happening-1"
    ledgers = []
    for number in (1, 2, 3):
        before = vchron.load_ledger(story)
        night = carry.prepare_night(before, places, seed=number, rolled_place_count=0)
        assert lingering_id in [h["happening_id"] for h in night.carried] if number > 1 else not night.carried
        assert bool(night.returning_thread) is (number == 2)
        draft = copy.deepcopy(sample)
        targets = [p for p in night.allowed_places if p != "The Porch"][:2]
        if night.returning_thread:
            targets.append(night.returning_thread["place"])
            draft["happenings"].append(copy.deepcopy(draft["happenings"][0]))
        for index, (h, place) in enumerate(zip(draft["happenings"], targets), 1):
            h.update(name=f"Warm timber {number}-{index}", where=place,
                     how_it_can_be_sensed=[{"from": place, "what": "Damp warmth.", "edge": "Warmth."}])
        ep_dir = tmp_path / f"carry-episode-{number}"
        ep_dir.mkdir()
        closing = {draft["happenings"][0]["name"]: dice.LINGER_TURN} if number == 1 else {}
        (ep_dir / "episode.json").write_text(json.dumps({
            "episode": number, "perspective_mode": "multinatural", "dice_seed": number,
            "rounds": [], "residents": {}, "active_residents": [], "unengaged_closing_turns": closing,
            "happenings": carry.play_happenings(
                {**draft, "returning_thread": night.returning_thread}, night.carried, number),
        }), encoding="utf-8")
        setup_file = ep_dir / "diviner-run.json"
        setup_file.write_text(json.dumps(night.audit()), encoding="utf-8")
        record = empty_record()
        if number == 1:
            record["world_entries"]["append"] = [
                {"gone_in": "until_changed", "text": "A glazed pot rested on the porch.",
                 "where": [{"type": "place", "id": "The Porch"}], "experiences": source()}]
        result = vchron.run_chronicler(ep_dir=ep_dir, divination=draft, worldbuilding=wb, story_dir=story,
                                      apply=True, no_embed=True, caller=scripted(record), verbose=False,
                                      rerender_transcript=False, diviner_run=setup_file)
        assert result["mode"] == "applied"
        ledger = vchron.load_ledger(story)
        ledgers.append(ledger)
        audit = json.loads((ep_dir / "chronicler" / "run.json").read_text(encoding="utf-8"))
        rolls = json.loads((ep_dir / "chronicler" / "dice-rolls.json").read_text(encoding="utf-8"))
        assert audit["dice_rolls"] == rolls["rolls"]

    assert lingering_id not in [h["happening_id"] for h in ledgers[2]["live_happenings"]]
    assert ledgers[1]["last_returning_thread"]["entry_id"] == "we-001"
    assert ledgers[2]["last_returning_thread"] is None
    assert not any(h["from_episode"] == 2 and h["resumed"]["where"] == "The Porch"
                   for h in ledgers[1]["live_happenings"])
    vchron.restore_archive_before(story, wb, 3)
    assert vchron.load_ledger(story) == ledgers[1]


DOCK_ENTRY = {"gone_in": "until_changed", "text": "A swirl of silt still hangs under the dock post.", "where": [{"type": "place", "id": "The Dock"}],
              "experiences": source()}
MYSTERY = {"ordinarily": "A drip falls into the pool.", "instead": "It hung in the air.", "question": "Why does the lantern glass answer the mist?", "experiences": source()}


def test_two_pass_run_stages_previews_confirms_and_applies(sandbox):
    wb, story, ep_dir, _ = sandbox
    record = empty_record()
    record["world_entries"]["append"] = [DOCK_ENTRY]
    growth = empty_growth({"active_signal_for_diviner": "Three slow pulses rose toward the ceiling.",
                           "pending_reply_for_away_anglerfish": None})
    growth["open_mysteries"]["append"] = [MYSTERY]
    seen, calls = {}, []
    summary = run(sandbox, scripted(record, growth, seen, calls))
    assert summary["mode"] == "applied" and summary["validation"]["passed"]

    world_calls = [c for c in calls if ".world" in c]
    assert world_calls == ["chronicler.record.world", "chronicler.record.world.verify",
                           "chronicler.growth.world", "chronicler.growth.world.verify"]
    # The preview check shows staged change IDs and the resulting list, then the verbatim plan text.
    hint = vctx.load_block_text()["world_passes"]["verify_set_aside_hint"]
    record_verify = seen["chronicler.record.world.verify"]
    assert "## Staged changes and resulting preview" in record_verify[0]["content"]
    assert '"change-001"' in record_verify[0]["content"]
    assert DOCK_ENTRY["text"] in record_verify[0]["content"]
    assert record_verify[-1] == {"role": "user", "content": vworld.RECORD_VERIFY + f" ({hint})"}
    assert "with the complete signal values" not in vworld.RECORD_VERIFY
    growth_verify = seen["chronicler.growth.world.verify"]
    assert growth_verify[-1] == {"role": "user", "content": vworld.GROWTH_VERIFY + f" ({hint})"}
    assert vworld.GROWTH_VERIFY.endswith("withdrawals with the complete signal values shown in the preview to confirm.")
    assert "Three slow pulses rose toward the ceiling." in growth_verify[0]["content"]
    preview = json.loads(growth_verify[0]["content"].split("## Staged changes and resulting preview\n", 1)[1])
    assert preview["staged_changes"][0]["value"] == MYSTERY
    mystery_text = {"text": MYSTERY["question"], "experiences": MYSTERY["experiences"]}
    assert preview["preview"]["open_mysteries_after_this_episode"] == [mystery_text]

    # Pass 2 reads Pass 1's staged entries as read-only context.
    growth_input = seen["chronicler.growth.world"][0]["content"]
    assert "## World Record pass: staged `world_entries` (read-only)" in growth_input
    assert DOCK_ENTRY["text"] in growth_input

    ledger = json.loads((story / "state" / "ledger.json").read_text(encoding="utf-8"))
    ws = ledger["world_state"]
    assert [(e["id"], e["text"], e["active"]) for e in ws["world_entries"]] == [("we-001", DOCK_ENTRY["text"], True)]
    assert ws["open_mysteries"] == [{**mystery_text, "history": [], "ordinarily": MYSTERY["ordinarily"], "instead": MYSTERY["instead"]}]
    assert ws["emerging_themes"] == []
    assert ledger["active_deep_signal"] == "Three slow pulses rose toward the ceiling."
    record_ = ledger["continuity"]["world"]["episodes"][-1]
    assert record_["id"] == "episode-001" and record_["perspective_mode"] == "multinatural"
    assert "The Lantern Hum" in record_["text"] and record_["details"]["episode"] == 1
    assert "arc" not in ledger["continuity"]["world"]
    world_md = (story / "state" / "world.md").read_text(encoding="utf-8")
    assert DOCK_ENTRY["text"] in world_md and MYSTERY["question"] in world_md
    archive = json.loads((story / "archive" / "episode-001" / "chronicler-summary.json").read_text(encoding="utf-8"))
    assert archive["world_reply"]["open_mysteries"]["append"] == [{**mystery_text, "ordinarily": MYSTERY["ordinarily"], "instead": MYSTERY["instead"]}]

    chron = ep_dir / "chronicler"
    for stem in ("chronicler-record-world", "chronicler-growth-world"):
        for suffix in ("prompt.txt", "schema.json", "reply.json", "calls.json",
                       "call-01-input.txt", "call-01-reply.json", "call-02-input.txt", "call-02-reply.json"):
            assert (chron / f"{stem}-{suffix}").exists(), f"{stem}-{suffix}"
        assert not (chron / f"{stem}-call-03-input.txt").exists()
    assert (chron / "chronicler-record-world-prompt.txt").read_text(encoding="utf-8") == \
        (chron / "chronicler-record-world-call-01-input.txt").read_text(encoding="utf-8")
    assert "===== system =====" in (chron / "chronicler-record-world-call-02-input.txt").read_text(encoding="utf-8")
    assert json.loads((chron / "chronicler-record-world-call-01-reply.json").read_text(encoding="utf-8")) == fill_links(
        copy.deepcopy(record), json.loads((chron / "chronicler-record-world-schema.json").read_text(encoding="utf-8")))
    assert json.loads((chron / "chronicler-growth-world-call-01-reply.json").read_text(encoding="utf-8")) == growth
    assert json.loads((chron / "chronicler-growth-world-reply.json").read_text(encoding="utf-8"))["open_mysteries"]["append"] == archive["world_reply"]["open_mysteries"]["append"]
    calls_index = json.loads((chron / "chronicler-growth-world-calls.json").read_text(encoding="utf-8"))
    assert [c["label"] for c in calls_index] == ["chronicler.growth.world", "chronicler.growth.world.verify"]
    assert not (chron / "chronicler-world-prompt-verbatim.txt").exists()


def test_pass_temperatures_follow_labels():
    assert vworld.temperature_for("chronicler.record.world", 0.5) == 0.4
    assert vworld.temperature_for("chronicler.record.world.verify", 0.5) == 0.4
    assert vworld.temperature_for("chronicler.growth.world.retry", 0.5) == 0.55
    assert vworld.temperature_for("chronicler.resident.cat", 0.5) == 0.5
    assert vworld.temperature_for("chronicler.record.resident.cat", 0.5) == 0.5


def test_hold_when_pass1_never_confirms(sandbox):
    wb, story, ep_dir, _ = sandbox
    cat_before = (wb / "characters" / "cat.toml").read_text(encoding="utf-8")
    counter = [0]
    calls = []

    def restless(label):
        if label.startswith(vworld.RECORD_LABEL):
            counter[0] += 1
            reply = empty_record()
            reply["world_entries"]["append"] = [{**DOCK_ENTRY, "text": f"A new mark number {counter[0]} on the planks."}]
            return reply
        return None

    with pytest.raises(RuntimeError, match="verification limit reached.*held"):
        run(sandbox, scripted(calls=calls, override=restless))
    assert calls.count("chronicler.record.world.verify") == 3
    assert not any(c.startswith(vworld.GROWTH_LABEL) for c in calls)
    assert not (story / "state" / "ledger.json").exists()
    assert not (story / "state" / "world.md").exists()
    assert not (story / "memories" / "episode-001.jsonl").exists()
    assert (wb / "characters" / "cat.toml").read_text(encoding="utf-8") == cat_before
    held = json.loads((ep_dir / "chronicler" / "chronicler-record-world-held.json").read_text(encoding="utf-8"))
    assert held["errors"] and held["messages"]
    assert (ep_dir / "chronicler" / "chronicler-record-world-call-04-reply.json").exists()


def test_invalid_reply_is_retried_once_then_held(sandbox):
    _, story, ep_dir, _ = sandbox
    calls = []
    bad = empty_record()
    bad["world_entries"]["append"] = [{**DOCK_ENTRY, "where": [{"type": "place", "id": "The Moon"}]}]
    with pytest.raises(RuntimeError, match="draft failed validation"):
        run(sandbox, scripted(record=bad, calls=calls))
    assert [c for c in calls if ".world" in c] == ["chronicler.record.world", "chronicler.record.world.retry"]
    assert not (story / "state" / "ledger.json").exists()
    assert (ep_dir / "chronicler" / "chronicler-record-world-held.json").exists()
    # Pass 1 still holds the episode, and its failure dossier says so.
    dossier = (ep_dir / "chronicler" / "chronicler-record-world-failure.md").read_text(encoding="utf-8")
    assert dossier.startswith("# Failure dossier: `chronicler.record.world`") and "Held. The world record pass" in dossier
    assert "## Attempt 1 (`chronicler.record.world`)" in dossier and "## Attempt 2 (`chronicler.record.world.retry`)" in dossier
    assert (ep_dir / "chronicler" / "chronicler-record-world-failure-attempt-02-input.txt").exists()


def test_pass2_failure_is_contained_pass1_applies_and_signal_stays(sandbox):
    wb, story, ep_dir, div = sandbox
    record = empty_record()
    record["world_entries"]["append"] = [DOCK_ENTRY]
    flips = iter(range(100))

    def flipping(label):
        if label.startswith(vworld.GROWTH_LABEL):
            # Each preview check changes the signal, so Pass 2 never confirms.
            return empty_growth({"active_signal_for_diviner": f"Signal {next(flips)}", "pending_reply_for_away_anglerfish": None})
        return None

    calls = []
    summary = run(sandbox, scripted(record=record, calls=calls, override=flipping))
    assert calls.count("chronicler.growth.world.verify") == 3
    # Pass 2's changes are dropped; Pass 1 and the residents apply, and the drop is logged.
    assert summary["mode"] == "applied" and summary["validation"]["passed"]
    [failure] = summary["contained_failures"]
    assert failure["label"] == "chronicler.growth.world" and failure["kind"] == "verification_limit"
    assert failure["dossier"] == "chronicler-growth-world-failure.md"
    assert json.loads((ep_dir / "chronicler-summary.json").read_text(encoding="utf-8"))["contained_failures"] == summary["contained_failures"]
    ledger = json.loads((story / "state" / "ledger.json").read_text(encoding="utf-8"))
    assert [e["text"] for e in ledger["world_state"]["world_entries"]] == [DOCK_ENTRY["text"]]
    assert not (ledger.get("active_deep_signal") or "").startswith("Signal ")
    assert (ep_dir / "chronicler" / "chronicler-record-world-reply.json").exists()
    assert (ep_dir / "chronicler" / "chronicler-growth-world-held.json").exists()
    dossier = (ep_dir / "chronicler" / "chronicler-growth-world-failure.md").read_text(encoding="utf-8")
    assert "verification limit reached" in dossier and "Contained." in dossier
    assert "Contained Chronicler failures: 1 call(s)" in (ep_dir / "EPISODE-TRANSCRIPT.md").read_text(encoding="utf-8")


def test_pass2_confirmed_signal_applies(sandbox):
    wb, story, ep_dir, div = sandbox
    record = empty_record()
    record["world_entries"]["append"] = [DOCK_ENTRY]
    confirmed = empty_growth({"active_signal_for_diviner": "Signal kept.", "pending_reply_for_away_anglerfish": None})
    summary = run(sandbox, scripted(record=record, growth=confirmed))
    assert summary["mode"] == "applied"
    ledger = json.loads((story / "state" / "ledger.json").read_text(encoding="utf-8"))
    assert ledger["active_deep_signal"] == "Signal kept."
    assert [e["text"] for e in ledger["world_state"]["world_entries"]] == [DOCK_ENTRY["text"]]


def three_sources(*numbers: int) -> list[dict]:
    return [e for n in numbers for e in source(f"episode-{n:03d}", f"Glass fogged over the water in episode {n}.")]


def test_emerging_themes_need_three_distinct_episodes_in_any_episode(sandbox):
    check = vchron._check_story_dates
    visible = {"episode-001", "episode-002", "episode-003"}
    two = empty_growth()
    two["emerging_themes"]["append"] = [{"text": "Glass answering water.", "experiences": three_sources(1, 2, 2)}]
    errors = vworld.validate_growth_reply(two, [], [], visible, check)
    assert errors == ['emerging_themes.append, the 1st item you sent (text "Glass answering water."): a theme must cite 3 or more distinct episode IDs in experiences (found 2); '
                      "request a scrolled-out episode in lookup_episodes before citing it, or keep the thread in world_developing_notes"]
    three = empty_growth()
    three["emerging_themes"]["append"] = [{"text": "Glass answering water.", "experiences": three_sources(1, 2, 3)}]
    assert vworld.validate_growth_reply(three, [], [], visible, check) == []
    # A revise needs three as well.
    themes = [{"text": "Old motif.", "experiences": three_sources(1, 2, 3), "history": []}]
    revise = empty_growth()
    revise["emerging_themes"]["revise"] = [{"replace": [1], "text": "Deeper motif.", "experiences": three_sources(2, 3)}]
    assert any("found 2" in e for e in vworld.validate_growth_reply(revise, [], themes, visible, check))
    # Themes are open on every episode schema-wise: no Episode 1-2 ban.
    schema = vworld.growth_schema(has_mysteries=False, has_themes=False)
    assert "maxItems" not in schema["properties"]["emerging_themes"]["properties"]["append"]
    assert not hasattr(vworld, "FIRST_THEME_EPISODE")
    assert "themes_closed" not in vctx.load_block_text()["world_passes"]

    # Episode 1 in a full run: the rule is shown and a one-episode theme is held after one retry.
    _, story, ep_dir, _ = sandbox
    one = empty_growth()
    one["emerging_themes"]["append"] = [{"text": "Glass answering water.", "experiences": source()}]
    calls, seen = [], {}
    summary = run(sandbox, scripted(growth=one, calls=calls, seen=seen))
    assert "chronicler.growth.world.retry" in calls
    rule = vctx.load_block_text()["world_passes"]["themes_rule"]
    growth_input = seen["chronicler.growth.world"][0]["content"]
    assert "## Current numbered `emerging_themes`\n\nNone yet.\n\n" + rule in growth_input
    # Contained: Pass 2's changes are dropped, so no one-episode theme reaches the ledger.
    assert [f["label"] for f in summary["contained_failures"]] == ["chronicler.growth.world"]
    assert "a theme must cite 3 or more distinct episode IDs" in summary["contained_failures"][0]["errors"][0]
    ledger = json.loads((story / "state" / "ledger.json").read_text(encoding="utf-8"))
    assert ledger["world_state"]["emerging_themes"] == []


def test_theme_may_cite_a_looked_up_scrolled_out_episode(tmp_path):
    passes = make_passes(episode=5)  # episode-001 has scrolled out of the window
    assert "episode-001" not in passes.authorized and "episode-001" in passes.lookup_ids
    lookup = empty_growth()
    lookup["lookup_episodes"] = ["episode-001"]
    theme = empty_growth()
    theme["emerging_themes"]["append"] = [{"text": "Glass and water keep answering.", "experiences": three_sources(1, 4, 5)}]
    replies = {"chronicler.growth.world": lookup, "chronicler.growth.world.with_history": theme}
    calls = []

    def caller(label, messages, schema):
        calls.append(label)
        parsed = replies.get(label) or world_pass_reply(label)
        return {"parsed": copy.deepcopy(parsed), "raw": {}, "seconds": 0.0}

    result = passes.run(caller=caller, chron_dir=tmp_path, call_with_retry=vchron._call_with_one_retry, max_verifications=3)
    assert "chronicler.growth.world.retry" not in calls
    assert result["growth_reply"]["emerging_themes"]["append"][0]["experiences"] == three_sources(1, 4, 5)
    # Without the lookup the same citation is unauthorized.
    errors = vworld.validate_growth_reply(theme, [], [], set(passes.authorized), vchron._check_story_dates)
    assert any(e.startswith('emerging_themes.append, the 1st item you sent (text "Glass and water keep answering."): '
                            "experiences cite episode 'episode-001', which is not an episode ID this call can cite") for e in errors)


NOTE = {"id": "wnote-001", "status": "active", "text": "Reeds bent shoreward on still evenings.",
        "experiences": source("episode-001", "Reeds bent shoreward while the air was flat.")}
QUIET_NOTE = {"id": "wnote-002", "status": "quiet", "text": "A tapping came from the boathouse.",
              "experiences": source("episode-001", "Something tapped inside the boathouse.")}


def notes_reply(**ops) -> dict:
    reply = empty_growth()
    reply["world_developing_notes"].update(ops)
    return reply


def test_world_developing_notes_start_append_and_set_status_apply():
    notes = [NOTE, QUIET_NOTE]
    ops = {"start": [{"text": "Mist pooled in the porch corners.", "experiences_append": source("episode-002", "Mist pooled by the rail.")}],
           "append_experience": [{"id": "wnote-001", "experiences_append": source("episode-002", "The reeds leaned again at dusk.")}],
           "set_status": [{"id": "wnote-001", "status": "quiet"}]}
    after = vworld.apply_notes_ops(notes, ops)
    assert notes[0]["experiences"] == NOTE["experiences"]  # inputs untouched
    first = after[0]
    assert first["text"] == NOTE["text"]  # appending never changes the note's text
    assert first["experiences"] == NOTE["experiences"] + source("episode-002", "The reeds leaned again at dusk.")
    assert first["status"] == "quiet"
    assert after[1] == QUIET_NOTE  # untouched notes are kept
    assert after[2] == {"id": "wnote-003", "status": "active", "text": "Mist pooled in the porch corners.",
                        "experiences": source("episode-002", "Mist pooled by the rail.")}
    assert vworld.apply_notes_ops([], {"start": ops["start"], "append_experience": [], "promote": [], "set_status": []})[0]["id"] == "wnote-001"
    assert vworld.apply_notes_ops(None, None) == []


def test_world_developing_notes_validation():
    check = vchron._check_story_dates
    notes = [NOTE, QUIET_NOTE]
    visible = {"episode-001", "episode-002"}
    def errors(**ops):
        return vworld.validate_growth_reply(notes_reply(**ops), [], [], visible, check, notes=notes)
    assert errors(start=[{"text": "A thread.", "experiences_append": source("episode-002")}]) == []
    assert errors(append_experience=[{"id": "wnote-009", "experiences_append": source()}]) == [
        "world_developing_notes.append_experience, the 1st item you sent (id 'wnote-009'): unknown note ID 'wnote-009'; "
        "use only the supplied active note IDs (['wnote-001'])"]
    # A quiet note was not supplied, so it cannot be touched.
    assert errors(set_status=[{"id": "wnote-002", "status": "active"}])[0].startswith(
        "world_developing_notes.set_status, the 1st item you sent (id 'wnote-002'): unknown note ID 'wnote-002'")
    assert errors(append_experience=[{"id": "wnote-001", "experiences_append": source("episode-007")}]) == [
        "world_developing_notes.append_experience, the 1st item you sent (id 'wnote-001'): experiences cite episode "
        "'episode-007', which is not an episode ID this call can cite; citable episode IDs: ['episode-001', 'episode-002']. "
        "An earlier episode becomes citable once it is requested in lookup_episodes and supplied."]
    assert errors(start=[{"text": "A thread.", "experiences_append": []}]) == [
        'world_developing_notes.start, the 1st item you sent (text "A thread."): experiences_append must be a nonempty list']
    assert errors(append_experience=[{"id": "wnote-001", "experiences_append": []}]) == [
        "world_developing_notes.append_experience, the 1st item you sent (id 'wnote-001'): experiences_append must be a nonempty list"]
    assert errors(start=[{"text": " ", "experiences_append": source()}]) == [
        "world_developing_notes.start, the 1st item you sent (experience \"Silt clouded the water under the dock post.\"): text must be nonempty"]
    twice = [{"id": "wnote-001", "experiences_append": source()}, {"id": "wnote-001", "experiences_append": source("episode-002")}]
    # Two append_experience items on one note merge (gemma did this in the B+C replay).
    assert errors(append_experience=twice) == []
    merged = vworld.apply_notes_ops(notes, {"start": [], "append_experience": twice, "set_status": []})
    assert [e["episode_id"] for e in merged[0]["experiences"]][-2:] == ["episode-001", "episode-002"]
    assert merged[0]["text"] == notes[0]["text"]
    assert errors(set_status=[{"id": "wnote-001", "status": "quiet"}, {"id": "wnote-001", "status": "active"}]) == [
        "world_developing_notes.set_status, the 2nd item you sent (id 'wnote-001'): note ID 'wnote-001' used more than once in set_status"]
    assert errors(set_status=[{"id": "wnote-001", "status": "gone"}]) == [
        "world_developing_notes.set_status, the 1st item you sent (id 'wnote-001'): status must be one of ['active', 'quiet']"]
    # One append and one status change on the same note in one reply is fine.
    assert errors(append_experience=[{"id": "wnote-001", "experiences_append": source("episode-002")}],
                  set_status=[{"id": "wnote-001", "status": "quiet"}]) == []
    assert any("contains date or clock time" in e for e in errors(start=[{"text": "On 2026-12-01 mist came.", "experiences_append": source()}]))
    # The schema offers only supplied IDs, and closes append/status when there are no active notes.
    schema = vworld.growth_schema(has_mysteries=False, has_themes=False, note_ids=["wnote-001"])["properties"]["world_developing_notes"]
    assert schema["properties"]["append_experience"]["items"]["properties"]["id"]["enum"] == ["wnote-001"]
    assert schema["properties"]["start"]["items"]["required"] == ["text", "experiences_append"]
    closed = vworld.growth_schema(has_mysteries=False, has_themes=False)["properties"]["world_developing_notes"]
    assert closed["properties"]["append_experience"] == {"type": "array", "maxItems": 0}
    assert closed["properties"]["set_status"] == {"type": "array", "maxItems": 0}


def test_growth_input_shows_active_notes_rule_turns_and_new_labels():
    labels = vctx.load_block_text()["world_passes"]
    passes = make_passes(episode=2, world_state={"world_developing_notes": [NOTE, QUIET_NOTE]})
    system = passes.growth_messages(passes.record_preview(passes.empty_record()))[0]["content"]
    user = passes.growth_messages(passes.record_preview(passes.empty_record()))[1]["content"]
    assert user == labels["growth_request"].replace("{episode}", "2")
    assert labels["world_developing_notes_heading"] in system
    assert "- wnote-001: Reeds bent shoreward on still evenings.\n   Episodes: episode-001: Reeds bent shoreward while the air was flat." in system
    assert "wnote-002" not in system and QUIET_NOTE["text"] not in system
    assert labels["themes_rule"] in system
    turns = list(vchron.vworld.current_happening_turns())
    assert turns and "lingers into the next night" in turns and "lingers past dawn" not in turns
    assert labels["turns_heading"] + "\n\n" + labels["turns_intro"] + "\n\n" + "\n".join(f"- {turn}" for turn in turns) in system
    order = [system.index(labels[k]) for k in ("mysteries_heading", "world_developing_notes_heading", "themes_heading",
                                                 "signal_heading", "turns_heading", "episodes_heading")]
    assert order == sorted(order)
    # Pass 1 never sees the notes or the turns.
    record = passes.record_messages()[0]["content"]
    assert NOTE["text"] not in record and labels["turns_heading"] not in record
    # An older ledger without the key shows none yet.
    old = make_passes(episode=2, world_state={"world_entries": [], "open_mysteries": [], "emerging_themes": []})
    assert old.dev_notes == []
    old_system = old.growth_messages(old.record_preview(old.empty_record()))[0]["content"]
    assert labels["world_developing_notes_heading"] + "\n\n" + labels["none_yet"] in old_system


def test_mystery_fade_keeps_the_item_inactive():
    check = vchron._check_story_dates
    mysteries = [{"text": "Why the dock hums.", "experiences": source(), "history": []},
                 {"text": "What taps the boathouse.", "experiences": source(), "history": []}]
    fade = empty_growth()
    fade["open_mysteries"]["fade"] = [{"index": 1, "experiences": source("episode-002", "The hum was gone two nights running.")}]
    assert vworld.validate_growth_reply(fade, mysteries, [], {"episode-001", "episode-002"}, check) == []
    after = vworld.apply_growth_ops(mysteries, fade["open_mysteries"])
    assert after[0] == {"text": "Why the dock hums.", "experiences": source(), "active": False,
                        "history": [{"fade": source("episode-002", "The hum was gone two nights running.")}]}
    assert after[1] == mysteries[1]
    assert vworld.active_items(after) == [mysteries[1]]
    assert vworld.normalize_items(after)[0]["active"] is False
    # Numbers count active items only: the faded one is gone from the list and from the next numbering.
    bad = empty_growth()
    bad["open_mysteries"]["fade"] = [{"index": 2, "experiences": source()}]
    assert vworld.validate_growth_reply(bad, after, [], {"episode-001"}, check) == [
        'open_mysteries.fade, the 1st item you sent (experience "Silt clouded the water under the dock post."): index is 2, which is not a numbered item. The numbered `open_mysteries` list has 1 numbered item; the only valid number is 1. Appended items, including staged appends shown in a preview, have no number.']
    both = empty_growth()
    both["open_mysteries"]["fade"] = [{"index": 1, "experiences": source()}]
    both["open_mysteries"]["revise"] = [{"replace": [1], "question": "Why did it deepen?", "experiences": source()}]
    assert vworld.validate_growth_reply(both, mysteries, [], {"episode-001"}, check) == [
        'open_mysteries.fade, the 1st item you sent (experience "Silt clouded the water under the dock post."): index is 1, '
        'which is already targeted by open_mysteries.revise, the 1st item you sent (question "Why did it deepen?"). '
        "Each numbered item can be the target of one edit per draft."]
    revised = vworld.apply_growth_ops(after, {"append": [], "revise": [{"replace": [1], "text": "Deeper tapping.", "experiences": source()}], "fade": []})
    assert revised[0]["active"] is False and revised[1]["text"] == "Deeper tapping."
    passes = make_passes(world_state={"open_mysteries": after})
    system = passes.growth_messages(passes.record_preview(passes.empty_record()))[0]["content"]
    assert "1. What taps the boathouse." in system and "Why the dock hums." not in system
    schema = vworld.growth_schema(has_mysteries=True, has_themes=False)["properties"]["open_mysteries"]
    assert schema["required"] == ["append", "revise", "fade"]
    for operation, required in (("append", ["ordinarily", "instead", "question", "experiences"]),
                                ("revise", ["ordinarily", "instead", "replace", "question", "experiences"])):
        item = schema["properties"][operation]["items"]
        assert item["required"] == required
        assert set(item["properties"]) == set(required)
        assert list(item["properties"])[:3] == ["ordinarily", "instead", "question"]   # the gap is written before the wondering
        assert item["properties"]["question"] == {"type": "string"}
    assert schema["properties"]["fade"]["items"]["required"] == ["index", "experiences"]
    assert vworld.growth_schema(has_mysteries=False, has_themes=False)["properties"]["open_mysteries"]["properties"]["fade"]["maxItems"] == 0


@pytest.mark.parametrize(("phase", "replace"), [("", [1, 2]), (".verify", [1, 2]), (".verify", [])])
def test_mystery_revise_single_target_in_draft_and_verify(tmp_path, phase, replace):
    mysteries = [{"text": "Where does the dock's hum travel?"}, {"text": "What taps the boathouse?"}]
    passes = make_passes(world_state={"open_mysteries": mysteries, "emerging_themes": mysteries})
    schema = passes.growth_schema()["properties"]
    mystery, theme = (schema[field]["properties"]["revise"]["items"]["properties"]["replace"]
                      for field in ("open_mysteries", "emerging_themes"))
    assert mystery["minItems"] == mystery["maxItems"] == theme["minItems"] == 1
    assert "maxItems" not in theme

    question = "Where does the hum go when moonlight breaks into threads beneath the dock?"
    bad = empty_growth()
    bad["open_mysteries"]["revise"] = [{"ordinarily": "A drip falls into the pool.", "instead": "It hung in the air.", "replace": replace, "question": question, "experiences": source("episode-003")}]
    good = copy.deepcopy(bad)
    good["open_mysteries"]["revise"][0]["replace"] = [1]
    expected = passes.labels["mystery_revise_single_target"].format(text=question, replace=replace)
    assert passes.check_growth(bad, set(passes.authorized)) == [expected]

    label = vworld.GROWTH_LABEL + phase
    retry = label + ".retry"
    seen = {}
    replies = {label: bad, retry: good}
    result = passes.run(caller=scripted(seen=seen, override=lambda call: replies.pop(call, None)), chron_dir=tmp_path,
                        call_with_retry=vchron._call_with_one_retry, max_verifications=3)
    assert expected in seen[retry][-1]["content"]
    revised = vworld.apply_growth_ops(passes.mysteries, result["growth_reply"]["open_mysteries"])
    assert [item["text"] for item in revised] == [question, mysteries[1]["text"]]


@pytest.mark.parametrize("blank", ["ordinarily", "instead"])
def test_a_mystery_needs_what_would_follow_and_what_came_instead(blank):
    passes, reply = make_passes(episode=1), empty_growth()
    reply["open_mysteries"]["append"] = [MYSTERY]
    assert passes.check_growth(reply, set(passes.authorized)) == []
    reply["open_mysteries"]["append"] = [{**MYSTERY, blank: " "}]
    assert passes.check_growth(reply, set(passes.authorized)) == [passes.labels["mystery_needs_both"].replace("{text}", MYSTERY["question"])]


@pytest.mark.parametrize("operation", ["append", "revise"])
def test_mystery_retry_asks_what_remains_unknown(tmp_path, operation):
    old = {"text": "Why does the dock hum?", "experiences": source()}
    passes = make_passes(episode=2, world_state={"open_mysteries": [old]})
    bad = empty_growth()
    statement = "The dock hummed after dusk."
    item = {"ordinarily": "A drip falls into the pool.", "instead": "It hung in the air.", "question": statement, "experiences": source()}
    if operation == "revise":
        item["replace"] = [1]
    bad["open_mysteries"][operation] = [item]
    good = copy.deepcopy(bad)
    question = "Why does the dock hum only after dusk?"
    good["open_mysteries"][operation][0]["question"] = question
    retry, verify = vworld.GROWTH_LABEL + ".retry", vworld.GROWTH_LABEL + ".verify"
    seen = {}
    result = passes.run(caller=scripted(growth=bad, seen=seen, override={retry: good, verify: good}.get),
                        chron_dir=tmp_path, call_with_retry=vchron._call_with_one_retry, max_verifications=3)
    expected = passes.labels["mystery_needs_question"].replace("{text}", statement)
    assert expected in seen[retry][-1]["content"]
    confirmed = result["growth_reply"]["open_mysteries"]
    assert confirmed[operation] == [{"text": question, **{k: v for k, v in item.items() if k != "question"}}]
    if operation == "revise":
        assert vworld.apply_growth_ops([old], confirmed) == [
            {"text": question, "experiences": source(), "history": [old], "ordinarily": item["ordinarily"], "instead": item["instead"]}]


def test_notes_fade_and_theme_apply_through_a_full_run(sandbox):
    wb, story, ep_dir, _ = sandbox
    growth = empty_growth()
    growth["open_mysteries"]["append"] = [MYSTERY]
    growth["world_developing_notes"]["start"] = [{"text": "WORLD_NOTE_MARKER reeds leaned shoreward.",
                                                  "experiences_append": source()}]
    seen = {}
    summary = run(sandbox, scripted(growth=growth, seen=seen))
    assert summary["mode"] == "applied"
    verify = seen["chronicler.growth.world.verify"][0]["content"]
    assert '"world_developing_notes_after_this_episode"' in verify and '"wnote-001"' in verify
    ledger = json.loads((story / "state" / "ledger.json").read_text(encoding="utf-8"))
    assert ledger["world_state"]["world_developing_notes"] == [
        {"id": "wnote-001", "status": "active", "text": "WORLD_NOTE_MARKER reeds leaned shoreward.", "experiences": source()}]
    assert "WORLD_NOTE_MARKER" not in (story / "state" / "world.md").read_text(encoding="utf-8")


def test_world_notes_and_faded_mysteries_stay_out_of_other_contexts(monkeypatch):
    import venus_night as vn
    ledger = vchron.default_ledger()
    ledger["continuity"] = {"world": {"episodes": [{"id": "episode-001", "episode": 1, "text": "DIGEST_ONE", "perspective_mode": "multinatural"}]},
                            "residents": {}}
    ledger["world_state"] = {"world_entries": [], "emerging_themes": [],
                             "open_mysteries": [{"text": "OPEN_MYSTERY_MARK", "experiences": source(), "history": []},
                                                {"text": "FADED_MYSTERY_MARK", "experiences": source(), "history": [], "active": False}],
                             "world_developing_notes": [{**NOTE, "text": "WORLD_NOTE_MARK"},
                                                        {**QUIET_NOTE, "text": "QUIET_WORLD_NOTE_MARK"}]}
    monkeypatch.setattr(vchron, "load_ledger", lambda story: copy.deepcopy(ledger))
    diviner = vctx.assemble_context("diviner.system").verbatim
    full = vctx.assemble_context("diviner.continuity_record").verbatim
    assert "OPEN_MYSTERY_MARK" not in diviner and "DIGEST_ONE" not in diviner
    assert "OPEN_MYSTERY_MARK" in full and "DIGEST_ONE" in full
    narrator = vctx.assemble_context("narrator.system", active_residents=["cat"], divination=vn.sample_divination()).verbatim
    assert "OPEN_MYSTERY_MARK" in narrator
    residents = [vctx.assemble_context(name, resident_id="cat").verbatim
                 for name in ("resident.system", "resident.opening", "resident.journal")]
    story = vctx.assemble_context("chronicler.story").verbatim
    for text in (diviner, full, narrator, story, *residents):
        for mark in ("WORLD_NOTE_MARK", "FADED_MYSTERY_MARK"):
            assert mark not in text
    world_md = vchron.render_world_state_md(vctx.load_block_text(), episode_num=1, world_entries=[],
                                            mysteries=ledger["world_state"]["open_mysteries"], active_deep_signal=None, emerging_themes=[])
    assert "OPEN_MYSTERY_MARK" in world_md and "FADED_MYSTERY_MARK" not in world_md and "WORLD_NOTE_MARK" not in world_md
    # Only the world passes, the chronicler that stores them, and the code-only measures read the notes.
    readers = sorted(path.name for path in (vchron.REPO / "tools").glob("*.py")
                     if "world_developing_notes" in path.read_text(encoding="utf-8"))
    # The failure dossier quotes the input sections a failed field depends on, for the Human's prompt fixes.
    # The reply-parts table names the field so a failed notes operation can be dropped on its own.
    assert readers == ["venus_chronicler.py", "venus_failure_dossier.py", "venus_measures.py",
                       "venus_reply_parts.py", "venus_world_passes.py"]


def test_proposals_appear_only_in_the_report(sandbox):
    wb, story, ep_dir, _ = sandbox
    places_before = (wb / "places.toml").read_text(encoding="utf-8")
    growth = empty_growth()
    growth["world_proposals"] = [{"kind": "new_place", "name": "The Creek Mouth", "proposal": "A shallow creek beside the dock.",
                                  "why": "Spores drifted toward the shore.", "experiences": source()}]
    summary = run(sandbox, scripted(growth=growth))
    assert summary["proposals"] == [{"scope": "world", "kind": "new_place", "name": "The Creek Mouth",
                                     "proposal": "A shallow creek beside the dock.", "why": "Spores drifted toward the shore.",
                                     "experiences": source()}]
    assert "The Creek Mouth" in (ep_dir / "EPISODE-TRANSCRIPT.md").read_text(encoding="utf-8")
    log = (story / "archive" / "evolution-log.jsonl").read_text(encoding="utf-8")
    assert '"proposal_flagged"' in log and "The Creek Mouth" in log
    assert "The Creek Mouth" not in (story / "state" / "ledger.json").read_text(encoding="utf-8")
    assert "The Creek Mouth" not in (story / "state" / "world.md").read_text(encoding="utf-8")
    assert (wb / "places.toml").read_text(encoding="utf-8") == places_before


def test_happening_turn_proposal_is_accepted_and_reported(sandbox):
    wb, story, ep_dir, _ = sandbox
    dice_before = (vchron.REPO / "rules" / "dice.toml").read_text(encoding="utf-8")
    proposal = {"kind": "happening_turn", "name": "settles into an object",
                "proposal": "Clings to one nearby object, sensed only at close range.",
                "why": "The static pooled around the telescope tube.", "experiences": source()}
    assert "happening_turn" in vworld.PROPOSAL_KINDS
    growth = empty_growth()
    growth["world_proposals"] = [proposal]
    assert vworld.validate_growth_reply(growth, [], [], {"episode-001"}, vchron._check_story_dates) == []
    assert "happening_turn" in vworld.growth_schema(has_mysteries=False, has_themes=False)["properties"]["world_proposals"]["items"]["properties"]["kind"]["enum"]
    summary = run(sandbox, scripted(growth=growth))
    assert summary["proposals"] == [{"scope": "world", **proposal}]
    transcript = (ep_dir / "EPISODE-TRANSCRIPT.md").read_text(encoding="utf-8")
    assert "`happening_turn`" in transcript and "settles into an object" in transcript
    assert "settles into an object" in (story / "archive" / "evolution-log.jsonl").read_text(encoding="utf-8")
    assert (vchron.REPO / "rules" / "dice.toml").read_text(encoding="utf-8") == dice_before


def test_experiences_are_required_and_must_be_authorized():
    check = vchron._check_story_dates
    mysteries = [{"text": "An old question.", "experiences": source(), "history": []}]
    def reply_with(**changes):
        reply = empty_growth()
        for field, value in changes.items():
            reply[field] = value
        return reply
    assert vworld.validate_growth_reply(reply_with(open_mysteries={"append": [{"question": "What stirred?", "experiences": []}], "revise": [], "fade": []}),
                                        [], [], {"episode-001"}, check) == ['open_mysteries.append, the 1st item you sent (question "What stirred?"): experiences must be a nonempty list']
    assert vworld.validate_growth_reply(reply_with(open_mysteries={"append": [{"question": "What stirred?", "experiences": source("episode-009")}], "revise": [], "fade": []}),
                                        [], [], {"episode-001"}, check) == [
        'open_mysteries.append, the 1st item you sent (question "What stirred?"): experiences cite episode \'episode-009\', '
        "which is not an episode ID this call can cite; citable episode IDs: ['episode-001']. "
        "An earlier episode becomes citable once it is requested in lookup_episodes and supplied."]
    assert vworld.validate_growth_reply(reply_with(open_mysteries={"append": [], "revise": [{"replace": [2], "question": "Why did it deepen?", "experiences": source()}], "fade": []}),
                                        mysteries, [], {"episode-001"}, check) == ['open_mysteries.revise, the 1st item you sent (question "Why did it deepen?"): replace contains 2, which is not a numbered item. The numbered `open_mysteries` list has 1 numbered item; the only valid number is 1. Appended items, including staged appends shown in a preview, have no number.']
    assert vworld.validate_growth_reply(reply_with(world_proposals=[{"kind": "new_place", "name": "A", "proposal": "B", "why": "C", "experiences": []}]),
                                        [], [], {"episode-001"}, check) == ["world_proposals, the 1st item you sent (name \"A\"): experiences must be a nonempty list"]
    assert vworld.validate_growth_reply(reply_with(deep_signal_update={"active_signal_for_diviner": None}),
                                        [], [], {"episode-001"}, check)
    # Revise keeps earlier text and sources in the item's history.
    revised = vworld.apply_growth_ops(mysteries, {"append": [], "revise": [{"replace": [1], "text": "Deeper.", "experiences": source("episode-002")}]})
    assert revised == [{"text": "Deeper.", "experiences": source("episode-002"),
                        "history": [{"text": "An old question.", "experiences": source()}]}]
    assert vworld.normalize_items(["A legacy string."]) == [{"text": "A legacy string.", "experiences": [], "history": []}]


PLACES = {"_reaches": {"sky": "the sky over the lake"}, "The Dock": {"reaches": [{"id": "sky", "quality": "direct"}]}}


def make_passes(episode=5, world_state=None, window=3, signal=None):
    episodes = [{"id": f"episode-{n:03d}", "episode": n, "text": f"DIGEST_{n}", "perspective_mode": "multinatural",
                 "details": {"private_detail": f"DETAIL_{n}"}} for n in range(1, episode)]
    return vworld.WorldPasses(
        record_prompt="RECORD ROLE", growth_prompt="GROWTH ROLE", episode=episode, world_episodes=episodes,
        world_state=world_state or {}, signal=signal or {}, places=PLACES, residents={"cat": "The Cat"},
        recent_window=window, block_text=vctx.load_block_text(), check_story_dates=vchron._check_story_dates)


def test_record_input_window_leaving_digest_lookups_and_consolidation_cue(tmp_path):
    entries = [{"id": f"we-{n:03d}", "text": f"Entry {n}.", "where": [], "experiences": source(), "history": [], "active": True}
               for n in range(1, 17)]
    passes = make_passes(world_state={"world_entries": entries})
    system = passes.record_messages()[0]["content"]
    assert passes.authorized == ["episode-002", "episode-003", "episode-004", "episode-005"]
    assert passes.lookup_ids == ["episode-001"]
    recent = system.index("## Recent world episodes")
    leaving = system.index("## The episode about to leave the Diviner's recent view")
    assert recent < system.index("DIGEST_3") < system.index("DIGEST_4") < leaving < system.index("DIGEST_2")
    assert "DIGEST_1" not in system and "DETAIL_" not in system
    assert "16. Entry 16." in system and "Consolidation cue: this list now holds 16 items, above its soft threshold of 15." in system
    assert "- The Dock" in system and "- sky: the sky over the lake" in system and "- cat: The Cat" in system
    # No episode leaves before the window is full.
    early = make_passes(episode=3)
    assert early.leaving is None and early.lookup_ids == [] and early.authorized == ["episode-001", "episode-002", "episode-003"]
    assert "## The episode about to leave" not in early.record_messages()[0]["content"]


def test_lookups_are_served_from_world_history_and_authorize_after_supply(tmp_path):
    passes = make_passes()
    early_cite = empty_record()
    early_cite["world_entries"]["append"] = [{**DOCK_ENTRY, "experiences": source("episode-001")}]
    first = empty_record()
    first["lookup_episodes"] = ["episode-001"]
    first["world_entries"]["append"] = [{**DOCK_ENTRY, "experiences": source("episode-005")}]
    later = empty_record()
    later["world_entries"]["append"] = [{**DOCK_ENTRY, "text": "An older mark remains.", "experiences": source("episode-001")}]
    replies = {"chronicler.record.world": early_cite, "chronicler.record.world.retry": first,
               "chronicler.record.world.with_history": later}
    seen, calls = {}, []

    def caller(label, messages, schema):
        calls.append(label)
        seen[label] = copy.deepcopy(messages)
        parsed = replies.get(label) or world_pass_reply(label)
        return {"parsed": copy.deepcopy(parsed), "raw": {}, "seconds": 0.0}

    result = passes.run(caller=caller, chron_dir=tmp_path, call_with_retry=vchron._call_with_one_retry, max_verifications=3)
    assert calls[:4] == ["chronicler.record.world", "chronicler.record.world.retry",
                         "chronicler.record.world.with_history", "chronicler.record.world.verify"]
    assert "experiences cite episode 'episode-001', which is not an episode ID this call can cite" in seen["chronicler.record.world.retry"][-1]["content"]
    material = seen["chronicler.record.world.with_history"][0]["content"]
    assert "## Requested world episode records" in material and "DIGEST_1" in material and "DETAIL_1" not in material
    assert [e["text"] for e in result["record_reply"]["world_entries"]["append"]] == [DOCK_ENTRY["text"], "An older mark remains."]
    # Pass 2 starts afresh: Pass 1's lookup does not authorize episode-001 there.
    assert "DIGEST_1" not in seen["chronicler.growth.world"][0]["content"]


def test_signal_values_are_shown_and_a_changed_signal_needs_another_check(tmp_path):
    passes = make_passes(episode=2, signal={"active_signal_for_diviner": "OLD", "pending_reply_for_away_anglerfish": "WAITING"})
    replies = iter([empty_growth({"active_signal_for_diviner": "NEW", "pending_reply_for_away_anglerfish": "WAITING"}),
                    empty_growth({"active_signal_for_diviner": "NEWER", "pending_reply_for_away_anglerfish": "WAITING"}),
                    empty_growth({"active_signal_for_diviner": "NEWER", "pending_reply_for_away_anglerfish": "WAITING"})])
    seen = {}

    def caller(label, messages, schema):
        seen.setdefault(label, []).append(copy.deepcopy(messages))
        parsed = next(replies) if label.startswith(vworld.GROWTH_LABEL) else world_pass_reply(label)
        return {"parsed": parsed, "raw": {}, "seconds": 0.0}

    result = passes.run(caller=caller, chron_dir=tmp_path, call_with_retry=vchron._call_with_one_retry, max_verifications=3)
    assert '"active_signal_for_diviner": "OLD"' in seen["chronicler.growth.world"][0][0]["content"]
    assert len(seen["chronicler.growth.world.verify"]) == 2
    assert '"active_signal_for_diviner": "NEW"' in seen["chronicler.growth.world.verify"][0][0]["content"]
    assert result["growth_reply"]["deep_signal_update"] == {"active_signal_for_diviner": "NEWER", "pending_reply_for_away_anglerfish": "WAITING"}


def test_world_passes_read_the_outward_world_only(sandbox):
    wb, story, ep_dir, div = sandbox
    marker = "INWARD_ONLY_MARKER"
    path = ep_dir / "episode.json"
    ep = json.loads(path.read_text(encoding="utf-8"))
    for info in ep["residents"].values():
        info["journal"]["entry"] += f" {marker}"
        info["journal"]["what_lingers"] += f" {marker}"
        info["journal"]["thoughts_on_others"] = [{"who": "The Cat", "impression": marker}]
    for rnd in ep["rounds"]:
        for notices in rnd["notices"].values():
            for notice in notices:
                notice["text"] = f"{marker} translated"
                notice["source_text"] = notice["text"]
        for reply in rnd["resident_replies"].values():
            reply["meanwhile"] = marker
            for notice in reply["notices"]:
                notice["how_i_read_it"] = marker
                notice["why"] = marker
        for exchange in rnd["exchanges"]:
            for beat in exchange["beats"]:
                beat["listener_reply"]["how_i_read_it"] = marker
                beat["how_it_landed"] = marker
        rnd["resident_happening_views"] = {"cat": [{"happening_id": "episode-001/happening-1", "experience": marker}]}
    path.write_text(json.dumps(ep), encoding="utf-8")

    vchron.run_chronicler(ep_dir=ep_dir, divination=div, worldbuilding=wb, story_dir=story, dry_run=True, verbose=False)
    chron = ep_dir / "chronicler"
    for stem in ("chronicler-record-world", "chronicler-growth-world"):
        text = (chron / f"{stem}-prompt.txt").read_text(encoding="utf-8")
        assert "UNCAUGHT_FOREST_HAPPENING" in text and marker not in text

    seen = {}
    record = empty_record()
    record["world_entries"]["append"] = [DOCK_ENTRY]
    run(sandbox, scripted(record=record, seen=seen))
    world_inputs = {label: msgs for label, msgs in seen.items() if ".world" in label}
    assert len(world_inputs) == 4
    for label, messages in world_inputs.items():
        assert marker not in json.dumps(messages), label
    assert marker in json.dumps(seen["chronicler.resident.cat"])  # the resident's own chronicler still sees it


def test_world_proposals_experience_rejects_story_dates():
    reply = empty_growth()
    reply["world_proposals"] = [{
        "kind": "new_place",
        "name": "The Creek Mouth",
        "proposal": "A shallow creek beside the dock.",
        "why": "Spores drifted toward the shore.",
        "experiences": [{"episode_id": "episode-001", "experience": "On 2026-12-01 spores reached the reeds."}],
    }]
    errors = vworld.validate_growth_reply(reply, [], [], {"episode-001"}, vchron._check_story_dates)
    assert any(e.startswith('world_proposals, the 1st item you sent (name "The Creek Mouth"): contains date') for e in errors)


# ---------------------------------------------------------------------------
# promote and ready marks for world notes (plan §4.7, drafts §10.2-10.3)
# ---------------------------------------------------------------------------

READY_NOTE = {"id": "wnote-003", "status": "active", "text": "Glass fogged whenever mist lay on the water.",
              "experiences": three_sources(1, 2, 3)}
TWO_NOTE = {"id": "wnote-004", "status": "active", "text": "Reeds leaned toward the house.",
            "experiences": three_sources(2, 3)}


def test_world_promote_validation_readiness_and_conflicts():
    check = vchron._check_story_dates
    notes = [READY_NOTE, TWO_NOTE, QUIET_NOTE]
    visible = {"episode-002", "episode-003", "episode-004"}

    def errors(**ops):
        return vworld.validate_growth_reply(notes_reply(**ops), [], [], visible, check, notes=notes)
    assert errors(promote=[{"id": "wnote-003", "text": "Glass and water keep answering."}]) == []
    assert errors(promote=[{"id": "wnote-004", "text": "Reeds lean."}]) == [
        "world_developing_notes.promote, the 1st item you sent (id 'wnote-004'): note ID 'wnote-004' cites 2 distinct episode ID(s) ['episode-002', 'episode-003'], "
        "counting this reply's append_experience; promote needs 3 or more"]
    # Decision: promote + append_experience on one note in one reply is allowed, and the append counts.
    grown = [{"id": "wnote-004", "experiences_append": source("episode-004", "The reeds leaned again.")}]
    assert errors(append_experience=grown, promote=[{"id": "wnote-004", "text": "Reeds lean."}]) == []
    assert errors(promote=[{"id": "wnote-009", "text": "Unknown."}])[0].startswith(
        "world_developing_notes.promote, the 1st item you sent (id 'wnote-009'): unknown note ID 'wnote-009'")
    assert errors(promote=[{"id": "wnote-002", "text": "Quiet."}])[0].startswith(
        "world_developing_notes.promote, the 1st item you sent (id 'wnote-002'): unknown note ID 'wnote-002'")  # quiet notes are not supplied
    assert errors(promote=[{"id": "wnote-003", "text": " "}]) == [
        "world_developing_notes.promote, the 1st item you sent (id 'wnote-003'): text must be nonempty"]
    assert errors(promote=[{"id": "wnote-003", "text": "A."}, {"id": "wnote-003", "text": "B."}]) == [
        "world_developing_notes.promote, the 2nd item you sent (id 'wnote-003'): note ID 'wnote-003' used more than once in promote"]
    assert errors(promote=[{"id": "wnote-003", "text": "A."}], set_status=[{"id": "wnote-003", "status": "quiet"}]) == [
        "world_developing_notes.set_status, the 1st item you sent (id 'wnote-003'): note ID 'wnote-003' is promoted in this reply, and promote quiets it; "
        "one note takes promote or set_status, not both"]
    assert any("contains date or clock time" in e for e in errors(promote=[{"id": "wnote-003", "text": "On 2026-12-01 glass fogged."}]))
    # A reply saved before promote existed still validates and applies.
    legacy = empty_growth()
    legacy["world_developing_notes"] = {"start": [], "append_experience": [], "set_status": []}
    assert vworld.validate_growth_reply(legacy, [], [], visible, check, notes=notes) == []
    assert vworld.apply_notes_ops(notes, legacy["world_developing_notes"]) == vworld.normalize_notes(notes)
    # The schema offers promote for supplied IDs and closes it when there are no active notes.
    schema = vworld.growth_schema(has_mysteries=False, has_themes=False, note_ids=["wnote-003"])["properties"]["world_developing_notes"]
    order = ["promote", "append_experience", "start", "set_status"]
    assert schema["required"] == order
    assert list(schema["properties"]) == order
    assert schema["properties"]["promote"]["items"]["properties"]["id"]["enum"] == ["wnote-003"]
    assert schema["properties"]["promote"]["items"]["required"] == ["id", "text"]
    closed = vworld.growth_schema(has_mysteries=False, has_themes=False)["properties"]["world_developing_notes"]
    assert closed["properties"]["promote"] == {"type": "array", "maxItems": 0}


def test_world_promote_carries_experiences_and_quiets_the_note():
    ops = {"start": [], "append_experience": [{"id": "wnote-003", "experiences_append": source("episode-004", "Glass fogged again.")}],
           "promote": [{"id": "wnote-003", "text": " Glass and water keep answering. "}], "set_status": []}
    notes = [READY_NOTE, TWO_NOTE]
    themes = vworld.promoted_themes(notes, ops)
    assert themes == [{"text": "Glass and water keep answering.",
                       "experiences": three_sources(1, 2, 3) + source("episode-004", "Glass fogged again.")}]
    after = vworld.apply_notes_ops(notes, ops)
    assert after[0]["status"] == "quiet" and after[0]["text"] == READY_NOTE["text"]
    assert after[0]["experiences"] == themes[0]["experiences"]
    assert after[1] == TWO_NOTE
    assert notes[0] == READY_NOTE  # inputs untouched


def test_world_ready_mark_in_input_and_preview():
    label = vctx.load_block_text()["world_passes"]["note_ready_mark"]
    assert label == "[eligible to review for promotion — {count} episodes]"
    passes = make_passes(episode=5, world_state={"world_developing_notes": [READY_NOTE, TWO_NOTE, QUIET_NOTE]})
    system = passes.growth_messages(passes.record_preview(passes.empty_record()))[0]["content"]
    assert "- wnote-003 [eligible to review for promotion — 3 episodes]: Glass fogged whenever mist lay on the water." in system
    assert "- wnote-004: Reeds leaned toward the house." in system
    assert "wnote-002" not in system
    # Preview: a promoted note leaves the active list as quiet and its theme appears;
    # a note this draft made ready carries the mark.
    draft = notes_reply(append_experience=[{"id": "wnote-004", "experiences_append": source("episode-004", "The reeds leaned again.")}],
                        promote=[{"id": "wnote-003", "text": "Glass and water keep answering."}])
    preview = passes.growth_preview(draft)
    shown = {n["id"]: n for n in preview["world_developing_notes_after_this_episode"]}
    assert shown["wnote-003"]["status"] == "quiet" and "ready_mark" not in shown["wnote-003"]
    assert shown["wnote-004"]["ready_mark"] == "[eligible to review for promotion — 3 episodes]"
    assert preview["emerging_themes_after_this_episode"] == [
        {"text": "Glass and water keep answering.", "experiences": three_sources(1, 2, 3)}]


def test_world_append_still_applies_before_promote_in_the_new_reply_order():
    """Pass 2 now writes promote first; the append still lands first and counts toward readiness."""
    schema = vworld.growth_schema(has_mysteries=False, has_themes=False, note_ids=["wnote-004"])
    ops = {key: [] for key in schema["properties"]["world_developing_notes"]["properties"]}
    ops["promote"] = [{"id": "wnote-004", "text": "Reeds lean toward the house."}]
    ops["append_experience"] = [{"id": "wnote-004", "experiences_append": source("episode-004", "The reeds leaned again.")}]
    assert list(ops) == ["promote", "append_experience", "start", "set_status"]
    reply = empty_growth()
    reply["world_developing_notes"] = ops
    visible = {"episode-002", "episode-003", "episode-004"}
    assert vworld.validate_growth_reply(reply, [], [], visible, vchron._check_story_dates, notes=[TWO_NOTE]) == []
    themes = vworld.promoted_themes([TWO_NOTE], ops)
    assert themes == [{"text": "Reeds lean toward the house.",
                       "experiences": three_sources(2, 3) + source("episode-004", "The reeds leaned again.")}]
    after = vworld.apply_notes_ops([TWO_NOTE], ops)
    assert after[0]["status"] == "quiet" and after[0]["experiences"] == themes[0]["experiences"]


def test_world_promote_review_cue_only_when_a_note_is_ready():
    labels = vctx.load_block_text()["world_passes"]
    cue = labels["promote_review_cue"]
    assert cue.startswith("Any developing note carrying the mark below has gathered enough dusks to become one of the world's themes")

    def notes_section(notes):
        passes = make_passes(episode=5, world_state={"world_developing_notes": notes})
        system = passes.growth_messages(passes.record_preview(passes.empty_record()))[0]["content"]
        return system.split(labels["world_developing_notes_heading"] + "\n\n", 1)[1].split("\n\n" + labels["themes_heading"], 1)[0]

    ready = notes_section([TWO_NOTE, READY_NOTE, QUIET_NOTE])
    assert ready.startswith(cue + "\n\n- wnote-004: Reeds leaned toward the house.")
    assert ready.count(cue) == 1
    assert cue not in notes_section([TWO_NOTE, QUIET_NOTE])
    assert cue not in notes_section([{**READY_NOTE, "status": "quiet"}])  # a quiet note is not ready
    assert notes_section([]) == labels["none_yet"]


def test_world_promote_applies_through_a_full_run(sandbox):
    _, story, _, _ = sandbox
    ledger = vchron.default_ledger()
    ledger["world_state"]["world_developing_notes"] = [READY_NOTE, TWO_NOTE]
    (story / "state").mkdir(parents=True, exist_ok=True)
    (story / "state" / "ledger.json").write_text(json.dumps(ledger), encoding="utf-8")
    growth = empty_growth()
    growth["world_developing_notes"]["promote"] = [{"id": "wnote-003", "text": "PROMOTED_THEME glass and water keep answering."}]
    seen = {}
    summary = run(sandbox, scripted(growth=growth, seen=seen))
    assert summary["mode"] == "applied" and not summary["contained_failures"]
    assert "- wnote-003 [eligible to review for promotion — 3 episodes]:" in seen["chronicler.growth.world"][0]["content"]
    after = json.loads((story / "state" / "ledger.json").read_text(encoding="utf-8"))["world_state"]
    assert after["emerging_themes"] == [{"text": "PROMOTED_THEME glass and water keep answering.",
                                         "experiences": three_sources(1, 2, 3), "history": []}]
    notes = {n["id"]: n for n in after["world_developing_notes"]}
    assert notes["wnote-003"]["status"] == "quiet" and notes["wnote-003"]["experiences"] == READY_NOTE["experiences"]
    assert notes["wnote-004"]["status"] == "active"
    assert summary["world_reply"]["world_developing_notes"]["promote"] == growth["world_developing_notes"]["promote"]


def test_generated_world_schemas_and_fake_replies_follow_property_order(sandbox):
    record_order = ["set_aside", "world_entries", "lookup_episodes", "withdraw_staged_changes"]
    growth_order = ["set_aside", "open_mysteries", "world_developing_notes", "emerging_themes",
                    "deep_signal_update", "world_proposals", "lookup_episodes", "withdraw_staged_changes"]
    state = sandbox[1] / "state"
    state.mkdir(exist_ok=True)
    existing = {"id": "we-001", "text": "A gap ran under the plank.", "kind": "lasting_change",
                "where": [], "experiences": source("episode-000"), "active": True}
    (state / "ledger.json").write_text(json.dumps({"last_episode": 0, "continuity_format": "stage2-v1",
                                                  "world_state": {"world_entries": [existing]}}), encoding="utf-8")
    record = empty_record()
    record["world_entries"]["append"] = [DOCK_ENTRY]
    record["world_entries"]["revise"] = [{**DOCK_ENTRY, "text": "The gap ran up to the piling.", "replace": [1]}]
    orders = {vworld.RECORD_LABEL: record_order, vworld.GROWTH_LABEL: growth_order}
    seen = {}

    def caller(label, messages, schema):
        seen[label] = messages
        reply = world_pass_reply(label, record=record)
        if reply is None:
            return {"parsed": fill_links(resident_and_story_reply(label), schema), "seconds": 0}
        reply = fill_links(copy.deepcopy(reply), schema)
        order = orders[label.removesuffix(".verify")]
        assert list(schema["properties"]) == list(reply) == order
        if label == vworld.RECORD_LABEL:
            for operation in ("append", "revise"):
                assert next(iter(schema["properties"]["world_entries"]["properties"][operation]["items"]["properties"])) == "gone_in"
                assert next(iter(reply["world_entries"][operation][0])) == "gone_in"
        content = json.dumps(reply)
        return {"parsed": json.loads(content), "raw": {"message": {"content": content}}, "seconds": 0}

    assert run(sandbox, caller)["validation"]["passed"]
    highlight = "Earlier wording (revised in episode-001): A gap ran under the plank."
    for label in (vworld.RECORD_LABEL + ".verify", vworld.GROWTH_LABEL, vworld.GROWTH_LABEL + ".verify"):
        assert highlight in seen[label][0]["content"]
    ledger = json.loads((state / "ledger.json").read_text(encoding="utf-8"))
    assert ledger["world_state"]["world_entries"][0]["history"][-1]["episode_id"] == "episode-001"
    for label, order in orders.items():
        path = sandbox[2] / "chronicler" / f"{label.replace('.', '-')}-schema.json"
        schema = json.loads(path.read_text(encoding="utf-8"))
        assert list(schema["properties"]) == schema["required"] == order


def test_pass2_gets_only_tonights_fades_and_set_aside_and_ledger_stays_clean(sandbox, monkeypatch):
    wb, story, ep_dir, div = sandbox
    monkeypatch.setenv("VENUS_PHENOMENON_FADE", "1")
    state = story / "state"
    state.mkdir(exist_ok=True)
    path = state / "ledger.json"
    manual, code, older = "A rattle stopped at the rail.", "A mist went quiet.", "An old stain dried away."
    previous = [{"id": f"we-{index:03d}", "kind": kind, "text": text, "active": active,
                 "where": [], "experiences": source("episode-000"), "history": []}
                for index, (kind, text, active) in enumerate(
                    [("lasting_change", manual, True), ("phenomenon", code, True), ("phenomenon", older, False)], 1)]
    path.write_text(json.dumps({"last_episode": 0, "continuity_format": "stage2-v1",
                                "world_state": {"world_entries": previous}}), encoding="utf-8")
    explicit = {"bucket": "resident_body", "note": "A brief shoulder brush by a window."}
    fleeting = [("seconds_or_minutes", "Iridescence flickered on a leaf."),
                ("by_dawn", "Thin fog drained off the path.")]
    record = empty_record()
    record["set_aside"] = [explicit]
    record["world_entries"]["append"] = [DOCK_ENTRY, *({**DOCK_ENTRY, "gone_in": duration, "text": text}
                                                       for duration, text in fleeting)]
    record["world_entries"]["fade"] = [{"index": 1, "experiences": source()}]
    set_aside = [explicit, *({"bucket": "passing_moment", "note": text} for _, text in fleeting)]
    seen, calls = {}, []
    first = run(sandbox, scripted(record=record, seen=seen, calls=calls))
    assert first["set_aside"]["world_record"] == set_aside
    assert all(not call.endswith(".retry") for call in calls)
    assert [fade["id"] for fade in first["world_code_fades"]["fades"]] == ["we-002"]
    preview = json.loads(seen[vworld.RECORD_LABEL + ".verify"][0]["content"].split(
        "## Staged changes and resulting preview\n", 1)[1])
    assert preview["preview"]["set_aside"] == set_aside[1:]
    assert [change["operation"] for change in preview["staged_changes"]] == ["append", "fade"]
    assert [e["text"] for e in preview["preview"]["world_entries_after_this_episode"]] == [code, DOCK_ENTRY["text"]]

    prompt = seen[vworld.GROWTH_LABEL][0]["content"]
    labels = vctx.load_block_text()["world_passes"]
    headings = ["staged_entries_heading", "faded_entries_heading", "pass1_set_aside_heading", "mysteries_heading"]
    positions = [prompt.index(labels[key]) for key in headings]
    assert positions == sorted(positions)
    assert manual in prompt and code in prompt and older not in prompt
    assert json.loads(prompt[positions[2]:positions[3]].split(labels["pass1_set_aside_intro"])[1]) == set_aside

    for file in (path, state / "world.md"):
        text = file.read_text(encoding="utf-8")
        assert "set_aside" not in text and all(item["note"] not in text for item in set_aside)
    assert [entry["text"] for entry in json.loads(path.read_text(encoding="utf-8"))["world_state"]["world_entries"]
            if entry["active"]] == [DOCK_ENTRY["text"]]

    later, later_div = _synthetic_episode_dir(ep_dir.parent / "next", wb)
    saved = json.loads((later / "episode.json").read_text(encoding="utf-8"))
    (later / "episode.json").write_text(json.dumps({**saved, "episode": 2}), encoding="utf-8")
    (later / "memory-records.jsonl").unlink()
    later_seen = {}
    assert run((wb, story, later, later_div), scripted(seen=later_seen))["validation"]["passed"]
    for messages in later_seen.values():
        text = json.dumps(messages)
        assert all(item["note"] not in text for item in set_aside)

def test_evidence_budget_apply_and_lookup_with_fifty_episodes(sandbox, monkeypatch):
    import config
    import venus_growth_contract as vgrowth

    wb, story, ep_dir, _ = sandbox
    ep_path = ep_dir / "episode.json"
    ep = json.loads(ep_path.read_text(encoding="utf-8"))
    ep["episode"] = 51
    ep_path.write_text(json.dumps(ep), encoding="utf-8")
    settings = config.continuity_settings()
    monkeypatch.setattr(config, "continuity_settings", lambda: {**settings, "max_inline_experiences": 2})
    shared, characters = vctx.load_characters(wb)
    cat = characters["cat"]
    cat["world"]["knowledge"].append("You suspected the rail held the mist.")
    cat["personality"]["emergent_traits"] = ["You waited to see mist collect."]
    cat["relationships"]["octopus"]["ways"] = ["You waited together by the rail."]
    stranger = next(who for who in characters if who != "cat" and who not in cat["relationships"])
    sheet_path = wb / "characters" / "cat.toml"
    sheet_path.write_text(vchron.dump_character_toml(cat, shared, sheet_path.read_text(encoding="utf-8")), encoding="utf-8")
    trail = [{"episode_id": f"episode-{n:03d}", "experience": f"TRAIL_{n:03d} " + "faint mist " * 100}
             for n in range(1, 51)]
    history = [
        {"field": "world_knowledge", "operation": "append", "before": [],
         "change": {"text": "You saw mist on the rail.", "experiences": trail[:48]}},
        {"field": "world_knowledge", "operation": "revise", "episode_id": "episode-049",
         "before": ["You saw mist on the rail."],
         "change": {"text": cat["world"]["knowledge"][-1], "experiences": trail[48:]}},
    ]
    note = {"id": "note-001", "text": "You wondered about mist.", "status": "active",
            "related_fields": ["world_hunch", "relationship_updates"], "related_residents": [stranger],
            "experiences": trail,
            "history": [{"text": "You wondered about the rail.",
                         "experiences": source("episode-046", "You lingered by the rail.")}]}
    episodes = [{"id": item["episode_id"], "episode": n, "text": f"ARCHIVE_{n:03d}", "perspective_mode": config.perspective_mode()}
                for n, item in enumerate(trail, 1)]
    world_entry = {"id": "we-001", "kind": "lasting_change", "text": "Mist stained the rail.",
                   "active": True, "where": [], "experiences": trail[48:],
                   "history": [{"text": "Mist dampened the rail.", "experiences": trail[:48]}]}
    world_note = {"id": "wnote-001", "text": "Mist held near the rail.", "status": "active", "experiences": trail}
    ledger = vchron.default_ledger()
    ledger.update(last_episode=50, continuity={"world": {"episodes": episodes}, "residents": {
        "cat": {"episodes": episodes, "arc": [], "growth_history": history, "developing_notes": [note]}}})
    ledger["world_state"].update(world_entries=[world_entry], world_developing_notes=[world_note])
    state = story / "state"
    state.mkdir(exist_ok=True)
    path = state / "ledger.json"
    path.write_text(json.dumps(ledger), encoding="utf-8")
    experiences = source("episode-051", "You met cool mist at the rail again.")
    reply = resident_and_story_reply("chronicler.resident.cat")
    reply["lookup_episodes"] = ["episode-001"]
    reply["world_knowledge"]["attach_experience"] = [{"index": len(cat["world"]["knowledge"]), "experiences": experiences}]
    reply["emergent_traits"]["attach_experience"] = [{"index": 1, "experiences": experiences}]

    def relationship(who, regard, attachments):
        return {"who": who, "regard": regard, "closeness_delta": None, "ways_append": [],
                "ways_attach_experience": attachments, "ways_revise": [], "ways_remove": []}

    reply["relationship_updates"] = [
        relationship("octopus", None, [{"index": 1, "experiences": experiences}]),
        relationship(stranger, {"text": "", "experiences": []}, []),
    ]
    seen = {}
    result = run(sandbox, scripted(seen=seen, override={"chronicler.resident.cat": reply}.get))
    assert result["validation"]["passed"] and result["contained_failures"] == []
    assert result["skipped_blank_relationships"] == {"cat": [stranger]}
    cat_input = seen["chronicler.resident.cat"][0]["content"]
    cat_verify = seen["chronicler.resident.cat.verify"][0]["content"]
    for prompt in (cat_input, cat_verify, seen[vworld.RECORD_LABEL][0]["content"],
                   seen[vworld.RECORD_LABEL + ".verify"][0]["content"],
                   seen[vworld.GROWTH_LABEL][0]["content"], seen[vworld.GROWTH_LABEL + ".verify"][0]["content"]):
        assert "TRAIL_001" not in prompt
        assert "TRAIL_050" in prompt and "TRAIL_048" in prompt
        assert "earlier episodes in history; request via lookup_episodes if needed" in prompt
        assert len(prompt) < (64_000 if prompt in (cat_input, cat_verify) else 60_000)
    for prompt in (cat_input, cat_verify):
        assert "Earlier wording (revised in episode-049): You saw mist on the rail." in prompt
        assert "Earlier wording (before revision): You wondered about the rail." in prompt
    for label in (vworld.RECORD_LABEL, vworld.RECORD_LABEL + ".verify",
                  vworld.GROWTH_LABEL, vworld.GROWTH_LABEL + ".verify"):
        assert "Earlier wording (before revision): Mist dampened the rail." in seen[label][0]["content"]
    assert "ARCHIVE_001" not in cat_input and "ARCHIVE_001" in cat_verify
    assert "You met cool mist at the rail again." in cat_verify
    assert "skipped blank relationship" not in cat_verify
    cat_sheet_preview = cat_verify.split("## Staged changes and resulting preview\n", 1)[1].split('"developing_notes"', 1)[0]
    assert "TRAIL_049" not in cat_sheet_preview
    _, updated = vctx.load_characters(wb)
    assert vgrowth.resident_visible_sheet(updated["cat"]) == vgrowth.resident_visible_sheet(cat)
    snapshot = json.loads(path.read_text(encoding="utf-8"))
    scope = snapshot["continuity"]["residents"]["cat"]
    assert scope["developing_notes"][0]["experiences"] == trail
    assert snapshot["world_state"]["world_developing_notes"][0]["experiences"] == trail
    assert snapshot["world_state"]["world_entries"][0]["history"] == world_entry["history"]
    assert scope["growth_history"][:2] == history
    attachments = [item for item in scope["growth_history"] if item["operation"] == "attach_experience"]
    assert {item["field"] for item in attachments} == {"world_knowledge", "emergent_traits", "relationship_updates.octopus.ways"}
    [line] = vgrowth.sheet_line_evidence(scope["growth_history"], "world_knowledge", cat["world"]["knowledge"][-1:])
    assert [e["episode_id"] for e in line["experiences"]] == [item["id"] for item in episodes] + ["episode-051"]
    own_sheet = vctx.assemble_context("resident.system", worldbuilding=wb, story_dir=story, resident_id="cat").verbatim
    assert all(marker not in own_sheet for marker in ("TRAIL_050", "earlier episodes in history", "eligible to review for promotion"))


def test_world_record_rejects_removed_attachment_operation(tmp_path):
    passes = make_passes(world_state={"world_entries": [{"id": "we-001", "text": "A board cracked."}]})
    legacy = empty_record()
    legacy["world_entries"]["attach_experience"] = [{"index": 1, "experiences": source()}]
    seen = {}
    retry = vworld.RECORD_LABEL + ".retry"
    result = passes.run(caller=scripted(record=legacy, seen=seen, override={retry: empty_record()}.get),
                        chron_dir=tmp_path, call_with_retry=vchron._call_with_one_retry, max_verifications=3)
    assert "has unknown field attach_experience" in seen[retry][-1]["content"]
    assert set(result["record_reply"]["world_entries"]) == {"append", "revise", "revive", "fade"}


def test_world_prompts_use_sections_22_1_and_24_verbatim(sandbox):
    import re
    import textwrap
    import tomllib

    _, _, ep_dir, _ = sandbox
    run(sandbox, scripted())
    drafts = (vworld.config.REPO / "docs" / "post-pilot-prompt-drafts.md").read_text(encoding="utf-8")
    presence_and_record = drafts.split("\n## 22.", 1)[1].split("### 22.2", 1)[0]
    presence, record = presence_and_record.split("3. **`prompts/roles/chronicler-record-world.md`", 1)
    prompts_dir = vctx.PROMPTS
    record_prompt = (ep_dir / "chronicler" / "chronicler-record-world-prompt.txt").read_text(encoding="utf-8")
    plan = (vworld.config.REPO / "docs" / "pilot6-tuning-plan.md").read_text(encoding="utf-8")

    def blocks(source, language, indent):
        margin = " " * indent
        return [
            "\n".join(line[indent:] for line in block.splitlines())
            for block in re.findall(rf"(?ms)^{margin}```{language}\n(.*?)^{margin}```$", source)
        ]

    # Pilot 7 (plan §9.9.1 and Gemini brief 20 §4) superseded a few phrases of the §22 drafts.
    record_lines = record_prompt.splitlines()
    differs = next(line for line in record_lines if line.startswith("- If an append truly describes a separate thing"))
    revive = next(line for line in record_lines if line.startswith("- **`world_entries.revive`:**"))

    def pilot7(block):
        for old, new in (("stillness, rhythm, weight", "stillness, warmth, scent"),
                         ("(`append`, `revise`, `fade`)", "(`append`, `revise`, `revive`, `fade`)"),
                         ('"revise":[],"fade":[]}', '"revise":[],"revive":[],"fade":[]}')):
            block = block.replace(old, new)
        lines = []
        for line in block.split("\n"):
            lines.append(differs if line.startswith("- If an append truly describes a separate thing") else line)
            if line.startswith("- **`world_entries.revise`:**"):
                lines.append(revive)
        return "\n".join(lines)

    for block in blocks(record, "markdown", 5) + blocks(record, "json", 5):
        if block.startswith("Light, sheen, glow"):
            continue
        assert pilot7(block) in record_prompt
    duration = next(block for block in blocks(plan.split("### P6-6.", 1)[1], "markdown", 3)
                    if block.startswith("- **Ask one plain question"))
    assert "\n".join("  " + line for line in duration.splitlines()) in record_prompt
    assert "attach_experience" not in record_prompt

    section = drafts.split("\n## 24.", 1)[1].split("\n## ", 1)[0]
    presence_24, mystery, revision, reveals = re.split(r"(?m)^### 24\.[234] ", section)
    job = presence_24.split("   ````markdown\n", 1)[1].split("   ````\n", 1)[0]
    expected_job = "\n".join(line[3:] for line in job.splitlines()) + "\n"
    assert (prompts_dir / "roles" / "chronicler-presence-world.md").read_text(encoding="utf-8") == expected_job
    growth_job = (prompts_dir / "roles" / "chronicler-growth-world.md").read_text(encoding="utf-8").splitlines()
    [example] = blocks(revision, "markdown", 3)
    # June, 2026-12-25: a mystery is a moment that went against cause and effect. This replaced the pilot 6 bullet.
    assert any(line.startswith("- **`open_mysteries`** (`append`, `revise`, `fade`): Moments that went against how one thing ordinarily leads to another") for line in growth_job)
    assert not any("walking home" in line for line in growth_job)
    promotion = next(i for i, line in enumerate(growth_job) if line.startswith("- Promoting an eligible world note after review"))
    assert re.sub(r'"ordinarily":".*?","instead":".*?",', "", growth_job[promotion + 1]) == example

    labels = vctx.load_block_text()
    new_labels = set()
    mystery_label = next(line.strip() for line in plan.splitlines() if line.strip().startswith("mystery_revise_single_target = "))
    superseding = tomllib.loads(mystery_label)
    for block in blocks(presence_24, "toml", 3) + blocks(revision, "toml", 3) + blocks(reveals, "toml", 0):
        for table, entries in tomllib.loads(block).items():
            new_labels.update(entries)
            assert all(labels[table][key] == superseding.get(key, value) for key, value in entries.items())
    [block] = blocks(presence, "toml", 3)
    assert all(labels["world_passes"][key] == value for key, value in tomllib.loads(block).items() if key not in new_labels)
    for prefix, section in (("# Under [world_passes]", "### P6-8."),
                            ("signal_delivered = ", "### 6.1."),
                            ("returning_thread_heading = ", "### 6.5.")):
        candidates = re.findall(r"(?ms)^ *```toml\n(.*?)^ *```$", plan.split(section, 1)[1])
        draft = next(textwrap.dedent(block) for block in candidates if block.lstrip().startswith(prefix))
        approved = tomllib.loads(draft)
        # Section 7 supersedes earlier drafts of the same labels.
        later = tomllib.loads(textwrap.dedent(re.findall(r"(?ms)^ *```toml\n(.*?)^ *```$", plan.split("### 7.4.", 1)[1])[0]))
        approved = {key: later.get(key, value) for key, value in approved.items()}
        assert {key: labels["world_passes"][key] for key in approved} == approved
    assert {key: labels["world_passes"][key] for key in later} == later


def test_both_world_passes_read_what_was_left_open_and_the_ledger_keeps_it(sandbox):
    """Brief 34: told from outside, and carried by the applied snapshot."""
    _, story, ep_dir, _ = sandbox
    ep = json.loads((ep_dir / "episode.json").read_text(encoding="utf-8"))
    ep["taken_up"] = [{"resident": ep["active_residents"][0], "round": 1, "label": "narrator.taken_up.round1.x", "place": "The Porch", "what_they_sent": "SEALED WORDS",
                       "what_comes_of_it": "SEALED TOO", "open_mystery": "There is one step too many."}]
    (ep_dir / "episode.json").write_text(json.dumps(ep), encoding="utf-8")
    seen = {}
    assert run(sandbox, scripted(seen=seen))["mode"] == "applied"
    heading = vctx.load_block_text()["taken_up"]["world_heading"]
    for label in ("chronicler.record.world", "chronicler.growth.world"):
        text = "\n".join(m["content"] for m in seen[label])
        assert text.count(heading) == 1 and "There is one step too many." in text and "SEALED" not in text
    [kept] = vchron.load_ledger(story)["recent_mysteries"]
    assert kept["open_mystery"] == "There is one step too many." and kept["episodes_left"] == 2

def test_one_bad_world_entry_is_mended_alone(sandbox):
    """What was good in the first reply, and what it set aside, comes through though the second ask leaves them out or rewords them."""
    _, story, ep_dir, _ = sandbox
    aside = {"bucket": "passing_moment", "note": "A brief shiver on the water."}
    bad = {**DOCK_ENTRY, "text": "A lamp hums far off.", "where": [{"type": "place", "id": "The Moon"}]}
    mended = {**bad, "where": DOCK_ENTRY["where"]}
    first, second = empty_record(), empty_record()
    first["set_aside"] = [aside]
    first["world_entries"]["append"] = [DOCK_ENTRY, bad]
    second["world_entries"]["append"] = [mended]
    seen = {}
    summary = run(sandbox, scripted(record=first, seen=seen, override=lambda label: second if label == vworld.RECORD_LABEL + ".retry" else None))
    assert summary["mode"] == "applied" and summary["contained_failures"] == []
    ledger = json.loads((story / "state" / "ledger.json").read_text(encoding="utf-8"))
    assert [e["text"] for e in ledger["world_state"]["world_entries"]] == [DOCK_ENTRY["text"], mended["text"]]
    assert aside in json.loads((ep_dir / "chronicler" / "chronicler-record-world-reply.json").read_text(encoding="utf-8"))["set_aside"]
    told = seen[vworld.RECORD_LABEL + ".retry"][-1]["content"]
    assert "The Moon" in told and DOCK_ENTRY["text"] not in told


def test_a_good_theme_and_the_signal_survive_a_bad_mystery(sandbox):
    signal = {"active_signal_for_diviner": "A low hum.", "pending_reply_for_away_anglerfish": None}
    growth = empty_growth(signal)
    growth["world_developing_notes"]["start"] = [{"text": "The dock may be listening.", "experiences_append": source()}]
    growth["open_mysteries"]["fade"] = [{"index": 40, "reason": "gone", "experiences": source()}]
    schemas = {}
    base = scripted(growth=growth, override=lambda label: {k: v for k, v in empty_growth().items() if k != "deep_signal_update"}
                    if label == vworld.GROWTH_LABEL + ".retry" else None)

    def caller(label, messages, schema):
        schemas[label] = schema
        return base(label, messages, schema)

    summary = run(sandbox, caller)
    assert summary["mode"] == "applied" and summary["contained_failures"] == []
    assert "deep_signal_update" not in schemas[vworld.GROWTH_LABEL + ".retry"]["properties"]
    ledger = json.loads((sandbox[1] / "state" / "ledger.json").read_text(encoding="utf-8"))
    assert ledger["active_deep_signal"] == "A low hum."
    assert [n["text"] for n in ledger["world_state"]["world_developing_notes"]] == ["The dock may be listening."]

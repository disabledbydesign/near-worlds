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
from test_venus_chronicler import _copy_world_sandbox, _stage_structured_maps, _synthetic_episode_dir  # noqa: E402

NO_SIGNAL = {"active_signal_for_diviner": None, "pending_reply_for_away_anglerfish": None}


def empty_record() -> dict:
    return {"world_entries": {"append": [], "revise": [], "fade": []}, "lookup_episodes": [], "withdraw_staged_changes": []}


def empty_growth(signal: dict | None = None) -> dict:
    return {"open_mysteries": {"append": [], "revise": []}, "emerging_themes": {"append": [], "revise": []},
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
        return {"emergent_traits": {"append": [], "revise": [], "remove": []},
                "world_knowledge": {"append": [], "revise": [], "remove": []}, "relationship_updates": [],
                "known_places": {"append": [], "revise": []}, "form_vocabulary": {"append": [], "revise": []},
                "developing_notes": {"append": [], "revise": []}, "search_quiet_notes": [],
                "lookup_episodes": [], "lookup_map_history": []}
    if label.startswith("chronicler.story"):
        return {"episode_story": "Mist lay over the dock."}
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
        return {"parsed": parsed, "raw": {}, "seconds": 0.01}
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


DOCK_ENTRY = {"text": "A swirl of silt still hangs under the dock post.", "where": [{"type": "place", "id": "The Dock"}],
              "experiences": source()}
MYSTERY = {"text": "Why the lantern glass answers the mist is not yet known.", "experiences": source()}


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
    record_verify = seen["chronicler.record.world.verify"]
    assert "## Staged changes and resulting preview" in record_verify[0]["content"]
    assert '"change-001"' in record_verify[0]["content"]
    assert DOCK_ENTRY["text"] in record_verify[0]["content"]
    assert record_verify[-1] == {"role": "user", "content": vworld.RECORD_VERIFY}
    assert "with the complete signal values" not in vworld.RECORD_VERIFY
    growth_verify = seen["chronicler.growth.world.verify"]
    assert growth_verify[-1] == {"role": "user", "content": vworld.GROWTH_VERIFY}
    assert vworld.GROWTH_VERIFY.endswith("withdrawals with the complete signal values shown in the preview to confirm.")
    assert "Three slow pulses rose toward the ceiling." in growth_verify[0]["content"]

    # Pass 2 reads Pass 1's staged entries as read-only context.
    growth_input = seen["chronicler.growth.world"][0]["content"]
    assert "## World Record pass: staged `world_entries` (read-only)" in growth_input
    assert DOCK_ENTRY["text"] in growth_input

    ledger = json.loads((story / "state" / "ledger.json").read_text(encoding="utf-8"))
    ws = ledger["world_state"]
    assert [(e["id"], e["text"], e["active"]) for e in ws["world_entries"]] == [("we-001", DOCK_ENTRY["text"], True)]
    assert ws["open_mysteries"] == [{**MYSTERY, "history": []}]
    assert ws["emerging_themes"] == []
    assert ledger["active_deep_signal"] == "Three slow pulses rose toward the ceiling."
    record_ = ledger["continuity"]["world"]["episodes"][-1]
    assert record_["id"] == "episode-001" and record_["perspective_mode"] == "multinatural"
    assert "The Lantern Hum" in record_["text"] and record_["details"]["episode"] == 1
    assert "arc" not in ledger["continuity"]["world"]
    world_md = (story / "state" / "world.md").read_text(encoding="utf-8")
    assert DOCK_ENTRY["text"] in world_md and MYSTERY["text"] in world_md

    chron = ep_dir / "chronicler"
    for stem in ("chronicler-record-world", "chronicler-growth-world"):
        for suffix in ("prompt.txt", "schema.json", "reply.json", "calls.json",
                       "call-01-input.txt", "call-01-reply.json", "call-02-input.txt", "call-02-reply.json"):
            assert (chron / f"{stem}-{suffix}").exists(), f"{stem}-{suffix}"
        assert not (chron / f"{stem}-call-03-input.txt").exists()
    assert (chron / "chronicler-record-world-prompt.txt").read_text(encoding="utf-8") == \
        (chron / "chronicler-record-world-call-01-input.txt").read_text(encoding="utf-8")
    assert "===== system =====" in (chron / "chronicler-record-world-call-02-input.txt").read_text(encoding="utf-8")
    assert json.loads((chron / "chronicler-record-world-call-01-reply.json").read_text(encoding="utf-8")) == record
    assert json.loads((chron / "chronicler-growth-world-reply.json").read_text(encoding="utf-8"))["open_mysteries"]["append"] == [MYSTERY]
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


def test_pass2_hold_applies_nothing_from_pass1_and_signal_waits_for_confirmation(sandbox):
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
    with pytest.raises(RuntimeError, match="verification limit reached"):
        run(sandbox, scripted(record=record, calls=calls, override=flipping))
    assert calls.count("chronicler.growth.world.verify") == 3
    assert not (story / "state" / "ledger.json").exists()
    assert (ep_dir / "chronicler" / "chronicler-record-world-reply.json").exists()
    assert (ep_dir / "chronicler" / "chronicler-growth-world-held.json").exists()

    confirmed = empty_growth({"active_signal_for_diviner": "Signal kept.", "pending_reply_for_away_anglerfish": None})
    summary = run(sandbox, scripted(record=record, growth=confirmed))
    assert summary["mode"] == "applied"
    ledger = json.loads((story / "state" / "ledger.json").read_text(encoding="utf-8"))
    assert ledger["active_deep_signal"] == "Signal kept."
    assert [e["text"] for e in ledger["world_state"]["world_entries"]] == [DOCK_ENTRY["text"]]


def test_emerging_themes_refused_on_episodes_one_and_two(sandbox):
    theme = {"text": "Glass answering water.", "experiences": source()}
    reply = empty_growth()
    reply["emerging_themes"]["append"] = [theme]
    check = vchron._check_story_dates
    errors = vworld.validate_growth_reply(reply, [], [], {"episode-001", "episode-002"}, 2, check)
    assert any("emerging_themes must stay empty on Episodes 1 and 2" in e for e in errors)
    assert vworld.validate_growth_reply(reply, [], [], {"episode-001"}, 3, check) == []
    assert vworld.growth_schema(episode=2, has_mysteries=False, has_themes=False)["properties"]["emerging_themes"]["properties"]["append"]["maxItems"] == 0
    assert "maxItems" not in vworld.growth_schema(episode=3, has_mysteries=False, has_themes=False)["properties"]["emerging_themes"]["properties"]["append"]

    _, story, ep_dir, _ = sandbox
    calls, seen = [], {}
    with pytest.raises(RuntimeError, match="emerging_themes must stay empty"):
        run(sandbox, scripted(growth=reply, calls=calls, seen=seen))
    assert "chronicler.growth.world.retry" in calls
    assert "This is Episode 1: leave `emerging_themes` empty." in seen["chronicler.growth.world"][0]["content"]
    assert not (story / "state" / "ledger.json").exists()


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


def test_experiences_are_required_and_must_be_authorized():
    check = vchron._check_story_dates
    mysteries = [{"text": "An old question.", "experiences": source(), "history": []}]
    def reply_with(**changes):
        reply = empty_growth()
        for field, value in changes.items():
            reply[field] = value
        return reply
    assert vworld.validate_growth_reply(reply_with(open_mysteries={"append": [{"text": "A question.", "experiences": []}], "revise": []}),
                                        [], [], {"episode-001"}, 1, check) == ["open_mysteries.append[1]: experiences must be a nonempty list"]
    assert vworld.validate_growth_reply(reply_with(open_mysteries={"append": [{"text": "A question.", "experiences": source("episode-009")}], "revise": []}),
                                        [], [], {"episode-001"}, 1, check) == ["open_mysteries.append[1]: unauthorized episode 'episode-009'"]
    assert vworld.validate_growth_reply(reply_with(open_mysteries={"append": [], "revise": [{"replace": [2], "text": "Deeper.", "experiences": source()}]}),
                                        mysteries, [], {"episode-001"}, 1, check) == ["open_mysteries.revise[1]: invalid original item number 2 (1..1)"]
    assert vworld.validate_growth_reply(reply_with(world_proposals=[{"kind": "new_place", "name": "A", "proposal": "B", "why": "C", "experiences": []}]),
                                        [], [], {"episode-001"}, 1, check) == ["world_proposals[1]: experiences must be a nonempty list"]
    assert vworld.validate_growth_reply(reply_with(deep_signal_update={"active_signal_for_diviner": None}),
                                        [], [], {"episode-001"}, 1, check)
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
    assert "unauthorized episode 'episode-001'" in seen["chronicler.record.world.retry"][-1]["content"]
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
    errors = vworld.validate_growth_reply(reply, [], [], {"episode-001"}, 1, vchron._check_story_dates)
    assert any("world_proposals[1]" in e for e in errors)

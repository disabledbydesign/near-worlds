"""Test 3 (G5): Pass 1 shows the line for kept world entries (Option A)."""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import venus_chronicler as vchron  # noqa: E402
import venus_context as vctx  # noqa: E402
import venus_world_entries as vwe  # noqa: E402
import venus_world_passes as vworld  # noqa: E402
from test_world_passes import (PLACES, empty_record, run, sandbox, scripted, source,  # noqa: E402,F401
                               world_pass_reply)

SLICE = ("## This episode across the world\n\n- *Visible event at The Dock:* The silt   swirled\nagain under the dock post.\n"
         "- *The Cat (The Porch):* The Cat watched the \u201cviolet\u201d mist.")


def entries(*texts: str) -> list[dict]:
    return [{"id": f"we-{n:03d}", "text": text, "where": [], "experiences": source(), "history": [], "active": True}
            for n, text in enumerate(texts, 1)]


def passes(world_entries=None, tonight_slice=SLICE, episode=2):
    episodes = [{"id": f"episode-{n:03d}", "episode": n, "text": f"DIGEST_{n}", "perspective_mode": "multinatural"}
                for n in range(1, episode)]
    return vworld.WorldPasses(
        record_prompt="RECORD ROLE\n\n" + (tonight_slice or ""), growth_prompt="GROWTH ROLE", episode=episode,
        world_episodes=episodes, world_state={"world_entries": world_entries if world_entries is not None else entries("Silt.", "Mist.")},
        signal={}, places=PLACES, residents={"cat": "The Cat"}, recent_window=3, block_text=vctx.load_block_text(),
        check_story_dates=vchron._check_story_dates, tonight_slice=tonight_slice)


def record_with(checks, **ops) -> dict:
    reply = empty_record()
    reply["entry_checks"] = checks
    reply["world_entries"].update(ops)
    return reply


def shown(index: int, quote: str) -> dict:
    return {"index": index, "status": "shown", "evidence_quote": quote}


def not_shown(index: int, quote=None) -> dict:
    return {"index": index, "status": "not_shown", "evidence_quote": quote}


def test_quote_must_appear_word_for_word_with_only_whitespace_and_quote_marks_normalised():
    check = lambda checks: vwe.check_entry_checks(checks, 2, SLICE)
    # Whitespace runs and line breaks fold to one space; curly and straight quotes match.
    errors, outcomes = check([shown(1, "The silt swirled again under the dock post."), shown(2, 'the "violet" mist')])
    assert errors == [] and [o["outcome"] for o in outcomes] == ["verified", "verified"]
    # Case and wording are not normalised; an empty quote is not evidence.
    for quote in ("the silt swirled again", "The silt swirled once more", "   "):
        errors, outcomes = check([shown(1, quote)])
        assert len(errors) == 1 and errors[0].startswith("entry_checks[1]: ")
        assert outcomes[0]["outcome"] in ("quote_not_found", "missing_quote")
    errors, _ = check([shown(1, "The silt swirled once more")])
    assert "does not appear word for word in tonight's episode slice" in errors[0]
    # Without a slice nothing can be verified.
    errors, outcomes = vwe.check_entry_checks([shown(1, "The silt")], 2, None)
    assert errors and outcomes[0]["outcome"] == "quote_not_found"


def test_not_shown_needs_a_null_quote_and_unchecked_entries_are_allowed():
    errors, outcomes = vwe.check_entry_checks([not_shown(1)], 2, SLICE)
    assert errors == [] and outcomes[0]["outcome"] == "not_shown"
    errors, outcomes = vwe.check_entry_checks([not_shown(1, "The silt")], 2, SLICE)
    assert errors == ["entry_checks[1]: a not_shown check must have evidence_quote null"]
    assert outcomes[0]["outcome"] == "not_shown_with_quote"
    assert vwe.check_entry_checks([], 2, SLICE) == ([], [])
    errors, _ = vwe.check_entry_checks([{"index": 1, "status": "seen", "evidence_quote": None}], 2, SLICE)
    assert errors == ["entry_checks[1]: status must be one of ['shown', 'not_shown']"]
    assert vwe.check_entry_checks(None, 2, SLICE)[0] == ["entry_checks: expected a list"]


def test_unknown_and_duplicate_indices_are_rejected():
    errors, outcomes = vwe.check_entry_checks([not_shown(3), not_shown(0), not_shown(True)], 2, SLICE)
    assert errors == ["entry_checks[1]: index 3 is not a numbered active entry (1..2)",
                      "entry_checks[2]: index 0 is not a numbered active entry (1..2)",
                      "entry_checks[3]: index True is not a numbered active entry (1..2)"]
    assert {o["outcome"] for o in outcomes} == {"unknown_index"}
    errors, outcomes = vwe.check_entry_checks([not_shown(1), shown(1, "The silt")], 2, SLICE)
    assert errors == ["entry_checks[2]: entry 1 is checked more than once; give one check per entry"]
    assert outcomes[1]["outcome"] == "duplicate_index"
    errors, _ = vwe.check_entry_checks([not_shown(1)], 0, SLICE)
    assert errors == ["entry_checks[1]: index 1 is not a numbered active entry (there are no numbered active entries)"]


def test_schema_puts_entry_checks_first_and_limits_indices_to_active_entries():
    schema = passes().record_schema()
    assert list(schema["properties"])[0] == "entry_checks" and "entry_checks" in schema["required"]
    item = schema["properties"]["entry_checks"]["items"]
    assert item["properties"]["index"]["enum"] == [1, 2]
    assert list(item["properties"]) == ["index", "status", "evidence_quote"]
    assert item["properties"]["evidence_quote"]["type"] == ["string", "null"]
    # Faded entries are not numbered, so they cannot be checked.
    faded = entries("Silt.", "Mist.")
    faded[1]["active"] = False
    assert passes(faded).record_schema()["properties"]["entry_checks"]["items"]["properties"]["index"]["enum"] == [1]
    assert passes([]).record_schema()["properties"]["entry_checks"] == {"type": "array", "maxItems": 0}


def test_shown_adds_tonights_quote_as_an_experience_and_not_shown_changes_nothing():
    original = entries("Silt.", "Mist.")
    quote = "The silt swirled again under the dock post."
    after = vwe.apply_world_entries_ops(original, {"append": [], "revise": [], "fade": []},
                                        [shown(1, quote), not_shown(2)], "episode-002")
    assert after[0]["experiences"] == source() + [{"episode_id": "episode-002", "experience": quote}]
    assert after[1] == original[1]
    assert original[0]["experiences"] == source()  # inputs are not mutated


def test_revise_wins_and_the_check_experience_joins_the_revised_entry_once():
    original = entries("Silt.", "Mist.", "Reeds.")
    quote = "The silt swirled again under the dock post."
    tonight = {"episode_id": "episode-002", "experience": quote}
    revise = {"replace": [1], "text": "Silt swirled under the dock post again.", "where": [], "experiences": source("episode-002", "It swirled.")}
    after = vwe.apply_world_entries_ops(original, {"append": [], "revise": [revise], "fade": []}, [shown(1, quote)], "episode-002")
    assert after[0]["text"] == revise["text"]
    assert after[0]["experiences"] == revise["experiences"] + [tonight]
    assert after[0]["history"][0]["text"] == "Silt."
    # The revise already carries the same experience: it is not added twice.
    same = {**revise, "experiences": [tonight]}
    after = vwe.apply_world_entries_ops(original, {"append": [], "revise": [same], "fade": []}, [shown(1, quote)], "episode-002")
    assert after[0]["experiences"] == [tonight]
    # Entry 3 woven into entry 1: its check's experience goes to the woven entry.
    woven = {**revise, "replace": [1, 3]}
    after = vwe.apply_world_entries_ops(original, {"append": [], "revise": [woven], "fade": []}, [shown(3, quote)], "episode-002")
    assert after[0]["experiences"] == revise["experiences"] + [tonight]
    assert after[2]["active"] is False and after[2]["experiences"] == source()


def test_pass1_retries_a_failed_quote_and_logs_every_check(tmp_path):
    p = passes()
    bad = record_with([shown(1, "The silt swirled once more"), not_shown(2)])
    good = record_with([shown(1, "The silt swirled again under the dock post."), not_shown(2)])
    replies = {"chronicler.record.world": bad, "chronicler.record.world.retry": good}
    seen = {}

    def caller(label, messages, schema):
        seen[label] = copy.deepcopy(messages)
        parsed = replies.get(label) or world_pass_reply(label)
        return {"parsed": copy.deepcopy(parsed), "raw": {}, "seconds": 0.0}

    result = p.run(caller=caller, chron_dir=tmp_path, call_with_retry=vchron._call_with_one_retry, max_verifications=3)
    assert "does not appear word for word" in seen["chronicler.record.world.retry"][-1]["content"]
    assert result["record_reply"]["entry_checks"] == good["entry_checks"]
    # The preview shows the quote as tonight's experience; Pass 2 reads the same.
    assert "The silt swirled again under the dock post." in seen["chronicler.record.world.verify"][0]["content"]
    assert "The silt swirled again under the dock post." in seen["chronicler.growth.world"][0]["content"]
    report = result["entry_checks"]
    assert report["counts"] == {"shown": 1, "not_shown": 1, "unchecked": 0, "failed_attempts": 1, "failed_quotes": 1}
    assert [(c["index"], c["entry_id"], c["status"]) for c in report["confirmed"]] == [(1, "we-001", "shown"), (2, "we-002", "not_shown")]
    assert [a["outcome"] for a in report["attempts"]] == ["quote_not_found", "not_shown", "verified"]
    saved = json.loads((tmp_path / "chronicler-record-world-entry-checks.json").read_text(encoding="utf-8"))
    assert saved == report


def test_held_pass1_still_logs_its_failed_checks(tmp_path):
    p = passes()
    bad = record_with([shown(1, "Nothing like this was said.")])

    def caller(label, messages, schema):
        return {"parsed": copy.deepcopy(bad if label.startswith(vworld.RECORD_LABEL) else world_pass_reply(label)),
                "raw": {}, "seconds": 0.0}

    with pytest.raises(vworld.WorldPassHeld):
        p.run(caller=caller, chron_dir=tmp_path, call_with_retry=vchron._call_with_one_retry, max_verifications=3)
    saved = json.loads((tmp_path / "chronicler-record-world-entry-checks.json").read_text(encoding="utf-8"))
    assert saved["confirmed"] == [] and saved["counts"]["failed_quotes"] == 1


def test_chronicler_checks_against_the_episode_block_applies_and_logs(sandbox, monkeypatch):
    wb, story, ep_dir, _ = sandbox
    (story / "state").mkdir(parents=True, exist_ok=True)
    (story / "state" / "ledger.json").write_text(json.dumps({
        "last_episode": 0, "continuity_format": "stage2-v1",
        "world_state": {"world_entries": entries("Silt hung under the dock post.")}}), encoding="utf-8")
    captured = {}
    real = vworld.WorldPasses

    def spy(**kwargs):
        captured.update(kwargs)
        return real(**kwargs)

    monkeypatch.setattr(vworld, "WorldPasses", spy)

    def override(label):
        if label == vworld.RECORD_LABEL:
            quote = next(line for line in captured["tonight_slice"].splitlines() if line.strip() and not line.startswith("#"))
            return record_with([shown(1, quote.strip())])
        return None

    summary = run(sandbox, scripted(override=override))
    tonight = captured["tonight_slice"]
    assert tonight.startswith("## This episode across the world") and tonight in captured["record_prompt"]
    assert "## What the world holds now" not in tonight  # the numbered entries themselves cannot be quoted
    assert summary["mode"] == "applied" and summary["validation"]["passed"]
    quote = summary["world_record_reply"]["entry_checks"][0]["evidence_quote"]
    ledger = json.loads((story / "state" / "ledger.json").read_text(encoding="utf-8"))
    assert ledger["world_state"]["world_entries"][0]["experiences"][-1] == {"episode_id": "episode-001", "experience": quote}
    assert summary["world_entry_checks"]["counts"]["shown"] == 1
    assert (ep_dir / "chronicler" / "chronicler-record-world-entry-checks.json").exists()


def test_transcript_shows_the_entry_checks():
    import venus_narrator as vnarr
    report = {"counts": {"shown": 1, "not_shown": 0, "unchecked": 0, "failed_attempts": 0, "failed_quotes": 0}}
    text = "\n".join(vnarr._render_chronicler_detail_section({"world_record_reply": {}, "world_entry_checks": report}))
    assert "chronicler-record-world-entry-checks.json" in text and '"failed_quotes": 0' in text

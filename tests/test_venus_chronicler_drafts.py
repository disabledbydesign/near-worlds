"""Behavior of complete drafts and review, independent of the model server."""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import venus_chronicler_drafts as drafts  # noqa: E402


def _reply(changes=None, episodes=None, search=None):
    return {"traits": list(changes or []), "lookup_episodes": list(episodes or []),
            "search_quiet_notes": list(search or [])}


def _scripted(*replies):
    pending = iter(replies)
    calls = []

    def call(label, messages, check):
        result = copy.deepcopy(next(pending))
        calls.append((label, copy.deepcopy(messages)))
        return result, 0.25, check(result)

    return call, calls


def test_mixed_lookup_preserves_complete_draft_and_review_uses_original_numbering():
    first = _reply([{"replace": [2], "text": "earlier"}], ["episode-001"])
    final = _reply([{"replace": [2], "text": "revised"}])
    call, calls = _scripted(first, final, final)
    resolved = []
    original = [{"text": "one"}, {"text": "two"}]
    before = copy.deepcopy(original)

    def resolve(obj):
        resolved.append(obj["lookup_episodes"])
        return {"episodes": [{"id": "episode-001", "text": "what happened"}]}

    def preview(obj):
        current = copy.deepcopy(original)
        for change in obj["traits"]:
            current[change["replace"][0] - 1] = {"text": change["text"]}
        return current

    result, seconds, messages = drafts.run_draft_loop(
        label="cat", messages=[{"role": "system", "content": "ORIGINAL"}],
        call=call, check=lambda obj: [], lookup_fields=["lookup_episodes", "search_quiet_notes"],
        resolve_lookups=resolve, preview=preview)
    assert result == final
    assert seconds == 0.8  # 0.75 rounded to one decimal
    assert original == before
    assert resolved == [["episode-001"]]
    second = calls[1][1][0]["content"]
    third = calls[2][1][0]["content"]
    assert '"text": "earlier"' in second and '"text": "revised"' not in second
    assert '"text": "revised"' in third and '"text": "earlier"' not in third
    assert "what happened" in second and "what happened" in third
    assert "ORIGINAL" in messages[0]["content"]


def test_clearing_all_changes_during_verification_requires_second_review():
    proposed, empty = _reply([{"text": "something"}]), _reply()
    call, calls = _scripted(proposed, empty, empty)
    result, _, _ = drafts.run_draft_loop(
        label="cat", messages=[{"role": "system", "content": "context"}], call=call,
        check=lambda obj: [], lookup_fields=["lookup_episodes", "search_quiet_notes"],
        resolve_lookups=lambda obj: pytest.fail("no lookup expected"),
        preview=lambda obj: {"sheet": obj["traits"]})
    assert result == empty
    assert len(calls) == 3
    assert json.loads(calls[2][1][0]["content"].split("## Complete draft and resulting preview\n")[1])["draft"] == empty


def test_source_requested_in_same_response_is_not_yet_visible():
    visible = {"episode-002"}
    first = _reply([{"episode_id": "episode-001"}], ["episode-001"])
    call, _ = _scripted(first)

    def check(obj):
        return ["source not yet shown"] if any(c["episode_id"] not in visible for c in obj["traits"]) else []

    def resolve(obj):
        visible.update(obj["lookup_episodes"])
        return obj["lookup_episodes"]

    with pytest.raises(drafts.DraftLoopError, match="source not yet shown"):
        drafts.run_draft_loop(label="cat", messages=[{"role": "system", "content": "context"}],
                              call=call, check=check, lookup_fields=["lookup_episodes", "search_quiet_notes"],
                              resolve_lookups=resolve, preview=lambda obj: obj)
    assert visible == {"episode-002"}


def test_record_finishes_after_lookups_without_verification():
    initial = _reply([{"text": "kept"}], ["episode-001"])
    final = _reply([{"text": "kept"}])
    call, calls = _scripted(initial, final)
    result, _, _ = drafts.run_draft_loop(
        label="record.cat", messages=[{"role": "system", "content": "context"}], call=call,
        check=lambda obj: [], lookup_fields=["lookup_episodes", "search_quiet_notes"],
        resolve_lookups=lambda obj: {"episode": obj["lookup_episodes"][0]},
        preview=lambda obj: obj, verify=False)
    assert result == final
    assert len(calls) == 2


def test_verification_lookup_requires_later_identical_confirmation():
    candidate = _reply([{"text": "staged"}])
    needs_history = _reply([{"text": "staged"}], ["episode-001"])
    call, calls = _scripted(candidate, needs_history, candidate)
    result, _, _ = drafts.run_draft_loop(
        label="cat", messages=[{"role": "system", "content": "context"}], call=call,
        check=lambda obj: [], lookup_fields=["lookup_episodes", "search_quiet_notes"],
        resolve_lookups=lambda obj: {"episode": obj["lookup_episodes"][0]},
        preview=lambda obj: obj)
    assert result == candidate
    assert len(calls) == 3 and "episode-001" in calls[2][1][0]["content"]


def test_review_limit_and_lookup_failure_hold_with_diagnostics():
    call, _ = _scripted(_reply(), _reply([{"text": "changed"}]), _reply([{"text": "changed again"}]))
    with pytest.raises(drafts.DraftLoopError, match="verification limit") as exc:
        drafts.run_draft_loop(label="cat", messages=[{"role": "system", "content": "context"}],
                              call=call, check=lambda obj: [], lookup_fields=["lookup_episodes", "search_quiet_notes"],
                              resolve_lookups=lambda obj: {}, preview=lambda obj: obj,
                              max_verifications=2)
    assert exc.value.reply["traits"][0]["text"] == "changed again"
    call, _ = _scripted(_reply(episodes=["episode-001"]))
    with pytest.raises(drafts.DraftLoopError, match="duplicate request"):
        drafts.run_draft_loop(label="cat", messages=[{"role": "system", "content": "context"}],
                              call=call, check=lambda obj: [], lookup_fields=["lookup_episodes", "search_quiet_notes"],
                              resolve_lookups=lambda obj: (_ for _ in ()).throw(ValueError("duplicate request")),
                              preview=lambda obj: obj)

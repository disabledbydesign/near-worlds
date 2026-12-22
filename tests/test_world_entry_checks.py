"""World Record retry diagnostics and legacy entry-check report compatibility."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import venus_chronicler as vchron  # noqa: E402
import venus_context as vctx  # noqa: E402
import venus_memory as vm  # noqa: E402
import venus_world_passes as vworld  # noqa: E402
from test_world_passes import PLACES, empty_record, scripted, source  # noqa: E402

def entries(*texts: str) -> list[dict]:
    return [{"id": f"we-{n:03d}", "text": text, "where": [], "experiences": source(), "history": [], "active": True}
            for n, text in enumerate(texts, 1)]


def passes(world_entries=None, episode=2, *, entry_embedder=None, block_text=None):
    episodes = [{"id": f"episode-{n:03d}", "episode": n, "text": f"DIGEST_{n}", "perspective_mode": "multinatural"}
                for n in range(1, episode)]
    return vworld.WorldPasses(
        record_prompt="RECORD ROLE", growth_prompt="GROWTH ROLE", episode=episode,
        world_episodes=episodes, world_state={"world_entries": world_entries if world_entries is not None else entries("Silt.", "Mist.")},
        signal={}, places=PLACES, residents={"cat": "The Cat"}, recent_window=3, block_text=block_text or vctx.load_block_text(),
        check_story_dates=vchron._check_story_dates, entry_embedder=entry_embedder)


def record_with(**ops) -> dict:
    reply = empty_record()
    reply["world_entries"].update(ops)
    return reply


KEEPER = {"gone_in": "until_changed", "text": "A plank split at the dock edge.",
          "where": [{"type": "place", "id": "The Dock"}], "experiences": source("episode-002", "A plank split.")}


def test_sky_only_phenomenon_retries_and_lasting_change_applies(tmp_path):
    p = passes()
    sky = {"type": "reach", "id": "sky"}
    rejected = {**KEEPER, "gone_in": "a_few_nights", "where": [sky]}
    kept = {**KEEPER, "where": [sky]}
    seen = {}

    def override(label):
        if label == vworld.RECORD_LABEL:
            return record_with(append=[rejected])
        if label == vworld.RECORD_LABEL + ".retry":
            return record_with(append=[kept])
        return None

    result = p.run(caller=scripted(seen=seen, override=override), chron_dir=tmp_path,
                   call_with_retry=vchron._call_with_one_retry, max_verifications=3)
    assert "A sky-only weather or light effect (A plank split at the dock edge.)" in seen[vworld.RECORD_LABEL + ".retry"][-1]["content"]
    assert result["record_reply"]["world_entries"]["append"] == [kept]
    assert p.check_record(record_with(revise=[{**rejected, "replace": [1]}]), set(p.authorized))
    mixed = {**rejected, "where": [sky, *KEEPER["where"]]}
    assert not p.check_record(record_with(append=[mixed]), set(p.authorized))


def test_record_labels_show_known_kinds_and_leave_legacy_entries_unlabelled():
    original = entries("Silt.", "Mist.", "An older record.")
    original[0]["kind"] = "lasting_change"
    original[1]["kind"] = "phenomenon"
    labels = vctx.load_block_text()
    labels["world_passes"]["entry_kind_lasting_change"] = "[lasting]"
    labels["world_passes"]["entry_kind_phenomenon"] = "[phenomenon]"
    prompt = passes(original, block_text=labels).record_messages()[0]["content"]
    assert "1. Silt. [lasting]\n" in prompt
    assert "2. Mist. [phenomenon]\n" in prompt
    assert "3. An older record.\n" in prompt
    labels["world_passes"]["entry_kind_lasting_change"] = ""
    assert "1. Silt.\n" in passes(original, block_text=labels).record_messages()[0]["content"]


def test_near_duplicate_retries_and_records_a_distinction_and_lower_band(tmp_path):
    original = entries("A dock plank split.", "A gull circled the dock.", "A board cracked.")
    original[2]["active"] = False
    # Similarity to item 1 is about .897, inside the newly raised retry band.
    vectors = {original[0]["text"]: [0.897, 0.442], original[1]["text"]: [0.85, 0.53], KEEPER["text"]: [1, 0]}
    embed_calls = []

    def embed(payload):
        embed_calls.append(payload)
        return [vectors[text] for text in payload["input"]]

    p = passes(original, entry_embedder=vm.OllamaEmbedder(transport=embed))
    distinguished = {**KEEPER, "differs_from": {"index": 1, "difference": "This was a different plank."}}
    seen = {}

    def override(label):
        if label == vworld.RECORD_LABEL:
            return record_with(append=[KEEPER])
        if label == vworld.RECORD_LABEL + ".retry":
            return record_with(append=[distinguished])
        return None

    result = p.run(caller=scripted(seen=seen, override=override), chron_dir=tmp_path,
                   call_with_retry=vchron._call_with_one_retry, max_verifications=3)
    retry = seen[vworld.RECORD_LABEL + ".retry"][-1]["content"]
    assert KEEPER["text"] in retry and "1. A dock plank split." in retry
    assert "differs_from" not in p.entries_after(result["record_reply"])[-1]
    assert len(embed_calls) == 1
    assert embed_calls[0]["options"] == {"num_gpu": 0}
    report = json.loads((tmp_path / "chronicler-record-world-entry-checks.json").read_text(encoding="utf-8"))
    check = report["near_duplicates"]
    assert check["status"] == "checked"
    # Item 1 has no anchor, so it sits elsewhere and retries at the different-place threshold.
    assert (check["same_place_threshold"], check["different_place_threshold"], check["note_threshold"]) == (0.80, 0.88, 0.75)
    assert [(event["index"], event["outcome"]) for event in check["comparisons"]] == [
        (1, "retry_required"), (2, "noted"), (1, "distinguished"),
    ]
    assert check["comparisons"][-1]["difference"] == "This was a different plank."
    assert [(retry["index"], retry["same_place"], retry["outcome"]) for retry in check["retries"]] == [(1, False, "distinguished")]
    assert p.check_record(record_with(append=[{**KEEPER, "differs_from": {"index": 2, "difference": "A plank split."}}]),
                          set(p.authorized))


@pytest.mark.parametrize("failure, reason", [
    (TimeoutError("service unavailable"), "service unavailable"),
    (None, "Embeddings disabled for this run"),
])
def test_unavailable_near_duplicate_check_does_not_hold_pass(tmp_path, failure, reason):
    def embed(_payload):
        raise failure

    p = passes(entry_embedder=vm.OllamaEmbedder(transport=embed) if failure else None)
    result = p.run(caller=scripted(record_with(append=[KEEPER])), chron_dir=tmp_path,
                   call_with_retry=vchron._call_with_one_retry, max_verifications=3)
    assert result["record_reply"]["world_entries"]["append"] == [KEEPER]
    check = result["entry_diagnostics"]["near_duplicates"]
    assert check["status"] == "skipped" and check["reason"] == reason


def test_transcript_shows_the_entry_checks():
    import venus_narrator as vnarr
    report = {"counts": {"shown": 1, "not_shown": 0, "unchecked": 0, "failed_attempts": 0, "failed_quotes": 0}}
    text = "\n".join(vnarr._render_chronicler_detail_section({"world_record_reply": {}, "world_entry_checks": report}))
    assert "chronicler-record-world-entry-checks.json" in text and '"failed_quotes": 0' in text



def test_legacy_entry_checks_reply_is_rejected_without_quote_salvage(tmp_path):
    p = passes()
    reply = {**record_with(append=[KEEPER]), "entry_checks": [{"index": 1, "status": "not_shown", "evidence_quote": None}]}
    with pytest.raises(vworld.WorldPassHeld, match="unknown field entry_checks"):
        p.run(caller=scripted(record=reply), chron_dir=tmp_path, call_with_retry=vchron._call_with_one_retry,
              max_verifications=3)
    saved = json.loads((tmp_path / "chronicler-record-world-entry-checks.json").read_text(encoding="utf-8"))
    assert set(saved) == {"episode_id", "near_duplicates", "presence"}
    assert saved["presence"]["status"] == "skipped"

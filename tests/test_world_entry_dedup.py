"""Pilot 7 A1: world-entry dedup thresholds, the faded-entry retry, `revive`, and retry outcomes.

Synthetic entries only; embeddings come from fixed vectors (no embedding service).
"""
from __future__ import annotations

import copy
import json
import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import config  # noqa: E402
import venus_chronicler as vchron  # noqa: E402
import venus_context as vctx  # noqa: E402
import venus_memory as vm  # noqa: E402
import venus_world_entries as vwe  # noqa: E402
import venus_world_passes as vworld  # noqa: E402
from test_world_passes import empty_record, scripted, source  # noqa: E402

PLACES = {"_reaches": {"sky": "the sky over the lake"},
          "The Dock": {"reaches": [{"id": "sky", "quality": "direct"}]},
          "The Porch": {"reaches": [{"id": "sky", "quality": "direct"}]}}
RESIDENTS = {"cat": "The Cat", "octopus": "The Octopus"}
LABELS = vctx.load_block_text()["world_passes"]
DOCK = [{"type": "place", "id": "The Dock"}]
PORCH = [{"type": "place", "id": "The Porch"}]
NEW = "A clay pot sat tilted on the boards."


def at(cosine: float) -> list[float]:
    """A unit vector whose cosine with [1, 0] is ``cosine``."""
    return [cosine, math.sqrt(1 - cosine * cosine)]


def embedder(scores: dict[str, float]) -> vm.OllamaEmbedder:
    """Every text in ``scores`` sits at that cosine from NEW (which sits at [1, 0])."""
    vectors = {NEW: [1.0, 0.0], **{text: at(score) for text, score in scores.items()}}
    return vm.OllamaEmbedder(transport=lambda payload: [vectors[text] for text in payload["input"]])


def entry(n: int, text: str, where=None, *, active=True, **extra) -> dict:
    return {"id": f"we-{n:03d}", "kind": "lasting_change", "text": text, "where": copy.deepcopy(where or []),
            "experiences": source(), "history": [], "active": active, **extra}


def append(text: str = NEW, where=None, **extra) -> dict:
    return {"gone_in": "until_changed", "text": text, "where": copy.deepcopy(DOCK if where is None else where),
            "experiences": source("episode-002", "A pot tipped."), **extra}


def checker(entries, scores) -> vwe.NearDuplicateEntries:
    return vwe.NearDuplicateEntries(
        entries, embedder(scores), same_place_threshold=0.80, different_place_threshold=0.88, note_threshold=0.75,
        retry_text=LABELS["near_duplicate_append"], faded_retry_text=LABELS["near_duplicate_faded_append"],
        residents=RESIDENTS)


def active_retry(index: int, text: str) -> str:
    return LABELS["near_duplicate_append"].format(new=NEW, close=f"{index}. {text}")


def faded_retry(ident: str, text: str) -> str:
    return LABELS["near_duplicate_faded_append"].format(new=NEW, close=text, faded_id=ident)


# -- thresholds ---------------------------------------------------------------

def test_thresholds_come_from_config():
    settings = config.world_entries_settings()
    assert settings["near_duplicate_same_place_threshold"] == 0.80
    assert settings["near_duplicate_different_place_threshold"] == 0.88
    assert settings["near_duplicate_note_threshold"] == 0.75
    assert "near_duplicate_threshold" not in settings


def test_threshold_order_is_checked(monkeypatch):
    real = config._merged_section
    monkeypatch.setattr(config, "_merged_section", lambda section: {
        **real(section), **({"near_duplicate_note_threshold": 0.85} if section == "world_entries" else {})})
    with pytest.raises(ValueError, match="near_duplicate_note_threshold below"):
        config.world_entries_settings()


@pytest.mark.parametrize("score, retried", [(0.79, False), (0.80, True), (0.83, True)])
def test_active_entry_in_the_same_place_retries_from_0_80(score, retried):
    standing = entry(1, "A pot leaned against the dock post.", DOCK)
    check = checker([standing], {standing["text"]: score})
    errors = check.check([append()])
    assert errors == ([active_retry(1, standing["text"])] if retried else [])
    [comparison] = check.report["comparisons"]
    assert comparison["same_place"] and comparison["shared"] == ["place:The Dock"]
    assert comparison["outcome"] == ("retry_required" if retried else "noted")


@pytest.mark.parametrize("score, retried", [(0.83, False), (0.87, False), (0.88, True), (0.95, True)])
def test_active_entry_elsewhere_retries_only_from_0_88(score, retried):
    standing = entry(1, "A pot leaned by the porch rail.", PORCH)
    check = checker([standing], {standing["text"]: score})
    assert check.check([append()]) == ([active_retry(1, standing["text"])] if retried else [])
    [comparison] = check.report["comparisons"]
    assert not comparison["same_place"]
    if retried:
        assert check.report["retries"] == [{"new": NEW, "index": 1, "close": standing["text"],
                                            "cosine": pytest.approx(score), "same_place": False, "shared": [],
                                            "outcome": "unresolved"}]


@pytest.mark.parametrize("score, logged", [(0.74, False), (0.75, True), (0.78, True)])
def test_lower_band_is_logged_without_a_retry(score, logged):
    standing = entry(1, "A pot leaned by the porch rail.", PORCH)
    check = checker([standing], {standing["text"]: score})
    assert check.check([append()]) == []
    assert [c["outcome"] for c in check.report["comparisons"]] == (["noted"] if logged else [])
    assert check.report["retries"] == [] and check.report["status"] == "checked"


def test_faded_entry_in_the_same_place_gets_the_revive_retry():
    faded = entry(4, "A clay pot rested on the dock boards.", DOCK, active=False)
    check = checker([entry(1, "Mist on the porch.", PORCH), faded], {faded["text"]: 0.84, "Mist on the porch.": 0.1})
    errors = check.check([append()])
    assert errors == [faded_retry("we-004", faded["text"])]
    assert "`\\\"id\\\": \\\"we-004\\\"`" not in errors[0] and '"id": "we-004"' in errors[0]
    assert check.report["retries"] == [{"new": NEW, "faded_id": "we-004", "close": faded["text"],
                                        "cosine": pytest.approx(0.84), "same_place": True,
                                        "shared": ["place:The Dock"], "outcome": "unresolved"}]


def test_faded_entries_elsewhere_and_merged_entries_are_not_compared():
    elsewhere = entry(2, "A clay pot rested by the porch rail.", PORCH, active=False)
    merged = entry(3, "A clay pot on the dock.", DOCK, active=False, merged_into="we-001")
    check = checker([entry(1, "Mist on the porch.", PORCH), elsewhere, merged],
                    {elsewhere["text"]: 0.97, merged["text"]: 0.97, "Mist on the porch.": 0.1})
    assert check.check([append()]) == []
    assert all("faded_id" not in c for c in check.report["comparisons"])


def test_same_place_beats_a_closer_faded_entry_only_when_it_scores_higher():
    standing = entry(1, "A pot leaned against the dock post.", DOCK)
    faded = entry(2, "A clay pot rested on the dock boards.", DOCK, active=False)
    check = checker([standing, faded], {standing["text"]: 0.82, faded["text"]: 0.90})
    assert check.check([append()]) == [faded_retry("we-002", faded["text"])]


@pytest.mark.parametrize("standing_where, standing_text, new_text", [
    # Both texts name the Cat; the map places differ.
    (PORCH, "The Cat's bowl of rainwater sat full.", "A bowl of rainwater the Cat left sat full."),
    # One entry anchors the Cat (a carried thing), the other names it.
    ([{"type": "resident", "id": "cat"}], "A bowl of rainwater sat full.", "A bowl the Cat carried sat full."),
])
def test_a_shared_resident_counts_as_the_same_place(standing_where, standing_text, new_text):
    standing = entry(1, standing_text, standing_where)
    vectors = {new_text: [1.0, 0.0], standing_text: at(0.82)}
    check = vwe.NearDuplicateEntries(
        [standing], vm.OllamaEmbedder(transport=lambda payload: [vectors[t] for t in payload["input"]]),
        same_place_threshold=0.80, different_place_threshold=0.88, note_threshold=0.75,
        retry_text=LABELS["near_duplicate_append"], faded_retry_text=LABELS["near_duplicate_faded_append"],
        residents=RESIDENTS)
    assert check.check([append(new_text)])
    assert check.report["retries"][0]["shared"] == ["resident:cat"]


def test_a_lowercase_common_noun_is_not_a_resident_name():
    standing = entry(1, "A cat-shaped stain sat on the porch.", PORCH)
    check = checker([standing], {standing["text"]: 0.82})
    assert check.shared(append("A cat-shaped stain sat on the dock."), standing) == []


def test_differs_from_by_index_or_id_distinguishes_the_flagged_entry():
    standing = entry(1, "A pot leaned against the dock post.", DOCK)
    faded = entry(2, "A clay pot rested on the dock boards.", DOCK, active=False)
    scores = {standing["text"]: 0.90, faded["text"]: 0.85}
    by_index = checker([standing, faded], scores)
    assert by_index.check([append(differs_from={"index": 1, "difference": "A smaller pot."})]) == []
    assert by_index.report["comparisons"][0]["outcome"] == "distinguished"
    scores = {standing["text"]: 0.50, faded["text"]: 0.85}
    by_id = checker([standing, faded], scores)
    assert by_id.check([append(differs_from={"id": "we-002", "difference": "A smaller pot."})]) == []
    wrong = checker([standing, faded], scores)
    assert wrong.check([append(differs_from={"index": 1, "difference": "A smaller pot."})]) == [
        faded_retry("we-002", faded["text"])]


# -- retry outcomes -----------------------------------------------------------

def test_each_retry_outcome_is_recorded():
    standing = [entry(1, "Pot one stood at the dock.", DOCK), entry(2, "Pot two stood at the dock.", DOCK),
                entry(3, "Pot three stood at the dock.", DOCK)]
    faded = entry(4, "Pot four had rested at the dock.", DOCK, active=False)
    news = [f"New pot {n}." for n in range(1, 5)]

    def axis(n):
        return [1.0 if i == n else 0.0 for i in range(5)]

    # New pot n sits exactly on standing entry n (the fourth is the faded one) and far from the rest.
    vectors = {item["text"]: axis(n) for n, item in enumerate([*standing, faded], 1)}
    vectors.update({text: axis(n) for n, text in enumerate(news, 1)})
    # Reworded under the retry threshold but still beside entry 3, above the note threshold.
    reworded = "New pot 3, reworded."
    vectors[reworded] = [0.0, 0.0, 0.0, 0.76, math.sqrt(1 - 0.76 ** 2)]
    check = vwe.NearDuplicateEntries(
        [*standing, faded], vm.OllamaEmbedder(transport=lambda payload: [vectors[t] for t in payload["input"]]),
        same_place_threshold=0.80, different_place_threshold=0.88, note_threshold=0.75,
        retry_text="RETRY {new} {close}", faded_retry_text="FADED {new} {close} {faded_id}", residents=RESIDENTS)
    errors = check.check([append(text) for text in news])
    assert len(errors) == 4
    assert [r.get("index", r.get("faded_id")) for r in check.report["retries"]] == [1, 2, 3, "we-004"]
    # The retry round: what the confirmed reply holds is checked again before it confirms.
    final_appends = [append(news[1], differs_from={"index": 2, "difference": "Taller."}), append(reworded)]
    assert check.check(final_appends) == []
    check.resolve({
        "append": final_appends,
        "revise": [{**append("Pot one tipped over."), "replace": [1]}],
        "revive": [{"id": "we-004", **append("Pot four came back.")}],
        "fade": []})
    assert [r["outcome"] for r in check.report["retries"]] == ["revised", "distinguished", "appended_anyway", "revived"]
    dropped = checker([standing[0]], {standing[0]["text"]: 0.9})
    dropped.check([append()])
    dropped.resolve({"append": [], "revise": [], "revive": [], "fade": []})
    assert dropped.report["retries"][0]["outcome"] == "dropped"


def test_skipped_embeddings_leave_no_retry():
    check = vwe.NearDuplicateEntries(
        [entry(1, "A pot.", DOCK)], None, same_place_threshold=0.80, different_place_threshold=0.88,
        note_threshold=0.75, retry_text="R", faded_retry_text="F")
    assert check.check([append()]) == [] and check.report["status"] == "skipped"


# -- revive: validation ---------------------------------------------------------

def validate(entries, **ops):
    reply = {"world_entries": {"append": [], "revise": [], "revive": [], "fade": [], **ops}}
    return vwe.validate_world_entries_reply(reply, entries, ["The Dock", "The Porch"], ["sky"], RESIDENTS,
                                            ["episode-001", "episode-002"], vchron._check_story_dates, labels=LABELS)


def revive(ident="we-002", **changes) -> dict:
    item = {"id": ident, "gone_in": "a_few_nights", "text": "The hum came back under the dock.", "where": DOCK,
            "experiences": source("episode-002", "The hum came back.")}
    item.update(changes)
    return {key: value for key, value in item.items() if value is not None}


def say(key: str, ident: str, **values) -> str:
    text = LABELS[key].replace("{id}", ident)
    for name, value in values.items():
        text = text.replace("{" + name + "}", str(value))
    return text


LEDGER = [entry(1, "A plank split.", DOCK), entry(2, "A hum sat under the dock.", DOCK, active=False),
          entry(3, "A pane cracked.", PORCH, active=False, merged_into="we-001"),
          {"id": "we-005", "text": "", "where": [], "experiences": [], "history": [], "active": False}]


def test_a_valid_revive_passes():
    assert validate(LEDGER, revive=[revive()]) == []


@pytest.mark.parametrize("item, key, values", [
    (revive("we-099"), "revive_unknown_id", {}),
    (revive("we-001"), "revive_not_faded_numbered", {"index": 1}),
    (revive("we-003"), "revive_merged", {}),
    (revive("we-005"), "revive_not_faded", {}),
    (revive(text=" "), "revive_missing_text", {}),
    (revive(where="The Dock"), "revive_missing_where", {}),
    (revive(gone_in=None), "revive_missing_gone_in", {}),
    (revive(gone_in="by_dawn"), "revive_passing_duration", {}),
    (revive(gone_in="seconds_or_minutes"), "revive_passing_duration", {}),
    (revive(experiences=[]), "revive_missing_experiences", {}),
])
def test_revive_mistakes_use_the_revive_retry_lines(item, key, values):
    errors = validate(LEDGER, revive=[item])
    expected = say(key, item["id"], **values)
    assert any(error.endswith(expected) for error in errors), errors
    assert "{id}" not in "".join(errors) and "{index}" not in "".join(errors)


def test_reviving_one_entry_twice_uses_the_duplicate_line():
    errors = validate(LEDGER, revive=[revive(), revive(text="It hummed again.")])
    assert len(errors) == 1 and errors[0].endswith(say("revive_duplicate_id", "we-002"))


def test_a_reply_without_revive_still_validates():
    reply = {"world_entries": {"append": [], "revise": [], "fade": []}}
    assert vwe.validate_world_entries_reply(reply, LEDGER, ["The Dock"], [], RESIDENTS, ["episode-002"],
                                            vchron._check_story_dates, labels=LABELS) == []


@pytest.mark.parametrize("distinction, ok", [
    ({"index": 1, "difference": "A second split."}, True),
    ({"id": "we-002", "difference": "A higher hum."}, True),
    ({"index": 1, "id": "we-002", "difference": "Both."}, False),
    ({"difference": "Neither."}, False),
    ({"id": "we-001", "difference": "Active, so by number."}, False),
    ({"id": "we-003", "difference": "Merged."}, False),
    ({"index": 2, "difference": "No second active entry."}, False),
])
def test_differs_from_names_an_active_entry_by_index_or_a_faded_one_by_id(distinction, ok):
    errors = validate(LEDGER, append=[append("A second plank split.", differs_from=distinction)])
    assert (errors == []) is ok, errors


# -- revive: application, history and ledger --------------------------------------

def test_revive_wakes_the_faded_entry_and_keeps_its_old_wording_in_history():
    ledger = copy.deepcopy(LEDGER)
    ledger[1].update(kind="phenomenon", fade_after_unseen=1)
    ledger[1]["history"] = [{"fade": [], "faded_by": "code", "episode_id": "episode-001"}]
    before = copy.deepcopy(ledger)
    ops = {**empty_record()["world_entries"], "revive": [revive(gone_in="until_changed", where=PORCH)]}
    after = vwe.apply_world_entries_ops(ledger, ops, episode_id="episode-002")
    assert ledger == before
    woken = next(e for e in after if e["id"] == "we-002")
    assert woken["active"] is True and woken["kind"] == "lasting_change"
    assert woken["text"] == "The hum came back under the dock." and woken["where"] == PORCH
    assert woken["experiences"] == source("episode-002", "The hum came back.")
    assert "fade_after_unseen" not in woken
    assert woken["history"][-1] == {"text": "A hum sat under the dock.", "where": DOCK, "experiences": source(),
                                    "kind": "phenomenon", "fade_after_unseen": 1, "revived": True,
                                    "episode_id": "episode-002"}
    assert [e["id"] for e in vwe.active_world_entries(after)] == ["we-001", "we-002"]
    assert len(after) == len(ledger)


def test_revive_shows_in_the_world_replay_reading():
    import venus_replay as vreplay
    before = {"world_state": {"world_entries": copy.deepcopy(LEDGER)}}
    ops = {**empty_record()["world_entries"], "revive": [revive()]}
    after = {"world_state": {"world_entries": vwe.apply_world_entries_ops(LEDGER, ops, episode_id="episode-002")}}
    episode = {"happenings": [], "unengaged_closing_turns": {}}
    lines = vreplay._loop_reading(2, {"carried": [], "rolled_places": []}, episode, before, after, {"dry_run": False})
    assert "- Woke we-002 (revived): A hum sat under the dock. → The hum came back under the dock." in lines


# -- schema ---------------------------------------------------------------------

def test_schema_offers_revive_by_faded_id_and_differs_from_by_index_or_id():
    schema = vworld.record_schema(["The Dock"], ["sky"], ["cat"], has_entries=True, faded_ids=["we-004", "we-002"])
    ops = schema["properties"]["world_entries"]["properties"]
    assert list(ops) == ["append", "revise", "revive", "fade"]
    item = ops["revive"]["items"]
    assert list(item["properties"]) == ["id", "gone_in", "text", "where", "experiences"]
    assert item["properties"]["id"]["enum"] == ["we-002", "we-004"]
    assert item["properties"]["gone_in"]["enum"] == ["a_few_nights", "until_changed"]
    shapes = ops["append"]["items"]["properties"]["differs_from"]["anyOf"]
    assert [list(shape.get("properties", {})) for shape in shapes] == [["index", "difference"], ["id", "difference"], []]
    bare = vworld.record_schema(["The Dock"], ["sky"], ["cat"], has_entries=True)
    bare_ops = bare["properties"]["world_entries"]["properties"]
    assert bare_ops["revive"] == {"type": "array", "maxItems": 0}
    assert list(bare_ops["append"]["items"]["properties"]["differs_from"]["properties"]) == ["index", "difference"]


def test_record_prompt_carries_the_revive_wording():
    text = (vctx.PROMPTS / "roles" / "chronicler-record-world.md").read_text(encoding="utf-8")
    assert "- **`world_entries.revive`:** `{\"id\": \"<faded entry id>\"" in text
    assert "(`append`, `revise`, `revive`, `fade`)" in text
    assert '"revise":[],"revive":[],"fade":[]}' in text
    assert "`\"id\": \"<faded entry id>\"` for a faded line" in text
    assert "stillness, warmth, scent" in text
    for key in ("near_duplicate_faded_append", "revive_unknown_id", "revive_not_faded", "revive_not_faded_numbered",
                "revive_merged", "revive_missing_text", "revive_missing_where", "revive_missing_gone_in",
                "revive_passing_duration", "revive_missing_experiences", "revive_duplicate_id"):
        assert LABELS[key] and "GEMINI-PENDING" not in LABELS[key]


# -- through a full World Pass 1 --------------------------------------------------

def make_passes(ledger, scores):
    episodes = [{"id": "episode-001", "episode": 1, "text": "DIGEST_1", "perspective_mode": "multinatural"}]
    return vworld.WorldPasses(
        record_prompt="RECORD ROLE", growth_prompt="GROWTH ROLE", episode=2, world_episodes=episodes,
        world_state={"world_entries": ledger}, signal={}, places=PLACES, residents=RESIDENTS, recent_window=3,
        block_text=vctx.load_block_text(), check_story_dates=vchron._check_story_dates, entry_embedder=embedder(scores))


def record_with(**ops) -> dict:
    reply = empty_record()
    reply["world_entries"].update(ops)
    return reply


def test_a_faded_return_retries_then_revives_and_logs_the_outcome(tmp_path):
    faded = entry(2, "A clay pot had rested on the dock boards.", DOCK, active=False)
    ledger = [entry(1, "Mist on the porch.", PORCH), faded]
    passes = make_passes(ledger, {faded["text"]: 0.86, "Mist on the porch.": 0.1})
    woken = revive(text="The clay pot was back on the dock boards.", gone_in="until_changed")
    seen = {}

    def override(label):
        if label == vworld.RECORD_LABEL:
            return record_with(append=[append()])
        if label == vworld.RECORD_LABEL + ".retry":
            return record_with(revive=[woken])
        return None

    result = passes.run(caller=scripted(seen=seen, override=override), chron_dir=tmp_path,
                        call_with_retry=vchron._call_with_one_retry, max_verifications=3)
    assert faded_retry("we-002", faded["text"]) in seen[vworld.RECORD_LABEL + ".retry"][-1]["content"]
    assert result["record_reply"]["world_entries"]["revive"] == [woken]
    assert result["record_reply"]["world_entries"]["append"] == []
    preview = passes.record_preview(result["record_reply"])
    assert "The clay pot was back on the dock boards." in json.dumps(preview["world_entries_after_this_episode"])
    report = json.loads((tmp_path / "chronicler-record-world-entry-checks.json").read_text(encoding="utf-8"))
    assert [(r["faded_id"], r["same_place"], r["outcome"]) for r in report["near_duplicates"]["retries"]] == [
        ("we-002", True, "revived")]
    schema = json.loads((tmp_path / "chronicler-record-world-schema.json").read_text(encoding="utf-8"))
    assert schema["properties"]["world_entries"]["properties"]["revive"]["items"]["properties"]["id"]["enum"] == ["we-002"]


def test_a_staged_revive_can_be_withdrawn_before_confirming(tmp_path):
    faded = entry(2, "A clay pot had rested on the dock boards.", DOCK, active=False)
    passes = make_passes([entry(1, "Mist on the porch.", PORCH), faded], {})
    verifies = iter([{**empty_record(), "withdraw_staged_changes": ["change-001"]}, empty_record()])

    def override(label):
        if label == vworld.RECORD_LABEL:
            return record_with(revive=[revive()])
        if label == vworld.RECORD_LABEL + ".verify":
            return next(verifies)
        return None

    inner = scripted(override=override)
    verify_inputs = []

    def caller(label, messages, schema):
        if label == vworld.RECORD_LABEL + ".verify":
            verify_inputs.append(json.dumps(messages))
        return inner(label, messages, schema)

    result = passes.run(caller=caller, chron_dir=tmp_path, call_with_retry=vchron._call_with_one_retry,
                        max_verifications=3)
    # The first preview shows the staged revive; after the withdrawal it is gone.
    assert "The hum came back under the dock." in verify_inputs[0]
    assert "change-001" in verify_inputs[0]
    assert result["record_reply"]["world_entries"]["revive"] == []
    after = passes.entries_after(result["record_reply"])
    assert not next(e for e in after if e["id"] == "we-002")["active"]


def test_a_confirmed_revive_reaches_the_ledger_through_the_chronicler_apply_step():
    ops = {**empty_record()["world_entries"], "revive": [revive()]}
    after = vwe.apply_world_entries_ops(copy.deepcopy(LEDGER), ops, episode_id="episode-002")
    rendered = vwe.render_numbered_world_entries(after, vctx.load_block_text())
    assert "2. The hum came back under the dock." in rendered
    assert "A hum sat under the dock." in rendered  # the earlier wording, shown as a revision

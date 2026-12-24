"""G11: the escalation consolidation call for resident sheet lists (synthetic over-guide fixtures)."""
from __future__ import annotations

import copy
import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import config  # noqa: E402
import venus_cap_monitor as vcap  # noqa: E402
import venus_chronicler as vchron  # noqa: E402
import venus_chronicler_drafts as vdrafts  # noqa: E402
import venus_consolidation as vconsol  # noqa: E402
import venus_context as vctx  # noqa: E402
import venus_growth_contract as vgrowth  # noqa: E402
from test_world_passes import run, sandbox, scripted  # noqa: E402,F401

ROOT = Path(__file__).resolve().parent.parent
EP1 = "episode-001"
TRAITS = [f"You circled the {thing} before settling." for thing in (
    "rug", "sill", "lamp", "stool", "basket", "kettle", "shelf", "crate", "chair", "door",
    "rope", "jar", "bowl", "pane", "hook", "mat", "step")]  # 17 lines; the guide is 15
SCOPE = "resident.cat.personality.emergent_traits"
LABEL = "chronicler.consolidate.resident.cat.emergent_traits"
FOLD = {"replace": [1, 2], "text": "You circled the rug and the sill before settling.",
        "experiences": [{"episode_id": EP1, "experience": "You circled the rug, then the sill."}]}


def history() -> list[dict]:
    """Recorded sources for the first two lines, as the growth pass writes them."""
    return [{"episode_id": EP1, "field": "emergent_traits", "operation": "append", "before": [],
             "change": {"text": TRAITS[i], "experiences": [{"episode_id": EP1, "experience": f"Circling {i}."}]}}
            for i in (0, 1)]


def cat(traits=None) -> dict:
    return {"personality": {"emergent_traits": list(TRAITS if traits is None else traits)},
            "world": {"knowledge": ["The potted seedling sits on the sill."]}, "relationships": {}}


def observe(monitor_ledger: dict, character: dict, episode: int) -> tuple[dict, list[str]]:
    monitor, warnings = vcap.track_caps(monitor_ledger, {"cap_monitor": monitor_ledger.get("cap_monitor"),
                                                         "continuity": {}, "world_state": {}},
                                        {"cat": character}, ["cat"], episode)
    return {"cap_monitor": monitor}, warnings


def unlabelled():
    """block-text with every [consolidation] label empty: exercises code's fallbacks."""
    labels = copy.deepcopy(vctx.load_block_text())
    labels["consolidation"] = {key: "" for key in labels["consolidation"]}
    return labels


def task(character=None, hist=None, block_text=None) -> vconsol.Consolidation:
    character = character or cat()
    return vconsol.Consolidation(
        group=vconsol.resident_groups("cat", character)[1], character=character,
        history=history() if hist is None else hist, name="the Cat", episode=1, recent_ids=[EP1],
        block_text=block_text or unlabelled(), template=(ROOT / "prompts" / "roles" / "chronicler-consolidate.md").read_text(encoding="utf-8"),
        apply_edits=vchron.apply_numbered_edits, check_story_dates=vchron._check_story_dates)


def reply(*revise) -> dict:
    return {"revise": [copy.deepcopy(r) for r in revise], "withdraw_staged_changes": []}


def caller_for(first: dict, calls: list | None = None):
    """The first call returns ``first``; every preview check confirms with empty lists."""
    def call(label, messages, schema):
        if calls is not None:
            calls.append((label, copy.deepcopy(messages)))
        return {"parsed": reply() if ".verify" in label else copy.deepcopy(first), "raw": {}, "seconds": 0.01}
    return call


# ---- Tracking and triggering -----------------------------------------------------

def test_below_the_guide_is_never_due():
    ledger, character = {}, cat(TRAITS[:15])
    for episode in range(1, 6):
        ledger, warnings = observe(ledger, character, episode)
        assert not warnings and not vconsol.due_groups(ledger["cap_monitor"], {"cat": character}, ["cat"], episode, 3)


def test_due_only_after_three_over_guide_observations_without_reduction():
    ledger, character = {}, cat()
    due = []
    for episode in (1, 2, 3):
        ledger, warnings = observe(ledger, character, episode)
        due.append([g.scope for g in vconsol.due_groups(ledger["cap_monitor"], {"cat": character}, ["cat"], episode, 3)])
        assert bool(warnings) == (episode == 3)  # the cap monitor's warning and the call coincide
    assert due == [[], [], [SCOPE]]
    # An away resident is not observed, and a stale entry is not due on a later episode.
    assert not vconsol.due_groups(ledger["cap_monitor"], {"cat": character}, [], 3, 3)
    assert not vconsol.due_groups(ledger["cap_monitor"], {"cat": character}, ["cat"], 4, 3)


def test_a_reduction_still_above_the_guide_restarts_the_count():
    ledger = {}
    for episode, size in ((1, 17), (2, 17), (3, 16)):
        ledger, _ = observe(ledger, cat(TRAITS[:size]), episode)
    assert ledger["cap_monitor"]["scopes"][SCOPE]["episodes_without_reduction"] == 1
    assert not vconsol.due_groups(ledger["cap_monitor"], {"cat": cat(TRAITS[:16])}, ["cat"], 3, 3)


def test_threshold_and_groups_come_from_config_and_sheet():
    assert config.continuity_settings()["consolidation_after_observations"] == 3
    character = cat()
    character["relationships"] = {"octopus": {"ways": ["a"]}}
    assert [g.scope for g in vconsol.resident_groups("cat", character)] == [
        "resident.cat.world.knowledge", SCOPE, "resident.cat.relationships.octopus.ways"]
    character["body"] = {**character.get("body", {}), "form_vocabulary": ["a puddle"]}   # whoever keeps forms, whatever it is called
    assert {group.kind for group in vconsol.resident_groups("cat", character)} == {
        "world_knowledge", "emergent_traits", "ways", "form_vocabulary"}


def test_config_rejects_a_bad_threshold(monkeypatch):
    real = config._merged_section
    monkeypatch.setattr(config, "_merged_section", lambda s: {**real(s), "consolidation_after_observations": 0} if s == "continuity" else real(s))
    with pytest.raises(ValueError, match="consolidation_after_observations"):
        config.continuity_settings()


def test_config_rejects_an_invalid_place_soft_cap(monkeypatch):
    monkeypatch.setattr(config, "_merged_section", lambda section: {"place_knowledge_soft_cap": True})
    with pytest.raises(ValueError, match="place_knowledge_soft_cap"):
        config.continuity_settings()


def test_settle_monitor_restarts_after_a_completed_call_and_keeps_the_streak_after_a_failure():
    monitor = {"scopes": {SCOPE: {"count": 17, "soft_cap": 15, "episodes_over_cap": 3, "episodes_without_reduction": 3, "last_episode": 3}}}
    group = vconsol.resident_groups("cat", cat())[1]
    vconsol.settle_monitor(monitor, group, episode=3, outcome="failed", count_before=17, count_after=17)
    assert monitor["scopes"][SCOPE]["episodes_without_reduction"] == 3
    vconsol.settle_monitor(monitor, group, episode=3, outcome="nothing_to_fold", count_before=17, count_after=17)
    entry = monitor["scopes"][SCOPE]
    assert entry["episodes_without_reduction"] == 0 and entry["last_consolidation"]["outcome"] == "nothing_to_fold"
    # The next over-guide observation is the first of a fresh streak.
    ledger, _ = observe({"cap_monitor": monitor}, cat(), 4)
    assert ledger["cap_monitor"]["scopes"][SCOPE]["episodes_without_reduction"] == 1


# ---- The call ----------------------------------------------------------------------

def test_input_fills_the_prompt_and_shows_entries_with_their_recorded_sources():
    messages = task().messages()
    assert len(messages) == 1 and messages[0]["role"] == "system"  # request label empty: system message only
    system = messages[0]["content"]
    assert system.startswith("You are running a focused consolidation pass on one overgrown list: **`emergent_traits`**.")
    assert "Preserve the Cat's second-person (`you`/`your`) lived perspective in plain, direct words—concrete" in system
    entries = json.loads(system.split("Return only valid JSON matching the schema (`revise`, `withdraw_staged_changes`).\n\n", 1)[1])
    assert [e["number"] for e in entries] == list(range(1, 18))
    assert entries[0]["experiences"] == [{"episode_id": EP1, "experience": "Circling 0."}] and entries[5]["experiences"] == []
    # Recent IDs become citable only once the label that shows them is written.
    assert task().authorized == {EP1}
    labels = vctx.load_block_text()
    labels["consolidation"].update(episodes_intro="IDS {authorized}", entries_heading="HEAD", request="ASK {name}",
                                   group_emergent_traits="GROUP {name}")
    filled = task(hist=[], block_text=labels)
    assert filled.authorized == {EP1}
    msgs = filled.messages()
    assert "**GROUP the Cat**" in msgs[0]["content"] and "\n\nHEAD\n\n[" in msgs[0]["content"]
    assert msgs[0]["content"].endswith('IDS ["episode-001"]') and msgs[1] == {"role": "user", "content": "ASK the Cat"}


def test_fold_is_staged_previewed_and_returns_history_records(tmp_path):
    calls: list = []
    attempts: list = []
    result = vconsol.run_group(task(), caller=caller_for(reply(FOLD), calls), call_with_retry=vchron._call_with_one_retry,
                               chron_dir=tmp_path, max_verifications=3, attempts=attempts)
    assert [c[0] for c in calls] == [LABEL, LABEL + ".verify"]
    assert result["after"] == [FOLD["text"], *TRAITS[2:]]
    verify_input = calls[1][1]
    assert verify_input[-1]["content"] == vdrafts.RESIDENT_VERIFY_INSTRUCTION
    staged = json.loads(verify_input[0]["content"].split("## Staged changes and resulting preview\n", 1)[1])
    assert staged["staged_changes"][0]["operation"] == "revise"
    assert staged["preview"]["entries_after_consolidation"][0] == FOLD["text"]
    [record] = result["records"]
    assert record["operation"] == "consolidate" and record["field"] == "emergent_traits"
    assert record["before"] == TRAITS[:2] and record["change"] == FOLD
    assert record["before_experiences"] == [[{"episode_id": EP1, "experience": "Circling 0."}],
                                            [{"episode_id": EP1, "experience": "Circling 1."}]]
    # The folded line's sources reach back through both earlier wordings.
    assert vconsol.line_sources(history() + result["records"], task().group, [FOLD["text"]])[0] == [
        {"episode_id": EP1, "experience": "Circling 0."}, {"episode_id": EP1, "experience": "Circling 1."},
        {"episode_id": EP1, "experience": "You circled the rug, then the sill."}]
    # Verbatim input and reply of every call are saved.
    stem = "chronicler-consolidate-resident-cat-emergent_traits"
    for name in ("-prompt.txt", "-call-01-input.txt", "-call-01-reply.json", "-call-02-input.txt", "-calls.json",
                 "-schema.json", "-reply.json"):
        assert (tmp_path / f"{stem}{name}").exists(), name
    assert (tmp_path / f"{stem}-call-01-input.txt").read_text(encoding="utf-8") == "===== system =====\n" + task().messages()[0]["content"] + "\n"


def test_nothing_overlapping_returns_empty_lists(tmp_path):
    calls: list = []
    result = vconsol.run_group(task(), caller=caller_for(reply(), calls), call_with_retry=vchron._call_with_one_retry,
                               chron_dir=tmp_path, max_verifications=3, attempts=[])
    assert result["after"] == TRAITS and result["records"] == [] and result["reply"]["revise"] == []
    assert [c[0] for c in calls] == [LABEL, LABEL + ".verify"]


def test_checks_name_the_problem():
    t = task()
    single = dict(FOLD, replace=[3])
    first = 'revise, the 1st item you sent (text "You circled the rug and the sill before settling.")'
    assert t.check({"revise": [single]}) == [
        f"{first}: replace must hold 2 or more numbers; received 1 ([3])."]
    assert t.check({"revise": [dict(FOLD, replace=[1, 18])]})[0].startswith(
        f"{first}: replace contains 18, which is not a numbered item. The numbered `emergent_traits` list has 17 numbered items")
    assert t.check({"revise": [dict(FOLD, experiences=[{"episode_id": "episode-009", "experience": "x"}])]}) == [
        f"{first}: experiences cite episode 'episode-009', which is not an episode ID this call can cite; "
        "citable episode IDs: ['episode-001']."]
    assert t.check({"revise": [FOLD, dict(FOLD, text="Other.", replace=[2, 3])]})[0] == (
        'revise, the 2nd item you sent (text "Other."): replace contains 2, which is already targeted by '
        f"{first}. Each numbered item can be the target of one edit per draft.")
    # A fold whose text duplicates an untouched line is an error naming both.
    assert t.check({"revise": [dict(FOLD, text=TRAITS[2])]}) == [
        'revise, the 1st item you sent (text "You circled the lamp before settling."): text is the same as item 3 of '
        'the numbered `emergent_traits` list ("You circled the lamp before settling."), which replace [1, 2] does not '
        "include. A revise's text may not repeat an active item it does not replace; to revise item 3, put 3 in replace."]
    # A housemate's seedling line cannot be folded away.
    knowledge = cat()
    knowledge["world"]["knowledge"] = ["The potted seedling sits on the sill.", "The sill is cool."] + [f"k{i}" for i in range(25)]
    wk = vconsol.Consolidation(group=vconsol.resident_groups("cat", knowledge)[0], character=knowledge, history=[],
                               name="the Cat", episode=1, recent_ids=[], block_text=vctx.load_block_text(), template="{group_label}",
                               apply_edits=vchron.apply_numbered_edits, check_story_dates=vchron._check_story_dates)
    wk.authorized = {EP1}
    assert "cannot revise away foundational seedling knowledge" in wk.check({"revise": [dict(FOLD, text="The sill is cool.")]})


# ---- Through the Chronicler ------------------------------------------------------------

def over_guide_world(sandbox, streak: int) -> None:
    """Give the sandbox Cat 17 emergent traits and a monitor that has seen them over the guide ``streak`` times."""
    wb, story, _, _ = sandbox
    shared, characters = vctx.load_characters(wb)
    path = wb / "characters" / "cat.toml"
    characters["cat"].setdefault("personality", {})["emergent_traits"] = list(TRAITS)
    path.write_text(vchron.dump_character_toml(characters["cat"], shared, path.read_text(encoding="utf-8")), encoding="utf-8")
    ledger = vchron.default_ledger()
    ledger["cap_monitor"] = {"version": 1, "scopes": {SCOPE: {"last_episode": 0, "count": 17, "soft_cap": 15,
                                                               "episodes_over_cap": streak, "episodes_without_reduction": streak}}}
    ledger["continuity"] = {"world": {"episodes": []}, "residents": {"cat": {"episodes": [], "arc": [], "growth_history": history()}}}
    (story / "state").mkdir(parents=True, exist_ok=True)
    (story / "state" / "ledger.json").write_text(json.dumps(ledger), encoding="utf-8")


def consolidate_override(first: dict):
    return lambda label: (reply() if label.endswith(".verify") else copy.deepcopy(first)) if label.startswith(LABEL) else None


def saved(sandbox):
    wb, story, _, _ = sandbox
    _, characters = vctx.load_characters(wb)
    return characters["cat"]["personality"]["emergent_traits"], json.loads((story / "state" / "ledger.json").read_text(encoding="utf-8"))


def test_two_observations_make_no_call(sandbox):
    over_guide_world(sandbox, streak=1)
    calls: list = []
    summary = run(sandbox, scripted(calls=calls))  # an unexpected consolidation label would raise
    assert not any(c.startswith("chronicler.consolidate") for c in calls)
    assert summary["validation"]["consolidations"] == []
    traits, ledger = saved(sandbox)
    assert traits == TRAITS and ledger["cap_monitor"]["scopes"][SCOPE]["episodes_without_reduction"] == 2


def test_third_observation_calls_folds_and_keeps_history(sandbox):
    over_guide_world(sandbox, streak=2)
    calls: list = []
    summary = run(sandbox, scripted(calls=calls, override=consolidate_override(reply(FOLD))))
    assert [c for c in calls if c.startswith("chronicler.consolidate")] == [LABEL, LABEL + ".verify"]
    assert summary["mode"] == "applied" and summary["validation"]["passed"] and not summary["contained_failures"]
    assert summary["validation"]["consolidations"] == [
        {"group": SCOPE, "label": LABEL, "outcome": "folded", "count_before": 17, "count_after": 16}]
    traits, ledger = saved(sandbox)
    assert traits == [FOLD["text"], *TRAITS[2:]]
    record = ledger["continuity"]["residents"]["cat"]["growth_history"][-1]
    assert record["operation"] == "consolidate" and record["before"] == TRAITS[:2]
    assert ledger["continuity"]["residents"]["cat"]["growth_history"][:2] == history()  # earlier records kept
    entry = ledger["cap_monitor"]["scopes"][SCOPE]
    assert entry["count"] == 16 and entry["episodes_without_reduction"] == 0
    assert entry["last_consolidation"] == {"episode": 1, "outcome": "folded", "count_before": 17, "count_after": 16}
    assert "`emergent_traits` consolidated (17 -> 16)" in summary["resident_overview"][0]["sheet_changes"]


def test_failed_call_is_contained(sandbox):
    over_guide_world(sandbox, streak=2)
    _, _, ep_dir, _ = sandbox
    summary = run(sandbox, scripted(override=consolidate_override(reply(dict(FOLD, replace=[1, 99])))))
    assert summary["mode"] == "applied" and summary["validation"]["passed"]
    [failure] = summary["contained_failures"]
    assert failure["scope"] == "resident_consolidation" and failure["label"] == LABEL and failure["group"] == SCOPE
    assert failure["errors"][0].startswith('revise, the 1st item you sent (text "You circled the rug and the sill '
                                           'before settling."): replace contains 99, which is not a numbered item.')
    traits, ledger = saved(sandbox)
    assert traits == TRAITS
    entry = ledger["cap_monitor"]["scopes"][SCOPE]
    assert entry["episodes_without_reduction"] == 3 and entry["last_consolidation"]["outcome"] == "failed"
    dossier = (ep_dir / "chronicler" / f"{failure['dossier']}").read_text(encoding="utf-8")
    assert dossier.startswith(f"# Failure dossier: `{LABEL}`") and "- **Outcome:** Contained." in dossier
    assert "Reply field `revise`, verbatim:" in dossier
    assert (ep_dir / "chronicler" / "chronicler-consolidate-resident-cat-emergent_traits-held.json").exists()


def test_new_groups_wait_for_their_own_prompt_rules():
    character = cat([])
    character["body"] = {"form_vocabulary": ["x"] * 26}
    character["world"]["known_places"] = [{"id": "first", "place": "The Dock", "knowledge": [{}] * 3},
                                         {"id": "second", "place": "The Dock", "knowledge": [{}] * 2}]
    characters = {"inkblob": character}
    forms = "resident.inkblob.body.form_vocabulary"
    first_place = "resident.inkblob.known_places.first.knowledge"
    monitor, _ = vcap.track_caps({}, {}, characters, ["inkblob"], 1, warn_after=1, place_knowledge_cap=2)
    assert monitor["scopes"][first_place]["soft_cap"] == 2

    labels = unlabelled()
    def due() -> list[str]:
        return [group.scope for group in vconsol.due_groups(monitor, characters, ["inkblob"], 1, 1, block_text=labels)]

    assert due() == []
    labels["consolidation"]["rules_form_vocabulary"] = "FORMS"
    assert due() == [forms]
    labels["consolidation"]["rules_place_knowledge"] = "KNOWLEDGE"
    assert due() == [forms, first_place]


def test_consolidation_schema_rejects_removing_forms_or_places():
    for invalid in (
        {**reply(), "remove": [{"index": 3, "experiences": FOLD["experiences"]}]},
        reply(dict(FOLD, place="A new place")),
        reply(dict(FOLD, known_places={"revise": [{"replace": [1, 2]}]})),
    ):
        assert vgrowth.validate_schema(invalid, vconsol.schema())
    assert vgrowth.validate_schema(reply(dict(FOLD, replace=[3])), vconsol.schema())


def test_place_fold_requires_matching_kind_and_source():
    character = cat([])
    first = {"id": "heard-one", "description": "A cold floor.", "kind": "heard_of", "heard_from": "octopus",
             "episode_id": EP1}
    second = dict(first, id="heard-two", description="Cold boards.", heard_from="inkblob")
    character["world"]["known_places"] = [{"id": "dock", "place": "The Dock", "knowledge": [first, second]}]
    group = next(group for group in vconsol.resident_groups("cat", character) if group.kind == "place_knowledge")
    fold = vconsol.Consolidation(group=group, character=character, history=[], name="the Cat", episode=1,
                                recent_ids=[], block_text=unlabelled(), template="{group_label}",
                                apply_edits=vchron.apply_numbered_edits, check_story_dates=vchron._check_story_dates)
    assert fold.authorized == {EP1}
    assert "must share the same kind and source" in fold.check(reply(FOLD))[0]
    second.update(kind="visited", heard_from="octopus")
    assert "must share the same kind and source" in fold.check(reply(FOLD))[0]


def test_form_and_place_folds_apply_through_the_chronicler(sandbox, monkeypatch):
    wb, story, _, _ = sandbox
    shared, characters = vctx.load_characters(wb)
    inkblob, cat_sheet = characters["inkblob"], characters["cat"]
    forms = ["A small rounded lantern bell.", "A rounded bell like the lantern.", *[f"Shape {i}." for i in range(25)]]
    inkblob["body"]["form_vocabulary"] = forms
    places = cat_sheet["world"]["known_places"]
    first, second = places[:2]
    first["knowledge"] = [{"id": f"felt-{i}", "kind": "visited", "description": text,
                           "experiences": [{"episode_id": EP1, "experience": f"Touch {i}."}]}
                          for i, text in enumerate(("The planks felt damp.", "The boards felt wet.",
                                                   "A cool breeze came inland.", "The roped post felt rough."))]
    first["spatial_relationships"] = [
        {"id": ident, "kind": "visited", "other_place": second["place"],
         "description": "You followed the way from one place to the next.", "episode_id": ep}
        for ident, ep in (("path-one", "episode-001"), ("path-two", "episode-002"))
    ]
    before = copy.deepcopy(places)
    for rid in ("inkblob", "cat"):
        path = wb / "characters" / f"{rid}.toml"
        path.write_text(vchron.dump_character_toml(characters[rid], shared, path.read_text(encoding="utf-8")),
                        encoding="utf-8")

    settings = config.continuity_settings()
    settings["place_knowledge_soft_cap"] = 2
    monkeypatch.setattr(config, "continuity_settings", lambda: settings)
    labels = vctx.load_block_text()
    labels["consolidation"].update(rules_form_vocabulary="FORMS", rules_place_knowledge="KNOWLEDGE {place}")
    monkeypatch.setattr(vctx, "load_block_text", lambda *args: labels)
    group_scopes = ("resident.inkblob.body.form_vocabulary", f"resident.cat.known_places.{first['id']}.knowledge")
    ledger = vchron.default_ledger()
    ledger["cap_monitor"] = {"scopes": {
        scope: {"last_episode": 0, "count": count, "episodes_over_cap": 2, "episodes_without_reduction": 2}
        for scope, count in zip(group_scopes, (len(forms), len(first["knowledge"])))
    }}
    (story / "state").mkdir(parents=True, exist_ok=True)
    (story / "state" / "ledger.json").write_text(json.dumps(ledger), encoding="utf-8")

    fold_forms = dict(FOLD, text="A small rounded bell like the lantern.")
    fold_knowledge = dict(FOLD, text="The boards felt damp.")
    seen, calls = {}, []

    def consolidate(label):
        if label.startswith("chronicler.consolidate"):
            return reply() if label.endswith(".verify") else reply(fold_forms if "form_vocabulary" in label else fold_knowledge)
        return None

    summary = run(sandbox, scripted(seen=seen, calls=calls, override=consolidate))
    assert summary["validation"]["passed"] and not summary["contained_failures"]
    assert {c["group"] for c in summary["validation"]["consolidations"]} == set(group_scopes)
    knowledge_label = next(label for label in calls if ".place_knowledge." in label)
    assert f"KNOWLEDGE {first['place']}" in seen[knowledge_label][0]["content"]
    assert '"kind": "visited"' in seen[knowledge_label][0]["content"]
    assert len([label for label in calls if label.startswith("chronicler.consolidate")]) == 4

    _, saved_characters = vctx.load_characters(wb)
    assert saved_characters["inkblob"]["body"]["form_vocabulary"] == [fold_forms["text"], *forms[2:]]
    saved_places = saved_characters["cat"]["world"]["known_places"]
    assert [(p["id"], p["place"]) for p in saved_places] == [(p["id"], p["place"]) for p in before]
    assert saved_places[1:] == before[1:]
    combined, *rest = saved_places[0]["knowledge"]
    assert combined == {**before[0]["knowledge"][0], "description": fold_knowledge["text"],
                        "experiences": [*before[0]["knowledge"][0]["experiences"],
                                        *before[0]["knowledge"][1]["experiences"], *fold_knowledge["experiences"]]}
    assert rest == before[0]["knowledge"][2:]
    assert saved_places[0]["spatial_relationships"] == before[0]["spatial_relationships"][:1]
    ledger = json.loads((story / "state" / "ledger.json").read_text(encoding="utf-8"))
    assert ledger["continuity"]["residents"]["inkblob"]["growth_history"][-1]["before"] == forms[:2]
    map_history = ledger["residents"]["cat"]["map_history"]
    assert any(entry.get("parents") == ["felt-0", "felt-1"] for entry in map_history)
    assert any(entry.get("parents") == ["path-one", "path-two"] and entry["episode_ids"] == ["episode-001", "episode-002"]
               for entry in map_history)
    monitor, _ = vcap.track_caps(ledger, ledger, saved_characters, ["cat", "inkblob"], 2, place_knowledge_cap=2)
    assert all(monitor["scopes"][scope]["episodes_without_reduction"] == 1 for scope in group_scopes)


# ---- Drafts §8 G11 in place, verbatim ------------------------------------------------------

def test_g11_prompt_text_is_in_place_verbatim():
    drafts = (ROOT / "docs" / "post-pilot-prompt-drafts.md").read_text(encoding="utf-8")
    section = drafts.split("### G11 — Escalation Consolidation Call", 1)[1].split("\n---\n", 1)[0]
    blocks = re.findall(r"^```(\w*)\n(.*?)\n```$", section, flags=re.M | re.S)
    assert [lang for lang, _ in blocks] == ["markdown", "toml"]
    prompt = (ROOT / "prompts" / "roles" / "chronicler-consolidate.md").read_text(encoding="utf-8")
    assert prompt.strip() == blocks[0][1].strip()
    block_text = (ROOT / "prompts" / "block-text.toml").read_text(encoding="utf-8")
    chronicler = block_text.split("[chronicler]\n", 1)[1].split("\n[", 1)[0].splitlines()
    for line in blocks[1][1].splitlines():
        assert line in chronicler
    labels = vctx.load_block_text()["chronicler"]
    assert labels["consolidate_voice_resident"] == "{name}'s second-person (`you`/`your`) lived perspective in plain, direct words"
    assert labels["consolidate_voice_world"] == "the world chronicler's past-tense, tactile lakeside register"
    # Gemini's section 15.4 wording for the [consolidation] labels is in place verbatim.
    s15 = drafts.split("### 15.4 G11 `[consolidation]` labels", 1)[1]
    toml_block = re.search(r"```toml\n(.*?)\n```", s15, flags=re.S).group(1)
    written = block_text.split("[consolidation]\n", 1)[1].split("\n[", 1)[0].splitlines()
    for line in toml_block.splitlines()[1:]:
        assert line in written
    real = task(block_text=vctx.load_block_text()).messages()
    assert [m["role"] for m in real] == ["system", "user"]
    assert "**the Cat's `emergent_traits`**" in real[0]["content"] and "## Numbered entries to review" in real[0]["content"]

"""Automated tests for tools/venus_narrator.py (Pieces 3, 4 & 7: Narrator, Exchanges, Supporting Cast)."""
import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import venus_context as vctx  # noqa: E402
import venus_memory as vm  # noqa: E402
import venus_narrator as vnarr  # noqa: E402
import venus_night as vn  # noqa: E402


def first_contact_stub(messages):
    chunks = re.findall(r"### (\w+) \([^\n]*\)\nPlace: [^\n]*\nHappening: ([^\n]*)\nStrength: (full|edge)\n", messages[-1]["content"])
    return {"parsed": {"translations": [{"resident": r, "happening": h, "strength": s, "text": f"TRANSLATION_{r.upper()}"} for r, h, s in chunks]}, "raw": {}, "seconds": 0.1}


def test_journal_notes_use_only_residents_own_visible_perceptions_and_exchanges():
    records = [
        {"kind": "perceived", "perspective": "cat", "visible_to": ["cat"], "text": "CAT_CAUGHT"},
        {"kind": "exchange", "perspective": "cat", "visible_to": ["cat"], "text": "CAT_EXCHANGE"},
        {"kind": "perceived", "perspective": "axolotl", "visible_to": ["axolotl"], "text": "AXOLOTL_PRIVATE"},
        {"kind": "journal", "perspective": "cat", "visible_to": ["cat"], "text": "OLD_JOURNAL"},
        {"kind": "perceived", "perspective": "cat", "visible_to": ["axolotl"], "text": "NOT_VISIBLE"},
    ]
    notes = vnarr._journal_episode_notes(records, "cat")
    assert notes == ["CAT_CAUGHT", "CAT_EXCHANGE"]
    prompt = vctx.assemble_context("resident.journal", resident_id="cat", journal_data={"ending_place": "The Study", "episode_notes": notes}).verbatim
    assert "CAT_CAUGHT" in prompt and "CAT_EXCHANGE" in prompt
    assert "AXOLOTL_PRIVATE" not in prompt and "NOT_VISIBLE" not in prompt


def test_narrator_system_assembles_cast_dossier_and_withholds_host_pc_meta():
    div = vn.sample_divination()
    prompt = vctx.assemble_context(
        "narrator.system",
        active_residents=["cat", "octopus", "inkblob", "anglerfish"],
        divination=div,
    )
    text = prompt.verbatim
    # Includes shared opening, craft guardrails, full dice & communication rules, and cast dossier
    assert "## Your part: the narrator" in text
    assert "## How the dice work" in text
    assert "## Active cast this episode" in text
    assert "### The Cat (`cat`)" in text
    assert "### The Anglerfish (`anglerfish`)" in text
    assert "Form vocabulary:" in text
    assert "Known places (spatial horizon):" in text
    assert "closeness=+2" in text
    # Never includes host-PC / meta sections or diviner-only instructions
    assert "Host-PC Echo" not in text
    assert "Showrunner Passes" not in text
    assert "The Diviner's Job" not in text
    assert "{" not in text  # no unfilled placeholders


@pytest.mark.parametrize("mode", ["multinatural", "situated_knowledge"])
def test_full_episode_with_mock_caller_runs_supporting_cast_exchanges_holding_and_journals(tmp_path, monkeypatch, mode):
    monkeypatch.setattr(vnarr.config, "perspective_mode", lambda: mode)
    calls: list[str] = []
    view_holder = {}
    prompts_by_label: dict[str, str] = {}
    systems_by_label: dict[str, str] = {}
    original_assemble = vctx.assemble_context

    def assemble_with_private_system_marker(context_name, **kwargs):
        assembled = original_assemble(context_name, **kwargs)
        if context_name == "resident.system":
            assembled.verbatim += f"\nSYSTEM_ONLY_PRIVATE_{kwargs['resident_id'].upper()}"
        return assembled

    monkeypatch.setattr(vctx, "assemble_context", assemble_with_private_system_marker)
    story = tmp_path / "story"
    (story / "memories").mkdir(parents=True)
    (story / "state").mkdir(parents=True)
    worldbuilding = vnarr.config.story_paths()["worldbuilding"]
    places = vctx.load_places(worldbuilding)
    destination = places["The Study"]["neighbours"][0]
    ledger = vnarr.vchron.default_ledger()
    ledger["world_state"]["world_entries"] = [{"id": "we-001", "text": "NEW_PLACE_MARKER", "where": [{"type": "place", "id": destination}]}]
    (story / "state" / "ledger.json").write_text(json.dumps(ledger), encoding="utf-8")
    cat_state = story / "state" / "cat.md"
    old_state = ("### Earlier in your story\n\nRemembered history.\n\n"
                 "### Unfinished pulls on your mind\n\nLEGACY_PRIVATE_PULL\n\n"
                 "### Your recent journals\n\nA journal.\n")
    cat_state.write_text(old_state, encoding="utf-8")
    memories = [
        vm.journal_record(1, r, {"entry": f"{r.upper()}_OLD_PRIVATE", "what_lingers": ""}, place="The Study")
        for r in ("cat", "octopus")
    ]
    (story / "memories" / "episode-001.jsonl").write_text("\n".join(json.dumps(m) for m in memories), encoding="utf-8")
    monkeypatch.setattr(vnarr.config, "memory_settings", lambda: {"mode": "recent", "recent_count": 3})

    def mock_caller(label: str, messages: list[dict], schema: dict) -> dict:
        calls.append(label)
        prompts_by_label[label] = messages[-1]["content"]
        systems_by_label[label] = messages[0]["content"]
        if label == "continuity_check.narrator":
            return {"parsed": {"candidates": [{"round": 1, "resident": "world", "outcome_passage": "CHECK_PRIVATE_MARKER", "established": "CHECK_PRIVATE_MARKER", "reason": "CHECK_PRIVATE_MARKER"}]}, "raw": {}, "seconds": 0}
        if label.startswith("narrator.first_contact"):
            return first_contact_stub(messages)
        if label.startswith("narrator.navigation.opening."):
            resident = label.rsplit(".", 1)[-1]
            place = "The Deep" if resident == "anglerfish" else ("The Water's Surface" if resident == "jellyfish" else "The Study")
            return {"parsed": {"resolved_place": place, "reason": "The intention leads here."}, "raw": {}, "seconds": 0.1}
        if label.endswith(".opening"):
            assert "enum" not in schema["properties"]["where_i_go"]
            chosen = "The Study"
            return {"parsed": {"where_i_go": chosen, "my_opening": f"I settle quietly in {chosen}."}, "raw": {}, "seconds": 0.1}
        if ".round" in label:
            min_n = schema["properties"]["notices"].get("minItems", 0)
            notices = [{"notice": i + 1, "how_i_read_it": "Something faint stirred near the glass.", "why": "My ears pricked."} for i in range(min_n)]
            return {
                "parsed": {
                    "notices": notices,
                    "what_i_do": "I turn toward the others and tap softly near the strange ripple.",
                    "move_to": None,
                    "meanwhile": "Watching quietly.",
                },
                "raw": {},
                "seconds": 0.1,
            }
        if label.startswith("narrator.judge"):
            res_list = schema["properties"]["action_judgments"]["items"]["properties"]["resident"]["enum"]
            exchanges = []
            if {"cat", "octopus", "inkblob"} <= set(res_list) and label.endswith(".r1"):
                exchanges = [{
                    "participants": ["cat", "octopus", "inkblob"],
                    "place": "The Study",
                    "focus": "the strange ripple on the glass",
                    "why": "All three housemates turned toward the ripple and one another",
                }]
            return {
                "parsed": {
                    "action_judgments": [
                        {
                            "resident": r,
                            "needs_roll": (r == "cat"),
                            "stat": "nimbleness" if r == "cat" else None,
                            "difficulty": "ordinary" if r == "cat" else None,
                            "applies": ["leaping"] if r == "cat" else [],
                            "toward": None,
                            "what": "hopping onto the sill" if r == "cat" else "watching quietly",
                        }
                        for r in res_list
                    ],
                    "holding_checks": [
                        {"resident": "cat", "applies": ["being startled (you startle easily)"], "touched": "being startled", "what": "sudden glass tap"}
                    ] if label.endswith(".r1") else [],
                    "exchanges": exchanges,
                    "contests": [],
                    "keen_on": [],
                },
                "raw": {},
                "seconds": 0.1,
            }
        if label.startswith("narrator.exchange"):
            return {
                "parsed": {
                    "what_they_did": "They tapped the floorboards gently and glanced toward the glass.",
                    "how_it_landed": "Warm and unhurried.",
                    "triggers_holding": False,
                    "holding_touched": None,
                },
                "raw": {},
                "seconds": 0.1,
            }
        if ".exchange." in label:
            # Beat 1 (Octopus) stays in; Beat 2 (Inkblob) pulls away; Beat 3 (Cat) pulls away
            pull = label.endswith(".b2") or label.endswith(".b3")
            return {
                "parsed": {
                    "how_i_read_it": "They seem curious and calm.",
                    "what_i_do": f"I answer from {label.split('.')[0]} with a slow gesture.",
                    "pulling_away": pull,
                },
                "raw": {},
                "seconds": 0.1,
            }
        if label.startswith("narrator.resolve"):
            res_list = schema["properties"]["outcomes"]["items"]["properties"]["resident"]["enum"]
            views = []
            if mode == "multinatural" and label.endswith(".r1"):
                props = schema["properties"]["resident_happening_views"]["items"]["properties"]
                eligible = props["resident"].get("enum", [])
                if eligible:
                    view_holder["resident"] = eligible[0]
                    view_holder["happening"] = props["happening"]["enum"][0]
                    views = [{"resident": eligible[0], "happening": view_holder["happening"], "status": "continue", "experience": "PRIVATE_VIEW_MARKER", "what_remains_open": "What remains?"}]
                    views += [views[0].copy(), {**views[0], "resident": "unknown"}, {**views[0], "happening": "unknown"}, {**views[0], "experience": None}]
            return {
                "parsed": {
                    "resident_happening_views": views,
                    "outcomes": [
                        {
                            "resident": r,
                            "new_place": destination if r == "cat" else ("The Deep" if r == "anglerfish" else ("The Water's Surface" if r == "jellyfish" else "The Study")),
                            "outcome": "You settled back as the quiet moment held steady.",
                            "holding_reaction": None,
                            "visible_activity": "Resting attentively.",
                            "conditions_add": ([{"name": "steadied", "frame": "You feel steadier.", "good_at": "trying again", "poor_at": "rushing", "future_episodes": 2}] if r == "cat" and label.endswith(".r1") else []),
                            "conditions_clear": (["condition-cat-002-01-01"] if r == "cat" and label.endswith(".r2") else []),
                        }
                        for r in res_list
                    ],
                    "happening_updates": [{"name": vn.sample_divination()["happenings"][0]["name"], "still_active": True, "sensed_by_place": []}],
                    "room_events": [
                        {"place": "The Study", "event": "The Octopus flashed pale lavender for an instant before settling back to twilight rose."}
                    ],
                    "scene_summary": "A quiet hush lingered over the house and water.",
                    "episode_settled": label.endswith(".r2"),
                    "settled_reason": "Settled after round 2." if label.endswith(".r2") else "Still unfolding.",
                },
                "raw": {},
                "seconds": 0.1,
            }
        if label.endswith(".journal"):
            reply = {
                "entry": "A quiet episode by the glass.",
                "thoughts_on_others": [{"who": "The Octopus", "impression": "Steady company."}],
                "what_lingers": "The faint rose shimmer on the water.",
            }
            if "deep_signal" in schema["properties"]:
                reply["deep_signal"] = "Three slow cyan-teal pulses asking what hangs above."
            return {"parsed": reply, "raw": {}, "seconds": 0.1}
        raise AssertionError(f"Unexpected caller label: {label}")

    out_dir = tmp_path / "ep001"
    ep = vnarr.run_episode(
        divination=vn.sample_divination(),
        source_label="sample",
        episode_num=2,
        seed=7,
        min_rounds=2,
        max_rounds=3,
        no_embed=True,
        caller=mock_caller,
        out_dir=out_dir,
        story_dir=story,
        verbose=False,
    )

    assert len(ep["rounds"]) == 2
    _, characters = vctx.load_characters(worldbuilding)
    for rnd in ep["rounds"]:
        for kind in ("judge", "resolve"):
            saved_input = (out_dir / f"narrator-{kind}-r{rnd['round']}-input.txt").read_text(encoding="utf-8")
            assert saved_input.startswith("===== system =====\n")
            assert prompts_by_label[f"narrator.{kind}.r{rnd['round']}"] in saved_input
        established = rnd["established_by_resident"]
        assert established["cat"]["memories"] == ["CAT_OLD_PRIVATE"]
        assert established["cat"]["knowledge"] == characters["cat"]["world"]["knowledge"]
        assert established["octopus"]["memories"] == ["OCTOPUS_OLD_PRIVATE"]
        assert established["octopus"]["knowledge"] == characters["octopus"]["world"]["knowledge"]
        assert "CAT_OLD_PRIVATE" in prompts_by_label[f"narrator.resolve.r{rnd['round']}"]
    assert "NEW_PLACE_MARKER" not in prompts_by_label["narrator.resolve.r1"]
    assert "NEW_PLACE_MARKER" in prompts_by_label["narrator.resolve.r2"]
    assert ep["rounds"][0]["scene_world_entries"]["ids"] == []
    assert ep["rounds"][1]["scene_world_entries"] == {"ids": ["we-001"], "text": f"NEW_PLACE_MARKER ({destination})"}
    saved_rounds = json.loads((out_dir / "episode.json").read_text(encoding="utf-8"))["rounds"]
    for saved_round, rnd in zip(saved_rounds, ep["rounds"]):
        assert saved_round["established_by_resident"] == rnd["established_by_resident"]
        assert saved_round["scene_world_entries"] == rnd["scene_world_entries"]
    assert all("CAT_OLD_PRIVATE" not in text for label, text in prompts_by_label.items() if label.startswith("octopus."))
    assert not ep["first_contact_fallbacks"]
    for rnd in ep["rounds"]:
        number = rnd["round"]
        caught = any(rnd["notices"].values())
        assert calls.count(f"narrator.first_contact.r{number}") == int(caught)
        if caught:
            for suffix in ("input.txt", "reply.txt", "timing.json"):
                assert (out_dir / f"narrator-first-contact-r{number}-{suffix}").exists()
            assert "CAT_OLD_PRIVATE" not in prompts_by_label[f"narrator.first_contact.r{number}"]
            assert "OCTOPUS_OLD_PRIVATE" not in prompts_by_label[f"narrator.first_contact.r{number}"]
        for rid, notices in rnd["notices"].items():
            for notice in notices:
                assert notice["source_text"] and notice["text"] == f"TRANSLATION_{rid.upper()}"
                assert notice["text"] in prompts_by_label[f"{rid}.round{number}"]
                for other in rnd["notices"]:
                    if other != rid:
                        assert f"TRANSLATION_{other.upper()}" not in prompts_by_label[f"{rid}.round{number}"]
    assert ep["perspective_mode"] == mode
    ids = {h["name"]: h["id"] for h in ep["happenings"]}
    assert list(ids.values()) == [f"episode-002/happening-{i}" for i in range(1, len(ids) + 1)]
    for rnd in ep["rounds"]:
        assert rnd["happening_turn_ids"] == {name: ids[name] for name in rnd["happening_turns"]}
        assert all(update["happening_id"] == ids[update["name"]] for update in rnd["resolved"]["happening_updates"])
        for group in (rnd["catching"], rnd["notices"]):
            for entries in group.values():
                assert all(item["happening_id"] == ids[item["happening"]] for item in entries)
    memories = [json.loads(line) for line in (out_dir / "memory-records.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    for memory in (item for item in memories if item["kind"] == "perceived"):
        assert memory["happening_id"] == ids[memory["source"]]
        assert memory["happening_id"] in memory["tags"]
        assert memory["source_text"]
        assert f"TRANSLATION_{memory['perspective'].upper()}" in memory["text"]
    seed = (vnarr.config.story_paths()["worldbuilding"] / "seed.md").read_text(encoding="utf-8")
    world_slice = vnarr.vchron.build_world_chronicler_slice(ep, vn.sample_divination(), vctx.extract_cast_entries(seed), set(vctx.seed_places_list(seed)), {})
    if mode == "multinatural":
        assert view_holder
        assert len(ep["rounds"][0]["rejected_happening_views"]) == 4
        holder = view_holder["resident"]
        assert ep["rounds"][0]["resident_happening_views"] == ep["rounds"][1]["resident_happening_views"] == ep["resident_happening_views"]
        assert "PRIVATE_VIEW_MARKER" in prompts_by_label[f"{holder}.round2"]
        assert "PRIVATE_VIEW_MARKER" in prompts_by_label[f"{holder}.journal"]
        assert "PRIVATE_VIEW_MARKER" in json.dumps(ep["rounds"][1]["established_by_resident"][holder]["views"])
        assert all("PRIVATE_VIEW_MARKER" not in text for label, text in prompts_by_label.items() if any(label.startswith(r + ".") for r in ep["active_residents"] if r != holder))
        continuing = [m for m in memories if m["kind"] == "continuing"]
        assert len(continuing) == 1 and continuing[0]["visible_to"] == [holder]
        assert continuing[0]["happening_id"] in continuing[0]["tags"]
        assert vctx.slug(view_holder["happening"]) in continuing[0]["tags"]
        resident_slice = vnarr.vchron.build_resident_chronicler_slice(ep, holder, characters, vctx.extract_cast_entries(seed), {}, valid_places=set(vctx.seed_places_list(seed)))
        details = vnarr.vchron._source_for_history(resident_slice, world=False)
        assert "PRIVATE_VIEW_MARKER" in json.dumps(details["resident_happening_views"])
        assert "PRIVATE_VIEW_MARKER" in vnarr.vchron._resident_episode_context(resident_slice)
    else:
        assert "resident_happening_views" not in ep and all("resident_happening_views" not in r for r in ep["rounds"])
    assert "PRIVATE_VIEW_MARKER" not in json.dumps([r["resolved"]["room_events"] for r in ep["rounds"]])
    assert calls.count("continuity_check.narrator") == 1
    assert "CHECK_PRIVATE_MARKER" in json.dumps(ep["continuity_checks"])
    assert "CHECK_PRIVATE_MARKER" not in json.dumps(world_slice)
    story_slice = vnarr.vchron.build_story_chronicler_slice(ep, vn.sample_divination(), vctx.extract_cast_entries(seed), set(vctx.seed_places_list(seed)))
    assert "CHECK_PRIVATE_MARKER" not in json.dumps(story_slice)
    assert "CHECK_PRIVATE_MARKER" not in vctx.assemble_context("diviner.system", story_dir=story, perspective_mode=mode).verbatim
    assert all("CHECK_PRIVATE_MARKER" not in text for label, text in prompts_by_label.items() if label != "continuity_check.narrator")
    assert "PRIVATE_VIEW_MARKER" not in json.dumps(world_slice)
    assert "TRANSLATION_" not in json.dumps(world_slice)
    assert "CAT_OLD_PRIVATE" not in json.dumps(world_slice)
    for context in ("chronicler.record.world", "chronicler.growth.world"):
        rendered = vctx.assemble_context(context, story_dir=story, chronicler_data={"episode_slice": world_slice}).verbatim
        assert "PRIVATE_VIEW_MARKER" not in rendered
        assert "TRANSLATION_" not in rendered
        assert "CAT_OLD_PRIVATE" not in rendered
    assert "CAT_OLD_PRIVATE" not in vctx.assemble_context("diviner.system", story_dir=story, handle="Tester").verbatim
    assert all(h["happening_id"] == ids[h["name"]] for h in world_slice["divination"]["happenings"])
    assert "CAT_OLD_PRIVATE" in prompts_by_label["cat.opening"]
    assert [m["text"] for m in ep["residents"]["cat"]["recalled_memories"]] == ["CAT_OLD_PRIVATE"]
    assert [m["text"] for m in ep["residents"]["octopus"]["recalled_memories"]] == ["OCTOPUS_OLD_PRIVATE"]
    assert json.loads((out_dir / "episode.json").read_text(encoding="utf-8"))["residents"]["cat"]["recalled_memories"] == ep["residents"]["cat"]["recalled_memories"]
    # Each chronological resident record contains the exact input that resident
    # received, rather than a deduplicated, episode-wide account of recall.
    cat_turns = ep["residents"]["cat"]["resident_episode_transcript"]
    cat_opening = next(t for t in cat_turns if t["turn_id"] == "opening")
    cat_rounds = [t for t in cat_turns if t["kind"] == "round"]
    assert cat_opening["input"] == prompts_by_label["cat.opening"]
    assert cat_opening["system_input"] == systems_by_label["cat.opening"]
    assert list(cat_opening).index("system_input") < list(cat_opening).index("input") < list(cat_opening).index("response")
    assert "SYSTEM_ONLY_PRIVATE_CAT" in cat_opening["system_input"]
    assert "Remembered history." in cat_opening["system_input"]
    assert "LEGACY_PRIVATE_PULL" not in cat_opening["system_input"]
    assert cat_state.read_text(encoding="utf-8") == old_state
    assert "SYSTEM_ONLY_PRIVATE_OCTOPUS" not in json.dumps(cat_turns)
    assert cat_rounds[0]["input"] == prompts_by_label["cat.round1"]
    assert cat_rounds[0]["notices"] == ep["rounds"][0]["notices"]["cat"]
    assert cat_opening["memories_presented"][0]["text"] == "CAT_OLD_PRIVATE"
    assert cat_rounds[0]["memories_presented"][0]["text"] == "CAT_OLD_PRIVATE"
    assert cat_opening["response"] == ep["residents"]["cat"]["opening"]
    assert cat_turns[-1]["response"] == ep["residents"]["cat"]["journal"]
    assert "OCTOPUS_OLD_PRIVATE" not in json.dumps(cat_turns)
    octopus_turns = ep["residents"]["octopus"]["resident_episode_transcript"]
    assert octopus_turns[0]["system_input"] == systems_by_label["octopus.opening"]
    assert "SYSTEM_ONLY_PRIVATE_OCTOPUS" in octopus_turns[0]["system_input"]
    assert "SYSTEM_ONLY_PRIVATE_CAT" not in json.dumps(octopus_turns)
    octopus_exchange = next(t for t in octopus_turns if t["turn_id"] == "exchange-ex1-beat-1")
    assert octopus_exchange["input"] == prompts_by_label["octopus.exchange.ex1.b1"]
    assert octopus_exchange["memories_presented"][0]["text"] == "OCTOPUS_OLD_PRIVATE"
    assert "CAT_OLD_PRIVATE" not in json.dumps(octopus_turns)
    saved = json.loads((out_dir / "episode.json").read_text(encoding="utf-8"))
    assert saved["residents"]["octopus"]["resident_episode_transcript"] == octopus_turns
    for resident in ("cat", "octopus", "inkblob"):
        turns = ep["residents"][resident]["resident_episode_transcript"]
        assert turns[0]["kind"] == "opening" and turns[-1]["kind"] == "journal"
        round_one = next(i for i, turn in enumerate(turns) if turn["turn_id"] == "round-1")
        outcome_one = next(i for i, turn in enumerate(turns) if turn["turn_id"] == "round-1-outcome")
        assert round_one < outcome_one
        for i, turn in enumerate(turns):
            if turn["kind"] == "exchange" and "ex1" in turn["turn_id"]:
                assert round_one < i < outcome_one
    assert ep["rounds"][0]["exchanges"]  # 3-resident Study exchange ran on round 1
    ex0 = ep["rounds"][0]["exchanges"][0]
    assert ex0["participants"] == ["cat", "octopus", "inkblob"]
    assert ex0["focus"] == "the strange ripple on the glass"
    assert len(ex0["beats"]) == 3  # b1: cat->octopus, b2: octopus->inkblob (pulls away), b3: octopus->cat (pulls away)

    # Verify room_events reached Round 2 AND final-round outcomes + room_events reached 5-journal
    assert "flashed pale lavender" in prompts_by_label["octopus.round2"]
    assert "You feel steadier." in prompts_by_label["cat.round2"]
    assert "trying again" in prompts_by_label["cat.round2"] and "rushing" in prompts_by_label["cat.round2"]
    assert ep["residents"]["cat"]["condition_carryover"] == []
    assert "flashed pale lavender" in prompts_by_label["octopus.journal"]
    assert "You settled back as the quiet moment held steady." in prompts_by_label["cat.journal"]
    assert "What you are both (or all) looking at together" in prompts_by_label["octopus.exchange.ex1.b1"]
    assert "Also part of this moment here" in prompts_by_label["octopus.exchange.ex1.b1"]

    # Verify transcript includes Grouped Roll Summary Audit Tables
    transcript = (out_dir / "EPISODE-TRANSCRIPT.md").read_text(encoding="utf-8")
    assert "## Roll Summary (Audit Tables)" in transcript
    assert "### Setup Rolls" in transcript
    assert "### Catching Rolls (Perception)" in transcript
    assert "### Attempting, Holding & Communication Rolls" in transcript
    assert "### Happening Turns" in transcript
    supporting = next(r for r in ep["active_residents"] if r not in ep["opening_order"])
    info = ep["residents"][supporting]
    original = info["opening"]["where_i_go"]
    info["opening_resolved_place"] = "Canonical place"
    info["opening"]["where_i_go"] = "A personal description of the place"
    rendered = vnarr.render_transcript(ep, vn.sample_divination())
    assert f"(`{supporting}.opening`) — `{info['starting_mood']}` → **Canonical place**" in rendered
    assert "Supporting resident's opening resolved to **Canonical place**" in rendered
    assert '"where_i_go": "A personal description of the place"' in rendered
    info["opening"]["where_i_go"] = original
    assert (out_dir / "narrator-system.md").exists()
    assert (out_dir / "dice-rolls.json").exists()
    assert (out_dir / "memory-records.jsonl").exists()

    # Validate every generated memory record passes venus_memory schema + strict single-resident visibility
    mem_lines = [json.loads(l) for l in (out_dir / "memory-records.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    assert mem_lines
    kinds = {r["kind"] for r in mem_lines}
    assert {"journal", "exchange", "perceived"} <= kinds
    for r in mem_lines:
        vm.validate_record(r)
        assert r["visible_to"] == [r["perspective"]]
        if r["kind"] == "exchange":
            # Ensure no duplicate "I responded:" repetition bug, and listener's own reading is stored
            assert r["text"].count("I responded: I answer from") <= 1
            assert set(r["characters"]) == {"cat", "octopus", "inkblob"}
            assert "How I took it:" in r["text"]
        if r["kind"] == "perceived":
            # In-character perceived memories never leak "(edge)"/"(full)" and include reading + emotional reaction
            assert "(edge)" not in r["text"]
            assert "(full)" not in r["text"]
            assert "How I made sense of it:" in r["text"]
            assert "How it felt:" in r["text"]

    calls.clear()
    quiet = vn.sample_divination()
    for happening in quiet["happenings"]:
        happening["how_it_can_be_sensed"] = []
    no_catches = vnarr.run_episode(divination=quiet, source_label="sample", episode_num=2, seed=7,
        min_rounds=2, max_rounds=2, no_embed=True, caller=mock_caller, story_dir=story, verbose=False)
    assert not any(label.startswith("narrator.first_contact") for label in calls)
    assert all(not any(rnd["notices"].values()) for rnd in no_catches["rounds"])

    if mode == "multinatural":
        # Persist the first episode's private continuing memory, then switch modes.
        record = next(m for m in mem_lines if m["kind"] == "continuing")
        (story / "memories" / "episode-002.jsonl").write_text(json.dumps(record) + "\n", encoding="utf-8")
        ledger["continuity"] = {"world": {"episodes": []}, "residents": {}}
        ledger["continuity"]["world"]["episodes"] = [{"id": "episode-002", "episode": 2, "perspective_mode": "multinatural"}]
        (story / "state" / "ledger.json").write_text(json.dumps(ledger), encoding="utf-8")
        mode = "situated_knowledge"
        monkeypatch.setattr(vnarr.config, "memory_settings", lambda: {"mode": "both", "recent_count": 3})
        recalled = vm.recall(vm.load_memory_store(story), resident_id=record["perspective"], mode="search", query_text=record["text"], min_score=0)
        assert record["id"] in [m.record["id"] for m in recalled.memories]
        other = next(r for r in ep["active_residents"] if r != record["perspective"])
        assert record["id"] not in [m.record["id"] for m in vm.recall(vm.load_memory_store(story), resident_id=other, mode="search", query_text=record["text"], min_score=0).memories]
        switched = vnarr.run_episode(divination=quiet, source_label="sample", episode_num=2, seed=7, min_rounds=2, max_rounds=2, no_embed=True, caller=mock_caller, story_dir=story, verbose=False, confirm_mode_change=True)
        assert switched["perspective_mode"] == "situated_knowledge"
        assert "resident_happening_views" not in switched
        assert all("resident_happening_views" not in r and all("views" not in e for e in r["established_by_resident"].values()) for r in switched["rounds"])
        assert "resident_happening_views" not in prompts_by_label["narrator.resolve.r1"]
        assert vm.load_memory_store(story)[-1] == record


@pytest.mark.parametrize("failure", ["missing", "extra", "strength", "duplicate", "empty"])
def test_first_contact_retries_and_records_fallback(tmp_path, failure):
    catch = {"resident": "cat", "place": "The Study", "happening": "A ripple", "strength": "full", "text": "SOURCE_FIXTURE"}
    good = {"resident": "cat", "happening": "A ripple", "strength": "full", "text": "translated"}
    rows = {"missing": [], "extra": [good, {**good, "happening": "other"}],
            "strength": [{**good, "strength": "edge"}], "duplicate": [good, good],
            "empty": [{**good, "text": "  "}]}[failure]
    calls = []
    def caller(label, messages, schema):
        calls.append(label)
        return {"parsed": {"translations": rows}, "raw": {}, "seconds": 0.1}
    translations, fallback = vnarr.translate_first_contact([catch], round_num=1, caller=caller,
        system={"role": "system", "content": "system"}, ctx_paths={}, out_dir=tmp_path)
    assert calls == ["narrator.first_contact.r1"] * 2
    assert translations.get(("cat", "A ripple"), catch["text"]) == "SOURCE_FIXTURE"
    assert fallback == [{"round": 1, "resident": "cat", "happening": "A ripple", "strength": "full", "source_text": "SOURCE_FIXTURE"}]
    assert (tmp_path / "narrator-first-contact-r1-retry-reply.txt").exists()


def test_first_contact_inkblob_vocabulary_and_no_private_material():
    catch = {"resident": "inkblob", "place": "The Study", "happening": "A ripple", "strength": "edge", "text": "A faint ripple."}
    _, chars = vctx.load_characters(vnarr.config.story_paths()["worldbuilding"])
    chars["inkblob"]["world"]["knowledge"].append("PRIVATE_MEMORY_MARKER")
    prompt = vctx.assemble_context("narrator.first_contact", characters_override=chars,
        narrator_data={"catches": [catch], "memories": ["SECRET_MEMORY"], "journals": ["SECRET_JOURNAL"]}).verbatim
    assert "How this form moves and senses:" in prompt
    assert chars["inkblob"]["body"]["form_vocabulary"][0] in prompt
    assert all(marker not in prompt for marker in ("PRIVATE_MEMORY_MARKER", "SECRET_MEMORY", "SECRET_JOURNAL"))


def test_first_contact_example_input():
    catch = {"resident": "cat", "place": "The Study", "happening": "A ripple", "strength": "edge", "text": "A faint ripple."}
    _, chars = vctx.load_characters(vnarr.config.story_paths()["worldbuilding"])
    chars["cat"]["body"]["physical_vocabulary"] = ["look: solid near-black coat, pale cream-rose feline eyes", "whiskers"]
    chars["cat"]["stats"]["perception"]["good_at"] = ["faint sounds"]
    chars["cat"]["stats"]["perception"]["poor_at"] = ["distant smells"]
    prompt = vctx.assemble_context("narrator.first_contact", characters_override=chars, narrator_data={"catches": [catch]}).verbatim
    assert """## Catches to translate

### cat (The Cat)
Place: The Study
Happening: A ripple
Strength: edge
Caught text: A faint ripple.
How this body moves and senses:
- whiskers
Senses well:
- faint sounds
Senses poorly:
- distant smells""" in prompt


def test_resolve_schema_blocks_updates_when_nothing_active():
    assert vnarr.resolve_schema(["cat"], ["The Study"], [])["properties"]["happening_updates"].get("maxItems") == 0
    named = vnarr.resolve_schema(["cat"], ["The Study"], ["A ripple"])["properties"]["happening_updates"]
    assert "maxItems" not in named and named["items"]["properties"]["name"]["enum"] == ["A ripple"]


def test_multinatural_resolve_schema_has_no_empty_enums_when_nothing_active():
    schema = vnarr.resolve_schema(["cat"], ["The Study"], [], "multinatural", [])
    views = schema["properties"]["resident_happening_views"]
    assert views["maxItems"] == 0

    def check_enums(value):
        if isinstance(value, dict):
            assert value.get("enum") != []
            for child in value.values():
                check_enums(child)
        elif isinstance(value, list):
            for child in value:
                check_enums(child)

    check_enums(schema)
    assert views["items"]["properties"]["resident"] == {"type": "string"}
    named = vnarr.resolve_schema(["cat"], ["The Study"], ["Ripple"], "multinatural", ["cat"])
    assert named["properties"]["resident_happening_views"]["items"]["properties"]["resident"]["enum"] == ["cat"]


def test_continuing_view_deltas_reject_slips_and_preserve_omissions():
    happenings = [{"name": "Ripple", "id": "episode-002/happening-1"}]
    encountered = {("cat", happenings[0]["id"])}
    views = {}
    item = {"resident": "cat", "happening": "Ripple", "status": "continue", "experience": "You feel a ripple.", "what_remains_open": None}
    accepted, rejected = vnarr._apply_happening_views([item, item, {**item, "resident": "ghost"}, {**item, "resident": "octopus"}, {**item, "happening": "Gone"}, {**item, "experience": "  "}, {**item, "status": "end", "experience": "wrong"}, {**item, "status": "end", "experience": None, "what_remains_open": "wrong"}, {**item, "status": "unknown"}, None], views, ["cat", "octopus"], happenings, encountered)
    assert len(accepted) == 1 and len(rejected) == 9
    for bad in [
        {**item, "resident": "ghost"}, {**item, "resident": "octopus"},
        {**item, "happening": "Gone"}, {**item, "experience": "  "},
        {**item, "status": "end", "experience": "wrong"},
        {**item, "status": "end", "experience": None, "what_remains_open": "wrong"},
        {**item, "status": "unknown"},
    ]:
        untouched = {}
        assert vnarr._apply_happening_views([bad], untouched, ["cat", "octopus"], happenings, encountered) == ([], [bad])
        assert untouched == {}
    assert vnarr._active_continuing_views_at_contact("octopus", views) == []
    vnarr._apply_happening_views([], views, ["cat"], happenings, encountered)
    assert vnarr._active_continuing_views_at_contact("cat", views)[0]["experience"] == item["experience"]
    ended = {**item, "status": "end", "experience": None}
    assert vnarr._apply_happening_views([ended], views, ["cat"], happenings, encountered)[1] == []
    assert not views


def test_continuing_view_prompt_and_schema_modes():
    from pathlib import Path
    addition = (Path(__file__).resolve().parents[1] / "prompts/shared/narrator-resolve-views-multinatural.md").read_text(encoding="utf-8").strip()
    data = {"round_num": 1, "max_rounds": 2, "residents": {}, "roll_lines": [], "exchange_summaries": [], "happening_turns": {}, "scene_world_entries": {}}
    for mode in ("multinatural", "situated_knowledge"):
        schema = vnarr.resolve_schema(["cat"], ["The Study"], ["Ripple"], mode, ["cat"])
        prompt = vctx.assemble_context("narrator.resolve", perspective_mode=mode, active_residents=["cat"], divination=vn.sample_divination(), narrator_data=data).verbatim
        assert ("resident_happening_views" in schema["properties"]) == (mode == "multinatural")
        assert prompt.count(addition) == (1 if mode == "multinatural" else 0)


def test_first_contact_system_is_minimal_and_identical_across_modes(tmp_path):
    texts = []
    for mode in ("multinatural", "situated_knowledge"):
        contexts = {"story_dir": tmp_path, "perspective_mode": mode, "divination": {"happenings": [{"name": "OTHER_PLACE_SECRET"}]}}
        seen = []
        def call(label, messages, schema):
            seen.append(messages[0]["content"])
            return first_contact_stub(messages)
        catch = {"resident": "cat", "place": "The Study", "happening": "A catch", "strength": "full", "text": "CAUGHT_WORDS"}
        vnarr.translate_first_contact([catch], round_num=1, caller=call, system={"role": "system", "content": "HAPPENING_SECRET"}, ctx_paths=contexts, out_dir=None)
        texts.append(seen[0])
    assert texts[0] == texts[1]
    for forbidden in ("OTHER_PLACE_SECRET", "HAPPENING_SECRET", "## Active cast", "## Where the story stands"):
        assert forbidden not in texts[0]
    assert "## Your part: the narrator" in texts[0]
    for mode in ("multinatural", "situated-knowledge"):
        assert (Path(__file__).resolve().parents[1] / 'prompts' / 'shared' / f'ontology-{mode}.md').read_text(encoding='utf-8').strip() not in texts[0]


def test_private_spans_are_withheld_from_shared_cues():
    private = "the silver lantern hums beneath the old wooden bridge"
    resolved = {"room_events": [{"place": "shore", "event": "THE silver lantern hums, beneath the old wooden bridge!"}, {"place": "shore", "event": "A ripple touches the bank."}], "happening_updates": [{"name": "light", "sensed_by_place": [{"from": "shore", "what": private}, {"from": "dock", "what": "A gentle tapping."}]}]}
    withheld = vnarr._withhold_private_shared_cues(resolved, {"cat": {"memories": [private]}, "octopus": {}}, {}, {})
    assert [x['kind'] for x in withheld] == ['room_event', 'sensed_by_place']
    assert all(x['residents'] == ['cat'] for x in withheld)
    assert resolved['room_events'][0]['event'] == 'A ripple touches the bank.'
    assert resolved['happening_updates'][0]['sensed_by_place'][0]['what'] == 'A gentle tapping.'
    own = {"room_events": [{"event": private}]}
    assert not vnarr._withhold_private_shared_cues(own, {"cat": {"memories": [private]}}, {}, {"cat": {"what_i_do": private}})
    assert own['room_events']


def test_shared_cue_repeating_public_happening_text_is_not_withheld():
    public = "A constellation of small colored lights floating just beneath the surface ripples"
    resolved = {"room_events": [], "happening_updates": [{"name": "Drift", "sensed_by_place": [{"from": "The Water's Surface", "what": public, "edge": "a tapping"}]}]}
    notices = {"jellyfish": [{"text": public, "source_text": public}]}
    withheld = vnarr._withhold_private_shared_cues(resolved, {"jellyfish": {}}, notices, {}, public=[public])
    assert withheld == [] and resolved["happening_updates"][0]["sensed_by_place"]
    private = "you feel the lights are a promise kept by someone long ago in the dark"
    resolved = {"room_events": [{"place": "The Deep", "event": private}], "happening_updates": []}
    withheld = vnarr._withhold_private_shared_cues(resolved, {"jellyfish": {"memories": [private]}}, {}, {}, public=[public])
    assert withheld and resolved["room_events"] == []

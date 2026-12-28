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


def navigation_reply(schema, want):
    """A wander reply in brief 24's shape: `want` when the call lists it, else the first listed place."""
    enum = schema["properties"]["fitting_places"]["items"]["enum"]
    return {"pull": "A quiet drift.", "fitting_places": [want if want in enum else enum[0]], "reason": "It fits."}


def navigation_payload(messages):
    """The JSON the navigation call sends after its lead-in line."""
    return json.loads(messages[-1]["content"].split("\n\n", 1)[1])


def first_contact_stub(messages):
    chunks = re.findall(r"### (\w+) \([^\n]*\)\nPlace: [^\n]*\n(?:Underfoot there: [^\n]*\n)?(?:What reaches there: [^\n]*\n)?Happening: ([^\n]*)\nStrength: (full|edge)\n", messages[-1]["content"])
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
@pytest.mark.parametrize("holding_outcome,written", [("held", True), ("reaction", False), ("reaction", True)])
def test_full_episode_with_mock_caller_runs_supporting_cast_exchanges_holding_and_journals(tmp_path, monkeypatch, mode, holding_outcome, written):
    monkeypatch.setattr(vnarr.config, "perspective_mode", lambda: mode)
    original_hold = vnarr.vdice.Dice.hold

    def hold_with_outcome(self, who, **kwargs):
        roll = original_hold(self, who, **kwargs)
        roll.outcome = holding_outcome
        return roll

    monkeypatch.setattr(vnarr.vdice.Dice, "hold", hold_with_outcome)
    monkeypatch.setattr(vnarr.vmis, "choose", lambda *args, **also: None)   # this night's gestures all come across; misreading has its own tests
    if holding_outcome == "held":  # every watcher engrossed: departure rolls reach the logs and transcript
        monkeypatch.setattr(vnarr, "_engrossed", lambda rules, mood, conditions: True)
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
    ledger["world_state"]["world_entries"] = [{"id": "we-001", "text": "NEW_PLACE_MARKER", "where": [{"type": "place", "id": destination}],
                                               "experiences": [{"episode_id": "episode-001", "experience": "Left there."}]}]
    ledger.setdefault("residents", {}).setdefault("cat", {})["conditions"] = [{
        "id": "condition-cat-carried-01", "name": "CARRIED_COND", "frame": "You still feel it.",
        "good_at": "waiting", "poor_at": "rushing", "future_episodes": 2}]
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
            place = {"anglerfish": "The Deep", "jellyfish": "The Water's Surface", "axolotl": "The Dock"}.get(resident, "The Study")
            return {"parsed": navigation_reply(schema, place), "raw": {}, "seconds": 0.1}
        if label.endswith(".opening"):
            assert "enum" not in schema["properties"]["where_i_go"]
            chosen = "The Study windowsill"
            return {"parsed": {"where_i_go": chosen, "my_opening": f"I settle quietly in {chosen}."}, "raw": {}, "seconds": 0.1}
        if ".round" in label:
            min_n = schema["properties"].get("notices", {}).get("minItems", 0)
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
                remote = next((r for r in ("anglerfish", "jellyfish") if r in res_list), None)
                participants = ["cat", "octopus", "inkblob"]
                exchanges = [{
                    "participants": [remote, *participants] if remote else participants,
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
                    "contests": [{"a": "octopus", "a_stat": "nimbleness", "b": "inkblob", "b_stat": "nimbleness",
                                  "what": "reaching the sill first"}] if exchanges else [],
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
                    "triggers_holding": True,
                    "holding_touched": "a sudden gesture",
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
                            "holding_reaction": ({"reaction": "REACTION_MARKER", "touched": "being startled"} if r == "cat" and label.endswith(".r1") and written else None),
                            "visible_activity": "Resting attentively.",
                            "conditions_add": ([{"name": "steadied", "frame": "You feel steadier.", "good_at": "trying again", "poor_at": "rushing", "future_episodes": 2}] if r == "cat" and label.endswith(".r1") else []),
                            "conditions_clear": (["condition-cat-002-01-01", "condition-cat-carried-01"] if r == "cat" and label.endswith(".r2") else []),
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
        if ".lost_part." in label:   # an arm can come back in any round
            return {"parsed": {"what_i_do": "I curl tighter."}, "raw": {}, "seconds": 0.1}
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
    # D6 Step 1: no origins on record (a world's first night), so nobody is seen leaving anyone:
    # every earlier chooser is recorded as "origin unknown", with no roll and no "headed toward" line.
    saved_residents = json.loads((out_dir / "episode.json").read_text(encoding="utf-8"))["residents"]
    for pos, chooser in enumerate(ep["opening_order"]):
        seen = ep["residents"][chooser]["departures_seen"]
        assert saved_residents[chooser]["departures_seen"] == seen
        assert [d["leaver"] for d in seen] == ep["opening_order"][:pos]
        prompt = prompts_by_label[f"{chooser}.opening"]
        if pos == 0:
            assert "No one else has left yet." in prompt
        for d in seen:
            assert d == {"leaver": d["leaver"], "shown": None, "place": None, "engrossed_roll": None,
                         "reason": "origin unknown", "gesture": None}
        assert "headed toward" not in prompt
    assert all("departures_seen" not in ep["residents"][r] for r in ep["active_residents"] if r not in ep["opening_order"])
    departure_rolls = [r for r in json.loads((out_dir / "dice-rolls.json").read_text(encoding="utf-8"))["rolls"]
                       if (r.get("inputs") or {}).get("departure_of")]
    assert departure_rolls == []
    transcript = (out_dir / "EPISODE-TRANSCRIPT.md").read_text(encoding="utf-8")
    first_round = ep["rounds"][0]
    cat_outcome = next(o for o in first_round["resolved"]["outcomes"] if o["resident"] == "cat")
    assert bool(cat_outcome["holding_reaction"]) == (holding_outcome == "reaction" and written)
    assert bool([x for x in first_round["rejected_outcome_items"] if x.get("reason") == "holding roll held"]) == (holding_outcome == "held" and written)
    assert first_round["missing_holding_reactions"] == ([{"resident": "cat", "touched": "being startled"}] if holding_outcome == "reaction" and not written else [])
    if holding_outcome == "reaction" and written:
        assert "REACTION_MARKER" in prompts_by_label["cat.round2"]
    if holding_outcome == "held":
        assert "REACTION_MARKER" not in prompts_by_label["cat.round2"]
        assert "REACTION_MARKER" not in prompts_by_label["cat.journal"]
        assert "REACTION_MARKER" not in (out_dir / "memory-records.jsonl").read_text(encoding="utf-8")
        assert "REACTION_MARKER" not in json.dumps(ep["residents"]["cat"]["resident_episode_transcript"])
    carried_rejects = [x for x in ep["rounds"][1]["rejected_outcome_items"] if x.get("reason") == "carried in from an earlier episode"]
    assert carried_rejects == [{"resident": "cat", "conditions_clear": ["condition-cat-carried-01"], "reason": "carried in from an earlier episode"}]
    assert "You still feel it." in prompts_by_label["cat.journal"] and "CARRIED_COND" not in prompts_by_label["cat.journal"]
    # C3 mark: the carried-in condition carries `carried_from_earlier_episode`; conditions added tonight do not.
    resolve_r2 = (out_dir / "narrator-resolve-r2-input.txt").read_text(encoding="utf-8")
    cat_conditions_line = next(l for l in resolve_r2.splitlines() if l.startswith("- **`cat`:** ["))
    cat_conditions = json.loads(cat_conditions_line.split(":** ", 1)[1])
    marks = {c["id"]: c.get("carried_from_earlier_episode") for c in cat_conditions}
    assert marks["condition-cat-carried-01"] is True
    assert marks["condition-cat-002-01-01"] is None
    assert "Never list any condition marked `\"carried_from_earlier_episode\": true`" in resolve_r2
    # Each speaker's own dice reach the beat they speak in, as resolve reads them, and nobody else's do.
    resolve_rolls = prompts_by_label["narrator.resolve.r1"].split("### Exact dice outcomes rolled by code\n")[1].split("\n\n")[0].splitlines()
    rolled = [line for line in resolve_rolls if "no roll needed" not in line]
    cat_rolls, contest = [line for line in rolled if "contest (" not in line], [line for line in rolled if "contest (" in line]
    assert len(cat_rolls) == 2 and len(contest) == 1
    cast_names = {r: ep["residents"][r]["name"] for r in ep["active_residents"]}
    for beat in ep["rounds"][0]["exchanges"][0]["beats"]:
        prompt = prompts_by_label[f"narrator.exchange.ex1.b{beat['beat']}"]
        # Only the round's own act, which opens the meeting, was rolled for: no later gesture has a result to be told with.
        opens = beat["beat"] == 1
        expected = (cat_rolls if beat["speaker"] == "cat" else contest) if opens else []
        assert [line for line in rolled if line in prompt] == expected
        assert (f"### {cast_names[beat['speaker']]}'s roll results this round" in prompt) == opens
        assert "## What The Study holds" in prompt and all("\n\n" + line in prompt for line in expected[:1])
    for rnd in (1, 2):
        assert "## What each place holds" in prompts_by_label[f"narrator.resolve.r{rnd}"]
        assert "## What these places hold" not in prompts_by_label[f"narrator.judge.r{rnd}"]
    exchange_prompt = prompts_by_label["octopus.exchange.ex1.b1"]
    assert ("close movement from" in exchange_prompt) == (holding_outcome == "reaction")  # [holding] exchange_reaction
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
    # G2: scene entries carry their age (an empty world sequence places episode-001 as last night).
    assert ep["rounds"][1]["scene_world_entries"] == {"ids": ["we-001"], "text": f"NEW_PLACE_MARKER ({destination}) (last seen last night)"}
    assert "(last seen last night)" in prompts_by_label["narrator.resolve.r2"]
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
    described = set()
    for beat in ((b, ex["id"]) for rnd in ep["rounds"] for ex in rnd["exchanges"] for b in ex["beats"]):
        (b, ex_id), pair = beat, (beat[0]["listener"], beat[0]["speaker"])
        stranger = pair[1] not in (characters[pair[0]].get("relationships") or {}) and pair not in described and not b.get("misread")
        assert ("### A first meeting" in prompts_by_label[f"narrator.exchange.{ex_id}.b{b['beat']}"]) == stranger, pair
        if stranger:
            described.add(pair)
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
    rejected = first_round["rejected_judge_exchanges"]
    if first_round["judgments"]["exchanges"][0]["participants"][0] != "cat":
        [drop] = rejected
        assert drop["kept_participants"] == ex0["participants"]
        assert drop["dropped_participants"] == first_round["judgments"]["exchanges"][0]["participants"][:1]
        assert ep["rejected_judge_exchanges"] == [{"round": 1, **drop}]
    assert saved["rejected_judge_exchanges"] == ep["rejected_judge_exchanges"]
    assert any(item.get("reason") == "restored_place" for item in first_round["rejected_happening_updates"])
    for round_log in ep["rounds"]:
        effects = round_log["happening_turn_effects"]
        for item in round_log["resolved"]["happening_updates"]:
            effect = effects[item["name"]]
            assert [sense["from"] for sense in item["sensed_by_place"]] == effect["places"]
            assert item["still_active"] == effect["still_active"]
    for roll in json.loads((out_dir / "dice-rolls.json").read_text(encoding="utf-8"))["rolls"]:
        if roll["kind"] == "turn" and not roll["inputs"].get("rejected"):
            effect = ep["rounds"][roll["inputs"]["round"] - 1]["happening_turn_effects"][roll["who"]]
            assert (roll["outcome"], roll["inputs"]["target_places"]) == (effect["turn"], effect["target_places"])
    assert ex0["focus"] == "the strange ripple on the glass"
    assert len(ex0["beats"]) == 3  # b1: cat->octopus, b2: octopus->inkblob (pulls away), b3: octopus->cat (pulls away)

    # Verify room_events reached Round 2 AND final-round outcomes + room_events reached 5-journal
    assert "flashed pale lavender" in prompts_by_label["octopus.round2"]
    assert "You feel steadier." in prompts_by_label["cat.round2"]
    assert "trying again" in prompts_by_label["cat.round2"] and "rushing" in prompts_by_label["cat.round2"]
    # The carried condition survives the narrator's attempt to clear it and counts down by one.
    assert [(c["name"], c["future_episodes"]) for c in ep["residents"]["cat"]["condition_carryover"]] == [("CARRIED_COND", 1)]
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
    cat = ep["residents"]["cat"]
    assert f"(`cat.opening`) — `{cat['starting_mood']}` → **The Study**" in transcript
    assert f"Opened `{cat['starting_mood']}` at **The Study**" in transcript
    assert '"where_i_go": "The Study windowsill"' in transcript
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
            if r["perspective"] == "jellyfish":   # a part's own memory, marked so that it returns when that part is awake
                assert " met this: " in r["text"] and "I noticed" not in r["text"] and any(t.startswith("part:") for t in r["tags"])
                continue
            assert "How I made sense of it:" in r["text"]
            assert "How it felt:" in r["text"]

    calls.clear()
    quiet = vn.sample_divination()
    for happening in quiet["happenings"]:
        happening["how_it_can_be_sensed"] = []
    monkeypatch.setattr(vnarr.vvoice, "comes_back", lambda *a, **k: None)   # an arm with hold of something needs the Narrator's senses on any night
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


@pytest.mark.parametrize("second", ["good", "failure", "extra"])
def test_first_contact_keeps_first_translation_and_its_other_answers(second):
    catches = [{"resident": r, "place": "The Study", "happening": h, "strength": "full", "text": h,
                "astray": "body_first"} for r, h in (("cat", "Ripple"), ("octopus", "Tapping"))]
    first = {"resident": "cat", "happening": "Ripple", "strength": "full", "text": "First words. ",
             "first_instant": "First instant.", "how_it_unfolds": "First unfolding.", "hits_all_at_once": "yes"}
    other = {"resident": "octopus", "happening": "Tapping", "strength": "full", "text": "Second words.",
             "first_instant": "Second instant.", "how_it_unfolds": "Second unfolding.", "hits_all_at_once": "no"}
    rows = {"good": [other], "failure": [], "extra": [other, {**first, "text": "Changed."}]}[second]
    replies = iter([{"translations": [first]}, {"translations": rows}])
    calls = []
    def caller(label, messages, schema):
        calls.append((label, messages, schema))
        return {"parsed": next(replies), "raw": {}, "seconds": 0}
    translations, fallback = vnarr.translate_first_contact(catches, round_num=1, caller=caller,
        system={}, ctx_paths={}, out_dir=None, how_it_unfolds=True)
    assert translations[("cat", "Ripple")] == "First words. "
    assert catches[0]["said_first"] == "First instant."
    assert catches[0]["how_it_unfolds"] == "First unfolding." and catches[0]["all_at_once"] is True
    fields = calls[1][2]["properties"]["translations"]["items"]["properties"]
    assert fields["resident"]["enum"] == ["octopus"] and fields["happening"]["enum"] == ["Tapping"]
    assert "Ripple" not in calls[1][1][-1]["content"]
    assert (translations.get(("octopus", "Tapping")) == "Second words.") == (second == "good")
    assert len(fallback) == (0 if second == "good" else 1)


@pytest.mark.parametrize("first", [None, {"translations": [
    {"resident": "cat", "happening": "Ripple", "strength": "full", "text": "Good."},
    {"resident": "unknown", "happening": "Other"}]}])
def test_first_contact_unreadable_or_unknown_asks_for_every_catch(first):
    catches = [{"resident": r, "place": "The Study", "happening": h, "strength": "full", "text": h}
               for r, h in (("cat", "Ripple"), ("octopus", "Tapping"))]
    calls = []
    def caller(label, messages, schema):
        calls.append(schema)
        return {"parsed": first if len(calls) == 1 else None, "raw": {}, "seconds": 0}
    translations, fallback = vnarr.translate_first_contact(catches, round_num=1, caller=caller,
        system={}, ctx_paths={}, out_dir=None)
    assert calls[0] == calls[1] and not translations and len(fallback) == 2


@pytest.mark.parametrize("sensing_only", [True, False])
def test_first_contact_inkblob_vocabulary_and_no_private_material(monkeypatch, sensing_only):
    monkeypatch.setattr(vctx.config, "narrator_settings", lambda: {"first_contact_sensing_only": sensing_only})
    catch = {"resident": "inkblob", "place": "The Study", "happening": "A ripple", "strength": "edge", "text": "A faint ripple."}
    _, chars = vctx.load_characters(vnarr.config.story_paths()["worldbuilding"])
    chars["inkblob"]["world"]["knowledge"].append("PRIVATE_MEMORY_MARKER")
    prompt = vctx.assemble_context("narrator.first_contact", characters_override=chars,
        narrator_data={"catches": [catch], "memories": ["SECRET_MEMORY"], "journals": ["SECRET_JOURNAL"]}).verbatim
    # S2: the Inkblob's form vocabulary is all feeling-shapes, so sensing-only shows only what it senses.
    assert ("How this form moves and senses:" in prompt) is not sensing_only
    assert all((line in prompt) is not sensing_only for line in chars["inkblob"]["body"]["form_vocabulary"])
    assert "Senses well:" in prompt and chars["inkblob"]["stats"]["perception"]["good_at"][0] in prompt
    assert all(marker not in prompt for marker in ("PRIVATE_MEMORY_MARKER", "SECRET_MEMORY", "SECRET_JOURNAL"))


@pytest.mark.parametrize("sensing_only", [True, False])
def test_first_contact_sensing_only_drops_startle_lines_whole(monkeypatch, sensing_only):
    monkeypatch.setattr(vctx.config, "narrator_settings", lambda: {"first_contact_sensing_only": sensing_only})
    _, chars = vctx.load_characters(vnarr.config.story_paths()["worldbuilding"])
    chars["cat"]["body"]["physical_vocabulary"] = [
        "look: COAT", "ears: SENSING_EARS", "posture & startle: STARTLE_LINE", "voice: ALARM_FREE", "STARTLE or Alarm: CAPS_LINE"]
    catch = {"resident": "cat", "place": "The Study", "happening": "A ripple", "strength": "edge", "text": "A faint ripple."}
    assembled = vctx.assemble_context("narrator.first_contact", characters_override=chars, narrator_data={"catches": [catch]})
    prompt = assembled.verbatim
    assert "COAT" not in prompt and "ears: SENSING_EARS" in prompt and "voice: ALARM_FREE" in prompt
    assert ("STARTLE_LINE" in prompt) is not sensing_only and ("CAPS_LINE" in prompt) is not sensing_only
    assert any("withheld from first contact" in w for w in assembled.withheld) is sensing_only


def test_first_contact_sensing_only_on_the_real_sheets():
    _, chars = vctx.load_characters(vnarr.config.story_paths()["worldbuilding"])
    for rid, character in chars.items():
        kind = "form_vocabulary" if rid == "inkblob" else "physical_vocabulary"
        kept, dropped = vctx.first_contact_body_lines(character, kind, True)
        every = [str(i) for i in (character.get("body") or {}).get(kind) or [] if not str(i).lower().startswith("look:")]
        assert sorted(kept + dropped) == sorted(every)  # whole lines, wording untouched
        assert not any(vctx._REACTION_LABEL.search(line.partition(":")[0]) for line in kept)
        if rid == "inkblob":
            assert kept == []


def test_narrator_settings_default_and_validation(monkeypatch):
    monkeypatch.setattr(vnarr.config, "_merged_section", lambda section: {})
    assert vnarr.config.narrator_settings() == {"first_contact_sensing_only": False}
    monkeypatch.setattr(vnarr.config, "_merged_section", lambda section: {"first_contact_sensing_only": "yes"})
    with pytest.raises(ValueError):
        vnarr.config.narrator_settings()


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
Underfoot there: indoors and out of the water, on dry floorboards
What reaches there: the sky through the window, toward the horizon and the water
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


# ---- D6 Step 1: seen departures (C4) ----

def _departure_world():
    worldbuilding = vnarr.config.story_paths()["worldbuilding"]
    _, characters = vctx.load_characters(worldbuilding)
    return vctx.load_places(worldbuilding), characters


def _opening_text(resident_id, leavers, unnoticed=False):
    return vctx.assemble_context(
        "resident.opening", resident_id=resident_id, mood="curious", conditions=[], divination=vn.sample_divination(),
        prior_leavers=leavers, departures_unnoticed=unnoticed, eligible_places=[],
    ).verbatim


def _leaver(rid, origin, place):
    return {"id": rid, "name": f"The {rid.title()}", "origin": origin, "place": place}


def test_departure_from_same_start_shows_the_place_in_the_watchers_words():
    places, characters = _departure_world()
    dice = vnarr.vdice.Dice(seed=1, characters=characters)
    destination = places["The Study"]["neighbours"][0]
    leavers, record = vnarr.seen_departures(dice, places, watcher="cat", watcher_origin="The Study", mood="curious",
                                            conditions=[], earlier=[_leaver("octopus", "The Study", destination)])
    assert leavers == [("The Octopus", destination, "place")]
    assert record == [{"leaver": "octopus", "shown": "place", "place": destination, "engrossed_roll": None}]
    assert dice.log == []
    own_words = vnarr._subjective_place(characters["cat"], destination)
    text = _opening_text("cat", leavers)
    assert "**Before you chose, you noticed:**" in text
    assert f"- The Octopus headed toward {own_words}." in text


def test_departure_two_steps_away_gives_only_the_first_place_on_the_route():
    places, characters = _departure_world()
    dice = vnarr.vdice.Dice(seed=1, characters=characters)
    origin = "The Study"
    first = places[origin]["neighbours"][0]
    far = next(p for p in places[first]["neighbours"] if p != origin and p not in places[origin]["neighbours"])
    assert vnarr.navigation.first_step(places, origin, far) == first
    leavers, record = vnarr.seen_departures(dice, places, watcher="cat", watcher_origin=origin, mood="curious",
                                            conditions=[], earlier=[_leaver("inkblob", origin, far)])
    assert leavers == [("The Inkblob", first, "direction")]
    assert record[0]["shown"] == "direction" and record[0]["place"] == first
    text = _opening_text("cat", leavers)
    assert f"- The Inkblob headed off in the direction of {vnarr._subjective_place(characters['cat'], first)}." in text
    assert far not in text.split("**Before you chose, you noticed:**", 1)[1].split("\n\n", 1)[0]


def test_departure_from_an_unseen_place_is_not_listed():
    places, characters = _departure_world()
    dice = vnarr.vdice.Dice(seed=1, characters=characters)
    watcher_origin = "The Study"
    unseen = next(p for p in places if not p.startswith("_") and p != watcher_origin
                  and p not in places[watcher_origin]["neighbours"])
    leavers, record = vnarr.seen_departures(dice, places, watcher="cat", watcher_origin=watcher_origin, mood="hyperfixated",
                                            conditions=[], earlier=[_leaver("octopus", unseen, watcher_origin)])
    assert leavers == [] and record == [] and dice.log == []
    text = _opening_text("cat", leavers, unnoticed=True)
    assert "Before you chose" not in text and "No one else has left yet" not in text


def test_known_stayer_is_logged_without_a_departure_roll():
    places, characters = _departure_world()
    dice = vnarr.vdice.Dice(seed=1, characters=characters)
    leavers, record = vnarr.seen_departures(dice, places, watcher="cat", watcher_origin="The Study",
                                            mood="hyperfixated", conditions=[],
                                            earlier=[_leaver("octopus", "The Study", "The Study")])
    assert leavers == [] and dice.log == []
    assert record == [{"leaver": "octopus", "shown": None, "place": None, "engrossed_roll": None, "reason": "stayed put"}]


def test_unknown_watcher_origin_counts_as_setting_out_together_and_away_lists_nothing():
    places, characters = _departure_world()
    dice = vnarr.vdice.Dice(seed=1, characters=characters)
    destination = places["The Study"]["neighbours"][0]
    leavers, record = vnarr.seen_departures(dice, places, watcher="cat", watcher_origin=None, mood="curious", conditions=[],
                                            earlier=[_leaver("octopus", "The Study", destination),
                                                     _leaver("inkblob", "The Study", "away")])
    assert leavers == [("The Octopus", destination, "place")]
    assert [d["leaver"] for d in record] == ["octopus"]


@pytest.mark.parametrize("mood", ["curious", "hyperfixated"])
def test_a_leaver_with_no_known_origin_is_logged_like_a_stayer(mood):
    """A world's first night: nobody had a place before, so nobody is seen leaving anyone."""
    places, characters = _departure_world()
    dice = vnarr.vdice.Dice(seed=1, characters=characters)
    for watcher_origin in (None, "The Study"):
        leavers, record = vnarr.seen_departures(dice, places, watcher="cat", watcher_origin=watcher_origin, mood=mood,
                                                conditions=[], earlier=[_leaver("octopus", None, "The Study")])
        assert leavers == [] and dice.log == []
        assert record == [{"leaver": "octopus", "shown": None, "place": None, "engrossed_roll": None,
                           "reason": "origin unknown"}]


@pytest.mark.parametrize("natural,seen", [(1, False), (20, True)])
@pytest.mark.parametrize("engrossed", [dict(mood="hyperfixated", conditions=[]),
                                       dict(mood="curious", conditions=[{"name": "hyperfocused"}])])
def test_engrossed_watcher_notices_a_departure_only_on_a_catching_roll(tmp_path, natural, seen, engrossed):
    places, characters = _departure_world()
    dice = vnarr.vdice.Dice(seed=5, characters=characters)
    dice.d20 = lambda: natural
    destination = places["The Study"]["neighbours"][0]
    leavers, record = vnarr.seen_departures(dice, places, watcher="cat", watcher_origin="The Study",
                                            earlier=[_leaver("octopus", "The Study", destination)], **engrossed)
    assert len(dice.log) == 1
    roll = dice.log[0]
    assert roll["kind"] == "catching" and roll["who"] == "cat" and roll["inputs"]["departure_of"] == "octopus"
    assert (roll["outcome"] != "nothing") == seen
    assert record[0]["engrossed_roll"] == {"seq": roll["seq"], "total": roll["total"], "outcome": roll["outcome"]}
    if seen:
        assert leavers == [("The Octopus", destination, "place")] and record[0]["shown"] == "place"
    else:
        assert leavers == [] and record[0]["shown"] is None
    dice.save(tmp_path / "dice-rolls.json")
    saved = json.loads((tmp_path / "dice-rolls.json").read_text(encoding="utf-8"))
    assert saved["seed"] == 5 and saved["rolls"][0]["inputs"]["departure_of"] == "octopus"


def test_first_chooser_gets_the_no_leavers_line():
    text = _opening_text("cat", [])
    assert "**Before you chose:** No one else has left yet." in text


def test_old_unseen_destination_wording_is_gone():
    root = Path(__file__).resolve().parent.parent
    for folder in ("tools", "prompts"):
        for path in (root / folder).rglob("*"):
            if path.suffix in (".py", ".md", ".toml"):
                assert "beyond your sight" not in path.read_text(encoding="utf-8"), path


# ---- D6: parting gesture, translated once per watcher who saw the leaver go ----

def _known_origin_ledger():
    """Every core housemate starts beside The Study, so each one's move into it is a real departure."""
    places, _ = _departure_world()
    ledger = vnarr.vchron.default_ledger()
    ledger["residents"] = {r: {"last_physical_place": places["The Study"]["neighbours"][0]} for r in ["cat", "octopus", "inkblob"]}
    return ledger


WANDER_WORDS = "past the edge after a cool damp draft"


def _run_parting_episode(tmp_path, monkeypatch, *, gestures, parting_reply, missed_by=None, ledger=None,
                         destinations=None, supporting=False, divination=None):
    """One-round core-only episode with stubbed callers. `gestures` maps resident -> parting_gesture;
    `parting_reply(leaver, watcher)` returns the parsed parting reply; `missed_by` misses every departure.
    A resident in `destinations` wanders (WANDER_WORDS) and the navigation stub names its destination;
    every other resident names The Study, which code matches itself when it is known."""
    monkeypatch.setattr(vnarr.config, "memory_settings", lambda: {"mode": "recent", "recent_count": 3})
    if missed_by:
        original_seen = vnarr.seen_departures

        def seen_with_miss(dice, places, *, watcher, **kwargs):
            leavers, record = original_seen(dice, places, watcher=watcher, **kwargs)
            if watcher == missed_by:
                for d in record:
                    d.update(shown=None, place=None, engrossed_roll={"seq": 0, "total": 1, "outcome": "nothing"})
                leavers = []
            return leavers, record

        monkeypatch.setattr(vnarr, "seen_departures", seen_with_miss)
    story = tmp_path / "story"
    (story / "memories").mkdir(parents=True)
    (story / "state").mkdir(parents=True)
    (story / "state" / "ledger.json").write_text(json.dumps(ledger or _known_origin_ledger()), encoding="utf-8")
    calls: list[str] = []
    prompts: dict[str, str] = {}

    def caller(label, messages, schema):
        calls.append(label)
        prompts[label] = "\n".join(m["content"] for m in messages)
        if label.startswith("continuity_check."):
            return {"parsed": {"candidates": []}, "raw": {}, "seconds": 0}
        if label.startswith("narrator.parting."):
            assert schema == vnarr.exchange_mediation_schema()
            _, _, leaver, watcher = label.split(".")
            return {"parsed": parting_reply(leaver, watcher), "raw": {}, "seconds": 0.1}
        if label.startswith("narrator.first_contact"):
            return first_contact_stub(messages)
        if label.startswith("narrator.navigation.opening."):
            resident = label.rsplit(".", 1)[-1]
            return {"parsed": navigation_reply(schema, (destinations or {}).get(resident, "The Study")),
                    "raw": {}, "seconds": 0.1}
        if label.endswith(".opening"):
            assert schema["properties"]["parting_gesture"] == {"type": ["string", "null"]}
            r = label.split(".")[0]
            where = WANDER_WORDS if r in (destinations or {}) else "The Study"
            return {"parsed": {"where_i_go": where, "my_opening": "I settle in.", "parting_gesture": gestures.get(r)},
                    "raw": {}, "seconds": 0.1}
        if ".round" in label:
            n = schema["properties"].get("notices", {}).get("minItems", 0)
            return {"parsed": {"notices": [{"notice": i + 1, "how_i_read_it": "Faint.", "why": "Ears."} for i in range(n)],
                               "what_i_do": "I sit.", "move_to": None, "meanwhile": "Sitting."}, "raw": {}, "seconds": 0.1}
        if label.startswith("narrator.judge"):
            res_list = schema["properties"]["action_judgments"]["items"]["properties"]["resident"]["enum"]
            return {"parsed": {"action_judgments": [{"resident": r, "needs_roll": False, "stat": None, "difficulty": None,
                                                     "applies": [], "toward": None, "what": "sitting"} for r in res_list],
                               "holding_checks": [], "exchanges": [], "contests": [], "keen_on": []}, "raw": {}, "seconds": 0.1}
        if label.startswith("narrator.resolve"):
            res_list = schema["properties"]["outcomes"]["items"]["properties"]["resident"]["enum"]
            return {"parsed": {"resident_happening_views": [], "outcomes": [
                {"resident": r, "new_place": "The Study", "outcome": "Quiet.", "holding_reaction": None,
                 "visible_activity": "Sitting.", "conditions_add": [], "conditions_clear": []} for r in res_list],
                "happening_updates": [], "room_events": [], "scene_summary": "Quiet.", "episode_settled": True,
                "settled_reason": "Quiet."}, "raw": {}, "seconds": 0.1}
        if label.endswith(".journal"):
            return {"parsed": {"entry": "Quiet.", "thoughts_on_others": [], "what_lingers": "Quiet."}, "raw": {}, "seconds": 0.1}
        if ".lost_part." in label:   # an arm can come back in any round
            return {"parsed": {"what_i_do": "I curl tighter."}, "raw": {}, "seconds": 0.1}
        raise AssertionError(f"Unexpected caller label: {label}")

    out_dir = tmp_path / "ep"
    ep = vnarr.run_episode(divination=vn.sample_divination() if divination is None else divination,
                           source_label="sample", episode_num=2, seed=7,
                           residents_override=None if supporting else ["cat", "octopus", "inkblob"],
                           min_rounds=1, max_rounds=1,
                           no_embed=True, caller=caller, out_dir=out_dir, story_dir=story, verbose=False)
    return ep, calls, prompts, out_dir


def test_all_housemates_stay_and_drawn_in_friend_hears_no_departures(tmp_path, monkeypatch):
    ledger = vnarr.vchron.default_ledger()
    ledger["residents"] = {r: {"last_physical_place": "The Study"} for r in ["cat", "octopus", "inkblob"]}
    original_load = vctx.load_characters

    def load_characters(worldbuilding):
        shared, characters = original_load(worldbuilding)
        characters["axolotl"]["relationships"] = {
            **characters["axolotl"].get("relationships", {}), "cat": {"closeness": 2},
        }
        return shared, characters

    def supporting_cast(*args, drawn_in_out, **kwargs):
        drawn_in_out.add("axolotl")
        return {"axolotl": "The Study"}, []

    monkeypatch.setattr(vctx, "load_characters", load_characters)
    monkeypatch.setattr(vnarr, "roll_supporting_cast", supporting_cast)
    monkeypatch.setattr(vnarr, "_engrossed", lambda *args: True)
    gestures = {r: f"RAW_GESTURE_{r.upper()}" for r in ["cat", "octopus", "inkblob"]}
    ep, calls, prompts, out = _run_parting_episode(
        tmp_path, monkeypatch, ledger=ledger, gestures=gestures, supporting=True,
        parting_reply=lambda *args: pytest.fail("A stayer's gesture reached the caller"),
        divination={"sky_and_weather": "Mist.", "happenings": []},
    )
    assert "axolotl" in ep["active_residents"] and "axolotl.opening" in calls
    assert all("No one else has left yet." in prompts[f"{r}.opening"] for r in ep["active_residents"])
    assert not any("headed toward" in prompts[f"{r}.opening"] for r in ep["active_residents"])
    assert ep["parting_gestures"] == [] and not any("narrator.parting" in c for c in calls)
    assert not any((row.get("inputs") or {}).get("departure_of")
                   for row in json.loads((out / "dice-rolls.json").read_text(encoding="utf-8"))["rolls"])
    for position, resident in enumerate(ep["opening_order"]):
        info = ep["residents"][resident]
        assert info["opening"]["parting_gesture"] == gestures[resident]
        assert [d["reason"] for d in info["departures_seen"]] == ["stayed put"] * position
        assert info["resident_episode_transcript"][0]["response"]["parting_gesture"] is None
    assert all(gesture not in prompt for gesture in gestures.values() for prompt in prompts.values())
    wb = vnarr.config.story_paths()["worldbuilding"]
    _, characters = vctx.load_characters(wb)
    cast = vctx.extract_cast_entries((wb / "seed.md").read_text(encoding="utf-8"))
    chronicler_slice = vnarr.vchron.build_resident_chronicler_slice(ep, "cat", characters, cast, ledger)
    assert chronicler_slice["opening"]["parting_gesture"] is None
    assert gestures["cat"] not in json.dumps(chronicler_slice)


def test_a_real_unseen_departure_hides_the_no_leavers_line(tmp_path, monkeypatch):
    ledger = vnarr.vchron.default_ledger()
    ledger["residents"] = {r: {"last_physical_place": "The Study"} for r in ["cat", "octopus", "inkblob"]}
    places, characters = _departure_world()
    destination = places["The Study"]["neighbours"][0]
    first = vnarr.vdice.Dice(seed=7, characters=characters).evening_order(["cat", "octopus", "inkblob"])[0]
    monkeypatch.setattr(vnarr, "_engrossed", lambda *args: True)
    monkeypatch.setattr(vnarr.vdice.Dice, "d20", lambda self: 1)
    ep, _, prompts, out = _run_parting_episode(
        tmp_path, monkeypatch, ledger=ledger, gestures={first: "A brief wave."},
        destinations={first: destination}, parting_reply=lambda *args: pytest.fail("Missed gesture"),
        divination={"sky_and_weather": "Mist.", "happenings": []},
    )
    assert ep["opening_order"][0] == first
    for watcher in ep["opening_order"][1:]:
        assert "Before you chose" not in prompts[f"{watcher}.opening"]
    rolls = json.loads((out / "dice-rolls.json").read_text(encoding="utf-8"))["rolls"]
    departures = [(r["who"], r["inputs"]["departure_of"]) for r in rolls if r.get("inputs", {}).get("departure_of")]
    assert departures == [(watcher, first) for watcher in ep["opening_order"][1:]]


def test_first_night_gestures_are_kept_but_never_shown_or_translated(tmp_path, monkeypatch):
    """No one has a known origin yet: no leaver is shown, no parting call runs, and each gesture stays in its
    writer's saved Opening, logged in later watchers' departures_seen as "origin unknown"."""
    gestures = {r: f"RAW_GESTURE_{r.upper()}" for r in ("cat", "octopus", "inkblob")}
    ep, calls, prompts, out = _run_parting_episode(
        tmp_path, monkeypatch, gestures=gestures, ledger=vnarr.vchron.default_ledger(),
        parting_reply=lambda *args: pytest.fail("A first-night gesture reached the caller"),
        divination={"sky_and_weather": "Mist.", "happenings": []},
    )
    assert not any(c.startswith("narrator.parting.") for c in calls)
    assert ep["parting_gestures"] == []
    for position, resident in enumerate(ep["opening_order"]):
        info = ep["residents"][resident]
        assert info["opening_origin"] is None
        assert info["opening"]["parting_gesture"] == gestures[resident]
        assert [(d["reason"], d["shown"], d["gesture"]) for d in info["departures_seen"]] == [
            ("origin unknown", None, None)] * position
        assert info["resident_episode_transcript"][0]["response"]["parting_gesture"] is None
        prompt = prompts[f"{resident}.opening"]
        assert "Before you chose, you noticed" not in prompt and "headed toward" not in prompt
    assert all(gesture not in prompt for gesture in gestures.values() for prompt in prompts.values())
    transcript = (out / "EPISODE-TRANSCRIPT.md").read_text(encoding="utf-8")
    assert "Noticed none of the earlier leavers" not in transcript
    wb = vnarr.config.story_paths()["worldbuilding"]
    _, characters = vctx.load_characters(wb)
    cast = vctx.extract_cast_entries((wb / "seed.md").read_text(encoding="utf-8"))
    chronicler_slice = vnarr.vchron.build_resident_chronicler_slice(ep, ep["opening_order"][0], characters, cast,
                                                                    vnarr.vchron.default_ledger())
    assert chronicler_slice["opening"]["parting_gesture"] is None


def test_known_origins_still_translate_each_seen_gesture(tmp_path, monkeypatch):
    gestures = {r: f"RAW_GESTURE_{r.upper()}" for r in ("cat", "octopus", "inkblob")}
    ep, calls, prompts, _ = _run_parting_episode(tmp_path, monkeypatch, gestures=gestures, parting_reply=_translated,
                                                 divination={"sky_and_weather": "Mist.", "happenings": []})
    order = ep["opening_order"]
    expected = [f"narrator.parting.{order[i]}.{order[j]}" for j in range(len(order)) for i in range(j)]
    assert [c for c in calls if c.startswith("narrator.parting.")] == expected
    assert [p["label"] for p in ep["parting_gestures"]] == expected
    for pos, watcher in enumerate(order):
        assert [d["gesture"] for d in ep["residents"][watcher]["departures_seen"]] == [
            f"SEEN_{leaver.upper()}_BY_{watcher.upper()}" for leaver in order[:pos]]
        for leaver in order[:pos]:
            assert f"As they went: SEEN_{leaver.upper()}_BY_{watcher.upper()}" in prompts[f"{watcher}.opening"]


def _translated(leaver, watcher):
    return {"what_they_did": f"SEEN_{leaver.upper()}_BY_{watcher.upper()}", "how_it_landed": "LANDED_UNUSED",
            "triggers_holding": True, "holding_touched": "TOUCHED_UNUSED"}


def test_seen_parting_gesture_is_translated_once_per_watcher_and_shown_with_the_gesture_label(tmp_path, monkeypatch):
    gestures = {r: f"RAW_GESTURE_{r.upper()}" for r in ("cat", "octopus", "inkblob")}
    ep, calls, prompts, out_dir = _run_parting_episode(tmp_path, monkeypatch, gestures=gestures, parting_reply=_translated)
    order = ep["opening_order"]
    expected = [f"narrator.parting.{order[i]}.{order[j]}" for j in range(len(order)) for i in range(j)]
    assert [c for c in calls if c.startswith("narrator.parting.")] == expected
    # Each parting call comes before the watcher chooses.
    for label in expected:
        assert calls.index(label) < calls.index(f"{label.rsplit('.', 1)[1]}.opening")
    _, characters = vctx.load_characters(vnarr.config.story_paths()["worldbuilding"])
    saved = json.loads((out_dir / "episode.json").read_text(encoding="utf-8"))
    for pos, watcher in enumerate(order):
        prompt = prompts[f"{watcher}.opening"]
        where = vnarr._subjective_place(characters[watcher], "The Study")
        for leaver in order[:pos]:
            name = ep["residents"][leaver]["name"]
            assert f"- {name} headed toward {where}. As they went: SEEN_{leaver.upper()}_BY_{watcher.upper()}" in prompt
        # Only the narrator's translation reaches a watcher, never the leaver's own words or unused fields.
        for other in order:
            if other != watcher:
                assert f"RAW_GESTURE_{other.upper()}" not in prompt
        assert "LANDED_UNUSED" not in prompt and "TOUCHED_UNUSED" not in prompt
        assert [d["gesture"] for d in saved["residents"][watcher]["departures_seen"]] == [
            f"SEEN_{leaver.upper()}_BY_{watcher.upper()}" for leaver in order[:pos]]
    for label, prompt in prompts.items():
        owner = label.split(".")[0]
        for r, raw in gestures.items():
            if raw in prompt:
                assert owner == r or label.startswith("narrator.parting.") or label.startswith("continuity_check."), label
    # The parting call reuses the exchange input: leaver speaks, watcher listens, no roll.
    first = expected[0]
    _, _, leaver, watcher = first.split(".")
    parting_prompt = prompts[first]
    assert f"**Speaker:** `{leaver}`" in parting_prompt and f"**Listener:** `{watcher}`" in parting_prompt
    # No roll line on a parting call, and the action is labelled as the parting gesture.
    assert "**Communication roll:**" not in parting_prompt
    assert "Speaker's outward intention" not in parting_prompt
    assert f"**Opening parting gesture (`parting_gesture`, as they leave):** RAW_GESTURE_{leaver.upper()}" in parting_prompt
    assert "When translating an opening `parting_gesture`" in parting_prompt
    saved_input = (out_dir / f"narrator-parting-{leaver}-{watcher}-input.txt").read_text(encoding="utf-8")
    assert f"RAW_GESTURE_{leaver.upper()}" in saved_input and "When translating an opening `parting_gesture`" in saved_input
    # triggers_holding is recorded but never rolled.
    assert [p["label"] for p in saved["parting_gestures"]] == expected
    assert all(p["reply"]["triggers_holding"] is True and p.get("holding_ignored") for p in saved["parting_gestures"])
    rolls = json.loads((out_dir / "dice-rolls.json").read_text(encoding="utf-8"))["rolls"]
    assert not [r for r in rolls if r.get("kind") in ("hold", "holding")]
    transcript = (out_dir / "EPISODE-TRANSCRIPT.md").read_text(encoding="utf-8")
    assert all(f"Author: Narrator model (`{label}`)" in transcript for label in expected)


def test_null_parting_gesture_makes_no_call(tmp_path, monkeypatch):
    ep, calls, prompts, _ = _run_parting_episode(
        tmp_path, monkeypatch, gestures={"cat": None, "octopus": "   ", "inkblob": None},
        parting_reply=lambda l, w: pytest.fail("no parting call expected"))
    assert not [c for c in calls if c.startswith("narrator.parting.")]
    assert ep["parting_gestures"] == []
    last = ep["opening_order"][-1]
    assert "As they went:" not in prompts[f"{last}.opening"]
    assert all(d["gesture"] is None for d in ep["residents"][last]["departures_seen"])


def test_watcher_who_missed_the_departure_gets_no_call_and_no_gesture(tmp_path, monkeypatch):
    gestures = {r: f"RAW_GESTURE_{r.upper()}" for r in ("cat", "octopus", "inkblob")}
    order = vnarr.vdice.Dice(seed=7, characters=vctx.load_characters(vnarr.config.story_paths()["worldbuilding"])[1]).evening_order(["cat", "octopus", "inkblob"])
    missed = order[-1]
    ep, calls, prompts, _ = _run_parting_episode(tmp_path, monkeypatch, gestures=gestures, parting_reply=_translated,
                                                 missed_by=missed)
    assert ep["opening_order"][-1] == missed
    assert not [c for c in calls if c.endswith(f".{missed}") and c.startswith("narrator.parting.")]
    assert [c for c in calls if c.startswith("narrator.parting.")] == [f"narrator.parting.{order[0]}.{order[1]}"]
    assert "As they went:" not in prompts[f"{missed}.opening"]
    assert all(d["gesture"] is None and d["shown"] is None for d in ep["residents"][missed]["departures_seen"])


@pytest.mark.parametrize("bad", [None, {"what_they_did": "  ", "how_it_landed": "x", "triggers_holding": False, "holding_touched": None}])
def test_invalid_parting_translation_shows_no_gesture_and_is_logged(tmp_path, monkeypatch, bad):
    gestures = {r: f"RAW_GESTURE_{r.upper()}" for r in ("cat", "octopus", "inkblob")}
    ep, calls, prompts, out_dir = _run_parting_episode(tmp_path, monkeypatch, gestures=gestures,
                                                       parting_reply=lambda l, w: bad)
    order = ep["opening_order"]
    parting = [c for c in calls if c.startswith("narrator.parting.")]
    assert len(parting) == 6  # three seen departures, each tried twice
    for pos, watcher in enumerate(order):
        prompt = prompts[f"{watcher}.opening"]
        assert "As they went:" not in prompt
        assert not any(f"RAW_GESTURE_{o.upper()}" in prompt for o in order if o != watcher)
    first = ep["parting_gestures"][0]
    assert first["shown"] is None and first["attempts"] == 2 and first["fallback"]
    assert (out_dir / f"narrator-parting-{first['leaver']}-{first['watcher']}-retry-input.txt").is_file()
    assert "[!warning]" in (out_dir / "EPISODE-TRANSCRIPT.md").read_text(encoding="utf-8")


@pytest.mark.parametrize("shown,label", [("place", "headed toward"), ("direction", "headed off in the direction of")])
def test_gesture_labels_for_place_and_direction(shown, label):
    _, characters = _departure_world()
    text = _opening_text("cat", [("The Octopus", "The Study", shown, "It curled one arm."),
                                 ("The Inkblob", "The Study", shown, None)])
    own = vnarr._subjective_place(characters["cat"], "The Study")
    assert f"- The Octopus {label} {own}. As they went: It curled one arm." in text
    assert f"- The Inkblob {label} {own}." in text
    assert "The Inkblob" in text and text.count("As they went:") == 1


# ---- D1a: a happening's `kind` is the Diviner's own label and reaches no resident or narrator ----

def test_happening_kind_never_reaches_residents_or_narrator(tmp_path, monkeypatch):
    marker = "KIND_MARKER_D1A"
    original = vn.sample_divination

    def with_kinds():
        div = original()
        for h in div["happenings"]:
            h["kind"] = marker
        return div

    monkeypatch.setattr(vn, "sample_divination", with_kinds)
    # Last episode's world record also carries kinds, as the Chronicler now stores them.
    ledger = vnarr.vchron.default_ledger()
    ledger["continuity"] = {"residents": {}, "world": {"episodes": [{
        "id": "episode-001", "episode": 1, "text": "A ripple crossed the lake.", "perspective_mode": vnarr.config.perspective_mode(),
        "details": {"divination": {"happenings": [{"name": "A ripple", "kind": marker}]}}}]}}
    ep, calls, prompts, out_dir = _run_parting_episode(
        tmp_path, monkeypatch, gestures={"cat": None, "octopus": None, "inkblob": None},
        parting_reply=lambda l, w: pytest.fail("no parting call expected"), ledger=ledger)
    assert all(h.get("kind") == marker for h in ep["happenings"])  # kept in the episode record itself
    assert any(c.endswith(".opening") for c in calls) and any(".round" in c for c in calls)
    assert any(c.startswith("narrator.judge") for c in calls) and any(c.startswith("narrator.resolve") for c in calls)
    assert any(c.endswith(".journal") for c in calls)
    for label, prompt in prompts.items():
        assert marker not in prompt, label
    div = with_kinds()
    for name, kwargs in (("narrator.system", {"active_residents": ["cat", "anglerfish"]}),
                         ("resident.opening", {"resident_id": "cat", "eligible_places": ["The Study"]}),
                         ("resident.opening", {"resident_id": "anglerfish", "eligible_places": ["The Deep"]})):
        text = vctx.assemble_context(name, divination=div, story_dir=tmp_path / "story", **kwargs).verbatim
        assert marker not in text, name
    # The Human's transcript shows the whole divination, kind included: it is review material, not model input.
    assert marker in vnarr.render_transcript(ep, div)


@pytest.mark.parametrize(("medium", "frame"), [
    ("sky", "Refracted down through the water from above:"),
    ("lake_surface", "Felt from the water's surface far above:"),
])
def test_topside_full_sensing_never_reaches_rendered_anglerfish_turns(tmp_path, monkeypatch, medium, frame):
    full = "TOPSIDE_ONLY_COPPER_SAILS"
    changed = "TOPSIDE_ONLY_SCARLET_CLOUDS"
    edge = "A tremor in the water."
    next_edge = "A tick against the silt."
    deep = "The Deep"
    div = {"happenings": [{"name": "A tremor", "where": "The Dock", "what_begins": full,
                           "woven_into_the_cosmology": full,
                           "how_it_can_be_sensed": [{"from": medium, "what": full, "edge": edge}]}]}
    monkeypatch.setattr(vnarr.config, "memory_settings", lambda: {"mode": "recent", "recent_count": 3})
    monkeypatch.setattr(vnarr.vdice.Dice, "d20", lambda self: 20)
    story = tmp_path / "story"
    (story / "memories").mkdir(parents=True)
    remembered = vm.journal_record(1, "anglerfish", {"entry": f"Previously: {full}."}, place=deep)
    (story / "memories" / "episode-001.jsonl").write_text(json.dumps(remembered) + "\n", encoding="utf-8")
    calls = {}
    rules = vnarr.vdice.load_rules()
    monkeypatch.setattr(vnarr.vdice, "load_rules", lambda: {**rules, "turns": {"deepens": 1, "warms": 1}})

    def caller(label, messages, schema):
        calls[label] = "\n".join(message["content"] for message in messages)
        if label.startswith("narrator.first_contact"):
            reply = first_contact_stub(messages)["parsed"]
            marker = full if label.endswith(".r1") else changed
            for translation in reply["translations"]:
                translation["text"] = f"{translation['resident']} felt it: {marker}"
        elif label == "anglerfish.opening":
            reply = {"where_i_go": deep, "my_opening": "I settle."}
        elif label.startswith("narrator.navigation.opening"):
            reply = navigation_reply(schema, deep)
        elif label.startswith("anglerfish.round"):
            reply = {"notices": [], "what_i_do": "I wait.", "move_to": None, "meanwhile": "Waiting."}
        elif label.startswith("narrator.judge"):
            reply = {"action_judgments": [], "holding_checks": [], "exchanges": [], "contests": [], "keen_on": []}
        elif label.startswith("narrator.resolve"):
            senses = schema["properties"]["happening_updates"]["items"]["properties"]["sensed_by_place"]
            assert medium in senses["items"]["properties"]["from"]["enum"]
            reply = {
                "resident_happening_views": [{"resident": "anglerfish", "happening": "A tremor",
                                             "status": "continue", "experience": changed, "what_remains_open": ""}],
                "outcomes": [{"resident": "anglerfish", "new_place": deep, "outcome": changed,
                              "visible_activity": changed, "conditions_add": [], "conditions_clear": []}],
                "happening_updates": [{"name": "A tremor", "still_active": True,
                                       "sensed_by_place": [{"from": medium, "what": changed, "edge": next_edge}]}],
                "room_events": [{"place": deep, "event": changed}],
                "scene_summary": "", "episode_settled": label.endswith(".r2"), "settled_reason": "Quiet.",
            }
        elif label == "anglerfish.journal":
            reply = {"entry": "I waited.", "thoughts_on_others": [], "what_lingers": "", "deep_signal": None}
        else:
            raise AssertionError(label)
        return {"parsed": reply, "raw": {}, "seconds": 0}

    ep = vnarr.run_episode(divination=div, source_label="test", episode_num=2, seed=7, residents_override=["anglerfish"],
                           min_rounds=2, max_rounds=2, story_dir=story, out_dir=tmp_path / "ep", no_embed=True,
                           caller=caller, verbose=False)
    for label in ("anglerfish.opening", "anglerfish.round1", "anglerfish.round2", "anglerfish.journal"):
        assert full not in calls[label] and changed not in calls[label], label
    assert f"{frame} {edge}" in calls["anglerfish.opening"]
    assert edge in calls["anglerfish.round1"] and next_edge in calls["anglerfish.round2"]
    for round_ in ep["rounds"]:
        [notice] = round_["notices"]["anglerfish"]
        assert notice["caught"] == "edge"
        assert full not in notice["source_text"] and changed not in notice["source_text"]
    saved = (tmp_path / "ep" / "memory-records.jsonl").read_text(encoding="utf-8")
    assert full not in saved and changed not in saved


def test_wander_arrival_wording_reaches_only_the_resident_who_wandered_somewhere_new(tmp_path, monkeypatch):
    """Pilot 7 A6: a held wander into an unknown place opens round 1 with `wander_arrival` and
    `where_unfamiliar`; a resident who settles somewhere it knows keeps the ordinary line."""
    places, characters = _departure_world()
    known = set(vnarr.resident_map.names(characters["cat"]))
    start = next(p for p in known if p in places and any(n not in known and n in places for n in places[p]["neighbours"]))
    zones = vnarr.navigation.wandering.reachable_zones(vnarr.navigation.wandering.body_zones(characters["cat"], places))
    landing = next(n for n in places[start]["neighbours"] if n not in known and n in places
                   and vnarr.navigation.wandering.place_zone(places, n) in zones)
    ledger = vnarr.vchron.default_ledger()
    ledger["residents"] = {r: {"last_physical_place": "The Study"} for r in ["cat", "octopus", "inkblob"]}
    ledger["residents"]["cat"] = {"last_physical_place": start}
    ep, calls, prompts, _ = _run_parting_episode(
        tmp_path, monkeypatch, ledger=ledger, gestures={}, destinations={"cat": landing},
        parting_reply=lambda *args: pytest.fail("No gesture was given"),
        divination={"sky_and_weather": "Mist.", "happenings": []},
    )
    labels = vctx.load_block_text()["round"]
    arrival = labels["wander_arrival"].replace("{direction}", WANDER_WORDS).replace("{name}", ep["residents"]["cat"]["name"])
    assert arrival in prompts["cat.round1"]
    assert labels["where"].replace("{place}", labels["where_unfamiliar"]) in prompts["cat.round1"]
    assert "You settled in at" not in prompts["cat.round1"]
    for other in ("octopus", "inkblob"):
        assert "You settled in at" in prompts[f"{other}.round1"]
        assert labels["where_unfamiliar"] not in prompts[f"{other}.round1"] and arrival not in prompts[f"{other}.round1"]
    cat = ep["residents"]["cat"]
    assert cat["opening_resolved_place"] == landing and cat["wander_arrival"] is True
    wander = cat["opening_navigation"]["wander"]
    assert wander["landed"] == landing and wander["fitting_places"] == [landing] and wander["new_to_resident"] is True
    assert landing in wander["reachable_places"] and wander["roll"]["kind"] == "wander landing"
    # Decision 5: the place joins the cat's own map under its own words; the link stays private.
    assert [(w["place"], w["canonical_place"]) for w in cat["wandered_places"]] == [(WANDER_WORDS, landing)]
    assert labels["where"].replace("{place}", WANDER_WORDS) not in prompts["cat.round1"]
    nav_input = prompts["narrator.navigation.opening.cat"]
    # Brief 32: the Narrator is told where the others are, and no resident ever is.
    others = {r["resident"]: r for r in json.loads(nav_input[nav_input.index("\n\n{") + 2:])["others_tonight"]}
    assert {"octopus", "inkblob"} <= set(others) and "cat" not in others
    assert not any("actual_place" in text for label, text in prompts.items() if not label.startswith("narrator.navigation"))
    assert '"body_and_habitat": "' in nav_input and '"wandering_hint": ' in nav_input
    assert "wandering_hints" not in nav_input

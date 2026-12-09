"""Automated tests for tools/venus_narrator.py (Pieces 3, 4 & 7: Narrator, Exchanges, Supporting Cast)."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import venus_context as vctx  # noqa: E402
import venus_memory as vm  # noqa: E402
import venus_narrator as vnarr  # noqa: E402
import venus_night as vn  # noqa: E402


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


def test_full_episode_with_mock_caller_runs_supporting_cast_exchanges_holding_and_journals(tmp_path):
    calls: list[str] = []
    prompts_by_label: dict[str, str] = {}

    def mock_caller(label: str, messages: list[dict], schema: dict) -> dict:
        calls.append(label)
        prompts_by_label[label] = messages[-1]["content"]
        if label.endswith(".opening"):
            places = schema["properties"]["where_i_go"]["enum"]
            # Put Cat, Octopus, and Inkblob together in The Study so a multi-party Exchange triggers
            chosen = "The Study" if "The Study" in places else places[0]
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
            return {
                "parsed": {
                    "outcomes": [
                        {
                            "resident": r,
                            "new_place": "The Deep" if r == "anglerfish" else ("The Water's Surface" if r == "jellyfish" else "The Study"),
                            "outcome": "You settled back as the quiet moment held steady.",
                            "holding_reaction": None,
                            "visible_activity": "Resting attentively.",
                            "conditions_add": [],
                            "conditions_clear": [],
                        }
                        for r in res_list
                    ],
                    "happening_updates": [],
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
        episode_num=1,
        seed=7,
        min_rounds=2,
        max_rounds=3,
        no_embed=True,
        caller=mock_caller,
        out_dir=out_dir,
        verbose=False,
    )

    assert len(ep["rounds"]) == 2
    assert ep["rounds"][0]["exchanges"]  # 3-resident Study exchange ran on round 1
    ex0 = ep["rounds"][0]["exchanges"][0]
    assert ex0["participants"] == ["cat", "octopus", "inkblob"]
    assert ex0["focus"] == "the strange ripple on the glass"
    assert len(ex0["beats"]) == 3  # b1: cat->octopus, b2: octopus->inkblob (pulls away), b3: octopus->cat (pulls away)

    # Verify room_events reached Round 2 AND final-round outcomes + room_events reached 5-journal
    assert "flashed pale lavender" in prompts_by_label["cat.round2"]
    assert "flashed pale lavender" in prompts_by_label["cat.journal"]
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

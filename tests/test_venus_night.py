"""Synthetic tests for tools/venus_night.py (moods, stat overrides, 4 turn schemas, Night-N fixture)."""
import random
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import venus_context as vctx  # noqa: E402
import venus_dice as vdice  # noqa: E402
import venus_memory as vm  # noqa: E402
import venus_night as vn  # noqa: E402


def test_roll_mood_follows_weights_and_tiredness():
    weights = {"calm": 10, "sleepy": 1, "playful": 10, "never": 0}
    tilt = {"sleepy": 6, "playful": 0.5}
    rested = Counter(vn.roll_mood(weights, None, random.Random(i))["mood"] for i in range(2000))
    tired = Counter(vn.roll_mood(weights, tilt, random.Random(i))["mood"] for i in range(2000))
    assert rested["never"] == 0 and tired["never"] == 0
    assert tired["sleepy"] > rested["sleepy"] * 3
    assert tired["playful"] < rested["playful"]


def test_roll_mood_repeats_with_a_seed():
    weights = {"calm": 1, "wary": 1, "bored": 1}
    assert vn.roll_mood(weights, None, random.Random(7)) == vn.roll_mood(weights, None, random.Random(7))


def test_effective_stat_modifier_applies_override_rule():
    # Cat's nerve is +2, poor_at being startled -> -2 (override, not 0)
    assert vn.effective_stat_modifier(2, "poor_at") == -2
    # Octopus's nerve is -1, poor_at being startled -> -3 (two below value since lower than -2)
    assert vn.effective_stat_modifier(-1, "poor_at") == -3
    # Anglerfish's nerve is +2, very_poor_at nearing surface -> -4
    assert vn.effective_stat_modifier(2, "very_poor_at") == -4
    # Good_at on 0 -> +2; good_at on +2 -> +4
    assert vn.effective_stat_modifier(0, "good_at") == 2
    assert vn.effective_stat_modifier(2, "good_at") == 4
    assert vn.effective_stat_modifier(0, None) == 0


def test_four_turn_schemas_match_design():
    eve = vn.evening_schema(["Indoors (The Study)", "Porch"])
    assert eve["properties"]["where_i_go"] == {"type": "string"}
    assert set(eve["required"]) == {"where_i_go", "my_opening", "parting_gesture"}
    assert eve["properties"]["parting_gesture"] == {"type": ["string", "null"]}

    rnd = vn.round_schema(2, ["Indoors (The Study)", "The Forest", "Shore / Dock"])
    assert rnd["properties"]["notices"]["minItems"] == 2
    assert rnd["properties"]["notices"]["items"]["properties"]["notice"]["enum"] == [1, 2]
    assert rnd["properties"]["move_to"] == {"type": ["string", "null"]}

    rnd_empty = vn.round_schema(0, ["Porch"])
    assert rnd_empty["properties"]["notices"]["maxItems"] == 0

    ex = vn.exchange_schema()
    assert set(ex["required"]) == {"how_i_read_it", "what_i_wonder", "how_it_feels_in_me", "how_my_body_shows_it", "what_it_makes_me_want", "what_i_do", "pulling_away"}
    # The three parts of a feeling end in what it makes them want, straight before what they do, on a quiet round too.
    for schema in (rnd, rnd_empty, ex):
        keys = list(schema["properties"])
        assert keys[(at := keys.index("what_i_do")) - 3:at] == list(vn.FELT)

    jrn = vn.journal_schema()
    assert set(jrn["required"]) == {"entry", "thoughts_on_others", "what_lingers"}
    jrn_ang = vn.journal_schema("anglerfish")
    assert set(jrn_ang["required"]) == {"entry", "thoughts_on_others", "what_lingers", "deep_signal"}


def test_night_n_fixture_assembles_evolved_state_holding_and_visibility_gated_rag():
    wb = vctx.config.story_paths()["worldbuilding"]
    _, base_chars = vctx.load_characters(wb)
    fx = vn.build_night_n_fixture("cat", base_chars)

    mem_res = vm.retrieve(
        fx["memory_records"],
        resident_id="cat",
        query_text="porch lantern dry papery wingbeats violet dust",
        query_tags=["porch", "lantern", "dust"],
        embedder=None,
        min_score=0.25,
    )
    assert mem_res.blocked_by_visibility == ["ep002-octopus-private-secret"]
    assert any(m.record["id"] == "ep002-cat-journal-porch" for m in mem_res.memories)

    sys_p = vctx.assemble_context(
        "resident.system",
        resident_id="cat",
        mood="wary",
        conditions=fx["conditions"],
        characters_override=fx["characters"],
        resident_story_override=fx["standing_state"],
    )
    assert "Four nights have passed" in sys_p.verbatim
    assert "Ways you have met before" in sys_p.verbatim
    assert "soaked" in sys_p.verbatim.lower()

    rnd_p = vctx.assemble_context(
        "resident.round",
        resident_id="cat",
        mood="wary",
        conditions=fx["conditions"],
        round_data=fx["round_data"],
        memory_result=mem_res,
    )
    assert "Something caught you before you could steady yourself" in rnd_p.verbatim
    assert "## What comes to mind" in rnd_p.verbatim
    assert "Episode 2, your journal" in rnd_p.verbatim
    assert "SECRET OCTOPUS" not in rnd_p.verbatim
    assert any("ep002-octopus-private-secret" in w for w in rnd_p.withheld)


def test_roll_catching_for_place_handles_direct_neighbour_and_legacy_names():
    wb = vctx.config.story_paths()["worldbuilding"]
    _, chars = vctx.load_characters(wb)
    places = vctx.load_places(wb)
    div = {
        "happenings": [{
            "name": "Porch Glow",
            "how_it_can_be_sensed": [
                {"from": "Porch", "what": "FULL TEXT", "edge": "EDGE TEXT"},  # legacy place name
            ],
        }]
    }
    # Direct place ("The Porch"): find a seed where Cat catches full, and one where Cat catches edge or misses
    dice = vdice.Dice(seed=7, characters=chars)
    notices, details = vn.roll_catching_for_place(dice, "cat", "The Porch", div, places)
    assert len(details) == 1 and details[0]["from"] == "The Porch" and not details[0]["from_neighbour"]
    if details[0]["outcome"] == "full":
        assert notices[0]["text"] == "FULL TEXT"
    elif details[0]["outcome"] == "edge":
        assert notices[0]["text"] == "EDGE TEXT"
    else:
        assert notices == []

    # Neighbouring place ("The Study" neighbours "The Porch"): capped at edge with -4
    dice_nb = vdice.Dice(seed=7, characters=chars)
    nb_notices, nb_details = vn.roll_catching_for_place(dice_nb, "cat", "The Study", div, places)
    assert len(nb_details) == 1 and nb_details[0]["from"] == "The Porch" and nb_details[0]["from_neighbour"]
    assert all(n["caught"] == "edge" and n["text"] == "EDGE TEXT" for n in nb_notices)

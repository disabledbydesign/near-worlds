"""Automated tests for tools/venus_context.py (single-source assembly & visibility enforcement)."""
import copy
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import venus_context as vctx  # noqa: E402
import venus_night as vn  # noqa: E402

# Terms that must NEVER leak into an ordinary resident's prompt (e.g., The Cat).
FORBIDDEN_FOR_CAT = [
    r"\bPC\b",
    r"host computer",
    r"orbital post office",
    r"Venusian email",
    r"\bGIFs?\b",
    r"240×135",
    r"240x135",
    r"\bflash\b",
    r"showrunner",
    r"\bCYOA\b",
    r"Core Threshold Movers",
    r"Late-Night Moth",
    r"Venusian Alien",
    r"\bAxolotl\b",
    r"\bAnglerfish\b",
    r"\bJellyfish\b",
    r"\bcloseness\b",
    r"tonights_weave",
    r"woven_into_",
    r"\bconversation\b",
    r"\bsprites\b",
    r"\brig\b",
    r"fictional screen",
    r"wishes to have",
    r"fears it has",
    r"neurodivergent",
    r"Open Slots",
    r"RGB",
]


def test_context_map_loads_and_all_seed_sections_resolve():
    cmap = vctx.load_context_map()
    assert cmap["schema_version"] == 1
    seed = (vctx.config.story_paths()["worldbuilding"] / "seed.md").read_text(encoding="utf-8")
    for block_id, bdef in cmap["blocks"].items():
        if bdef["kind"] == "seed_section":
            start, end, body = vctx.extract_seed_section(seed, bdef["source"])
            assert start >= 1 and end >= start and body, f"Block {block_id} extracted empty"


def test_cat_system_and_all_four_turns_have_zero_forbidden_leaks():
    assembled_sys = vctx.assemble_context("resident.system", resident_id="cat", mood="curious", conditions=[vn.TIRED])
    assembled_eve = vctx.assemble_context(
        "resident.evening",
        resident_id="cat",
        mood="curious",
        conditions=[vn.TIRED],
        divination=vn.SAMPLE_DIVINATION,
        prior_leavers=[("The Octopus", "Shore / Dock")],
        eligible_places=["Indoors (The Study)", "Porch", "The Forest", "Shore / Dock"],
    )
    assembled_rnd = vctx.assemble_context(
        "resident.round",
        resident_id="cat",
        mood="curious",
        conditions=[vn.TIRED],
        round_data={
            "place": "Porch",
            "others_here": [],
            "previous_outcome": "You padded onto the porch.",
            "notices": [{"number": 1, "text": vn.SAMPLE_DIVINATION["happenings"][0]["how_it_can_be_sensed"][0]["edge"]}],
        },
    )
    assembled_ex = vctx.assemble_context(
        "resident.exchange",
        resident_id="cat",
        mood="curious",
        exchange_data={
            "place": "Porch",
            "with_who": "The Octopus",
            "what_they_did": "It places a dry stone beside you.",
            "how_it_landed": "Calm and unhurried.",
        },
    )
    assembled_jrn = vctx.assemble_context(
        "resident.journal",
        resident_id="cat",
        mood="curious",
        journal_data={"ending_place": "Porch", "conditions": [vn.TIRED]},
    )

    for label, prompt in [
        ("system", assembled_sys),
        ("evening", assembled_eve),
        ("round", assembled_rnd),
        ("exchange", assembled_ex),
        ("journal", assembled_jrn),
    ]:
        text = prompt.verbatim
        assert not re.search(r"\{\w+\}", text), f"Unfilled placeholder in {label}"
        for pattern in FORBIDDEN_FOR_CAT:
            assert not re.search(pattern, text, re.I), f"Forbidden term {pattern!r} leaked into Cat's {label} prompt"


def test_cat_sees_layered_known_others_without_private_interiority_or_strangers():
    prompt = vctx.assemble_context("resident.system", resident_id="cat", mood="calm")
    sheet = next(b.text for b in prompt.blocks if b.block_id == "character_sheet")
    # Layer 1 observable base + Layer 2 Cat's regard for known housemates
    assert "**The Octopus.**" in sheet
    assert "chromatophore patterns" in sheet
    assert "You share a home with the Octopus" in sheet
    assert "**The Inkblob.**" in sheet
    assert "dark-ink core silhouette" in sheet
    assert "You share a home with the Inkblob" in sheet
    # Private interiority & closeness withheld
    assert "neurodivergent" not in sheet
    assert "fears it has" not in sheet
    assert "closeness" not in sheet.lower()
    # Unknown cast withheld and explicitly audited
    for stranger in ("Axolotl", "Anglerfish", "Jellyfish"):
        assert stranger not in prompt.verbatim
    assert any("Unknown characters omitted" in w and "The Anglerfish" in w for w in prompt.withheld)


def test_visibility_enforcer_blocks_restricted_blocks_in_resident_context():
    cmap = copy.deepcopy(vctx.load_context_map())
    # Attempt to sneak a diviner-only block into resident.system
    cmap["contexts"]["resident.system"]["blocks"].append({"id": "diviner_opening"})
    with pytest.raises(vctx.VisibilityError, match="diviner_opening"):
        vctx.assemble_context("resident.system", resident_id="cat", context_map=cmap)


def test_visibility_enforcer_blocks_anglerfish_only_block_for_cat():
    cmap = copy.deepcopy(vctx.load_context_map())
    # Remove the `when = "anglerfish"` guard so Cat attempts to load seed_sky_deep_conversation
    for ref in cmap["contexts"]["resident.system"]["blocks"]:
        if ref["id"] == "seed_sky_deep_conversation":
            ref.pop("when", None)
    with pytest.raises(vctx.VisibilityError, match="seed_sky_deep_conversation"):
        vctx.assemble_context("resident.system", resident_id="cat", context_map=cmap)


def test_anglerfish_receives_deep_conversation_and_deep_sight_but_not_study_seedling():
    sys_prompt = vctx.assemble_context("resident.system", resident_id="anglerfish", mood="contemplative")
    block_ids = [b.block_id for b in sys_prompt.blocks]
    assert "seed_sky_deep_conversation" in block_ids
    assert "seed_seedling" not in block_ids  # Anglerfish does not live in the Study

    eve_prompt = vctx.assemble_context(
        "resident.evening",
        resident_id="anglerfish",
        mood="contemplative",
        divination=vn.SAMPLE_DIVINATION,
        eligible_places=["Underwater (The Deep)"],
    )
    eve_ids = [b.block_id for b in eve_prompt.blocks]
    assert "anglerfish_deep_sight" in eve_ids
    assert "Two faint rose rings" in eve_prompt.verbatim


def test_annotated_contains_every_verbatim_block_and_clickable_links(tmp_path):
    prompt = vctx.assemble_context("resident.system", resident_id="cat", mood="wary")
    fake_out = vctx.REPO / "private" / "night" / "inspect" / "test_run"
    rendered = prompt.render_annotated(base_dir=fake_out)
    assert "# Prompt Provenance" in rendered
    assert "Explicitly withheld from this context" in rendered
    assert "[context-map.toml](../../../../prompts/context-map.toml)" in rendered
    assert "world/worldbuilding/seed.md#" in rendered
    assert "world/worldbuilding/characters/cat.toml" in rendered
    for idx, block in enumerate(prompt.blocks, 1):
        assert f"> [!info] Block {idx} · `{block.block_id}`" in rendered
        assert block.text in rendered
        assert block.text in prompt.verbatim
    assert prompt.manifest["total_chars"] == len(prompt.verbatim)
    assert len(prompt.manifest["blocks"]) == len(prompt.blocks)


def test_diviner_and_resident_reuse_exact_shared_opening_and_roles_overview():
    div = vctx.assemble_context("diviner.system", handle="Tester")
    cat = vctx.assemble_context("resident.system", resident_id="cat", mood="calm")
    div_blocks = {b.block_id: b for b in div.blocks}
    cat_blocks = {b.block_id: b for b in cat.blocks}
    assert div_blocks["world_opening"].text == cat_blocks["world_opening"].text
    assert div_blocks["roles_overview"].text == cat_blocks["roles_overview"].text
    assert div_blocks["world_opening"].sha256 == cat_blocks["world_opening"].sha256
    assert "places_reach_diviner" in div_blocks
    assert "Indoors (The Study)" in div_blocks["places_reach_diviner"].text

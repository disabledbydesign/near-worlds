"""Automated tests for tools/venus_context.py (single-source assembly & visibility enforcement)."""
import copy
import re
import sys
import tomllib
from collections import deque
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import venus_context as vctx  # noqa: E402
import venus_night as vn  # noqa: E402
import venus_reach as reach  # noqa: E402


@pytest.mark.parametrize("section", ["round", "journal"])
def test_continuing_views_hide_happening_title(section):
    view = {"happening": "SECRET_HAPPENING_TITLE", "experience": "A familiar ripple returns.",
            "what_remains_open": "Will it return?"}
    data = {"place": "The Study", "notices": [], "continuing_views": [view]} if section == "round" else {
        "ending_place": "The Study", "continuing_views": [view]}
    prompt = vctx.assemble_context(f"resident.{section}", resident_id="cat", **{f"{section}_data": data}).verbatim
    assert "SECRET_HAPPENING_TITLE" not in prompt
    assert "A familiar ripple returns." in prompt
    assert "Will it return?" in prompt


@pytest.mark.parametrize("focus,mode,with_view,show_view,show_focus", [
    ("secret_happening_title", "multinatural", True, True, False),
    ("the faint glow of SECRET_HAPPENING_TITLE on the glass", "multinatural", True, True, False),
    ("SECRET_HAPPENING_TITLE", "multinatural", False, False, False),
    ("SECRET_HAPPENING_TITLE", "situated_knowledge", True, False, False),
    ("each other", "multinatural", True, False, False),
    ("a glass bead", "multinatural", True, False, True),
])
def test_exchange_focus_hides_happening_titles(focus, mode, with_view, show_view, show_focus):
    view = {"happening_id": "h1", "happening": "SECRET_HAPPENING_TITLE", "experience": "A familiar ripple returns.", "what_remains_open": "Will it return?"}
    data = {"place": "The Study", "with_who": "The Octopus", "focus": focus,
            "active_happenings": [{"id": "h1", "name": "SECRET_HAPPENING_TITLE"}],
            "continuing_views": [view] if with_view else [], "what_they_did": "A quiet gesture."}
    prompt = vctx.assemble_context("resident.exchange", resident_id="cat", perspective_mode=mode, exchange_data=data).verbatim
    assert "secret_happening_title" not in prompt.casefold()
    assert ("A familiar ripple returns." in prompt) == show_view
    assert ("What you are both (or all) looking at together" in prompt) == show_focus
    if show_focus:
        assert focus in prompt


@pytest.mark.parametrize("parting", [False, True])
def test_narrator_exchange_input_parting_label_and_roll_line(parting):
    data = {"place": "The Study", "speaker": "cat", "speaker_name": "The Cat", "listener": "octopus",
            "listener_name": "The Octopus", "focus": "each other", "relationship_summary": "friends",
            "speaker_action": "ACTION_MARKER", **({"parting": True} if parting else {"how_it_reaches_them": "REACHES_MARKER"})}
    text, _, _ = vctx._gen_narrator_exchange_input({"narrator_data": data})
    if parting:
        assert "**How it reaches them:**" not in text
        assert "Speaker's outward intention" not in text
        assert "**Opening parting gesture (`parting_gesture`, as they leave):** ACTION_MARKER" in text
    else:
        assert "**How it reaches them:** REACHES_MARKER" in text
        assert "**Speaker's outward intention (`what_i_do`):** ACTION_MARKER" in text
        assert "parting" not in text


@pytest.mark.parametrize("mode", ["situated_knowledge", "multinatural"])
def test_a_first_meeting_is_told_through_the_listeners_senses_and_nothing_changes_for_those_who_know_each_other(mode):
    data = {"place": "The Dock", "speaker": "inkblob", "speaker_name": "The Inkblob", "listener": "axolotl", "listener_name": "The Axolotl",
            "focus": "each other", "relationship_summary": "strangers", "speaker_action": "ACTION_MARKER", "how_it_reaches_them": "REACHES_MARKER"}
    def told(**more):
        return vctx.assemble_context("narrator.exchange", perspective_mode=mode, active_residents=["inkblob", "axolotl"], narrator_data={**data, **more}).verbatim
    first, known = told(first_meeting=True), told()
    assert "The Axolotl has never met this creature before." in first
    assert "lateral line" in first and "dark-ink creature" in first   # how the listener senses, and what there is of the speaker to meet
    assert "Three or four sentences" in first and "1–2 sentences" not in first
    assert "has never met" not in known and "lateral line" not in known and "1–2 sentences describing strictly" in known
    assert "{" not in first.split("## Translate for the listener")[0]


def test_narrator_resolve_input_marks_only_carried_conditions():
    residents = {"cat": {"place": "The Study", "reply": {}, "established": {}, "conditions": [
        {"id": "c-old", "name": "old", "frame": "f", "good_at": None, "poor_at": "x", "future_episodes": 2, "_carried": True},
        {"id": "c-new", "name": "new", "frame": "f", "good_at": "y", "poor_at": None, "future_episodes": 0, "_carried": False},
    ]}}
    text, _, _ = vctx._gen_narrator_resolve_input({"narrator_data": {"residents": residents}, "perspective_mode": "situated_knowledge",
                                                    "block_text": vctx.load_block_text(), "block_text_used": set(),
                                                    "prompts_dir": vctx.PROMPTS})  # read for the standing list
    line = next(l for l in text.splitlines() if l.startswith("- **`cat`:** ["))
    import json as _json
    conds = {c["id"]: c for c in _json.loads(line.split(":** ", 1)[1])}
    assert conds["c-old"]["carried_from_earlier_episode"] is True
    assert "carried_from_earlier_episode" not in conds["c-new"]
    assert "_carried" not in line


def test_round_context_includes_condition_frame_and_modifier():
    shaken = vctx.load_conditions()["shaken"]
    prompt = vctx.assemble_context(
        "resident.round", resident_id="cat", mood="calm", conditions=[shaken],
        round_data={"place": "The Study", "notices": []},
    ).verbatim
    assert shaken["frame"] in prompt
    assert shaken["poor_at"] in prompt

# Machinery words no resident's prompt should contain. Story content is not listed here: what a
# resident must not see is computed from the seed below, so no seed text is copied into this repo.
# Not listed: "GIF" and "keyboard". The shared opening now tells every role that episodes become
# GIFs on the keyboard (owner's copy, 2026-12-07); add them back if that changes.
MACHINERY_TERMS = [
    r"\bPC\b",
    r"host computer",
    r"showrunner",
    r"\bCYOA\b",
    r"\bcloseness\b",
    r"tonights_weave",
    r"episode_weave",
    r"woven_into_",
    r"\bsprites?\b",
    r"\brig\b",
    r"\bRGB\b",
    r"240\s?[×x]\s?135",
]

WB = vctx.config.story_paths()["worldbuilding"]
if not WB.is_dir():
    pytest.skip("Configured live worldbuilding folder is absent; map and context tests require the world files",
                allow_module_level=True)
SEED = (WB / "seed.md").read_text(encoding="utf-8")
_, CHARACTERS = vctx.load_characters(WB)
CAST = vctx.extract_cast_entries(SEED)
PLACES = vctx.seed_places_list(SEED)


@pytest.mark.parametrize("source, size", [("live", 18), ("enriched-6", 6)])
def test_map_integrity(source, size):
    worldbuilding = WB if source == "live" else vctx.config.REPO / "private/fixtures/enriched-6"
    if not worldbuilding.is_dir():
        pytest.skip("Ignored enriched-6 fixture is absent")
    seed = (worldbuilding / "seed.md").read_text(encoding="utf-8")
    raw_map = tomllib.loads((worldbuilding / "places.toml").read_text(encoding="utf-8"))
    reach.validate_reaches(raw_map)
    places = {name: info for name, info in raw_map.items() if not name.startswith("_")}
    seed_places = vctx.seed_places_list(seed)
    assert len(seed_places) == len(places) == size and set(seed_places) == places.keys()
    for name, info in places.items():
        neighbours = info["neighbours"]
        assert len(neighbours) == len(set(neighbours)) and name not in neighbours
        for neighbour in neighbours:
            assert neighbour in places and name in places[neighbour]["neighbours"], (name, neighbour)
    visited = {"The Study"}
    queue = deque(visited)
    while queue:
        for neighbour in places[queue.popleft()]["neighbours"]:
            if neighbour not in visited:
                visited.add(neighbour)
                queue.append(neighbour)
    assert visited == places.keys()


@pytest.mark.parametrize("resident, allowed", [
    ("anglerfish", set()),
    ("jellyfish", set()),
    ("axolotl", {"The Grotto", "The Woodland Creek", "The Warm Spring"}),
    ("cat", {"The Toolshed", "The Overgrown Glasshouse", "The Garden Terrace", "The Old Orchard", "The Clover Meadow"}),
])
def test_expanded_map_resident_visibility(resident, allowed, tmp_path):
    original = {"The Study", "The Porch", "The Dock", "The Water's Surface", "The Deep", "The Forest"}
    expanded = set(PLACES) - original
    assert len(expanded) == 12
    prompt = vctx.assemble_context("resident.system", resident_id=resident, worldbuilding=WB, story_dir=tmp_path)
    map_block = next(block for block in prompt.blocks if block.block_id.startswith("places_for_"))
    assert set(map_block.meta["places"]) & expanded == allowed
    assert {name for name in expanded if name.casefold() in prompt.verbatim.casefold()} == allowed
    if resident == "anglerfish":
        assert "The Grotto" in vctx.load_places(WB)["The Deep"]["neighbours"]
        assert "the grotto" not in prompt.verbatim.casefold()


@pytest.mark.parametrize("pass_name", ["record", "growth"])
@pytest.mark.parametrize("mode", ["multinatural", "situated_knowledge"])
def test_world_pass_mode_blocks_and_record_clause(pass_name, mode):
    prompt = vctx.assemble_context(f"chronicler.{pass_name}.world", perspective_mode=mode)
    blocks = [block.block_id for block in prompt.blocks]
    job = blocks.index(f"chronicler_{pass_name}_world_job")
    if mode == "multinatural":
        assert blocks[job + 1:job + 3] == ["ontology_multinatural", "continuity_multinatural"]
        assert "ontology_situated_knowledge" not in blocks
    else:
        assert blocks[job + 1] == "ontology_situated_knowledge"
        assert "ontology_multinatural" not in blocks
        assert "continuity_multinatural" not in blocks
    assert "{multinatural_clause}" not in prompt.verbatim
    if pass_name == "record":
        clause = ", while also recognizing that the material world itself may vary across residents' embodied perspectives"
        assert (clause in prompt.verbatim) == (mode == "multinatural")


def _content_lines(text: str) -> list[str]:
    """Distinctive lines of a seed passage: bullets stripped, long enough not to match by accident."""
    out = []
    for line in text.splitlines():
        line = line.strip().lstrip("*").strip()
        if len(line) >= 30 and not line.startswith("#") and line != "---":
            out.append(line)
    return out


def _seed_lines_under(predicate) -> list[str]:
    """Lines of every seed subsection whose heading matches `predicate`."""
    lines = SEED.splitlines()
    picked, keep = [], False
    for line in lines:
        if re.match(r"^#{2,3}\s", line):
            keep = predicate(line)
            continue
        if keep:
            picked.append(line)
    return _content_lines("\n".join(picked))


META_LINES = _seed_lines_under(lambda h: "(Meta)" in h or h.startswith("## 8."))
SKY_DEEP_LINES = _seed_lines_under(lambda h: "Sky and Deep" in h or "Sky & Deep" in h)


def _all_prompts_for(resident_id: str) -> dict[str, vctx.AssembledPrompt]:
    homes = vctx.resolve_home_places(CAST[resident_id]["zones"], PLACES)
    fx = vn.build_night_1_fixture(resident_id, homes)
    common = dict(resident_id=resident_id, mood="curious", conditions=[vn.TIRED], divination=vn.sample_divination())
    return {
        "system": vctx.assemble_context("resident.system", **common),
        "opening": vctx.assemble_context("resident.opening", **common, prior_leavers=fx["prior_leavers"], eligible_places=homes),
        "round": vctx.assemble_context("resident.round", **common, round_data=fx["round_data"]),
        "exchange": vctx.assemble_context("resident.exchange", **common, exchange_data=fx["exchange_data"]),
        "journal": vctx.assemble_context("resident.journal", **common, journal_data={"ending_place": fx["round_data"]["place"]}),
    }


def test_journal_recap_allows_witnessed_actions_without_changing_turn_rules():
    prompts = _all_prompts_for("cat")
    journal = prompts["journal"].verbatim
    assert "what you lived and saw" in journal
    assert "inner thoughts stay their own" in journal
    rule = "leave how others and the world answer to them"
    assert rule not in journal
    for turn in ("opening", "round", "exchange"):
        assert rule in prompts[turn].verbatim


@pytest.mark.parametrize("resident_id", sorted(CHARACTERS))
def test_no_resident_prompt_leaks_meta_or_others_private_text(resident_id):
    prompts = _all_prompts_for(resident_id)
    known = set(CHARACTERS[resident_id].get("relationships", {}))
    others_private = [
        line
        for slug, entry in CAST.items() if slug != resident_id
        for line in _content_lines("\n".join(entry["sub_bullets"][1:]))
    ]
    for label, prompt in prompts.items():
        text = prompt.verbatim
        where = f"{resident_id}'s {label} prompt"
        assert not re.search(r"\{\w+\}", text), f"Unfilled placeholder in {where}"
        for pattern in MACHINERY_TERMS:
            assert not re.search(pattern, text, re.I), f"Machinery term {pattern!r} in {where}"
        for line in META_LINES:
            assert line not in text, f"Seed meta text in {where}: {line[:60]!r}"
        if "deep_resident" not in prompt.effective_audience:
            for line in SKY_DEEP_LINES:
                assert line not in text, f"Sky & Deep text in {where}: {line[:60]!r}"
        for line in others_private:
            assert line not in text, f"Another character's private seed text in {where}: {line[:60]!r}"
        if label == "system":
            others = next(b.text for b in prompt.blocks if b.block_id == "character_known_others")
            for slug, entry in CAST.items():
                if slug != resident_id and slug not in known:
                    assert entry["name"] not in others, f"Unmet {entry['name']} named in {resident_id}'s known others"


@pytest.mark.parametrize("resident_id", sorted(CHARACTERS))
def test_every_zone_maps_to_a_place(resident_id):
    homes = vctx.resolve_home_places(CAST[resident_id]["zones"], PLACES)
    assert homes and all(h in PLACES for h in homes)


def test_context_map_loads_and_all_seed_sections_resolve():
    cmap = vctx.load_context_map()
    assert cmap["schema_version"] == 1
    seed = (vctx.config.story_paths()["worldbuilding"] / "seed.md").read_text(encoding="utf-8")
    for block_id, bdef in cmap["blocks"].items():
        if bdef["kind"] == "seed_section":
            start, end, body = vctx.extract_seed_section(seed, bdef["source"])
            assert start >= 1 and end >= start and body, f"Block {block_id} extracted empty"


def test_cat_sees_layered_known_others_without_private_interiority_or_strangers():
    prompt = vctx.assemble_context("resident.system", resident_id="cat", mood="calm")
    others = next(b.text for b in prompt.blocks if b.block_id == "character_known_others")
    # Layer 1 brief observable presence + Layer 2 Cat's regard for known housemates
    for other in ("octopus", "inkblob"):
        assert f"**{CAST[other]['name']}.**" in others
        assert CAST[other]["observable_text"] in others
        assert CHARACTERS["cat"]["relationships"][other]["regard"] in others
        # only the first (observable) sub-bullet of another character is shown
        for private in CAST[other]["sub_bullets"][1:]:
            assert private not in others
    assert "closeness" not in others.lower()
    assert not re.search(r"\bcurios?\b", prompt.verbatim, re.I)
    assert "usual place" not in prompt.verbatim.lower()
    # Unknown cast withheld and explicitly audited
    for stranger in ("Axolotl", "Anglerfish", "Jellyfish"):
        assert stranger not in prompt.verbatim
    assert any("Unknown characters omitted" in w and "The Anglerfish" in w for w in prompt.withheld)


def test_cat_system_block_order_matches_revisions():
    prompt = vctx.assemble_context("resident.system", resident_id="cat", mood="curious")
    ids = [b.block_id for b in prompt.blocks]
    # The Map comes before What you know about this world; body vocab follows Who you are; stat explanations precede Stats
    assert ids.index("places_for_resident") < ids.index("character_world_knowledge")
    assert ids.index("character_self") < ids.index("character_body_vocab")
    assert ids.index("explain_character_sheets") < ids.index("character_stats")
    assert ids.index("character_stats") < ids.index("character_known_others") < ids.index("character_tonight")
    assert "seed_themes" not in ids  # macro narrative themes stay with diviner & chronicler
    tonight = next(b.text for b in prompt.blocks if b.block_id == "character_tonight")
    assert "starting mood" in tonight.lower()
    assert "it is only where the evening finds you" in tonight  # drafts §13.2
    map_block = next(b.text for b in prompt.blocks if b.block_id == "places_for_resident")
    assert "Connects to:" not in map_block  # natural prose layout, not spreadsheet bullets
    assert "The Study connects to The Porch" not in map_block  # authoritative connections are not resident knowledge
    assert "The Deep" not in map_block  # dry-footed Cat does not start knowing underwater places


def test_unknown_physical_place_is_not_disclosed_in_resident_turn():
    prompt = vctx.assemble_context(
        "resident.round", resident_id="cat", mood="curious",
        round_data={"place": "SECRET_CANONICAL_PLACE", "notices": [], "others_here": [],
                    "previous_outcome": "You pause and listen."},
    )
    assert "SECRET_CANONICAL_PLACE" not in prompt.verbatim
    assert "unfamiliar place" in prompt.verbatim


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
    assert "places_for_anglerfish" in block_ids
    assert "places_for_resident" not in block_ids
    assert "seed_lakeside_environment" not in block_ids
    # Anglerfish's in-world map, environment, and knowledge contain NOTHING about topside places/objects
    in_world_text = "\n".join(b.text for b in sys_prompt.blocks if b.block_id != "seed_tone_guardrails")
    for topside in ("The Study", "The Porch", "The Forest", "The Dock", "seedling", "telescope", "monitor"):
        assert topside.lower() not in in_world_text.lower(), f"Topside term {topside!r} leaked to Anglerfish"
    assert "the water's surface, shimmering" in sys_prompt.verbatim.lower()

    eve_prompt = vctx.assemble_context(
        "resident.opening",
        resident_id="anglerfish",
        mood="contemplative",
        divination=vn.sample_divination(),
        eligible_places=["The Deep"],
    )
    eve_ids = [b.block_id for b in eve_prompt.blocks]
    assert "anglerfish_deep_sight" in eve_ids
    assert "turn_recap" in eve_ids
    # Topside sky_and_weather withheld from Anglerfish opening turn
    assert "The sky and the weather:" not in eve_prompt.verbatim
    deep = vctx.load_context_map()["blocks"]["anglerfish_deep_sight"]["place"]
    expected = [sensed["what"] for h in vn.sample_divination()["happenings"]
                for sensed in h["how_it_can_be_sensed"] if sensed["from"] == deep]
    assert expected and all(w in eve_prompt.verbatim for w in expected)

    jrn_prompt = vctx.assemble_context(
        "resident.journal",
        resident_id="anglerfish",
        mood="contemplative",
        journal_data={"ending_place": "The Deep"},
    )
    assert "anglerfish_journal_signal" in [b.block_id for b in jrn_prompt.blocks]
    assert "deep_signal" in jrn_prompt.verbatim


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
    assert "The Study" in div_blocks["places_reach_diviner"].text


def test_withheld_audit_is_computed_from_what_the_prompt_used():
    cat = vctx.assemble_context("resident.system", resident_id="cat", mood="calm")
    coverage = {c["section"]: c["status"] for c in cat.manifest["seed_coverage"]}
    # every seed subsection the Cat's prompt left out is named in the withheld list
    not_included = [s for s, status in coverage.items() if status == "withheld"]
    assert not_included
    joined = " ".join(cat.withheld)
    assert all(s in joined for s in not_included)
    # and anything marked included really is in the prompt
    for c in cat.manifest["seed_coverage"]:
        if c["status"] == "included":
            first = int(c["lines"].split("-")[0][1:])
            line = SEED.splitlines()[first - 1].strip().lstrip("*").strip()
            assert line[:40] in cat.verbatim
    assert all("(Meta)" not in s or coverage[s] == "withheld" for s in coverage)


def test_block_text_wording_comes_from_the_prompt_file():
    cat = vctx.assemble_context("resident.system", resident_id="cat", mood="calm")
    stats = next(b for b in cat.blocks if b.block_id == "character_stats")
    text = vctx.load_block_text()
    assert text["character_sheet"]["stats_heading"] + "\n\n- **Perception" in stats.text
    assert "character_sheet" in stats.meta["block_text"]


def test_unknown_zone_fails_loudly():
    with pytest.raises(ValueError, match="matches no place"):
        vctx.resolve_home_places(["Mountain cave"], PLACES)


def test_all_six_characters_follow_audience_and_relationship_contracts(tmp_path):
    trio = {"cat", "octopus", "inkblob"}
    strangers = {"axolotl", "anglerfish", "jellyfish"}
    assert set(CHARACTERS) == trio | strangers

    # Every agreed condition loads cleanly from prompts/conditions.toml
    conds = vctx.load_conditions()
    assert {"tired", "soaked", "shaken", "emboldened", "uneasy"} <= set(conds)

    for res_id in sorted(CHARACTERS):
        sys_p = vctx.assemble_context("resident.system", resident_id=res_id, mood="calm", story_dir=tmp_path)
        ids = [b.block_id for b in sys_p.blocks]
        story = next(b.text for b in sys_p.blocks if b.block_id == "resident_story_so_far")
        others = next(b.text for b in sys_p.blocks if b.block_id == "character_known_others")
        wk = next(b.text for b in sys_p.blocks if b.block_id == "character_world_knowledge")
        vocab = next(b.text for b in sys_p.blocks if b.block_id == "character_body_vocab")

        assert "character_world_knowledge" in ids
        assert "character_personality" in ids
        assert "character_body_vocab" in ids
        gathers = (CHARACTERS[res_id].get("self") or {}).get("where_the_i_lives") == "gathers_and_scatters"
        assert ("Your form vocabulary" if res_id == "inkblob" else "Body, parts, and signals" if gathers else "Your body and signals") in vocab

        if res_id in trio:
            assert "seedling" in wk.lower()
            assert "### Your housemates" in others
            assert "seed_sky_deep_conversation" not in ids
            assert "share this lakeside home" in story
            for mate in trio - {res_id}:
                assert CAST[mate]["name"] in others
            for stranger in strangers:
                assert CAST[stranger]["name"] not in sys_p.verbatim
        else:
            assert "seedling" not in wk.lower()
            assert "### Your housemates" not in others
            assert ("No one here is known yet." if gathers else "You do not know anyone here yet.") in others
            for other in (trio | strangers) - {res_id}:
                assert CAST[other]["name"] not in sys_p.verbatim
            if res_id == "anglerfish":
                assert "seed_sky_deep_conversation" in ids
                assert "dark reaches of the water" in story
            else:
                assert "seed_sky_deep_conversation" not in ids
                assert ("moves through this world on its own" if gathers else "move through this lakeside world on your own") in story
            # Non-house strangers never get The Study / Lakeside house overview
            assert "seed_lakeside_environment" not in ids
            if res_id == "jellyfish":
                in_world = "\n".join(b.text for b in sys_p.blocks if b.block_id != "seed_tone_guardrails")
                for topside in ("The Study", "The Porch", "The Forest", "The Dock", "seedling", "telescope", "monitor"):
                    assert topside.lower() not in in_world.lower(), f"Topside {topside!r} leaked to Jellyfish"
            if res_id == "axolotl":
                map_text = next(b.text for b in sys_p.blocks if b.block_id == "places_for_resident")
                for inland in ("The Study", "The Porch", "The Forest"):
                    assert inland not in map_text
        if res_id == "cat":
            in_world = "\n".join(b.text for b in sys_p.blocks if b.block_id != "seed_tone_guardrails")
            assert "The Deep" not in in_world
            assert "reeds sway peacefully" not in in_world

@pytest.mark.parametrize("mode", ["multinatural", "situated_knowledge"])
def test_stage4a_mode_wiring_and_chronicler_prompts(mode):
    import venus_chronicler as chronicler
    resident = vctx.assemble_context("resident.system", resident_id="cat", perspective_mode=mode)
    ids = [b.block_id for b in resident.blocks]
    expected = "resident_mode_" + mode
    assert ids[ids.index("resident_part") + 1] == expected
    assert [i for i in ids if i.startswith("resident_mode_")] == [expected]
    assert not any(i.startswith(("ontology_", "continuity_", "narrator_")) for i in ids)
    narrator = vctx.assemble_context("narrator.system", active_residents=["cat"], perspective_mode=mode, divination=vn.sample_divination())
    ids = [b.block_id for b in narrator.blocks]
    following = (["ontology_multinatural", "continuity_multinatural", "narrator_multinatural"]
                 if mode == "multinatural" else ["ontology_situated_knowledge", "narrator_situated_knowledge"])
    assert ids[ids.index("narrator_job") + 1:][:len(following)] == following
    journal = vctx.assemble_context("resident.journal", resident_id="cat", perspective_mode=mode)
    assert journal.verbatim.count("Notice how others seemed to meet the moment—what they acted as if they were seeing, hearing, or moving through.") == 1
    assembled = vctx.assemble_context("chronicler.resident", resident_id="cat", perspective_mode=mode)
    name = vctx.display_name(CAST["cat"]["name"])
    line = f"What was real in {name}'s encounter belongs to {name}'s world—record it faithfully as theirs without correcting it against what another creature might have experienced."
    role_dir = Path(__file__).resolve().parents[1] / "prompts" / "roles"
    for kind in ("record", "growth"):
        job = chronicler._format_resident_record_job((role_dir / f"chronicler-{kind}-resident.md").read_text(encoding="utf-8"), name)
        render = chronicler._resident_record_prompt if kind == "record" else chronicler._resident_growth_prompt
        prompt = render(assembled, job, {})
        assert prompt.count(line) == (1 if mode == "multinatural" else 0)
        assert "{name}" not in prompt


def test_narrator_story_filters_world_and_never_uses_private_records(monkeypatch):
    import venus_chronicler as chronicler
    real_places = vctx.load_places(WB)
    places = [p for p in real_places if not p.startswith("_")]
    here, elsewhere = places[:2]
    real_places["_reaches"]["test_reach"] = "test sky"
    real_places[here]["reaches"] = [{"id": "test_reach", "quality": "through_window"}]
    entry = lambda text, anchors: {"text": text, "where": anchors}
    ledger = {"world_state": {"world_entries": [
        entry("HERE_MARK", [{"type": "place", "id": here}]),
        entry("AWAY_MARK", [{"type": "place", "id": elsewhere}]),
        entry("UNANCHORED_MARK", []),
        entry("REACH_MARK", [{"type": "reach", "id": "test_reach"}]),
        entry("CARRIED_MARK", [{"type": "resident", "id": "cat"}]),
        entry("ABSENT_MARK", [{"type": "resident", "id": "octopus"}]),
    ], "open_mysteries": ["MYSTERY_MARK"], "emerging_themes": ["THEME_SECRET"]},
        "active_deep_signal": "SIGNAL_MARK", "residents": {"cat": {"arc": "PRIVATE_SECRET"}}}
    monkeypatch.setattr(chronicler, "load_ledger", lambda story: ledger)
    monkeypatch.setattr(vctx, "load_places", lambda wb: real_places)
    p = vctx.assemble_context("narrator.system", active_residents=["cat"],
        resident_places={"cat": here, "octopus": here}, divination={"sky_and_weather": "Test weather", "happenings": []})
    story = next(b.text for b in p.blocks if b.block_id == "narrator_story_so_far")
    for text in ("HERE_MARK", "REACH_MARK", f"through the window at {here}", "CARRIED_MARK", "carried by The Cat", "MYSTERY_MARK", "SIGNAL_MARK"):
        assert text in story
    for text in ("AWAY_MARK", "UNANCHORED_MARK", "ABSENT_MARK", "THEME_SECRET", "PRIVATE_SECRET"):
        assert text not in p.verbatim
    p2 = vctx.assemble_context("narrator.system", active_residents=["cat"], divination={"sky_and_weather": "Test weather", "happenings": [{"where": elsewhere}]})
    assert "AWAY_MARK" in p2.verbatim


def test_narrator_story_world_entries_carry_their_age(monkeypatch):
    import venus_chronicler as chronicler
    places = [p for p in vctx.load_places(WB) if not p.startswith("_")]
    here = places[0]
    ledger = {"world_state": {"world_entries": [
        {"text": "AGED_MARK", "where": [{"type": "place", "id": here}],
         "experiences": [{"episode_id": "episode-002", "experience": "seen"}]},
        {"text": "LEGACY_MARK", "where": [{"type": "place", "id": here}]},
    ]}, "continuity": {"world": {"episodes": [{"id": f"episode-{n:03d}", "episode": n} for n in (1, 2, 3, 4)]}}}
    monkeypatch.setattr(chronicler, "load_ledger", lambda story: ledger)
    p = vctx.assemble_context("narrator.system", active_residents=["cat"], resident_places={"cat": here},
                              divination={"sky_and_weather": "Test weather", "happenings": []})
    story = next(b.text for b in p.blocks if b.block_id == "narrator_story_so_far")
    assert f"AGED_MARK ({here}) (last seen 3 nights ago)" in story
    assert f"LEGACY_MARK ({here})" in story and "LEGACY_MARK (" + here + ") (" not in story



def test_live_prompt_guard_recurses_and_clears_when_wording_is_ready(tmp_path):
    from venus_context import require_ready_prompts

    nested = tmp_path / "roles"
    nested.mkdir()
    prompt = nested / "example.md"
    prompt.write_text("Before PENDING-GEMINI 18.5.example after", encoding="utf-8")
    with pytest.raises(RuntimeError, match="Live model run blocked.*PENDING-GEMINI.*roles/example.md"):
        require_ready_prompts(tmp_path)
    prompt.write_text("Resolved", encoding="utf-8")
    require_ready_prompts(tmp_path)


def test_live_prompt_guard_accepts_the_repository_prompts():
    vctx.require_ready_prompts()


@pytest.mark.parametrize("mode", ["multinatural", "situated_knowledge"])
def test_prior_diviner_framing_is_mode_selected_and_optional(tmp_path, mode):
    import json
    import venus_chronicler as chronicler

    story = tmp_path / "story"
    (story / "state").mkdir(parents=True)
    ledger = chronicler.default_ledger()
    ledger["continuity"] = {"world": {"episodes": []}}
    ledger_path = story / "state" / "ledger.json"
    ledger_path.write_text(json.dumps(ledger), encoding="utf-8")
    div = {"happenings": [{"name": "A test shimmer", "where": "The Study", "what_begins": "A shimmer began."}]}
    contexts = {"diviner.continuity_record": {}, "narrator.system": {"divination": div},
                "chronicler.record.world": {"chronicler_data": {"divination": div}},
                "chronicler.growth.world": {"chronicler_data": {"divination": div}}}
    common = {"worldbuilding": WB, "story_dir": story, "perspective_mode": mode}
    for name in contexts.keys() - {"narrator.system"}:
        assert "## Reading earlier Diviner accounts" not in vctx.assemble_context(name, **common).verbatim
    with pytest.raises(ValueError, match="Required block 'narrator_divination' rendered empty"):
        vctx.assemble_context("narrator.system", **common)

    ledger["continuity"]["world"]["episodes"].append({
        "id": "episode-001", "episode": 1, "text": "The shimmer began.\nNot caught.",
        "details": {"divination": div}})
    ledger_path.write_text(json.dumps(ledger), encoding="utf-8")
    expected = (vctx.PROMPTS / "shared" / f"prior-diviner-{mode.replace('_', '-')}.md").read_text(encoding="utf-8").strip()
    for name, data in contexts.items():
        prompt = vctx.assemble_context(name, **common, **data)
        [block] = [block for block in prompt.blocks if block.block_id.startswith("prior_diviner_")]
        assert block.text == expected
        assert block.block_id == f"prior_diviner_{mode}"

    assert expected not in vctx.assemble_context("diviner.system", **common).verbatim
    unrelated = set(vctx.load_context_map()["contexts"]) - contexts.keys()
    assert all(not any(ref["id"].startswith("prior_diviner_") for ref in spec["blocks"])
               for name, spec in vctx.load_context_map()["contexts"].items() if name in unrelated)
    assert expected not in vctx.assemble_context("chronicler.story", **common, chronicler_data={"divination": div}).verbatim
    assert expected not in vctx.assemble_context("resident.system", **common, resident_id="cat").verbatim

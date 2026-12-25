"""Who receives a place's additions: Diviner, Narrator, each resident's own map (invented records)."""
import copy
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import config
import venus_consolidation as vconsol
import venus_context as vctx
import venus_places as vplaces
import venus_resident_map as vrmap
from test_venus_places import KNOT, NAMES, SLUGS, empty, night, replies
from test_world_passes import run, sandbox  # noqa: F401

WB = config.story_paths()["worldbuilding"]
CAT_LINE = KNOT["as_met"]
OCTOPUS_LINE = "The sill holds a thumb-wide ring of old damp."


@pytest.fixture
def world(tmp_path):
    """A story folder holding two additions, and characters whose maps are small and invented."""
    details, _ = night(empty(), append=[KNOT, {"place": "The Study", "resident": "The Octopus", "as_met": OCTOPUS_LINE}])
    (tmp_path / "state").mkdir()
    (tmp_path / vplaces.STATE_PATH).write_text(vplaces.dump(details), encoding="utf-8")
    _, characters = vctx.load_characters(WB)
    for slug, character in characters.items():
        character["world"]["known_places"] = [place_entry(slug, "The Dock"), place_entry(slug, "The Study")]
    return tmp_path, characters


def place_entry(slug, place, **extra):
    return {"id": f"{slug}-{place}", "place": place, "source": "seed", "spatial_relationships": [],
            "knowledge": [{"id": f"{slug}-{place}-1", "kind": "visited", "description": f"{slug} note on {place}."}], **extra}


def copy_in(characters, details, written):
    return vplaces.copy_to_maps(characters, details, written, residents=list(characters), for_resident=lambda rid, text: text)


def narrator(world, context, **data):
    story, characters = world
    return vctx.assemble_context(context, worldbuilding=WB, story_dir=story, characters_override=characters,
                                 active_residents=list(NAMES), narrator_data=data)


def places_block(prompt):
    return next((b.text for b in prompt.blocks if b.block_id == "narrator_places"), None)


# ---- Narrator ----

def test_judge_gets_additions_only_where_residents_are(world):
    text = places_block(narrator(world, "narrator.judge", place_view={"call": "judge", "here": {"cat": "The Dock", "axolotl": "The Deep"}}))
    assert f"The Dock:\n1. The Cat" in text and "(each line belongs" not in text and f"1. The Cat: {CAT_LINE}" in text
    assert OCTOPUS_LINE not in text and "note on" not in text and "The Deep" not in text
    dock = vctx.seed_place_descriptions((WB / "seed.md").read_text(encoding="utf-8"))["The Dock"]
    assert vplaces.place_layout(dock)[0] not in text
    # Nowhere with additions: no block at all.
    assert places_block(narrator(world, "narrator.judge", place_view={"call": "judge", "here": {"cat": "The Deep"}})) is None


@pytest.mark.parametrize("parting", [False, True])
def test_exchange_gets_its_place_and_only_the_two_residents_maps(world, parting):
    view = {"call": "exchange", "here": {"cat": "The Dock", "axolotl": "The Dock"}}
    text = places_block(narrator(world, "narrator.exchange", speaker="cat", listener="axolotl", place="The Dock",
                                 parting=parting, place_view=view))
    assert "## What The Dock holds" in text and "\n  - " in text and f"1. The Cat: {CAT_LINE}" in text
    assert "### The Dock as the Cat knows it" in text and "- cat note on The Dock." in text
    assert "- axolotl note on The Dock." in text
    assert "octopus note" not in text and "note on The Study" not in text and OCTOPUS_LINE not in text


def test_resolve_gets_places_residents_are_in_and_the_one_a_resident_heads_for(world):
    view = {"call": "resolve", "here": {"cat": "The Dock", "axolotl": "somewhere else"}, "toward": {"cat": "The Study", "axolotl": None}}
    text = places_block(narrator(world, "narrator.resolve", place_view=view))
    assert "\nThe Dock: " in text and "### Approaching The Study" in text and OCTOPUS_LINE in text
    assert text.count("\nThe Study: ") == 1 and "\nThe Porch: " not in text
    assert "- cat note on The Dock." in text and "- cat note on The Study." in text
    assert "axolotl note" not in text and "octopus note" not in text


def test_what_arriving_is_like_is_told_only_of_a_place_that_has_it_and_only_to_the_narrator_settling_the_round(world):
    surface = vctx.load_places(WB)["The Water's Surface"]["arriving"]

    def seen(call="resolve", here=None, toward=None):
        view = {"call": call, "here": here or {"cat": "The Dock"}, "toward": toward or {}}
        return places_block(narrator(world, f"narrator.{call}", place_view=view)) or ""

    text = seen(toward={"cat": "The Water's Surface"})
    after = text.split("### Approaching The Water's Surface")[1]
    assert surface in after and next(line for line in after.splitlines() if line.lstrip().startswith("-")) == f"- {surface}"
    # Someone is there already: the place is told once, with what arriving is like beside it.
    text = seen(here={"cat": "The Dock", "octopus": "The Water's Surface"}, toward={"cat": "The Water's Surface"})
    assert "### Approaching" not in text and text.count(surface) == 1
    # Nobody is on the way there, another place, another call.
    assert surface not in seen(here={"octopus": "The Water's Surface"})
    assert surface not in seen(toward={"cat": "The Study"}) and "- None" not in seen(toward={"cat": "The Study"})
    assert surface not in seen(call="judge", toward={"cat": "The Water's Surface"})
    assert [p for p, v in vctx.load_places(WB).items() if isinstance(v, dict) and v.get("arriving")] == ["The Water's Surface"]


def test_a_place_already_shown_is_not_shown_again_as_a_destination(world):
    view = {"call": "resolve", "here": {"cat": "The Dock", "octopus": "The Study"}, "toward": {"cat": "The Study"}}
    text = places_block(narrator(world, "narrator.resolve", place_view=view))
    assert "### Approaching" not in text and text.count("\nThe Study: ") == 1
    assert "- cat note on The Study." in text


def test_wandered_places_go_by_the_residents_own_words(world):
    entry = vrmap.wandered_entry("cat", episode=1, where_i_go="along the cold stones", canonical="The Grotto")
    characters = world[1]
    vrmap.add_wandered(characters["cat"], "cat", entry)
    view = {"call": "exchange", "here": {"cat": "The Grotto", "axolotl": "The Grotto"}}

    def resident_blocks():
        text = places_block(narrator(world, "narrator.exchange", speaker="cat", listener="axolotl", place_view=view))
        return text[text.index("\n### "):].split("\n### ")[1:]

    cat, *axolotl = resident_blocks()
    assert cat.startswith("An unnamed corner as the Cat knows it (along the cold stones)") and "The Grotto" not in cat
    assert not axolotl  # not on the Axolotl's map, and no words of theirs for it
    # Once the Cat has named it, it goes by that name.
    known = characters["cat"]["world"]["known_places"][-1]
    known.update(place="The Cold Stones", knowledge=[{"kind": "visited", "description": "It drips."}])
    del known[vrmap.NEWLY_WANDERED_KEY]
    [cat] = resident_blocks()
    assert cat.startswith("The Cold Stones as the Cat knows it") and "- It drips." in cat and "The Grotto" not in cat


def test_first_contact_and_navigation_have_no_place_block():
    contexts = vctx.load_context_map()["contexts"]
    holders = {name for name, spec in contexts.items() if any(b["id"] == "narrator_places" for b in spec["blocks"])}
    assert holders == {"narrator.judge", "narrator.exchange", "narrator.resolve"}


# ---- Diviner ----

def test_the_diviner_reads_additions_after_the_descriptions(world, tmp_path):
    kw = dict(worldbuilding=WB, characters_override=world[1])
    prompt = vctx.assemble_context("diviner.system", story_dir=world[0], **kw)
    ids = [b.block_id for b in prompt.blocks]
    assert ids.index("diviner_places") == ids.index("seed_full_diviner") + 1
    assert f"- **The Dock:**\n  - The Cat: {CAT_LINE}" in prompt.verbatim
    (tmp_path / "bare").mkdir()
    bare = vctx.assemble_context("diviner.system", story_dir=tmp_path / "bare", **kw)
    assert "diviner_places" not in [b.block_id for b in bare.blocks]


# ---- Each resident's own map ----

def test_a_new_line_joins_only_that_residents_map_linked_and_an_update_leaves_it_alone(world):
    characters = world[1]
    details, written = night(empty(), append=[KNOT])
    before = copy.deepcopy(characters)

    gained = copy_in(characters, details, written)["cat"]
    item = characters["cat"]["world"]["known_places"][0]["knowledge"][-1]
    assert item["description"] == CAT_LINE and item[vrmap.DETAILS_KEY] == [written[0]["id"]] and gained["items"] == [item["id"]]
    assert [row["operation"] for row in gained["history"]] == ["baseline", "append"]
    assert item["id"] not in json.dumps(gained["history"][0])  # the baseline is the map as it was
    assert vrmap.DETAILS_KEY not in json.dumps(vrmap.model_view(characters["cat"]))
    assert {r: c for r, c in characters.items() if r != "cat"} == {r: c for r, c in before.items() if r != "cat"}

    held = copy.deepcopy(characters["cat"])
    details, written = night(details, revise=[{**KNOT, "number": 1, "as_met": "The knot is gone."}], episode=2)
    assert copy_in(characters, details, written)["cat"]["updated"] == [{"place": "The Dock", "as_met": "The knot is gone."}]
    assert characters["cat"] == held


def test_a_wandered_places_line_waits_until_the_resident_knows_its_name(world):
    characters = world[1]
    vrmap.add_wandered(characters["cat"], "cat",
                       vrmap.wandered_entry("cat", episode=1, where_i_go="along the cold stones", canonical="The Grotto"))
    held = copy.deepcopy(characters["cat"])
    drip = {"place": "The Grotto", "resident": "The Cat", "as_met": "The Grotto drips."}
    details, written = night(empty(), append=[drip])
    gained = copy_in(characters, details, written)["cat"]
    assert not gained["items"] and gained["not_copied"] and characters["cat"] == held
    details, written = night(details, revise=[{**drip, "number": 1, "as_met": "The Grotto drips slowly."}], episode=2)
    gained = copy_in(characters, details, written)["cat"]
    assert not gained["items"] and not gained["updated"] and characters["cat"] == held
    assert copy_in(characters, details, [])["cat"]["items"] == []  # still waiting

    characters["cat"]["world"]["known_places"][-1]["place"] = "The Grotto"
    gained = copy_in(characters, details, [])["cat"]
    [item] = characters["cat"]["world"]["known_places"][-1]["knowledge"]
    assert item["description"] == "The Grotto drips slowly." and gained["items"] == [item["id"]] and not gained["tonight"]
    assert item["experiences"][0]["episode_id"] == "episode-002"
    assert "held_back" not in vplaces.dump(details) and copy_in(characters, details, []) == {}


def test_a_step_toward_an_unmapped_place_goes_by_the_residents_words(world):
    def text(**view):
        return places_block(narrator(world, "narrator.resolve", place_view={"call": "resolve", "here": {"cat": "The Dock"}, **view}))

    block = text(toward={"cat": "The Grotto"}, toward_words={"cat": "along the cold stones."})
    by_place, own = block.split("\n\n## Each resident's own map\n\n")
    assert "### Approaching The Grotto" in by_place
    assert "### An unnamed corner as the Cat knows it (along the cold stones)" in own
    assert "The Grotto" not in own and "no separate notes" not in own
    # Without words of theirs, nothing is said of it on their side.
    assert "Grotto" not in text(toward={"cat": "The Grotto"}).split("## Each resident's own map")[1]
    # Standing in a place they are only passing through.
    here = places_block(narrator(world, "narrator.exchange", place_view={
        "call": "exchange", "here": {"cat": "The Grotto", "octopus": "The Grotto"}, "here_words": {"cat": "along the cold stones"}}))
    own = here.split("## Each resident's own map")[1]
    assert "(along the cold stones)" in own and "The Grotto" not in own and "Octopus" not in own


def test_no_orphan_heading_when_nobody_is_on_the_map(world):
    view = {"call": "resolve", "here": {"cat": "somewhere else"}, "toward": {"cat": "The Study"}}
    text = places_block(narrator(world, "narrator.resolve", place_view=view))
    assert text.startswith("## What each place holds\n") and "\n\n\n" not in text and "### Approaching The Study" in text
    assert places_block(narrator(world, "narrator.resolve", place_view={**view, "toward": {}})) is None


def test_the_exchange_role_is_multinatural_only():
    blocks = vctx.load_context_map()["contexts"]["narrator.exchange"]["blocks"]
    assert {"id": "narrator_exchange_multinatural", "mode": "multinatural"} in blocks


def test_the_link_survives_a_rewrite_and_a_fold():
    items = [{"id": str(i), "kind": "visited", "description": f"Line {i}.", vrmap.DETAILS_KEY: [f"d{i}"],
              "experiences": [{"episode_id": "episode-001", "experience": "Seen."}]} for i in (1, 2)]
    place = {"id": "p", "place": "The Dock", "knowledge": items, "spatial_relationships": []}
    change = {"replace": [1, 2], "kind": "visited", "description": "One line.",
              "experiences": [{"episode_id": "episode-002", "experience": "Again."}]}
    [after], _ = vrmap.apply_edits([place], {"append": [], "revise": [
        {"replace": [1], "knowledge": {"append": [], "revise": [change]}}]}, resident="cat", episode=2,
        allowed={"episode-001", "episode-002"}, known_residents=set())
    assert after["knowledge"][0][vrmap.DETAILS_KEY] == ["d1", "d2"]


def test_a_full_night_gives_each_resident_only_their_own_line(sandbox):
    wb, story, ep_dir, _ = sandbox
    lines = {"cat": KNOT, "axolotl": {**KNOT, "resident": "The Axolotl", "as_met": "Weed drags on the ladder's last rung."},
             "octopus": {"place": "The Study", "resident": "The Octopus", "as_met": OCTOPUS_LINE}}
    seen = {}
    summary = run(sandbox, replies({"append": list(lines.values()), "revise": []}, seen=seen))
    assert summary["mode"] == "applied"
    shared, characters = vctx.load_characters(wb)
    ledger = json.loads((story / "state/ledger.json").read_text(encoding="utf-8"))
    ids = {line["resident"]: addition["id"] for place in vplaces.load(story)["places"].values()
           for addition in place["additions"] for line in addition["lines"]}
    for resident in summary["resident_replies"]:
        sent = "\n".join(m["content"] for label, messages in seen.items() if label.endswith(f".resident.{resident}") for m in messages)
        on_map = json.dumps(characters[resident]["world"]["known_places"], ensure_ascii=False)
        for other, line in lines.items():
            assert (line["as_met"] in on_map) == (other == resident), (resident, other)
            # The Record call reads no map, so look at the growth call too.
            assert (line["as_met"] in sent) == (other == resident), (resident, other)
        assert vrmap.DETAILS_KEY not in sent
        if resident in lines:
            assert "[newly gathered from tonight's visit" in sent and ids[resident] in on_map and ids[resident] not in sent
            rows = ledger["residents"][resident]["map_history"]
            assert sum(ids[resident] in json.dumps(row) for row in rows) == 1
        else:
            assert "newly gathered" not in sent


@pytest.mark.parametrize("context,extra", [("resident.system", {}), ("resident.opening", {})])
def test_no_resident_prompt_holds_anothers_line_or_note(world, context, extra):
    story, characters = world
    details, written = night(empty(), append=[KNOT, {"place": "The Study", "resident": "The Octopus", "as_met": OCTOPUS_LINE}])
    copy_in(characters, details, written)
    own = {"cat": CAT_LINE, "octopus": OCTOPUS_LINE}
    for resident in characters:
        text = vctx.assemble_context(context, worldbuilding=WB, story_dir=story, resident_id=resident,
                                     characters_override=characters, **extra).verbatim
        for other, line in own.items():
            assert other == resident or line not in text
        assert not [other for other in characters if other != resident and f"{other} note on" in text]
        if context == "resident.system" and resident in own:
            assert own[resident] in text


def test_a_changed_line_is_shown_to_that_residents_chronicler_only(sandbox):
    wb, story, _, _ = sandbox
    details, _ = night(empty(), append=[KNOT])
    (story / "state").mkdir(parents=True, exist_ok=True)
    (story / vplaces.STATE_PATH).write_text(vplaces.dump(details), encoding="utf-8")
    before = vctx.load_characters(wb)[1]["cat"]["world"]["known_places"]
    seen = {}
    run(sandbox, replies({"append": [], "revise": [{**KNOT, "number": 1, "as_met": "The knot is gone."}]}, seen=seen))
    shown = [label for label, messages in seen.items() if ".resident." in label and "The knot is gone." in messages[0]["content"]]
    assert set(shown) == {"chronicler.resident.cat"} or set(shown) == {"chronicler.resident.cat", "chronicler.resident.cat.verify"}
    prompt = seen["chronicler.resident.cat"][0]["content"]
    assert "### Place lines updated outwardly tonight" in prompt and "- **The Dock:** The knot is gone." in prompt
    assert vctx.load_characters(wb)[1]["cat"]["world"]["known_places"] == before

"""Stage 3: naming a place's relationships, the literalism check, and the meeting of two webs (invented records)."""
import copy
import json
import shutil
import urllib.error
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import config
import venus_chronicler as vchron
import venus_context as vctx
import venus_currents as vc
import venus_grammar
import venus_links as vlinks
import venus_meeting as vmeet
import venus_memory as vm
import venus_narrator as vnarr
import venus_night as vn
import venus_places as vplaces
import venus_relationships as vrel
import venus_resident_map as vrmap
import venus_worlding as vworld
from test_place_receivers import WB, narrator, place_entry, places_block, world  # noqa: F401
from test_venus_narrator import first_contact_stub
from test_venus_places import KNOT, NAMES, empty, night
from test_world_passes import run, sandbox, scripted  # noqa: F401

BLOCK_TEXT = vctx.load_block_text()
PLACES = vctx.load_places(WB)
SEED = (WB / "seed.md").read_text(encoding="utf-8")
ALL_PLACES = vctx.seed_places_list(SEED)
PRIVATE = "HOW I KNOW"
SENSED = "SENSED ONLY HERE"


def item(n, know=(1,)):
    return {"how_you_know": list(know), "relationship": f"Tie {n} holds. It pulls.", "how_it_is_sensed": f"{SENSED} {n}.",
            "affordances": f"Rest {n}.", "mattering": f"Matter {n}.", "what_remains_true": f"Stays {n}."}


def record(place="The Dock", count=2, **extra):
    return {"kind": "place", "entity": place, "lines": ["A line."], "fingerprint": f"print {place}", "items": [item(n) for n in range(1, count + 1)],
            "unused_lines": [], "check": {"status": "passed"}, **extra}


def named(*places):
    return {"version": 1, "records": {f"place:{place}": record(place) for place in places}}


STEPS = ["1", "landscape", "2", "choose", "turn-1", "gather"]  # for a place of one line


@pytest.fixture(autouse=True)
def no_grammar_helper(monkeypatch):
    monkeypatch.setattr(venus_grammar, "open", lambda: None)


@pytest.fixture(autouse=True)
def no_things(monkeypatch, request):
    if "world_file" not in request.node.name:
        monkeypatch.setattr(vmeet, "load_things", lambda worldbuilding: [])


def meeting_reply(schema, mark="Version.", name=""):
    """A reply in the schema's own shape: every list as short as it may be, its rows numbered in order."""
    if schema["type"] == "object":
        return {key: meeting_reply(held, mark, key) for key, held in schema["properties"].items()}
    if schema["type"] == "array":
        made = [meeting_reply(schema["items"], mark) for _ in range(schema.get("minItems", 0))]
        return [{**row, **({"number": schema["items"]["properties"]["number"]["enum"][n]} if "number" in row else {})} if isinstance(row, dict) else row
                for n, row in enumerate(made)]
    return schema["enum"][0] if "enum" in schema else PRIVATE if name.startswith("how_you_know") else f"{mark} {name}"


def version(mark="Version.", ident="v1", episode=1, place="The Dock", card="", **extra):
    return {"id": ident, "episode": episode, "round": 1, "card": card, "relationships_fingerprint": f"print {place}",
            "relationships": [{"number": 1, "how_you_know": PRIVATE, "how_they_entangle": f"{mark} entangle", "how_it_manifests": f"{mark} manifest"}],
            "how_you_know_places": PRIVATE, "known_connections_places": f"{mark} places", "what_it_has_become": f"{mark} become", **extra}


def cat(*places, **relationships):
    return {"body": {"physical_vocabulary": ["Soft paws."]}, "personality": {"temperament": ["Wary first."]},
            "world": {"known_places": [place_entry("cat", place) for place in places], "knowledge": []}, "relationships": relationships}


def ready(character, place="The Dock", **kw):
    given = dict(resident="cat", name="the Cat", character=character, place=place, relationships=named("The Dock"),
                 links={"version": 1, "records": {}}, memories=[], entries=[], details=empty(), places_toml=PLACES, block_text=BLOCK_TEXT,
                 residents=NAMES, company=[], mood="wary.")
    return vmeet.prepare(**{**given, **kw})


def asked(worlding, wrong=lambda answer: [], reply=lambda step, made: meeting_reply(made)):
    """Every step's question, by its name, with what came of them."""
    seen = {}

    def ask(step, opening, made):
        text, schema, check = made
        seen[step] = (vworld.plain(text, vworld.called(PLACES)), schema, opening)
        answer = reply(step, schema)
        assert check(answer) == []
        return answer
    return seen, worlding.write(ask, wrong)


# ---- 12. Prompts are the approved files ----

@pytest.mark.parametrize("name", ["name-relationships.md", "two-webs-meet.md", "literalism-guess.md", "literalism-match.md",
                                  "literalism-revise.md", "cues.toml"])
def test_prompts_are_copied_exactly(name):
    assert (vrel.PROMPTS / name).read_bytes() == (config.REPO / "docs" / "world-building-prompts" / name).read_bytes()


# ---- 5. Step 1 ----

def test_the_source_is_numbered_with_lasting_changes_and_additions_and_unused_lines_are_told():
    details, _ = night(empty(), append=[KNOT])
    anchored = {"where": [{"type": "place", "id": "The Dock"}], "active": True}
    entries = [{"id": "we-001", "kind": "lasting_change", "text": "A plank is gone.", **anchored},
               {"id": "we-002", "kind": "phenomenon", "text": "Fog tonight.", **anchored}]
    lines = vrel.place_lines("The Dock", {"The Dock": ["A dock.", "Rope hangs.", "A lamp swings."]}, details, entries, NAMES)
    assert lines == ["A dock.", "Rope hangs.", "A lamp swings.", "A plank is gone.", f"{NAMES['cat']}: {KNOT['as_met']}"]
    source = {"kind": "place", "entity": "The Dock", "lines": lines}
    got = vrel.name_relationships(source, caller=lambda label, messages, schema: {"parsed": {"items": [item(1, (1, 3)), item(2, (4,))]}},
                                  system="", label="x")
    assert got["unused_lines"] == [2, 5] and got["fingerprint"] == vrel.fingerprint(lines)
    text, _ = vrel.relationships_message(source)
    assert "4. A plank is gone." in text and "{" not in text


def test_a_place_is_read_from_its_written_lines_and_never_cut_up(tmp_path):
    text = "A dock. Rope hangs; a lamp swings."
    assert vrel.described(tmp_path, {"The Dock": text}) == {"The Dock": [text]}
    (tmp_path / "place-lines.toml").write_text('"The Dock" = ["Rope hangs. It creaks; it drips.", "A lamp swings."]', encoding="utf-8")
    assert vrel.described(tmp_path, {"The Dock": text, "The Deep": text}) == {
        "The Dock": ["Rope hangs. It creaks; it drips.", "A lamp swings."], "The Deep": [text]}


def test_step_one_names_the_place_unless_the_setting_says_otherwise(monkeypatch):
    source = {"kind": "place", "entity": "The Dock", "lines": ["A line."]}
    asked = (config.REPO / "docs" / "world-building-prompts" / "name-relationships.md").read_text(encoding="utf-8").strip()
    asked = asked.replace("{kind}", "place").replace("{numbered_description}", "1. A line.")
    assert vrel.relationships_message(source)[0] == asked.replace("{entity}", "The Dock")
    monkeypatch.setattr(config, "place_meeting_settings", lambda: {"step_1_unnamed": True})
    assert vrel.relationships_message(source)[0] == asked.replace("{entity}", "this place") and "Dock" not in vrel.relationships_message(source)[0]


def test_a_changed_source_only_marks_the_old_list_out_of_date():
    state = {"version": 1, "records": {"place:The Dock": {**record(), "fingerprint": vrel.fingerprint(["A line."])}}}
    same, changed = ({"place:The Dock": {"lines": lines}} for lines in (["A line."], ["A line.", "A new one."]))
    before = copy.deepcopy(state)
    assert vrel.mark_out_of_date(state, same, 2) == [] and state == before
    assert vrel.mark_out_of_date(state, changed, 3) == ["place:The Dock"]
    assert state["records"]["place:The Dock"]["items"] == before["records"]["place:The Dock"]["items"]
    assert state["records"]["place:The Dock"]["out_of_date"]["new_lines"] == ["A new one."]
    assert vrel.mark_out_of_date(state, changed, 4) and state["records"]["place:The Dock"]["out_of_date"]["episode"] == 3


# ---- 6. The literalism check ----

def checker(match, told=(1, 2), calls=None):
    def caller(label, messages, schema):
        if calls is not None:
            calls.append((label, messages))
        if label.endswith(".guess"):
            return {"parsed": {"guesses": ["a pier", "a boat"], "gave_it_away": list(told)}}
        if label.endswith(".match"):
            assert schema["properties"]["match"]["enum"] == [*ALL_PLACES, "none of these"]
            return {"parsed": {"match": match}}
        return {"parsed": {"sentences": [{"number": n, "rewritten": f"NEW {n}."} for n in told]}}
    return caller


def test_the_check_rewrites_only_when_the_first_guess_is_the_real_place():
    for match in ("none of these", "The Study"):
        calls, kept = [], record()
        check = vrel.literalism_check(kept, "The Dock", ALL_PLACES, caller=checker(match, calls=calls), system="SYS", label="x")
        assert check["status"] == "passed" and kept == record() and len(calls) == 2
    calls, changed = [], record()
    check = vrel.literalism_check(changed, "The Dock", ALL_PLACES, caller=checker("The Dock", told=(2, 4), calls=calls), system="SYS", label="x")
    assert check["status"] == "revised" and [row["before"] for row in check["revised"]] == ["It pulls.", "Rest 1."]
    assert changed["items"][0] == {**item(1), "relationship": "Tie 1 holds. NEW 2.", "affordances": "NEW 4."} and changed["items"][1] == item(2)
    guess, match, revise = (messages for _, messages in calls)
    assert [m["role"] for m in guess] == ["user"] == [m["role"] for m in match] and revise[0] == {"role": "system", "content": "SYS"}
    assert "The Dock" not in guess[0]["content"] + revise[1]["content"] and "pier" not in revise[1]["content"]


def test_the_check_is_skipped_and_says_so_for_anything_but_a_place():
    check = vrel.literalism_check({**record(), "kind": "happening"}, "x", ALL_PLACES, caller=None, system="", label="x")
    assert check["status"] == "skipped" and "happening" in check["reason"]


# ---- 12. The command ----

def test_the_command_saves_each_place_skips_saved_ones_and_writes_one_page(tmp_path):
    story, out, asked = tmp_path / "story", tmp_path / "out", []
    story.mkdir()

    def caller(label, messages, schema):
        asked.append(label)
        if label.startswith("world.relationships.place-the-dock.guess"):
            raise RuntimeError("cut off")
        if label.count(".") == 2:
            return {"parsed": {"items": [item(1)]}}
        return checker("none of these")(label, messages, schema)

    first = vrel.run(WB, story, out, caller)
    assert len(first["done"]) == 17 and [row.split(": ")[0] for row in first["failed"]] == ["place:The Dock"]
    asked.clear()
    again = vrel.run(WB, story, out, lambda label, messages, schema: asked.append(label) or checker("none of these")(label, messages, schema))
    assert again == {"done": ["place:The Dock"], "kept": first["done"], "failed": []}
    assert asked == ["world.relationships.place-the-dock.guess", "world.relationships.place-the-dock.match"]  # step 1 itself was saved
    page = (out / "relationships.md").read_text(encoding="utf-8")
    assert all(f"## {place}\n" in page for place in ALL_PLACES) and "no relationship used this line" in page and "a pier" in page
    assert not (story / vrel.STATE_PATH).exists()
    assert vrel.apply(story, out) == (18, []) and set(vrel.load(story)["records"]) == {f"place:{place}" for place in ALL_PLACES}


def test_apply_leaves_out_and_names_a_record_whose_check_did_not_succeed(tmp_path):
    out = tmp_path / "out"
    (out / "records").mkdir(parents=True)
    for n, status in enumerate(("passed", "revised", "skipped", "failed", "waiting")):
        (out / "records" / f"{n}.json").write_text(json.dumps({"key": f"place:{status}", **record(check={"status": status})}), encoding="utf-8")
    assert vrel.apply(tmp_path, out) == (3, ["place:failed", "place:waiting"])
    assert set(vrel.load(tmp_path)["records"]) == {"place:passed", "place:revised", "place:skipped"}


@pytest.mark.parametrize("at", ["", ".guess"])
def test_a_lost_connection_stops_the_command_which_goes_on_from_there(tmp_path, at):
    def caller(label, messages, schema):
        asked.append(label)
        if down and label == f"world.relationships.place-the-dock{at}":
            raise urllib.error.URLError("refused")
        return {"parsed": {"items": [item(1)]}} if label.count(".") == 2 else checker("none of these")(label, messages, schema)

    asked, down, out = [], True, tmp_path / "out"
    with pytest.raises(urllib.error.URLError):
        vrel.run(WB, tmp_path, out, caller, only="The Dock")
    assert len(asked) == (2 if at else 1)  # not asked again at once
    asked, down = [], False
    assert vrel.run(WB, tmp_path, out, caller, only="The Dock")["done"] == ["place:The Dock"]
    assert ("world.relationships.place-the-dock" in asked) is (at == "")


# ---- 7. The six steps ----

def test_the_steps_run_in_order_and_only_the_transforming_ones_have_no_opening():
    seen, made = asked(ready(cat("The Dock")))
    assert list(seen) == STEPS and [step for step in seen if not seen[step][2]] == ["turn-1"]
    assert all("{" not in text for text, _, _ in seen.values())
    assert set(made) == {"where_it_sits", "relationships", "what_it_is", "each_thing", "what_it_has_become"}
    assert [set(row) for row in made["relationships"]] == [{"number", "how_you_know", "how_they_entangle", "how_it_manifests"}] * 2
    assert not any(PRIVATE in text for text, _, _ in seen.values())  # how they know never reaches a later step


def test_no_place_is_called_by_its_proper_name():
    near = PLACES["The Dock"]["neighbours"]
    seen, _ = asked(ready(cat("The Dock", *near)))
    for text, _, _ in seen.values():
        assert not any(name in text for name in ALL_PLACES if name not in ("The Deep",)) or "note on" in text
    assert vworld.plain("The Dock creaks. Near The Dock and The Root Hollow.", vworld.called(PLACES)).startswith("The dock creaks. Near the dock and the ")


def test_only_places_they_know_are_on_the_map_they_are_given():
    near = PLACES["The Dock"]["neighbours"][0]
    lines = "\n".join(vmeet.map_lines("The Dock", cat("The Dock", near), PLACES))
    assert f"- It opens onto {near}." in lines
    assert not any(other in lines for other in ALL_PLACES if other not in ("The Dock", near))


def test_everyone_and_everything_on_their_sheet_is_there_once_and_empty_groups_say_so():
    character = cat("The Dock", octopus={"regard": "Warm.", "ways": ["You nap close."]})
    character["world"]["knowledge"] = ["A bell lies below."]
    worlding = ready(character, company=["octopus"])
    assert worlding.connected["residents"] == [f"- {NAMES['octopus']}: Warm. You nap close."] and worlding.connected["other"].count("- A bell lies below.") == 1
    text = asked(ready(cat("The Dock")))[0]["2"][0]
    assert all(line in text for line in ("### Places\n\n- None yet.", "### Residents\n\n- Nobody yet.", "### Other things\n\n- Nothing yet."))


def test_a_line_is_asked_again_with_the_same_words_and_then_flagged():
    spoiled = [["a resident"], []]
    seen, made = asked(ready(cat("The Dock")), wrong=lambda answer: spoiled.pop(0))
    assert seen["turn-1"][0] == seen["turn-1-again-1"][0] and made["each_thing"][0]["asked_again"] == 1 and "still_amiss" not in made["each_thing"][0]
    seen, made = asked(ready(cat("The Dock")), wrong=lambda answer: ["a resident"])
    assert [step for step in seen if step.startswith("turn")] == ["turn-1", "turn-1-again-1", "turn-1-again-2"] and made["each_thing"][0]["still_amiss"] == ["a resident"]


def test_a_group_of_every_line_or_the_same_group_twice_is_dropped():
    worlding = ready(cat("The Dock"), relationships={"records": {"place:The Dock": {**record(), "lines": ["One.", "Two.", "Three."]}}})
    reply = meeting_reply(worlding.relationships()[1])
    reply["groups"] = [{**reply["the_whole"], "lines": lines} for lines in ([2, 1], [1, 2], [3, 2, 1])]
    assert [(row["is"], row["lines"]) for row in worlding.in_order(reply)] == [
        ("line", [1]), ("line", [2]), ("line", [3]), ("group", [1, 2]), ("whole", [1, 2, 3])]


@pytest.mark.parametrize("who,life", [("the Cat", "in_a_cat_life"), ("the Octopus", "in_an_octopus_life"), ("the Inkblob", "in_an_inkblob_life")])
@pytest.mark.parametrize("kind", ["place", "thing", "happening"])
def test_the_steps_fit_every_kind_and_creature(kind, who, life):
    worlding = vworld.Worlding(kind=kind, entity="this one", lines=["A line."], name=who, map_lines=["- Near the dock."], body_and_temperament=["Soft."],
                               connected={"places": [], "residents": [], "other": []}, already=["- New."], mood="wary.", company="nobody.")
    seen, _ = asked(worlding)
    assert life in seen["landscape"][0] and life in seen["choose"][0] and all("{" not in text for text, _, _ in seen.values())
    assert who == "the Octopus" or "octopus" not in json.dumps([text for text, _, _ in seen.values()]).lower()


def test_cards_are_off_and_when_on_never_repeat_for_a_resident(monkeypatch):
    assert config.place_meeting_settings()["card_chance"] == 0
    assert all(vmeet.deal_card(cat("The Dock"), absent_companion=True, seed=str(n)) is None for n in range(50))
    monkeypatch.setattr(config, "place_meeting_settings", lambda: {"card_chance": 1.0})
    character = cat("The Dock", "The Study")
    character["world"]["known_places"][0][vrmap.VERSION_KEY] = version(card="contrary", episode=1)
    character["world"]["known_places"][1][vrmap.VERSION_KEY] = version(card="reversal", episode=3)
    dealt = {vmeet.deal_card(character, absent_companion=False, seed=str(n)) for n in range(200)}
    assert "reversal" not in dealt and "borrowed_presence" not in dealt and "contrary" in dealt
    assert "borrowed_presence" in {vmeet.deal_card(character, absent_companion=True, seed=str(n)) for n in range(200)}

def test_what_a_neighbour_has_become_for_them_is_shown_and_asked_about():
    near = PLACES["The Dock"]["neighbours"][0]
    character = cat("The Dock", near)
    character["world"]["known_places"][1][vrmap.VERSION_KEY] = version("Near.", what_this_place_is_to_me="A long back.")
    seen, made = asked(ready(character))
    said = vworld.called(PLACES)[near]
    assert f": Near. become" in seen["landscape"][0] and "`known_connections_places`" in seen["landscape"][0] and "belongs to the same landscape" in seen["choose"][0]
    assert f"- {said[0].upper()}{said[1:]}, which opens onto this place: Near. become A long back." in seen["2"][0]
    assert "known_connections_places" in made and PRIVATE not in seen["landscape"][0]
    alone, made = asked(ready(cat("The Dock", near)))
    assert "known_connections_places" not in alone["landscape"][0] + alone["choose"][0] and "known_connections_places" not in made


def test_what_they_did_there_is_what_they_noticed_and_how_they_took_it():
    beats = [{"i_began": "I DID this."}, {"other_did": "An arm uncoils.", "i_read": "It wants company.", "i_did": "I ANSWERED."},
             {"other_did": "A smear reaches out.", "landed": "steady and clear"}]
    met = vm.exchange_record(1, "cat", exchange_id="ex1", place="The Dock", with_who="octopus", beats=beats)
    text = asked(ready(cat("The Dock"), memories=[met]))[0]["2"][0]
    assert "\n- An arm uncoils. It wants company. A smear reaches out.\n" in text
    assert not any(words in text for words in ("I began", "I DID", "I ANSWERED", "How I took it", "steady and clear"))
    assert "I began: I DID this." in met["text"]  # the memory itself is as it was


# ---- 10. Wandered places ----

def test_a_wandered_place_is_only_ever_called_by_the_residents_words():
    near = PLACES["The Dock"]["neighbours"][0]
    character = cat(near)
    character["world"]["known_places"].append(vrmap.wandered_entry("cat", episode=1, where_i_go="toward the slap of water", canonical="The Dock"))
    seen, _ = asked(ready(character))
    told = "\n".join(text for text, _, _ in seen.values())
    assert "the dock" not in told.lower() and "This is the Cat's first time here." in told
    # Met from the other side, the wandered place goes by their words there too.
    seen, _ = asked(ready(character, place=near, relationships=named(near, "The Dock")))
    told = "\n".join(text for text, _, _ in seen.values())
    assert "- toward the slap of water, which opens onto this place: Tie 1" in told and "the dock" not in told.lower()
    character["world"]["known_places"][1][vrmap.VERSION_KEY] = version()
    lines = "\n".join(vmeet.narrator_lines("resolve", character, "the Cat", "The Dock", PLACES, BLOCK_TEXT))
    assert "toward the slap of water" in lines and "The Dock" not in lines


def test_a_wandered_places_own_lines_do_not_name_it():
    character = cat()
    character["world"]["known_places"].append(vrmap.wandered_entry("cat", episode=1, where_i_go="toward the slap of water", canonical="The Dock"))
    held = {"records": {"place:The Dock": {**record(), "lines": ["The dock is lit.", "Water laps under the Dock."]}}}
    assert ready(character, relationships=held).lines == ["This place is lit.", "Water laps under this place."]


# ---- The grammar helper ----

def helper(tmp_path, body):
    script = tmp_path / "helper"
    script.write_text(f"#!{sys.executable}\n{body}", encoding="utf-8")
    script.chmod(0o755)
    return venus_grammar.Grammar(script)


@pytest.mark.parametrize("body", ["raise SystemExit(1)", "import time; time.sleep(30)", "print('{\"error\": \"no\"}', flush=True)\nimport time; time.sleep(30)"])
def test_a_grammar_helper_that_dies_hangs_or_cannot_read_fails_soon(tmp_path, monkeypatch, body):
    monkeypatch.setattr(venus_grammar, "WAIT", 2)
    held = helper(tmp_path, body)
    with pytest.raises(venus_grammar.GrammarFailed):
        held.wrong({}, ["The Cat"])
    held.close()


def test_a_night_goes_on_without_the_grammar_helper_and_says_so(tmp_path, monkeypatch):
    class Broken:
        def wrong(self, answer, residents):
            raise venus_grammar.GrammarFailed("gone")
    monkeypatch.setattr(venus_grammar, "open", lambda: Broken())
    [made] = play(tmp_path, monkeypatch)[0]["residents"]["cat"]["place_versions"]
    assert made["version"]["checked_for_residents"] is False and made["version"]["what_it_has_become"]


# ---- 9. Who reads it ----

def test_the_narrator_reads_all_but_the_entangling_here_and_only_the_gist_next_door(world, monkeypatch):
    _, characters = world
    near = PLACES["The Dock"]["neighbours"][0]
    characters["cat"]["world"]["known_places"] = [place_entry("cat", "The Dock"), place_entry("cat", near)]
    characters["cat"]["world"]["known_places"][0][vrmap.VERSION_KEY] = version("Here.", what_this_place_is_to_me="It is mine.")
    characters["cat"]["world"]["known_places"][1][vrmap.VERSION_KEY] = version("Near.")
    characters["octopus"]["world"]["known_places"][0][vrmap.VERSION_KEY] = version("Octopus.")
    monkeypatch.setattr(config, "place_meeting_settings", lambda: {"narrator_reads": "manifests"})
    view = {"call": "resolve", "here": {"cat": "The Dock"}}
    text = places_block(narrator(world, "narrator.resolve", place_view=view))
    for part in ("Here. manifest", "Here. places", "Here. become", "It is mine.", f"- {near}: Near. become"):
        assert part in text
    assert "entangle" not in text and "Near. manifest" not in text and "Octopus." not in text and PRIVATE not in text
    judge = places_block(narrator(world, "narrator.judge", place_view={**view, "call": "judge"}))
    assert "Here." not in (judge or "")
    monkeypatch.setattr(config, "place_meeting_settings", lambda: {"narrator_reads": "whole"})
    text = places_block(narrator(world, "narrator.resolve", place_view=view))
    assert "Here. entangle Here. manifest" in text and "Here. places" in text and PRIVATE not in text
    monkeypatch.setattr(config, "place_meeting_settings", lambda: {"narrator_reads": "what_it_has_become"})
    monkeypatch.setitem(vmeet.NARRATOR_READS, "resolve", {"neighbours": None})
    text = places_block(narrator(world, "narrator.resolve", place_view=view))
    assert "Here. become" in text and "Here. manifest" not in text and "Here. places" not in text and "Near." not in text


def test_first_contact_gets_notes_bonds_and_continuing_encounters_in_multinatural_only(world):
    story, characters = world
    characters["cat"]["relationships"] = {"octopus": {"regard": "Warm.", "ways": ["You nap close."]}, "axolotl": {"regard": "Shy."}}
    catch = {"resident": "cat", "place": "The Dock", "happening": "Hum", "strength": "full", "text": "A hum."}
    data = {"catches": [catch, {**catch, "happening": "Tap"}], "views": {"cat": [{"experience": "It circles you.", "what_remains_open": None}]}}

    def shown(mode):
        return vctx.assemble_context("narrator.first_contact", worldbuilding=WB, story_dir=story, characters_override=characters,
                                     perspective_mode=mode, narrator_data=data).verbatim

    text = shown("multinatural")
    assert all(text.count(line) == 1 for line in ("cat note on The Dock.", f"- {NAMES['octopus']}: Warm. You nap close.\n- {NAMES['axolotl']}: Shy.",
                                                     "It circles you."))
    plain = shown("situated_knowledge")
    assert "Warm." not in plain and "note on" not in plain and "It circles" not in plain


def test_situated_mode_shows_no_version_to_anyone(world):
    story, characters = world
    plain = {}
    for held in (False, True):
        if held:
            characters["cat"]["world"]["known_places"][0][vrmap.VERSION_KEY] = version("Here.")
        common = dict(worldbuilding=WB, story_dir=story, characters_override=characters, perspective_mode="situated_knowledge")
        view = {"here": {"cat": "The Dock", "octopus": "The Dock"}}
        catch = {"resident": "cat", "place": "The Dock", "happening": "Hum", "strength": "full", "text": "A hum."}
        plain[held] = {
            **{call: vctx.assemble_context(f"narrator.{call}", **common, active_residents=["cat", "octopus"], narrator_data={
                "speaker": "cat", "listener": "octopus", "place": "The Dock", "place_view": {"call": call, **view}}).verbatim
               for call in ("judge", "exchange", "resolve")},
            "first contact": vctx.assemble_context("narrator.first_contact", **common, narrator_data={"catches": [catch]}).verbatim,
            "system": vctx.assemble_context("resident.system", **common, resident_id="cat").verbatim,
            "round": vctx.assemble_context("resident.round", **common, resident_id="cat", round_data={"place": "The Dock"}).verbatim}
    assert plain[False] == plain[True] and "what_this_place_is_to_me" not in json.dumps(plain)
    # The same reading in the other mode does change, so the comparison above can fail.
    common["perspective_mode"] = "multinatural"
    assert "Here. become" in vctx.assemble_context("narrator.exchange", **common, active_residents=["cat", "octopus"], narrator_data={
        "speaker": "cat", "listener": "octopus", "place": "The Dock", "place_view": {"call": "exchange", **view}}).verbatim


def test_the_residents_own_map_shows_what_it_became_then_their_answer(world):
    story, characters = world
    held = characters["cat"]["world"]["known_places"][0]
    common = dict(worldbuilding=WB, story_dir=story, characters_override=characters, perspective_mode="multinatural", resident_id="cat")
    held[vrmap.VERSION_KEY] = version("Here.", what_this_place_is_to_me="It is mine.")
    text = vctx.assemble_context("resident.system", **common).verbatim
    assert "### The Dock\n- Here. become\n- It is mine.\n\n**A memory of The Dock, before it changed.** You remember this as the world existed for you then, although that existence has changed since:\n- cat note on The Dock." in text and PRIVATE not in text


# ---- 8. On the map ----

def test_a_new_version_replaces_the_old_one_which_becomes_a_memory_and_twice_is_once():
    characters = {"cat": cat("The Dock")}
    old, new = version("Old.", "v1", what_this_place_is_to_me="Mine."), version("New.", "v2", episode=2)
    characters["cat"]["world"]["known_places"][0][vrmap.VERSION_KEY] = old
    episode = {"residents": {"cat": {"place_versions": [{"place": "The Dock", "version": new}, {"place": "The Study", "version": new}]}}}
    changed, [memory], [unplaced] = vmeet.apply_versions(characters, episode, BLOCK_TEXT)
    relabelled = {**BLOCK_TEXT, "place_meeting": {**BLOCK_TEXT["place_meeting"], "memory_answer": "{place}: {text} {answer}"}}
    assert vmeet.memory_of(old, "cat", "The Dock", "the slapping place", relabelled)["text"] == "the slapping place: Old. become Mine."
    assert changed == {"cat"} and vrmap.version_at(characters["cat"], "The Dock") == new and unplaced["place"] == "The Study"
    assert memory["text"] == "Old. become Mine." and memory["visible_to"] == ["cat"] and memory["episode"] == 1
    assert vmeet.apply_versions(characters, episode, BLOCK_TEXT)[:2] == (set(), [])
    assert vmeet.in_use(characters, {"cat": ["The Dock", "The Study"]}) == {"cat": {"The Dock": new}}
    found = vm.recall([memory], resident_id="cat", mode="search", recent_count=0, query_text="Old become Mine", query_tags=["dock"], embedder=None, min_score=0.0)
    assert [m.record["id"] for m in found.memories] == ["place-version-v1"]


def test_a_version_survives_map_edits_and_stays_out_of_what_models_and_history_see():
    current = [{**place_entry("cat", "The Dock"), vrmap.VERSION_KEY: version()}, place_entry("cat", "The Study")]
    said = [{"episode_id": "episode-002", "experience": "It creaked."}]
    note = {"kind": "visited", "description": "It creaks.", "experiences": said}
    edits = {"append": [], "revise": [{"replace": [1], "place": "The Dock", "experiences": said, "knowledge": {"append": [note], "revise": []},
                                      "spatial_relationships": {"append": [], "revise": []}}]}
    after, history = vrmap.apply_edits(current, edits, resident="cat", episode=2, allowed={"episode-002"}, known_residents=set())
    assert after[0][vrmap.VERSION_KEY] == version() and PRIVATE not in json.dumps(history)
    merge = {"append": [], "revise": [{"replace": [1, 2], "place": "The Dock", "experiences": said, "knowledge": [note], "spatial_relationships": []}]}
    after, history = vrmap.apply_edits(current, merge, resident="cat", episode=2, allowed={"episode-002"}, known_residents=set())
    assert after[0][vrmap.VERSION_KEY] == version() and PRIVATE not in json.dumps(history)
    assert PRIVATE not in json.dumps(vrmap.model_view(current)) + json.dumps(vrmap.history_baseline(current[0]))
    assert vrmap.VERSION_KEY in current[0]


def test_the_chronicler_puts_it_on_the_saved_map_and_nothing_private_reaches_a_model(sandbox):
    wb, story, ep_dir, _ = sandbox
    path = ep_dir / "episode.json"
    episode = json.loads(path.read_text(encoding="utf-8"))
    place = "The Study"
    old = version("Old.", "v0", place=place)
    shared, characters = vctx.load_characters(wb)
    vrmap.entry_at(characters["cat"], place)[vrmap.VERSION_KEY] = old
    sheet = wb / "characters" / "cat.toml"
    sheet.write_text(vchron.dump_character_toml(characters["cat"], shared, sheet.read_text(encoding="utf-8")), encoding="utf-8")
    written = asked(ready(cat("The Dock")), wrong=lambda answer: ["a resident"])[1]
    new = {**version("New.", "v1", place=place, what_this_place_is_to_me="It hums to me."), **written, "checked_for_residents": True}
    episode["residents"]["cat"]["place_versions"] = [{"place": place, "why": "changed", "version": new}]
    path.write_text(json.dumps(episode), encoding="utf-8")
    (story / "state").mkdir(exist_ok=True)
    (story / vrel.STATE_PATH).write_text(vrel.dump(named(place)), encoding="utf-8")
    seen = {}
    summary = run(sandbox, scripted(seen=seen))
    assert vrmap.version_at(vctx.load_characters(wb)[1]["cat"], place) == new
    assert any(record["id"] == "place-version-v0" for record in vm.load_memory_store(story))
    assert summary["place_worlds"]["relationships_out_of_date"] == [f"place:{place}"]
    assert "out_of_date" in vrel.load(story)["records"][f"place:{place}"]
    assert PRIVATE not in json.dumps(seen)
    vchron.restore_archive_before(story, wb, 1)
    assert vrmap.version_at(vctx.load_characters(wb)[1]["cat"], place) == old


def test_undoing_a_night_takes_back_the_older_nights_memory_and_it_can_be_applied_again(sandbox, tmp_path):
    wb, story, _, div = sandbox
    place, sheet = "The Study", wb / "characters" / "cat.toml"

    def play_night(number, made):
        ep_dir = tmp_path / f"night-{number}-{len(list(tmp_path.iterdir()))}"
        ep_dir.mkdir()
        (ep_dir / "episode.json").write_text(json.dumps({
            "episode": number, "perspective_mode": "multinatural", "dice_seed": number, "rounds": [], "active_residents": [], "happenings": [],
            "residents": {"cat": {"place_versions": [{"place": place, "why": "first", "version": made}]}}}), encoding="utf-8")
        (ep_dir / "memory-records.jsonl").write_text(json.dumps(
            {"id": f"own-{number}", "episode": number, "kind": "perceived", "perspective": "cat", "visible_to": ["cat"], "places": [place],
             "characters": ["cat"], "tags": [], "text": "A drip."}) + "\n", encoding="utf-8")
        assert vchron.run_chronicler(ep_dir=ep_dir, divination={**div, "happenings": []}, worldbuilding=wb, story_dir=story, apply=True, no_embed=True,
                                     caller=scripted(), verbose=False, rerender_transcript=False)["mode"] == "applied"

    def saved():
        return {path.name: path.read_text(encoding="utf-8") for path in [sheet, *(story / "memories").iterdir()]}

    play_night(1, version("Old.", "v1", episode=1, place=place))
    after_one = saved()
    play_night(2, version("New.", "v2", episode=2, place=place))
    after_two = saved()
    assert "place-version-v1" in after_two["episode-001.jsonl"] and "own-2" in after_two["episode-002.jsonl"]
    vchron.restore_archive_before(story, wb, 2)
    assert saved() == after_one
    play_night(2, version("New.", "v2", episode=2, place=place))
    assert saved() == after_two


# ---- 7, 9, 11. In the night ----

def play(tmp_path, monkeypatch, *, mode="multinatural", broken=False, relationships=("The Study",), prepare=None, name="ep", through=lambda reply: reply, happenings=(), needs=1, event_needs=1):
    settings = config.place_meeting_settings()
    monkeypatch.setattr(config, "place_meeting_settings", lambda: {**settings, "arrival_needs": needs, "event_needs": event_needs})
    monkeypatch.setattr(config, "perspective_mode", lambda: mode)
    monkeypatch.setattr(vnarr.config, "memory_settings", lambda: {"mode": "recent", "recent_count": 3})
    wb, story = tmp_path / "wb", tmp_path / "story"
    if not wb.exists():
        shutil.copytree(WB, wb)
        shared, characters = vctx.load_characters(wb)
        for slug, character in characters.items():
            character["world"]["known_places"] = [place_entry(slug, "The Study"), place_entry(slug, "The Porch")]
            if prepare:
                prepare(slug, character)
            sheet = wb / "characters" / f"{slug}.toml"
            sheet.write_text(vchron.dump_character_toml(character, shared, sheet.read_text(encoding="utf-8")), encoding="utf-8")
        (story / "memories").mkdir(parents=True)
        (story / "state").mkdir()
        (story / vrel.STATE_PATH).write_text(vrel.dump(named(*relationships)), encoding="utf-8")
    calls, sent, schemas = [], {}, {}

    def caller(label, messages, schema):
        calls.append(label)
        sent[label], schemas[label] = "\n".join(m["content"] for m in messages), schema
        who = label.split(".")[0]
        if ".lost_part." in label:   # an arm can come back in any round
            return {"parsed": {"what_i_do": "I curl tighter."}, "raw": {}, "seconds": 0.1}
        if label.startswith("narrator.meet."):
            if broken:
                raise RuntimeError("no valid JSON")
            reply = meeting_reply(schema, f"FOR {label.split('.')[2].upper()}")
        elif label.startswith("continuity_check."):
            reply = {"candidates": []}
        elif label.startswith("narrator.first_contact"):
            return first_contact_stub(messages)
        elif label.startswith("narrator.navigation"):
            reply = {"pull": "Home.", "left_behind": None, "fitting_places": ["The Study"], "reason": "Here."}
        elif label.endswith(".opening"):
            reply = {"where_i_go": "The Study", "my_opening": f"{who} settles in.", "parting_gesture": None}
        elif ".round" in label:
            reply = {"notices": [{"notice": n, "how_i_read_it": "It is near.", "why": "My ears turn."}
                                 for n in range(1, schema["properties"]["notices"].get("minItems", 0) + 1)], "what_i_do": f"{who} goes on.", "move_to": None, "meanwhile": "Easy."}
            if "what_this_place_is_to_me" in schema["properties"]:
                reply["what_this_place_is_to_me"] = f"{who}'s own answer."
        elif label.startswith("narrator.judge"):
            reply = {"action_judgments": [], "holding_checks": [], "exchanges": [], "contests": [], "keen_on": []}
        elif label.startswith("narrator.resolve"):
            reply = {"outcomes": [{"resident": who, "new_place": "The Study", "outcome": "You stay.", "holding_reaction": None,
                                   "visible_activity": "Staying.", "conditions_add": [], "conditions_clear": []} for who in ("cat", "octopus")],
                     "happening_updates": [], "resident_happening_views": [], "room_events": [], "scene_summary": "Quiet.",
                     "episode_settled": True, "settled_reason": "Quiet."}
        elif label.endswith(".journal"):
            reply = {"entry": "Quiet.", "thoughts_on_others": [], "what_lingers": "Quiet.", **({"links": []} if "links" in schema["properties"] else {})}
        else:
            raise AssertionError(label)
        return {"parsed": reply, "raw": {}, "seconds": 0}

    episode = vnarr.run_episode(divination={"sky_and_weather": "Mist.", "venus_message": "", "happenings": list(happenings)}, source_label="test", episode_num=2,
                                seed=7, residents_override=["cat", "octopus"], min_rounds=2, max_rounds=2, worldbuilding=wb, story_dir=story,
                                out_dir=tmp_path / name, no_embed=True, caller=through(caller), verbose=False)
    return episode, calls, sent, schemas


def test_first_time_in_a_place_it_is_written_shown_answered_and_read_by_the_narrator(tmp_path, monkeypatch):
    episode, calls, sent, schemas = play(tmp_path, monkeypatch)
    assert [c for c in calls if c.startswith("narrator.meet")] == [f"narrator.meet.{who}.r1.{step}" for who in ("cat", "octopus") for step in STEPS] + ["narrator.meet.octopus.r1.reach"]   # its arms reach by themselves
    [made] = episode["residents"]["cat"]["place_versions"]
    assert made["why"] == "first" and made["version"]["what_this_place_is_to_me"] == "cat's own answer."
    # A home place on the first night is not told as new.
    assert "cat note on the study." in sent["narrator.meet.cat.r1.2"].replace("The Study", "the study") and "first time here" not in sent["narrator.meet.cat.r1.2"]
    assert "Who is with the Cat: the Octopus." in sent["narrator.meet.cat.r1.2"]
    assert "FOR CAT what_it_has_become" in sent["cat.round1"] and "FOR OCTOPUS" not in sent["cat.round1"]
    assert next(iter(schemas["cat.round1"]["properties"])) == "what_this_place_is_to_me" and "what_this_place_is_to_me" not in schemas["cat.round2"]["properties"]
    resolve = sent["narrator.resolve.r1"]
    assert "FOR CAT what_it_has_become" in resolve and "FOR OCTOPUS what_it_has_become" in resolve and "cat's own answer." in resolve
    listed = sent["cat.round1"].rsplit("Return JSON with:", 1)[1]
    assert listed.strip().startswith("- `what_this_place_is_to_me`:")
    assert sent["cat.round2"].rsplit("Return JSON with:", 1)[1].strip().startswith("- `meanwhile`:") and "place_answer_field" not in json.dumps(sent)
    others = {label: text for label, text in sent.items() if not label.startswith("narrator.meet")}
    assert not any(PRIVATE in text for text in others.values()) and SENSED not in json.dumps(sent)
    assert not any("FOR OCTOPUS" in text for label, text in others.items() if label.startswith("cat."))


class SavedReplies:
    """What `venus_currents.resumable` keeps between two runs of one command: each reply, by its whole request."""
    def __init__(self, folder):
        self.folder, self.seen = folder, {}
        folder.mkdir(exist_ok=True)

    def call(self, request, make):
        digest = vm.sha256_text(json.dumps(request, sort_keys=True))
        nth = self.seen[digest] = self.seen.get(digest, 0) + 1
        path = self.folder / f"{digest}-{nth}.json"
        if not path.exists():
            path.write_text(json.dumps(make()), encoding="utf-8")
        return json.loads(path.read_text(encoding="utf-8"))


def test_a_lost_connection_cuts_the_night_off_and_the_same_command_goes_on_from_there(tmp_path, monkeypatch):
    """Through the real model caller and its saved replies; only the network is replaced."""
    reached, down = [], True

    def through(reply):
        def call(label, messages, schema):
            def send(request):
                reached.append(label)
                if down and label == "narrator.meet.octopus.r1.choose":
                    raise urllib.error.URLError("refused")
                return {"message": {"content": json.dumps(reply(label, messages, schema)["parsed"])}, "done_reason": "stop"}
            monkeypatch.setattr(vc, "_send", send)
            return vnarr._default_ollama_caller("gemma4:26b", 65536, 0.8, False)(label, messages, schema)
        return call

    monkeypatch.setattr(vc, "_RUN", SavedReplies(tmp_path / "kept"))
    with pytest.raises(urllib.error.URLError):
        play(tmp_path, monkeypatch, through=through)
    assert reached[-2:] == ["narrator.meet.octopus.r1.2", "narrator.meet.octopus.r1.choose"] and not (tmp_path / "ep" / "episode.json").exists()
    before, down = list(reached), False
    reached.clear()
    monkeypatch.setattr(vc, "_RUN", SavedReplies(tmp_path / "kept"))
    episode, *_ = play(tmp_path, monkeypatch, through=through)
    assert reached[0] == "narrator.meet.octopus.r1.choose" and not set(reached) & set(before[:-1])
    assert "places_not_met" not in episode
    assert all(len(episode["residents"][who]["place_versions"]) == 1 for who in ("cat", "octopus"))


def test_a_place_named_anew_keeps_its_version_and_says_it_waits(tmp_path, monkeypatch):
    held = version("Kept.", place="The Study", relationships_fingerprint="older")
    episode, calls, sent, schemas = play(tmp_path, monkeypatch, prepare=lambda slug, character: character["world"]["known_places"][0].update(
        {vrmap.VERSION_KEY: copy.deepcopy(held)}))
    assert not any(c.startswith("narrator.meet") for c in calls) and "what_this_place_is_to_me" not in schemas["cat.round1"]["properties"]
    assert episode["places_not_met"] == [{"resident": who, "place": "The Study", "round": 1, "reason": "changed, waiting on wording"}
                                         for who in ("cat", "octopus")]
    assert "Kept. become" in sent["narrator.resolve.r1"] and "place_versions" not in episode["residents"]["cat"]


def test_what_was_noticed_is_saved_apart_from_the_finished_memory(tmp_path, monkeypatch):
    monkeypatch.setattr(vnarr.vdice.Dice, "d20", lambda self: 20)
    play(tmp_path, monkeypatch, happenings=[{"name": "Drip", "where": "The Study", "what_begins": "A drip.", "how_it_can_be_sensed": [
        {"from": "The Study", "what": "A slow drip.", "edge": "A tick."}]}])
    kept = [json.loads(line) for line in (tmp_path / "ep" / "memory-records.jsonl").read_text(encoding="utf-8").splitlines()]
    noticed = next(row for row in kept if row["kind"] == "perceived" and row["perspective"] == "cat")
    caught = noticed["account"][0]["noticed"]
    assert vm.own_account(noticed) == f"{caught} It is near. My ears turn."
    assert noticed["text"].endswith(f"I noticed: {caught} How I made sense of it: It is near. How it felt: My ears turn.")
    assert vm.own_account({"text": "Finished."}) == "Finished."


def test_rerunning_a_night_makes_the_same_version_and_a_kept_one_is_not_made_again(tmp_path, monkeypatch):
    first = play(tmp_path, monkeypatch)[0]["residents"]["cat"]["place_versions"]
    again = play(tmp_path, monkeypatch, name="again")[0]["residents"]["cat"]["place_versions"]
    assert first == again
    wb = tmp_path / "wb"
    shared, characters = vctx.load_characters(wb)
    assert vmeet.apply_versions(characters, {"residents": {"cat": {"place_versions": first}}}, BLOCK_TEXT)[0] == {"cat"}
    assert vmeet.wants_meeting(characters["cat"], "The Study", named("The Study")) is None
    renamed = named("The Study")
    renamed["records"]["place:The Study"]["fingerprint"] = "another"
    assert vmeet.wants_meeting(characters["cat"], "The Study", renamed) == "changed"
    sheet = wb / "characters" / "cat.toml"
    sheet.write_text(vchron.dump_character_toml(characters["cat"], shared, sheet.read_text(encoding="utf-8")), encoding="utf-8")
    episode, calls, sent, _ = play(tmp_path, monkeypatch, name="third")
    assert "narrator.meet.cat.r1.1" not in calls and "narrator.meet.octopus.r1.1" in calls and "FOR CAT what_it_has_become" in sent["narrator.resolve.r1"]
    assert "cat's own answer." in sent["cat.opening"]  # on their own map from now on


def test_a_failed_meeting_leaves_the_place_as_it_is_and_is_recorded(tmp_path, monkeypatch):
    episode, calls, sent, schemas = play(tmp_path, monkeypatch, broken=True)
    assert calls.count("narrator.meet.cat.r1.1") == calls.count("narrator.meet.cat.r1.1.retry") == 1 and "narrator.meet.cat.r2.1" not in calls
    assert "place_versions" not in episode["residents"]["cat"] and "what_this_place_is_to_me" not in schemas["cat.round1"]["properties"]
    assert [(row["resident"], row["place"]) for row in episode["places_not_met"]] == [("cat", "The Study"), ("octopus", "The Study")]
    assert "no valid JSON" in episode["places_not_met"][0]["reason"] and episode["residents"]["cat"]["journal"]


def test_a_place_whose_relationships_are_not_named_is_left_as_it_is(tmp_path, monkeypatch):
    episode, calls, *_ = play(tmp_path, monkeypatch, relationships=())
    assert not any(c.startswith("narrator.meet") for c in calls) and "not been named" in episode["places_not_met"][0]["reason"]


def test_situated_mode_meets_nothing(tmp_path, monkeypatch):
    episode, calls, sent, schemas = play(tmp_path, monkeypatch, mode="situated_knowledge")
    assert not any(c.startswith("narrator.meet") for c in calls) and "places_not_met" not in episode
    assert set(vn.round_schema(0, [])["properties"]) <= set(schemas["cat.round1"]["properties"]) and "links" not in schemas["cat.journal"]["properties"]


# ---- A happening ----

STONE = {"id": "episode-002/happening-1", "name": "The Warm Stone", "where": "The Study", "what_begins": "A stone in the study gives off warmth.",
         "how_it_can_be_sensed": [{"from": "The Study", "what": "Warmth comes off a stone.", "edge": "Something is warm."}]}
MET = [f"narrator.meet_happening.{{}}.r1.warm-stone.{step}" for step in STEPS]


class Cutter:
    def lines(self, entity, text, kind):
        return [text]

    def wrong(self, answer, residents):
        return []


def happen(tmp_path, monkeypatch, *, outcome="full", grammar=True, broken=False, relationships=("The Dock",), through_pages=lambda caller: caller, **kw):
    """One happening in the room with both; every catch comes out as `outcome`."""
    if grammar:
        monkeypatch.setattr(venus_grammar, "open", lambda: Cutter())
    real = vnarr.vdice.Dice.catch

    def catch(self, *args, **kwargs):
        rolled = real(self, *args, **kwargs)
        rolled.outcome = outcome
        return rolled
    monkeypatch.setattr(vnarr.vdice.Dice, "catch", catch)
    monkeypatch.setattr(vnarr.vmis, "THINGS_NARRATED", ())

    def through(caller):
        def call(label, messages, schema):
            if label.startswith("narrator.meet_happening."):
                through.sent[label] = "\n".join(m["content"] for m in messages)
                if broken:
                    raise RuntimeError("no valid JSON")
                return {"parsed": meeting_reply(schema, f"STONE FOR {label.split('.')[2].upper()}"), "raw": {}, "seconds": 0}
            return caller(label, messages, schema)
        return call
    through.sent = {}
    return (*play(tmp_path, monkeypatch, relationships=relationships, through=lambda caller: through(through_pages(caller)), happenings=[copy.deepcopy(STONE)], **kw), through.sent)


def test_a_happening_is_written_once_before_the_turn_of_whoever_catches_it_in_full(tmp_path, monkeypatch):
    episode, calls, sent, _, meeting = happen(tmp_path, monkeypatch)
    who = [r for r in ("cat", "octopus") if episode["residents"][r].get("met_versions")]
    assert who and list(meeting) == [label.format(r) for r in who for label in MET]
    for r in who:
        [row] = episode["residents"][r]["met_versions"]
        assert row["id"] == STONE["id"] and row["version"]["what_it_has_become"] == f"STONE FOR {r.upper()} what_it_has_become"
        # It reaches them through what the Narrator says they catch, never as a section of its own.
        assert row["version"]["what_it_has_become"] in sent["narrator.first_contact.r1"] and "STONE FOR" not in sent[f"{r}.round1"]
        assert row["version"]["what_it_has_become"] in sent["narrator.resolve.r1"] and row["version"]["what_it_has_become"] in sent["narrator.resolve.r2"]
    assert PRIVATE not in json.dumps(sent)


def test_a_faint_edge_of_a_happening_is_not_yet_a_meeting(tmp_path, monkeypatch):
    episode, *_, meeting = happen(tmp_path, monkeypatch, outcome="edge")
    assert not meeting and not any(info.get("met_versions") for info in episode["residents"].values())


@pytest.mark.parametrize("how, said", [({"broken": True}, "JSON"), ({"grammar": False}, "not set up")])
def test_a_happening_that_cannot_be_written_is_told_as_it_is_and_the_report_says_so(tmp_path, monkeypatch, how, said):
    episode, *_ = happen(tmp_path, monkeypatch, **how)
    missed = [row for row in episode["places_not_met"] if row.get("happening")]
    assert missed and all(row["happening"] == "The Warm Stone" for row in missed) and len(missed) == len({row["resident"] for row in missed})
    assert not any(info.get("met_versions") for info in episode["residents"].values())


def test_situated_mode_meets_no_happening(tmp_path, monkeypatch):
    assert not happen(tmp_path, monkeypatch, mode="situated_knowledge")[-1]


def test_a_happening_met_on_an_earlier_night_is_not_written_again(tmp_path, monkeypatch):
    held = {"version": 1, "residents": {}}
    vmeet.keep_met(held, {"residents": {r: {"met_versions": [{"id": STONE["id"], "name": "The Warm Stone",
                                                                           "version": {"what_it_has_become": f"KEPT {r}"}}]} for r in ("cat", "octopus")}})
    monkeypatch.setattr(vmeet, "load_met", lambda story: copy.deepcopy(held))
    _, _, sent, _, meeting = happen(tmp_path, monkeypatch)
    assert not meeting and "KEPT cat" in sent["narrator.resolve.r1"] and "KEPT octopus" in sent["narrator.resolve.r1"]


def test_a_happening_somewhere_they_do_not_know_is_not_named_for_them(monkeypatch):
    monkeypatch.setattr(venus_grammar, "open", lambda: Cutter())
    given = dict(resident="cat", name="the Cat", happening={**STONE, "where": "The Dock", "what_begins": "Under the dock a stone is warm."},
                 relationships=named("The Dock"), links={"version": 1, "records": {}}, memories=[], entries=[], details=empty(), places_toml=PLACES,
                 block_text=BLOCK_TEXT, residents=NAMES, company=[], mood="wary.")
    unknown = vmeet.prepare_happening(character=cat("The Study"), **given)
    assert unknown.lines == ["Under this place a stone is warm."] and "Dock" not in " ".join(unknown.map_lines)
    known = vmeet.prepare_happening(character=cat("The Dock"), **given)
    assert known.lines == ["Under the dock a stone is warm."] and known.map_lines[0].startswith("- In ") and known.connected["places"]
    assert known.already == ["- This is the Cat's first time meeting this happening."]


def test_a_nights_happenings_are_kept_by_id_and_twice_is_once(tmp_path):
    night = {"residents": {"cat": {"met_versions": [{"id": "h", "name": "H", "version": {"id": "v"}}]}, "octopus": {}}}
    state = vmeet.load_met(tmp_path)
    vmeet.keep_met(state, night)
    once = copy.deepcopy(state)
    vmeet.keep_met(state, night)
    assert state == once == {"version": 1, "residents": {"cat": {"h": {"id": "v"}}}}


def test_a_hint_and_then_the_whole_is_said_once_in_the_humans_words(tmp_path, monkeypatch):
    rolls = iter(["edge", "edge"])   # both in round 1; then in full
    real = vnarr.vdice.Dice.catch

    def catch(self, *args, **kwargs):
        rolled = real(self, *args, **kwargs)
        rolled.outcome = next(rolls, "full")
        return rolled
    monkeypatch.setattr(vnarr.vdice.Dice, "catch", catch)
    _, _, sent, _ = play(tmp_path, monkeypatch, relationships=(), happenings=[copy.deepcopy(STONE)])
    words = "Before, you had only caught a hint of this; now, you catch it whole:"
    assert words not in sent["cat.round1"] and sent["cat.round2"].count(words) == 1


SEEDLING = {"id": "potted-seedling", "name": "the potted seedling", "where": "The Study", "where_it_is": "On the windowsill in The Study.",
            "near": ["The Study", "The Dock"], "lines": ["A seedling sits in a pot."], "met": {"cat": "You nap beside"}}


def test_a_thing_is_written_the_first_time_someone_is_where_it_is_after_the_place_and_from_it(tmp_path, monkeypatch):
    monkeypatch.setattr(vmeet, "load_things", lambda wb: [copy.deepcopy(SEEDLING), {**copy.deepcopy(SEEDLING), "id": "bell", "name": "the bell", "where": "The Dock"}])
    made = {}

    def through(caller):
        def call(label, messages, schema):
            if label.startswith("narrator.meet_thing."):
                made[label] = "\n".join(m["content"] for m in messages)
                return {"parsed": meeting_reply(schema, f"SEED FOR {label.split('.')[2].upper()}"), "raw": {}, "seconds": 0}
            return caller(label, messages, schema)
        return call
    episode, calls, sent, _ = play(tmp_path, monkeypatch, through=through)
    assert list(made) == [f"narrator.meet_thing.{who}.r1.potted-seedling.{step}" for who in ("cat", "octopus") for step in STEPS]
    assert "FOR CAT what_it_has_become" in made["narrator.meet_thing.cat.r1.potted-seedling.landscape"]
    assert [row["name"] for row in episode["residents"]["cat"]["met_versions"]] == ["the potted seedling"]
    assert "SEED FOR CAT what_it_has_become" in sent["narrator.resolve.r1"] and "SEED FOR CAT" not in sent["cat.round1"]


def test_what_a_resident_already_does_with_a_thing_is_told_as_that():
    character = cat("The Study")
    character["world"]["knowledge"] = ["You nap beside the pot.", "Venus is bright."]
    w = vmeet.prepare_thing(resident="cat", name="the Cat", character=character, thing=SEEDLING, relationships=named("The Study"), links={"version": 1, "records": {}},
                            memories=[], entries=[], details=empty(), places_toml=PLACES, block_text=BLOCK_TEXT, residents=NAMES, company=[], mood="wary.")
    assert w.already == ["- You nap beside the pot."] and w.connected["other"] == ["- Venus is bright."]
    assert w.kind == "thing" and w.map_lines[0] == "- On the windowsill in The Study." and "Dock" not in w.map_lines[1]


def test_every_thing_in_the_world_file_is_somewhere_real_and_its_met_lines_are_on_the_sheets():
    _, characters = vctx.load_characters(WB)
    for thing in vmeet.load_things(WB):
        assert thing["where"] in PLACES and all(place in PLACES for place in thing["near"]) and thing["lines"]
        for who, begins in thing["met"].items():
            assert any(line.startswith(begins) for line in characters[who]["world"]["knowledge"]), (who, begins)


def test_nothing_is_found_until_the_worlds_relationships_have_been_named(tmp_path, monkeypatch):
    monkeypatch.setattr(venus_grammar, "open", lambda: Cutter())
    monkeypatch.setattr(vmeet, "load_things", lambda wb: [copy.deepcopy(SEEDLING)])
    episode, calls, *_ = play(tmp_path, monkeypatch, relationships=(), happenings=[copy.deepcopy(STONE)])
    assert not any(label.startswith("narrator.meet") for label in calls) and not episode.get("places_not_met", [])[2:]


# ---- What is past is told as past ----

MEMORY = "You remember this as the world existed for you then, although that existence has changed since:"


def test_when_a_place_changes_in_the_evening_the_opening_instructions_change_with_it(tmp_path, monkeypatch):
    seen = {}

    def through(caller):
        def call(label, messages, schema):
            if label in ("cat.opening", "cat.round1", "cat.round2"):
                seen[label] = messages[0]["content"]
            return caller(label, messages, schema)
        return call
    play(tmp_path, monkeypatch, through=through)
    note = "- cat note on The Study."
    assert note in seen["cat.opening"] and MEMORY not in seen["cat.opening"]
    for later in (seen["cat.round1"], seen["cat.round2"]):
        assert later.count(note) == 1 and later.index("FOR CAT what_it_has_become") < later.index(MEMORY) < later.index(note)
    before, after = seen["cat.opening"].split("### The Study")[0], seen["cat.round1"].split("### The Study")[0]
    assert before == after and seen["cat.opening"].split("## What you know")[1] == seen["cat.round1"].split("## What you know")[1]


def test_nothing_becomes_anything_before_the_episode_it_starts_in(tmp_path, monkeypatch):
    settings = config.place_meeting_settings()
    monkeypatch.setattr(config, "place_meeting_settings", lambda: {**settings, "from_episode": 3})   # the test evening is episode 2
    episode, calls, *_ = play(tmp_path, monkeypatch, happenings=[copy.deepcopy(STONE)])
    assert not any(label.startswith("narrator.meet") for label in calls) and not episode.get("places_not_met")


def test_an_arrival_rolls_for_what_a_place_becomes(tmp_path, monkeypatch):
    assert config.place_meeting_settings()["arrival_needs"] == 16
    rolled = {who: vnarr.vdice.Dice(7) for who in ("cat", "octopus")}
    natural = {who: (dice.place_becomes(who, "The Study", 2, 1), dice.log[-1]["natural"])[1] for who, dice in rolled.items()}
    low, high = sorted(natural, key=natural.get)
    assert natural[low] < natural[high]
    episode, calls, sent, _ = play(tmp_path, monkeypatch, needs=natural[high])
    assert {label.split(".")[2] for label in calls if label.startswith("narrator.meet.")} == {high}
    assert not episode["residents"][low].get("place_versions") and "what_it_has_become" not in sent[f"{low}.round1"]
    rolls = [r for r in json.loads((tmp_path / "ep/dice-rolls.json").read_text(encoding="utf-8"))["rolls"] if r["kind"] == "place arrival"]
    assert {r["who"]: r["outcome"] for r in rolls} == {high: "becomes something", low: "stays as it is"} and len(rolls) == 2   # once a night


def test_something_happening_there_gives_a_place_another_roll(tmp_path, monkeypatch):
    assert config.place_meeting_settings()["event_needs"] == 13
    never = 21   # past what a d20 can show
    episode, calls, sent, _, meeting = happen(tmp_path, monkeypatch, relationships=("The Study",), needs=never)
    rolls = [r for r in json.loads((tmp_path / "ep/dice-rolls.json").read_text(encoding="utf-8"))["rolls"] if r["kind"] == "place event"]
    assert [(r["who"], r["inputs"]["event"]) for r in rolls] == [("cat", STONE["name"]), ("octopus", STONE["name"])]   # one each, though it is caught again
    [made] = episode["residents"]["cat"]["place_versions"]
    assert made["version"]["event"] == STONE["name"] and "### How this place meets you\n" in sent["cat.round1"] and "as you arrive" not in sent["cat.round1"]
    # The place comes first, and what happens there grows from it.
    assert any("FOR CAT what_it_has_become" in text for label, text in meeting.items() if ".cat." in label)
    assert calls.index("narrator.meet.cat.r1.gather") < calls.index("cat.round1")


def test_an_event_changes_nothing_when_its_roll_is_low(tmp_path, monkeypatch):
    _, calls, _, _, meeting = happen(tmp_path, monkeypatch, relationships=("The Study",), needs=21, event_needs=21)
    assert not meeting and not [label for label in calls if label.startswith("narrator.meet.")]
    rolls = json.loads((tmp_path / "ep/dice-rolls.json").read_text(encoding="utf-8"))["rolls"]
    assert [r["who"] for r in rolls if r["kind"] == "happening meeting"] == ["cat", "octopus"]   # once a night each


def test_the_last_step_has_the_whole_map(monkeypatch):
    monkeypatch.setattr(config, "perspective_mode", lambda: "multinatural")
    character = cat("The Study", "The Porch", "The Dock")
    for place, text in (("The Porch", "PORCH NOW"), ("The Dock", "DOCK NOW"), ("The Study", "STUDY BEFORE")):
        vrmap.entry_at(character, place)[vrmap.VERSION_KEY] = version(text)
    assert vmeet.farther_off(character, ["The Porch", "The Study"]) == {"The Dock": "DOCK NOW become"}
    made = vmeet.vworld.Worlding(kind="place", entity="The Study", lines=["x"], name="the Cat", map_lines=["- It opens onto the porch."], body_and_temperament=[],
                                 connected={}, already=[], mood="calm.", company="nobody.", become={"The Porch": "PORCH NOW"}, farther={"The Dock": "DOCK NOW"})
    land = {"where_it_sits": "SITS", "known_connections_places": "FITS"}
    text = made.gather("WHOLE", [], land)[0]
    order = [text.index(part) for part in ("- It opens onto the porch.", "PORCH NOW", "places farther off already are for the Cat", "DOCK NOW", "SITS", "FITS", "WHOLE", "one coherent landscape")]
    assert order == sorted(order)
    made.become, made.farther = {}, {}
    alone = made.gather("WHOLE", [], land)[0]
    assert "already are" not in alone and "known_connections_places" not in alone and "SITS" in alone and "{" not in alone


def test_about_a_quarter_of_arrivals_change_a_place_and_other_dice_are_left_alone():
    won = sum(vnarr.vdice.Dice(seed).place_becomes("cat", "The Dock", 2, 16) for seed in range(4000))
    assert 900 < won < 1100
    one, two = vnarr.vdice.Dice(5), vnarr.vdice.Dice(5)
    one.place_becomes("cat", "The Dock", 2, 16)
    assert [one.d20() for _ in range(9)] == [two.d20() for _ in range(9)]


def test_notes_from_since_the_change_are_not_told_as_past():
    entry = {**place_entry("cat", "The Dock"), vrmap.VERSION_KEY: version("Here.")}
    at = entry[vrmap.VERSION_KEY]["episode"]
    entry["knowledge"].append({"description": "Later.", "experiences": [{"episode_id": f"episode-{at:03d}", "experience": "x"}]})
    assert vmeet.remembered(entry) == (["Later."], ["cat note on The Dock."])
    entry.pop(vrmap.VERSION_KEY)
    assert vmeet.remembered(entry) == (["cat note on The Dock.", "Later."], [])


def test_an_arm_reaches_only_for_what_is_there_now(monkeypatch):
    monkeypatch.setattr(config, "perspective_mode", lambda: "multinatural")
    held = {"The Study": {"within_reach": ["a jar on the shelf", "a cold pane"], "small_things": ["a jar"], "holds_fast": ["the basin's rim"]}}
    assert vmeet.reachable(held["The Study"]) == ["a jar on the shelf", "a cold pane", "the basin's rim"]
    character = cat("The Study")
    assert vmeet.in_reach(character, "The Study", held)["small_things"] == ["a jar"]
    made = version("Here.", within_reach={"a jar on the shelf": "a round snail shell", "a cold pane": "a sheet of ice", "the basin's rim": "a reef ledge"})
    vrmap.entry_at(character, "The Study")[vrmap.VERSION_KEY] = made
    assert vmeet.in_reach(character, "The Study", held) == {"within_reach": ["a round snail shell", "a sheet of ice"], "small_things": ["a round snail shell"], "holds_fast": ["a reef ledge"]}
    made["within_reach"] = {}   # the step failed: nothing to touch, and never the old things
    assert not any(vmeet.in_reach(character, "The Study", held).values())


def test_a_memory_from_before_the_change_is_framed_and_the_place_is_told_whole_once(world):
    story, characters = world
    vrmap.entry_at(characters["cat"], "The Dock")[vrmap.VERSION_KEY] = {**version("Here."), "episode": 5, "how_it_was": ["Plain boards."]}
    rec = lambda n, e: SimpleNamespace(record={"id": n, "episode": e, "kind": "perceived", "text": f"Told {n}.", "places": ["The Dock"]}, score=1, semantic_score=1,  # noqa: E731
                                       matched_tags=[], matched_terms=[], why="")
    found = SimpleNamespace(memories=[rec("a", 2), rec("b", 3), rec("c", 5)], blocked_by_visibility=[], below_threshold=0, over_budget=[], mode="recent", total_considered=3)
    ctx = {"block_text": BLOCK_TEXT, "block_text_used": set(), "withheld": [], "perspective_mode": "multinatural", "resident_id": "cat", "characters": characters, "memory_result": found}
    text, _, _ = vctx._gen_recalled_memories(ctx)
    assert text.count("although that existence has changed since this moment.") == 2 and text.count("Here. become") == 1 and text.count("Plain boards.") == 1
    assert text.index("Told a.") < text.index("Plain boards.") < text.index("Here. become") < text.index("Told b.") < text.index("as it is told just above") < text.index("Told c.")


def test_the_narrator_is_told_who_a_place_has_changed_for(tmp_path, monkeypatch):
    _, _, sent, _ = play(tmp_path, monkeypatch)
    text = sent["narrator.resolve.r1"]
    assert "For the Cat and the Octopus, The Study has undergone a transformation" in text
    cats = text.split("### The Study as the Cat knows it")[1].split("\n### ")[0]
    assert cats.index("undergone a transformation") < cats.index("FOR CAT what_it_has_become") < cats.index("This is memory for the Cat now.") < cats.index("cat note on The Study.")


def test_what_a_resident_knew_of_a_thing_is_memory_once_it_has_changed(tmp_path, monkeypatch):
    monkeypatch.setattr(vmeet, "load_things", lambda wb: [copy.deepcopy(SEEDLING)])
    seen = {}

    def prepare(slug, character):
        character["world"]["knowledge"] = ["You nap beside the pot.", "Venus is bright."]

    def through(caller):
        def call(label, messages, schema):
            if label.startswith("narrator.meet_thing."):
                return {"parsed": meeting_reply(schema, "SEED"), "raw": {}, "seconds": 0}
            if label == "cat.round1":
                seen["cat"] = messages[0]["content"]
            return caller(label, messages, schema)
        return call
    play(tmp_path, monkeypatch, prepare=prepare, through=through)
    told = seen["cat"].split("## What you know about this world")[1]
    assert told.index("Venus is bright.") < told.index("SEED what_it_has_become") < told.index(MEMORY) < told.index("You nap beside the pot.")


def test_what_the_evening_already_told_of_a_place_reads_as_past_from_the_moment_it_changes(tmp_path, monkeypatch):
    seen = {}

    def through(caller):
        def call(label, messages, schema):
            if label.startswith("cat.round"):
                seen[label] = "\n".join(m["content"] for m in messages if m["role"] == "user")
            return caller(label, messages, schema)
        return call
    play(tmp_path, monkeypatch, through=through)
    line = "What you were told of The Study before this moment is how the world existed for you then"
    for text in seen.values():   # said once, and still in view on later turns
        assert text.count(line) == 1 and text.index(line) < text.index("FOR CAT what_it_has_become")
    assert set(seen) == {"cat.round1", "cat.round2"}


# ---- The copies made from seed.md ----

class CutsAtStops:
    def lines(self, entity, text, kind):
        return [part.strip() + "." for part in text.split(".") if part.strip()]


def drift_world(tmp_path, monkeypatch):
    monkeypatch.setattr(venus_grammar, "open", CutsAtStops)
    shutil.copy(WB / "seed.md", tmp_path / "seed.md")
    (tmp_path / "place-lines.toml").write_text("# Kept note.\n", encoding="utf-8")
    vrel.write_cut(tmp_path)
    held = vrel.described(tmp_path, vctx.seed_place_descriptions(SEED))
    return {"version": 1, "records": {f"place:{place}": record(place, lines=list(lines)) for place, lines in held.items()}}


def change_the_dock(tmp_path):
    was = vctx.seed_place_descriptions(SEED)["The Dock"]
    (tmp_path / "seed.md").write_text(SEED.replace(was, was + " A bell hangs there."), encoding="utf-8")


def test_a_changed_description_is_noticed_until_its_lines_and_relationships_are_made_again(tmp_path, monkeypatch):
    state = drift_world(tmp_path, monkeypatch)
    assert vrel.drifted(tmp_path, state) == []
    change_the_dock(tmp_path)
    [said] = vrel.drifted(tmp_path, state)
    assert said.startswith("The Dock: its lines")
    assert vrel.write_cut(tmp_path) == ["The Dock"]
    assert (tmp_path / "place-lines.toml").read_text(encoding="utf-8").startswith("# Kept note.\n")
    [said] = vrel.drifted(tmp_path, state)
    assert said.startswith("The Dock: its relationships")


def test_what_play_adds_to_a_place_is_not_drift(tmp_path, monkeypatch):
    state = drift_world(tmp_path, monkeypatch)
    state["records"]["place:The Dock"]["lines"].append("A knot was left on the rail.")
    assert vrel.drifted(tmp_path, state) == []


def test_without_the_helper_only_the_relationships_are_compared(tmp_path, monkeypatch):
    state = drift_world(tmp_path, monkeypatch)
    monkeypatch.setattr(venus_grammar, "open", lambda: None)
    change_the_dock(tmp_path)
    assert vrel.drifted(tmp_path, state) == []
    state["records"]["place:The Dock"]["lines"][0] = "Another line."
    assert len(vrel.drifted(tmp_path, state)) == 1


def test_a_night_stops_before_it_begins_when_a_description_has_moved_on(tmp_path, monkeypatch):
    import venus_pilot
    monkeypatch.setattr(vrel, "load", lambda story: named("The Dock"))
    monkeypatch.setattr(vrel, "drifted", lambda wb, state: ["The Dock: changed"])
    with pytest.raises(ValueError, match="The Dock: changed"):
        venus_pilot._check_drift(tmp_path, tmp_path)
    monkeypatch.setattr(vrel, "drifted", lambda wb, state: [])
    venus_pilot._check_drift(tmp_path, tmp_path)
    monkeypatch.setattr(vrel, "load", lambda story: named())
    monkeypatch.setattr(vrel, "drifted", lambda wb, state: pytest.fail("nothing is named, so there is nothing to compare"))
    venus_pilot._check_drift(tmp_path, tmp_path)

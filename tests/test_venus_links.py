"""Links between saved records and the lookup (tools/venus_links.py), on small invented records."""
import copy
import json
import sys
import urllib.error
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import venus_chronicler as vchron
import venus_context as vctx
import venus_links as vlinks
import venus_places as vplaces
import venus_resident_map as vrmap
from test_place_receivers import WB, place_entry
from test_venus_places import KNOT, NAMES, empty, night
from test_world_passes import empty_record, run, sandbox, scripted, source  # noqa: F401

BLOCK_TEXT = vctx.load_block_text()
PLACES = vctx.load_places(WB)
LITERAL = "A LITERAL heap of wet rope lies on the boards."


def entry(ident, text=LITERAL, place="The Dock", **extra):
    return {"id": ident, "text": text, "where": [{"type": "place", "id": place}], "experiences": [], "history": [],
            "active": True, **extra}


def memory(ident, text, place="The Dock", who="cat", episode=1, **extra):
    return {"id": ident, "episode": episode, "kind": "perceived", "perspective": who, "visible_to": [who],
            "places": [place], "characters": [who], "tags": [], "text": text, **extra}


def cat(*places, knowledge=(), **relationships):
    return {"world": {"known_places": [place_entry("cat", place) for place in places], "knowledge": list(knowledge)},
            "relationships": relationships}


def look(target, character, *, state=None, memories=(), entries=(), details=None, resident="cat", **kw):
    return vlinks.connected(target, resident=resident, character=character, state=state or {"version": 1, "records": {}},
                            memories=list(memories), entries=list(entries), details=details or empty(), places_toml=PLACES,
                            block_text=BLOCK_TEXT, residents=NAMES, **kw)


# ---- What can be picked ----

def test_the_world_list_offers_only_known_names_and_labels_each_thing():
    details, _ = night(empty(), append=[KNOT])
    entries = [entry("we-001"), entry("we-002", active=False), entry("we-003", merged_into="we-001", active=False)]
    choices = vlinks.world_choices(["The Dock", "The Study"], NAMES, details, entries)
    names = [c["choice"] for c in choices]
    assert names[:2] == ["The Dock", "The Study"] and set(NAMES.values()) <= set(names) and "Venus" in names
    assert "we-001" in names and "we-002" not in names and "we-003" not in names
    addition = next(c for c in choices if c["target"].startswith("addition:"))
    assert addition["choice"] == "The Dock 1" and addition["label"] and addition["target"] == f"addition:{details['places']['The Dock']['additions'][0]['id']}"
    text = vlinks.choices_text(choices, BLOCK_TEXT)
    assert "- `we-001`: A LITERAL heap" in text and details["places"]["The Dock"]["additions"][0]["id"] not in text
    schema = vlinks.reply_field(choices)
    assert schema["items"]["enum"] == names
    # A made-up name is never kept.
    assert vlinks.picked(["The Dock", "The Moon", "The Dock", 3], choices) == ["place:The Dock"]


def test_a_places_own_things_can_be_listed_alone():
    details, _ = night(empty(), append=[KNOT])
    things = vlinks.things_at("The Dock", details, [entry("we-001"), entry("we-002", place="The Study")])
    assert [thing["target"].split(":")[0] for thing in things] == ["addition", "entry"] and all(t["label"] for t in things)


def test_a_residents_list_holds_only_what_they_know_by_their_own_words():
    details, _ = night(empty(), append=[KNOT, {"place": "The Dock", "resident": "The Octopus", "as_met": "OCTOPUS ONLY"}])
    character = cat("The Dock", octopus={"regard": "Warm."})
    character["world"]["known_places"].append(vrmap.wandered_entry("cat", episode=1, where_i_go="toward the sour smell", canonical="The Fern Fen"))
    choices = vlinks.resident_choices(character, "cat", NAMES, list(vctx.seed_places_list((WB / "seed.md").read_text(encoding="utf-8"))),
                                      details, met=["axolotl"])
    names = [c["choice"] for c in choices]
    assert names == ["The Dock", "toward the sour smell", NAMES["axolotl"], NAMES["octopus"], "Venus", "The Dock 1"]
    assert vlinks.picked(["toward the sour smell"], choices) == ["place:The Fern Fen"]
    text = vlinks.choices_text(choices, BLOCK_TEXT)
    assert "Fern Fen" not in text and "OCTOPUS ONLY" not in text


# ---- The writers ----

def test_every_writer_picks_in_its_own_reply_and_the_picks_are_saved(sandbox):
    wb, story, ep_dir, _ = sandbox
    record = empty_record()
    record["world_entries"]["append"] = [{"gone_in": "until_changed", "text": "A rail came loose.", "experiences": source(),
                                          "where": [{"type": "place", "id": "The Dock"}], "links": ["The Octopus", "Venus"]}]
    line = "Loose rails sing before rain."

    def override(label):
        if label == vplaces.LABEL:
            return {"append": [{**KNOT, "links": ["we-001", "The Study"]}], "revise": []}
        if label == "chronicler.resident.cat":
            from test_world_passes import resident_and_story_reply
            reply = resident_and_story_reply(label)
            reply["world_knowledge"]["append"] = [{"text": line, "experiences": source(), "links": ["The Dock"]}]
            return reply
        return None

    seen = {}
    summary = run(sandbox, scripted(record=record, seen=seen, override=override))
    assert summary["contained_failures"] == []
    state = vlinks.load(story)
    [addition] = vplaces.additions_at(vplaces.load(story), "The Dock")
    assert state["records"]["entry:we-001"] == ["resident:octopus", "thread:venus"]
    assert state["records"][f"addition:{addition['id']}"] == ["entry:we-001", "place:The Study"]
    assert state["records"][vlinks.knowledge_key("cat", line)] == ["place:The Dock"]
    assert "links" not in json.dumps(vctx.load_characters(wb)[1]["cat"]["world"])
    assert "- `we-001`: A rail came loose." in seen[vplaces.LABEL][0]["content"]
    assert summary["link_picks"]["world"]
    vchron.restore_archive_before(story, wb, 1)
    assert not (story / vlinks.STATE_PATH).exists()


def test_situated_mode_asks_for_no_links(sandbox):
    wb, story, ep_dir, _ = sandbox
    path = ep_dir / "episode.json"
    path.write_text(json.dumps({**json.loads(path.read_text(encoding="utf-8")), "perspective_mode": "situated_knowledge"}), encoding="utf-8")
    seen = {}
    run(sandbox, scripted(seen=seen))
    assert not any("What a record can be joined to" in message["content"] for messages in seen.values() for message in messages)
    assert not (story / vlinks.STATE_PATH).exists()


def test_a_memory_is_linked_by_the_ids_it_already_holds():
    state = {"version": 1, "records": {"memory:m2": ["thread:venus"]}}
    vlinks.note_happenings(state, [{"happening_id": "episode-001/happening-1", "world_entry_id": "we-004"}, {"happening_id": "episode-001/happening-2"}])
    record = memory("m1", "x", characters=["cat", "octopus"], happening_id="episode-001/happening-1", links=["place:The Study"])
    assert vlinks.memory_links(record, state) == ["place:The Dock", "resident:octopus", "entry:we-004", "place:The Study"]
    assert vlinks.memory_links(memory("m2", "x"), state) == ["place:The Dock", "thread:venus"]


# ---- The lookup ----

def test_only_direct_links_are_surfaced():
    near = PLACES["The Dock"]["neighbours"]
    far = next(p for p in PLACES if not p.startswith("_") and p not in near and p != "The Dock")
    character = cat("The Dock", near[0], far, knowledge=["Far places hum."])
    state = {"version": 1, "records": {vlinks.knowledge_key("cat", "Far places hum."): [f"place:{near[0]}", f"place:{far}"]}}
    lines = look("place:The Dock", character, state=state)["places"]
    assert len(lines) == 1 and lines[0].startswith(f"- {near[0]}, which opens onto this place:") and f"- {far}" not in " ".join(lines)
    # A record that names both is one step.
    state["records"][vlinks.knowledge_key("cat", "Far places hum.")] = ["place:The Dock", f"place:{far}"]
    lines = look("place:The Dock", character, state=state)["places"]
    assert any(line.startswith(f"- {far}: cat note on {far}.") for line in lines)


def test_what_it_became_comes_first_then_step_one_and_their_own_ties_never_the_literal_line():
    near = PLACES["The Dock"]["neighbours"][0]
    character = cat("The Dock", near)
    became = look("place:The Dock", character, become=lambda t: ["A long warm back."] if t == f"place:{near}" else [], named=lambda t: ["NAMED"])
    assert became["places"] == [f"- {near}, which opens onto this place: A long warm back."]
    named = look("place:The Dock", character, named=lambda t: ["NAMED"])["places"]
    assert named == [f"- {near}, which opens onto this place: NAMED cat note on {near}."]
    # An entry the resident has no version of, no relationships and no ties for is left out; never told as it is.
    entries = [entry("we-001")]
    assert look("place:The Dock", character, entries=entries)["other"] == []
    assert look("place:The Dock", character, entries=entries, named=lambda t: ["Holds on."] if t == "entry:we-001" else [])["other"] == ["- Holds on."]
    state = {"version": 1, "records": {}, "happenings": {"h1": "we-001"}}
    tie = look("place:The Dock", character, entries=entries, state=state,
               memories=[memory("m", "It tugged at my paw.", place="The Study", happening_id="h1")])
    assert tie["other"] == ["- It tugged at my paw."] and "LITERAL" not in json.dumps(tie)


def test_a_place_not_on_their_map_is_left_out():
    assert look("place:The Dock", cat("The Dock"), named=lambda t: ["NAMED"])["places"] == []


def test_another_resident_is_shown_through_this_ones_ties_only():
    character = cat("The Dock", octopus={"regard": "Warm.", "ways": ["You nap close."]})
    met = memory("m", "We sat.", characters=["cat", "octopus", "axolotl"])
    theirs = memory("o", "OCTOPUS PRIVATE", who="octopus")
    found = look("place:The Dock", character, memories=[met, theirs])
    assert found["residents"] == [f"- {NAMES['octopus']}: Warm. You nap close."] and "PRIVATE" not in json.dumps(found)
    assert look("place:The Dock", character)["residents"] == []
    assert look("place:The Dock", character, present=["octopus"])["residents"]


def test_merged_entries_are_followed_and_faded_ones_stay_out():
    character = cat("The Dock", knowledge=["Rope hums."])
    state = {"version": 1, "records": {vlinks.knowledge_key("cat", "Rope hums."): ["entry:we-001"]}}
    merged = [entry("we-001", active=False, merged_into="we-002"), entry("we-002")]
    assert look("place:The Dock", character, state=state, entries=merged)["other"] == ["- Rope hums."]
    named = look("place:The Dock", character, state=state, entries=merged, named=lambda t: [f"NAMED {t}"])
    assert named["other"] == ["- NAMED entry:we-002 Rope hums."]  # shown as the entry it became
    # The successor has faded: nothing of either is present.
    gone = [merged[0], entry("we-002", active=False)]
    assert look("place:The Dock", character, state=state, entries=gone, named=lambda t: [f"NAMED {t}"])["other"] == []
    # An entry elsewhere that points here is followed to its successor too, and is silent once faded.
    pointing = {"version": 1, "records": {"entry:we-001": ["place:The Dock"]}}
    for entries, shown in ((merged, ["- NAMED entry:we-002"]), (gone, []), ([entry("we-001", place="The Study", active=False)], [])):
        entries = [{**e, "where": [{"type": "place", "id": "The Study"}]} for e in entries]
        assert look("place:The Dock", cat("The Dock"), state=pointing, entries=entries, named=lambda t: [f"NAMED {t}"])["other"] == shown
    faded = [entry("we-001", active=False)]
    found = look("place:The Dock", character, state=state, entries=faded)
    assert found["other"] == [] and state["records"][vlinks.knowledge_key("cat", "Rope hums.")] == ["entry:we-001"]


def test_an_addition_elsewhere_shows_their_own_line_and_nobody_elses():
    details, written = night(empty(), append=[{**KNOT, "place": "The Study"}])
    state = {"version": 1, "records": {f"addition:{written[0]['id']}": ["place:The Dock"]}}
    character = cat("The Dock", "The Study")
    assert look("place:The Dock", character, state=state, details=details)["other"] == []
    vplaces.copy_to_maps({"cat": character}, details, written, residents=["cat"], for_resident=lambda r, text: text)
    assert look("place:The Dock", character, state=state, details=details)["other"] == [f"- {KNOT['as_met']}"]


def test_a_journal_surfaces_only_with_what_its_writer_joined_it_to():
    diary = memory("j", "The whole night.", kind="journal", characters=["cat", "octopus"], links=["thread:venus", "place:The Study"])
    assert look("place:The Dock", cat("The Dock"), memories=[diary])["here"] == ["cat note on The Dock."]  # where it was written is not a link
    found = look("place:The Study", cat("The Dock", "The Study"), memories=[diary])
    assert found["here"] == ["cat note on The Study.", "The whole night."] and found["other"] == ["- Venus: The whole night."]
    tagged = {"version": 1, "records": {"memory:j": ["place:The Dock"]}}
    old = {key: value for key, value in diary.items() if key != "links"}
    assert "The whole night." in look("place:The Dock", cat("The Dock"), memories=[old], state=tagged)["here"]
    many = [memory(f"j{n}", f"Night {n}.", kind="journal", episode=n, links=["place:The Dock"]) for n in range(1, 9)]
    assert look("place:The Dock", cat("The Dock"), memories=many)["here"] == ["cat note on The Dock.", "Night 8.", "Night 7.", "Night 6.", "Night 5."]
    assert look("place:The Dock", cat("The Dock"), memories=[{**many[0], "visible_to": ["octopus"]}])["here"] == ["cat note on The Dock."]


def test_own_ties_to_the_place_drop_codes_opening_words():
    memories = [memory("a", "At The Dock, I noticed: a drip."), memory("j", "The whole night.", kind="journal")]
    here = look("place:The Dock", cat("The Dock"), memories=memories)["here"]
    assert here == ["cat note on The Dock.", "a drip."]


# ---- Tagging ----

def test_tagging_saves_each_reply_skips_saved_ones_and_applies_only_when_told(sandbox, tmp_path):
    wb, story, _, _ = sandbox
    out, asked = tmp_path / "tags", []

    def caller(label, messages, schema):
        asked.append(messages[0]["content"])
        if len(asked) == 3:
            raise RuntimeError("cut off")
        return {"parsed": {"links": ["Venus", "Nowhere"]}}

    total = len(vlinks.untagged(**{k: v for k, v in vlinks._world(wb, story).items() if k not in ("places", "names")}))
    assert total > 3 and vlinks.tag(wb, story, out, caller)["failed"] == 1
    assert len(asked) == total and not (story / vlinks.STATE_PATH).exists()
    fresh = tmp_path / "cut"
    def lost(*_):
        raise RuntimeError("Ollama connection failed") from urllib.error.URLError("refused")

    with pytest.raises(RuntimeError, match="connection"):  # a lost connection stops the command; a rerun goes on from there
        vlinks.tag(wb, story, fresh, lost)
    assert not list(fresh.glob("*.json"))
    assert vlinks.tag(wb, story, out, caller) == {"asked": 1, "kept": total - 1, "failed": 0, "inputs": 0}
    assert "-> thread:venus" in (out / "links.md").read_text(encoding="utf-8")
    assert vlinks.apply_tags(story, out) == total
    assert vlinks.untagged(**{k: v for k, v in vlinks._world(wb, story).items() if k not in ("places", "names")}) == []
    assert set(map(tuple, vlinks.load(story)["records"].values())) == {("thread:venus",)}

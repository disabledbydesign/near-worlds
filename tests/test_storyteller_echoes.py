"""Describing words that keep coming back: found and lifted out by code, chosen between by a small call."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import venus_storyteller as vs  # noqa: E402
import venus_words as vw  # noqa: E402

HEAVY = ("A heavy lamp sways.", "A dark, heavy fog rolls in.", "The kettle ticks, heavy as a bell.", "Its heavy lid settles.")


def page(*texts, **more):
    return [{"place": "The Dock", "segments": [{"passage_id": f"p{n}", "by": "self", "text": t, **more} for n, t in enumerate(texts, 1)]}]


def answer(strongest=(), broken=(), what="colours_a_moment"):
    return {"groups": [{"group": 1, "what_it_is": what, "strongest": list(strongest), "loses_its_sense": list(broken)}]}


@pytest.mark.parametrize("text, root, reads", [
    ("I leap down with a silent, heavy landing, belly low.", "heavy", "I leap down with a silent landing, belly low."),
    ("It is a heavy, unseen thing in the room.", "heavy", "It is an unseen thing in the room."),
    ("My tension drains away, leaving my limbs heavy and warm.", "heavy", "My tension drains away, leaving my limbs warm."),
    ("A swell of air rolls through the room, heavy as a passing cloud.", "heavy", "A swell of air rolls through the room."),
    ("We became a single, heavy shape on the desk.", "heavy", "We became a single shape on the desk."),
    ("The heavy, damp pressure of their arm.", "heavy", "The damp pressure of their arm."),
    ("My back arches at the sudden, heavy impact.", "heavy", "My back arches at the sudden impact."),
    ("It rests. Heavy rain falls.", "heavy", "It rests. Rain falls."),
    ("A shape being rhythmically lit.", "rhythmic", "A shape being lit."),
    ("My tail twitches, rhythmic and restless.", "rhythmic", "My tail twitches, restless."),
    ("Their arm is a sigh made of weight.", "weight", None),
    ("My head is resting heavy against the curve of an arm.", "heavy", None),
    ("The rhythm feels strange.", "rhythmic", None),
    ("The air feels heavy.", "heavy", None),
    ("The air is heavy, my paws cold.", "heavy", None),
    ("It feels heavy as a cloud.", "heavy", None),
    ("I breathe out and steady myself.", "steady", None),
])
def test_a_word_is_lifted_only_where_the_sentence_stays_whole(text, root, reads):
    assert vw.lighter(text, root) == reads


def test_a_word_and_its_kin_are_one_image():
    found, = vs.find_echoes(page(*HEAVY))
    assert found["image"] == "heavy" and [x["id"] for x in found["passages"]] == ["p1", "p2", "p3", "p4"]
    assert not vs.find_echoes(page(*HEAVY[:2]))                             # twice is not yet a habit
    assert not vs.find_echoes(page("A lantern sways.", "The lantern gutters.", "One lantern, then none."))   # a thing, not a colour


def test_every_word_on_the_list_can_be_lifted():
    import tomllib
    for word in tomllib.loads(vw.RETURNING_WORDS.read_text(encoding="utf-8"))["words"]:
        assert vw.lighter(f"I cross with a {word} landing.", word) == "I cross with a landing."


def test_it_stays_first_and_where_it_does_the_most():
    m = {"groups": vs.find_echoes(page(*HEAVY)), "fills": {"most_kept": 2}}
    assert {d["id"]: d["text"] for d in vs.echoes_lifted(answer(["p2"], ["p4"]), m)} == {"p3": "The kettle ticks."}
    assert vs.echoes_lifted(answer(what="names_a_thing"), m) == []


def test_a_sentence_gives_up_one_word_at_most():
    m = {"groups": vs.find_echoes(page(*["A heavy bell. A steady tick."] * 2, "It keeps a heavy, steady lick.")), "fills": {"most_kept": 2}}
    reply = {"groups": [{"group": g["group"], "what_it_is": "colours_a_moment", "strongest": ["p2"], "loses_its_sense": []} for g in m["groups"]]}
    assert [d["text"] for d in vs.echoes_lifted(reply, m)] == ["It keeps a steady lick."]


def test_a_passage_that_must_stay_whole_is_left_alone():
    assert not vs.find_echoes(page(*HEAVY, must_keep=True))


def test_the_page_changes_and_keeps_what_stood_there():
    class Asked:
        def ask(self, name, kind, teller, material):
            return {"replies": [answer(["p2"])], "issues": []}

    class Teller:
        character = {}
    scenes = page(*HEAVY)
    vs._echoes(Asked(), Teller, scenes, "")
    last = scenes[0]["segments"][3]
    assert last["text"] == "Its lid settles." and last["before_echoes"] == HEAVY[3]


def test_a_question_or_a_likeness_keeps_its_describing_word():
    assert vw.lighter("Is it a steady light, or a fleeing glint?", "steady") is None
    assert vw.lighter("a glow that feels like a steady current", "steady") is None
    assert vw.lighter("pressing as heavily as it is on my own skin", "heavy") is None
    assert vw.lighter("My mantle hitches in a rhythmic response to the light.", "rhythmic") is None
    assert vw.lighter("A steady hum. It feels like a steady current.", "steady") == "A hum. It feels like a steady current."


def _part(id_, words, how="runs_on", kind="action"):
    return {"passage_id": id_, "text": "word " * words, "opens_with": how, "source_kind": kind}


def test_a_later_round_does_not_force_a_paragraph_break():
    parts = [_part("ep1-r2-do", 20, "attention_moves"), _part("ep1-r3-body", 20), _part("ep1-r3-do", 20)]
    class Calls:
        def ask(self, *args):
            raise AssertionError("A short paragraph needs no second look")
    vs._breathe(Calls(), None, parts, 1, "")
    assert [x["opens_with"] for x in parts] == ["attention_moves", "runs_on", "runs_on"]


def test_a_long_paragraph_gets_a_second_look_only_at_its_passages():
    parts = [_part("ep1-r1-do", 90, "attention_moves"), _part("ep1-r2-read", 40, kind="reading"), _part("ep1-r2-felt", 60), _part("ep1-r2-do", 10, "attention_moves")]
    class Calls:
        def __init__(self, failed=False, turn="runs_on"):
            self.failed, self.turn, self.material = failed, turn, None
        def ask(self, name, kind, teller, material):
            self.material = material
            return {"issues": ["failed"] if self.failed else [], "replies": [{"joins": [
                {"passage": 2, "opens_with": self.turn}, {"passage": 3, "opens_with": "runs_on"}]}]}
    call = Calls()
    vs._breathe(call, None, parts, 1, "")
    assert len(call.material["passages"]) == 3
    assert call.material["passages"][1].startswith("A little later.\n")
    assert [x["opens_with"] for x in parts] == ["attention_moves", "runs_on", "runs_on", "attention_moves"]
    vs._breathe(Calls(failed=True, turn="attention_moves"), None, parts, 1, "")
    assert parts[1]["opens_with"] == "runs_on"
    vs._breathe(Calls(turn="attention_moves"), None, parts, 1, "")
    assert parts[1]["opens_with"] == "attention_moves"


def test_openings_take_turns_and_offer_only_what_is_there():
    dice, used = vs.vdice.Dice(3), {}
    alone = [vs.opening_angle(dice, "x", used, company=False, goes_on=False) for _ in range(6)]
    assert all(a != b for a, b in zip(alone, alone[1:]))
    assert not {"opening_companion", "opening_shift"} & set(alone)


def test_recent_openings_are_taken_from_the_saved_first_paragraph(tmp_path):
    import json
    folder = tmp_path / "episodes" / "one"
    folder.mkdir(parents=True)
    (folder / "story.json").write_text(json.dumps({"scenes": [{"segments": [
        {"text": "The first line."}, {"text": "It continues.", "opens_with": "runs_on"},
        {"text": "Another paragraph."}]}]}))
    assert vs._recent_openings(tmp_path, [{"folder": "one"}], 4) == ["The first line."]
    assert vs._recent_openings(tmp_path, [{"folder": "missing"}], 4) == []
    assert vs._recent_openings(tmp_path, [{"folder": "one"}], 0) == []


def test_paragraph_lands_alone_needs_space_after_it():
    parts = [_part("ep1-r1-do", 90, "attention_moves"), _part("ep1-r1-read", 90), _part("ep1-r1-felt", 20)]
    class Calls:
        def ask(self, *args):
            return {"issues": [], "replies": [{"joins": [{"passage": 2, "opens_with": "lands_alone"}, {"passage": 3, "opens_with": "runs_on"}]}]}
    vs._breathe(Calls(), None, parts, 1, "")
    assert [x["opens_with"] for x in parts[1:]] == ["lands_alone", "attention_moves"]


def test_marked_image_revision_shows_its_original():
    scenes = [{"segments": [{"kind": "quote", "by": "self", "text": "After.", "before_images": "Before."}]}]
    assert "Before." in vs._marked(scenes) and "After." in vs._marked(scenes)


def test_a_sheet_can_let_a_scene_open_on_the_whole_room():
    dice, used = vs.vdice.Dice(3), {}
    ways = [vs.opening_angle(dice, "x", used, company=False, goes_on=False, own=["room", "companion"]) for _ in range(4)]
    assert set(ways) == {"opening_room"}
    assert "opening_room" not in {vs.opening_angle(dice, "x", {}, company=True, goes_on=True, own=["room"]) for _ in range(20)}

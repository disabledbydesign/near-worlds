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

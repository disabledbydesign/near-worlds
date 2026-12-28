"""A picture that has come round again is lifted out of the joining text, and only suggested in a creature's own words
[June, 2026-12-25]. What Gemma answers here is made up; tests that quote a page use one it really wrote."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import venus_storyteller as vs  # noqa: E402
from test_venus_storyteller import Fake, go, pond  # noqa: E402,F401

JOIN = "My paws knead the rug. A thread of sound pulls tight like a string. It hums in my ears."
LEFT = "My paws knead the rug. It hums in my ears."


def own(text, kind="reading", **more):
    return {"kind": "quote", "by": "self", "passage_id": f"p-{text[:9]}", "text": text, "source_kind": kind, **more}


def join(text=JOIN, **more):
    return {"kind": "weave", "passage_id": None, "slot": "after_Q1", "segment_id": "s1-after_Q1", "text": text, **more}


class Calls:
    """Gemma's three answers. `beside` says how each other showing stands next to the strongest."""
    dry_run, embedder = False, None

    def __init__(self, places=((1, "like a string"), (2, "like a string being stretched")), strongest=2, beside=("said_over",), lift=LEFT, only="no", fails=(), out=Path("/nowhere/x")):
        self.places, self.strongest, self.beside, self.lift, self.only, self.fails, self.out, self.asked, self.log = places, strongest, beside, lift, only, fails, out, [], []

    def ask(self, name, kind, teller, m):
        self.asked.append((kind, m))
        if kind in self.fails:
            return {"replies": [], "issues": ["no answer"]}
        if kind == "picture_find":
            return {"issues": [], "replies": [{"pictures": [{"the_thing": "the sound", "shown_as": "a string", "places": [{"passage": n, "words": w} for n, w in self.places]}] if self.places else []}]}
        if kind == "picture_choose":
            others = [n for n in range(1, len(m["showings"]) + 1) if n != self.strongest]
            reply = {"strongest": self.strongest, "others": [{"showing": n, "beside_the_strongest": how} for n, how in zip(others, self.beside * len(others))]}
            assert not vs._check_picture_choose(reply, m)
            return {"issues": [], "replies": [reply]}
        return {"issues": [], "replies": [{"only_the_picture": self.only, "passage": self.lift}]}


def run(calls, *segments, cut=True, installments=(), recent=0):
    scenes = [{"segments": [*segments, own("I wait.", "action")]}]
    return vs._images(calls, None, scenes, installments, recent, "", cut=cut), scenes[0]["segments"]


OWN = own("It sounds like a string being stretched tight.")


def test_joining_text_loses_a_picture_it_only_says_over():
    changes, page = run(Calls(), join(), OWN)
    assert page[0]["text"] == LEFT and page[0]["before_images"] == JOIN and page[1]["text"] == OWN["text"]
    assert [(c["made"], c["action"], c["earlier"]) for c in changes] == [(True, "trim", OWN["text"])]


def test_with_the_cuts_off_everything_is_only_suggested():
    changes, page = run(Calls(), join(), OWN, cut=False)
    assert page[0]["text"] == JOIN and [c["made"] for c in changes] == [False]


def test_joining_text_gives_way_even_where_it_landed_hardest():
    changes, page = run(Calls(strongest=1), join(), dict(OWN))
    assert page[0]["text"] == LEFT and page[1]["text"] == OWN["text"] and changes[0]["id"] == "s1-after_Q1"


@pytest.mark.parametrize("line", [own(JOIN), own(JOIN, "gesture", by="narrator")])
def test_a_creatures_own_words_and_a_narrator_line_are_only_suggested(line):
    changes, page = run(Calls(), line, OWN)
    assert page[0]["text"] == JOIN and [(c["made"], c["after"]) for c in changes] == [(False, LEFT)]


@pytest.mark.parametrize("kind", ["action", "wondering", "outcome"])
def test_an_act_a_wondering_and_an_outcome_are_not_even_asked_about(kind):
    calls = Calls()
    assert run(calls, own(JOIN, kind), OWN)[0] == [] and "picture_lift" not in [k for k, _ in calls.asked]


@pytest.mark.parametrize("how", ["it_has_changed", "it_is_understood_anew"])
def test_a_picture_that_comes_back_changed_stays_and_is_marked(how):
    changes, page = run(Calls(beside=(how,), strongest=1), join(), dict(OWN))
    assert changes == [] and page[0]["image_first"] and page[1]["image_changed"]


@pytest.mark.parametrize("lift", ["My paws knead the rug. A hum fills my ears.", "knead the rug. It hums in my ears.", "My paws knead the rug. It hums in", JOIN, ""])
def test_a_cut_that_brings_words_in_or_leaves_half_a_sentence_is_refused(lift):
    changes, page = run(Calls(lift=lift), join(), OWN)
    assert changes == [] and page[0]["text"] == JOIN


def test_the_half_sentence_the_trial_left_is_refused():
    assert not vs._reads_whole("The left front arm is feeling the pull of a cold, thin draft.", "is feeling the pull of a cold, thin draft.")


@pytest.mark.parametrize("more, left", [({}, 2), ({"has_move": True}, 3), ({"has_outcome": True}, 3), ({"introduces": True}, 3)])
def test_joining_text_goes_whole_only_when_it_carries_nothing_else(more, left):
    _, page = run(Calls(only="yes", lift=""), join(**more), OWN)
    assert len(page) == left


def test_the_storys_last_line_is_never_cut():
    scenes = [{"segments": [own("It sounds like a string being stretched tight."), join()]}]
    assert vs._images(Calls(places=((1, "like a string"), (2, "like a string")), strongest=1), None, scenes, (), 0, "", cut=True) == []


def test_near_word_for_word_repeats_are_pointed_to_and_gemma_decides():
    page = [join("The hot tension has bled out of my limbs."), own("At last the tension has bled out of me.")]
    pointed, = vs.same_words(page)
    assert pointed["shown_as"] == "“tension has bled out of”" and [x["passage"] for x in pointed["places"]] == [1, 2]
    calls = Calls(places=(), strongest=2, beside=("it_has_changed",))
    assert run(calls, *page)[0] == [] and [k for k, _ in calls.asked] == ["picture_find", "picture_choose"]
    assert vs.same_words([own("I am at the door of it."), own("They are at the door of it.")]) == []   # nothing in it to see


@pytest.mark.parametrize("fails", ["picture_find", "picture_choose", "picture_lift"])
def test_an_answer_that_never_comes_leaves_the_page_alone(fails):
    changes, page = run(Calls(fails=(fails,)), join(), OWN)
    assert changes == [] and page[0]["text"] == JOIN


def test_words_gemma_did_not_find_on_the_page_are_not_a_showing():
    calls = Calls(places=((1, "like a harp"), (2, "like a string being stretched")))
    assert run(calls, join("The rug is warm. My tail turns."), OWN)[0] == [] and [k for k, _ in calls.asked] == ["picture_find"]


def test_a_picture_from_an_earlier_story_stays_there_and_goes_from_here(tmp_path):
    folder = tmp_path / "episodes" / "0001-before"
    folder.mkdir(parents=True)
    (folder / "story.json").write_text(json.dumps({"scenes": [{"segments": [{"text": "A string of sound."}, {"text": "Wet stones."}]}]}))
    calls = Calls(places=(), strongest=1, out=tmp_path / "night-002")
    calls.embedder = type("E", (), {"embed": lambda self, texts, use_cache: [[1, 0] if "string" in x else [0, 1] if "stones" in x else [-1, -1] for x in texts]})()
    changes, page = run(calls, join(), own("The rug is warm."), installments=[{"folder": folder.name}], recent=4)
    assert page[0]["text"] == LEFT and changes[0]["earlier"] == "A string of sound."
    t = vs._labels("The Cat")
    assert "From a story readers already have" in vs._show_picture_choose(t, calls.asked[1][1]) and "A string of sound." in vs._show_picture_lift(t, calls.asked[2][1])


def test_a_whole_telling_asks_and_reports(pond):
    picture = {"the_thing": "x", "shown_as": "y", "places": [{"passage": 1, "words": "CATWORDS"}, {"passage": 3, "words": "CATWORDS"}]}
    folder, record = go(pond, fake := Fake(picture_find=lambda reply, m: {"pictures": [picture]}), resident="cat")
    sent = [text for name, text in fake.sent if name.startswith("picture")]
    assert sent and not [x for x in sent if "{" in x.split("Return JSON")[0]] and record["title"]


FOLDED = dict(kind="journal", folded_in=True)


def test_a_folded_journal_line_that_only_says_it_over_goes_back_out_whole():
    """We put it there, and it still stands in the journal, so nothing is lost [June's review, 2026-12-25]."""
    calls = Calls()
    changes, page = run(calls, own(JOIN, **FOLDED), OWN)
    assert [x["text"] for x in page] == [OWN["text"], "I wait."] and [(c["made"], c["action"], c["earlier"]) for c in changes] == [(True, "back to the journal", OWN["text"])]
    assert "picture_lift" not in [kind for kind, _ in calls.asked]   # nothing to write


@pytest.mark.parametrize("line, cut", [(own(JOIN, must_keep=True, **FOLDED), True), (own(JOIN, **FOLDED), False)])
def test_a_folded_line_that_must_stay_does_and_with_the_cuts_off_it_is_only_suggested(line, cut):
    changes, page = run(Calls(), line, OWN, cut=cut)
    assert page[0]["text"] == JOIN and not any(c["made"] for c in changes)


def test_a_folded_line_does_not_push_joining_text_out():
    """The joining text landed hardest, so the folded line is the one that goes."""
    changes, page = run(Calls(strongest=1), join(), own("It sounds like a string being stretched tight.", **FOLDED))
    assert [x["text"] for x in page] == [JOIN, "I wait."]


@pytest.mark.parametrize("kind", ["reading", "wondering"])
def test_a_folded_line_goes_even_where_it_landed_hardest_when_the_creature_had_said_it_already(kind):
    changes, page = run(Calls(strongest=2), own(JOIN, kind), own("It sounds like a string being stretched tight.", **FOLDED))
    assert [x["text"] for x in page] == [JOIN, "I wait."] and [(c["made"], c["action"]) for c in changes] == [(True, "back to the journal")]


@pytest.mark.parametrize("more, goes", [({}, True), ({"must_keep": True}, False)])
def test_a_folded_line_that_ends_a_scene_gives_the_scene_its_own_ending_back(more, goes):
    scenes = [{"segments": [own(JOIN), own("It sounds like a string being stretched tight.", **FOLDED, **more)]}, {"segments": [own("I wait.", "action")]}]
    vs._images(Calls(strongest=1), None, scenes, (), 0, "", cut=True)
    assert len(scenes[0]["segments"]) == (1 if goes else 2)


def test_a_folded_line_that_ends_the_story_stays():
    scenes = [{"segments": [own(JOIN), own("It sounds like a string being stretched tight.", **FOLDED)]}]
    vs._images(Calls(strongest=1), None, scenes, (), 0, "", cut=True)
    assert len(scenes[0]["segments"]) == 2

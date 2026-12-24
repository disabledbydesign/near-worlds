"""Images that come back: found by code, judged by a small call, and mended only by a small exact change."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import venus_storyteller as vs  # noqa: E402


def page(*texts, **more):
    return [{"place": "The Dock", "segments": [{"passage_id": f"p{n}", "by": "self", "text": t, **more} for n, t in enumerate(texts, 1)]}]


def groups(*texts, **more):
    return {"most_changed": 0.2, "groups": vs.find_echoes(page(*texts, **more))}


def answer(id_, find, replace, how="said_again"):
    return {"groups": [{"group": 1, "passages": [{"passage_id": id_, "comes_back": how, "find": find, "replace": replace}]}]}


HEAVY = ("A heavy lamp sways.", "The air hangs heavily over the reeds.", "Its heaviness settles, and the kettle ticks.")


def test_a_word_and_its_kin_are_one_image_and_the_tellers_own_body_is_not():
    found = vs.find_echoes(page(*HEAVY))
    assert [(g["image"], [x["id"] for x in g["passages"]]) for g in found] == [("heavy", ["p1", "p2", "p3"])]
    assert not vs.find_echoes(page(*HEAVY[:2]))                       # twice is not yet a habit
    whiskers = page("Whiskers lift.", "One whisker bends.", "The whiskers settle.")
    assert vs.find_echoes(whiskers) and not vs.find_echoes(whiskers, "long pale whiskers")


def test_two_passages_that_picture_the_same_thing_are_a_pair():
    embed = lambda texts: [[1.0, 0.0] if "coin" in t or "penny" in t else [0.0, 1.0 + i] for i, t in enumerate(texts)]
    found = vs.find_echoes(page("A coin turns.", "Reeds nod.", "One penny spins."), embed=embed)
    assert [(g["image"], [x["id"] for x in g["passages"]]) for g in found][0] == (None, ["p1", "p3"])


def test_only_what_is_said_again_is_mended_and_only_a_little():
    m = groups(*HEAVY)
    done, issues = vs.echoes_mended(answer("p2", "hangs heavily", "hangs"), m)
    assert not issues and done[0]["text"] == "The air hangs over the reeds."
    assert vs.echoes_mended(answer("p2", None, None, "changed"), m) == ([], []) == vs.echoes_mended(answer("p2", None, None, "just_there"), m)
    for find, new in (("not there", ""), (HEAVY[1], ""), ("hangs heavily", "sits heavy"), ("air hangs heavily", "hangs, hangs")):
        done, issues = vs.echoes_mended(answer("p2", find, new), m)
        assert not done and issues
    assert vs.echoes_mended(answer("p1", "heavy ", ""), m)[1]          # the first is where a reader meets it


def test_a_passage_that_must_stay_whole_is_left_alone():
    assert vs.echoes_mended(answer("p2", "hangs heavily", "hangs"), groups(*HEAVY, must_keep=True)) == ([], [])


def test_the_page_changes_and_keeps_what_stood_there():
    class Asked:
        def ask(self, name, kind, teller, material):
            return {"replies": [answer("p3", "Its heaviness settles, and the", "The")]}

    class Teller:
        character = {}
    scenes = page(*HEAVY)
    vs._echoes(Asked(), Teller, scenes, 0.2, "")
    last = scenes[0]["segments"][2]
    assert last["text"] == "The kettle ticks." and last["before_echoes"] == HEAVY[2]

"""A journal line comes back into the story at the moment it depends on [June, 2026-12-25]. Before, every kept line went
into the last scene, after the Cat had fallen asleep."""
import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import venus_storyteller as vs  # noqa: E402
from test_venus_storyteller import Fake, go, pond  # noqa: E402,F401


class Answers:
    """`new`, `where` and `now` for each journal line, by its id."""

    def __init__(self, **by_line):
        self.by_line, self.asked = by_line, []

    def ask(self, name, kind, teller, material):
        id_ = name.split("-", 1)[1]
        self.asked.append((kind, id_, material))
        new, where, now = self.by_line[id_]
        reply = {"journal_new": {"things": [{"words": t, "thing": t, "closest": "", "number": 1, "same": same, "what_it_is": "".join(kind) or "thought"} for t, same, *kind in new]},
                 "journal_where": {"speaks_of": "the sound", "number": where, "all_there_by": 1, "already_after_it": "no"}, "journal_now": {"now": now, "unclear": None, "in_its_place": None}}[kind]
        bad = reply["now"] is None if kind == "journal_now" else False
        return {"replies": [] if bad else [reply], "issues": ["no answer"] if bad else []}


class teller:
    name, resident = "the Cat", "cat"


def item(id_, text, round_=1, exchange=None, kind="action", by="self", episode=1, **more):
    return {"id": id_, "text": text, "round": round_, "exchange_id": exchange, "kind": kind, "by": by, "episode": episode,
            "tense": "past" if kind == "journal" else "present", **more}


NIGHT = [item("a", "I hear a whistle."), item("n", "A paw taps.", by="narrator"), item("b", "I hear a click.", 2), item("c", "I lie down.", 3, "x"), item("d", "I sleep.", 3, "x")]


def fold(journal, answers, night=NIGHT, scenes=(("a", "n", "b"), ("c", "d"))):
    by_id = {x["id"]: x for x in [*night, *journal]}
    pages = [{"tense": "present", "episodes": sorted({by_id[i]["episode"] for i in ids}), "segments": [
        s for i in ids for s in ({"kind": "quote", "passage_id": i, "by": by_id[i]["by"], "text": by_id[i]["text"], "source_kind": by_id[i]["kind"]},
                                 {"kind": "weave", "passage_id": None, "text": f"(after {i})"})]} for ids in scenes]
    calls = Answers(**answers)
    lines = vs._fold_journal(calls, teller, pages, [{"items": [x]} for x in journal], by_id, "")
    return lines, [[s["text"] for s in p["segments"] if s["kind"] == "quote"] for p in pages], calls, pages


class NoLikeness:
    dry_run, embedder, log = False, None, []


def j(id_="j", text="Were they one thing?", **more):
    return item(id_, text, None, kind="journal", **more)


def test_a_line_comes_in_straight_after_the_latest_thing_it_speaks_of_and_before_the_joining_words():
    lines, texts, calls, pages = fold([j()], {"j": ([("the whistle", "yes"), ("Were they one thing", "no")], 2, "I wonder if they are one thing.")})
    assert texts == [["I hear a whistle.", "A paw taps.", "I hear a click.", "I wonder if they are one thing."], ["I lie down.", "I sleep."]]
    assert [s["text"] for s in pages[0]["segments"]][-2:] == ["I wonder if they are one thing.", "(after b)"]
    assert lines[0]["result"] == vs.IN_PLACE and pages[0]["segments"][-2]["original"] == "Were they one thing?"
    first, last = calls.asked[0][2], calls.asked[-1][2]
    assert first["fills"]["told"] == "1. I hear a whistle.\n2. I hear a click.\n3. I lie down.\n4. I sleep."   # its own words, as readers have them
    assert last == {"words": "Were they one thing?", "about": "the sound", "Name": "The Cat"}   # with the page or the whole line in view, Gemma copied those


@pytest.mark.parametrize("number, there_by, after_it, goes", [(28, 26, "yes", 27), (28, 28, "yes", 28), (40, 33, "no", 40), (0, 1, "yes", 0)])
def test_wondering_what_a_thing_is_comes_before_wondering_whether_to_touch_it(number, there_by, after_it, goes):
    """June, 2026-12-25, of the Octopus and the yarn. Never so far up that the thing is not there yet, and only by one."""
    assert vs.where_it_goes({"speaks_of": "x", "number": number, "all_there_by": there_by, "already_after_it": after_it}) == goes


def test_the_new_part_has_to_be_in_the_creatures_own_words():
    whole = vs.whole_sentences
    assert whole("I tried. The dark is a liar. It hides.", ["the dark is a liar"]) == ("The dark is a liar.", 1.0)
    assert whole("I hid; I ran. The wood hums!", ["I ran", "The wood hums"])[0] == "I ran. The wood hums!"
    text = "They know how to turn a hunt into a dance, and a nap."
    assert whole(text, ["and a nap."])[0] == text and whole(text, ["and a nap."])[1] < vs.SCRAP
    check = lambda words: vs._check_journal_new({"things": [{"words": words}]}, {"text": "I wonder if they were two parts of the same thing. I’m glad."})
    assert not check("they were two parts of the same thing") and not check("I'm glad")
    assert check("They were one sound.") and check("")


def test_a_word_that_only_points_is_made_plain_and_nothing_else_moves():
    say = lambda now, word, plain: vs.in_the_present({"now": now, "unclear": word, "in_its_place": plain})
    assert say("I wonder if they are one thing.", "they", "the two sounds") == "I wonder if the two sounds are one thing."
    assert say("They hum. They stay.", "They", "the stones") == "The stones hum. They stay."
    assert say("It makes a cloud.", "It", "the darting makes") == "The darting makes a cloud."
    assert say("I wait.", None, None) == say("I wait.", "it", "the hum") == "I wait."


def test_an_impressions_they_is_the_companion_it_is_about():
    _, _, calls, _ = fold([j(about="The Inkblob")], {"j": ([("Were they one thing", "no")], 1, "x")})
    assert calls.asked[-1][2]["about"] == "the Inkblob"


def test_a_sentence_the_page_has_mostly_told_rests():
    long = "They turn a hunt into a dance and a chase and a long slow game, and a nap."
    lines, texts, calls, _ = fold([j(text=long)], {"j": ([("and a nap", "no")], 1, "x")})
    assert lines[0]["result"] == vs.MOSTLY and len(calls.asked) == 1


def test_something_that_happened_stays_in_the_journal_with_its_whole_sentence():
    """A line written looking back drifted "closer along the bottom", which the evening may never have held."""
    text = "The singing goes on, but now I am watching. I am not just hiding; I am looking."
    things = [("The singing goes on", "yes", "happened"), ("but now I am watching. I am not just hiding; I am looking.", "no", "thought")]
    _, texts, calls, _ = fold([j(text=text)], {"j": (things, 1, "I am not just hiding; I am looking.")})
    assert calls.asked[-1][2]["words"] == "I am not just hiding; I am looking." and "I am not just hiding; I am looking." in texts[0]
    lines, texts, calls, _ = fold([j(text="I drifted closer.")], {"j": ([("I drifted closer", "no", "happened")], 1, "x")})
    assert lines[0]["result"] == vs.EVENT and len(calls.asked) == 1 and sum(map(len, texts)) == 5


def test_the_makes_makes_line_as_gemma_answered_it():
    now = "It makes a cloud of dust that swirls around my face, and I have to hold very still."
    assert vs.in_the_present({"now": now, "unclear": "It", "in_its_place": "A sudden darting movement in the silt makes"}) == now.replace("It makes", "A sudden darting movement in the silt makes")


def test_what_the_page_already_says_rests():
    lines, texts, calls, _ = fold([j()], {"j": ([("the whistle", "yes")], 1, "x")})
    assert lines[0]["result"] == vs.SAID and [k for k, *_ in calls.asked] == ["journal_new"] and sum(map(len, texts)) == 5


def test_what_was_left_off_the_page_is_never_counted_as_said_nor_used_as_a_place():
    _, _, calls, _ = fold([j()], {"j": ([("Were they one thing", "no")], 1, "x")}, scenes=(("a",), ("c", "d")))
    assert "click" not in calls.asked[0][2]["fills"]["told"] and calls.asked[0][2]["passages"] == 3


@pytest.mark.parametrize("number", [3, 4])
def test_a_line_about_the_last_exchange_is_not_slipped_in_but_offered_as_a_last_line(number):
    lines, texts, _, _ = fold([j()], {"j": ([("Were they one thing", "no")], number, "They turn a hunt into a nap.")})
    assert lines[0]["result"] == vs.LAST and texts[1] == ["I lie down.", "I sleep."]


def test_alone_at_the_end_only_the_very_last_passage_is_the_ending():
    alone = [x | {"exchange_id": None} for x in NIGHT]
    assert fold([j()], {"j": ([("Were they one thing", "no")], 3, "A thought.")}, alone)[1][1] == ["I lie down.", "A thought.", "I sleep."]
    assert fold([j()], {"j": ([("Were they one thing", "no")], 4, "A thought.")}, alone)[0][0]["result"] == vs.LAST


def test_a_line_about_all_of_it_comes_just_before_the_last_moment_begins():
    assert fold([j()], {"j": ([("Were they one thing", "no")], 0, "A thought.")})[1][0][-1] == "A thought."
    only = [x for x in NIGHT if x["round"] == 3]
    assert fold([j()], {"j": ([("Were they one thing", "no")], 0, "A thought.")}, only, (("c", "d"),))[0][0]["result"] == vs.NOWHERE


def test_an_earlier_nights_ending_is_not_given_away_either_and_each_line_stays_in_its_own_night():
    second = [item("e", "I wake.", episode=2), item("f", "I stretch.", 2, episode=2)]
    lines, texts, _, _ = fold([j(), j("k", "I was glad.", episode=2)], {"j": ([("Were they one thing", "no")], 4, "Early."), "k": ([("I was glad", "no")], 1, "Glad.")},
                              [*NIGHT, *second], (("a", "b"), ("c", "d"), ("e", "f")))
    assert lines[0]["result"] == vs.ENDS and lines[0]["line"] is None
    assert texts[2] == ["I wake.", "Glad.", "I stretch."]


def test_two_thoughts_at_one_moment_keep_the_journals_order():
    one = lambda text: ([("Were they one thing", "no")], 1, text)
    assert fold([j("j"), j("k")], {"j": one("First."), "k": one("Second.")})[1][0][:3] == ["I hear a whistle.", "First.", "Second."]


def test_a_signal_is_kept_word_for_word_at_the_end_of_its_own_night_and_nothing_is_asked():
    lines, texts, calls, pages = fold([j("s", "I sent a pulse.", must_keep=True)], {})
    assert texts[1] == ["I lie down.", "I sleep.", "I sent a pulse."] and not calls.asked and lines[0]["result"] == vs.SIGNAL
    assert "original" not in next(s for s in pages[1]["segments"] if s.get("passage_id") == "s")


def test_no_usable_thought_leaves_the_page_alone():
    lines, texts, _, _ = fold([j()], {"j": ([("Were they one thing", "no")], 1, None)})
    assert lines[0]["result"] == vs.NO_ANSWER and sum(map(len, texts)) == 5


@pytest.mark.parametrize("lands, ends_on", [("no", "They turn a hunt into a nap."), ("yes", "I sleep.")])
def test_an_ending_that_lands_is_never_replaced(lands, ends_on):
    lines, _, _, pages = fold([j()], {"j": ([("Were they one thing", "no")], 4, "They turn a hunt into a nap.")})
    for s in pages[1]["segments"]:
        s["must_keep"] = True   # only the journal line is offered
    asked = []

    class Calls:
        log = []

        def ask(self, name, kind, who, material):
            asked.append(material)
            reply = {"what_it_leaves": "", "lands": lands, "choice": 0 if lands == "yes" else material["options"][-1]["number"], "what_goes_with_it": "", "can_be_let_go": "yes"}
            return {"replies": [reply], "issues": vs._check_ending(reply, material)}
    who = type("T", (), {"character": {}, "name": "the Cat"})
    items = [*NIGHT, j()]
    pages[1]["segments"].pop()   # the joining words after the last passage
    part = {"teller": who, "scenes": pages, "items": items, "moments": [], "journal_lines": lines, "nights": {}, "plan": [], "let_go": {}, "material": set()}
    vs._ending(Calls(), part)
    assert asked[0]["options"][-1]["text"] == "They turn a hunt into a nap."
    assert pages[1]["segments"][-1]["text"] == ends_on
    sheet = vs.journal_sheet(NoLikeness, [part])
    assert ("the story's last line" in sheet) == (lands == "no") and ("the ending was left as it was" in sheet) == (lands == "yes")


def test_a_whole_telling_folds_its_journal_and_shows_june_before_and_after(pond):
    folder, record = go(pond, fake := Fake(), resident="cat")
    story = json.loads((folder / "story.json").read_text())
    folded = [s for scene in story["scenes"] for s in scene["segments"] if s.get("folded_in")]
    assert record["journal_ending"] == "woven" and folded and all(s["text"] == "(stand-in thought)" and s["tense"] == "present" for s in folded)
    assert all(scene["tense"] == "present" for scene in story["scenes"])
    assert {s["passage_id"] for s in folded} <= set(record["passages_shown"])
    sheet = (folder / "journal-lines.md").read_text()
    assert "## Came into the story" in sheet and "In the journal: " in sheet and "In the story: (stand-in thought)" in sheet
    assert not [name for name, text in fake.sent if name.startswith("journal") and re.search(r"\{\w+\}", text.split("Return JSON")[0])]


def test_a_journal_that_stands_alone_is_left_to_the_arranger(pond):
    sheet = next(p for p in (vs._world_of(pond[0]) / "characters").glob("cat.toml"))
    text = sheet.read_text(encoding="utf-8").replace("journal_ending = { woven = 1, alone = 0 }", "journal_ending = { woven = 0, alone = 1 }")
    world = pond[0].parent / "worldbuilding"
    if not world.exists():
        import shutil
        shutil.copytree(vs._world_of(pond[0]), world)
    (world / "characters" / "cat.toml").write_text(text, encoding="utf-8")
    folder, record = go(pond, fake := Fake(), resident="cat")
    assert record["journal_ending"] == "alone" and not [n for n in fake.names() if n.startswith("journal")]
    assert json.loads((folder / "story.json").read_text())["scenes"][-1]["tense"] == "past"


def resting(id_, journal, result=vs.SAID, words=()):
    return {"id": id_, "episode": 1, "journal": journal, "new": list(words), "words": list(words), "after": None, "line": None, "result": result}


def sheet_part(lines, **more):
    return {"teller": teller, "journal_lines": lines, "scenes": [{"segments": [{"kind": "quote", "passage_id": "a", "text": "I chase the paper. I nap."}]}], **more}


def test_lines_left_in_the_journal_are_shown_least_like_the_story_first_with_what_is_new_in_them():
    """June, 2026-12-25: whether likeness is a better guide than the count of new words is an empirical question."""
    where = {"I chase the paper.": [1, 0], "I nap.": [0, 1], "They nap.": [0.1, 1], "They turn a hunt into a dance.": [1, 1.2], "They chase.": [1, 0.05]}
    calls = type("C", (), {"dry_run": False, "log": [], "embedder": type("E", (), {"embed": lambda self, texts, use_cache: [where[x] for x in texts]})()})
    sheet = vs.journal_sheet(calls, [sheet_part([resting("said", "They nap."), resting("mostly", "They chase. They turn a hunt into a dance.", vs.MOSTLY, ["a hunt into a dance"])])])
    assert sheet.index("mostly") < sheet.index("<!-- said") and "## Came into the story" not in sheet
    assert "They turn **a hunt into a dance**." in sheet and f"Why it stayed there: {vs.MOSTLY}." in sheet
    assert "Closest in the story (0.77 alike): “I nap.”, to its “They turn a hunt into a dance.”" in sheet
    assert sheet.count("- [ ] should have come in") == 2


def test_a_likeness_that_cannot_be_found_leaves_the_sheet_in_the_journals_order():
    def fails(self, texts, use_cache):
        raise OSError("asleep")
    calls = type("C", (), {"dry_run": False, "log": [], "embedder": type("E", (), {"embed": fails})()})
    sheet = vs.journal_sheet(calls, [sheet_part([resting("one", "They nap."), resting("two", "They chase.")])])
    assert sheet.index("<!-- one") < sheet.index("<!-- two") and "Closest in the story" not in sheet and calls.log[0]["issues"] == ["asleep"]


def test_a_folded_line_that_went_back_says_what_it_repeated():
    line = {**resting("j1", "It is a bridge between the air and the water.", vs.IN_PLACE), "line": "It is a bridge."}
    sheet = vs.journal_sheet(NoLikeness, [sheet_part([line], images=[{"id": "j1", "made": True, "action": "back to the journal", "earlier": "A bridge between air and water."}])])
    assert "only said over again what stands in “A bridge between air and water.”" in sheet and "It read: It is a bridge." in sheet


def test_a_thought_the_journal_holds_twice_comes_into_the_story_once():
    """June, 2026-12-27: one line shouldn't happen twice. Lines used to be read against the page as it stood before any came in."""
    twice = [j("j1", "Were they one thing?"), j("j2", "Were they one thing?")]
    same = ([("Were they one thing?", "no")], 1, "Are they one thing?")
    lines, pages, calls, _ = fold(twice, {"j1": same, "j2": same})   # and Gemma misses it
    assert [r["result"] for r in lines] == [vs.IN_PLACE, vs.SAID] and sum(p.count("Are they one thing?") for p in pages) == 1


def test_a_line_already_in_is_shown_to_the_next_as_part_of_the_story():
    lines, pages, calls, _ = fold([j("j1", "Were they one thing?"), j("j2", "Perhaps both sounds were the same.")], {
        "j1": ([("Were they one thing?", "no")], 1, "Are they one thing?"), "j2": ([("Perhaps both sounds were the same.", "yes")], 1, "x")})
    first, second = (m for kind, _, m in calls.asked if kind == "journal_new")
    assert "Are they one thing?" not in first["fills"]["told"] and "Are they one thing?" in second["fills"]["told"]
    assert second["passages"] == first["passages"] + 1 == len(second["fills"]["told"].splitlines())
    assert next(m for kind, id_, m in calls.asked if kind == "journal_where")["passages"] == first["passages"]   # it is never offered as a place
    assert lines[1]["result"] == vs.SAID


def test_a_line_that_is_on_the_page_word_for_word_never_comes_in_again():
    lines, pages, _, _ = fold([j("j", "I hear a click.")], {"j": ([("I hear a click.", "no")], 1, "I hear a click.")})
    assert lines[0]["result"] == vs.SAID and sum(p.count("I hear a click.") for p in pages) == 1


def test_a_line_kept_for_the_ending_counts_as_said_too():
    lines, _, _, _ = fold([j("j1", "Were they one thing?"), j("j2", "Were they one thing?")], {
        "j1": ([("Were they one thing?", "no")], 4, "Are they one thing?"), "j2": ([("Were they one thing?", "no")], 1, "Are they one thing?")})
    assert [r["result"] for r in lines] == [vs.LAST, vs.SAID]


def test_the_review_page_lists_the_lines_left_out_for_saying_a_thing_again():
    part = {"scenes": [], "journal_lines": [{"journal": "Were they one thing?", "words": [], "result": vs.SAID}, {"journal": "I miss it.", "words": [], "result": vs.NOWHERE}]}
    said = "\n".join(vs._cut_for_repeating(part, "the Cat"))
    assert "- Were they one thing? (the evening already says it)" in said and "I miss it." not in said and "journal-lines.md" in said

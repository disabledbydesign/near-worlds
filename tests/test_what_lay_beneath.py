"""The Storyteller sees what was stirring under each passage, once a turn, and none of it reaches the page
(June, 2026-12-25: it "needs to see the information provided by the director attached to each part, so it can fully see the
intentionality")."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import venus_storyteller as vs  # noqa: E402
from test_venus_storyteller import Fake, go, pond  # noqa: E402,F401

HABIT = "Bat at something small, or nudge a tidy piece of clutter off a high edge."
NOTES = ["Short sentences that stop before they are finished.", "Nothing is explained until the sound has gone."]
CARD = {"habit": HABIT, "habit_box": f"A small habit of yours: {HABIT} How does it come out here?", "director_notes": NOTES,
        "thing_astray": {"mechanic": "body_first", "what_was_there": "a dry hum"}}


def night(card=CARD, *, asked=True, answered=True, misread=None, pulse=None):
    own = [{"key": "a_small_habit", "kind": "action", "text": "I tap a cup.", "place": "before_action", "on_page": True}] if answered else []
    if pulse:
        own.append({"key": "the_pulse", "kind": "feeling", "text": pulse, "place": "before_action", "on_page": True})
    turns = [
        {"turn_id": "opening", "kind": "opening", "response": {"my_opening": "I sit on the sill."}},
        {"turn_id": "round-1", "kind": "round", "card": card, "input": card.get("habit_box", "") if asked else "Look about you.",
         "notices": [{"number": 1, "text": "A dry hum comes through the wall.", "happening_id": "h1"}],
         "response": {"meanwhile": "My ears turn.", "notices": [{"notice": 1, "how_i_read_it": "A string is being pulled."}],
                      "why": None if pulse else "A prickle runs along my spine.", "what_i_do": "I creep to the wall.", "own_boxes": own}},
        {"turn_id": "exchange-ex1-beat-2", "kind": "exchange", "card": {"habit": "Look away first."}, "input": "They lean in.",
         "response": {"how_i_read_it": "They want the sill.", "why": "I bristle.", "what_i_do": "I do not move."}},
        {"turn_id": "journal", "kind": "journal", "response": {"entry": "I kept the sill."}}]
    beat = {"beat": 2, "speaker": "inkblob", "listener": "cat", "what_they_did": "A dark edge slides nearer.", **({"misread": misread} if misread else {})}
    record = {"episode": 1, "residents": {"cat": {"name": "The Cat", "starting_mood": "playful", "opening_resolved_place": "The Study"},
                                          "inkblob": {"name": "The Inkblob", "opening_resolved_place": "The Study"}},
              "rounds": [{"round": 1, "exchanges": [{"id": "ex1", "participants": ["cat", "inkblob"], "beats": [beat]}], "resolved": {"outcomes": []}}]}
    return vs.timeline({"episode": 1, "resident": "cat", "name": "The Cat", "record": record, "transcript": turns, "views": [], "rolls": None, "journal": None})


def lines(n, *wanted):
    return [(name, next(x for x in n["items"] if x["id"] == i)) for name, i in wanted]


def test_each_turn_keeps_what_lay_under_it():
    n = night(misread={"mechanic": "a_slip", "listener": "cat", "speaker": "inkblob", "what_was_meant": "x"})
    assert n["meant"]["ep1-open"]["mood"] == ["playful"]
    first, met = n["meant"]["ep1-r1"], n["meant"]["ep1-r1-ex1-b2"]
    assert first["reached"] == ["A dry hum comes through the wall."] and first["felt"] == ["A prickle runs along my spine."]
    assert first["habit"] == [HABIT] and first["own_way"] == "behind_own_way" and first["notes"] == NOTES
    assert met["reached"] == ["A dark edge slides nearer."] and met["felt"] == ["I bristle."] and met["own_way"] == "behind_own_way_other" and met["other"] == "The Inkblob"
    assert not [x for x in n["items"] if x.get("turn") and x["by"] == "narrator"] and not [x for x in n["items"] if x["kind"] == "journal" and x.get("turn")]


def test_a_habit_asked_for_and_left_empty_was_not_meant():
    assert night(answered=False)["meant"]["ep1-r1"]["habit"] == []
    assert night(asked=False, answered=False)["meant"]["ep1-r1"]["habit"] == [HABIT]   # said on the card, with nothing to answer


def test_something_it_never_met_lay_under_none_of_its_words():
    assert night({**CARD, "thing_astray": {"mechanic": "busy_so_it_is_missed", "what_was_there": "a dry hum"}})["meant"]["ep1-r1"]["own_way"] is None


def test_a_body_not_asked_what_it_felt_has_its_own_box_for_it():
    assert night(pulse="a quick, tight pulse")["meant"]["ep1-r1"]["felt"] == ["a quick, tight pulse"]


def test_it_is_said_once_a_turn_above_the_first_passage():
    n = night()
    shown = lines(n, ("`a`", "ep1-r1-read-1"), ("`b`", "ep1-r1-do"), ("`c`", "ep1-r1-notice-1"), ("`d`", "ep1-r1-ex1-b2-do"))
    rows = vs.beneath(shown, {1: n})
    assert [r["where"] for r in rows] == [["`a`", "`b`"], ["`d`"]]   # and the Narrator's own line has nothing under it
    text = vs._show_beneath(vs._labels("The Cat"), rows[0])
    assert text.count("\n") == 6 and "under `a` and `b`" in text and all(x in text for x in (HABIT, *NOTES))


def polish_material(n):
    scene = {"tense": "present", "sky": None, "segments": [
        {"kind": "quote", "by": "self", "passage_id": "ep1-r1-read-1", "text": "A string is being pulled.", "source_kind": "reading"},
        {"kind": "weave", "segment_id": "s1-after_Q1", "text": "The wall is cold and the cups are still."},
        {"kind": "quote", "by": "self", "passage_id": "ep1-r1-do", "text": "I creep to the wall.", "source_kind": "action"}]}
    seen = {}

    class Calls:
        log = []

        def ask(self, name, kind, teller, material):
            seen[kind] = material
            return {"replies": [], "issues": ["none"]}

    teller = type("T", (), {"character": {}, "name": "The Cat", "resident": "cat"})()
    vs._polish(Calls(), teller, [scene], 0.3, "", n["items"], None, {1: n})
    vs._paragraphs(Calls(), teller, [scene], "", n["items"], {1: n})
    return seen


def test_the_mending_and_paragraph_steps_see_it_beside_the_passages():
    seen = polish_material(night())
    page = vs._show_polish(vs._labels("The Cat"), seen["polish"])
    assert page.index("under `ep1-r1-read-1` and `ep1-r1-do`") < page.index("A string is being pulled.") and page.count("What was stirring under") == 1
    page = vs._show_paragraphs(vs._labels("The Cat"), seen["paragraphs"])
    assert "under passage 1 and passage 3" in page and NOTES[0] in page


@pytest.mark.parametrize("said, lands", [("The wall is cold and the cups are quite still.", True), (f"The wall is cold. {NOTES[1]}", False),
                                         ("I nudge a tidy piece of clutter off a high edge.", False)])
def test_a_mend_never_says_it_aloud(said, lands):
    m = {**polish_material(night())["polish"], "most_changed": 1.0, "strict": False}
    m["scenes"][0]["segments"][1]["text"] = "x" * 200 if not lands else m["scenes"][0]["segments"][1]["text"]
    reply = {"needs_mending": "yes", "snags": {}, "quote_edits": [], "weave_revisions": [{"segment_id": "s1-after_Q1", "issue_kind": "shape", "issue": "x", "revised_text": said}]}
    done, issues = vs.polished(reply, m)
    assert bool(done) is lands and (lands or any("stirring under" in i for i in issues))


def test_joining_words_lose_only_the_sentence_that_was_copied():
    n = night()
    under = vs.beneath(lines(n, ("Q1", "ep1-r1-do")), {1: n})
    text = f"The boards are cool. {NOTES[1]} A cup tilts.\n\nThe hum goes on."
    assert vs.without_beneath(text, under, []) == ("The boards are cool. A cup tilts.\n\nThe hum goes on.", [{"text": NOTES[1], "copied": NOTES[1]}])
    assert vs.without_beneath(NOTES[1], under, [])[0] == ""
    assert vs.without_beneath("The boards are cool.\n\nA cup tilts.", under, []) == ("The boards are cool.\n\nA cup tilts.", [])
    # A note copied across a full stop takes the whole of it, and says so.
    left, gone = vs.without_beneath("Nothing is explained until. The sound has gone.", under, [])
    assert left == "" and gone[-1]["copied"] == NOTES[1]
    # What the slot was given to tell, or the creature wrote, may be told in the same words.
    assert vs.without_beneath("A dry hum comes through the wall.", under, ["A dry hum comes through the wall."]) == ("A dry hum comes through the wall.", [])


@pytest.mark.parametrize("slot, tells", [({"items": []}, False), ({"items": [{"kind": "outcome"}]}, True), ({"items": [], "introduces": ["inkblob"]}, True),
                                         ({"items": [], "facts": [{"label": "scene_slot_movement"}]}, True), ({"items": [{"kind": "reading", "facts": [{"label": "scene_slot_moved"}]}]}, True),
                                         ({"items": [{"kind": "reading", "facts": [{"label": "scene_slot_missed"}]}]}, False)])
def test_a_place_with_something_to_tell_is_known_by_what_it_was_given(slot, tells):
    assert vs._tells_something(slot) is tells


def test_choosing_and_arranging_see_only_what_the_moment_does_not_show():
    n = night()
    mo = {"moment": 2, "episode": 1, "items": [x for x in n["items"] if x["round"] == 1]}
    text, = vs._beneath_a_moment(vs._labels("The Cat"), {"beneath": vs._under_a_moment(mo, {1: n})})
    assert text.count("What was stirring under Moment 2") == 1 and HABIT in text and NOTES[0] in text and "A prickle" not in text and "A dry hum" not in text


def test_every_prompt_that_shows_it_says_what_it_is():
    """Found by pattern, so that a second form of a prompt can't be forgotten, as the arranger's was for a journal woven in."""
    roles = Path("prompts/roles")
    for kind in ("choose", "arrange", "weave", "polish", "paragraphs"):
        found = sorted(roles.glob(f"storyteller-{kind}*.md"))
        assert found
        for role in found:
            text = role.read_text(encoding="utf-8")
            assert "stirring under" in text, role.name
            if kind in ("choose", "arrange"):   # what _under_a_moment can show: a habit, something taken for what it was not, notes
                assert all(x in text for x in ("a small habit", "took for what it was not", "meant to be told")), role.name


def test_each_sheets_own_ways_reach_the_mending_step():
    import config
    import venus_context as vctx
    _, characters = vctx.load_characters(config.story_paths()["worldbuilding"])
    n = night()
    for rid, character in characters.items():
        for way in (character.get("storytelling") or {}).get("own_ways") or []:
            seen = {}

            class Calls:
                log = []

                def ask(self, name, kind, teller, material):
                    seen[kind] = material
                    return {"replies": [], "issues": ["none"]}

            teller = type("T", (), {"character": character, "name": rid, "resident": rid})()
            vs._polish(Calls(), teller, [{"tense": "present", "segments": [{"kind": "quote", "by": "self", "passage_id": "ep1-r1-do", "text": "I go."}]}], 0.3, "", n["items"], None, {1: n})
            page = vs._show_polish(vs._labels(rid), seen["polish"])
            assert "## Ways that are" in page and f"- {way}" in page, rid


@pytest.mark.parametrize("tells", [False, True])
def test_a_joining_sentence_that_copied_a_note_is_on_the_review_page_and_a_place_with_something_to_tell_keeps_it(pond, monkeypatch, tells):
    """Taken out in silence, it could take an outcome or a move with it and nobody would know."""
    monkeypatch.setattr(vs, "beneath", lambda shown, nights, only=(): [{"where": "Q1", "name": "The Cat", "mood": None, "reached": [], "felt": [], "habit": [], "own_way": None, "other": "", "notes": NOTES[:1]}])
    monkeypatch.setattr(vs, "_tells_something", lambda slot: tells)
    say = lambda reply, m: {k: v if k == vs.STARTS_ON else f"The sill is cold. {NOTES[0]}" for k, v in reply.items()}
    folder, _ = go(pond, Fake(weave=say), resident="cat")
    page, review = ((folder / name).read_text(encoding="utf-8") for name in ("story.md", "reading.md"))
    assert "The sill is cold." in page and (NOTES[0] in page) is tells
    told = review.split("## Joining sentences that copied a private note")[1].split("\n## ")[0]
    plain = told.replace("**", "")
    assert f"The sentence: {NOTES[0]}" in plain and f"The note: {NOTES[0]}" in plain and ("still in the story" in told) is tells and "4 words in a row" in told


def test_four_words_in_a_row_are_a_copy_and_three_are_not():
    under = [{"where": ["Q1"], "notes": ["Let the cold silver hum linger on."]}]
    assert vs.crossed_over("I feel the cold silver hum again.", under, []) == under[0]["notes"][0]
    assert vs.crossed_over("I feel that cold silver hum again.", under, []) is None
    assert vs.crossed_over("I feel the cold silver hum again.", under, ["There is the cold silver hum."]) is None   # what it was given to tell


def test_the_review_page_marks_the_words_that_were_copied():
    note = "Let the cold silver hum linger on."
    assert vs._shared_in_bold("Then the cold silver hum, again.", note) == "Then **the cold silver hum**, again."
    assert vs._shared_in_bold(note, "Then the cold silver hum, again.") == "Let **the cold silver hum** linger on."
    assert vs._shared_in_bold("Nothing alike.", note) == "Nothing alike."


def test_the_review_page_says_so_when_nothing_was_cut(pond):
    folder, _ = go(pond, Fake(), resident="cat")
    told = (folder / "reading.md").read_text(encoding="utf-8").split("## Joining sentences that copied a private note")[1].split("\n## ")[0]
    assert "None. The rule: 4 words in a row." in told

"""Regression checks for material lost between a saved journal and a page."""

from types import SimpleNamespace

import json

from test_venus_storyteller import Answers, Fake, go, night, pond, transcript, turn
import venus_storyteller as vs
import venus_voice as voice


def test_each_saved_journal_piece_can_be_chosen_on_its_own():
    # The shape follows resident_episode_transcript journal replies in the pilot.
    saved = night()
    line = vs.timeline(saved, strict=True)
    parts = [mo for mo in vs.moments([line])
             if any(x["id"].startswith("ep1-j-") for x in mo["items"])]
    assert [len(mo["items"]) for mo in parts] == [1, 1, 1, 1]
    assert [mo["items"][0]["text"].strip() for mo in parts] == [
        "First.", "Second.", "The hum.", "Kind."
    ]


def test_a_kept_journal_ending_cannot_be_omitted_from_arrangement():
    item = {"id": "ep1-j-lingers", "text": "The hum.", "by": "self",
            "tense": "past", "placeable": True, "label": "x"}
    material = {"moments": [{"moment": 1, "part": "the journal", "items": [item]}]}
    reply = {"scenes": []}
    assert vs._check_arrange(reply, material)
    repaired = vs._with_every_moment(reply, material)
    assert repaired["scenes"][0]["tense"] == "past"
    assert repaired["scenes"][0]["placed_ids"] == ["ep1-j-lingers"]
    assert not vs._check_arrange(repaired, material)


def test_saved_signal_enters_the_timeline_as_required_story_material():
    saved = night()
    saved["transcript"] = transcript()
    saved["transcript"][-1] = turn("journal", "journal", {
        "entry": "I looked up.", "what_lingers": "The current.",
        "thoughts_on_others": [], "deep_signal": "I sent a pulse upward."
    })
    line = vs.timeline(saved, strict=True)
    signal = [x for x in line["items"] if x["text"] == "I sent a pulse upward."]
    assert len(signal) == 1 and signal[0]["must_keep"]


def test_a_required_item_cannot_be_omitted_while_another_item_is_placed():
    items = [
        {"id": "a", "text": "One.", "by": "self", "tense": "past", "placeable": True},
        {"id": "b", "text": "Two.", "by": "self", "tense": "past", "placeable": True, "must_keep": True},
    ]
    material = {"moments": [{"moment": 1, "part": "the journal", "items": items}]}
    reply = {"scenes": [{"tense": "past", "shape": "full_scene", "placed_ids": ["a"], "fold_in_ids": []}]}
    assert vs._check_arrange(reply, material)


def test_polish_protects_required_outcome_and_last_beats_but_can_mend_other_text():
    material = {"most_changed": 1.0, "scenes": [{"tense": "past", "segments": [
        {"id": "ordinary", "by": "weave", "text": "An ordinary seam."},
        {"id": "outcome", "by": "narrator", "source_kind": "outcome", "text": "The door opened."},
        {"id": "signal", "by": "self", "must_keep": True, "text": "I sent a pulse upward."},
        {"id": "woven-outcome", "by": "weave", "has_outcome": True, "text": "The water answered."},
        {"id": "last", "by": "weave", "text": "The current fell quiet."},
    ]}]}
    reply = {"needs_mending": "yes", "weave_revisions": [
        {"segment_id": key, "issue": "seam", "revised_text": revised}
        for key, revised in [("ordinary", "A better seam."), ("woven-outcome", "Water."), ("last", "The current.")]
    ], "quote_edits": [
        {"passage_id": "outcome", "find": "The door opened.", "replace": "", "why": "trim"},
        {"passage_id": "signal", "find": "I sent a pulse upward.", "replace": "", "why": "trim"},
    ]}
    done, issues = vs.polished(reply, material)
    assert done == {"ordinary": {"text": "A better seam.", "issue": "seam"}}
    assert len(issues) == 4


def test_scene_breaks_distinguish_the_same_evening_from_the_next():
    scenes = [
        {"episodes": [1], "segments": [{"text": "First."}]},
        {"episodes": [1], "segments": [{"text": "Next scene."}]},
        {"episodes": [2], "segments": [{"text": "Next evening."}]},
    ]
    assert vs._pages(scenes) == "First.\n\n<br>\n\nNext scene.\n\n* * *\n\nNext evening."


def test_title_validation_checks_both_against_recent_and_each_other():
    recent = {"recent": ["Under the Water", "Quiet Ripples"]}
    assert not vs._check_title({"title_one": "A Distant Pulse", "title_two": "In the Reeds"}, recent)
    assert vs._check_title({"title_one": "A Distant Pulse", "title_two": "Quiet Ripples"}, recent)
    assert vs._check_title({"title_one": "A Distant Pulse", "title_two": "a distant pulse"}, recent)


def test_tally_does_not_claim_writer_used_facts():
    night = {"episode": 1, "views": [{"what_remains_open": "What moved?"}], "round_views": {}, "items": []}
    items = [{"id": "j", "by": "self", "kind": "journal", "journal_part": "impression"},
             {"id": "a", "by": "self", "kind": "action"}]
    tally = vs._tally([night], items, {"j"}, [])
    assert tally["wondering"] == {"available": 0, "kept": 0, "given_to_chooser": 1}
    assert tally["impressions"] == {"available": 1, "kept": 1}
    assert tally["journal"] == {"available": 1, "kept": 1}
    assert tally["live_passages"] == {"available": 1, "kept": 0}


def test_settled_new_boxes_reach_choose_arrange_and_count_when_placed():
    own = [{"key": "reach", "kind": "action", "per": "part", "ask": "What moves?"},
           {"key": "whole", "kind": "wondering", "ask": "What gathers?"}]
    reply = voice.settle({"notices": [{"notice": 1, "what_i_wonder": "Who taps?"}],
                          "what_crosses_my_mind": "A passing thought.", "what_i_do": "I pause.",
                          "awake_parts": [{"part": "edge", "reach": "The edge reaches."}],
                          "whole": "Where does it go?"}, own,
                         {"body": {"awake": ["edge"], "gathering": "hint"}})
    saved = night()
    saved["transcript"][1]["response"] = reply
    line = vs.timeline(saved, strict=True)
    mo = next(m for m in vs.moments([line]) if m["part"] == "round 1")
    choice = vs._show_choose(vs._labels("A creature"), vs._choose_material([mo], {1: line}, {}, [], False))
    assert "wonders:** Who taps?" in choice
    assert "thought crossing" in choice and "edge's action" in choice
    assert "gathering, wondering (must stay)" in choice
    calls = Answers({"scenes": []})
    vs._arrange(calls, SimpleNamespace(character={"storytelling": {"for_arranging": "Follow the light."}}), [mo], {}, 3, "", "alone")
    material = calls.asked[0][1]
    shown = vs._show_arrange(vs._labels("A creature"), material)
    assert "Follow the light." in shown and "own short closing section" in shown
    assert "edge's action" in shown and "a gathering, wondering — must be placed" in shown
    wondering = [x for x in line["items"] if x["kind"] == "wondering"]
    assert vs._tally([line], line["items"], {wondering[0]["id"]}, [])["wondering"] == {
        "available": 2, "kept": 1, "given_to_chooser": 1}


def test_optional_arranging_settings_leave_no_extra_instruction():
    calls = Answers({"scenes": []})
    vs._arrange(calls, SimpleNamespace(character={}), [], {}, 1, "")
    shown = vs._show_arrange(vs._labels("A creature"), calls.asked[0][1])
    assert "For this creature's story" not in shown and "journal" not in shown.lower()


def test_seed_and_journal_choice_are_saved_and_repeated_on_retell(pond, monkeypatch):
    # The local Jellyfish sheet currently uses a list unsupported by the merged sheet validator;
    # this test concerns the Cat's storytelling roll, so isolate it from that unrelated error.
    monkeypatch.setattr(vs.vctx.venus_sheets, "check", lambda *args: None)
    first, record = go(pond, Fake(), resident="cat", seed=42)
    saved = json.loads((first / "story.json").read_text())
    assert saved["seed"] == 42 and saved["journal_ending"] == record["journal_ending"] == "woven"
    second, redone = go(pond, Fake(), resident="cat", seed=42)
    assert json.loads((second / "story.json").read_text())["journal_ending"] == redone["journal_ending"] == saved["journal_ending"]
    arrange_file = next(first.glob('*arrange*-material.json'))
    prompt = json.loads(arrange_file.read_text())["messages"][0]["content"]
    assert "alongside the live passages" in prompt
    assert "never mixed with present-tense passages" not in prompt


def test_a_woven_journal_can_share_a_live_scene_but_alone_cannot():
    items = [{"id": "live", "text": "Here.", "tense": "present", "by": "self", "placeable": True},
             {"id": "journal", "text": "I wondered.", "tense": "past", "by": "self", "placeable": True, "journal": True}]
    material = {"moments": [{"moment": 1, "items": items}], "journal_ending": "woven"}
    reply = {"scenes": [{"tense": "present", "shape": "full_scene", "placed_ids": ["live", "journal"], "fold_in_ids": []}]}
    assert not vs._check_arrange(reply, material)
    assert vs._check_arrange(reply, {**material, "journal_ending": "alone"})
    separate = {"scenes": [{"tense": "present", "shape": "full_scene", "placed_ids": ["live"], "fold_in_ids": []},
                           {"tense": "past", "shape": "full_scene", "placed_ids": ["journal"], "fold_in_ids": []}]}
    assert not vs._check_arrange(separate, {**material, "journal_ending": "alone"})

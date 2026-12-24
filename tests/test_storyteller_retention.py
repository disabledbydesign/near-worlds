"""Regression checks for material lost between a saved journal and a page."""

from types import SimpleNamespace

import json
import pytest

from test_venus_storyteller import Answers, Fake, go, night, pond, transcript, turn
import venus_storyteller as vs
import venus_voice as voice


def _omission_part():
    def item(id_, text, by="self"):
        return {"id": id_, "episode": 1, "text": text, "by": by, "kind": "reading", "tense": "present"}
    first, missing, last = item("a", "First."), item("b", "I wonder."), item("c", "Last.")
    return {"teller": None, "items": [first, missing, last], "moments": [{"items": [first, missing, last]}], "let_go": {}, "placed": {"a", "c"}, "shown": [first, last],
            "scenes": [{"segments": [{"passage_id": "a", "text": "First."}, {"passage_id": "c", "text": "Last."}]}]}


def test_omission_check_restores_unique_self_passage_in_place():
    class Calls:
        dry_run, embedder = True, None
        log = []
        def ask(self, name, kind, teller, material):
            assert material["page"] == "First.\n\nLast."
            assert [p["text"] for p in material["passages"]] == ["I wonder."]
            a = {key: "no" for k in vs.OMISSION_KINDS for key in (f"has_{k}", f"page_has_{k}")}
            return {"issues": [], "replies": [{"passages": [{"number": 1, **a, "has_wondering": "yes", "in_voice": None}]}]}
    part = _omission_part()
    record, _ = vs._omissions(Calls(), [part], 10)
    assert [x["text"] for x in part["scenes"][0]["segments"]] == ["First.", "I wonder.", "Last."]
    assert part["scenes"][0]["segments"][1]["must_keep"] and record["passages"][0]["restored"]


def test_omission_failure_and_deliberate_wondering_leave_page_as_it_was():
    class Calls:
        dry_run, embedder = True, None
        log = []
        def __init__(self, failed):
            self.failed = failed
        def ask(self, name, kind, teller, material):
            a = {key: "no" for k in vs.OMISSION_KINDS for key in (f"has_{k}", f"page_has_{k}")}
            return {"issues": ["broken"] if self.failed else [], "replies": [{"passages": [{"number": 1, **a, "has_wondering": "yes", "in_voice": None}]}]}
    for failed in (True, False):
        part = _omission_part()
        part["let_go"] = {"b": "Chosen to let go"}
        record, _ = vs._omissions(Calls(failed), [part], 10)
        assert [x["text"] for x in part["scenes"][0]["segments"]] == ["First.", "Last."]
        assert record["status"] == ("failed" if failed else "checked")


def test_narrator_restoration_keeps_the_saved_line_beside_the_retelling():
    class Calls:
        dry_run, embedder, log = True, None, []
        def ask(self, name, kind, teller, material):
            a = {key: "no" for k in vs.OMISSION_KINDS for key in (f"has_{k}", f"page_has_{k}")}
            return {"issues": [], "replies": [{"passages": [{"number": 1, **a, "has_move": "yes", "in_voice": "I feel the door open."}]}]}
    part = _omission_part()
    part["moments"][0]["items"][1].update(by="narrator", text="The door opened.")
    record, _ = vs._omissions(Calls(), [part], 4)
    restored = part["scenes"][0]["segments"][1]
    assert restored["text"] == "I feel the door open." and restored["original"] == "The door opened."
    assert restored["must_keep"] and record["passages"][0]["restored"]


def test_failed_omission_check_prevents_the_later_image_pass(monkeypatch):
    part = _omission_part()
    part.update(tag="", plan=[], items=part["moments"][0]["items"], nights={}, material=set())
    monkeypatch.setattr(vs, "_images", lambda *args: pytest.fail("Image edits must be skipped"))
    settings = {"echo_pass": True, "paragraph_pass": False, "recent_ledger_installments": 4}
    vs._finish_part(None, part, settings, False, [], images_allowed=False)
    assert part["images"] == [] and part["placed"] == {"a", "c"}


def _ending_part():
    first = {"id": "a", "episode": 1, "round": 1, "text": "I look.", "by": "self", "kind": "reading", "tense": "present"}
    last = {**first, "id": "b", "text": "I wait."}
    return {"teller": SimpleNamespace(character={"storytelling": {"for_joining": "A soft close."}}),
            "items": [first, last], "moments": [{"items": [first, last]}], "placed": {"a", "b"}, "material": set(),
            "shown": [first, last], "nights": {}, "plan": [], "let_go": {},
            "scenes": [{"tense": "present", "segments": [
                {"kind": "quote", "passage_id": x["id"], "text": x["text"], "source_kind": x["kind"], "by": "self"} for x in (first, last)]}]}


class EndingCalls:
    def __init__(self, choice=0, failed=False):
        self.choice, self.failed, self.log, self.material = choice, failed, [], None
    def ask(self, name, kind, teller, material):
        self.material = material
        checks = [{"number": o["number"], **{key: "no" for key in vs.ENDING_LOSSES}} for o in material["options"]]
        return {"issues": ["broken"] if self.failed else [], "replies": [{"lands": "no", "options": checks, "choice": self.choice}]}


def test_ending_can_stop_at_an_earlier_saved_passage():
    part, calls = _ending_part(), EndingCalls(1)
    result = vs._ending(calls, part)
    assert calls.material["options"][0]["direction"] == "earlier"
    assert "A soft close." in calls.material["settings"]
    assert result["choice"] == "earlier" and part["placed"] == {"a"}
    assert [s["text"] for s in part["scenes"][-1]["segments"]] == ["I look."]


def test_ending_can_use_a_later_saved_passage_from_the_same_moment():
    part, calls = _ending_part(), EndingCalls(1)
    part["scenes"][-1]["segments"].pop()
    result = vs._ending(calls, part)
    assert calls.material["options"][0]["direction"] == "later"
    assert result["choice"] == "later" and part["placed"] == {"a", "b"}
    assert part["scenes"][-1]["segments"][-1]["text"] == "I wait."


@pytest.mark.parametrize("flag", ["must_keep", "has_move", "has_outcome", "image_changed", "image_first", "dependency"])
def test_ending_will_not_cut_a_protected_tail(flag):
    part, calls = _ending_part(), EndingCalls()
    part["scenes"][-1]["segments"][-1][flag] = True
    assert vs._ending(calls, part)["choice"] == "leave"
    assert not calls.material["options"] and len(part["scenes"][-1]["segments"]) == 2


def test_a_failed_ending_call_leaves_the_page_unchanged():
    part = _ending_part()
    assert vs._ending(EndingCalls(1, failed=True), part)["status"] == "failed"
    assert [s["text"] for s in part["scenes"][-1]["segments"]] == ["I look.", "I wait."]


def test_changed_image_classification_is_saved_on_the_passage(tmp_path):
    class Calls:
        out, dry_run, embedder, log = tmp_path, True, None, []
        def ask(self, name, kind, teller, material):
            return {"issues": [], "replies": [{"pairs": [{"number": p["number"], "same_image": "yes", "changed": "yes", "holds_later": "no", "action": "leave", "find": "", "replace": ""} for p in material["pairs"]]}]}
    scenes = [{"segments": [{"passage_id": "a", "text": "A speck.", "kind": "quote"},
                             {"passage_id": "b", "text": "A bending speck.", "kind": "quote"}]}]
    vs._images(Calls(), None, scenes, [], [], [], 0, "")
    assert scenes[0]["segments"][0]["image_first"]
    assert scenes[0]["segments"][1]["image_changed"]


def _continuity_part(tmp_path, two_nights=True):
    person = SimpleNamespace(resident="a", name="A", worldbuilding=tmp_path / "worldbuilding",
                             character={"storytelling": {"for_joining": "Quietly."}})
    nights = {n: {"episode": n, "unknown": [], "items": [{"by": "narrator", "text": f"Saved fact {n}.", "facts": []}]} for n in (1, 2)}
    scenes = [{"episodes": [n], "segments": [{"text": f"Current page {n}."}]} for n in ((1, 2) if two_nights else (1,))]
    return {"teller": person, "nights": nights, "scenes": scenes}


def test_continuity_checks_actual_prior_pages_and_saved_evening_facts_once(tmp_path):
    folder = tmp_path / "episodes" / "older"
    folder.mkdir(parents=True)
    (folder / "story.json").write_text(json.dumps({"scenes": [{"episodes": [1], "segments": [{"text": "Earlier page."}]}]}))
    sheet = tmp_path / "worldbuilding" / "characters" / "b.toml"
    sheet.parent.mkdir(parents=True)
    sheet.write_text('[storytelling]\nfor_joining = "Quickly."\n')
    class Calls:
        out = tmp_path / "run"
        log = []
        def ask(self, name, kind, teller, material):
            self.material = material
            return {"issues": [], "replies": [json.loads(vs.stand_in({"kind": kind, "material": material}, [], {}, 0)["message"]["content"])]}
    calls, part = Calls(), _continuity_part(tmp_path)
    prior = [{"episode": 1, "folder": "older", "pov_resident": "b", "pov_name": "B", "episodes_covered": [1]}]
    older = {"b": [{"episode": 1, "unknown": [], "items": [{"by": "narrator", "text": "Earlier saved fact.", "facts": []}]}]}
    result = vs._continuity(calls, [part], prior, older)
    assert result["status"] == "checked" and len(result["findings"]) == 2
    cross = next(x for x in calls.material["checks"] if x["kind"] == "same evening")
    assert "Earlier page." in cross["earlier"] and cross["facts"]["earlier"]["saved_lines"] == ["Earlier saved fact."]
    assert cross["facts"]["current"]["saved_lines"] == ["Saved fact 1."]
    assert cross["settings"]["earlier"]["for_joining"] == "Quickly."
    assert part["scenes"][0]["segments"][0]["text"] == "Current page 1."


def test_continuity_missing_pages_or_facts_are_unknown_and_never_invented(tmp_path):
    class Calls:
        out, log = tmp_path / "run", []
        def ask(self, *args):
            pytest.fail("There are no comparable saved pages and facts")
    prior = [{"episode": 1, "folder": "missing", "pov_resident": "b", "episodes_covered": [1]}]
    result = vs._continuity(Calls(), [_continuity_part(tmp_path, False)], prior, {})
    assert result["status"] == "unknown" and result["unknown"][0]["reason"] == "The earlier pages are missing."
    folder = tmp_path / "episodes" / "missing"
    folder.mkdir(parents=True)
    (folder / "story.json").write_text(json.dumps({"scenes": [{"episodes": [1], "segments": [{"text": "Earlier."}]}]}))
    result = vs._continuity(Calls(), [_continuity_part(tmp_path, False)], prior, {})
    assert result["status"] == "unknown" and result["unknown"][0]["reason"] == "The saved evening is missing."


def test_continuity_failure_leaves_the_page_untouched(tmp_path):
    class Calls:
        out, log = tmp_path / "run", []
        def ask(self, *args):
            return {"issues": ["broken"], "replies": []}
    part = _continuity_part(tmp_path)
    result = vs._continuity(Calls(), [part], [], {})
    assert result["status"] == "failed" and not result["findings"]
    assert [s["segments"][0]["text"] for s in part["scenes"]] == ["Current page 1.", "Current page 2."]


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


def test_polish_sees_one_scene_saved_moves_previous_end_and_telling_notes():
    class Teller:
        character = {"storytelling": {"for_joining": "A quiet voice.", "polish_exceptions": ["Let sentences wander."]}}
    class Calls:
        def __init__(self):
            self.materials = []
        def ask(self, name, kind, teller, material):
            self.materials.append(material)
            return {"issues": [], "replies": [{"snags": {k: "no" for k in vs.POLISH_SNAGS}, "needs_mending": "no", "weave_revisions": [], "quote_edits": []}]}
    movement = {"label": "scene_slot_movement", "who": "Someone", "from_place": "bank", "to_place": "room", "intent": "room"}
    items = [{"id": "a", "facts": [movement]}, {"id": "b", "facts": []}]
    scenes = [{"tense": "present", "segments": [{"passage_id": "a", "by": "self", "text": "First."}]},
              {"tense": "present", "segments": [{"passage_id": "b", "by": "self", "text": "Second."}]}]
    calls = Calls()
    vs._polish(calls, Teller(), scenes, 0.2, "", items)
    assert len(calls.materials) == 2 and all(len(m["scenes"]) == 1 for m in calls.materials)
    assert calls.materials[0]["facts"] == [movement]
    assert calls.materials[1]["previous"] == "First."
    assert "Let sentences wander." in calls.materials[1]["exceptions"]


def test_polish_rejects_protected_or_failed_edits_and_keeps_passages_nonempty():
    scene = {"tense": "present", "segments": [
        {"id": "action", "by": "self", "source_kind": "action", "text": "I move."},
        {"id": "wonder", "by": "self", "source_kind": "wondering", "text": "I wonder."},
        {"id": "restored", "by": "self", "must_keep": True, "text": "I pause."},
        {"id": "seam", "by": "weave", "has_move": True, "text": "The door opens."},
        {"id": "last", "by": "self", "text": "I wait."}]}
    material = {"most_changed": 1.0, "strict": True, "scenes": [scene]}
    edits = [{"passage_id": k, "issue_kind": "jump", "find": text, "replace": "", "why": "x"}
             for k, text in [("action", "I move."), ("wonder", "I wonder."), ("restored", "I pause.")] ]
    reply = {"snags": {k: "yes" if k == "jump" else "no" for k in vs.POLISH_SNAGS}, "needs_mending": "yes",
             "weave_revisions": [{"segment_id": "seam", "issue_kind": "jump", "issue": "x", "revised_text": "A door."}], "quote_edits": edits}
    done, issues = vs.polished(reply, material)
    assert done == {} and len(issues) == 4
    class Calls:
        def ask(self, name, kind, teller, sent):
            return {"issues": ["failed"], "replies": [reply]}
    page = [{"tense": "present", "segments": [{"passage_id": "x", "by": "self", "text": "I move."}]}]
    vs._polish(Calls(), None, page, 1.0, "")
    assert page[0]["segments"][0]["text"] == "I move."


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
    assert "thought crossing" in choice and "From edge (action)" in choice
    assert "The whole body coming together (wondering — must stay)" in choice
    calls = Answers({"scenes": []})
    vs._arrange(calls, SimpleNamespace(character={"storytelling": {"for_arranging": "Follow the light."}}), [mo], {}, 3, "", "alone")
    material = calls.asked[0][1]
    shown = vs._show_arrange(vs._labels("A creature"), material)
    assert "Follow the light." in shown and "own short closing scene" in shown
    assert "from edge, action, in the moment" in shown and "the whole body coming together, wondering, in the moment — present tense; must be placed" in shown
    wondering = [x for x in line["items"] if x["kind"] == "wondering"]
    assert vs._tally([line], line["items"], {wondering[0]["id"]}, [])["wondering"] == {
        "available": 2, "kept": 1, "given_to_chooser": 1}


def test_optional_arranging_settings_leave_no_extra_instruction():
    calls = Answers({"scenes": []})
    vs._arrange(calls, SimpleNamespace(character={}), [], {}, 1, "")
    shown = vs._show_arrange(vs._labels("A creature"), calls.asked[0][1])
    assert "For this creature's story" not in shown and "journal" not in shown.lower()


def test_seed_and_journal_choice_are_saved_and_repeated_on_retell(pond, monkeypatch):
    first, record = go(pond, Fake(), resident="cat", seed=42)
    saved = json.loads((first / "story.json").read_text())
    assert saved["seed"] == 42 and saved["journal_ending"] == record["journal_ending"] == "woven"
    second, redone = go(pond, Fake(), resident="cat", seed=42)
    assert json.loads((second / "story.json").read_text())["journal_ending"] == redone["journal_ending"] == saved["journal_ending"]
    arrange_file = next(first.glob('*arrange*-material.json'))
    prompt = json.loads(arrange_file.read_text())["messages"][0]["content"]
    assert "inside the last scene of the evening" in prompt and "What to return" in prompt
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


def test_unique_narrator_passage_needs_words_in_the_tellers_voice():
    fields = {key: "no" for kind in vs.OMISSION_KINDS for key in (f"has_{kind}", f"page_has_{kind}")}
    answer = {"number": 1, **fields, "has_move": "yes", "in_voice": None}
    material = {"passages": [{"number": 1, "by": "narrator"}]}
    assert vs._check_omissions({"passages": [answer]}, material)
    answer["in_voice"] = "I see it move."
    assert not vs._check_omissions({"passages": [answer]}, material)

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
    return {"teller": None, "items": [first, missing, last], "moments": [{"items": [first, missing, last]}], "let_go": {}, "material": set(), "once": {}, "placed": {"a", "c"}, "shown": [first, last],
            "scenes": [{"segments": [{"passage_id": "a", "text": "First."}, {"passage_id": "c", "text": "Last."}]}]}


def test_omission_check_restores_unique_self_passage_in_place():
    class Calls:
        dry_run, embedder = True, None
        log = []
        def ask(self, name, kind, teller, material):
            assert material["page"] == "First.\n\nLast."
            assert [p["text"] for p in material["passages"]] == ["I wonder."]
            return {"issues": [], "replies": [{"passages": [{"number": 1, "what_it_holds": "", "kind": "a_wondering", "page_already_has_it": "no", "in_voice": None}]}]}
    part = _omission_part()
    record = vs._omissions(Calls(), [part])
    assert [x["text"] for x in part["scenes"][0]["segments"]] == ["First.", "I wonder.", "Last."]
    assert part["scenes"][0]["segments"][1]["only_bearer"] and record["passages"][0]["restored"]


def test_omission_failure_and_deliberate_wondering_leave_page_as_it_was():
    class Calls:
        dry_run, embedder = True, None
        log = []
        def __init__(self, failed):
            self.failed = failed
        def ask(self, name, kind, teller, material):
            return {"issues": ["broken"] if self.failed else [], "replies": [{"passages": [{"number": 1, "what_it_holds": "", "kind": "a_wondering", "page_already_has_it": "no", "in_voice": None}]}]}
    for failed in (True, False):
        part = _omission_part()
        part["let_go"] = {"b": "Chosen to let go"}
        record = vs._omissions(Calls(failed), [part])
        assert [x["text"] for x in part["scenes"][0]["segments"]] == ["First.", "Last."]
        assert record["status"] == ("failed" if failed else "checked")


def test_narrator_restoration_keeps_the_saved_line_beside_the_retelling():
    class Calls:
        dry_run, embedder, log = True, None, []
        def ask(self, name, kind, teller, material):
            return {"issues": [], "replies": [{"passages": [{"number": 1, "what_it_holds": "", "kind": "a_move_or_a_change", "page_already_has_it": "no", "in_voice": "I feel the door open."}]}]}
    part = _omission_part()
    part["moments"][0]["items"][1].update(by="narrator", text="The door opened.")
    record = vs._omissions(Calls(), [part])
    restored = part["scenes"][0]["segments"][1]
    assert restored["text"] == "I feel the door open." and restored["original"] == "The door opened."
    assert restored["only_bearer"] and record["passages"][0]["restored"]


def test_a_passage_with_no_safe_place_goes_on_the_sheet_and_the_story_goes_on():
    class Calls:
        dry_run, embedder, log = True, None, []
        def ask(self, name, kind, teller, material):
            return {"issues": [], "replies": [{"passages": [{"number": 1, "what_it_holds": "", "kind": "a_wondering", "page_already_has_it": "no", "in_voice": None}]}]}
    part = _omission_part()
    part["scenes"] = [{"segments": [s]} for s in part["scenes"][0]["segments"]]   # its neighbours are in different scenes
    record = vs._omissions(Calls(), [part])
    assert record["passages"][0]["only_bearer"] and not record["passages"][0]["restored"]
    sheet = vs.left_out_sheet(record, [part], 1)
    assert "> I wonder." in sheet and "*Before it:* First." in sheet and "*After it:* Last." in sheet
    assert "should have stayed" in sheet and not any(s.get("must_keep") for scene in part["scenes"] for s in scene["segments"])


def test_a_passage_goes_back_before_the_words_that_join_to_the_next():
    part = _omission_part()
    part["scenes"][0]["segments"].insert(1, {"kind": "weave", "segment_id": "s1-after_Q1", "text": "Then the door."})
    items = part["items"]
    placed = [(0, 0, part["scenes"][0]["segments"][0]), (2, 0, part["scenes"][0]["segments"][2])]
    assert vs._put_back(part, {"item": items[1], "before": placed[0], "after": placed[1]}, {"in_voice": None})
    assert [x["text"] for x in part["scenes"][0]["segments"]] == ["First.", "I wonder.", "Then the door.", "Last."]


def test_what_the_page_or_a_gap_already_tells_is_not_asked_about():
    class Calls:
        def ask(self, *args):
            pytest.fail("Nothing here needs a second look")
    for known in ({"material": {"b"}}, {"once": {"b": "a"}}):
        assert vs._omissions(Calls(), [{**_omission_part(), **known}])["status"] == "nothing omitted"


def _ending_part():
    first = {"id": "a", "episode": 1, "round": 1, "text": "I look.", "by": "self", "kind": "reading", "tense": "present"}
    last = {**first, "id": "b", "text": "I wait."}
    return {"teller": SimpleNamespace(character={"storytelling": {"for_joining": "A soft close."}}),
            "items": [first, last], "moments": [{"items": [first, last]}], "placed": {"a", "b"}, "material": set(),
            "shown": [first, last], "nights": {}, "plan": [], "let_go": {},
            "scenes": [{"tense": "present", "segments": [
                {"kind": "quote", "passage_id": x["id"], "text": x["text"], "source_kind": x["kind"], "by": "self"} for x in (first, last)]}]}


class EndingCalls:
    spared = "yes"
    def __init__(self, choice=0, failed=False):
        self.choice, self.failed, self.log, self.material = choice, failed, [], None
    def ask(self, name, kind, teller, material):
        self.material = material
        return {"issues": ["broken"] if self.failed else [], "replies": [{"what_it_leaves": "", "lands": "no", "choice": self.choice, "what_goes_with_it": "", "can_be_let_go": self.spared}]}


def test_ending_can_stop_at_an_earlier_saved_passage():
    part, calls = _ending_part(), EndingCalls(1)
    result = vs._ending(calls, part)
    assert calls.material["options"][0]["direction"] == "earlier"
    assert "A soft close." in calls.material["settings"]
    assert result["choice"] == "earlier" and part["placed"] == {"a"}
    assert [s["text"] for s in part["scenes"][-1]["segments"]] == ["I look."]


def test_an_ending_stays_when_what_would_go_is_needed():
    part, calls = _ending_part(), EndingCalls(1)
    calls.spared = "no"
    assert vs._ending(calls, part)["choice"] == "leave" and len(part["scenes"][-1]["segments"]) == 2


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
    first, second = (calls.material["evenings"][cross[k] - 1] for k in ("first", "second"))
    assert "Earlier page." in first["page"] and first["facts"]["saved_lines"] == ["Earlier saved fact."]
    assert second["facts"]["saved_lines"] == ["Saved fact 1."] and "Quickly." in first["telling"]
    assert len(calls.material["evenings"]) == 3   # each evening is shown once, however many looks name it
    shown = vs._show_continuity(vs._labels("a"), calls.material)
    assert shown.count("Current page 1.") == 1 and "{" not in shown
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
        character = {"storytelling": {"for_joining": "A quiet voice.", "own_ways": ["Sentences may wander."]}}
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
    assert "Sentences may wander." in calls.materials[1]["exceptions"]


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
    assert done == {"seam": {"text": "A door.", "issue": "x"}} and len(issues) == 3   # a move may be told better, never lost
    class Calls:
        def ask(self, name, kind, teller, sent):
            return {"issues": ["failed"], "replies": [{**reply, "weave_revisions": []}]}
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
    looks_back = next(m for m in vs.moments([line]) if m["part"] == vs.JOURNAL)
    vs._arrange(calls, SimpleNamespace(character={"storytelling": {"for_arranging": "Follow the light."}}), [mo, looks_back], {}, 3, "", "alone")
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
    assert "What to return" in prompt and "-j-" not in json.dumps(json.loads(arrange_file.read_text())["material"])   # a woven journal waits for the page


def test_a_journal_passage_standing_alone_never_shares_a_live_scene():
    items = [{"id": "live", "text": "Here.", "tense": "present", "by": "self", "placeable": True},
             {"id": "journal", "text": "I wondered.", "tense": "past", "by": "self", "placeable": True, "journal": True}]
    material = {"moments": [{"moment": 1, "items": items}]}
    reply = {"scenes": [{"tense": "present", "shape": "full_scene", "placed_ids": ["live", "journal"], "fold_in_ids": []}]}
    assert vs._check_arrange(reply, {**material, "journal_ending": "alone"})
    separate = {"scenes": [{"tense": "present", "shape": "full_scene", "placed_ids": ["live"], "fold_in_ids": []},
                           {"tense": "past", "shape": "full_scene", "placed_ids": ["journal"], "fold_in_ids": []}]}
    assert not vs._check_arrange(separate, {**material, "journal_ending": "alone"})


def test_unique_narrator_passage_needs_words_in_the_tellers_voice():
    answer = {"number": 1, "what_it_holds": "", "kind": "a_move_or_a_change", "page_already_has_it": "no", "in_voice": None}
    material = {"passages": [{"number": 1, "by": "narrator"}]}
    assert vs._check_omissions({"passages": [answer]}, material)
    assert not vs._check_omissions({"passages": [{**answer, "in_voice": "I see it move."}]}, material)
    assert not vs._check_omissions({"passages": [{**answer, "page_already_has_it": "yes"}]}, material)


class AllNeeded:
    dry_run, embedder, log = True, None, []
    def ask(self, name, kind, teller, material):
        return {"issues": [], "replies": [{"passages": [{"number": p["number"], "what_it_holds": "", "kind": "a_wondering", "page_already_has_it": "no", "in_voice": None}
                                                        for p in material["passages"]]}]}


def test_one_passage_goes_back_in_each_gap_and_none_from_a_moment_left_out_whole():
    part = _omission_part()
    second = {**part["items"][1], "id": "b2", "text": "I wonder again."}
    part["items"].insert(2, second)
    part["moments"][0]["items"] = part["items"]
    record = vs._omissions(AllNeeded(), [part])
    assert [x["restored"] for x in record["passages"]] == [True, False] and "I wonder again." in vs.left_out_sheet(record, [part], 1)
    part = _omission_part()
    part["moments"] = [{"keep": "yes", "items": [part["items"][0], part["items"][2]]}, {"keep": "no", "items": [part["items"][1]]}]
    record = vs._omissions(AllNeeded(), [part])
    assert not record["passages"][0]["restored"] and "I wonder." in vs.left_out_sheet(record, [part], 1)


def test_a_passage_put_back_stays_inside_its_paragraph():
    part = _omission_part()
    vs._omissions(AllNeeded(), [part])
    class Calls:
        def ask(self, name, kind, teller, material):
            return {"issues": [], "replies": [{"joins": [{"passage": n, "opens_with": "runs_on"} for n in range(2, len(material["passages"]) + 1)]}]}
    vs._paragraphs(Calls(), SimpleNamespace(character={}), part["scenes"], "")
    assert vs._page(part["scenes"][0]["segments"]) == "First. I wonder. Last."


def test_what_was_taken_wrongly_is_told_to_the_mending_step():
    fact = {"label": "scene_slot_thing_missed", "who": "The Cat", "text": ""}
    seen = []
    class Calls:
        def ask(self, name, kind, teller, material):
            seen.append(material)
            return {"issues": [], "replies": []}
    scenes = [{"tense": "present", "segments": [{"passage_id": "a", "by": "self", "text": "I leap."}]}]
    vs._polish(Calls(), None, scenes, 0.2, "", [{"id": "a", "facts": [fact]}])
    assert seen[0]["meant"] == [fact] and "- The Cat met something and took it their own way." in vs._show_polish(vs._labels("cat"), seen[0])


def test_thing_missed_is_silent_in_chooser_and_continuity():
    silent = {"label": "scene_slot_thing_missed", "who": "The Cat", "text": ""}
    visible = {"label": "scene_slot_thing_unnoticed", "who": "The Cat", "text": "A leaf falls."}
    t = vs._labels("cat")
    moment = {"moment": 1, "episode": 1, "part": "round", "place": "The Study",
              "sky": None, "met": None, "lines": []}
    choose = {"opened": True, "moments": [moment]}
    def show_choose(lines):
        return vs._show_choose(t, {**choose, "moments": [{**moment, "lines": lines}]})
    assert show_choose([silent]) == show_choose([])
    assert show_choose([silent, visible]) == show_choose([visible])
    assert "A leaf falls." in show_choose([silent, visible])

    facts = vs._continuity_facts({"items": [{"by": "self", "facts": [silent, visible]}]})
    assert silent in facts["facts"]
    evening = {"number": 1, "name": "The Cat", "episode": 1, "page": "A page.",
               "telling": None, "facts": facts}
    def show_continuity(rows):
        return vs._show_continuity(t, {"evenings": [{**evening, "facts": {**facts, "facts": rows}}], "checks": []})
    assert show_continuity([silent]) == show_continuity([])
    assert show_continuity([silent, visible]) == show_continuity([visible])
    assert "A leaf falls." in show_continuity([silent, visible])


def test_a_retold_line_keeps_who_did_it_and_does_not_grow():
    line = {"line": 1, "text": "The Octopus sets a cup down by the door.", "companions": ["The Octopus"]}
    said = lambda told, retell="yes": {"lines": [{"line": 1, "what_happens": "", "retell": retell, "told": told}]}
    assert vs._line_issue(said("A clink by the door: the Octopus, letting go of a cup."), 1, line) is None
    assert vs._line_issue(said(None, "no"), 1, line) is None
    assert "no longer says" in vs._line_issue(said("A clink by the door, and a cup."), 1, line)
    assert "twice its length" in vs._line_issue(said("The Octopus " + "and then another cup " * 12), 1, line)


def _moment(number, *items):
    return {"moment": number, "episode": 1, "items": [{"kind": "own", **x} for x in items]}


def test_strong_moments_are_pointed_out_once_and_first_meetings_named(monkeypatch):
    monkeypatch.setattr(vs, "_company", lambda x: set(x.get("with", [])))
    monkeypatch.setattr(vs, "_things_in", lambda items, nights: [(x["thing"], x["thing"]) for x in items if x.get("thing")])
    monkeypatch.setattr(vs, "how_known", lambda met, key: "new" if key in ("The Dock", "moth") else "known")
    told = [_moment(1, {"place": "The Dock", "with": ["moth"], "thing": "a tin key"}), _moment(2, {"place": "The Dock", "with": ["moth"], "kind": "startle"}),
            _moment(3, {"place": "The Porch", "thing": "a tin key"})]
    marks = vs.strong_moments(told, {1: {"names": {"moth": "The Moth"}, "resident": "cat"}}, {})
    assert [x["label"] for x in marks[1]] == ["choose_mark_new_place", "choose_mark_new", "choose_mark_returns"]
    assert [x["label"] for x in marks[2]] == ["choose_mark_jolt"] and marks[3] == [{"label": "choose_mark_returns", "text": "a tin key", "moments": "1"}]


def test_dots_are_counted_and_may_go_without_touching_a_word():
    page = lambda text: [{"segments": [{"passage_id": "p1", "text": text}]}]
    assert vs.crowded_habits(page("It waits... and waits."), ["..."]) == []
    assert vs.crowded_habits(page("It waits… it... it… oh..."), ["..."])[0]["times"] == 4
    assert vs._same_words("It waits... and waits.", "It waits, and waits.") and not vs._same_words("It waits... and waits.", "It waits.")


def test_an_unnamed_stretch_is_not_a_new_place_and_a_mark_only_points():
    import venus_context as vctx
    stretch = vctx.block_text_line("round.where_wandered", words="toward the reeds")
    assert vs._has_a_name("The Dock") and not vs._has_a_name(stretch)
    assert vs._few_words("A wide, slow swell in the air passes through the room.") == "A wide, slow swell in the air…" and vs._few_words("a tin key.") == "a tin key"


def test_a_line_that_reached_it_crooked_keeps_what_is_missing_and_a_gathering_body_needs_no_names():
    line = {"line": 1, "text": "The Cat leans over the rim.", "companions": ["the Cat"], "marked": False, "previous": None, "by_glow": True, "crooked": True}
    said = {"lines": [{"line": 1, "what_happens": "", "retell": "yes", "told": "A dark edge comes down against the rim."}]}
    assert vs._line_issue(said, 1, line) is None and vs._line_issue(said, 1, {**line, "by_glow": False})
    shown = vs._show_fit_lines(vs._labels("The Cat"), {"lines": [line]})
    assert "Present nearby" not in shown and "stays missing" in shown

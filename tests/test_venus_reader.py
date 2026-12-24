import copy
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import venus_reader as reader


def response():
    def a(value, sure="the_page_says", quote=""):
        return {"answer": value, "how_sure": sure, "quote": quote}
    return {"place": a("The Room"), "companions": a([]), "bodies": [], "happenings": [],
            "wanting": a("waits"), "evening": a("first"), "movement": a("stayed"), "never_introduced": []}


def scene():
    return {"episodes": [1], "places": ["The Room"], "companions": [], "segments": [
        {"text": "I wait by the window.", "kind": "weave"}]}


def test_reader_sees_only_pages(tmp_path):
    folder = tmp_path / "story"
    folder.mkdir()
    story = {"pov_resident": "SECRET_RESIDENT", "scenes": [scene()]}
    story["scenes"][0]["places"] = ["SECRET_PLACE"]
    story["scenes"][0]["companions"] = ["SECRET_COMPANION"]
    (folder / "story.json").write_text(json.dumps(story))
    inputs = []
    def caller(call, messages, schema, temperature):
        inputs.append((call, messages, schema))
        return {"message": {"content": json.dumps(response())}}
    reader.run(folder, tmp_path / "out", caller)
    sent = json.dumps(inputs)
    assert "I wait by the window." in sent
    assert "SECRET_PLACE" not in sent
    assert "SECRET_COMPANION" not in sent
    assert "SECRET_RESIDENT" not in sent


def test_wrong_place_is_caught():
    reply = response()
    reply["place"]["answer"] = "The Garden"
    faults, _ = reader.check(reply, "I wait by the window.", scene(), {"places": ["The Room"], "companions": []})
    assert any(f["field"] == "place" and "did not name" in f["issue"] for f in faults)


def test_a_thing_never_introduced_is_listed_with_the_readers_question():
    reply = response()
    reply["never_introduced"] = [{"quote": "the window", "answer": "Which window?"}]
    faults, _ = reader.check(reply, "I wait by the window.", scene(), {"places": ["The Room"], "companions": []})
    assert [f["issue"] for f in faults] == ["Which window?"]


def test_the_first_scene_has_no_evening_before_it():
    reply, ref = response(), {"places": ["The Room"], "companions": []}
    reply["evening"] = {"answer": "It begins mid-scene.", "how_sure": "i_am_lost", "quote": ""}
    first, later = (reader.check(reply, pages, scene(), ref)[0] for pages in ("I wait by the window.", "It rained.\n\nI wait by the window."))
    assert not first and [f["field"] for f in later] == ["evening"]


def test_left_open_is_never_a_fault():
    reply = response()
    reply["place"] = {"answer": "The Garden", "how_sure": "left_open_on_purpose", "quote": "invented"}
    faults, quotations = reader.check(reply, "I wait by the window.", scene(), {"places": ["The Room"], "companions": []})
    assert not faults
    assert not quotations[0]["on_page"]


def test_invented_quotation_is_marked():
    reply = response()
    reply["wanting"]["quote"] = "a different window"
    faults, quotations = reader.check(reply, "I wait by the window.", scene(), {"places": ["The Room"], "companions": []})
    assert not faults and [q["quote"] for q in quotations if not q["on_page"]] == ["a different window"]
    assert not next(q for q in quotations if q["field"] == "wanting")["on_page"]


def test_scene_can_span_rounds():
    s = copy.deepcopy(scene())
    s["segments"] += [{"passage_id": "ep1-r2-do", "text": "one"}, {"passage_id": "ep1-r3-do", "text": "two"}]
    assert reader.scene_rounds(s) == [(1, 2), (1, 3)]


def test_catalogue_accumulates_stories_and_preserves_fixes_on_reread(tmp_path):
    root = tmp_path / "stories"
    (root / "state").mkdir(parents=True)
    (root / "state" / "storyteller.json").write_text("{}")
    first = root / "episodes" / "one"
    first.mkdir(parents=True)
    closing = {"episodes": [2], "places": ["The Room"], "segments": [
        {"passage_id": "ep2-r1-read", "kind": "quote", "text": "I see the window."}]}
    story = {"pov_resident": "a", "scenes": [scene()], "coda": {"resident": "b", "episode": 2}, "coda_scenes": [closing]}
    (first / "story.json").write_text(json.dumps(story))
    def caller(call, messages, schema, temperature):
        reply = response()
        if call["name"] == "scene-1":
            reply["place"]["answer"] = "The Garden"
        else:
            reply["never_introduced"] = [{"quote": "the window", "answer": "Which window?"}]
        return {"message": {"content": json.dumps(reply)}}
    reader.run(first, tmp_path / "reading-1", caller)
    path = root / reader.CATALOGUE
    saved = json.loads(path.read_text())
    assert saved["counts"] == {"place: differs from saved record": 1, "never introduced": 1}
    coda = next(x for x in saved["findings"] if x["creature"] == "b")
    assert coda["night"] == 2 and coda["quote"] == "the window" and coda["what_fixed_it"] == ""
    assert coda["prompt_version"].startswith("sha256:") and coda["who_spotted_it"] == "reader"
    coda["what_fixed_it"] = "Added the setting."
    path.write_text(json.dumps(saved))
    reader.run(first, tmp_path / "reading-again", caller)
    saved = json.loads(path.read_text())
    coda = next(x for x in saved["findings"] if x["creature"] == "b")
    assert len(saved["findings"]) == 2 and coda["sightings"] == 2 and coda["what_fixed_it"] == "Added the setting."
    assert saved["sightings"]["never introduced"] == 2
    second = root / "episodes" / "two"
    second.mkdir()
    (second / "story.json").write_text(json.dumps({"pov_resident": "c", "scenes": [scene()]}))
    reader.run(second, tmp_path / "reading-2", caller)
    assert json.loads(path.read_text())["counts"]["place: differs from saved record"] == 2


def test_dry_run_does_not_create_or_change_catalogue(tmp_path):
    folder = tmp_path / "story"
    folder.mkdir()
    (folder / "story.json").write_text(json.dumps({"pov_resident": "a", "scenes": [scene()]}))
    path = reader.catalogue_path(folder)
    reader.run(folder, tmp_path / "dry", reader.stand_in)
    assert not path.exists()
    path.write_text('{"findings": [], "kept": "yes"}')
    reader.run(folder, tmp_path / "dry-again", reader.stand_in, dry_run=True)
    assert json.loads(path.read_text()) == {"findings": [], "kept": "yes"}


def test_catalogue_records_open_questions_and_unfound_quotations(tmp_path):
    folder = tmp_path / "story"
    folder.mkdir()
    (folder / "story.json").write_text(json.dumps({"pov_resident": "a", "scenes": [scene()]}))
    reply = response()
    reply["wanting"] = {"answer": "Not clear", "how_sure": "left_open_on_purpose", "quote": "imagined words"}
    def caller(*args):
        return {"message": {"content": json.dumps(reply)}}
    reader.run(folder, tmp_path / "out", caller)
    catalog = json.loads(reader.catalogue_path(folder).read_text())
    assert catalog["counts"] == {"wanting: quotation not found": 1, "wanting: left open": 1}
    assert all(x["night"] is None for x in catalog["findings"])


def test_junes_ticks_are_read_once_beside_what_the_check_said(tmp_path):
    folder = tmp_path / "night-001-a"
    folder.mkdir()
    (folder / "story.json").write_text(json.dumps({"pov_resident": "a", "omissions": {"passages": [
        {"id": "p1", "episode": 1, "text": "I wonder.", "only_bearer": False}, {"id": "p2", "episode": 1, "text": "I wait.", "only_bearer": True}]}}))
    boxes = lambda drop, stay: f"- [{drop}] right to drop\n- [{stay}] should have stayed\n"
    (folder / "left-out.md").write_text("# Left out\n\n## 1. Evening 1\n<!-- p1 -->\n" + boxes(" ", "x") + "\n## 2. Evening 1\n<!-- p2 -->\n" + boxes(" ", " "))
    found = reader.ticked(tmp_path)
    assert [(x["kind"], x["finding"], x["passage"]) for x in found] == [("left out: should have stayed", "the check thought it was safe to drop", "I wonder.")]
    for _ in range(2):
        saved = reader.update_catalogue(tmp_path / "catalogue.json", reader.ticked(tmp_path))
    assert saved["counts"] == saved["sightings"] == {"left out: should have stayed": 1}


def test_answers_are_laid_beside_the_evening_commonest_trouble_first():
    reply = response()
    item = lambda who, answer, sure="the_page_says": {"who": who, "answer": answer, "how_sure": sure, "quote": ""}
    reply["bodies"], reply["happenings"] = [item("The Cat", "on the sill")], [item("The Cat", "knocks a cup"), item("The Cat", "maybe", "left_open_on_purpose")]
    first = reader.to_compare(reply, {"happenings: differs from saved record": 4, "bodies: left open": 9})
    assert [x["field"] for x in first] == ["happenings", "bodies", "movement", "evening", "wanting"] and [x["number"] for x in first] == [1, 2, 3, 4, 5]
    m = {"answers": first, "before": None, "rounds": [{"episode": 1, "round": 1, "place": "The Room", "companions": [], "narrator_lines": ["The Octopus tips the cup."]}]}
    said = {"answers": [{"number": n, "what_differs": "The Octopus did it." if n == 1 else "", "verdict": "differs" if n == 1 else "agrees"} for n in range(1, 6)]}
    assert not reader.compare_issues(said, m) and reader.compare_issues({"answers": said["answers"][1:]}, m)
    faults = reader.disagreements(said, m, "A cup goes over.")
    assert [(f["field"], f["issue"], f["reader"]) for f in faults] == [("happenings", "The Octopus did it.", "The Cat: knocks a cup")]
    assert "The Octopus tips the cup." in reader.show_compare(reader.labels, m)


def test_the_evening_is_never_shown_to_the_reader_only_to_the_comparison(tmp_path, monkeypatch):
    folder = tmp_path / "story"
    folder.mkdir()
    (folder / "story.json").write_text(json.dumps({"pov_resident": "a", "scenes": [scene()]}))
    kept = {"places": ["The Room"], "companions": [], "rounds": [{"episode": 1, "round": 1, "place": "The Room", "companions": [], "narrator_lines": ["SECRET_LINE"]}]}
    monkeypatch.setattr(reader, "reference", lambda *_: kept)
    sent = {}
    def caller(call, messages, schema, temperature):
        sent[call["name"]] = json.dumps(messages)
        return reader.stand_in(call, messages, schema, temperature) if "answers" in schema["properties"] else {"message": {"content": json.dumps(response())}}
    data = reader.run(folder, tmp_path / "out", caller)
    assert "SECRET_LINE" not in sent["scene-1"] and "SECRET_LINE" in sent["scene-1-compared"]
    assert not data["scenes"][0]["faults"] and data["scenes"][0]["compared"]


def test_a_thing_that_came_crooked_is_kept_both_ways_with_what_the_teller_said():
    record = {"residents": {"a": {"name": "The Cat", "resident_episode_transcript": [{"turn_id": "round-1", "kind": "round", "response": {"why": "I want the cup.", "move_to": None}}]},
                            "b": {"name": "The Octopus"}},
              "rounds": [{"round": 1, "movements": {}, "resolved": {}, "exchanges": [{"id": "ex1", "participants": ["a", "b"], "beats": [
                  {"listener": "a", "what_happened": "The Octopus waves.", "what_they_did": "Something cold brushes past."}]}]}]}
    s = {"places": [], "segments": [{"passage_id": "ep1-r1-do", "text": "x"}]}
    kept = reader.reference(s, {1: record}, "a")["rounds"][0]
    assert "The Octopus waves." in kept["narrator_lines"][0] and "Something cold brushes past." in kept["narrator_lines"][0]
    assert kept["own"] == ["The Cat told us itself: I want the cup."]

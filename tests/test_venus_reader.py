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

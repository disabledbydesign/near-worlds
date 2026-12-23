"""Brief 33: the Narrator reviews an unsettled moment and finds the way on before any slip. Calls are stubbed."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import venus_context as vctx  # noqa: E402
import venus_narrator as vnarr  # noqa: E402
import venus_way_on as way_on  # noqa: E402
from test_venus_slips import NOWHERE_WORDS, night, told  # noqa: E402

LIVED = "You come to where the boards smell of rain."


def answer(way, place=None, lived=LIVED, seen=None):
    def reply(label, data):
        if seen is not None:
            seen.append((label, data))
        return {"what_i_make_of_it": "Plain enough.", "way_on": way, "place": place, "as_they_live_it": lived}
    return reply


def note(ep):
    return vctx.block_text_line("way_on.narrator_note", name=ep["residents"]["octopus"]["name"], as_they_live_it=LIVED)


def test_an_unplaced_opening_is_carried_somewhere(tmp_path, monkeypatch):
    seen = []
    ep, _, prompts, _ = night(tmp_path, monkeypatch, openings={"octopus": NOWHERE_WORDS}, way=answer("go", "The Dock", seen=seen))
    assert not ep["slips"] and ep["residents"]["octopus"]["opening_resolved_place"] == "The Dock"
    [(label, data)] = seen
    assert label == "narrator.way_on.setting_out.opening.octopus" and data["their_words"]["where_i_go"] == NOWHERE_WORDS
    assert len(data["earlier_tries"]) == 2 and data["current_place"] == "The Study"
    assert LIVED in prompts["octopus.round1"]
    assert told(prompts, note(ep)) == ["narrator.judge.r1", "narrator.resolve.r1"]
    [kept] = json.loads((tmp_path / "ep" / "episode.json").read_text(encoding="utf-8"))["ways_on"]
    assert (kept["way_on"], kept["place"], kept["moment"]) == ("go", "The Dock", "setting_out")


def test_an_unplaced_move_goes_one_step_or_stays(tmp_path, monkeypatch):
    rounds = {"octopus": [{"move_to": NOWHERE_WORDS}, {}, {}]}
    ep, _, prompts, _ = night(tmp_path / "go", monkeypatch, rounds=rounds, way=answer("go", "The Porch"))
    assert not ep["slips"] and ep["rounds"][0]["movements"]["octopus"]["ended_at"] == "The Porch"
    assert told(prompts, note(ep)) == ["narrator.judge.r1", "narrator.resolve.r1"]
    ep, _, prompts, _ = night(tmp_path / "stay", monkeypatch, rounds=rounds, way=answer("stay"))
    assert not ep["slips"] and ep["rounds"][0]["movements"]["octopus"]["ended_at"] == "The Study"
    assert told(prompts, note(ep)) == ["narrator.judge.r1", "narrator.resolve.r1"]


def test_a_farther_place_is_a_journey_and_no_arrival_is_told_early(tmp_path, monkeypatch):
    ep, _, prompts, _ = night(tmp_path, monkeypatch, rounds={"octopus": [{"move_to": NOWHERE_WORDS}, {}, {}]},
                              way=answer("go", "The Deep"))
    move = ep["rounds"][0]["movements"]["octopus"]
    assert move["kind"] == "journey" and move["destination"] == "The Deep" and move["ended_at"] != "The Deep"
    assert told(prompts, note(ep)) == []


def test_no_path_offers_only_places_the_body_can_reach(tmp_path, monkeypatch):
    monkeypatch.setattr(vnarr.journeys, "body_allows", lambda character, places: (lambda place: place != "The Porch"))
    seen = []
    ep, _, _, _ = night(tmp_path, monkeypatch, rounds={"octopus": [{"move_to": "The Deep"}, {}, {}]}, way=answer("stay", seen=seen))
    offered = {c["place"] for c in seen[0][1]["reachable_places"]}
    assert not offered & {"The Deep", "The Porch", "The Study"} and not ep["slips"]


@pytest.mark.parametrize("way,ends,slipped", [("go", "The Porch", False), ("stay", "The Study", False), ("slip", "The Study", True)])
def test_a_step_not_taken(tmp_path, monkeypatch, way, ends, slipped):
    seen = []
    ep, _, prompts, _ = night(tmp_path, monkeypatch, rounds={"octopus": [{"move_to": "The Porch"}, {}, {}]},
                              resolve_place=lambda r, rnd, here, target: here,
                              way=answer(way, "The Porch" if way == "go" else None, None if way == "slip" else LIVED, seen))
    assert [c["place"] for c in seen[0][1]["reachable_places"]] == ["The Porch"]
    first = ep["rounds"][0]
    assert first["movements"]["octopus"]["ended_at"] == ends and bool(ep["slips"]) == slipped
    if way == "go":
        assert LIVED in prompts["octopus.round2"] and "SCENE octopus 1." not in prompts["octopus.round2"]
    if way == "stay":
        assert "SCENE octopus 1." in prompts["octopus.round2"]


@pytest.mark.parametrize("bad", [answer("go", "Atlantis"), answer("go", "The Dock", ""), lambda label, data: "not a reply"])
def test_an_unusable_reply_falls_back_to_the_slip(tmp_path, monkeypatch, bad):
    ep, _, _, _ = night(tmp_path, monkeypatch, openings={"octopus": NOWHERE_WORDS}, way=bad)
    assert [s["kind"] for s in ep["slips"]] == ["no_place"] and ep["ways_on"][0]["unusable"]


def test_it_never_sees_where_a_lost_friend_is():
    others = [{"resident": "cat", "name": "the Cat", "place": "The Dock", "last_seen": None},
              {"resident": "inkblob", "name": "Inkblob", "place": "The Forest", "last_seen": "The Porch"}]
    rows = way_on.others_seen("The Study", others)
    assert rows[0]["actual_place"] is None and rows[1]["actual_place"] == "The Forest"

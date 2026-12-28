"""Briefs 40 and 41: whether the real day shows through the Diviner's text. Model calls are stubbed."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import venus_diviner as vd  # noqa: E402
import venus_shows_through as st  # noqa: E402

PACKET = {"items": [{"id": "i01", "time": "10:00", "where": "Harbour College", "text": "Drafted the letter."},
                    {"id": "i02", "where": "", "text": "Moved the database."}]}


def happening(name, begins):
    return {"kind": "k", "where": "The Dock", "how_it_moves": "drifts", "name": name, "carries": ["c"], "what_begins": begins,
            "how_it_can_be_sensed": [{"from": "The Dock", "what": "a low hum", "edge": "a prickle"}], "what_it_leaves_open": "a ring"}


def reply(*begins, weave="All quiet."):
    return {"first_noticed": "cedar", "episode_weave": weave, "venus_message": None, "sky_and_weather": "clear",
            "happenings": [happening(f"h{i}", b) for i, b in enumerate(begins)]}


def as_response(obj):
    return {"message": {"content": obj if isinstance(obj, str) else json.dumps(obj)}}


def run(first, again=None, shows=lambda piece: "DAY" in piece, tmp_path=None):
    seen = {"read": [], "diviner": [], "schema": []}

    def reader(messages, schema):
        piece = messages[1]["content"].split(st.block_text()["piece_heading"] + "\n\n")[1].split("\n\n" + st.block_text()["day_heading"])[0]
        seen["read"].append(piece)
        yes = shows(piece)
        return as_response({"what_happens": "x", "would_be_recognised": yes, "nearest_item": 2 if yes else None, "what_shows": None}
                           if yes is not None else "{broken")

    def diviner(messages, schema):
        seen["diviner"].append(messages)
        seen["schema"].append(schema)
        return as_response(again)

    out, record = st.read_and_reshape(first, PACKET, messages=[{"role": "system", "content": "S"}], reader=reader, diviner=diviner,
                                      schema=vd.build_schema(["The Dock", "The Study"], venus_visible=True), out=tmp_path)
    return out, record, seen


def test_each_piece_is_read_alone_and_a_clear_reply_is_left_as_it_was(tmp_path):
    first = reply("a ripple", "a glow")
    out, record, seen = run(first, tmp_path=tmp_path)
    assert out == first and record["outcome"] == "clear" and not seen["diviner"]
    assert len(seen["read"]) == 5  # two happenings, three lines; an empty message is not a piece
    assert "a ripple" in seen["read"][0] and "a glow" not in seen["read"][0] and "The Dock" not in seen["read"][0]
    assert json.loads((tmp_path / st.RECORD_FILE).read_text(encoding="utf-8"))["outcome"] == "clear"


def test_only_the_piece_that_shows_is_replaced_and_the_diviner_never_sees_the_day():
    first = reply("a ripple", "the DAY itself")
    again = reply("moss creeping", weave="Moss tonight.")
    again["happenings"][0].update(where="The Study", carries=["other"])
    out, record, seen = run(first, again)
    assert record["outcome"] == "clear_after_reshaping" and record["flagged"] == [1]
    assert out["happenings"][0] == first["happenings"][0]
    assert out["happenings"][1]["what_begins"] == "moss creeping"
    assert (out["happenings"][1]["where"], out["happenings"][1]["carries"]) == ("The Dock", ["c"])
    assert out["episode_weave"] == "Moss tonight." and out["first_noticed"] == "cedar"
    [asked] = seen["schema"]
    assert list(asked["properties"]) == ["happenings", "episode_weave"] and asked["properties"]["happenings"]["maxItems"] == 1
    assert not set(st.SETTLED) & set(asked["properties"]["happenings"]["items"]["properties"])
    sent = json.dumps(seen["diviner"][0])
    assert "the DAY itself" in sent and "Harbour" not in sent and "database" not in sent
    assert seen["read"][-2:] == [st.pieces(out)[1], "Moss tonight."]  # only what changed is read again


def test_one_reshaping_at_most_and_the_night_goes_on():
    out, record, seen = run(reply("the DAY itself"), reply("the DAY again"))
    assert record["outcome"] == "still_showing" and len(seen["diviner"]) == 1
    out, record, _ = run(reply("the DAY itself"), "{broken")
    assert record["still_showing"] == [0] and out["happenings"][0]["what_begins"] == "the DAY itself"


def test_an_unusable_reading_is_asked_again_then_noted():
    _, record, seen = run(reply("a ripple"), shows=lambda piece: None)
    assert record["unread"] == [0, "first_noticed", "episode_weave", "sky_and_weather"] and len(seen["read"]) == 8


def test_a_quiet_day_reads_nothing():
    first = reply("a ripple")
    out, record = st.read_and_reshape(first, {"items": []}, messages=[], reader=None, diviner=None, schema={})
    assert out is first and record["outcome"] == "nothing_to_read"


def test_the_answer_comes_before_its_explanation():
    assert list(st.SCHEMA["properties"]) == st.SCHEMA["required"] == ["what_happens", "would_be_recognised", "nearest_item", "what_shows"]

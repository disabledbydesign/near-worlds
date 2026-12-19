"""Synthetic tests for tools/venus_currents.py. No model is called."""
import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import venus_currents as vc  # noqa: E402

DAY = dt.date(2026, 3, 10)


def at(day, hour, minute=0):
    return dt.datetime.combine(day, dt.time(hour, minute)).astimezone().isoformat(timespec="seconds")


def item(time, kind="work_session", text="Title: Draft the Harbour Trust letter", automated=False, thread="C:/Users/x/Documents/Letters"):
    meta = {"automated": automated, "owner_messages": 3, "assistant_messages": 4} if kind == "work_session" else {}
    return {"source": "claude_code", "thread": thread, "kind": kind, "time": time, "ref": "s.jsonl", "text": text, "meta": meta}


RECORD = {"items": [
    item(at(DAY, 4, 30), text="before the day starts"),
    item(at(DAY, 9)),
    item(at(DAY, 23), kind="task_done", text="Send letter (Done)"),
    item(at(DAY + dt.timedelta(days=1), 1, 15)),
    item(at(DAY + dt.timedelta(days=1), 2), automated=True),
    item(at(DAY + dt.timedelta(days=1), 6), text="next day"),
], "standing_context": {"goals": [{"name": "Find work", "status": "Active", "horizon": "Year", "reaching_for": "x", "context": "",
                                    "barriers": None}, {"name": "", "status": "Active"}],
                        "projects": [{"name": "Letters", "engagement": "Open", "parent": [], "goals": ["Find work"], "context": "notes"},
                                     {"name": "Old thing", "engagement": "Done", "parent": [], "goals": [], "context": ""}]}}


def test_packet_uses_five_am_day_and_flags_late_night():
    packet = vc.build_packet(RECORD, DAY)
    assert [i["time"] for i in packet["items"]] == ["09:00", "23:00", "01:15", "02:00"]
    assert [i["id"] for i in packet["items"]] == ["i01", "i02", "i03", "i04"]
    assert packet["late_night"] is True
    assert packet["items"][0]["where"] == "Documents/Letters"
    assert packet["background"]["goals"] == [{"name": "Find work", "status": "Active", "horizon": "Year", "reaching_for": "x"}]
    assert packet["background"]["projects"] == [{"name": "Letters", "engagement": "Open", "goals": ["Find work"], "context": "notes"}]
    assert packet["items"][0]["source"] == "Claude (in Claude Code)"


def test_automated_work_after_midnight_is_not_late_night():
    record = {"items": [item(at(DAY, 9)), item(at(DAY + dt.timedelta(days=1), 2), automated=True)]}
    assert vc.build_packet(record, DAY)["late_night"] is False


def test_model_sees_no_record_references():
    view = vc.model_view(vc.build_packet(RECORD, DAY))
    assert all("record_ref" not in i for i in view["items"])


def good_output():
    return {"the_life_around_the_work": "A life.", "day_summary": "A letter day.",
            "work": [{"label": "Letter", "item_ids": ["i01", "i02", "i03"], "project": "Letters", "goal": "Find work",
                      "why_it_matters": "x", "who_was_involved": "x", "what_happened": "x",
                      "turning_points": [{"moment": "sent", "why_it_mattered": "relief"}],
                      "how_it_went": "x", "what_it_felt_like": "x", "evidence": "x"}],
            "venus_currents": [{"name": "A careful weight", "description": "Slow and heavy. It pressed down.",
                                "strength": "x", "intensity": "steady", "movement": "x", "unresolved": "x",
                                "from_work": ["Letter"], "item_ids": ["i01"]}],
            "items_not_used": [{"id": "i04", "reason": "automated echo"}]}


def test_checks_pass_on_a_clean_output():
    packet = vc.build_packet(RECORD, DAY)
    checks = vc.check(packet, good_output(), {"prompt_eval_count": 1000, "done_reason": "stop"}, 32768)
    assert checks["problems"] == []
    assert checks["current_lengths"] == [{"current": "A careful weight", "description_words": 6, "sentences": 2}]


def test_null_unresolved_is_required_and_passes_through():
    schema = vc.SCHEMA["properties"]["venus_currents"]["items"]
    assert schema["properties"]["unresolved"] == {"type": ["string", "null"]}
    assert "unresolved" in schema["required"]

    packet = vc.build_packet(RECORD, DAY)
    packet["items"][0]["text"] += " None"
    assert "None" in vc.record_terms(packet)
    out = good_output()
    out["venus_currents"][0].update(unresolved=None, description=None)
    checks = vc.check(packet, out, {"done_reason": "stop"}, 32768)
    assert checks["possible_leaks_in_currents"] == []
    assert checks["problems"] == []
    assert checks["current_lengths"] == [{"current": "A careful weight", "description_words": 0, "sentences": 0}]
    assert vc.handoff(out)["venus_currents"][0]["unresolved"] is None


def test_equipment_matches_are_notes_only(capsys):
    packet = vc.build_packet(RECORD, DAY)
    out = good_output()
    current = out["venus_currents"][0]
    current.update(description="Batteries, SCREENS, and hard drives. One screen.", unresolved="A MOTOR.")
    out["venus_currents"].append(dict(current, name="Shore wind",
                                      description="Waves drive the current past the stream and windscreen.",
                                      unresolved=None))
    checks = vc.check(packet, out, {"done_reason": "stop"}, 32768)
    assert checks["equipment_words_in_currents"] == [
        {"current": "A careful weight", "words": ["batteries", "drives", "motor", "screen", "screens"]}
    ]
    assert checks["problems"] == []
    vc.print_checks(checks)
    assert "(note) equipment words in currents:" in capsys.readouterr().out


def test_checks_catch_missing_items_bad_ids_leaks_and_times():
    packet = vc.build_packet(RECORD, DAY)
    out = good_output()
    out["items_not_used"] = []
    out["work"][0]["item_ids"].append("i99")
    out["work"][0]["project"] = "Invented project"
    out["venus_currents"][0]["description"] = "The Harbour letter pulled until 11:30 at night."
    checks = vc.check(packet, out, {"prompt_eval_count": 31000, "done_reason": "length"}, 32768)
    assert checks["items_unaccounted_for"] == ["i04"]
    assert checks["unknown_ids_in_work"] == ["i99"]
    assert checks["unknown_projects"] == ["Invented project"]
    assert checks["possible_leaks_in_currents"] == [{"current": "A careful weight", "terms": ["Harbour"]}]
    assert checks["times_or_numbers_in_currents"] == ["A careful weight"]
    assert {"prompt_near_context_limit", "did_not_finish_normally"} <= set(checks["problems"])


def test_model_input_text_is_the_messages_verbatim():
    messages = vc.build_messages(vc.build_packet(RECORD, DAY))
    text = vc.model_input_text(messages)
    assert messages[0]["content"] in text and messages[1]["content"] in text
    assert "record_ref" not in text


def test_handoff_is_the_reply_without_item_ids(tmp_path, monkeypatch):
    import json
    monkeypatch.setattr(vc, "OUTPUT", tmp_path / "out")
    monkeypatch.setattr(vc, "DIAGNOSTICS", tmp_path / "diag")
    packet = vc.build_packet(RECORD, DAY)
    content = json.dumps(good_output(), indent=1)
    (tmp_path / "out" / "run").mkdir(parents=True)
    diag = tmp_path / "diag" / "run"
    diag.mkdir(parents=True)
    (diag / "input.json").write_text(json.dumps(packet), encoding="utf-8")
    (diag / "raw-response.json").write_text(json.dumps({"message": {"content": content}, "done_reason": "stop",
                                                         "prompt_eval_count": 10}), encoding="utf-8")
    (diag / "run.json").write_text(json.dumps({"num_ctx": 32768}), encoding="utf-8")
    checks = vc.write_handoff("run")
    passed_on = json.loads((tmp_path / "out" / "run" / "day-on-venus.json").read_text(encoding="utf-8"))
    expected = good_output()
    del expected["items_not_used"]
    for section in ("work", "venus_currents"):
        for row in expected[section]:
            del row["item_ids"]
    assert passed_on == expected
    assert "i0" not in json.dumps(passed_on)
    assert json.loads((diag / "raw-response.json").read_text(encoding="utf-8"))["message"]["content"] == content
    assert checks["problems"] == []


def test_unmatched_piece_from_the_same_place_is_flagged():
    packet = vc.build_packet(RECORD, DAY)
    out = good_output()
    out["work"].append(dict(out["work"][0], label="File rescue", item_ids=["i04"], project="none that fits"))
    out["items_not_used"] = []
    checks = vc.check(packet, out, {"prompt_eval_count": 10, "done_reason": "stop"}, 32768)
    assert checks["unmatched_but_related"] == [{"piece": "File rescue", "same_place_as": ["Letters"]}]
    assert "unmatched_but_related" in checks["problems"]

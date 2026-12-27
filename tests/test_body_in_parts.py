"""A body that notices in parts, with no single "I" inside it, writes whole pages in words of its own."""
from __future__ import annotations

import copy
import json

import pytest

import test_turn_writing_evening as stand_in
from test_venus_turn_writing import EXAMPLES, FIXTURES

config, context, narrator, writing = stand_in.config, stand_in.context, stand_in.narrator, stand_in.narrator.vtw

NOTES = {"how_they_feel": "(feels)", "what_drives_them": "(drives)", "writing_guidance": ["(note)"]}
CAUGHT = "A rhythmic grinding travels through the water, a vibration shivering in along the rim and down the trailing filaments."


@pytest.fixture(scope="module")
def sheets():
    return context.load_characters(config.story_paths()["worldbuilding"])[1]


@pytest.fixture(scope="module")
def many(sheets):
    return next(who for who, sheet in sheets.items() if context._gathers(sheet))


def a_turn(sheets, many, gathering=None, reached=True):
    """The night, the place and the card of the owner's example."""
    sheet = sheets[many]
    parts = sheet["self"]["parts"]
    card = {"attitude": sheet["voice"]["attitudes"][3], "habit": sheet["voice"]["habits"][1],
            "body": {"awake": [parts[1], parts[5]], "at_once": False, "spread": "whole" if gathering else "some", "reached": {"1": parts[5]} if reached else {},
                     **({"gathering": gathering} if gathering else {})}}
    pieces = json.loads((FIXTURES / "axolotl-grinding.json").read_text(encoding="utf-8"))["situations"][1]["pieces"][:3]
    opening = {"where_i_go": None, "my_opening": "(where_i_go)\n(first_shift_in_the_water)\n(parting_gesture)"}
    shared = dict(resident_id=many, mood="curious", conditions=[], perspective_mode="multinatural")
    turn = dict(context_name="resident.round", card=card, **shared,
                round_data={"place": "The Water's Surface", "neighbours": [], "others_here": [], "notices": [{"number": 1, "text": CAUGHT}]})
    state = {"name": "The Jellyfish", "standing": context.assemble_context("resident.system", **shared).blocks, "feels_now": None,
             "messages": [{"role": "system", "content": ""}, {"role": "user", "content": ""}, {"role": "assistant", "content": json.dumps(opening)}],
             "situations": [None, writing.Given(pieces), None]}
    own = writing.vvoice.boxes(sheet, "round", card)
    schema = writing.vvoice.with_boxes(narrator.vn.round_schema(1, []), own, card)
    made = writing.begin(state, sheet, turn, own, schema)
    made.notes = copy.deepcopy(NOTES)
    return made


def as_in_the_example(text, step):
    """The owner's example, with what has changed on purpose since it was made."""
    changes = {"* **Vibe & Tone (\"Venusian Strangeness\"):**": "* **What it feels like here:**", "* **Non-Events Belong:**": "* **Nothing much has to happen:**",
               "**The sky overhead:**": "**Where Venus is in the sky:**"}   # the plainer labels everyone's prompts have now
    if step == "writer":
        changes["* **Non-Events Belong:**"] = "## What kind of story this is\n\n* **Nothing much has to happen:**"
        changes["**What just reached the body's senses:** A"] = "**Known places:** The Water's Surface; The Deep.\n\n**What just reached the body's senses:** A"
    for was, now in changes.items():
        assert text.count(was) == 1, was
        text = text.replace(was, now)
    return text


def lines(text):
    return [line for line in text.splitlines() if line.strip()]


@pytest.mark.parametrize("step, saved", [("director", "3-director"), ("writer", "4-turn")])
def test_the_prompts_are_the_owners_examples(sheets, many, step, saved):
    system, user = getattr(a_turn(sheets, many, reached=False), step)()
    example = (EXAMPLES / f"{many}-grinding--{saved}.txt").read_text(encoding="utf-8")
    was_system, was_user = as_in_the_example(example, step).removeprefix("===== system =====\n").split("===== user =====\n")
    told = system["content"]
    for heading, until in (("### Others known", "## The story so far" if step == "writer" else "# How "), *([("## The story so far", None)] if step == "writer" else [])):
        start = told.index(heading)   # there since the trial: whom it knows, and its earlier episodes
        told = told[:start] + (told[told.index(until, start):] if until else "")
    assert lines(told) == lines(was_system)
    asked = user["content"]
    if step == "director":   # the owner has since asked that a comparison be left for the creature to make
        leave = " Name the part of the Jellyfish's world to draw from, and leave the comparison itself for the Jellyfish to make."
        assert asked.count(leave) == 1
        asked = asked.replace(leave, "")
    assert lines(asked) == lines(was_user)


def test_one_single_i_is_allowed_only_when_the_pulse_brings_it(sheets, many):
    phrases = writing.LABELS["gathers"]["phrases"]
    for gathering in (None, "no_self", "hint", "i"):
        system = a_turn(sheets, many, gathering).director()[0]["content"]
        assert (phrases["who_speaks_once"] in system) == (gathering == "i") and (phrases["who_speaks"] in system) == (gathering != "i")


def test_after_its_page_only_the_parts_that_met_something_are_asked(sheets, many):
    turn = a_turn(sheets, many)
    calls = []

    def caller(label, messages, schema):
        calls.append((label, messages[-1]["content"], schema))
        if schema is None:
            return {"parsed": "A PAGE."}
        if label.endswith(".director"):
            return {"parsed": {**NOTES, "writing_guidance": ["note"] * 10}}
        entry = {"part": "the trailing filaments", "what_met_this_edge": "MET", "how_this_edge_moves": "MOVED"}
        return {"parsed": {"awake_parts": [entry], "the_pulse": "PULSE", "plain_body_record": "RECORD", "move_to": None}}
    reply = turn.write(caller, "x")["parsed"]
    assert [label for label, *_ in calls] == ["x.director", "x.writer", "x.small"]
    _, asked, schema = calls[-1]
    assert schema["properties"]["awake_parts"]["items"]["properties"]["part"]["enum"] == ["the trailing filaments"]
    assert "A PAGE." in asked and CAUGHT in asked and "bright stretch" not in asked.partition("Return JSON")[2]
    assert reply["how_it_feels_in_me"] == "PULSE" and reply["how_my_body_shows_it"] == "RECORD"
    settled = writing.vvoice.settle({**reply, "page": True}, turn.own, turn.raw_card)
    assert settled["what_i_do"] == "A PAGE." and settled["notices"] == [] and "what_crosses_my_mind" not in settled
    assert {(b["part"], b["kind"], b["text"], b["on_page"]) for b in settled["own_boxes"]} == {
        ("the trailing filaments", "reading", "MET", False), ("the trailing filaments", "action", "MOVED", False)}


def test_a_failed_small_call_still_leaves_the_page(tmp_path, monkeypatch, many):
    _, calls, result = stand_in.evening(tmp_path, monkeypatch, True, fail_small=True)
    assert any(label == f"{many}.round1.small.again" for label, *_ in calls)
    assert any((t.get("response") or {}).get("what_i_do") == "A whole page." for t in result["residents"][many]["resident_episode_transcript"])


def test_a_part_keeps_what_it_met_as_its_own_memory(tmp_path, monkeypatch, many):
    met = {}

    def change(label, messages, schema, got, standing_at):
        if label.startswith(f"{many}.round") and label.endswith(".small") and "awake_parts" in schema["properties"]:
            for entry in got["awake_parts"]:
                entry.update(what_met_this_edge=f"MET BY {entry['part']}", how_this_edge_moves=f"MOVED {entry['part']}")
                met[entry["part"]] = label
        return got
    real = narrator.vdice.Dice.catch

    def catch(self, who, **about):
        roll = real(self, who, **about)
        roll.outcome = "full"
        return roll
    monkeypatch.setattr(narrator.vdice.Dice, "catch", catch)
    stand_in.evening(tmp_path, monkeypatch, True, change=change)
    kept = (tmp_path / "out" / "memory-records.jsonl").read_text(encoding="utf-8")
    assert met   # something did reach a part of it
    for part in met:
        assert f"MET BY {part}" in kept and f"MOVED {part}" in kept


def test_nothing_in_an_evening_speaks_to_it_as_you(tmp_path, monkeypatch, many):
    """All it is sent in its own turns. The novelist is a "you" of its own, and so is left out from where its part begins."""
    monkeypatch.setattr(narrator, "_judge_exchange_group", lambda request, state: (request["participants"], None))

    def change(label, messages, schema, got, standing_at):
        if label.startswith("narrator.judge"):
            got["exchanges"] = [{"participants": ["octopus", many], "place": "The Dock", "focus": "each other", "why": "one turns"}]
        return got
    _, calls, _ = stand_in.evening(tmp_path, monkeypatch, True, change=change)
    mine = [(label, m) for label, m, _ in calls if label.startswith(f"{many}.") and not label.endswith("journal")]
    assert len(mine) > 12
    # What its parts answered after a page is for its memories. Its own pages come back to it as they were written.
    evening = next(m[-1]["content"] for label, m, _ in calls if label == f"{many}.journal.writer")
    assert evening.count("**What was written then:**") > 3 and "what_met_this_edge" not in evening
    for label, messages in mine:
        for message in messages:
            text = message["content"]
            if label.endswith(".director"):
                if message["role"] == "system":
                    continue
                text = "\n".join(line for line in text.partition("# What the Jellyfish needs from you")[0].splitlines() if not line.startswith("**What your last notes said"))
            words = {w.strip("*.,:;—\"'()?").lower() for w in text.split()}
            assert not words & {"you", "your", "yours", "yourself"}, (label, [line for line in text.splitlines() if "you" in line.lower()][:3])


def test_after_a_meeting_it_is_told_where_its_body_is_by_now(tmp_path, monkeypatch, many):
    """No pulse is asked for in a meeting, so the last one stays. Where the bell is and how its filaments hang must not."""
    monkeypatch.setattr(narrator, "_judge_exchange_group", lambda request, state: (request["participants"], None))

    def change(label, messages, schema, got, standing_at):
        if label.startswith("narrator.judge"):
            got["exchanges"] = [{"participants": ["octopus", many], "place": "The Dock", "focus": "each other", "why": "one turns"}] if label.endswith("r1") else []
        if label.startswith(f"{many}.") and label.endswith(".small"):
            got.update({key: f"{word}({label.removesuffix('.small')})." for key, word in (("the_pulse", "PULSE"), ("plain_body_record", "BODY")) if key in got})
        return got
    _, calls, _ = stand_in.evening(tmp_path, monkeypatch, True, change=change)
    comes_in = {label: next((line for line in m[-1]["content"].splitlines() if line.startswith("**What this body was feeling and doing when the last turn ended:**")), "")
                for label, m, _ in calls if label.startswith(f"{many}.") and label.endswith(".writer")}
    met = [label.removesuffix(".writer") for label in comes_in if ".exchange.ex1." in label]
    assert len(met) == 2
    for turn, before in ((met[0], f"{many}.round1"), (met[1], met[0]), (f"{many}.round2", met[1])):
        assert comes_in[f"{turn}.writer"].endswith(f" PULSE({many}.round1). BODY({before}).")
    assert comes_in[f"{many}.round3.writer"].endswith(f" PULSE({many}.round2). BODY({many}.round2).")

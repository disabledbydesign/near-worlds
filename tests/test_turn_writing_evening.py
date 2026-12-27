"""A complete evening with model calls replaced by deterministic stand-ins."""
from __future__ import annotations

import copy
import json
import random
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tests"))

import pytest

import config
import test_venus_narrator as existing
import venus_chronicler as chronicler
import venus_context as context
import venus_narrator as narrator
import venus_night as night


def evening(tmp_path, monkeypatch, enabled, fail_small=False, change=None):
    """`change(label, messages, schema, got, standing_at)` may put another reply in place of the stand-in's.
    `standing_at` is where each creature was told it is, at its latest page."""
    monkeypatch.setattr(config, "turn_writing_settings", lambda: {"on": enabled})
    _, characters = night.load_characters()
    everyone = list(characters)
    rng = random.Random(7)
    calls, standing_at = [], {}

    def fill(shape, key=""):
        if "enum" in shape:
            values = [value for value in shape["enum"] if value is not None]
            return rng.choice(values) if values else None
        kinds = shape.get("type", "string")
        kinds = kinds if isinstance(kinds, list) else [kinds]
        kind = next((value for value in kinds if value != "null"), None)
        if kind == "object":
            return {name: fill(value, name) for name, value in shape.get("properties", {}).items()}
        if kind == "array":
            count = max(shape.get("minItems", 0), 1)
            return [fill(shape.get("items", {"type": "string"}), key) for _ in range(count)]
        if kind == "boolean":
            return False
        if kind in ("integer", "number"):
            return shape.get("minimum", 1)
        return f"<{key}>"

    def caller(label, messages, schema):
        calls.append((label, copy.deepcopy(messages), copy.deepcopy(schema)))
        for line in messages[-1]["content"].splitlines() if label.endswith(".writer") else ():
            if line.startswith("**Where you are:** "):
                standing_at[label.partition(".")[0]] = line.removeprefix("**Where you are:** ").rstrip(".")
        if schema is None:
            lines = messages[-1]["content"].splitlines()
            numbers = []
            for line in lines:
                number = line.partition(".")[0]
                if number.isdigit():
                    if number == "1":
                        numbers = []
                    numbers.append(number)
            got = "\n".join(f"{number}. Part answer {number}." for number in numbers) if ".arms" in label else "A whole page."
        elif label.startswith("narrator.navigation"):
            got = existing.navigation_reply(schema, "The Dock")
        elif label.startswith("narrator.first_contact"):
            return existing.first_contact_stub(messages)
        else:
            got = fill(schema)
            if isinstance(got.get("notices"), list):
                got["notices"] = [{**entry, "notice": i} for i, entry in enumerate(got["notices"], 1) if isinstance(entry, dict)]
            if "move_to" in got:
                got["move_to"] = None
            if label.startswith("narrator.judge"):
                got.update(exchanges=[{"participants": everyone[:2], "place": "The Dock", "focus": "each other", "why": "one turns toward the other"}], holding_checks=[], contests=[])
            if got.get("outcomes"):   # something comes of what everyone did
                each = schema["properties"]["outcomes"]["items"]["properties"]["resident"]["enum"]
                got["outcomes"] = [{**copy.deepcopy(got["outcomes"][0]), "resident": who, "outcome": f"OUTCOME({label}, {who})."} for who in each]
            for outcome in got.get("outcomes") or []:
                outcome.update(new_place="The Dock", conditions_add=[], conditions_clear=[])
        if fail_small and (label.endswith(".small") or label.endswith(".small.again")):
            got = None
        if change:
            got = change(label, messages, schema, got, standing_at)
        return {"parsed": got, "raw": {}, "seconds": 0}

    story = tmp_path / "story"
    (story / "memories").mkdir(parents=True)
    (story / "state").mkdir()
    (story / "state" / "ledger.json").write_text(json.dumps(chronicler.default_ledger()))
    divination = json.loads((config.story_paths()["worldbuilding"].parent / "fixtures" / "sample-divination.json").read_text())
    result = narrator.run_episode(divination=divination, source_label="stand-in", episode_num=1, seed=7,
                                  residents_override=everyone, no_embed=True, caller=caller, story_dir=story,
                                  out_dir=tmp_path / "out", verbose=False)
    return characters, calls, result


def test_six_creatures_finish_an_evening_with_five_writing_pages(tmp_path, monkeypatch):
    characters, calls, result = evening(tmp_path, monkeypatch, True)
    page_writers = {who for who, sheet in characters.items() if sheet["self"]["where_the_i_lives"] != "gathers_and_scatters"}
    form_writers = set(characters) - page_writers
    labels = [label for label, _, _ in calls]
    assert len(page_writers) == 5 and len(form_writers) == 1
    for who in page_writers:
        assert f"{who}.opening.director" in labels
        assert any(label.startswith(f"{who}.round") and label.endswith(".writer") for label in labels)
        assert any((record.get("response") or {}).get("what_i_do") == "A whole page." for record in result["residents"][who]["resident_episode_transcript"])
    for who in form_writers:
        assert not any(label.startswith(f"{who}.") and label.endswith((".director", ".writer")) for label in labels)
        assert f"{who}.opening" in labels
    for index, label in enumerate(labels):
        if label.endswith(".writer"):
            prefix = label.removesuffix(".writer")
            assert prefix + ".director" in labels[:index]
            if prefix + ".arms" in labels:
                assert labels.index(prefix + ".arms") < labels.index(prefix + ".director")
            if prefix + ".small" in labels:
                assert index < labels.index(prefix + ".small")
    arms = [label for label in labels if label.endswith(".arms")]
    assert arms
    prefix = arms[0].removesuffix(".arms")
    for kind in (".director", ".writer"):
        prompt = next(messages for label, messages, _ in calls if label == prefix + kind)
        assert "Part answer 1." in "\n".join(message["content"] for message in prompt)
    assert "Part answer 1." in json.dumps(result["residents"][prefix.partition(".")[0]]["resident_episode_transcript"])


def test_page_is_kept_when_small_answers_cannot_be_read(tmp_path, monkeypatch):
    _, calls, result = evening(tmp_path, monkeypatch, True, fail_small=True)
    failed = [label for label, _, _ in calls if label.endswith(".small")]
    labels = [label for label, _, _ in calls]
    assert failed and all(label + ".again" in labels for label in failed)
    responses = [entry.get("response") or {} for resident in result["residents"].values()
                 for entry in resident["resident_episode_transcript"]]
    assert any(reply.get("what_i_do") == "A whole page." for reply in responses)


# ---- what one turn passes to the next ----
def ordinary(label, messages, schema, got, standing_at):
    """Every director feels something of its own, so that a feeling can be followed from turn to turn."""
    if label.endswith(".director"):
        got["how_they_feel"] = f"FEELING({label})."
    return got


@pytest.fixture(scope="module")
def plain(tmp_path_factory):
    with pytest.MonkeyPatch.context() as patch:
        return evening(tmp_path_factory.mktemp("plain"), patch, True, change=ordinary)


def pages(characters):
    return [who for who, sheet in characters.items() if not context._gathers(sheet)]


def questions_of(sheet):
    """What it is asked on arriving, and what it may be asked on any other turn."""
    return ([q["in_page"] for q in (sheet.get("questions") or {}).get("arrival") or [] if q.get("in_page")],
            (sheet.get("turn_writing") or {}).get("own_questions") or [])


def sent(calls, who, turn, kind):
    return next((messages[-1]["content"] for label, messages, _ in calls if label == f"{who}.{turn}.{kind}"), None)


def test_switch_is_off_until_it_is_set(monkeypatch):
    monkeypatch.setattr(config, "_merged_section", lambda name: {})
    assert config.turn_writing_settings()["on"] is False
    monkeypatch.undo()
    with (ROOT / "config.toml").open("rb") as source:
        assert tomllib.load(source)["turn_writing"]["on"] is False


def test_switched_off_no_page_is_asked_for(tmp_path, monkeypatch):
    _, calls, _ = evening(tmp_path, monkeypatch, False)
    assert not [label for label, _, _ in calls if label.endswith((".director", ".writer", ".arms", ".small"))]
    assert not [label for label, _, schema in calls if schema is None]


def test_arrival_question_comes_once_and_then_the_rolled_ones_rest(plain):
    characters, calls, _ = plain
    met_on_arriving, rolled = 0, 0
    for who in pages(characters):
        arrival, own = questions_of(characters[who])
        shown = [[q for q in [*arrival, *own] if q in sent(calls, who, f"round{n}", "writer")] for n in (1, 2, 3)]
        assert all(len(asked) <= 1 for asked in shown), who
        if arrival:
            assert shown[0] == arrival[:1], who
            met_on_arriving += 1
        assert not [q for asked in shown[1:] for q in asked if q in arrival], who
        rolled += sum(map(len, shown[1:]))
        assert not shown[1] or shown[1] != shown[2], who   # never the same one twice running
    assert met_on_arriving and rolled


def test_a_feeling_goes_from_each_turn_to_the_next_and_is_told_once(plain):
    characters, calls, _ = plain
    for who in pages(characters):
        for before, now in (("opening", "round1"), ("round1", "round2"), ("round2", "round3")):
            director, writer = sent(calls, who, now, "director"), sent(calls, who, now, "writer")
            assert director.count(f"FEELING({who}.{before}.director).") == 1
            assert director.count("FEELING(") == 1
            assert writer.count(f"FEELING({who}.{now}.director).") == 1 and writer.count("FEELING(") == 1


def test_small_answers_are_asked_only_where_they_apply(plain):
    characters, calls, _ = plain
    small = {label: (messages[-1]["content"], set(schema["properties"])) for label, messages, schema in calls if label.endswith(".small")}
    caught = 0
    for label, (prompt, boxes) in small.items():
        page = sent(calls, *label.split(".")[:2], "writer")
        nothing = "Nothing out of the ordinary reaches you right now" in page.partition("# Happening now")[2]
        assert len(boxes & {"how_i_read_it", "notices"}) == (not nothing), label
        assert ("**What you just noticed:**" in prompt) is not nothing, label   # what it is asked to read is in front of it
        assert "pulling_away" not in boxes, label
        caught += not nothing
    assert 0 < caught < len(small)


def test_the_evening_so_far_has_no_empty_words(plain):
    characters, calls, _ = plain
    for label, messages, _ in calls:
        if label.endswith((".director", ".writer", ".arms")):
            assert "**What you wrote then:**\n" not in messages[-1]["content"], label
            assert "every box below" not in messages[-1]["content"], label   # there are none


# ---- a meeting, both of them on pages ----
def meeting(tmp_path, monkeypatch, leave_at=None):
    met = {}

    def change(label, messages, schema, got, standing_at):
        got = ordinary(label, messages, schema, got, standing_at)
        if label.startswith("narrator.judge") and not met:
            places = {}
            for who, place in standing_at.items():
                places.setdefault(place, []).append(who)
            place, together = next((place, group) for place, group in places.items() if len(group) > 1)
            met.update(place=place, pair=together[:2])
            got["exchanges"] = [{**got["exchanges"][0], "participants": met["pair"], "place": place}]
        elif label.startswith("narrator.judge"):
            got["exchanges"] = []
        if ".exchange." in label and label.endswith(".writer"):
            return f"PAGE({label})."
        if ".exchange." in label and label.endswith(".small") and "pulling_away" in got:
            got["pulling_away"] = leave_at is not None and f".b{leave_at}." in label
        return got
    return (met, *evening(tmp_path, monkeypatch, True, change=change))


def exchange_writers(calls):
    return [label for label, _, _ in calls if ".exchange." in label and label.endswith(".writer")]


def test_a_meeting_is_written_in_pages_and_uses_up_no_question(tmp_path, monkeypatch):
    met, characters, calls, result = meeting(tmp_path, monkeypatch)
    writers = exchange_writers(calls)
    assert len(writers) > 1 and {label.partition(".")[0] for label in writers} == set(met["pair"])
    small = {label: set(schema["properties"]) for label, _, schema in calls if ".exchange." in label and label.endswith(".small")}
    assert all("pulling_away" in boxes and not boxes & {"notices", "move_to", "do_i_follow", "journey_choice"} for boxes in small.values())
    questions = lambda who: [q for some in questions_of(characters[who]) for q in some]
    for label, messages, _ in calls:
        if label in small:   # it is told who "them" is
            other = next(who for who in met["pair"] if who != label.partition(".")[0])
            assert f"**Who turned to you:** {result['residents'][other]['name']}" in messages[-1]["content"]
        if label in writers:
            assert not [q for q in questions(label.partition(".")[0]) if q in messages[-1]["content"]]
    assert not [label for label, _, _ in calls if ".exchange." in label and label.endswith(".arms")]
    turns = [turn for who in pages(characters) for turn in result["residents"][who]["resident_episode_transcript"] if turn.get("card")]
    assert any("own_question" in turn["card"] for turn in turns if turn["kind"] == "round")
    assert not any("own_question" in turn["card"] for turn in turns if turn["kind"] == "exchange")   # nor is one rolled and thrown away
    for who in met["pair"]:
        arrival = questions_of(characters[who])[0]
        assert [q for q in arrival if q in sent(calls, who, "round1", "writer")] == arrival[:1]


def test_pulling_away_ends_the_meeting(tmp_path, monkeypatch):
    _, _, calls, _ = meeting(tmp_path, monkeypatch, leave_at=1)
    writers = exchange_writers(calls)
    assert len(writers) == 1 and ".b1." in writers[0]


# ---- wandering, a part that comes back, and the real caller ----
def came(prompt):
    return prompt.partition("# Happening now")[2].partition("**What happened because of what you did:** ")[2].splitlines()[0]


def test_only_the_opening_wander_is_told_in_the_plainer_line(tmp_path, monkeypatch):
    sheets = night.load_characters()[1]
    homes = {who: set(narrator.resident_map.names(sheet)) for who, sheet in sheets.items()}
    new_to, set_off = {}, {}

    def change(label, messages, schema, got, standing_at):
        got = ordinary(label, messages, schema, got, standing_at)
        who = label.rpartition(".")[2]
        if label.startswith("narrator.navigation"):
            choices = schema["properties"]["fitting_places"]["items"]["enum"]
            unknown = [place for place in choices if place not in homes[who]]
            if unknown:   # at the opening, and again each time it sets off
                # Somewhere new at the opening, and somewhere else again later.
                fresh = [place for place in unknown if place != new_to.get(who)]
                place = fresh[-1] if ".opening." in label else fresh[0] if fresh else unknown[0]
                got["fitting_places"] = [place]
                (new_to if ".opening." in label else set_off)[who] = place
        if label.endswith(".opening"):
            got["where_i_go"] = "along the damp smell"
        if label.endswith(".round2.small"):
            got["move_to"] = "after the far drip"
        if label.startswith("narrator.resolve.r2"):   # and the Narrator lets it get there
            for outcome in got.get("outcomes") or []:
                outcome["new_place"] = set_off.get(outcome["resident"], outcome["new_place"])
        return got

    characters, calls, _ = evening(tmp_path, monkeypatch, True, change=change)
    arrived = [who for who in new_to if who in pages(characters)]
    assert arrived
    plainer = [who for who in arrived if "along the damp smell" in (sent(calls, who, "round1", "writer") or "").partition("# Happening now")[2]]
    assert plainer
    for who in plainer:
        first, second, third = (came(sent(calls, who, f"round{n}", "writer")) for n in (1, 2, 3))
        assert first != second == f"OUTCOME(narrator.resolve.r1, {who})."
        assert third.startswith("OUTCOME(narrator.resolve.r2"), who   # it came to another new place, and the Narrator told how
    assert any("after the far drip" in sent(calls, who, "round3", "writer").partition("# Happening now")[2] or place != new_to[who]
               for who, place in set_off.items() if who in plainer)


def test_a_part_lost_track_of_comes_back_into_a_later_turn(plain):
    _, calls, _ = plain
    back = [label for label, messages, _ in calls if label.endswith(".writer")
            and "**Something you had lost track of:**" in messages[-1]["content"].partition("# Happening now")[2]]
    assert back


def test_every_new_call_goes_once_through_the_real_caller(monkeypatch, tmp_path):
    """A page is prose and is asked with no schema. None of these calls is asked again behind the component's back."""
    asked = []
    monkeypatch.setattr(narrator.vc, "call_ollama", lambda *args, **kwargs: asked.append((args, kwargs)) or {"message": {"content": "not json"}})
    call = narrator._default_ollama_caller("model", 1024, 0.8, False)
    for turn in ("round1", "exchange.ex1.b1"):
        for kind, schema in (("arms", None), ("director", {"type": "object"}), ("writer", None), ("small", {"type": "object"})):
            before = len(asked)
            result = call(f"someone.{turn}.{kind}", [{"role": "user", "content": "x"}], schema)
            assert len(asked) == before + 1, (turn, kind)
            assert result["parsed"] == ("not json" if schema is None else None), (turn, kind)

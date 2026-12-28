"""The whole-turn prompts match the owner's saved examples, and failed replies do not stop a turn."""
from __future__ import annotations

import ast
import copy
import json
import sys
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
WORLD = ROOT.parent / "venusian-currents"
FIXTURES = WORLD / "fixtures" / "turn-writing"
EXAMPLES = WORLD / "studies" / "turn-voicing" / "example-prompts"
sys.path.insert(0, str(ROOT / "tools"))

import config
import venus_context as context
import venus_memory as memory
import venus_turn_writing as writing


@pytest.fixture
def example_turn(request):
    data = json.loads((FIXTURES / f"{request.param}.json").read_text(encoding="utf-8"))
    _, characters = context.load_characters(config.story_paths()["worldbuilding"])
    who = data["who"]
    changed = copy.deepcopy(characters)
    for table, fields in data["sheet_changes"].items():
        changed[who][table].update(fields)
    turn = copy.deepcopy(data["turn"])
    turn["characters_override"] = changed
    if data["memories"]:
        saved = copy.deepcopy(data["memories"])
        saved["memories"] = [memory.RecalledMemory(**item) for item in saved["memories"]]
        turn["memory_result"] = memory.RetrievalResult(**saved)
    standing = context.assemble_context("resident.system", resident_id=who, mood=data["mood"],
                                        conditions=turn.get("conditions", []), perspective_mode=turn.get("perspective_mode")).blocks
    state = {"name": data["name"], "standing": standing, "messages": data["messages"], "feels_now": data["feels_now"],
             "situations": [writing.Given(**item) if item else None for item in data["situations"]]}
    result = writing.begin(state, characters[who], turn, data["own"], data["schema"], sudden=data["sudden"],
                           question=data["own_question"], before="[the last director's `how_they_feel`]")
    result.notes = {"how_they_feel": "[the director's `how_they_feel`]",
                    "what_drives_them": "[the director's `what_drives_them`]",
                    "writing_guidance": "[the director's `writing_guidance`]"}
    for question in result.asked:
        if question.part:
            question.answer = "[what this arm answered, just before]"
    return result


MOMENTS = [path.stem for path in sorted(FIXTURES.glob("*.json"))]


@pytest.mark.parametrize("example_turn", MOMENTS, indirect=True)
@pytest.mark.parametrize("method,suffix", [("opening_director", "0-opening-director"), ("director", "1-director"), ("writer", "2-writer")])
def test_example_prompts_match_byte_for_byte(example_turn, request, method, suffix):
    name = request.node.callspec.params["example_turn"]
    messages = getattr(example_turn, method)()
    actual = "\n\n".join(f"<<{'STANDING PART' if message['role'] == 'system' else 'THIS TURN'}>>\n\n{message['content']}" for message in messages)
    was = (EXAMPLES / f"{name}--{suffix}.txt").read_text(encoding="utf-8")
    # A creature's voice and its metaphors are the owner's to change on its sheet, so an example takes them as they are now.
    sheet = example_turn.character
    for own_line in (sheet["personality"]["voice"], (sheet.get("turn_writing") or {}).get("metaphors")):
        for line in dict.fromkeys(x for x in actual.split("\n") if own_line and own_line in x):
            label, above = line[:line.index(own_line)], actual[:actual.index(line)].rstrip("\n").split("\n")[-1]
            at = was.index(above + "\n") + len(above)
            old = next(x for x in was[at:].split("\n") if x and x.startswith(label))
            assert was.count(old) == actual.count(line) == 1, label or above
            was = was.replace(old, line)
    # What its limbs say was once called written already. The owner has since asked for the page to tell it.
    busy = writing.LABELS["now"]["written"]
    if (before := "**What you have written so far:**") in was:
        was = was.replace(before, busy)
        if method == "writer":
            assert was.count(", so they will only find") == 1
            was = was.replace(", so they will only find", writing.LABELS["phrases"]["or"] + busy.replace(":**", "**") + ", so they will only find")
    if "director" in method:   # the owner has since asked that a comparison be left for the creature to make
        leave = " Name the part of {name}'s world to draw from, and leave the comparison itself for {name} to make."
        assert leave in (writing.ROOT / "director.md").read_text(encoding="utf-8")
        leave = leave.format(name=example_turn.name)
        assert actual.count(leave) == 1
        actual = actual.replace(leave, "")
    if method == "opening_director":   # and that an opening begin with what this creature would notice first
        for asked in (writing.LABELS["begins_with"]["ask"] + "\n\n", "\n" + writing.LABELS["its_own_box"]["where_they_begin"]):
            asked = asked.format(name=example_turn.name)
            assert actual.count(asked) == 1
            actual = actual.replace(asked, "")
    if method == "director" and example_turn.sudden:   # the owner has since asked the director to guide what comes after the jolt
        asked = writing.LABELS["pace"]["sudden"].format(name=example_turn.name) + "\n\n"
        assert actual.count(asked) == 1
        actual = actual.replace(asked, "")
    assert actual == was


def test_unknown_piece_raises():
    with pytest.raises((KeyError, ValueError)):
        writing.told([["unrecognized.piece", "Something"]])


def test_empty_slot_drops_whole_paragraph_and_missing_slot_raises():
    assert writing.fill("First.\n\nKeep {word}.\n\nDrop {empty}.\n\nLast.", word="this", empty="") == "First.\n\nKeep this.\n\nLast."
    with pytest.raises((KeyError, ValueError)):
        writing.fill("Missing {slot}.")


def test_prompt_wording_contains_no_creature_names():
    _, characters = context.load_characters(config.story_paths()["worldbuilding"])
    for path in (ROOT / "prompts" / "turn-writing").iterdir():
        if path.is_file():
            content = path.read_text(encoding="utf-8").lower()
            words = "".join(c if c.isalpha() else " " for c in content).split()
            for name in characters:
                assert name.lower() not in words, (path.name, name)


def test_every_heading_is_found_in_a_standing_prompt():
    table = tomllib.loads((ROOT / "prompts" / "turn-writing" / "labels.toml").read_text(encoding="utf-8"))
    _, characters = context.load_characters(config.story_paths()["worldbuilding"])
    standings = [context.assemble_context("resident.system", resident_id=who, mood=next(iter(sheet["moods"])),
                                          perspective_mode="multinatural").verbatim for who, sheet in characters.items()]
    for heading in table["heading"]:
        assert any(heading["engine"] in standing for standing in standings), heading["engine"]


GOOD_NOTES = {"how_they_feel": "Feeling.", "what_drives_them": "Wanting.", "writing_guidance": [f"Note {i}." for i in range(10)]}


class Caller:
    def __init__(self, notes, pages):
        self.notes = iter(notes)
        self.pages = iter(pages)
        self.asked = []

    def __call__(self, label, messages, schema):
        self.asked.append((label, copy.deepcopy(messages), schema))
        if label.endswith(".small"):
            answers = {"how_it_feels_in_me": "Feeling.", "how_my_body_shows_it": "Body.", "move_to": None, "wondered_on_page": "", "how_i_read_it": "Read.", "notices": [{"notice": n, "how_i_read_it": "Read."} for n in (1, 2)]}
            return {"parsed": {key: answers[key] for key in schema["properties"]}, "raw": {}, "seconds": 0}
        return {"parsed": next(self.notes if schema is not None else self.pages), "raw": {}, "seconds": 0}


@pytest.mark.parametrize("example_turn", ["cat-crash"], indirect=True)
def test_director_is_asked_once_more_when_reply_is_unusable(example_turn):
    caller = Caller([None, GOOD_NOTES], ["A page."])
    reply = example_turn.write(caller, "turn")
    assert reply["parsed"]["what_i_do"] == "A page."
    assert example_turn.notes == GOOD_NOTES
    assert len(caller.asked) == 4
    assert caller.asked[0][2] is not None and caller.asked[1][2] is not None and caller.asked[2][2] is None
    assert example_turn.trouble


@pytest.mark.parametrize("example_turn", ["cat-crash"], indirect=True)
def test_only_the_directors_short_list_is_asked_for_again(example_turn):
    short = {**GOOD_NOTES, "writing_guidance": ["One note."]}
    caller = Caller([short, {"how_they_feel": "Other words.", "writing_guidance": GOOD_NOTES["writing_guidance"]}], ["A page."])
    example_turn.write(caller, "turn")
    assert example_turn.notes == GOOD_NOTES
    label, messages, schema = caller.asked[1]
    assert list(schema["properties"]) == ["writing_guidance"] and "`writing_guidance`: 10 to 12 notes" in messages[-1]["content"]
    assert json.loads(messages[-2]["content"]) == short


@pytest.mark.parametrize("example_turn", ["cat-crash"], indirect=True)
def test_director_failing_twice_leaves_notes_out(example_turn):
    caller = Caller([None, {}], ["A page."])
    reply = example_turn.write(caller, "turn")
    assert reply["parsed"]["what_i_do"] == "A page."
    assert len(caller.asked) == 4 and example_turn.trouble
    prompt = caller.asked[-2][1][-1]["content"]
    assert "A novelist who knows you well has thought" not in prompt


@pytest.mark.parametrize("example_turn", ["cat-crash"], indirect=True)
def test_an_empty_page_is_asked_for_again(example_turn):
    caller = Caller([GOOD_NOTES], ["  ", "A page."])
    assert example_turn.write(caller, "turn")["parsed"]["what_i_do"] == "A page."
    assert len(caller.asked) == 4 and example_turn.trouble
    assert caller.asked[-2][2] is None


def test_situation_piece_keys_have_labels():
    """Check literal piece keys at their construction sites, plus the generated key families."""
    source = ast.parse((ROOT / "tools" / "venus_context.py").read_text(encoding="utf-8"))
    functions = {"_gen_evening_situation", "_gen_round_situation", "_gen_exchange_situation"}
    keys = set()
    for function in source.body:
        if not isinstance(function, ast.FunctionDef) or function.name not in functions:
            continue
        for node in ast.walk(function):
            if isinstance(node, (ast.List, ast.Tuple)) and len(node.elts) == 2:
                first = node.elts[0]
                if isinstance(first, ast.Constant) and isinstance(first.value, str) and ("." in first.value or first.value in {"vision", "holding", "normal_for_me"}):
                    keys.add(first.value)
    keys.update({"evening.venus", "evening.venus_absent", "evening.venus_morning", "evening.venus_legacy",
                 "evening.venus_deep", "evening.venus_deep_absent", "evening.venus_deep_morning", "evening.venus_deep_legacy",
                 "from_elsewhere.place", "from_elsewhere.sign", "from_elsewhere.wish",
                 "voice_card.parts_busy", "voice_card.part_returns", "voice_card.carrying"})
    labels = tomllib.loads((ROOT / "prompts" / "turn-writing" / "labels.toml").read_text(encoding="utf-8"))
    registered = {key for piece in labels["piece"] for key in piece["from"]}
    assert not keys - registered


def test_lingering_condition_does_not_replace_mood_in_starts_as():
    mood = "playful"
    mood_table = tomllib.loads((ROOT / "prompts" / "moods.toml").read_text(encoding="utf-8"))
    condition = {"name": "fond", "frame": "A lingering warm feeling."}
    blocks = context.assemble_context("resident.system", resident_id="cat", mood=mood, conditions=[condition],
                                      perspective_mode="multinatural").blocks
    tonight = next(block for block in blocks if block.block_id == "character_tonight")
    assert tonight.parts["starts_as"].startswith(mood_table[mood]["frame"].strip())
    assert condition["frame"] not in tonight.parts["starts_as"]


@pytest.mark.parametrize("example_turn", ["cat-crash"], indirect=True)
def test_opening_director_returns_the_three_notes(example_turn):
    begin = ["Where they begin.", "What they pass over."]
    caller = Caller([{**GOOD_NOTES, "where_they_begin": begin}], [])
    assert example_turn.direct_opening(caller, "opening") == {**GOOD_NOTES, "writing_guidance": [*GOOD_NOTES["writing_guidance"], *begin]}
    assert caller.asked[0][2] is not None


@pytest.mark.parametrize("example_turn", ["cat-crash"], indirect=True)
def test_guidance_needs_ten_to_twelve_strings(example_turn):
    too_short = {**GOOD_NOTES, "writing_guidance": ["Only one."]}
    caller = Caller([too_short, GOOD_NOTES], ["A page."])
    assert example_turn.write(caller, "turn")["parsed"]["what_i_do"] == "A page."
    assert example_turn.notes == GOOD_NOTES
    assert len(caller.asked) == 4


@pytest.mark.parametrize("example_turn", ["cat-crash"], indirect=True)
def test_a_question_only_some_turns_ask_has_a_box_of_its_own(example_turn):
    """Asked only further up the prompt, both were passed over in the first run on Venus."""
    boxes = {"setting_the_scene": ["What they would look at.", "How a reader is let in."], "what_did_not_fit": ["How they would wonder.", "How a guess would sound."]}
    for box in boxes:
        assert f"`{box}`" not in example_turn.director()[-1]["content"] + example_turn.opening_director()[-1]["content"]
    example_turn.arriving, example_turn.amiss = {"place": "The Dock", "first": True, "episode": 1, "read_of": False}, "try"
    asked = example_turn.director()[-1]["content"]
    assert asked.rstrip().endswith("\n".join(writing.LABELS["its_own_box"][box].format(name=example_turn.name) for box in boxes))
    assert not any(f"`{box}`" in example_turn.opening_director()[-1]["content"] for box in boxes)
    caller = Caller([GOOD_NOTES, {**GOOD_NOTES, **boxes}], ["A page."])   # left empty, they are asked for again
    example_turn.write(caller, "turn")
    assert set(caller.asked[0][2]["required"]) == {*GOOD_NOTES, *boxes}
    assert example_turn.notes == {**GOOD_NOTES, "writing_guidance": [*GOOD_NOTES["writing_guidance"], *boxes["setting_the_scene"], *boxes["what_did_not_fit"]]}
    # One that is no use twice is left out. The rest is kept.
    half = {**GOOD_NOTES, **boxes, "what_did_not_fit": []}
    example_turn.write(Caller([half, half], ["A page."]), "turn")
    assert example_turn.notes == {**GOOD_NOTES, "writing_guidance": [*GOOD_NOTES["writing_guidance"], *boxes["setting_the_scene"]]}
    example_turn.looking_back = True
    assert example_turn.its_own_boxes() == []


BEFORE = "8e4f208"   # the last commit before a turn was handed over in pieces


def test_existing_prompts_match_those_from_before():
    """Today's system and turn prompts, without the new mode, against the code as it was then."""
    import subprocess
    import types

    got = subprocess.run(["git", "show", f"{BEFORE}:tools/venus_context.py"], cwd=ROOT, text=True, capture_output=True)
    if got.returncode:
        pytest.skip(f"{BEFORE} is not in this copy of the repository")
    source = got.stdout
    baseline = types.ModuleType("venus_context_before")
    baseline.__file__ = str(ROOT / "tools" / "venus_context.py")
    sys.modules[baseline.__name__] = baseline
    try:
        exec(compile(source, baseline.__file__, "exec"), baseline.__dict__)
        for path in sorted(FIXTURES.glob("*.json")):
            data = json.loads(path.read_text(encoding="utf-8"))
            _, characters = context.load_characters(config.story_paths()["worldbuilding"])
            for table, fields in data["sheet_changes"].items():
                characters[data["who"]][table].update(fields)
            turn = copy.deepcopy(data["turn"])
            turn["characters_override"] = characters
            if data["memories"]:
                saved = copy.deepcopy(data["memories"])
                saved["memories"] = [memory.RecalledMemory(**item) for item in saved["memories"]]
                turn["memory_result"] = memory.RetrievalResult(**saved)
            standing = {"context_name": "resident.system", "resident_id": data["who"], "mood": data["mood"],
                        "conditions": [], "perspective_mode": turn.get("perspective_mode")}
            for inputs in (standing, turn):
                assert context.assemble_context(**inputs).verbatim.encode("utf-8") == baseline.assemble_context(**inputs).verbatim.encode("utf-8"), path.name
    finally:
        del sys.modules[baseline.__name__]


@pytest.mark.parametrize("example_turn", ["anglerfish-thud"], indirect=True)
def test_what_is_withheld_from_a_creature_is_withheld_from_its_notes(example_turn):
    """The director reads the whole world's tone, so its notes pass the same gate as everything else a creature is given."""
    example_turn.let_through = lambda value: {**value, "how_they_feel": "Let through."}
    notes = {"how_they_feel": "Moonlit.", "what_drives_them": "Still.", "writing_guidance": ["Short."] * 10}
    example_turn.direct_opening(lambda label, messages, schema: {"parsed": notes}, "someone.opening")
    assert example_turn.notes["how_they_feel"] == "Let through."


@pytest.mark.parametrize("stage", ["opening", "round1", "exchange.ex1.b1"])
@pytest.mark.parametrize("example_turn", ["cat-crash"], indirect=True)
def test_a_director_nobody_can_read_never_stops_the_evening(example_turn, stage, monkeypatch):
    """Through the engine's own caller, which has its own way with a reply that broke off: two asks, and then on without notes."""
    import venus_narrator
    asked = []
    def broke_off(*args, **kwargs):
        asked.append(args)
        return {"message": {"content": '{"how_they_feel": "The C'}, "done_reason": "length"}
    monkeypatch.setattr(venus_narrator.vc, "call_ollama", broke_off)
    caller = venus_narrator._default_ollama_caller("a model", 1024, 0.8, False)
    assert example_turn._direct(caller, f"someone.{stage}", opening=stage == "opening") == {}
    assert len(asked) == 2 and example_turn.trouble["written without the director"] == 1


@pytest.mark.parametrize("example_turn", ["cat-9-drowsy"], indirect=True)
def test_only_turns_are_counted(example_turn):
    """A small call that leads into a turn shares its heading, and one that stands alone has none."""
    situations, messages = example_turn.situations, example_turn.messages
    situations[-1:] = [None, writing.Given([["round.last_action", "An arm came back."]], [], writing.SMALL), None]
    messages += [{"role": "user", "content": ""}, {"role": "assistant", "content": '{"what_i_know": "Alone."}'}]
    headings = [line for line in example_turn.sofar().split("\n") if line.startswith("## ")]
    turns = sum(g is not None and g.kind == writing.TURN for g in situations)
    assert headings == ["## Your opening", *(f"## Turn {n}" for n in range(1, turns))]
    assert "Alone." in example_turn.sofar()


@pytest.mark.parametrize("example_turn", ["cat-second-night"], indirect=True)
def test_a_small_reply_after_the_opening_is_not_the_opening(example_turn):
    example_turn.situations[-1:] = [None, writing.Given([["round.last_action", "An arm came back."]], [], writing.SMALL), None]
    example_turn.messages += [{"role": "user", "content": ""}, {"role": "assistant", "content": '{"what_i_know": "Alone."}'}]
    assert example_turn.sofar().endswith("**What you wrote then:** Alone.")


@pytest.mark.parametrize("stage", ["opening", "round1", "exchange.ex1.b1"])
@pytest.mark.parametrize("kind", ["arms", "director", "writer", "small"])
@pytest.mark.parametrize("again", [False, True])
def test_engine_caller_returns_each_unreadable_writing_attempt_once(stage, kind, again, monkeypatch):
    """The component owns retries; the actual engine caller must not retry or raise first."""
    import venus_narrator

    calls = []

    def unreadable(*args, **kwargs):
        calls.append(kwargs.get("schema"))
        return {"message": {"content": "{unreadable"}, "done_reason": "length"}

    monkeypatch.setattr(venus_narrator.vc, "call_ollama", unreadable)
    caller = venus_narrator._default_ollama_caller("stand-in", 1024, 0.8, False)
    shape = None if kind in ("arms", "writer") else {"type": "object", "properties": {}}
    label = f"someone.{stage}.{kind}" + (".again" if again else "")
    assert caller(label, [{"role": "user", "content": "Something happened."}], shape)["parsed"] is None
    assert len(calls) == 1


@pytest.mark.parametrize("text,count,expected", [
    ("One answer.", 1, ["One answer."]),
    ("1. First.\n2. Second.", 2, ["First.", "Second."]),
    ("1. First.\n3. Third.", 2, None),
    ("2. Second.\n1. First.", 2, None),
    ("First.\nSecond.", 2, None),
    ("Preface\n1. First.\n2. Second.", 2, None),
    ("1. About 2.5 units.\n2. Second.", 2, ["About 2.5 units.", "Second."]),
])
def test_numbered_answers_are_read_only_in_order(text, count, expected):
    assert writing.answers_in(text, count) == expected


@pytest.mark.parametrize("example_turn", [MOMENTS[0]], indirect=True)
@pytest.mark.parametrize("keys", [
    ["move_to", "do_i_follow", "journey_choice"],
    ["pulling_away", "what_i_mean_by_it"],
    ["how_i_read_it", "what_this_place_is_to_me", "what_venus_showed_me"],
])
def test_small_call_asks_only_supplied_questions_and_keeps_page(example_turn, keys):
    source = example_turn.asked[0].ask
    example_turn.asked[:] = [writing.Question(key, source) for key in keys]
    example_turn.schema["properties"] = {key: {"type": "string"} for key in keys}
    calls = []
    def unreadable(label, messages, schema):
        calls.append((label, messages, schema))
        return {"parsed": None, "raw": {}, "seconds": 0}
    got = example_turn.small_questions(unreadable, "someone.round1", "The finished page.")
    assert [label for label, _, _ in calls] == ["someone.round1.small", "someone.round1.small.again"]
    assert set(calls[0][2]["properties"]) == set(keys) | {"how_it_feels_in_me", "how_my_body_shows_it", writing.WONDERED}
    assert "The finished page." in calls[0][1][-1]["content"]
    assert got.get("move_to") is None
    if "pulling_away" in keys:
        assert got["pulling_away"] is False


@pytest.mark.parametrize("second", [{"move_to": "Dock", "pulling_away": True}, {}])
@pytest.mark.parametrize("example_turn", ["cat-crash"], indirect=True)
def test_small_retry_keeps_first_answers_and_narrows_form(example_turn, second):
    example_turn.asked = [writing.Question("move_to", "MOVE QUESTION"), writing.Question("pulling_away", "PULL QUESTION")]
    example_turn.schema = {"properties": {"move_to": {"type": "string"}, "pulling_away": {"type": "boolean"}}}
    calls = []
    def caller(label, messages, schema):
        calls.append((label, copy.deepcopy(messages), schema))
        return {"parsed": {"move_to": "First words", "how_it_feels_in_me": "Feeling", "how_my_body_shows_it": "Body", writing.WONDERED: ""} if len(calls) == 1 else second, "raw": {}, "seconds": 0}
    got = example_turn.small_questions(caller, "turn", "Page")
    assert got["move_to"] == "First words" and got["pulling_away"] == second.get("pulling_away", False)
    assert list(calls[1][2]["properties"]) == ["pulling_away"]
    assert "PULL QUESTION" in calls[1][1][-1]["content"] and "MOVE QUESTION" not in calls[1][1][-1]["content"]
    assert example_turn.trouble['small answers asked again'] == 1
    assert example_turn.trouble['small answers left out'] == (not second)


@pytest.mark.parametrize("example_turn", ["cat-crash"], indirect=True)
def test_small_fixed_message_keeps_text_and_unreadable_asks_everything(example_turn):
    calls = []
    def caller(label, messages, schema):
        calls.append((copy.deepcopy(messages), schema))
        return {"parsed": None, "raw": {}, "seconds": 0}
    messages = [{"role": "user", "content": "Fixed questions"}]
    shapes = {"one": {"type": "string"}, "move_to": {"type": "string"}}
    assert example_turn._small(caller, "turn", messages, shapes) == {"move_to": None}
    assert calls == [(messages, {'type': 'object', 'properties': shapes, 'required': list(shapes)})] * 2
    assert example_turn.trouble['small answers left out'] == 1


@pytest.mark.parametrize("example_turn", ["cat-crash"], indirect=True)
def test_small_fixed_message_only_narrows_schema_after_partial_reply(example_turn):
    calls = []
    def caller(label, messages, schema):
        calls.append((copy.deepcopy(messages), schema))
        return {"parsed": {"one": "First"} if len(calls) == 1 else {"one": "Changed", "two": "Second"}, "raw": {}, "seconds": 0}
    messages = [{"role": "user", "content": "Fixed questions"}]
    shapes = {"one": {"type": "string"}, "two": {"type": "string"}}
    assert example_turn._small(caller, "turn", messages, shapes) == {"one": "First", "two": "Second"}
    assert calls[1][0] == messages and list(calls[1][1]['properties']) == ['two']


@pytest.mark.parametrize("first,second,expected,asked", [
    ("1. Original.\n2.\n3. nothing", "Replacement.", ["Original.", "Replacement.", None], ["SECOND"]),
    ("1. Original.\n2.\n3. nothing", "", ["Original.", None, None], ["SECOND"]),
    (None, "1. New one.\n2. New two.\n3. nothing", ["New one.", "New two.", None], ["FIRST", "SECOND", "THIRD"]),
    ("1. Original.", "1. New one.\n2.\n3. nothing", ["New one.", None, None], ["FIRST", "SECOND", "THIRD"]),
    ("1. Wrong count.", "", [None, None, None], ["FIRST", "SECOND", "THIRD"]),
])
@pytest.mark.parametrize("example_turn", ["cat-crash"], indirect=True)
def test_arms_retry_only_identifiable_missing_answers(example_turn, first, second, expected, asked, monkeypatch):
    example_turn.in_parts = False
    example_turn.asked = [writing.Question("answer", text, may_be_empty=(text == "THIRD"), part=text.lower())
                          for text in ("FIRST", "SECOND", "THIRD")]
    monkeypatch.setattr(example_turn, "writing", lambda parts: [{"role": "user", "content": ",".join(q.ask for q in parts)}])
    monkeypatch.setattr(example_turn, "_direct", lambda *args: None)
    monkeypatch.setattr(example_turn, "_page", lambda *args: ("", []))
    calls = []
    def caller(label, messages, schema):
        calls.append((label, messages, schema))
        return {"parsed": first if len(calls) == 1 else second, "raw": {}, "seconds": 0}
    result = example_turn.write(caller, "turn")["parsed"]["awake_parts"]
    assert [q.answer for q in example_turn.asked] == expected
    assert [row["answer"] for row in result] == [expected[0] or "", expected[1] or "", expected[2]]
    assert calls[1][0] == "turn.arms.again" and calls[1][1][-1]["content"] == ",".join(asked)
    assert example_turn.trouble['parts asked again'] == 1
    assert example_turn.trouble['parts left out'] == (expected[1] is None)


TWO_CAUGHT = [name for name in MOMENTS if len((json.loads((FIXTURES / f"{name}.json").read_text())["turn"].get("round_data") or {}).get("notices") or []) == 2]


@pytest.mark.parametrize("example_turn", TWO_CAUGHT, indirect=True)
def test_each_of_two_things_caught_is_read_for_itself(example_turn):
    catches = example_turn.where.parts["catches"]
    readings = [{"notice": 1, "how_i_read_it": "One."}, {"notice": 2, "how_i_read_it": "Two."}]
    seen = []
    def caller(label, messages, schema):
        seen.append((messages[-1]["content"], schema))
        return {"parsed": {"notices": readings, "move_to": None, "do_i_follow": "stay", "how_it_feels_in_me": "Feeling.", "how_my_body_shows_it": "Body.", "wondered_on_page": ""}, "raw": {}, "seconds": 0}
    got = example_turn.small_questions(caller, "someone.round1", "The page.")
    assert got["notices"] == readings and len(seen) == 1
    prompt, schema = seen[0]
    assert "how_i_read_it" not in schema["properties"]
    assert all(f"{n}. {text}" in prompt for n, text in enumerate(catches, 1))
    assert "- `notices`: " in prompt and "\n  - `how_i_read_it`: " in prompt
    assert f"1. {catches[0]}" not in example_turn.now()   # the page's own prompts stay as the owner wrote them


@pytest.mark.parametrize("example_turn", ["cat-crash"], indirect=True)
def test_last_feeling_is_told_when_there_are_no_notes(example_turn):
    example_turn.feeling, example_turn.before = "LAST FEELING", "DIRECTOR FEELING"
    assert example_turn.director()[-1]["content"].count("LAST FEELING") == 1
    example_turn.notes = {}
    assert example_turn.writer()[-1]["content"].count("LAST FEELING") == 1
    example_turn.notes = dict(GOOD_NOTES)
    assert example_turn.writer()[-1]["content"].count("LAST FEELING") == 1


@pytest.mark.parametrize("example_turn", ["cat-crash"], indirect=True)
def test_a_director_gets_the_place_as_it_is_and_what_is_remembered_of_it_as_memory(example_turn):
    arrived = {"place": "The Dock", "first": False, "episode": 3, "read_of": True,
               "like": ["Planks over dark water."], "now": [], "memory": ["The planks tasted of rope."], "before": []}
    example_turn.arriving = arrived
    said = example_turn.the_place()
    assert said.index("Planks over dark water.") < said.index("These are memories.") < said.index("The planks tasted of rope.")
    # One that has become something else: what it is now, never the old description, and the older notes as memory.
    example_turn.arriving = {**arrived, "like": [], "now": ["A tide pool."], "memory": [], "before": ["Warm flagstones."]}
    said = example_turn.the_place()
    assert said.index("A tide pool.") < said.index("from before it changed") < said.index("Warm flagstones.")
    assert "These are memories." not in said


@pytest.mark.parametrize("example_turn", ["cat-crash"], indirect=True)
def test_what_was_wondered_on_a_page_is_kept_only_when_its_words_are_there(example_turn):
    page = "I stop.\nWhat is *under*   the boards?\nI wait."
    for copied, kept in (("What is under the boards?", True), ("Who is under the floor?", False), ("", False)):
        answers = {"how_it_feels_in_me": "Still.", "how_my_body_shows_it": "Ears up.", writing.WONDERED: copied}
        caller = lambda label, messages, schema: {"parsed": answers, "raw": {}, "seconds": 0}
        example_turn.schema = {"properties": {}}
        example_turn.asked = [writing.Question("how_it_feels_in_me", "?"), writing.Question("how_my_body_shows_it", "?")]
        got = example_turn.small_questions(caller, "turn", page)
        assert (got.get(writing.WONDERED) == copied) is kept and (writing.WONDERED in got) is kept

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
import venus_places as world_places
import venus_storyteller as storyteller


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


def test_six_creatures_finish_an_evening_writing_pages(tmp_path, monkeypatch):
    characters, calls, result = evening(tmp_path, monkeypatch, True)
    labels = [label for label, _, _ in calls]
    assert len(characters) == 6
    for who in characters:
        assert f"{who}.opening.director" in labels
        assert any(label.startswith(f"{who}.round") and label.endswith(".writer") for label in labels)
        assert any((record.get("response") or {}).get("what_i_do") == "A whole page." for record in result["residents"][who]["resident_episode_transcript"])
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
    if label.endswith(".small") and isinstance(got, dict):
        got["how_it_feels_in_me"] = f"OWN FEELING({label})."
        got["how_my_body_shows_it"] = f"OWN BODY({label})."
    return got


@pytest.fixture(scope="module")
def plain(tmp_path_factory):
    with pytest.MonkeyPatch.context() as patch:
        return evening(tmp_path_factory.mktemp("plain"), patch, True, change=ordinary)


def pages(characters):
    """Those told their turn as "you". A body in parts writes pages too, in its own words: tests/test_body_in_parts.py."""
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
    characters, calls, result = plain
    met_on_arriving, rolled = 0, 0
    for who in pages(characters):
        arrival, own = questions_of(characters[who])
        shown = [[q for q in [*arrival, *own] if q in sent(calls, who, f"round{n}", "writer")] for n in (1, 2, 3)]
        assert all(len(asked) <= 1 for asked in shown), who
        if arrival:
            stayed = context.resident_map.names(characters[who]) == [result["residents"][who]["opening_resolved_place"]]
            assert (shown[0] == arrival[:1]) != stayed, who   # one that was here all along has not just stepped in
            met_on_arriving += not stayed
        assert not [q for asked in shown[1:] for q in asked if q in arrival], who
        rolled += sum(map(len, shown[1:]))
        assert not shown[1] or shown[1] != shown[2], who   # never the same one twice running
    assert met_on_arriving and rolled


def test_a_feeling_goes_from_each_turn_to_the_next_and_is_told_once(plain):
    characters, calls, _ = plain
    for who in pages(characters):
        for before, now in (("round1", "round2"), ("round2", "round3")):
            director, writer = sent(calls, who, now, "director"), sent(calls, who, now, "writer")
            assert f"FEELING({who}.{before}.director)." in director
            for prompt in (director, writer):
                assert "**How you feel going into this:**" in prompt
                assert f"OWN FEELING({who}.{before}.small)." in prompt
                assert f"OWN BODY({who}.{before}.small)." in prompt


def test_small_answers_are_asked_only_where_they_apply(plain):
    characters, calls, _ = plain
    small = {label: (messages[-1]["content"], set(schema["properties"])) for label, messages, schema in calls
             if label.endswith(".small") and ".journal." not in label and label.partition(".")[0] in pages(characters)}   # a journal's are its own
    caught = 0
    for label, (prompt, boxes) in small.items():
        page = sent(calls, *label.split(".")[:2], "writer")
        nothing = "Nothing out of the ordinary reaches you right now" in page.partition("# Happening now")[2]
        assert len(boxes & {"how_i_read_it", "notices"}) == (not nothing), label
        if boxes & {"how_i_read_it", "notices"}:
            assert "**What you just noticed:**" in prompt, label   # what it is asked to read is in front of it
        assert {"how_it_feels_in_me", "how_my_body_shows_it"} <= boxes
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
    for turn in ("round1", "exchange.ex1.b1", "journal"):
        for kind, schema in (("arms", None), ("director", {"type": "object"}), ("writer", None), ("small", {"type": "object"})):
            before = len(asked)
            result = call(f"someone.{turn}.{kind}", [{"role": "user", "content": "x"}], schema)
            assert len(asked) == before + 1, (turn, kind)
            assert result["parsed"] == ("not json" if schema is None else None), (turn, kind)


def test_pages_and_repeated_private_cues_stay_out_of_other_prompts(tmp_path, monkeypatch):
    pages_by_label = {}
    leaked = []

    def change(label, messages, schema, got, standing_at):
        if label.endswith('.writer') and '.opening.' not in label:
            secret = f"A private sentence for {label} follows the silver water beyond every quiet stone tonight."
            pages_by_label[label] = secret
            return secret
        if label.startswith('narrator.judge') and pages_by_label and got.get('exchanges'):
            secret = next(iter(pages_by_label.values()))
            got['exchanges'][0]['focus'] = secret
        if label.startswith('narrator.resolve') and pages_by_label:
            secret = next(iter(pages_by_label.values()))
            place = next(iter(standing_at.values()))
            got['room_events'] = [{'place': place, 'event': secret}]
            for update in got.get('happening_updates') or []:
                update['sensed_by_place'] = [{'from': place, 'what': secret, 'edge': ''}]
            leaked.append(secret)
        return got

    _, calls, result = evening(tmp_path, monkeypatch, True, change=change)
    assert pages_by_label and leaked
    for label, messages, _ in calls:
        if label.startswith('narrator.'):
            continue
        who = label.partition('.')[0]
        for page_label, secret in pages_by_label.items():
            if page_label.partition('.')[0] != who:
                assert secret not in json.dumps(messages), (label, page_label)
    for round_log in result['rounds']:
        resolved = round_log['resolved']
        for secret in leaked:
            assert secret not in json.dumps(resolved.get('room_events') or [])
            assert secret not in json.dumps([u.get('sensed_by_place') for u in resolved.get('happening_updates') or []])
    for who, info in result['residents'].items():
        for turn in info['resident_episode_transcript']:
            if (turn.get('response') or {}).get('page'):
                assert turn.get('page') is True
                if turn['kind'] == 'round':
                    sent_whole = next(messages[-1]['content'] for label, messages, _ in calls
                                      if label == f"{who}.{turn['turn_id'].replace('round-', 'round')}.writer").split('\n\n')
                    kept = turn['input'].split('\n\n')
                    left_out = [x for x in sent_whole if x not in kept]
                    assert left_out and kept == [x for x in sent_whole if x in kept]   # what it was sent, but for the director's notes
                    assert left_out[0].startswith('A novelist who knows') and '<how_they_feel>' in left_out[1]


def test_page_cues_withhold_private_words_but_keep_outward_words():
    secret = 'A private idea moves across the water under every stone before the night is done.'
    public = 'A bright fin makes a little circle in the water beside the pier.'
    reply = {'page': True, 'what_i_do': f'{secret} {public}', 'why': 'A private feeling.'}
    resolved = {'room_events': [{'event': secret}, {'event': public}],
                'happening_updates': [{'sensed_by_place': [{'what': secret, 'edge': ''}]}]}
    withheld = narrator._withhold_private_shared_cues(resolved, {'one': {}}, {}, {'one': reply}, public=[public])
    assert [row['event'] for row in resolved['room_events']] == [public]
    assert not resolved['happening_updates'][0]['sensed_by_place']
    assert {row['kind'] for row in withheld} == {'room_event', 'sensed_by_place'}


def test_four_beat_page_meeting_uses_short_memories(tmp_path, monkeypatch):
    met, _, _, result = meeting(tmp_path, monkeypatch)
    meetings = [ex for rnd in result['rounds'] for ex in rnd['exchanges']]
    assert any(len(ex['beats']) == 4 for ex in meetings)
    records = [json.loads(line) for line in (tmp_path / 'out' / 'memory-records.jsonl').read_text().splitlines()]
    memories = [m for m in records if m.get('kind') == 'exchange' and m.get('perspective') in met['pair']]
    assert len(memories) == 2
    assert all(len(m['text']) < 1500 and 'PAGE(' not in m['text'] for m in memories)
    assert all('OWN BODY(' in m['text'] for m in memories)
    assert all('I began: <what_they_did>' not in m['text'] and 'I responded: <what_they_did>' not in m['text'] for m in memories)


def test_long_pages_across_four_rounds_and_four_meeting_beats(tmp_path, monkeypatch):
    original = narrator.run_episode
    def four_rounds(**kwargs):
        return original(**{**kwargs, 'min_rounds': 4, 'max_rounds': 4})
    monkeypatch.setattr(narrator, 'run_episode', four_rounds)
    met = {}
    def change(label, messages, schema, got, standing_at):
        if label.endswith('.writer'):
            return ' '.join(f'word{i}' for i in range(300))
        if label.startswith('narrator.judge'):
            groups = {}
            for who, place in standing_at.items():
                groups.setdefault(place, []).append(who)
            together = next(((place, group[:2]) for place, group in groups.items() if len(group) > 1), None)
            if together and not met:
                met['pair'] = together[1]
                got['exchanges'] = [{**got['exchanges'][0], 'participants': together[1], 'place': together[0]}]
            else:
                got['exchanges'] = []
        return got
    _, calls, result = evening(tmp_path, monkeypatch, True, change=change)
    assert len(result['rounds']) == 4
    assert any(len(ex['beats']) == 4 for rnd in result['rounds'] for ex in rnd['exchanges'])
    assert all(len(turn['response']['what_i_do'].split()) == 300 for info in result['residents'].values()
               for turn in info['resident_episode_transcript'] if turn.get('page'))


def test_feeling_overlap_is_logged_without_withholding_visible_activity(tmp_path, monkeypatch):
    feeling = 'A low and heavy warmth runs through every corner of my body tonight.'
    def change(label, messages, schema, got, standing_at):
        if label.endswith('.small') and isinstance(got, dict):
            got['how_it_feels_in_me'] = feeling
        if label.startswith('narrator.resolve'):
            for outcome in got.get('outcomes') or []:
                outcome['visible_activity'] = feeling
        return got
    _, _, result = evening(tmp_path, monkeypatch, True, change=change)
    overlaps = result['feeling_visible_overlaps']
    assert overlaps and all(row['text'] == feeling for row in overlaps if row['kind'] == 'visible_activity')
    assert any(outcome.get('visible_activity') == feeling for rnd in result['rounds'] for outcome in rnd['resolved']['outcomes'])
    assert 'Feeling overlaps logged:' in (tmp_path / 'out' / 'EPISODE-TRANSCRIPT.md').read_text()


def test_feeling_overlap_from_meeting_is_logged_without_hiding_it(tmp_path, monkeypatch):
    feeling = 'The silver current carries a slow warm trembling through my whole body tonight.'
    arranged = []
    def change(label, messages, schema, got, standing_at):
        if label.endswith('.small') and isinstance(got, dict):
            got['how_it_feels_in_me'] = feeling
        if label.startswith('narrator.judge'):
            groups = {}
            for who, place in standing_at.items():
                groups.setdefault(place, []).append(who)
            group = next(((place, people[:2]) for place, people in groups.items() if len(people) > 1), None)
            if group and not arranged:
                arranged.append(group)
                got['exchanges'] = [{**got['exchanges'][0], 'participants': group[1], 'place': group[0]}]
            else:
                got['exchanges'] = []
        if label.startswith('narrator.exchange'):
            got['what_they_did'] = feeling
        return got
    _, _, result = evening(tmp_path, monkeypatch, True, change=change)
    assert any(row['kind'] == 'what_they_did' and row['text'] == feeling for row in result['feeling_visible_overlaps'])
    assert any(beat['what_they_did'] == feeling for rnd in result['rounds'] for ex in rnd['exchanges'] for beat in ex['beats'])


# ---- a page stays its creature's own, wherever the evening goes next ----
SECRET = "Nobody but me will ever know that {who} thought of {turn} as a borrowed thimble humming under seven cold stones."


@pytest.fixture(scope="module")
def guarded(tmp_path_factory):
    """An evening with a sentence of its own on every page, a meeting, and every rolled gesture misread."""
    told, met = {}, {}

    def change(label, messages, schema, got, standing_at):
        who, _, turn = label.removesuffix(".writer").partition(".")
        if label.endswith(".writer"):
            told[label] = SECRET.format(who=who, turn=turn.replace(".", " "))
            return told[label]
        if label.startswith("narrator.judge"):
            places = {}
            for who, place in standing_at.items():
                places.setdefault(place, []).append(who)
            place, together = next(((p, g) for p, g in places.items() if len(g) > 1), (None, []))
            got["exchanges"] = [] if met or not together else [{**got["exchanges"][0], "participants": together[:2], "place": place}]
            met.update({"pair": together[:2]} if got["exchanges"] else {})
            for exchange in got["exchanges"]:   # the stand-in Narrator tells of it what only the one who begins could know
                exchange["focus"] = next(secret for page, secret in told.items() if page.startswith(together[0]))
        return got

    def misread(dice, roll, characters, speaker, listener, earlier, answered=False):
        return roll and {"mechanic": "details_without_the_whole", "speaker": speaker, "listener": listener, "sure_it_landed": False}

    folder = tmp_path_factory.mktemp("guarded")
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(narrator.vmis, "choose", misread)
        characters, calls, result = evening(folder, patch, True, change=change)
    records = [json.loads(line) for line in (folder / "out" / "memory-records.jsonl").read_text().splitlines()]
    return characters, calls, result, told, met["pair"], records


def owners(told, value):
    """Whose private sentences are in here."""
    text = json.dumps(value, ensure_ascii=False)
    return {label.partition(".")[0] for label, secret in told.items() if secret in text}


def test_no_page_reaches_another_creature(guarded):
    characters, calls, result, told, pair, records = guarded
    assert len(told) > 10 and {label.partition(".")[0] for label in told if ".exchange." in label} == set(pair)
    for label, messages, _ in calls:
        if not label.startswith(("narrator.", "continuity_check.")):
            assert owners(told, messages) <= {label.partition(".")[0]}, label
    for record in records:
        for who in record["visible_to"]:
            assert owners(told, record) <= {who}, record["id"]
    for who in characters:
        line = storyteller.timeline({"episode": 1, "resident": who, "name": result["residents"][who]["name"], "journal": None, "views": [], "rolls": None,
                                     "transcript": result["residents"][who]["resident_episode_transcript"], "record": result})
        assert owners(told, line) <= {who}, who
        pages_told = [x for x in line["items"] if owners(told, x)]
        assert len(pages_told) == sum(label.partition(".")[0] == who for label in told), who   # each once, and none lost


def test_no_page_reaches_the_record_of_the_world(guarded):
    characters, _, result, told, _, _ = guarded
    names = {who: result["residents"][who]["name"] for who in characters}
    with (config.story_paths()["worldbuilding"] / "places.toml").open("rb") as source:
        places = tomllib.load(source)
    valid = {place for place in places if not place.startswith("_")}
    visited, starts = world_places.night_places(result, chronicler._opening_places(result), valid)
    actions = world_places.visible_actions(result, starts, names)
    assert visited and actions and not owners(told, actions)
    divination = json.loads((config.story_paths()["worldbuilding"].parent / "fixtures" / "sample-divination.json").read_text())
    outward = chronicler.build_world_chronicler_slice(result, divination, {who: {"name": name} for who, name in names.items()}, valid, chronicler.default_ledger(), places=places)
    assert not owners(told, outward) and not owners(told, world_places.outward_account(outward["round_summaries"]))


def test_a_misread_gesture_does_not_carry_the_page_along(guarded):
    _, _, result, told, pair, records = guarded
    misread = [beat["misread"] for log in result["rounds"] for ex in log["exchanges"] for beat in ex["beats"] if beat.get("misread")]
    assert misread and not any("what_was_meant" in m or owners(told, m) for m in misread)
    for record in records:
        if record["kind"] == "exchange" and record["perspective"] == misread[0]["speaker"]:
            assert "misread" not in json.dumps(record) and "details_without" not in json.dumps(record)


def test_the_mark_of_a_page_is_never_shown_to_a_model(guarded):
    _, calls, *_ = guarded
    assert not [label for label, messages, _ in calls if '"page": true' in "\n".join(m["content"] for m in messages)]


def away(label, schema, got):
    """Everyone sets off in the first round, and the stand-in Narrator leaves them where they were."""
    if label.endswith(".round1.small"):
        got["move_to"] = "after the far drip"
    if label.startswith("narrator.navigation.round"):
        got["fitting_places"] = [next((p for p in schema["properties"]["fitting_places"]["items"]["enum"] if p != "The Dock"), "The Dock")]


def test_where_it_goes_is_read_without_its_page(guarded, tmp_path, monkeypatch):
    def change(label, messages, schema, got, standing_at):
        if label.endswith(".writer"):
            return SECRET.format(who=label, turn="this")
        away(label, schema, got)
        return got
    _, calls, result = evening(tmp_path, monkeypatch, True, change=change)
    asked = [messages[-1]["content"] for label, messages, _ in calls if label.startswith("narrator.navigation.round")]
    assert asked and all("after the far drip" in prompt and "Nobody but me will ever know" not in prompt and '"opening_or_action": null' in prompt for prompt in asked)
    # The Narrator takes some of these up itself, and may leave a mystery open for the whole world.
    assert result["taken_up"]


def test_a_mystery_left_open_never_repeats_a_page(tmp_path, monkeypatch):
    copied = []

    def change(label, messages, schema, got, standing_at):
        if label.endswith(".writer"):
            return SECRET.format(who=label, turn="this")
        away(label, schema, got)
        if label.startswith("narrator.taken_up"):
            who = label.rpartition(".")[2]
            got["open_mystery"] = SECRET.format(who=f"{who}.round1.writer", turn="this") if not copied else "What keeps dripping past the far reeds?"
            copied.append(who)
        return got
    _, _, result = evening(tmp_path, monkeypatch, True, change=change)
    mysteries = [taken["open_mystery"] for taken in result["taken_up"]]
    assert len(mysteries) > 1 and mysteries[0] is None and mysteries[1] == "What keeps dripping past the far reeds?"


def test_the_deep_keeps_its_own_words_only_where_venus_showed_it_something(tmp_path, monkeypatch):
    """Whoever knows only the deep has the world above taken out of its words, but not out of what a vision showed it."""
    monkeypatch.setattr(narrator.vreach, "topside_sensing", lambda *a: {"a red lantern on a pole": "a far glow"})
    reaches, asked = narrator.vdice.Dice.venus_reaches, []

    def every_other(self, who, **about):   # so the night has turns of both kinds, whatever the dice would have said
        roll = reaches(self, who, **about)
        asked.append(who)
        roll.outcome = "reached" if len(asked) % 2 == 0 else "not this time"
        return roll
    monkeypatch.setattr(narrator.vdice.Dice, "venus_reaches", every_other)

    def change(label, messages, schema, got, standing_at):
        return "I see a red lantern on a pole." if label.endswith(".writer") else got
    characters, _, result = evening(tmp_path, monkeypatch, True, change=change)
    deep = [who for who in pages(characters) if narrator.vcast.knows_only_the_deep(who)]
    turns = [turn for who in deep for turn in result["residents"][who]["resident_episode_transcript"] if turn.get("page")]
    assert {bool(turn["card"].get("vision")) for turn in turns} == {True, False}
    for turn in turns:
        assert ("red lantern" in turn["response"]["what_i_do"]) == bool(turn["card"].get("vision"))


@pytest.mark.parametrize("remembered", [False, True])
def test_a_thing_clean_forgotten_is_in_no_later_prompt(tmp_path, monkeypatch, remembered):
    """And a thing that a memory on show still speaks of cannot be forgotten at all."""
    forgotten, near, told, offered = [], {}, [], []
    if remembered:
        given, memory = narrator.vtw.Given, {"episode": 1, "when": "once", "text": "A twig, a pebble, a feather, a piling, a post, a shell and a rope."}
        monkeypatch.setattr(narrator.vtw, "Given", lambda pieces, memories=(), kind=narrator.vtw.TURN: given(
            pieces, [*memories, *([memory] if any(key.startswith("round.") for key, _ in pieces) else [])], kind))   # one recalled in a round: the opening has its own in the conversation

    def comes_back(dice, who, character, card, doing, round_num, **options):
        clean = options.get("clean") or {}
        waiting = [name for name in doing if name in clean and "My arm turns" in (doing[name].get("text") or "") and name not in (card.get("body") or {}).get("awake", [])]
        offered.extend(clean)
        if round_num < 3 or not waiting or forgotten:   # by the third round a page and the notes for it have both spoken of the thing
            return None
        at = doing.pop(waiting[0])
        forgotten.append((who, round_num, at["small"], at["text"]))
        return {"part": at["parts"][0], "name": waiting[0], "was": at["text"], "held": at["small"], "way": narrator.vvoice.sheets.FORGOTTEN}

    def change(label, messages, schema, got, standing_at):
        if label.endswith(".arms"):
            lines = messages[-1]["content"].splitlines()
            busy = next(line for line in lines if line.startswith("**Parts of you that are busy"))
            things = [bit.partition(")")[0] for bit in busy.split("(near ")[1:]]
            near[label.rpartition(".")[0]] = things
            return "\n".join(f"{n}. My arm turns {thing} over in {label.split('.')[1]}." for n, thing in enumerate(things, 1))
        if label.endswith(".director"):
            got["how_they_feel"] = "They are drowsy. " + " ".join(f"They mind {thing} in {label.split('.')[1]}." for thing in near.get(label.rpartition(".")[0], []))
            told.append((label, dict(got)))
        return got
    within_reach = narrator.vvoice.within_reach   # every arm gets something small enough to carry off, whatever the dice say
    small = ("a smooth pebble", "a drifting twig", "a washed-up feather")
    monkeypatch.setattr(narrator.vvoice, "within_reach", lambda dice, who, card, things, used:
                        within_reach(dice, who, card, [t for t in things if t.startswith(small)] or things, used))
    monkeypatch.setattr(narrator.vvoice, "comes_back", comes_back)
    _, calls, _ = evening(tmp_path, monkeypatch, True, change=change)
    if remembered:
        assert not offered and not forgotten
        return
    assert forgotten
    who, round_num, thing, said = forgotten[0]
    then = f"round{round_num - 1}"
    known = [said, *(got["how_they_feel"] for label, got in told if label == f"{who}.{then}.director")]
    assert thing in known[0] and then in known[0] and f"They mind {thing}" in known[1]   # it was there to forget
    for kind in ("director", "writer"):   # another part may meet such a thing anew, so only what was said before counts
        prompt = sent(calls, who, f"round{round_num}", kind)
        assert not [line for line in prompt.replace("\n", " ").split(". ") if thing in line and then in line]
        assert "They are drowsy." in prompt or kind == "writer"


# ---- one gesture of a meeting, told by the Narrator from a whole page (docs/turn-writing-plan.md, "The meeting prompt") ----
EXAMPLES = config.story_paths()["worldbuilding"].parent / "studies" / "turn-voicing" / "example-prompts"
REACHING = {"kind": "attempt", "what": "reaching out one arm-tip to touch the bead of spilled ink-water", "outcome": "missed"}
MEETINGS = {"axolotl-clear": ("axolotl", "clear", []), "octopus-missed": ("octopus", "clear", [REACHING]),
            "cat-mishap": ("cat", "clear", [{**REACHING, "what": "grooming a front paw as if nothing had happened", "outcome": "mishap"}]),
            "octopus-missed-and-misread": ("octopus", "effect_without_a_cause", [REACHING])}


@pytest.mark.parametrize("example", MEETINGS)
def test_a_meeting_is_told_as_in_the_owners_examples(example):
    who, how, tried = MEETINGS[example]
    want = (EXAMPLES / f"meeting-{example}.txt").read_text(encoding="utf-8").partition("===== user =====\n")[2].strip()
    night_so_far = want.partition("in it mean the Inkblob.\n\n")[2].partition("\n\n# Pick up here")[0]
    act = want.partition("because of it.\n\n")[2].partition("\n\n## What really happens")[0].partition("\n\n**How it reaches")[0]
    name, stranger = f"The {who.capitalize()}", who == "axolotl"
    data = dict(place="The Dock", speaker=who, speaker_name=name, listener="inkblob", listener_name="The Inkblob", focus="each other", speaker_action=act,
                relationship_summary="strangers (unfamiliar species)" if stranger else "housemates", first_meeting=stranger, stranger=stranger,
                how_it_reaches_them=context.block_text_line(f"misreading.{how}", speaker=context.display_name(name), listener="the Inkblob"),
                sender_unknown=how != "clear", goes_astray=how != "clear", listener_night=night_so_far, answering=True, tried=tried, came_of_it=bool(tried))
    got = context.assemble_context("narrator.meeting", perspective_mode="multinatural", active_residents=[who, "inkblob"], narrator_data=data).verbatim
    if not stranger:   # decided after the examples were made: only a stranger could take them for something else
        want = want.replace(f"is the Inkblob, whatever the {who.capitalize()} takes them for.", "is the Inkblob.")
    got = got.strip().splitlines()
    # Also decided since: the owner's note on how it unfolds, for the listener's director. One line, straight after the gesture.
    note = next(i for i, line in enumerate(got) if line.startswith("- `how_it_unfolds`: "))
    assert got[note - 1].startswith("- `what_they_did`: ") and got[note + 1].startswith("- `how_it_landed`: ")
    assert got[:note] + got[note + 1:] == want.replace("\n\n\n### A first", "\n\n### A first").splitlines()


@pytest.mark.parametrize("outcome, last", [("missed", True), ("partway", True), ("works", False)])
def test_a_miss_comes_from_the_body_after_any_word_on_the_kind_of_moment(outcome, last):
    data = dict(speaker="octopus", speaker_name="The Octopus", listener="cat", listener_name="The Cat", listener_night="NIGHT", speaker_action="PAGE",
                how_it_reaches_them="REACHES", tried=[{**REACHING, "outcome": outcome, "turn": "A KIND OF MOMENT."}])
    text, _, _ = context._gen_narrator_meeting_now({"narrator_data": data, "block_text": context.load_block_text(), "block_text_used": set()})
    came = next(line for line in text.splitlines() if line.startswith("**What came of it:**"))
    assert came.endswith("A KIND OF MOMENT. Let the turn come from the Octopus's own body, or from the very thing it was reaching for." if last else "A KIND OF MOMENT.")


def lively(tmp_path, monkeypatch, outcome, mechanic=None, beats=4, pair=None, in_round=None, seen=None, sure=False):
    """An evening with one meeting, opened by an act that dice were rolled for."""
    met = {}

    def change(label, messages, schema, got, standing_at):
        got = ordinary(label, messages, schema, got, standing_at)
        if label.endswith(".writer"):
            return f"PAGE({label.removesuffix('.writer')})."
        if label.startswith("narrator.judge"):
            places = {}
            for who, place in standing_at.items():
                places.setdefault(place, []).append(who)
            place, together = next(((p, g) for p, g in places.items() if len(g) > 1), (None, []))
            got["exchanges"], got["action_judgments"] = [], []
            place, together = (place or "The Dock", list(pair)) if pair else (place, together)
            if together and not met and in_round in (None, label.rpartition(".r")[2]):
                met.update(pair=together[:2], round=label.rpartition(".r")[2])
                got["exchanges"] = [{"participants": list(pair) if pair else together[:2], "place": place, "focus": "each other", "why": "one turns toward the other"}]
                got["action_judgments"] = [{"resident": together[0], "what": "hooking the loose rope", "needs_roll": True, "stat": "body", "difficulty": "easy",
                                            "applies": [], "toward": None, "reason": "it is wet"}]
        if seen and isinstance(got, dict) and got.get("outcomes") is not None:
            seen(got)
        if label.startswith("narrator.exchange"):
            got.update({key: f"{key.upper()}({label})." for key in ("already_over", "what_came_of_it", "what_they_did", "how_it_landed", *narrator.vmis.ANSWERED_FIRST.values()) if key in got}, triggers_holding=False)
        if ".exchange." in label and label.endswith(".small"):
            got["pulling_away"] = f".b{beats}." in label
        return got

    def attempt(self, who, stat, difficulty, *, what="", **options):
        return narrator.vdice.Roll(kind="attempting", who=who, stat=stat, natural=9, total=9, target=10, outcome=outcome, inputs={"what": what})

    monkeypatch.setattr(narrator.vdice.Dice, "attempt", attempt)
    monkeypatch.setattr(narrator.vmis, "choose", lambda dice, roll, characters, speaker, listener, earlier, answered=False: mechanic and roll and not answered and {
        "mechanic": mechanic, "speaker": speaker, "listener": listener, "sure_it_landed": sure, "given_instead": "AN EARLIER GESTURE.", "normal_for_me": "A NORMAL THING."})
    monkeypatch.setattr(narrator.vdice.Dice, "_pick", (lambda pick: lambda self, kind, who, weights, *a, **k:
                        "1" if kind == "whose gesture is rolled" else pick(self, kind, who, weights, *a, **k))(narrator.vdice.Dice._pick))
    characters, calls, result = evening(tmp_path, monkeypatch, True, change=change)
    return met, {label: messages[-1]["content"] for label, messages, _ in calls}, result, characters


def test_the_listeners_night_comes_before_the_act_and_ends_where_it_left_off(tmp_path, monkeypatch):
    met, prompts, _, characters = lively(tmp_path, monkeypatch, "works")
    speaker, listener = met["pair"]
    first, second = prompts["narrator.exchange.ex1.b1"], prompts["narrator.exchange.ex1.b2"]
    night_so_far, _, after = first.partition("# Pick up here")
    assert f"PAGE({listener}.round{met['round']})." in night_so_far and f"PAGE({speaker}.round{met['round']})" not in night_so_far
    assert f"PAGE({speaker}.round{met['round']})." in after
    # Nobody has acted before the first gesture. The second answers it, so what is over is named and left out.
    assert "already lived it" not in first and "`already_over`" not in first
    assert "already lived it" in second and "`already_over`" in second
    night_so_far, _, after = second.partition("# Pick up here")
    assert f"PAGE({speaker}.round{met['round']})." in night_so_far and f"PAGE({listener}.exchange.ex1.b1)." in after


@pytest.mark.parametrize("outcome, line", narrator.CAME_OF_IT.items())
def test_every_result_of_a_roll_has_its_line(outcome, line):
    filled = {"speaker": "S", "Speaker": "S", "other": "O", "Other": "O"}
    assert context.block_text_line(f"meeting_outcome.{line}", **filled)


def test_every_outcome_the_dice_can_give_an_attempt_is_known():
    assert set(storyteller.LANDED["attempting"]) | set(storyteller.LANDED["holding"]) == set(narrator.CAME_OF_IT)


@pytest.mark.parametrize("outcome", ["goes differently", "partway, or at a price"])
def test_dice_are_told_with_their_own_act_and_what_came_of_it_reaches_only_the_one_who_tried(tmp_path, monkeypatch, outcome):
    met, prompts, result, _ = lively(tmp_path, monkeypatch, outcome)
    speaker, listener = met["pair"]
    came = "WHAT_CAME_OF_IT(narrator.exchange.ex1.b1)."
    line = context.block_text_line(f"meeting_outcome.{narrator.CAME_OF_IT[outcome]}", speaker=context.display_name(result["residents"][speaker]["name"]))
    first = prompts["narrator.exchange.ex1.b1"]
    assert "tried:** hooking the loose rope." in first and line in first and "`what_came_of_it`" in first
    assert "telling the same outcome you gave in `what_came_of_it`" in first and "total 9" not in first
    for beat in (2, 3, 4):   # the third gesture is the same creature's again, and has no roll of its own
        later = prompts[f"narrator.exchange.ex1.b{beat}"]
        assert "hooking the loose rope" not in later.partition("# Pick up here")[2] and "`what_came_of_it`" not in later
    # Told once, at the start of its next turn, before what the other one did.
    turn = prompts[f"{speaker}.exchange.ex1.b2.writer"].partition("# Happening now")[2]
    assert turn.index(f"**What happened because of what you did:** {came}") < turn.index("WHAT_THEY_DID(narrator.exchange.ex1.b2).")
    assert came not in prompts[f"{speaker}.exchange.ex1.b4.writer"].partition("# Happening now")[2]
    assert not [label for label, text in prompts.items() if came in text and not label.startswith(("narrator.", f"{speaker}."))]
    # The end of the round goes on from it, and its memory keeps it.
    ending = prompts[f"narrator.resolve.r{met['round']}"]
    assert ending.count(came) == 1 and f") What came of it: {came} => {listener} responded:" in ending   # in its place among what happened
    assert "was told, so tell them in their `outcome`" not in ending
    records = [json.loads(row) for row in (tmp_path / "out" / "memory-records.jsonl").read_text().splitlines()]
    mine = {m["perspective"]: m["text"] for m in records if m["kind"] == "exchange"}
    assert f"What came of it: {came}" in mine[speaker] and came not in mine[listener]
    # Its story has it once, ahead of the turn that answers.
    data = lambda who: {"episode": 1, "resident": who, "name": result["residents"][who]["name"], "journal": None, "views": [], "rolls": None,
                        "transcript": result["residents"][who]["resident_episode_transcript"], "record": result}
    items = storyteller.timeline(data(speaker))["items"]
    texts = [x["text"] for x in items]
    assert texts.count(came) == 1 and texts.index(came) < texts.index("WHAT_THEY_DID(narrator.exchange.ex1.b2).")
    assert came not in json.dumps(storyteller.timeline(data(listener)))


def test_a_meeting_that_ends_at_once_leaves_what_came_of_it_to_the_end_of_the_round(tmp_path, monkeypatch):
    met, prompts, _, _ = lively(tmp_path, monkeypatch, "goes differently", beats=1)
    speaker = met["pair"][0]
    came = "WHAT_CAME_OF_IT(narrator.exchange.ex1.b1)."
    assert "narrator.exchange.ex1.b2" not in prompts
    assert f"What came of it: {came} The meeting ended before" in prompts[f"narrator.resolve.r{met['round']}"]
    assert not [label for label, text in prompts.items() if came in text and label.startswith(f"{speaker}.exchange")]


@pytest.mark.parametrize("mechanic", ["the_wrong_moment", "busy_so_it_is_missed", *narrator.vmis.NARRATED])
def test_whoever_was_misread_hears_what_its_body_did_and_never_that_it_was_misread(tmp_path, monkeypatch, mechanic):
    met, prompts, result, _ = lively(tmp_path, monkeypatch, "goes differently", mechanic)
    speaker, listener = met["pair"]
    first = prompts["narrator.exchange.ex1.b1"]
    hides = mechanic in narrator.vmis.NARRATED
    assert ("lets through, following" in first) == hides == ("telling the same outcome" not in first)
    assert "`what_came_of_it`" in first
    beat = result["rounds"][int(met["round"]) - 1]["exchanges"][0]["beats"][0]
    assert beat["what_came_of_it"] == "WHAT_CAME_OF_IT(narrator.exchange.ex1.b1)." and "already_over" not in beat
    hidden = [mechanic, "AN EARLIER GESTURE", "A NORMAL THING", *(f"{key.upper()}(narrator.exchange.ex1.b1)" for key in ("how_it_landed", *narrator.vmis.ANSWERED_FIRST.values()))]
    for label, text in prompts.items():
        if label.startswith(f"{speaker}."):
            assert not [words for words in hidden if words in text], label
    boxes = [f"`{narrator.vmis.ANSWERED_FIRST[mechanic]}`"] if mechanic in narrator.vmis.ANSWERED_FIRST else []
    assert all(box in first for box in boxes)


def test_a_body_that_gathers_and_scatters_has_a_night_the_narrator_can_be_told(plain):
    characters, *_ = plain
    many = next(who for who in characters if who not in pages(characters))
    nights = []
    real = narrator.vtw.night
    with pytest.MonkeyPatch.context() as patch:
        import tempfile, pathlib
        patch.setattr(narrator.vtw, "night", lambda state, sheet: nights.append((state["name"], real(state, sheet))) or nights[-1][1])

        def change(label, messages, schema, got, standing_at):
            if label.startswith("narrator.judge"):
                others = [who for who, place in standing_at.items() if place == "The Dock" and who != many]
                got["exchanges"] = [{"participants": [others[0], many], "place": "The Dock", "focus": "each other", "why": "one turns"}] if others else []
            return got
        _, _, result = evening(pathlib.Path(tempfile.mkdtemp()), patch, True, change=change)
    name = result["residents"][many]["name"]
    told = [text for who, text in nights if who == name]
    assert told and all("## The opening" in text and "What was written then" in text and "What you" not in text and "Return JSON" not in text for text in told)


@pytest.mark.parametrize("acts", [True, False])
def test_a_body_that_gathers_is_told_in_parts_and_never_as_you(tmp_path, monkeypatch, acts):
    """Whether it is the one who tried something, or the one who meets it."""
    _, characters = night.load_characters()
    one, many = pages(characters)[0], next(who for who in characters if context._gathers(characters[who]))
    pair = [many, one] if acts else [one, many]
    monkeypatch.setattr(narrator, "_judge_exchange_group", lambda request, state: (request["participants"], None))   # wherever the evening has put them
    _, prompts, result, _ = lively(tmp_path, monkeypatch, "goes differently", beats=3, pair=pair)
    name, other = (context.display_name(result["residents"][who]["name"]) for who in (many, one))
    first, second = prompts["narrator.exchange.ex1.b1"], prompts["narrator.exchange.ex1.b2"]
    meets_it, turns_to_it = (second, first) if acts else (first, second)
    assert f"all those parts belong to {name}'s body" in meets_it and f"in it mean {name}." not in meets_it
    assert f'"you" and "I" in it mean {other}.' in turns_to_it
    box = next(line for line in first.splitlines() if line.startswith("- `what_came_of_it`"))
    assert (f"in third person about the part of {name}" in box and '"you"' not in box) if acts else f'told to {other} as "you"' in box
    if acts:   # and it hears of it before its own next page, under its own label
        came = "WHAT_CAME_OF_IT(narrator.exchange.ex1.b1)."
        assert f"**What came of the last movement:** {came}" in prompts[f"{many}.exchange.ex1.b2.writer"]


@pytest.mark.parametrize("in_round, shown, asked", [("1", "deed", False), ("2", "deed", True), ("2", "event", True), ("2", "nothing", False)])
def test_a_first_gesture_leaves_out_what_the_listener_had_already_done(tmp_path, monkeypatch, in_round, shown, asked):
    """The page that opens a meeting may live the listener's last moment over again, once there is one it was shown."""
    def seen(got):
        for outcome in got["outcomes"]:
            outcome["visible_activity"] = "SOMETHING VISIBLE." if shown == "deed" else ""
        got["room_events"] = [{"place": "The Dock", "event": "A WET SPLUT."}] if shown == "event" else []
    met, prompts, _, _ = lively(tmp_path, monkeypatch, "works", beats=3, in_round=in_round, seen=seen)
    assert met["round"] == in_round
    first, second = prompts["narrator.exchange.ex1.b1"], prompts["narrator.exchange.ex1.b2"]
    line = "Any shape, sound or spray in "
    assert (line in first) == asked and ("- `already_over`" in first) == asked and ("in `already_over` wholly out" in first) == asked
    assert "is answering is" not in first and "living that last moment over again" not in first   # nobody knows what it answers
    assert line in second and "is answering is" in second and "- `already_over`" in second


# ---- journals, arrivals and how things come ----

def test_every_journal_has_a_director_and_is_written_whole(tmp_path, monkeypatch):
    def change(label, messages, schema, got, standing_at):
        return f"PAGE BY {label}." if label.endswith(".journal.writer") else got
    characters, calls, result = evening(tmp_path, monkeypatch, True, change=change)
    said = {label: messages for label, messages, _ in calls}
    kept = [json.loads(line) for line in (tmp_path / "out" / "memory-records.jsonl").read_text(encoding="utf-8").splitlines()]
    for who in characters:
        director, writer, rest = (said[f"{who}.journal.{step}"] for step in ("director", "writer", "small"))
        assert "is about to write their private journal entry: their own reflection" in director[-1]["content"]
        assert "looking back over the evening that has just settled" in director[-1]["content"] and "decide what to do" not in director[-1]["content"]
        assert "# Write the moment" not in writer[-1]["content"] and "journal" in writer[-1]["content"].rpartition("# Write ")[2]
        assert rest[-2] == {"role": "assistant", "content": f"PAGE BY {who}.journal.writer."}   # with what it wrote in front of it
        assert "`thoughts_on_others`" in rest[-1]["content"] and "`entry`" not in rest[-1]["content"]
        assert ("`deep_signal`" in rest[-1]["content"]) == (who == "anglerfish")
        journal = result["residents"][who]["journal"]
        assert journal["entry"] == f"PAGE BY {who}.journal.writer." and journal["what_lingers"] and journal["thoughts_on_others"]
        assert [m["text"] for m in kept if m["kind"] == "journal" and m["perspective"] == who] == [journal["entry"]]
        assert f"{who}.journal" not in said


def test_a_journal_that_comes_back_empty_is_asked_for_as_it_used_to_be(tmp_path, monkeypatch):
    change = lambda label, messages, schema, got, at: "" if ".journal.writer" in label else got
    characters, calls, result = evening(tmp_path, monkeypatch, True, change=change)
    for who in characters:
        assert [label for label, _, _ in calls if label.startswith(f"{who}.journal")][-1] == f"{who}.journal"
        assert result["residents"][who]["journal"]["entry"]


def test_how_a_thing_comes_reaches_the_director_and_only_a_sudden_one_is_written_fast(tmp_path, monkeypatch):
    fast, slow = {"how_it_unfolds": "ALL AT ONCE.", "hits_all_at_once": "yes"}, {"how_it_unfolds": "IT DRIFTS IN.", "hits_all_at_once": "no"}
    real = existing.first_contact_stub

    def told(messages):
        got = real(messages)
        for row in got["parsed"]["translations"]:
            row.update(slow if row["resident"] in ("axolotl", "inkblob") else fast)
        return got
    monkeypatch.setattr(existing, "first_contact_stub", told)
    catch = narrator.vdice.Dice.catch

    def caught(self, who, **about):
        roll = catch(self, who, **about)
        roll.outcome = "edge" if who == "octopus" else "full"
        return roll
    monkeypatch.setattr(narrator.vdice.Dice, "catch", caught)
    _, calls, result = evening(tmp_path, monkeypatch, True)
    asked = [m[-1]["content"] for label, m, _ in calls if label.startswith("narrator.first_contact.r") and not label.endswith(".closer")]
    assert asked and all("`how_it_unfolds`" in text and "`hits_all_at_once`" in text for text in asked)
    prompts, seen = {label: m[-1]["content"] for label, m, _ in calls}, set()
    for number, log in enumerate(result["rounds"], 1):
        for who, notices in log["notices"].items():
            if not notices:
                continue
            quick = who not in ("axolotl", "inkblob") and any(n["caught"] == "full" for n in notices)
            director, writer = (prompts[f"{who}.round{number}.{step}"] for step in ("director", "writer"))
            assert "**How it unfolds:**" in director and "**How it unfolds:**" not in writer
            assert "to guide the pace of the page" in director and ("Show {name} how their writing can carry that process".format(name=context.display_name(result["residents"][who]["name"])) in director) == quick, (who, number)
            assert (narrator.vtw.LABELS["phrases"]["fast"] in writer or narrator.vtw.LABELS["gathers"]["phrases"]["fast"] in writer) == quick
            seen.add(quick)
    assert seen == {True, False}


def writing_name(result, who):
    return context.display_name(result["residents"][who]["name"])


def test_a_description_that_names_somewhere_unfound_is_left_out():
    line = "A small ring of mossy flagstones tucked behind the house between the porch, the glasshouse, the toolshed, and the trees."
    others = ["The Porch", "The Overgrown Glasshouse", "The Toolshed", "The Dock"]
    assert world_places.names_nowhere_new(line, others, others) == line
    assert world_places.names_nowhere_new(line, others, ["The Porch", "The Toolshed"]) == ""
    assert world_places.names_nowhere_new("Weathered planks over the lake.", others, []) == "Weathered planks over the lake."


def test_the_director_is_told_of_a_place_a_creature_has_just_come_into(tmp_path, monkeypatch):
    """Whether its own map already had it, and its own picture of the rest. One that stayed where the evening found it has not arrived."""
    characters, calls, result = evening(tmp_path, monkeypatch, True)
    seen = set()
    for who, sheet in characters.items():
        director, writer = (next(m[-1]["content"] for label, m, _ in calls if label == f"{who}.round1.{step}") for step in ("director", "writer"))
        info, known = result["residents"][who], context.resident_map.names(sheet)
        place = info["opening_resolved_place"]
        kind = "first" if "This is the first time" in director else "back" if "has just arrived at" in director else "stayed"
        seen.add(kind)
        assert kind == ("stayed" if known == [place] else "back" if place in known else "first"), who
        described = "This is the canonical description of the place" in director or f"This is {writing_name(result, who)}'s impression of this place" in director
        assert "own map of the world" not in director and not (described and kind == "stayed")
        if kind == "back":
            assert "This is episode 1 and readers have not been introduced to this place through" in director
        question = next(q["in_page"] for q in sheet["questions"]["arrival"] if q.get("in_page"))
        assert (question in writer) == (kind != "stayed")
        if kind == "first":   # it has no name for it, so nobody gives it one
            assert "has visited this place." in director and place not in director.partition("# How this episode begins")[2]
    assert seen == {"first", "back", "stayed"}


def test_the_storyteller_has_an_openings_notes_and_not_the_names_of_their_boxes(tmp_path, monkeypatch):
    _, _, result = evening(tmp_path, monkeypatch, True)
    info = result["residents"]["cat"]
    saved = {"episode": 1, "resident": "cat", "name": info["name"], "transcript": info["resident_episode_transcript"], "record": result, "journal": info["journal"], "views": [], "rolls": None}
    meant = storyteller.timeline(saved)["meant"]
    assert meant["ep1-open"]["notes"] and not {"how_they_feel", "writing_guidance"} & set(meant["ep1-open"]["notes"])


def test_what_limbs_are_doing_is_told_by_the_page_and_not_a_second_time(tmp_path, monkeypatch):
    characters, calls, result = evening(tmp_path, monkeypatch, True)
    arms = [(label.removesuffix(".arms"), got) for label, _, got in calls if label.endswith(".arms")]
    assert arms
    label = narrator.vtw.LABELS["now"]["written"]
    for turn, _ in arms:
        page = next(m[-1]["content"] for name, m, _ in calls if name == f"{turn}.writer")
        assert label + "\n\nPart answer 1." in page
        assert label.replace(":**", "**") in page.partition("They are not aware of anything under")[2].partition("\n")[0]
    who = arms[0][0].partition(".")[0]
    info = result["residents"][who]
    line = storyteller.timeline({"episode": 1, "resident": who, "name": info["name"], "transcript": info["resident_episode_transcript"], "record": result, "journal": None, "views": [], "rolls": None})
    assert not [x for x in line["items"] if "Part answer" in x["text"]] and [x for x in line["background"] if "Part answer" in str(x["value"])]


def test_a_gesture_with_no_visible_cause_is_kept_for_the_worlds_record_alone(tmp_path, monkeypatch):
    """A page is private, so the Narrator is asked for the act itself, in a box that no creature is shown."""
    def change(label, messages, schema, got, standing_at):
        if label.startswith("narrator.judge"):
            places = {}
            for who, place in standing_at.items():
                places.setdefault(place, []).append(who)
            place, together = next((p, g) for p, g in places.items() if len(g) > 1)
            got["exchanges"] = [{**got["exchanges"][0], "participants": together[:2], "place": place}]
        if "the_plain_main_thing" in schema.get("properties", {}) if schema else False:
            got["the_plain_main_thing"] = "WAVES HELLO"
        return got
    monkeypatch.setattr(narrator.vmis, "choose", lambda dice, roll, characters, speaker, listener, earlier, answered=False: roll and {
        "mechanic": "effect_without_a_cause", "speaker": speaker, "listener": listener, "sure_it_landed": False})
    characters, calls, result = evening(tmp_path, monkeypatch, True, change=change)
    kept = [b["misread"] for log in result["rounds"] for ex in log["exchanges"] for b in ex["beats"] if b.get("misread")]
    assert kept and all(m["what_was_held_back"] == "WAVES HELLO" for m in kept)
    assert not [label for label, messages, _ in calls if not label.startswith("narrator.") and "WAVES HELLO" in json.dumps(messages)]
    world = chronicler.build_world_chronicler_slice(result, {"happenings": []}, {who: {"name": result["residents"][who]["name"]} for who in characters}, {"The Dock"}, {})
    assert "WAVES HELLO (what reached" in json.dumps(world["round_summaries"], ensure_ascii=False)


@pytest.mark.parametrize("step", [".director", ".writer", ".small"])
def test_an_evening_goes_on_when_every_reply_of_one_kind_is_unreadable(tmp_path, monkeypatch, step):
    """Through the real caller, which stops an evening over a reply it does not know how to go on from."""
    monkeypatch.setattr(narrator.vc, "call_ollama", lambda *args, **kwargs: {"message": {"content": "" if step == ".writer" else "not json"}})
    real = narrator._default_ollama_caller("model", 1024, 0.8, False)

    def change(label, messages, schema, got, standing_at):
        return real(label, messages, schema)["parsed"] if label.removesuffix(".again").endswith(step) else got
    characters, _, result = evening(tmp_path, monkeypatch, True, change=change)
    assert all(result["residents"][who]["journal"]["entry"] for who in characters)


def test_the_directors_notes_are_not_kept_as_something_that_happened(tmp_path, monkeypatch):
    note = "NOBODY SAID THIS OUTSIDE THE NOTES"

    def change(label, messages, schema, got, standing_at):
        return {**got, "how_they_feel": note, "what_drives_them": note, "writing_guidance": [note] * 10} if label.endswith(".director") else got
    characters, calls, result = evening(tmp_path, monkeypatch, True, change=change)
    for who in characters:
        turns = result["residents"][who]["resident_episode_transcript"]
        assert {"opening", "round", "journal"} <= {t["kind"] for t in turns}
        assert any(note in m[-1]["content"] for label, m, _ in calls if label == f"{who}.journal.writer")   # it did have them
        assert sum("input" in t for t in turns) >= 5   # what came of a round is kept too, and was no prompt
        assert not [t["turn_id"] for t in turns if note in t.get("input", "")], who
        assert note not in chronicler._resident_episode_context({"episode": 1, "resident_episode_transcript": turns}), who


def test_a_gesture_comes_to_its_listeners_director_with_how_it_unfolds(tmp_path, monkeypatch):
    _, prompts, _, _ = lively(tmp_path, monkeypatch, "goes differently")
    unfolds = "**How it unfolds:** <how_it_unfolds>"   # as the stand-in Narrator fills every box
    answered = [label for label in prompts if ".exchange." in label and label.endswith(".director")]
    assert answered and all(unfolds in prompts[label] and "to guide the pace of the page" in prompts[label] for label in answered)
    assert all("`how_it_unfolds`: a few plain words on the pacing" in text for label, text in prompts.items() if label.startswith("narrator.exchange."))
    assert not [label for label, text in prompts.items() if "<how_it_unfolds>" in text and not label.endswith(".director")]


def asked_what_went_amiss(result, prompts, who):
    """Which turns of a creature's had its director asked what it makes of something that did not go as it meant, and which way."""
    name = context.display_name(result["residents"][who]["name"])
    asks = {kind: narrator.vtw.LABELS["amiss"][kind].format(name=name, Name=name[0].upper() + name[1:]) for kind in ("gesture", "try")}
    return {label.removeprefix(who + ".").removesuffix(".director"): kind for label, text in prompts.items() for kind, ask in asks.items()
            if label.startswith(who + ".") and label.endswith(".director") and ask in text}


@pytest.mark.parametrize("mechanic, sure, when", [("details_without_the_whole", False, "now"), ("details_without_the_whole", True, None), ("busy_so_it_is_missed", False, "next round"), (None, False, None)])
def test_one_whose_gesture_went_astray_is_asked_what_it_makes_of_the_answer(tmp_path, monkeypatch, mechanic, sure, when):
    met, prompts, result, _ = lively(tmp_path, monkeypatch, "works", mechanic, sure=sure, in_round="1")
    speaker, listener = met["pair"]
    # One who was too busy never answers, so there is only the next turn to wonder on.
    assert asked_what_went_amiss(result, prompts, speaker) == {None: {}, "now": {"exchange.ex1.b2": "gesture"}, "next round": {"round2": "gesture"}}[when]
    assert not asked_what_went_amiss(result, prompts, listener)
    # Nobody but its own director is asked, and the asking never says what the other took it for.
    assert not [label for label in prompts if not label.endswith(".director") and any(ask.partition("{")[0].strip() and ask.partition("{")[0] in prompts[label] for ask in narrator.vtw.LABELS["amiss"].values())]


@pytest.mark.parametrize("outcome, expected", [("goes differently", "try"), ("critical failure", "try"), ("partway, or at a price", None), ("works", None)])
def test_one_whose_try_went_wrong_is_asked_about_it_once_when_it_hears(tmp_path, monkeypatch, outcome, expected):
    met, prompts, result, _ = lively(tmp_path, monkeypatch, outcome)
    assert asked_what_went_amiss(result, prompts, met["pair"][0]) == ({"exchange.ex1.b2": expected} if expected else {})


def test_a_try_that_went_wrong_with_nobody_to_meet_is_asked_about_next_round(tmp_path, monkeypatch):
    tried = {}

    def change(label, messages, schema, got, standing_at):
        got = ordinary(label, messages, schema, got, standing_at)
        if label.startswith("narrator.judge"):
            got["exchanges"], got["action_judgments"] = [], []
            if not tried:
                tried.update(who=sorted(standing_at)[0], round=int(label.rpartition(".r")[2]))
                got["action_judgments"] = [{"resident": tried["who"], "what": "hooking the loose rope", "needs_roll": True, "stat": "body", "difficulty": "easy",
                                            "applies": [], "toward": None, "reason": "it is wet"}]
        return got
    monkeypatch.setattr(narrator.vdice.Dice, "attempt", lambda self, who, stat, difficulty, *, what="", **options: narrator.vdice.Roll(
        kind="attempting", who=who, stat=stat, natural=3, total=3, target=10, outcome="goes differently", inputs={"what": what}))
    _, calls, result = evening(tmp_path, monkeypatch, True, change=change)
    prompts = {label: messages[-1]["content"] for label, messages, _ in calls}
    assert asked_what_went_amiss(result, prompts, tried["who"]) == {f"round{tried['round'] + 1}": "try"}


def test_a_newcomer_always_has_something_of_the_place_to_stand_on():
    others = ["The Porch", "The Dock"]
    whole = "Set back from the porch. Damp planks creak; moss grows thick. A lamp swings."
    assert world_places.for_a_newcomer(whole, others, []) == ["Set back from the porch.", "Damp planks creak", "moss grows thick", "A lamp swings"]
    assert world_places.for_a_newcomer(whole, others, others) == ["Set back from the porch.", "Damp planks creak", "moss grows thick", "A lamp swings"]
    assert world_places.for_a_newcomer("Set back from the porch. Near the dock.", others, []) == ["Set back from the porch."]


def test_among_three_nobody_is_asked_about_an_answer_that_was_not_to_them(tmp_path, monkeypatch):
    _, characters = night.load_characters()
    three = pages(characters)[:3]
    monkeypatch.setattr(narrator, "_judge_exchange_group", lambda request, state: (request["participants"], None))   # wherever the evening has put them
    _, prompts, result, _ = lively(tmp_path, monkeypatch, "works", "details_without_the_whole", pair=three, in_round="1")
    assert f"{three[0]}.exchange.ex1.b3.director" in prompts   # the third one turned to it, who had missed nothing
    assert asked_what_went_amiss(result, prompts, three[0]) == {"round2": "gesture"}


def test_a_gesture_with_no_visible_cause_unfolds_without_a_name(tmp_path, monkeypatch):
    met, prompts, result, _ = lively(tmp_path, monkeypatch, "works", "effect_without_a_cause")
    who = context.display_name(result["residents"][met["pair"][0]]["name"])
    first, second = (next(line for line in prompts[f"narrator.exchange.ex1.b{n}"].splitlines() if line.startswith("- `how_it_unfolds`")) for n in (1, 2))
    assert who not in first and "naming nobody else" in first
    assert "naming nobody else" not in second

"""Briefs 33 and 34: whatever a resident sent that cannot be used in the ordinary way is what it does, and the
Narrator tells what comes of it. Model calls are stubbed."""
import copy
import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import config  # noqa: E402
import venus_chronicler as chronicler  # noqa: E402
import venus_context as vctx  # noqa: E402
import venus_narrator as vnarr  # noqa: E402
import venus_navigation as navigation  # noqa: E402
import venus_resident_map as resident_map  # noqa: E402
import venus_taken_up as tu  # noqa: E402

DIVINATION = {"sky_and_weather": "Mist over the water.", "venus_message": "", "happenings": []}
NOWHERE_WORDS = "toward the hum behind the rain"
LABEL = vctx.load_block_text()["taken_up"]


def fill(key, **values):
    return vctx.block_text_line(f"taken_up.{key}", **values)


def _standin():
    paths = config.story_paths()
    _, characters = vctx.load_characters(paths["worldbuilding"])
    seed = (paths["worldbuilding"] / "seed.md").read_text(encoding="utf-8")
    return paths, characters, vctx.seed_places_list(seed)


def _enums(schema):
    """Every enum list in a schema, with the path to it."""
    def walk(node, path):
        if isinstance(node, dict):
            if isinstance(node.get("enum"), list):
                yield ".".join(path), node["enum"]
            for key, value in node.items():
                if key != "enum":
                    yield from walk(value, (*path, str(key)))
        elif isinstance(node, list):
            for i, value in enumerate(node):
                yield from walk(value, (*path, str(i)))
    return list(walk(schema, ()))


LIVED = "You come to where the boards smell of rain."
SOMEWHERE = "a fold in the evening"
MYSTERY = "There is one step more on the porch than there was."


def gone(place=tu.SOMEWHERE_ELSE, lived=LIVED, somewhere=SOMEWHERE, mystery=MYSTERY):
    off = place == tu.SOMEWHERE_ELSE
    return {"what_they_are_doing": "Going.", "what_comes_of_it": lived, "place": place,
            "somewhere": somewhere if off else None, "open_mystery": mystery if off else None}


def night(tmp_path, monkeypatch, *, residents=("octopus",), openings=None, rounds=None, resolve_place=None,
          rounds_played=3, ledger=None, navigate=None, judge=None, take=None, sent=None, episode=2, divination=DIVINATION):
    """A whole stubbed night. `rounds[resident][n-1]` is its round-n reply. The navigation call finds a
    listed place named in full, and otherwise nothing; `navigate(label, data)` may answer first."""
    monkeypatch.setattr(vnarr.config, "memory_settings", lambda: {"mode": "recent", "recent_count": 3})
    monkeypatch.setattr(vnarr, "roll_supporting_cast", lambda *a, **k: ({}, []))
    story = tmp_path / "story"
    (story / "memories").mkdir(parents=True)
    (story / "state").mkdir(parents=True)
    state = chronicler.default_ledger()
    state["residents"] = {r: {"last_physical_place": "The Study"} for r in residents}
    state.update(ledger or {})
    (story / "state" / "ledger.json").write_text(json.dumps(state), encoding="utf-8")
    calls, prompts, schemas = [], {}, {}

    def caller(label, messages, schema):
        calls.append(label)
        text = "\n".join(m["content"] for m in messages)
        # A resident's earlier turns stay in its conversation; what a call newly says is its last message.
        prompts[label], schemas[label] = messages[-1]["content"], schema
        who, _, stage = label.partition(".")
        if label.startswith("continuity_check."):
            reply = {"candidates": []}
        elif label.startswith("narrator.navigation."):
            data = json.loads(messages[1]["content"].split("\n\n", 1)[1])
            reply = navigate(label, data) if navigate else None
            if reply is None:
                listed = schema["properties"]["fitting_places"]["items"]["enum"]
                found = [data["where_i_go"]] if data["where_i_go"] in listed else []  # an empty list is an answer
                reply = {"pull": "That way.", "fitting_places": found, "reason": "It fits."}
            if reply == "unreadable":
                return {"parsed": None, "raw": {}, "seconds": 0}
        elif label.startswith("narrator.taken_up."):
            data = json.loads(messages[1]["content"].split("\n\n", 1)[1])
            reply = take(label, data) if take else gone()
        elif sent is not None and label in sent:
            if isinstance(sent[label], str):
                return {"parsed": None, "raw": {"message": {"content": sent[label]}}, "seconds": 0}
            reply = sent[label]
        elif stage == "opening":
            reply = {"where_i_go": (openings or {}).get(who, "The Study"), "my_opening": "I set out.", "parting_gesture": None}
        elif stage.startswith("round"):
            given = (rounds or {}).get(who, [])
            n = int(stage.removeprefix("round"))
            reply = {"notices": [], "what_i_do": "I go on.", "move_to": None, "meanwhile": "Easy.",
                     **(given[n - 1] if n <= len(given) else {})}
        elif label.startswith("narrator.judge"):
            reply = {"action_judgments": [{"resident": r, "needs_roll": False, "stat": None, "difficulty": None,
                                           "applies": [], "toward": None, "what": "going"} for r in residents],
                     "holding_checks": [], "exchanges": [], "contests": [], "keen_on": []}
            if judge:
                reply.update(judge(int(label.rsplit("r", 1)[1])) or {})
        elif label.startswith("narrator.resolve"):
            rnd = int(re.match(r"narrator\.resolve\.r(\d+)", label).group(1))
            outcomes = []
            for r in residents:
                here = re.search(rf"\*\*`{r}`\*\* at \*\*([^*]+)\*\*", text).group(1)
                step = re.findall(rf"\*\*`{r}`\*\* at.*?(?=\n- \*\*`|\Z)", text, re.S)
                target = next(iter(re.findall(r"this round's step (?:reaches|arrives at) ([^)]+)\)", "".join(step))), None)
                place = resolve_place(r, rnd, here, target) if resolve_place else target or here
                outcomes.append({"resident": r, "new_place": place, "outcome": f"SCENE {r} {rnd}.", "holding_reaction": None,
                                 "visible_activity": f"Seen {r} {rnd}.", "conditions_add": [], "conditions_clear": []})
            reply = {"outcomes": outcomes, "happening_updates": [], "room_events": [], "scene_summary": "Quiet.",
                     "episode_settled": True, "settled_reason": "Quiet."}
        elif stage == "journal":
            reply = {"entry": "Quiet.", "thoughts_on_others": [], "what_lingers": "Quiet.", "deep_signal": None}
        else:
            reply = {"what_they_did": "A slow wave.", "how_it_landed": "Softly.", "triggers_holding": False,
                     "holding_touched": None, "how_i_read_it": "Kindly.", "what_i_do": "I wave.", "pulling_away": True}
        return {"parsed": copy.deepcopy(reply), "raw": {}, "seconds": 0}

    ep = vnarr.run_episode(divination=divination, source_label="test", episode_num=episode, seed=7,
                           residents_override=list(residents), min_rounds=rounds_played, max_rounds=rounds_played,
                           story_dir=story, out_dir=tmp_path / "ep", no_embed=True, caller=caller, verbose=False)
    return ep, calls, prompts, schemas


def told(prompts, line):
    return sorted(label for label, text in prompts.items() if line in text)


def note(ep, lived=LIVED, who="octopus"):
    return fill("narrator_note", name=ep["residents"][who]["name"], what_comes_of_it=lived)


def end(ep, n=1, who="octopus"):
    return ep["rounds"][n - 1]["movements"][who]["ended_at"]


def test_strange_words_at_the_opening_take_them_off_the_map_and_back(tmp_path, monkeypatch):
    asked = []
    rounds = {"octopus": [{}, {"move_to": "The Deep"}, {}]}
    ep, calls, prompts, schemas = night(tmp_path, monkeypatch, openings={"octopus": NOWHERE_WORDS}, rounds=rounds,
                                        take=lambda label, data: asked.append((label, data)) or gone())
    [(label, data)] = asked
    assert label == "narrator.taken_up.opening.octopus" and data["what_they_sent"]["where_i_go"] == NOWHERE_WORDS
    assert calls.count("narrator.navigation.opening.octopus") == 1  # an empty list is an answer, not asked again
    who = ep["residents"]["octopus"]
    assert who["opening_resolved_place"] == tu.SOMEWHERE_ELSE and end(ep) == tu.SOMEWHERE_ELSE
    # Told once each; where they are stays in the Narrator's own phrase until they leave.
    assert told(prompts, fill("resident_note", what_comes_of_it=LIVED)) == ["octopus.round1"]
    assert told(prompts, note(ep)) == ["narrator.judge.r1", "narrator.resolve.r1"]
    assert SOMEWHERE in prompts["octopus.round1"] and SOMEWHERE in prompts["octopus.round2"] and SOMEWHERE not in prompts["octopus.round3"]
    assert "somewhere_else" not in prompts["octopus.round1"]
    assert f"somewhere_else ({SOMEWHERE})" in prompts["narrator.judge.r2"]
    # Back onto the lakeside in one step, however far.
    move = ep["rounds"][1]["movements"]["octopus"]
    assert move["kind"] == "step" and end(ep, 2) == "The Deep" and who["journey"] is None
    # Offered only as somewhere to be, only while someone is there.
    for name, schema in schemas.items():
        offered = [path for path, enum in _enums(schema) if tu.SOMEWHERE_ELSE in enum]
        if name.startswith("narrator.taken_up."):
            continue
        assert offered == (["properties.outcomes.items.properties.new_place"] if name in ("narrator.resolve.r1", "narrator.resolve.r2") else []), name
    saved = json.loads((tmp_path / "ep" / "episode.json").read_text(encoding="utf-8"))
    assert saved["taken_up"] == ep["taken_up"] and ep["taken_up"][0]["open_mystery"] == MYSTERY
    assert "**Taken up by the Narrator:** 1 (octopus, opening: somewhere_else, left a mystery open)" in (
        tmp_path / "ep" / "EPISODE-TRANSCRIPT.md").read_text(encoding="utf-8")


def test_a_strange_move_happens_at_once_and_nobody_else_is_there(tmp_path, monkeypatch):
    ep, _, prompts, _ = night(tmp_path, monkeypatch, residents=("octopus", "cat"),
                              rounds={r: [{"move_to": NOWHERE_WORDS}, {}, {}] for r in ("octopus", "cat")})
    assert end(ep) == end(ep, who="cat") == tu.SOMEWHERE_ELSE
    assert "Seen cat 1." not in prompts["octopus.round2"] and vctx.load_block_text()["round"]["nobody"] in prompts["octopus.round2"]
    assert note(ep) in prompts["narrator.judge.r1"] and note(ep) in prompts["narrator.resolve.r1"]
    assert "SCENE octopus 1." in prompts["octopus.round2"]  # Resolve's outcome tells it, so it is not told twice
    assert LIVED not in prompts["octopus.round2"]


def test_a_plain_answer_leaves_them_on_the_map_one_step_away_at_most(tmp_path, monkeypatch):
    asked = []
    ep, _, _, _ = night(tmp_path, monkeypatch, rounds={"octopus": [{"move_to": NOWHERE_WORDS}, {}, {}]},
                        take=lambda label, data: asked.append(data) or gone("The Porch"))
    assert end(ep) == "The Porch" and ep["taken_up"][0]["open_mystery"] is None
    offered = {c["place"] for c in asked[0]["reachable_places"]}
    assert "The Porch" in offered and "The Deep" not in offered


def test_a_way_no_body_can_take_is_taken_up(tmp_path, monkeypatch):
    monkeypatch.setattr(vnarr.journeys, "body_allows", lambda character, places: (lambda place: place != "The Porch"))
    asked = []
    ep, _, _, _ = night(tmp_path, monkeypatch, rounds={"octopus": [{"move_to": "The Deep"}, {}, {}]},
                        take=lambda label, data: asked.append(data) or gone("The Study"))
    assert asked[0]["earlier_readings"][0]["place"] == "The Deep" and end(ep) == "The Study"
    assert not {"The Porch", "The Deep"} & {c["place"] for c in asked[0]["reachable_places"]}


@pytest.mark.parametrize("place", ["The Porch", "The Study", tu.SOMEWHERE_ELSE])
def test_a_step_that_twice_did_not_land_is_taken_up(tmp_path, monkeypatch, place):
    ep, calls, prompts, _ = night(tmp_path, monkeypatch, rounds={"octopus": [{"move_to": "The Porch"}, {}, {}]},
                                  resolve_place=lambda r, rnd, here, target: here, take=lambda label, data: gone(place))
    assert "narrator.resolve.r1.missed_move.octopus" in calls and "narrator.taken_up.step1.octopus" in calls
    assert end(ep) == place
    assert LIVED in prompts["octopus.round2"] and "SCENE octopus 1." not in prompts["octopus.round2"]


@pytest.mark.parametrize("sent", ['{"notices": [], "what_i_do": "I reach for the', {"notices": [], "what_i_do": " ", "move_to": None}])
def test_a_broken_or_empty_round_reply_is_what_they_do(tmp_path, monkeypatch, sent):
    asked = []
    ep, calls, prompts, _ = night(tmp_path, monkeypatch, sent={"octopus.round1": sent},
                                  take=lambda label, data: asked.append(data) or gone("The Study"))
    assert asked[0]["what_they_sent"] == sent
    assert note(ep) in prompts["narrator.judge.r1"] and note(ep) in prompts["narrator.resolve.r1"]
    assert "octopus.journal" in calls and not any("navigation.round1" in c for c in calls)


def test_a_broken_opening_is_taken_up(tmp_path, monkeypatch):
    ep, _, prompts, _ = night(tmp_path, monkeypatch, sent={"octopus.opening": '{"where_i_go": '}, take=lambda label, data: gone("The Study"))
    assert ep["residents"]["octopus"]["opening_resolved_place"] == "The Study" and LIVED in prompts["octopus.round1"]


def test_a_broken_exchange_reply_closes_the_moment(tmp_path, monkeypatch):
    def judge(rnd):
        return {"exchanges": [{"participants": ["octopus", "cat"], "place": "The Study", "why": "they meet", "focus": "the lamp"}]} if rnd == 1 else None
    class Broken(dict):
        def __contains__(self, label): return label.startswith("cat.exchange.")
        def __getitem__(self, label): return '{"how_i_read_it": "Hm'
    ep, calls, prompts, _ = night(tmp_path, monkeypatch, residents=("octopus", "cat"), judge=judge, sent=Broken(),
                                  take=lambda label, data: gone("The Study"))
    assert len([c for c in calls if ".exchange." in c and c.startswith("cat.")]) == 1
    assert note(ep, who="cat") in prompts["narrator.resolve.r1"] and note(ep, who="cat") not in prompts["narrator.judge.r1"]
    assert LIVED not in prompts["octopus.round2"]


@pytest.mark.parametrize("bad", ["not a reply", gone("Atlantis"), gone(lived=" "), gone(somewhere=None)])
def test_a_reply_that_twice_cannot_be_used_leaves_them_where_they_were(tmp_path, monkeypatch, bad):
    ep, calls, prompts, _ = night(tmp_path, monkeypatch, rounds={"octopus": [{"move_to": NOWHERE_WORDS}, {}, {}]}, take=lambda label, data: bad)
    [t] = ep["taken_up"]
    assert calls.count("narrator.taken_up.round1.octopus") == 2 and t["unusable"] and t["first_try"]["issue"]
    assert end(ep) == "The Study" and t["open_mystery"] is None
    # They tried, and nothing happened: the round is told from there.
    assert note(ep, lived=fill("nothing_happened")) in prompts["narrator.judge.r1"]
    assert note(ep, lived=fill("nothing_happened")) in prompts["narrator.resolve.r1"]


def test_a_broken_reply_is_asked_for_again_first(monkeypatch):
    replies = iter(["{broken", '{"what_i_do": "I go on."}'])
    monkeypatch.setattr(vnarr.vc, "call_ollama", lambda *a, **k: {"message": {"content": next(replies)}})
    assert vnarr._default_ollama_caller("m", 1, 0.5, False)("cat.round1", [], {})["parsed"] == {"what_i_do": "I go on."}


def test_a_journal_that_cannot_be_read_still_stops_the_night(monkeypatch):
    monkeypatch.setattr(vnarr.vc, "call_ollama", lambda *a, **k: {"message": {"content": "{broken"}})
    call = vnarr._default_ollama_caller("m", 1, 0.5, False)
    for label in ("octopus.opening", "octopus.round2", "cat.exchange.r1-1.b1", "narrator.taken_up.round1.cat"):
        assert call(label, [], {})["parsed"] is None
    for label in ("octopus.journal", "narrator.judge.r1", "narrator.resolve.r1", "narrator.exchange.r1-1.b1"):
        with pytest.raises(RuntimeError):
            call(label, [], {})


def test_later_readers_get_the_mystery_only(tmp_path, monkeypatch):
    ep, _, _, _ = night(tmp_path, monkeypatch, openings={"octopus": "SEALED " + NOWHERE_WORDS})
    paths, _, _ = _standin()
    cast = vctx.extract_cast_entries((paths["worldbuilding"] / "seed.md").read_text(encoding="utf-8"))
    world = chronicler.build_world_chronicler_slice(ep, DIVINATION, cast, set(), chronicler.default_ledger())
    assert "SEALED" not in json.dumps(world) and LIVED not in json.dumps(world)
    text = vctx._gen_chronicler_world_episode(
        {"chronicler_data": world, "block_text": vctx.load_block_text(), "block_text_used": set(), "withheld": [],
         "places_toml": {}, "prompts_dir": vctx.PROMPTS, "perspective_mode": "situated_knowledge"})[0]
    assert LABEL["world_heading"] in text and fill("world_note", name=ep["residents"]["octopus"]["name"], open_mystery=MYSTERY) in text
    # The ledger keeps it two nights for the Diviner, then lets it go.
    recent = tu.next_recent([], ep)
    assert recent == [{"episode": 2, "open_mystery": MYSTERY, "episodes_left": 2}]
    later = {"episode": 3, "taken_up": []}
    assert len(tu.next_recent(recent, later)) == 1 and tu.next_recent(tu.next_recent(recent, later), later) == []
    (tmp_path / "state").mkdir()
    (tmp_path / "state" / "ledger.json").write_text(json.dumps({"continuity_format": "stage2-v1", "recent_mysteries": recent}), encoding="utf-8")
    shown = vctx._gen_diviner_recent_mysteries({"story_dir": tmp_path, "block_text": vctx.load_block_text(), "block_text_used": set()})[0]
    assert fill("diviner_item", episode=2, open_mystery=MYSTERY) in shown


def test_the_chronicler_is_shown_where_one_thing_did_not_lead_to_the_next(tmp_path, monkeypatch):
    ep, _, _, _ = night(tmp_path, monkeypatch, openings={"octopus": "SEALED " + NOWHERE_WORDS})
    paths, _, _ = _standin()
    cast = vctx.extract_cast_entries((paths["worldbuilding"] / "seed.md").read_text(encoding="utf-8"))

    def shown():
        world = chronicler.build_world_chronicler_slice(ep, DIVINATION, cast, set(), chronicler.default_ledger())
        return vctx._gen_chronicler_world_episode(
            {"chronicler_data": world, "block_text": vctx.load_block_text(), "block_text_used": set(), "withheld": [],
             "places_toml": {}, "prompts_dir": vctx.PROMPTS, "perspective_mode": "situated_knowledge"})[0]
    first = ep["rounds"][0]
    first["happening_turn_effects"] = {"A hum": {"turn": "answers", "origin": "The Dock", "target_places": ["The Porch"], "crosses_lake": False}}
    assert LABEL["against_heading"] not in shown()   # an ordinary evening shows no such heading, so nothing asks to be filled
    seen = {"place": "The Grotto", "ordinarily": "A drip falls.", "instead": "It hung there."}
    first["resolved"]["went_against"] = [seen, {**seen, "instead": " "}, "not a row"]
    first["happening_turn_effects"]["A hum"].update(target_places=["The Deep"], crosses_lake=True)
    text = shown()
    assert text.count("On any other evening") == 2 and LABEL["against_heading"] in text
    assert fill("against_note", round=first["round"], **seen) in text
    assert fill("across_note", round=first["round"], place="The Deep", origin="The Dock", name="A hum") in text


def test_the_next_evening_remembers_where_they_were(tmp_path, monkeypatch):
    ledger = {"residents": {"octopus": {"last_physical_place": None, tu.AFTER_KEY: SOMEWHERE}}}
    _, _, prompts, _ = night(tmp_path, monkeypatch, ledger=ledger)
    assert fill("evening_after", somewhere=SOMEWHERE) in prompts["octopus.opening"]


def test_it_never_sees_where_a_lost_friend_is():
    others = [{"resident": "cat", "name": "the Cat", "place": "The Dock", "last_seen": None},
              {"resident": "inkblob", "name": "Inkblob", "place": "The Forest", "last_seen": "The Porch"}]
    rows = tu.others_seen("The Study", others)
    assert rows[0]["actual_place"] is None and rows[1]["actual_place"] == "The Forest"

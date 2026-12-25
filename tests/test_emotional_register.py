"""Plan §4.8 (emotional register), code parts: §11 narrator wording in place, S-1 comic natural 1s,
S6 mood in opening recall, S1 mood plumbing for the failed-holding line, unrequested reactions dropped."""
import copy
import json
import sys
import tomllib
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import config  # noqa: E402
import venus_context as vctx  # noqa: E402
import venus_memory as vm  # noqa: E402
import venus_narrator as vnarr  # noqa: E402
import venus_night as vn  # noqa: E402
from test_venus_narrator import first_contact_stub  # noqa: E402


# ---- §11 wording (drafts §11.1, §11.2, 1B, 2B) -------------------------------------------------

def test_resolve_prompt_carries_section_11_wording():
    prompt = vctx.assemble_context("narrator.resolve", active_residents=["cat"], divination=vn.sample_divination(),
                                   perspective_mode="multinatural",
                                   narrator_data={"residents": {}, "roll_lines": [], "happening_turns": {}}).verbatim
    assert "Stay with what the world and their own chosen action do **to** their body" in prompt
    assert "describing strictly the sudden physical jolt, rush, pressure, or sensory shock" in prompt
    assert "of their involuntary body reaction before they could choose" not in prompt
    assert "or feeling grounded strictly in what actually happened and what the resident's own reply expressed" in prompt
    assert "describing what continues to meet or act on their body and senses" in prompt
    assert "never supply a bodily reaction or feeling the resident did not express" in prompt
    assert "or prescribe how they feel" not in prompt


def test_holding_wrapper_is_1b():
    text = vctx.load_block_text()["holding"]
    # Option 1B + S1 (drafts section 12.1): the jolt, then the resident plays the impulse the mood leans toward.
    assert text["reaction"].startswith("**Something caught you before you could steady yourself:** {reaction} (This moment touched: {touched}.)")
    assert "{mood}" not in text["reaction"]   # the card just below shows the mood; its name is never given
    assert "{speaker}" in text["exchange_reaction"]


# ---- S1 plumbing: the rolled mood and the sheet's tells reach the failed-holding line -----------
def _without_sheet_tells():
    """Real sheets with any [mood_tells] removed: exercises the word-matching fallback."""
    _, chars = vctx.load_characters(vnarr.config.story_paths()["worldbuilding"])
    chars = copy.deepcopy(chars)
    for character in chars.values():
        character.pop("mood_tells", None)
    return chars


def test_mood_tells_come_from_the_sheet_as_written():
    chars = _without_sheet_tells()
    assert vctx.mood_tells(chars["cat"], "curious") == ["ears: pricking forward when curious"]
    assert vctx.mood_tells(chars["cat"], "playful") == ["eyes & whiskers: wide dilated pupils when stalking or playing"]
    assert vctx.mood_tells(chars["inkblob"], "curious")[0].startswith("learning & curiosity:")
    assert vctx.mood_tells(chars["inkblob"], "wary") == []  # "wary" never meets "ease & warmth"
    assert vctx.mood_tells(chars["cat"], "bored") == [] and vctx.mood_tells(chars["cat"], None) == []
    for character in chars.values():
        lines = [str(i) for k in ("physical_vocabulary", "form_vocabulary") for i in (character.get("body") or {}).get(k) or []]
        for tell in vctx.mood_tells(character, "calm"):
            label, _, clause = tell.partition(": ")
            assert any(line.startswith(label) and clause in line for line in lines)


@pytest.mark.parametrize("mood,expect_tell", [("curious", True), ("bored", False)])
def test_holding_line_offers_mood_and_tells_to_the_wording(monkeypatch, mood, expect_tell):
    original = vctx.load_block_text

    def with_s1_slots(prompts_dir=None):
        text = original(prompts_dir)
        text["holding"] = {**text["holding"],
                           "reaction": "JOLT {reaction} / {touched} / MOOD={mood} / TELLS={mood_tells}",
                           "mood_tell": "TELL_LINE {mood}: {tells}"}
        return text

    monkeypatch.setattr(vctx, "load_block_text", with_s1_slots)
    round_data = {"place": "The Study", "others_here": [], "notices": [], "room_events": [], "previous_outcome": "",
                  "holding_reaction": {"reaction": "A cold splash hit your flank.", "touched": "being startled"}}
    prompt = vctx.assemble_context("resident.round", resident_id="cat", mood=mood, round_data=round_data,
                                   characters_override=_without_sheet_tells()).verbatim
    tells = "ears: pricking forward when curious" if expect_tell else ""
    assert f"JOLT A cold splash hit your flank. / being startled / MOOD={mood} / TELLS={tells}" in prompt
    assert ("TELL_LINE curious: ears: pricking forward when curious" in prompt) is expect_tell


# ---- Small episode harness -----------------------------------------------------------------------

FIRST = {"first_instant": "BARE_TOUCH", "what_slips_out": "A_SLIP", "the_plain_main_thing": "THE_MAIN_THING", "what_catches_them": "ONE_PIECE"}   # boxes answered before the rest


def _run(tmp_path, monkeypatch, *, residents, judge_extra=None, outcome_reaction=None, triggers_holding=False,
         rapport_natural=None, recall_log=None, conditions_add=None, place="The Study", stays=False, below=None):
    monkeypatch.setattr(vnarr.config, "memory_settings", lambda: {"mode": "recent", "recent_count": 3})
    if rapport_natural is not None:
        original_signal = vnarr.vdice.Dice.signal

        def signal(self, *args, **kwargs):
            roll = original_signal(self, *args, **kwargs)
            roll.natural, roll.natural_1, roll.natural_20 = rapport_natural, rapport_natural == 1, False
            if rapport_natural == 1:
                roll.outcome = "critical failure"
            return roll

        monkeypatch.setattr(vnarr.vdice.Dice, "signal", signal)
    if recall_log is not None:
        original_recall = vnarr.vm.recall

        def recall(records, **kwargs):
            recall_log.append((kwargs["resident_id"], kwargs.get("query_text"), kwargs.get("query_tags")))
            return original_recall(records, **kwargs)

        monkeypatch.setattr(vnarr.vm, "recall", recall)
    story = tmp_path / "story"
    (story / "memories").mkdir(parents=True)
    (story / "state").mkdir(parents=True)
    (story / "state" / "ledger.json").write_text(json.dumps(vnarr.vchron.default_ledger()), encoding="utf-8")
    prompts: dict[str, str] = {}

    def caller(label, messages, schema):
        prompts[label] = messages[-1]["content"]
        if label.startswith("continuity_check."):
            return {"parsed": {"candidates": []}, "raw": {}, "seconds": 0}
        if label.startswith("narrator.first_contact"):
            return first_contact_stub(messages)
        if label.startswith("narrator.navigation.opening."):
            listed = schema["properties"]["fitting_places"]["items"]["enum"]
            return {"parsed": {"pull": "Here.", "fitting_places": [place if place in listed else listed[0]],
                               "reason": "Here."}, "raw": {}, "seconds": 0.1}
        if label.endswith(".opening"):
            return {"parsed": {"where_i_go": place, "my_opening": "I settle in.", "parting_gesture": None}, "raw": {}, "seconds": 0.1}
        if ".round" in label:
            n = schema["properties"]["notices"].get("minItems", 0)
            return {"parsed": {"notices": [{"notice": i + 1, "how_i_read_it": "Faint.", "why": "Ears."} for i in range(n)],
                               "what_i_do": "I wave.", "move_to": None, "meanwhile": "Here."}, "raw": {}, "seconds": 0.1}
        if label.startswith("narrator.judge"):
            res_list = schema["properties"]["action_judgments"]["items"]["properties"]["resident"]["enum"]
            parsed = {"action_judgments": [{"resident": r, "needs_roll": False, "stat": None, "difficulty": None,
                                            "applies": [], "toward": None, "what": "sitting"} for r in res_list],
                      "holding_checks": [], "exchanges": [], "contests": [], "keen_on": []}
            parsed.update(judge_extra or {})
            return {"parsed": parsed, "raw": {}, "seconds": 0.1}
        if ".lost_part." in label:
            return {"parsed": {"what_i_do": "THE_ARM_DID_THIS."}, "raw": {}, "seconds": 0.1}
        if label.startswith("narrator.from_below."):
            return {"parsed": below, "raw": {}, "seconds": 0.1}
        if label.endswith(".mystery"):
            return {"parsed": {"what_i_know": "A_TRUE_THING."}, "raw": {}, "seconds": 0.1}
        if label.endswith(".first"):
            return {"parsed": {"my_body_did": "DID_IT_FIRST"}, "raw": {}, "seconds": 0.1}
        if label.startswith("narrator.exchange"):
            return {"parsed": {**{k: v for k, v in FIRST.items() if k in schema["properties"]}, "what_they_did": "A wet flop.", "how_it_landed": "Clumsy.",
                               "triggers_holding": triggers_holding, "holding_touched": "a sudden gesture"}, "raw": {}, "seconds": 0.1}
        if ".exchange." in label:
            means = {k: v["enum"][-1] for k, v in schema["properties"].items() if k == "what_i_mean_by_it"}   # always the last answer
            means.update({k: True for k in ("i_let_them_have_it",) if k in schema["properties"]})
            return {"parsed": {"how_i_read_it": "Odd.", "what_i_do": "I blink.", "pulling_away": not stays, **means}, "raw": {}, "seconds": 0.1}
        if label.startswith("narrator.resolve"):
            res_list = schema["properties"]["outcomes"]["items"]["properties"]["resident"]["enum"]
            return {"parsed": {"resident_happening_views": [], "outcomes": [
                {"resident": r, "new_place": place, "outcome": "Quiet.",
                 "holding_reaction": (outcome_reaction or {}).get(r),
                 "visible_activity": "Sitting.", "conditions_add": list((conditions_add or {}).get(r, [])),
                 "conditions_clear": []} for r in res_list],
                "happening_updates": [], "room_events": [], "scene_summary": "Quiet.", "episode_settled": True,
                "settled_reason": "Quiet."}, "raw": {}, "seconds": 0.1}
        if label.endswith(".journal"):
            return {"parsed": {"entry": "Quiet.", "thoughts_on_others": [], "what_lingers": "Quiet."}, "raw": {}, "seconds": 0.1}
        raise AssertionError(f"Unexpected caller label: {label}")

    out_dir = tmp_path / "ep"
    ep = vnarr.run_episode(divination=vn.sample_divination(), source_label="sample", episode_num=2, seed=7,
                           residents_override=residents, min_rounds=1, max_rounds=1,
                           no_embed=True, caller=caller, out_dir=out_dir, story_dir=story, verbose=False)
    return ep, prompts, out_dir


# ---- S-1: a speaker's natural 1 is comic, never the listener's holding roll ----------------------

@pytest.mark.parametrize("natural", [1, 10])
def test_natural_1_in_an_exchange_never_becomes_a_holding_roll(tmp_path, monkeypatch, natural):
    ep, prompts, out_dir = _run(
        tmp_path, monkeypatch, residents=["cat", "axolotl"], triggers_holding=True, rapport_natural=natural,
        judge_extra={"exchanges": [{"participants": ["cat", "axolotl"], "place": "The Dock", "focus": "each other", "why": "x"}]},
        place="The Dock")  # the Study is past the axolotl's own edges
    beat = ep["rounds"][0]["exchanges"][0]["beats"][0]
    assert beat["comm"]  # strangers: a communication roll was made
    rolls = json.loads((out_dir / "dice-rolls.json").read_text(encoding="utf-8"))["rolls"]
    holds = [r for r in rolls if r.get("kind") == "holding"]
    assert beat["triggers_holding"] is True
    if natural == 1:
        assert beat["holding_ignored"] == vnarr.NATURAL_1_HOLDING_IGNORED
        assert holds == []
        assert "`triggers_holding` was not acted on" in (out_dir / "EPISODE-TRANSCRIPT.md").read_text(encoding="utf-8")
    else:
        assert "holding_ignored" not in beat
        assert len(holds) == 1 and holds[0]["who"] == beat["listener"]


@pytest.mark.parametrize("rolled", [1, 2])   # one roll, on either one's first gesture
@pytest.mark.parametrize("listener", ["octopus", "axolotl"])
def test_a_body_answers_before_it_is_told_what_it_met(tmp_path, monkeypatch, listener, rolled):
    """body_first: one bare instant, the body's own quick answer, and only then the whole gesture."""
    monkeypatch.setattr(vnarr.vmis, "choose", lambda dice, roll, chars, speaker, who, earlier, answered=False: {"mechanic": "body_first", "speaker": speaker, "listener": who, "sure_it_landed": False})
    pick = vnarr.vdice.Dice._pick
    monkeypatch.setattr(vnarr.vdice.Dice, "_pick", lambda self, kind, *a, **k: str(rolled) if kind == "whose gesture is rolled" else pick(self, kind, *a, **k))
    ep, prompts, _ = _run(tmp_path, monkeypatch, residents=["cat", listener], place="The Dock", stays=True,
                          judge_extra={"exchanges": [{"participants": ["cat", listener], "place": "The Dock", "focus": "each other", "why": "x"}]})
    exchange = ep["rounds"][0]["exchanges"][0]
    beat, = [b for b in exchange["beats"] if b.get("misread")]
    assert beat["beat"] == rolled
    name = f"{beat['listener']}.exchange.{exchange['id']}.b{beat['beat']}"
    assert "BARE_TOUCH" in prompts[name + ".first"] and "wet flop" not in prompts[name + ".first"]
    assert prompts[name].index("DID_IT_FIRST") < prompts[name].index("A wet flop.")
    assert beat["misread"]["body_did"] == "DID_IT_FIRST" and beat["listener_reply"]["own_boxes"][0]["text"] == "DID_IT_FIRST"


@pytest.mark.parametrize("mechanic", ["the_body_says_something_extra", "details_without_the_whole", "what_is_normal_for_me", "effect_without_a_cause"])
def test_what_goes_astray_changes_what_reaches_the_listener(tmp_path, monkeypatch, mechanic):
    """Each kind has to do something: a slip is seen, a main thing held back is not, a rule of its own shapes what is told."""
    def choose(dice, roll, chars, speaker, who, earlier, answered=False):
        return {"mechanic": mechanic, "speaker": speaker, "listener": who, "sure_it_landed": False, **({"normal_for_me": "A RULE OF ITS OWN."} if mechanic == "what_is_normal_for_me" else {})}
    monkeypatch.setattr(vnarr.vmis, "choose", choose)
    ep, prompts, _ = _run(tmp_path, monkeypatch, residents=["cat", "octopus"], place="The Dock", stays=True,
                          judge_extra={"exchanges": [{"participants": ["cat", "octopus"], "place": "The Dock", "focus": "each other", "why": "x"}]})
    exchange = ep["rounds"][0]["exchanges"][0]
    beat, = [b for b in exchange["beats"] if b.get("misread")]
    told, met = prompts[f"narrator.exchange.{exchange['id']}.b{beat['beat']}"], prompts[f"{beat['listener']}.exchange.{exchange['id']}.b{beat['beat']}"]
    line = vnarr.vctx.block_text_line(f"misreading.{mechanic}", speaker=vnarr.vctx.display_name("The " + beat["speaker"].title()),
                                      listener=vnarr.vctx.display_name("The " + beat["listener"].title()), normal="A RULE OF ITS OWN")
    assert line in told
    assert ("plainly recognisable" in told or "speaker's real body" in told) == (mechanic != "effect_without_a_cause")
    assert "{speaker_" not in told
    assert ("A_SLIP" in met) == (mechanic == "the_body_says_something_extra")
    assert "THE_MAIN_THING" not in met
    assert ("ONE_PIECE" in met and "A wet flop." not in met) == (mechanic == "what_is_normal_for_me")
    assert beat["what_happened"].startswith("A wet flop.")   # the record keeps the whole gesture
    assert beat["misread"].get("what_was_held_back") == ("THE_MAIN_THING" if mechanic == "details_without_the_whole" else None)
    assert beat["misread"].get("what_slipped_out") == ("A_SLIP" if mechanic == "the_body_says_something_extra" else None)


def test_exchange_holding_ignored_only_for_a_natural_1():
    roll = vnarr.vdice.Roll(kind="attempting", who="cat", stat="rapport", natural=1, natural_1=True)
    assert vnarr.exchange_holding_ignored({"triggers_holding": True}, roll)
    assert vnarr.exchange_holding_ignored({"triggers_holding": False}, roll) is None
    assert vnarr.exchange_holding_ignored({"triggers_holding": True}, None) is None  # a parting gesture: no roll
    roll.natural, roll.natural_1 = 2, False
    assert vnarr.exchange_holding_ignored({"triggers_holding": True}, roll) is None


# ---- A reaction needs a failed holding roll ------------------------------------------------------

def test_reaction_without_any_holding_roll_is_dropped_and_logged(tmp_path, monkeypatch):
    ep, prompts, _ = _run(tmp_path, monkeypatch, residents=["cat", "octopus"],
                          outcome_reaction={"cat": {"reaction": "UNREQUESTED_JOLT", "touched": "nothing"}})
    rnd = ep["rounds"][0]
    assert next(o for o in rnd["resolved"]["outcomes"] if o["resident"] == "cat")["holding_reaction"] is None
    assert [x["reason"] for x in rnd["rejected_outcome_items"] if x.get("resident") == "cat"] == ["no holding roll this round"]
    assert "UNREQUESTED_JOLT" not in prompts["cat.journal"]


# ---- S6: the opening recall searches with the rolled mood too ------------------------------------

def test_opening_query_texts_lead_with_the_mood():
    assert vm.opening_query_texts(mood="playful", venus_message="MSG", sky_and_weather="SKY") == ["playful", "MSG", "SKY"]
    assert vm.opening_query_texts(mood=None, venus_message="", sky_and_weather="SKY") == ["SKY"]


def test_episode_opening_recall_includes_the_rolled_mood(tmp_path, monkeypatch):
    log: list = []
    ep, _, _ = _run(tmp_path, monkeypatch, residents=["cat", "octopus"], recall_log=log)
    div = vn.sample_divination()
    for rid in ("cat", "octopus"):
        first = next(q for who, q, tags in log if who == rid)
        mood = ep["residents"][rid]["starting_mood"]
        assert first == " ".join([mood, div["venus_message"].strip(), div["sky_and_weather"].strip(),
                                   *((vctx.load_characters(config.story_paths()["worldbuilding"])[1][rid].get("recall") or {}).get("prefer") or [])])


def test_one_whose_every_gesture_is_rolled_is_rolled_for_each_time_and_a_startle_uses_the_sheet(tmp_path, monkeypatch):
    load = vnarr.vctx.load_characters

    def loaded(*a, **k):
        shared, characters = load(*a, **k)
        characters["cat"]["rolls"] = {"startled": ["being startled (you startle easily)"], "every_gesture": True}
        return shared, characters
    monkeypatch.setattr(vnarr.vctx, "load_characters", loaded)
    pick = vnarr.vdice.Dice._pick
    monkeypatch.setattr(vnarr.vdice.Dice, "_pick", lambda self, kind, *a, **k: "2" if kind == "whose gesture is rolled" else pick(self, kind, *a, **k))
    monkeypatch.setattr(vnarr.vmis, "choose", lambda *a, **k: None)
    ep, _, out_dir = _run(tmp_path, monkeypatch, residents=["cat", "octopus"], place="The Dock", stays=True, triggers_holding=True,
                          judge_extra={"exchanges": [{"participants": ["cat", "octopus"], "place": "The Dock", "focus": "each other", "why": "x"}]})
    rolls = json.loads((out_dir / "dice-rolls.json").read_text(encoding="utf-8"))["rolls"]
    beats = ep["rounds"][0]["exchanges"][0]["beats"]
    signals = [r["who"] for r in rolls if r["kind"] == "signalling"]
    assert signals.count("cat") == sum(b["speaker"] == "cat" for b in beats) == 2 and signals.count("octopus") == 1
    startled = [r for r in rolls if r["kind"] == "holding" and r["who"] == "cat"]
    assert startled and all(r["stat_used"] == -2 and r["applies"][0]["kind"] == "poor_at" for r in startled)


def test_a_lost_arm_has_its_own_call_and_only_its_creature_ever_hears_of_it(tmp_path, monkeypatch):
    import venus_storyteller as vst
    monkeypatch.setattr(vnarr.vvoice, "comes_back", lambda *a, **k: {"part": "the left back arm", "was": "OLD_LINE", "near": "a mossy piling", "place": "The Dock"})
    ep, prompts, _ = _run(tmp_path, monkeypatch, residents=["cat", "octopus"], place="The Dock")
    asked = prompts["octopus.lost_part.r1"]
    assert asked.startswith("You are the left back arm of the Octopus.") and "**What is near you:** a mossy piling" in asked
    assert "What you remember" not in asked   # a first evening has nothing to remember yet
    assert "only through the suckers of the left back arm" in prompts["narrator.first_contact.r1"]
    assert "THE_ARM_DID_THIS." in prompts["octopus.round1"] and "OLD_LINE" not in prompts["octopus.round1"]
    assert not any("THE_ARM_DID_THIS" in text for label, text in prompts.items() if label != "octopus.round1" and not label.startswith("octopus."))
    turns = ep["residents"]["octopus"]["resident_episode_transcript"]
    assert "THE_ARM_DID_THIS" in json.dumps(turns)   # kept with the card, for the record
    told = vst.timeline({"episode": ep["episode"], "resident": "octopus", "name": "The Octopus", "transcript": turns, "record": ep, "views": [], "rolls": None})
    assert told["items"] and "THE_ARM_DID_THIS" not in json.dumps(told)


# ---- one who knows a mystery ----------------------

@pytest.mark.parametrize("chooses, natural, lands", [(True, 20, True), (True, 5, False), (False, 20, False)])
def test_a_mystery_is_asked_for_only_once_chosen_and_received_only_when_the_roll_lets_it(tmp_path, monkeypatch, chooses, natural, lands):
    import venus_storyteller as vst
    load = vnarr.vctx.load_characters

    def loaded(*a, **k):
        shared, characters = load(*a, **k)
        characters["cat"]["mysteries"] = {"ask": "One of {choices}.", "plain": ["a greeting", "nothing at all"], "share": "SHARES_IT", "knows": ["ALWAYS_KNOWN"], "tell": "TELL_IT {known}"}
        return shared, characters
    monkeypatch.setattr(vnarr.vctx, "load_characters", loaded)
    monkeypatch.setattr(vnarr.vdice.Dice, "d20", lambda self: natural)
    if not chooses:
        monkeypatch.setattr(vnarr.vvoice, "shares_a_mystery", lambda card, sent: False)
    ep, prompts, out_dir = _run(tmp_path, monkeypatch, residents=["cat", "octopus"], place="The Dock", stays=True,
                                judge_extra={"exchanges": [{"participants": ["octopus", "cat"], "place": "The Dock", "focus": "each other", "why": "x"}]})
    assert "`a greeting`, `nothing at all`." in prompts["cat.exchange.ex1.b1"] and "- `i_let_them_have_it`: SHARES_IT" in prompts["cat.exchange.ex1.b1"]
    assert (prompts.get("cat.exchange.ex1.b1.mystery") == "TELL_IT ALWAYS_KNOWN") is chooses
    if later := prompts.get("cat.exchange.ex1.b3"):   # shared once in a meeting, it is not asked again
        assert ("SHARES_IT" in later) is not chooses
    kinds = [r["kind"] for r in json.loads((out_dir / "dice-rolls.json").read_text(encoding="utf-8"))["rolls"]]
    assert bool(kinds.count("sharing a mystery")) is chooses
    assert ("A_TRUE_THING" in prompts.get("octopus.exchange.ex1.b2", "")) is lands
    assert not any("A_TRUE_THING" in text for label, text in prompts.items() if label.startswith("narrator."))

    def facts(who):
        turns = ep["residents"][who]["resident_episode_transcript"]
        assert not any(k in json.dumps(t.get("response")) for t in turns for k in ("what_i_mean_by_it", "i_let_them_have_it"))   # a choice is for code
        told = vst.timeline({"episode": ep["episode"], "resident": who, "name": who, "transcript": turns, "record": ep, "views": [], "rolls": None}, strict=True)
        return {f["label"]: f["text"] for x in told["items"] for f in x.get("facts", []) if f["label"] in vst.MYSTERY}
    assert facts("cat") == ({"scene_slot_mystery_given": "A_TRUE_THING."} if chooses else {})
    assert facts("octopus") == ({"scene_slot_mystery_met": "A_TRUE_THING."} if lands else {"scene_slot_mystery_passed_by": ""} if chooses else {})


def test_only_what_was_left_open_in_the_water_can_reach_one_who_knows_the_deep():
    import venus_mysteries as vmys
    places = tomllib.loads((config.story_paths()["worldbuilding"] / "places.toml").read_text(encoding="utf-8"))
    asks = lambda text, **more: {"text": text, "experiences": [{"experience": "It was met."}], **more}
    ledger = {"world_state": {"open_mysteries": [asks("What rests beneath the Dock?"), asks("What hums in The Study?"), asks("What was it?"),
                                                 asks("Why do the drips in the Grotto wait?", active=False), asks("What passed between the Dock and the Porch?")]}}
    assert vmys.left_open_in_the_water(ledger, places) == [{"question": "What rests beneath the Dock?", "met": "It was met."}]


@pytest.mark.parametrize("below, offered", [({"from_below": "A_WEIGHT_CAME_DOWN from the water's surface."}, True), (None, False),
                                             ({"from_below": "A_WEIGHT_CAME_DOWN beneath the Dock."}, False), ({"from_below": "A_WEIGHT_CAME_DOWN past the Octopus."}, False)])
def test_a_question_from_above_comes_to_the_deep_only_as_the_deep_had_it(tmp_path, monkeypatch, below, offered):
    plain = vnarr.vchron.default_ledger

    def ledger(*a, **k):
        out = plain(*a, **k)
        out["world_state"] = {**(out.get("world_state") or {}), "open_mysteries": [{"text": "What rests beneath the Dock?", "experiences": [{"experience": "It settled."}]}]}
        return out
    monkeypatch.setattr(vnarr.vchron, "default_ledger", ledger)
    pick = vnarr.vdice.Dice._pick
    monkeypatch.setattr(vnarr.vdice.Dice, "_pick", lambda self, kind, *a, **k: "left open" if kind == "which mystery" else pick(self, kind, *a, **k))
    _, prompts, _ = _run(tmp_path, monkeypatch, residents=["octopus", "anglerfish"], place="The Deep", stays=True, below=below,
                         judge_extra={"exchanges": [{"participants": ["octopus", "anglerfish"], "place": "The Deep", "focus": "each other", "why": "x"}]})
    asked = [t for label, t in prompts.items() if label.startswith("anglerfish.exchange.") and label.endswith(".mystery")]
    assert len(asked) == 1 and ("A_WEIGHT_CAME_DOWN" in asked[0]) is offered   # otherwise one it has always known goes out instead
    assert not any("beneath the Dock" in t for label, t in prompts.items() if label.startswith("anglerfish."))
    assert "What rests beneath the Dock?" in next(t for label, t in prompts.items() if label.startswith("narrator.from_below."))


FEATHER = {"part": "the left back arm", "was": "", "held": "a washed-up feather", "way": "never_knew"}
PILING = {**FEATHER, "held": "a mossy piling", "fast": True}


def _with_an_arm(tmp_path, monkeypatch, arm, *, notices, beak=False, inquires=("touch",), lifts=False, hold=None):
    """One round at the Dock with an arm at something the Octopus has not noticed. `hold`: it also sets off for the Porch."""
    monkeypatch.setattr(vnarr.vvoice, "comes_back", lambda *a, **k: dict(arm))
    roll = vnarr.vdice.Dice.notice_own_part

    def notice(self, *a, **k):
        r = roll(self, *a, **k)
        r.outcome = "noticed" if notices else "not yet"
        return r
    monkeypatch.setattr(vnarr.vdice.Dice, "notice_own_part", notice)
    run = vnarr.run_episode
    sent = {}

    def wrapped(*a, caller, **k):
        def answers(label, messages, schema):
            sent[label] = messages[-1]["content"]
            said = lambda parsed: {"parsed": parsed, "raw": {}, "seconds": 0.1}
            if label.endswith(".closer"):
                return said({w: f"CLOSER_{w.upper()}" for w in schema["properties"]})
            if label.endswith(".inquire"):
                return said({"inquire": list(inquires)})
            if label.endswith((".then", ".seen")):
                which = label.rsplit(".", 1)[1].upper()
                return said({"what_i_make_of_it": f"MAKES_{which}.", "what_i_do_with_it": f"DOES_{which}.",
                             **({"before_my_eyes": lifts} if "before_my_eyes" in schema["properties"] else {}), **({"the_hold": hold} if "the_hold" in schema["properties"] else {})})
            if ".lost_part." in label:
                return said({"what_i_feel": "THE_ARM_FEELS.", "what_i_do": "THE_ARM_DID_THIS.", "in_the_beak": beak})
            if hold and label.startswith("narrator.navigation.round"):
                return said({"pull": "There.", "on_the_lakeside": True, "left_behind": None, "fitting_places": ["The Porch"], "reason": "There."})
            got = caller(label, messages, schema)
            if hold and label == "octopus.round1":
                got["parsed"]["move_to"] = "The Porch"
            if hold and label.startswith("narrator.resolve") and not (hold == "stay" and arm.get("fast")):
                next(o for o in got["parsed"]["outcomes"] if o["resident"] == "octopus")["new_place"] = "The Porch"
            return got
        return run(*a, caller=answers, **k)
    monkeypatch.setattr(vnarr, "run_episode", wrapped)
    ep, _, out_dir = _run(tmp_path, monkeypatch, residents=["cat", "octopus"], place="The Dock")
    turns = ep["residents"]["octopus"]["resident_episode_transcript"]
    rolls = json.loads((out_dir / "dice-rolls.json").read_text(encoding="utf-8"))["rolls"]
    return ep, sent, next(t for t in turns if t["turn_id"] == "round-1"), [r["kind"] for r in rolls]


def test_an_arm_goes_on_with_a_thing_and_nobody_hears_of_it_until_its_creature_notices(tmp_path, monkeypatch):
    monkeypatch.setattr(vnarr.vvoice, "remembered_here", lambda memories: "MET_HERE_BEFORE")
    ep, sent, turn, rolls = _with_an_arm(tmp_path, monkeypatch, FEATHER, notices=False)
    asked = sent["octopus.lost_part.r1"]
    assert asked.index("MET_HERE_BEFORE") < asked.index("right now:**")   # what it is touching is always read last
    assert "**What your suckers touch and taste right now:**" in asked and "doing with it" not in asked and "**What your suckers touch and taste:**" not in asked
    assert "only through the suckers of the left back arm" in sent["narrator.first_contact.r1"] and rolls.count("noticing its own part") == 1
    assert not any("THE_ARM" in text for label, text in sent.items()) and "octopus.lost_part.r1.inquire" not in sent
    assert turn["card"]["body"]["unnoticed"]["turns"][0]["did"] == "THE_ARM_DID_THIS." and "the left back arm" not in json.dumps(turn["card"]["body"]["teams"])


def test_it_notices_then_inquires_then_thinks_and_only_then_acts(tmp_path, monkeypatch):
    import venus_storyteller as vst
    ep, sent, turn, _ = _with_an_arm(tmp_path, monkeypatch, FEATHER, notices=True, inquires=("touch", "taste"))
    first, then = sent["octopus.lost_part.r1.inquire"], sent["octopus.lost_part.r1.then"]
    assert first.startswith("You didn't realize there was anything in the left back arm until now.") and "THE_ARM_DID_THIS." in first and "feather" not in first
    closer = sent["narrator.first_contact.r1.closer"]
    assert "THE_ARM_FEELS." in closer and "THE_ARM_DID_THIS." in closer   # what the arm made up is there for the Narrator to build on
    assert "CLOSER_TOUCH" in then and "CLOSER_TASTE" in then and "feather" not in then   # only looking tells it what the thing is
    assert then.index("what_i_make_of_it") < then.index("what_i_do_with_it") < then.index("before_my_eyes") and "octopus.lost_part.r1.seen" not in sent
    assert "THE_ARM" not in sent["octopus.round1"]
    assert [b["text"] for b in turn["response"]["own_boxes"][:2]] == ["MAKES_THEN.", "DOES_THEN."]
    told = vst.timeline({"episode": ep["episode"], "resident": "octopus", "name": "The Octopus", "transcript": ep["residents"]["octopus"]["resident_episode_transcript"], "record": ep, "views": [], "rolls": None})
    assert "MAKES_THEN." in json.dumps(told["items"]) and "THE_ARM" not in json.dumps(told) and "CLOSER" not in json.dumps(told)


def test_lifting_it_to_its_eyes_is_looking(tmp_path, monkeypatch):
    _, sent, turn, _ = _with_an_arm(tmp_path, monkeypatch, FEATHER, notices=True, lifts=True)
    assert sent["octopus.lost_part.r1.seen"].startswith("**What your eyes find:** a washed-up feather.")
    assert [b["text"] for b in turn["response"]["own_boxes"][:4]] == ["MAKES_THEN.", "DOES_THEN.", "MAKES_SEEN.", "DOES_SEEN."]


def test_choosing_to_look_needs_no_narrator_and_is_not_asked_twice(tmp_path, monkeypatch):
    _, sent, _, _ = _with_an_arm(tmp_path, monkeypatch, FEATHER, notices=True, inquires=("look",))
    assert "a washed-up feather" in sent["octopus.lost_part.r1.then"] and "before_my_eyes" not in sent["octopus.lost_part.r1.then"]
    assert not any(label.endswith((".closer", ".seen")) for label in sent)


def test_letting_it_be_ends_there(tmp_path, monkeypatch):
    _, sent, _, _ = _with_an_arm(tmp_path, monkeypatch, FEATHER, notices=True, inquires=("let_it_be",))
    assert "octopus.lost_part.r1.inquire" in sent and "octopus.lost_part.r1.then" not in sent


def test_what_reaches_the_beak_is_noticed_without_a_roll(tmp_path, monkeypatch):
    _, sent, _, rolls = _with_an_arm(tmp_path, monkeypatch, FEATHER, notices=False, beak=True)
    assert sent["octopus.lost_part.r1.inquire"].startswith("Something has come up against your beak.") and "noticing its own part" not in rolls


@pytest.mark.parametrize("hold, goes", [("let_go", True), ("pull", True), ("stay", False)])
def test_an_arm_that_has_not_let_go_holds_its_creature_back(tmp_path, monkeypatch, hold, goes):
    ep, sent, turn, _ = _with_an_arm(tmp_path, monkeypatch, PILING, notices=False, hold=hold)
    pull = sent["octopus.lost_part.r1.tug.inquire"]
    assert pull.startswith("You go to leave, and something holds you back. The left back arm has fast hold of something") and "piling" not in pull
    moved = ep["rounds"][0]["movements"]["octopus"]
    assert moved["held_back"] == hold and bool(moved["step_target"]) is goes
    assert moved["ended_at"] == ("The Porch" if goes else "The Dock")
    assert "**Held back" in sent["narrator.judge.r1"] and "a mossy piling" in sent["narrator.judge.r1"] and "**Held back" in sent["narrator.resolve.r1"]
    assert "DOES_THEN." in json.dumps(turn["response"]["own_boxes"]) and turn["held_back"]["hold"] == hold
    import venus_storyteller as vst
    told = vst.timeline({"episode": ep["episode"], "resident": "octopus", "name": "The Octopus", "transcript": ep["residents"]["octopus"]["resident_episode_transcript"], "record": ep, "views": [], "rolls": None})
    assert not [x for x in told["unhandled"] if "held_back" in x["field"]]


def test_a_thing_is_not_named_to_the_arm_when_the_narrators_words_for_it_are_lost(tmp_path, monkeypatch):
    monkeypatch.setattr(vnarr, "translate_first_contact", lambda *a, **k: ({}, []))
    _, sent, _, _ = _with_an_arm(tmp_path, monkeypatch, FEATHER, notices=True)
    assert "Something is there under the suckers" in sent["octopus.lost_part.r1"]
    assert not any("feather" in text for label, text in sent.items() if label.startswith("octopus.lost_part"))


def test_a_small_thing_comes_along_without_a_tug(tmp_path, monkeypatch):
    ep, sent, _, _ = _with_an_arm(tmp_path, monkeypatch, FEATHER, notices=False, hold="stay")
    assert not any(".tug" in label for label in sent) and "held_back" not in ep["rounds"][0]["movements"]["octopus"] and ep["rounds"][0]["movements"]["octopus"]["step_target"]


def test_an_arm_comes_back_in_a_round_and_never_in_a_meeting(tmp_path, monkeypatch):
    monkeypatch.setattr(vnarr.vvoice, "comes_back", lambda *a, **k: {"part": "the left back arm", "was": "OLD_LINE", "near": "a mossy piling", "place": "The Dock"})
    _, prompts, _ = _run(tmp_path, monkeypatch, residents=["cat", "octopus"], place="The Dock", stays=True,
                         judge_extra={"exchanges": [{"participants": ["cat", "octopus"], "place": "The Dock", "focus": "each other", "why": "x"}]})
    met = [text for label, text in prompts.items() if label.startswith("octopus.exchange")]
    assert "THE_ARM_DID_THIS." in prompts["octopus.round1"] and met and not any("lost track of" in text for text in met)

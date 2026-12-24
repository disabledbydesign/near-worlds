"""Plan §4.8 (emotional register), code parts: §11 narrator wording in place, S-1 comic natural 1s,
S6 mood in opening recall, S1 mood plumbing for the failed-holding line, unrequested reactions dropped."""
import copy
import json
import sys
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
         rapport_natural=None, recall_log=None, conditions_add=None, place="The Study", stays=False):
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
        if label.endswith(".first"):
            return {"parsed": {"my_body_did": "DID_IT_FIRST"}, "raw": {}, "seconds": 0.1}
        if label.startswith("narrator.exchange"):
            return {"parsed": {**{k: v for k, v in FIRST.items() if k in schema["properties"]}, "what_they_did": "A wet flop.", "how_it_landed": "Clumsy.",
                               "triggers_holding": triggers_holding, "holding_touched": "a sudden gesture"}, "raw": {}, "seconds": 0.1}
        if ".exchange." in label:
            return {"parsed": {"how_i_read_it": "Odd.", "what_i_do": "I blink.", "pulling_away": not stays}, "raw": {}, "seconds": 0.1}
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

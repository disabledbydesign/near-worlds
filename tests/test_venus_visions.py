"""A vision from Venus (June, 2026-12-25): when it comes, what it holds, what it is asked, and who may ever hear of it."""
from __future__ import annotations

import copy
import json
import random

import pytest

import test_emotional_register as harness
import venus_mysteries as vmys
import venus_narrator as vnarr
import venus_storyteller as vst
import venus_voice as vvoice

HAS = {"ask": "One of {choices}.", "plain": ["a greeting", "nothing at all"], "share": "SHARES_IT", "knows": ["ALWAYS_KNOWN"], "tell": "TELL_IT", "showed": "WHAT_IT_WAS",
       "vision_of_others": "OTHERS:\n- {reading}\n- {reading}\n- {reading}\nTHE_END", "vision_of_a_moment": "MOMENT: {ordinarily} / {instead}", "vision_of_what_is_known": "KNOWN: {known}"}
MEETING = {"exchanges": [{"participants": ["octopus", "cat"], "place": "The Dock", "focus": "each other", "why": "x"}]}


class Picks:
    """Dice that choose nothing by weight worth testing here."""
    def __init__(self, seed=1):
        self.rng = random.Random(seed)

    def _pick(self, kind, who, weights, **_):
        return self.rng.choice(list(weights))


def met(who, happening, reading, episode=2):
    return {"kind": "perceived", "episode": episode, "perspective": who, "happening_id": happening, "reading": reading}


def shows(tonight=(), night_before=(), left_open=(), seed=1):
    return vmys.vision(Picks(seed), "ada", HAS, tonight=list(tonight), night_before=list(night_before), left_open=list(left_open), used={})


GAP = {"ordinarily": "A drip falls.", "instead": "It hung there."}
TWO = [met("bo", "h1", "BO_READ"), met("cy", "h1", "CY_READ")]


def test_the_first_source_there_is_gives_the_vision():
    older = [met("bo", "h0", "BO_BEFORE", 1), met("cy", "h0", "CY_BEFORE", 1)]
    assert shows(TWO, older, [GAP])["from"] == vmys.OTHERS
    assert "BO_BEFORE" in shows([], older, [GAP])["text"]
    assert "BO_BEFORE" in shows(TWO[:1], older, [GAP])["text"]   # one body tonight is not yet a happening lived by others
    assert shows(TWO[:1], [], [GAP]) == {"from": vmys.MOMENT, "text": "MOMENT: A drip falls. / It hung there."}
    assert shows(left_open=[{"text": "Why?", **GAP}])["from"] == vmys.MOMENT
    for unfit in ({"text": "Why?"}, {"text": "Why?", **GAP, "active": False}, {**GAP, "instead": " "}, "a bare question?"):
        assert shows(left_open=[unfit]) == {"from": vmys.KNOWN, "text": "KNOWN: ALWAYS_KNOWN"}


def test_its_own_reading_is_never_used_and_the_happening_most_have_met_comes_first():
    crowd = [met(r, "h2", f"{r}_CROWD") for r in ("bo", "cy", "di", "ed")]
    for seed in range(8):
        text = shows([*TWO, met("ada", "h1", "MY_OWN"), *crowd, met("ada", "h2", "MY_OWN")], seed=seed)["text"]
        assert "MY_OWN" not in text and text.count("_CROWD") == 3 and "BO_READ" not in text
    assert shows([met("ada", "h1", "MY_OWN"), TWO[0]])["from"] == vmys.KNOWN   # itself and one other is only one other
    text = shows([*TWO, met("bo", "h1", "BO  READ\nAGAIN")])["text"]
    assert text.count("- ") == 2 and "- BO READ AGAIN" in text and "BO_READ" not in text and text.endswith("THE_END")


def _with_visions(monkeypatch, *, lands, who="cat", has=HAS):
    load = vnarr.vctx.load_characters

    def loaded(*a, **k):
        shared, characters = load(*a, **k)
        for r in characters:
            characters[r].pop("mysteries", None)
        if has:
            characters[who]["mysteries"] = copy.deepcopy(has)
        return shared, characters
    monkeypatch.setattr(vnarr.vctx, "load_characters", loaded)
    reaches, asked = vnarr.vdice.Dice.venus_reaches, []

    def rolled(self, resident, **k):
        roll = reaches(self, resident, **k)
        asked.append(resident)
        roll.outcome = "reached" if lands == "always" or lands == len(asked) else "not this time"
        return roll
    monkeypatch.setattr(vnarr.vdice.Dice, "venus_reaches", rolled)
    return asked


def _turns(ep, who):
    return ep["residents"][who]["resident_episode_transcript"]


def _facts(ep, who):
    told = vst.timeline({"episode": ep["episode"], "resident": who, "name": who, "transcript": _turns(ep, who), "record": ep, "views": [], "rolls": None}, strict=True)
    return told, {f["label"]: f["text"] for x in told["items"] for f in x.get("facts", []) if f["label"] in (*vst.MYSTERY, *vst.VISION)}


def test_without_a_vision_nothing_is_said_of_one_or_of_sharing(tmp_path, monkeypatch):
    asked = _with_visions(monkeypatch, lands=None)
    ep, prompts, _ = harness._run(tmp_path, monkeypatch, residents=["cat", "octopus"], place="The Dock", stays=True, judge_extra=MEETING)
    mine = {label: text for label, text in prompts.items() if label.startswith("cat.")}
    assert len(asked) == sum(".round" in x or ".exchange." in x for x in mine) >= 2   # rolled at each of its turns
    assert not any(x in text for text in mine.values() for x in ("SHARES_IT", "WHAT_IT_WAS", "KNOWN:", "MOMENT:", "OTHERS:", vvoice.VISION, "\0"))
    assert not any(vvoice.MEANS in text for text in mine.values())   # nor is it asked what its light is for
    assert vmys.tally(ep) == {}
    assert _facts(ep, "cat")[1] == {}


def test_a_creature_without_the_table_is_never_rolled_for(tmp_path, monkeypatch):
    asked = _with_visions(monkeypatch, lands="always", has=None)
    _, prompts, _ = harness._run(tmp_path, monkeypatch, residents=["cat", "octopus"], place="The Dock", stays=True, judge_extra=MEETING)
    assert asked == [] and not any(vvoice.VISION in text or "\0" in text for text in prompts.values())


@pytest.mark.parametrize("lands, natural, met_it, all_of_it", [(1, 20, True, True), (1, 9, True, False), (1, 3, False, False), (2, 20, True, True)])   # it comes in the round, or in the meeting itself
def test_a_vision_comes_once_and_only_then_may_some_of_it_be_shared(tmp_path, monkeypatch, lands, natural, met_it, all_of_it):
    asked = _with_visions(monkeypatch, lands=lands)
    d20 = vnarr.vdice.Dice.signal

    def signal(self, *a, **k):
        self.d20 = lambda: natural
        try:
            return d20(self, *a, **k)
        finally:
            del self.d20
    monkeypatch.setattr(vnarr.vdice.Dice, "signal", signal)
    settle = vvoice.settle
    monkeypatch.setattr(vnarr.vvoice, "settle", lambda sent, own, card: settle({**sent, vvoice.VISION: "ALL_OF\nIT."} if card.get("vision") else sent, own, card))
    ep, prompts, out_dir = harness._run(tmp_path, monkeypatch, residents=["cat", "octopus"], place="The Dock", stays=True, judge_extra=MEETING)
    assert len(asked) == lands   # never rolled again once it has landed
    came = [label for label, text in prompts.items() if label.startswith("cat.") and "WHAT_IT_WAS" in text]
    assert len(came) == 1 and (".round" in came[0]) is (lands == 1)
    text = prompts[came[0]]
    block = min(text.index(x) for x in ("KNOWN:", "MOMENT:", "OTHERS:") if x in text)
    assert block < text.index("WHAT_IT_WAS") and "\0" not in text
    assert text.index("**Where you are:**") < block
    meeting = [text for label, text in prompts.items() if label.startswith("cat.exchange.") and ".mystery" not in label]
    assert sum("SHARES_IT" in text for text in meeting) == sum(vvoice.MEANS in text for text in meeting) == 1   # shared once, it is not asked again
    assert "One of `a greeting`, `SHARES_IT`, `nothing at all`." in " ".join(meeting)
    assert vmys.tally(ep)["cat"] | {"name": ""} == {"name": "", "visions": 1, "chosen": {"a greeting": 0, "SHARES_IT": 1, "nothing at all": 0}, "given": 1, "came_across": int(met_it)}
    report = (out_dir / "EPISODE-TRANSCRIPT.md").read_text(encoding="utf-8")
    assert "### Visions from Venus: The Cat" in report and "  - SHARES_IT: 1\n" in report
    if lands == 2:
        assert text.index("WHAT_IT_WAS") < text.index("- `how_i_read_it`") < text.index("SHARES_IT")
    assert sum(label.endswith(".mystery") and t == "TELL_IT" for label, t in prompts.items()) == 1
    rolls = json.loads((out_dir / "dice-rolls.json").read_text(encoding="utf-8"))["rolls"]
    gave, = [r for r in rolls if (r.get("inputs") or {}).get("mystery")]
    assert gave["kind"] == "signalling" and gave["target"] in (9, 10, 11)   # the ordinary roll
    heard = " ".join(t for label, t in prompts.items() if label.startswith("octopus."))
    assert ("A_TRUE_THING" in heard, "ALL_OF IT." in heard) == (met_it and not all_of_it, all_of_it)   # the piece, or the whole of it
    assert not any(x in t for label, t in prompts.items() if not label.startswith("cat.") for x in ("KNOWN:", "MOMENT:", "OTHERS:", "WHAT_IT_WAS"))


def test_its_box_comes_first_and_the_storyteller_always_keeps_it(tmp_path, monkeypatch):
    _with_visions(monkeypatch, lands=1)
    shapes, with_boxes = [], vvoice.with_boxes

    def seen(schema, own, card, **k):
        out = with_boxes(schema, own, card, **k)
        shapes.append(list(out["properties"]))
        return out
    monkeypatch.setattr(vnarr.vvoice, "with_boxes", seen)
    settle = vvoice.settle
    monkeypatch.setattr(vnarr.vvoice, "settle", lambda sent, own, card: settle({**sent, vvoice.VISION: "I_WAS_ELSEWHERE."} if card.get("vision") else sent, own, card))
    ep, _, _ = harness._run(tmp_path, monkeypatch, residents=["cat", "octopus"], place="The Dock")
    first = [s for s in shapes if vvoice.VISION in s]
    assert len(first) == 1 and first[0][0] == vvoice.VISION
    told, facts = _facts(ep, "cat")
    item, = [x for x in told["items"] if x.get("own_box") == vvoice.VISION]
    assert item["text"] == "I_WAS_ELSEWHERE." and item["must_keep"] is True
    came = next(t["card"]["vision"]["from"] for t in _turns(ep, "cat") if (t.get("card") or {}).get("vision"))
    assert facts == {"scene_slot_vision_of_others" if came == vmys.OTHERS else "scene_slot_vision": ""}
    assert _facts(ep, "octopus")[1] == {}


def test_what_comes_from_above_is_let_through_in_a_vision_and_nowhere_else(monkeypatch):
    """The Anglerfish, with a cue from above the water that it may only have the edge of."""
    cue, edge = "Bright yarn unspools across the porch boards.", "A thin stir, far up."
    monkeypatch.setattr(vnarr.vctx.vcast, "knows_only_the_deep", lambda r: r == "anglerfish")
    card = {"vision": {"from": "others", "text": f"IN ONE: {cue}", "ask": "WHAT_IT_WAS"}}
    data = {"place": "The Deep", "others_here": [], "notices": [], "room_events": [cue], "previous_outcome": "", "holding_reaction": None}
    text = vnarr.vctx.assemble_context("resident.round", resident_id="anglerfish", mood="contemplative", round_data=data, card=card, topside_cues={cue: edge}).verbatim
    assert text.count(cue) == 1 and f"IN ONE: {cue}" in text and edge in text


def test_its_own_words_about_a_vision_keep_what_came_from_above(tmp_path, monkeypatch):
    _with_visions(monkeypatch, lands=1, who="anglerfish")
    places = vnarr.vctx.load_places(vnarr.config.story_paths()["worldbuilding"])
    cues = {}
    for h in vnarr.vn.sample_divination()["happenings"]:
        cues.update(vnarr.vreach.topside_sensing(h.get("how_it_can_be_sensed") or [], places, "The Deep"))
    if not cues:   # the sample evening keeps to the shore: give it one that does not
        cues = {"Bright yarn unspools across the porch boards.": "A thin stir, far up."}
        monkeypatch.setattr(vnarr.vreach, "topside_sensing", lambda *a, **k: dict(cues))
    cue, edge = next(iter(cues.items()))
    settle = vvoice.settle
    monkeypatch.setattr(vnarr.vvoice, "settle", lambda sent, own, card: settle({**sent, vvoice.VISION: cue, "what_i_do": cue} if card.get("vision") else sent, own, card))
    ep, _, _ = harness._run(tmp_path, monkeypatch, residents=["anglerfish", "axolotl"], place="The Deep")
    said = next(t for t in _turns(ep, "anglerfish") if (t.get("card") or {}).get("vision"))["response"]
    assert next(b for b in said["own_boxes"] if b["key"] == vvoice.VISION)["text"] == cue
    assert said["what_i_do"] == edge


def test_a_mystery_keeps_both_sides_until_a_new_question_takes_its_place():
    import venus_world_passes as vworld
    source = [{"episode_id": "episode-001", "experience": "It hung there."}]
    kept = vworld.apply_growth_ops([], {"append": [{"text": "What holds it?", "experiences": source, **GAP}], "revise": [], "fade": []})
    assert vmys.against_the_ordinary(vworld.normalize_items(kept)) and shows(left_open=kept)["from"] == vmys.MOMENT
    newer = {"ordinarily": "It stays put.", "instead": "It rose."}
    revised, = vworld.apply_growth_ops(kept, {"append": [], "revise": [{"replace": [1], "text": "Where does it go?", "experiences": source, **newer}], "fade": []})
    assert {k: revised[k] for k in newer} == newer and "ordinarily" not in revised["history"][0]
    faded = vworld.apply_growth_ops(kept, {"append": [], "revise": [], "fade": [{"index": 1, "experiences": source}]})
    assert shows(left_open=faded)["from"] == vmys.KNOWN


def test_all_it_said_is_given_only_when_nobody_is_named():
    assert vmys.whole({"told": " A heartbeat,\n slow. "}, ["The Cat"]) == "A heartbeat, slow."
    assert vmys.whole({"told": "It scatters, catches."}, ["The Cat"]) == "It scatters, catches."
    for unfit in (None, {}, {"told": None}, {"told": " "}, {"told": "I was the cat."}):
        assert vmys.whole(unfit, ["The Cat", "The Octopus"]) is None


def test_the_tally_adds_nights_up_and_says_when_it_was_never_asked():
    means = {"choices": ["a greeting", "SHARES_IT"], "share": "SHARES_IT"}
    def ep(*cards):
        return {"residents": {"ada": {"name": "Ada", "resident_episode_transcript": [{"card": c} for c in cards]}, "bo": {"resident_episode_transcript": [{}]}}, "rounds": []}
    first = vmys.tally(ep({"vision": {"from": "others"}}, {"means": {**means, "chosen": "a greeting"}}, {"means": {**means, "chosen": None}}))
    assert first == {"ada": {"name": "Ada", "visions": 1, "chosen": {"a greeting": 1, "SHARES_IT": 0, "no answer that could be read": 1}, "given": 0, "came_across": 0}}
    quiet = vmys.tally(ep({"vision": {"from": "others"}}))["ada"]
    assert "never asked" in vmys.tally_lines([quiet])[-1]
    both = vmys.tally_lines([first["ada"], quiet])
    assert "Visions: 2." in both[0] and "  - a greeting: 1" in both and "  - SHARES_IT: 0" in both

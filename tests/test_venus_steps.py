"""A turn written in steps (tools/venus_steps.py; docs/writing-loop.md): that every box has one home and comes back in today's shape,
that nothing a turn says is lost on the way, and that a reply nobody can read never stops an evening. The model is stood in for
throughout: what these show is the carrying, never the writing."""
from __future__ import annotations

import copy
import json
import random
import re
import sys
import tomllib
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import config  # noqa: E402
import test_venus_narrator as evening  # noqa: E402
import turn_moments  # noqa: E402
import venus_chronicler as vchron  # noqa: E402
import venus_context as vctx  # noqa: E402
import venus_currents as currents  # noqa: E402
import venus_growth_contract as vgrowth  # noqa: E402
import venus_narrator as vnarr  # noqa: E402
import venus_night as vn  # noqa: E402
import venus_sheets as sheets  # noqa: E402
import venus_steps as steps  # noqa: E402
import venus_voice as vvoice  # noqa: E402

_, CHARACTERS = vn.load_characters()
CAST = vctx.extract_cast_entries((config.story_paths()["worldbuilding"] / "seed.md").read_text(encoding="utf-8"))
IN_STEPS = [who for who, c in CHARACTERS.items() if (c.get("voice") or {}).get("writes_in_steps")]
SMALL = {step for step, kind in steps.STEPS if kind != steps.PROSE}
WORDS = vctx.load_block_text(steps=True)
HEARD = [{"role": "system", "content": "SYSTEM"}, {"role": "user", "content": "The whole of an earlier turn.\n\nReturn JSON with:"},
         {"role": "assistant", "content": json.dumps({"meanwhile": "My tail lay quiet.", "move_to": "THE FAR SHORE", "how_it_feels_in_me": "A small gladness."})}]


def line(key, **values):
    return vctx._t({"block_text": WORDS, "block_text_used": set()}, key, **values)


def turn_of(who, moment, **state):
    """The moment as the Narrator would begin it (venus_narrator.in_its_own_way)."""
    c, common = CHARACTERS[who], {"resident_id": who, "mood": next(iter(CHARACTERS[who]["moods"]))}
    turn = dict(context_name=f"resident.{moment['turn']}", **common, conditions=moment["conditions"], card=moment["card"], memory_result=turn_moments._memories(who),
                **{f"{moment['turn']}_data": moment["data"]})
    return steps.begin({"name": CAST[who]["name"], "standing": vctx.assemble_context("resident.system", **common).blocks, "messages": copy.deepcopy(HEARD),
                        "situations": [None, steps.Given("EARLIER THE REEDS STOOD STILL.")], "feels_now": "THE FEELING IT ARRIVES WITH.", **state}, c, turn,
                       vvoice.boxes(c, moment["turn"], moment["card"]), moment["schema"])


def every_moment(whom=None):
    for who in whom or IN_STEPS:
        c = CHARACTERS[who]
        for moment in turn_moments.moments(who, c, vctx.resident_map.names(c)[0]):
            yield pytest.param(who, moment, id=f"{who}-{moment['name']}")


def filled(schema, rng):
    out = {}
    for name, shape in schema["properties"].items():
        kinds = shape.get("type") if isinstance(shape.get("type"), list) else [shape.get("type")]
        out[name] = rng.choice(shape["enum"]) if "enum" in shape else [f"note {n}" for n in range(6)] if "array" in kinds else False if "boolean" in kinds else "toward the far reeds"
    return out


class Gemma:
    """Answers every step the way it was asked to, and keeps what it was asked. `spoil(label, reply)` may ruin a reply."""
    def __init__(self, spoil=lambda label, reply: reply, seed=1):
        self.asked, self.spoil, self.rng = [], spoil, random.Random(seed)

    def __call__(self, label, messages, schema):
        if schema is None:
            last = messages[-1]["content"].split(line("writing_steps.several"))
            many = len(re.findall(r"^\d+\. ", last[1], re.M)) if len(last) == 2 else 0
            step = label.partition(".step")[2]
            reply = "\n".join(f"{n}. Said at {step}, number {n}." for n in range(1, many + 1)) or f"Said at {step}."
        else:
            reply = filled(schema, self.rng)
        reply = self.spoil(label, reply)
        self.asked.append((label, messages, schema, reply))
        return {"parsed": reply, "raw": {}, "seconds": 1.0}

    def steps(self):
        return [label.partition(".step")[2] for label, *_ in self.asked]

    def prompts(self):
        return {label.partition(".step")[2]: messages for label, messages, *_ in self.asked}


# ---- every box has one home, and comes back ----

@pytest.mark.parametrize("who, moment", every_moment(CHARACTERS))
def test_every_box_of_every_turn_is_at_home_in_exactly_one_step(who, moment):
    """The Jellyfish too, though it still fills in the whole form, so that nothing on any sheet is without a place."""
    own = {q["key"]: q for q in vvoice.boxes(CHARACTERS[who], moment["turn"], moment["card"])}
    known = [step for step, _ in steps.STEPS]
    for name, shape in moment["schema"]["properties"].items():
        inside = {k: v for k, v in shape["items"]["properties"].items() if k != "part"} if name == steps.AWAKE else {name: shape}
        for box, value in inside.items():
            step = steps.home(steps.box_of(box, value, own))
            assert step in known and ("enum" in value) == (step == "3b")


def test_the_two_tables_only_speak_of_steps_there_are():
    assert {step for step, _ in steps.HOMES} == {step for step, _ in steps.STEPS}
    assert {s for seen in steps.BLOCKS.values() for s in seen} <= {steps.NOVELIST, steps.WRITING, steps.ACT, *SMALL}


def test_a_box_with_no_home_or_with_two_stops_the_build(monkeypatch):
    with pytest.raises(ValueError, match="no_such_box.*at home in 0"):
        steps.home(steps.box_of("no_such_box", {"type": "string"}, {}))
    with pytest.raises(ValueError, match="at home in 0"):
        steps.home(steps.box_of("mine", {"type": "string"}, {"mine": {"key": "mine", "kind": "a new kind"}}))
    monkeypatch.setattr(steps, "HOMES", (*steps.HOMES, ("4", {"box": ("what_i_do",)})))
    with pytest.raises(ValueError, match="what_i_do.*at home in 2 steps .5, 4."):
        steps.home(steps.box_of("what_i_do", {"type": "string"}, {}))


@pytest.mark.parametrize("who, moment", every_moment())
def test_the_reply_comes_back_in_the_shape_the_one_form_would_have_brought(who, moment):
    gemma = Gemma()
    turn = turn_of(who, moment)
    got = turn.write(gemma, f"{who}.round1")["parsed"]
    assert list(got) == list(moment["schema"]["properties"]) and not vgrowth.validate_schema(got, moment["schema"])
    assert not turn.trouble
    # Each question answered once, each answer in its own place: no two boxes hold the same words.
    words = [q.answer for q in turn.asked if q.step not in SMALL]
    assert len(set(words)) == len(words) and all(json.dumps(got, ensure_ascii=False).count(w) == 1 for w in words)
    # The calls: the novelist, then each step that has something to ask, in order.
    here = {q.step for q in turn.asked}
    assert gemma.steps() == ["1", *(step for step, _ in steps.STEPS if step in here)]
    assert all(label.startswith(f"{who}.round1.step") for label, *_ in gemma.asked)


# ---- what each step is shown ----

@pytest.mark.parametrize("who, moment", every_moment())
def test_the_steps_of_prose_begin_with_the_same_words_to_the_letter(who, moment):
    """So that Gemma reads them once. All that differs comes after the end of the moment."""
    gemma = Gemma()
    turn = turn_of(who, moment)
    turn.write(gemma, "x.round1")
    prose = [m for _, m, schema, _ in gemma.asked if schema is None]
    assert len({m[0]["content"] for m in prose}) == 1 and all(m[1]["content"].startswith(turn.opening()) for m in prose)
    assert turn.opening().endswith(turn.where.parts["body"].strip()), "what just reached it stands last"
    for before, after in zip(prose, prose[1:]):   # what is already written only ever grows at its end
        held = before[1]["content"][len(turn.opening()):].partition(line("writing_steps.written"))[2].split(line("writing_steps.several"))[0].split(line("writing_steps.one"))[0]
        assert held.strip() in after[1]["content"]


# Lines of the one form that no step shows. Each has its reason, and docs/writing-loop.md says the same.
LEFT_OUT = {
    r"- Return only valid JSON.*": "a step of prose asks for none",
    r"## .*": "headings of the one form's own pieces",
    r"\*\*Writing as .* right now\*\*|\*\*Before you answer:\*\*|Return JSON with:": "headings of the one form, whose lines now stand under others",
    r"Respond to this round as .*|You are in a direct exchange with another resident\..*": "the opening of the writing steps says who is writing and where it stands",
    r"\*\*Where things stand:\*\* .*": "the moment says it in full",
    r"\*\*How this evening finds your body:\*\* .*": "the feeling it arrives with says this, and moves on with it",
    r"- `notices`: an array with one object.*|- `notice`: its integer number\.": "code numbers what was caught",
    r"- `awake_parts`: one entry for each part.*": "each awake part is asked by itself, by name",
}


def told(text):
    """A line of today's turn without the box it is for, and with the few words changed that spoke of a box there is not. Of how
    feeling moves its sentences, only the creature's own part is kept, for the novelist."""
    text = re.sub(r"^- `\w+`: ", "", text)
    text = re.sub(r" Answer it for yourself in `what_this_place_is_to_me`, saying .*", "", text)   # asked with its question instead: test_how_a_place_is_answered
    for was, now in (("in every box below.", "in everything you write here."), (" (`notices` should be `[]`)", "")):
        text = text.replace(was, now)
    return text.partition(" let the sentences turn with it. ")[2] or text


@pytest.mark.parametrize("who, moment", every_moment())
def test_every_line_of_the_one_form_reaches_a_step_or_is_on_the_written_list(who, moment):
    gemma, form = Gemma(), turn_moments.assembled(who, moment, next(iter(CHARACTERS[who]["moods"]))).verbatim
    turn = turn_of(who, moment)
    turn.write(gemma, "x.round1")
    seen = "\n".join(m["content"] for _, messages, *_ in gemma.asked for m in messages).lower()
    marked = {**{q.box: q for q in turn.asked}}
    lost, caught = [], moment["data"].get("notices")
    for text in filter(None, map(str.strip, form.splitlines())):
        if told(text).lower() in seen or any(re.fullmatch(p, text) for p in LEFT_OUT):
            continue
        if text.startswith("- `how_i_read_it`") and moment["turn"] == "round" and not caught:
            continue   # nothing was caught, so there is nothing to ask it of
        # The few lines whose words were allowed to change: each part of it that no mark touches is there.
        box = re.match(r"- `(\w+)`: ", text)
        if box and box[1] in marked and any(mark in marked[box[1]].ask for mark in ("[[",)):
            whole = [p for p in re.split(r"\[\[.*?\]\]", marked[box[1]].ask) if p.strip(" .")]
            if all(p.strip().lower() in seen for p in whole):
                continue
            # What several parts are asked in the same words is asked once for them all, in the words the sheet has for that.
            once = marked[box[1]].for_all
            if once and sum(q.box == box[1] for q in turn.asked) > 1 and all(p.strip().lower() in seen for p in re.split(r"\[\[.*?\]\]", once) if p.strip()):
                continue
        lost.append(text)
    assert not lost


STAYING = "round-staying"


def moment_of(who, name):
    return next(m for m in turn_moments.moments(who, CHARACTERS[who], vctx.resident_map.names(CHARACTERS[who])[0]) if m["name"] == name)


@pytest.mark.parametrize("who, moment", every_moment())
def test_nothing_a_step_says_points_at_something_that_is_not_there(who, moment):
    """No mark is left showing, no gap unfilled, and a step of prose names no box and asks for no form."""
    gemma = Gemma()
    turn_of(who, moment).write(gemma, "x.round1")
    boxes = {q.box for q in turn_of(who, moment).asked}
    for label, messages, schema, _ in gemma.asked:
        prompt = "\n".join(m["content"] for m in messages).replace(HEARD[1]["content"], "")
        assert "[[" not in prompt and "]]" not in prompt and not re.search(r"\{\w+\}", prompt), label
        named = set(re.findall(r"`(\w+)`", prompt)) & boxes
        shown = set(schema["properties"]) if schema else set()
        if schema is None:
            assert not named and "JSON" not in prompt and "null" not in prompt, label
        elif label.endswith("step6"):   # it may only name what it asks for, or what it is shown
            assert named <= shown | {name for name in boxes if f"\n`{name}`: " in prompt}, label
        paragraphs = [p for p in prompt.split("\n\n") if len(p) > 40]
        assert len(paragraphs) == len(set(paragraphs)), (label, [p for p in paragraphs if paragraphs.count(p) > 1])


def test_what_was_chosen_is_said_plainly_and_shown_to_the_form_by_the_name_its_words_use():
    moment = moment_of("cat", "round-from-elsewhere-sign")
    for chosen, said in (("follow", "You have chosen to go after what reached you from elsewhere, so show yourself actually setting out that way."), ("stay", "You have chosen to let what reached you from elsewhere pass, so stay with what you are doing here.")):
        gemma = Gemma(lambda label, reply: {"do_i_follow": chosen} if label.endswith("step3b") else reply)
        got = turn_of("cat", moment).write(gemma, "cat.round1")["parsed"]
        prompts = gemma.prompts()
        assert got["do_i_follow"] == chosen and said in prompts["5"][1]["content"] and prompts["5"][1]["content"].count("You have chosen") == 1
        assert f"`do_i_follow`: {chosen}" in prompts["6"][1]["content"] and "You have chosen" not in prompts["4"][1]["content"]


def test_what_a_gesture_is_for_is_told_to_the_act_and_to_nothing_else():
    who = next(w for w in IN_STEPS if CHARACTERS[w].get("mysteries"))
    gemma = Gemma()
    turn = turn_of(who, moment_of(who, "exchange-something-to-share"))
    got = turn.write(gemma, "x.exchange.ex1.b1")["parsed"]
    means = f"**What you mean by it:** {got[vvoice.MEANS]}"
    assert [step for step, m in gemma.prompts().items() if means in m[1]["content"]] == ["5"]


def test_only_the_novelist_hears_how_feeling_moves_the_sentences_and_only_the_writing_sees_the_notes():
    gemma = Gemma()
    turn_of("cat", moment_of("cat", "round-staying")).write(gemma, "cat.round1")
    moves, shown = CHARACTERS["cat"]["voice"]["feeling_moves"], {step: m[1]["content"] for step, m in gemma.prompts().items()}
    ways = [str(w) for w in (moves.values() if isinstance(moves, dict) else moves if isinstance(moves, list) else [moves])]
    assert [s for s, text in shown.items() if ways[0] in text] == ["1"]
    assert [s for s, text in shown.items() if "- note 0\n- note 1" in text] == ["2", "3", "4", "5"]


def headed(prompt, start, end):
    return prompt.partition(line(f"writing_steps.{start}"))[2].partition(line(f"writing_steps.{end}"))[0]


def test_how_a_place_is_answered_is_said_where_it_is_asked_and_nowhere_else():
    for who in IN_STEPS:
        gemma = Gemma()
        turn = turn_of(who, moment_of(who, "round-a-place-just-written"))
        turn.write(gemma, "x")
        said = [step for step, m in gemma.prompts().items() if "Answer it for yourself" in m[1]["content"]]
        assert said == ["2"] and "Answer it for yourself" not in turn.opening() and "so \"" in turn.opening()
        assert "what this place is to you. Answer it for yourself; your answer may differ from what is above, and it is the one that stays." in gemma.prompts()["2"][1]["content"]


def test_the_places_are_named_in_one_line_and_only_those_with_something_written_are_drawn_out(monkeypatch):
    moment, all_named = moment_of("cat", STAYING), "**Places you know of:** " + "; ".join(vctx.resident_map.names(CHARACTERS["cat"])) + "."
    def shown(moment):
        gemma = Gemma()
        turn = turn_of("cat", moment)
        turn.write(gemma, "x")
        return turn, {step: "\n\n".join(m["content"] for m in messages) for step, messages in gemma.prompts().items()}
    turn, prompts = shown(moment)
    assert [step for step, text in prompts.items() if all_named in text] == ["5", "6"] and not any(f"### {place}\n" in text for text in prompts.values() for place in vctx.resident_map.names(CHARACTERS["cat"]))
    act = prompts["5"]
    assert act.partition(all_named)[0].rstrip().endswith(turn.opening()) and act.partition(all_named)[2].lstrip().startswith(line("writing_steps.written")), "just above what it has written so far"
    assert all(act.index(turn.card[x]) > act.index(line("writing_steps.written")) for x in ("attitude", "habit") if turn.card.get(x))

    entries = vctx.resident_map.entries(CHARACTERS["cat"], "cat")
    entries[1]["knowledge"] = [{"description": "The boards here hold the day's warmth."}]
    monkeypatch.setitem(CHARACTERS["cat"]["world"], "known_places", entries)
    read = vctx.load_characters
    monkeypatch.setattr(vctx, "load_characters", lambda wb: (lambda shared, them: (shared, {**them, "cat": {**them["cat"], "world": {**them["cat"]["world"], "known_places": entries}}}))(*read(wb)))
    act = shown(moment)[1]["5"]
    assert all_named in act and sum(f"### {x['place']}\n" in act for x in entries) == 1 and f"### {entries[1]['place']}\n- The boards here hold the day's warmth." in act
    for x in entries:
        x["knowledge"] = [{"description": f"Damp, at {x['place']}."}]
    act = shown(moment)[1]["5"]
    assert "Places you know of" not in act and all(f"### {x['place']}\n- Damp" in act for x in entries)
    met = shown(moment_of("cat", "exchange-first"))[1]
    assert not any("Places you know of" in text or "Damp, at" in text for text in met.values()), "a meeting never asks where to go"


@pytest.mark.parametrize("who, moment", every_moment(CHARACTERS))
def test_a_question_that_may_be_left_empty_says_so_in_the_one_word_that_is_taken_for_it(who, moment):
    """And no other question offers that word. The marks of a sheet never show."""
    c = CHARACTERS[who]
    own = vvoice.boxes(c, moment["turn"], moment["card"])
    assert "[[" not in "".join(vvoice.ask_lines(lambda key, **v: "", own, place, moment["card"]) for place in (*sheets.PLACES, vvoice.FIRST))
    if who not in IN_STEPS:
        return
    turn = turn_of(who, moment)
    for q in turn.asked:
        if q.step not in SMALL:
            words = turn._word(q)
            assert ("write only: nothing." in words) == q.may_be_empty, q.box


@pytest.mark.parametrize("who, moment", every_moment())
def test_no_finished_question_of_a_step_offers_an_empty_answer_as_the_form_does(who, moment):
    """Read as it will be asked, so that new words on any sheet are caught, whoever writes them."""
    gemma = Gemma()
    turn_of(who, moment).write(gemma, "x")
    for label, messages, schema, _ in gemma.asked:
        if schema is None:
            words = messages[-1]["content"].rpartition(line("writing_steps.several") if line("writing_steps.several") in messages[-1]["content"] else line("writing_steps.one"))[2]
            assert words.strip() and not re.search(r"`null`|\bnull\b|nothing at all", words), (label, words)


def with_arms(*groups):
    """The Octopus in a later round, with these arms awake, each near a thing of its own."""
    moment, names = copy.deepcopy(moment_of("octopus", STAYING)), {" and ".join(g): list(g) for g in groups}
    moment["card"]["body"].update(awake=list(names), teams=names, near={name: f"a wet pebble {n}" for n, name in enumerate(names)})
    moment["card"]["body"].pop("forgotten", None)
    moment["schema"] = vvoice.with_boxes(vn.round_schema(2, []), vvoice.boxes(CHARACTERS["octopus"], "round", moment["card"]), moment["card"])
    return moment, list(names)


def silent(some, turn):
    """A stand-in whose parts `some` answer that nothing of it reaches them."""
    numbers = [n for n, q in enumerate((q for q in turn.asked if q.step == "3"), 1) if q.part in some]
    return Gemma(lambda label, reply: re.sub(rf"^({'|'.join(map(str, numbers))})\. .*", r"\1. Nothing.", reply, flags=re.M) if label.endswith("step3") else reply)


def test_two_of_four_arms_with_nothing_to_tell_leave_no_trace_on_the_page_and_go_on_near_their_things():
    arms = CHARACTERS["octopus"]["self"]["parts"]
    moment, names = with_arms(*([a] for a in arms[:4]))
    turn = turn_of("octopus", moment)
    gemma = silent(names[1:3], turn)
    got = turn.write(gemma, "x")["parsed"]
    assert [x["what_this_arm_is_at"] is None for x in got[steps.AWAKE]] == [False, True, True, False]
    assert not vgrowth.validate_schema(got, moment["schema"]) and not turn.trouble
    # Nothing of them in the steps after, in the night, or among what is kept for the page.
    assert not any("Nothing." in m[1]["content"] for step, m in gemma.prompts().items() if step not in "123")
    told = steps.night([HEARD[1], {"role": "assistant", "content": json.dumps(got)}], [steps.Given("IT WAS DIM.")], turn.say, turn.off_page, turn.says_whose)
    assert "Nothing" not in told and "None" not in told and not any(arm in told.lower() for arm in names)
    kept = vvoice.settle(got, turn.own, moment["card"])["own_boxes"]
    assert [b["part"] for b in kept if b.get("part")] == [names[0], names[3]]
    # Lost track of, each goes on with what it was said to be at, or near the thing it was near.
    card = lambda key, **v: vctx.block_text_line(f"voice_card.{key}", **v)
    at = vvoice.what_parts_are_at(card, CHARACTERS["octopus"], moment["card"], kept)
    assert list(at) == names and at[names[0]].startswith("Said at 3") and at[names[1]] == card("part_only_near", thing="a wet pebble 1")
    later, _ = with_arms([arms[5]])
    later["card"]["body"]["forgotten"] = {"part": names[1], "was": at[names[1]]}
    gemma = Gemma()
    turn_of("octopus", later).write(gemma, "x")
    assert "has gone on without you all this while. It has been feeling its way about near a wet pebble 1." in gemma.prompts()["2"][1]["content"]


def asked_in(prompt):
    return prompt[1]["content"].rpartition(line("writing_steps.several"))[2].strip()


def test_what_several_arms_are_asked_is_asked_once_and_each_arm_is_a_number_and_a_name():
    arms = CHARACTERS["octopus"]["self"]["parts"]
    whole = next(q for q in CHARACTERS["octopus"]["questions"]["round"] if q.get("ask_for_all"))
    begins, together = whole["ask_for_all"].split("**")[1], "Arms named together are at one thing between them."
    moment, names = with_arms(*([a] for a in arms[:4]))
    turn, gemma = turn_of("octopus", moment), None
    gemma = silent(names[1:2], turn)
    got = turn.write(gemma, "x")["parsed"][steps.AWAKE]
    words = asked_in(gemma.prompts()["3"])
    before = sum(q.step == "3" and not q.part for q in turn.asked)
    assert "write only: nothing." in words.partition(f"**{begins}**")[2].split("\n")[0], "each may have nothing to tell, and is told how to say so"
    assert before > 1 and words.count(f"**{begins}**") == 1 and together not in words and "[[" not in words
    assert words.partition(f"\n\n**{begins}**")[2].split("\n")[1:] == [f"{n}. {arm[0].upper()}{arm[1:]}." for n, arm in enumerate(names, before + 1)]
    # Read back by number, past the questions that come before them.
    assert [x["what_this_arm_is_at"] for x in got] == [None if n == 1 else f"Said at 3, number {before + 1 + n}." for n in range(4)]

    moment, names = with_arms(arms[:1], arms[1:3], arms[3:6])
    gemma = Gemma()
    turn_of("octopus", moment).write(gemma, "x")
    assert asked_in(gemma.prompts()["3"]).count(together) == 1


def test_one_arm_is_asked_the_whole_question_alone_in_a_turn_or_when_a_step_has_to_be_asked_piece_by_piece():
    arms = CHARACTERS["octopus"]["self"]["parts"]
    moment, _ = with_arms(arms[:1])
    gemma, turn = Gemma(), turn_of("octopus", moment)
    turn.write(gemma, "x")
    last = asked_in(gemma.prompts()["3"]).splitlines()[-1]
    assert re.match(r"\d+\. \w", last) and "this arm went on by itself" in last and "These arms" not in gemma.prompts()["3"][1]["content"]

    moment, names = with_arms(arms[:1], arms[1:3])
    spoilt, turn = Gemma(lambda label, reply: "no numbers" if label.endswith((".step3", ".step3.again")) else reply), turn_of("octopus", moment)
    got = turn.write(spoilt, "x.round1")["parsed"][steps.AWAKE]
    alone = [m[1]["content"].rpartition(line("writing_steps.one"))[2].strip() for step, m in spoilt.prompts().items() if step.startswith("3.q")]
    assert alone[-2:] == [turn._word(q) for q in turn.asked if q.part] and all("this arm went on by itself" in x for x in alone[-2:])
    assert ["as if they were one: while" in x for x in alone[-2:]] == [False, True] and all(x["what_this_arm_is_at"] for x in got) and [x["part"] for x in got] == names


def test_a_question_asked_once_for_all_never_runs_into_the_ones_around_it():
    """Any creature's, wherever it stands in a step, and with a second question asked of each part."""
    turn = turn_of("octopus", moment_of("octopus", STAYING))
    ask = lambda box, part=None, **more: steps.Question(box, "3", f"{box}?", part=part, **more)
    listed = turn._listed([ask("a"), ask("b", "this rim", for_all="**All.**"), ask("b", "that rim", for_all="**All.**"), ask("c", "this rim"), ask("c", "that rim"), ask("d")])
    assert listed == "1. A?\n\n**All.**\n2. This rim.\n3. That rim.\n\n4. This rim: c?\n5. That rim: c?\n6. D?"


def test_a_question_for_all_the_parts_needs_parts():
    c = copy.deepcopy(CHARACTERS["cat"])
    c["questions"]["round"][0]["ask_for_all"] = "All of you: what?"
    with pytest.raises(ValueError, match="ask_for_all"):
        sheets.check("cat", c)


def test_arriving_never_asks_after_each_arm_as_well():
    turn = turn_of("octopus", moment_of("octopus", "round-arriving"))
    assert turn.schema["properties"].get("what_my_arms_meet") and steps.AWAKE not in turn.schema["properties"] and not any(q.part for q in turn.asked)
    assert turn.card.get("busy")


# ---- when a step can't be read ----

def test_how_numbered_answers_are_read():
    read = steps.answers_in
    assert read("1. One.\n2. Two,\nand more.\n\n3. Three.", 3) == ["One.", "Two,\nand more.", "Three."]
    assert read("**1.** One.\n2) Two.", 2) == ["One.", "Two."]
    assert read("1. One.\n2.", 2) == ["One.", ""]
    for wrong in ("1. One.", "1. One.\n3. Three.", "2. Two.\n1. One.", "Here they are:\n1. One.\n2. Two.", "1. One.\n2. Two.\n3. Three.", "", None, "One. Two."):
        assert read(wrong, 2) is None, wrong
    assert read("Only this.", 1) == ["Only this."] == read("1. Only this.", 1) and read("3.5 rings on the water.", 1) == ["3.5 rings on the water."]
    assert steps.is_nothing(" *Nothing.* ") and not steps.is_nothing("Nothing here but rain.")


def test_a_misnumbered_step_is_asked_again_then_question_by_question():
    drop = lambda text: re.sub(r"^2\. ", "", text, flags=re.M)
    once = Gemma(lambda label, reply: drop(reply) if label.endswith("step4") else reply)
    turn = turn_of("cat", moment_of("cat", STAYING))
    whole = turn_of("cat", moment_of("cat", STAYING)).write(Gemma(), "cat.round1")["parsed"]
    got = turn.write(once, "cat.round1")["parsed"]
    assert once.steps()[once.steps().index("4"):][:2] == ["4", "4.again"] and list(got) == list(whole) and all(got.values() or [])
    assert turn.trouble == {"step asked again: answers missing or misnumbered": 1}

    twice, turn = Gemma(lambda label, reply: drop(reply) if ".step4" in label and ".q" not in label else reply), turn_of("cat", moment_of("cat", STAYING))
    got = turn.write(twice, "cat.round1")["parsed"]
    many = sum(q.step == "4" for q in turn.asked)
    assert [s for s in twice.steps() if s.startswith("4")] == ["4", "4.again", *(f"4.q{n}" for n in range(1, many + 1))]
    assert got["how_my_body_shows_it"] == f"Said at 4.q{many}." and turn.trouble["step asked one question at a time"] == 1
    assert "Said at 4.q1." in twice.prompts()["4.q2"][1]["content"], "each sees the answers before it, as they would among them"


def test_an_empty_answer_is_asked_once_more_then_left_empty_and_an_empty_act_asks_for_no_form():
    empty = lambda label, reply: re.sub(r"^2\. .*", "2.", reply, flags=re.M) if label.endswith("step5") else "" if ".step5.q2" in label else reply
    gemma, turn = Gemma(empty), turn_of("cat", moment_of("cat", STAYING))
    got = turn.write(gemma, "cat.round1")["parsed"]
    assert got["what_i_do"] == "" and "move_to" not in got and gemma.steps()[-2:] == ["5", "5.q2.again"]
    assert turn.trouble == {"question asked again: empty": 1, "question left empty": 1}


def test_nothing_is_an_answer_only_where_a_box_may_be_empty():
    gemma, turn = Gemma(lambda label, reply: re.sub(r"^(\d\.) .*", r"\1 Nothing.", reply, flags=re.M) if isinstance(reply, str) else reply), turn_of("cat", moment_of("cat", STAYING))
    got = turn.write(gemma, "cat.round1")["parsed"]
    shapes = moment_of("cat", STAYING)["schema"]["properties"]
    may = {name for name, shape in shapes.items() if isinstance(shape.get("type"), list) and name != "move_to"}
    assert {"what_i_wonder", vvoice.HABIT} & may and all(got[name] is None for name in may)
    assert got["how_it_feels_in_me"] == "Nothing." and not turn.trouble


def test_a_turn_goes_on_without_a_novelist_or_a_choice_or_a_form():
    for broken, left, words in (("step1", None, "written without the novelist"), ("step3b", "do_i_follow", "choice left out"), ("step6", "move_to", "form left out")):
        gemma, turn = Gemma(lambda label, reply: None if f".{broken}" in f".{label.partition('.round1.')[2]}" else reply), turn_of("cat", moment_of("cat", "round-from-elsewhere-sign"))
        got = turn.write(gemma, "cat.round1")["parsed"]
        assert gemma.steps().count(broken[4:] + ".again") == 1 and turn.trouble[words] == 1
        assert set(turn_of("cat", moment_of("cat", "round-from-elsewhere-sign")).schema["properties"]) - set(got) == ({left} if left else set())
    spoilt = Gemma(lambda label, reply: {"do_i_follow": "perhaps"} if ".step3b" in label else reply)
    assert "do_i_follow" not in turn_of("cat", moment_of("cat", "round-from-elsewhere-sign")).write(spoilt, "x")["parsed"]


def test_a_lost_connection_is_left_to_the_engine():
    def gone(label, messages, schema):
        raise ConnectionError("gone")
    with pytest.raises(ConnectionError):
        turn_of("cat", moment_of("cat", STAYING)).write(gone, "x")


# ---- the night as prose ----

def test_the_night_is_told_from_the_conversation_and_leaves_out_what_was_for_code():
    say = lambda key, **v: line(f"writing_steps.{key}", **v)
    turn, small = steps.Given, {"role": "user", "content": "A SMALL CALL, WITH ITS ASKING"}
    held = {"role": "assistant", "content": json.dumps({"inquire": ["LOOK"], "what_i_make_of_it": "Damp, and a little sweet.", "awake_parts": [{"part": "left arm", "what_it_is_at": "Turning a cap."}],
                                                         "notices": [{"notice": 1, "how_i_read_it": "Only rain."}], "gathering": "HOW", "do_i_follow": "FOLLOW", "mine": "OFF THE PAGE", "pulling_away": True})}
    told = steps.night([*HEARD, small, held], [None, turn("THE SITUATION"), None, turn("WHAT IT MET", steps.SMALL)], say, frozenset({"mine"}))
    assert told == ("THE SITUATION\n\n**What you did and thought:** My tail lay quiet. A small gladness.\n\nWHAT IT MET\n\n"
                    "**What you did and thought:** Damp, and a little sweet. Left arm: Turning a cap. Only rain.")
    whole = steps.night([*HEARD, small, held], [None, turn("THE SITUATION"), None, turn("WHAT IT MET", steps.SMALL)], say, says_whose=frozenset({"what_it_is_at"}))
    assert "a little sweet. Turning a cap. Only rain." in whole and "Left arm" not in whole
    assert steps.says_whose(CHARACTERS["octopus"]) and not steps.says_whose(CHARACTERS["jellyfish"]), "the Jellyfish's edges keep their names"


def test_the_last_turns_begin_where_a_turn_does_and_an_instant_belongs_to_the_turn_it_leads_into():
    say, turn = lambda key, **v: line(f"writing_steps.{key}", **v), steps.Given
    quick = [{"role": "user", "content": "WITH ITS ASKING"}, {"role": "assistant", "content": json.dumps({"my_body_did": "MY FUR ROSE."})}]
    messages = [*HEARD, *quick, *HEARD[1:], *HEARD[1:], *HEARD[1:]]
    given = [None, turn("FIRST"), None, turn("THE INSTANT", steps.LEADS), None, turn("SECOND"), None, turn("A SMALL THING", steps.SMALL), None, turn("THIRD")]
    two = steps.night(messages, given, say, last=2)
    assert two.startswith("THE INSTANT\n\nSECOND") and "A SMALL THING" in two and "THIRD" in two
    assert "MY FUR ROSE." not in steps.night(messages, given, say), "the turn it leads into tells it"
    # The instant just before a turn that is still being written is there too.
    now = steps.night([*HEARD, *quick], given[:4], say, last=1)
    assert now.startswith("FIRST") and now.endswith("THE INSTANT")


@pytest.mark.parametrize("who", list(CHARACTERS))
def test_every_box_that_is_a_choice_or_only_for_code_stays_out_of_the_prose(who):
    c, off = CHARACTERS[who], steps.off_page(CHARACTERS[who])
    schemas = [m["schema"] for m in turn_moments.moments(who, c, vctx.resident_map.names(c)[0])]
    schemas.append(vvoice.with_boxes(vn.evening_schema(["The Dock"]), vvoice.boxes(c, "opening", {}), {}, action="my_opening"))
    for schema in schemas:
        for name, shape in schema["properties"].items():
            kinds = shape.get("type") if isinstance(shape.get("type"), list) else [shape.get("type")]
            if "enum" in shape or "boolean" in kinds or name == "move_to" or name in off:
                assert name in steps.NOT_PROSE | off, name


# ---- in an evening ----

WHO = ["cat", "octopus", "inkblob"]


def an_evening(tmp_path, monkeypatch, on=True, spoil=lambda label, reply: reply, who=WHO, seed=7, sheets_say=True, place="The Dock"):
    """A whole stand-in evening. Every prompt that was sent, and what came of it."""
    monkeypatch.setattr(config, "writing_loop_settings", lambda: {"on": on})
    if not sheets_say:
        read = vctx.load_characters
        def without(worldbuilding):
            shared, all_of_them = copy.deepcopy(read(worldbuilding))
            for c in all_of_them.values():
                c["voice"].pop("writes_in_steps", None)
            return shared, all_of_them
        monkeypatch.setattr(vctx, "load_characters", without)
    rng, gemma, asked = random.Random(seed), Gemma(spoil), []

    def fill(shape, key=""):
        kinds = [k for k in (shape["type"] if isinstance(shape.get("type"), list) else [shape.get("type")]) if k != "null"]
        kind = kinds[0] if kinds else None
        if "enum" in shape:
            return rng.choice([x for x in shape["enum"] if x is not None])
        if kind == "object":
            return {k: fill(v, k) for k, v in (shape.get("properties") or {}).items()}
        if kind == "array":
            return [fill(shape.get("items") or {"type": "string"}, key) for _ in range(max(shape.get("minItems", 0), 1))]
        return shape.get("minimum", 1) if kind in ("integer", "number") else False if kind == "boolean" else f"<{key}>"

    def caller(label, messages, schema):
        asked.append((label, copy.deepcopy(messages)))
        if ".step" in label:
            return gemma(label, messages, schema)
        if label.startswith("narrator.navigation"):
            return {"parsed": evening.navigation_reply(schema, place), "raw": {}, "seconds": 0}
        if label.startswith("narrator.first_contact"):
            return {"raw": {}, "seconds": 0, **evening.first_contact_stub(messages)}
        got = fill(schema)
        if isinstance(got.get("notices"), list):
            got["notices"] = [{**x, "notice": n} for n, x in enumerate(got["notices"], 1) if isinstance(x, dict)] or got["notices"]
        if "move_to" in got:
            got["move_to"] = None
        if label.startswith("narrator.judge"):
            got.update(exchanges=[{"participants": who[:2], "place": place, "focus": "each other", "why": "one turns toward the other"}], holding_checks=[], contests=[])
        for o in got.get("outcomes") or []:
            o.update(new_place=place, conditions_add=[], conditions_clear=[])
        got = spoil(label, got)
        return {"parsed": got, "raw": {}, "seconds": 0}

    story = tmp_path / "story"
    (story / "memories").mkdir(parents=True), (story / "state").mkdir()
    (story / "state" / "ledger.json").write_text(json.dumps(vchron.default_ledger()))
    div = json.loads((config.story_paths()["worldbuilding"].parent / "fixtures" / "sample-divination.json").read_text(encoding="utf-8"))
    result = vnarr.run_episode(divination=div, source_label="stand-in", episode_num=1, seed=seed, residents_override=who, no_embed=True, caller=caller, story_dir=story, out_dir=tmp_path / "out", verbose=False)
    return asked, result, tmp_path / "out"


def test_an_evening_in_steps_leaves_the_same_kind_of_night_behind(tmp_path, monkeypatch):
    asked, result, out = an_evening(tmp_path, monkeypatch)
    labels = [label for label, _ in asked]
    assert not [x for x in labels if re.fullmatch(rf"({'|'.join(WHO)})\.(round\d+|exchange\.\w+\.b\d+)", x)], "no round or meeting is asked for as one form"
    assert any(".exchange." in x and x.endswith(".step5") for x in labels)
    assert {f"{w}.opening" for w in WHO} | {f"{w}.journal" for w in WHO} <= set(labels), "the opening and the journal stay as they are"
    turns = [t for w in WHO for t in result["residents"][w]["resident_episode_transcript"] if t.get("stage", t.get("phase", "")) or t.get("card")]
    noted = [t for t in turns if (t.get("card") or {}).get("director_notes")]
    assert len(noted) == len(result["writing_steps"]) and noted[0]["card"]["director_notes"] == [f"note {n}" for n in range(6)]
    # Its own turn is kept as ever: the whole form as it would have been sent, and one reply under today's names.
    journal = next(m for label, m in asked if label == "cat.journal")
    assert sum("`what_i_do`" in m["content"] for m in journal if m["role"] == "user") >= 2 and all("note 0" not in m["content"] for m in journal)
    replies = [json.loads(m["content"]) for m in journal if m["role"] == "assistant"]
    assert any("what_i_do" in r and "how_it_feels_in_me" in r for r in replies)
    kept = sorted((out / "steps").glob("*.txt"))
    assert len(kept) == sum(len(t["calls"]) for t in result["writing_steps"]) and "note 0" in kept[0].read_text(encoding="utf-8")
    assert "every step was read the first time" in steps.summary(result["writing_steps"])
    # The feeling it left the last turn with is the one it brings to the next.
    second = next(m for label, m in asked if label == "cat.round2.step2")[1]["content"]
    assert "**The feeling you come into it with:** Said at 4, number" in second and "The feeling you come into it with:** Said" not in next(m for label, m in asked if label == "cat.round1.step2")[1]["content"]


def test_the_night_never_asks_again_what_a_small_call_asked(tmp_path, monkeypatch):
    """A lost part, a body's first answer, sharing a vision: each stays in the conversation as it was sent, and stands in the night
    without its asking."""
    monkeypatch.setattr(vnarr.vmis, "choose", lambda dice, roll, chars, speaker, who, earlier, answered=False: {"mechanic": "body_first", "speaker": speaker, "listener": who, "sure_it_landed": False})
    pick, reaches = vnarr.vdice.Dice._pick, vnarr.vdice.Dice.venus_reaches
    monkeypatch.setattr(vnarr.vdice.Dice, "_pick", lambda self, kind, *a, **k: "1" if kind == "whose gesture is rolled" else pick(self, kind, *a, **k))
    def rolled(self, resident, **k):
        roll = reaches(self, resident, **k)
        roll.outcome = "reached"
        return roll
    monkeypatch.setattr(vnarr.vdice.Dice, "venus_reaches", rolled)
    share = CHARACTERS["anglerfish"]["mysteries"]["share"]
    spoil = lambda label, reply: {**reply, vvoice.MEANS: share} if isinstance(reply, dict) and vvoice.MEANS in reply else reply
    told_without = {"inquire": "**What it has been doing without you:**", "first": "Your body is already moving.", "mystery": "went out to them in your light."}
    seen = set()
    for seed in range(7, 13):
        asked, _, _ = an_evening(tmp_path / str(seed), monkeypatch, spoil=spoil, who=["anglerfish", "octopus"], seed=seed, place="The Deep")
        small = {label.split(".")[0] + "." + label.rpartition(".")[2] for label, _ in asked}
        for label, messages in asked:
            if ".step" not in label:
                continue
            who, words = label.split(".")[0], messages[-1]["content"]
            night = headed(words, "just_before_heading", "moment_heading") if label.endswith(".step1") else headed(words, "night_heading", "how_heading")
            assert "JSON" not in night and not re.search(r"`\w+`", night), (label, re.findall(r".*`\w+`.*", night))
            assert words.count("<my_body_did>") == words.count("**Your body had already answered:** <my_body_did>"), label
            seen |= {kind for kind, text in told_without.items() if f"{who}.{kind}" in small and text in night}
        if seen == set(told_without):
            break
    assert seen == set(told_without)


def test_a_small_call_that_came_to_nothing_leaves_nothing_in_the_night(tmp_path, monkeypatch):
    """Its message is taken out of the conversation, so what was kept beside it may not stand beside the next one."""
    monkeypatch.setattr(vnarr.vmis, "choose", lambda dice, roll, chars, speaker, who, earlier, answered=False: {"mechanic": "body_first", "speaker": speaker, "listener": who, "sure_it_landed": False})
    asked, _, _ = an_evening(tmp_path, monkeypatch, spoil=lambda label, reply: {} if label.endswith(".first") else reply)
    refused = {label.split(".")[0] for label, _ in asked if label.endswith(".first")}
    nights = [headed(m[1]["content"], "night_heading", "how_heading") for label, m in asked if label.split(".")[0] in refused and label.endswith(".step2")]
    assert refused and len(nights) > 2 and not any("All at once, before you can tell" in night for night in nights)
    assert "**Where you are:**" in nights[-1]


def test_an_arm_left_empty_goes_on_near_its_thing_until_it_is_asked_itself(tmp_path, monkeypatch):
    nothing = lambda label, reply: re.sub(r"^(\d+)\. .*", r"\1. Nothing.", reply, flags=re.M) if label.startswith("octopus") and label.endswith("step3") else reply
    pick = vnarr.vdice.Dice._pick
    monkeypatch.setattr(vnarr.vdice.Dice, "_pick", lambda self, kind, who, odds, *a, **k: sheets.LOST_TRACK if kind == "what comes back" and sheets.LOST_TRACK in odds else pick(self, kind, who, odds, *a, **k))
    went_on = []
    for seed in range(7, 13):
        _, result, _ = an_evening(tmp_path / str(seed), monkeypatch, spoil=nothing, seed=seed)
        turns = result["residents"]["octopus"]["resident_episode_transcript"]
        assert "Nothing." not in json.dumps([t.get("response") for t in turns])
        went_on += [back["was_before"] for t in turns if (back := ((t.get("card") or {}).get("body") or {}).get("forgotten"))]
        if went_on:
            break
    assert went_on and all(x.startswith("It has been feeling its way about near ") for x in went_on)


def test_with_the_switch_off_the_sheets_change_nothing(tmp_path, monkeypatch):
    shipped = tomllib.loads((Path(config.__file__).resolve().parents[1] / "config.toml").read_text(encoding="utf-8"))
    assert shipped["writing_loop"] == {"on": False}
    said, plain = an_evening(tmp_path / "a", monkeypatch, on=False), an_evening(tmp_path / "b", monkeypatch, on=False, sheets_say=False)
    silent = an_evening(tmp_path / "c", monkeypatch, on=True, sheets_say=False)
    assert said[0] == plain[0] == silent[0] and "writing_steps" not in said[1] and not (said[2] / "steps").exists()


def test_every_trouble_of_the_night_is_counted_and_the_night_goes_on(tmp_path, monkeypatch):
    spoil = lambda label, reply: "no numbers here" if label.endswith((".round1.step4", ".round1.step4.again")) else reply
    _, result, _ = an_evening(tmp_path, monkeypatch, spoil=spoil)
    line_ = steps.summary(result["writing_steps"])
    assert f"step asked one question at a time: {len(WHO)}" in line_ and f"step asked again: answers missing or misnumbered: {len(WHO)}" in line_


def test_the_deep_keeps_what_is_above_the_water_out_of_the_notes_and_the_feeling(tmp_path, monkeypatch):
    monkeypatch.setattr(vnarr.vreach, "topside_sensing", lambda *_: {"the lamp on the porch": "a far paleness"})
    spoil = lambda label, reply: [reply, {"what_changes": ["Keep it short, as if the lamp on the porch were watching."]}][label.endswith(".step1")]
    asked, _, _ = an_evening(tmp_path, monkeypatch, spoil=spoil, who=["cat", "anglerfish"])
    notes = {who: [m[1]["content"].partition("bends in this moment:**")[2].partition("Let these show")[0] for label, m in asked if label.startswith(who) and label.endswith(".step2")] for who in ("cat", "anglerfish")}
    assert notes["cat"] and all("the lamp on the porch" in x for x in notes["cat"])
    assert notes["anglerfish"] and all("a far paleness" in x and "porch" not in x for x in notes["anglerfish"])


def test_a_thing_clean_forgotten_is_in_no_later_prompt_of_the_loop():
    """The conversation keeps its length when a thing is forgotten, so what each turn was given still stands beside it."""
    say = lambda key, **v: vctx.block_text_line(f"voice_card.{key}", **v)
    body = {"awake": ["left arm", "right arm"], "near": {"left arm": "a bent spoon", "right arm": "a wet cork"}, "at_once": False, "teams": {}}
    busy = "\n".join(vvoice._body_lines(say, body))
    messages = [HEARD[0], {"role": "user", "content": f"It is dim here.\n\n{busy}\n\nReturn JSON with:"},
                {"role": "assistant", "content": json.dumps({"meanwhile": "I hold still.", "awake_parts": [{"part": "left arm", "what_it_is_at": "Turning the bent spoon."}, {"part": "right arm", "what_it_is_at": "Rolling the cork."}],
                                                             "how_it_feels_in_me": "The spoon sits cold in me. The dark is kind."})}]
    after = vvoice.forget(messages, [{"input": messages[1]["content"], "card": {"body": body}}], "left arm", "a bent spoon", say)
    assert after and len(after) == len(messages) and "spoon" in steps.night(messages, [None, steps.Given("It is dim here.")], lambda k, **v: line(f"writing_steps.{k}", **v))
    gemma = Gemma()
    turn_of("octopus", moment_of("octopus", "round-staying"), messages=after, situations=[None, steps.Given("It is dim here.")], feels_now=vvoice._without("The spoon sits cold in me. The dark is kind.", "a bent spoon")).write(gemma, "x")
    shown = "\n".join(m["content"] for _, messages, *_ in gemma.asked for m in messages)
    assert "spoon" not in shown and "Rolling the cork." in shown and "The dark is kind." in shown


def test_two_parts_at_two_things_each_keep_their_own_answer():
    moment, arms = with_arms(*([a] for a in CHARACTERS["octopus"]["self"]["parts"][:2]))
    gemma, turn = Gemma(), turn_of("octopus", moment)
    got = turn.write(gemma, "x")["parsed"][steps.AWAKE]
    said = [q.answer for q in turn.asked if q.part]
    assert [x["part"] for x in got] == arms and len(set(said)) == 2 and [x["what_this_arm_is_at"] for x in got] == said
    prompts, capital = gemma.prompts(), lambda arm: arm[0].upper() + arm[1:]
    assert all(f". {capital(arm)}." in prompts["3"][1]["content"] and f"\n\n{words}\n" in prompts["4"][1]["content"] for arm, words in zip(arms, said))
    assert not any(f"{capital(arm)}: Said" in prompts["4"][1]["content"] for arm in arms), "a whole sentence says itself whose it is"


def test_a_step_is_split_by_changing_the_table_alone(monkeypatch):
    moment = moment_of("cat", STAYING)
    whole = turn_of("cat", moment).write(Gemma(), "x")["parsed"]
    felt = {"box": sheets.FELT[:2]}
    monkeypatch.setattr(steps, "STEPS", tuple(x for step in steps.STEPS for x in ((step, ("4b", steps.PROSE)) if step[0] == "4" else (step,))))
    monkeypatch.setattr(steps, "HOMES", tuple(("4b", row) if row == felt else (step, row) for step, row in steps.HOMES))
    gemma, turn = Gemma(), turn_of("cat", moment)
    got = turn.write(gemma, "x")["parsed"]
    assert gemma.steps() == ["1", "2", "3", "4", "4b", "5", "6"] and list(got) == list(whole) and got["how_it_feels_in_me"] == "Said at 4b, number 1."
    assert gemma.prompts()["4b"][1]["content"].startswith(turn.opening())


# ---- what is around it ----

def test_a_question_with_no_home_is_found_before_the_evening_begins(tmp_path, monkeypatch):
    read = vctx.load_characters
    def strange(worldbuilding):
        shared, all_of_them = copy.deepcopy(read(worldbuilding))
        next(q for asked in all_of_them["cat"]["questions"].values() for q in asked)["place"] = "somewhere_new"
        return shared, all_of_them
    monkeypatch.setattr(vctx, "load_characters", strange)
    with pytest.raises(ValueError, match="cat.toml: the box .* at home in 0 steps"):
        an_evening(tmp_path, monkeypatch)


def test_a_body_that_only_sometimes_comes_together_may_not_write_in_steps_yet():
    who, c = next((w, c) for w, c in CHARACTERS.items() if (c.get("self") or {}).get("where_the_i_lives") == sheets.GATHERS)
    assert c["voice"]["writes_in_steps"] is False
    with pytest.raises(ValueError, match="writes_in_steps"):
        sheets.check(who, {**c, "voice": {**c["voice"], "writes_in_steps": True}})
    with pytest.raises(ValueError):
        sheets.check("cat", {**CHARACTERS["cat"], "voice": {**CHARACTERS["cat"]["voice"], "writes_in_steps": "yes"}})


def test_a_step_of_prose_is_asked_for_without_a_form_and_kept_by_its_name(tmp_path, monkeypatch):
    sent, reply = [], {"message": {"content": " 1. One.\n2. Two. "}, "done_reason": "stop", "total_duration": 2e9}
    monkeypatch.setattr(currents, "_send", lambda request: sent.append(json.loads(request.data)) or dict(reply))
    ask = vnarr._default_ollama_caller("m", 1000, 0.8, False)
    with currents.keeping_calls():
        currents.keep_calls_in(tmp_path)
        got = ask("cat.round1.step2", [{"role": "user", "content": "SAID"}], None)
    assert got["parsed"] == "1. One.\n2. Two." and got["seconds"] == 2.0 and "format" not in sent[0]
    assert json.loads(next(tmp_path.glob("*.json")).read_text())["label"] == "cat.round1.step2"
    reply["done_reason"] = "length"   # it ran on until it was stopped
    assert ask("cat.round1.step2", [{"role": "user", "content": "SAID"}], None)["parsed"] is None
    # A small form that cannot be read is asked for once here, because the steps count and ask again themselves.
    sent.clear(), reply.update(message={"content": "{not json"}, done_reason="stop")
    assert ask("cat.round1.step6", [{"role": "user", "content": "SAID"}], {"type": "object", "properties": {}})["parsed"] is None and len(sent) == 1


def test_a_stand_in_for_the_call_never_needs_to_know_of_the_steps(monkeypatch):
    """Scripts and tests put their own function in place of the call, in the shape it has always had. An ordinary call reaches it
    as ever, and so does a step of prose."""
    came = []
    def stand_in(model, messages, num_ctx, temperature, think, host=None, schema=None):
        came.append(schema)
        return {"message": {"content": "Words." if schema == currents.PROSE else "{}"}, "done_reason": "stop"}
    monkeypatch.setattr(currents, "call_ollama", stand_in)
    ask, shape = vnarr._default_ollama_caller("m", 1000, 0.8, False), {"type": "object", "properties": {}}
    assert ask("cat.round1", [], shape)["parsed"] == {} and ask("cat.round1.step2", [], None)["parsed"] == "Words."
    assert came == [shape, currents.PROSE]


def test_the_novelist_and_one_step_can_be_used_alone():
    gemma, turn = Gemma(), turn_of("cat", moment_of("cat", STAYING))
    ask = turn.asking(gemma, "cat.later")
    assert turn.direct(ask) == turn.notes == [f"note {n}" for n in range(6)]
    turn.write_step(ask, "4")
    assert gemma.steps() == ["1", "4"] and all(q.answer for q in turn.asked if q.step == "4") and not any(q.answer for q in turn.asked if q.step != "4")

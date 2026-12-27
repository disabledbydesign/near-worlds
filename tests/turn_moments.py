"""Every kind of round and meeting a creature can be given, one moment each, for any creature with a sheet.

A stand-in evening only meets what its dice bring. These are laid out by hand instead, so that each box a creature can be asked
to fill, and each line a turn can hold, is there at least once. Used by tests/test_venus_turn_writing.py, and by anyone who wants to
compare every prompt of two builds. Nothing is sent anywhere."""
from __future__ import annotations

import copy
import sys
from pathlib import Path
from typing import Any, Iterator

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import venus_context as vctx  # noqa: E402
import venus_dice as vdice  # noqa: E402
import venus_memory as vm  # noqa: E402
import venus_night as vn  # noqa: E402
import venus_voice as vvoice  # noqa: E402

CONDITION = {"name": "absorbed", "frame": "Something small has hold of your whole attention.", "good_at": "looking closely", "poor_at": "hearing others"}
VIEW = {"happening_id": "h1", "experience": "A thin thread of sound goes on through the reeds.", "what_remains_open": "Does it have an end?"}
CAUGHT = [{"number": 1, "text": "Something light ticks twice against the boards."}, {"number": 2, "text": "The air here turns cold all at once."}]
BODY_DID = "My whole skin tightened."


def _card(who: str, character: dict, arriving: bool = False, quiet: bool = False, comparisons: list[str] | None = None) -> dict[str, Any]:
    """This creature's card, rolled with one seed. Every line it can hold is on it unless the moment says otherwise."""
    dice = vdice.Dice(5, characters={who: character})
    card = vvoice.roll_card(dice, who, character, {})
    if card.get("habit"):
        card["habit_box"] = vctx.block_text_line("voice_card.habit_asked", habit=card["habit"])
    if "comparisons" in card:
        card["comparisons"] = comparisons or []
    if arriving:
        card["just_arrived"] = True
    body = card.get("body") or {}
    if body and "spread" not in body:
        body["near"] = {part: f"a wet pebble {n}" for n, part in enumerate(body["awake"], 1)}
    if not quiet:
        vvoice.reach_parts(dice, card, [n["number"] for n in CAUGHT])
    return card


def _memories(who: str) -> vm.RetrievalResult:
    record = {"id": f"ep001-r1-tick-{who}", "episode": 1, "kind": "perceived", "perspective": who, "visible_to": [who], "places": [], "characters": [who],
              "tags": [], "text": "At the reeds, I noticed: a slow drip that would not keep time."}
    found = vm.RecalledMemory(record=record, score=0.6, semantic_score=0.6, tag_score=0.0, lexical_score=0.0, matched_terms=["drip"])
    return vm.RetrievalResult(memories=[found], mode="stand-in", query_text="", query_tags=[], blocked_by_visibility=[], below_threshold=0, total_considered=1)


def moments(who: str, character: dict, place: str) -> Iterator[dict[str, Any]]:
    """`name`, `turn` ("round" or "exchange"), `card`, `data` (what the Narrator's code hands over), `conditions` and `schema`."""
    def round_(name: str, card: dict, *, conditions: list[dict] = (), notices: list[dict] = CAUGHT, **data: Any) -> dict[str, Any]:
        data = {"place": place, "neighbours": [], "others_here": [{"who": "The Moth", "doing": "Settling in."}], "previous_outcome": "You settled in where you are.",
                "notices": copy.deepcopy(notices), **data}
        schema = vvoice.with_boxes(vn.round_schema(len(notices), [], journey=bool(data.get("journey")), elsewhere=bool(data.get("from_elsewhere")),
                                                   place_answer=bool(data.get("place_version"))), vvoice.boxes(character, "round", card), card)
        return {"name": f"round-{name}", "turn": "round", "card": card, "data": data, "conditions": list(conditions), "schema": schema}

    def exchange(name: str, card: dict, *, conditions: list[dict] = (), **data: Any) -> dict[str, Any]:
        data = {"place": place, "with_who": "The Moth", "what_they_did": "A pale wing opens and closes beside you, twice.", "active_happenings": [], **data}
        schema = vvoice.with_boxes(vn.exchange_schema(), vvoice.boxes(character, "exchange", card), card, without=vvoice.unasked(data))
        return {"name": f"exchange-{name}", "turn": "exchange", "card": card, "data": data, "conditions": list(conditions), "schema": schema}

    new = lambda **more: _card(who, character, **more)
    yield round_("arriving", new(arriving=True))
    yield round_("staying", new(comparisons=["a ring of rust"]))
    yield round_("quiet-and-alone", new(quiet=True), notices=[], others_here=[], previous_outcome="")
    for kind, text in (("sign", "a slow light turning over, a long way off"), ("wish", "The Moth"), ("place", "a smell of wet rope from the water's edge")):
        yield round_(f"from-elsewhere-{kind}", new(), others_here=[], from_elsewhere={"kind": kind, "text": text, "place": place, "friend": "moth"})
    yield round_("on-the-way", new(), journey={"destination_label": "the far reeds", "next_step_label": "the low wall"})
    yield round_("last-stretch", new(), journey={"destination_label": "the far reeds", "next_step_label": None})
    yield round_("a-place-just-written", new(arriving=True), place_version={"what_it_has_become": "The boards keep a warmth here in the shape of whoever sat last."})
    everything = {**new(arriving=True, comparisons=["a ring of rust"]), "takes_things": "sure", "vision": {"text": "For one breath you are looking out of another body.", "ask": "What was it to be shown that?", "from": "others"}}
    yield round_("everything-at-once", everything, conditions=[CONDITION], holding_reaction={"reaction": "Your weight went the wrong way.", "touched": "nerve"},
                 continuing_views=[VIEW], room_events=["The lamp gutters and holds."], body_did=BODY_DID, normal_for_me="Boards tick when somebody is about to be fed.",
                 passing={"felt": "A thread of warmth crosses you.", "normal_for_me": "Warmth like that is only the evening breathing out."}, taken_up="The step you meant to take ended in wet grass.")
    yield round_("taking-nothing-at-its-word", {**new(), "takes_things": "testing"})
    if (character.get("self") or {}).get("where_the_i_lives") == vvoice.sheets.WITH_PARTS:
        back = new()
        away = next(p for p in character["self"]["parts"] if all(p not in vvoice.members(back, n) for n in back["body"]["awake"]))
        back["body"]["forgotten"] = {"part": away, "was": "turning a bottle cap over and over"}
        yield round_("a-part-comes-back", back)
        several, parts = new(), character["self"]["parts"]
        names = {parts[0]: parts[:1], f"{parts[1]} with {parts[2]}": parts[1:3], parts[3]: parts[3:4]}
        several["body"] = {**several["body"], "awake": list(names), "teams": names, "near": {name: f"a wet pebble {n}" for n, name in enumerate(names, 1)}}
        yield round_("several-parts-awake", several)
        yield round_("no-part-free", {**new(), "body": {"awake": [], "at_once": False, "teams": {}}})
    yield exchange("first", new())
    yield exchange("wondered-already", new(comparisons=["a ring of rust"]), wondered_already=True, also_present=["The Heron"], focus="the loose board")
    told = {**new(), "takes_things": "sure", "vision": everything["vision"]}
    yield exchange("everything-at-once", told, conditions=[CONDITION], holding_reaction={"reaction": "Your weight went the wrong way.", "touched": "nerve"}, body_did=BODY_DID,
                   normal_for_me="Wings open like that when it is about to rain.", sits="It sits oddly, and you find you like it.", mystery="Somebody left this lamp on for you.")
    yield exchange("no-one-to-see", new(), with_who=None)
    if character.get("mysteries"):
        means = new()
        vvoice.meaning_box(means, character)
        yield exchange("something-to-share", means)


def assembled(who: str, moment: dict[str, Any], mood: str, **paths: Any) -> vctx.AssembledPrompt:
    """The moment's turn text, as the engine puts it together."""
    return vctx.assemble_context(f"resident.{moment['turn']}", resident_id=who, mood=mood, conditions=moment["conditions"], card=moment["card"],
                                 memory_result=_memories(who), **{f"{moment['turn']}_data": moment["data"]}, **paths)

"""Carry state, night's setup and the handoff to the Diviner."""
from copy import deepcopy
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import venus_carry as carry
import venus_chronicler as chronicler
import venus_dice as dice
import venus_diviner as diviner


PLACES = {"_reaches": {"air": "woodland air"}, "The Hut": {"reaches": []},
          "The Dock": {"reaches": [{"id": "air", "quality": "direct"}]},
          "The North Dock": {"reaches": []}, "The Bank": {"reaches": [{"id": "air", "quality": "direct"}]},
          "The Porch": {"reaches": []}, "The Hill": {"reaches": []}, "The Shed": {"reaches": []}}
DEFAULT_RULES = dice.load_rules()


def happening(name="a warm pebble", where="The Hut"):
    return {"name": name, "where": where, "what_begins": "A pebble warmed.",
            "how_it_can_be_sensed": [{"from": where, "what": "warm grit", "edge": "grit"}]}


def rules(*, second=0, returning=1):
    result = deepcopy(DEFAULT_RULES)
    result["carry_over"]["second_night_chance"] = second
    result["returning_threads"]["chance"] = returning
    return result


def episode(n, *, rounds=(), closing=None):
    return {"episode": n, "dice_seed": 31 + n, "rounds": list(rounds),
            "unengaged_closing_turns": closing or {}}


@pytest.mark.parametrize(("first", "second", "chance", "stays", "reason"), [
    ("fades", None, 0, False, "rolled"),
    ("becomes ordinary", None, 1, True, "rolled"),
    ("lingers past dawn", None, 0, True, "lingered"),
    ("lingers into the next night", "fades", 1, False, "lingered"),
    ("lingers into the next night", "becomes ordinary", 0, False, "lingered"),
    ("deepens", "lingers into the next night", 0, True, "lingered"),
])
def test_lifetime_across_three_nights(first, second, chance, stays, reason):
    draft = {"happenings": [happening()]}
    test_rules = rules(second=chance)
    name = draft["happenings"][0]["name"]
    first_night = episode(1, closing={name: first})
    first_night["closing_turn_effects"] = {
        name: {"places": ["The Dock"], "target_places": ["The Dock"], "edge_only": False}
    }
    before = deepcopy((first_night, draft))
    live, rolled = carry.next_live_happenings(first_night, draft, [], PLACES, rules=test_rules)
    assert (first_night, draft) == before
    [item] = live
    assert item["resumed"]["where"] == "The Hut"
    assert item["resumed"]["how_it_can_be_sensed"] == draft["happenings"][0]["how_it_can_be_sensed"]
    assert item["resumed"]["edge_only"] is (first == "fades")
    assert item["extra_nights"] == 0
    assert item["happening_id"] == "episode-001/happening-1"
    assert bool(rolled) is (first not in ("lingers past dawn", dice.LINGER_TURN))
    if rolled:
        assert rolled[0]["inputs"]["carry_seed"] == "32/episode-001/happening-1"
        assert rolled == carry.next_live_happenings(first_night, draft, [], PLACES, rules=test_rules)[1]

    carried, _ = carry.next_live_happenings(episode(2, closing={name: second}), {"happenings": []},
                                           live, PLACES, rules=test_rules)
    assert bool(carried) is stays
    if carried:
        assert carried[0]["extra_nights"] == 1
        assert carried[0]["second_night_reason"] == reason
        assert carried[0]["happening_id"] == item["happening_id"]
        assert carried[0]["happening"] == item["happening"]
    final, _ = carry.next_live_happenings(episode(3, closing={name: dice.LINGER_TURN}), {"happenings": []},
                                         carried, PLACES, rules=test_rules)
    assert final == []


def test_last_accepted_sensing_and_last_round_fade_in_legacy_episode():
    name = happening()["name"]
    newer = [{"from": "The Bank", "what": "wet warmth", "edge": "warmth"},
             {"from": "The Dock", "what": "salt grit", "edge": "grit"}]
    r1 = {"happening_turns": {name: dice.LINGER_TURN}}
    r2 = {"happening_turns": {name: "shifts"}, "happening_turn_effects": {
        name: {"places": ["The Bank", "The Dock"], "target_places": ["The Dock"], "edge_only": False}
    }, "resolved": {"happening_updates": [{"name": name, "sensed_by_place": newer}]}}
    r3 = {"happening_turns": {name: "fades"}}
    old = episode(1, rounds=[r1, r2, r3]) | {"happenings": [happening()]}
    [item], rolls = carry.next_live_happenings(old, {}, [], PLACES, rules=rules())
    assert not rolls and item["second_night_due"]
    assert item["resumed"] == {"where": "The Dock", "how_it_can_be_sensed": newer, "edge_only": True}
    r2["happening_turn_effects"][name]["places"].append("The Hut")
    [item], _ = carry.next_live_happenings(old, {}, [], PLACES, rules=rules())
    assert item["resumed"]["where"] == "The Hut"


def test_prepare_night_preserves_sky_and_live_exclusion_with_full_cooldown(monkeypatch):
    test_rules = rules()
    monkeypatch.setattr(dice, "load_rules", lambda: test_rules)
    live, _ = carry.next_live_happenings(episode(1), {"happenings": [happening()]}, [], PLACES, rules=test_rules)
    names = [p for p in PLACES if not p.startswith("_")]
    history = {"details": {"divination": {"sky_weather": "clear_crisp",
               "happenings": [happening(where=p) for p in names]}}}
    ledger = {"last_episode": 1, "live_happenings": live, "continuity": {"world": {"episodes": [history]}}}
    night = carry.prepare_night(ledger, PLACES, seed=41)
    assert night.sky == dice.Dice(41).roll_episode_sky(previous_weather="clear_crisp")
    assert [r["kind"] for r in night.dice.log[:3]] == ["time_of_day", "sky_weather", "starting_place"]
    assert night.rolled_places[0] != "The Hut" and "The Hut" not in night.allowed_places
    schema = diviner.night_schema(PLACES, night)["properties"]["happenings"]
    assert schema["minItems"] == schema["maxItems"] == 2
    fields = schema["items"]["properties"]
    assert fields["where"]["enum"] == night.allowed_places
    assert "The Hut" in fields["how_it_can_be_sensed"]["items"]["properties"]["from"]["enum"]
    assert night.dice.log[-1]["inputs"]["reason"] == "no_eligible_thread"


def entry(ident, place, n, *, anchor="place", active=True):
    return {"id": ident, "text": ident + " rests", "where": [{"type": anchor, "id": place}], "active": active,
            "experiences": [{"episode_id": f"episode-{n:03d}", "experience": "A cool touch."}]}


def ledger_with(entries, mysteries=()):
    return {"last_episode": 4, "world_state": {"world_entries": entries, "open_mysteries": list(mysteries)},
            "continuity": {"world": {"episodes": [dict(id=f"episode-{n:03d}", episode=n) for n in range(1, 5)]}}}


def test_returning_weights_and_exclusions(monkeypatch):
    test_rules = rules()
    monkeypatch.setattr(dice, "load_rules", lambda: test_rules)
    entries = [entry("old", "The Dock", 1), entry("recent", "The Porch", 4),
               entry("previous", "The Hill", 1), entry("linked", "The Bank", 1),
               entry("live-place", "The Hut", 1), entry("inactive", "The Dock", 1, active=False),
               entry("no-place", "cat", 1, anchor="resident"), entry("reach", "air", 2, anchor="reach")]
    ledger = ledger_with(entries)
    live, _ = carry.next_live_happenings(episode(4), {"happenings": [happening() | {"world_entry_id": "linked"}]},
                                        [], PLACES, rules=test_rules)
    ledger.update(live_happenings=live, last_returning_thread={"id": "previous"})
    night = carry.prepare_night(ledger, PLACES, seed=2, rolled_place_count=0)
    pick = next(r for r in night.dice.log if r["kind"] == "returning_thread_pick")
    assert pick["inputs"]["weights"] == {"old": 4, "recent": 1, "reach": 3}
    assert pick["inputs"]["candidate_places"]["reach"] == ["The Dock", "The Bank"]
    assert night.expected_count == 3
    test_rules["starting_places"]["weights"] = dict.fromkeys(PLACES, 0) | {"The Dock": 1}
    night = carry.prepare_night(ledger, PLACES, seed=2)
    pick = next(r for r in night.dice.log if r["kind"] == "returning_thread_pick")
    assert pick["inputs"]["weights"] == {"recent": 1, "reach": 3}
    assert pick["inputs"]["candidate_places"]["reach"] == ["The Bank"]


@pytest.mark.parametrize(("question", "experience", "place"), [
    ("Why did north dock creak?", "The Porch smelled damp.", "The North Dock"),
    ("Why did it creak?", "The dOcK smelled damp.", "The Dock"),
    ("Why did it creak?", "The Dock and the Porch went still.", None),
    ("Did the dock answer the porch?", "", None),
    ("Why did the docking line creak?", "", None),
])
def test_mystery_place_from_question_or_experience(monkeypatch, question, experience, place):
    monkeypatch.setattr(dice, "load_rules", lambda: rules())
    ledger = ledger_with([], [{"text": question, "experiences": [{"experience": experience}]}])
    night = carry.prepare_night(ledger, PLACES, seed=2, rolled_place_count=0)
    assert (night.returning_thread or {}).get("place") == place
    if place:
        assert night.returning_thread["kind"] == "open_mystery"


def test_matching_merges_mystery_and_entry_and_excludes_either_previous_key(monkeypatch):
    monkeypatch.setattr(dice, "load_rules", lambda: rules())
    mystery = {"text": "Where does it tremble?", "history": [{"text": "What trembles?"}]}
    ledger = ledger_with([entry("we-001", "air", 1, anchor="reach")], [mystery])

    class Embedder:
        def embed(self, texts, *, use_cache):
            return [[1, 0] for text in texts]

    args = {"seed": 2, "rolled_place_count": 0}
    assert carry.prepare_night(ledger, PLACES, **args).returning_thread["aliases"] == ["we-001"]
    night = carry.prepare_night(ledger, PLACES, embedder=Embedder(), **args)
    thread = night.returning_thread
    assert thread["text"] == "we-001 rests" and thread["kind"] == "world_entry"
    assert thread["aliases"] == ["we-001", "mystery:what trembles?"]
    assert any(r["kind"] == "returning_thread_place" for r in night.dice.log)
    for key in thread["aliases"]:
        ledger["last_returning_thread"] = {"id": key}
        assert carry.prepare_night(ledger, PLACES, embedder=Embedder(), **args).returning_thread is None


@pytest.mark.parametrize(("n", "count", "returns"), [(1, 0, False), (5, 3, True), (5, 4, False)])
def test_six_limit_and_first_episode(monkeypatch, n, count, returns):
    test_rules = rules()
    monkeypatch.setattr(dice, "load_rules", lambda: test_rules)
    ledger = ledger_with([entry("old", "The Porch", 1)])
    live, _ = carry.next_live_happenings(episode(4), {"happenings": [
        happening(p, p) for p in ("The Hut", "The Dock", "The Bank", "The Hill")[:count]
    ]}, [], PLACES, rules=test_rules)
    ledger["live_happenings"] = live
    night = carry.prepare_night(ledger, PLACES, seed=2, episode=n, rolled_place_count=0)
    assert bool(night.returning_thread) is returns
    assert any(r["kind"] == "returning_thread" for r in night.dice.log) is returns
    assert night.expected_count + count <= dice.MAX_HAPPENINGS


def test_merge_keeps_original_identity_and_checks_placement_without_changing_reply():
    live, _ = carry.next_live_happenings(episode(1), {"happenings": [happening()]}, [], PLACES, rules=rules())
    thread = {"place": "The Dock", "id": "we-001"}
    draft = {"happenings": [happening(where="The Dock"), happening("soft mist", "The Dock"),
                            happening("then", "The Hut"), happening("again", "The Hut")]}
    original = deepcopy(draft)
    diagnostics = []
    merged = carry.tonights_happenings(draft, live, returning_thread=thread, diagnostics=diagnostics)
    assert draft == original
    assert merged[0]["name"] == "a warm pebble (The Dock)" and merged[0]["returning_thread"] == thread
    assert "returning_thread" not in merged[1]
    assert merged[-1]["id"] == live[0]["happening_id"] and merged[-1]["extra_night"] == 1
    assert {d["issue"] for d in diagnostics} == {"returning_thread_multiple", "carried_name_clash"}
    checks = diviner.check({}, draft, {"done_reason": "stop"}, 1000, set(), ["The Porch"],
                           expected_count=3, live_places=["The Hut"], returning_thread=thread)
    assert checks["problems"] == ["happening_count"]
    assert checks["placement"] == {"shared_new_places": ["The Hut"], "returning_thread_missing": None,
                                   "returning_thread_multiple": "The Dock", "live_places": ["The Hut"],
                                   "rolled_places_missed": ["The Porch"]}
    live, _ = carry.next_live_happenings(episode(2), draft, [], PLACES, returning_thread=thread, rules=rules())
    assert len(live) == 3 and live[0]["name"] == "soft mist"
    diagnostics.clear()
    carry.tonights_happenings(draft, [], returning_thread={"place": "The Porch"}, diagnostics=diagnostics)
    assert diagnostics[0]["issue"] == "returning_thread_missing"


@pytest.mark.parametrize(("phase", "signal", "shown"), [
    ("dusk", "A pale pulse.", True), ("deep_night", "A pale pulse.", False),
    ("dawn", None, False),
])
def test_prompt_additions_in_order_and_signal_only_when_visible(tmp_path, phase, signal, shown):
    wb = diviner.config.story_paths()["worldbuilding"]
    places = diviner.vctx.load_places(wb)
    here, there, third = list(p for p in places if not p.startswith("_"))[:3]
    live, _ = carry.next_live_happenings(episode(1), {"happenings": [happening(where=here)]}, [],
                                        places, rules=rules())
    night = carry.NightSetup(dice.episode_sky({"time_of_day": phase, "sky_weather": "clear_crisp"}), dice.Dice(1),
                             live, [here], [there], {"kind": "open_mystery", "text": "What trembles?", "place": third},
                             signal, [there, third])
    prompt = diviner.assemble_diviner_system(worldbuilding=wb, story_dir=tmp_path, night=night, handle="the Human")
    blocks = [b.block_id for b in prompt.blocks]
    after_sky = ["diviner_carried", "diviner_returning_thread"]
    if shown:
        after_sky.append("diviner_deep_signal")
    assert blocks[blocks.index("diviner_episode_sky") + 1:blocks.index("diviner_job")] == after_sky
    assert "diviner_rolls" not in blocks  # a night without rolled cues has no dice block
    carried = next(b.text for b in prompt.blocks if b.block_id == "diviner_carried")
    thread = next(b.text for b in prompt.blocks if b.block_id == "diviner_returning_thread")
    assert f"({here}): warm grit" in carried
    assert "**Open wondering:** What trembles?" in thread
    assert ("A pale pulse." in prompt.verbatim) is shown


def test_old_ledger_defaults(tmp_path):
    import json
    state = tmp_path / "state"
    state.mkdir()
    (state / "ledger.json").write_text(json.dumps({"continuity_format": "stage2-v1"}), encoding="utf-8")
    ledger = chronicler.load_ledger(tmp_path)
    assert ledger["live_happenings"] == [] and ledger["last_returning_thread"] is None

import json

import pytest

from test_venus_chronicler import _copy_world_sandbox, _stage_structured_maps, _synthetic_episode_dir
from test_venus_narrator import first_contact_stub
from test_venus_replay import tree, write
from test_world_passes import empty_growth, empty_record, scripted, source
import venus_replay as replay


def _happening(name, place, sensing="Warm glass ticked softly."):
    return {"name": name, "kind": "a small sound", "where": place,
            "what_begins": f"{name} began at dusk.",
            "how_it_can_be_sensed": [{"from": place, "what": sensing, "edge": "A faint tick."}]}


def _not_present():
    return {"checks": [{"index": 1, "matched_source": "none", "tonight_evidence": None, "outcome": "not_present"}]}


def test_three_nights_keep_happening_identity_and_private_recall(tmp_path, monkeypatch):
    narrator, chronicler, dice = replay.narrator, replay.chronicler, replay.vdice
    wb, story = _copy_world_sandbox(tmp_path)
    _stage_structured_maps(wb)
    monkeypatch.setattr(replay.config, "perspective_mode", lambda: "multinatural")
    settings = replay.config.world_entries_settings()
    monkeypatch.setattr(replay.config, "world_entries_settings",
                        lambda: {**settings, "phenomenon_fade_after_unseen": 1})
    monkeypatch.setattr(dice.Dice, "catch", lambda self, who, **kw: self._record(
        dice.Roll("catching", who, "perception", 18, total=18, outcome="full", inputs={"what": kw["what"]})))
    queries, inputs = [], []
    recall = narrator.vm.recall

    def capture_recall(*args, **kwargs):
        queries.append(kwargs["query_tags"])
        return recall(*args, **kwargs)

    monkeypatch.setattr(narrator.vm, "recall", capture_recall)
    origin = "episode-001/happening-1"
    cat = {"resident": "cat", "new_place": "The Study", "outcome": "Quiet.", "holding_reaction": None,
           "visible_activity": "Sitting.", "conditions_add": [], "conditions_clear": []}

    def play(number, div):
        def caller(label, messages, schema):
            inputs.append((number, label, "\n".join(m["content"] for m in messages)))
            if label.startswith("continuity_check."):
                reply = {"candidates": []}
            elif label.startswith("narrator.first_contact"):
                return first_contact_stub(messages)
            elif label.startswith("narrator.navigation.opening"):
                reply = {"resolved_place": "The Study", "reason": "Here."}
            elif label.endswith(".opening"):
                reply = {"where_i_go": "The Study", "my_opening": "I sit on the sill.", "parting_gesture": None}
            elif label.startswith("cat.round"):
                count = schema["properties"]["notices"].get("minItems", 0)
                reply = {"notices": [{"notice": i + 1, "how_i_read_it": "Faint.", "why": "My ears pricked."}
                                     for i in range(count)], "what_i_do": "I sit.", "move_to": None, "meanwhile": "Quiet."}
            elif label.startswith("narrator.judge"):
                reply = {"action_judgments": [{"resident": "cat", "needs_roll": False, "stat": None,
                                               "difficulty": None, "applies": [], "toward": None, "what": "sitting"}],
                         "holding_checks": [], "exchanges": [], "contests": [], "keen_on": []}
            elif label.startswith("narrator.resolve"):
                views = schema["properties"]["resident_happening_views"].get("items") or {}
                names = views.get("properties", {}).get("happening", {}).get("enum", [])
                reply = {"outcomes": [cat], "resident_happening_views": [
                    {"resident": "cat", "happening": name, "status": "continue",
                     "experience": "The sill held a tiny sound.", "what_remains_open": None} for name in names],
                    "happening_updates": [], "room_events": [], "scene_summary": "Quiet.",
                    "episode_settled": True, "settled_reason": "Quiet."}
            elif label.endswith(".journal"):
                reply = {"entry": "I sat quietly.", "thoughts_on_others": [], "what_lingers": "The warm sill."}
            else:
                pytest.fail(f"Unexpected play call {label}")
            return {"parsed": reply, "raw": {}, "seconds": 0}

        # Keep normal turning machinery, with a known result for the night under test.
        turn = "deepens" if number == 1 else "fades"
        monkeypatch.setattr(dice.Dice, "turn", lambda self, *args, **kw: turn)
        out = tmp_path / f"night-{number}"
        episode = narrator.run_episode(divination=div, source_label="synthetic", episode_num=number, seed=7,
                                       out_dir=out, worldbuilding=wb, story_dir=story, residents_override=["cat"],
                                       max_rounds=1, min_rounds=1, no_embed=True, verbose=False, caller=caller)
        record = empty_record()
        if number == 1:
            record["world_entries"]["append"] = [
                {"gone_in": "a_few_nights", "text": "Warm glass ticked at the sill.",
                 "where": [{"type": "place", "id": "The Study"}], "experiences": source()}]
        seen = {}

        def override(label):
            if label == replay.PRESENCE_LABEL:
                return _not_present()
            return None

        result = chronicler.run_chronicler(ep_dir=out, divination=div, worldbuilding=wb, story_dir=story,
                                          apply=True, no_embed=True, verbose=False,
                                          caller=scripted(record, seen=seen, override=override))
        assert result["validation"]["passed"]
        return episode, result, seen

    first, result, _ = play(1, {"happenings": [_happening("Warm glass", "The Study")]})
    assert first["happenings"][0]["id"] == origin
    assert result["happening_entry_links"][0]["world_entry_id"] == "we-001"
    second, result, prompts = play(2, {"happenings": [_happening("Warm glass", "The Study", "A nail sang.")]})
    new, carried = second["happenings"]
    assert new["name"] != carried["name"] == "Warm glass"
    assert (new["id"], carried["id"], carried["carried_from"]) == ("episode-002/happening-1", origin, 1)
    memory = (story / "memories/episode-002.jsonl").read_text(encoding="utf-8").splitlines()
    continuing = [m for row in memory if (m := json.loads(row))["kind"] == "continuing"]
    assert len(continuing) == 2
    assert len({item["id"] for item in continuing}) == 2
    assert any(item["id"] == "ep002-continuing-happening-1-cat" for item in continuing)
    assert any(origin in tags for tags in queries)
    for number, label, prompt in inputs:
        if label.startswith("cat."):
            assert all(marker not in prompt for marker in ("carried from", "still lingering", origin, "edge_only"))
        elif number == 2 and label.startswith("narrator.judge"):
            fresh, continued = prompt.split("### Still lingering from an earlier night", 1)
            assert "Warm glass ticked softly." not in fresh
            assert continued.count("Warm glass ticked softly.") == 1
    record_input = prompts["chronicler.record.world"][0]["content"]
    assert record_input.count("Warm glass ticked softly.") == 1
    assert "lingering from Episode 1) -> numbered line #1" in record_input
    assert result["world_code_fades"]["skipped_live"][0]["id"] == "we-001"
    assert result["world_state"]["world_entries"][0]["experiences"] == source()
    assert origin not in {h["happening_id"] for h in chronicler.load_ledger(story)["live_happenings"]}
    _, result, _ = play(3, {"happenings": []})
    assert result["world_code_fades"]["fades"][0]["id"] == "we-001"


def test_loop_chains_the_world_and_uses_the_saved_signal(tmp_path, monkeypatch):
    chronicler, dice = replay.chronicler, replay.vdice
    monkeypatch.setattr(replay.vctx, "require_ready_prompts", lambda: None)
    monkeypatch.setattr(replay.pilot.currents, "call_ollama", lambda *a, **k: pytest.fail("Unexpected Ollama call"))
    pilot_dir, currents_dir, out = (tmp_path / name for name in ("pilot", "currents", "loop"))
    wb, story = _copy_world_sandbox(pilot_dir / "world")
    _, sample = _synthetic_episode_dir(tmp_path, wb)
    places = replay.vctx.load_places(wb)
    signal = "Three soft green pulses reached toward the surface."
    rules = dice.load_rules()
    rules["returning_threads"]["chance"] = 0
    rules["carry_over"]["second_night_chance"] = 0
    monkeypatch.setattr(dice, "load_rules", lambda: rules)
    episode_numbers = [1, 2, 3]
    currents_results = []
    for n in episode_numbers:
        run = f"episode-{n:03d}-day"
        folder = pilot_dir / "runs" / run
        ep = {"episode": n, "perspective_mode": replay.config.perspective_mode(), "dice_seed": 1,
              "happenings": [], "residents": {"anglerfish": {"journal": {"deep_signal": signal}}},
              "rounds": [], "active_residents": [], "no_residents": True}
        write(folder / "episode/episode.json", json.dumps(ep))
        write(folder / "diviner/divination.json", json.dumps(sample))
        chronicler.run_chronicler(ep_dir=folder / "episode", divination=sample, story_dir=story, worldbuilding=wb,
                                 apply=True, no_embed=True, caller=scripted(), rerender_transcript=False, verbose=False)
        day = currents_dir / "runs" / run / "currents"
        write(day / "input.json", json.dumps({"day": f"2000-01-0{n}", "items": [], "late_night": False}))
        write(day / "day-on-venus.json", json.dumps(replay.diviner.QUIET_DAY))
        currents_results.append({"episode": n, "run": run, "status": "completed"})
    write(pilot_dir / "pilot.json", json.dumps({"episodes": episode_numbers}))
    write(currents_dir / "replay.json", json.dumps({"source_pilot": str(pilot_dir), "dry_run": False,
                                                   "results": currents_results}))
    source_bytes = tree(pilot_dir), tree(currents_dir)
    div_calls, world_calls = [], []

    def divine(messages, schema):
        n = len(div_calls) + 1
        setup = replay._read_json(out / "runs" / f"episode-{n:03d}-day/diviner/run.json")
        div_calls.append((messages[0]["content"], setup))
        assert setup["dice_seed"] == 1
        first, = setup["rolled_places"]
        second = next(p for p in places if not p.startswith("_") and p != first and p not in setup["live_places"])
        result = {"episode_weave": "Wood met the cool of the evening.", "venus_message": "Green light rested on a ripple.",
                  "sky_and_weather": "Cold mist.", "happenings": [
                      {**sample["happenings"][0], **_happening(f"Sill sound {n}", first)},
                      {**sample["happenings"][1], **_happening(f"Water sound {n}", second)}]}
        return {"message": {"content": json.dumps(result)}, "done_reason": "stop"}

    def world(label, messages, schema):
        world_calls.append(label)
        n = len(div_calls)
        record, growth = empty_record(), empty_growth()
        if n == 1:
            record["world_entries"]["append"] = [
                {"gone_in": "a_few_nights", "text": "A thin sound ran under the timber.",
                 "where": [{"type": "place", "id": div_calls[0][1]["rolled_places"][0]}], "experiences": source()}]
        if n == 3:
            growth["deep_signal_update"]["pending_reply_for_away_anglerfish"] = "Green light rested on the ripple."
            growth["deep_signal_update"]["active_signal_for_diviner"] = signal
        if label.startswith("chronicler.growth.world") and n == 3:
            assert "The waiting pulse from The Deep reached Venus tonight" in messages[0]["content"]
            assert "The Anglerfish was away from The Deep tonight" in messages[0]["content"]
        assert label == replay.PRESENCE_LABEL or label.startswith(("chronicler.record.world", "chronicler.growth.world"))
        return scripted(record, growth, override=lambda key: _not_present() if key == replay.PRESENCE_LABEL else None)(
            label, messages, schema)

    dry = replay.loop(pilot_dir, tmp_path / "dry", episode_numbers, currents_replay=currents_dir, dry_run=True,
                      diviner_caller=lambda *a: pytest.fail("Dry run called Diviner"),
                      world_caller=lambda *a: pytest.fail("Dry run called Chronicler"))
    assert [r["status"] for r in dry["results"]] == ["dry_run"]
    result = replay.loop(pilot_dir, out, episode_numbers, currents_replay=currents_dir, signal_after=2,
                         diviner_caller=divine, world_caller=world)
    assert [r["status"] for r in result["results"]] == ["applied"] * 3, result["results"]
    assert len(div_calls) == 3
    assert world_calls.count("chronicler.record.world") == world_calls.count("chronicler.growth.world") == 3
    assert "A thin sound ran under the timber." in div_calls[1][0]
    assert "a small sound" in div_calls[1][0]
    assert "Sill sound 1" in div_calls[1][0]
    assert signal in div_calls[2][0]
    assert result["results"][1]["test_signal"]["signal"] == signal
    applied = replay._read_json(out / "runs/episode-003-day/episode/chronicler-summary.json")
    assert "world: Pass 2 left the delivered deep signal waiting" in applied["validation"]["soft_adjustments"]
    assert applied["world_reply"]["deep_signal_update"]["active_signal_for_diviner"] == signal
    for n in episode_numbers:
        saved = replay._read_json(out / "runs" / f"episode-{n:03d}-day/episode/episode.json")
        assert saved["no_residents"] and not saved["residents"]
        assert len(saved["happenings"]) == len(saved["closing_turn_effects"])
    assert (tree(pilot_dir), tree(currents_dir)) == source_bytes
    reading = (out / "reading.md").read_text(encoding="utf-8")
    assert "Placed by this test" in reading
    assert "Sill sound 1 links to we-001" in reading


@pytest.mark.parametrize("anglerfish_here", [False, True])
def test_pass_two_delivery_and_pass_one_numbering(tmp_path, anglerfish_here):
    from venus_world_passes import WorldPasses

    wb, _ = _copy_world_sandbox(tmp_path)
    places = replay.vctx.load_places(wb)
    signal = "A slow green pulse."
    archived = {"divination": {"time_of_day": "evening_star", "sky_weather": "mist",
                                "venus_message": "Rose light lay on the water.", "happenings": [
                                    _happening("Older sound", "The Dock") | {"carried_from": 1, "world_entry_id": "we-002"},
                                    _happening("Returning light", "The Study") | {"returning_thread": {"entry_id": "we-003"}},
                                    _happening("Silt knot", "The Warm Spring") | {"carried_from": 1},
                                ]},
                "resident_trajectories": [{"id": "anglerfish", "deep_signal": "One new pulse."}] if anglerfish_here else []}
    entries = [{"id": "we-001", "text": "Faded light.", "active": False},
               {"id": "we-002", "text": "A bell held under the boards.", "active": True, "kind": "phenomenon",
                "where": [{"type": "place", "id": "The Dock"}], "experiences": source()},
               {"id": "we-003", "text": "A pin on the sill.", "active": True,
                "where": [{"type": "place", "id": "The Study"}]}]
    passes = WorldPasses(record_prompt="", growth_prompt="", episode=2, world_episodes=[{"id": "episode-001", "episode": 1}],
                         world_state={"world_entries": entries}, signal={"active_signal_for_diviner": signal}, places=places,
                         residents={}, recent_window=3, block_text=replay.vctx.load_block_text(),
                         check_story_dates=lambda *args: None, episode_slice=archived,
                         phenomenon_fade_after_unseen=1)
    record_input = passes.record_messages()[0]["content"]
    assert "Older sound** (The Dock, lingering from Episode 1) -> numbered line #1" in record_input
    assert "Returning light** (The Study) -> numbered line #2" in record_input
    # A carried happening with no line sits apart, never under the "already in your list" heading.
    labels = replay.vctx.load_block_text()["world_passes"]
    linked, unlinked = record_input.split(labels["carried_unlinked_heading"], 1)
    assert "Silt knot" not in linked.split(labels["carried_happenings_heading"], 1)[1]
    assert unlinked.split("\n\n", 2)[2].startswith("- **Silt knot** (The Warm Spring, lingering from Episode 1)\n")
    draft = empty_record()
    assert passes.code_fades(draft) == []
    assert passes.skipped_live_fades[0]["id"] == "we-002"
    draft["world_entries"]["fade"] = [{"index": 1, "experiences": source("episode-002")}]
    assert passes.code_fades(draft) == passes.skipped_live_fades == []
    assert not passes.entries_after(draft)[1]["active"]
    prompt = passes.growth_messages(passes.record_preview(draft))[0]["content"]
    assert "The waiting pulse from The Deep reached Venus tonight" in prompt
    assert ("The Anglerfish was away from The Deep tonight" in prompt) is not anglerfish_here
    assert prompt.index('"active_signal_for_diviner": "A slow green pulse."') < prompt.index("The waiting pulse")


def test_links_follow_merges_and_require_clear_embedding_matches(tmp_path):
    wb, _ = _copy_world_sandbox(tmp_path)
    places = replay.vctx.load_places(wb)
    tonight = "episode-002"
    entries = [{"id": "merged", "active": False, "merged_into": "one"},
               {"id": "ended", "active": False},
               {"id": "one", "text": "A current stirred under a board.", "active": True,
                "where": [{"type": "place", "id": "The Dock"}], "experiences": source(tonight)},
               {"id": "two", "text": "A nail ticked.", "active": True,
                "where": [{"type": "place", "id": "The Dock"}], "experiences": source(tonight)}]
    happenings = [_happening("A current", "The Dock"),
                  _happening("Still stirring", "The Dock") | {"world_entry_id": "merged", "carried_from": 1},
                  _happening("An ended stir", "The Dock") | {"world_entry_id": "ended", "carried_from": 1}]

    class Embedder:
        def embed(self, texts, *, use_cache):
            assert len(texts) == 3 and not use_cache
            return [[1, 0], [0.85, 0.5268], [0.62, 0.7846]]

    linked, audit = replay.carry.link_entries(happenings, {}, entries, places, {}, tonight, Embedder())
    assert [item["world_entry_id"] for item in linked] == ["one", "one", None]
    assert [item["reason"] for item in audit] == ["embedding_match", "followed_merge", "entry_ended"]
    assert audit[0]["scores"] == pytest.approx({"one": 0.85, "two": 0.62}, abs=0.0001)
    linked, audit = replay.carry.link_entries(happenings[:1], {}, entries, places, {}, tonight)
    assert linked[0]["world_entry_id"] is None and audit[0]["reason"] == "ambiguous_without_embeddings"


def test_an_entry_at_the_happenings_own_place_outranks_its_wider_reach(tmp_path):
    wb, _ = _copy_world_sandbox(tmp_path)
    places = replay.vctx.load_places(wb)
    mist = _happening("The low mist", "The Forest", "Mist hung between trunks.")
    mist["how_it_can_be_sensed"].append({"from": "The Dock", "what": "Fog touched the boards.", "edge": "Damp air."})
    entries = [{"id": "dock", "text": "A nail ticked.", "active": True,
                "where": [{"type": "place", "id": "The Dock"}], "experiences": source("episode-002")},
               {"id": "forest", "text": "Mist hung.", "active": True,
                "where": [{"type": "place", "id": "The Forest"}], "experiences": source("episode-002")}]
    linked, audit = replay.carry.link_entries([mist], {}, entries, places, {}, "episode-002")
    assert linked[0]["world_entry_id"] == "forest" and audit[0]["candidates"] == ["forest"]
    assert replay.carry.sensed_text(mist) == "Mist hung between trunks."
    assert replay.carry.sensed_text(mist | {"where": "The Grotto"}) == "Mist hung between trunks. Fog touched the boards."

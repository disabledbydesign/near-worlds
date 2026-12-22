"""Pilot 7 Wave A, stream S2 (the Diviner): the input boundary (A2), the rolls and schema (A3)
and the novelty log (A5). Synthetic data only; no model or embedding call is made."""
import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import venus_diviner as vd  # noqa: E402

carry, vdice = vd.carry, vd.vdice
LABELS = vd.vctx.load_block_text()
CLOSING = "Write in English. Return only the JSON that matches the schema."
SEED = """# The World Seed

## 2. Soul

### Narrative Themes

* **Slow Light:** light that takes its time.
* **Small Company:** quiet company kept side by side.
* **Themes Are Open-Ended:** a note on themes, not a theme.

---

## 3. Engine
"""


def card(name, **extra):
    return {"told_as": "a drift", "name": name, "what_happens": f"{name} happens.", "small_details": ["a reed"],
            "left_behind": None, **extra}


def sky():
    return vdice.episode_sky({"time_of_day": "dusk", "sky_weather": "clear_crisp"})


def night_setup(seed=1, rolled=("The Dock", "The Shore"), thread=None):
    return carry.NightSetup(sky(), vdice.Dice(seed), [], [], list(rolled), thread, None, [])


def write_list(path, key, entries):
    path.write_text("".join(f'[[{key}]]\ntext = "{text}"\ngroup = "{group}"\n\n' for text, group in entries),
                    encoding="utf-8")
    return path


def world_record(n, *, happenings=(), cues=None):
    divination = {"happenings": list(happenings)}
    if cues is not None:
        divination["rolled_cues"] = cues
    return {"id": f"episode-{n:03d}", "episode": n, "details": {"divination": divination}}


def ledger_with(episodes=(), **extra):
    return {"continuity": {"world": {"episodes": list(episodes)}}, **extra}


# ---------- A2: the input boundary ----------

def test_only_the_five_card_fields_reach_the_diviner_shuffled_with_the_episode_dice():
    reading = {"day_summary": "LAYER1", "work": [{"label": "LAYER1"}], "the_life_around_the_work": "LAYER1",
               "note": "LAYER1", "venus_currents": [
                   card(f"Card {i}", from_work=["LEAK"], intensity="faint", scale="wide", item_ids=["i01"],
                        unresolved="LEAK") for i in range(6)]}
    cut = vd.diviner_reading(reading)
    assert list(cut) == ["venus_currents"]
    assert all(list(c) == list(vd.CARD_FIELDS) for c in cut["venus_currents"])
    dice = vdice.Dice(5)
    shuffled = vd.shuffle_currents(cut["venus_currents"], dice)
    assert sorted(c["name"] for c in shuffled) == [f"Card {i}" for i in range(6)]
    assert [c["name"] for c in shuffled] != [f"Card {i}" for i in range(6)]
    assert [c["name"] for c in shuffled] == [c["name"] for c in vd.shuffle_currents(cut["venus_currents"], vdice.Dice(5))]
    roll = dice.log[-1]
    assert roll["kind"] == "currents_order" and roll["outcome"] == " | ".join(c["name"] for c in shuffled)
    assert roll["inputs"]["received_order"] == [f"Card {i}" for i in range(6)]
    user = vd.user_message({"venus_currents": shuffled})
    assert user.startswith(LABELS["diviner_currents"]["user_intro"] + "\n\n")
    for absent in ("LAYER1", "LEAK", "faint", "item_ids", "intensity", "scale", "from_work", "day_summary", "work"):
        assert absent not in user


def test_prepare_night_hands_the_model_only_shuffled_cards(tmp_path):
    places = {"_reaches": {}, **{name: {"reaches": []} for name in ("The Dock", "The Shore", "The Bank")}}
    reading = {"day_summary": "LAYER1", "venus_currents": [card("One", intensity="loud"), card("Two"), card("Three")]}
    night, model_reading = vd.prepare_night(ledger_with(), places, reading, world_seed=SEED, seed=3, assign=False)
    assert list(model_reading) == ["venus_currents"]
    assert {c["name"] for c in model_reading["venus_currents"]} == {"One", "Two", "Three"}
    assert all(set(c) == set(vd.CARD_FIELDS) for c in model_reading["venus_currents"])
    assert [r["kind"] for r in night.dice.log].count("currents_order") == 1


def test_quiet_day_shows_its_own_lead_in_and_an_empty_list():
    assert vd.QUIET_DAY == {"venus_currents": []}
    user = vd.user_message(vd.diviner_reading(vd.QUIET_DAY))
    intro, body = user.split("\n\n", 1)
    assert intro == LABELS["diviner_currents"]["quiet_day"] and json.loads(body) == {"venus_currents": []}
    assert "GEMINI-PENDING" not in user


def test_leak_terms_come_from_the_step_1_items_and_the_handle_not_the_handoff():
    packet = {"items": [{"id": "i01", "where": "Harbour College", "text": "Drafted in Obsidian."}]}
    terms = vd.reading_terms(packet, "The Cat naps under Venus.", "Tester")
    assert {"Harbour", "College", "Obsidian", "Tester"} <= terms
    assert vd.reading_terms(None, "", "Tester") == {"Tester"}
    assert vd.reading_terms({"items": []}, "", "the Human") == set()


# ---------- A3: rolls ----------

def test_both_fresh_beginnings_get_distinct_off_cooldown_places_away_from_live_threads():
    names = ["Live", "Recent1", "Recent2", "Old", "Free1", "Free2"]
    places = {"_reaches": {}, **{name: {"reaches": []} for name in names}}
    live = [{"name": "lingering", "resumed": {"where": "Live"}}]
    episodes = [world_record(1, happenings=[{"where": "Old"}]),
                world_record(2, happenings=[{"where": "Recent1"}]),
                world_record(3, happenings=[{"where": "Recent2"}, {"where": "Free1", "carried_from": 2}])]
    for seed in range(25):
        night = carry.prepare_night(ledger_with(episodes, live_happenings=live, last_episode=1), places, seed=seed)
        assert len(night.rolled_places) == 2 and len(set(night.rolled_places)) == 2
        assert set(night.rolled_places) <= {"Old", "Free1", "Free2"}  # cooldown 2 covers both of the last two nights
    assert vdice.rule(vdice.load_rules(), "starting_places.count") == 2
    assert vdice.rule(vdice.load_rules(), "starting_places.cooldown_episodes") == 2


def test_temper_and_motion_cooldown_and_distinct_groups(tmp_path):
    tempers = write_list(tmp_path / "t.toml", "tempers", [("t1", "a"), ("t2", "a"), ("t3", "b"), ("t4", "b")])
    motions = write_list(tmp_path / "m.toml", "motions", [("m1", "x"), ("m2", "y"), ("m3", "y"), ("m4", "z")])
    recent = {"fresh": [{"temper": "t1", "motion": "m2"}, {"temper": "t3", "motion": "m4"}], "returning": None}
    episodes = [world_record(1, cues=recent)]
    seen = set()
    for seed in range(40):
        cues = vd.roll_cues(night_setup(seed), ledger_with(episodes), SEED, tempers_file=tempers, motions_file=motions)
        first, second = cues["fresh"]
        assert first["temper_group"] != second["temper_group"] and first["motion_group"] != second["motion_group"]
        assert {first["temper"], second["temper"]} == {"t2", "t4"}  # t1 and t3 are cooling down
        assert "m2" not in (first["motion"], second["motion"]) and "m4" not in (first["motion"], second["motion"])
        seen.add(first["motion"])
    assert seen == {"m1", "m3"}
    # Past the cooldown window the old cues are free again.
    old = [world_record(1, cues=recent)] + [world_record(n) for n in range(2, 8)]
    freed = {vd.roll_cues(night_setup(seed), ledger_with(old), SEED, tempers_file=tempers,
                          motions_file=motions)["fresh"][0]["temper"] for seed in range(40)}
    assert "t1" in freed or "t3" in freed
    assert vdice.rule(vdice.load_rules(), "diviner_cues.cooldown_episodes") == 6


def test_cooldown_lifts_rather_than_leaving_nothing_to_roll(tmp_path):
    tempers = write_list(tmp_path / "t.toml", "tempers", [("t1", "a"), ("t2", "b")])
    motions = write_list(tmp_path / "m.toml", "motions", [("m1", "x"), ("m2", "y")])
    recent = {"fresh": [{"temper": "t1", "motion": "m1"}, {"temper": "t2", "motion": "m2"}]}
    cues = vd.roll_cues(night_setup(), ledger_with([world_record(1, cues=recent)]), SEED,
                        tempers_file=tempers, motions_file=motions)
    assert {item["temper"] for item in cues["fresh"]} == {"t1", "t2"}


def test_themes_come_from_the_seed_and_active_emerging_themes_and_reach_the_returning_thread():
    assert vd.seed_themes(SEED) == ["**Slow Light:** light that takes its time.",
                                    "**Small Company:** quiet company kept side by side."]
    ledger = ledger_with(world_state={"emerging_themes": [{"text": "Moss that remembers", "active": True},
                                                          {"text": "FADED THEME", "active": False}]})
    rolled = set()
    for seed in range(40):
        night = night_setup(seed, thread={"place": "The Bank", "kind": "open_mystery"})
        cues = vd.roll_cues(night, ledger, SEED)
        themes = [item["theme"] for item in cues["fresh"]]
        assert len(set(themes)) == 2
        assert cues["returning"]["place"] == "The Bank"
        rolled.update(themes + [cues["returning"]["theme"]])
        kinds = [r["kind"] for r in night.dice.log]
        assert kinds == ["temper", "motion", "theme"] * 2 + ["theme"]
    assert rolled == {*vd.seed_themes(SEED), "Moss that remembers"}
    with pytest.raises(ValueError, match="Narrative Themes"):
        vd.roll_cues(night_setup(), ledger_with(), "# No themes here\n")


def test_real_lists_load_from_their_prompt_files():
    tempers = vd.load_cue_list(vd.TEMPERS_FILE, "tempers")
    motions = vd.load_cue_list(vd.MOTIONS_FILE, "motions")
    assert len(tempers) == 44 and len({t["group"] for t in tempers}) == 4
    assert len(motions) == 48 and len({m["group"] for m in motions}) == 4


def test_rolled_cues_go_into_the_world_record_for_the_cooldown():
    chronicler = vd.chronicler
    cues = {"fresh": [{"temper": "t1", "motion": "m1"}], "returning": None}
    details = chronicler._keep_happening_kinds({"divination": {"happenings": []}}, {"happenings": [], "rolled_cues": cues})
    assert details["divination"]["rolled_cues"] == cues
    assert vd.recent_cues([{"details": details}], 6) == {"tempers": ["t1"], "motions": ["m1"]}


# ---------- A3: the dice block and the schema ----------

def assembled(tmp_path, night):
    wb = vd.config.story_paths()["worldbuilding"]
    return vd.assemble_diviner_system(worldbuilding=wb, story_dir=tmp_path, night=night, handle="the Human")


def test_dice_block_sits_before_the_closing_line_and_names_every_roll(tmp_path):
    night = night_setup(4, thread={"place": "The Bank", "kind": "open_mystery", "text": "What hums?"})
    night.cues = vd.roll_cues(night, ledger_with(), SEED)
    prompt = assembled(tmp_path, night)
    ids = [block.block_id for block in prompt.blocks]
    job = ids.index("diviner_job")
    assert ids[job + 1:job + 3] == ["diviner_rolls", "diviner_job_closing"]
    blocks = {block.block_id: block.text for block in prompt.blocks}
    assert blocks["diviner_job_closing"] == CLOSING and CLOSING not in blocks["diviner_job"]
    rolls = LABELS["diviner_rolls"]
    first, second = night.cues["fresh"]
    lines = [rolls["fresh_item"].format(label=rolls[f"fresh_label_{n}"], place=item["place"], temper=item["temper"],
                                        motion=item["motion"], theme=item["theme"])
             for n, item in ((1, first), (2, second))]
    lines.append(rolls["returning_item"].format(place="The Bank", theme=night.cues["returning"]["theme"]))
    assert blocks["diviner_rolls"] == "\n\n".join((rolls["heading"], rolls["intro"], "\n".join(lines)))
    assert prompt.verbatim.count(blocks["diviner_rolls"] + "\n\n" + CLOSING) == 1
    assert not re.search(r"\{[a-z_]+\}", prompt.verbatim) and "GEMINI-PENDING" not in prompt.verbatim
    assert "diviner_starting_places" not in ids


def test_a_beginning_without_a_rolled_place_gets_the_no_place_line(tmp_path):
    night = night_setup(2, rolled=("The Dock",))
    night.cues = vd.roll_cues(night, ledger_with(), SEED)
    text = next(b.text for b in assembled(tmp_path, night).blocks if b.block_id == "diviner_rolls")
    rolls, second = LABELS["diviner_rolls"], night.cues["fresh"][1]
    assert second["place"] is None
    assert rolls["fresh_item_no_place"].format(label=rolls["fresh_label_2"], temper=second["temper"],
                                               motion=second["motion"], theme=second["theme"]) in text
    assert text.count("(at The Dock)") == 1


@pytest.mark.parametrize("assign", [False, True])
def test_assign_currents_toggle(tmp_path, assign):
    places = {"_reaches": {}, **{name: {"reaches": []} for name in ("The Dock", "The Shore", "The Bank")}}
    reading = {"venus_currents": [card("One"), card("Two"), card("Three")]}
    night, model_reading = vd.prepare_night(ledger_with(), places, reading, world_seed=SEED, seed=9, assign=assign)
    text = next((b.text for b in assembled(tmp_path, night).blocks if b.block_id == "diviner_rolls"), "")
    names = [c["name"] for c in model_reading["venus_currents"]]
    suffix = LABELS["diviner_rolls"]["carried_currents_suffix"].split("{currents}")[0]
    if assign:
        first, second = night.cues["fresh"]
        assert first["currents"] == [names[0], names[2]] and second["currents"] == [names[1]]
        assert LABELS["diviner_rolls"]["carried_currents_suffix"].format(currents=f"{names[0]}, {names[2]}") in text
        assert any(r["kind"] == "currents_assignment" for r in night.dice.log)
    else:
        assert all("currents" not in item for item in night.cues["fresh"]) and suffix not in text
    assert vd.config.diviner_settings()["assign_currents_to_happenings"] is False


def test_single_card_goes_to_both_and_a_quiet_day_adds_no_suffix():
    cues = {"fresh": [{}, {}]}
    vd.assign_currents(cues, [card("Only")], vdice.Dice(1))
    assert [item["currents"] for item in cues["fresh"]] == [["Only"], ["Only"]]
    cues = {"fresh": [{}, {}]}
    vd.assign_currents(cues, [], vdice.Dice(1))
    assert [item["currents"] for item in cues["fresh"]] == [[], []]


def test_job_file_is_the_section_9_5_drop_in_with_the_sky_bullet_replaced():
    plan = (vd.REPO / "docs/pilot7-build-plan.md").read_text(encoding="utf-8")
    section = plan.split("### 9.5. ", 1)[1].split("\n### 9.6. ", 1)[0]
    drop_in = re.search(r"```markdown\n(.*?)\n```", section, re.S)[1]
    job = (vd.REPO / "prompts/roles/diviner-job.md").read_text(encoding="utf-8")
    old = next(line for line in drop_in.splitlines() if line.startswith("- `sky_and_weather`:"))
    new = next(line for line in job.splitlines() if line.startswith("- `sky_and_weather`:"))
    assert "heavy pressure" in old and "heavy pressure" not in new
    assert job.strip() == drop_in.replace(old, new).strip()
    assert re.findall(r"\{[a-z_]+\}", job) == ["{handle}"]
    opening = (vd.REPO / "prompts/roles/diviner-opening.md").read_text(encoding="utf-8")
    assert "as small sensory currents, weathers, and turns, never as the work itself." in opening
    assert "moods and pressures" not in opening


def test_first_noticed_is_leak_checked():
    out = {"first_noticed": "A smell of Obsidian.", "episode_weave": "", "venus_message": None, "sky_and_weather": "",
           "happenings": []}
    checks = vd.check({"venus_currents": []}, out, {"done_reason": "stop"}, 1000, {"Obsidian"}, expected_count=0)
    assert checks["possible_leaks"] == [{"in": "first_noticed", "terms": ["Obsidian"]}]


# ---------- A5: the novelty log ----------

class FakeEmbedder:
    """Vectors by keyword, so the closest match is known in advance."""
    AXES = ("moss", "light", "water")

    def __init__(self):
        self.calls = []

    def embed(self, texts, *, use_cache=True):
        self.calls.append(list(texts))
        return [[float(axis in text) for axis in self.AXES] for text in texts]


def test_novelty_log_names_the_closest_recent_happening():
    episodes = [world_record(1, happenings=[{"name": "Too old", "kind": "moss", "what_begins": "moss"}]),
                world_record(2, happenings=[{"name": "Moss creep", "kind": "slow", "what_begins": "moss spreads"},
                                            {"name": "Carried", "kind": "light", "what_begins": "light",
                                             "carried_from": 1}]),
                world_record(3, happenings=[{"name": "Lamp", "kind": "light", "what_begins": "light pools"}])]
    output = {"happenings": [{"name": "New moss", "kind": "moss", "what_begins": "moss again"},
                             {"name": "New water", "kind": "water", "what_begins": "water"}]}
    embedder = FakeEmbedder()
    log = vd.novelty_log(output, ledger_with(episodes), embedder, window=2)
    assert log["window_episodes"] == 2 and log["compared_with"] == 2
    assert log["happenings"][0] == {"name": "New moss", "closest": {"episode": 2, "name": "Moss creep", "score": 1.0}}
    assert log["happenings"][1]["closest"]["score"] == 0.0
    assert embedder.calls[0][:2] == ["moss moss again", "water water"]


def test_novelty_log_never_fails_the_night():
    class Broken:
        def embed(self, texts, *, use_cache=True):
            raise RuntimeError("ollama is asleep")
    output = {"happenings": [{"name": "x", "kind": "moss", "what_begins": "moss"}]}
    episodes = [world_record(1, happenings=[{"name": "y", "kind": "moss", "what_begins": "moss"}])]
    assert vd.novelty_log(output, ledger_with(episodes), Broken(), window=3) == {"error": "RuntimeError: ollama is asleep"}
    assert "skipped" in vd.novelty_log(output, ledger_with(episodes), None, window=3)
    assert "skipped" in vd.novelty_log(output, ledger_with(episodes), FakeEmbedder(), window=0)
    assert vd.novelty_log(output, ledger_with(), FakeEmbedder(), window=3)["happenings"] == [{"name": "x", "closest": None}]


def test_replay_comparison_prints_card_fields_and_older_currents():
    import venus_replay as replay
    old = {"venus_currents": [{"name": "Old", "intensity": "faint", "description": "d", "movement": "m", "unresolved": None}]}
    new = {"venus_currents": [card("New", item_ids=["i01"])]}
    text = replay._currents_comparison(old, new)
    assert "- Intensity: faint" in text and "- Unresolved: (null)" in text
    assert "- What happens: New happens." in text and "- Small details: a reed" in text and "- Left behind: (null)" in text
    assert "i01" not in text

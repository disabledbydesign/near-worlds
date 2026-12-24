"""Section 19 sky, turn footprints, and persistence with deterministic callers."""
from __future__ import annotations

import json
import re
import sys
import tomllib
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import venus_chronicler as chron
import venus_context as context
import venus_dice as dice
import venus_diviner as diviner
import venus_memory as memory
import venus_narrator as narrator
import venus_world_entries as entries


LABELS = context.load_block_text()
PHASES = ("sunset", "dusk", "late_evening", "deep_night", "predawn", "dawn")
FOREST, PORCH, DOCK, SURFACE, DEEP, GROTTO = (
    "The Forest", "The Porch", "The Dock", "The Water's Surface", "The Deep", "The Grotto"
)
PLACES = {
    FOREST: {"neighbours": [PORCH, DOCK], "reaches": [{"id": "lake_surface", "quality": "distant"}]},
    PORCH: {"neighbours": [FOREST, DOCK]},
    DOCK: {"neighbours": [PORCH, FOREST, SURFACE], "reaches": [{"id": "lake_surface", "quality": "direct"}]},
    SURFACE: {"neighbours": [DOCK, DEEP]},
    DEEP: {"neighbours": [SURFACE, GROTTO]},
    GROTTO: {"neighbours": [DEEP]},
}


def sky_for(phase):
    return dice.episode_sky({"time_of_day": phase, "sky_weather": "soft_mist"})


def happening(*footprint, origin=FOREST, edge_only=False):
    return {"name": "H", "id": "episode-001/happening-1", "where": origin, "edge_only": edge_only,
            "how_it_can_be_sensed": [{"from": place, "what": f"Full at {place}", "edge": f"Edge at {place}"}
                                    for place in footprint]}


def force_turn(turn, h, engaged=(), *, seed=31):
    d = dice.Dice(seed, rules={"turns": {turn: 1}})
    return narrator.roll_happening_turn(d, h, PLACES, engaged)


def test_sky_tables_late_night_tilt_and_weather_anti_repeat(tmp_path):
    rules = dice.load_rules()
    normal = dict(zip(PHASES, (2, 3, 3, 1, 1, 1)))
    late = dict(zip(PHASES, (1, 1, 2, 3, 3, 1)))
    weather = dict.fromkeys(("clear_crisp", "soft_mist", "gentle_rain", "venusian_bands",
                             "clearing_after_rain", "mild_breeze", "thin_high_haze", "fine_drizzle",
                             "still_mild_air", "drifting_cloud_ribbons", "silver_dew_chill",
                             "warm_woodland_draft", "brisk_gusts", "low_water_fog"), 2)
    assert rules["time_of_day"] == {"normal": normal, "late_night": late}
    assert rules["sky_weather"] == weather
    previous = None
    for seed in range(30):
        d = dice.Dice(seed)
        sky = d.roll_episode_sky(late_night=True, previous_weather=previous)
        assert sky == dice.Dice(seed).roll_episode_sky(late_night=True, previous_weather=previous)
        assert d.log[0]["inputs"]["weights"] == late
        assert d.log[1]["inputs"]["weights"] == {k: v for k, v in weather.items() if k != previous}
        assert sky["sky_weather"] != previous
        assert sky["venus_visible"] == (sky["time_of_day"] != "deep_night")
        previous = sky["sky_weather"]
    d.save(tmp_path / "dice-rolls.json", sky=sky)
    assert dice.episode_sky(json.loads((tmp_path / "dice-rolls.json").read_text(encoding="utf-8"))) == sky
    d = dice.Dice(0)
    d.roll_episode_sky()
    assert d.log[0]["inputs"]["weights"] == normal


def test_weather_skips_the_last_two_nights():
    for seed in range(30):
        d = dice.Dice(seed)
        sky = d.roll_episode_sky(previous_weather="soft_mist", recent_weathers=["soft_mist", "gentle_rain"])
        assert sky["sky_weather"] not in ("soft_mist", "gentle_rain")
        assert "soft_mist" not in d.log[1]["inputs"]["weights"]
        assert "gentle_rain" not in d.log[1]["inputs"]["weights"]

    d = dice.Dice(0)
    all_weathers = list(dice.load_rules()["sky_weather"].keys())
    sky = d.roll_episode_sky(previous_weather=all_weathers[0], recent_weathers=all_weathers[1:])
    assert sky["sky_weather"] != all_weathers[0]
    assert set(d.log[1]["inputs"]["weights"]) == set(all_weathers[1:])

    assert dice.load_rules()["sky_weather_memory"]["nights"] == 2


@pytest.mark.parametrize("phase", PHASES)
def test_venus_schema_and_normalization_by_phase(phase):
    sky = sky_for(phase)
    visible = phase != "deep_night"
    prop = diviner.build_schema([FOREST], venus_visible=sky["venus_visible"])["properties"]["venus_message"]
    assert prop["type"] == ("string" if visible else "null")
    assert diviner.build_schema([FOREST])["properties"]["venus_message"]["type"] == ["string", "null"]
    if visible:
        assert prop["minLength"] == 1 and not re.search(prop["pattern"], "  ")
    value = "A small light." if visible else None
    clean, fixes = diviner.add_episode_sky({"venus_message": value}, sky)
    assert clean["venus_message"] == value and not fixes
    stray = {"venus_message": "  " if visible else "A stray light."}
    clean, [fix] = diviner.add_episode_sky(stray, sky)
    assert clean["venus_message"] is None
    assert fix["received"] == stray["venus_message"]


@pytest.mark.parametrize("resident", ["anglerfish", "jellyfish", "cat"])
@pytest.mark.parametrize("phase", PHASES)
def test_opening_labels_follow_resident_and_phase(resident, phase):
    sky = sky_for(phase)
    div = {"sky_and_weather": "SKY_SENTINEL", "venus_message": "LIGHT_SENTINEL" if sky["venus_visible"] else None, **sky}
    assembled = context.assemble_context("resident.opening", resident_id=resident, divination=div)
    deep = resident == "anglerfish"
    phase_text = LABELS["episode_sky"][("phase_deep_" if deep else "phase_") + phase]
    line = LABELS["episode_sky"]["resident_phase"].format(phase_text=phase_text)
    suffix = "_absent" if phase == "deep_night" else "_morning" if phase in ("predawn", "dawn") else ""
    venus = LABELS["evening"][("venus_deep" if deep else "venus") + suffix]
    venus = venus.format(venus_message=div["venus_message"])
    assert assembled.verbatim.index(line) < assembled.verbatim.index(venus)
    assert ("SKY_SENTINEL" in assembled.verbatim) is not deep
    if deep:
        assert "Topside sky_and_weather withheld from a creature that knows only the deep" in assembled.render_annotated()
    if phase == "deep_night":
        assert memory.opening_query_texts(mood="calm", venus_message=None, sky_and_weather="sky", phase_text=phase_text) == [
            "sky", phase_text, "calm"]


@pytest.mark.parametrize("rolled", [True, False])
def test_sky_givens_and_sanitized_story_handoff(rolled):
    sky = sky_for("deep_night") if rolled else {}
    div = {"venus_message": None, "sky_and_weather": "SKY_SENTINEL", **sky}
    narrator_prompt = context.assemble_context("narrator.system", active_residents=["cat"], divination=div).verbatim
    diviner_prompt = diviner.assemble_diviner_system(sky=sky).verbatim
    story = chron.build_story_chronicler_slice({"episode": 1}, div, {}, set(PLACES))
    story_prompt = context.assemble_context("chronicler.story", chronicler_data=story).verbatim
    if not rolled:
        assert "**Time of day & starting sky:**" not in narrator_prompt + story_prompt
        assert "## Time of day and starting sky (rolled" not in diviner_prompt
        assert "**Time of day:**" not in context.assemble_context("resident.opening", resident_id="cat", divination=div).verbatim
        assert not dice.episode_sky(story["divination"])
        return
    assert {key: story["divination"][key] for key in sky} == sky
    assert story["divination"]["venus_message"] is None
    sky_args = {"phase_text": LABELS["episode_sky"]["phase_deep_night"],
                "weather_text": LABELS["episode_sky"]["weather_soft_mist"]}
    assert LABELS["episode_sky"]["diviner_given"].format(**sky_args) in diviner_prompt
    assert LABELS["episode_sky"]["storyteller_line"].format(**sky_args) in story_prompt
    assert narrator_prompt.index(LABELS["episode_sky"]["narrator_line"].format(**sky_args)) < narrator_prompt.index("SKY_SENTINEL")


@pytest.mark.parametrize(
    "turn,targets,footprint,edge_only,still_active",
    [
        ("deepens", set(), {FOREST}, False, True),
        ("shifts", {DOCK, PORCH}, None, True, True),
        ("fades", set(), {FOREST}, True, False),
        ("hides", set(), {FOREST}, True, True),
        ("reveals", {FOREST}, {FOREST}, False, True),
        ("misleads", set(), {FOREST}, True, True),
        ("answers", {DOCK, PORCH}, None, True, True),
        ("echoes", {DOCK, PORCH}, None, True, True),
        ("turns toward whoever approached", {PORCH, DOCK}, {FOREST, PORCH, DOCK}, True, True),
        (dice.LINGER_TURN, set(), {FOREST}, True, True),
        ("offers itself", {PORCH, DOCK}, None, False, True),
        ("plays along", {PORCH, DOCK}, {FOREST}, True, True),
        ("warms", set(), {FOREST}, True, True),
        ("becomes ordinary", set(), {FOREST}, True, True),
        ("gets in the way", set(), {FOREST}, True, True),
        ("is shared", {DOCK, PORCH}, None, True, True),
    ],
)
def test_every_turn_has_a_seeded_effect(turn, targets, footprint, edge_only, still_active):
    rules = dice.load_rules()["turns"]
    assert len(rules) == 16 and set(rules.values()) == {1} and turn in rules and "lingers past dawn" not in rules
    h = happening(FOREST, edge_only=turn != "hides")
    effect = force_turn(turn, h, (PORCH, DOCK))
    assert effect == force_turn(turn, h, (DOCK, PORCH))
    selected = set(effect["target_places"])
    if footprint is None:
        assert len(selected) == 1 and selected <= targets
        footprint = selected if turn == "shifts" else {FOREST, *selected}
    else:
        assert selected == targets
    assert set(effect["places"]) == footprint
    assert effect["edge_only"] is edge_only and effect["still_active"] is still_active
    ctx = {"block_text": LABELS, "block_text_used": set()}
    line = context._happening_turn_line(ctx, "H", effect)
    assert f"- **H** rolled `{turn}`" in line
    assert all(place in line for place in footprint)


def test_forest_answers_routes_from_footprint():
    local = force_turn("answers", happening(FOREST))
    lake = force_turn("answers", happening(FOREST, SURFACE))
    outward = force_turn("answers", happening(DEEP, SURFACE, origin=DEEP))
    assert local["target_places"][0] in {PORCH, DOCK} and not local["crosses_lake"]
    assert lake["target_places"][0] in {DEEP, GROTTO} and lake["crosses_lake"]
    assert outward["target_places"][0] in {PORCH, DOCK, GROTTO} and outward["crosses_lake"]
    ctx = {"block_text": LABELS, "block_text_used": set()}
    assert LABELS["narrator_resolve"]["turn_effect_answers_local"].format(
        added_place=local["target_places"][0], places=FOREST) in context._happening_turn_line(ctx, "H", local)
    assert LABELS["narrator_resolve"]["turn_effect_answers"].format(
        added_place=lake["target_places"][0], places=", ".join(lake["previous_places"])
    ) in context._happening_turn_line(ctx, "H", lake)


def test_reveals_restores_origin_after_shift_and_offer_defaults_to_origin():
    for turn in ("reveals", "offers itself"):
        effect = force_turn(turn, happening(PORCH, edge_only=True))
        assert set(effect["places"]) == {FOREST, PORCH}
        assert effect["target_places"] == [FOREST]
        assert not effect["edge_only"]
        [updated], _, _ = narrator.enforce_happening_updates(
            [happening(PORCH)], [], {"H": effect}, {"H": happening(FOREST)}
        )
        assert next(s["what"] for s in updated["sensed_by_place"] if s["from"] == FOREST) == f"Full at {FOREST}"


@pytest.mark.parametrize("blocked", ["echoes", "is shared", "shifts", "answers", "turns toward whoever approached", "plays along"])
def test_ineligible_turn_rerolls_and_logs_exclusion(blocked, monkeypatch):
    d = dice.Dice(1)
    rolls = iter((blocked, "deepens"))
    def pick(options, weights):
        chosen = next(rolls)
        assert chosen in options and dice.LINGER_TURN not in options
        return [chosen]
    monkeypatch.setattr(d.rng, "choices", pick)
    footprint = (FOREST, SURFACE, DEEP, GROTTO) if blocked == "answers" else tuple(PLACES)
    effect = narrator.roll_happening_turn(d, happening(*footprint), PLACES, previous="lingers past dawn")
    [rejected] = effect["rerolls"]
    assert rejected["turn"] == blocked
    assert rejected["reason"] in ("no_engaged_resident", "no_eligible_destination")
    assert d.log[0]["inputs"]["rejected"] == rejected["reason"]
    assert set(d.log[1]["inputs"]["excluded"]) == {blocked, dice.LINGER_TURN}
    assert effect["turn"] == "deepens"


def test_no_consecutive_turn_repeats_for_a_happening():
    def sequence(seed):
        d = dice.Dice(seed)
        previous = None
        for _ in range(40):
            effect = narrator.roll_happening_turn(d, happening(FOREST), PLACES, [PORCH], previous=previous)
            assert effect["turn"] != previous
            previous = effect["turn"]
            yield previous, effect["target_places"]
    assert list(sequence(100)) == list(sequence(100))
    assert len(set(turn for turn, _ in sequence(100))) > 10


def test_resolve_enforces_places_edge_and_fade_with_logged_fallbacks():
    original = happening(FOREST)
    current = happening(FOREST, PORCH)
    effect = force_turn("echoes", current)
    reply = {"name": "H", "still_active": False, "edge_only": True,
             "sensed_by_place": [{"from": DEEP, "what": "Elsewhere.", "edge": "Elsewhere."}]}
    [updated], rejected, duplicates = narrator.enforce_happening_updates(
        [current], [reply, reply], {"H": effect}, {"H": original}
    )
    assert duplicates == [reply] and reply["still_active"] is False
    assert updated["still_active"] is True and updated["edge_only"] is False
    senses = {s["from"]: s for s in updated["sensed_by_place"]}
    assert list(senses) == effect["places"]
    assert senses[PORCH] == current["how_it_can_be_sensed"][1]
    target = effect["target_places"][0]
    assert senses[target] == {"from": target, "what": f"Edge at {FOREST}", "edge": f"Edge at {FOREST}"}
    assert {r["reason"] for r in rejected} == {"still_active", "edge_only", "unexpected_place", "restored_place", "duplicate_update"}
    for turn in ("fades", "hides"):
        [updated], rejected, _ = narrator.enforce_happening_updates(
            [current], [], {"H": force_turn(turn, current)}, {"H": original}
        )
        assert updated["still_active"] == (turn != "fades")
        assert updated["edge_only"] == (turn == "hides")
        assert any(r["reason"] == "missing_update" for r in rejected)


def test_cross_place_exchange_keeps_largest_group_and_logs_total_drop():
    residents = {"a": {"place": DEEP}, "b": {"place": FOREST}, "c": {"place": FOREST}, "d": {"place": PORCH}}
    parts, rejected = narrator._judge_exchange_group({"participants": ["a", "b", "d", "c"]}, residents)
    assert parts == ["b", "c"]
    assert rejected["dropped_participants"] == ["a", "d"]
    parts, rejected = narrator._judge_exchange_group({"initiator": "a", "responder": "b"}, residents)
    assert parts == [] and rejected["dropped_participants"] == ["a", "b"]


def test_linger_world_slice_uses_last_footprint_and_grants_only_overlapping_phenomena():
    h = happening(FOREST)
    ep = {"episode": 1, "happenings": [h], "rounds": [
        {"round": 1, "happening_turns": {"H": "lingers past dawn"}},
        {"round": 2, "happening_turns": {"H": "shifts"}, "happening_turn_effects": {"H": {"places": [DOCK]}}},
    ]}
    world = chron.build_world_chronicler_slice(ep, {"happenings": [h]}, {}, set(PLACES), {})
    [linger] = world["lingering_happenings"]
    assert linger == {"name": "H", "happening_id": h["id"], "turn": dice.LINGER_TURN, "places": [DOCK]}
    def append(place, kind="a_few_nights", anchor_type="place"):
        return {"text": place, "where": [{"type": anchor_type, "id": place}], "gone_in": kind,
                "experiences": [{"episode_id": "episode-001", "experience": place}]}
    ops = {"append": [append(DOCK), append(FOREST), append("lake_surface", anchor_type="reach"),
                      append(DOCK, kind="until_changed")], "attach_experience": [], "revise": [], "fade": []}
    stored = entries.apply_world_entries_ops([], ops, linger_places=set(linger["places"]), places=PLACES)
    assert [item.get("linger_grace_nights") for item in stored] == [1, None, 1, None]


def test_approved_model_copy_matches_drafts_byte_for_byte():
    root = Path(__file__).resolve().parents[1]
    drafts = (root / "docs/post-pilot-prompt-drafts.md").read_text(encoding="utf-8")
    section = drafts.split("## 19. ", 1)[1].split("## 20. ", 1)[0]
    superseding = drafts.split("### 21.6 ", 1)[1].split("### 21.9 ", 1)[0]
    section23 = drafts.split("### 23.4 ", 1)[1]
    for keys, labels in ((("turn_effect_", "happening_turn_effect"), "narrator_resolve"),
                         (("phase_", "weather_", "diviner_given", "narrator_line", "resident_phase", "storyteller_line"), "episode_sky"),
                         (("venus", "sky"), "evening")):
        approved = {}
        for text in section, superseding, section23:
            for row in text.splitlines():
                if row.strip().startswith(keys) and ' = "' in row:
                    approved.update(tomllib.loads(row.strip()))
        assert approved
        # Pilot 7: Gemini's brief 20 reworded diviner_given (no "heavy pressure", no raw `reaches = []`).
        superseded = {"diviner_given"}
        assert {k: LABELS[labels][k] for k in approved if k not in superseded} == {
            k: v for k, v in approved.items() if k not in superseded}
    assert "heavy pressure" not in LABELS["episode_sky"]["diviner_given"]
    assert "{phase_text}" in LABELS["episode_sky"]["diviner_given"] and "{weather_text}" in LABELS["episode_sky"]["diviner_given"]
    for heading, filename in (("19.1", "narrator-resolve.md"), ("19.2", "diviner-job.md")):
        draft = section.split(f"### {heading} ", 1)[1]
        replacement = re.search(r"```markdown\n(.*?)\n +```", draft, re.S)[1]
        cut = "\n".join(line[3:] for line in replacement.splitlines()
                        if "- `sensed_by_place`:" not in line and "- `venus_message`:" not in line).strip()
        job = (root / "prompts/roles" / filename).read_text(encoding="utf-8")
        # Pilot 7 §9.5 replaced the whole Diviner job file (checked in test_venus_diviner), and brief 24
        # replaced the whole narrator-resolve.md (checked in test_venus_journeys).
        assert cut in job or heading in ("19.1", "19.2")
        if heading == "19.2":
            plan = (root / "docs/pilot6-tuning-plan.md").read_text(encoding="utf-8")
            venus = next(line.strip() for line in plan.splitlines() if line.strip().startswith("- `venus_message`:"))
            assert venus in job

def test_hides_caps_next_round_and_fades_ends_happening(tmp_path, monkeypatch):
    place = "The Study"
    div = {"happenings": [happening(place, origin=place)], "venus_message": None, **sky_for("deep_night")}
    original_pick = dice.Dice._pick

    def pick(self, kind, who, weights, note="", inputs=None):
        if kind == "turn":
            forced = {1: "hides", 2: "fades"}[inputs["round"]]
            assert forced in weights
            weights = {forced: weights[forced]}
        return original_pick(self, kind, who, weights, note, inputs)

    monkeypatch.setattr(dice.Dice, "_pick", pick)
    monkeypatch.setattr(dice.Dice, "d20", lambda self: 20)

    def fake(label, messages, schema):
        if label == "cat.opening":
            reply = {"where_i_go": place, "my_opening": "I sit by the window."}
        elif label == "narrator.navigation.opening.cat":
            listed = schema["properties"]["fitting_places"]["items"]["enum"]
            reply = {"pull": "The window.", "fitting_places": [place if place in listed else listed[0]],
                     "reason": "The window is here."}
        elif label.startswith("narrator.first_contact"):
            strength = "full" if "Strength: full" in messages[-1]["content"] else "edge"
            reply = {"translations": [{"resident": "cat", "happening": "H", "strength": strength, "text": "A sound."}]}
        elif label.startswith("cat.round"):
            reply = {"notices": [], "what_i_do": "I listen.", "move_to": None, "meanwhile": ""}
        elif label.startswith("narrator.judge"):
            reply = {"action_judgments": [], "holding_checks": [], "exchanges": [], "contests": [], "keen_on": []}
        elif label.startswith("narrator.resolve"):
            update = {"name": "H", "still_active": True, "sensed_by_place": []}
            reply = {"outcomes": [], "room_events": [], "happening_updates": [] if label.endswith("r3") else [update],
                     "scene_summary": "", "episode_settled": label.endswith("r3"), "settled_reason": ""}
        elif label == "cat.journal":
            reply = {"entry": "I sat by the window.", "thoughts_on_others": [], "what_lingers": ""}
        elif label == "continuity_check.narrator":
            reply = {"candidates": []}
        else:
            pytest.fail(f"Unexpected call {label}")
        return {"parsed": reply, "raw": {}, "seconds": 0}

    ep = narrator.run_episode(divination=div, source_label="fixture", episode_num=1, seed=1,
                              residents_override=["cat"], story_dir=tmp_path / "story",
                              out_dir=tmp_path / "episode", caller=fake, no_embed=True, verbose=False)
    first, second, third = ep["rounds"]
    assert [r["notices"]["cat"][0]["caught"] for r in (first, second)] == ["full", "edge"]
    assert second["notices"]["cat"][0]["source_text"] == f"Edge at {place}"
    assert second["resolved"]["happening_updates"][0]["still_active"] is False
    assert second["resolve_reply"]["happening_updates"][0]["still_active"] is True
    assert any(item["reason"] == "still_active" for item in second["rejected_happening_updates"])
    assert third["notices"]["cat"] == [] and third["happening_turns"] == {}
    rolls = json.loads((tmp_path / "episode" / "dice-rolls.json").read_text(encoding="utf-8"))
    assert dice.episode_sky(ep) == dice.episode_sky(rolls) == sky_for("deep_night")


def test_roll_sky_skips_the_weathers_of_the_last_two_nights():
    import venus_carry as carry
    history = [{"details": {"divination": {"sky_weather": w}}} for w in ("mild_breeze", "gentle_rain", "soft_mist")]
    for seed in range(20):
        d, sky = carry.roll_sky(history, seed=seed)
        assert sky["sky_weather"] not in ("gentle_rain", "soft_mist")
        assert d.log[1]["inputs"]["previous_weather"] == "soft_mist"
        assert d.log[1]["inputs"]["recent_weathers"] == ["gentle_rain", "soft_mist"]
    d, _ = carry.roll_sky(history, seed=1, previous_sky={"sky_weather": "soft_mist"})
    assert d.log[1]["inputs"]["recent_weathers"] == []

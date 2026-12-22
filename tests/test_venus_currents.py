"""Synthetic tests for tools/venus_currents.py (step 2, metaphor in steps). No model is called."""
import collections
import datetime as dt
import json
import random
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import venus_currents as vc  # noqa: E402

DAY = dt.date(2026, 3, 10)
HANDLE = "Quillon"


def at(day, hour, minute=0):
    return dt.datetime.combine(day, dt.time(hour, minute)).astimezone().isoformat(timespec="seconds")


def item(time, kind="work_session", text="Title: Draft the Harbour Trust letter", automated=False, thread="C:/Users/x/Documents/Letters"):
    meta = {"automated": automated, "owner_messages": 3, "assistant_messages": 4} if kind == "work_session" else {}
    return {"source": "claude_code", "thread": thread, "kind": kind, "time": time, "ref": "s.jsonl", "text": text, "meta": meta}


RECORD = {"items": [
    item(at(DAY, 4, 30), text="before the day starts"),
    item(at(DAY, 9)),
    item(at(DAY, 23), kind="task_done", text="Send letter (Done)"),
    item(at(DAY + dt.timedelta(days=1), 1, 15)),
    item(at(DAY + dt.timedelta(days=1), 2), automated=True),
    item(at(DAY + dt.timedelta(days=1), 6), text="next day"),
], "standing_context": {"goals": [{"name": "Find work", "status": "Active", "horizon": "Year", "reaching_for": "x", "context": "",
                                    "barriers": None}, {"name": "", "status": "Active"}],
                        "projects": [{"name": "Lantern Guild", "engagement": "Open", "parent": [], "goals": ["Find work"], "context": "notes"},
                                     {"name": "Old thing", "engagement": "Done", "parent": [], "goals": [], "context": ""}]}}

SETTINGS = dict(vc.CURRENTS_DEFAULTS)


@pytest.fixture(autouse=True)
def handle(monkeypatch):
    real = vc.va.load_settings
    monkeypatch.setattr(vc.va, "load_settings", lambda *a, **k: {**real(*a, **k), "handle": HANDLE})


# ---------- the packet ----------

def test_packet_uses_five_am_day_and_flags_late_night():
    packet = vc.build_packet(RECORD, DAY)
    assert [i["time"] for i in packet["items"]] == ["09:00", "23:00", "01:15", "02:00"]
    assert [i["id"] for i in packet["items"]] == ["i01", "i02", "i03", "i04"]
    assert packet["late_night"] is True
    assert packet["items"][0]["where"] == "Documents/Letters"
    assert packet["background"]["goals"] == [{"name": "Find work", "status": "Active", "horizon": "Year", "reaching_for": "x"}]
    assert packet["items"][0]["source"] == "Claude (in Claude Code)"


def test_automated_work_after_midnight_is_not_late_night():
    record = {"items": [item(at(DAY, 9)), item(at(DAY + dt.timedelta(days=1), 2), automated=True)]}
    assert vc.build_packet(record, DAY)["late_night"] is False


def test_shape_call_sees_the_items_only():
    packet = vc.build_packet(RECORD, DAY)
    system, user = vc.shape_messages(packet)
    assert system["content"] == (vc.ROLES / "currents-shape.md").read_text(encoding="utf-8").replace("{handle}", HANDLE)
    intro = vc.block_text()["shape_user_intro"]
    assert user["content"].startswith(intro + "\n\n")
    items = json.loads(user["content"][len(intro) + 2:])
    assert items == [{k: v for k, v in i.items() if k != "record_ref"} for i in packet["items"]]
    for absent in ("record_ref", "Lantern Guild", "Find work", "background", DAY.isoformat(), "late_night"):
        assert absent not in user["content"]


# ---------- a stand-in model ----------

def shape_reply(**changes):
    stretches = [
        {"item_ids": ["i01", "i03"], "movement_family": "tuning_or_tinkering",
         "the_pattern": ["nudge a little", "step back", "nudge again"], "how_it_ended": "settled into place", "scale": "wide"},
        {"item_ids": ["i02"], "movement_family": "handing_on_or_clearing",
         "the_pattern": ["gather up", "pass along", "thin out"], "how_it_ended": "handed on and gone", "scale": "passing"},
        {"item_ids": ["i04"], "movement_family": "waiting_or_simmering",
         "the_pattern": ["hold quiet", "steep", "hold quiet"], "how_it_ended": "still steeping", "scale": "steady"},
    ]
    for n, change in changes.items():
        stretches[int(n[1:])].update(change)
    return {"stretches": stretches}


def payload(messages):
    """The JSON after the lead-in line of the last user message."""
    return json.loads(messages[-1]["content"].split("\n\n", 1)[1]) if messages[-1]["role"] == "user" and \
        messages[-1]["content"].lstrip().startswith(("Here", "Small")) else None


def vehicle_from(messages, echo=False, pick=0):
    patterns = json.loads(messages[1]["content"].split("\n\n", 1)[1])
    return {"vehicles": [{
        "pattern": p["pattern"],
        "candidates": [{"place": place, "where_it_happens": "There it happens."} for place in p["places_the_dice_turned_up"]],
        "chosen": p["places_the_dice_turned_up"][pick],
        "sensory_palette": ["wet stone", "a faint hum", "cool air"],
        "beats": (list(p["the_pattern"]) + [p["how_it_ended"]]) if echo else ["it starts", "it turns", "it rests"],
        "the_scene": " ".join(p["the_pattern"]) if echo else "A small thing happens and settles.",
        "leftover_trace": p["how_it_ended"] if echo else None,
    } for p in patterns]}


def telling_from(messages, echo=False):
    scenes = json.loads(messages[1]["content"].split("\n\n", 1)[1])
    return {"venus_currents": [{
        "told_as": s["chosen"], "name": f"Card {n}",
        "what_happens": " ".join(s["beats"]) if echo else "Something drips and slows.",
        "small_details": s["sensory_palette"][:2], "left_behind": s["leftover_trace"],
    } for n, s in enumerate(scenes, 1)]}


class Model:
    """Answers each call from a queue (dicts, strings, or callables of the messages)."""

    def __init__(self, shape=None, vehicle=None, telling=None, echo=False):
        self.queues = {"stretches": list(shape or [shape_reply()]),
                       "vehicles": list(vehicle or [lambda m: vehicle_from(m, echo)]),
                       "venus_currents": list(telling or [lambda m: telling_from(m, echo)])}
        self.calls = collections.defaultdict(list)

    def __call__(self, messages, schema):
        key = next(iter(schema["properties"]))
        self.calls[key].append((messages, schema))
        queue = self.queues[key]
        reply = queue.pop(0) if len(queue) > 1 else queue[0]
        if callable(reply):
            reply = reply(messages)
        if isinstance(reply, tuple):  # (content, done_reason)
            return {"message": {"content": reply[0]}, "done_reason": reply[1]}
        return {"message": {"content": reply if isinstance(reply, str) else json.dumps(reply)}, "done_reason": "stop",
                "prompt_eval_count": 100, "eval_count": 50, "total_duration": 2e9}


def run(tmp_path, model, packet=None, **kw):
    packet = packet or vc.build_packet(RECORD, DAY)
    kw.setdefault("settings", SETTINGS)
    kw.setdefault("seed", 11)
    return vc.run_steps(packet, caller=model, out=tmp_path / "out", diag=tmp_path / "diag", **kw)


def contents(messages):
    return "\n".join(m["content"] for m in messages)


# ---------- the whole chain ----------

def test_names_never_reach_the_cards_end_to_end(tmp_path):
    packet = vc.build_packet(RECORD, DAY)
    terms = vc.name_terms(packet)
    assert {"Harbour", "Trust", HANDLE} <= terms
    leaky = shape_reply(s0={"the_pattern": ["nudge the Harbour letter", "step back", "nudge again"]},
                        s1={"how_it_ended": f"handed on to {HANDLE}"},
                        s2={"the_pattern": ["hold quiet", "wait on the commit", "hold quiet"]})
    model = Model(shape=[leaky, shape_reply()], echo=True)  # Calls 2 and 3 copy whatever they are given
    result = run(tmp_path, model)

    retry = model.calls["stretches"][1][0][-1]["content"]
    assert retry == vc.fill("shape_leak_retry", offending_lines="\n".join(
        ['- "nudge the Harbour letter"', f'- "handed on to {HANDLE}"', '- "wait on the commit"']))
    assert model.calls["stretches"][1][0][-2] == {"role": "assistant", "content": json.dumps(leaky)}
    cards = json.dumps(result["handoff"])
    for term in terms:
        assert not re.search(rf"(?<!\w){re.escape(term)}(?!\w)", cards, re.I), term
        for key in ("vehicles", "venus_currents"):
            assert not re.search(rf"(?<!\w){re.escape(term)}(?!\w)", contents(model.calls[key][0][0]), re.I), (key, term)
    assert result["checks"]["shape_leak_check"]["outcome"] == "clean_after_retry"
    assert result["checks"]["possible_leaks_in_currents"] == [] and result["checks"]["problems"] == []


def test_handoff_metadata_and_files(tmp_path):
    result = run(tmp_path, Model())
    out, diag = tmp_path / "out", tmp_path / "diag"
    saved = json.loads((out / vc.HANDOFF_FILE).read_text(encoding="utf-8"))
    assert saved == result["handoff"] and list(saved) == ["venus_currents"]
    assert [list(c) for c in saved["venus_currents"]] == [list(vc.CARD_FIELDS)] * 3
    meta = json.loads((out / vc.METADATA_FILE).read_text(encoding="utf-8"))
    vehicles = json.loads((out / "2-vehicle-reply.json").read_text(encoding="utf-8"))["vehicles"]
    assert meta["day"] == DAY.isoformat()
    assert meta["venus_currents"] == [
        {"name": f"Card {n}", "item_ids": s["item_ids"], "scale": s["scale"], "movement_family": s["movement_family"],
         "domain": v["chosen"]} for n, (s, v) in enumerate(zip(shape_reply()["stretches"], vehicles), 1)]
    for call in (vc.SHAPE, vc.VEHICLE, vc.TELLING):
        assert (out / f"{call}-input.txt").is_file() and (out / f"{call}-reply.json").is_file()
        attempts = json.loads((diag / f"{call}-attempts.json").read_text(encoding="utf-8"))
        assert len(attempts) == 1 and attempts[0]["messages"][0]["role"] == "system"
        assert (diag / f"{call}-raw-response.json").is_file()
    assert (out / vc.INPUT_FILE).read_text(encoding="utf-8") == vc.model_input_text(vc.shape_messages(vc.build_packet(RECORD, DAY)))
    rolls = json.loads((diag / "domain-rolls.json").read_text(encoding="utf-8"))
    assert rolls["seed"] == 11 and result["checks"]["seed"] == 11
    # the season stays in machinery's diagnostics: nothing is written beside them
    assert {p.parent for p in tmp_path.rglob("*") if p.is_file()} == {out, diag}


def test_blind_walls_between_the_calls(tmp_path):
    model = Model()
    run(tmp_path, model)
    vehicle_in = json.loads(model.calls["vehicles"][0][0][1]["content"].split("\n\n", 1)[1])
    assert [list(p) for p in vehicle_in] == [["pattern", "movement_family", "the_pattern", "how_it_ended",
                                              "places_the_dice_turned_up"]] * 3
    assert [p["pattern"] for p in vehicle_in] == [1, 2, 3]
    assert all(len(p["places_the_dice_turned_up"]) == 3 for p in vehicle_in)
    vehicle_text = contents(model.calls["vehicles"][0][0])
    for absent in ("item_ids", "scale", "i01", "Letters", HANDLE, "Harbour"):
        assert absent not in vehicle_text
    telling = model.calls["venus_currents"][0][0]
    telling_in = json.loads(telling[1]["content"].split("\n\n", 1)[1])
    assert [list(s) for s in telling_in] == [list(vc.TELLING_FIELDS)] * 3
    text = contents(telling)
    for s in shape_reply()["stretches"]:
        for call1 in [*s["the_pattern"], s["how_it_ended"], s["movement_family"]]:
            assert call1 not in text
    for absent in ("item_ids", "scale", "pattern\"", "candidates", "where_it_happens", HANDLE):
        assert absent not in text


# ---------- retries ----------

def test_leak_still_there_after_the_retry_is_logged(tmp_path):
    leaky = shape_reply(s0={"how_it_ended": "the test passed"})
    model = Model(shape=[leaky, leaky])
    result = run(tmp_path, model)
    leak = result["checks"]["shape_leak_check"]
    assert leak["found"] == [{"string": "the test passed", "words": ["test"]}]
    assert leak["outcome"] == "still_leaking" and len(model.calls["stretches"]) == 2
    assert "shape_still_leaking" in result["checks"]["problems"]


def test_leak_check_is_whole_word_and_any_case(tmp_path):
    terms = vc.name_terms(vc.build_packet(RECORD, DAY))
    stretches = shape_reply(s0={"the_pattern": ["Fix it", "a harbour-side drift", "testy pause"]})["stretches"]
    assert [leak["string"] for leak in vc.shape_leaks(stretches, terms)] == ["Fix it", "a harbour-side drift"]


def test_chosen_mismatch_gets_one_retry(tmp_path):
    def wrong(messages):
        reply = vehicle_from(messages)
        reply["vehicles"][1]["chosen"] = "a velvet moth"
        return reply
    model = Model(vehicle=[wrong, lambda m: vehicle_from(m[:2], pick=2)])
    result = run(tmp_path, model)
    first = model.calls["vehicles"][0][0]
    offered = json.loads(first[1]["content"].split("\n\n", 1)[1])[1]["places_the_dice_turned_up"]
    retry = model.calls["vehicles"][1][0][-1]["content"]
    assert retry == vc.fill("vehicle_chosen_retry", pattern=2, chosen="a velvet moth",
                            offered=", ".join(f'"{o}"' for o in offered))
    assert result["checks"]["chosen_check"]["outcome"] == "clean_after_retry"
    telling_in = json.loads(model.calls["venus_currents"][0][0][1]["content"].split("\n\n", 1)[1])
    assert telling_in[1]["chosen"] == offered[2]


def test_chosen_matches_loosely_and_is_copied_exactly(tmp_path):
    def loose(messages):
        reply = vehicle_from(messages)
        reply["vehicles"][0]["chosen"] = reply["vehicles"][0]["chosen"].upper() + "."
        return reply
    model = Model(vehicle=[loose])
    result = run(tmp_path, model)
    assert len(model.calls["vehicles"]) == 1 and result["checks"]["chosen_check"]["outcome"] == "clean"
    telling_in = json.loads(model.calls["venus_currents"][0][0][1]["content"].split("\n\n", 1)[1])
    assert telling_in[0]["chosen"] == result["metadata"]["venus_currents"][0]["domain"]


def test_off_numbering_maps_by_position(tmp_path):
    def renumbered(messages):
        reply = vehicle_from(messages)
        for v in reply["vehicles"]:
            v["pattern"] += 4
        return reply
    result = run(tmp_path, Model(vehicle=[renumbered]))
    assert result["checks"]["vehicle_numbering_off"] is True
    assert [m["item_ids"] for m in result["metadata"]["venus_currents"]] == [["i01", "i03"], ["i02"], ["i04"]]


def test_told_as_mismatch_gets_one_retry(tmp_path):
    def wrong(messages):
        reply = telling_from(messages)
        reply["venus_currents"][2]["told_as"] = "somewhere else"
        return reply
    model = Model(telling=[wrong, lambda m: telling_from(m[:2])])
    result = run(tmp_path, model)
    expected = json.loads(model.calls["venus_currents"][0][0][1]["content"].split("\n\n", 1)[1])[2]["chosen"]
    retry = model.calls["venus_currents"][1][0][-1]["content"]
    assert retry == vc.fill("telling_told_as_retry", name="Card 3", told_as="somewhere else", expected=expected)
    assert result["checks"]["told_as_check"]["outcome"] == "clean_after_retry"


def test_cards_out_of_order_are_matched_by_told_as(tmp_path):
    def reversed_cards(messages):
        reply = telling_from(messages)
        reply["venus_currents"].reverse()
        return reply
    model = Model(telling=[reversed_cards])
    result = run(tmp_path, model)
    assert len(model.calls["venus_currents"]) == 1
    meta = result["metadata"]["venus_currents"]
    assert [m["name"] for m in meta] == ["Card 3", "Card 2", "Card 1"]
    assert [m["item_ids"] for m in meta] == [["i04"], ["i02"], ["i01", "i03"]]
    assert [c["told_as"] for c in result["handoff"]["venus_currents"]] == [m["domain"] for m in meta]


def test_duplicate_card_names_are_only_logged(tmp_path):
    def same(messages):
        reply = telling_from(messages)
        for card in reply["venus_currents"]:
            card["name"] = "Wet stone"
        return reply
    result = run(tmp_path, Model(telling=[same]))
    assert result["checks"]["duplicate_card_names"] == ["Wet stone"] and result["checks"]["problems"] == []


@pytest.mark.parametrize("bad", ["not json at all", ('{"stretches": [', "length"), {"stretches": []}])
def test_parse_retry_for_broken_or_cut_off_replies(tmp_path, bad):
    model = Model(shape=[bad, shape_reply()])
    result = run(tmp_path, model)
    assert len(model.calls["stretches"]) == 2
    assert model.calls["stretches"][1][0][-1] == {"role": "user", "content": vc.block_text()["parse_retry"]}
    assert result["checks"]["parse_retries"][0]["call"] == vc.SHAPE


def test_parse_retry_in_the_later_calls_and_giving_up(tmp_path):
    model = Model(vehicle=["{", lambda m: vehicle_from(m[:2])], telling=["[]", lambda m: telling_from(m[:2])])
    result = run(tmp_path, model)
    assert [r["call"] for r in result["checks"]["parse_retries"]] == [vc.VEHICLE, vc.TELLING]
    with pytest.raises(vc.StepTwoError, match="2-vehicle"):
        run(tmp_path / "again", Model(vehicle=["{", "{"]))
    assert (tmp_path / "again" / "out" / f"{vc.VEHICLE}-input.txt").is_file()


@pytest.mark.parametrize("count, minimum", [(1, 1), (2, 2), (4, 3)])
def test_thin_day_asks_for_as_many_stretches_as_items(tmp_path, count, minimum):
    record = {"items": [item(at(DAY, 9 + n)) for n in range(count)]}
    packet = vc.build_packet(record, DAY)
    few = {"stretches": [s | {"item_ids": ["i01"]} for s in shape_reply()["stretches"][:count]]}
    model = Model(shape=[few if count < 3 else shape_reply()])
    run(tmp_path, model, packet=packet)
    schema = model.calls["stretches"][0][1]["properties"]["stretches"]
    assert schema["minItems"] == minimum and schema["maxItems"] == 5
    for key in ("vehicles", "venus_currents"):
        arr = model.calls[key][0][1]["properties"][key]
        assert arr["minItems"] == arr["maxItems"] == len(model.queues["stretches"][0]["stretches"])


# ---------- domain rolls ----------

FAMILIES = ("gathering_or_sorting", "wandering_or_browsing", "tuning_or_tinkering", "waiting_or_simmering",
            "snag_and_detour", "handing_on_or_clearing", "sudden_shift")
LIGHT, HEAVY = set(vc.LIGHT), set(vc.HEAVY)


def roll(stretches, seed=3, history=(), day="2026-03-10", season="spring", settings=None, pool=None, guard=None):
    return vc.roll_domains(stretches, pool or vc.load_domains(), rng=random.Random(seed), day=day,
                           history=list(history), settings=settings or SETTINGS, season=season, guard=guard)


def test_rolls_spread_realms_and_never_repeat_in_a_night():
    for seed in range(40):
        stretches = [{"movement_family": FAMILIES[(seed + n) % 7], "scale": "steady"} for n in range(5)]
        rolls, _ = roll(stretches, seed)
        texts = [d["text"] for r in rolls for d in r["domains"]]
        assert len(texts) == 15 == len(set(texts))
        assert all(len({d["realm"] for d in r["domains"]}) == 3 for r in rolls)


def test_register_balance_by_family_and_scale():
    for seed in range(60):
        for family in FAMILIES:
            for scale in ("passing", "steady", "wide"):
                regs = [d["register"] for d in roll([{"movement_family": family, "scale": scale}], seed)[0][0]["domains"]]
                light, heavy = sum(r in LIGHT for r in regs), sum(r in HEAVY for r in regs)
                assert regs.count("weather_tide") <= 1
                if family in vc.LIGHT_FAMILIES or scale == "passing":
                    assert light >= 2 and heavy <= 1, (family, scale, regs)
                if family == "waiting_or_simmering":
                    rest = list(regs)
                    rest.remove("quiet_homely")
                    assert any(r in ("slow_change", "lush_strange") for r in rest)
                    assert "weather_tide" not in regs
                if family in ("gathering_or_sorting", "handing_on_or_clearing"):
                    assert any(r in ("light_playful", "quiet_homely") for r in regs)
                    assert any(r in ("lush_strange", "slow_change") for r in regs)
                if family == "snag_and_detour":
                    assert any(r in ("light_playful", "quiet_homely") for r in regs)


def test_cooldown_keeps_recent_nights_places_out():
    pool = vc.load_domains()
    recent = [{"day": f"2026-03-0{d}", "domains": [x["text"] for x in pool[(d - 4) * 20:(d - 4) * 20 + 4]]}
              for d in range(4, 10)]
    old = {"day": "2026-03-03", "domains": [x["text"] for x in pool[4:20:2]]}  # seven nights back: free again
    cooled = {t for h in recent for t in h["domains"]}
    seen = set()
    for seed in range(30):
        stretches = [{"movement_family": f, "scale": "steady"} for f in FAMILIES[:4]]
        rolls, log = roll(stretches, seed, history=[old, *recent])
        texts = {d["text"] for r in rolls for d in r["domains"]}
        assert not texts & cooled
        assert log["least_recently_used"] == []
        seen |= texts
    assert seen & set(old["domains"])
    # the same day's own earlier run does not count as a previous night
    rolls, log = roll([{"movement_family": "sudden_shift", "scale": "wide"}], history=[{"day": "2026-03-10", "domains": list(cooled)}])
    assert log["cooled_domains"] == []


def test_cooldown_falls_back_to_the_least_recently_used():
    pool = [{"text": f"{realm} {reg}", "realm": realm, "register": reg, "seasons": ["any"]}
            for realm in ("r1", "r2", "r3") for reg in vc.REGISTERS]
    pool += [{"text": "r4 quiet_homely", "realm": "r4", "register": "quiet_homely", "seasons": ["any"]}]
    history = [{"day": "2026-03-05", "domains": ["r4 quiet_homely"]},
               {"day": "2026-03-08", "domains": ["r1 quiet_homely", "r2 quiet_homely", "r3 quiet_homely"]}]
    rolls, log = roll([{"movement_family": "waiting_or_simmering", "scale": "steady"}], history=history, pool=pool)
    texts = [d["text"] for d in rolls[0]["domains"]]
    assert "r4 quiet_homely" in texts  # the oldest of the cooled quiet-homely places
    assert log["least_recently_used"] == [{"pattern": 1, "domain": "r4 quiet_homely"}]


def test_seasonal_weights():
    pool = [{"text": "summer one", "realm": "a", "register": "quiet_homely", "seasons": ["summer"]},
            {"text": "winter one", "realm": "a", "register": "quiet_homely", "seasons": ["winter"]},
            {"text": "any one", "realm": "a", "register": "quiet_homely", "seasons": ["any"]},
            *({"text": f"filler {r}", "realm": r, "register": "lush_strange", "seasons": ["any"]} for r in ("b", "c"))]
    counts = collections.Counter()
    for seed in range(3000):
        rolls, _ = roll([{"movement_family": "waiting_or_simmering", "scale": "steady"}], seed, pool=pool, season="summer")
        picked = next(d for d in rolls[0]["domains"] if d["realm"] == "a")
        counts[picked["text"]] += 1
        assert picked["weight"] == {"summer one": 1.5, "any one": 1.0, "winter one": 0.2}[picked["text"]]
    assert counts["summer one"] > counts["any one"] > counts["winter one"] > 0
    assert 0.49 < counts["summer one"] / 3000 < 0.62  # 1.5 / 2.7
    assert 0.04 < counts["winter one"] / 3000 < 0.11  # 0.2 / 2.7


def test_season_comes_from_the_day_with_hemisphere_and_override():
    assert [vc.season_for(dt.date(2026, m, 1)) for m in (1, 3, 6, 9, 12)] == ["winter", "spring", "summer", "autumn", "winter"]
    assert vc.season_for(dt.date(2026, 1, 1), "south") == "summer"
    assert vc.season_for(dt.date(2026, 1, 1), "north", "autumn") == "autumn"


def test_same_seed_same_rolls_and_seed_in_run_record(tmp_path):
    stretches = [{"movement_family": f, "scale": "steady"} for f in FAMILIES[:4]]
    assert roll(stretches, 5)[0] == roll(stretches, 5)[0]
    assert roll(stretches, 5)[0] != roll(stretches, 6)[0]
    a, b = run(tmp_path / "a", Model(), seed=99), run(tmp_path / "b", Model(), seed=99)
    assert a["metadata"] == b["metadata"]
    assert json.loads((tmp_path / "a/diag/state.json").read_text(encoding="utf-8"))["seed"] == 99


def test_history_comes_from_saved_step2_metadata(tmp_path):
    root = tmp_path / "runs"
    first = run(tmp_path / "n1", Model(), seed=1)
    for name, day in (("ep1", "2026-03-09"), ("ep0", "2026-03-01")):
        (root / name).mkdir(parents=True)
        (root / name / vc.METADATA_FILE).write_text(json.dumps({**first["metadata"], "day": day}), encoding="utf-8")
    history = vc.load_history([root, tmp_path / "missing"])
    assert [h["day"] for h in history] == ["2026-03-01", "2026-03-09"]
    yesterday = set(history[1]["domains"])
    for seed in range(15):
        result = run(tmp_path / f"n2-{seed}", Model(), seed=seed, history_roots=[root])
        rolled = json.loads((tmp_path / f"n2-{seed}/diag/domain-rolls.json").read_text(encoding="utf-8"))
        assert not {d["text"] for r in rolled["rolls"] for d in r["domains"]} & yesterday
        assert result["handoff"]["venus_currents"]


# ---------- the distance guard ----------

class Embedder:
    """Vectors by keyword: 'otter' sits on top of the day's text, 'heron' on last night's place."""

    def __init__(self):
        self.calls = []

    def embed(self, texts):
        self.calls.append(list(texts))
        axis = lambda t: 0 if ("otter" in t or "Harbour" in t) else 2 if "heron" in t else 1
        return [[float(axis(t) == k) for k in range(3)] for t in texts]


def test_distance_guard_rerolls_close_places_and_logs_distances():
    pool = [{"text": "an otter sliding", "realm": "a", "register": "quiet_homely", "seasons": ["any"]},
            {"text": "a heron at dusk", "realm": "a", "register": "quiet_homely", "seasons": ["any"]},
            {"text": "a kettle", "realm": "a", "register": "quiet_homely", "seasons": ["any"]},
            *({"text": f"filler {r}", "realm": r, "register": "lush_strange", "seasons": ["any"]} for r in ("b", "c"))]
    embedder = Embedder()
    guard = vc.DistanceGuard(embedder, ["Draft the Harbour letter"], ["a grey heron"], 0.75)
    for seed in range(20):
        rolls, log = roll([{"movement_family": "waiting_or_simmering", "scale": "steady"}], seed, pool=pool, guard=guard)
        texts = [d["text"] for d in rolls[0]["domains"]]
        assert "a kettle" in texts and "an otter sliding" not in texts and "a heron at dusk" not in texts
        assert all({"pattern", "domain", "closest_similarity", "turned_away"} <= set(d) for d in log["distances"])
        assert all(d["turned_away"] == (d["domain"] in ("an otter sliding", "a heron at dusk")) for d in log["distances"])
    assert embedder.calls[0] == ["Draft the Harbour letter", "a grey heron"]


def test_distance_guard_keeps_the_farthest_when_every_try_is_close():
    pool = [{"text": f"otter {n}", "realm": "a", "register": "quiet_homely", "seasons": ["any"]} for n in range(6)]
    pool += [{"text": f"filler {r}", "realm": r, "register": "lush_strange", "seasons": ["any"]} for r in ("b", "c")]
    guard = vc.DistanceGuard(Embedder(), ["Harbour"], [], 0.75)
    rolls, log = roll([{"movement_family": "waiting_or_simmering", "scale": "steady"}], pool=pool, guard=guard)
    assert len([d for d in log["distances"] if d["domain"].startswith("otter")]) == 1 + SETTINGS["domain_distance_max_tries"]
    assert sum(d["text"].startswith("otter") for d in rolls[0]["domains"]) == 1


def test_distance_guard_toggle_uses_the_given_embedder(tmp_path):
    embedder = Embedder()
    run(tmp_path, Model(), settings={**SETTINGS, "domain_distance_guard": True}, embedder=embedder)
    assert embedder.calls and any("Harbour" in t for t in embedder.calls[0])
    rolled = json.loads((tmp_path / "diag/domain-rolls.json").read_text(encoding="utf-8"))
    assert rolled["guard"] is True and len(rolled["distances"]) >= 9
    embedder.calls.clear()
    run(tmp_path / "off", Model(), embedder=embedder)
    assert embedder.calls == []


# ---------- checks and reruns ----------

def test_card_checks_flag_names_and_times_and_note_equipment(tmp_path, capsys):
    def noisy(messages):
        reply = telling_from(messages)
        reply["venus_currents"][0]["what_happens"] = "The harbour bell rang until 11:30."
        reply["venus_currents"][1]["small_details"] = ["Batteries and SCREENS", "a hard drive"]
        return reply
    result = run(tmp_path, Model(telling=[noisy]))
    checks = result["checks"]
    assert checks["possible_leaks_in_currents"] == [{"current": "Card 1", "terms": ["Harbour"]}]
    assert checks["times_or_numbers_in_currents"] == ["Card 1"]
    assert checks["equipment_words_in_currents"] == [{"current": "Card 2", "words": ["batteries", "drive", "screens"]}]
    assert {"possible_leaks_in_currents", "times_or_numbers_in_currents"} <= set(checks["problems"])
    vc.print_checks(checks)
    assert "(note) equipment words in currents:" in capsys.readouterr().out


def test_rerender_rebuilds_the_handoff_without_a_model(tmp_path, monkeypatch):
    monkeypatch.setattr(vc, "OUTPUT", tmp_path / "out")
    monkeypatch.setattr(vc, "DIAGNOSTICS", tmp_path / "diag")
    packet = vc.build_packet(RECORD, DAY)
    result = vc.run_steps(packet, caller=Model(), out=tmp_path / "out" / "run", diag=tmp_path / "diag" / "run",
                          settings=SETTINGS, seed=4)
    (tmp_path / "diag/run/input.json").write_text(json.dumps(packet), encoding="utf-8")
    (tmp_path / "diag/run/run.json").write_text(json.dumps({"num_ctx": 32768}), encoding="utf-8")
    (tmp_path / "out/run" / vc.HANDOFF_FILE).unlink()
    monkeypatch.setattr(vc, "call_ollama", lambda *a, **k: pytest.fail("Unexpected model call"))
    assert vc.main(["--rerender", "run"]) == 0
    assert json.loads((tmp_path / "out/run" / vc.HANDOFF_FILE).read_text(encoding="utf-8")) == result["handoff"]


def test_dry_run_writes_only_the_shape_input(tmp_path, monkeypatch):
    monkeypatch.setattr(vc, "REPO", tmp_path)
    monkeypatch.setattr(vc, "OUTPUT", tmp_path / "out")
    monkeypatch.setattr(vc, "DIAGNOSTICS", tmp_path / "diag")
    monkeypatch.setattr(vc, "call_ollama", lambda *a, **k: pytest.fail("Unexpected model call"))
    record = tmp_path / "record.json"
    record.write_text(json.dumps(RECORD), encoding="utf-8")
    assert vc.main(["--day", DAY.isoformat(), "--record", str(record), "--dry-run", "--seed", "8"]) == 0
    run_dir = tmp_path / "out" / f"{DAY.isoformat()}_dry-run"
    assert [p.name for p in run_dir.iterdir()] == [vc.INPUT_FILE]
    assert json.loads((tmp_path / "diag" / run_dir.name / "run.json").read_text(encoding="utf-8"))["seed"] == 8


def test_config_settings_are_checked(monkeypatch):
    assert vc.currents_settings()["domain_distance_guard"] is False
    monkeypatch.setattr(vc.config, "_merged_section", lambda name: {"hemisphere": "east"})
    with pytest.raises(ValueError, match="hemisphere"):
        vc.currents_settings()


def test_model_input_text_is_the_messages_verbatim():
    messages = vc.shape_messages(vc.build_packet(RECORD, DAY))
    text = vc.model_input_text(messages)
    assert messages[0]["content"] in text and messages[1]["content"] in text
    assert "record_ref" not in text


def test_a_project_named_like_a_prompt_verb_does_not_flag_the_prompt_s_own_word():
    """A day term that is also one of the shape prompt's own words (here "Drift") is not a leak;
    other day terms and desk-work words still are."""
    stretches = [{"the_pattern": ["Drift between two looks", "settle on one"], "how_it_ended": "rested near Zephyrine"},
                 {"the_pattern": ["loop around a commit"], "how_it_ended": "thinned out"}]
    leaks = vc.shape_leaks(stretches, {"Drift", "Zephyrine"})
    assert [leak["string"] for leak in leaks] == ["rested near Zephyrine", "loop around a commit"]
    assert "drift" in vc.shape_prompt_words()


def test_acronyms_match_only_as_written_so_the_plain_word_it_does_not_count():
    terms = {"IT", "Harbour"}
    assert vc._term_hits("it settles on the sill", terms) == []
    assert vc._term_hits("the IT desk hums", terms) == ["IT"]
    assert vc._term_hits("the harbour bell", terms) == ["Harbour"]


def test_a_capitalised_word_that_only_opens_a_sentence_is_not_a_name():
    packet = {"items": [
        {"where": "Keyboard pet", "text": "Mark the old rows. Still waiting on the Harbour build. Decided to move the IT notes."},
        {"where": "", "text": "Harbour: tidy. Looked into it again."},
        {"where": "", "text": "Stand-up notes\n\nSeveral sessions' work\n  Under the old plan"},
    ]}
    terms = vc.record_terms(packet)
    assert {"Harbour", "IT", "Keyboard"} <= terms
    assert not terms & {"Mark", "Still", "Decided", "Looked", "Several", "Under"}


def _night(day, *domains):
    return {"day": day, "domains": list(domains)}


def test_recent_use_weight_follows_activity_nights_and_recovers():
    pool = [{"text": "magnet", "realm": "a", "register": "quiet_homely", "seasons": ["any"]},
            {"text": "fresh", "realm": "a", "register": "quiet_homely", "seasons": ["any"]},
            *({"text": f"filler {r}", "realm": r, "register": "lush_strange", "seasons": ["any"]} for r in ("b", "c"))]
    # Seven earlier activity nights (calendar gaps do not count): "magnet" chosen on the oldest, age 7.
    days = ["2026-03-01", "2026-03-02", "2026-03-04", "2026-03-05", "2026-03-07", "2026-03-08", "2026-03-09"]
    history = [_night(days[0], "magnet")] + [_night(d) for d in days[1:]]
    stretch = [{"movement_family": "waiting_or_simmering", "scale": "steady"}]
    picks = collections.Counter()
    for seed in range(2000):
        rolls, log = roll(stretch, seed, history=history, pool=pool, season="spring")
        picked = next(d for d in rolls[0]["domains"] if d["realm"] == "a")
        picks[picked["text"]] += 1
        if picked["text"] == "magnet":
            assert picked["recent_use_ages"] == [7]
            assert picked["recency_weight"] == round(0.25 ** (23 / 30), 4)
            assert picked["weight"] == round(1.0 * 0.25 ** (23 / 30), 4)
        else:
            assert picked["recency_weight"] == 1.0 and picked["recent_use_ages"] == []
    assert log["recent_use"] == {"window": 30, "factor": 0.25}
    share = picks["magnet"] / 2000
    assert 0.20 < share < 0.32  # 0.35 / 1.35


def test_recent_use_counts_only_chosen_places_and_stacks():
    pool = [{"text": "twice", "realm": "a", "register": "quiet_homely", "seasons": ["spring"]},
            {"text": "other", "realm": "a", "register": "quiet_homely", "seasons": ["any"]},
            *({"text": f"filler {r}", "realm": r, "register": "lush_strange", "seasons": ["any"]} for r in ("b", "c"))]
    days = [f"2026-02-{n:02d}" for n in range(1, 16)]
    history = [_night(d) for d in days]
    history[-7]["domains"] = ["twice"]    # age 7
    history[-15]["domains"] = ["twice"]   # age 15
    rolls, _ = roll([{"movement_family": "waiting_or_simmering", "scale": "steady"}], 0, history=history,
                    pool=pool, season="spring", day="2026-03-01")
    for seed in range(200):
        rolls, _ = roll([{"movement_family": "waiting_or_simmering", "scale": "steady"}], seed, history=history,
                        pool=pool, season="spring", day="2026-03-01")
        d = next(d for d in rolls[0]["domains"] if d["realm"] == "a")
        if d["text"] == "twice":
            assert d["recent_use_ages"] == [7, 15]
            assert d["recency_weight"] == round(0.25 ** (23 / 30 + 15 / 30), 4)
            assert d["weight"] == round(1.5 * 0.25 ** (23 / 30 + 15 / 30), 4)
            break
    else:
        pytest.fail("the twice-used place never came up")


def test_recent_use_window_zero_turns_it_off_and_bad_values_are_refused(monkeypatch):
    settings = {**SETTINGS, "recent_use_window": 0}
    history = [_night("2026-03-09", "x")]
    pool = [{"text": "x", "realm": "a", "register": "quiet_homely", "seasons": ["any"]},
            *({"text": f"filler {r}", "realm": r, "register": "lush_strange", "seasons": ["any"]} for r in ("b", "c"))]
    settings["domain_cooldown_nights"] = 0
    rolls, _ = roll([{"movement_family": "waiting_or_simmering", "scale": "steady"}], 1, history=history,
                    pool=pool, settings=settings)
    x = next(d for d in rolls[0]["domains"] if d["text"] == "x")
    assert x["recency_weight"] == 1.0
    for bad in ({"recent_use_window": -1}, {"recent_use_factor": 0}, {"recent_use_factor": 1.5}):
        monkeypatch.setattr(vc.config, "_merged_section", lambda name, bad=bad: bad)
        with pytest.raises(ValueError):
            vc.currents_settings()

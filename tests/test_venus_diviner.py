"""Synthetic tests for tools/venus_diviner.py. No model is called."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import venus_diviner as vd  # noqa: E402

SEED = """# The World Seed

## 1. Premise
The Cat naps by the lake under Venus.

---

## 7. Guardrails
Keep it strange.

---

## 8. Visual & Mockup Spec
Palette #130A2E.
"""

READING = {"the_life_around_the_work": "Alex is applying to Harbour College.",
           "day_summary": "A day of drafting with Obsidian.",
           "work": [{"label": "Letters", "what_happened": "Fixed the CV margins."}],
           "venus_currents": [{"name": "A careful weight"}, {"name": "Scattered gathering"}]}


def good_output():
    happening = {"name": "x", **{f: "x" for f in vd.WOVEN}, "what_begins": "The lake hums.", "where": "Shore", "how_it_can_be_sensed": [{"from": "Porch", "what": "a hum", "edge": "a buzz"}],
                 "what_it_leaves_open": "x", "carries": ["A careful weight"]}
    return {"tonights_weave": "Two pulls meet.", "venus_message": "Slow rose light.", "sky_and_weather": "Mist.", "happenings": [happening] * 3}


def test_seed_is_sections_one_to_seven_verbatim(tmp_path):
    path = tmp_path / "seed.md"
    path.write_text(SEED, encoding="utf-8")
    text = vd.seed_text(path)
    assert text.startswith("# The World Seed") and text.endswith("Keep it strange.")
    assert "Visual" not in text and "#130A2E" not in text


def test_model_input_holds_seed_reading_and_no_placeholders():
    messages = vd.build_messages(READING, "THE SEED TEXT")
    system, user = messages[0]["content"], messages[1]["content"]
    assert "THE SEED TEXT" in system and vd.STORY_START in system
    assert "{seed}" not in system and "{handle}" not in system and "{story_so_far}" not in system
    assert "Harbour College" in user


def test_checks_pass_on_a_clean_output():
    terms = vd.reading_terms(READING, None, "The Cat naps by the lake under Venus.", "Alex")
    checks = vd.check(READING, good_output(), {"prompt_eval_count": 100, "done_reason": "stop"}, 32768, terms)
    assert checks["problems"] == []
    assert checks["currents_not_carried"] == ["Scattered gathering"]


def test_checks_catch_leaks_numbers_and_unknown_currents():
    terms = vd.reading_terms(READING, None, "The Cat naps by the lake under Venus.", "Alex")
    assert {"Harbour", "College", "Obsidian", "CV", "Alex"} <= terms and "Venus" not in terms
    out = good_output()
    out["venus_message"] = "Alex's Obsidian light at 11:30."
    out["happenings"] = out["happenings"][:2] + [dict(out["happenings"][0], carries=["Invented current"])]
    checks = vd.check(READING, out, {"prompt_eval_count": 100, "done_reason": "length"}, 32768, terms)
    assert checks["possible_leaks"] == [{"in": "venus_message", "terms": ["Alex", "Obsidian"]}]
    assert checks["times_or_numbers"] == ["venus_message"]
    assert checks["unknown_currents_carried"] == ["Invented current"]
    assert {"possible_leaks", "times_or_numbers", "unknown_currents_carried", "did_not_finish_normally"} <= set(checks["problems"])


def test_too_few_happenings_is_a_problem():
    out = good_output()
    out["happenings"] = out["happenings"][:1]
    checks = vd.check(READING, out, {"prompt_eval_count": 1, "done_reason": "stop"}, 32768, set())
    assert "happening_count" in checks["problems"]


def test_woven_strands_are_checked_for_leaks():
    terms = vd.reading_terms(READING, None, "The Cat naps by the lake under Venus.", "Alex")
    out = good_output()
    out["happenings"] = [dict(out["happenings"][0], name="y", woven_into_the_currents="The weight of the CV margins.")] + out["happenings"][1:]
    checks = vd.check(READING, out, {"prompt_eval_count": 1, "done_reason": "stop"}, 32768, terms)
    assert checks["possible_leaks"] == [{"in": "happening: y", "terms": ["CV"]}]


def test_happening_fields_put_the_day_and_the_world_before_the_scene():
    schema = vd.build_schema(["Porch"])
    order = list(schema["properties"]["happenings"]["items"]["properties"])
    assert all(order.index(f) < order.index("what_begins") for f in vd.WOVEN)
    assert list(schema["properties"])[0] == "tonights_weave"


def test_places_come_from_the_seed_and_bound_the_senses():
    seed = "## 5. Places\n1. **Indoors (The Study):** a room\n2. **Porch:** eaves\n## 6. Cast\n"
    assert vd.seed_places(seed) == ["Indoors (The Study)", "Porch"]
    sensed = vd.build_schema(["Porch"])["properties"]["happenings"]["items"]["properties"]["how_it_can_be_sensed"]
    assert sensed["items"]["properties"]["from"]["enum"] == ["Porch"]


def test_a_happening_sensed_from_nowhere_is_a_problem():
    out = good_output()
    out["happenings"] = out["happenings"][:2] + [dict(out["happenings"][0], name="z", how_it_can_be_sensed=[])]
    checks = vd.check(READING, out, {"prompt_eval_count": 1, "done_reason": "stop"}, 32768, set())
    assert checks["sensed_from_nowhere"] == ["z"] and "sensed_from_nowhere" in checks["problems"]


def test_diviner_single_source_assembly_preserves_key_instructions():
    assembled = vd.assemble_diviner_system(handle="Alex")
    text = assembled.verbatim
    assert "Alex's PCs" in text
    assert "## The Diviner's Job" in text
    assert "## How your work is used" in text
    assert "## What you write" in text
    assert "## Places: openness and neighbours" in text
    assert "tonights_weave" in text and "how_it_can_be_sensed" in text
    assert "Visual & Mockup Spec" not in text
    assert "{" not in text

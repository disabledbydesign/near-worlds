"""The joining writer gets the scene's bearings and the teller's own cues."""
import json

from test_venus_storyteller import night
import venus_dice as vdice
import venus_storyteller as vs


def test_weave_receives_bearings_misreading_and_seeded_voice(tmp_path):
    characters = tmp_path / "characters"
    characters.mkdir()
    (characters / "cat.toml").write_text('''[personality]
voice = "A quick voice."
[voice]
habits = ["Pause on a ledge."]
comparison_sources = ["moss"]
comparison_odds = { one = 1 }
[storytelling]
for_joining = "Join slowly."
paragraphs = "Leave room."
''')
    saved = night()
    saved["record"]["residents"]["inkblob"] = {"name": "The Inkblob", "opening_resolved_place": "The Dock"}
    saved["record"]["rounds"][0]["exchanges"][0]["beats"][1]["misread"] = {
        "listener": "cat", "speaker": "inkblob", "what_was_meant": "a greeting"}
    line = vs.timeline(saved)
    scenes = [{"placed": ["ep1-r1-do", "ep1-r1-ex1-b2-do"], "folded": [], "tense": "present", "shape": "full_scene"}]
    plan = vs.plan_slots(line["items"], scenes, set())

    class Capture:
        def must(self, name, kind, teller, material):
            self.material = material
            return {p["slot"]: "A join." for p in material["parts"] if "slot" in p}

    def run():
        calls = Capture()
        teller = vs.Teller("cat", "The Cat", "multinatural", tmp_path, tmp_path)
        pages = vs._weave(calls, teller, scenes, plan, line["items"], {1: line}, {}, False, vdice.Dice(17))
        return calls.material, pages

    material, pages = run()
    prompt = vs._show_scene("weave_user_intro")(vs._labels("The Cat"), material)
    assert "**The hour:** " in prompt and "first scene" in prompt
    assert "the long planks" in prompt and "The Inkblob" in prompt
    assert "a greeting" not in prompt   # a reader hears of the world from the teller's side alone
    assert all(text in prompt for text in ("Join slowly.", "Leave room.", "A quick voice.", "Pause on a ledge.", "moss"))
    assert pages[0]["voice_card"] == run()[1][0]["voice_card"]
    json.dumps(pages)


def test_the_storyteller_is_never_told_what_a_misread_gesture_really_was():
    """It learns only that the teller's own reading is meant. Where the teller never knew anybody was there, not even who."""
    for mechanic, other in (("a_slip", "The Inkblob"), ("effect_without_a_cause", "")):
        saved = night()
        saved["record"]["residents"]["inkblob"] = {"name": "The Inkblob", "opening_resolved_place": "The Dock"}
        saved["record"]["rounds"][0]["exchanges"][0]["beats"][1]["misread"] = {"mechanic": mechanic, "listener": "cat", "speaker": "inkblob", "what_was_meant": "a greeting"}
        line = vs.timeline(saved)
        missed = [f for x in line["items"] for f in x.get("facts") or [] if f["label"] == "scene_slot_missed"]
        assert missed and all(f["other"] == other and not f["text"] for f in missed)
        assert "a greeting" not in json.dumps(line)
    told = vs._labels("The Cat")("polish_missed", who="The Cat", other="The Inkblob", text="")
    assert told == "- The Cat took what The Inkblob did their own way."

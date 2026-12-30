"""What play adds to a place: layout, state, the chronicler.places call and its containment (invented records)."""
import copy
import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import config
import venus_chronicler as vchron
import venus_context as vctx
import venus_places as vplaces
import venus_replay as replay
from test_world_passes import run, sandbox, scripted  # noqa: F401

NAMES = {"cat": "The Cat", "axolotl": "The Axolotl", "octopus": "The Octopus"}
SLUGS = {name: slug for slug, name in NAMES.items()}
KNOT = {"place": "The Dock", "resident": "The Cat", "as_met": "A knot in the third plank gives under a paw."}


def night(details, append=(), revise=(), episode=1):
    return vplaces.apply_reply(details, {"append": list(append), "revise": list(revise)}, episode=episode,
                               slugs=SLUGS, sources=["narrator_account"])


def empty():
    return {"version": 1, "places": {}}


def ctx():
    return {"block_text": vctx.load_block_text(), "block_text_used": set()}


def replies(places, **kw):
    return scripted(override=lambda label: copy.deepcopy(places) if label.startswith(vplaces.LABEL) else None, **kw)


# ---- 1. Layout ----

def test_layout_cuts_the_seed_line_into_a_general_line_and_tidy_bullets():
    text = "A low shed by the water. Nets hang from hooks; and a bell sits in the corner. The floor is damp."
    assert vplaces.place_layout(text) == ("A low shed by the water.",
                                          ["Nets hang from hooks.", "A bell sits in the corner.", "The floor is damp."])
    # The glimpses share the cut and keep each clause as the seed words it.
    assert vplaces.place_clauses(text)[1] == ["Nets hang from hooks", "and a bell sits in the corner", "The floor is damp"]


def test_every_seed_place_lays_out_and_loses_no_words():
    descriptions = vctx.seed_place_descriptions((config.story_paths()["worldbuilding"] / "seed.md").read_text(encoding="utf-8"))
    assert len(descriptions) == 18
    for description in descriptions.values():
        general, bullets = vplaces.place_layout(description)
        old = [c.strip().rstrip(".!?") for s in re.split(r"(?<=[.!?])\s+", description)[1:] for c in s.split("; ")]
        assert vplaces.place_clauses(description) == (general, [c for c in old if c])
        assert len(bullets) == len([c for c in old if c]) and all(b[0] == b[0].upper() for b in bullets)


# ---- 2. State ----

def test_additions_keep_their_id_while_lines_gather_and_change():
    details, written = night(empty(), append=[KNOT])
    ident = written[0]["id"]
    details, written = night(details, revise=[{**KNOT, "number": 1, "resident": "The Axolotl", "as_met": "The plank drips here."}], episode=2)
    assert written[0]["id"] == ident and written[0]["new"]
    details, written = night(details, revise=[{**KNOT, "number": 1, "as_met": "The knot has come loose."}], episode=3)
    assert written == [{"place": "The Dock", "number": 1, "id": ident, "resident": "cat",
                        "as_met": "The knot has come loose.", "new": False}]
    [addition] = vplaces.additions_at(details, "The Dock")
    assert addition["id"] == ident
    cat, axolotl = addition["lines"]
    assert [n["episode_id"] for n in cat["nights"]] == ["episode-001", "episode-003"]
    assert cat["nights"][0]["sources"] == ["narrator_account"]
    assert cat["earlier"] == [{"as_met": KNOT["as_met"], "until": "episode-003"}]
    assert axolotl["as_met"] == "The plank drips here."
    # The same line sent back changes nothing.
    assert night(details, revise=[{**KNOT, "number": 1, "as_met": "The knot has come loose."}], episode=4) == (details, [])


# ---- 3. The call ----

def test_input_shows_every_heading_the_role_names_and_nothing_private(sandbox):
    wb, story, ep_dir, _ = sandbox
    details, _ = night(empty(), append=[KNOT])
    (story / "state").mkdir(parents=True, exist_ok=True)
    (story / vplaces.STATE_PATH).write_text(vplaces.dump(details), encoding="utf-8")
    ep = json.loads((ep_dir / "episode.json").read_text(encoding="utf-8"))
    seen = {}
    assert run(sandbox, replies({"append": [], "revise": []}, seen=seen))["mode"] == "applied"
    system = seen[vplaces.LABEL][0]["content"]
    for heading in ("## Places visited tonight", "Gathered through play:", "## Standing world entries here (read-only)",
                    "## The Narrator's outward account tonight", "## What residents visibly did tonight"):
        assert f"\n{heading}\n" in system
    assert "## Connecting lines from a recent telling" not in system  # the Storyteller's slot, empty for now
    assert "1. The Cat: " + KNOT["as_met"] in system
    for place in ("The Dock", "The Study", "The Deep"):
        assert f"\n{place}: " in system
    assert "\nThe Forest: " not in system
    private = []
    for info in ep["residents"].values():
        private += [info["opening"]["my_opening"], info["journal"]["entry"], info["journal"]["what_lingers"]]
    for log in ep["rounds"]:
        for reply in log["resident_replies"].values():
            assert reply["what_i_do"].strip() in system
            private += [notice["how_i_read_it"] for notice in reply["notices"]] + [reply.get("meanwhile") or ""]
    assert not [text for text in private if text and text in system]


def test_storyteller_lines_have_a_slot(sandbox):
    wb, story, *_ = sandbox
    data = {"visited": {"The Dock": ["cat"]}, "place_details": empty(), "names": NAMES, "world_entries": "", "account": [],
            "actions": [], "storyteller_lines": ["Rope worn smooth on one side."]}
    text = vctx.assemble_context(vplaces.LABEL, worldbuilding=wb, story_dir=story, chronicler_data=data).verbatim
    assert "## Connecting lines from a recent telling" in text and "- Rope worn smooth on one side." in text


def test_visited_places_follow_each_resident_and_leave_out_places_off_the_map():
    ep = {"rounds": [
        {"round": 1, "exchanges": [], "resolved": {"outcomes": [{"resident": "cat", "new_place": "The Porch"}]},
         "resident_replies": {"cat": {"what_i_do": "I hop down."}}},
        {"round": 2, "exchanges": [{"place": "The Porch", "participants": ["cat", "octopus"],
                                    "beats": [{"listener": "cat", "listener_reply": {"what_i_do": "I sit.", "how_i_read_it": "Hm."}}]}],
         "resolved": {"outcomes": [{"resident": "cat", "new_place": "Somewhere far off"}]}, "resident_replies": {}}]}
    visited, starts = vplaces.night_places(ep, {"cat": "The Dock"}, {"The Dock", "The Porch"})
    assert visited == {"The Dock": ["cat"], "The Porch": ["cat", "octopus"]}
    assert starts == {1: {"cat": "The Dock"}, 2: {"cat": "The Porch"}}
    assert vplaces.visible_actions(ep, starts, NAMES, {"The Dock", "The Porch"}) == [
        "- **Round 1:**", "  - The Cat (The Dock): I hop down.", "- **Round 2:**", "  - The Cat (The Porch): I sit."]


def test_a_place_remembers_what_was_done_there_and_not_what_it_was_mistaken_for():
    beats = [{"speaker": "cat", "listener": "octopus", "what_they_did": "The Cat waves the Octopus away.", "what_happened": "The Cat bats at a fly.",
              "listener_reply": {"page": True, "what_i_do": "A private page."}},
             {"speaker": "octopus", "listener": "cat", "what_they_did": "The Octopus lifts one arm.", "listener_reply": {"page": True, "what_i_do": "Another."}}]
    ep = {"rounds": [{"round": 1, "exchanges": [{"place": "The Dock", "participants": ["cat", "octopus"], "beats": beats}],
                      "resolved": {"outcomes": [{"resident": "cat", "new_place": "The Dock", "visible_activity": "The Cat sits."}]},
                      "resident_replies": {"cat": {"page": True, "what_i_do": "A page."}}}]}
    assert vplaces.visible_actions(ep, {1: {"cat": "The Dock", "octopus": "The Dock"}}, NAMES, {"The Dock"}) == [
        "- **Round 1:**", "  - The Cat (The Dock): The Cat sits.", "  - The Cat (The Dock): The Cat bats at a fly.",
        "  - The Octopus (The Dock): The Octopus lifts one arm."]


def test_visible_actions_use_the_place_of_each_kind_of_action():
    ep = {"rounds": [{
        "round": 1,
        "resident_replies": {
            "cat": {"page": True, "what_i_do": "Private page."},
            "octopus": {"what_i_do": "I set out."},
            "axolotl": {"page": True},
        },
        "resolved": {"outcomes": [
            {"resident": "cat", "new_place": "The Porch",
             "visible_activity": "The Cat sits on the boards."},
            {"resident": "axolotl", "new_place": "somewhere_else",
             "visible_activity": "The Axolotl drifts."},
        ]},
        "exchanges": [{
            "place": "The Dock",
            "beats": [{
                "speaker": "cat", "listener": "octopus",
                "what_happened": "The Cat waves.",
                "listener_reply": {"what_i_do": "I wave back."},
            }],
        }],
    }]}
    starts = {1: {"cat": "The Dock", "octopus": "The Dock",
                  "axolotl": "The Dock"}}

    assert vplaces.visible_actions(
        ep, starts, NAMES, {"The Dock", "The Porch"}
    ) == [
        "- **Round 1:**",
        "  - The Cat (The Porch): The Cat sits on the boards.",
        "  - The Octopus (The Dock): I set out.",
        "  - The Cat (The Dock): The Cat waves.",
        "  - The Octopus (The Dock): I wave back.",
    ]


def test_schema_and_check_hold_places_residents_and_numbers():
    visited = {"The Dock": ["cat"], "The Study": ["octopus"]}
    details, _ = night(empty(), append=[KNOT])
    schema = vplaces.reply_schema(visited, details, NAMES)
    item = schema["properties"]["append"]["items"]["properties"]
    assert item["place"]["enum"] == ["The Dock", "The Study"] and item["resident"]["enum"] == ["The Cat", "The Octopus"]
    assert vplaces.reply_schema(visited, empty(), NAMES)["properties"]["revise"] == {"type": "array", "maxItems": 0}

    def errors(**reply):
        return vplaces.check_reply({"append": [], "revise": [], **reply}, visited, details, NAMES, ctx(), vchron._check_story_dates)

    assert errors(append=[KNOT], revise=[{**KNOT, "number": 1}]) == []
    assert "who was not at The Dock tonight (The Cat)" in errors(append=[{**KNOT, "resident": "The Octopus"}])[0]
    assert "not among the places visited tonight (The Dock, The Study)" in errors(append=[{**KNOT, "place": "The Porch"}])[0]
    assert "used number 2" in errors(revise=[{**KNOT, "number": 2}])[0]
    # The seed's bullets have no number, so there is nothing to aim at.
    seed_only = errors(revise=[{**KNOT, "place": "The Study", "resident": "The Octopus", "number": 1}])[0]
    assert "no numbered additions yet" in seed_only


@pytest.mark.parametrize("second,valid", [
    ({"revise": [{**KNOT, "number": 1, "as_met": "Changed words."}],
      "append": [{**KNOT, "as_met": "New line."}]}, True),
    ({"append": [{**KNOT, "resident": "The Octopus"}]}, False),
])
def test_retry_keeps_good_place_lines_and_checks_the_join(second, valid):
    visited = {"The Dock": ["cat"]}
    details, _ = night(empty(), append=[KNOT])
    good = {**KNOT, "number": 1}
    first = {"append": [{**KNOT, "resident": "The Octopus"}], "revise": [good]}
    calls, attempts = [], []
    def caller(label, messages, schema):
        calls.append((label, copy.deepcopy(messages), copy.deepcopy(schema)))
        return {"parsed": first if len(calls) == 1 else second, "seconds": 0}
    check = lambda obj: vplaces.check_reply(obj, visited, details, NAMES, ctx(), vchron._check_story_dates)
    result, _, errors = vchron._call_with_one_retry(caller, vplaces.LABEL, [],
        vplaces.reply_schema(visited, details, NAMES), check, attempts=attempts, retry_section="chronicler_places")
    assert result["revise"] == [good]
    assert bool(errors) is not valid
    assert calls[1][0] == vplaces.LABEL + ".retry"
    assert calls[1][1][-1]["content"] == vctx.load_block_text()["chronicler_places"]["retry_part"].format(issues="- " + attempts[0]["errors"][0])
    assert attempts[-1]["reply"] == result and "asked_for_all" not in attempts[0]


def test_unreadable_place_reply_still_asks_for_the_whole():
    calls = []
    schema = vplaces.reply_schema({"The Dock": ["cat"]}, empty(), NAMES)
    def caller(label, messages, shape):
        calls.append((messages, shape))
        return {"parsed": None, "seconds": 0}
    result, _, errors = vchron._call_with_one_retry(caller, vplaces.LABEL, [], schema, lambda obj: [],
                                                    retry_section="chronicler_places")
    assert result is None and errors and calls[1][1] == schema
    assert calls[1][0][-1]["content"].endswith("return clean JSON matching the schema.")


def test_a_reply_with_none_of_its_shape_asks_for_all_of_it():
    calls = []
    def caller(label, messages, shape):
        calls.append(shape)
        return {"parsed": {} if len(calls) == 1 else {"append": [], "revise": []}, "seconds": 0}
    check = lambda obj: vplaces.check_reply(obj, {"The Dock": ["cat"]}, empty(), NAMES, ctx(), vchron._check_story_dates)
    schema = vplaces.reply_schema({"The Dock": ["cat"]}, empty(), NAMES)
    result, _, errors = vchron._call_with_one_retry(caller, vplaces.LABEL, [], schema, check, retry_section="chronicler_places", probe=check)
    assert not errors and result == {"append": [], "revise": []} and calls[1] == schema


def test_unlocated_error_records_why_the_retry_is_whole():
    calls, attempts = [], []
    schema = vplaces.reply_schema({"The Dock": ["cat"]}, empty(), NAMES)
    def caller(label, messages, shape):
        calls.append((messages, shape))
        return {"parsed": {"append": [], "revise": []}, "seconds": 0}
    _, _, errors = vchron._call_with_one_retry(caller, vplaces.LABEL, [], schema, lambda obj: ["unlocated"],
                                               attempts=attempts, retry_section="chronicler_places")
    assert errors == ["unlocated"] and calls[1][1] == schema
    assert attempts[0]["asked_for_all"] is True


# ---- 4. Near-duplicates ----

class FakeEmbedder:
    """Lines about the bell sit together; everything else sits apart."""
    def embed(self, texts):
        return [[1.0, 0.0] if "bell" in text else [0.0, 1.0 + index] for index, text in enumerate(texts)]


def test_closeness_asks_once_and_only_about_that_residents_own_lines_or_the_seed():
    assert config.place_details_settings()["near_duplicate_check"] is False
    seed = {"The Dock": "A low dock. Ropes lie coiled."}
    bell = {**KNOT, "as_met": "A bell hangs under the rail."}
    details, _ = night(empty(), append=[bell])

    def checker(descriptions=seed):
        return vplaces.NearDuplicateLines(details, descriptions, SLUGS, ctx(), FakeEmbedder())

    again = {"append": [{**bell, "as_met": "The bell under the rail is green."}], "revise": []}
    own = checker()
    [message] = own.check(again, first=True)
    assert "A bell hangs under the rail." in message
    assert own.check(again, first=False) == [] and own.report[-1]["outcome"] == "kept" and own.asked_about == again
    other = {"append": [{**again["append"][0], "resident": "The Axolotl"}], "revise": []}
    assert checker().check(other, first=True) == []
    assert checker({"The Dock": "A low dock. A bell hangs here."}).check(other, first=True)


def test_retry_checks_closeness_once_per_reply_and_keeps_asked_about():
    bell = {**KNOT, "as_met": "A bell hangs under the rail."}
    details, _ = night(empty(), append=[bell])
    close = vplaces.NearDuplicateLines(details, {"The Dock": "A low dock. Ropes lie coiled."}, SLUGS, ctx(), FakeEmbedder())
    first = {"append": [{**bell, "as_met": "The bell under the rail is green."}], "revise": []}
    attempts, calls = [], []
    def caller(label, messages, schema):
        calls.append(label)
        return {"parsed": first if len(calls) == 1 else {"append": []}, "seconds": 0}
    def check(reply):
        return close.check(reply, first=not attempts)
    joined, _, errors = vchron._call_with_one_retry(caller, vplaces.LABEL, [],
        vplaces.reply_schema({"The Dock": ["cat"]}, details, NAMES), check,
        attempts=attempts, retry_section="chronicler_places")
    assert not errors and joined == {"append": [], "revise": []}
    assert close.asked_about == first and len(close.report) == 1


# ---- 5. Containment, rollback, replay ----

def test_apply_writes_the_file_and_rollback_removes_it(sandbox):
    wb, story, *_ = sandbox
    calls = []
    summary = run(sandbox, replies({"append": [KNOT], "revise": []}, calls=calls))
    assert summary["mode"] == "applied" and not summary["contained_failures"]
    first_resident = min(i for i, label in enumerate(calls) if ".resident." in label)
    assert max(i for i, label in enumerate(calls) if ".world" in label) < calls.index(vplaces.LABEL) < first_resident
    [addition] = vplaces.additions_at(vplaces.load(story), "The Dock")
    assert addition["lines"][0]["as_met"] == KNOT["as_met"]
    assert f"world/story/{vplaces.STATE_PATH}" in summary["file_diffs"]
    vchron.restore_archive_before(story, wb, 1)
    assert not (story / vplaces.STATE_PATH).exists()


def test_a_quiet_night_writes_no_file(sandbox):
    assert run(sandbox, replies({"append": [], "revise": []}))["mode"] == "applied"
    assert not (sandbox[1] / vplaces.STATE_PATH).exists()


def test_a_failed_call_drops_only_its_own_changes(sandbox):
    wb, story, ep_dir, _ = sandbox
    calls = []
    bad = {"append": [{**KNOT, "resident": "The Octopus"}], "revise": []}
    summary = run(sandbox, replies(bad, calls=calls))
    assert summary["mode"] == "applied" and calls.count(vplaces.LABEL + ".retry") == 1
    [failure] = summary["contained_failures"]
    assert failure["scope"] == "places" and (ep_dir / "chronicler" / failure["dossier"]).exists()
    assert not (story / vplaces.STATE_PATH).exists()
    assert json.loads((story / "state/ledger.json").read_text(encoding="utf-8"))["last_episode"] == 1


@pytest.mark.parametrize("bad", [None, 7, ["A knot."]])
def test_a_line_that_is_not_text_is_asked_again_then_contained(sandbox, bad):
    calls = []
    summary = run(sandbox, replies({"append": [{**KNOT, "as_met": bad}], "revise": []}, calls=calls))
    assert summary["mode"] == "applied" and calls.count(vplaces.LABEL + ".retry") == 1
    assert [f["scope"] for f in summary["contained_failures"]] == ["places"]


@pytest.mark.parametrize("first,second", [("unsound", "close"), ("close", "unsound"), ("close", "close")])
def test_the_closeness_check_never_costs_the_call_its_changes(sandbox, monkeypatch, first, second):
    wb, story, ep_dir, div = sandbox
    details, _ = night(empty(), append=[{**KNOT, "as_met": "A bell hangs under the rail."}])
    (story / "state").mkdir(parents=True, exist_ok=True)
    (story / vplaces.STATE_PATH).write_text(vplaces.dump(details), encoding="utf-8")
    monkeypatch.setattr(vchron.config, "place_details_settings", lambda: {"near_duplicate_check": True})
    monkeypatch.setattr(vchron.vm, "OllamaEmbedder", lambda **kw: FakeEmbedder())
    said = {"unsound": {"append": [{**KNOT, "links": [], "resident": "The Octopus"}], "revise": []},
            "close": {"append": [{**KNOT, "links": [], "as_met": "The bell under the rail is green."}], "revise": []}}
    model = scripted(override=lambda label: said[first] if label == vplaces.LABEL else
                     said[second] if label == vplaces.LABEL + ".retry" else None)
    summary = vchron.run_chronicler(ep_dir=ep_dir, divination=div, worldbuilding=wb, story_dir=story, apply=True, no_embed=True,
                                    embed_world_entries=True, verbose=False, caller=model)
    assert not summary["contained_failures"] and summary["places_reply"] == said["close"]
    assert len(vplaces.additions_at(vplaces.load(story), "The Dock")) == 2


def test_a_replay_can_run_or_reuse_the_places_pass(tmp_path, monkeypatch):
    from test_venus_chronicler import _copy_world_sandbox, _stage_structured_maps, _synthetic_episode_dir
    monkeypatch.setattr(replay.vctx, "require_ready_prompts", lambda: None)
    pilot = tmp_path / "p"
    wb, story = _copy_world_sandbox(pilot / "world")
    _stage_structured_maps(wb)
    synthetic, div = _synthetic_episode_dir(pilot / "runs/episode-001-day", wb)
    synthetic.rename(synthetic.with_name("episode"))
    (pilot / "runs/episode-001-day/diviner").mkdir()
    (pilot / "runs/episode-001-day/diviner/divination.json").write_text(json.dumps(div), encoding="utf-8")
    (pilot / "pilot.json").write_text(json.dumps({"episodes": [1]}), encoding="utf-8")
    vchron.run_chronicler(ep_dir=pilot / "runs/episode-001-day/episode", divination=div, worldbuilding=wb, story_dir=story,
                          apply=True, no_embed=True, verbose=False, caller=replies({"append": [], "revise": []}))

    def go(name, reply, **kw):
        calls = []
        result = replay.chronicle(pilot, tmp_path / name, [1], dry_run=False,
                                  caller_factory=lambda: replies(reply, calls=calls), **kw)
        assert [row["status"] for row in result["results"]] == ["applied"], result["results"]
        return calls, vplaces.load(tmp_path / name / "world/story")

    _, base = go("base", {"append": [KNOT], "revise": []})
    calls, kept = go("reused", None, passes=("resident",), reuse=tmp_path / "base")
    assert vplaces.LABEL not in calls and kept == base
    calls, fresh = go("only-places", {"append": [{**KNOT, "as_met": "Moss fills one gap."}], "revise": []},
                      passes=("places",), reuse=tmp_path / "base")
    assert calls == [vplaces.LABEL]
    assert vplaces.additions_at(fresh, "The Dock")[0]["lines"][0]["as_met"] == "Moss fills one gap."

"""Finer containment: a failed Chronicler reply keeps every sound part (tools/venus_reply_parts.py)."""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import venus_chronicler as vchron  # noqa: E402
import venus_context as vctx  # noqa: E402
import venus_reply_parts as vparts  # noqa: E402
import venus_world_passes as vworld  # noqa: E402
from test_contained_failures import OCTOPUS_GROWTH, _octopus_reply, octopus_growth  # noqa: E402,F401
from test_world_passes import (READY_NOTE, empty_growth, make_passes, run, sandbox, scripted,  # noqa: E402,F401
                               source, three_sources)

KNOWN = {"text": "The rail hums when the tide turns.", "experiences": source("episode-002", "The rail hummed under you.")}
BAD_WAYS = {"replace": [5], "text": "You keep time with their tapping, slower now.",
            "experiences": source("episode-002", "Their tapping slowed.")}


def _ledger(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _octopus(ledger_path: Path) -> dict:
    return _ledger(ledger_path)["continuity"]["residents"]["octopus"]


# ---- The Octopus case (Pilot 6, Episode 2) ----------------------------------------

def test_one_bad_relationship_entry_drops_only_that_entry(sandbox, octopus_growth, capsys):
    wb, story, ep_dir, div = sandbox
    ledger_path, _, _, notes, appends = octopus_growth
    reply = _octopus_reply()
    reply["relationship_updates"][0]["ways_revise"] = [BAD_WAYS]
    reply["developing_notes"]["append_experience"] = appends
    reply["world_knowledge"]["append"] = [KNOWN]
    calls = []
    summary = vchron.run_chronicler(ep_dir=ep_dir, divination=div, worldbuilding=wb, story_dir=story,
                                    apply=True, no_embed=True, verbose=True,
                                    caller=scripted(calls=calls, override={OCTOPUS_GROWTH: reply, OCTOPUS_GROWTH + ".retry": reply}.get))
    assert summary["mode"] == "applied" and summary["validation"]["passed"]
    assert [c for c in calls if c.startswith(OCTOPUS_GROWTH)] == [OCTOPUS_GROWTH, OCTOPUS_GROWTH + ".retry", OCTOPUS_GROWTH + ".verify"]

    [row] = summary["contained_failures"]
    assert row["outcome"] == "partly contained" and row["kind"] == "part" and row["resident"] == "octopus"
    assert row["dropped"] == "relationship_updates[who=inkblob]" and row["item"] == reply["relationship_updates"]
    assert row["reason"].startswith("error: relationship_updates[who=inkblob].ways_revise, the 1st item you sent")
    assert row["errors"][0] == row["reason"][len("error: "):]

    # The notes and the other list applied; the Inkblob entry did not.
    scope = _octopus(ledger_path)
    assert scope["developing_notes"] == [
        {**note, "experiences": note["experiences"] + edit["experiences_append"]} for note, edit in zip(notes, appends)]
    _, characters = vctx.load_characters(wb)
    assert characters["octopus"]["world"]["knowledge"][-1] == KNOWN["text"]
    assert characters["octopus"]["relationships"]["inkblob"]["ways"] == [
        "You rested by the rail together.", "You kept time with their tapping."]
    assert summary["resident_replies"]["octopus"]["relationship_updates"] == []

    # Recorded verbatim everywhere contained items are recorded now.
    chron = ep_dir / "chronicler"
    assert _ledger(chron / "chronicler-validation.json")["contained_failures"] == [row]
    assert _ledger(ep_dir / "chronicler-summary.json")["contained_failures"] == [row]
    line = next(line for line in capsys.readouterr().out.splitlines() if "[CONTAINED]" in line)
    assert "partly contained, dropped relationship_updates[who=inkblob]" in line and row["errors"][0] in line
    transcript = (ep_dir / "EPISODE-TRANSCRIPT.md").read_text(encoding="utf-8")
    assert "`chronicler.resident.octopus`: partly contained, dropped relationship_updates[who=inkblob]" in transcript
    assert json.dumps(reply["relationship_updates"], ensure_ascii=False) in transcript
    dossier = (chron / row["dossier"]).read_text(encoding="utf-8")
    assert row["dossier"] == "chronicler-growth-resident-octopus-parts-01-failure.md"
    assert "- **Outcome:** Partly contained." in dossier and "## Dropped parts" in dossier
    assert "### `relationship_updates[who=inkblob]`" in dossier and BAD_WAYS["text"] in dossier
    assert "## Attempt 1 (`chronicler.resident.octopus`)" in dossier
    assert "## Attempt 2 (`chronicler.resident.octopus.retry`)" in dossier


# ---- Dependencies ------------------------------------------------------------------

TRAIT_NOTE = {"id": "note-003", "status": "active", "text": "You go still before the rail shifts.",
              "related_fields": ["emergent_traits"], "related_residents": [],
              "experiences": source("episode-001", "You went still before the rail shifted.")}
TRAIT_APPEND = {"id": "note-003", "experiences_append": source("episode-002", "You went still again as the rail shifted.")}
PROMOTE = {"id": "note-003", "text": "You go still before the rail shifts."}
BAD_TRAIT = {"replace": [99], "text": "You go very still.", "experiences": source("episode-002", "You went very still.")}


def _with_trait_note(ledger_path: Path) -> None:
    ledger = _ledger(ledger_path)
    ledger["continuity"]["residents"]["octopus"]["developing_notes"].append(copy.deepcopy(TRAIT_NOTE))
    ledger_path.write_text(json.dumps(ledger), encoding="utf-8")


def test_a_promote_into_a_dropped_list_goes_with_it(sandbox, octopus_growth):
    wb, _, _, _ = sandbox
    ledger_path, _, _, notes, appends = octopus_growth
    _with_trait_note(ledger_path)
    traits_before = vctx.load_characters(wb)[1]["octopus"].get("personality", {}).get("emergent_traits")
    reply = _octopus_reply()
    reply["relationship_updates"] = []
    reply["developing_notes"]["append_experience"] = [*appends, TRAIT_APPEND]
    reply["developing_notes"]["promote"] = [PROMOTE]
    reply["emergent_traits"]["revise"] = [BAD_TRAIT]
    summary = run(sandbox, scripted(override={OCTOPUS_GROWTH: reply, OCTOPUS_GROWTH + ".retry": reply}.get))
    assert summary["validation"]["passed"]
    rows = {row["dropped"]: row for row in summary["contained_failures"]}
    assert set(rows) == {"emergent_traits", "developing_notes.promote"}
    assert rows["emergent_traits"]["kind"] == "part" and rows["emergent_traits"]["item"] == reply["emergent_traits"]
    dependent = rows["developing_notes.promote"]
    assert dependent["kind"] == "dependent" and dependent["item"] == PROMOTE
    assert dependent["reason"] == "depends on emergent_traits" and dependent["errors"] == []
    # The note appends (including the trait note's) applied; the trait note was not promoted.
    scope = _octopus(ledger_path)
    by_id = {note["id"]: note for note in scope["developing_notes"]}
    assert by_id["note-003"]["status"] == "active"
    assert by_id["note-003"]["experiences"] == TRAIT_NOTE["experiences"] + TRAIT_APPEND["experiences_append"]
    for note, edit in zip(notes, appends):
        assert by_id[note["id"]]["experiences"] == note["experiences"] + edit["experiences_append"]
    assert not any(record.get("operation") == "promote" for record in scope["growth_history"])
    assert vctx.load_characters(wb)[1]["octopus"].get("personality", {}).get("emergent_traits") == traits_before


@pytest.mark.parametrize("reply_withdraws", [True, False])
def test_earlier_staged_dependents_and_withdrawals(sandbox, octopus_growth, reply_withdraws):
    """Round 1 stages a trait, a promote into emergent_traits and a knowledge line. At the
    preview check the reply revises emergent_traits out of range (and may also withdraw the
    staged trait). The emergent_traits part goes, staged trait included, and the staged
    promote goes with it as a dependent; the knowledge line and the note append stay."""
    wb, _, _, _ = sandbox
    ledger_path, _, _, _, _ = octopus_growth
    _with_trait_note(ledger_path)
    trait = {"text": "You wait out the rail's shifting.",
             "experiences": source("episode-001", "You waited.") + source("episode-002", "You waited again.")}
    first = _octopus_reply()
    first["relationship_updates"] = []
    first["developing_notes"]["append_experience"] = [TRAIT_APPEND]
    first["developing_notes"]["promote"] = [PROMOTE]
    first["world_knowledge"]["append"] = [KNOWN]
    first["emergent_traits"]["append"] = [trait]
    check = _octopus_reply()
    check["relationship_updates"] = []
    check["emergent_traits"]["revise"] = [BAD_TRAIT]
    check["withdraw_staged_changes"] = ["change-004"] if reply_withdraws else []
    confirm = _octopus_reply()
    confirm["relationship_updates"] = []
    confirm["withdraw_staged_changes"] = []
    verifies = iter([check, confirm])

    def override(label):
        if label == OCTOPUS_GROWTH:
            return copy.deepcopy(first)
        if label == OCTOPUS_GROWTH + ".verify":
            return copy.deepcopy(next(verifies))
        if label == OCTOPUS_GROWTH + ".verify.retry":
            return copy.deepcopy(check)
        return None

    calls, seen = [], {}
    summary = run(sandbox, scripted(calls=calls, seen=seen, override=override))
    assert summary["validation"]["passed"]
    assert [c for c in calls if c.startswith(OCTOPUS_GROWTH)] == [
        OCTOPUS_GROWTH, OCTOPUS_GROWTH + ".verify", OCTOPUS_GROWTH + ".verify.retry", OCTOPUS_GROWTH + ".verify"]
    rows = {row["dropped"]: row for row in summary["contained_failures"]}
    assert set(rows) == {"emergent_traits", "developing_notes.promote"}
    staged_trait = {"id": "change-004", "field": "emergent_traits", "operation": "append", "value": trait}
    # A withdrawal the reply already made of the dropped part's change simply stands.
    assert rows["emergent_traits"].get("withdrawn_staged", []) == ([] if reply_withdraws else [staged_trait])
    assert rows["developing_notes.promote"]["change_id"] == "change-002"
    assert rows["developing_notes.promote"]["reason"] == "depends on emergent_traits"
    # The second preview check shows only what remains staged.
    shown = seen[OCTOPUS_GROWTH + ".verify"][0]["content"].split("## Staged changes and resulting preview")[-1]
    assert '"change-001"' in shown and '"change-003"' in shown
    assert '"change-002"' not in shown and '"change-004"' not in shown
    _, characters = vctx.load_characters(wb)
    assert characters["octopus"]["world"]["knowledge"][-1] == KNOWN["text"]
    assert trait["text"] not in (characters["octopus"].get("personality") or {}).get("emergent_traits", [])
    note = next(n for n in _octopus(ledger_path)["developing_notes"] if n["id"] == "note-003")
    assert note["status"] == "active" and note["experiences"][-1] == TRAIT_APPEND["experiences_append"][0]


# ---- Falling back to whole-reply containment ----------------------------------------

def test_an_error_with_no_part_contains_the_whole_reply(sandbox, octopus_growth):
    ledger_path, _, _, notes, appends = octopus_growth
    reply = _octopus_reply()
    reply["relationship_updates"] = []
    reply["developing_notes"]["append_experience"] = appends
    reply["world_knowledge"]["append"] = [{**KNOWN, "text": "On 2026-12-01 the rail hummed."}]
    summary = run(sandbox, scripted(override={OCTOPUS_GROWTH: reply, OCTOPUS_GROWTH + ".retry": reply}.get))
    [row] = summary["contained_failures"]
    assert row["kind"] == "invalid" and "outcome" not in row and "contains date or clock time" in row["errors"][0]
    assert row["dropped"] == "character sheet and developing_notes changes from the growth call"
    assert "octopus" not in summary["resident_replies"]
    assert _octopus(ledger_path)["developing_notes"] == notes


def test_a_remainder_that_fails_full_validation_contains_the_whole_reply(sandbox, octopus_growth):
    """The schema error in emergent_traits hides the date in world_knowledge; once
    emergent_traits is dropped the full check finds the date, so the whole reply goes."""
    ledger_path, _, _, notes, appends = octopus_growth
    reply = _octopus_reply()
    reply["relationship_updates"] = []
    reply["developing_notes"]["append_experience"] = appends
    reply["emergent_traits"]["revise"] = [{"replace": [1], "text": "You go very still."}]
    reply["world_knowledge"]["append"] = [{**KNOWN, "text": "On 2026-12-01 the rail hummed."}]
    summary = run(sandbox, scripted(override={OCTOPUS_GROWTH: reply, OCTOPUS_GROWTH + ".retry": reply}.get))
    [row] = summary["contained_failures"]
    assert row["kind"] == "invalid" and "outcome" not in row
    assert row["errors"][0].startswith("response.emergent_traits.revise")
    # Every error named emergent_traits (so the part could be dropped); the full check of the rest failed.
    assert all("emergent_traits" in error for error in row["errors"])
    assert "octopus" not in summary["resident_replies"]
    assert _octopus(ledger_path)["developing_notes"] == notes


def test_contain_unit_rules():
    """Direct checks of the rule: unknown means whole; nothing sound left means whole."""
    staged: list[dict] = []
    reply = {"emergent_traits": {"append": [], "attach_experience": [], "revise": [BAD_TRAIT], "remove": []},
             "world_knowledge": {"append": [KNOWN], "attach_experience": [], "revise": [], "remove": []}}

    def changes(obj):
        return [(field, op, item, None) for field in ("world_knowledge", "emergent_traits")
                for op, items in obj[field].items() for item in items]

    tagged = vparts.PartError("emergent_traits.revise: bad", part=("emergent_traits",))
    common = dict(kind="resident_growth", staged=staged, reply_changes=changes)
    cleaned, records = vparts.contain(reply, [tagged], recheck=lambda obj: [], **common)
    assert cleaned["emergent_traits"]["revise"] == [] and cleaned["world_knowledge"]["append"] == [KNOWN]
    assert records == [{"part": "emergent_traits", "reason": "error: emergent_traits.revise: bad",
                        "errors": ["emergent_traits.revise: bad"], "item": reply["emergent_traits"], "withdrawn_staged": []}]
    assert reply["emergent_traits"]["revise"] == [BAD_TRAIT]  # the reply itself is untouched
    assert vparts.contain(reply, [tagged, "a plain message"], recheck=lambda obj: [], **common) is None
    assert vparts.contain(reply, [vparts.PartError("x", part=("lookup_episodes",))], recheck=lambda obj: [], **common) is None
    assert vparts.contain(reply, [vparts.PartError("x", part=("relationship_updates",))], recheck=lambda obj: [], **common) is None
    assert vparts.contain(reply, [tagged], recheck=lambda obj: ["still bad"], **common) is None
    only_bad = {**reply, "world_knowledge": {"append": [], "attach_experience": [], "revise": [], "remove": []}}
    assert vparts.contain(only_bad, [tagged], recheck=lambda obj: [], **common) is None
    # The message text is unchanged by tagging.
    assert tagged == "emergent_traits.revise: bad" and json.dumps([tagged]) == '["emergent_traits.revise: bad"]'


# ---- World growth (Pass 2) ----------------------------------------------------------------

MYSTERY = {"text": "Why does the lantern glass answer the mist?", "experiences": source("episode-004"), "history": []}


@pytest.mark.parametrize("bad_part", ["open_mysteries", "emerging_themes"])
def test_world_growth_drops_only_the_bad_part(tmp_path, bad_part):
    passes = make_passes(world_state={"open_mysteries": [MYSTERY], "world_developing_notes": [READY_NOTE]})
    growth = empty_growth()
    theme = {"text": "Glass and water keep answering each other.", "experiences": three_sources(2, 3, 4)}
    growth["emerging_themes"]["append"] = [theme]
    start = {"text": "Mist pooled in the porch corners.", "experiences_append": source("episode-005", "Mist pooled by the rail.")}
    growth["world_developing_notes"]["start"] = [start]
    promote = {"id": READY_NOTE["id"], "text": "Fog keeps finding the glass."}
    growth["world_developing_notes"]["promote"] = [promote]
    if bad_part == "open_mysteries":
        growth["open_mysteries"]["fade"] = [{"index": 4, "experiences": source("episode-005")}]
    else:
        growth["emerging_themes"]["revise"] = [{"replace": [1], "text": "Answering.", "experiences": three_sources(3, 4)}]
    calls = []
    result = passes.run(caller=scripted(growth=growth, calls=calls), chron_dir=tmp_path,
                        call_with_retry=vchron._call_with_one_retry, max_verifications=3)
    assert calls[-3:] == [vworld.GROWTH_LABEL, vworld.GROWTH_LABEL + ".retry", vworld.GROWTH_LABEL + ".verify"]
    assert "growth_failure" not in result
    [(errors, attempts, dropped)] = result["growth_partial"]
    assert [a["call"] for a in attempts] == [vworld.GROWTH_LABEL, vworld.GROWTH_LABEL + ".retry"]
    reply = result["growth_reply"]
    assert reply["world_developing_notes"]["start"] == [start]
    if bad_part == "open_mysteries":
        assert [(r["part"], r["reason"][:6]) for r in dropped] == [("open_mysteries", "error:")]
        assert reply["open_mysteries"] == {"append": [], "revise": [], "fade": []}
        assert reply["emerging_themes"]["append"] == [theme] and reply["world_developing_notes"]["promote"] == [promote]
    else:
        assert [(r["part"], r["reason"]) for r in dropped][1:] == [("world_developing_notes.promote", "depends on emerging_themes")]
        assert dropped[0]["part"] == "emerging_themes" and dropped[0]["item"] == growth["emerging_themes"]
        assert reply["emerging_themes"] == {"append": [], "revise": []}
        assert reply["world_developing_notes"]["promote"] == []
        assert reply["open_mysteries"] == {"append": [], "revise": [], "fade": []}


def test_world_growth_partial_is_recorded_in_a_full_run(sandbox):
    _, story, ep_dir, _ = sandbox
    growth = empty_growth({"active_signal_for_diviner": "The deep hums back.", "pending_reply_for_away_anglerfish": None})
    growth["open_mysteries"]["append"] = [{"question": "The lantern glass answers the mist.", "experiences": source()}]
    growth["world_developing_notes"]["start"] = [{"text": "WORLD_NOTE_MARKER reeds leaned.", "experiences_append": source()}]
    summary = run(sandbox, scripted(growth=growth))
    assert summary["mode"] == "applied" and summary["validation"]["passed"]
    [row] = summary["contained_failures"]
    assert row["scope"] == "world_growth" and row["outcome"] == "partly contained" and row["dropped"] == "open_mysteries"
    assert row["item"] == growth["open_mysteries"] and row["dossier"] == "chronicler-growth-world-parts-01-failure.md"
    world = _ledger(story / "state" / "ledger.json")["world_state"]
    assert world["open_mysteries"] == []
    assert [note["text"] for note in world["world_developing_notes"]] == ["WORLD_NOTE_MARKER reeds leaned."]
    assert _ledger(story / "state" / "ledger.json")["active_deep_signal"] == "The deep hums back."
    assert (ep_dir / "chronicler" / row["dossier"]).exists()


# ---- The guard against missed fields and operations ---------------------------------------

def _resident_schemas():
    for resident, targets in (("octopus", ["inkblob", "cat"]), ("inkblob", ["octopus"]), ("cat", [])):
        base = vchron.resident_chronicler_schema(resident_id=resident, eligible_relationship_targets=targets,
                                                 valid_places=["The Dock"], addable_places=["The Dock"],
                                                 has_scrolling_journal=False)
        schema = vchron._growth_schema(base, resident=True)
        yield schema
        # As run_chronicler builds it: one item shape per target, closeness closed for new ones.
        import venus_growth_contract as vgrowth
        schema = copy.deepcopy(schema)
        schema["properties"]["relationship_updates"] = vgrowth.relationship_schema(targets, existing=set(targets[:1]))
        yield schema


def _world_schemas():
    for mysteries in (True, False):
        for themes in (True, False):
            for ids in ([], ["wnote-001"]):
                yield vworld.growth_schema(has_mysteries=mysteries, has_themes=themes, note_ids=ids)


def _item_properties(schema: dict) -> set[str]:
    items = schema.get("items")
    if not items:
        return set()
    shapes = items.get("anyOf", [items])
    return {key for shape in shapes for key in shape.get("properties", {})}


@pytest.mark.parametrize("kind,schemas", [("resident_growth", _resident_schemas), ("world_growth", _world_schemas)])
def test_every_schema_field_and_operation_is_classified(kind, schemas):
    table = vparts.PARTS[kind]
    for schema in schemas():
        fields = schema["properties"]
        missing = sorted(set(fields) - set(table))
        assert not missing, f"{kind}: classify {missing} in venus_reply_parts.PARTS (part, dependencies)"
        assert not sorted(set(table) - set(fields)), f"{kind}: PARTS lists fields the schema no longer has"
        for field, spec in table.items():
            value = fields[field]
            if spec["treat"] != "part":
                continue
            if spec["shape"] in ("ops", "whole"):
                found = set(value.get("properties", {}))
            elif spec["shape"] == "entries":
                found = _item_properties(value)
            else:
                found = {"append"}  # a plain list stages each item as append
            unclassified = sorted(found - set(spec["operations"]))
            assert not unclassified, f"{kind}.{field}: classify operations {unclassified} in venus_reply_parts.PARTS"
            if found:
                assert not sorted(set(spec["operations"]) - found), f"{kind}.{field}: PARTS lists stale operations"
        # Every dependency names a part of the same reply or a known resolver.
        for field, spec in table.items():
            for dependencies in spec["operations"].values():
                for dep in dependencies:
                    assert dep in table or dep == vparts.NOTE_PROMOTION_TARGET, (field, dep)


# ---- The second ask keeps what was sound ----

def _checker(*bad: str, hides: bool = False):
    """Problems for each entry whose text is bad, and for two that rewrite the same line. ``hides``: only the first is told."""
    def check(reply: dict) -> list[str]:
        items = [x for op in ("append", "revise") for x in reply["arc"][op]] + [w for e in reply.get("relationship_updates", []) for w in e["ways_append"]]
        errors = [f"entry {n}: not grounded" for n, x in enumerate(items, 1) if x["text"] in bad]
        numbers = [n for x in reply["arc"]["revise"] for n in x["replace"]]
        errors += [f"{n} is rewritten twice" for n in sorted({n for n in numbers if numbers.count(n) > 1})]
        return errors[:1] if hides else errors
    return check


def _reply(append=(), revise=(), **more) -> dict:
    return {"arc": {"append": [{"text": t} for t in append], "revise": [{"text": t, "replace": [n]} for t, n in revise]}, **more}


@pytest.mark.parametrize("hides", [False, True])
def test_only_the_broken_entries_are_let_go(hides):
    first = _reply(["good", "bad", "fine", "worse"], [("sound", 1)])
    check = _checker("bad", "worse", hides=hides)
    assert vparts.sound_part(first, check(first), check) == _reply(["good", "fine"], [("sound", 1)])


def test_two_entries_that_clash_are_both_asked_about():
    first = _reply(["good"], [("one", 2), ("two", 2)])
    assert vparts.sound_part(first, _checker()(first), _checker()) == _reply(["good"])


def test_one_bad_line_about_somebody_leaves_the_rest_of_them():
    entry = {"who": "octopus", "regard": "wary", "ways_append": [{"text": "bad"}, {"text": "good"}], "closeness_delta": 1}
    first = _reply(relationship_updates=[entry])
    kept = vparts.sound_part(first, _checker("bad")(first), _checker("bad"))
    assert kept["relationship_updates"] == [{**entry, "ways_append": [{"text": "good"}]}]


def test_good_lines_about_somebody_stay_when_one_problem_hides_another():
    entry = {"who": "octopus", "regard": None, "ways_append": [{"text": "good"}, {"text": "bad"}, {"text": "fine"}], "closeness_delta": None}
    first = _reply(["worse", "sound"], relationship_updates=[entry])
    check = _checker("bad", "worse", hides=True)
    kept = vparts.sound_part(first, check(first), check)
    assert kept == _reply(["sound"], relationship_updates=[{**entry, "ways_append": [{"text": "good"}, {"text": "fine"}]}])


def test_trouble_in_no_one_entry_asks_for_everything():
    first = _reply(["good"])
    assert vparts.sound_part(first, ["the night is wrong"], lambda reply: ["the night is wrong"]) is None


def test_joining_keeps_the_first_words():
    kept = {**_reply(["good"], [("sound", 1)]), "set_aside": [{"note": "a"}], "signal": {"now": "low"}}
    second = {**_reply(["good", "mended"], [("other words", 1), ("a line moved here", 3)]), "set_aside": [{"note": "b"}], "signal": {"now": "loud"}}
    joined = vparts.join(kept, second)
    assert joined["arc"] == _reply(["good", "mended"], [("sound", 1), ("a line moved here", 3)])["arc"]
    assert joined["set_aside"] == [{"note": "a"}, {"note": "b"}] and joined["signal"] == {"now": "low"}
    assert vparts.join(kept, second, whole=["signal"])["signal"] == {"now": "loud"}


def test_a_broken_whole_value_goes_back_to_what_stood():
    first = {**_reply(["good"]), "signal": {"now": "bad"}}
    check = lambda reply: ["the signal"] if reply["signal"]["now"] == "bad" else []
    assert vparts.sound_part(first, check(first), check, standing={"signal": {"now": "low"}}) == {**_reply(["good"]), "signal": {"now": "low"}}


@pytest.mark.parametrize("error,boxes", [("the bad one cannot stay", ["world"]), ("the bad one belongs in `notes`", ["world", "notes"])])
def test_second_ask_opens_only_the_boxes_to_mend_and_any_the_trouble_names(error, boxes):
    lists = {"type": "array", "items": {"type": "object", "properties": {"text": {"type": "string"}}}}
    schema = {"type": "object", "properties": {k: lists for k in ("world", "notes", "aside")}, "required": ["world", "notes", "aside"]}
    first = {"world": [{"text": "good"}, {"text": "bad"}], "notes": [{"text": "n"}], "aside": [{"text": "a"}]}
    asked = []
    def caller(label, messages, shape):
        asked.append((messages, shape))
        return {"parsed": first if len(asked) == 1 else {"world": [{"text": "mended"}], "aside": [{"text": "not asked for"}]}, "seconds": 0}
    check = lambda reply: [error] if {"text": "bad"} in reply["world"] else []
    result, _, errors = vchron._call_with_one_retry(caller, "chronicler.resident.cat", [], schema, check)
    assert not errors and result == {**first, "world": [{"text": "good"}, {"text": "mended"}]}
    messages, shape = asked[1]
    assert list(shape["properties"]) == shape["required"] == boxes
    assert json.loads(messages[-2]["content"]) == first   # it still sees all it wrote


@pytest.mark.parametrize("error,lists", [("a line in revise has no number", ["revise"]), ("Appended lines have no number; revise is for the others", ["append", "revise"])])
def test_a_line_to_mend_cannot_come_back_as_a_new_one_unless_the_trouble_says_so(error, lists):
    lines = {"type": "array", "items": {"type": "object"}}
    box = {"type": "object", "properties": {"append": lines, "revise": lines, "fade": lines}, "required": ["append", "revise", "fade"]}
    schema = {"type": "object", "properties": {"places": box, "notes": box}, "required": ["places", "notes"]}
    empty = {"append": [], "revise": [], "fade": []}
    first, kept = {"places": {**empty, "revise": [{"n": 1}, {"n": 9}]}, "notes": empty}, {"places": {**empty, "revise": [{"n": 1}]}, "notes": empty}
    form = vparts.form_to_mend(schema, first, kept, [error])
    assert form["required"] == ["places"] and form["properties"]["places"]["required"] == list(form["properties"]["places"]["properties"]) == lists
    assert schema["properties"]["places"] is box and len(box["properties"]) == 3   # the whole form is untouched
    assert vparts.join(kept, {"places": {"revise": [{"n": 2}]}}) == {"places": {**empty, "revise": [{"n": 1}, {"n": 2}]}, "notes": empty}

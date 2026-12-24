"""The teller's own context must reach the stages that make its story."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import venus_context as vctx  # noqa: E402
import venus_storyteller as storyteller  # noqa: E402


def test_happening_familiarity_uses_saved_identity_and_tellers_words():
    old = [{"episode": 2, "pov_resident": "a", "happenings_shown": [{"happening_id": "old", "name": "A saved name"}]}]
    met = storyteller.readers_have_met(old, "b", 6)
    items = [{"episode": 6, "happening_id": "new", "text": "The light bends."}]
    nights = {6: {"happening_names": {"new": "A saved name"}}}
    key, words = storyteller._things_in(items, nights)[0]
    assert words == "The light bends." and met[key]["ago"] == 4
    note, = storyteller._reader_notes(met, [(key, words)])
    assert note["label"] == "scene_readers_new_here" and note["ago"] == 4
    assert storyteller._reader_notes({}, [(key, words)])[0]["label"] == "scene_readers_new"
    same = storyteller.readers_have_met(old, "a", 6)
    assert storyteller._reader_notes(same, [(key, words)])[0]["label"] == "scene_readers_a_while"
    assert storyteller._reader_notes(storyteller.readers_have_met(old, "a", 3), [(key, words)])[0]["label"] == "scene_readers_seen"


def test_arranging_receives_familiarity_without_the_saved_name():
    class Teller:
        resident, name = "b", "B"
        character = {}
    class Calls:
        def ask(self, name, kind, teller, material):
            notes = material["moments"][0]["readers"]
            assert any("The light bends." in n["who"] and n["label"] == "scene_readers_new_here" for n in notes)
            assert "private name" not in str(notes)
            return {"issues": [], "replies": [{"scenes": [{"tense": "present", "shape": "full_scene", "placed_ids": ["p"], "fold_in_ids": []}]}]}
    item = {"id": "p", "episode": 2, "round": 1, "text": "The light bends.", "happening_id": "h", "kind": "reading", "by": "self", "tense": "present", "place": "The Room"}
    moment = {"moment": 1, "episode": 2, "part": "round 1", "place": "The Room", "items": [item]}
    met = storyteller.readers_have_met([{"episode": 1, "pov_resident": "a", "happenings_shown": [{"happening_id": "h", "name": "private name"}]}], "b", 2)
    storyteller._arrange(Calls(), Teller(), [moment], {}, 1, "", met_before=met, nights={2: {"happening_names": {"h": "private name"}}})


@pytest.mark.parametrize("kind", ["choose", "arrange"])
@pytest.mark.parametrize("resident", ["cat", "anglerfish"])
def test_choosing_and_arranging_see_tellers_identity(kind, resident):
    storyteller = vctx.assemble_context(f"storyteller.{kind}", resident_id=resident)
    own = vctx.assemble_context("resident.system", resident_id=resident)
    own_blocks = {block.block_id: block.text for block in own.blocks}
    seen = {block.block_id: block.text for block in storyteller.blocks}
    for block_id in ("character_self", "character_personality", "character_body_vocab"):
        if block_id in own_blocks:
            assert seen[block_id] == own_blocks[block_id]


def test_weaver_sees_whom_teller_knows():
    storyteller = vctx.assemble_context("storyteller.weave", resident_id="cat")
    own = vctx.assemble_context("resident.system", resident_id="cat")
    get_others = lambda prompt: next(b.text for b in prompt.blocks if b.block_id == "character_known_others")
    assert get_others(storyteller) == get_others(own)


@pytest.mark.parametrize("kind", ["weave", "fit_lines", "coda"])
def test_gathering_teller_uses_own_role_file_if_present(tmp_path, kind, monkeypatch):
    import shutil
    # The live Jellyfish sheet currently has a list in instead_of, rejected by the merged validator.
    # Isolate role-file selection from that separate sheet/engine mismatch.
    monkeypatch.setattr(vctx.venus_sheets, "check", lambda *_: None)
    pdir = tmp_path / "prompts"
    shutil.copytree(vctx.PROMPTS, pdir)
    stem = {"weave": "weave", "fit_lines": "fit-lines", "coda": "coda"}[kind]
    own = pdir / "roles" / f"storyteller-{stem}-gathers.md"
    own.write_text("The body speaks here for {name}.", encoding="utf-8")
    gathered = vctx.assemble_context(f"storyteller.{kind}", resident_id="jellyfish", prompts_dir=pdir)
    ordinary = vctx.assemble_context(f"storyteller.{kind}", resident_id="cat", prompts_dir=pdir)
    block_id = f"storyteller_{kind}"
    own_block = next(b for b in gathered.blocks if b.block_id == block_id)
    assert "The body speaks here for the Jellyfish." in own_block.text
    assert own_block.source == f"roles/storyteller-{stem}-gathers.md"
    assert "The body speaks here" not in ordinary.verbatim


def test_gathering_teller_user_messages_and_retries_use_own_wording():
    import venus_storyteller as storyteller
    t = storyteller._labels("The Jellyfish", gathers=True)
    for key in ("fit_lines_user_intro", "retry_fit_lines", "retry_weave", "retry_coda"):
        assert "first person" not in t(key, issues="A gap")
    assert "first-person" in storyteller._labels("The Cat")("fit_lines_user_intro")

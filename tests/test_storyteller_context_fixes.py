"""The teller's own context must reach the stages that make its story."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import venus_context as vctx  # noqa: E402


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

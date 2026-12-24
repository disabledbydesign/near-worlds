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

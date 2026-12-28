"""Shared pytest setup for the machinery tests.

Prints a reminder at the end of every run, so any agent reading the results sees
what these tests do and do not show about the local models.
"""

MODEL_TEST_NOTE = """\
These tests replace the model with stubs. They check code (assembly, validators,
staging, visibility), not whether a local model follows the prompts.

Ollama's `format=schema` only constrains the JSON *shape* while decoding:
  - the model never reads the schema's field descriptions; meaning still has to
    be explained in the prompt;
  - it cannot enforce rules that span fields or depend on the input: cite only
    supplied episode IDs, original 1-based numbering, Inkblob-only fields,
    related_residents only with relationship_updates, no revise+remove of one entry;
  - not every JSON Schema keyword is enforced by every Ollama version (check
    minItems, pattern, oneOf and similar before relying on them);
  - a reply that parses can still be thin, generic or out of voice.

Report model compliance and register only from live rehearsals, and say how many
episodes, residents and calls the claim rests on."""


def pytest_terminal_summary(terminalreporter, exitstatus, config):
    terminalreporter.section("note for agents: what these tests do not show")
    terminalreporter.write_line(MODEL_TEST_NOTE)


import pytest

@pytest.fixture(autouse=True)
def isolate_continuity_diagnostics(tmp_path, monkeypatch):
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
    import venus_continuity_checks as checks
    original = checks.diagnostic_path
    def isolated(story_dir, episode, kind, diagnostics_root=None):
        return original(story_dir, episode, kind, diagnostics_root or tmp_path / "diagnostics")
    monkeypatch.setattr(checks, "diagnostic_path", isolated)


@pytest.fixture(autouse=True)
def nobody_asks_about_doorways(request, monkeypatch):
    """The small calls after Resolve (tools/venus_doorway.py) are stubbed out, except in its own tests: the stand-in
    Narrators in the others were written for the calls they are about."""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
    import venus_doorway
    if Path(str(request.node.fspath)).name != "test_venus_doorway.py":
        monkeypatch.setattr(venus_doorway, "told_once", lambda *args, **kwargs: None)


@pytest.fixture(autouse=True)
def nothing_bears_before_the_first_round(request, monkeypatch):
    """The one small call before the first round's catching rolls (venus_narrator.bearing_at_first), stubbed out the same way."""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
    import venus_narrator
    if Path(str(request.node.fspath)).name != "test_sheet_bears.py":
        monkeypatch.setattr(venus_narrator, "bearing_at_first", lambda *args, **kwargs: {})


@pytest.fixture(autouse=True)
def switches_as_the_tests_expect(monkeypatch):
    """config.toml says how the running pilot is set. These tests were written with whole pages off and places changing
    from the first episode; a test that wants otherwise sets it itself."""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
    import config
    pinned, real = {"turn_writing": {"on": False}, "place_meeting": {"from_episode": 1}}, config._merged_section
    monkeypatch.setattr(config, "_merged_section", lambda name: {**real(name), **pinned.get(name, {})})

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

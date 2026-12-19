"""Synthetic tests for tools/venus_cd_reader.py. Nothing here reads Controlled Drift."""
import os
import subprocess
import sys
from pathlib import Path

TOOLS = str(Path(__file__).resolve().parent.parent / "tools")

# Print one arrow the way the reader prints JSON, on a console that defaults to cp1252.
PRINT_ARROW = (
    "import json, sys, venus_cd_reader as r\n"
    "{setup}"
    "json.dump({{'name': 'a \\u2192 b'}}, sys.stdout, ensure_ascii=False)\n"
)


def run_piped(setup):
    # No -I: it would also ignore PYTHONIOENCODING, which is what makes the pipe cp1252. Running in
    # the tools folder (a folder of this project's own code) is what lets `-c` import the reader.
    env = dict(os.environ, PYTHONIOENCODING="cp1252")
    return subprocess.run([sys.executable, "-c", PRINT_ARROW.format(setup=setup)],
                          capture_output=True, env=env, cwd=TOOLS)


def test_without_the_fix_a_cp1252_pipe_cannot_write_an_arrow():
    # Control: shows this test setup reproduces the crash the fix is for.
    out = run_piped("")
    assert out.returncode != 0 and b"UnicodeEncodeError" in out.stderr


def test_reader_output_is_utf8_even_when_the_console_is_cp1252():
    out = run_piped("r.use_utf8_output()\n")
    assert out.returncode == 0, out.stderr.decode("utf-8", "replace")[-300:]
    assert out.stdout.decode("utf-8") == '{"name": "a → b"}'

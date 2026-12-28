"""Grammar read by spaCy, which lives in its own Python: cutting a description into lines, and catching a resident who
has been turned into the thing itself.

    grammar = venus_grammar.open()          # None when that Python is not set up on this machine
    grammar.lines("The Dock", text, "place")
    grammar.wrong(answer, ["The Cat", ...])

`[place_meeting] grammar_python` in config.toml (or VENUS_GRAMMAR_PYTHON) says where that Python is. The helper stays
open for the whole night, so spaCy is loaded once.
"""
from __future__ import annotations

import atexit
import json
import os
import queue
import subprocess
import sys
import threading
from pathlib import Path
from typing import Any

import config

ENV = "VENUS_GRAMMAR_PYTHON"
WAIT = 120  # seconds for one answer; the first one waits for spaCy to load


class GrammarFailed(RuntimeError):
    """The helper stopped, went quiet, or could not read what it was given."""


_held: dict[str, "Grammar"] = {}


class Grammar:
    def __init__(self, python: Path) -> None:
        self.helper = subprocess.Popen([str(python), "-W", "ignore", str(Path(__file__).resolve()), "--serve"], text=True, encoding="utf-8",
                                       stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        self.said: queue.Queue[str] = queue.Queue()
        threading.Thread(target=self._listen, daemon=True).start()
        atexit.register(self.close)

    def _listen(self) -> None:
        for line in self.helper.stdout:
            self.said.put(line)
        self.said.put("")  # it has stopped

    def close(self) -> None:
        if self.helper.poll() is None:
            self.helper.kill()
            self.helper.wait(timeout=10)

    def _ask(self, **asked: Any) -> Any:
        try:
            self.helper.stdin.write(json.dumps(asked) + "\n")
            self.helper.stdin.flush()
            said = self.said.get(timeout=WAIT)
        except (OSError, ValueError, queue.Empty) as exc:
            self.close()  # a late answer must not be taken for the next one
            raise GrammarFailed(f"the grammar helper gave no answer ({type(exc).__name__})") from exc
        if not said:
            raise GrammarFailed("the grammar helper stopped; is spaCy with en_core_web_trf installed where [place_meeting] grammar_python points?")
        reply = json.loads(said)
        if "error" in reply:
            raise GrammarFailed(f"the grammar helper could not read this: {reply['error']}")
        return reply["said"]

    def lines(self, entity: str, text: str, kind: str) -> list[str]:
        """One line for each thing said. Raises ValueError if any word of the description would be lost."""
        lines, lost = self._ask(do="lines", entity=entity, text=text, kind=kind)
        if lost:
            raise ValueError(f"{entity}: cutting this description would lose {lost}")
        return lines

    def wrong(self, answer: dict[str, str], residents: list[str]) -> list[str]:
        """What is amiss with one transformed line. `residents` are everyone's names, as the seed gives them."""
        return self._ask(do="wrong", answer=answer, residents=[name.split()[-1].lower() for name in residents])


def python() -> Path | None:
    said = os.environ.get(ENV) or config.place_meeting_settings()["grammar_python"]
    path = config.REPO / said if said else None
    return path if path and path.exists() else None


def open() -> Grammar | None:  # noqa: A001
    where = python()
    if where is None:
        return None
    held = _held.get(str(where))
    if held is None or held.helper.poll() is not None:
        try:
            held = _held[str(where)] = Grammar(where)
        except OSError:
            return None
    return held


def _serve() -> None:
    import venus_lines
    import venus_resident_check
    for asked in map(json.loads, sys.stdin):
        try:
            if asked["do"] == "lines":
                rows, lost = venus_lines.Reader(asked["entity"], asked["text"], asked["kind"]).rows()
                said = [[row["line"] for row in rows if row["line"]], lost]
            else:
                said = venus_resident_check.wrong(asked["answer"], set(asked["residents"]))
            reply = {"said": said}
        except Exception as exc:  # the night goes on; the caller decides what to do without it
            reply = {"error": f"{type(exc).__name__}: {exc}"}
        print(json.dumps(reply), flush=True)


if __name__ == "__main__" and "--serve" in sys.argv:
    _serve()

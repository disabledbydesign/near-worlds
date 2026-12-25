"""Where a night's Gemma time went: how long each kind of call spent reading what it was given, and how long writing.

    python tools/venus_call_times.py <a night's calls folder, or the folder a story was told in>

Reads the calls a pilot night keeps (tools/venus_currents.py, keep_calls_in), or the replies the Storyteller keeps. Sends nothing and changes nothing.
Gemma keeps the opening of its last call in mind, so only what is new to it has to be read: that is "read afresh".
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

REPORT = "CALL-TIMES.md"
NOT_CREATURES = ("narrator", "chronicler", "continuity_check", "diviner", "currents")


def kind(label: str) -> str:
    """One name for the same call made for each creature and in each round."""
    first, dot, rest = label.partition(".")
    label = f"(creature).{rest}" if dot and first not in NOT_CREATURES else label
    return re.sub(r"(?<!step)\d+", "#", label)   # which step of a turn it was is a kind of call, not a count (venus_steps.py)


def _calls(folder: Path) -> list[tuple[str, dict]]:
    """Each call's name and reply. The Storyteller keeps a call's replies in one file, a retry included, and its kind in another."""
    read = lambda path: json.loads(path.read_text(encoding="utf-8"))
    if told := sorted(folder.glob("*-reply.json")):
        return [(read(path.with_name(path.name.replace("-reply.json", "-material.json")))["kind"], reply) for path in told for reply in read(path)]
    return [(kind(call["label"]), call["reply"]) for call in map(read, sorted(folder.glob("*.json"))) if "reply" in call]


def rows(folder: Path) -> list[dict]:
    kinds: dict[str, dict] = {}
    for name, r in _calls(folder):
        k = kinds.setdefault(name, dict.fromkeys(("calls", "read", "afresh", "wrote", "reading", "writing", "all"), 0))
        count = lambda name: r.get(name) or 0
        k["calls"] += 1
        k["read"] += count("prompt_eval_count")
        k["afresh"] += count("prompt_eval_count") - count("prompt_eval_cached_count")
        k["wrote"] += count("eval_count")
        k["reading"] += count("prompt_eval_duration") / 1e9
        k["writing"] += count("eval_duration") / 1e9
        k["all"] += count("total_duration") / 1e9
    return sorted(({"kind": name, **k} for name, k in kinds.items()), key=lambda k: -k["all"])


def report(folder: Path) -> str:
    """"" when no calls were kept."""
    if not (found := rows(folder)):
        return ""
    whole = {k: sum(r[k] for r in found) for k in ("calls", "reading", "writing", "all")}
    lines = [f"Gemma: {whole['calls']} calls, {whole['all'] / 60:.0f} minutes: {whole['reading'] / 60:.0f} reading and {whole['writing'] / 60:.0f} writing.",
             "Each row is one kind of call. Tokens are for one call, on average.",
             "| Kind of call | Calls | Minutes | Reading | Writing | Tokens read | Read afresh | Written |\n|---|---|---|---|---|---|---|---|\n"
             + "\n".join(f"| {r['kind']} | {r['calls']} | {r['all'] / 60:.1f} | {r['reading'] / 60:.1f} | {r['writing'] / 60:.1f} | "
                         f"{r['read'] // r['calls']} | {r['afresh'] // r['calls']} | {r['wrote'] // r['calls']} |" for r in found)]
    return "# Where the time went\n\n" + "\n\n".join(lines) + "\n"


if __name__ == "__main__":
    print(report(Path(sys.argv[1])) or "No calls were kept there.")

"""Plain-fact checks for edits that target items of a numbered list by number.

Every Chronicler field that revises, removes or fades numbered items (resident sheet
lists, known places, arcs, world entries, mysteries, themes) checks its target numbers
here, so a failed reply is told which number was wrong, how many numbered items exist
and which numbers are valid. The messages go back to the model in the retry and into
the failure dossier; they state facts and give no style direction.
"""
from __future__ import annotations

import json
from typing import Any

# Appended items, staged or new, are not in the numbered list until the episode applies.
APPENDED_NOTE = " Appended items, including staged appends shown in a preview, have no number."


def valid_numbers(count: int, list_name: str) -> str:
    """One sentence: how many numbered items the list has and which numbers are valid."""
    if count <= 0:
        return f"{list_name} has no numbered items, so no number is valid."
    if count == 1:
        return f"{list_name} has 1 numbered item; the only valid number is 1."
    return f"{list_name} has {count} numbered items; valid numbers are 1-{count}."


def check_targets(where: str, key: str, targets: Any, count: int, used: dict[int, str], *,
                  list_name: str, single: bool = False) -> list[str]:
    """Check one edit's target numbers; record them in ``used`` when all are valid.

    ``where`` names the edit (``form_vocabulary.revise[1]``), ``key`` its field
    (``replace`` or ``index``), ``used`` maps numbers already targeted in this draft
    to the edit that targeted them. ``single`` marks an ``index`` field (one number).
    """
    received = json.dumps(targets, ensure_ascii=False)
    if single:
        targets = [targets]
    elif not isinstance(targets, list) or not targets:
        return [f"{where}: {key} must be a nonempty list of item numbers; received {received}. "
                + valid_numbers(count, list_name)]
    errors: list[str] = []
    seen: set[int] = set()
    for number in targets:
        shown = json.dumps(number, ensure_ascii=False)
        if type(number) is not int:
            errors.append(f"{where}: {key} {'is' if single else 'contains'} {shown}, which is not a whole number. "
                          + valid_numbers(count, list_name))
        elif not 1 <= number <= count:
            errors.append(f"{where}: {key} {'is' if single else 'contains'} {number}, which is not a numbered item. "
                          + valid_numbers(count, list_name) + APPENDED_NOTE)
        elif number in seen:
            errors.append(f"{where}: {key} lists {number} more than once.")
        elif number in used:
            errors.append(f"{where}: {key} {'is' if single else 'contains'} {number}, which {used[number]} "
                          "in this draft already targets. Each numbered item can be the target of one edit per draft.")
        if type(number) is int:
            seen.add(number)
    if not errors:
        for number in targets:
            used[number] = where
    return errors

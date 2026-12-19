"""Plain-fact checks for edits that target items of a numbered list by number.

Every Chronicler field that revises, removes or fades numbered items (resident sheet
lists, known places, arcs, world entries, mysteries, themes) checks its target numbers
here, so a failed reply is told which number was wrong, how many numbered items exist
and which numbers are valid. The messages go back to the model in the retry and into
the failure dossier; they state facts and give no style direction.
"""
from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

# Appended items, staged or new, are not in the numbered list until the episode applies.
APPENDED_NOTE = " Appended items, including staged appends shown in a preview, have no number."

QUOTE_LENGTH = 60
# The item key quoted to identify a reply item, in order of preference.
_QUOTE_KEYS = ("id", "who", "text", "question", "place", "description", "name", "proposal")
_EXPERIENCE_KEYS = ("experiences", "experiences_append")


def ordinal(n: int) -> str:
    if 10 <= n % 100 <= 20:
        return f"{n}th"
    return f"{n}" + {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")


def quote(text: str, length: int = QUOTE_LENGTH) -> str:
    """A short double-quoted excerpt: the first ``length`` characters, whitespace collapsed."""
    flat = " ".join(str(text).split())
    if len(flat) <= length:
        return f'"{flat}"'
    cut = flat[:length + 1].rsplit(" ", 1)[0] if " " in flat[length // 2:length + 1] else flat[:length]
    return f'"{cut.rstrip(" ,;:")}..."'


def item_quote(item: Any) -> str:
    """The item's own identifying text: its id, or a quote of its text (or first experience)."""
    if not isinstance(item, dict):
        return ""
    for key in _QUOTE_KEYS:
        value = item.get(key)
        if isinstance(value, str) and value.strip():
            return f"{key} {value!r}" if key in ("id", "who") else f"{key} {quote(value)}"
    for key in _EXPERIENCE_KEYS:
        experiences = item.get(key)
        for exp in experiences if isinstance(experiences, list) else []:
            if isinstance(exp, dict) and isinstance(exp.get("experience"), str) and exp["experience"].strip():
                return f"experience {quote(exp['experience'])}"
    return ""


def reply_item(field: str, pos: int, item: Any) -> str:
    """Name one item of a reply list by its place among the items sent and its own text.

    ``world_entries.append, the 7th item you sent (text "A heavy, rhythmic...")``. The
    position counts this field's items in the draft (staged changes, then this reply), so
    it is written as an ordinal with a quote and cannot be read as a numbered entry.
    """
    shown = item_quote(item)
    return f"{field}, the {ordinal(pos)} item you sent" + (f" ({shown})" if shown else "")


def uncitable_episode(where: str, episode_id: Any, citable: Any, *, lookup: bool = True) -> str:
    """An experience cites an episode ID the call did not supply."""
    message = (f"{where}: experiences cite episode {episode_id!r}, which is not an episode ID this call can cite; "
               f"citable episode IDs: {sorted(citable)}.")
    if lookup:
        message += " An earlier episode becomes citable once it is requested in lookup_episodes and supplied."
    return message


def normalize_text(text: Any) -> str:
    return " ".join(str(text or "").split()).casefold()


def duplicate_errors(where: str, text: Any, targets: Any, current_texts: list[str], *, list_name: str) -> list[str]:
    """A revise whose text equals an active numbered item it does not replace, or an append
    (``targets`` None) whose text equals any active numbered item.

    Compared after collapsing whitespace and ignoring case; ``targets`` is the revise's
    ``replace`` list (already valid), ``current_texts`` the numbered items' texts in order.
    """
    if not isinstance(text, str) or not text.strip() or not (targets is None or isinstance(targets, list)):
        return []
    own = normalize_text(text)
    errors = []
    for number, existing in enumerate(current_texts, 1):
        if normalize_text(existing) != own:
            continue
        if targets is None:
            errors.append(f"{where}: text is the same as item {number} of {_bare(list_name)} ({quote(existing)}). "
                          f"An append may not repeat an active item; to change item {number}, revise it with "
                          f"{number} in replace instead.")
        elif number not in targets:
            errors.append(f"{where}: text is the same as item {number} of {_bare(list_name)} "
                          f"({quote(existing)}), which replace {json.dumps(targets)} does not include. A revise's text "
                          f"may not repeat an active item it does not replace; to revise item {number}, put {number} in replace.")
    return errors


def append_duplicate_errors(field: str, ops: Any, current_texts: list[str], *, list_name: str,
                            op_names: dict[str, str] | None = None, text_key: str = "text") -> list[str]:
    """Appends in one draft that repeat text already there (G6 test 4: the Deep hum written twice).

    An append may not repeat an active numbered item, an earlier append in the same draft,
    or the text of a revise in the same draft. Compared as in ``duplicate_errors``.
    ``ops`` holds ``append`` and ``revise`` lists; ``op_names`` gives the names the reply
    itself uses in labels (``ways_append``, ``ways_revise``).
    """
    if not isinstance(ops, dict):
        return []
    names = op_names or {}

    def texts(operation: str) -> list[tuple[str, str]]:
        items = ops.get(operation)
        out = []
        for pos, item in enumerate(items if isinstance(items, list) else [], 1):
            if isinstance(item, dict) and isinstance(item.get(text_key), str) and item[text_key].strip():
                out.append((reply_item(f"{field}.{names.get(operation, operation)}", pos, item), item[text_key]))
        return out

    revises = [(label, normalize_text(text)) for label, text in texts("revise")]
    errors: list[str] = []
    earlier: list[tuple[str, str]] = []
    for where, text in texts("append"):
        errors.extend(duplicate_errors(where, text, None, current_texts, list_name=list_name))
        own = normalize_text(text)
        for other, other_text in earlier:
            if other_text == own:
                errors.append(f"{where}: text is the same as {other}. An append may not repeat another append "
                              "in this draft; send the entry once.")
        for other, other_text in revises:
            if other_text == own:
                errors.append(f"{where}: text is the same as {other}. An append may not repeat a revise in this "
                              "draft; the revise already gives the existing entry this text, so leave the append out.")
        earlier.append((where, own))
    return errors


def _bare(list_name: str) -> str:
    """``The numbered `x` list`` -> ``the numbered `x` list``."""
    return list_name[:1].lower() + list_name[1:] if list_name.startswith("The ") else list_name


def valid_numbers(count: int, list_name: str) -> str:
    """One sentence: how many numbered items the list has and which numbers are valid."""
    if count <= 0:
        return f"{list_name} has no numbered items, so no number is valid."
    if count == 1:
        return f"{list_name} has 1 numbered item; the only valid number is 1."
    return f"{list_name} has {count} numbered items; valid numbers are 1-{count}."


def check_targets(where: str, key: str, targets: Any, count: int, used: dict[int, str], *,
                  list_name: str, single: bool = False,
                  out_of_range: Callable[[str], str] = str) -> list[str]:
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
            errors.append(out_of_range(f"{where}: {key} {'is' if single else 'contains'} {number}, which is not a numbered item. "
                                       + valid_numbers(count, list_name) + APPENDED_NOTE))
        elif number in seen:
            errors.append(f"{where}: {key} lists {number} more than once.")
        elif number in used:
            errors.append(f"{where}: {key} {'is' if single else 'contains'} {number}, which is already targeted by "
                          f"{used[number]}. Each numbered item can be the target of one edit per draft.")
        if type(number) is int:
            seen.add(number)
    if not errors:
        for number in targets:
            used[number] = where
    return errors

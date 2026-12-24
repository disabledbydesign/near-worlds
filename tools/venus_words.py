"""Words that colour a moment and wear out: lifted out of a line wherever that leaves the sentence whole.

The Storyteller uses this to keep a returning word where it does the most. The Narrator uses it so that one evening's
worn words don't go round: from the Diviner to the Narrator, to a creature, into what it carries, and into the next evening.
Only words go; none are added. The words are listed in prompts/returning-words.toml.
"""
from __future__ import annotations

import re
import tomllib
from collections import Counter
from pathlib import Path
from typing import Any

# What may not follow a lifted word: a joining word, or the start of another thing ("steady myself", "heavy, my paws cold").
NOT_NAMED = (r"(?!(?:and|or|as|with|of|against|in|on|to|than|for|at|by|from|but|like|into|over|under|through|enough|between|"
             r"is|was|are|were|a|an|the|my|their|its|his|her|our|your|I|we|they|it|he|she|you|\w+sel(?:f|ves))\b)")
BEFORE_NAMED = r"\b(?:a|an|the|that|this|these|those|its|my|their|her|his|our|your|of|with|in|into|and|or|by|from|as|same)"

# A likeness or a manner can hang on its describing word: "like a steady current", "in a rhythmic response". So can a
# question, which sets one thing against another ("a steady light, or a fleeing glint?"). Those keep theirs.
KEEPS_ITS_WORD = r"\b(?:like|as|in) (?:a|an) (?:\w+,? )?"
HELD = "\x02"


def lighter(text: str, describes: str) -> str | None:
    """The text with one describing word lifted out wherever that leaves the sentence whole, or None where it never does.
    Only words go: a silent, heavy landing -> a silent landing; limbs heavy and warm -> limbs warm."""
    forms = {describes, describes + "ly", describes + "ally", describes.removesuffix("y") + "ily"}
    needed = re.compile(rf"({KEEPS_ITS_WORD})({'|'.join(sorted(forms, key=len, reverse=True))})\b", re.I)
    sentences = re.split(r"(?<=[.!?])(\s+)", text)
    held = lambda x: re.sub(r"\b(" + "|".join(sorted(forms, key=len, reverse=True)) + r")\b", lambda m: HELD + m[1][::-1] + HELD, x, flags=re.I)
    text_held = "".join(held(x) if x.rstrip("\"”’").endswith("?") else needed.sub(lambda m: m[1] + HELD + m[2][::-1] + HELD, x) for x in sentences)
    out = text_held
    for word in sorted({w for w in re.findall(r"[A-Za-z]{4,}", text_held) if w.lower() in forms}, key=len, reverse=True):
        w, start = re.escape(word), r"(?:^|(?<=[.!?] )|(?<=[.!?][\"”’] ))"
        if word.lower().endswith("ly"):
            out = re.sub(rf"(?<=\w)(?<!\bas) {w}(?= (?!as\b)\w|[.,;!?])", "", out)   # not "as heavily as it is"
            continue
        out = re.sub(rf", {w} as [^,.;:!?—]+(?=[,.;:!?—])", "", out)            # ", heavy as a passing cloud"
        out = re.sub(rf"\b{w} and {NOT_NAMED}(?=\w)", "", out)                              # "limbs heavy and warm"
        out = re.sub(rf", {w}(?=, \w+ \w)", "", out)                             # "a dark, heavy, soft shape"
        out = re.sub(rf"(?<=\w), {w} {NOT_NAMED}(?=\w)", " ", out)                          # "a silent, heavy landing"
        out = re.sub(rf"({BEFORE_NAMED}) {w}, {NOT_NAMED}(?=\w)", r"\1 ", out, flags=re.I)                           # "a heavy, unseen thing"
        out = re.sub(rf"(?<=\w) and {w}(?=[,.;:!?—]| (?!(?:\w+sel(?:f|ves)|a|an|the|my|their|its|his|her|our|your)\b))", "", out)                  # "slow and heavy"
        out = re.sub(rf"({BEFORE_NAMED}) {w} {NOT_NAMED}(?=\w)", r"\1 ", out, flags=re.I)   # "a heavy landing"
        out = re.sub(rf"{start}{w} {NOT_NAMED}(?=\w)", "", out)                   # "Heavy rain falls."
    out = re.sub(HELD + "([^" + HELD + "]*)" + HELD, lambda m: m[1][::-1], out)
    if out == text:
        return None
    article = lambda m: m[1][0] + ("n" if re.match(r"(?!uni(?!n|m)|us[eu]|eu|one\b)[aeiou]", m[2], re.I) else "") + " " + m[2]
    out = re.sub(r"\b(an?|An?) (\w+)", article, out)
    out = re.sub(r"(^|(?<!\.)[.!?][\"”’]? +)([a-z])", lambda m: m[1] + m[2].upper(), out) if text[:1].isupper() else out
    return re.sub(r" {2,}", " ", out).strip()


RETURNING_WORDS = Path(__file__).resolve().parents[1] / "prompts" / "returning-words.toml"


def lifting() -> bool:
    return tomllib.loads(RETURNING_WORDS.read_text(encoding="utf-8"))["lift"]


def returning_words() -> list[str]:
    return tomllib.loads(RETURNING_WORDS.read_text(encoding="utf-8"))["words"]


class Resting:
    """One evening's worn words. Each may colour `most` lines; after that it rests, and later lines do without it where
    they can. A creature's own words never pass through here."""

    def __init__(self, most: int = 2, lift: bool = True):
        self.lift = lift
        self.words, self.most, self.used, self.lifted = returning_words(), most, Counter(), []

    def line(self, text: Any) -> Any:
        if not self.lift or not isinstance(text, str):
            return text
        before = text
        for word in self.words:
            if not re.search(rf"\b{word}\b", text, re.I):
                continue
            if self.used[word] >= self.most and (without := lighter(text, word)):
                text = without
            else:
                self.used[word] += 1
        if text != before:
            self.lifted.append({"was": before, "now": text})
        return text

    def fields(self, item: Any, *keys: str) -> Any:
        """The same item with these fields rested."""
        return {**item, **{k: self.line(item[k]) for k in keys if k in item}} if isinstance(item, dict) else item

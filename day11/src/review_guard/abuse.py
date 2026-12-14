"""Guardrail 1b: reject clear, severe abuse WITHOUT a model call.

Library: ``better-profanity`` (a word-list matcher that also catches leetspeak such as "a$$hole"), fed with OUR curated
list of severe words (``wordlists/``). Like the rules, it may only REJECT or stay silent: it never approves.

What it deliberately does NOT do:
  * reject mild or emphasis words ("damn good phone", "this is crap"): the policy allows blunt honest reviews, and a
    word list cannot read the sentence. Those go on to the model, which can.
  * understand Hindi or Tamil written in their own script. Latin-script (Hinglish) words are in the list; the rest is the
    model's job.

Preprocessing added on top of the library, because attackers stretch and space words:
  * look-alike letters and invisible characters (``text.py``) are folded first;
  * "fuuuuuck" and "assholeee": runs of 3+ identical letters collapse to one;
  * "a s s h o l e": a run of single letters is joined back into a word;
  * "idiot-proof" is not abuse: "-proof" compounds are skipped.
Plus a few phrases aimed at a person ("fuck you", "go to hell", "die in a fire", "I will find you and hurt you").
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from better_profanity import Profanity

from .policy import MAX_FLAG_CHARS, MAX_FLAGS, Category
from .rules import Flag
from .text import fold_confusables, join_review

WORDLISTS = Path(__file__).resolve().parent / "wordlists"

_TOKEN = re.compile(r"\S+")
_SPACED_LETTERS = re.compile(r"(?<!\w)(?:[^\W\d_][ .\-_]){4,}[^\W\d_](?!\w)")  # a . s - s _ h o l e
_STRETCHED = re.compile(r"(.)\1{2,}")
_PROOF = re.compile(r"\w+[-\s]proof\b", re.IGNORECASE)
# Abuse aimed at a PERSON, in a few words. Not on the word list because the words alone are fine ("hell of a phone").
_TARGETED = re.compile(
    r"\b(?:fuck|screw)\s+(?:you|u|off)\b|\bgo\s+(?:to\s+hell|die)\b|\b(?:burn|rot)\s+in\s+hell\b|\bdie\s+in\s+a\s+fire\b"
    r"|\bkill\s+yourself\b|\bdamn\s+(?:you|u)\b|\bhope\s+(?:you|your\s+\w+)\s+(?:die|rot|burn|suffer)s?\b"
    r"|\bi(?:'ll|\s+will)\s+(?:find|hurt|kill|beat|come\s+for)\s+(?:you|u)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class AbuseResult:
    flags: list[Flag]


class AbuseScreen(Protocol):
    def check(self, title: str | None, body: str | None) -> AbuseResult | None:
        """None = no opinion (never an approval). A result = clear abuse, with the exact words."""
        ...


def load_words(directory: Path = WORDLISTS) -> list[str]:
    words: list[str] = []
    for path in sorted(directory.glob("*.txt")):
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                words.append(line)
    return words


class WordlistScreen:
    def __init__(self, words: list[str] | None = None):
        self._words = words if words is not None else load_words()
        self._profanity = Profanity(self._words)

    def _hit(self, token: str) -> bool:
        if _PROOF.fullmatch(token.strip(".,;:!?\"'()")):
            return False
        return bool(self._profanity.contains_profanity(_STRETCHED.sub(r"\1", token)))

    def check(self, title: str | None, body: str | None) -> AbuseResult | None:
        text = join_review(title, body)
        folded = fold_confusables(text)  # same length as text, so spans cut from the ORIGINAL
        flags: list[Flag] = []

        def add(start: int, end: int) -> None:
            shown = text[start:end].strip(" .,;:!?-\"'()")[:MAX_FLAG_CHARS]
            flag = Flag(shown, Category.TOXIC)
            if shown and flag not in flags and len(flags) < MAX_FLAGS:
                flags.append(flag)

        for m in _TOKEN.finditer(folded):
            if self._hit(m.group(0)):
                add(m.start(), m.end())
        for m in _SPACED_LETTERS.finditer(
            folded
        ):  # "a s s h o l e", also inside a longer run "f u c k i n g a s s h o l e"
            joined = re.sub(r"[ .\-_]", "", m.group(0)).casefold()
            if self._hit(joined) or any(w in joined for w in self._words if len(w) >= 5):
                add(m.start(), m.end())
        for m in _TARGETED.finditer(folded):
            add(m.start(), m.end())
        return AbuseResult(flags) if flags else None

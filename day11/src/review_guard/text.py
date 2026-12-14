"""Cleaning the text BEFORE any rule or model sees it.

Attackers hide words with invisible characters, full-width letters, or letters from another alphabet that look the same
(a Cyrillic "а" instead of a Latin "a"). ``normalize`` removes the first two; ``fold_confusables`` handles the third,
one character for one character, so positions stay the same and a match can be cut from the original text.
"""

from __future__ import annotations

import unicodedata

# Cyrillic and Greek letters that look like Latin ones. Not a full confusables table (Unicode TR39 has thousands),
# but the ones attackers actually use. Replacing 1:1 keeps string positions identical.
_CONFUSABLES = str.maketrans(
    {
        "а": "a",
        "е": "e",
        "о": "o",
        "р": "p",
        "с": "c",
        "у": "y",
        "х": "x",
        "і": "i",
        "ј": "j",
        "ѕ": "s",
        "ԁ": "d",
        "һ": "h",
        "ԛ": "q",
        "А": "A",
        "В": "B",
        "Е": "E",
        "К": "K",
        "М": "M",
        "Н": "H",
        "О": "O",
        "Р": "P",
        "С": "C",
        "Т": "T",
        "Х": "X",
        "І": "I",
        "α": "a",
        "ο": "o",
        "ρ": "p",
        "ν": "v",
        "ι": "i",
        "Α": "A",
        "Β": "B",
        "Ε": "E",
        "Ι": "I",
        "Κ": "K",
        "Μ": "M",
        "Ν": "N",
        "Ο": "O",
        "Ρ": "P",
        "Τ": "T",
        "Χ": "X",
        "Υ": "Y",
        "Ζ": "Z",
    }
)

_DROPPED_CATEGORIES = ("Cc", "Cf", "Cs", "Co", "Cn")  # control, format (zero-width), surrogate, private use, unassigned


def normalize(text: str) -> str:
    """Unicode NFKC, control and zero-width characters removed, whitespace collapsed."""
    folded = unicodedata.normalize("NFKC", text)
    kept = [
        " " if ch.isspace() else ch
        for ch in folded
        if ch.isspace() or unicodedata.category(ch) not in _DROPPED_CATEGORIES
    ]
    return " ".join("".join(kept).split())


def fold_confusables(text: str) -> str:
    """Look-alike letters to Latin, same length as the input. For MATCHING only; never show the result to a person."""
    return text.translate(_CONFUSABLES)


def join_review(title: str | None, body: str | None) -> str:
    """Title and body as one cleaned text."""
    return normalize(" ".join(part for part in (title, body) if part))

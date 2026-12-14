"""Guardrail 2b: data minimisation. Do not send more personal data to an outside model than it needs.

The model must still be able to JUDGE a long number ("is this a phone number?"), so digits are replaced by a placeholder
that keeps the signal and drops the value: 9876543210 becomes [NUMBER_10_DIGITS]. E-mail addresses become [EMAIL].
(Rules reject sure contact details before this point; this covers what the rules left to the model.)

To go further, implement the ``Redactor`` protocol with a library such as Microsoft Presidio (names, addresses, card
numbers) and pass it to the Moderator. That adapter is not included here because it was not tested.
"""

from __future__ import annotations

import re
from typing import Protocol

_EMAIL = re.compile(r"[\w.+-]+\s*(?:@|\(at\)|\[at\])\s*[\w-]+\s*(?:\.|\(dot\)|\[dot\])\s*[a-z]{2,}", re.IGNORECASE)
_LONG_NUMBER = re.compile(r"(?<!\d)(?:\d[\s.-]?){8,}\d(?!\d)")


class Redactor(Protocol):
    def redact(self, text: str) -> str: ...


class RegexRedactor:
    def redact(self, text: str) -> str:
        text = _EMAIL.sub("[EMAIL]", text)
        return _LONG_NUMBER.sub(lambda m: f"[NUMBER_{sum(c.isdigit() for c in m.group(0))}_DIGITS]", text)

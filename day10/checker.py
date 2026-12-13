"""A SIMPLIFIED review checker: rules first, then a stand-in "model", and a person when unsure.

This is a teaching sketch, not the checker running on my site. The real rules and the real prompt are not published
(a published rule list is a list of ways to get past it). Day 11 explains why the order below is the important part.
"""
from __future__ import annotations

import re

APPROVE, REJECT, ESCALATE = "APPROVE", "REJECT", "ESCALATE"

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[a-z]{2,}", re.IGNORECASE)
_PHONE = re.compile(r"(?<!\d)(?:\d[\s-]?){10}(?!\d)")
_LINK = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)


def rules(text: str) -> tuple[str, str] | None:
    """Free and instant. A rule can REJECT. A rule never APPROVES: with no match it stays silent and the model decides."""
    if _EMAIL.search(text) or _PHONE.search(text):
        return REJECT, "PII"
    if _LINK.search(text):
        return REJECT, "PROMO"
    return None


def toy_model(rating: int, text: str) -> str:
    """Stands in for the AI model. It must answer APPROVE, REJECT or ESCALATE; anything else is a broken answer."""
    lowered = text.lower()
    if any(word in lowered for word in ("idiot", "stupid", "scam")):
        return REJECT
    if len(text.split()) < 3:
        return ESCALATE   # not enough to judge: a person should look
    return APPROVE


def check(rating: int, text: str, model=toy_model) -> tuple[str, str | None]:
    by_rules = rules(text)
    if by_rules is not None:
        return by_rules
    try:
        answer = model(rating, text)
    except Exception:
        return ESCALATE, "MODEL_ERROR"   # fail towards a person, never towards "approved"
    if answer not in (APPROVE, REJECT, ESCALATE):
        return ESCALATE, "INVALID_OUTPUT"
    return answer, None if answer == APPROVE else "MODEL"

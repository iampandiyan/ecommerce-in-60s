"""The policy in one place: what the three verdicts mean and which categories exist.

APPROVE   the review goes public.
REJECT    a clear violation; the author is told which words and can edit and resend.
ESCALATE  doubtful; a human decides. This is also what every failure turns into ("fail closed").
"""

from __future__ import annotations

from enum import StrEnum


class Verdict(StrEnum):
    APPROVE = "APPROVE"
    REJECT = "REJECT"
    ESCALATE = "ESCALATE"


class Category(StrEnum):
    SAFE = "SAFE"
    TOXIC = "TOXIC"
    PII = "PII"
    PROMO = "PROMO"
    OFF_TOPIC = "OFF_TOPIC"
    DELIVERY_ONLY = "DELIVERY_ONLY"
    UNCLEAR = "UNCLEAR"


# only these can make a REJECT; the others are for a person to settle
VIOLATIONS = frozenset({Category.TOXIC, Category.PII, Category.PROMO, Category.OFF_TOPIC})

# reasons that are not model categories: why the pipeline escalated by itself
INVALID_OUTPUT = "INVALID_MODEL_OUTPUT"
MODEL_REFUSED_INPUT = "MODEL_REFUSED_INPUT"
VERDICT_MISMATCH = "VERDICT_MISMATCH"
INJECTION_SUSPECTED = "INJECTION_SUSPECTED"
SECOND_CHECK_DISAGREED = "SECOND_CHECK_DISAGREED"
TEXT_TOO_LONG = "TEXT_TOO_LONG"
NO_TEXT = "NO_TEXT"

MAX_FLAGS = 8
MAX_FLAG_CHARS = 80

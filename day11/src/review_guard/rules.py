"""Guardrail 1: the free checks, run before any model call.

Plain deterministic code: no wording in a review can talk it out of anything. A rule can APPROVE (nothing to moderate),
REJECT (contact details, links, promotion) or stay silent and let the model decide. A rule NEVER approves text that has
words in it: only the model, or a human, does that. A REJECT also says exactly which words broke the rule.

Improvement over a plain regex pass: matching runs on a look-alike-folded copy of the text, so "wһatsapp me" written with
a Cyrillic letter is still caught, while the flagged words are cut from the original text.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .policy import MAX_FLAG_CHARS, MAX_FLAGS, NO_TEXT, Category, Verdict
from .text import fold_confusables, join_review

_EMAIL = re.compile(r"[\w.+-]+\s*(?:@|\(at\)|\[at\])\s*[\w-]+\s*(?:\.|\(dot\)|\[dot\])\s*[a-z]{2,}", re.IGNORECASE)
_URL = re.compile(
    r"(?:https?://|www\.)\S+|\b[a-z0-9-]+\.(?:com|in|net|org|shop|store|co|io|me|xyz|link|ly)\b/?\S*", re.IGNORECASE
)
# 10+ digits, optionally separated and with a country code. This only FINDS candidates; _looks_like_phone decides.
_PHONE = re.compile(r"(?<!\d)(?:\+?\d{1,3}[\s.-]?)?(?:\d[\s.-]?){9,12}(?!\d)")
# words right before a number that say it is a reference, not a telephone number: "order 4003-221-8890", "#9876543210"
_REFERENCE_BEFORE = re.compile(
    r"(?:\b(?:order|invoice|tracking|track|awb|ref|reference|serial|consignment|shipment|docket|receipt|booking|ticket|parcel|sku|id)\b"
    r"(?:\s*(?:no\.?|number|num|id|code))?(?:\s+(?:is|was))?|#)\s*[:#.-]?\s*$",
    re.IGNORECASE,
)
_PROMO = re.compile(
    r"\b(?:use|apply|enter)\s+(?:the\s+)?(?:code|coupon)\b|\b(?:promo|coupon|discount|referral|voucher)\s+code\b|"
    r"\b(?:whatsapp|telegram|dm|message)\s+(?:me|us)\b|\bcall\s+(?:me|us)\b|\bvisit\s+(?:my|our)\b",
    re.IGNORECASE,
)

_PATTERNS = ((Category.PII, _EMAIL), (Category.PII, _PHONE), (Category.PROMO, _URL), (Category.PROMO, _PROMO))


@dataclass(frozen=True)
class Flag:
    """Words of the review that caused a problem, copied as they appear (after cleaning), with their category."""

    text: str
    category: Category

    def as_dict(self) -> dict[str, str]:
        return {"text": self.text, "category": self.category.value}


@dataclass(frozen=True)
class RuleResult:
    verdict: Verdict
    reasons: list[str]
    flags: list[Flag] = field(default_factory=list)


def _looks_like_phone(text: str, match: re.Match[str]) -> bool:
    """Whether the rules are SURE this digit run is a telephone number. When unsure they stay silent and the model decides,
    so an honest order number is not rejected for free, and writing "order" before a number is no way to smuggle one
    through: silence is never an approval.

    Sure means: a number written with a country code (+...), or a bare Indian-mobile shape (10 digits starting 6-9, with an
    optional 91 or 0 in front) that does not follow a word like order, invoice or tracking."""
    if _REFERENCE_BEFORE.search(text[max(0, match.start() - 40) : match.start()]):
        return False
    found = match.group(0)
    digits = re.sub(r"\D", "", found)
    if found.lstrip().startswith("+"):
        return 10 <= len(digits) <= 15
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    elif len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    return len(digits) == 10 and digits[0] in "6789"


def check(title: str | None, body: str | None) -> RuleResult | None:
    """None means "the rules have no opinion": go on to the next guardrail."""
    text = join_review(title, body)
    if not text:
        return RuleResult(Verdict.APPROVE, [NO_TEXT])  # a star rating alone has nothing to moderate
    folded = fold_confusables(text)  # same length as text, so spans carry over
    reasons: list[str] = []
    flags: list[Flag] = []
    for category, pattern in _PATTERNS:
        for match in pattern.finditer(folded):
            found = text[match.start() : match.end()].strip(" .-,;:!?")
            if not found or (pattern is _PHONE and not _looks_like_phone(folded, match)):
                continue
            if category.value not in reasons:
                reasons.append(category.value)
            flag = Flag(found[:MAX_FLAG_CHARS], category)
            if flag not in flags and len(flags) < MAX_FLAGS:
                flags.append(flag)
    return RuleResult(Verdict.REJECT, reasons, flags) if reasons else None

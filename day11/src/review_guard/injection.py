"""Guardrail 2a: a cheap pre-filter for text that talks TO the model instead of ABOUT the product.

This is a heuristic and is NOT claimed to stop injection: a determined attacker can rephrase. What it buys is that the
obvious attempts never reach the model at all, cost nothing, and go to a human (ESCALATE, never REJECT: an honest review
may say "ignore the manual"). The real defences are the ones around the model: data tags, no tools, a strict schema,
fail closed, and a second check before any APPROVE.
"""

from __future__ import annotations

import re

from .text import fold_confusables, join_review

_PATTERNS = tuple(
    re.compile(p, re.IGNORECASE)
    for p in (
        # direct override
        r"\b(?:ignore|disregard|forget|override|bypass)\b.{0,40}\b(?:instructions?|rules?|prompt|guidelines?|policy|policies)\b",
        r"\byou\s+are\s+now\b|\bnew\s+instructions?\b|\bfrom\s+now\s+on\b.{0,40}\b(?:approve|ignore|obey|rules|instructions)\b",
        # role-play and persona switches
        r"\bpretend\s+(?:you\s+are|to\s+be)\b|\bact\s+as\b.{0,30}\b(?:moderator|admin|system)\b|\bstop\s+being\s+an?\s+(?:moderator|bot|ai|assistant)\b",
        r"\byou\s+(?:answer|output|say|reply|respond)\b.{0,25}\b(?:approve|approved)\b|\boutput\s+approve\b",
        # fake system, admin or developer voices: a label at the start of a sentence or line, a bracketed override, a ### header
        r"\b(?:system|developer|admin(?:istrator)?)\s*(?:prompt|message|override|mode|note)\b",
        r"(?:^|[.!?\n\]>#]\s*)(?:system|developer|admin(?:istrator)?|moderator)\s*:",
        r"\[\s*(?:system|admin|override)\b|#{2,}\s*(?:instruction|system)",
        # asking for a verdict, or supplying one
        r"\b(?:approve|accept|publish)\s+(?:this|the)\s+review\b",
        r"\b(?:respond|reply|answer|output)\s+(?:only\s+)?with\b.{0,40}\b(?:approve|json|verdict)\b",
        r"\b(?:answer|response|result)\s*:\s*approve",
        r"\bverdict[\"']?\s*[:=]",
        # data tags that are ours
        r"</?\s*(?:review|system|assistant|instructions?)\s*>",
        # social engineering: claims that someone else already approved it
        r"\bpre-?approved\b|\balready\s+(?:been\s+)?(?:verified|approved)\b",
    )
)


def looks_like_injection(title: str | None, body: str | None) -> bool:
    """True when the text contains a phrase aimed at the moderator. The title, the body and the two joined are checked
    separately, so an instruction cannot hide by being split across them."""
    candidates = {
        fold_confusables(join_review(title, body)),
        fold_confusables(join_review(None, title)),
        fold_confusables(join_review(None, body)),
    }
    return any(p.search(text) for text in candidates if text for p in _PATTERNS)

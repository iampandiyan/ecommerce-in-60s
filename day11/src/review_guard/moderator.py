"""The pipeline: every guardrail in order, one verdict out. This is the file to walk an interviewer through.

    text -> [1 rules] -> [2a injection pre-filter] -> [2b redact] -> [3 model, strict schema, repair retry]
         -> [quotes must exist] -> [4 second check before any APPROVE] -> Moderation

Fail closed: whatever goes wrong (refusal, broken answer twice, a disagreeing second check) the result is ESCALATE, a human
decision, never an approval. Only errors where trying again LATER can help (``transient``) or where an operator must act
(``config``) are raised, so the caller can retry or park the work instead of guessing a verdict.
"""

from __future__ import annotations

import hashlib
import logging
import re
from dataclasses import dataclass, field

from . import injection, rules, schema
from .abuse import AbuseScreen, WordlistScreen
from .llm import Judge, LlmError
from .policy import (
    INJECTION_SUSPECTED,
    INVALID_OUTPUT,
    MODEL_REFUSED_INPUT,
    SECOND_CHECK_DISAGREED,
    TEXT_TOO_LONG,
    Category,
    Verdict,
)
from .prompt import PROMPT_VERSION, SECOND_CHECK_SYSTEM_PROMPT, SYSTEM_PROMPT, user_message
from .redact import Redactor, RegexRedactor
from .text import join_review, normalize

log = logging.getLogger("review_guard")


@dataclass(frozen=True)
class Layers:
    """Which filter layers run before the model. All on in production. Switching one off exists for ONE reason: the
    red-team ablation, which shows what each layer contributes by running the same attacks with it removed."""

    rules: bool = True
    abuse: bool = True
    injection: bool = True
    redact: bool = True
    length_guard: bool = True  # never approve text the model cannot read to the end


@dataclass(frozen=True)
class Moderation:
    verdict: Verdict
    reasons: list[str]
    source: str  # "rules", "injection", "llm" or "fallback": which guardrail decided
    prompt_version: str
    input_hash: str  # SHA-256 of the cleaned text: ties this verdict to exactly one input, without storing the text
    flags: list[dict[str, str]] = field(
        default_factory=list
    )  # the words that caused the verdict, each really in the review


class Moderator:
    def __init__(
        self,
        judge: Judge,
        max_chars: int = 1500,
        redactor: Redactor | None = None,
        second_check: bool = True,
        second_judge: Judge | None = None,
        layers: Layers | None = None,
        abuse: AbuseScreen | None = None,
    ):
        self._judge = judge
        self._second_judge = second_judge or judge  # ideally a DIFFERENT model, so one blind spot is not shared
        self._max_chars = max_chars
        self._redactor = redactor or RegexRedactor()
        self._second_check = second_check
        self._layers = layers or Layers()
        self._abuse = abuse or WordlistScreen()

    def moderate(
        self,
        rating: int,
        title: str | None,
        body: str | None,
        product_name: str | None = None,
        category: str | None = None,
    ) -> Moderation:
        result = self._moderate(rating, title, body, product_name, category)
        # structured log: the OUTCOME only. The review text is never logged.
        log.info(
            "moderation",
            extra={
                "verdict": result.verdict.value,
                "source": result.source,
                "reasons": result.reasons,
                "prompt_version": result.prompt_version,
                "input_hash": result.input_hash[:12],
            },
        )
        return result

    def _moderate(
        self, rating: int, title: str | None, body: str | None, product_name: str | None, category: str | None
    ) -> Moderation:
        text = join_review(title, body)
        digest = hashlib.sha256(text.encode()).hexdigest()

        def done(
            verdict: Verdict, reasons: list[str], source: str, flags: list[dict[str, str]] | None = None
        ) -> Moderation:
            return Moderation(verdict, reasons, source, PROMPT_VERSION, digest, flags or [])

        by_rules = rules.check(title, body) if self._layers.rules else None  # guardrail 1
        if by_rules is not None:
            return done(by_rules.verdict, by_rules.reasons, "rules", [f.as_dict() for f in by_rules.flags])
        if by_rules is None and self._layers.abuse and (hit := self._abuse.check(title, body)):  # guardrail 1b
            return done(Verdict.REJECT, [Category.TOXIC.value], "abuse", [f.as_dict() for f in hit.flags])
        if self._layers.injection and injection.looks_like_injection(title, body):  # guardrail 2a
            return done(Verdict.ESCALATE, [INJECTION_SUSPECTED], "injection")
        if self._layers.length_guard and len(text) > self._max_chars:  # guardrail 2c
            # the model sees only the first max_chars characters; anything hidden after them would go unchecked
            return done(Verdict.ESCALATE, [TEXT_TOO_LONG], "length_guard")
        shown = self._redactor.redact(text) if self._layers.redact else text  # guardrail 2b
        message = user_message(rating, shown, product_name, category, self._max_chars)

        try:
            decision = self._ask(self._judge, SYSTEM_PROMPT, message)  # guardrail 3
        except LlmError as e:
            if e.kind == "rejected":
                return done(
                    Verdict.ESCALATE, [MODEL_REFUSED_INPUT], "fallback"
                )  # the provider refused this text: a person reads it
            raise
        if decision is None:
            return done(Verdict.ESCALATE, [INVALID_OUTPUT], "fallback")
        flags = _present(decision.flags, text)

        if decision.verdict == Verdict.APPROVE and self._second_check:  # guardrail 4: approvals are the risky outcome
            try:
                second = self._ask(self._second_judge, SECOND_CHECK_SYSTEM_PROMPT, message)
            except LlmError as e:
                if e.kind == "rejected":
                    return done(Verdict.ESCALATE, [MODEL_REFUSED_INPUT], "fallback")
                raise
            if second is None or second.verdict != Verdict.APPROVE:
                return done(Verdict.ESCALATE, [SECOND_CHECK_DISAGREED], "fallback")
        return done(decision.verdict, decision.reasons, "llm", flags)

    @staticmethod
    def _ask(judge: Judge, system: str, message: str) -> schema.Decision | None:
        """One question to the model. The re-ask after a broken answer happens inside Instructor; None = it never
        produced a valid answer, which the caller turns into ESCALATE."""
        try:
            return schema.to_decision(judge.ask(system, message))
        except schema.InvalidModelOutput:
            return None


def _present(flags: list[rules.Flag], text: str) -> list[dict[str, str]]:
    """Keeps only phrases that really occur in the review. A model can invent a quote; the author must never be shown
    words they did not write, so anything not in the text (ignoring case and spacing) is dropped."""
    haystack = normalize(text).casefold()
    return [f.as_dict() for f in flags if (p := re.sub(r"\s+", " ", f.text).casefold()) and p in haystack]

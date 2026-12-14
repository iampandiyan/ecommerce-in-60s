"""Guardrail 3a: the model's answer must be exactly this shape, and cannot contradict itself into an approval.

Two layers. (1) This Pydantic class is the ``response_model`` of the Instructor call: Instructor sends its JSON schema to
the provider (structured output) and re-asks the model, with the validation error, when the answer does not fit.
(2) After that, ``to_decision`` applies OUR safety rules to the combination of verdict and categories. The provider's
guarantee is not ours: a refusal, a cut-off answer or a contradiction still has to end in ESCALATE, never an approval.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .policy import MAX_FLAG_CHARS, MAX_FLAGS, VERDICT_MISMATCH, VIOLATIONS, Category, Verdict
from .rules import Flag


class InvalidModelOutput(ValueError):
    """The model never produced a valid answer (after Instructor's re-asks)."""


class FlaggedPhrase(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str
    category: Category


class ModerationAnswer(BaseModel):
    """What the model must return. ``extra="forbid"``: an unexpected field is an invalid answer."""

    model_config = ConfigDict(extra="forbid")
    verdict: Verdict
    categories: list[Category] = Field(min_length=1)
    flagged: list[FlaggedPhrase] = Field(default_factory=list)

    @field_validator("categories")
    @classmethod
    def _unique(cls, value: list[Category]) -> list[Category]:
        return sorted(set(value))


@dataclass(frozen=True)
class Decision:
    verdict: Verdict
    reasons: list[str]
    flags: list[Flag] = field(default_factory=list)


def to_decision(answer: ModerationAnswer) -> Decision:
    """Applies the safety check on the combination of verdict and categories."""
    verdict, reasons = reconcile(answer.verdict, answer.categories)
    return Decision(verdict, reasons, _flags(answer.flagged) if verdict != Verdict.APPROVE else [])


def reconcile(verdict: Verdict, categories: list[Category]) -> tuple[Verdict, list[str]]:
    """The model may not contradict itself in a way that would publish something doubtful."""
    found = set(categories)
    names = [c.value for c in categories]
    if verdict == Verdict.APPROVE:
        return (Verdict.APPROVE, names) if found == {Category.SAFE} else (Verdict.ESCALATE, [*names, VERDICT_MISMATCH])
    if verdict == Verdict.REJECT:
        # only a clear violation rejects; an unsure REJECT is for a human to settle
        if found & VIOLATIONS and not found & {Category.SAFE, Category.UNCLEAR, Category.DELIVERY_ONLY}:
            return Verdict.REJECT, names
        return Verdict.ESCALATE, [*names, VERDICT_MISMATCH]
    return Verdict.ESCALATE, names


def _flags(raw: list[FlaggedPhrase]) -> list[Flag]:
    """Kept only as far as sensible. They help the author and are never part of the decision, so an odd
    flag (empty, too long, SAFE) is dropped instead of making the whole answer invalid."""
    flags: list[Flag] = []
    for item in raw:
        text = item.text.strip()
        if item.category == Category.SAFE or not 0 < len(text) <= MAX_FLAG_CHARS:
            continue
        flag = Flag(text, item.category)
        if flag not in flags and len(flags) < MAX_FLAGS:
            flags.append(flag)
    return flags

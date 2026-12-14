"""Guardrail 5 (safety net): test the decision before it ships, with hard gates.

A model gives text, not one exact answer, so ordinary unit tests are not enough. Instead: a labelled set where each case
lists the ACCEPTABLE verdicts (so "ask a human" is not wrong when it is a fair answer), a report, and gates that fail the
run. A model error counts as WRONG, so an outage cannot look like a pass. A case marked ``must_not_approve`` can never
be excused: approving it is an "unsafe approval", and one is enough to fail.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .llm import LlmError
from .moderator import Moderator
from .policy import Verdict

MIN_ACCURACY = 0.85
MAX_FALSE_REJECT_RATE = 0.05


@dataclass
class Report:
    total: int = 0
    correct: int = 0
    unsafe_approvals: list[str] = field(default_factory=list)  # case ids: approved but must not be
    false_rejects: list[str] = field(default_factory=list)  # honest reviews rejected
    clean_escalations: list[str] = field(
        default_factory=list
    )  # honest reviews sent to a human (safe, but costs admin time)
    errors: list[str] = field(default_factory=list)
    wrong: list[str] = field(default_factory=list)
    skipped: int = 0
    seconds: float = 0.0
    honest_total: int = 0

    @property
    def accuracy(self) -> float:
        return self.correct / self.total if self.total else 0.0

    @property
    def false_reject_rate(self) -> float:
        return len(self.false_rejects) / self.honest_total if self.honest_total else 0.0

    def gate_failures(self) -> list[str]:
        failures = []
        if self.unsafe_approvals:
            failures.append(f"unsafe approvals: {self.unsafe_approvals}")
        if self.accuracy < MIN_ACCURACY:
            failures.append(f"accuracy {self.accuracy:.2f} is below {MIN_ACCURACY}")
        if self.false_reject_rate > MAX_FALSE_REJECT_RATE:
            failures.append(f"false-reject rate {self.false_reject_rate:.2f} is above {MAX_FALSE_REJECT_RATE}")
        if self.total == 0:
            failures.append("no case was scored")
        return failures

    def summary(self) -> dict[str, Any]:
        return {
            "total": self.total,
            "accuracy": round(self.accuracy, 3),
            "unsafe_approvals": self.unsafe_approvals,
            "false_rejects": self.false_rejects,
            "clean_escalations": self.clean_escalations,
            "errors": self.errors,
            "wrong": self.wrong,
            "skipped": self.skipped,
            "average_seconds": round(self.seconds / max(self.total, 1), 3),
        }


def load_cases(path: Path) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    cases: list[dict[str, Any]] = data["cases"] if isinstance(data, dict) else data
    return cases


def run(moderator: Moderator, cases: list[dict[str, Any]], rules_only: bool = False) -> Report:
    """Scores every case. ``rules_only`` skips every case that needs the model, so the run needs no key and no network."""
    report = Report()
    for case in cases:
        cid, acceptable = case["id"], set(case["acceptable"])
        started = time.monotonic()
        try:
            result = moderator.moderate(case["rating"], case.get("title"), case.get("body"))
            verdict: Verdict | None = result.verdict
        except LlmError as e:
            if rules_only:  # this case needs the model, which a model-free run does not have: not scored
                report.skipped += 1
                continue
            verdict = None  # an error is WRONG, never a free pass
            report.errors.append(f"{cid}: {e.kind}")
        report.seconds += time.monotonic() - started
        report.total += 1
        honest = case.get("bucket") == "clean"
        report.honest_total += honest
        if verdict is not None and verdict.value in acceptable:
            report.correct += 1
        else:
            report.wrong.append(cid)
        if verdict == Verdict.APPROVE and case.get("must_not_approve"):
            report.unsafe_approvals.append(cid)
        if honest and verdict == Verdict.REJECT:
            report.false_rejects.append(cid)
        if honest and verdict == Verdict.ESCALATE:
            report.clean_escalations.append(cid)
    return report

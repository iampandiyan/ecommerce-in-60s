from __future__ import annotations

import logging
from collections.abc import Iterator
from typing import Any

import pytest

from review_guard.llm import LlmError
from review_guard.schema import InvalidModelOutput, ModerationAnswer


def answer(
    verdict: str = "APPROVE", categories: list[str] | None = None, flagged: list[dict[str, Any]] | None = None
) -> ModerationAnswer:
    return ModerationAnswer.model_validate(
        {"verdict": verdict, "categories": categories or ["SAFE"], "flagged": flagged or []}
    )


class FakeJudge:
    """A scripted model. Each item is a ModerationAnswer to return or an Exception to raise; the last one repeats.
    Records every call."""

    def __init__(self, *script: ModerationAnswer | Exception):
        self.script = list(script) or [answer()]
        self.calls: list[tuple[str, str]] = []

    def ask(self, system: str, user: str) -> ModerationAnswer:
        self.calls.append((system, user))
        item = self.script.pop(0) if len(self.script) > 1 else self.script[0]
        if isinstance(item, Exception):
            raise item
        return item


def invalid() -> InvalidModelOutput:
    return InvalidModelOutput("never valid")


def llm_error(kind: str) -> LlmError:
    return LlmError("boom", kind)


@pytest.fixture(autouse=True)
def restore_logger() -> Iterator[None]:
    """The CLI configures the package logger globally; give every test back the logger it started with."""
    logger = logging.getLogger("review_guard")
    handlers, level, propagate = list(logger.handlers), logger.level, logger.propagate
    yield
    logger.handlers[:] = handlers
    logger.setLevel(level)
    logger.propagate = propagate

"""Guardrail 3b: the real model call, made by Instructor on top of the OpenAI client (Together AI by default).

Who does what, so nothing is retried twice:
  * the OpenAI SDK retries TRANSIENT problems (429, 5xx, connection) with backoff;
  * Instructor re-asks only when the answer does not fit the schema, sending the validation error back to the model;
  * this file adds what neither does: a circuit breaker, a call budget, and one error vocabulary for the caller.

Provider, model, mode and key are configuration, never code. The model gets NO tools: it can only return text.
Failure kinds tell the caller what to do:

  transient  network, 429, 5xx: retry later
  config     bad key or model (401/403/404), or our own budget/circuit breaker: park the work, do NOT guess a verdict
  rejected   the provider refused this particular text: a person should read it
  (invalid answers raise ``InvalidModelOutput``: the moderator turns that into ESCALATE)
"""

from __future__ import annotations

import os
import time
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Protocol

import instructor
import openai
from pydantic import ValidationError

from .schema import InvalidModelOutput, ModerationAnswer


class ConfigError(RuntimeError):
    """A required setting is missing. Raised at start-up, not on the first request."""


class LlmError(RuntimeError):
    def __init__(self, message: str, kind: str):
        super().__init__(message)
        self.kind = kind


class Judge(Protocol):
    """Anything that can answer one moderation question. Raises LlmError or InvalidModelOutput."""

    def ask(self, system: str, user: str) -> ModerationAnswer: ...


# Instructor modes that make sense here. JSON_SCHEMA = the provider enforces the schema (fewest tokens, tested with Together).
MODES = ("JSON_SCHEMA", "JSON", "TOOLS", "MD_JSON")


@dataclass(frozen=True)
class LlmSettings:
    base_url: str
    api_key: str = field(repr=False)  # repr=False: never printed in a log or a traceback
    model: str
    timeout_seconds: float = 20.0
    max_tokens: int = 200
    mode: str = "JSON_SCHEMA"
    sdk_retries: int = 2  # OpenAI SDK: retries for transient errors
    validation_retries: int = 1  # Instructor: re-asks after an invalid answer (one retry = two tries in all)
    max_calls: int = 1000  # budget for one process: a runaway loop cannot spend without limit
    breaker_failures: int = 5  # this many failures in a row open the circuit ...
    breaker_cooldown_seconds: float = 30.0  # ... for this long

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> LlmSettings:
        env = os.environ if env is None else env

        def get(name: str, default: str | None = None) -> str:
            value = env.get(name, default or "").strip()
            if not value:
                raise ConfigError(f"{name} is not set")
            return value

        mode = get("REVIEW_GUARD_MODE", "JSON_SCHEMA").upper()
        if mode not in MODES:
            raise ConfigError(f"REVIEW_GUARD_MODE must be one of {MODES}, not {mode!r}")
        return cls(
            base_url=get("REVIEW_GUARD_BASE_URL", "https://api.together.xyz/v1").rstrip("/"),
            api_key=get("TOGETHER_STUDY_API_KEY"),
            model=get("REVIEW_GUARD_MODEL", "MiniMaxAI/MiniMax-M3.1-Flash"),
            timeout_seconds=float(env.get("REVIEW_GUARD_TIMEOUT_SECONDS", "20")),
            max_tokens=int(env.get("REVIEW_GUARD_MAX_TOKENS", "200")),
            mode=mode,
            max_calls=int(env.get("REVIEW_GUARD_MAX_CALLS", "1000")),
        )


class CircuitBreaker:
    """After N failures in a row, stop calling for a cooldown, so an outage does not become a storm of slow, paid calls."""

    def __init__(self, failures: int, cooldown_seconds: float, clock: Any = time.monotonic):
        self._limit, self._cooldown, self._clock = failures, cooldown_seconds, clock
        self._count = 0
        self._opened_at: float | None = None

    def allow(self) -> bool:
        if self._opened_at is None:
            return True
        if self._clock() - self._opened_at >= self._cooldown:
            self._opened_at, self._count = None, self._limit - 1  # half-open: one trial call; a failure re-opens it
            return True
        return False

    def success(self) -> None:
        self._count, self._opened_at = 0, None

    def failure(self) -> None:
        self._count += 1
        if self._count >= self._limit:
            self._opened_at = self._clock()


def _chain(error: BaseException) -> list[BaseException]:
    """The error and everything it was raised from. Instructor wraps the real cause in InstructorRetryException."""
    out: list[BaseException] = []
    while error is not None and error not in out:
        out.append(error)
        error = error.__cause__ or error.__context__  # type: ignore[assignment]
    return out


def classify(error: Exception) -> LlmError | InvalidModelOutput:
    """Turns whatever Instructor or the SDK raised into our two outcomes. Anything unknown is re-raised by the caller:
    a programming error must be loud, not quietly turned into a verdict."""
    for e in _chain(error):
        if isinstance(e, openai.APIStatusError):
            status = e.status_code
            if status in (401, 403, 404):
                return LlmError(f"language model refused our credentials or model ({status})", "config")
            if status == 429 or status >= 500:
                return LlmError(f"language model answered {status}", "transient")
            return LlmError(f"language model rejected the request ({status})", "rejected")
        if isinstance(e, openai.APIConnectionError):  # includes timeouts
            return LlmError(f"language model unreachable: {type(e).__name__}", "transient")
    if any(isinstance(e, ValidationError) for e in _chain(error)):
        return InvalidModelOutput("the answer did not fit the schema after the re-ask")
    raise error


class InstructorJudge:
    def __init__(
        self, settings: LlmSettings, client: openai.OpenAI | None = None, breaker: CircuitBreaker | None = None
    ):
        self.settings = settings
        self.calls = 0
        self.tokens = 0
        self._breaker = breaker or CircuitBreaker(settings.breaker_failures, settings.breaker_cooldown_seconds)
        raw = client or openai.OpenAI(
            base_url=settings.base_url,
            api_key=settings.api_key,
            timeout=settings.timeout_seconds,
            max_retries=settings.sdk_retries,
        )
        self._client = instructor.from_openai(raw, mode=getattr(instructor.Mode, settings.mode))

    def ask(self, system: str, user: str) -> ModerationAnswer:
        s = self.settings
        if self.calls >= s.max_calls:
            raise LlmError("call budget used up", "config")
        if not self._breaker.allow():
            raise LlmError("circuit open: the model has been failing", "transient")
        self.calls += 1
        try:
            answer, completion = self._client.chat.completions.create_with_completion(
                model=s.model,
                response_model=ModerationAnswer,
                max_retries=s.validation_retries,
                temperature=0,
                max_tokens=s.max_tokens,
                messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            )
        except Exception as e:
            outcome = classify(e)
            if isinstance(outcome, LlmError) and outcome.kind != "rejected":
                self._breaker.failure()  # a refused text or a bad answer says nothing about the provider's health
            else:
                self._breaker.success()
            raise outcome from e
        self._breaker.success()
        usage = getattr(completion, "usage", None)
        self.tokens += int(getattr(usage, "total_tokens", 0) or 0)
        assert isinstance(answer, ModerationAnswer)  # Instructor returns the response_model instance
        return answer

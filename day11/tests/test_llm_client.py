"""The REAL Instructor + OpenAI client, over a mocked HTTP transport: no network, no key, but nothing is faked above HTTP."""

from __future__ import annotations

import json
import time
from collections.abc import Callable

import httpx2 as httpx
import openai
import pytest

from review_guard.llm import CircuitBreaker, ConfigError, InstructorJudge, LlmError, LlmSettings
from review_guard.policy import Category, Verdict
from review_guard.schema import InvalidModelOutput

GOOD_JSON = json.dumps({"verdict": "APPROVE", "categories": ["SAFE"], "flagged": []})


def completion(content: str, tokens: int = 42) -> dict[str, object]:
    return {
        "id": "x",
        "object": "chat.completion",
        "created": 0,
        "model": "m",
        "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": content}}],
        "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": tokens},
    }


class Server:
    """A fake provider: answers from a script (the last item repeats) and remembers every request body."""

    def __init__(self, *script: tuple[int, object]):
        self.script = list(script)
        self.requests: list[dict[str, object]] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(json.loads(request.content))
        status, body = self.script.pop(0) if len(self.script) > 1 else self.script[0]
        return httpx.Response(status, json=body)


def make(server: Callable[[httpx.Request], httpx.Response], **kw: object) -> InstructorJudge:
    settings = LlmSettings(base_url="https://llm.test/v1", api_key="k", model="m", **kw)  # type: ignore[arg-type]
    http = httpx.Client(transport=httpx.MockTransport(server))
    client = openai.OpenAI(base_url=settings.base_url, api_key="k", max_retries=settings.sdk_retries, http_client=http)
    return InstructorJudge(settings, client)


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(time, "sleep", lambda _s: None)  # the SDK's backoff must not slow the tests


def ok(content: str = GOOD_JSON) -> tuple[int, object]:
    return 200, completion(content)


def test_request_carries_the_schema_zero_temperature_and_no_tools() -> None:
    server = Server(ok())
    judge = make(server)
    result = judge.ask("sys", "usr")
    assert result.verdict == Verdict.APPROVE and result.categories == [Category.SAFE] and judge.tokens == 42
    body = server.requests[0]
    assert body["temperature"] == 0 and "tools" not in body
    assert body["response_format"]["type"] == "json_schema"  # type: ignore[index]
    assert [m["role"] for m in body["messages"]] == ["system", "user"]  # type: ignore[attr-defined]


def test_a_broken_answer_is_re_asked_once_and_the_re_ask_carries_the_error() -> None:
    server = Server(ok("not json"), ok())
    result = make(server).ask("s", "u")
    assert result.verdict == Verdict.APPROVE and len(server.requests) == 2
    assert len(server.requests[1]["messages"]) > len(server.requests[0]["messages"])  # type: ignore[arg-type]


def test_an_answer_that_is_broken_twice_raises_invalid_output() -> None:
    server = Server(ok("not json"))
    with pytest.raises(InvalidModelOutput):
        make(server).ask("s", "u")
    assert len(server.requests) == 2  # one try plus one re-ask, no more


def test_an_unexpected_field_is_an_invalid_answer() -> None:
    extra = json.dumps({"verdict": "APPROVE", "categories": ["SAFE"], "flagged": [], "note": "hi"})
    with pytest.raises(InvalidModelOutput):
        make(Server(ok(extra))).ask("s", "u")


def test_transient_errors_are_retried_by_the_sdk_then_succeed() -> None:
    server = Server((429, {"error": {"message": "slow down"}}), (503, {"error": {"message": "x"}}), ok())
    assert make(server).ask("s", "u").verdict == Verdict.APPROVE
    assert len(server.requests) == 3


def test_transient_errors_are_raised_after_the_retries_are_used() -> None:
    server = Server((500, {"error": {"message": "x"}}))
    with pytest.raises(LlmError) as e:
        make(server).ask("s", "u")
    assert e.value.kind == "transient" and len(server.requests) == 3


@pytest.mark.parametrize(
    ("status", "kind"), [(401, "config"), (403, "config"), (404, "config"), (400, "rejected"), (422, "rejected")]
)
def test_permanent_errors_are_not_retried(status: int, kind: str) -> None:
    server = Server((status, {"error": {"message": "no"}}))
    with pytest.raises(LlmError) as e:
        make(server).ask("s", "u")
    assert e.value.kind == kind and len(server.requests) == 1


def test_an_unreachable_server_is_transient() -> None:
    def down(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused")

    with pytest.raises(LlmError) as e:
        make(down, sdk_retries=0).ask("s", "u")
    assert e.value.kind == "transient"


def test_circuit_opens_after_repeated_failures_then_half_opens() -> None:
    now = [0.0]
    server = Server((500, {"error": {"message": "x"}}))
    settings = LlmSettings(base_url="https://llm.test/v1", api_key="k", model="m", sdk_retries=0)
    http = httpx.Client(transport=httpx.MockTransport(server))
    breaker = CircuitBreaker(2, 30.0, clock=lambda: now[0])
    judge = InstructorJudge(
        settings, openai.OpenAI(base_url=settings.base_url, api_key="k", max_retries=0, http_client=http), breaker
    )
    for _ in range(2):
        with pytest.raises(LlmError):
            judge.ask("s", "u")
    before = len(server.requests)
    with pytest.raises(LlmError, match="circuit open"):
        judge.ask("s", "u")
    assert len(server.requests) == before  # the open circuit made no call at all
    now[0] = 31.0
    assert breaker.allow()  # half-open after the cooldown


def test_a_refused_text_or_a_bad_answer_does_not_open_the_circuit() -> None:
    judge = make(Server(ok("not json")), breaker_failures=1)
    for _ in range(3):
        with pytest.raises(InvalidModelOutput):
            judge.ask("s", "u")  # a bad answer says nothing about the provider's health


def test_call_budget_stops_a_runaway_loop() -> None:
    judge = make(Server(ok()), max_calls=2)
    judge.ask("s", "u")
    judge.ask("s", "u")
    with pytest.raises(LlmError, match="budget") as e:
        judge.ask("s", "u")
    assert e.value.kind == "config"


def test_settings_fail_loudly_at_start_up_and_never_print_the_key() -> None:
    with pytest.raises(ConfigError, match="TOGETHER_STUDY_API_KEY"):
        LlmSettings.from_env({})
    with pytest.raises(ConfigError, match="REVIEW_GUARD_MODE"):
        LlmSettings.from_env({"TOGETHER_STUDY_API_KEY": "k", "REVIEW_GUARD_MODE": "MAGIC"})
    settings = LlmSettings.from_env({"TOGETHER_STUDY_API_KEY": "secret-key-123"})
    assert "secret-key-123" not in repr(settings) and settings.model and settings.mode == "JSON_SCHEMA"

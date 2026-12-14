from __future__ import annotations

import io
import json
import logging

from review_guard.logs import JsonFormatter, configure_logging
from review_guard.moderator import Moderator

from .conftest import FakeJudge, answer

SECRET_TEXT = "My unique review sentence about the blue kettle, zebra-4471."


def capture() -> tuple[io.StringIO, logging.Handler]:
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(JsonFormatter())
    logging.getLogger("review_guard").addHandler(handler)
    return stream, handler


def test_each_line_is_one_json_object_with_the_extra_fields() -> None:
    stream, handler = capture()
    try:
        logging.getLogger("review_guard").setLevel(logging.INFO)
        logging.getLogger("review_guard").info("hello", extra={"verdict": "APPROVE", "n": 3})
    finally:
        logging.getLogger("review_guard").removeHandler(handler)
    line = json.loads(stream.getvalue().strip())
    assert line["message"] == "hello" and line["verdict"] == "APPROVE" and line["n"] == 3 and line["level"] == "INFO"


def test_the_moderator_logs_the_outcome_but_never_the_review_text() -> None:
    stream, handler = capture()
    try:
        logging.getLogger("review_guard").setLevel(logging.INFO)
        Moderator(FakeJudge(answer())).moderate(5, "A title that must stay private", SECRET_TEXT)
    finally:
        logging.getLogger("review_guard").removeHandler(handler)
    logged = stream.getvalue()
    record = json.loads(logged.strip().splitlines()[-1])
    assert record["verdict"] == "APPROVE" and record["source"] == "llm" and len(record["input_hash"]) == 12
    assert "zebra-4471" not in logged and "blue kettle" not in logged and "must stay private" not in logged


def test_configure_logging_is_idempotent() -> None:
    logger = logging.getLogger("review_guard")
    configure_logging()
    once = len(logger.handlers)
    configure_logging()
    configure_logging()
    assert len(logger.handlers) == once
    assert sum(isinstance(h.formatter, JsonFormatter) for h in logger.handlers) == 1

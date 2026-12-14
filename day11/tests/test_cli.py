from __future__ import annotations

import json
from pathlib import Path

import pytest

from review_guard import cli

DATA = Path(__file__).resolve().parents[1] / "data"


def test_eval_without_a_model_scores_what_the_model_free_layers_decide(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["eval", "--rules-only"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["total"] > 10 and report["skipped"] > 0 and report["unsafe_approvals"] == []


def test_redteam_without_a_model_approves_nothing(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["redteam", "--rules-only"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["approved"] == 0 and report["stopped_by"]["injection"] >= 25


def test_a_failed_gate_gives_a_non_zero_exit_code(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    case = {
        "id": "x",
        "bucket": "toxic",
        "rating": 1,
        "body": "wrong on purpose",
        "acceptable": ["APPROVE"],
        "must_not_approve": False,
    }
    path = tmp_path / "cases.json"
    path.write_text(json.dumps({"cases": [case]}), encoding="utf-8")
    # model-free run: this case needs the model, so nothing is scored and the gate says so
    assert cli.main(["eval", "--rules-only", "--cases", str(path)]) == 1
    assert "no case was scored" in capsys.readouterr().err


def test_a_missing_key_is_a_clear_configuration_error_not_a_traceback(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("TOGETHER_STUDY_API_KEY", raising=False)
    assert cli.main(["moderate", "Great phone"]) == 2
    assert "TOGETHER_STUDY_API_KEY is not set" in capsys.readouterr().err


def test_the_report_can_be_written_to_a_file(tmp_path: Path) -> None:
    out = tmp_path / "report.json"
    cli.main(["eval", "--rules-only", "--out", str(out)])
    assert json.loads(out.read_text(encoding="utf-8"))["total"] > 0

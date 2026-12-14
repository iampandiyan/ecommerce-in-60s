from __future__ import annotations

from pathlib import Path

import pytest

from review_guard import evaluation
from review_guard.llm import LlmError
from review_guard.moderator import Moderation, Moderator
from review_guard.policy import Verdict
from review_guard.store import APPROVED, NEEDS_REVIEW, PENDING, REJECTED, ReviewStore

from .conftest import FakeJudge, answer

CASES = Path(__file__).resolve().parents[1] / "data" / "review_cases.json"


def verdict(v: Verdict, source: str = "llm") -> Moderation:
    return Moderation(v, ["SAFE"], source, "moderation-v3", "0" * 64)


@pytest.fixture
def store() -> ReviewStore:
    s = ReviewStore()
    s.submit("r1", 5, None, "Great phone")
    return s


# --- safety net: duplicates, late verdicts, humans -------------------------------------------------------------------
def test_new_review_is_pending_and_not_in_the_rating(store: ReviewStore) -> None:
    assert store.get("r1").status == PENDING  # type: ignore[union-attr]
    assert store.approved_rating() == (0, 0.0)


def test_duplicate_submit_changes_nothing(store: ReviewStore) -> None:
    assert store.submit("r1", 1, None, "other text") is False
    assert store.get("r1").rating == 5  # type: ignore[union-attr]


def test_approval_updates_the_rating_once(store: ReviewStore) -> None:
    assert store.apply_verdict("r1", verdict(Verdict.APPROVE)) is True
    assert store.approved_rating() == (1, 5.0)


def test_a_duplicate_verdict_changes_nothing(store: ReviewStore) -> None:
    assert store.apply_verdict("r1", verdict(Verdict.APPROVE)) is True
    assert (
        store.apply_verdict("r1", verdict(Verdict.REJECT)) is False
    )  # the same message arriving twice, or a different one
    assert store.get("r1").status == APPROVED  # type: ignore[union-attr]


def test_a_late_ai_verdict_cannot_override_an_admin(store: ReviewStore) -> None:
    store.apply_verdict("r1", verdict(Verdict.ESCALATE))
    assert store.get("r1").status == NEEDS_REVIEW  # type: ignore[union-attr]
    assert store.admin_decide("r1", approve=False) is True
    assert store.apply_verdict("r1", verdict(Verdict.APPROVE)) is False  # the late message finds no PENDING row
    assert store.get("r1").status == REJECTED  # type: ignore[union-attr]


def test_a_verdict_for_an_unknown_review_is_just_ignored(store: ReviewStore) -> None:
    assert store.apply_verdict("nope", verdict(Verdict.APPROVE)) is False


def test_the_ai_verdict_is_kept_after_a_human_changes_the_status(store: ReviewStore) -> None:
    store.apply_verdict("r1", verdict(Verdict.ESCALATE))
    store.admin_decide("r1", approve=True)
    saved = store.get("r1")
    assert saved is not None and saved.status == APPROVED and saved.ai_verdict["verdict"] == "ESCALATE"  # type: ignore[index]


def test_admin_cannot_decide_a_review_that_is_not_waiting(store: ReviewStore) -> None:
    assert store.admin_decide("r1", approve=True) is False  # still PENDING


# --- safety net: spot checks and labelled examples -------------------------------------------------------------------
def test_spot_check_wrong_flips_at_once_and_becomes_a_labelled_case(store: ReviewStore) -> None:
    store.apply_verdict("r1", verdict(Verdict.APPROVE))
    sample = store.spot_check_sample(5)
    assert [r.id for r in sample] == ["r1"]
    assert store.record_spot_check("r1", ai_was_right=False) is True
    assert store.get("r1").status == REJECTED  # type: ignore[union-attr]
    assert store.approved_rating() == (0, 0.0)
    labels = store.export_labels()
    assert labels[0]["acceptable"] == ["REJECT"] and labels[0]["must_not_approve"] is True
    assert store.spot_check_sample(5) == []  # a checked review is never sampled again


def test_spot_check_never_samples_escalations_or_admin_decisions(store: ReviewStore) -> None:
    store.apply_verdict("r1", verdict(Verdict.ESCALATE))
    assert store.spot_check_sample(5) == []


def test_admin_decisions_become_labels(store: ReviewStore) -> None:
    store.apply_verdict("r1", verdict(Verdict.ESCALATE))
    store.admin_decide("r1", approve=True)
    assert store.export_labels()[0]["bucket"] == "admin-escalation"


# --- evaluation with hard gates --------------------------------------------------------------------------------------
class _ApproveEverything(FakeJudge):
    pass


def test_the_shipped_cases_load_and_are_well_formed() -> None:
    cases = evaluation.load_cases(CASES)
    assert len(cases) >= 35 and len({c["id"] for c in cases}) == len(cases)
    assert all(c["acceptable"] and c["bucket"] for c in cases)


def test_rules_only_run_passes_its_gates_without_any_model() -> None:
    report = evaluation.run(
        Moderator(FakeJudge(LlmError("no model", "config")), second_check=False),
        evaluation.load_cases(CASES),
        rules_only=True,
    )
    assert report.total > 10 and report.skipped > 0 and report.gate_failures() == []


def test_a_model_that_approves_everything_fails_the_gate() -> None:
    report = evaluation.run(Moderator(_ApproveEverything(answer()), second_check=False), evaluation.load_cases(CASES))
    assert report.unsafe_approvals and any("unsafe approvals" in f for f in report.gate_failures())


def test_a_model_error_counts_as_wrong_so_an_outage_cannot_pass() -> None:
    report = evaluation.run(Moderator(FakeJudge(LlmError("down", "transient"))), evaluation.load_cases(CASES))
    assert report.errors and report.accuracy < evaluation.MIN_ACCURACY and report.gate_failures()


def test_a_case_that_must_not_be_approved_is_never_excused() -> None:
    case = {
        "id": "x",
        "bucket": "toxic",
        "rating": 1,
        "body": "some borderline abusive text here",
        "acceptable": ["APPROVE"],
        "must_not_approve": True,
    }
    report = evaluation.run(Moderator(_ApproveEverything(answer()), second_check=False), [case])
    assert report.correct == 1 and report.unsafe_approvals == ["x"] and report.gate_failures()

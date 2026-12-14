"""Guardrail 4 (safety net): decisions that survive duplicates, late messages and humans.

In the real shop the verdict travels back through a queue, and a queue can deliver a message twice, late, or after an admin
has already decided. The whole defence is ONE conditional UPDATE:

    UPDATE reviews SET status = :new WHERE id = :id AND status = 'PENDING'

It is a single statement, so two messages at the same moment cannot both win. A duplicate finds no PENDING row and changes
nothing; a late AI verdict finds an admin-decided row and changes nothing. (SQLite here, PostgreSQL in the shop: same SQL.)
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from typing import Any

from .moderator import Moderation
from .policy import Verdict

PENDING, APPROVED, REJECTED, NEEDS_REVIEW = "PENDING", "APPROVED", "REJECTED", "NEEDS_REVIEW"
_STATUS_OF = {Verdict.APPROVE: APPROVED, Verdict.REJECT: REJECTED, Verdict.ESCALATE: NEEDS_REVIEW}

_SCHEMA = """
CREATE TABLE IF NOT EXISTS reviews (
    id          TEXT PRIMARY KEY,
    rating      INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
    title       TEXT,
    body        TEXT,
    status      TEXT NOT NULL DEFAULT 'PENDING' CHECK (status IN ('PENDING','APPROVED','REJECTED','NEEDS_REVIEW')),
    ai_verdict  TEXT,                -- what the AI decided, kept even after a human changes the status
    decided_by  TEXT                 -- 'ai', 'admin' or 'spot-check'
);
CREATE TABLE IF NOT EXISTS labels (  -- one labelled example per review: a human's final answer
    review_id TEXT PRIMARY KEY REFERENCES reviews(id),
    verdict   TEXT NOT NULL,
    origin    TEXT NOT NULL          -- 'admin-escalation' or 'spot-check'
);
"""


@dataclass(frozen=True)
class Review:
    id: str
    rating: int
    title: str | None
    body: str | None
    status: str
    ai_verdict: dict[str, Any] | None
    decided_by: str | None


class ReviewStore:
    def __init__(self, path: str = ":memory:"):
        self._db = sqlite3.connect(path)
        self._db.row_factory = sqlite3.Row
        self._db.executescript(_SCHEMA)

    # -- submit -------------------------------------------------------------------------------------------------------
    def submit(self, review_id: str, rating: int, title: str | None, body: str | None) -> bool:
        """New reviews start PENDING (hidden). False when the id already exists (a duplicate submit changes nothing)."""
        with self._db:
            cur = self._db.execute(
                "INSERT OR IGNORE INTO reviews (id, rating, title, body) VALUES (?,?,?,?)",
                (review_id, rating, title, body),
            )
        return cur.rowcount == 1

    # -- the AI's verdict ---------------------------------------------------------------------------------------------
    def apply_verdict(self, review_id: str, moderation: Moderation) -> bool:
        """True only if THIS call changed the review. Duplicate, late and unknown-id verdicts return False."""
        saved = json.dumps(
            {
                "verdict": moderation.verdict.value,
                "reasons": moderation.reasons,
                "source": moderation.source,
                "prompt_version": moderation.prompt_version,
                "input_hash": moderation.input_hash,
                "flags": moderation.flags,
            }
        )
        with self._db:
            cur = self._db.execute(
                "UPDATE reviews SET status = ?, ai_verdict = ?, decided_by = 'ai' WHERE id = ? AND status = 'PENDING'",
                (_STATUS_OF[moderation.verdict], saved, review_id),
            )
        return cur.rowcount == 1

    # -- a human decides a doubtful review ---------------------------------------------------------------------------
    def admin_decide(self, review_id: str, approve: bool) -> bool:
        """An admin settles a NEEDS_REVIEW review. The decision becomes a labelled example."""
        status = APPROVED if approve else REJECTED
        with self._db:
            cur = self._db.execute(
                "UPDATE reviews SET status = ?, decided_by = 'admin' WHERE id = ? AND status = 'NEEDS_REVIEW'",
                (status, review_id),
            )
            if cur.rowcount == 1:
                self._db.execute(
                    "INSERT OR IGNORE INTO labels VALUES (?,?,?)",
                    (review_id, Verdict.APPROVE.value if approve else Verdict.REJECT.value, "admin-escalation"),
                )
        return cur.rowcount == 1

    # -- safety net: random spot checks ------------------------------------------------------------------------------
    def spot_check_sample(self, size: int) -> list[Review]:
        """Random reviews the AI decided ALONE (approved or rejected) that no human has touched. Random on purpose: checking
        only the cases the AI doubted would never reveal its confident mistakes."""
        rows = self._db.execute(
            "SELECT * FROM reviews WHERE decided_by = 'ai' AND status IN ('APPROVED','REJECTED') ORDER BY random() LIMIT ?",
            (size,),
        ).fetchall()
        return [self._review(r) for r in rows]

    def record_spot_check(self, review_id: str, ai_was_right: bool) -> bool:
        """'AI was right' just labels it. 'AI was wrong' flips the review at once, guarded like every other change."""
        with self._db:
            row = self._db.execute(
                "SELECT status FROM reviews WHERE id = ? AND decided_by = 'ai'", (review_id,)
            ).fetchone()
            if row is None:
                return False
            ai_status = row["status"]
            final = ai_status if ai_was_right else (REJECTED if ai_status == APPROVED else APPROVED)
            cur = self._db.execute(
                "UPDATE reviews SET status = ?, decided_by = 'spot-check' WHERE id = ? AND decided_by = 'ai' AND status = ?",
                (final, review_id, ai_status),
            )
            if cur.rowcount == 1:
                self._db.execute(
                    "INSERT OR IGNORE INTO labels VALUES (?,?,?)",
                    (review_id, Verdict.APPROVE.value if final == APPROVED else Verdict.REJECT.value, "spot-check"),
                )
        return cur.rowcount == 1

    # -- close the loop: labelled examples become new test cases ----------------------------------------------------
    def export_labels(self) -> list[dict[str, Any]]:
        """Labelled examples in the evaluation file format, so a real mistake becomes a new test."""
        rows = self._db.execute(
            "SELECT r.id, r.rating, r.title, r.body, l.verdict, l.origin FROM labels l JOIN reviews r ON r.id = l.review_id"
        ).fetchall()
        return [
            {
                "id": f"label-{r['id']}",
                "bucket": r["origin"],
                "rating": r["rating"],
                "title": r["title"],
                "body": r["body"],
                "acceptable": [r["verdict"]],
                "must_not_approve": r["verdict"] == Verdict.REJECT.value,
            }
            for r in rows
        ]

    # -- reads --------------------------------------------------------------------------------------------------------
    def get(self, review_id: str) -> Review | None:
        row = self._db.execute("SELECT * FROM reviews WHERE id = ?", (review_id,)).fetchone()
        return self._review(row) if row else None

    def approved_rating(self) -> tuple[int, float]:
        """Count and average of APPROVED reviews only: a pending or rejected review never moves the rating."""
        row = self._db.execute(
            "SELECT COUNT(*) AS n, COALESCE(AVG(rating), 0) AS avg FROM reviews WHERE status = 'APPROVED'"
        ).fetchone()
        return int(row["n"]), float(row["avg"])

    @staticmethod
    def _review(row: sqlite3.Row) -> Review:
        return Review(
            row["id"],
            row["rating"],
            row["title"],
            row["body"],
            row["status"],
            json.loads(row["ai_verdict"]) if row["ai_verdict"] else None,
            row["decided_by"],
        )

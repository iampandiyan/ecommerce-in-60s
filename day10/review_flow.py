"""The life of one review, in plain Python and SQLite. No server, no Docker, no API key.

States:  PENDING -> APPROVED | REJECTED | NEEDS_REVIEW (waiting for an admin)

The rules of the flow, each one in one place:
  * only a buyer whose product was delivered may review it, once (403 / 409);
  * a new review is PENDING: hidden, and not counted in the rating;
  * the checker's verdict is applied by ONE conditional UPDATE ("... WHERE status = 'PENDING'"),
    so a duplicate verdict, or a late one after an admin already decided, changes nothing;
  * the rating is recomputed from APPROVED reviews only, in the same transaction;
  * a REJECTED (or waiting) review can be edited and sent again: the new one replaces it, with a new id.
"""
from __future__ import annotations

import sqlite3
import uuid
from decimal import ROUND_HALF_UP, Decimal

PENDING, APPROVED, REJECTED, NEEDS_REVIEW = "PENDING", "APPROVED", "REJECTED", "NEEDS_REVIEW"
REPLACEABLE = (REJECTED, NEEDS_REVIEW)
VERDICT_TO_STATUS = {"APPROVE": APPROVED, "REJECT": REJECTED, "ESCALATE": NEEDS_REVIEW}


class Forbidden(Exception):
    """403: the buyer has no right to review this product (not delivered)."""


class Conflict(Exception):
    """409: the review is not in a state where this is allowed."""


class ReviewShop:
    def __init__(self) -> None:
        self.db = sqlite3.connect(":memory:")
        self.db.executescript(
            """
            CREATE TABLE products (id TEXT PRIMARY KEY, rating_avg TEXT, rating_count INTEGER NOT NULL DEFAULT 0);
            CREATE TABLE review_rights (user_id TEXT, product_id TEXT, PRIMARY KEY (user_id, product_id));
            CREATE TABLE reviews (
                id TEXT PRIMARY KEY, product_id TEXT NOT NULL, user_id TEXT NOT NULL, rating INTEGER NOT NULL,
                text TEXT NOT NULL, status TEXT NOT NULL, reason TEXT,
                UNIQUE (product_id, user_id));
            -- the outbox: written in the same transaction as the review, so "saved" and "will be checked" cannot drift apart
            CREATE TABLE outbox (id INTEGER PRIMARY KEY AUTOINCREMENT, review_id TEXT NOT NULL, sent INTEGER NOT NULL DEFAULT 0);
            """
        )

    # ------------------------------------------------------------------ setup

    def add_product(self, product_id: str) -> None:
        with self.db:
            self.db.execute("INSERT INTO products (id) VALUES (?)", (product_id,))

    def deliver(self, user_id: str, product_id: str) -> None:
        """A delivered shipment gives the buyer the right to review (safe to repeat)."""
        with self.db:
            self.db.execute("INSERT OR IGNORE INTO review_rights VALUES (?, ?)", (user_id, product_id))

    # ------------------------------------------------------------------ the buyer

    def submit(self, user_id: str, product_id: str, rating: int, text: str) -> str:
        if not 1 <= rating <= 5:
            raise ValueError("The rating must be between 1 and 5 stars")
        with self.db:
            right = self.db.execute(
                "SELECT 1 FROM review_rights WHERE user_id = ? AND product_id = ?", (user_id, product_id)).fetchone()
            if not right:
                raise Forbidden("You can review a product once it has been delivered to you")
            exists = self.db.execute(
                "SELECT 1 FROM reviews WHERE user_id = ? AND product_id = ?", (user_id, product_id)).fetchone()
            if exists:
                # The conditional DELETE is the whole rule: a PENDING or APPROVED review deletes nothing (409).
                deleted = self.db.execute(
                    "DELETE FROM reviews WHERE user_id = ? AND product_id = ? AND status IN (?, ?)",
                    (user_id, product_id, *REPLACEABLE)).rowcount
                if deleted == 0:
                    raise Conflict("You have already reviewed this product")
            review_id = str(uuid.uuid4())   # a NEW id: a late verdict for the old review finds nothing
            self.db.execute(
                "INSERT INTO reviews (id, product_id, user_id, rating, text, status) VALUES (?, ?, ?, ?, ?, ?)",
                (review_id, product_id, user_id, rating, text, PENDING))
            self.db.execute("INSERT INTO outbox (review_id) VALUES (?)", (review_id,))
            return review_id

    # ------------------------------------------------------------------ the checker's verdict

    def apply_verdict(self, review_id: str, verdict: str, reason: str | None = None) -> bool:
        """Returns True only if the review changed. A duplicate, a late verdict, or one for a deleted review returns False."""
        return self._transition(review_id, PENDING, VERDICT_TO_STATUS[verdict], reason)

    # ------------------------------------------------------------------ the admin

    def admin_decide(self, review_id: str, approve: bool) -> None:
        """Settles a review the AI could not (NEEDS_REVIEW), or a PENDING one the checker never reached."""
        target = APPROVED if approve else REJECTED
        if not (self._transition(review_id, NEEDS_REVIEW, target, "admin")
                or self._transition(review_id, PENDING, target, "admin")):
            raise Conflict("This review is not waiting for a decision")

    def admin_correct(self, review_id: str, approve: bool) -> bool:
        """A spot check found an AI decision wrong: APPROVED -> REJECTED, or REJECTED -> APPROVED."""
        return self._transition(review_id, REJECTED if approve else APPROVED, APPROVED if approve else REJECTED, "admin")

    def _transition(self, review_id: str, from_status: str, to_status: str, reason: str | None) -> bool:
        with self.db:
            row = self.db.execute("SELECT product_id FROM reviews WHERE id = ?", (review_id,)).fetchone()
            if row is None:
                return False   # deleted or replaced while it was being checked
            changed = self.db.execute(
                "UPDATE reviews SET status = ?, reason = ? WHERE id = ? AND status = ?",
                (to_status, reason, review_id, from_status)).rowcount
            if changed == 0:
                return False   # not in the state we expected: someone else got there first
            if APPROVED in (from_status, to_status):
                self._refresh_rating(row[0])   # entering or leaving APPROVED changes the stars
            return True

    def _refresh_rating(self, product_id: str) -> None:
        """Recomputed from APPROVED reviews only (exact, so repeating it can never drift)."""
        count, total = self.db.execute(
            "SELECT COUNT(*), COALESCE(SUM(rating), 0) FROM reviews WHERE product_id = ? AND status = ?",
            (product_id, APPROVED)).fetchone()
        average = None if count == 0 else str((Decimal(total) / Decimal(count)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))
        self.db.execute("UPDATE products SET rating_avg = ?, rating_count = ? WHERE id = ?", (average, count, product_id))

    # ------------------------------------------------------------------ reading

    def public_reviews(self, product_id: str) -> list[dict]:
        """What any shopper sees: APPROVED reviews only."""
        rows = self.db.execute(
            "SELECT id, rating, text FROM reviews WHERE product_id = ? AND status = ? ORDER BY rowid", (product_id, APPROVED)).fetchall()
        return [{"id": r[0], "rating": r[1], "text": r[2]} for r in rows]

    def rating(self, product_id: str) -> tuple[str | None, int]:
        return self.db.execute("SELECT rating_avg, rating_count FROM products WHERE id = ?", (product_id,)).fetchone()

    def my_review(self, user_id: str, product_id: str) -> dict | None:
        """The author always sees their own review, with its status and reason."""
        row = self.db.execute(
            "SELECT id, rating, text, status, reason FROM reviews WHERE user_id = ? AND product_id = ?", (user_id, product_id)).fetchone()
        return None if row is None else dict(zip(("id", "rating", "text", "status", "reason"), row))

    def needs_review(self) -> list[dict]:
        """The admin's queue."""
        rows = self.db.execute("SELECT id, product_id, text, reason FROM reviews WHERE status = ? ORDER BY rowid", (NEEDS_REVIEW,)).fetchall()
        return [dict(zip(("id", "product_id", "text", "reason"), r)) for r in rows]

    # ------------------------------------------------------------------ the worker (stands in for the message queue)

    def run_checker(self, check) -> int:
        """Reads the outbox and applies the verdicts, like the worker that listens for "review submitted".
        If this is never called (the AI part is off), reviews simply stay PENDING and the shop keeps working."""
        done = 0
        for outbox_id, review_id in self.db.execute("SELECT id, review_id FROM outbox WHERE sent = 0 ORDER BY id").fetchall():
            row = self.db.execute("SELECT rating, text FROM reviews WHERE id = ?", (review_id,)).fetchone()
            if row is not None:
                verdict, reason = check(row[0], row[1])
                self.apply_verdict(review_id, verdict, reason)
            with self.db:
                self.db.execute("UPDATE outbox SET sent = 1 WHERE id = ?", (outbox_id,))
            done += 1
        return done

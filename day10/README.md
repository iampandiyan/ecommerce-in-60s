# Day 10: how a review travels, from the buyer to the product page

Video: [Day 10 on LinkedIn](https://lnkd.in/p/dMRAva8K)

On my ecommerce website anyone can write a review for the products. What if it has spam, abusive language, or someone's email or phone number? This folder is a small, self-contained version of the flow that decides what goes public. It is plain Python and SQLite. No server, no Docker, no API key.

## Run it

You need Python 3.10+.

```
python -m venv .venv
.venv\Scripts\Activate.ps1          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python demo.py                      # five reviews through the flow
python -m pytest -q                 # 23 tests
```

## The flow

```mermaid
flowchart LR
    B[Buyer: product delivered] -->|"right to review, once"| S[Save as PENDING + outbox row]
    S --> R{Rules}
    R -->|"email, phone, link"| X[REJECTED + reason]
    R -->|"nothing found"| M{Model}
    M -->|APPROVE| A[APPROVED]
    M -->|REJECT| X
    M -->|"ESCALATE, broken answer, error"| Q[NEEDS_REVIEW: admin queue]
    Q -->|admin| A
    Q -->|admin| X
    A --> P[Product page + rating recomputed]
    X -->|"author edits and resends"| S
```

## What to look at, in order

1. **PENDING is hidden.** `ReviewShop.submit` saves the review as `PENDING`. `public_reviews` returns only `APPROVED`, and the rating counts only `APPROVED`. Test: `test_a_new_review_is_pending_hidden_and_not_counted`.
2. **The right to review.** `deliver` records it; `submit` raises `Forbidden` (403) without it and `Conflict` (409) for a second review. A `REJECTED` or waiting review may be replaced, and the new one gets a **new id**.
3. **The outbox.** The review and its "please check me" row are written in one transaction, so a review can never be saved without being checked, or checked without being saved. `run_checker` plays the worker.
4. **Rules first, model second, a person last.** `checker.py`. A rule can reject. A rule never approves. If the model fails, or answers in a broken shape, the review goes to the admin, never to "approved".
5. **One conditional UPDATE does the safety work.** `_transition` runs `UPDATE ... WHERE id = ? AND status = ?`. A duplicate verdict, or a late verdict after an admin already decided, matches no row and changes nothing. Tests: `test_a_duplicate_verdict_changes_nothing`, `test_a_late_verdict_after_the_admin_decided_changes_nothing`.
6. **The rating is recomputed, not adjusted.** `_refresh_rating` counts approved reviews each time, so repeating it can never drift.
7. **The admin.** `admin_decide` settles the queue. `admin_correct` fixes an AI decision a spot check found wrong, and the rating follows.
8. **If the AI is off,** nobody calls `run_checker`: reviews stay pending and everything else keeps working (`test_when_the_ai_part_is_off_...`).

## Important: this is a sketch

`checker.py` is deliberately simple: three small patterns and a toy "model" that stands in for a real one. It is **not** the checker running on my site. The real rules and the real prompt are not published, because a published rule list is a list of ways around it. The point of this folder is the **shape** of the flow: states, one conditional update, the outbox, and failing towards a person.

## Files

| File | What |
|---|---|
| `review_flow.py` | The review states, the rules of the flow and the rating (SQLite) |
| `checker.py` | A simplified checker: rules, then a stand-in model, then a person |
| `demo.py` | Five reviews through the whole flow |
| `test_review_flow.py` | 23 pytest tests, including 403, 409, duplicate and late verdicts |
| `requirements.txt` | `pytest` |

Tested with Python 3.12.

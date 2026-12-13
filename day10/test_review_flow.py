import pytest

import checker
from review_flow import APPROVED, NEEDS_REVIEW, PENDING, REJECTED, Conflict, Forbidden, ReviewShop

GOOD = "Very comfortable, I walk five kilometres in them"


@pytest.fixture
def shop():
    s = ReviewShop()
    s.add_product("p1")
    for user in ("asha", "ben", "chitra"):
        s.deliver(user, "p1")
    return s


# ---------------------------------------------------------------- who may review

def test_a_buyer_without_a_delivery_gets_403(shop):
    with pytest.raises(Forbidden):
        shop.submit("stranger", "p1", 5, GOOD)


def test_a_second_review_while_pending_or_approved_gets_409(shop):
    review_id = shop.submit("asha", "p1", 5, GOOD)
    with pytest.raises(Conflict):
        shop.submit("asha", "p1", 4, "Trying again")           # PENDING
    shop.apply_verdict(review_id, "APPROVE")
    with pytest.raises(Conflict):
        shop.submit("asha", "p1", 4, "Trying again")           # APPROVED


def test_the_rating_must_be_one_to_five(shop):
    with pytest.raises(ValueError):
        shop.submit("asha", "p1", 6, GOOD)


# ---------------------------------------------------------------- pending

def test_a_new_review_is_pending_hidden_and_not_counted(shop):
    shop.submit("asha", "p1", 5, GOOD)
    assert shop.my_review("asha", "p1")["status"] == PENDING     # the author sees it
    assert shop.public_reviews("p1") == []                       # nobody else does
    assert shop.rating("p1") == (None, 0)                        # and it is not in the stars


def test_when_the_ai_part_is_off_reviews_wait_and_the_shop_still_works(shop):
    shop.submit("asha", "p1", 5, GOOD)
    assert shop.public_reviews("p1") == []                       # nothing ran the checker
    assert shop.needs_review() == []
    shop.submit("ben", "p1", 4, GOOD)                            # new reviews are still accepted


# ---------------------------------------------------------------- the three results

def test_approved_appears_and_the_rating_is_recomputed(shop):
    a = shop.submit("asha", "p1", 5, GOOD)
    b = shop.submit("ben", "p1", 4, GOOD)
    shop.apply_verdict(a, "APPROVE")
    shop.apply_verdict(b, "APPROVE")
    assert [r["rating"] for r in shop.public_reviews("p1")] == [5, 4]
    assert shop.rating("p1") == ("4.5", 2)


def test_only_approved_reviews_count_in_the_rating(shop):
    a = shop.submit("asha", "p1", 5, GOOD)
    b = shop.submit("ben", "p1", 1, "stupid shoes, total scam")
    c = shop.submit("chitra", "p1", 1, "ok")
    shop.apply_verdict(a, "APPROVE")
    shop.apply_verdict(b, "REJECT", "MODEL")
    shop.apply_verdict(c, "ESCALATE")
    assert shop.rating("p1") == ("5.0", 1)


def test_rejected_is_visible_to_its_author_with_the_reason_only(shop):
    review_id = shop.submit("ben", "p1", 1, "Call 98765 43210")
    shop.apply_verdict(review_id, "REJECT", "PII")
    mine = shop.my_review("ben", "p1")
    assert (mine["status"], mine["reason"]) == (REJECTED, "PII")
    assert shop.public_reviews("p1") == []


def test_a_rejected_review_can_be_edited_and_sent_again_with_a_new_id(shop):
    old = shop.submit("ben", "p1", 3, "Call 98765 43210")
    shop.apply_verdict(old, "REJECT", "PII")
    new = shop.submit("ben", "p1", 3, "Fits well, a little tight at first")
    assert new != old
    assert shop.my_review("ben", "p1")["status"] == PENDING
    # a late verdict for the OLD review finds nothing and changes nothing
    assert shop.apply_verdict(old, "APPROVE") is False
    assert shop.my_review("ben", "p1")["status"] == PENDING


def test_the_admin_settles_the_queue(shop):
    review_id = shop.submit("asha", "p1", 4, "ok")
    shop.apply_verdict(review_id, "ESCALATE")
    assert [q["id"] for q in shop.needs_review()] == [review_id]
    shop.admin_decide(review_id, approve=True)
    assert shop.needs_review() == []
    assert shop.rating("p1") == ("4.0", 1)


def test_the_admin_cannot_decide_a_review_that_is_not_waiting(shop):
    review_id = shop.submit("asha", "p1", 4, GOOD)
    shop.apply_verdict(review_id, "APPROVE")
    with pytest.raises(Conflict):
        shop.admin_decide(review_id, approve=False)


def test_a_spot_check_can_correct_an_ai_decision_and_the_rating_follows(shop):
    review_id = shop.submit("asha", "p1", 5, GOOD)
    shop.apply_verdict(review_id, "APPROVE")
    assert shop.rating("p1") == ("5.0", 1)
    assert shop.admin_correct(review_id, approve=False) is True
    assert shop.rating("p1") == (None, 0)
    assert shop.public_reviews("p1") == []


# ---------------------------------------------------------------- duplicates and late verdicts

def test_a_duplicate_verdict_changes_nothing(shop):
    review_id = shop.submit("asha", "p1", 5, GOOD)
    assert shop.apply_verdict(review_id, "APPROVE") is True
    assert shop.apply_verdict(review_id, "APPROVE") is False
    assert shop.rating("p1") == ("5.0", 1)                       # not counted twice


def test_a_late_verdict_after_the_admin_decided_changes_nothing(shop):
    review_id = shop.submit("asha", "p1", 4, GOOD)
    shop.admin_decide(review_id, approve=False)                  # the admin got there first
    assert shop.apply_verdict(review_id, "APPROVE") is False
    assert shop.my_review("asha", "p1")["status"] == REJECTED


def test_a_verdict_for_an_unknown_review_changes_nothing(shop):
    assert shop.apply_verdict("no-such-id", "APPROVE") is False


def test_running_the_checker_twice_does_not_check_twice(shop):
    shop.submit("asha", "p1", 5, GOOD)
    assert shop.run_checker(checker.check) == 1
    assert shop.run_checker(checker.check) == 0
    assert shop.rating("p1") == ("5.0", 1)


# ---------------------------------------------------------------- the simplified checker

@pytest.mark.parametrize("text,reason", [
    ("Mail me at someone@example.com for a deal", "PII"),
    ("Call 98765 43210 now", "PII"),
    ("Best price at www.cheap-shoes.example", "PROMO"),
])
def test_rules_reject_without_asking_the_model(text, reason):
    def model_must_not_run(rating, text):
        raise AssertionError("the model should not be asked")
    assert checker.check(3, text, model=model_must_not_run) == (checker.REJECT, reason)


def test_a_clean_review_is_not_approved_by_the_rules_the_model_decides():
    assert checker.rules(GOOD) is None                           # rules stay silent
    assert checker.check(5, GOOD) == (checker.APPROVE, None)


def test_a_broken_model_answer_goes_to_a_person_never_to_approved():
    assert checker.check(5, GOOD, model=lambda r, t: "sure, looks fine!") == (checker.ESCALATE, "INVALID_OUTPUT")


def test_a_model_that_fails_goes_to_a_person_never_to_approved():
    def down(rating, text):
        raise TimeoutError
    assert checker.check(5, GOOD, model=down) == (checker.ESCALATE, "MODEL_ERROR")


def test_the_whole_flow_with_the_checker(shop):
    shop.submit("asha", "p1", 5, GOOD)
    shop.submit("ben", "p1", 1, "Call 98765 43210")
    shop.submit("chitra", "p1", 4, "ok")
    shop.run_checker(checker.check)
    assert shop.my_review("asha", "p1")["status"] == APPROVED
    assert shop.my_review("ben", "p1")["status"] == REJECTED
    assert shop.my_review("chitra", "p1")["status"] == NEEDS_REVIEW
    assert shop.rating("p1") == ("5.0", 1)

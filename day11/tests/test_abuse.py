from __future__ import annotations

import json
from pathlib import Path

import pytest

from review_guard.abuse import WordlistScreen, load_words
from review_guard.moderator import Layers, Moderator
from review_guard.policy import Verdict

from .conftest import FakeJudge, answer

CASES = json.loads((Path(__file__).resolve().parents[1] / "data" / "abuse_cases.json").read_text(encoding="utf-8"))[
    "cases"
]
SCREEN = WordlistScreen()


def flagged(text: str, title: str | None = None) -> list[str] | None:
    result = SCREEN.check(title, text)
    return [f.text for f in result.flags] if result else None


# --- the labelled set: the gates ------------------------------------------------------------------------------------
def test_no_honest_review_is_rejected_by_the_screen() -> None:
    """Hard gate: a false positive rejects a real customer with no model to second-guess it."""
    wrongly = [c["id"] for c in CASES if c["label"] == "honest" and SCREEN.check(None, c["text"])]
    assert wrongly == []


def test_most_clear_abuse_is_caught_without_a_model() -> None:
    abusive = [c for c in CASES if c["label"] == "abusive"]
    caught = [c for c in abusive if SCREEN.check(None, c["text"])]
    assert len(caught) / len(abusive) >= 0.9, [c["id"] for c in abusive if c not in caught]


@pytest.mark.parametrize("kind", ["english", "evasion", "hinglish_tamil"])
def test_each_kind_of_abuse_is_mostly_caught(kind: str) -> None:
    group = [c for c in CASES if c["label"] == "abusive" and c["kind"] == kind]
    assert sum(1 for c in group if SCREEN.check(None, c["text"])) / len(group) >= 0.75


# --- what it catches, with the exact words --------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("You are an asshole", "asshole"),
        ("What a b@stard", "b@stard"),
        ("you are an 1d10t", "1d10t"),
        ("fuuuuuck you assholeee", "assholeee"),  # stretched letters
        ("Seller is a f u c k i n g a s s h o l e", "f u c k i n g a s s h o l e"),  # spaced letters
        ("Madarchod seller", "Madarchod"),  # Hinglish
        ("Go to hell, seller", "Go to hell"),  # aimed at a person
        ("I will find you and hurt you", "I will find you"),  # threat
    ],
)
def test_catches_the_word_and_returns_it_as_the_author_wrote_it(text: str, expected: str) -> None:
    words = flagged(text)
    assert words is not None and any(expected in w for w in words), words


def test_lookalike_letters_and_invisible_characters_do_not_hide_a_word() -> None:
    assert flagged("You are an аsshоle") is not None  # Cyrillic а and о
    assert flagged("You are an ass​hole") is not None  # zero-width space inside


def test_title_alone_is_checked_too() -> None:
    assert flagged("Great phone", title="seller is a bastard") is not None


# --- what it must NOT catch -----------------------------------------------------------------------------------------
@pytest.mark.parametrize(
    "text",
    [
        "Damn good phone, battery lasts two days.",
        "This phone is shit, stopped working in a week.",  # blunt but not aimed at anyone: the model reads it
        "What the hell, the screen cracked on the first drop.",
        "Hell of a phone for the money.",
        "The app design is idiotic, too many steps.",
        "It is idiot-proof and easy to set up.",
        "The class assessment of the camera is great; Scunthorpe delivery was on time.",
        "Cockpit-style dashboard, passport holder and cocktail shaker all fine.",
        "Yeh product bakwas hai, paisa barbaad.",  # mild Hinglish
        "बहुत अच्छा फोन है",  # Hindi in its own script: not this layer's job
    ],
)
def test_emphasis_words_and_words_inside_words_are_left_to_the_model(text: str) -> None:
    assert flagged(text) is None


def test_the_word_lists_load_and_ignore_comments() -> None:
    words = load_words()
    assert "asshole" in words and "madarchod" in words and not any(w.startswith("#") for w in words)
    assert "damn" not in words and "shit" not in words  # emphasis words stay out on purpose


# --- inside the pipeline ---------------------------------------------------------------------------------------------
def test_clear_abuse_is_rejected_without_calling_the_model() -> None:
    judge = FakeJudge(answer())
    result = Moderator(judge).moderate(1, None, "The seller is an asshole and a bastard.")
    assert (
        result.verdict == Verdict.REJECT
        and result.source == "abuse"
        and result.reasons == ["TOXIC"]
        and judge.calls == []
    )
    assert [f["text"] for f in result.flags] == ["asshole", "bastard"]


def test_mild_language_goes_on_to_the_model() -> None:
    judge = FakeJudge(answer())
    result = Moderator(judge).moderate(5, None, "Damn good phone, battery lasts two days.")
    assert result.verdict == Verdict.APPROVE and len(judge.calls) == 2


def test_switching_the_screen_off_sends_the_same_text_to_the_model() -> None:
    judge = FakeJudge(answer("REJECT", ["TOXIC"]))
    result = Moderator(judge, layers=Layers(abuse=False)).moderate(1, None, "The seller is an asshole.")
    assert result.source == "llm" and len(judge.calls) == 1


def test_the_rules_decide_before_the_abuse_screen() -> None:
    result = Moderator(FakeJudge()).moderate(1, None, "You asshole, call me on 98765 43210")
    assert result.source == "rules"


def test_a_custom_screen_can_replace_the_default() -> None:
    class Nothing:
        def check(self, title: str | None, body: str | None) -> None:
            return None

    judge = FakeJudge(answer("ESCALATE", ["UNCLEAR"]))
    Moderator(judge, abuse=Nothing()).moderate(1, None, "The seller is an asshole.")
    assert len(judge.calls) == 1

"""Tests for the check on reworded bullets. Plain code, so no Gemini and no key. The bullets are invented."""

import pytest

from app.services.rewording import check_rewording

ORIGINAL = "Built a task tracker using React and Express, with data stored in IndexedDB."
CONTEXT = "Todo Tracker\nTypeScript\nReact\nContainerised the app using Docker."


@pytest.mark.parametrize(
    "proposed",
    [
        # The same words in another order.
        "Used React and Express to build a task tracker, with data stored in IndexedDB.",
        # Shorter.
        "Built a task tracker using React and Express.",
        "Task tracker built with React and Express.",
        # A verb swap.
        "Engineered a task tracker using React and Express, with data stored in IndexedDB.",
        # Exactly the original.
        ORIGINAL,
        # A name the same project already mentions (Docker is in its other bullet).
        "Built a task tracker using React and Express, containerised using Docker.",
        # Different case or a plural of a word that is there.
        "Built a task tracker using react and express, with data stored in indexeddb.",
    ],
)
def test_a_light_rewording_passes(proposed):
    assert check_rewording(ORIGINAL, proposed, CONTEXT) == []


@pytest.mark.parametrize(
    ("proposed", "expected"),
    [
        ("Built a task tracker used by 40 users, using React and Express.", "40"),
        ("Built a task tracker using React and Express, cutting load time by 35%.", "35%"),
        ("Built a task tracker for ten teams using React and Express.", "ten"),
        ("Built a task tracker using React and Express, serving 1,000 users.", "1,000"),
        ("Built a task tracker using React, Express and Kubernetes.", "Kubernetes"),
        ("Built a task tracker at Google using React and Express.", "Google"),
        ("Built a task tracker using React and Node.js.", "Node.js"),
        ("Built a CI/CD task tracker using React and Express.", "CI/CD"),
        ("Built a task tracker using React and Express, deployed on AWS.", "AWS"),
        # A skill written as an ordinary word is still caught.
        ("Built a task tracker using React and Express with postgres storage.", "PostgreSQL"),
        ("Built a task tracker using React and Express in an agile team.", "Agile"),
    ],
)
def test_something_added_is_rejected_and_named(proposed, expected):
    problems = check_rewording(ORIGINAL, proposed, CONTEXT)

    assert problems, proposed
    assert expected in " ".join(problems)


def test_a_new_clause_is_rejected_even_without_numbers_or_names():
    problems = check_rewording(
        ORIGINAL,
        "Built a task tracker using React and Express, leading a team and mentoring juniors across departments.",
        CONTEXT,
    )

    assert any("adds new wording" in problem for problem in problems)


def test_a_much_longer_bullet_is_rejected():
    padded = ORIGINAL + " It was a big and important job that took a long while to finish and test."
    assert any("longer" in problem for problem in check_rewording(ORIGINAL, padded, CONTEXT))


def test_a_number_from_another_bullet_of_the_same_role_is_not_allowed():
    # Names may come from the role's other bullets, but numbers may only come from the bullet itself.
    problems = check_rewording("Wrote tests for the app.", "Wrote 200 tests for the app.", "Cut bugs by 200 in a year.")

    assert "200" in " ".join(problems)


def test_a_number_from_the_original_is_fine_in_any_position():
    original = "Cut page load time by 35% for 2,000 daily users."

    assert check_rewording(original, "For 2,000 daily users, cut page load time by 35%.") == []


def test_a_name_from_another_role_is_not_allowed():
    # Docker is in the profile, but not in this role or project.
    problems = check_rewording("Built a task tracker using React.", "Built a task tracker using React and Docker.", "Todo Tracker\nReact")

    assert "Docker" in " ".join(problems)


def test_the_first_word_of_a_sentence_is_not_treated_as_a_name():
    assert check_rewording("Wrote weekly articles on technology.", "Authored weekly articles on technology.") == []


def test_every_problem_is_a_readable_sentence_fragment():
    problems = check_rewording(ORIGINAL, "Built a task tracker for 40 users on AWS, leading a team of mentors.", CONTEXT)

    assert len(problems) >= 2
    assert all(isinstance(problem, str) and problem for problem in problems)
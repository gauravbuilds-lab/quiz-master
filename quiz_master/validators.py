"""Validation helpers for quiz and question input."""

from __future__ import annotations

from collections.abc import Iterable, Mapping

from quiz_master.models import Question, Quiz


OPTION_LABELS = ("A", "B", "C", "D")
DIFFICULTY_LEVELS = {
    "easy": "Easy",
    "medium": "Medium",
    "hard": "Hard",
}


class ValidationError(ValueError):
    """Raised when user input or a quiz model violates an application rule."""


def validate_non_empty_text(value: str, field_name: str) -> str:
    """Return stripped text or raise when the value is empty or not text."""
    if not isinstance(value, str):
        raise ValidationError(f"{field_name} must be text.")
    cleaned = value.strip()
    if not cleaned:
        raise ValidationError(f"{field_name} cannot be empty.")
    return cleaned


def validate_quiz_title(title: str, existing_titles: Iterable[str] = ()) -> str:
    """Validate and normalize a title, rejecting case-insensitive duplicates."""
    cleaned = validate_non_empty_text(title, "Quiz title")
    normalized = cleaned.casefold()
    for existing_title in existing_titles:
        if isinstance(existing_title, str) and existing_title.strip().casefold() == normalized:
            raise ValidationError(f'A quiz titled "{cleaned}" already exists.')
    return cleaned


def validate_category(category: str) -> str:
    """Validate a category name while allowing user-defined categories."""
    return validate_non_empty_text(category, "Category")


def validate_difficulty(difficulty: str) -> str:
    """Validate a difficulty and return its canonical display form."""
    cleaned = validate_non_empty_text(difficulty, "Difficulty")
    try:
        return DIFFICULTY_LEVELS[cleaned.casefold()]
    except KeyError as exc:
        allowed = ", ".join(DIFFICULTY_LEVELS.values())
        raise ValidationError(f"Difficulty must be one of: {allowed}.") from exc


def validate_options(options: Mapping[str, str]) -> dict[str, str]:
    """Validate four non-empty options labelled exactly A, B, C and D."""
    if not isinstance(options, Mapping):
        raise ValidationError("Options must be a mapping with labels A, B, C and D.")

    if set(options) != set(OPTION_LABELS):
        raise ValidationError("Options must contain exactly four labels: A, B, C and D.")

    cleaned_options: dict[str, str] = {}
    for label in OPTION_LABELS:
        cleaned_options[label] = validate_non_empty_text(options[label], f"Option {label}")
    return cleaned_options


def validate_correct_answer(correct_answer: str) -> str:
    """Validate an answer label and return it in uppercase."""
    if not isinstance(correct_answer, str):
        raise ValidationError("Correct answer must be one of A, B, C or D.")
    answer = correct_answer.strip().upper()
    if answer not in OPTION_LABELS:
        raise ValidationError("Correct answer must be one of A, B, C or D.")
    return answer


def validate_marks(marks: int) -> int:
    """Require marks to be a positive integer (booleans are not accepted)."""
    if isinstance(marks, bool) or not isinstance(marks, int):
        raise ValidationError("Marks must be a whole number.")
    if marks <= 0:
        raise ValidationError("Marks must be greater than zero.")
    return marks


def validate_question(
    prompt: str,
    options: Mapping[str, str],
    correct_answer: str,
    marks: int = 1,
) -> None:
    """Validate all user-supplied fields needed to construct a question."""
    validate_non_empty_text(prompt, "Question")
    validate_options(options)
    validate_correct_answer(correct_answer)
    validate_marks(marks)


def validate_quiz(
    quiz: Quiz,
    existing_titles: Iterable[str] = (),
    *,
    existing_quiz_ids: Iterable[str] = (),
) -> None:
    """Validate a complete quiz before it is saved.

    An empty quiz is allowed as a temporary in-memory draft, but it cannot pass
    this validation and therefore must not be persisted as a completed quiz.
    """
    if not isinstance(quiz, Quiz):
        raise ValidationError("Expected a Quiz instance.")

    quiz_id = validate_non_empty_text(quiz.quiz_id, "Quiz ID")
    if quiz_id in set(existing_quiz_ids):
        raise ValidationError(f"Duplicate quiz ID: {quiz_id}.")
    validate_quiz_title(quiz.title, existing_titles)
    if not isinstance(quiz.description, str):
        raise ValidationError("Description must be text.")
    validate_category(quiz.category)
    validate_difficulty(quiz.difficulty)

    if not isinstance(quiz.questions, list) or not quiz.questions:
        raise ValidationError("A quiz must contain at least one question.")

    question_ids: set[str] = set()
    for question in quiz.questions:
        if not isinstance(question, Question):
            raise ValidationError("Every quiz entry must be a Question instance.")
        validate_non_empty_text(question.question_id, "Question ID")
        if question.question_id in question_ids:
            raise ValidationError(f"Duplicate question ID: {question.question_id}.")
        question_ids.add(question.question_id)
        validate_question(
            question.prompt,
            question.options,
            question.correct_answer,
            question.marks,
        )

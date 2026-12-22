"""Data models used by Quiz Master.

The dataclasses describe the shape of application data. Input and business-rule
validation is deliberately kept in :mod:`quiz_master.validators`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Mapping
from uuid import uuid4


def _new_id() -> str:
    """Return a globally unique identifier as a string."""
    return str(uuid4())


def utc_now_iso() -> str:
    """Return the current UTC time as an ISO-8601 timestamp."""
    return datetime.now(timezone.utc).isoformat()


def _require_mapping(data: Any, model_name: str) -> Mapping[str, Any]:
    if not isinstance(data, Mapping):
        raise ValueError(f"{model_name} data must be a mapping.")
    return data


@dataclass(slots=True)
class Question:
    """A multiple-choice question with four labelled options."""

    prompt: str
    options: dict[str, str]
    correct_answer: str
    marks: int = 1
    question_id: str = field(default_factory=_new_id)

    def to_dict(self) -> dict[str, Any]:
        """Convert this question to JSON-compatible data."""
        return {
            "question_id": self.question_id,
            "prompt": self.prompt,
            "options": dict(self.options),
            "correct_answer": self.correct_answer,
            "marks": self.marks,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Question:
        """Create a question from a dictionary loaded from JSON."""
        values = _require_mapping(data, "Question")
        try:
            options = values["options"]
            if not isinstance(options, Mapping):
                raise ValueError("Question options must be a mapping.")
            return cls(
                question_id=values.get("question_id", _new_id()),
                prompt=values["prompt"],
                options=dict(options),
                correct_answer=values["correct_answer"],
                marks=values.get("marks", 1),
            )
        except KeyError as exc:
            raise ValueError(f"Question data is missing required field: {exc.args[0]}") from exc


@dataclass(slots=True)
class Quiz:
    """A quiz and its current set of questions."""

    title: str
    questions: list[Question] = field(default_factory=list)
    description: str = ""
    category: str = "General Knowledge"
    difficulty: str = "Medium"
    quiz_id: str = field(default_factory=_new_id)
    created_at: str = field(default_factory=utc_now_iso)
    updated_at: str = field(default_factory=utc_now_iso)

    def to_dict(self) -> dict[str, Any]:
        """Convert this quiz and its questions to JSON-compatible data."""
        return {
            "quiz_id": self.quiz_id,
            "title": self.title,
            "description": self.description,
            "category": self.category,
            "difficulty": self.difficulty,
            "questions": [question.to_dict() for question in self.questions],
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Quiz:
        """Create a quiz from a dictionary loaded from JSON."""
        values = _require_mapping(data, "Quiz")
        try:
            raw_questions = values.get("questions", [])
            if not isinstance(raw_questions, list):
                raise ValueError("Quiz questions must be a list.")
            questions = [Question.from_dict(item) for item in raw_questions]
            return cls(
                quiz_id=values.get("quiz_id", _new_id()),
                title=values["title"],
                description=values.get("description", ""),
                category=values.get("category", "General Knowledge"),
                difficulty=values.get("difficulty", "Medium"),
                questions=questions,
                created_at=values.get("created_at", utc_now_iso()),
                updated_at=values.get("updated_at", utc_now_iso()),
            )
        except KeyError as exc:
            raise ValueError(f"Quiz data is missing required field: {exc.args[0]}") from exc


@dataclass(slots=True)
class AttemptQuestion:
    """A self-contained snapshot of a question in a completed attempt.

    The snapshot stores the original wording, options, answer key and marks. It
    therefore remains independent of its source quiz when that quiz is edited
    or deleted. ``selected_answer`` stores the participant's response.
    """

    question_id: str
    prompt: str
    options: dict[str, str]
    correct_answer: str
    marks: int
    selected_answer: str | None = None

    @classmethod
    def from_question(
        cls,
        question: Question,
        selected_answer: str | None = None,
    ) -> AttemptQuestion:
        """Copy a quiz question into an independent attempt snapshot."""
        return cls(
            question_id=question.question_id,
            prompt=question.prompt,
            options=dict(question.options),
            correct_answer=question.correct_answer,
            marks=question.marks,
            selected_answer=selected_answer,
        )

    @property
    def is_correct(self) -> bool:
        """Whether the submitted answer matches the saved answer key."""
        return (
            self.selected_answer is not None
            and self.selected_answer.strip().upper() == self.correct_answer.strip().upper()
        )

    @property
    def is_answered(self) -> bool:
        """Whether the participant submitted an answer for this question."""
        return self.selected_answer is not None

    def to_dict(self) -> dict[str, Any]:
        """Convert the full historical question snapshot to JSON-compatible data."""
        return {
            "question_id": self.question_id,
            "prompt": self.prompt,
            "options": dict(self.options),
            "correct_answer": self.correct_answer,
            "marks": self.marks,
            "selected_answer": self.selected_answer,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> AttemptQuestion:
        """Recreate a historical question snapshot from stored data."""
        values = _require_mapping(data, "AttemptQuestion")
        try:
            options = values["options"]
            if not isinstance(options, Mapping):
                raise ValueError("Attempt question options must be a mapping.")
            return cls(
                question_id=values["question_id"],
                prompt=values["prompt"],
                options=dict(options),
                correct_answer=values["correct_answer"],
                marks=values["marks"],
                selected_answer=values.get("selected_answer"),
            )
        except KeyError as exc:
            raise ValueError(
                f"Attempt question data is missing required field: {exc.args[0]}"
            ) from exc


@dataclass(slots=True)
class QuizAttempt:
    """A completed quiz attempt, independent of the current quiz definition."""

    quiz_id: str
    quiz_title: str
    questions: list[AttemptQuestion]
    started_at: str
    completed_at: str
    quiz_category: str = "Uncategorized"
    attempt_id: str = field(default_factory=_new_id)

    @property
    def score(self) -> int:
        """Return marks earned, calculated from the saved question snapshots."""
        return sum(question.marks for question in self.questions if question.is_correct)

    @property
    def total_marks(self) -> int:
        """Return the total marks available in this attempt."""
        return sum(question.marks for question in self.questions)

    @property
    def percentage(self) -> float:
        """Return the score percentage, or zero for a zero-mark attempt."""
        if self.total_marks == 0:
            return 0.0
        return (self.score / self.total_marks) * 100

    @property
    def correct_count(self) -> int:
        return sum(question.is_correct for question in self.questions)

    @property
    def incorrect_count(self) -> int:
        return sum(question.is_answered and not question.is_correct for question in self.questions)

    @property
    def unanswered_count(self) -> int:
        return sum(not question.is_answered for question in self.questions)

    def to_dict(self) -> dict[str, Any]:
        """Convert this attempt, including every question snapshot, to a dictionary."""
        return {
            "attempt_id": self.attempt_id,
            "quiz_id": self.quiz_id,
            "quiz_title": self.quiz_title,
            "questions": [question.to_dict() for question in self.questions],
            "started_at": self.started_at,
            "completed_at": self.completed_at,
            "quiz_category": self.quiz_category,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> QuizAttempt:
        """Recreate an attempt and its snapshots from stored data."""
        values = _require_mapping(data, "QuizAttempt")
        try:
            raw_questions = values["questions"]
            if not isinstance(raw_questions, list):
                raise ValueError("Attempt questions must be a list.")
            questions = [AttemptQuestion.from_dict(item) for item in raw_questions]
            return cls(
                attempt_id=values.get("attempt_id", _new_id()),
                quiz_id=values["quiz_id"],
                quiz_title=values["quiz_title"],
                questions=questions,
                started_at=values["started_at"],
                completed_at=values["completed_at"],
                quiz_category=values.get("quiz_category", "Uncategorized"),
            )
        except KeyError as exc:
            raise ValueError(f"Attempt data is missing required field: {exc.args[0]}") from exc

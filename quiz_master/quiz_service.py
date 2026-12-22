"""Application services and business rules for Quiz Master."""

from __future__ import annotations

from collections.abc import Mapping
from quiz_master.models import AttemptQuestion, Question, Quiz, QuizAttempt, utc_now_iso
from quiz_master.storage import JsonStorage
from quiz_master.validators import (
    ValidationError,
    validate_category,
    validate_correct_answer,
    validate_difficulty,
    validate_marks,
    validate_non_empty_text,
    validate_options,
    validate_quiz,
    validate_question,
    validate_quiz_title,
)


class QuizServiceError(RuntimeError):
    """Raised when an application-level quiz operation cannot be completed."""


class QuizNotFoundError(QuizServiceError):
    """Raised when a requested quiz or question does not exist."""


class QuizService:
    """Coordinate quiz business rules while delegating all persistence to storage."""

    def __init__(self, storage: JsonStorage | None = None) -> None:
        self.storage = storage or JsonStorage()

    def list_quizzes(self) -> list[Quiz]:
        """Return all saved quizzes."""
        return self._load_quizzes()

    def get_quiz(self, quiz_id: str) -> Quiz:
        """Return a quiz by ID, raising a clear error when it does not exist."""
        for quiz in self._load_quizzes():
            if quiz.quiz_id == quiz_id:
                return quiz
        raise QuizNotFoundError(f"No quiz exists with ID {quiz_id!r}.")

    def create_quiz(
        self,
        title: str,
        questions: list[Question],
        *,
        description: str = "",
        category: str = "General Knowledge",
        difficulty: str = "Medium",
    ) -> Quiz:
        """Validate and persist a new quiz."""
        quizzes = self._load_quizzes()
        quiz = Quiz(
            title=validate_quiz_title(title, (item.title for item in quizzes)),
            questions=list(questions),
            description=description.strip() if isinstance(description, str) else description,
            category=validate_category(category),
            difficulty=validate_difficulty(difficulty),
        )
        validate_quiz(
            quiz,
            existing_titles=(item.title for item in quizzes),
            existing_quiz_ids=(item.quiz_id for item in quizzes),
        )
        quizzes.append(quiz)
        self._save_quizzes(quizzes)
        return quiz

    def update_quiz(
        self,
        quiz_id: str,
        *,
        title: str | None = None,
        description: str | None = None,
        category: str | None = None,
        difficulty: str | None = None,
    ) -> Quiz:
        """Update quiz metadata without altering historical attempt snapshots."""
        quizzes = self._load_quizzes()
        quiz = self._find_quiz(quizzes, quiz_id)
        other_titles = (item.title for item in quizzes if item.quiz_id != quiz_id)

        if title is not None:
            quiz.title = validate_quiz_title(title, other_titles)
        if description is not None:
            if not isinstance(description, str):
                raise ValidationError("Description must be text.")
            quiz.description = description.strip()
        if category is not None:
            quiz.category = validate_category(category)
        if difficulty is not None:
            quiz.difficulty = validate_difficulty(difficulty)

        quiz.updated_at = utc_now_iso()
        self._validate_collection(quizzes)
        self._save_quizzes(quizzes)
        return quiz

    def add_question(self, quiz_id: str, question: Question) -> Quiz:
        """Add a validated question to an existing quiz."""
        quizzes = self._load_quizzes()
        quiz = self._find_quiz(quizzes, quiz_id)
        self._validate_question(question)
        if any(item.question_id == question.question_id for item in quiz.questions):
            raise ValidationError(f"Question ID {question.question_id!r} already exists in this quiz.")
        quiz.questions.append(question)
        quiz.updated_at = utc_now_iso()
        self._validate_collection(quizzes)
        self._save_quizzes(quizzes)
        return quiz

    def update_question(
        self,
        quiz_id: str,
        question_id: str,
        *,
        prompt: str | None = None,
        options: Mapping[str, str] | None = None,
        correct_answer: str | None = None,
        marks: int | None = None,
    ) -> Question:
        """Edit a question while retaining its ID for historical traceability."""
        quizzes = self._load_quizzes()
        quiz = self._find_quiz(quizzes, quiz_id)
        question = self._find_question(quiz, question_id)

        if prompt is not None:
            question.prompt = validate_non_empty_text(prompt, "Question")
        if options is not None:
            question.options = validate_options(options)
        if correct_answer is not None:
            question.correct_answer = validate_correct_answer(correct_answer)
        if marks is not None:
            question.marks = validate_marks(marks)

        self._validate_question(question)
        quiz.updated_at = utc_now_iso()
        self._validate_collection(quizzes)
        self._save_quizzes(quizzes)
        return question

    def delete_question(self, quiz_id: str, question_id: str) -> Question:
        """Delete a question, refusing to leave a saved quiz empty."""
        quizzes = self._load_quizzes()
        quiz = self._find_quiz(quizzes, quiz_id)
        if len(quiz.questions) <= 1:
            raise ValidationError("A quiz must retain at least one question.")
        question = self._find_question(quiz, question_id)
        quiz.questions.remove(question)
        quiz.updated_at = utc_now_iso()
        self._validate_collection(quizzes)
        self._save_quizzes(quizzes)
        return question

    def delete_quiz(self, quiz_id: str) -> Quiz:
        """Delete a quiz definition; saved attempts remain self-contained and intact."""
        quizzes = self._load_quizzes()
        quiz = self._find_quiz(quizzes, quiz_id)
        quizzes.remove(quiz)
        self._save_quizzes(quizzes)
        return quiz

    def list_attempts(self) -> list[QuizAttempt]:
        """Return all saved completed attempts."""
        return self._load_attempts()

    def get_attempt(self, attempt_id: str) -> QuizAttempt:
        """Return a saved attempt by ID."""
        for attempt in self._load_attempts():
            if attempt.attempt_id == attempt_id:
                return attempt
        raise QuizServiceError(f"No attempt exists with ID {attempt_id!r}.")

    def record_attempt(
        self,
        quiz_id: str,
        answers: Mapping[str, str | None],
        *,
        started_at: str | None = None,
    ) -> QuizAttempt:
        """Grade answers and persist an immutable snapshot of the quiz attempt.

        Missing question IDs and explicit ``None`` values represent skipped
        questions. Only A/B/C/D or ``None`` are accepted as answers.
        """
        quiz = self.get_quiz(quiz_id)
        if not isinstance(answers, Mapping):
            raise ValidationError("Answers must be a mapping of question IDs to answer labels.")

        snapshots: list[AttemptQuestion] = []
        valid_question_ids = {question.question_id for question in quiz.questions}
        unknown_ids = set(answers) - valid_question_ids
        if unknown_ids:
            raise ValidationError(f"Answers contain unknown question IDs: {', '.join(map(str, unknown_ids))}.")

        for question in quiz.questions:
            selected = answers.get(question.question_id)
            if selected is not None:
                selected = validate_correct_answer(selected)
            snapshots.append(AttemptQuestion.from_question(question, selected_answer=selected))

        attempt = QuizAttempt(
            quiz_id=quiz.quiz_id,
            quiz_title=quiz.title,
            questions=snapshots,
            started_at=started_at or utc_now_iso(),
            completed_at=utc_now_iso(),
            quiz_category=quiz.category,
        )
        attempts = self._load_attempts()
        attempts.append(attempt)
        self._save_attempts(attempts)
        return attempt

    def _load_quizzes(self) -> list[Quiz]:
        try:
            return [Quiz.from_dict(record) for record in self.storage.load_quizzes()]
        except (ValueError, TypeError, KeyError) as exc:
            raise QuizServiceError(f"Stored quiz data is invalid: {exc}") from exc

    def _save_quizzes(self, quizzes: list[Quiz]) -> None:
        self.storage.save_quizzes([quiz.to_dict() for quiz in quizzes])

    def _load_attempts(self) -> list[QuizAttempt]:
        try:
            return [QuizAttempt.from_dict(record) for record in self.storage.load_attempts()]
        except (ValueError, TypeError, KeyError) as exc:
            raise QuizServiceError(f"Stored attempt data is invalid: {exc}") from exc

    def _save_attempts(self, attempts: list[QuizAttempt]) -> None:
        self.storage.save_attempts([attempt.to_dict() for attempt in attempts])

    @staticmethod
    def _find_quiz(quizzes: list[Quiz], quiz_id: str) -> Quiz:
        for quiz in quizzes:
            if quiz.quiz_id == quiz_id:
                return quiz
        raise QuizNotFoundError(f"No quiz exists with ID {quiz_id!r}.")

    @staticmethod
    def _find_question(quiz: Quiz, question_id: str) -> Question:
        for question in quiz.questions:
            if question.question_id == question_id:
                return question
        raise QuizNotFoundError(f"No question exists with ID {question_id!r} in quiz {quiz.title!r}.")

    @staticmethod
    def _validate_question(question: Question) -> None:
        if not isinstance(question, Question):
            raise ValidationError("Expected a Question instance.")
        validate_non_empty_text(question.question_id, "Question ID")
        validate_question(question.prompt, question.options, question.correct_answer, question.marks)

    @staticmethod
    def _validate_collection(quizzes: list[Quiz]) -> None:
        titles: list[str] = []
        ids: list[str] = []
        for quiz in quizzes:
            validate_quiz(quiz, existing_titles=titles, existing_quiz_ids=ids)
            titles.append(quiz.title)
            ids.append(quiz.quiz_id)

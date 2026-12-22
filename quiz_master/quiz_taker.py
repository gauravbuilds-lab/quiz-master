"""Interactive quiz participation and safe answer submission."""

from __future__ import annotations

from quiz_master.console import InputFunction, OutputFunction
from quiz_master.models import QuizAttempt
from quiz_master.quiz_service import QuizService, QuizServiceError
from quiz_master.validators import OPTION_LABELS


class QuizTaker:
    """Run a quiz using injectable input/output functions for easy testing."""

    def __init__(
        self,
        service: QuizService,
        input_fn: InputFunction = input,
        output_fn: OutputFunction = print,
    ) -> None:
        self.service = service
        self.input_fn = input_fn
        self.output_fn = output_fn

    def take_quiz(self, quiz_id: str) -> QuizAttempt | None:
        """Ask each question and save a completed attempt.

        Enter A-D to answer, S to skip, or Q to quit without recording an
        incomplete attempt. End-of-input and Ctrl+C are also treated safely.
        """
        quiz = self.service.get_quiz(quiz_id)
        answers: dict[str, str | None] = {}
        from quiz_master.models import utc_now_iso

        started_at = utc_now_iso()
        self.output_fn(f"\nStarting: {quiz.title}")
        self.output_fn("Answer A-D, enter S to skip, or Q to exit without saving.")

        try:
            for index, question in enumerate(quiz.questions, start=1):
                self.output_fn(f"\nQuestion {index}/{len(quiz.questions)}: {question.prompt}")
                for label, option in question.options.items():
                    self.output_fn(f"  {label}. {option}")
                while True:
                    answer = self.input_fn("Your answer: ").strip().upper()
                    if answer == "Q":
                        self.output_fn("Quiz exited. No attempt was saved.")
                        return None
                    if answer == "S":
                        answers[question.question_id] = None
                        break
                    if answer in OPTION_LABELS:
                        answers[question.question_id] = answer
                        break
                    self.output_fn("Invalid answer. Enter A, B, C, D, S or Q.")
        except (EOFError, KeyboardInterrupt):
            self.output_fn("Quiz interrupted safely. No attempt was saved.")
            return None

        attempt = self.service.record_attempt(quiz_id, answers, started_at=started_at)
        self.output_fn(
            f"Completed! Score: {attempt.score}/{attempt.total_marks} "
            f"({attempt.percentage:.1f}%). Correct: {attempt.correct_count}, "
            f"incorrect: {attempt.incorrect_count}, unanswered: {attempt.unanswered_count}."
        )
        return attempt

"""Interactive quiz creation workflow."""

from __future__ import annotations

from quiz_master.console import InputFunction, OutputFunction, read_question
from quiz_master.models import Question, Quiz
from quiz_master.quiz_service import QuizService
from quiz_master.validators import ValidationError


class QuizCreator:
    """Collect a quiz draft from the terminal and save it through QuizService."""

    def __init__(
        self,
        service: QuizService,
        input_fn: InputFunction = input,
        output_fn: OutputFunction = print,
    ) -> None:
        self.service = service
        self.input_fn = input_fn
        self.output_fn = output_fn

    def create(self) -> Quiz | None:
        """Run the create flow; return None when the user cancels at the title."""
        self.output_fn("\n=== Create a quiz ===")
        title = self.input_fn("Quiz title (or Q to cancel): ").strip()
        if title.casefold() == "q":
            self.output_fn("Creation cancelled.")
            return None

        description = self.input_fn("Description [optional]: ").strip()
        category = self.input_fn("Category [General Knowledge]: ").strip() or "General Knowledge"
        difficulty = self.input_fn("Difficulty (Easy/Medium/Hard) [Medium]: ").strip() or "Medium"
        questions: list[Question] = []

        while True:
            self.output_fn(f"\nQuestion {len(questions) + 1}")
            questions.append(read_question(self.input_fn, self.output_fn))
            if self.input_fn("Add another question? [y/N]: ").strip().casefold() not in {"y", "yes"}:
                break

        try:
            quiz = self.service.create_quiz(
                title,
                questions,
                description=description,
                category=category,
                difficulty=difficulty,
            )
        except (ValidationError, ValueError) as exc:
            self.output_fn(f"Could not create quiz: {exc}")
            return None

        self.output_fn(f"Quiz '{quiz.title}' created with {len(quiz.questions)} question(s).")
        return quiz

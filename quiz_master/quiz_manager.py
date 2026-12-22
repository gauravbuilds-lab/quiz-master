"""Interactive workflows for viewing and maintaining saved quizzes."""

from __future__ import annotations

from quiz_master.console import InputFunction, OutputFunction, ask_choice, confirm, read_question
from quiz_master.models import Quiz
from quiz_master.quiz_service import QuizService, QuizServiceError
from quiz_master.validators import ValidationError


class QuizManager:
    """Present quiz management actions while keeping rules inside QuizService."""

    def __init__(
        self,
        service: QuizService,
        input_fn: InputFunction = input,
        output_fn: OutputFunction = print,
    ) -> None:
        self.service = service
        self.input_fn = input_fn
        self.output_fn = output_fn

    def run(self) -> None:
        """List quizzes and let the user select one to manage."""
        quizzes = self.service.list_quizzes()
        if not quizzes:
            self.output_fn("No quizzes have been created yet.")
            return

        self.output_fn("\n=== Available quizzes ===")
        for index, quiz in enumerate(quizzes, start=1):
            self.output_fn(f"{index}. {quiz.title} ({quiz.category}, {quiz.difficulty}) — {len(quiz.questions)} question(s)")
        self.output_fn("0. Return")
        selected = self.input_fn("Select a quiz number: ").strip()
        if selected == "0":
            return
        try:
            index = int(selected) - 1
            quiz = quizzes[index]
        except (ValueError, IndexError):
            self.output_fn("Invalid quiz selection.")
            return
        self._manage_one(quiz)

    def _manage_one(self, quiz: Quiz) -> None:
        while True:
            quiz = self.service.get_quiz(quiz.quiz_id)
            self.output_fn(f"\n=== Manage: {quiz.title} ===")
            self.output_fn("1. View quiz and questions\n2. Edit quiz details\n3. Add question\n4. Edit question\n5. Delete question\n6. Delete quiz\n0. Return")
            choice = self.input_fn("Choose an action: ").strip()
            try:
                if choice == "1":
                    self._show_quiz(self.service.get_quiz(quiz.quiz_id))
                elif choice == "2":
                    self._edit_details(quiz)
                elif choice == "3":
                    updated = self.service.add_question(quiz.quiz_id, read_question(self.input_fn, self.output_fn))
                    self.output_fn(f"Question added. The quiz now has {len(updated.questions)} question(s).")
                elif choice == "4":
                    self._edit_question(quiz)
                elif choice == "5":
                    self._delete_question(quiz)
                elif choice == "6":
                    if confirm(
                        f"Delete '{quiz.title}'? Historical attempts will be retained",
                        input_fn=self.input_fn,
                        output_fn=self.output_fn,
                    ):
                        self.service.delete_quiz(quiz.quiz_id)
                        self.output_fn("Quiz deleted. Historical attempt records were preserved.")
                        return
                elif choice == "0":
                    return
                else:
                    self.output_fn("Choose a valid menu option.")
            except (ValidationError, QuizServiceError, ValueError) as exc:
                self.output_fn(f"Operation could not be completed: {exc}")

    def _show_quiz(self, quiz: Quiz) -> None:
        self.output_fn(f"\nTitle: {quiz.title}\nDescription: {quiz.description or '—'}\nCategory: {quiz.category}\nDifficulty: {quiz.difficulty}")
        for index, question in enumerate(quiz.questions, start=1):
            self.output_fn(f"\n{index}. {question.prompt} ({question.marks} mark(s))")
            for label, option in question.options.items():
                self.output_fn(f"   {label}. {option}")
            self.output_fn(f"   Correct answer: {question.correct_answer}")

    def _edit_details(self, quiz: Quiz) -> None:
        self.output_fn("Leave a field blank to keep its current value.")
        title = self.input_fn(f"Title [{quiz.title}]: ").strip()
        description = self.input_fn(f"Description [{quiz.description}]: ").strip()
        category = self.input_fn(f"Category [{quiz.category}]: ").strip()
        difficulty = self.input_fn(f"Difficulty [{quiz.difficulty}]: ").strip()
        self.service.update_quiz(
            quiz.quiz_id,
            title=title or None,
            description=description if description else None,
            category=category or None,
            difficulty=difficulty or None,
        )
        self.output_fn("Quiz details updated.")

    def _select_question_id(self, quiz: Quiz) -> str | None:
        for index, question in enumerate(quiz.questions, start=1):
            self.output_fn(f"{index}. {question.prompt}")
        raw = self.input_fn("Question number (0 to cancel): ").strip()
        if raw == "0":
            return None
        try:
            return quiz.questions[int(raw) - 1].question_id
        except (ValueError, IndexError):
            self.output_fn("Invalid question selection.")
            return None

    def _edit_question(self, quiz: Quiz) -> None:
        question_id = self._select_question_id(quiz)
        if question_id is None:
            return
        current = next(item for item in quiz.questions if item.question_id == question_id)
        prompt = self.input_fn(f"Question [{current.prompt}]: ").strip()
        options = {
            label: self.input_fn(f"Option {label} [{current.options[label]}]: ").strip() or current.options[label]
            for label in ("A", "B", "C", "D")
        }
        answer = self.input_fn(f"Correct answer [{current.correct_answer}]: ").strip()
        marks_text = self.input_fn(f"Marks [{current.marks}]: ").strip()
        self.service.update_question(
            quiz.quiz_id,
            question_id,
            prompt=prompt or None,
            options=options if options != current.options else None,
            correct_answer=answer or None,
            marks=int(marks_text) if marks_text else None,
        )
        self.output_fn("Question updated.")

    def _delete_question(self, quiz: Quiz) -> None:
        question_id = self._select_question_id(quiz)
        if question_id is None:
            return
        if confirm("Delete this question?", input_fn=self.input_fn, output_fn=self.output_fn):
            self.service.delete_question(quiz.quiz_id, question_id)
            self.output_fn("Question deleted.")

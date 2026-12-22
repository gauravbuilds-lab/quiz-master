"""Unit tests for quiz management and application business rules."""

import tempfile
import unittest
from pathlib import Path

from quiz_master.models import Question
from quiz_master.quiz_service import QuizNotFoundError, QuizService, QuizServiceError
from quiz_master.storage import CorruptedJSONError, JsonStorage
from quiz_master.validators import ValidationError


def question(prompt: str = "2 + 2?") -> Question:
    return Question(prompt, {"A": "3", "B": "4", "C": "5", "D": "6"}, "B", 2)


class QuizServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.service = QuizService(JsonStorage(Path(self.temp_dir.name)))

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def make_quiz(self, title: str = "Math", category: str = "Mathematics"):
        return self.service.create_quiz(title, [question()], category=category, difficulty="Easy")

    def test_create_and_retrieve_quiz(self) -> None:
        quiz = self.make_quiz()
        self.assertEqual(self.service.get_quiz(quiz.quiz_id).title, "Math")
        self.assertEqual(len(self.service.list_quizzes()), 1)

    def test_duplicate_title_is_rejected_case_insensitively(self) -> None:
        self.make_quiz("Math")
        with self.assertRaises(ValidationError):
            self.make_quiz(" math ")

    def test_update_quiz_metadata(self) -> None:
        quiz = self.make_quiz()
        updated = self.service.update_quiz(
            quiz.quiz_id, title="Algebra", description="Basics", category="Mathematics", difficulty="Hard"
        )
        self.assertEqual((updated.title, updated.description, updated.difficulty), ("Algebra", "Basics", "Hard"))

    def test_duplicate_title_during_update_is_rejected(self) -> None:
        first = self.make_quiz("Math")
        self.make_quiz("Science", "Science")
        with self.assertRaises(ValidationError):
            self.service.update_quiz(first.quiz_id, title="Science")

    def test_add_edit_and_delete_question(self) -> None:
        quiz = self.make_quiz()
        added = self.service.add_question(quiz.quiz_id, question("3 + 3?"))
        self.assertEqual(len(added.questions), 2)
        target = added.questions[1]
        self.service.update_question(quiz.quiz_id, target.question_id, prompt="What is 6?", correct_answer="C", marks=3)
        changed = self.service.get_quiz(quiz.quiz_id).questions[1]
        self.assertEqual(changed.question_id, target.question_id)
        self.assertEqual((changed.prompt, changed.correct_answer, changed.marks), ("What is 6?", "C", 3))
        self.service.delete_question(quiz.quiz_id, target.question_id)
        self.assertEqual(len(self.service.get_quiz(quiz.quiz_id).questions), 1)

    def test_cannot_delete_the_last_question(self) -> None:
        quiz = self.make_quiz()
        with self.assertRaises(ValidationError):
            self.service.delete_question(quiz.quiz_id, quiz.questions[0].question_id)

    def test_question_id_duplicate_is_rejected(self) -> None:
        quiz = self.make_quiz()
        duplicate = question("duplicate id")
        duplicate.question_id = quiz.questions[0].question_id
        with self.assertRaises(ValidationError):
            self.service.add_question(quiz.quiz_id, duplicate)

    def test_attempt_snapshots_survive_quiz_edit_and_deletion(self) -> None:
        quiz = self.make_quiz()
        attempt = self.service.record_attempt(quiz.quiz_id, {quiz.questions[0].question_id: "B"})
        self.service.update_quiz(quiz.quiz_id, title="Renamed", category="New Category")
        self.service.update_question(quiz.quiz_id, quiz.questions[0].question_id, prompt="Changed?", correct_answer="A")
        self.service.delete_quiz(quiz.quiz_id)

        restored = self.service.get_attempt(attempt.attempt_id)
        self.assertEqual(restored.quiz_title, "Math")
        self.assertEqual(restored.quiz_category, "Mathematics")
        self.assertEqual(restored.questions[0].prompt, "2 + 2?")
        self.assertEqual(restored.questions[0].correct_answer, "B")
        self.assertEqual(restored.score, 2)
        self.assertEqual(self.service.list_quizzes(), [])
        self.assertEqual(len(self.service.list_attempts()), 1)

    def test_attempt_requires_valid_answers(self) -> None:
        quiz = self.make_quiz()
        with self.assertRaises(ValidationError):
            self.service.record_attempt(quiz.quiz_id, {quiz.questions[0].question_id: "E"})
        with self.assertRaises(ValidationError):
            self.service.record_attempt(quiz.quiz_id, {"unknown-question": "A"})

    def test_attempt_saves_unanswered_questions(self) -> None:
        quiz = self.service.create_quiz("Two", [question("Q1"), question("Q2")])
        attempt = self.service.record_attempt(quiz.quiz_id, {quiz.questions[0].question_id: None})
        self.assertEqual((attempt.correct_count, attempt.unanswered_count), (0, 2))

    def test_unknown_quiz_and_question_raise_clear_errors(self) -> None:
        with self.assertRaises(QuizNotFoundError):
            self.service.get_quiz("missing")
        quiz = self.make_quiz()
        with self.assertRaises(QuizNotFoundError):
            self.service.update_question(quiz.quiz_id, "missing", prompt="New")

    def test_storage_errors_are_not_swallowed(self) -> None:
        quiz = self.make_quiz()
        self.service.storage.quizzes_path.write_text("{bad json", encoding="utf-8")
        with self.assertRaises(CorruptedJSONError):
            self.service.list_quizzes()


if __name__ == "__main__":
    unittest.main()

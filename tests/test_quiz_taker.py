"""Tests for interactive quiz participation."""

import tempfile
import unittest
from pathlib import Path

from quiz_master.models import Question
from quiz_master.quiz_service import QuizService
from quiz_master.quiz_taker import QuizTaker
from quiz_master.storage import JsonStorage


class QuizTakerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.service = QuizService(JsonStorage(Path(self.temp_dir.name)))
        self.quiz = self.service.create_quiz(
            "Basics",
            [
                Question("2 + 2?", {"A": "3", "B": "4", "C": "5", "D": "6"}, "B", 2),
                Question("Capital of Japan?", {"A": "Seoul", "B": "Beijing", "C": "Tokyo", "D": "Lima"}, "C"),
            ],
        )
        self.output: list[str] = []

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def taker(self, answers: list[str]) -> QuizTaker:
        values = iter(answers)
        return QuizTaker(self.service, lambda _prompt: next(values), self.output.append)

    def test_completed_attempt_is_graded_and_saved(self) -> None:
        attempt = self.taker(["b", "C"]).take_quiz(self.quiz.quiz_id)
        self.assertIsNotNone(attempt)
        assert attempt is not None
        self.assertEqual((attempt.score, attempt.total_marks, attempt.percentage), (3, 3, 100.0))
        self.assertEqual(len(self.service.list_attempts()), 1)
        self.assertIn("Completed!", self.output[-1])

    def test_invalid_input_is_reprompted(self) -> None:
        attempt = self.taker(["X", "B", "C"]).take_quiz(self.quiz.quiz_id)
        self.assertIsNotNone(attempt)
        self.assertTrue(any("Invalid answer" in line for line in self.output))

    def test_skipped_question_is_saved_as_unanswered(self) -> None:
        attempt = self.taker(["S", "C"]).take_quiz(self.quiz.quiz_id)
        assert attempt is not None
        self.assertEqual(attempt.unanswered_count, 1)
        self.assertEqual(attempt.correct_count, 1)

    def test_quit_does_not_save_partial_attempt(self) -> None:
        attempt = self.taker(["B", "Q"]).take_quiz(self.quiz.quiz_id)
        self.assertIsNone(attempt)
        self.assertEqual(self.service.list_attempts(), [])

    def test_end_of_input_exits_safely(self) -> None:
        taker = QuizTaker(self.service, lambda _prompt: (_ for _ in ()).throw(EOFError()), self.output.append)
        self.assertIsNone(taker.take_quiz(self.quiz.quiz_id))
        self.assertEqual(self.service.list_attempts(), [])


if __name__ == "__main__":
    unittest.main()

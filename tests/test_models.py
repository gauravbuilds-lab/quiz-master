"""Tests for the application's dataclass models."""

import unittest

from quiz_master.models import AttemptQuestion, Question, Quiz, QuizAttempt


class QuestionModelTests(unittest.TestCase):
    def test_question_generates_unique_ids(self) -> None:
        first = Question("Q1?", {"A": "1", "B": "2", "C": "3", "D": "4"}, "A")
        second = Question("Q2?", {"A": "1", "B": "2", "C": "3", "D": "4"}, "B")
        self.assertNotEqual(first.question_id, second.question_id)
        self.assertEqual(first.marks, 1)

    def test_question_serialization_round_trip(self) -> None:
        question = Question("Capital of France?", {"A": "Paris", "B": "Rome", "C": "Oslo", "D": "Lima"}, "A", 2)
        restored = Question.from_dict(question.to_dict())
        self.assertEqual(restored, question)


class QuizModelTests(unittest.TestCase):
    def test_quiz_serialization_round_trip(self) -> None:
        question = Question("2 + 2?", {"A": "3", "B": "4", "C": "5", "D": "6"}, "B")
        quiz = Quiz("Math Basics", [question], category="Mathematics", difficulty="Easy")
        restored = Quiz.from_dict(quiz.to_dict())
        self.assertEqual(restored, quiz)
        self.assertEqual(restored.questions[0].question_id, question.question_id)

    def test_quiz_defaults_to_an_independent_questions_list(self) -> None:
        first = Quiz("First")
        second = Quiz("Second")
        first.questions.append(Question("Q?", {"A": "a", "B": "b", "C": "c", "D": "d"}, "A"))
        self.assertEqual(second.questions, [])


class QuizAttemptModelTests(unittest.TestCase):
    def setUp(self) -> None:
        self.snapshot = AttemptQuestion(
            question_id="q-1",
            prompt="Original wording?",
            options={"A": "One", "B": "Two", "C": "Three", "D": "Four"},
            correct_answer="B",
            marks=2,
            selected_answer="B",
        )
        self.attempt = QuizAttempt(
            quiz_id="quiz-1",
            quiz_title="Original quiz title",
            questions=[
                self.snapshot,
                AttemptQuestion("q-2", "Second?", {"A": "a", "B": "b", "C": "c", "D": "d"}, "A", 1, "D"),
                AttemptQuestion("q-3", "Third?", {"A": "a", "B": "b", "C": "c", "D": "d"}, "C", 1, None),
            ],
            started_at="2026-12-22T10:00:00+00:00",
            completed_at="2026-12-22T10:05:00+00:00",
        )

    def test_attempt_calculates_score_and_answer_counts(self) -> None:
        self.assertEqual(self.attempt.score, 2)
        self.assertEqual(self.attempt.total_marks, 4)
        self.assertEqual(self.attempt.percentage, 50.0)
        self.assertEqual(self.attempt.correct_count, 1)
        self.assertEqual(self.attempt.incorrect_count, 1)
        self.assertEqual(self.attempt.unanswered_count, 1)

    def test_snapshot_is_independent_of_later_source_question_edits(self) -> None:
        source = Question(
            "Original wording?",
            {"A": "One", "B": "Two", "C": "Three", "D": "Four"},
            "B",
            2,
        )
        snapshot = AttemptQuestion.from_question(source, selected_answer="B")

        source.prompt = "Edited wording?"
        source.options["B"] = "Changed option"
        source.correct_answer = "A"
        source.marks = 10

        self.assertEqual(snapshot.prompt, "Original wording?")
        self.assertEqual(snapshot.options["B"], "Two")
        self.assertEqual(snapshot.correct_answer, "B")
        self.assertEqual(snapshot.marks, 2)
        self.assertTrue(snapshot.is_correct)

    def test_answer_comparison_is_case_insensitive(self) -> None:
        lower_case_answer = AttemptQuestion(
            question_id="q-lower",
            prompt="Case test?",
            options={"A": "a", "B": "b", "C": "c", "D": "d"},
            correct_answer="b",
            marks=1,
            selected_answer="B",
        )
        self.assertTrue(lower_case_answer.is_correct)

    def test_attempt_serialization_preserves_question_snapshots(self) -> None:
        restored = QuizAttempt.from_dict(self.attempt.to_dict())
        self.assertEqual(restored, self.attempt)
        self.assertEqual(restored.questions[0].prompt, "Original wording?")
        self.assertEqual(restored.questions[0].correct_answer, "B")

    def test_zero_mark_attempt_has_zero_percentage(self) -> None:
        empty = QuizAttempt("q", "Empty", [], "start", "end")
        self.assertEqual(empty.percentage, 0.0)


if __name__ == "__main__":
    unittest.main()

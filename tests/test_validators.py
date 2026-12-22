"""Tests for quiz and question input validation."""

import unittest

from quiz_master.models import Question, Quiz
from quiz_master.validators import (
    ValidationError,
    validate_category,
    validate_correct_answer,
    validate_difficulty,
    validate_marks,
    validate_options,
    validate_question,
    validate_quiz,
    validate_quiz_title,
)


class TextValidationTests(unittest.TestCase):
    def test_title_is_trimmed(self) -> None:
        self.assertEqual(validate_quiz_title("  Python Basics  "), "Python Basics")

    def test_duplicate_title_is_case_insensitive(self) -> None:
        with self.assertRaises(ValidationError):
            validate_quiz_title("python basics", ["Python Basics"])

    def test_empty_title_is_rejected(self) -> None:
        for title in ("", "  ", None):
            with self.subTest(title=title), self.assertRaises(ValidationError):
                validate_quiz_title(title)  # type: ignore[arg-type]

    def test_category_is_trimmed_and_required(self) -> None:
        self.assertEqual(validate_category("  Data Science "), "Data Science")
        with self.assertRaises(ValidationError):
            validate_category(" ")

    def test_difficulty_is_normalized(self) -> None:
        self.assertEqual(validate_difficulty("hARD"), "Hard")
        with self.assertRaises(ValidationError):
            validate_difficulty("Very Hard")


class QuestionValidationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.options = {"A": "One", "B": "Two", "C": "Three", "D": "Four"}

    def test_valid_question_is_accepted(self) -> None:
        validate_question("Choose one", self.options, "b", 3)
        self.assertEqual(validate_correct_answer(" b "), "B")

    def test_options_must_have_exactly_four_labels(self) -> None:
        with self.assertRaises(ValidationError):
            validate_options({"A": "One", "B": "Two", "C": "Three"})
        with self.assertRaises(ValidationError):
            validate_options({"A": "One", "B": "Two", "C": "Three", "E": "Five"})

    def test_option_text_cannot_be_blank(self) -> None:
        invalid = dict(self.options, C="  ")
        with self.assertRaises(ValidationError):
            validate_options(invalid)

    def test_correct_answer_must_be_a_through_d(self) -> None:
        for answer in ("E", "1", "", None):
            with self.subTest(answer=answer), self.assertRaises(ValidationError):
                validate_correct_answer(answer)  # type: ignore[arg-type]

    def test_marks_must_be_positive_integer_not_boolean(self) -> None:
        for marks in (0, -1, 1.5, True, "2"):
            with self.subTest(marks=marks), self.assertRaises(ValidationError):
                validate_marks(marks)  # type: ignore[arg-type]
        self.assertEqual(validate_marks(5), 5)

    def test_question_prompt_cannot_be_empty(self) -> None:
        with self.assertRaises(ValidationError):
            validate_question(" ", self.options, "A")


class QuizValidationTests(unittest.TestCase):
    def make_quiz(self) -> Quiz:
        question = Question("2 + 2?", {"A": "3", "B": "4", "C": "5", "D": "6"}, "B")
        return Quiz("Math Basics", [question], category="Mathematics", difficulty="Easy")

    def test_complete_quiz_is_accepted(self) -> None:
        validate_quiz(self.make_quiz(), existing_titles=["Python Basics"])

    def test_quiz_must_contain_at_least_one_question(self) -> None:
        with self.assertRaises(ValidationError):
            validate_quiz(Quiz("Empty Quiz"))

    def test_quiz_title_must_be_unique(self) -> None:
        with self.assertRaises(ValidationError):
            validate_quiz(self.make_quiz(), existing_titles=["math basics"])

    def test_quiz_id_must_be_unique(self) -> None:
        quiz = self.make_quiz()
        with self.assertRaises(ValidationError):
            validate_quiz(quiz, existing_quiz_ids=[quiz.quiz_id])

    def test_quiz_rejects_duplicate_question_ids(self) -> None:
        quiz = self.make_quiz()
        original = quiz.questions[0]
        duplicate = Question("Another?", {"A": "a", "B": "b", "C": "c", "D": "d"}, "A", question_id=original.question_id)
        quiz.questions.append(duplicate)
        with self.assertRaises(ValidationError):
            validate_quiz(quiz)

    def test_quiz_rejects_invalid_difficulty(self) -> None:
        quiz = self.make_quiz()
        quiz.difficulty = "Expert"
        with self.assertRaises(ValidationError):
            validate_quiz(quiz)


if __name__ == "__main__":
    unittest.main()

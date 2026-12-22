"""Tests for analytics, historical reporting and CSV exports."""

import csv
import tempfile
import unittest
from pathlib import Path

from quiz_master.models import AttemptQuestion, QuizAttempt
from quiz_master.performance_analyser import PerformanceAnalyser


def attempt(
    attempt_id: str,
    percentage_label: str,
    selected: str | None,
    completed: str,
    category: str = "Mathematics",
) -> QuizAttempt:
    questions = [
        AttemptQuestion("q1", "2 + 2?", {"A": "3", "B": "4", "C": "5", "D": "6"}, "B", 2, selected),
        AttemptQuestion("q2", "3 + 3?", {"A": "5", "B": "6", "C": "7", "D": "8"}, "B", 1, "A"),
    ]
    return QuizAttempt(
        quiz_id="quiz-1", quiz_title="Math Quiz", questions=questions,
        started_at=completed, completed_at=completed, quiz_category=category,
        attempt_id=attempt_id,
    )


class PerformanceAnalyserTests(unittest.TestCase):
    def setUp(self) -> None:
        self.attempts = [
            attempt("a1", "first", "B", "2026-01-01T10:00:00+00:00"),
            attempt("a2", "second", "A", "2026-01-02T10:00:00+00:00", "Science"),
            attempt("a3", "third", None, "2026-01-03T10:00:00+00:00"),
        ]
        self.analyser = PerformanceAnalyser(self.attempts)

    def test_empty_history_is_handled(self) -> None:
        analyser = PerformanceAnalyser([])
        summary = analyser.overall_summary()
        self.assertEqual(summary["attempt_count"], 0)
        self.assertIsNone(summary["highest_percentage"])
        self.assertIsNone(summary["highest_score"])
        self.assertEqual(analyser.quiz_wise_performance(), [])
        self.assertEqual(analyser.question_wise_accuracy(), [])
        self.assertEqual(analyser.performance_trends(), [])

    def test_individual_report_contains_score_counts(self) -> None:
        report = self.analyser.individual_report("a1")
        self.assertEqual(report["score"], 2)
        self.assertEqual(report["total_marks"], 3)
        self.assertEqual(report["correct_count"], 1)
        self.assertEqual(report["incorrect_count"], 1)
        self.assertEqual(len(report["question_details"]), 2)
        self.assertEqual(report["question_details"][0]["marks_earned"], 2)
        with self.assertRaises(ValueError):
            self.analyser.individual_report("missing")

    def test_overall_average_highest_lowest_and_counts(self) -> None:
        summary = self.analyser.overall_summary()
        self.assertEqual(summary["attempt_count"], 3)
        self.assertAlmostEqual(summary["average_percentage"], (200 / 3 + 0 + 0) / 3)
        self.assertAlmostEqual(summary["highest_percentage"], 200 / 3)
        self.assertAlmostEqual(summary["lowest_percentage"], 0.0)
        self.assertEqual(summary["highest_score"], 2)
        self.assertEqual(summary["lowest_score"], 0)
        self.assertEqual(summary["total_correct"], 1)
        self.assertEqual(summary["total_incorrect"], 4)
        self.assertEqual(summary["total_unanswered"], 1)

    def test_quiz_and_category_wise_performance(self) -> None:
        quiz_rows = self.analyser.quiz_wise_performance()
        self.assertEqual(len(quiz_rows), 1)
        self.assertEqual(quiz_rows[0]["attempt_count"], 3)
        categories = {row["category"]: row["attempt_count"] for row in self.analyser.category_wise_performance()}
        self.assertEqual(categories, {"Mathematics": 2, "Science": 1})

    def test_question_accuracy_and_most_missed(self) -> None:
        rows = self.analyser.question_wise_accuracy()
        first = next(row for row in rows if row["question_id"] == "q1")
        self.assertEqual((first["correct_count"], first["incorrect_count"], first["unanswered_count"]), (1, 1, 1))
        missed = self.analyser.most_missed_questions(limit=1)
        self.assertEqual(missed[0]["question_id"], "q2")
        with self.assertRaises(ValueError):
            self.analyser.most_missed_questions(0)

    def test_edited_question_versions_are_separated(self) -> None:
        edited = QuizAttempt(
            quiz_id="quiz-1", quiz_title="Math Quiz",
            questions=[AttemptQuestion("q1", "Updated prompt", {"A": "a", "B": "b", "C": "c", "D": "d"}, "A", 1, "A")],
            started_at="2026-01-04T10:00:00+00:00", completed_at="2026-01-04T10:00:00+00:00",
        )
        analyser = PerformanceAnalyser([self.attempts[0], edited])
        versions = [row for row in analyser.question_wise_accuracy() if row["question_id"] == "q1"]
        self.assertEqual(len(versions), 2)
        self.assertNotEqual(versions[0]["prompt"], versions[1]["prompt"])

    def test_performance_trends_are_chronological(self) -> None:
        trend = self.analyser.performance_trends()
        self.assertEqual([item["attempt_id"] for item in trend], ["a1", "a2", "a3"])
        self.assertGreaterEqual(trend[1]["running_average_percentage"], trend[2]["running_average_percentage"])

    def test_csv_exports_have_headers_and_expected_rows(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            history = self.analyser.export_attempt_history_csv(Path(directory) / "nested" / "history.csv")
            report = self.analyser.export_performance_report_csv(Path(directory) / "report.csv")
            with history.open(encoding="utf-8", newline="") as handle:
                history_rows = list(csv.DictReader(handle))
            with report.open(encoding="utf-8", newline="") as handle:
                report_rows = list(csv.DictReader(handle))
            self.assertEqual(len(history_rows), 3)
            self.assertEqual(history_rows[0]["quiz_title"], "Math Quiz")
            self.assertTrue({"quiz", "category", "question"}.issubset({row["report_type"] for row in report_rows}))


if __name__ == "__main__":
    unittest.main()

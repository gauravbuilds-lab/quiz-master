"""Attempt analytics and CSV exports using saved historical snapshots."""

from __future__ import annotations

import csv
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

from quiz_master.models import QuizAttempt


class PerformanceAnalyser:
    """Calculate reports from completed attempts without changing stored data."""

    def __init__(self, attempts: list[QuizAttempt]) -> None:
        self.attempts = list(attempts)

    def individual_report(self, attempt_id: str) -> dict[str, Any]:
        """Return a detailed report for one attempt."""
        for attempt in self.attempts:
            if attempt.attempt_id == attempt_id:
                report = self._attempt_row(attempt)
                report["question_details"] = [
                    {
                        "question_id": question.question_id,
                        "prompt": question.prompt,
                        "options": dict(question.options),
                        "correct_answer": question.correct_answer,
                        "selected_answer": question.selected_answer,
                        "marks_available": question.marks,
                        "marks_earned": question.marks if question.is_correct else 0,
                        "is_correct": question.is_correct,
                    }
                    for question in attempt.questions
                ]
                return report
        raise ValueError(f"No attempt exists with ID {attempt_id!r}.")

    def overall_summary(self) -> dict[str, Any]:
        """Return overall statistics, with safe None values when no attempts exist."""
        if not self.attempts:
            return {
                "attempt_count": 0,
                "average_score": 0.0,
                "average_percentage": 0.0,
                "highest_percentage": None,
                "lowest_percentage": None,
                "highest_score": None,
                "lowest_score": None,
                "total_correct": 0,
                "total_incorrect": 0,
                "total_unanswered": 0,
            }
        percentages = [attempt.percentage for attempt in self.attempts]
        return {
            "attempt_count": len(self.attempts),
            "average_score": sum(attempt.score for attempt in self.attempts) / len(self.attempts),
            "average_percentage": sum(percentages) / len(percentages),
            "highest_percentage": max(percentages),
            "lowest_percentage": min(percentages),
            "highest_score": max(attempt.score for attempt in self.attempts),
            "lowest_score": min(attempt.score for attempt in self.attempts),
            "total_correct": sum(attempt.correct_count for attempt in self.attempts),
            "total_incorrect": sum(attempt.incorrect_count for attempt in self.attempts),
            "total_unanswered": sum(attempt.unanswered_count for attempt in self.attempts),
        }

    def quiz_wise_performance(self) -> list[dict[str, Any]]:
        """Aggregate attempts by quiz ID, retaining the historical quiz title."""
        groups: dict[str, list[QuizAttempt]] = defaultdict(list)
        for attempt in self.attempts:
            groups[attempt.quiz_id].append(attempt)
        return [self._group_row("quiz_id", key, group, group[0].quiz_title) for key, group in groups.items()]

    def category_wise_performance(self) -> list[dict[str, Any]]:
        """Aggregate attempts using the category captured at attempt time."""
        groups: dict[str, list[QuizAttempt]] = defaultdict(list)
        for attempt in self.attempts:
            groups[attempt.quiz_category or "Uncategorized"].append(attempt)
        return [self._group_row("category", key, group, key) for key, group in groups.items()]

    def question_wise_accuracy(self) -> list[dict[str, Any]]:
        """Report correctness per question version across all saved attempts."""
        groups: dict[tuple[str, str, str], list[tuple[QuizAttempt, Any]]] = defaultdict(list)
        for attempt in self.attempts:
            for question in attempt.questions:
                key = (attempt.quiz_id, question.question_id, question.prompt)
                groups[key].append((attempt, question))

        reports: list[dict[str, Any]] = []
        for (quiz_id, question_id, prompt), rows in groups.items():
            answered = sum(question.is_answered for _, question in rows)
            correct = sum(question.is_correct for _, question in rows)
            incorrect = answered - correct
            reports.append({
                "quiz_id": quiz_id,
                "question_id": question_id,
                "prompt": prompt,
                "appearances": len(rows),
                "answered_count": answered,
                "correct_count": correct,
                "incorrect_count": incorrect,
                "unanswered_count": len(rows) - answered,
                "accuracy_percentage": (correct / answered * 100) if answered else 0.0,
            })
        return sorted(reports, key=lambda item: (item["quiz_id"], item["prompt"].casefold()))

    def most_missed_questions(self, limit: int = 5) -> list[dict[str, Any]]:
        """Return questions with the most incorrect responses, highest first."""
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise ValueError("Limit must be a positive integer.")
        return sorted(
            self.question_wise_accuracy(),
            key=lambda item: (item["incorrect_count"], -item["accuracy_percentage"]),
            reverse=True,
        )[:limit]

    def performance_trends(self) -> list[dict[str, Any]]:
        """Return chronological attempt scores and a running average percentage."""
        ordered = sorted(self.attempts, key=lambda attempt: self._timestamp_key(attempt.completed_at))
        trend: list[dict[str, Any]] = []
        total = 0.0
        for index, attempt in enumerate(ordered, start=1):
            total += attempt.percentage
            trend.append({
                "attempt_id": attempt.attempt_id,
                "quiz_title": attempt.quiz_title,
                "completed_at": attempt.completed_at,
                "percentage": attempt.percentage,
                "running_average_percentage": total / index,
            })
        return trend

    def export_attempt_history_csv(self, destination: str | Path) -> Path:
        """Export one row per attempt with score and answer-count details."""
        fields = [
            "attempt_id", "quiz_id", "quiz_title", "category", "started_at",
            "completed_at", "score", "total_marks", "percentage", "correct_count",
            "incorrect_count", "unanswered_count",
        ]
        return self._write_csv(destination, fields, [self._attempt_row(item) for item in self.attempts])

    def export_performance_report_csv(self, destination: str | Path) -> Path:
        """Export quiz, category and question analysis rows in one CSV report."""
        fields = [
            "report_type", "name", "quiz_id", "question_id", "prompt", "attempt_count",
            "average_percentage", "appearances", "answered_count", "correct_count",
            "incorrect_count", "unanswered_count", "accuracy_percentage",
        ]
        rows: list[dict[str, Any]] = []
        for item in self.quiz_wise_performance():
            rows.append({
                "report_type": "quiz", "name": item["name"], "quiz_id": item["quiz_id"],
                "attempt_count": item["attempt_count"], "average_percentage": item["average_percentage"],
            })
        for item in self.category_wise_performance():
            rows.append({
                "report_type": "category", "name": item["name"],
                "attempt_count": item["attempt_count"], "average_percentage": item["average_percentage"],
            })
        for item in self.question_wise_accuracy():
            rows.append({"report_type": "question", **item})
        return self._write_csv(destination, fields, rows)

    @staticmethod
    def _attempt_row(attempt: QuizAttempt) -> dict[str, Any]:
        return {
            "attempt_id": attempt.attempt_id,
            "quiz_id": attempt.quiz_id,
            "quiz_title": attempt.quiz_title,
            "category": attempt.quiz_category,
            "started_at": attempt.started_at,
            "completed_at": attempt.completed_at,
            "score": attempt.score,
            "total_marks": attempt.total_marks,
            "percentage": round(attempt.percentage, 2),
            "correct_count": attempt.correct_count,
            "incorrect_count": attempt.incorrect_count,
            "unanswered_count": attempt.unanswered_count,
        }

    @staticmethod
    def _group_row(key_name: str, key: str, group: list[QuizAttempt], display_name: str) -> dict[str, Any]:
        return {
            key_name: key,
            "name": display_name,
            "attempt_count": len(group),
            "average_score": sum(item.score for item in group) / len(group),
            "average_percentage": sum(item.percentage for item in group) / len(group),
            "highest_percentage": max(item.percentage for item in group),
            "lowest_percentage": min(item.percentage for item in group),
            "highest_score": max(item.score for item in group),
            "lowest_score": min(item.score for item in group),
        }

    @staticmethod
    def _timestamp_key(value: str) -> datetime:
        try:
            parsed = datetime.fromisoformat(value)
            return parsed.replace(tzinfo=None) if parsed.tzinfo else parsed
        except (TypeError, ValueError):
            return datetime.min

    @staticmethod
    def _write_csv(destination: str | Path, fields: list[str], rows: list[dict[str, Any]]) -> Path:
        path = Path(destination).expanduser().resolve()
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(rows)
        return path

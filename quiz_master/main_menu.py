"""Top-level command-line menu for Quiz Master."""

from __future__ import annotations

from pathlib import Path

from quiz_master.console import InputFunction, OutputFunction
from quiz_master.performance_analyser import PerformanceAnalyser
from quiz_master.quiz_creator import QuizCreator
from quiz_master.quiz_manager import QuizManager
from quiz_master.quiz_service import QuizService, QuizServiceError
from quiz_master.quiz_taker import QuizTaker
from quiz_master.storage import JsonStorage, StorageError


class MainMenu:
    """Coordinate the application's interactive feature modules."""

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
        """Start the main menu and continue until the user exits."""
        self.output_fn("\n================================")
        self.output_fn("           QUIZ MASTER")
        self.output_fn("================================")
        while True:
            self.output_fn(
                "\n1. Create a quiz\n2. Manage quizzes\n3. Attempt a quiz\n"
                "4. Performance analysis\n5. Exit"
            )
            choice = self.input_fn("Choose an option: ").strip()
            try:
                if choice == "1":
                    QuizCreator(self.service, self.input_fn, self.output_fn).create()
                elif choice == "2":
                    QuizManager(self.service, self.input_fn, self.output_fn).run()
                elif choice == "3":
                    self._attempt_quiz()
                elif choice == "4":
                    self._performance_menu()
                elif choice == "5":
                    self.output_fn("Thank you for using Quiz Master.")
                    return
                else:
                    self.output_fn("Invalid choice. Enter a number from 1 to 5.")
            except (StorageError, QuizServiceError, ValueError) as exc:
                self.output_fn(f"The operation could not be completed: {exc}")

    def _choose_quiz(self):
        quizzes = self.service.list_quizzes()
        if not quizzes:
            self.output_fn("No quizzes are available. Create a quiz first.")
            return None
        for index, quiz in enumerate(quizzes, start=1):
            self.output_fn(f"{index}. {quiz.title} — {quiz.category} ({len(quiz.questions)} questions)")
        raw = self.input_fn("Select a quiz number (0 to cancel): ").strip()
        if raw == "0":
            return None
        try:
            return quizzes[int(raw) - 1]
        except (ValueError, IndexError):
            self.output_fn("Invalid quiz selection.")
            return None

    def _attempt_quiz(self) -> None:
        quiz = self._choose_quiz()
        if quiz is not None:
            QuizTaker(self.service, self.input_fn, self.output_fn).take_quiz(quiz.quiz_id)

    def _performance_menu(self) -> None:
        attempts = self.service.list_attempts()
        analyser = PerformanceAnalyser(attempts)
        while True:
            self.output_fn(
                "\n=== Performance analysis ===\n1. Overall summary\n"
                "2. Individual attempt report\n3. Quiz-wise performance\n"
                "4. Category-wise performance\n5. Question accuracy / most missed\n"
                "6. Export CSV reports\n0. Return"
            )
            choice = self.input_fn("Choose an option: ").strip()
            if choice == "0":
                return
            if choice == "1":
                self._show_summary(analyser.overall_summary())
            elif choice == "2":
                if not attempts:
                    self.output_fn("There are no saved attempts yet.")
                    continue
                for index, attempt in enumerate(attempts, start=1):
                    self.output_fn(f"{index}. {attempt.quiz_title} — {attempt.percentage:.1f}% — {attempt.completed_at}")
                raw = self.input_fn("Select an attempt number (0 to cancel): ").strip()
                if raw == "0":
                    continue
                try:
                    attempt = attempts[int(raw) - 1]
                    self.output_fn(str(analyser.individual_report(attempt.attempt_id)))
                except (ValueError, IndexError):
                    self.output_fn("Invalid attempt selection.")
            elif choice == "3":
                self._show_rows(analyser.quiz_wise_performance())
            elif choice == "4":
                self._show_rows(analyser.category_wise_performance())
            elif choice == "5":
                self._show_rows(analyser.question_wise_accuracy())
                self.output_fn("Most missed questions:")
                self._show_rows(analyser.most_missed_questions())
            elif choice == "6":
                if not attempts:
                    self.output_fn("There are no attempts to export.")
                    continue
                directory = Path(self.input_fn("Export folder [exports]: ").strip() or "exports")
                history = analyser.export_attempt_history_csv(directory / "attempt_history.csv")
                report = analyser.export_performance_report_csv(directory / "performance_report.csv")
                self.output_fn(f"CSV exports saved:\n- {history}\n- {report}")
            else:
                self.output_fn("Choose a valid menu option.")

    def _show_summary(self, summary: dict) -> None:
        if summary["attempt_count"] == 0:
            self.output_fn("No attempts have been completed yet.")
            return
        self.output_fn("\nOverall performance")
        self.output_fn(f"Attempts: {summary['attempt_count']}")
        self.output_fn(f"Average score: {summary['average_score']:.2f} marks")
        self.output_fn(f"Average percentage: {summary['average_percentage']:.2f}%")
        self.output_fn(f"Highest percentage: {summary['highest_percentage']:.2f}%")
        self.output_fn(f"Lowest percentage: {summary['lowest_percentage']:.2f}%")
        self.output_fn(
            f"Correct: {summary['total_correct']}, incorrect: {summary['total_incorrect']}, "
            f"unanswered: {summary['total_unanswered']}"
        )

    def _show_rows(self, rows: list[dict]) -> None:
        if not rows:
            self.output_fn("No data available.")
            return
        for row in rows:
            self.output_fn(" | ".join(f"{key}: {value}" for key, value in row.items()))


def run_app(
    data_dir: str | Path | None = None,
    *,
    load_sample: bool = False,
    input_fn: InputFunction = input,
    output_fn: OutputFunction = print,
) -> None:
    """Build the application dependencies and run the command-line interface."""
    storage = JsonStorage(data_dir)
    if load_sample and not storage.load_quizzes():
        sample_records = storage.load_sample_quizzes()
        if sample_records:
            storage.save_quizzes(sample_records)
            output_fn(f"Loaded {len(sample_records)} sample quiz/zes into {storage.data_dir}.")
    MainMenu(QuizService(storage), input_fn, output_fn).run()

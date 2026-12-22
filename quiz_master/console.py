"""Reusable, testable command-line input helpers."""

from __future__ import annotations

from collections.abc import Callable, Iterable

from quiz_master.models import Question
from quiz_master.validators import OPTION_LABELS, ValidationError, validate_question

InputFunction = Callable[[str], str]
OutputFunction = Callable[[str], None]


def read_question(input_fn: InputFunction = input, output_fn: OutputFunction = print) -> Question:
    """Prompt for a complete multiple-choice question and validate it."""
    while True:
        prompt = input_fn("Question text: ").strip()
        options = {label: input_fn(f"Option {label}: ").strip() for label in OPTION_LABELS}
        correct = input_fn("Correct option (A-D): ").strip().upper()
        marks_text = input_fn("Marks [1]: ").strip()
        try:
            marks = int(marks_text) if marks_text else 1
            validate_question(prompt, options, correct, marks)
            return Question(prompt, options, correct, marks)
        except (ValueError, ValidationError) as exc:
            output_fn(f"Invalid question: {exc} Please enter the question again.")


def ask_choice(
    prompt: str,
    choices: Iterable[str],
    *,
    input_fn: InputFunction = input,
    output_fn: OutputFunction = print,
) -> str:
    """Read a case-insensitive choice from an explicit set of allowed values."""
    allowed = {choice.casefold(): choice for choice in choices}
    while True:
        answer = input_fn(prompt).strip().casefold()
        if answer in allowed:
            return allowed[answer]
        output_fn(f"Choose one of: {', '.join(allowed.values())}.")


def confirm(
    prompt: str,
    *,
    input_fn: InputFunction = input,
    output_fn: OutputFunction = print,
) -> bool:
    """Ask for an explicit yes/no confirmation; default is no."""
    answer = ask_choice(
        f"{prompt} [y/N]: ",
        ("y", "yes", "n", "no", ""),
        input_fn=input_fn,
        output_fn=output_fn,
    )
    return answer in {"y", "yes"}

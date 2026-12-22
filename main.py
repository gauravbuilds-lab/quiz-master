"""Launch Quiz Master from the command line."""

from __future__ import annotations

import argparse

from quiz_master.main_menu import run_app


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="A local command-line quiz management system.")
    parser.add_argument("--data-dir", help="Optional data directory (default: project data/).")
    parser.add_argument(
        "--load-sample",
        action="store_true",
        help="Load bundled sample quizzes if the selected data directory has no quizzes.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    try:
        run_app(data_dir=args.data_dir, load_sample=args.load_sample)
    except KeyboardInterrupt:
        print("\nQuiz Master closed safely.")


if __name__ == "__main__":
    main()

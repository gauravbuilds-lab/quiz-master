# Quiz Master

A modular, single-user command-line quiz management system written in Python. Create and manage multiple-choice quizzes, attempt them, review performance, and export CSV reports. Quiz definitions and completed attempts are stored locally as JSON.

## Features

- Create quizzes with titles, descriptions, categories and difficulty levels.
- Add, edit and remove questions with four options (A–D) and configurable marks.
- Validate quiz titles, question fields, answer keys and marks.
- Attempt quizzes, answer or skip questions, and exit without saving an incomplete attempt.
- Calculate marks, percentages and correct/incorrect/unanswered counts.
- Preserve a complete question-and-answer snapshot for every completed attempt. Historical results remain valid after a quiz or question is edited or deleted.
- Analyse individual attempts, overall performance, quiz/category results, question accuracy, most-missed questions and trends.
- Export attempt history and analytics to CSV.
- Store data in JSON with backups and atomic writes.
- Run the automated test suite locally and in GitHub Actions.

## Requirements

- Python 3.11 or newer
- No third-party Python packages

## Run the application

Clone or download the repository, then open a terminal in the project root:

```bash
python main.py
```

On Windows, `py -3.11 main.py` (or a newer installed Python launcher target) can be used.

To load the bundled demonstration quizzes into the selected data directory on first launch:

```bash
python main.py --load-sample
```

To store application data somewhere other than the project's `data/` directory:

```bash
python main.py --data-dir ./my-local-data
```

The application creates its live `quizzes.json` and `attempts.json` files on first save. Relative data directories are resolved from the project location, not the terminal's current directory.

## Run tests

From the project root:

```bash
python -m compileall -q quiz_master tests main.py
python -m unittest discover -v
```

The tests use temporary directories and isolated records; they do not modify your real quiz or attempt history.

## Project structure

```text
quiz-master/
├── main.py
├── README.md
├── requirements.txt
├── LICENSE
├── .gitignore
├── .github/
│   └── workflows/
│       └── tests.yml
├── quiz_master/
│   ├── __init__.py
│   ├── models.py
│   ├── validators.py
│   ├── storage.py
│   ├── quiz_service.py
│   ├── console.py
│   ├── quiz_creator.py
│   ├── quiz_manager.py
│   ├── quiz_taker.py
│   ├── performance_analyser.py
│   └── main_menu.py
├── data/
│   ├── .gitkeep
│   └── sample_quizzes.json
└── tests/
    ├── __init__.py
    ├── test_models.py
    ├── test_validators.py
    ├── test_storage.py
    ├── test_quiz_service.py
    ├── test_quiz_taker.py
    ├── test_performance.py
    └── test_app_smoke.py
```

## Architecture

- `models.py` defines dataclasses and serialization for quizzes, questions and immutable-in-practice attempt snapshots.
- `validators.py` validates input and complete quiz definitions.
- `storage.py` is the only module responsible for reading and writing application data files. It uses JSON, temporary files, atomic replacement and recoverable backups.
- `quiz_service.py` owns application business rules and coordinates models with storage.
- `console.py` contains reusable terminal input helpers.
- `quiz_creator.py` and `quiz_manager.py` implement quiz authoring and management workflows.
- `quiz_taker.py` runs quizzes and records completed attempts.
- `performance_analyser.py` calculates analytics and creates CSV exports.
- `main_menu.py` connects the feature modules into the CLI.

## Data safety and history

Live user data is intentionally excluded from version control. The `data/sample_quizzes.json` file is demonstration content only. When an existing JSON data file is overwritten, a `.bak` copy is retained. Corrupted files are preserved under a timestamped `.corrupt-...bak` name and an explicit storage error is raised; the application does not silently replace damaged history with an empty collection.

Each completed attempt stores its own question wording, options, answer key, marks, selected answers, quiz title and category. This means later changes to a quiz do not rewrite previous results. Deleting a quiz removes only its current definition; its saved attempts remain available for analysis.

## GitHub Actions

The workflow in `.github/workflows/tests.yml` compiles the code and runs `unittest` on Python 3.11, 3.12 and 3.13 for pushes, pull requests and manual workflow runs.

## License

This project is distributed under the MIT License. See [LICENSE](LICENSE).

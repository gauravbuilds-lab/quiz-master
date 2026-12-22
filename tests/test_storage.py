"""Tests for safe JSON persistence."""

import json
import tempfile
import unittest
import warnings
from pathlib import Path
from unittest.mock import patch

from quiz_master.storage import (
    CorruptedJSONError,
    InvalidDataFormatError,
    JsonStorage,
    StorageError,
    StorageWarning,
)


class JsonStorageTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary_directory.cleanup)
        self.data_dir = Path(self.temporary_directory.name) / "nested" / "data"
        self.storage = JsonStorage(self.data_dir)

    def test_missing_files_return_empty_collections(self) -> None:
        self.assertEqual(self.storage.load_quizzes(), [])
        self.assertEqual(self.storage.load_attempts(), [])
        self.assertFalse(self.storage.quizzes_path.exists())

    def test_quiz_and_attempt_records_round_trip(self) -> None:
        quizzes = [{"quiz_id": "q1", "title": "Python", "questions": []}]
        attempts = [{"attempt_id": "a1", "quiz_id": "q1", "questions": []}]
        self.storage.save_quizzes(quizzes)
        self.storage.save_attempts(attempts)
        self.assertEqual(self.storage.load_quizzes(), quizzes)
        self.assertEqual(self.storage.load_attempts(), attempts)

    def test_empty_file_warns_and_returns_empty_collection(self) -> None:
        self.storage.data_dir.mkdir(parents=True)
        self.storage.quizzes_path.write_text("  \n", encoding="utf-8")
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            self.assertEqual(self.storage.load_quizzes(), [])
        self.assertTrue(any(issubclass(item.category, StorageWarning) for item in caught))

    def test_corrupted_json_is_backed_up_and_not_silently_overwritten(self) -> None:
        self.storage.data_dir.mkdir(parents=True)
        original_text = '{ "not valid": '
        self.storage.quizzes_path.write_text(original_text, encoding="utf-8")

        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            with self.assertRaises(CorruptedJSONError):
                self.storage.load_quizzes()

        backups = list(self.storage.data_dir.glob("quizzes.json.corrupt-*.bak"))
        self.assertEqual(len(backups), 1)
        self.assertEqual(backups[0].read_text(encoding="utf-8"), original_text)
        self.assertEqual(self.storage.quizzes_path.read_text(encoding="utf-8"), original_text)
        self.assertTrue(any(issubclass(item.category, StorageWarning) for item in caught))

        with warnings.catch_warnings(record=True) as save_warnings:
            warnings.simplefilter("always")
            with self.assertRaises(CorruptedJSONError):
                self.storage.save_quizzes([])
        self.assertTrue(any(issubclass(item.category, StorageWarning) for item in save_warnings))
        self.assertEqual(self.storage.quizzes_path.read_text(encoding="utf-8"), original_text)

    def test_wrong_json_structure_is_backed_up_and_rejected(self) -> None:
        self.storage.data_dir.mkdir(parents=True)
        self.storage.quizzes_path.write_text('{"title": "not a list"}', encoding="utf-8")
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            with self.assertRaises(InvalidDataFormatError):
                self.storage.load_quizzes()
        self.assertEqual(len(list(self.storage.data_dir.glob("quizzes.json.corrupt-*.bak"))), 1)
        self.assertTrue(any(issubclass(item.category, StorageWarning) for item in caught))

    def test_overwriting_a_valid_file_keeps_previous_version_backup(self) -> None:
        first_records = [{"version": 1}]
        second_records = [{"version": 2}]
        self.storage.save_quizzes(first_records)
        self.storage.save_quizzes(second_records)
        self.assertEqual(self.storage.load_quizzes(), second_records)
        backup_path = self.storage.quizzes_path.with_name("quizzes.json.bak")
        self.assertTrue(backup_path.exists())
        self.assertEqual(json.loads(backup_path.read_text(encoding="utf-8")), first_records)

    def test_non_serializable_records_are_rejected_without_creating_file(self) -> None:
        with self.assertRaises(StorageError):
            self.storage.save_quizzes([{"not_json": object()}])
        self.assertFalse(self.storage.quizzes_path.exists())

    def test_records_must_be_a_list_of_dictionaries(self) -> None:
        with self.assertRaises(StorageError):
            self.storage.save_quizzes(["not a dictionary"])  # type: ignore[list-item]

    def test_failed_atomic_replace_preserves_original_file(self) -> None:
        original_records = [{"version": 1}]
        self.storage.save_quizzes(original_records)
        with patch("quiz_master.storage.os.replace", side_effect=OSError("simulated replace failure")):
            with self.assertRaises(StorageError):
                self.storage.save_quizzes([{"version": 2}])
        self.assertEqual(self.storage.load_quizzes(), original_records)
        self.assertEqual(list(self.storage.data_dir.glob(".quizzes.json.*.tmp")), [])

    def test_relative_data_directory_is_resolved_from_project_root(self) -> None:
        relative_storage = JsonStorage("some-relative-data")
        self.assertEqual(relative_storage.data_dir, (Path(__file__).resolve().parents[1] / "some-relative-data").resolve())


if __name__ == "__main__":
    unittest.main()

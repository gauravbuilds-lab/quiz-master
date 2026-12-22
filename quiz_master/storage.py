"""JSON persistence with backups and atomic writes.

This module is the only Phase 1 module that directly reads or writes data files.
The default data directory is derived from this file's location, not the
terminal's current working directory. Tests can inject a temporary directory.
"""

from __future__ import annotations

import json
import os
import shutil
import tempfile
import warnings
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class StorageError(RuntimeError):
    """Base class for persistence failures."""


class CorruptedJSONError(StorageError):
    """Raised when a JSON file cannot be decoded safely."""


class InvalidDataFormatError(StorageError):
    """Raised when a decoded JSON document has an unexpected structure."""


class StorageWarning(UserWarning):
    """Warning issued when storage needs attention but can still be inspected."""


class JsonStorage:
    """Read and write quiz and attempt records as JSON lists of dictionaries."""

    QUIZZES_FILENAME = "quizzes.json"
    ATTEMPTS_FILENAME = "attempts.json"

    def __init__(self, data_dir: str | Path | None = None) -> None:
        if data_dir is None:
            resolved_dir = PROJECT_ROOT / "data"
        else:
            candidate = Path(data_dir).expanduser()
            resolved_dir = candidate if candidate.is_absolute() else PROJECT_ROOT / candidate
        self.data_dir = resolved_dir.resolve()

    @property
    def quizzes_path(self) -> Path:
        return self.data_dir / self.QUIZZES_FILENAME

    @property
    def attempts_path(self) -> Path:
        return self.data_dir / self.ATTEMPTS_FILENAME

    def load_quizzes(self) -> list[dict[str, Any]]:
        """Load quiz records; a missing file represents an empty collection."""
        return self._load_records(self.quizzes_path)

    def save_quizzes(self, records: list[dict[str, Any]]) -> None:
        """Atomically save quiz records."""
        self._save_records(self.quizzes_path, records)

    def load_sample_quizzes(self) -> list[dict[str, Any]]:
        """Load bundled demonstration quizzes without using the live data file."""
        return self._load_records(PROJECT_ROOT / "data" / "sample_quizzes.json")

    def load_attempts(self) -> list[dict[str, Any]]:
        """Load attempt records; a missing file represents an empty collection."""
        return self._load_records(self.attempts_path)

    def save_attempts(self, records: list[dict[str, Any]]) -> None:
        """Atomically save attempt records."""
        self._save_records(self.attempts_path, records)

    def _load_records(self, path: Path) -> list[dict[str, Any]]:
        if not path.exists():
            return []

        try:
            raw_text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError as exc:
            backup = self._backup_corrupt_file(path)
            self._warn_corrupt(path, backup, "the file is not valid UTF-8")
            raise CorruptedJSONError(
                f"Cannot read {path}: invalid UTF-8. A backup was created at {backup}."
            ) from exc
        except OSError as exc:
            raise StorageError(f"Could not read {path}: {exc}") from exc

        if not raw_text.strip():
            warnings.warn(
                f"{path} is empty; treating it as an empty record collection.",
                StorageWarning,
                stacklevel=2,
            )
            return []

        try:
            decoded = json.loads(raw_text)
        except json.JSONDecodeError as exc:
            backup = self._backup_corrupt_file(path)
            self._warn_corrupt(path, backup, "the JSON syntax is invalid")
            raise CorruptedJSONError(
                f"Cannot decode {path}: invalid JSON. A backup was created at {backup}."
            ) from exc

        if not isinstance(decoded, list) or any(not isinstance(item, dict) for item in decoded):
            backup = self._backup_corrupt_file(path)
            warnings.warn(
                f"{path} has an unexpected structure; its contents were backed up to {backup}.",
                StorageWarning,
                stacklevel=2,
            )
            raise InvalidDataFormatError(
                f"Expected {path} to contain a JSON list of objects. Backup: {backup}."
            )

        return decoded

    def _save_records(self, path: Path, records: list[dict[str, Any]]) -> None:
        if not isinstance(records, list) or any(not isinstance(item, dict) for item in records):
            raise StorageError("Records must be a list containing only dictionaries.")

        try:
            serialized = json.dumps(records, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
        except (TypeError, ValueError) as exc:
            raise StorageError(f"Records cannot be serialized as JSON: {exc}") from exc

        try:
            path.parent.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise StorageError(f"Could not create data directory {path.parent}: {exc}") from exc

        if path.exists():
            # Refuse to overwrite damaged or structurally invalid data. Loading
            # first also creates a recoverable backup if the file is corrupted.
            self._load_records(path)
            try:
                shutil.copy2(path, path.with_name(path.name + ".bak"))
            except OSError as exc:
                raise StorageError(f"Could not back up existing data file {path}: {exc}") from exc

        temporary_path: Path | None = None
        try:
            file_descriptor, temporary_name = tempfile.mkstemp(
                prefix=f".{path.name}.",
                suffix=".tmp",
                dir=path.parent,
                text=True,
            )
            temporary_path = Path(temporary_name)
            with os.fdopen(file_descriptor, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(serialized)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary_path, path)
        except OSError as exc:
            if temporary_path is not None:
                try:
                    temporary_path.unlink(missing_ok=True)
                except OSError:
                    pass
            raise StorageError(f"Could not safely save {path}: {exc}") from exc

    def _backup_corrupt_file(self, path: Path) -> Path:
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        backup_path = path.with_name(f"{path.name}.corrupt-{timestamp}.bak")
        try:
            shutil.copy2(path, backup_path)
        except OSError as exc:
            raise StorageError(
                f"Could not back up damaged data file {path}; refusing to continue: {exc}"
            ) from exc
        return backup_path

    @staticmethod
    def _warn_corrupt(path: Path, backup: Path, reason: str) -> None:
        warnings.warn(
            f"{path} is damaged ({reason}); original contents were preserved at {backup}.",
            StorageWarning,
            stacklevel=3,
        )

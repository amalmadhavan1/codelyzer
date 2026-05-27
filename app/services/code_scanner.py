import logging
from pathlib import Path
from typing import Iterable

from app.core.config import settings
from app.core.errors import ScanError
from app.utils.file_utils import read_text_file

logger = logging.getLogger(__name__)


class CodeScanner:
    def scan_repository(self, repository_root: Path) -> list[tuple[Path, str]]:
        if not repository_root.exists():
            raise ScanError(f"Repository path does not exist: {repository_root}")

        collected_files: list[tuple[Path, str]] = []
        for path in repository_root.rglob("*"):
            if path.is_dir() and self._is_ignored(path):
                logger.debug("Skipping ignored directory: %s", path)
                continue

            if path.is_file() and self._should_process_file(path):
                try:
                    collected_files.append((path, read_text_file(path)))
                except ScanError as exc:
                    logger.warning("Skipping unreadable file %s: %s", path, exc)

        if not collected_files:
            raise ScanError("No supported source files were discovered.")

        return collected_files

    def _is_ignored(self, path: Path) -> bool:
        return any(part in settings.ignored_directories for part in path.parts)

    def _should_process_file(self, path: Path) -> bool:
        return path.suffix.lower() in settings.allowed_extensions

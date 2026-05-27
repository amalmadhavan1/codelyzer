from pathlib import Path

from app.core.errors import ScanError


def read_text_file(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        raise ScanError(f"Could not read file {path}: {exc}") from exc

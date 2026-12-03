"""Report files on local disk. File names are generated (`<uid>.<ext>`), never taken from the request."""
import os
import time
from pathlib import Path

from app.core.config import settings


def _root() -> Path:
    return Path(settings.REPORT_STORAGE_DIR)


def path_of(file_path: str) -> Path:
    return _root() / file_path


def save(file_path: str, content: bytes) -> None:
    """Write through a temp file and rename, so a crash never leaves a half written report under its real name."""
    target = path_of(file_path)
    target.parent.mkdir(parents = True, exist_ok = True)
    temp = target.with_name(f".{target.name}.tmp")
    temp.write_bytes(content)
    os.replace(temp, target)


def delete(file_path: str) -> None:
    path_of(file_path).unlink(missing_ok = True)


def delete_older_than(seconds: float) -> int:
    """Remove every file not modified for `seconds`: catches files whose database row was never committed."""
    root = _root()
    if not root.is_dir():
        return 0
    cutoff = time.time() - seconds
    removed = 0
    for path in root.iterdir():
        if path.is_file() and path.stat().st_mtime < cutoff:
            path.unlink(missing_ok = True)
            removed += 1
    return removed

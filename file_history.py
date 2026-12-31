"""Remember what became of each file, so that adding it again later doesn't compress it again.

A small SQLite database on this computer holds one record for each file that was compressed, made,
or kept as compressing it saved too little. A record only counts for the file as it was then: once
its size or modified date changes, or it's moved or renamed, it's a new file.

The history only ever saves time. When it can't be read or written, nothing is remembered, and files
are compressed as if they were new.

Nothing here depends on Qt, so it can be reused or tested on its own.
"""

from __future__ import annotations

import os
import sqlite3
import threading
import time
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

# Memory cards and USB drives keep dates to within 2 seconds, so a file's can shift a little as it's saved.
DATE_TOLERANCE_NS = 2_000_000_000
BUSY_TIMEOUT = 5.0  # seconds to wait for another window of the app that is writing

_SCHEMA = """
CREATE TABLE IF NOT EXISTS files (
    path TEXT PRIMARY KEY,
    size INTEGER NOT NULL,
    modified_ns INTEGER NOT NULL,
    fate TEXT NOT NULL,
    recipe TEXT NOT NULL,
    copy TEXT NOT NULL,
    finished REAL NOT NULL
)
"""

# A file the app made stays one, whatever is done with it afterwards, for as long as it doesn't change.
_REMEMBER = """
INSERT INTO files VALUES (:path, :size, :modified_ns, :fate, :recipe, :copy, :finished)
ON CONFLICT (path) DO UPDATE SET
    size = excluded.size, modified_ns = excluded.modified_ns, fate = excluded.fate,
    recipe = excluded.recipe, copy = excluded.copy, finished = excluded.finished
WHERE NOT (
    files.fate = 'made' AND excluded.fate != 'made' AND files.size = excluded.size
    AND abs(files.modified_ns - excluded.modified_ns) <= :tolerance
)
"""


class Fate(Enum):
    MADE = "made"  # the app made this file, as a copy or in place of its original
    COPIED = "copied"  # a compressed copy was made of it
    KEPT = "kept"  # it stayed as it was, as compressing it saved too little


@dataclass(frozen=True)
class Record:
    fate: Fate
    recipe: str = ""  # the settings it was compressed with, as the app writes them; "" for a file it made
    copy: Path | None = None  # COPIED: where the compressed copy went
    finished: float = 0.0  # when, in seconds since 1970


def _key(path: Path) -> str:
    return os.path.normcase(os.path.abspath(path))


class History:
    """The records, in a database at path, or only in memory without one. Any thread can use it."""

    def __init__(self, path: Path | None = None) -> None:
        self._lock = threading.Lock()
        self._db = self._open(path)

    @staticmethod
    def _connect(target: str) -> sqlite3.Connection:
        db = sqlite3.connect(target, timeout=BUSY_TIMEOUT, check_same_thread=False, isolation_level=None)
        try:
            # Safe through a crash or power cut, without waiting for the disk after every file.
            db.execute("PRAGMA journal_mode = WAL")
            db.execute("PRAGMA synchronous = NORMAL")
            db.execute(_SCHEMA)
            db.execute("SELECT path, size, modified_ns, fate, recipe, copy, finished FROM files LIMIT 1")
        except sqlite3.Error:
            db.close()
            raise
        return db

    def _open(self, path: Path | None) -> sqlite3.Connection:
        if path is not None:
            try:
                path.parent.mkdir(parents=True, exist_ok=True)
                try:
                    return self._connect(str(path))
                except sqlite3.OperationalError:
                    raise  # in use, or somewhere it can't be written: the file itself may be fine
                except sqlite3.DatabaseError:  # damaged: put it aside, and start over
                    os.replace(path, path.with_name(f"{path.name}.damaged"))
                    return self._connect(str(path))
            except (OSError, sqlite3.Error):
                pass
        return self._connect(":memory:")

    def find(self, file: Path) -> Record | None:
        """What was done with a file before, if it hasn't changed since."""
        try:
            now = file.stat()
            with self._lock:
                row = self._db.execute(
                    "SELECT size, modified_ns, fate, recipe, copy, finished FROM files WHERE path = ?", (_key(file),)
                ).fetchone()
            if row is None:
                return None
            size, modified_ns, fate, recipe, copy, finished = row
            if size != now.st_size or abs(modified_ns - now.st_mtime_ns) > DATE_TOLERANCE_NS:
                return None
            return Record(Fate(fate), recipe, Path(copy) if copy else None, finished)
        except (OSError, ValueError, sqlite3.Error):
            return None

    def remember(self, file: Path, fate: Fate, recipe: str = "", copy: Path | None = None) -> None:
        """Note what became of a file, as it is now, in place of what was noted before."""
        try:
            now = file.stat()
            with self._lock:
                self._db.execute(
                    _REMEMBER,
                    {
                        "path": _key(file),
                        "size": now.st_size,
                        "modified_ns": now.st_mtime_ns,
                        "fate": fate.value,
                        "recipe": recipe,
                        "copy": str(copy) if copy else "",
                        "finished": time.time(),
                        "tolerance": DATE_TOLERANCE_NS,
                    },
                )
        except (OSError, ValueError, sqlite3.Error):
            pass

    def close(self) -> None:
        with self._lock:
            self._db.close()

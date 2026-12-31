"""The history of files done before: what counts as the same file, and what happens when the database can't be used.

Run with:  python -m pytest
"""

from __future__ import annotations

import os
import sys
import threading
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from file_history import Fate, History  # noqa: E402

DAY_NS = 86_400 * 10**9


@pytest.fixture
def photo(tmp_path: Path) -> Path:
    path = tmp_path / "Φωτογραφία.jpg"
    path.write_bytes(b"x" * 1000)
    return path


def set_date(path: Path, change_ns: int) -> None:
    date = path.stat().st_mtime_ns + change_ns
    os.utime(path, ns=(date, date))


def test_a_file_is_remembered_the_next_time(tmp_path: Path, photo: Path) -> None:
    database = tmp_path / "new folder" / "history.sqlite3"
    history = History(database)
    assert history.find(photo) is None
    history.remember(photo, Fate.COPIED, "balanced", tmp_path / "copy.jpg")
    history.close()

    history = History(database)
    record = history.find(photo)
    assert (record.fate, record.recipe, record.copy) == (Fate.COPIED, "balanced", tmp_path / "copy.jpg")
    assert record.finished > 1_700_000_000
    history.close()


def test_a_changed_moved_or_missing_file_is_a_new_one(photo: Path) -> None:
    history = History()
    history.remember(photo, Fate.KEPT, "balanced")

    set_date(photo, 10**9)  # as a memory card rounds it
    assert history.find(photo) is not None
    set_date(photo, DAY_NS)
    assert history.find(photo) is None
    set_date(photo, -DAY_NS)
    assert history.find(photo) is not None

    date = photo.stat().st_mtime_ns
    photo.write_bytes(b"x" * 1001)
    os.utime(photo, ns=(date, date))
    assert history.find(photo) is None

    photo.write_bytes(b"x" * 1000)
    os.utime(photo, ns=(date, date))
    moved = photo.rename(photo.with_name("moved.jpg"))
    assert history.find(photo) is None
    assert history.find(moved) is None


def test_the_last_run_counts_but_a_file_the_app_made_stays_one(photo: Path) -> None:
    history = History()
    history.remember(photo, Fate.KEPT, "balanced")
    history.remember(photo, Fate.KEPT, "small")
    assert history.find(photo).recipe == "small"

    history.remember(photo, Fate.MADE)
    history.remember(photo, Fate.KEPT, "small")
    assert history.find(photo).fate is Fate.MADE

    photo.write_bytes(b"edited")
    history.remember(photo, Fate.KEPT, "small")
    assert history.find(photo).fate is Fate.KEPT


def test_a_damaged_database_is_put_aside(tmp_path: Path, photo: Path) -> None:
    database = tmp_path / "history.sqlite3"
    database.write_bytes(b"not a database" * 500)
    history = History(database)
    history.remember(photo, Fate.KEPT, "balanced")
    history.close()

    history = History(database)
    assert history.find(photo) is not None
    history.close()
    assert (tmp_path / "history.sqlite3.damaged").exists()


def test_without_a_place_to_write_it_still_works(tmp_path: Path, photo: Path) -> None:
    (tmp_path / "file").write_text("in the way")
    history = History(tmp_path / "file" / "history.sqlite3")
    history.remember(photo, Fate.KEPT, "balanced")
    assert history.find(photo) is not None

    history.close()  # a check still running as the window closes finds nothing, and doesn't fail
    history.remember(photo, Fate.KEPT, "balanced")
    assert history.find(photo) is None


def test_two_windows_and_many_threads_share_it(tmp_path: Path) -> None:
    windows = [History(tmp_path / "history.sqlite3") for _ in range(2)]
    files = [tmp_path / f"{n}.jpg" for n in range(80)]
    for file in files:
        file.write_bytes(b"x")

    def work(n: int) -> None:
        for file in files[n::8]:
            windows[n % 2].remember(file, Fate.KEPT, "balanced")

    threads = [threading.Thread(target=work, args=(n,)) for n in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    for history in windows:
        assert all(history.find(file) is not None for file in files)
        history.close()

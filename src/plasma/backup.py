"""Full backups: a zip with the database and all of info/, images included.

Its files are at their place in plasma's folder, so unzipping one there, with plasma closed,
goes back to it.
"""

import sqlite3
import tempfile
import zipfile
from contextlib import closing
from datetime import date
from pathlib import Path

from plasma.db import DEFAULT_PATH, connect
from plasma.importer import INFO_DIR

BACKUPS_FOLDER = "backups"
BACKUPS_KEPT = 14


def file_name(day: date) -> str:
    return f"plasma-{day.isoformat()}.zip"


def write_backup(database: Path, info_dir: Path, target: Path) -> None:
    """Zip the database and every file of ``info_dir`` into ``target``.

    SQLite's backup API takes a consistent copy of the database even while the app is writing.
    """
    with tempfile.TemporaryDirectory(prefix="plasma-backup-") as folder:
        snapshot = Path(folder) / DEFAULT_PATH.name
        with closing(connect(database)) as source, closing(sqlite3.connect(snapshot)) as copy:
            source.backup(copy)
        # Not strict: a zip can't hold dates before 1980, which some files have.
        with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, strict_timestamps=False) as archive:
            archive.write(snapshot, DEFAULT_PATH.as_posix())
            for path in sorted(info_dir.rglob("*")):
                if path.is_file():
                    archive.write(path, (INFO_DIR / path.relative_to(info_dir)).as_posix())


def daily_backup(database: Path, info_dir: Path, day: date, keep: int = BACKUPS_KEPT) -> Path:
    """Write the backup of ``day`` in backups/, next to the database, and return its path.

    A later one of the same day replaces it, and only the ``keep`` latest stay. It is written
    under another name first, so a backup cut short never replaces a good one.
    """
    folder = database.parent / BACKUPS_FOLDER
    folder.mkdir(exist_ok=True)
    final = folder / file_name(day)
    partial = final.with_suffix(".partial")
    write_backup(database, info_dir, partial)
    partial.replace(final)
    for old in sorted(folder.glob("plasma-????-??-??.zip"))[:-keep]:
        old.unlink()
    return final

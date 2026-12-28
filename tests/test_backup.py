"""Full backups: the zip to download, and the one of each day, written on closing."""

import io
import logging
import os
import sqlite3
import zipfile
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from conftest import LOCAL, movie
from plasma import backup, library, web
from plasma.importer import ensure_inputs, import_paths

IMAGE = b"\x89PNG not really"


@pytest.fixture
def info(tmp_path: Path) -> Path:
    folder = tmp_path / "info"
    ensure_inputs(folder)
    (folder / "movie.yaml").write_text(
        "movie:\n  - name: Señal\n    image: señal 1.png\n", encoding="utf-8"
    )
    (folder / "images/movie/señal 1.png").write_bytes(IMAGE)
    return folder


@pytest.fixture
def folder(db_path: Path) -> Path:
    return db_path.parent / "backups"


def add(conn: sqlite3.Connection, name: str, **fields) -> int:
    with conn:
        return library.create_title(conn, movie(name, **fields))


def names_in(database: Path) -> set[str]:
    with closing(sqlite3.connect(database)) as conn:
        assert conn.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        return {name for (name,) in conn.execute("SELECT name FROM titles")}


def test_unzipping_a_download_goes_back_to_it(client, conn, info, tmp_path):
    import_paths(conn, [info / "movie.yaml"])
    assert 'href="/data/backup"' in client.get("/duo").text

    response = client.get("/data/backup")

    assert response.status_code == 200
    assert f'filename="plasma-{date.today()}.zip"' in response.headers["content-disposition"]
    assert response.headers["cache-control"] == "no-store"
    plasma_folder = tmp_path / "another plasma"
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        assert archive.testzip() is None
        archive.extractall(plasma_folder)
    restored = TestClient(
        web.create_app(plasma_folder / "local/plasma.db", plasma_folder / "info"),
        base_url=LOCAL,
    )
    page = restored.get("/titles").text
    assert "Señal" in page and "/images/movie/se%C3%B1al%201.png" in page
    assert restored.get("/images/movie/señal 1.png").content == IMAGE
    assert (plasma_folder / "info/movie.yaml").read_bytes() == (info / "movie.yaml").read_bytes()


def test_changes_being_made_are_left_out_whole(client, conn, info, tmp_path):
    add(conn, "Saved")
    conn.execute("UPDATE titles SET name = 'Halfway'")  # not committed
    with zipfile.ZipFile(io.BytesIO(client.get("/data/backup").content)) as archive:
        archive.extract("local/plasma.db", tmp_path / "copy")
    conn.rollback()
    assert names_in(tmp_path / "copy/local/plasma.db") == {"Saved"}


def test_the_temporary_file_is_deleted(client, info, tmp_path, monkeypatch):
    (tmp_path / "tmp").mkdir()
    monkeypatch.setattr("tempfile.tempdir", str(tmp_path / "tmp"))
    assert client.get("/data/backup").status_code == 200
    monkeypatch.setattr(web, "write_backup", lambda *args: 1 / 0)
    with pytest.raises(ZeroDivisionError):
        client.get("/data/backup")
    assert list((tmp_path / "tmp").iterdir()) == []


def test_a_file_older_than_zips_can_tell(db_path, info, tmp_path):
    os.utime(info / "movie.yaml", (0, 0))
    backup.write_backup(db_path, info, tmp_path / "all.zip")
    with zipfile.ZipFile(tmp_path / "all.zip") as archive:
        assert "info/movie.yaml" in archive.namelist()


def test_a_backup_on_closing(conn, db_path, info, folder, tmp_path):
    today = folder / f"plasma-{date.today()}.zip"
    for name in ("First", "Second"):  # the later one of the day replaces the other
        with TestClient(web.create_app(db_path, info), base_url=LOCAL):
            add(conn, name)
        assert list(folder.iterdir()) == [today]
    with zipfile.ZipFile(today) as archive:
        assert "info/images/movie/señal 1.png" in archive.namelist()
        assert not [name for name in archive.namelist() if "backups" in name]
        archive.extract("local/plasma.db", tmp_path / "copy")
    assert names_in(tmp_path / "copy/local/plasma.db") == {"First", "Second"}


def test_nothing_to_back_up_yet(db_path, info, folder):
    with TestClient(web.create_app(db_path, info), base_url=LOCAL):
        pass
    assert not db_path.exists() and not folder.exists()


def test_a_failed_backup_keeps_the_last_one_and_plasma_closes(
    conn, db_path, info, folder, monkeypatch, caplog
):
    good = backup.daily_backup(db_path, info, date.today())
    before = good.read_bytes()

    def full(database, info_dir, target):
        target.write_bytes(b"PK cut short")
        raise OSError("No space left on device")

    monkeypatch.setattr(backup, "write_backup", full)
    app = web.create_app(db_path, info)
    with caplog.at_level(logging.ERROR), TestClient(app, base_url=LOCAL):
        pass
    assert "couldn't write today's backup" in caplog.text
    assert good.read_bytes() == before


def test_only_the_latest_days_are_kept(conn, db_path, info, folder):
    folder.mkdir()
    (folder / "plasma-mine.zip").write_text("not one of its own")
    for n in range(4):
        backup.daily_backup(db_path, info, date(2026, 1, 30) + timedelta(days=n), keep=2)
    assert sorted(path.name for path in folder.iterdir()) == [
        "plasma-2026-02-01.zip",
        "plasma-2026-02-02.zip",
        "plasma-mine.zip",
    ]

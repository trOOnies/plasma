import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from plasma.db import connect
from plasma.models import Kind, TitleInput
from plasma.security import ALLOWED_HOSTS_ENV, HOST_ENV
from plasma.web import create_app

LOCAL = "http://127.0.0.1"  # the test client's own host name isn't one plasma answers to


@pytest.fixture(autouse=True)
def only_local_hosts(monkeypatch: pytest.MonkeyPatch) -> None:
    """Answer to this computer's names only, and undo what main() sets after each test."""
    monkeypatch.setenv(HOST_ENV, "")
    monkeypatch.setenv(ALLOWED_HOSTS_ENV, "")


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    return tmp_path / "test.db"


@pytest.fixture
def conn(db_path: Path) -> Iterator[sqlite3.Connection]:
    connection = connect(db_path)
    yield connection
    connection.close()


@pytest.fixture
def client(db_path: Path, tmp_path: Path) -> TestClient:
    app = create_app(db_path, tmp_path / "info")
    return TestClient(app, base_url=LOCAL, follow_redirects=False)


def show(name: str = "Show", seasons: tuple[int, ...] = (3, 2), **fields) -> TitleInput:
    return TitleInput(kind=Kind.SHOW, name=name, seasons=list(seasons), **fields)


def movie(name: str = "Film", **fields) -> TitleInput:
    return TitleInput(kind=Kind.MOVIE, name=name, **fields)

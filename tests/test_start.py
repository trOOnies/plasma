"""Starting plasma and stopping it: the exit button, the port, the browser, content types."""

import json
import os
import socket
import threading
import time
import urllib.request
from collections.abc import Callable, Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from plasma import security, web


@pytest.fixture
def new_folder(tmp_path, monkeypatch) -> Path:
    """An empty folder to start plasma in, with nothing on its port."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("PLASMA_DB", raising=False)
    monkeypatch.setattr(web, "port_owner", lambda host, port: None)
    return tmp_path


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class FakeServer:
    """uvicorn.Server, but run() only records it ran (and may fail like the real one)."""

    def __init__(self, config, fail: BaseException | None = None, starts: bool = True):
        self.config, self.fail, self.starts = config, fail, starts
        self.should_exit = self.started = False

    def run(self) -> None:
        if self.fail:
            raise self.fail
        self.started = self.starts


def run_serve(monkeypatch, **kwargs) -> FakeServer:
    servers = []

    def make(config) -> FakeServer:
        servers.append(FakeServer(config, **kwargs))
        return servers[0]

    monkeypatch.setattr(web.uvicorn, "Server", make)
    web.serve("127.0.0.1", 8123)
    return servers[0]


def test_ctrl_c_and_a_failed_start(new_folder, monkeypatch):
    run_serve(monkeypatch, fail=KeyboardInterrupt())  # returns: uvicorn closed everything
    with pytest.raises(SystemExit) as error:
        run_serve(monkeypatch, starts=False)  # e.g. the port was taken meanwhile
    assert error.value.code == 3


def test_exit_button_asks_the_server_to_stop(new_folder, monkeypatch):
    fake = run_serve(monkeypatch)
    assert (fake.config.host, fake.config.port) == ("127.0.0.1", 8123)
    assert not fake.should_exit
    fake.config.app.state.stop()
    assert fake.should_exit


def test_exit_button_stops_a_real_server_without_a_signal(new_folder, monkeypatch):
    """The whole way, as on Windows: the goodbye page arrives complete, then it stops."""
    monkeypatch.setattr(web, "stop_server", lambda: pytest.fail("signalled"))
    port = free_port()
    pages = []

    def press_exit() -> None:
        deadline = time.monotonic() + 10
        while not web.answers("127.0.0.1", port) and time.monotonic() < deadline:
            time.sleep(0.05)
        request = urllib.request.Request(f"http://127.0.0.1:{port}/exit", method="POST")
        with urllib.request.urlopen(request, timeout=10) as response:
            pages.append(response.read().decode())

    presser = threading.Thread(target=press_exit, daemon=True)
    presser.start()
    web.serve("127.0.0.1", port)  # returns once the button has stopped it
    presser.join(timeout=10)
    assert "Plasma has stopped" in pages[0] and pages[0].rstrip().endswith("</html>")


def test_reload_runs_under_the_reloader(new_folder, monkeypatch):
    runs = []
    monkeypatch.setattr(web.uvicorn, "run", lambda app, **k: runs.append((app, k["reload"])))
    monkeypatch.setattr(web, "serve", lambda host, port: pytest.fail("without the reloader"))
    assert web.main(["--reload"]) == 0
    assert runs == [("plasma.web:create_app", True)]


@pytest.fixture
def running() -> Iterator[Callable[[str | None], int]]:
    """Start a web server whose API has this title (or a page if None): its port."""
    servers = []

    def start(title: str | None) -> int:
        is_api = title is not None
        body = json.dumps({"info": {"title": title}}).encode() if is_api else b"<p>Not an API"

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args) -> None:
                pass

        httpd = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        servers.append(httpd)
        return httpd.server_address[1]

    yield start
    for httpd in servers:
        httpd.shutdown()
        httpd.server_close()


def test_who_has_the_port(running):
    assert web.port_owner("127.0.0.1", free_port()) is None
    assert web.port_owner("127.0.0.1", running("Plasma")) == "plasma"
    assert web.port_owner("0.0.0.0", running("Plasma")) == "plasma"  # this computer
    assert web.port_owner("127.0.0.1", running("another app")) == "other"
    assert web.port_owner("127.0.0.1", running(None)) == "other"


def test_a_program_that_is_not_a_web_server_has_the_port():
    with socket.create_server(("127.0.0.1", 0)) as listener:

        def greet() -> None:
            for _ in range(2):  # the first connection only checks that somebody answers
                connection, _address = listener.accept()
                with connection:
                    connection.sendall(b"220 mail.example ready\r\n")

        greeter = threading.Thread(target=greet, daemon=True)
        greeter.start()
        assert web.port_owner("127.0.0.1", listener.getsockname()[1]) == "other"
        greeter.join(timeout=5)


def test_the_api_title_is_the_one_looked_for(client):
    assert client.get("/openapi.json").json()["info"]["title"] == "Plasma"


@pytest.mark.parametrize("flags", [[], ["--open"]])
def test_already_running(new_folder, monkeypatch, capsys, flags):
    opened = []
    monkeypatch.setattr(web, "port_owner", lambda host, port: "plasma")
    monkeypatch.setattr(web, "serve", lambda host, port: pytest.fail("started twice"))
    monkeypatch.setattr(web.webbrowser, "open", opened.append)
    assert web.main(["--port", "8002", *flags]) == 0
    assert "already running at http://127.0.0.1:8002" in capsys.readouterr().out
    assert opened == (["http://127.0.0.1:8002"] if flags else [])
    assert os.listdir(new_folder) == []  # a second start creates nothing


def test_another_program_on_the_port(new_folder, monkeypatch, capsys):
    monkeypatch.setattr(web, "port_owner", lambda host, port: "other")
    monkeypatch.setattr(web, "serve", lambda host, port: pytest.fail("started"))
    assert web.main([]) == 1
    assert "--port 8001" in capsys.readouterr().err


def test_open_waits_for_the_server(new_folder, monkeypatch):
    order = []
    monkeypatch.setattr(web, "open_when_up", lambda url, is_up: order.append(("open", url)))
    monkeypatch.setattr(web, "serve", lambda host, port: order.append(("serve", port)))
    web.main(["--open", "--port", "8002"])
    assert order == [("open", "http://127.0.0.1:8002"), ("serve", 8002)]
    order.clear()
    web.main([])
    assert order == [("serve", 8000)]


def test_opens_the_browser_once_up(monkeypatch):
    opened, up = [], iter([False, False, True])
    monkeypatch.setattr(web.webbrowser, "open", opened.append)
    web.open_when_up("http://127.0.0.1:8000", lambda: next(up)).join(timeout=5)
    assert opened == ["http://127.0.0.1:8000"]
    web.open_when_up("http://127.0.0.1:8000", lambda: False, timeout=0.3).join(timeout=5)
    assert len(opened) == 1  # gave up


@pytest.mark.parametrize(
    "host, url",
    [
        ("127.0.0.1", "http://127.0.0.1:80"),
        ("0.0.0.0", "http://127.0.0.1:80"),
        ("::", "http://127.0.0.1:80"),
        ("[::1]", "http://[::1]:80"),
        ("localhost", "http://localhost:80"),
    ],
)
def test_browser_url(host, url):
    assert web.browser_url(host, 80) == url


@pytest.mark.parametrize(
    "name, content_type",
    [("exit.js", "text/javascript"), ("style.css", "text/css"), ("plasma.svg", "image/svg+xml")],
)
def test_static_files_have_their_content_type(client, name, content_type):
    assert client.get(f"/static/{name}").headers["content-type"].startswith(content_type)


@pytest.mark.parametrize("suffix", ["webp", "avif"])
def test_new_image_formats_have_their_content_type(client, tmp_path, suffix):
    folder = tmp_path / "info" / "images" / "movie"
    folder.mkdir(parents=True)
    (folder / f"a.{suffix}").write_bytes(b"image")
    response = client.get(f"/images/movie/a.{suffix}")
    assert response.headers["content-type"] == f"image/{suffix}"


@pytest.mark.parametrize(("host", "noted"), [("0.0.0.0", True), ("192.168.1.20", False)])
def test_other_addresses(new_folder, monkeypatch, capsys, host, noted):
    monkeypatch.setattr(web, "serve", lambda host, port: None)
    web.main(["--host", host])
    assert ("PLASMA_ALLOWED_HOSTS" in capsys.readouterr().out) == noted
    assert (host in security.allowed_hosts()) != noted

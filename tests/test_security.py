"""Keeping other web sites out: host names, and requests that other sites start."""

import pytest
from fastapi.testclient import TestClient

from plasma import security
from plasma.web import create_app

# What a browser sends along with a form that another site submits here.
FORM = {"Sec-Fetch-Site": "cross-site", "Sec-Fetch-Mode": "navigate", "Sec-Fetch-Dest": "document"}


@pytest.mark.parametrize("host", ["localhost", "LOCALHOST:8000", "127.0.0.1:8000", "[::1]:8000"])
def test_this_computers_names_are_answered(client, host):
    assert client.get("/help", headers={"Host": host}).status_code == 200


@pytest.mark.parametrize("host", ["evil.example", "evil.example:8000", "testserver", "", "[::1"])
def test_other_host_names_are_refused(client, host):
    """DNS rebinding: a site's domain pointed at 127.0.0.1 carries its own name."""
    response = client.get("/help", headers={"Host": host, "Sec-Fetch-Site": "same-origin"})
    assert response.status_code == 400
    assert "PLASMA_ALLOWED_HOSTS" in response.text


def test_allowed_hosts_from_the_environment(monkeypatch, tmp_path):
    monkeypatch.setenv(security.HOST_ENV, "192.168.1.20")
    monkeypatch.setenv(security.ALLOWED_HOSTS_ENV, " plasma.lan , Kitchen-PC")
    extra = {"192.168.1.20", "plasma.lan", "kitchen-pc"}
    assert security.allowed_hosts() == {*security.LOCAL_HOSTS, *extra}
    client = TestClient(create_app(tmp_path / "hosts.db"), base_url="http://Kitchen-PC:8000")
    assert client.get("/help").status_code == 200
    # Every address is no name, and "*" is any.
    monkeypatch.setenv(security.HOST_ENV, "0.0.0.0")
    monkeypatch.setenv(security.ALLOWED_HOSTS_ENV, "")
    assert security.allowed_hosts() == set(security.LOCAL_HOSTS)
    assert security.host_allowed("anything:8000", ["*"])


@pytest.mark.parametrize(
    "headers",
    [
        FORM,
        FORM | {"Sec-Fetch-Site": "same-site"},  # another port of this computer
        {"Origin": "https://evil.example"},  # a browser without Sec-Fetch headers
        {"Origin": "null"},
        {"Origin": "http://[::1"},
        {"Referer": "https://evil.example/page"},
    ],
)
def test_other_sites_change_nothing(client, headers):
    response = client.post("/plans", data={"name": "Injected"}, headers=headers)
    assert response.status_code == 403
    assert "Injected" not in client.get("/plans").text


@pytest.mark.parametrize(
    "headers",
    [{}, {"Sec-Fetch-Site": "same-origin"}, {"Origin": "http://127.0.0.1"}],  # curl, the app
)
def test_its_own_pages_and_scripts_change_things(client, headers):
    assert client.post("/plans", data={"name": "Mine"}, headers=headers).status_code < 400
    assert "Mine" in client.get("/plans").text


def test_links_from_other_sites_open_but_frames_and_images_do_not(client):
    assert client.get("/help", headers=FORM).status_code == 200
    assert client.get("/help", headers=FORM | {"Sec-Fetch-Dest": "iframe"}).status_code == 403
    image = {"Sec-Fetch-Site": "cross-site", "Sec-Fetch-Mode": "no-cors", "Sec-Fetch-Dest": "image"}
    assert client.get("/help", headers=image).status_code == 403


def test_no_page_can_show_the_app_in_a_frame(client):
    for headers in ({}, {"Host": "evil.example"}):
        assert client.get("/help", headers=headers).headers["X-Frame-Options"] == "DENY"

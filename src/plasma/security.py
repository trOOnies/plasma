"""Keeping other web sites out.

plasma has no login: it trusts whoever can reach it, which should only be you, on this
computer. A page from anywhere else can still make your browser send requests here, so:

- the ``Host`` header must name this computer, or a name you allowed: DNS rebinding points a
  site's own domain at 127.0.0.1 to read and change your data, and that domain is the host its
  requests carry;
- requests that another site starts (a form, an image, a script's) are refused. Following a
  plain link here still works;
- every response tells the browser not to show it in a frame, which also holds where browsers
  don't say who started a request (see ``from_another_site``).
"""

import os
from collections.abc import Callable, Iterable, Mapping
from urllib.parse import urlsplit

from fastapi import FastAPI, Request
from fastapi.responses import PlainTextResponse, Response

# Set by ``plasma.web`` to its --host, which the app answers to as well (the worker of the
# reloader inherits it).
HOST_ENV = "PLASMA_HOST"
# More names to answer to, separated by commas ("*" for any, which turns the check off).
ALLOWED_HOSTS_ENV = "PLASMA_ALLOWED_HOSTS"

LOCAL_HOSTS = ("localhost", "127.0.0.1", "::1")  # names that only ever mean this computer
WILDCARD_BINDS = ("", "0.0.0.0", "::")  # "every address" when bound to: not names to allow
SAFE_METHODS = ("GET", "HEAD", "OPTIONS")
# On every response, refusals too: no other site may show the app in a frame.
NO_FRAMES = {"X-Frame-Options": "DENY", "Content-Security-Policy": "frame-ancestors 'none'"}


def allowed_hosts() -> frozenset[str]:
    """The names the app answers to: this computer's, its --host and those you allowed."""
    hosts = [*LOCAL_HOSTS, *os.environ.get(ALLOWED_HOSTS_ENV, "").split(",")]
    bound = os.environ.get(HOST_ENV, "")
    if bound not in WILDCARD_BINDS:
        hosts.append(bound)
    return frozenset(name for host in hosts if (name := host.strip().strip("[]").lower()))


def host_allowed(host_header: str, allowed: Iterable[str]) -> bool:
    """Whether a ``Host`` header, with or without a port, names an allowed host."""
    try:
        name = urlsplit(f"//{host_header}").hostname
    except ValueError:  # e.g. an IPv6 address cut short
        return False
    return "*" in allowed or name in allowed


def from_another_site(method: str, headers: Mapping[str, str]) -> bool:
    """Whether another site started this request. Other ports of this computer count as one.

    Browsers say so in the ``Sec-Fetch-*`` headers, or at least in ``Origin`` when they don't
    send those (old ones, or at an address that is not this computer's). Scripts and curl send
    neither, and are let through."""
    site = headers.get("sec-fetch-site")
    if site is not None:
        return site not in ("same-origin", "none") and not (
            method in SAFE_METHODS
            and headers.get("sec-fetch-mode") == "navigate"
            and headers.get("sec-fetch-dest") == "document"
        )
    origin = headers.get("origin")
    if origin is None or method in SAFE_METHODS:
        return False
    try:
        return urlsplit(origin).netloc.lower() != headers.get("host", "").lower()
    except ValueError:
        return True


def keep_other_sites_out(app: FastAPI) -> None:
    """Refuse those requests, and to be framed. Add it after any other middleware, so that it
    runs first."""
    allowed = allowed_hosts()

    @app.middleware("http")
    async def guard(request: Request, call_next: Callable) -> Response:
        if not host_allowed(request.headers.get("host", ""), allowed):
            response = PlainTextResponse(
                "plasma only answers to this computer's own names (like localhost). "
                f"To reach it by another name, add it to {ALLOWED_HOSTS_ENV}.",
                status_code=400,
            )
        elif from_another_site(request.method, request.headers):
            response = PlainTextResponse(
                "plasma doesn't take requests started by other web sites.", status_code=403
            )
        else:
            response = await call_next(request)
        response.headers.update(NO_FRAMES)
        return response

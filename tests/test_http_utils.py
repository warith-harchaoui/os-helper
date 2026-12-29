"""
Tests for os_helper.http_utils, against a real local server.

Author
------
Warith Harchaoui, Ph.D. — https://linkedin.com/in/warith-harchaoui/
"""

from __future__ import annotations

import json
import socket
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

import os_helper as osh


class _Echo(BaseHTTPRequestHandler):
    """Answer each request with what it received; /missing answers 404."""

    def _answer(self) -> None:
        length = int(self.headers.get("Content-Length") or 0)
        received = self.rfile.read(length) if length else b""
        status = 404 if self.path == "/missing" else 200
        body = json.dumps(
            {
                "method": self.command,
                "body": received.decode("utf-8"),
                "agent": self.headers.get("User-Agent"),
                "type": self.headers.get("Content-Type"),
            }
        ).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    do_GET = _answer
    do_POST = _answer
    do_PUT = _answer

    def log_message(self, *_args: object) -> None:  # keep pytest output clean
        return


@pytest.fixture
def server() -> Iterator[str]:
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Echo)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{httpd.server_address[1]}"
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_a_json_body_is_posted_and_the_answer_parsed(server: str) -> None:
    response = osh.http_request(f"{server}/tokenize", json={"prompt": "été"})
    assert response.ok
    echoed = response.json()
    assert echoed["method"] == "POST"
    assert json.loads(echoed["body"]) == {"prompt": "été"}
    assert echoed["type"] == "application/json"
    assert echoed["agent"].startswith("os-helper/")
    assert response.headers["content-type"] == "application/json"


def test_get_by_default_and_method_and_agent_can_be_set(server: str) -> None:
    assert osh.http_request(server).json()["method"] == "GET"
    response = osh.http_request(
        server, method="PUT", data=b"raw", headers={"User-Agent": "probe/1"}
    )
    echoed = response.json()
    assert (echoed["method"], echoed["body"], echoed["agent"]) == ("PUT", "raw", "probe/1")


def test_an_error_status_is_an_answer_not_an_exception(server: str) -> None:
    response = osh.http_request(f"{server}/missing")
    assert response.status == 404
    assert not response.ok
    assert response.json()["method"] == "GET"
    with pytest.raises(OSError, match="HTTP 404"):
        response.raise_for_status()


def test_no_answer_raises_oserror() -> None:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    # Nothing listens on the port any more: the connection is refused.
    with pytest.raises(OSError):
        osh.http_request(f"http://127.0.0.1:{port}/", timeout=2)


def test_only_http_urls_and_one_kind_of_body() -> None:
    with pytest.raises(ValueError, match="not an http"):
        osh.http_request("file:///etc/passwd")
    with pytest.raises(ValueError, match="not both"):
        osh.http_request("http://127.0.0.1/", json={}, data=b"")

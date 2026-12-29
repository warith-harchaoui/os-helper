"""
HTTP Utilities

A call to a local engine, a telemetry collector or a key server is one
request and one answer, usually JSON. :func:`http_request` makes it with the
standard library alone (no ``requests`` import, which costs a quarter of a
second), sends an honest ``User-Agent``, and hands back every answer the
server gave, an error status included, as an :class:`HttpResponse`. Only a
failure to get an answer at all (refused connection, timeout, DNS) raises,
as :class:`OSError`.

It makes exactly one attempt. Pacing and retries belong to the caller, who
knows whether the request is safe to repeat; :func:`os_helper.download_file`
is the retrying, resuming download.

Usage example
-------------
>>> import os_helper as osh
>>> response = osh.http_request("http://127.0.0.1:9/nothing", timeout=0.5)  # doctest: +SKIP
Traceback (most recent call last):
ConnectionRefusedError: ...

Author
------
Warith HARCHAOUI, https://linkedin.com/in/warith-harchaoui
"""

from __future__ import annotations

import importlib.metadata
import json as _json
import urllib.error
import urllib.request
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

#: Seconds before a request without an answer fails.
DEFAULT_TIMEOUT = 10.0


def _user_agent() -> str:
    """Return the honest ``User-Agent`` every request and download sends.

    Returns
    -------
    str
        ``os-helper/<version> (+<project URL>)``, with ``unknown`` as the
        version when the package metadata is absent (a bare source checkout).

    Examples
    --------
    >>> _user_agent().startswith("os-helper/")
    True
    """
    try:
        version = importlib.metadata.version("os-helper")
    except importlib.metadata.PackageNotFoundError:
        version = "unknown"
    return f"os-helper/{version} (+https://github.com/warith-harchaoui/os-helper)"


@dataclass(frozen=True)
class HttpResponse:
    """One answer from a server.

    Attributes
    ----------
    status : int
        The HTTP status code.
    body : bytes
        The whole body, read.
    headers : dict
        The response headers, names in lower case.
    url : str
        The URL that answered, after redirects.
    """

    status: int
    body: bytes
    headers: dict[str, str] = field(default_factory=dict)
    url: str = ""

    @property
    def ok(self) -> bool:
        """True for a 2xx status.

        Examples
        --------
        >>> HttpResponse(204, b"").ok, HttpResponse(404, b"").ok
        (True, False)
        """
        return 200 <= self.status < 300

    @property
    def text(self) -> str:
        """The body as text, UTF-8, undecodable bytes replaced.

        Examples
        --------
        >>> HttpResponse(200, "été".encode()).text
        'été'
        """
        return self.body.decode("utf-8", errors="replace")

    def json(self) -> Any:
        """The body parsed as JSON.

        Raises
        ------
        ValueError
            If the body is not JSON.

        Examples
        --------
        >>> HttpResponse(200, b'{"count": 3}').json()
        {'count': 3}
        """
        return _json.loads(self.text)

    def raise_for_status(self) -> HttpResponse:
        """Return this response when it is 2xx, raise otherwise.

        Raises
        ------
        OSError
            For any status outside 2xx; the message names the status and URL.

        Examples
        --------
        >>> HttpResponse(200, b"").raise_for_status().status
        200
        """
        if not self.ok:
            raise OSError(f"HTTP {self.status} from {self.url or 'the server'}")
        return self


def http_request(
    url: str,
    *,
    method: str | None = None,
    json: Any = None,
    data: bytes | None = None,
    headers: Mapping[str, str] | None = None,
    timeout: float = DEFAULT_TIMEOUT,
) -> HttpResponse:
    """Send one HTTP request and return the server's answer, whatever its status.

    Parameters
    ----------
    url : str
        An ``http://`` or ``https://`` URL.
    method : str, optional
        ``"GET"``, ``"POST"``… By default POST when a body is given, GET
        otherwise.
    json : any, optional
        A value sent as a JSON body, with ``Content-Type: application/json``.
    data : bytes, optional
        A raw body, sent as is. Give ``json`` or ``data``, not both.
    headers : mapping, optional
        Extra headers; a ``User-Agent`` given here replaces os-helper's.
    timeout : float, optional
        Seconds to wait for the connection and for each read (default 10).

    Returns
    -------
    HttpResponse
        The status, body and headers. A 404 or a 500 is an answer, returned
        rather than raised; call ``raise_for_status()`` to refuse it.

    Raises
    ------
    ValueError
        For a URL that is not http(s), or for ``json`` and ``data`` together.
    OSError
        When no answer came: refused connection, timeout, unknown host, TLS
        failure. ``urllib.error.URLError`` and ``TimeoutError`` are both
        subclasses, so one ``except OSError`` covers them.

    Examples
    --------
    >>> http_request("ftp://example.org/")
    Traceback (most recent call last):
    ValueError: http_request(): 'ftp://example.org/' is not an http or https URL
    """
    if not url.lower().startswith(("http://", "https://")):
        # urllib would also open file:// and ftp://, which a caller handing in
        # a configured URL never means.
        raise ValueError(f"http_request(): {url!r} is not an http or https URL")
    if json is not None and data is not None:
        raise ValueError("http_request(): give json or data, not both")
    sent = dict(headers or {})
    body = data
    if json is not None:
        body = _json.dumps(json).encode("utf-8")
        sent.setdefault("Content-Type", "application/json")
    if not any(name.lower() == "user-agent" for name in sent):
        sent["User-Agent"] = _user_agent()
    request = urllib.request.Request(
        url, data=body, headers=sent, method=method or ("POST" if body is not None else "GET")
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as answer:  # noqa: S310 (scheme checked above)
            return HttpResponse(
                status=answer.status,
                body=answer.read(),
                headers={k.lower(): v for k, v in answer.headers.items()},
                url=answer.geturl(),
            )
    except urllib.error.HTTPError as answer:
        # An error status is still an answer: hand it back with its body.
        with answer:
            return HttpResponse(
                status=answer.code,
                body=answer.read(),
                headers={k.lower(): v for k, v in (answer.headers or {}).items()},
                url=answer.geturl() or url,
            )

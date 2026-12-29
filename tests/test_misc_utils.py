"""
Tests for os_helper.misc_utils.

Every `download_file` scenario (fresh download, resume, idempotent skip,
sha256 verify/mismatch, retry, keep-alive chunks, filename derivation) lives
here as the single owner, sharing one fake-response helper instead of each
scenario redefining its own response class. Network boundaries
(``requests.get``/``requests.head``) are stubbed; everything else — the
streaming loop, the sidecar rename, the hashing, the filesystem checks —
runs for real against ``tmp_path``.

Usage Example
-------------
>>> #   pytest tests/test_misc_utils.py --cov=os_helper.misc_utils

Author
------
Warith Harchaoui, Ph.D. — https://linkedin.com/in/warith-harchaoui/
"""

from __future__ import annotations

import hashlib
import os
import pathlib
import zipfile

import pytest
import requests

from os_helper import misc_utils as mu

# ---------------------------------------------------------------------------
# now_string / folder_description / progress_bar / adaptive_chunk_size
# ---------------------------------------------------------------------------


def test_now_string_and_format_size() -> None:
    log_format = mu.now_string("log")
    filename_format = mu.now_string("filename")
    assert "/" in log_format
    assert "-" in filename_format
    assert ":" not in filename_format

    cases = {
        500: "500 B",
        1_500: "1.50 KB",
        1_500_000: "1.50 MB",
        1_500_000_000: "1.50 GB",
        1_500_000_000_000: "1.50 TB",
    }
    for size, expected in cases.items():
        assert mu.format_size(size) == expected, size


def test_folder_description_recursive_and_flat(tmp_path) -> None:
    test_dir = tmp_path / "folder_description_test"
    nested = test_dir / "sub"
    nested.mkdir(parents=True)
    (test_dir / "a.txt").write_text("aaa")  # 3 bytes
    (nested / "b.txt").write_text("bbbb")  # 4 bytes
    (test_dir / ".hidden").write_text("ignored")  # hidden file must be skipped

    description = mu.folder_description(
        str(test_dir), recursive=True, index_html=True, with_size=True, description_json=True
    )
    assert description == {"a.txt": 3, os.path.join("sub", "b.txt"): 4}
    assert (test_dir / "index.html").exists()

    import json

    desc_json = test_dir / "description.json"
    assert desc_json.exists()
    assert json.loads(desc_json.read_text()) == description

    # Non-recursive variant on a fresh folder excludes nested entries and
    # emits no companion files.
    flat_dir = tmp_path / "folder_description_flat"
    (flat_dir / "sub").mkdir(parents=True)
    (flat_dir / "a.txt").write_text("aaa")
    (flat_dir / "sub" / "b.txt").write_text("bbbb")

    flat = mu.folder_description(
        str(flat_dir), recursive=False, index_html=False, description_json=False
    )
    assert flat == {"a.txt": 3}
    assert not (flat_dir / "index.html").exists()
    assert not (flat_dir / "description.json").exists()


def test_folder_description_skips_hidden_dirs_unless_told(tmp_path) -> None:
    """Hidden files and hidden directories stay out by default; False lists all."""
    root = tmp_path / "tree"
    (root / ".git" / "objects").mkdir(parents=True)
    (root / ".git" / "objects" / "pack").write_text("x")
    (root / "src").mkdir()
    (root / "src" / "main.py").write_text("print()")
    (root / ".env").write_text("K=V")
    shown = mu.folder_description(str(root), index_html=False, description_json=False)
    assert set(shown) == {os.path.join("src", "main.py")}
    everything = mu.folder_description(str(root), index_html=False, description_json=False, skip_hidden=False)
    assert set(everything) == {
        os.path.join("src", "main.py"),
        ".env",
        os.path.join(".git", "objects", "pack"),
    }


def test_folder_name_ext_hidden_file_has_no_extension(tmp_path) -> None:
    from os_helper import path_utils as pu

    assert pu.folder_name_ext(str(tmp_path / ".hidden"))[1:] == (".hidden", "")
    assert pu.folder_name_ext(str(tmp_path / ".bashrc.bak"))[1:] == (".bashrc", "bak")


def test_adaptive_chunk_size_is_public() -> None:
    import os_helper as osh

    assert osh.adaptive_chunk_size is mu.adaptive_chunk_size


def test_progress_bar_and_adaptive_chunk_size(monkeypatch: pytest.MonkeyPatch) -> None:
    # progress_bar: explicit disable is honoured verbatim, known total wired through.
    bar = mu.progress_bar(total=2048, desc="x", disable=True)
    assert bar.total == 2048 and bar.disable is True
    bar.close()

    # disable=None + a non-TTY stderr -> auto-disabled (no control-char spam in CI).
    monkeypatch.setattr("sys.stderr.isatty", lambda: False)
    off = mu.progress_bar(total=10, disable=None)
    assert off.disable is True
    off.close()

    # adaptive_chunk_size: scales toward ~512 chunks, clamped [64 KiB, 4 MiB].
    lo, hi, default = 64 * 1024, 4 * 1024 * 1024, 1 << 20
    # ~750 MB -> 786432000 // 512 = 1_536_000 B, inside the clamp window.
    assert mu.adaptive_chunk_size(750 * 1024 * 1024) == 1_536_000
    # 5 GB -> would be ~10 MiB, clamped down to the 4 MiB ceiling.
    assert mu.adaptive_chunk_size(5 * 1024**3) == hi
    # 10 KB -> would be tiny, clamped up to the 64 KiB floor so it still streams.
    assert mu.adaptive_chunk_size(10 * 1024) == lo
    # Unknown / zero size (server sent no Content-Length) -> fixed 1 MiB fallback.
    assert mu.adaptive_chunk_size(None) == default
    assert mu.adaptive_chunk_size(0) == default


# ---------------------------------------------------------------------------
# time2str / str2time — table-driven, one collected test each
# ---------------------------------------------------------------------------


def test_time2str_formats_durations() -> None:
    cases = [
        (0.0, False, "0 sec"),
        (5.0, False, "5 sec"),
        (120.0, False, "2 min"),
        (5400.0, False, "1 hr 30 min"),
        (3661.0, False, "1 hr 1 min 1 sec"),
        (3661.0, True, "1hr 1min 1sec"),
    ]
    for seconds, no_space, expected in cases:
        assert mu.time2str(seconds, no_space=no_space) == expected, (seconds, no_space)


def test_str2time_parses_known_formats(monkeypatch: pytest.MonkeyPatch) -> None:
    assert mu.str2time("") == 0.0
    assert mu.str2time("   ") == 0.0
    assert mu.str2time("1:2:3:4") == 0.0  # wrong part count
    assert mu.str2time("a:b:c") == 0.0  # non-numeric colon parts
    assert mu.str2time("not a duration at all") == 0.0

    cases = {
        "1:30:00": 5400.0,
        "1:30": 90.0,
        "1 hr 30 min": 5400.0,
        "120 s": 120.0,
        "1.5 hours": 5400.0,
        "1.5 days": 129600.0,
        "90": 90.0,  # bare number -> seconds
    }
    for text, expected in cases.items():
        assert mu.str2time(text) == pytest.approx(expected), text

    # The unit regex only ever captures digit strings, so float() on that
    # capture cannot realistically fail — the except ValueError branch is a
    # defensive backstop. Force it by breaking float() itself for this case.
    monkeypatch.setattr("builtins.float", lambda *_: (_ for _ in ()).throw(ValueError("nope")))
    assert mu.str2time("5 min") == 0.0


# ---------------------------------------------------------------------------
# is_working_url / get_user_ip
# ---------------------------------------------------------------------------


def test_is_working_url_covers_malformed_ok_and_failure_cases(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert mu.is_working_url("not a url") is False  # syntactic gate, no network

    class _Resp:
        def __init__(self, status: int) -> None:
            self.status_code = status

    monkeypatch.setattr(mu.requests, "head", lambda url, **k: _Resp(200))
    assert mu.is_working_url("https://example.com") is True

    monkeypatch.setattr(mu.requests, "head", lambda url, **k: _Resp(404))
    assert mu.is_working_url("https://example.com") is False

    def _raise(*a, **k):
        raise requests.ConnectionError("boom")

    monkeypatch.setattr(mu.requests, "head", _raise)
    assert mu.is_working_url("https://example.com") is False


def test_is_working_url_follows_redirects_like_a_github_release() -> None:
    import http.server
    import threading

    class _Handler(http.server.BaseHTTPRequestHandler):
        def do_HEAD(self) -> None:
            if self.path == "/release":
                self.send_response(302)
                self.send_header("Location", "/asset")
            elif self.path == "/loop":
                self.send_response(302)
                self.send_header("Location", "/loop")
            else:
                self.send_response(200)
            self.end_headers()

        def log_message(self, *a) -> None:
            pass

    server = http.server.HTTPServer(("127.0.0.1", 0), _Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        base = f"http://127.0.0.1:{server.server_port}"
        assert mu.is_working_url(f"{base}/release") is True
        assert mu.is_working_url(f"{base}/loop") is False  # TooManyRedirects
    finally:
        server.shutdown()
        server.server_close()


def test_get_user_ip_success_partial_and_total_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    class _Resp:
        def __init__(self, ip: str) -> None:
            self._ip = ip

        def json(self) -> dict:
            return {"ip": self._ip}

    # Both endpoints answer.
    monkeypatch.setattr(
        mu.requests,
        "get",
        lambda url, timeout=5: _Resp("::1") if "api64" in url else _Resp("1.2.3.4"),
    )
    assert mu.get_user_ip() == {"ipv4": "1.2.3.4", "ipv6": "::1"}

    # ipv6 endpoint fails: the ipv4 result still comes back.
    def _v6_fails(url: str, timeout: int = 5):
        if "api64" in url:
            raise requests.ConnectionError("boom")
        return _Resp("1.2.3.4")

    monkeypatch.setattr(mu.requests, "get", _v6_fails)
    assert mu.get_user_ip() == {"ipv4": "1.2.3.4", "ipv6": None}

    # Both endpoints fail: only then does it raise.
    def _both_fail(*a, **k):
        raise requests.ConnectionError("boom")

    monkeypatch.setattr(mu.requests, "get", _both_fail)
    with pytest.raises(AssertionError, match="Failed to retrieve IP"):
        mu.get_user_ip()


# ---------------------------------------------------------------------------
# zip_folder
# ---------------------------------------------------------------------------


def test_zip_folder_default_path_and_skips_hidden_files(tmp_path) -> None:
    src = tmp_path / "payload"
    src.mkdir()
    (src / "keep.txt").write_text("kept")
    (src / ".hidden").write_text("skip me")

    mu.zip_folder(str(src))  # no explicit zip_file_path -> "<folder>.zip"
    default_zip = str(src) + ".zip"
    assert os.path.exists(default_zip)
    with zipfile.ZipFile(default_zip) as zf:
        assert zf.namelist() == ["keep.txt"]

    # An explicit destination is honored too.
    custom_zip = tmp_path / "custom.zip"
    mu.zip_folder(str(src), str(custom_zip))
    assert custom_zip.exists()


# ---------------------------------------------------------------------------
# download_file — one fake-response helper shared by every scenario
# ---------------------------------------------------------------------------


class _StreamResp:
    """Minimal stand-in for ``requests.get(..., stream=True)``'s context manager.

    ``leading_empty_chunk`` covers the keep-alive-chunk-must-be-skipped branch;
    a 206 status (when ``range_start`` is set) covers the resume branch.
    """

    def __init__(
        self,
        payload: bytes,
        *,
        content_type: str = "application/octet-stream",
        range_start: int | None = None,
        leading_empty_chunk: bool = False,
    ) -> None:
        self._payload = payload
        self._leading_empty_chunk = leading_empty_chunk
        if range_start:
            self.status_code = 206
            end = len(payload) - 1
            self.headers = {
                "Content-Type": content_type,
                "Content-Range": f"bytes {range_start}-{end}/{len(payload)}",
            }
            self._body = payload[range_start:]
        else:
            self.status_code = 200
            self.headers = {"Content-Type": content_type, "Content-Length": str(len(payload))}
            self._body = payload

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def raise_for_status(self):
        return None

    def iter_content(self, chunk_size=1):
        if self._leading_empty_chunk:
            yield b""  # keep-alive chunk carrying no data, must be skipped
        yield self._body


def _range_aware_get(payload: bytes):
    """``requests.get`` stub honouring an incoming ``Range`` header, for resume tests."""

    def _get(*a, **k):
        headers = k.get("headers") or {}
        rng = headers.get("Range", "")
        start = int(rng.split("=", 1)[1].split("-", 1)[0]) if rng.startswith("bytes=") else 0
        return _StreamResp(payload, range_start=start or None)

    return _get


def test_download_file_fresh_download_then_idempotent_skip(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    payload = b"\x89PNG\r\n\x1a\nfake"
    monkeypatch.setattr(mu, "is_working_url", lambda url: True)
    monkeypatch.setattr(
        mu.requests, "get", lambda *a, **k: _StreamResp(payload, content_type="image/png")
    )

    dest = str(tmp_path / "out.bin")
    meta = mu.download_file("https://example.invalid/x.png", dest, progress=False)
    assert meta["content_type"] == "image/png"
    assert meta["bytes"] == len(payload)
    assert not os.path.exists(dest + ".part")  # atomic finalize leaves no sidecar

    # Second call: existing complete file is reused, network is never touched.
    def _boom(*a, **k):
        raise AssertionError("network should not be touched for a present file")

    monkeypatch.setattr(mu.requests, "get", _boom)
    meta = mu.download_file("https://example.invalid/x.png", dest, progress=False)
    assert meta["bytes"] == len(payload)


def test_download_file_derives_name_and_skips_keepalive_chunks(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    payload = b"data"
    monkeypatch.setattr(mu, "is_working_url", lambda url: True)
    monkeypatch.setattr(
        mu.requests, "get", lambda *a, **k: _StreamResp(payload, leading_empty_chunk=True)
    )
    monkeypatch.chdir(tmp_path)

    meta = mu.download_file("https://example.invalid/dir/name.bin?query=1", progress=False)
    assert meta["path"] == "name.bin"
    with open("name.bin", "rb") as fh:
        assert fh.read() == payload


def test_download_file_resumes_from_partial_sidecar(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    payload = b"0123456789abcdef" * 8  # 128 bytes
    monkeypatch.setattr(mu, "is_working_url", lambda url: True)
    monkeypatch.setattr(mu.requests, "get", _range_aware_get(payload))

    dest = str(tmp_path / "big.bin")
    with open(dest + ".part", "wb") as fh:
        fh.write(payload[:40])  # seed a partial sidecar, as an interrupted run would

    meta = mu.download_file("https://example.invalid/big.bin", dest, progress=False)
    assert meta["resumed"] is True
    with open(dest, "rb") as fh:
        assert fh.read() == payload
    assert not os.path.exists(dest + ".part")


def test_download_file_resume_false_discards_stale_sidecar(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    payload = b"fresh content"
    dest = tmp_path / "fresh.bin"
    (tmp_path / "fresh.bin.part").write_bytes(b"stale garbage that must not survive")

    monkeypatch.setattr(mu, "is_working_url", lambda url: True)
    monkeypatch.setattr(mu.requests, "get", lambda *a, **k: _StreamResp(payload))

    meta = mu.download_file(
        "https://example.invalid/fresh.bin", str(dest), progress=False, resume=False
    )
    assert meta["bytes"] == len(payload)
    with open(dest, "rb") as fh:
        assert fh.read() == payload


def test_download_file_sha256_verify_and_mismatch(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    payload = b"verify me"
    good = hashlib.sha256(payload).hexdigest()
    monkeypatch.setattr(mu, "is_working_url", lambda url: True)
    monkeypatch.setattr(mu.requests, "get", lambda *a, **k: _StreamResp(payload))

    # Matching digest: verified, sidecar finalized.
    dest = str(tmp_path / "v.bin")
    meta = mu.download_file("https://example.invalid/v.bin", dest, progress=False, sha256=good)
    assert meta["sha256"] == good

    # Wrong digest on a fresh download: raises, no partial left behind.
    bad_dest = str(tmp_path / "bad.bin")
    with pytest.raises(ValueError):
        mu.download_file(
            "https://example.invalid/v.bin", bad_dest, progress=False, sha256="00" * 32
        )
    assert not os.path.exists(bad_dest + ".part")


def test_download_file_sha256_against_existing_file_skip_or_redownload(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    monkeypatch.setattr(mu, "is_working_url", lambda url: True)

    # Existing file already matches the pinned digest: skip, network untouched.
    good_payload = b"already here"
    good_digest = hashlib.sha256(good_payload).hexdigest()
    cached = tmp_path / "cached.bin"
    cached.write_bytes(good_payload)

    def _boom(*a, **k):
        raise AssertionError("network should not be touched")

    monkeypatch.setattr(mu.requests, "get", _boom)
    meta = mu.download_file(
        "https://example.invalid/cached.bin", str(cached), progress=False, sha256=good_digest
    )
    assert meta["sha256"] == good_digest

    # Existing file does NOT match: mismatch triggers a real re-download.
    fresh_payload = b"correct content"
    fresh_digest = hashlib.sha256(fresh_payload).hexdigest()
    mismatch = tmp_path / "mismatch.bin"
    mismatch.write_bytes(b"stale wrong content")
    monkeypatch.setattr(mu.requests, "get", lambda *a, **k: _StreamResp(fresh_payload))

    meta = mu.download_file(
        "https://example.invalid/mismatch.bin", str(mismatch), progress=False, sha256=fresh_digest
    )
    assert meta["sha256"] == fresh_digest
    with open(mismatch, "rb") as fh:
        assert fh.read() == fresh_payload


def test_download_file_retries_then_succeeds_or_raises_when_exhausted(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    monkeypatch.setattr(mu, "is_working_url", lambda url: True)
    monkeypatch.setattr(mu.time, "sleep", lambda s: None)  # no real backoff wait

    # One transient failure, then success.
    payload = b"eventually"
    calls = {"n": 0}

    def _flaky(*a, **k):
        calls["n"] += 1
        if calls["n"] == 1:
            raise requests.ConnectionError("boom")
        return _StreamResp(payload)

    monkeypatch.setattr(mu.requests, "get", _flaky)
    dest = str(tmp_path / "r.bin")
    meta = mu.download_file("https://example.invalid/r.bin", dest, progress=False)
    assert meta["bytes"] == len(payload) and calls["n"] == 2

    # Permanently failing: raises once retries are exhausted.
    def _always_fails(*a, **k):
        raise requests.ConnectionError("permanently down")

    monkeypatch.setattr(mu.requests, "get", _always_fails)
    never_dest = str(tmp_path / "never.bin")
    with pytest.raises(requests.ConnectionError):
        mu.download_file("https://example.invalid/never.bin", never_dest, progress=False, retries=1)



class _StatusResp:
    """An answer with a bare status, e.g. 404 or 503, and optional headers."""

    def __init__(self, status: int, headers: dict[str, str] | None = None) -> None:
        self.status_code = status
        self.headers = headers or {}

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code}", response=self)


class _ShortResp(_StreamResp):
    """Announces the full size but stops early, as a connection closed mid-body."""

    def iter_content(self, chunk_size=1):
        yield self._body[: len(self._body) // 2]


def test_download_file_does_not_retry_a_permanent_refusal(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    """A 404 answers the same again: one request, then the error."""
    monkeypatch.setattr(mu.time, "sleep", lambda s: None)
    calls = {"n": 0}

    def _gone(*a, **k):
        calls["n"] += 1
        return _StatusResp(404)

    monkeypatch.setattr(mu.requests, "get", _gone)
    with pytest.raises(requests.HTTPError):
        mu.download_file("https://example.invalid/gone.bin", str(tmp_path / "g.bin"), progress=False, check_url=False)
    assert calls["n"] == 1


def test_download_file_waits_at_least_retry_after(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    """A 503 is retried, and the wait never undercuts the server's Retry-After."""
    waits: list[float] = []
    monkeypatch.setattr(mu.time, "sleep", waits.append)
    answers = iter([_StatusResp(503, {"Retry-After": "42"}), _StreamResp(b"served")])
    monkeypatch.setattr(mu.requests, "get", lambda *a, **k: next(answers))
    meta = mu.download_file("https://example.invalid/busy.bin", str(tmp_path / "b.bin"), progress=False, check_url=False)
    assert meta["bytes"] == len(b"served")
    assert len(waits) == 1 and waits[0] >= 42


def test_download_file_backoff_is_jittered(monkeypatch: pytest.MonkeyPatch) -> None:
    """Two failures at the same attempt do not wait the same time."""
    assert len({round(mu._backoff(2), 6) for _ in range(20)}) > 1
    assert all(0 <= mu._backoff(3) <= mu._BACKOFF_BASE * 2**3 for _ in range(50))


def test_download_file_never_finalizes_a_short_body(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    """A body shorter than its Content-Length is resumed, not renamed as done."""
    monkeypatch.setattr(mu.time, "sleep", lambda s: None)
    payload = b"0123456789" * 10
    resume = _range_aware_get(payload)
    calls = {"n": 0}

    def _get(*a, **k):
        calls["n"] += 1
        return _ShortResp(payload) if calls["n"] == 1 else resume(*a, **k)

    monkeypatch.setattr(mu.requests, "get", _get)
    dest = tmp_path / "short.bin"
    meta = mu.download_file("https://example.invalid/short.bin", str(dest), progress=False, check_url=False)
    assert dest.read_bytes() == payload and meta["resumed"] is True and calls["n"] == 2


def test_download_file_restarts_on_range_not_satisfiable(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    """A 416 on resume drops the sidecar and downloads from zero."""
    monkeypatch.setattr(mu.time, "sleep", lambda s: None)
    payload = b"fresh body"
    dest = tmp_path / "r416.bin"
    (tmp_path / "r416.bin.part").write_bytes(b"stale sidecar longer than the file")

    def _get(*a, **k):
        # Like a real server: the same Range gets the same 416, every time.
        return _StatusResp(416) if "Range" in (k.get("headers") or {}) else _StreamResp(payload)

    monkeypatch.setattr(mu.requests, "get", _get)
    mu.download_file("https://example.invalid/r416.bin", str(dest), progress=False, check_url=False)
    assert dest.read_bytes() == payload


def test_download_file_sends_an_honest_user_agent(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    seen: dict = {}

    def _get(*a, **k):
        seen.update(k.get("headers") or {})
        return _StreamResp(b"x")

    monkeypatch.setattr(mu.requests, "get", _get)
    mu.download_file("https://example.invalid/ua.bin", str(tmp_path / "ua.bin"), progress=False, check_url=False)
    assert seen["User-Agent"].startswith("os-helper/")


def test_download_file_dead_url_raises_even_without_assertions(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    """The precheck raises explicitly, so ``python -O`` cannot strip it."""
    monkeypatch.setattr(mu, "is_working_url", lambda url: False)
    with pytest.raises(AssertionError, match="is not working"):
        mu.download_file("https://example.invalid/dead.bin", str(tmp_path / "d.bin"), progress=False)


def test_sha256_file_is_public() -> None:
    import os_helper as osh

    assert osh.sha256_file is mu.sha256_file


# ---------------------------------------------------------------------------
# unzip_folder
# ---------------------------------------------------------------------------


def _archive(tmp_path, members: dict[str, bytes]) -> str:
    """A zip holding exactly these members, written by hand."""
    path = tmp_path / "bundle.zip"
    with zipfile.ZipFile(path, "w") as zf:
        for name, payload in members.items():
            zf.writestr(name, payload)
    return str(path)


def test_unzip_folder_round_trips_zip_folder(tmp_path) -> None:
    src = tmp_path / "src"
    (src / "deep").mkdir(parents=True)
    (src / "a.txt").write_text("alpha")
    (src / "deep" / "b.txt").write_text("beta")
    mu.zip_folder(str(src))

    out = mu.unzip_folder(str(tmp_path / "src.zip"), str(tmp_path / "out"))
    assert (pathlib.Path(out) / "a.txt").read_text() == "alpha"
    assert (pathlib.Path(out) / "deep" / "b.txt").read_text() == "beta"


def test_unzip_folder_defaults_beside_the_archive(tmp_path) -> None:
    archive = _archive(tmp_path, {"only.txt": b"x"})
    out = mu.unzip_folder(archive)
    assert pathlib.Path(out).name == "bundle"
    assert (pathlib.Path(out) / "only.txt").read_bytes() == b"x"


def test_unzip_folder_leaves_a_populated_destination_alone(tmp_path) -> None:
    """Idempotence : un dossier déjà rempli est un cache, pas une erreur."""
    archive = _archive(tmp_path, {"new.txt": b"fresh"})
    dest = tmp_path / "out"
    dest.mkdir()
    (dest / "old.txt").write_text("kept")

    assert mu.unzip_folder(archive, str(dest)) == str(dest)
    assert (dest / "old.txt").read_text() == "kept"
    assert not (dest / "new.txt").exists()


def test_unzip_folder_overwrites_when_asked(tmp_path) -> None:
    archive = _archive(tmp_path, {"new.txt": b"fresh"})
    dest = tmp_path / "out"
    dest.mkdir()
    (dest / "old.txt").write_text("kept")

    mu.unzip_folder(archive, str(dest), overwrite=True)
    assert (dest / "new.txt").read_bytes() == b"fresh"


def test_unzip_folder_refuses_a_member_escaping_upwards(tmp_path) -> None:
    """``extractall`` écrirait ce membre hors du dossier ; nous refusons."""
    archive = _archive(tmp_path, {"../escaped.txt": b"nope"})
    with pytest.raises(ValueError, match="escape"):
        mu.unzip_folder(archive, str(tmp_path / "out"))
    assert not (tmp_path / "escaped.txt").exists()


def test_unzip_folder_refuses_a_deeply_escaping_member(tmp_path) -> None:
    archive = _archive(tmp_path, {"ok/../../escaped.txt": b"nope"})
    with pytest.raises(ValueError, match="escape"):
        mu.unzip_folder(archive, str(tmp_path / "out"))


def test_unzip_folder_refuses_a_symlink_member(tmp_path) -> None:
    """Un lien symbolique est une seconde façon de sortir du dossier."""
    path = tmp_path / "linky.zip"
    with zipfile.ZipFile(path, "w") as zf:
        entry = zipfile.ZipInfo("link")
        entry.external_attr = 0xA1FF << 16  # lrwxrwxrwx
        zf.writestr(entry, "/etc/passwd")
    with pytest.raises(ValueError, match="symlink"):
        mu.unzip_folder(str(path), str(tmp_path / "out"))


def test_unzip_folder_refuses_a_missing_archive(tmp_path) -> None:
    with pytest.raises(AssertionError):
        mu.unzip_folder(str(tmp_path / "absent.zip"))


def test_unzip_folder_nothing_is_written_when_a_member_is_refused(tmp_path) -> None:
    """Le contrôle passe avant toute écriture, pas pendant."""
    archive = _archive(tmp_path, {"good.txt": b"ok", "../bad.txt": b"nope"})
    dest = tmp_path / "out"
    with pytest.raises(ValueError):
        mu.unzip_folder(archive, str(dest))
    assert not (dest / "good.txt").exists()

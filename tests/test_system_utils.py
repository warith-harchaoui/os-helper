"""
Tests for os_helper.system_utils.

OS-detection dispatches purely on ``platform.system()``, so tests drive the
real ``windows``/``linux``/``macos``/``unix``/``openfile`` logic by mocking
that one boundary rather than each function individually. ``system()`` is
exercised with real subprocess calls (``python -c ...``) since it is a thin,
security-relevant wrapper (``shell=False``) worth testing for real.

Usage Example
-------------
>>> #   pytest tests/test_system_utils.py --cov=os_helper.system_utils

Author
------
Warith Harchaoui, Ph.D. — https://linkedin.com/in/warith-harchaoui/
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from os_helper import system_utils


def test_os_detection_dispatches_on_platform_system(monkeypatch: pytest.MonkeyPatch) -> None:
    cases = [
        ("Windows", True, False, False, False),
        ("Linux", False, True, False, True),
        ("Darwin", False, False, True, True),
        ("FreeBSD", False, False, False, False),
    ]
    for reported, windows, linux_, macos_, unix_ in cases:
        monkeypatch.setattr(system_utils.platform, "system", lambda r=reported: r)
        assert system_utils.windows() is windows, reported
        assert system_utils.linux() is linux_, reported
        assert system_utils.macos() is macos_, reported
        assert system_utils.unix() is unix_, reported


def test_get_nb_workers_pool_size_env_override_and_no_cpu_count(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(system_utils.os, "cpu_count", lambda: 4)
    monkeypatch.delenv("NB_WORKERS", raising=False)

    assert system_utils.get_nb_workers(0) == 4  # explicit "whole pool"
    assert system_utils.get_nb_workers(2) == 2  # positive -> taken literally
    assert system_utils.get_nb_workers(-1) == 4  # sklearn convention: all cores
    assert system_utils.get_nb_workers(-2) == 3  # all but one
    assert system_utils.get_nb_workers(-10) == 1  # clamped at a single worker

    monkeypatch.setenv("NB_WORKERS", "8")
    assert system_utils.get_nb_workers(0) == 8

    # A malformed override must not crash: warn and fall back to auto-detect.
    monkeypatch.setenv("NB_WORKERS", "not-a-number")
    assert system_utils.get_nb_workers(0) == 4

    # os.cpu_count() returning None (exotic sandbox) falls back to 1 worker.
    monkeypatch.delenv("NB_WORKERS", raising=False)
    monkeypatch.setattr(system_utils.os, "cpu_count", lambda: None)
    assert system_utils.get_nb_workers(0) == 1


def test_getpid_matches_real_process() -> None:
    assert system_utils.getpid() == str(os.getpid())


def test_system_runs_command_and_captures_output() -> None:
    result = system_utils.system(f"{sys.executable} -c \"print('hello')\"")
    assert result["out"].strip() == "hello"
    assert result["err"] == ""


def test_system_log_false_writes_no_log_line(caplog: pytest.LogCaptureFixture) -> None:
    argv = [sys.executable, "-c", "print('quiet')"]
    with caplog.at_level("INFO", logger=system_utils.__name__):
        result = system_utils.system(argv, log=False)
    assert result["out"].strip() == "quiet"
    assert not [r for r in caplog.records if "Executing system command" in r.getMessage()]

    with caplog.at_level("INFO", logger=system_utils.__name__):
        system_utils.system(argv)
    assert [r for r in caplog.records if "Executing system command" in r.getMessage()]


def test_system_exit_code_checked_vs_tolerated() -> None:
    with pytest.raises(AssertionError, match="failed with exit code"):
        system_utils.system(f"{sys.executable} -c \"import sys; sys.exit(1)\"")

    result = system_utils.system(
        f"{sys.executable} -c \"import sys; sys.exit(1)\"", check_exitcode=False
    )
    assert result["out"] == ""


def test_system_expected_output_check(tmp_path) -> None:
    target = tmp_path / "out.txt"
    # The command itself creates the expected artefact. ``repr()`` rather
    # than raw interpolation: a Windows path is full of backslashes, and
    # splicing it straight into a Python string literal risks forming an
    # accidental escape sequence (e.g. ``\U`` reads as the 8-hex-digit
    # Unicode escape, a SyntaxError in the spawned interpreter for anything
    # but a coincidental hex run) -- ``repr()`` escapes it correctly for
    # re-parsing regardless of the host OS's path separator.
    system_utils.system(
        f"{sys.executable} -c \"open({str(target)!r}, 'w').write('x')\"",
        expected_output=str(target),
    )
    assert target.exists()

    # Declaring an expected artefact that never appears raises.
    missing = tmp_path / "never-created.txt"
    with pytest.raises(AssertionError, match="does not exist or is empty"):
        system_utils.system(f"{sys.executable} -c \"pass\"", expected_output=str(missing))


def _capture_popen_args(monkeypatch: pytest.MonkeyPatch) -> dict[str, list[str]]:
    """Fake ``windows()`` True and ``Popen`` to record its argv, without
    spawning a real process -- lets these Windows-only branches run on any
    (POSIX) test runner instead of requiring a real Windows machine."""
    captured: dict[str, list[str]] = {}

    class _FakeProc:
        returncode = 0

        def communicate(self, input=None, timeout=None):
            return b"", b""

    def _fake_popen(args, **kwargs):
        captured["args"] = args
        return _FakeProc()

    monkeypatch.setattr(system_utils, "windows", lambda: True)
    monkeypatch.setattr(system_utils, "Popen", _fake_popen)
    return captured


def test_system_preserves_windows_backslash_paths(monkeypatch: pytest.MonkeyPatch) -> None:
    # Regression test: plain ``shlex.split`` is POSIX-oriented and treats an
    # unescaped backslash as an escape character, so on a real Windows box a
    # command built from ``sys.executable`` (e.g.
    # ``C:\hostedtoolcache\...\python.exe``) got mangled into
    # ``C:hostedtoolcache...python.exe`` and the spawned process could never
    # be found.
    captured = _capture_popen_args(monkeypatch)

    windows_path = r"C:\hostedtoolcache\windows\Python\3.12.10\x64\python.exe"
    system_utils.system(f'{windows_path} -c "print(1)"')

    assert captured["args"] == [windows_path, "-c", "print(1)"]


def test_system_preserves_backslashes_inside_quoted_argument(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Regression test for a second, subtler bite of the same POSIX-vs-Windows
    # mismatch: an argument that is ITSELF a Python source string embedding a
    # Windows path, e.g. an inline ``-c "open(r'C:\...\out.txt', 'w')"`` used
    # to create ``expected_output``. An early fix that blanket-doubled every
    # backslash in the whole command corrupted this case even after fixing
    # the bare-executable-path case above: doubling backslashes that were
    # already correctly escaped for the *subprocess's own* Python parser
    # left it with twice as many as intended.
    captured = _capture_popen_args(monkeypatch)

    exe = r"C:\hostedtoolcache\windows\Python\3.12.10\x64\python.exe"
    target = r"C:\Users\runneradmin\AppData\Local\Temp\out.txt"
    code = f"open({target!r}, 'w').write('x')"
    system_utils.system(f'{exe} -c "{code}"')

    assert captured["args"] == [exe, "-c", code]


def test_openfile_dispatches_by_platform(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []
    monkeypatch.setattr(system_utils, "system", lambda cmd, **kw: calls.append(cmd))

    monkeypatch.setattr(system_utils.platform, "system", lambda: "Darwin")
    system_utils.openfile("/path/to/some file.txt")
    assert calls[-1] == "open '/path/to/some file.txt'"

    monkeypatch.setattr(system_utils.platform, "system", lambda: "Linux")
    system_utils.openfile("/path/to/report.pdf")
    assert calls[-1] == "xdg-open /path/to/report.pdf"

    monkeypatch.setattr(system_utils.platform, "system", lambda: "FreeBSD")
    with pytest.raises(OSError, match="Unsupported operating system"):
        system_utils.openfile("/path/to/report.pdf")

    # Windows uses os.startfile directly, not the system()/subprocess path.
    monkeypatch.setattr(system_utils.platform, "system", lambda: "Windows")
    startfile_calls: list[str] = []
    # os.startfile only exists on Windows; inject a stand-in for this test.
    monkeypatch.setattr(
        system_utils.os, "startfile", lambda path: startfile_calls.append(path), raising=False
    )
    system_utils.openfile("C:\\report.pdf")
    assert startfile_calls == ["C:\\report.pdf"]


def test_checks_still_raise_under_python_dash_o(tmp_path: Path) -> None:
    # ``python -O`` strips every ``assert`` statement. The checks the
    # docstrings promise (a failed command, a missing file or folder) must
    # raise there too, so each is an explicit ``raise AssertionError``.
    probe = (
        "import sys, os_helper as osh\n"
        "def raises(f, *a, **k):\n"
        "    try:\n"
        "        f(*a, **k)\n"
        "    except AssertionError:\n"
        "        return True\n"
        "    return False\n"
        "missing = 'definitely-missing-os-helper-probe'\n"
        "ok = [\n"
        "    raises(osh.system, [sys.executable, '-c', 'raise SystemExit(3)']),\n"
        "    raises(osh.checkfile, missing),\n"
        "    raises(osh.folder_name_ext, missing, checkpath=True),\n"
        "    raises(osh.zip_folder, missing),\n"
        "    raises(osh.unzip_folder, missing + '.zip'),\n"
        "]\n"
        "print(ok)\n"
        "sys.exit(0 if all(ok) else 1)\n"
    )
    proc = subprocess.run(
        [sys.executable, "-O", "-c", probe],
        capture_output=True,
        text=True,
        timeout=120,
        cwd=tmp_path,
        env={**os.environ, "PYTHONPATH": str(Path(__file__).resolve().parents[1])},
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr

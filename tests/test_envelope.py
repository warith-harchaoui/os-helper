"""The JSON envelope every command line of the suite prints, and its one error line.

Eleven bricks carried their own copy of this module until 2026-12-29; the
copies drifted (``default=str`` in one, ``__cause__`` unwrapping in three,
``wants_json`` in four). These tests pin the one shared version that replaced
them, case by case.

Author
------
Warith Harchaoui, Ph.D. — https://linkedin.com/in/warith-harchaoui/
"""

from __future__ import annotations

import datetime as dt
import json

import click
import pytest
from click.testing import CliRunner

from os_helper import envelope


class _Cli(envelope.Group):
    json_by_default = frozenset({"health", "when", "extra", "stop"})
    exit_codes_on_failure = {"valid": 2}


@click.group(cls=_Cli)
def cli() -> None:
    """A miniature brick."""


@cli.command()
def health() -> None:
    envelope.emit({"status": "ok"})


@cli.command()
def when() -> None:
    # A value json cannot encode natively, as yt-dlp hands over.
    envelope.emit({"date": dt.date(2026, 12, 29), "tags": {"a"}})


@cli.command()
@click.option("--json", "as_json", is_flag=True)
def missing(as_json: bool) -> None:
    raise FileNotFoundError("no deck.md")


@cli.command()
def valid() -> None:
    raise ValueError("cannot reach the URL")


@cli.command()
def extra() -> None:
    try:
        import not_a_real_module  # noqa: F401
    except ImportError as exc:
        raise click.ClickException("install the [x] extra") from exc


@cli.command()
def stop() -> None:
    raise KeyboardInterrupt


@cli.command()
def bug() -> None:
    raise TypeError("a real bug")


def _run(*args: str):
    return CliRunner().invoke(cli, list(args))


def _envelope(stdout: str) -> dict:
    payload = json.loads(stdout)
    assert set(payload) == {"ok", "data", "error"}
    return payload


def test_a_result_is_wrapped() -> None:
    r = _run("health")
    assert r.exit_code == 0
    assert _envelope(r.stdout) == {"ok": True, "data": {"status": "ok"}, "error": None}


def test_values_json_cannot_encode_are_written_as_text() -> None:
    data = _envelope(_run("when").stdout)["data"]
    assert data["date"] == "2026-12-29"


def test_an_outside_failure_is_one_line_and_exit_1() -> None:
    r = _run("missing")
    assert r.exit_code == 1
    assert r.stdout == ""
    assert r.stderr.strip() == "Error: FileNotFoundError: no deck.md"


def test_a_failure_in_json_mode_is_a_failed_envelope() -> None:
    r = _run("missing", "--json")
    assert r.exit_code == 1
    payload = _envelope(r.stdout)
    assert payload["ok"] is False and payload["data"] is None
    assert payload["error"] == {"type": "FileNotFoundError", "message": "no deck.md"}
    assert r.stderr.startswith("Error: FileNotFoundError: ")


def test_a_yes_no_check_fails_with_2() -> None:
    assert _run("valid").exit_code == 2


def test_a_wrapped_exception_keeps_its_own_type() -> None:
    r = _run("extra")
    assert _envelope(r.stdout)["error"]["type"] == "ModuleNotFoundError"


def test_ctrl_c_exits_130() -> None:
    r = _run("stop")
    assert r.exit_code == envelope.INTERRUPTED == 130
    assert _envelope(r.stdout)["error"]["type"] == "KeyboardInterrupt"


def test_a_bug_keeps_its_traceback() -> None:
    r = _run("bug")
    assert isinstance(r.exception, TypeError)


def test_a_subclass_narrows_wants_json() -> None:
    class _Markdown(_Cli):
        def wants_json(self, args: list[str]) -> bool:
            return "--markdown" not in args and super().wants_json(args)

    assert _Markdown().wants_json(["health"]) is True
    assert _Markdown().wants_json(["health", "--markdown"]) is False


def test_fail_prints_the_failed_envelope(capsys: pytest.CaptureFixture[str]) -> None:
    envelope.fail("ValueError", "empty deck")
    assert _envelope(capsys.readouterr().out)["error"]["message"] == "empty deck"


def test_import_os_helper_stays_click_free() -> None:
    import os_helper

    assert "envelope" not in os_helper.__all__

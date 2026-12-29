"""
Hard cases for os_helper.system_utils.system().

Every test runs the real interpreter as the child and has it echo its own
argv back as JSON, so what is asserted is exactly what the program received:
apostrophes, spaces, quotes, backslashes, ``$``, braces, accents, a leading
dash and an empty argument, through the list form and through a
``values=`` template. The error paths check the messages a caller reads.

Author
------
Warith Harchaoui, Ph.D. — https://linkedin.com/in/warith-harchaoui/
"""

from __future__ import annotations

import json
import logging
import sys

import pytest

from os_helper import system_utils

# The child prints its argv (minus the script itself) as JSON.
ECHO = "import json, sys; print(json.dumps(sys.argv[1:]))"

HARD_VALUES = [
    "l'été 2026.mp4",
    'il a dit "non"',
    "a b  c",
    "back\\slash\\path",
    "$HOME and ${PATH}",
    "{not a placeholder}",
    "--looks-like-a-flag",
    "",
    "tab\there",
    "ligne\nsuivante",
    "*.md",
    "; rm -rf / #",
    "日本語 émoji 🎉",
]


def _argv_received(result: dict) -> list[str]:
    """Decode the JSON argv the ECHO child printed.

    Parameters
    ----------
    result : dict
        What :func:`system_utils.system` returned.

    Returns
    -------
    list of str
        The arguments the child received.
    """
    return json.loads(result["out"])


@pytest.mark.parametrize("value", HARD_VALUES)
def test_a_list_delivers_every_hard_value_untouched(value: str) -> None:
    out = system_utils.system([sys.executable, "-c", ECHO, value])
    assert _argv_received(out) == [value]


@pytest.mark.parametrize("value", HARD_VALUES)
def test_a_template_delivers_every_hard_value_as_one_argument(value: str) -> None:
    out = system_utils.system(
        "{py} -c {code} --in {src}",
        values={"py": sys.executable, "code": ECHO, "src": value},
    )
    assert _argv_received(out) == ["--in", value]


def test_a_value_inside_a_token_stays_in_that_token() -> None:
    out = system_utils.system(
        "{py} -c {code} --out={dst}",
        values={"py": sys.executable, "code": ECHO, "dst": "l'été 2026.mp3"},
    )
    assert _argv_received(out) == ["--out=l'été 2026.mp3"]


def test_template_braces_escape_and_non_identifiers_stay_literal() -> None:
    out = system_utils.system(
        "{py} -c {code} {{x}} {1} {a-b}",
        values={"py": sys.executable, "code": ECHO},
    )
    assert _argv_received(out) == ["{x}", "{1}", "{a-b}"]


def test_without_values_braces_mean_nothing() -> None:
    out = system_utils.system([sys.executable, "-c", ECHO, "{src}"])
    assert _argv_received(out) == ["{src}"]


def test_values_also_fill_a_list() -> None:
    out = system_utils.system([sys.executable, "-c", ECHO, "{src}"], values={"src": "a'b"})
    assert _argv_received(out) == ["a'b"]


def test_non_string_values_and_path_objects_are_converted(tmp_path) -> None:
    target = tmp_path / "dossier d'été"
    out = system_utils.system([sys.executable, "-c", ECHO, target, 3])
    assert _argv_received(out) == [str(target), "3"]


def test_a_missing_placeholder_names_itself() -> None:
    with pytest.raises(KeyError, match=r"\{dst\}"):
        system_utils.system("echo {dst}", values={"src": "x"})


@pytest.mark.skipif(system_utils.windows(), reason="on Windows an apostrophe opens no quote")
def test_an_open_apostrophe_in_a_string_explains_the_fix() -> None:
    with pytest.raises(ValueError, match="values="):
        system_utils.system("echo l'été.mp4")


def test_on_windows_rules_an_apostrophe_is_an_ordinary_character() -> None:
    assert system_utils.split_command("echo l'été.mp4", windows_rules=True) == ["echo", "l'été.mp4"]


@pytest.mark.parametrize("cmd", ["", "   ", []])
def test_an_empty_command_is_refused(cmd) -> None:
    with pytest.raises(ValueError, match="empty command"):
        system_utils.system(cmd)


def test_a_missing_program_is_named() -> None:
    with pytest.raises(FileNotFoundError, match="no-such-program-xyz"):
        system_utils.system(["no-such-program-xyz", "--version"])


def test_a_nul_byte_gives_a_clear_value_error() -> None:
    with pytest.raises(ValueError, match="NUL byte"):
        system_utils.system([sys.executable, "-c", ECHO, "a\x00b"])


def test_shell_syntax_in_a_string_warns(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.WARNING, logger=system_utils.logger.name):
        out = system_utils.system(f'"{sys.executable}" -c "{ECHO}" "|" ~/x')
    assert _argv_received(out) == ["|", "~/x"]
    warned = " ".join(r.getMessage() for r in caplog.records)
    assert "shell operator" in warned
    assert "home shortcut" in warned


def test_values_never_trigger_the_shell_warning(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.WARNING, logger=system_utils.logger.name):
        system_utils.system(
            "{py} -c {code} {v}",
            values={"py": sys.executable, "code": ECHO, "v": "*.md | $HOME"},
        )
    assert not [r for r in caplog.records if r.levelno >= logging.WARNING]


def test_a_plain_string_command_is_unchanged() -> None:
    out = system_utils.system(f'"{sys.executable}" -c "{ECHO}" "a b" c')
    assert _argv_received(out) == ["a b", "c"]

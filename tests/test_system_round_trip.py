"""``osh.system`` delivers every argument byte for byte, and never runs a shell.

Warith, 2026-12-29: the function has to survive escapes, apostrophes, quotes,
accents and spaces. Each test here either runs a real child (the interpreter,
echoing its argv as JSON) or checks the pure splitter against its inverse, so
what is asserted is what a program would receive. The Windows rules are tested
on every platform through ``windows_rules=True``: they are pure functions.

Author
------
Warith Harchaoui, Ph.D. — https://linkedin.com/in/warith-harchaoui/
"""

from __future__ import annotations

import json
import locale
import random
import subprocess
import sys
from pathlib import Path

import pytest

from os_helper import system_utils as su

ECHO = "import json, sys; print(json.dumps(sys.argv[1:]))"

# Every character class that has ever broken a command line, alone and mixed.
HOSTILE = [
    "",
    " ",
    "  two  spaces  ",
    "'",
    '"',
    "''",
    '""',
    "it's",
    "l'été",
    'say "hi"',
    "\"it's\" she said",
    "\\",
    "\\\\",
    "a\\",
    "a\\\\",
    '\\"',
    '\\\\"',
    'a\\"b',
    '"\\',
    "\\\\server\\share\\dossier d'été\\",
    "C:\\Program Files\\App\\",
    "C:\\Users\\Zoé\\AppData\\Local\\Temp\\out.txt",
    "$HOME",
    "${PATH}",
    "$(whoami)",
    "`id`",
    "; rm -rf / #",
    "a|b",
    "a && b",
    "a || b",
    "> out.txt",
    "< in.txt",
    "2>&1",
    "*",
    "*.md",
    "?",
    "[a-z]",
    "~",
    "~/x",
    "#comment",
    "%PATH%",
    "^",
    "!",
    "!!",
    "&",
    "(",
    ")",
    "{}",
    "{src}",
    "\t",
    "tab\there",
    "\n",
    "ligne\nsuivante",
    "\r\n",
    "é à ç ô ù ï",
    "Ærøskøbing",
    "日本語",
    "🙂🎉",
    "e\u0301",  # e + combining acute: two code points, one letter
    "\u200b",  # zero-width space
    "\u00a0",  # no-break space
    "-",
    "--",
    "-n",
    '--flag="quoted"',
    "key=value with spaces",
    "=",
]


def _echo(argv: list[object]) -> list[str]:
    """Run the echo child through ``system`` with an argv list and decode its argv.

    Parameters
    ----------
    argv : list
        The arguments after the script.

    Returns
    -------
    list of str
        What the child received.
    """
    return json.loads(su.system([sys.executable, "-c", ECHO, *argv])["out"])


@pytest.mark.parametrize("value", HOSTILE)
def test_a_list_argument_arrives_byte_for_byte(value: str) -> None:
    assert _echo([value]) == [value]


def test_the_whole_corpus_in_one_call() -> None:
    assert _echo(HOSTILE) == HOSTILE


@pytest.mark.parametrize("value", HOSTILE)
def test_a_quoted_string_round_trips_through_a_real_child(value: str) -> None:
    line = su.command_line([sys.executable, "-c", ECHO, value])
    assert json.loads(su.system(line)["out"]) == [value]


@pytest.mark.parametrize("value", HOSTILE)
def test_a_template_value_is_one_argument(value: str) -> None:
    out = su.system("{py} -c {code} {v}", values={"py": sys.executable, "code": ECHO, "v": value})
    assert json.loads(out["out"]) == [value]


@pytest.mark.parametrize("windows_rules", [False, True])
@pytest.mark.parametrize("value", HOSTILE)
def test_split_inverts_command_line(value: str, windows_rules: bool) -> None:
    argv = ["prog", value, "tail"]
    line = su.command_line(argv, windows_rules=windows_rules)
    assert su.split_command(line, windows_rules=windows_rules) == argv


@pytest.mark.parametrize("windows_rules", [False, True])
def test_seeded_fuzz_round_trip(windows_rules: bool) -> None:
    """3,000 random argvs over the hostile alphabet; the seed replays a failure."""
    alphabet = list(" \t\n'\"\\$`;|&<>*?~#%^!(){}[]=-éà日🙂\u200bxyz0")
    rng = random.Random(20261229)
    for case in range(3000):
        argv = [
            "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 12)))
            for _ in range(rng.randint(1, 5))
        ]
        line = su.command_line(argv, windows_rules=windows_rules)
        assert su.split_command(line, windows_rules=windows_rules) == argv, (case, argv, line)


def test_seeded_fuzz_through_a_real_child() -> None:
    alphabet = list(" '\"\\$`;|&<>*~é日🙂\t")
    rng = random.Random(29122026)
    argv = ["".join(rng.choice(alphabet) for _ in range(rng.randint(0, 20))) for _ in range(60)]
    assert _echo(argv) == argv


# Microsoft's documented examples for parsing C command-line arguments.
@pytest.mark.parametrize(
    ("line", "argv"),
    [
        ('"abc" d e', ["abc", "d", "e"]),
        (r"a\\\b d" + '"e f"g h', [r"a\\\b", "de fg", "h"]),
        (r"a\\\"b c d", [r"a\"b", "c", "d"]),
        (r"a\\\\" + '"b c" d e', [r"a\\b c", "d", "e"]),
        # Microsoft's ``a"b"" c d`` ends inside quotes; split_command refuses an
        # open quote (see the test below), so the closed form stands in.
        ('a"b"" c d"', ['ab" c d']),
        ('""', [""]),
        ("  lead  and  trail  ", ["lead", "and", "trail"]),
        ("it's 'not' grouped", ["it's", "'not'", "grouped"]),
    ],
)
def test_windows_split_follows_the_c_runtime(line: str, argv: list[str]) -> None:
    assert su.split_command(line, windows_rules=True) == argv


@pytest.mark.parametrize("windows_rules", [False, True])
def test_an_unclosed_quote_is_a_clear_error(windows_rules: bool) -> None:
    with pytest.raises(ValueError, match="cannot split"):
        su.split_command('ffmpeg -i "unclosed', windows_rules=windows_rules)
    with pytest.raises(ValueError, match="cannot split"):
        su.split_command('a"b"" c d', windows_rules=windows_rules)


@pytest.mark.parametrize(
    "payload",
    ["; touch {canary}", "$(touch {canary})", "`touch {canary}`", "&& touch {canary}", "| touch {canary}"],
)
def test_no_shell_ever_runs(tmp_path: Path, payload: str) -> None:
    """An injection attempt reaches the program as text; the canary never appears."""
    canary = tmp_path / "PWNED"
    text = payload.format(canary=canary)
    assert _echo([text]) == [text]
    su.system(su.command_line([sys.executable, "-c", ECHO, text]))
    su.system("{py} -c {code} {v}", values={"py": sys.executable, "code": ECHO, "v": text})
    assert not canary.exists()


def test_stdin_text_and_bytes_reach_the_child() -> None:
    # The child echoes bytes: a text write would go through its own code page,
    # which on Windows cannot encode the emoji and tests Python, not system().
    read = "import sys; sys.stdout.buffer.write(sys.stdin.buffer.read())"
    assert su.system([sys.executable, "-c", read], stdin="l'été \"ok\"\n")["out"] == "l'été \"ok\"\n"
    assert su.system([sys.executable, "-c", read], stdin="🙂".encode())["out"] == "🙂"


def test_a_child_reading_stdin_never_hangs() -> None:
    read = "import sys; print(repr(sys.stdin.read()))"
    assert su.system([sys.executable, "-c", read], timeout=30)["out"].strip() == "''"


@pytest.mark.skipif(su.windows(), reason="90,000 characters exceed the Windows command line")
def test_a_long_argument_arrives_whole() -> None:
    long = "é'\"" * 30_000
    assert _echo([long]) == [long]


@pytest.mark.skipif(not su.windows(), reason="the Windows limit only binds on Windows")
def test_a_long_argument_under_the_windows_limit_arrives_whole() -> None:
    long = "é'\"" * 7_000
    assert _echo([long]) == [long]


def test_an_overlong_windows_line_names_the_fix() -> None:
    with pytest.raises(ValueError, match="stdin="):
        su._refuse_overlong_line(["prog", "x" * 33_000], windows_rules=True)


def test_a_line_under_the_limit_or_on_posix_passes() -> None:
    su._refuse_overlong_line(["prog", "x" * 30_000], windows_rules=True)
    su._refuse_overlong_line(["prog", "x" * 90_000], windows_rules=False)


def test_windows_output_in_the_code_page_is_read_back() -> None:
    raw = "l'été \"ok\"\r\n".encode("cp1252")
    assert su._decode_output(raw, windows_rules=True, codepage="cp1252") == "l'été \"ok\"\n"


def test_utf8_output_stays_utf8_on_windows() -> None:
    raw = "🙂 là\r\n".encode()
    assert su._decode_output(raw, windows_rules=True, codepage="cp1252") == "🙂 là\n"


def test_posix_output_keeps_its_line_ends_and_marks_bad_bytes() -> None:
    assert su._decode_output(b"a\r\nb\xff", windows_rules=False) == "a\r\nb\ufffd"


def test_paths_bytes_and_numbers_are_arguments(tmp_path: Path) -> None:
    p = tmp_path / "dossier d'été" / "a b.txt"
    assert _echo([p, b"bytes arg", 3, 2.5]) == [str(p), "bytes arg", "3", "2.5"]


@pytest.mark.parametrize("bad", [None, True, object()])
def test_an_argument_without_text_is_refused(bad: object) -> None:
    with pytest.raises(TypeError, match="argument 3"):
        su.system([sys.executable, "-c", ECHO, bad])


def test_non_utf8_output_is_read_not_raised() -> None:
    out = su.system([sys.executable, "-c", "import sys; sys.stdout.buffer.write(b'ok\\xff')"])["out"]
    # Windows reads a non-UTF-8 byte in the ANSI code page; elsewhere it is U+FFFD.
    codepage = locale.getpreferredencoding(False)
    assert out == (b"ok\xff".decode(codepage, errors="replace") if su.windows() else "ok\ufffd")


def test_the_exit_code_comes_back_when_not_checked() -> None:
    res = su.system([sys.executable, "-c", "import sys; sys.exit(7)"], check_exitcode=False)
    assert res["code"] == 7


def test_a_timeout_kills_the_child() -> None:
    with pytest.raises(subprocess.TimeoutExpired):
        su.system([sys.executable, "-c", "import time; time.sleep(30)"], timeout=0.5)


def test_one_stray_byte_on_windows_garbles_only_its_own_line() -> None:
    # An OpenSSH listing: UTF-8 names, then one line with a lone 0xE5 byte.
    raw = "café.txt\r\n字.txt\r\n".encode() + b"bad \xe5 byte\r\n"
    text = su._decode_output(raw, windows_rules=True, codepage="cp1252")
    assert text.splitlines()[:2] == ["café.txt", "字.txt"]
    assert text.splitlines()[2] == "bad å byte"


def test_an_explicit_encoding_wins_and_replaces_only_the_bad_byte() -> None:
    raw = "café\r\n".encode() + b"\xe5\r\n"
    text = su._decode_output(raw, windows_rules=True, codepage="cp1252", encoding="utf-8")
    assert text == "café\n�\n"


def test_system_takes_the_encoding_through() -> None:
    import sys

    code = "import sys; sys.stdout.buffer.write('é'.encode('utf-8') + bytes([0xE5]))"
    out = su.system([sys.executable, "-c", code], encoding="utf-8", log=False)["out"]
    assert out == "é�"

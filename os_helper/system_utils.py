"""
System Utilities

A script that needs to know "which operating system am I running on" or
"run this shell command and give me its output" would otherwise reach for
``sys.platform`` string comparisons and ``subprocess.run`` calls scattered
across the codebase, each one slightly different. This module gives every
helper in the suite the same answer to those two questions: a handful of
one-line OS checks (``windows()``, ``linux()``, ``macos()``, ``unix()``),
and :func:`system`, a ``subprocess`` wrapper that never opens a shell (so a
filename with a stray ``;`` in it cannot be interpreted as a second
command) and returns captured stdout/stderr as a plain dict instead of a
``CompletedProcess`` object the caller has to know how to unpack.

Usage example
-------------
>>> import os_helper as osh
>>> osh.unix()  # doctest: +SKIP
True
>>> osh.system("echo hello")["out"].strip()
'hello'

Author
------
Warith HARCHAOUI, https://linkedin.com/in/warith-harchaoui
"""

# Postpone annotation evaluation so ``str | None`` style unions work on every
# supported interpreter and never cost anything at import time.
from __future__ import annotations

import locale
import logging
import os
import platform
import re
import shlex
import subprocess
import sys

# We use ``Popen`` directly (rather than ``subprocess.run``) so callers get
# both captured stdout and stderr back as a dict without extra plumbing.
from collections.abc import Mapping, Sequence
from subprocess import DEVNULL, PIPE, Popen, TimeoutExpired

from .path_utils import dir_exists, file_exists
from .string_utils import emptystring

logger = logging.getLogger(__name__)


def windows() -> bool:
    """
    Determine if the current operating system is Windows.

    Returns
    -------
    bool
        True if the operating system is Windows, False otherwise.
    """
    # ``platform.system()`` returns "Windows"; lower-casing makes the check
    # robust against any casing quirk across Python builds.
    return platform.system().lower().startswith("win")


def linux() -> bool:
    """
    Determine if the current operating system is Linux.

    Returns
    -------
    bool
        True if the operating system is Linux, False otherwise.
    """
    # Linux reports "Linux"; the prefix match tolerates any suffix variants.
    return platform.system().lower().startswith("linux")


def macos() -> bool:
    """
    Determine if the current operating system is macOS.

    Returns
    -------
    bool
        True if the operating system is macOS, False otherwise.
    """
    # macOS identifies itself as "Darwin" (the kernel), not "macOS".
    return platform.system().lower().startswith("darwin")


def unix() -> bool:
    """
    Determine if the current operating system is Unix-based (Linux or macOS).

    Returns
    -------
    bool
        True if the operating system is Unix-based (Linux or macOS), False otherwise.
    """
    # "Unix-like" here means the POSIX pair we support; both share the same
    # ``xdg-open``/``open`` and forking behaviour the rest of the module relies on.
    return linux() or macos()


def get_nb_workers(workers: int = -1) -> int:
    """
    Resolve a worker count, following scikit-learn's ``n_jobs`` convention.

    The default pool size is ``os.cpu_count()`` (or 1 if that returns None),
    overridable via the ``NB_WORKERS`` environment variable.

    Parameters
    ----------
    workers : int, optional
        - ``0``  : use the full pool size.
        - ``> 0``: use exactly that many workers.
        - ``< 0``: use ``pool_size + workers + 1`` (e.g. ``-1`` → all CPUs,
          ``-2`` → all but one), clamped to at least 1.

    Returns
    -------
    int
        The resolved worker count (always >= 1).

    Example
    -------
    >>> get_nb_workers()  # -1 → all available CPU cores
    4
    """
    # Start from the physical pool size; ``cpu_count`` may return None on
    # exotic platforms, so fall back to a single worker.
    nb_workers = os.cpu_count() or 1
    # Allow ops to override the detected count via the environment (handy in
    # containers where the visible CPU count lies about the real quota).
    if "NB_WORKERS" in os.environ:
        try:
            nb_workers = int(os.environ["NB_WORKERS"])
        except ValueError:
            # A malformed value must not crash the caller — warn and keep the
            # auto-detected default instead.
            logger.info("NB_WORKERS environment variable is invalid. Using default CPU count.")

    # ``0`` is the explicit "use the whole pool" request.
    if workers == 0:
        return nb_workers
    # A positive value is taken literally as an exact worker count.
    if workers > 0:
        return workers

    # Negative values count down from the pool (sklearn ``n_jobs`` convention):
    # -1 → all cores, -2 → all but one, ... never dropping below a single worker.
    return max(1, nb_workers + workers + 1)


def getpid() -> str:
    """
    Return the current process ID as a string.

    Returns
    -------
    str
        ``str(os.getpid())``.
    """
    return str(os.getpid())


# Tokens a shell would interpret but ``system()`` passes on literally, since
# it never opens a shell: ``"ls *.md | wc -l"`` hands ``ls`` five literal words.
_SHELL_OPERATORS = frozenset(
    {"|", "||", "&", "&&", ";", ";;", "<", ">", ">>", "2>", "2>>", "&>", "2>&1", "1>&2"}
)

# ``{name}`` placeholders of a ``values=`` template; ``{{`` and ``}}`` stand
# for literal braces, as in :meth:`str.format`. Any other brace is left alone.
_PLACEHOLDER = re.compile(r"\{\{|\}\}|\{([A-Za-z_][A-Za-z0-9_]*)\}")

# What separates two arguments on a Windows command line.
_WINDOWS_BLANKS = " \t"


def _split_windows(cmd: str) -> list[str]:
    r"""Split a command line exactly as the Microsoft C runtime does.

    These are the ``CommandLineToArgvW`` rules, the ones every Windows program
    built with MSVC applies to its own command line, and the exact inverse of
    :func:`subprocess.list2cmdline`, which Python uses to pass an argv list on
    Windows. Backslashes are literal unless they precede a double quote:
    ``2n`` backslashes and a quote give ``n`` backslashes and toggle quoting,
    ``2n + 1`` give ``n`` backslashes and a literal quote. Inside quotes,
    ``""`` is one literal quote. A single quote means nothing.

    Parameters
    ----------
    cmd : str
        The command line.

    Returns
    -------
    list of str
        The argv.

    Raises
    ------
    ValueError
        If a double quote is left open. The C runtime would run on to the end
        of the line; a command that lost its closing quote is a bug to report.

    Examples
    --------
    >>> _split_windows(r'"abc" d e')
    ['abc', 'd', 'e']
    >>> _split_windows(r'a\\\b d"e f"g h')
    ['a\\\\\\b', 'de fg', 'h']
    >>> _split_windows(r'a\\\"b c d')
    ['a\\"b', 'c', 'd']
    >>> _split_windows(r'a\\\\"b c" d e')
    ['a\\\\b c', 'd', 'e']
    >>> _split_windows("it's  plain \"\"")
    ["it's", 'plain', '']
    """
    argv: list[str] = []
    i, n = 0, len(cmd)
    while True:
        while i < n and cmd[i] in _WINDOWS_BLANKS:
            i += 1
        if i >= n:
            return argv
        arg: list[str] = []
        quoted = False
        while i < n and (quoted or cmd[i] not in _WINDOWS_BLANKS):
            char = cmd[i]
            if char == "\\":
                j = i
                while j < n and cmd[j] == "\\":
                    j += 1
                run = j - i
                if j < n and cmd[j] == '"':
                    # Backslashes before a quote are halved; an odd one escapes it.
                    arg.append("\\" * (run // 2))
                    if run % 2:
                        arg.append('"')
                        j += 1
                else:
                    arg.append("\\" * run)
                i = j
            elif char == '"':
                if quoted and i + 1 < n and cmd[i + 1] == '"':
                    arg.append('"')  # "" inside quotes: one literal quote
                    i += 2
                else:
                    quoted = not quoted
                    i += 1
            else:
                arg.append(char)
                i += 1
        if quoted:
            raise ValueError("no closing quotation")
        argv.append("".join(arg))


def split_command(cmd: str, *, windows_rules: bool | None = None) -> list[str]:
    """Split a command string into the argv :func:`system` runs.

    POSIX systems follow :func:`shlex.split` (quotes group, a backslash
    escapes). Windows follows the C runtime's own rules (see
    :func:`_split_windows`), so ``C:\\bin\\tool.exe`` keeps its backslashes and a
    single quote is an ordinary character. :func:`command_line` is the
    inverse on both: ``split_command(command_line(argv)) == argv``.

    Parameters
    ----------
    cmd : str
        The command line.
    windows_rules : bool or None, optional
        Force one rule set; ``None`` (default) picks the running platform's.

    Returns
    -------
    list of str
        The argv, never empty.

    Raises
    ------
    ValueError
        If the string is empty or a quote is left open (typically an
        apostrophe inside an interpolated filename such as ``l'été.mp4``).
        The message names the two forms that cannot fail this way.

    Examples
    --------
    >>> split_command("ffmpeg -i 'l’été 2026.mp4' \\"out put.mp3\\"", windows_rules=False)
    ['ffmpeg', '-i', 'l’été 2026.mp4', 'out put.mp3']
    >>> split_command(r'C:\\bin\\x.exe "a b"', windows_rules=True)
    ['C:\\\\bin\\\\x.exe', 'a b']
    """
    use_windows = windows() if windows_rules is None else windows_rules
    try:
        argv = _split_windows(cmd) if use_windows else shlex.split(cmd)
    except ValueError as exc:
        raise ValueError(
            f"system(): cannot split {cmd!r} ({exc}). An apostrophe or a quote inside "
            "a value breaks a command string; pass an argv list, or a template with "
            "values=, e.g. system('ffmpeg -i {src} {dst}', values={'src': a, 'dst': b})."
        ) from exc
    if not argv:
        raise ValueError("system(): empty command")
    return argv


def command_line(argv: Sequence[object], *, windows_rules: bool | None = None) -> str:
    """Quote an argv into one string that :func:`split_command` gives back exactly.

    For a log line, a copy-paste into a terminal or a command stored as text.
    POSIX quoting is :func:`shlex.join`; Windows quoting is
    :func:`subprocess.list2cmdline`, the one Python itself applies there.

    Parameters
    ----------
    argv : sequence
        The arguments; each goes through :func:`_argument`.
    windows_rules : bool or None, optional
        Force one rule set; ``None`` (default) picks the running platform's.

    Returns
    -------
    str
        The quoted command line.

    Examples
    --------
    >>> command_line(["echo", "it's", "a b", ""], windows_rules=False)
    'echo \\'it\\'"\\'"\\'s\\' \\'a b\\' \\'\\''
    >>> command_line(["echo", 'say "hi"', "C:\\\\a b\\\\"], windows_rules=True)
    'echo "say \\\\"hi\\\\"" "C:\\\\a b\\\\\\\\"'
    """
    args = [_argument(a, i) for i, a in enumerate(argv)]
    use_windows = windows() if windows_rules is None else windows_rules
    return subprocess.list2cmdline(args) if use_windows else shlex.join(args)


def _argument(value: object, index: int) -> str:
    """Turn one argv element into the text the child receives.

    Parameters
    ----------
    value : object
        A ``str``, an ``os.PathLike`` (``pathlib.Path``), ``bytes`` (decoded
        as the filesystem does), or a number.
    index : int
        Its position, for the error message.

    Returns
    -------
    str
        The argument.

    Raises
    ------
    TypeError
        For ``None`` or any other type: ``str(None)`` would run the program
        with the word ``None``, which hides the caller's bug.
    ValueError
        If the argument holds a NUL byte, which no operating system can pass.

    Examples
    --------
    >>> from pathlib import Path
    >>> _argument(Path("dossier d'été") / "a.txt", 1), _argument(3, 2)
    ("dossier d'été/a.txt", '3')
    """
    if isinstance(value, str):
        text = value
    elif isinstance(value, (bytes, os.PathLike)):
        text = os.fsdecode(value)
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        text = str(value)
    else:
        raise TypeError(
            f"system(): argument {index} is {type(value).__name__} ({value!r}); "
            "pass str, bytes, a path or a number"
        )
    if "\x00" in text:
        raise ValueError(f"system(): argument {index} holds a NUL byte: {text!r}")
    return text


def _fill_placeholders(token: str, values: Mapping[str, object]) -> str:
    """Replace each ``{name}`` of one argv token with the text of ``values[name]``.

    The value lands inside the token as it is: it is never split again, so an
    apostrophe, a space, a quote or a ``$`` in a filename stays part of that
    one argument. Only ``{identifier}`` is a placeholder; any other brace (a
    dict literal in a ``python -c`` script, a JSON body) is left alone, and
    ``{{`` / ``}}`` give a literal brace.

    Parameters
    ----------
    token : str
        One argv token, already split from the template.
    values : mapping
        Placeholder name to value; each value goes through :func:`_argument`.

    Returns
    -------
    str
        The token with its placeholders filled.

    Raises
    ------
    KeyError
        If the token names a placeholder that ``values`` lacks.

    Examples
    --------
    >>> _fill_placeholders("--out={dst}", {"dst": "l'été 2026.mp3"})
    "--out=l'été 2026.mp3"
    >>> _fill_placeholders("{{literal}} {'k': 1}", {})
    "{literal} {'k': 1}"
    """

    def _one(match: re.Match[str]) -> str:
        """Return the text for one placeholder or escaped brace.

        Parameters
        ----------
        match : re.Match
            A match of ``_PLACEHOLDER``.

        Returns
        -------
        str
            The brace for ``{{`` / ``}}``, the value's text for ``{name}``.

        Raises
        ------
        KeyError
            If ``values`` has no entry for the placeholder.
        """
        whole = match.group(0)
        if whole in ("{{", "}}"):
            return whole[0]
        name = match.group(1)
        if name not in values:
            raise KeyError(
                f"system(): placeholder {{{name}}} has no entry in values= (known: {sorted(values)})"
            )
        return _argument(values[name], -1)

    return _PLACEHOLDER.sub(_one, token)


def _warn_shell_syntax(argv: Sequence[str]) -> None:
    """Log a warning for tokens a shell would interpret but ``system()`` will not.

    Pipes, redirections, ``&&``, a ``*`` glob, a ``$VAR`` or a leading ``~/``
    reach the program as literal text, because no shell runs. A warning,
    never an error: the same token is legitimate when it was quoted on
    purpose (``grep "|" file``), which a split string can no longer tell.

    Parameters
    ----------
    argv : sequence of str
        The tokens split from the caller's string, before any value is filled
        in: values are data and never warrant the warning.

    Examples
    --------
    >>> _warn_shell_syntax(["ls", "-l"])  # nothing to say
    """
    for tok in argv:
        if tok in _SHELL_OPERATORS:
            reason = "shell operator"
        elif "*" in tok:
            reason = "glob pattern (use osh.recursive_glob)"
        elif re.search(r"\$[A-Za-z_{(]", tok):
            reason = "shell expansion (use env= or os.environ)"
        elif tok == "~" or tok.startswith("~/"):
            reason = "home shortcut (use os.path.expanduser)"
        else:
            continue
        logger.warning(
            f"system(): {tok!r} looks like a {reason}; no shell runs, "
            "so it reaches the program as literal text"
        )


# CreateProcess takes at most 32,767 characters, the closing NUL included.
_WINDOWS_COMMAND_LINE_MAX = 32_766


def _refuse_overlong_line(argv: Sequence[str], *, windows_rules: bool | None = None) -> None:
    """Refuse an argv whose Windows command line CreateProcess would reject.

    Windows answers an overlong line with ``WinError 206``, a
    ``FileNotFoundError`` that reads as a missing program. POSIX has no such
    per-line limit worth checking here.

    Parameters
    ----------
    argv : sequence of str
        The arguments, already through :func:`_argument`.
    windows_rules : bool or None, optional
        Force one rule set; ``None`` (default) picks the running platform's.

    Raises
    ------
    ValueError
        If the quoted line exceeds the Windows limit; the message names the fix.
    """
    if not (windows() if windows_rules is None else windows_rules):
        return
    size = len(command_line(argv, windows_rules=True))
    if size > _WINDOWS_COMMAND_LINE_MAX:
        raise ValueError(
            f"system(): the command line is {size:,} characters, over the Windows limit "
            f"of {_WINDOWS_COMMAND_LINE_MAX:,}; pass the long text through stdin= or a file."
        )


def _decode_output(
    raw: bytes,
    *,
    windows_rules: bool | None = None,
    codepage: str | None = None,
    encoding: str | None = None,
) -> str:
    """Decode a child's captured output.

    UTF-8 first, which most tools write. On Windows, a line that is not
    UTF-8 is read in the ANSI code page, the one a Python child writes to a
    pipe, line by line so one stray byte leaves the other lines intact; every
    ``\\r\\n`` becomes ``\\n``. Elsewhere a stray byte becomes U+FFFD
    rather than failing mid-capture. An explicit ``encoding`` replaces both
    rules: a byte it cannot read becomes U+FFFD.

    Parameters
    ----------
    raw : bytes
        The captured bytes.
    windows_rules : bool or None, optional
        Force one rule set; ``None`` (default) picks the running platform's.
    codepage : str or None, optional
        The Windows fallback encoding; ``None`` reads the locale's.
    encoding : str or None, optional
        The encoding the child is known to write, such as ``"utf-8"``.

    Returns
    -------
    str
        The text.
    """
    on_windows = windows() if windows_rules is None else windows_rules
    if encoding is not None:
        text = raw.decode(encoding, errors="replace")
        return text.replace("\r\n", "\n") if on_windows else text
    if not on_windows:
        return raw.decode("utf-8", errors="replace")
    fallback = codepage or locale.getpreferredencoding(False)
    lines = []
    for line in raw.splitlines(keepends=True):
        try:
            lines.append(line.decode("utf-8"))
        except UnicodeDecodeError:
            lines.append(line.decode(fallback, errors="replace"))
    return "".join(lines).replace("\r\n", "\n")


def system(
    cmd: str | Sequence[object],
    expected_output: str = "",
    check_exitcode: bool = True,
    check_empty: bool = False,
    *,
    env: Mapping[str, str] | None = None,
    timeout: float | None = None,
    values: Mapping[str, object] | None = None,
    stdin: str | bytes | None = None,
    cwd: str | os.PathLike[str] | None = None,
    log: bool = True,
    encoding: str | None = None,
) -> dict:
    """
    Run a program, never through a shell, and capture its output.

    Three ways to write the command, from the safest:

    - **An argv list**, ``["ffmpeg", "-i", src, dst]``: each element reaches
      the program as one argument, byte for byte, whatever apostrophes,
      quotes, spaces, accents, backslashes or ``$`` it holds. A
      ``pathlib.Path``, ``bytes`` or a number is accepted.
    - **A template with values=**, ``system("ffmpeg -i {src} {dst}",
      values={"src": a, "dst": b})``: the string is split first, then each
      placeholder is filled with its value, which is never split again.
    - **A plain string**, split by :func:`split_command` (POSIX rules on Unix,
      the C runtime's on Windows). Quote what holds a space; on POSIX an
      apostrophe in an interpolated filename breaks the split and raises.

    No shell ever runs (``shell=False``): ``|``, ``>``, ``;``, ``&&``,
    ``$VAR``, ``$(…)``, a backquote, ``*`` and ``~`` reach the program as
    plain text, which is what makes injection impossible. A string holding
    such a token logs a warning. For a real pipeline, ask for a shell
    explicitly: ``system(["sh", "-c", script])``.

    Parameters
    ----------
    cmd : str or sequence
        The command: a string, a template (with ``values``) or an argv list.
    expected_output : str, optional
        If non-empty, a file or directory path expected to be present once
        the command completes successfully.
    check_exitcode : bool, optional
        If True, assert that the process exit code is 0.
    check_empty : bool, optional
        If True, also assert that ``expected_output`` is non-empty (file size
        > 0 / directory not empty).
    env : mapping, optional
        The child's whole environment; by default it inherits this process's.
        Passing text through the environment rather than the argv keeps it out
        of any script the child interprets.
    timeout : float, optional
        Seconds before the child is killed and :class:`subprocess.TimeoutExpired`
        raised; by default the call waits as long as the child runs.
    values : mapping, optional
        Turns ``cmd`` into a template: ``{name}`` in a token is replaced by
        the value's text, never split again. ``{{`` and ``}}`` give literal
        braces; other braces are left alone. Also fills an argv list.
    stdin : str or bytes, optional
        Data written to the child's standard input (``str`` as UTF-8), e.g. an
        SVG piped into ``rsvg-convert``. Without it the child reads an empty
        input, so a program that waits for a keypress never hangs the caller.
    cwd : str or path, optional
        The directory the child starts in; by default this process's own.
        A ``git`` or ``make`` call names its repository this way rather than
        through ``os.chdir``, which would move every thread of the caller.
    log : bool, optional
        If False, the command is not written to the log. A probe that runs
        the same short command many times keeps the log readable this way;
        the warnings about shell syntax still appear.
    encoding : str or None, optional
        The encoding the program writes, such as ``"utf-8"``, decoded with a
        stray byte replaced by U+FFFD. ``None`` (default) tries UTF-8 and, on
        Windows, falls back to the ANSI code page line by line.

    Returns
    -------
    dict
        ``{"out": <stdout as str>, "err": <stderr as str>, "code": <exit status>}``.
        Output is read as UTF-8; on Windows, output that is not UTF-8 is read
        in the ANSI code page and line ends come back as ``\\n``.

    Raises
    ------
    AssertionError
        If the exit code check or the expected-output check fails.
    ValueError
        If the command is empty or leaves a quote open, an argument holds a
        NUL byte, or the line exceeds the Windows limit of 32,766 characters.
    TypeError
        If an argument is ``None`` or of a type that has no text form.
    KeyError
        If a template names a placeholder that ``values`` lacks.
    FileNotFoundError
        If the program is not found; the message names it.
    subprocess.TimeoutExpired
        If *timeout* passes first; the child is killed before this is raised.

    Examples
    --------
    >>> import sys
    >>> system([sys.executable, "-c", "import sys; print(sys.argv[1])", "l'été \\"ok\\""])["out"].strip()
    'l\\'été "ok"'
    """
    if isinstance(cmd, str):
        tokens = split_command(cmd)
        _warn_shell_syntax(tokens)
    elif isinstance(cmd, (bytes, os.PathLike)):
        tokens = [_argument(cmd, 0)]  # one program path, run without arguments
    else:
        tokens = [_argument(a, i) for i, a in enumerate(cmd)]
        if not tokens:
            raise ValueError("system(): empty command")
    argv = [_fill_placeholders(tok, values) for tok in tokens] if values is not None else tokens
    shown = command_line(argv)
    if log:
        logger.info(f"Executing system command: {shown}")

    _refuse_overlong_line(argv)
    data = stdin.encode("utf-8") if isinstance(stdin, str) else stdin
    try:
        proc = Popen(
            argv,
            stdin=PIPE if data is not None else DEVNULL,
            stdout=PIPE,
            stderr=PIPE,
            shell=False,
            env=dict(env) if env is not None else None,
            cwd=cwd,
        )
    except FileNotFoundError as exc:
        raise FileNotFoundError(
            f"system(): program {argv[0]!r} not found (check PATH or the path)"
        ) from exc
    # ``communicate`` writes stdin, then drains both pipes until the child
    # exits, avoiding the deadlock where a full pipe buffer stalls the child.
    try:
        out_bytes, err_bytes = proc.communicate(input=data, timeout=timeout)
    except TimeoutExpired:
        proc.kill()
        proc.communicate()
        raise

    out_str = _decode_output(out_bytes, encoding=encoding) if out_bytes else ""
    err_str = _decode_output(err_bytes, encoding=encoding) if err_bytes else ""

    # Optional hard gate on the process exit status: an explicit raise rather
    # than ``assert``, which ``python -O`` strips.
    if check_exitcode and proc.returncode != 0:
        raise AssertionError(f"Command '{shown}' failed with exit code {proc.returncode}")

    # When the caller names an expected artefact, verify it actually landed on
    # disk (as a file or a directory) before declaring success.
    if not emptystring(expected_output) and not (
        file_exists(expected_output, check_empty=check_empty)
        or dir_exists(expected_output, check_empty=check_empty)
    ):
        raise AssertionError(f"Expected output '{expected_output}' does not exist or is empty.")

    return {"out": out_str, "err": err_str, "code": proc.returncode}


def openfile(filename: str) -> None:
    """
    Open a file in the platform's default application.

    Uses ``os.startfile`` on Windows, ``open`` on macOS, and ``xdg-open`` on
    Linux. Exceptions from the underlying call are propagated as-is so the
    caller can react to them.

    Parameters
    ----------
    filename : str
        The path to the file to open.

    Raises
    ------
    OSError
        If the platform is unsupported or the underlying open call fails.
    """
    logger.info(f"Opening file '{filename}' with default application.")

    # Windows has a dedicated stdlib call; it needs no external launcher.
    if windows():
        os.startfile(filename)  # type: ignore[attr-defined,unused-ignore]  # Windows only
        return

    # POSIX platforms shell out to their conventional opener.
    if macos():
        cmd = "open"
    elif linux():
        cmd = "xdg-open"
    else:
        # Anything else (e.g. a BSD we do not special-case) is unsupported.
        raise OSError("Unsupported operating system for openfile().")

    # ``shlex.quote`` protects paths containing spaces or shell metacharacters.
    system(f"{cmd} {shlex.quote(filename)}", check_exitcode=True)


def console_never_refuses_a_character() -> None:
    """Print ``?`` for a character the console cannot encode, instead of crashing.

    Redirected on Windows (``--help > help.txt``, a CI log), stdout takes the
    legacy code page, cp1252, which has neither ⭐️ nor →: the last line of a
    suite command's help killed the command. ``errors="replace"`` leaves every
    other character as it is. Call it first thing in a console entry point;
    fifteen bricks each held their own copy of these lines until os-helper 4.3.

    Examples
    --------
    >>> console_never_refuses_a_character()
    """
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")

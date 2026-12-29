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

import logging
import os
import platform
import shlex
import sys

# We use ``Popen`` directly (rather than ``subprocess.run``) so callers get
# both captured stdout and stderr back as a dict without extra plumbing.
from collections.abc import Mapping, Sequence
from subprocess import PIPE, Popen, TimeoutExpired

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


def _strip_shell_quotes(token: str) -> str:
    """Remove one matching pair of surrounding quote characters, if present.

    Companion to ``shlex.split(cmd, posix=False)`` on Windows: that mode
    leaves the grouping quotes in the token instead of consuming them (the
    POSIX-mode default), since disabling it is what keeps backslashes intact.

    Parameters
    ----------
    token : str
        One argv token as returned by ``shlex.split(..., posix=False)``.

    Returns
    -------
    str
        ``token`` with its wrapping ``"`` or ``'`` pair removed, unchanged
        otherwise.
    """
    if len(token) >= 2 and token[0] == token[-1] and token[0] in "\"'":
        return token[1:-1]
    return token


def system(
    cmd: str | Sequence[str],
    expected_output: str = "",
    check_exitcode: bool = True,
    check_empty: bool = False,
    *,
    env: Mapping[str, str] | None = None,
    timeout: float | None = None,
) -> dict:
    """
    Run a command via ``subprocess`` and capture its output.

    A string is parsed with :func:`shlex.split` and executed without spawning
    an actual shell (``shell=False``), which avoids shell-injection pitfalls
    while still accepting a familiar command string. A list is the argv
    itself and goes to the process untouched: no split, no quote removal, so
    an argument that must keep its quotes (``schtasks /TR "C:\\a b\\job.cmd"``)
    or that holds a space reaches the program exactly as written, on Windows
    too.

    Parameters
    ----------
    cmd : str or sequence of str
        Command line to execute (e.g., ``"ffmpeg -i in.mp4 out.mp3"``), or its
        argv (``["ffmpeg", "-i", "in.mp4", "out.mp3"]``).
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

    Returns
    -------
    dict
        ``{"out": <stdout as str>, "err": <stderr as str>, "code": <exit status>}``.

    Raises
    ------
    AssertionError
        If the exit code check or the expected-output check fails.
    subprocess.TimeoutExpired
        If *timeout* passes first; the child is killed before this is raised.
    """
    shown = cmd if isinstance(cmd, str) else shlex.join(list(cmd))
    logger.info(f"Executing system command: {shown}")

    # ``shlex.split`` turns the string into an argv list; combined with
    # ``shell=False`` below this sidesteps shell-injection entirely.
    # ``shlex``'s default POSIX mode treats backslash as an escape character
    # that gets consumed wherever it appears, including inside a quoted
    # argument. On Windows every path (``sys.executable``, a temp file
    # embedded in an inline ``-c`` script, ...) is full of backslashes, so a
    # POSIX split silently corrupts them -- either mangling the executable
    # path outright, or doubling backslashes an argument already escaped
    # correctly for its own consumer. ``posix=False`` disables backslash
    # processing entirely (Windows command lines have no such escape
    # convention), at the cost of leaving the grouping quote characters in
    # place, so we strip one matching pair off each token ourselves.
    if not isinstance(cmd, str):
        args = [str(a) for a in cmd]
    elif windows():
        args = [_strip_shell_quotes(tok) for tok in shlex.split(cmd, posix=False)]
    else:
        args = shlex.split(cmd)
    proc = Popen(
        args, stdout=PIPE, stderr=PIPE, shell=False, env=dict(env) if env is not None else None
    )
    # ``communicate`` blocks until completion and drains both pipes, avoiding
    # the classic deadlock where a full pipe buffer stalls the child.
    try:
        out_bytes, err_bytes = (
            proc.communicate() if timeout is None else proc.communicate(timeout=timeout)
        )
    except TimeoutExpired:
        proc.kill()
        proc.communicate()
        raise

    # Decode leniently: external tools may emit non-UTF-8 bytes, and we would
    # rather surface replacement characters than raise mid-capture.
    out_str = out_bytes.decode("utf-8", errors="replace") if out_bytes else ""
    err_str = err_bytes.decode("utf-8", errors="replace") if err_bytes else ""

    # Optional hard gate on the process exit status.
    if check_exitcode:
        assert proc.returncode == 0, f"Command '{shown}' failed with exit code {proc.returncode}"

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
        os.startfile(filename)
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

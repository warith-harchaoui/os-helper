"""
Process Utilities

A tool that runs long jobs on a shared machine needs three things the
standard library spells differently on each system: find the processes whose
command line matches a pattern (``pgrep -f`` exists on macOS and Linux, not on
Windows), step aside for the machine's owner (``nice`` on POSIX, a priority
class on Windows), and make sure only one copy of a job runs at a time
(``fcntl`` on POSIX, ``msvcrt`` on Windows). This module answers the three
the same way everywhere, through psutil and one lock function.

Usage example
-------------
>>> import os_helper as osh
>>> import os
>>> any(p["pid"] == os.getpid() for p in osh.processes_matching(r"python|pytest", exclude_self=False))
True
>>> with osh.file_lock(osh.join(osh.make_temporary_directory(), "job.lock")) as held:
...     held
True

Author
------
Warith HARCHAOUI, https://linkedin.com/in/warith-harchaoui
"""

from __future__ import annotations

import logging
import os
import random
import re
import shutil
import subprocess
import time
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from typing import IO

from .path_utils import make_directory
from .system_utils import command_line, windows

logger = logging.getLogger(__name__)

#: Random wait between two attempts on a held lock, in seconds.
_LOCK_POLL_S = (0.2, 0.6)


def processes_matching(pattern: str | re.Pattern[str], *, exclude_self: bool = True) -> list[dict]:
    """Every running process whose full command line matches *pattern*.

    The cross-platform ``pgrep -f``: the command line is the process's argv
    joined by spaces, searched with :func:`re.search`. A process that vanishes
    or refuses to be read while the list is built is left out.

    Parameters
    ----------
    pattern : str or compiled regex
        What to look for in the command line.
    exclude_self : bool, optional
        Leave the calling process out (default), so a script can ask whether
        *another* copy of itself runs.

    Returns
    -------
    list of dict
        ``{"pid": int, "cmdline": str}`` per matching process.
    """
    import psutil

    rx = re.compile(pattern) if isinstance(pattern, str) else pattern
    me = os.getpid()
    found = []
    for proc in psutil.process_iter():
        # psutil 7.2 on macOS lets a bare PermissionError out of sysctl for some
        # processes instead of AccessDenied: either way, that process is skipped.
        try:
            info = proc.as_dict(["pid", "cmdline"])
        except (psutil.NoSuchProcess, psutil.AccessDenied, PermissionError):
            continue
        if exclude_self and info["pid"] == me:
            continue
        cmdline = " ".join(info["cmdline"] or ())
        if rx.search(cmdline):
            found.append({"pid": info["pid"], "cmdline": cmdline})
    return found


def lower_priority() -> bool:
    """Let the machine's owner come first; True when the priority was lowered.

    Nice 10 on macOS and Linux, the below-normal priority class on Windows.
    Children started afterwards inherit it, so the jobs a scheduled run
    starts yield too. A system that refuses the change leaves the priority
    as it was and returns False.
    """
    import psutil

    try:
        psutil.Process().nice(psutil.BELOW_NORMAL_PRIORITY_CLASS if windows() else 10)
    except (psutil.AccessDenied, OSError) as exc:
        logger.warning(f"Priority left unchanged: {exc}")
        return False
    return True


def try_lock(fh: IO) -> bool:
    """Take an exclusive lock on the open file *fh* without waiting; False if it is held.

    ``fcntl.flock`` on POSIX, ``msvcrt.locking`` on its first byte on Windows.
    Closing the file releases the lock, and so does the end of the process,
    even a killed one: no stale lock is left behind.
    """
    try:
        if windows():
            import msvcrt

            fh.seek(0)
            msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)  # type: ignore[attr-defined,unused-ignore]
        else:
            import fcntl

            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:  # BlockingIOError on POSIX, PermissionError on Windows
        return False
    return True


@contextmanager
def file_lock(path: str, *, wait_s: float = 0.0) -> Iterator[bool]:
    """Hold an exclusive lock on the file *path* for the block; yields whether it is held.

    Parameters
    ----------
    path : str
        The lock file; created (with its folder) when missing, never deleted.
    wait_s : float, optional
        How long to keep trying while another process holds it, with random
        pauses of 0.2 to 0.6 s. The default 0 tries once: a job that finds the
        lock held yields False and can simply return.

    Yields
    ------
    bool
        True while the block owns the lock, False when it is still held elsewhere.
    """
    folder = os.path.dirname(os.path.abspath(path))
    os.makedirs(folder, exist_ok=True)
    with open(path, "a+") as fh:
        deadline = time.monotonic() + max(0.0, wait_s)
        held = try_lock(fh)
        while not held and time.monotonic() < deadline:
            time.sleep(random.uniform(*_LOCK_POLL_S))
            held = try_lock(fh)
        yield held


def which(program: str) -> str | None:
    """The full path of *program* on ``PATH``, or None when it is not installed.

    The ``which`` of every system: on Windows it also tries ``PATHEXT``
    (``.exe``, ``.cmd``…), so ``which("git")`` finds ``git.exe``.

    Parameters
    ----------
    program : str
        A program name, or a path to check for an executable file.

    Returns
    -------
    str or None
        The path that would run, or None.

    Examples
    --------
    >>> which("python-that-does-not-exist") is None
    True
    """
    return shutil.which(program)


def start_process(
    argv: Sequence[str | os.PathLike[str]],
    *,
    log: str | os.PathLike[str] | None = None,
    cwd: str | os.PathLike[str] | None = None,
    env: Mapping[str, str] | None = None,
) -> subprocess.Popen[bytes]:
    """Start a long-running program in the background and return at once.

    :func:`os_helper.system` waits for its child; a server, a watcher or an
    engine that serves until stopped needs this one instead. No shell runs:
    each element of *argv* reaches the program as one argument.

    Parameters
    ----------
    argv : sequence of str or path
        The program and its arguments.
    log : str or path, optional
        A file that receives the child's stdout and stderr, appended to, its
        folder created. Without it both go to the null device, so a chatty
        child never fills a pipe nobody reads.
    cwd : str or path, optional
        The directory the child starts in.
    env : mapping, optional
        The child's whole environment; by default it inherits this process's.

    Returns
    -------
    subprocess.Popen
        The running child. ``poll()`` tells whether it still runs;
        :func:`stop_process` stops it.

    Raises
    ------
    ValueError
        If *argv* is empty.
    FileNotFoundError
        If the program is not found; the message names it.

    Examples
    --------
    >>> import sys
    >>> child = start_process([sys.executable, "-c", "import time; time.sleep(30)"])
    >>> child.poll() is None
    True
    >>> stop_process(child, grace=5) != 0
    True
    """
    args = [os.fspath(a) for a in argv]
    if not args:
        raise ValueError("start_process(): empty command")
    logger.info(f"Starting background process: {command_line(args)}")
    try:
        if log is None:
            return subprocess.Popen(
                args,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                cwd=cwd,
                env=dict(env) if env is not None else None,
            )
        folder = os.path.dirname(os.path.abspath(log))
        make_directory(folder)
        # The child keeps its own copy of the descriptor, so closing ours
        # once it has started leaves its output flowing into the file.
        with open(log, "ab") as sink:
            return subprocess.Popen(
                args,
                stdin=subprocess.DEVNULL,
                stdout=sink,
                stderr=subprocess.STDOUT,
                cwd=cwd,
                env=dict(env) if env is not None else None,
            )
    except FileNotFoundError as exc:
        raise FileNotFoundError(
            f"start_process(): program {args[0]!r} not found (check PATH or the path)"
        ) from exc


def stop_process(process: subprocess.Popen[bytes], *, grace: float = 30.0) -> int:
    """Stop a child started by :func:`start_process`, politely first.

    The child gets a terminate signal (``SIGTERM``, or ``TerminateProcess``
    on Windows) and *grace* seconds to exit; past that it is killed. A child
    that has already exited is left alone.

    Parameters
    ----------
    process : subprocess.Popen
        The child.
    grace : float, optional
        Seconds between the polite request and the kill (default 30).

    Returns
    -------
    int
        The child's exit status (negative for a signal on POSIX).
    """
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=grace)
        except subprocess.TimeoutExpired:
            logger.warning(f"Process {process.pid} ignored terminate for {grace:g} s; killing it.")
            process.kill()
            process.wait()
    return int(process.returncode)

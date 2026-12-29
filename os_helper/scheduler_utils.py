"""
Scheduler Utilities

Running a command every few minutes, and again after a reboot, takes a
different scheduler on each system: a launchd agent on macOS, a systemd user
service and timer on Linux, a Task Scheduler task on Windows. Each one wants
its own file in its own place and its own command to load it. :func:`schedule`
writes that file and registers it; :func:`unschedule` removes both. The pure
renderers (:func:`launchd_plist`, :func:`systemd_units`,
:func:`windows_task_script`) and :func:`scheduled_job_files` are public, so a
caller can test what each system would get without installing anything.

The job's environment is explicit: :func:`job_env` gives it the ``PATH`` of
the shell that installs it (a scheduler otherwise starts jobs with a bare
``PATH`` that finds neither ffmpeg nor a Homebrew tool) plus whatever the
caller adds.

Usage example
-------------
>>> import os_helper as osh
>>> sorted(osh.systemd_units("demo", ["python", "-V"], workdir="/r", log="/l", env={}))
['demo.service', 'demo.timer']

Author
------
Warith HARCHAOUI, https://linkedin.com/in/warith-harchaoui
"""

from __future__ import annotations

import logging
import os
import plistlib
import shlex
import subprocess
from collections.abc import Mapping, Sequence

from .system_utils import macos, system, windows

logger = logging.getLogger(__name__)


def _system_name() -> str:
    if macos():
        return "macos"
    if windows():
        return "windows"
    return "linux"


def job_env(*, first: Sequence[str] = (), **extra: str) -> dict[str, str]:
    """A scheduled job's environment: ``PATH`` as it is now, *first* folders ahead, plus *extra*."""
    path = os.pathsep.join([*first, os.environ.get("PATH", "")])
    return {"PATH": path, **extra}


def launchd_label(name: str, prefix: str = "com.os-helper") -> str:
    """``mageiros-watch`` with prefix ``ai.deraison`` → ``ai.deraison.mageiros.watch``."""
    return f"{prefix}.{name.replace('-', '.')}"


def launchd_plist(
    name: str,
    argv: Sequence[str],
    *,
    workdir: str,
    log: str,
    env: Mapping[str, str],
    every_s: int,
    label_prefix: str = "com.os-helper",
) -> bytes:
    """The launchd agent that starts *argv* every *every_s* seconds and at login, at nice 10."""
    return plistlib.dumps(
        {
            "Label": launchd_label(name, label_prefix),
            "ProgramArguments": list(argv),
            "WorkingDirectory": workdir,
            "EnvironmentVariables": dict(env),
            "StartInterval": int(every_s),
            "RunAtLoad": True,
            "LowPriorityIO": True,
            "Nice": 10,
            "StandardOutPath": log,
            "StandardErrorPath": log,
        }
    )


def systemd_units(
    name: str,
    argv: Sequence[str],
    *,
    workdir: str,
    log: str,
    env: Mapping[str, str],
    every_s: int = 2700,
) -> dict[str, str]:
    """The systemd user service and timer that run *argv* every *every_s* seconds, at nice 10."""
    lines = "".join(f"Environment={shlex.quote(f'{k}={v}')}\n" for k, v in env.items())
    service = (
        f"[Unit]\nDescription={name}\n\n"
        "[Service]\nType=oneshot\n"
        f"WorkingDirectory={workdir}\n{lines}"
        f"ExecStart={shlex.join(list(argv))}\n"
        "Nice=10\nIOSchedulingClass=idle\n"
        f"StandardOutput=append:{log}\nStandardError=append:{log}\n"
    )
    timer = (
        f"[Unit]\nDescription={name}, every {int(every_s) // 60} minutes\n\n"
        f"[Timer]\nOnBootSec=2min\nOnUnitActiveSec={int(every_s)}s\n\n"
        "[Install]\nWantedBy=timers.target\n"
    )
    return {f"{name}.service": service, f"{name}.timer": timer}


def windows_task_script(
    argv: Sequence[str], *, workdir: str, log: str, env: Mapping[str, str]
) -> str:
    """The ``.cmd`` file the Task Scheduler starts: environment, folder, the command, its log."""
    sets = "".join(f'set "{k}={v}"\r\n' for k, v in env.items())
    return (
        "@echo off\r\n" + sets + f'cd /d "{workdir}"\r\n'
        f'{subprocess.list2cmdline(list(argv))} >> "{log}" 2>&1\r\n'
    )


def scheduled_job_files(
    name: str, system_name: str | None = None, *, label_prefix: str = "com.os-helper"
) -> list[str]:
    """Where the job's files live on *system_name* (default: the running system)."""
    name_ = system_name or _system_name()
    if name_ == "macos":
        return [
            os.path.expanduser(f"~/Library/LaunchAgents/{launchd_label(name, label_prefix)}.plist")
        ]
    if name_ == "windows":
        return [os.path.join(os.path.expanduser("~"), ".os-helper", "jobs", f"{name}.cmd")]
    base = os.path.join(
        os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "systemd", "user"
    )
    return [os.path.join(base, f"{name}.{ext}") for ext in ("service", "timer")]


def schedule(
    name: str,
    argv: Sequence[str],
    *,
    every_s: int,
    workdir: str,
    log: str,
    env: Mapping[str, str] | None = None,
    label_prefix: str = "com.os-helper",
) -> str:
    """Run *argv* every *every_s* seconds and at login with this system's scheduler.

    Writes the job's file (:func:`scheduled_job_files`), then registers it:
    ``launchctl load -w`` on macOS, ``systemctl --user enable --now`` on Linux,
    ``schtasks /Create`` on Windows (every ``every_s // 60`` minutes, at least
    one). Installing again replaces the job. Returns what was installed.

    Raises
    ------
    AssertionError
        If the scheduler refuses the job (its command exits non-zero).
    """
    env = dict(env if env is not None else job_env())
    name_ = _system_name()
    files = scheduled_job_files(name, name_, label_prefix=label_prefix)
    for folder in {os.path.dirname(p) for p in files} | {os.path.dirname(os.path.abspath(log))}:
        os.makedirs(folder, exist_ok=True)
    if name_ == "macos":
        with open(files[0], "wb") as fh:
            fh.write(
                launchd_plist(
                    name,
                    argv,
                    workdir=workdir,
                    log=log,
                    env=env,
                    every_s=every_s,
                    label_prefix=label_prefix,
                )
            )
        system(["launchctl", "unload", files[0]], check_exitcode=False)
        system(["launchctl", "load", "-w", files[0]])
        return f"launchd agent {files[0]}"
    if name_ == "windows":
        with open(files[0], "w", encoding="utf-8", newline="") as fh:
            fh.write(windows_task_script(argv, workdir=workdir, log=log, env=env))
        system(
            [
                "schtasks",
                "/Create",
                "/F",
                "/TN",
                name,
                "/SC",
                "MINUTE",
                "/MO",
                str(max(1, int(every_s) // 60)),
                "/TR",
                f'"{files[0]}"',
            ]
        )
        return f"scheduled task {name} ({files[0]})"
    units = systemd_units(name, argv, workdir=workdir, log=log, env=env, every_s=every_s)
    for path in files:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(units[os.path.basename(path)])
    system(["systemctl", "--user", "daemon-reload"])
    system(["systemctl", "--user", "enable", "--now", f"{name}.timer"])
    return f"systemd user timer {files[1]}"


def unschedule(name: str, *, label_prefix: str = "com.os-helper") -> str:
    """Remove the job from this system's scheduler, then its files; returns the files' paths.

    Removing a job that is not installed is a no-op.
    """
    name_ = _system_name()
    files = scheduled_job_files(name, name_, label_prefix=label_prefix)
    if name_ == "macos":
        system(["launchctl", "unload", "-w", files[0]], check_exitcode=False)
    elif name_ == "windows":
        system(["schtasks", "/Delete", "/F", "/TN", name], check_exitcode=False)
    else:
        system(["systemctl", "--user", "disable", "--now", f"{name}.timer"], check_exitcode=False)
    for path in files:
        if os.path.isfile(path):
            os.remove(path)
    return ", ".join(files)

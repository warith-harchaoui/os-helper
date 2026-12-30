"""
Tests for os_helper.process_utils, notify_utils and scheduler_utils, plus system()'s argv form.

Nothing is installed in a real scheduler and no real notifier runs: the
renderers are pure, the notifier and system() are replaced at their one
boundary. The lock and the process search run for real, against this process.

Author
------
Warith HARCHAOUI, https://linkedin.com/in/warith-harchaoui
"""

from __future__ import annotations

import os
import plistlib
import subprocess
import sys

import pytest

from os_helper import notify_utils, process_utils, scheduler_utils, system_utils

ARGV = ["py/bin/python", "-m", "tool", "run", "--config", "c & d.yaml"]
ENV = {"PYTHONPATH": "r & d/src", "PATH": "py/bin:sysbin"}


# --- system() --------------------------------------------------------------


def test_an_argv_list_reaches_the_program_untouched() -> None:
    """Quotes and spaces survive: no split, no quote removal, on every system."""
    out = system_utils.system([sys.executable, "-c", "import sys; print(sys.argv[1])", 'a "b" c'])
    assert out["out"].strip() == 'a "b" c'
    assert out["code"] == 0


def test_a_string_command_still_works_and_reports_its_code() -> None:
    out = system_utils.system(
        f'"{sys.executable}" -c "import sys; sys.exit(3)"', check_exitcode=False
    )
    assert out["code"] == 3


def test_env_replaces_the_environment_and_timeout_kills() -> None:
    script = "import os; print(os.environ.get('OSH_T', 'absent'))"
    env = {**os.environ, "OSH_T": "là"}
    assert system_utils.system([sys.executable, "-c", script], env=env)["out"].strip() == "là"
    with pytest.raises(subprocess.TimeoutExpired):
        system_utils.system([sys.executable, "-c", "import time; time.sleep(5)"], timeout=0.5)


# --- process_utils ---------------------------------------------------------


def test_processes_matching_finds_this_process_only_when_asked() -> None:
    mine = os.getpid()
    pattern = r"python|pytest"
    assert any(
        p["pid"] == mine for p in process_utils.processes_matching(pattern, exclude_self=False)
    )
    assert all(p["pid"] != mine for p in process_utils.processes_matching(pattern))


def test_processes_matching_skips_a_process_it_is_refused(monkeypatch) -> None:
    # psutil 7.2 on macOS lets a bare PermissionError out of sysctl(KERN_PROCARGS2)
    # for some processes, instead of AccessDenied: that process is skipped.
    import psutil

    class Readable:
        def as_dict(self, attrs):
            return {"pid": 41, "cmdline": ["python", "job.py"]}

    class Guarded:
        def as_dict(self, attrs):
            raise PermissionError(13, "force permission denied")

    monkeypatch.setattr(psutil, "process_iter", lambda *a, **k: iter([Guarded(), Readable()]))
    found = process_utils.processes_matching(r"job\.py")
    assert found == [{"pid": 41, "cmdline": "python job.py"}]


def test_a_held_lock_is_refused_then_free_again(tmp_path) -> None:
    path = str(tmp_path / "sub" / "job.lock")
    with process_utils.file_lock(path) as first:
        assert first
        # a second, independent open of the same file: the lock is per open file description
        with open(path, "a+") as other:
            assert not process_utils.try_lock(other)
    with process_utils.file_lock(path) as again:
        assert again


def test_lower_priority_says_whether_it_worked(monkeypatch) -> None:
    import psutil

    calls = []
    monkeypatch.setattr(psutil.Process, "nice", lambda self, v=None: calls.append(v))
    assert process_utils.lower_priority()
    assert calls == [psutil.BELOW_NORMAL_PRIORITY_CLASS if system_utils.windows() else 10]


# --- notify_utils ----------------------------------------------------------


def test_each_system_gets_its_native_notifier_never_applescript() -> None:
    which = lambda name: f"bin/{name}"  # noqa: E731 - every tool present
    mac = notify_utils.notify_command("T", 'M "q"', system="macos", which=which)
    linux = notify_utils.notify_command("T", "M", system="linux", which=which)
    win = notify_utils.notify_command("T", "M", system="windows", which=which)

    assert mac[:3] == ["bin/terminal-notifier", "-title", "T"]
    assert 'M "q"' in mac  # an argument, never pasted into a script
    assert linux == ["bin/notify-send", "--app-name=os-helper", "T", "M"]
    assert win[0] == "bin/powershell" and "$env:OS_HELPER_NOTIFY_TITLE" in win[-1]
    assert not any("osascript" in " ".join(cmd) for cmd in (mac, linux, win))


def test_no_notifier_leaves_the_log_line_alone(monkeypatch, caplog) -> None:
    monkeypatch.setattr(notify_utils, "notify_command", lambda *a, **k: None)
    with caplog.at_level("INFO"):
        assert notify_utils.notify("Fini", "rapport prêt") is False
    assert "Fini — rapport prêt" in caplog.text


def test_the_text_travels_in_the_environment_and_a_slow_notifier_is_abandoned(monkeypatch) -> None:
    seen = {}
    monkeypatch.setattr(notify_utils, "notify_command", lambda *a, **k: ["notifier"])

    def fake_system(argv, **kw):
        seen.update(kw)
        raise subprocess.TimeoutExpired(argv, kw["timeout"])

    monkeypatch.setattr(notify_utils, "system", fake_system)
    assert notify_utils.notify('Titre "x"', "message") is False
    assert seen["env"]["OS_HELPER_NOTIFY_TITLE"] == 'Titre "x"'
    assert seen["timeout"] == notify_utils.NOTIFY_TIMEOUT_S


def test_os_helper_notify_0_keeps_it_to_the_log(monkeypatch) -> None:
    monkeypatch.setenv("OS_HELPER_NOTIFY", "0")
    monkeypatch.setattr(
        notify_utils, "notify_command", lambda *a, **k: pytest.fail("notifier asked")
    )
    assert notify_utils.notify("T", "M") is False


# --- scheduler_utils ---------------------------------------------------------


def test_the_launchd_plist_keeps_every_argument() -> None:
    plist = plistlib.loads(
        scheduler_utils.launchd_plist(
            "mageiros-watch",
            ARGV,
            workdir="r & d",
            log="l",
            env=ENV,
            every_s=2700,
            label_prefix="ai.deraison",
        )
    )
    assert plist["Label"] == "ai.deraison.mageiros.watch"
    assert plist["ProgramArguments"] == ARGV
    assert plist["StartInterval"] == 2700
    assert plist["EnvironmentVariables"] == ENV


def test_the_systemd_units_run_the_command_on_a_timer() -> None:
    units = scheduler_utils.systemd_units("job", ARGV, workdir="r", log="l", env=ENV, every_s=2700)
    assert "ExecStart=py/bin/python -m tool run --config 'c & d.yaml'" in units["job.service"]
    assert "Environment='PYTHONPATH=r & d/src'" in units["job.service"]
    assert "OnUnitActiveSec=2700s" in units["job.timer"]


def test_the_windows_script_sets_the_environment_then_logs() -> None:
    script = scheduler_utils.windows_task_script(ARGV, workdir="work", log="job.log", env=ENV)
    assert script.startswith("@echo off\r\n")
    assert 'set "PYTHONPATH=r & d/src"\r\n' in script
    assert '"c & d.yaml" >> "job.log" 2>&1' in script


def test_each_system_keeps_the_job_where_its_scheduler_looks() -> None:
    mac = scheduler_utils.scheduled_job_files("job", "macos", label_prefix="ai.deraison")
    assert mac[0].endswith("Library/LaunchAgents/ai.deraison.job.plist")
    assert [p.rsplit(".", 1)[1] for p in scheduler_utils.scheduled_job_files("job", "linux")] == [
        "service",
        "timer",
    ]
    assert scheduler_utils.scheduled_job_files("job", "windows")[0].endswith("job.cmd")


def test_schedule_on_windows_keeps_the_quoted_task_path(monkeypatch, tmp_path) -> None:
    """The /TR path keeps its quotes: system() gets an argv list, so nothing strips them."""
    calls = []
    monkeypatch.setattr(scheduler_utils, "_system_name", lambda: "windows")
    monkeypatch.setattr(
        scheduler_utils,
        "scheduled_job_files",
        lambda name, s=None, **k: [str(tmp_path / "a b" / f"{name}.cmd")],
    )
    monkeypatch.setattr(
        scheduler_utils, "system", lambda argv, **kw: calls.append(argv) or {"code": 0}
    )

    scheduler_utils.schedule(
        "job", ARGV, every_s=2700, workdir="r", log=str(tmp_path / "l.log"), env=ENV
    )

    (create,) = calls
    assert create[create.index("/TR") + 1] == f'"{tmp_path / "a b" / "job.cmd"}"'
    assert create[create.index("/MO") + 1] == "45"


def test_job_env_puts_the_given_folders_first(monkeypatch) -> None:
    monkeypatch.setenv("PATH", "sysbin")
    env = scheduler_utils.job_env(first=["py/bin"], PYTHONPATH="r/src")
    assert env == {"PATH": f"py/bin{os.pathsep}sysbin", "PYTHONPATH": "r/src"}

"""
Tests for start_process, stop_process, which, copy_directory and system(cwd=).

Author
------
Warith Harchaoui, Ph.D. — https://linkedin.com/in/warith-harchaoui/
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

import pytest

import os_helper as osh


def test_a_started_process_writes_its_log_and_stops(tmp_path: Path) -> None:
    log = tmp_path / "logs" / "engine.log"
    child = osh.start_process(
        [sys.executable, "-c", "import sys, time; print('ready', flush=True); time.sleep(60)"],
        log=log,
    )
    deadline = time.monotonic() + 20
    while "ready" not in (log.read_text() if log.exists() else "") and time.monotonic() < deadline:
        time.sleep(0.1)
    assert "ready" in log.read_text()
    assert child.poll() is None
    assert osh.stop_process(child, grace=10) != 0
    # Stopping a child that already exited leaves it alone.
    assert osh.stop_process(child) == child.returncode


def test_a_child_that_ignores_terminate_is_killed(tmp_path: Path) -> None:
    if osh.windows():
        pytest.skip("terminate is already a kill on Windows")
    flag = tmp_path / "armed"
    script = (
        "import signal, time, pathlib\n"
        "signal.signal(signal.SIGTERM, signal.SIG_IGN)\n"
        f"pathlib.Path({str(flag)!r}).touch()\n"
        "time.sleep(60)\n"
    )
    child = osh.start_process([sys.executable, "-c", script])
    deadline = time.monotonic() + 20
    while not flag.exists() and time.monotonic() < deadline:
        time.sleep(0.1)
    assert osh.stop_process(child, grace=0.5) == -9


def test_start_process_names_a_missing_program_and_cwd_env_reach_the_child(
    tmp_path: Path,
) -> None:
    with pytest.raises(FileNotFoundError, match="no-such-program-xyz"):
        osh.start_process(["no-such-program-xyz"])
    with pytest.raises(ValueError):
        osh.start_process([])
    log = tmp_path / "out.log"
    child = osh.start_process(
        [sys.executable, "-c", "import os; print(os.getcwd(), os.environ['MARK'])"],
        log=log,
        cwd=tmp_path,
        env={"MARK": "here", "PATH": ""},
    )
    child.wait(timeout=20)
    cwd, mark = log.read_text().split()
    assert (Path(cwd).resolve(), mark) == (tmp_path.resolve(), "here")


def test_which_finds_python_and_not_a_ghost() -> None:
    assert osh.which(Path(sys.executable).name) or osh.which(sys.executable)
    assert osh.which("no-such-program-xyz") is None


def test_system_runs_in_the_directory_it_is_given(tmp_path: Path) -> None:
    out = osh.system([sys.executable, "-c", "import os; print(os.getcwd())"], cwd=tmp_path)
    assert Path(out["out"].strip()).resolve() == tmp_path.resolve()


def test_copy_directory_copies_refuses_to_merge_and_replaces(tmp_path: Path) -> None:
    source = tmp_path / "src"
    (source / "deep").mkdir(parents=True)
    (source / "deep" / "a.txt").write_text("a")
    target = tmp_path / "out" / "copy"
    osh.copy_directory(str(source), str(target))
    assert (target / "deep" / "a.txt").read_text() == "a"

    with pytest.raises(FileExistsError):
        osh.copy_directory(str(source), str(target))
    (target / "stale.txt").write_text("old")
    osh.copy_directory(str(source), str(target), overwrite=True)
    assert not (target / "stale.txt").exists()

    with pytest.raises(NotADirectoryError):
        osh.copy_directory(str(tmp_path / "missing"), str(tmp_path / "x"))
    with pytest.raises(ValueError, match="inside"):
        osh.copy_directory(str(source), str(source / "deep" / "loop"))

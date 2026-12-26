"""Run the README / LISEZMOI quick start, as a newcomer pasting it would.

The DX review of 2026-12-21 pasted the quick start into an empty folder: the
second line of output was an ``ERROR`` (``example.txt`` never existed) and the
hashing step never ran (``testfile.txt`` never existed either). Both slipped by
because nothing executed the examples. This test runs every ``python`` block of
the "Usage" section in order, in a fresh directory, and fails on any exception
or any log record at ERROR level.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path

import pytest

import os_helper as osh

_ROOT = Path(__file__).resolve().parent.parent
# The quick start runs from the `import os_helper as osh` block up to the next
# section heading (the multi-surface section shows shell commands, not a script).
_START = "```python\nimport logging\n\nimport os_helper as osh\n"


def _quickstart(name: str) -> str:
    text = (_ROOT / name).read_text(encoding="utf-8")
    start = text.index(_START)
    end = text.index("\n## ", start)
    blocks = re.findall(r"```python\n(.*?)```", text[start:end], flags=re.S)
    assert len(blocks) > 5, f"{name}: quick start blocks not found"
    return "\n".join(blocks)


@pytest.mark.parametrize("name", ["README.md", "LISEZMOI.md"])
def test_quickstart_runs_clean(
    name: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    code = _quickstart(name)
    monkeypatch.chdir(tmp_path)
    # Offline CI: the reachability check is the only network call.
    monkeypatch.setattr(osh, "is_working_url", lambda url, *a, **k: True)
    # init_logging() resets the root handlers, pytest's caplog among them, so
    # the probe hangs on the quick start's own logger.
    records: list[logging.LogRecord] = []
    probe = logging.Handler()
    probe.emit = records.append  # type: ignore[method-assign]
    logger = logging.getLogger("quickstart")
    logger.addHandler(probe)
    root = logging.getLogger()
    handlers, level = root.handlers[:], osh.verbosity()
    try:
        exec(compile(code, name, "exec"), {"__name__": "quickstart"})
    finally:
        logger.removeHandler(probe)
        root.handlers[:] = handlers
        osh.verbosity(level)
    errors = [r.getMessage() for r in records if r.levelno >= logging.ERROR]
    assert not errors, f"{name} quick start logged errors: {errors}"
    messages = [r.getMessage() for r in records]
    assert any("Hash of" in m or "Hash de" in m for m in messages), (
        f"{name}: the file-hashing step did not run"
    )
    assert (tmp_path / "test_directory_backup.zip").is_file()

"""
Notification Utilities

A long job that finishes while nobody watches the terminal should say so on
the desktop. Each system has its own tool for that, and none of them is
AppleScript here: ``terminal-notifier`` on macOS (a small native app,
``brew install terminal-notifier``), ``notify-send`` on Linux (libnotify,
present on most desktops), and a toast through PowerShell and the WinRT
notification API on Windows 10 and later. :func:`notify` always writes the
same text as one log line first, so a headless machine, or one without the
tool, still keeps a trace.

The text travels as process arguments or environment variables, never pasted
into a script, so a title holding quotes cannot run anything.
``OS_HELPER_NOTIFY=0`` keeps notifications to the log.

Usage example
-------------
>>> import os_helper as osh
>>> osh.notify_command("Done", "Report ready", system="linux",
...                    which=lambda name: "/usr/bin/" + name)
['/usr/bin/notify-send', '--app-name=os-helper', 'Done', 'Report ready']

Author
------
Warith HARCHAOUI, https://linkedin.com/in/warith-harchaoui
"""

from __future__ import annotations

import logging
import os
import shutil
import subprocess
from collections.abc import Callable

from .system_utils import macos, system, windows

logger = logging.getLogger(__name__)

#: Seconds a notifier may take before it is abandoned: a notification must never block a job.
NOTIFY_TIMEOUT_S = 15

#: PowerShell's own AppUserModelID: Windows shows toasts only for a registered app id.
_PS_APP_ID = r"{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell\v1.0\powershell.exe"
_PS_TOAST = (
    "[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, "
    "ContentType = WindowsRuntime] > $null;"
    "$x = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent("
    "[Windows.UI.Notifications.ToastTemplateType]::ToastText02);"
    "$t = $x.GetElementsByTagName('text');"
    "$t.Item(0).AppendChild($x.CreateTextNode($env:OS_HELPER_NOTIFY_TITLE)) > $null;"
    "$t.Item(1).AppendChild($x.CreateTextNode($env:OS_HELPER_NOTIFY_MESSAGE)) > $null;"
    "[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier("
    f"'{_PS_APP_ID}').Show([Windows.UI.Notifications.ToastNotification]::new($x))"
)


def _system_name() -> str:
    if macos():
        return "macos"
    if windows():
        return "windows"
    return "linux"


def notify_command(
    title: str,
    message: str,
    *,
    app_name: str = "os-helper",
    system: str | None = None,
    which: Callable[[str], str | None] = shutil.which,
) -> list[str] | None:
    """The argv that shows the notification on *system*, or None when it has no notifier.

    Parameters
    ----------
    title, message : str
        What the notification says.
    app_name : str, optional
        Groups the notifications (macOS) or names their sender (Linux).
    system : {"macos", "linux", "windows"}, optional
        Defaults to the running system.
    which : callable, optional
        How a tool is found on the ``PATH`` (:func:`shutil.which`).
    """
    name = system or _system_name()
    if name == "macos":
        tool = which("terminal-notifier")
        return [tool, "-title", title, "-message", message, "-group", app_name] if tool else None
    if name == "windows":
        tool = which("powershell") or which("pwsh")
        return [tool, "-NoProfile", "-NonInteractive", "-Command", _PS_TOAST] if tool else None
    tool = which("notify-send")
    return [tool, f"--app-name={app_name}", title, message] if tool else None


def notify(title: str, message: str, *, app_name: str = "os-helper") -> bool:
    """Log *title* and *message*, then show them on the desktop; True if a notifier ran.

    Never raises for a missing or slow notifier: the log line is then the
    notification, and a warning says why the desktop one did not show.
    """
    logger.info(f"{title} — {message}")
    if os.environ.get("OS_HELPER_NOTIFY", "1").strip().lower() in ("0", "false", "no", "off"):
        return False
    argv = notify_command(title, message, app_name=app_name)
    if argv is None:
        return False
    env = {**os.environ, "OS_HELPER_NOTIFY_TITLE": title, "OS_HELPER_NOTIFY_MESSAGE": message}
    try:
        done = system(argv, check_exitcode=False, env=env, timeout=NOTIFY_TIMEOUT_S)
    except (OSError, subprocess.TimeoutExpired) as exc:
        logger.warning(f"Notification not shown ({exc})")
        return False
    return done["code"] == 0

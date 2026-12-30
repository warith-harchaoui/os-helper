"""
What a command line prints for a program to read: one JSON envelope, one error line.

Every JSON output is ``{"ok": true, "data": <result>, "error": null}``.
``ok`` says the command did its job, not that the answer is yes: a check
that answers "no" prints ``"ok": true`` with that answer in ``data`` and
exits 1. A failure while JSON was asked for prints ``{"ok": false,
"data": null, "error": {"type": ..., "message": ...}}`` on stdout.

Whatever the mode, a failure that comes from outside the code (a file, the
network, a missing extra, the input) is one line on stderr and exit 1, never a
traceback. Any other exception is a bug of the package that raised it and goes
through whole, so that it gets reported. Ctrl-C exits 130, the shell
convention.

Every command line of the AI Helpers suite keeps this contract (lot 7.4,
decided 2026-12-28), through :class:`Group`. The module needs ``click``, which
every brick with a command line already declares; ``import os_helper`` stays
free of it, so this module is imported by name.

Usage Example
-------------
>>> import click
>>> from os_helper import envelope
>>> class Cli(envelope.Group):
...     json_by_default = frozenset({"health"})
>>> @click.group(cls=Cli)
... def cli() -> None:
...     pass
>>> @cli.command()
... def health() -> None:
...     envelope.emit({"status": "ok"})
>>> from click.testing import CliRunner
>>> print(CliRunner().invoke(cli, ["health"]).output.strip())
{
  "ok": true,
  "data": {
    "status": "ok"
  },
  "error": null
}

Author
------
Warith Harchaoui, Ph.D. — https://linkedin.com/in/warith-harchaoui/
"""

from __future__ import annotations

import json
import logging
import sys
from typing import ClassVar

try:
    import click
except ImportError as exc:  # os-helper's core never depends on click
    raise ImportError(
        "os_helper.envelope needs click, which os-helper does not install: pip install click"
    ) from exc

logger = logging.getLogger(__name__)

#: Failures that come from outside the code: one line on stderr, exit 1.
ANTICIPATED: tuple[type[BaseException], ...] = (OSError, ValueError, ImportError, RuntimeError)

#: Exit code of an interrupted command: 128 + SIGINT.
INTERRUPTED = 130

# Keys under which a group records, in ``ctx.meta``, whether JSON was asked for
# and which sub-command path the arguments name.
_JSON_MODE = "os_helper.envelope.json"
_COMMAND_PATH = "os_helper.envelope.path"


def emit(data: object) -> None:
    """Print ``data`` on stdout inside a successful envelope.

    Parameters
    ----------
    data : object
        The command's result. Anything ``json`` cannot encode natively (a
        date, a set, bytes from yt-dlp) is written through ``str``.

    Examples
    --------
    >>> emit([1, 2])  # doctest: +NORMALIZE_WHITESPACE
    { "ok": true, "data": [ 1, 2 ], "error": null }
    """
    _write({"ok": True, "data": data, "error": None})


def fail(kind: str, message: str) -> None:
    """Print a failed envelope on stdout, for a command that handles its own exit.

    :class:`Group` calls this on its own; a command that catches a failure
    itself (to keep a special exit code, say) calls it before exiting.

    Parameters
    ----------
    kind : str
        The exception type, e.g. ``"FileNotFoundError"``.
    message : str
        What went wrong, in one line.

    Examples
    --------
    >>> fail("ValueError", "empty deck")  # doctest: +NORMALIZE_WHITESPACE
    { "ok": false, "data": null, "error": { "type": "ValueError", "message": "empty deck" } }
    """
    # data stays null on a failure: no partial result reads as a whole one.
    _write({"ok": False, "data": None, "error": {"type": kind, "message": message}})


def _write(envelope: dict[str, object]) -> None:
    """Write one envelope on stdout, indented, non-ASCII kept as is.

    Parameters
    ----------
    envelope : dict
        The three keys ``ok``, ``data`` and ``error``.

    Examples
    --------
    >>> _write({"ok": True, "data": "été", "error": None})  # doctest: +NORMALIZE_WHITESPACE
    { "ok": true, "data": "été", "error": null }
    """
    # stdout, never stderr: the envelope is the result, the journal goes elsewhere.
    sys.stdout.write(json.dumps(envelope, ensure_ascii=False, indent=2, default=str) + "\n")


def _takes_value(command: click.Command, flag: str) -> bool:
    """Say whether ``flag`` is an option of ``command`` that reads the next argument.

    Parameters
    ----------
    command : click.Command
        The group or command whose options are searched.
    flag : str
        A raw argument starting with ``-``, without ``=value``.

    Returns
    -------
    bool
        ``True`` for an option such as ``--backend NAME``, ``False`` for a
        flag, a counter or an option this command does not declare.

    Examples
    --------
    >>> @click.group()
    ... @click.option("--backend")
    ... @click.option("-v", "--verbose", count=True)
    ... def g(backend, verbose) -> None:
    ...     pass
    >>> _takes_value(g, "--backend"), _takes_value(g, "-v"), _takes_value(g, "--json")
    (True, False, False)
    """
    for param in command.params:
        if isinstance(param, click.Option) and flag in (*param.opts, *param.secondary_opts):
            return not (param.is_flag or param.count)
    return False


def _fail_if_json(ctx: click.Context, kind: str, message: str) -> None:
    """Write the failed envelope, only when this invocation asked for JSON.

    Parameters
    ----------
    ctx : click.Context
        The group's context, where :meth:`Group.parse_args` stored the mode.
    kind : str
        The exception type.
    message : str
        The one-line message.

    Examples
    --------
    >>> ctx = click.Context(click.Group())
    >>> _fail_if_json(ctx, "ValueError", "silent: no JSON asked")
    >>> ctx.meta[_JSON_MODE] = True
    >>> _fail_if_json(ctx, "ValueError", "loud")  # doctest: +NORMALIZE_WHITESPACE
    { "ok": false, "data": null, "error": { "type": "ValueError", "message": "loud" } }
    """
    if ctx.meta.get(_JSON_MODE):
        fail(kind, message)


class Group(click.Group):
    """A click group whose sub-commands keep the envelope contract.

    A brick subclasses it once and passes it as ``cls=`` to ``@click.group``.

    Attributes
    ----------
    json_by_default : frozenset of str
        Sub-commands that print JSON with no option asked; the others switch
        to JSON with ``--json``. A nested command is named by its full path,
        ``"browser plan"``.
    exit_codes_on_failure : dict of str to int
        Exit code of an anticipated failure, per sub-command path, when it is
        not 1.
        A yes/no check exits 0 for yes, 1 for no and 2 for a failure, as
        ``grep`` does, so it maps to 2 here.

    Examples
    --------
    >>> class Cli(Group):
    ...     json_by_default = frozenset({"search"})
    ...     exit_codes_on_failure = {"valid": 2}
    >>> cli = Cli(commands=[click.Command("search"), click.Command("list")])
    >>> cli.wants_json(["search", "cats"]), cli.wants_json(["list"])
    (True, False)
    """

    json_by_default: frozenset[str] = frozenset()
    exit_codes_on_failure: ClassVar[dict[str, int]] = {}

    def command_path(self, args: list[str]) -> str:
        """Name the sub-command the raw arguments reach, e.g. ``"browser plan"``.

        The walk follows ``commands`` group by group and skips each option,
        with its value when the option takes one, so neither ``--backend
        health`` nor a word that happens to equal a command name elsewhere
        changes the path.

        Parameters
        ----------
        args : list of str
            The arguments after the program name.

        Returns
        -------
        str
            The command names joined by spaces, ``""`` when none is named.

        Examples
        --------
        >>> @click.group(cls=Group)
        ... @click.option("--backend")
        ... def g(backend) -> None:
        ...     pass
        >>> @g.group()
        ... def browser() -> None:
        ...     pass
        >>> @browser.command()
        ... @click.argument("query")
        ... def plan(query) -> None:
        ...     pass
        >>> g.command_path(["--backend", "browser", "browser", "plan", "health"])
        'browser plan'
        """
        words: list[str] = []
        group: click.Command = self
        rest = iter(args)
        for arg in rest:
            if arg == "--":
                break
            if arg.startswith("-"):
                if "=" not in arg and _takes_value(group, arg):
                    next(rest, None)  # the option's value, never a command name
                continue
            command = group.commands.get(arg) if isinstance(group, click.Group) else None
            if command is None:
                break  # an argument of the command reached so far
            words.append(arg)
            group = command
        return " ".join(words)

    def wants_json(self, args: list[str]) -> bool:
        """Say whether the raw arguments ask for JSON.

        A subclass narrows it for its own flags (ann-router's ``--markdown``
        turns a JSON-by-default command into Markdown).

        Parameters
        ----------
        args : list of str
            The arguments after the program name.

        Returns
        -------
        bool
            ``True`` when ``--json`` is present or the arguments reach a
            JSON-by-default sub-command.

        Examples
        --------
        >>> Group().wants_json(["thing", "--json"])
        True
        """
        return "--json" in args or self.command_path(args) in self.json_by_default

    def parse_args(self, ctx: click.Context, args: list[str]) -> list[str]:
        """Record the JSON mode, then parse as click does.

        Parameters
        ----------
        ctx : click.Context
            The group's context.
        args : list of str
            The raw arguments.

        Returns
        -------
        list of str
            What :meth:`click.Group.parse_args` returns.

        Examples
        --------
        >>> ctx = click.Context(Group())
        >>> _ = ctx.command.parse_args(ctx, ["thing", "--json"])
        >>> ctx.meta[_JSON_MODE]
        True
        """
        # The sub-command's own context does not exist yet when a failure has
        # to be written, so the mode is read from the raw arguments here.
        ctx.meta[_COMMAND_PATH] = self.command_path(args)
        ctx.meta[_JSON_MODE] = self.wants_json(args)
        return super().parse_args(ctx, args)

    def invoke(self, ctx: click.Context) -> object:
        """Run the sub-command, turning an outside failure into one line.

        Parameters
        ----------
        ctx : click.Context
            The group's context.

        Returns
        -------
        object
            What the sub-command returns.

        Raises
        ------
        click.ClickException
            For an anticipated failure, with the per-command exit code.
        click.exceptions.Exit
            With 130 on Ctrl-C.

        Examples
        --------
        >>> from click.testing import CliRunner
        >>> @click.group(cls=Group)
        ... def g() -> None:
        ...     pass
        >>> @g.command()
        ... def boom() -> None:
        ...     raise FileNotFoundError("no deck.md")
        >>> r = CliRunner().invoke(g, ["boom"])
        >>> r.exit_code, r.output.strip()
        (1, 'Error: FileNotFoundError: no deck.md')
        """
        try:
            return super().invoke(ctx)
        # click's own Exit and Abort are RuntimeErrors: they pass untouched.
        except (click.exceptions.Exit, click.Abort):
            raise
        except click.ClickException as exc:
            # A command that wrapped an exception to pick its exit code still
            # names the original one: ImportError, not ClickException.
            cause = exc.__cause__
            if cause is None:
                _fail_if_json(ctx, type(exc).__name__, exc.format_message())
            else:
                _fail_if_json(ctx, type(cause).__name__, str(cause))
            raise
        except KeyboardInterrupt:
            _fail_if_json(ctx, "KeyboardInterrupt", "interrupted")
            click.echo("interrupted", err=True)
            raise click.exceptions.Exit(INTERRUPTED) from None
        except ANTICIPATED as exc:
            logger.debug("command failed", exc_info=True)
            _fail_if_json(ctx, type(exc).__name__, str(exc))
            failure = click.ClickException(f"{type(exc).__name__}: {exc}")
            # click types exit_code as a ClassVar, yet reads it per instance.
            failure.exit_code = self.exit_codes_on_failure.get(ctx.meta.get(_COMMAND_PATH, ""), 1)  # type: ignore[misc]
            raise failure from exc

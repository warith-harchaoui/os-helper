"""
Temporary Utilities

A scratch file that a function creates for its own bookkeeping (a
downloaded archive before extraction, an intermediate render before the
final one) is easy to forget to delete, and a crash mid-function skips
whatever cleanup line was written after it. A context manager fixes that
by tying the deletion to Python's own ``with`` block: whether the block
finishes normally or raises, the file or folder underneath it is removed
on the way out.

:func:`temporary_filename` and :func:`temporary_folder` are that pattern
for local disk. :func:`temporary_remote_file` extends the same guarantee
to a remote store (S3, GCS, SFTP, anywhere): give it an ``upload`` and a
``delete`` callable already wired to your own credentials, and the remote
copy is deleted on exit exactly like a local temp file would be.
:func:`make_temporary_directory` is the one exception to the pattern,
for when the caller genuinely needs to own cleanup itself rather than
hand it to a ``with`` block.

Usage example
-------------
>>> import os_helper as osh
>>> with osh.temporary_filename(suffix=".log") as tmp:
...     tmp.endswith(".log")
True

Author
------
Warith HARCHAOUI, https://linkedin.com/in/warith-harchaoui
"""

# Defer annotation evaluation so ``str | None`` and generic ``Generator[...]``
# annotations resolve cleanly on Python 3.10.
from __future__ import annotations

import contextlib
import logging
import os
import shutil
import tempfile
from collections.abc import Callable, Generator

from .hash_utils import hash_string
from .misc_utils import now_string
from .path_utils import relative2absolute_path
from .string_utils import emptystring

logger = logging.getLogger(__name__)


@contextlib.contextmanager
def temporary_filename(
    suffix: str = "",
    mode: str = "wt",
    prefix: str = "",
    delete: bool = True,
    directory: str | None = None,
) -> Generator[str, None, None]:
    """
    Create a temporary file with a unique name that persists even after closing.

    This context manager generates a temporary file with a unique name, which is
    optionally removed after use. It ensures that temporary files are managed
    safely and are cleaned up to prevent clutter or security issues.

    Parameters
    ----------
    suffix : str, optional
        File suffix (e.g., ".txt"). Defaults to "".
    mode : str, optional
        Mode in which the file is opened (e.g., "wt" for writing text).
        Defaults to "wt".
    prefix : str, optional
        Prefix for the file name. Defaults to "".
    delete : bool, optional
        Whether to delete the file after exiting the context. Defaults to True.
    directory : str or None, optional
        Parent directory to create the file in (default: the system temp dir).
        Use this when the temp file must sit *next to* other inputs — e.g. so a
        tool that resolves paths relative to the file still finds its siblings.

    Yields
    ------
    str
        The name of the temporary file.

    Example
    -------
    >>> with temporary_filename(suffix=".txt") as temp_file:
    ...     with open(temp_file, "wt") as fout:
    ...         fout.write("Temporary content")
    ...     # temp_file is automatically deleted after the block
    """
    temp_path: str | None = None
    try:
        # Normalize the suffix: keep empty as-is, otherwise ensure a leading dot.
        if emptystring(suffix):
            suffix = ""
        elif not suffix.startswith("."):
            suffix = f".{suffix}"

        # Build a recognizable, collision-resistant prefix.
        unique_prefix = f"{prefix}-{now_string('filename')}-" if not emptystring(prefix) else ""
        unique_prefix += hash_string(now_string(), size=8)

        # We pass ``delete=not delete`` so NamedTemporaryFile does NOT remove
        # the file when the inner ``with`` closes: the name must stay valid for
        # the caller inside the yielded block, and WE own final cleanup in the
        # ``finally`` below (this also makes the file work on Windows, where an
        # auto-deleting temp file cannot be reopened by name).
        with tempfile.NamedTemporaryFile(
            mode=mode,
            suffix=suffix,
            prefix=unique_prefix,
            delete=not delete,
            dir=directory,
        ) as tmp:
            temp_path = relative2absolute_path(tmp.name)
            logger.info(f"Created temporary file: {temp_path}")
            yield temp_path
    except Exception as e:
        # The caller's own block raises through this ``yield`` too: an error
        # there is the caller's to report, not a creation failure (logging it
        # as one sent a reader hunting in the temp folder for a missing
        # destination folder).
        if temp_path is None:
            logger.error(f"Failed to create temporary file: {e}")
        raise
    finally:
        # Cleanup runs whether the body succeeded or raised; only delete when
        # asked and only if the file still exists (the caller may have moved it).
        if delete and temp_path is not None and os.path.exists(temp_path):
            try:
                os.unlink(temp_path)
                logger.info(f"Deleted temporary file: {temp_path}")
            except Exception as e:
                # Never let a cleanup failure mask the original result — log only.
                logger.error(f"Failed to delete temporary file '{temp_path}': {e}")


@contextlib.contextmanager
def temporary_folder(prefix: str = "", delete: bool = True) -> Generator[str, None, None]:
    """
    Create a temporary directory with a unique name that persists during the context.

    This context manager generates a temporary directory with a unique name, which is
    optionally removed after use. It ensures that temporary directories are managed
    safely and are cleaned up to prevent clutter or security issues.

    Parameters
    ----------
    prefix : str, optional
        Prefix for the folder name. Defaults to "".
    delete : bool, optional
        Whether to delete the directory and its contents after exiting the context.
        Defaults to True.

    Yields
    ------
    str
        The name of the temporary directory.

    Example
    -------
    >>> with temporary_folder(prefix="tempdir") as temp_dir:
    ...     # Use the temporary directory
    ...     with open(os.path.join(temp_dir, "file.txt"), "w") as f:
    ...         f.write("Temporary content")
    ...     # temp_dir and its contents are automatically deleted after the block
    """
    temp_dir: str | None = None
    try:
        # Build a recognizable, collision-resistant prefix without depending on
        # MD5 (consistent with `temporary_filename`).
        unique_prefix = f"{prefix}-{now_string('filename')}-" if not emptystring(prefix) else ""
        unique_prefix += hash_string(now_string(), size=8)

        # ``mkdtemp`` atomically creates the directory with safe permissions.
        temp_dir = tempfile.mkdtemp(prefix=unique_prefix)
        temp_dir = relative2absolute_path(temp_dir)
        logger.info(f"Created temporary directory: {temp_dir}")
        yield temp_dir
    except Exception as e:
        # Same rule as temporary_filename: only a creation failure is ours.
        if temp_dir is None:
            logger.error(f"Failed to create temporary directory: {e}")
        raise
    finally:
        # Recursively remove the whole tree on exit, guarding on existence in
        # case the caller already cleaned it up.
        if delete and temp_dir is not None and os.path.exists(temp_dir):
            try:
                shutil.rmtree(temp_dir)
                logger.info(f"Deleted temporary directory: {temp_dir}")
            except Exception as e:
                logger.error(f"Failed to delete temporary directory '{temp_dir}': {e}")


def make_temporary_directory(prefix: str = "", directory: str | None = None) -> str:
    """Create a temporary directory and return its path — caller owns cleanup.

    The non-context-manager companion to :func:`temporary_folder`. Use this when
    the directory must **outlive** a ``with`` block: a request handler that
    schedules deletion *after* streaming a response, a process-lifetime scratch
    dir cleaned at exit, or any case where the created path is stored and removed
    later. It is the suite's :func:`tempfile.mkdtemp` — the caller is responsible
    for removing the tree (e.g. via :func:`remove_directory` / ``shutil.rmtree``
    / ``atexit``).

    Parameters
    ----------
    prefix : str, optional
        Prefix for the directory name, aiding recognition in ``/tmp``.
    directory : str or None, optional
        Parent directory to create it in (default: the system temp location).

    Returns
    -------
    str
        Absolute path to the freshly created directory.

    Example
    -------
    >>> work = make_temporary_directory(prefix="myjob-")
    >>> # ... use `work`, then clean up when you are done ...
    >>> remove_directory(work)
    """
    # ``mkdtemp`` creates the directory atomically with 0o700 perms and returns a
    # path that persists until the caller removes it — exactly the "deferred /
    # long-lived cleanup" semantics a context manager cannot express.
    path = tempfile.mkdtemp(prefix=prefix, dir=directory)
    logger.info(f"Created temporary directory: {path}")
    return relative2absolute_path(path)


@contextlib.contextmanager
def temporary_remote_file(
    upload_function: Callable[[str], str],
    delete_function: Callable[[str], None],
    *,
    prefix: str = "",
    suffix: str = "",
    from_local_file: str | None = None,
    checkfile_function: Callable[[str], bool] | None = None,
    mode: str = "wb",
    initial_content: bytes | str | None = None,
) -> Generator[str, None, None]:
    """
    Context manager that uploads a file to a remote location and guarantees
    deletion of the remote artifact when the context exits.

    Two modes:

    - If ``from_local_file`` is given, that existing local file is uploaded
      as-is and left untouched on cleanup; only the remote copy is deleted.
    - Otherwise, a uniquely named local temp file is created (optionally
      pre-populated with ``initial_content``), uploaded, and removed locally
      when the context manager exits.

    Useful for staging files to S3/GCS/SFTP/anywhere when you only need them
    briefly: pass in the upload + delete callables for your storage backend
    and the helper handles the lifecycle.

    Parameters
    ----------
    upload_function : Callable[[str], str]
        Called with a local file path; must return the remote path/URI.
    delete_function : Callable[[str], None]
        Called with the remote path/URI to remove the remote artifact.
    prefix : str, optional
        Prefix for the temporary file name (ignored when ``from_local_file``
        is provided).
    suffix : str, optional
        File extension for the temporary file (with or without leading ".").
    from_local_file : str, optional
        Path to an existing local file to upload instead of creating one.
    checkfile_function : Callable[[str], bool], optional
        Optional post-upload sanity check; must return True for success.
    mode : str, optional
        Open mode used when writing ``initial_content`` to the temp file.
        Defaults to ``"wb"``.
    initial_content : bytes | str, optional
        Optional content written into the new temp file before upload. Type
        must match ``mode`` (bytes for ``"wb"``, str for ``"wt"``).

    Yields
    ------
    str
        The remote file path/URI returned by ``upload_function``.

    Raises
    ------
    TypeError
        If any supplied callable is not actually callable.
    FileNotFoundError
        If ``from_local_file`` is given but the path does not exist.
    RuntimeError
        If ``checkfile_function`` is provided and returns False after upload.

    Examples
    --------
    >>> storage = {}
    >>> def upload(p):
    ...     with open(p, "rb") as f: storage[p] = f.read()
    ...     return p
    >>> def delete(r):
    ...     storage.pop(r, None)
    >>> with temporary_remote_file(upload, delete, suffix=".bin",
    ...                            initial_content=b"hello") as remote:
    ...     assert storage[remote] == b"hello"
    >>> # remote artifact is gone after the block
    """
    # Validate the injected callables up front so misuse fails immediately,
    # before any file or network side effects happen.
    if not callable(upload_function):
        raise TypeError("upload_function must be callable")
    if not callable(delete_function):
        raise TypeError("delete_function must be callable")
    if checkfile_function is not None and not callable(checkfile_function):
        raise TypeError("checkfile_function must be callable")

    # Normalize the suffix to always carry a leading dot when non-empty.
    sfx = "" if emptystring(suffix) else suffix
    if not emptystring(sfx) and not sfx.startswith("."):
        sfx = "." + sfx

    remote_file_path: str | None = None

    def _do_upload(local_path: str) -> str:
        """Upload one local path, run the optional check, and record the handle.

        Parameters
        ----------
        local_path : str
            Path to the local file to upload; must already exist.

        Returns
        -------
        str
            The remote path/URI returned by ``upload_function``.

        Raises
        ------
        FileNotFoundError
            If ``local_path`` does not point at an existing file.
        RuntimeError
            If ``checkfile_function`` is set and rejects the upload.
        """
        nonlocal remote_file_path
        # Guard: uploading a missing file is always a caller bug.
        if not os.path.isfile(local_path):
            raise FileNotFoundError(f"Local file does not exist: {local_path}")
        # Capture the remote handle BEFORE the optional check so the finally
        # block can still clean up a remote artifact created by a successful
        # upload whose post-upload validation later failed.
        remote_file_path = upload_function(local_path)
        if checkfile_function is not None and not checkfile_function(remote_file_path):
            raise RuntimeError(f"Upload check failed for remote: {remote_file_path}")
        logger.info(f"Uploaded '{local_path}' to remote '{remote_file_path}'")
        return remote_file_path

    try:
        # Mode A: caller supplied an existing local file. Upload it as-is and
        # leave the local original untouched — only the remote copy is ours.
        if not emptystring(from_local_file):
            _do_upload(from_local_file)
            yield remote_file_path
        # Mode B: synthesize a fresh, uniquely named local temp file, optionally
        # seed it with ``initial_content``, upload, then clean the local copy.
        else:
            ts = now_string("filename")
            # Mix in the PID so concurrent processes never collide on a name.
            h = hash_string(f"{os.getpid()}-{ts}", size=8)
            unique_prefix = f"{prefix}-{ts}-{h}-" if not emptystring(prefix) else f"{ts}-{h}-"
            with temporary_filename(suffix=sfx, prefix=unique_prefix, mode=mode) as local_path:
                # Pre-populate the file only when the caller gave us content.
                if initial_content is not None:
                    with open(local_path, mode=mode) as fout:
                        fout.write(initial_content)
                _do_upload(local_path)
                yield remote_file_path
    finally:
        # Whatever happened above, if an upload succeeded we must tear down the
        # remote artifact — that lifecycle guarantee is this helper's whole point.
        if remote_file_path is not None:
            try:
                delete_function(remote_file_path)
                logger.info(f"Deleted remote file: {remote_file_path}")
            except Exception as e:
                logger.error(f"Failed to delete remote file '{remote_file_path}': {e}")

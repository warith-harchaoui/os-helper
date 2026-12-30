"""
Hashing Utilities

A content hash turns any string, file, or folder into a short, fixed-length
fingerprint: the same input always produces the same fingerprint, and two
different inputs almost never collide. That single property answers three
everyday questions: is this file the one I already downloaded (compare
fingerprints instead of full bytes), have these two folders diverged
(compare their folder hash), and can I use a file's own content as its cache
key (a name that never needs inventing and never goes stale).

:func:`hash_string`, :func:`hash_bytes`, :func:`hashfile` and
:func:`hashfolder` compute that fingerprint with BLAKE2b cut to 20 bytes, a
40-character hex string. BLAKE2b ships inside every CPython, so the same input
gives the same fingerprint on every machine. Until 5.0.0 the engine was
RIPEMD-160 where OpenSSL offered it and BLAKE2b elsewhere: one text had two
fingerprints, depending on the machine. :func:`hash_string` and
:func:`hash_bytes` also take ``algorithm="sha256"`` (any :mod:`hashlib` name)
for a digest another system stores or publishes. This is content hashing, not password hashing: there is no salting and
no key-stretching, so never use these for storing or checking passwords (see
``CREDENTIALS_MANAGEMENT.md``).

Usage example
-------------
>>> import os_helper as osh
>>> osh.hash_string("hello")[:8]
'b5531c70'
>>> len(osh.hash_string("hello"))
40

Author
------
Warith HARCHAOUI, https://linkedin.com/in/warith-harchaoui
"""

# Postpone annotation evaluation for consistent modern typing on Python 3.10.
from __future__ import annotations

import hashlib
import os
from typing import Protocol

from .path_utils import dir_exists, file_exists


class _Hash(Protocol):
    """What this module asks of an engine: BLAKE2b and ``hashlib.new`` both fit."""

    def update(self, data: bytes, /) -> None: ...

    def hexdigest(self) -> str: ...


def _hash_engine() -> _Hash:
    """
    Create a new 160-bit hash engine: BLAKE2b cut to 20 bytes.

    BLAKE2b is built into :mod:`hashlib` on every platform, unlike RIPEMD-160,
    which OpenSSL 3 keeps in a legacy provider that many Linux builds disable.
    One engine everywhere is what makes a digest comparable across machines.

    You should not need to use this function directly.

    Returns
    -------
    hashlib hash object
        A fresh hash object producing 40-char hex digests.
    """
    return hashlib.blake2b(digest_size=20)


def _named_engine(algorithm: str | None) -> _Hash:
    """
    Create the engine *algorithm* names, or this package's own when it is None.

    Parameters
    ----------
    algorithm : str or None
        A :mod:`hashlib` name (``"sha256"``, ``"sha1"``, ``"md5"``…).

    Returns
    -------
    hashlib hash object
        A fresh engine.

    Raises
    ------
    ValueError
        For a name :mod:`hashlib` does not offer here, or for a SHAKE function,
        whose digest has no length of its own.
    """
    if algorithm is None:
        return _hash_engine()
    if algorithm.lower().startswith("shake_"):
        raise ValueError(
            f"{algorithm} is an extendable-output function: its digest has no "
            "length of its own, so it cannot give a fixed fingerprint."
        )
    try:
        return hashlib.new(algorithm)
    except (ValueError, TypeError) as error:
        offered = ", ".join(sorted(hashlib.algorithms_available))
        raise ValueError(
            f"{algorithm!r} is not a hashlib algorithm here. Offered: {offered}."
        ) from error


def _sized(full_hash: str, size: int) -> str:
    """Cut *full_hash* to *size* characters, repeating it when *size* is longer."""
    if size > 0:
        # Callers may request a digest LONGER than the native length; repeat
        # the hex string until it is long enough, then slice to the exact size.
        while size > len(full_hash):
            full_hash += full_hash
        full_hash = full_hash[:size]
    return full_hash


def hash_bytes(data: bytes, size: int = -1, algorithm: str | None = None) -> str:
    """
    Hash raw bytes, as :func:`hash_string` hashes text.

    Parameters
    ----------
    data : bytes
        The bytes to hash.
    size : int, optional
        If positive, the digest is cut (or repeated) to this many characters.
    algorithm : str or None, optional
        A :mod:`hashlib` name; ``None`` keeps this package's BLAKE2b-160.

    Returns
    -------
    str
        The hex digest.

    Raises
    ------
    ValueError
        When ``algorithm`` is unknown here or is a SHAKE function.

    Example
    -------
    >>> hash_bytes(b"hello") == hash_string("hello")
    True
    >>> hash_bytes(b"hello", algorithm="sha256")[:16]
    '2cf24dba5fb0a30e'
    """
    h = _named_engine(algorithm)
    h.update(data)
    return _sized(h.hexdigest(), size)


def hash_string(s: str, size: int = -1, algorithm: str | None = None) -> str:
    """
    Generate a hash of a given string and optionally returns a truncated version.

    Parameters
    ----------
    s : str
        The input string to hash.
    size : int, optional
        If positive, truncates the hash to the specified length. Defaults to -1 (no truncation).
    algorithm : str or None, optional
        A :mod:`hashlib` name (``"sha256"``, ``"sha1"``, ``"md5"``…), for a
        digest another system already stores or publishes. ``None``, the
        default, keeps this package's BLAKE2b-160.

    Returns
    -------
    str
        The hashed string, optionally truncated.

    Example
    -------
    >>> isinstance(hash_string("example"), str)
    True
    >>> len(hash_string("example"))
    40
    >>> len(hash_string("example", size=8))
    8
    >>> hash_string("example", algorithm="sha256")[:16]
    '50d858e0985ecc7f'

    Raises
    ------
    ValueError
        When ``algorithm`` is unknown here or is a SHAKE function.
    """
    # Encode explicitly to UTF-8 so the digest is stable across platforms
    # regardless of the default filesystem/locale encoding.
    return hash_bytes(s.encode("utf-8"), size=size, algorithm=algorithm)


def hashfile(
    path: str,
    hash_content: bool = True,
    hash_path: bool | None = None,
    date: bool = False,
) -> str:
    """
    Generate a hash for a file's content and/or its last modification date.

    Parameters
    ----------
    path : str
        The path to the file to hash.
    hash_content : bool, optional
        If True, includes the file's content in the hash (default: True).
    hash_path : bool or None, optional
        If True, includes the path *string* in the hash — the way to
        fingerprint a name rather than bytes, for a file that need not exist.
        Combined with ``hash_content=True`` it answers "this file, at this
        path", which neither flag can express alone: two copies of the same
        bytes under different names share a content digest, and two different
        files under the same name share a path digest.

        Left unset (``None``, the default) it mirrors the older two-spelling
        behaviour — the path is hashed exactly when the content is not — so
        every digest produced before this parameter existed is unchanged.
        Pass it explicitly to control the two halves independently.
    date : bool, optional
        If True, includes the file's own last modification time
        (``os.stat().st_mtime_ns``) in the hash (default: False). It is the
        file's mtime, never the current clock: a digest that moved on every
        call could not be a cache key.

    Returns
    -------
    str
        The resulting hash of the file as a 40-character hex string.

    Raises
    ------
    FileNotFoundError
        If ``hash_content`` or ``date`` is True and ``path`` names nothing.
    IsADirectoryError
        If ``hash_content`` or ``date`` is True and ``path`` names a directory.
    ValueError
        If ``hash_content``, ``hash_path`` and ``date`` are all False, which
        asks for a fingerprint of nothing.

    Notes
    -----
    Asking for content (or an mtime) that cannot be read is an error, not a
    fallback. This function used to answer a *path* digest in that case, so
    ``hashfile("/gone")`` returned a plausible 40-hex-char value for a file
    nobody had read — which made ``hashfile`` useless for noticing that a file
    is missing, the very reason one fingerprints a file. Callers who want a
    path digest ask for it with ``hash_path=True``.

    The three flags are the same three ``hashfolder`` has always taken, in the
    same order, so the two siblings now answer the same questions about a file
    and about a folder.
    """
    h = _hash_engine()

    # Resolve the one tri-state default before anything reads it: unset means
    # "the path stands in for the content", which is what the two older
    # spellings did.
    if hash_path is None:
        hash_path = not hash_content

    # Hashing nothing yields the engine's empty digest: a constant that looks
    # like a measurement and is not one. Say so instead of returning it.
    if not (hash_content or hash_path or date):
        msg = (
            "hashfile() was asked for a digest of nothing: set at least one of "
            "hash_content, hash_path or date."
        )
        raise ValueError(msg)

    # Reading the bytes and reading the mtime both need the file to be there,
    # so refuse before hashing anything rather than quietly measuring the path
    # instead. The directory case is the same mistake wearing a disguise:
    # `file_exists` is `os.path.isfile`, so a folder handed to `hashfile` used
    # to take the missing-file branch even though nothing was missing. Both
    # exceptions are OSError subclasses, which is what callers walking a tree
    # (see `os_helper.gui._dedupe_groups`) already guard against for a file
    # that vanishes mid-walk.
    if hash_content or date:
        if os.path.isdir(path):
            msg = f"hashfile() needs a file, but '{path}' is a directory (see hashfolder())."
            raise IsADirectoryError(msg)
        if not file_exists(path):
            msg = (
                f"Cannot hash the content or the modification time of '{path}': "
                "no such file. Pass hash_content=False to hash the path string instead."
            )
            raise FileNotFoundError(msg)

    # The file's last modification time, as integer nanoseconds: exact, with no
    # float formatting to argue about, and it only moves when the file does.
    if date:
        h.update(str(os.stat(path).st_mtime_ns).encode("utf-8"))

    # Content and path are two independent contributions, not two branches of
    # one choice: asking for both is a legitimate question ("this file, at
    # this path") that the exclusive form could not put. The order — content
    # then path, after the mtime above — matches hashfolder, and is pinned by
    # test_hashfile_both_mode_pins_its_composition_order so a rearrangement of
    # this body cannot silently move a digest.
    if hash_content:
        with open(path, "rb") as fi:
            h.update(fi.read())

    if hash_path:
        h.update(path.encode("utf-8"))

    return h.hexdigest()


def hashfolder(
    path: str, hash_content: bool = True, hash_path: bool = False, date: bool = False
) -> str:
    """
    Generate a hash for the contents of a folder and/or its path.

    Parameters
    ----------
    path : str
        The path to the folder to hash.
    hash_content : bool, optional
        If True, includes the folder's contents in the hash (default: True).
    hash_path : bool, optional
        If True, includes the folder's path in the hash (default: False).
    date : bool, optional
        If True, includes the folder's own last modification time
        (``os.stat().st_mtime_ns``) in the hash (default: False). It is the
        folder's mtime, never the current clock. Note that a directory's mtime
        tracks entries appearing and disappearing, not edits made *inside* a
        file it holds — that is what ``hash_content=True`` is for.

    Returns
    -------
    str
        The resulting hash of the folder and/or its contents as a
        40-character hex string.

    Raises
    ------
    FileNotFoundError
        If ``hash_content`` or ``date`` is True and ``path`` names nothing.
    NotADirectoryError
        If ``hash_content`` or ``date`` is True and ``path`` names a file.
    ValueError
        If ``hash_content``, ``hash_path`` and ``date`` are all False, which
        asks for a fingerprint of nothing.

    Notes
    -----
    Asking to walk a folder that is not there is an error, not a fallback.
    This function used to return the digest of the empty string in that case —
    the same constant for every missing folder, which is also what an *empty*
    existing folder hashes to and what a file handed in by mistake hashed to.
    Four different situations collapsed onto one plausible 40-hex-char answer,
    so "have these two folders diverged" replied "no" when neither existed.
    """
    h = _hash_engine()

    # Hashing nothing yields the engine's empty digest: a constant that looks
    # like a measurement and is not one. Say so instead of returning it.
    if not (hash_content or hash_path or date):
        msg = (
            "hashfolder() was asked for a digest of nothing: set at least one of "
            "hash_content, hash_path or date."
        )
        raise ValueError(msg)

    # Walking the tree and reading the folder's mtime both need the folder to
    # be there. Mirrors hashfile(): refuse up front rather than hand back a
    # digest nobody measured, and raise OSError subclasses so a caller already
    # guarding a tree walk keeps working.
    if hash_content or date:
        if os.path.isfile(path):
            msg = f"hashfolder() needs a directory, but '{path}' is a file (see hashfile())."
            raise NotADirectoryError(msg)
        if not dir_exists(path):
            msg = (
                f"Cannot hash the contents or the modification time of '{path}': "
                "no such directory. Pass hash_path=True alone to hash the path string."
            )
            raise FileNotFoundError(msg)

    # The folder's last modification time, as integer nanoseconds — exact, and
    # it only moves when the directory listing does.
    if date:
        h.update(str(os.stat(path).st_mtime_ns).encode("utf-8"))

    if hash_content:
        for root, dirs, files in os.walk(path):
            # os.walk's traversal and per-directory listing order come from
            # os.scandir(), which reflects filesystem/directory-entry order,
            # NOT alphabetical order -- it can differ between two folders with
            # identical content that were populated in a different sequence
            # (or between filesystems), which would silently break this
            # function's own documented promise ("the same input always
            # produces the same fingerprint", "have these two folders
            # diverged"). Sorting `dirs` in place steers os.walk's own
            # traversal order; sorting `files` fixes the per-directory hash
            # order.
            dirs.sort()
            for file in sorted(files):
                # Optionally skip hidden files
                if not file.startswith("."):
                    full_path = os.path.join(root, file)
                    # Hash the contents of each file
                    with open(full_path, "rb") as fi:
                        h.update(fi.read())

    if hash_path:
        # Include the folder path in the hash
        h.update(path.encode("utf-8"))

    return h.hexdigest()

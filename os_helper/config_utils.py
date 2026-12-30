"""
Configuration Utilities

A program often needs the same setting (a database URL, an API key) to come
from different places depending on who is running it: a developer's laptop
reads a config file, a CI job reads a ``.env`` file checked into a scratch
directory, a deployed server reads plain environment variables set by its
host. Without a single rule for "where do I look, and in what order," each
caller ends up writing its own branching logic, and the branches drift.

:func:`get_config` fixes the order once: try a JSON/YAML file first, then
``.env`` files, then the process environment, and stop at the first source
that supplies every key the caller asked for. Whichever source wins, the
caller gets back one plain dictionary and never needs to know which tier
resolved it.

Usage example
-------------
>>> import os_helper as osh
>>> osh.get_config(["db_url"], "myapp", env_files=[])  # doctest: +SKIP
{'db_url': 'postgres://localhost/myapp'}

Author
------
Warith HARCHAOUI, https://linkedin.com/in/warith-harchaoui
"""

# Defer annotation evaluation so ``dict | None`` unions parse on Python 3.10.
from __future__ import annotations

import glob
import json
import logging
import os
from collections.abc import Mapping

# PyYAML is loaded lazily-but-eagerly here because YAML is one of the two
# accepted on-disk config formats (the other being JSON).
import yaml
from dotenv import dotenv_values, load_dotenv

from .path_utils import checkfile, dir_exists, file_exists, folder_name_ext, join
from .string_utils import emptystring

logger = logging.getLogger(__name__)


def _valid_config_file(a_path: str, keys: list[str], config_type: str) -> dict | None:
    """
    Check if a configuration file is valid by verifying it contains the required keys.

    This function loads a configuration file (in JSON or YAML format) and checks if it contains
    all the specified keys.

    You should not use it directly.

    Parameters
    ----------
    a_path : str
        The path to the configuration file.
    keys : list[str]
        List of keys that must be present in the configuration file.
    config_type : str
        The type of configuration (for logging purposes).

    Returns
    -------
    dict | None
        The loaded configuration dictionary if valid, otherwise None.

    Example
    -------
    >>> valid_config_file("config.yaml", ["host", "port"], "database")
    {'host': 'localhost', 'port': 5432}
    """
    # Fail early if the file is missing — the caller passed us a path it
    # believed existed, so a missing file is a hard error, not a soft miss.
    checkfile(a_path, f"Configuration file for {config_type} does not exist: {a_path}")

    # Dispatch on the file extension to pick the right parser.
    _, _, ext = folder_name_ext(a_path)
    ext = ext.lower()

    config = None
    with open(a_path) as fin:
        # JSON and YAML are the only two supported on-disk formats.
        if "json" in ext:
            config = json.load(fin)
        elif any(e in ext for e in ["yaml", "yml"]):
            # ``SafeLoader`` refuses arbitrary object construction — never load
            # untrusted YAML with the full loader.
            config = yaml.load(fin, Loader=yaml.SafeLoader)

    # An unrecognized extension leaves ``config`` as None: treat it as a soft
    # miss so the caller can fall through to the next config source.
    if config is None:
        logger.info(f"Unsupported configuration file format {ext}: {a_path}")
        return None

    # A syntactically valid JSON/YAML document that isn't a mapping (a bare
    # scalar or a list at the top level) is not a usable config: `key in
    # config` below would either raise (a scalar isn't iterable) or silently
    # check list membership instead of key presence. Treat it the same as an
    # unsupported format -- a soft miss, not a crash.
    if not isinstance(config, dict):
        logger.info(f"Configuration file '{a_path}' does not contain a mapping at the top level.")
        return None

    # A file only counts as valid when it satisfies EVERY required key.
    if all(key in config for key in keys):
        logger.info(f"Configuration '{config_type}' successfully loaded from '{a_path}'")
        return config
    else:
        # Otherwise report exactly which keys are missing to aid debugging.
        missing = [key for key in keys if key not in config]
        m = ", ".join(missing)
        logger.info(f"Configuration file '{a_path}' does not have all keys. Missing keys are {m}")

    return None


def _config_from_mapping(
    keys: list[str], mapping: Mapping[str, str]
) -> dict[str, str | int | float] | None:
    """
    Extract configuration from an arbitrary str-to-str mapping.

    Shared lookup logic behind both :func:`_config_from_env` (mapping =
    ``os.environ``) and the HTTP API's restricted, ambient-environment-free
    resolution (mapping = the merged contents of the requested ``.env``
    files only, via :func:`dotenv.dotenv_values`, never ``os.environ``
    itself). You should not use it directly.

    Parameters
    ----------
    keys : list[str]
        Keys to retrieve from ``mapping``.
    mapping : dict[str, str]
        The key/value source to search.

    Returns
    -------
    dict[str, str | int | float] | None
        A dictionary of key-value pairs if all keys are found, otherwise None.
    """
    config: dict[str, str | int | float] = {}
    missing_keys = []
    for key in keys:
        cap_key = key.upper()
        # Environment variables are conventionally UPPER_CASE, so try that
        # spelling first...
        if cap_key in mapping:
            config[key] = mapping[cap_key]
        # ...then fall back to the exact-case key for callers who set it verbatim.
        elif key in mapping:
            config[key] = mapping[key]
        else:
            # Track misses so we can report all of them at once below.
            missing_keys.append(key)
    # Only a fully-satisfied key set counts as a successful load.
    if len(missing_keys) == 0:
        return config

    # Partial matches are treated as a miss so the caller can try another source.
    m = ", ".join(missing_keys)
    logger.info(f"Missing keys: {m}")
    return None


def _config_from_env(keys: list[str]) -> dict[str, str | int | float] | None:
    """
    Extract configuration from system environment variables.

    You should not use it directly.

    Parameters
    ----------
    keys : list[str]
        Keys to retrieve from the environment.

    Returns
    -------
    dict[str, str | int | float] | None
        A dictionary of key-value pairs if all keys are found, otherwise None.
    """
    return _config_from_mapping(keys, os.environ)


def get_config(
    keys: list[str],
    config_type: str,
    path: str | None = None,
    env_files: list[str] | None = None,
    *,
    allow_ambient_env: bool = True,
) -> dict[str, str | int | float]:
    """
    Load configuration settings using a fixed fallback order.

    Precedence (first match wins):

    1. ``path`` pointing to a JSON/YAML file (or, if a directory, the first
       ``.json``, ``.yaml`` or ``.yml`` file in it that contains all keys);
    2. one or more ``.env`` files merged into ``os.environ``;
    3. the current process environment (skipped when ``allow_ambient_env``
       is ``False``).

    Parameters
    ----------
    keys : list[str]
        Keys required to be present in the resolved configuration.
    config_type : str
        Human-readable label used only in log messages.
    path : str | None, optional
        Path to a configuration file or a directory containing one. If None
        or empty, this step is skipped.
    env_files : list[str] | None, optional
        ``.env`` files to load into ``os.environ`` before reading variables.
        Defaults to ``[".env"]``.
    allow_ambient_env : bool, optional
        When ``True`` (the default, and the only behavior before this
        parameter existed), step 3 reads the live process environment —
        which includes both the requested ``.env`` files *and* whatever the
        process happened to inherit at start-up. When ``False``, step 3 is
        restricted to exactly the requested ``env_files``' own contents
        (read directly, never merged into or read back from ``os.environ``):
        a key that resolves only because it happens to be set in the
        ambient environment is treated as unresolved. Used by the HTTP API
        (see :mod:`os_helper.api`), where "the caller can name any
        environment-variable key and get its live value back" is a
        credential-exposure shape, not a feature — a local CLI/library
        caller already has that access by definition, so this only ever
        needs to be ``False`` across a network boundary.

    Returns
    -------
    dict[str, str | int | float]
        Mapping with one entry per requested key.

    Raises
    ------
    RuntimeError
        If none of the sources provide all required keys.

    Example
    -------
    >>> config = get_config(["host", "port"], "database", path="config.yaml")
    >>> config
    {'host': 'localhost', 'port': 5432}
    """

    if env_files is None:
        env_files = [".env"]

    # Step 1: Attempt to load from a specific file or folder if `path` is provided
    logger.info(f"Loading configuration for '{config_type}'")
    config = None
    # Every source looked at, with what came of it: the failure message lists
    # them, so a newcomer sees which file was missing rather than guessing.
    tried: list[str] = []
    if path is not None and not emptystring(path):
        if file_exists(path):
            config = _valid_config_file(path, keys, config_type)
            if config is not None:
                logger.info(f"Configuration '{config_type}' loaded from file: {path}")
                return config
            tried.append(f"{path} (lacks some keys)")
        elif not dir_exists(path):
            tried.append(f"{path} (not found)")
        if dir_exists(path):
            ext = ["json", "yaml", "yml"]
            candidates = []
            for e in ext:
                candidates.extend(glob.glob(join(path, f"*.{e}")))
            candidates = sorted(candidates)
            for candidate_path in candidates:
                config = _valid_config_file(candidate_path, keys, config_type)
                if config is not None:
                    logger.info(f"Configuration '{config_type}' loaded from file: {candidate_path}")
                    return config
            tried.append(f"{path}/*.json|yaml|yml ({len(candidates)} file(s), none complete)")
        logger.info(f"No valid configuration found in path: {path}")

    if allow_ambient_env:
        # Step 2: Merge all .env files into os.environ
        logger.info("Loading configuration from env files")
        for env_file in env_files:
            if file_exists(env_file):
                load_dotenv(env_file)
                logger.info(f"Loaded env file: {env_file}")
            tried.append(f"{env_file} ({'read' if file_exists(env_file) else 'not found'})")

        # Step 3: Check os.environ (files + whatever the process inherited) for required keys
        logger.info(
            "Loading configuration from environment variables (possibly merged with .env files)"
        )
        config = _config_from_env(keys)
        lookup: Mapping[str, str] = os.environ
        tried.append("environment variables")
    else:
        # Step 2+3, restricted: read each env_file's own contents directly
        # (dotenv_values never touches os.environ), so a key can only
        # resolve here because a requested file actually defines it — never
        # because the process happened to inherit it from its own shell.
        logger.info(
            "Loading configuration from env files only (ambient process environment excluded)"
        )
        merged: dict[str, str] = {}
        for env_file in env_files:
            if file_exists(env_file):
                # A bare ``KEY`` line reads as None: missing, as on the ambient path.
                merged.update({k: v for k, v in dotenv_values(env_file).items() if v is not None})
                logger.info(f"Loaded env file: {env_file}")
            tried.append(f"{env_file} ({'read' if file_exists(env_file) else 'not found'})")
        config = _config_from_mapping(keys, merged)
        lookup = merged

    if config is not None:
        logger.info(
            f"Configuration '{config_type}' successfully loaded from environment variables."
        )
        return config

    # Step 4: Raise if no configuration was found
    # Names only, never values: this string reaches logs and HTTP error bodies.
    missing = [k for k in keys if k.upper() not in lookup and k not in lookup]
    msg = (
        f"Missing required keys for '{config_type}' configuration "
        f"in files, .env files, or environment variables: {', '.join(missing)} "
        f"(as environment variables: {', '.join(k.upper() for k in missing)}). "
        f"Tried: {'; '.join(tried) or 'nothing'}."
    )
    # Raised, not logged: the exception carries this exact string, so logging
    # it too reports the same fault twice and — worse — reports it for a caller
    # that *handles* the absence. sftp-helper does exactly that (it tolerates
    # missing credentials and answers 503 lazily), and the ERROR line still
    # reached its users' stderr through an MCP host. Whoever does not catch
    # gets the traceback, which carries the same message.
    raise RuntimeError(msg)

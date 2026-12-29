"""
OS Helper

A collection of cross-platform utility functions covering:
- file and directory handling
- system / OS detection and process helpers
- hardware inspection (CPU cores/model, RAM, GPU vendor/model/VRAM, Apple Silicon)
- string manipulation and ASCII normalization
- temporary files and folders (including remote staging)
- hashing of strings, files, and folders
- configuration loading (JSON / YAML / .env / environment)
- URL checks, downloads, zipping
- logging and verbosity helpers

Usage Example
-------------
>>> import os_helper as osh
>>> _ = osh.verbosity(1)
>>> if osh.unix():
...     osh.info("running on a Unix-based OS")
>>> osh.info(osh.now_string("filename"))
>>> h = osh.hash_string("hello", size=8)

There is no command line: this package is the suite's library foundation and
every member reaches it by import. The same safe helpers are also exposed over
HTTP (``[api]``), as MCP tools (``[mcp]``) and through the Tree Radar dashboard
(``[gui]``). See the README and ``GUI.md`` for the multi-surface story.

Author
------
Warith Harchaoui, Ph.D. — https://linkedin.com/in/warith-harchaoui/
"""

from __future__ import annotations

import importlib
from typing import TYPE_CHECKING, Any

__author__ = "Warith Harchaoui, Ph.D."

__email__ = "warithmetics@deraison.ai"

__all__ = [
    # system_utils
    "console_never_refuses_a_character",
    "windows",
    "linux",
    "macos",
    "unix",
    "get_nb_workers",
    "system",
    "split_command",
    "command_line",
    "openfile",
    "getpid",
    # process_utils
    "processes_matching",
    "lower_priority",
    "try_lock",
    "file_lock",
    "which",
    "start_process",
    "stop_process",
    # http_utils
    "http_request",
    "HttpResponse",
    # notify_utils
    "notify",
    "notify_command",
    # scheduler_utils
    "schedule",
    "unschedule",
    "job_env",
    "scheduled_job_files",
    "launchd_label",
    "launchd_plist",
    "systemd_units",
    "windows_task_script",
    # hardware_utils
    "platform_name",
    "cpu_count_logical",
    "cpu_count_physical",
    "cpu_model",
    "cpu_percent",
    "ram_gb",
    "available_ram_gb",
    "disk_usage_gb",
    "gpu_vendor",
    "gpu_utilization_percent",
    "apple_chip_name",
    "apple_silicon",
    "apple_unified_memory_gb",
    "gpus",
    "hardware_info",
    # logging_utils
    "init_logging",
    "debug",
    "info",
    "warning",
    "error",
    "critical",
    "check",
    "verbosity",
    # temp_utils
    "make_temporary_directory",
    "random_name",
    "temporary_file",
    "temporary_filename",
    "temporary_folder",
    "temporary_remote_file",
    # path_utils
    "file_exists",
    "dir_exists",
    "absolute2relative_path",
    "relative2absolute_path",
    "path_without_home",
    "recursive_glob",
    "size_file",
    "checkfile",
    "copyfile",
    "copy_directory",
    "remove_directory",
    "remove_files",
    "make_directory",
    "join",
    "folder_name_ext",
    # hash_utils
    "hash_string",
    "hash_bytes",
    "hashfile",
    "hashfolder",
    # gettext_utils
    "Catalog",
    "GUI_FLAGS",
    "GUI_ENDONYMS",
    "build_mo",
    "compile_catalogs",
    "extract_call_sites",
    "extract_sources",
    "language_candidates",
    "parse_po",
    "untranslated",
    "write_po",
    # prompts_utils
    "Prompts",
    # i18n_utils
    "Locales",
    "META_SECTION",
    # config_utils
    "get_config",
    # string_utils
    "emptystring",
    "asciistring",
    # misc_utils
    "now_string",
    "format_size",
    "folder_description",
    "is_working_url",
    "unzip_folder",
    "zip_folder",
    "adaptive_chunk_size",
    "download_file",
    "sha256_file",
    "progress_bar",
    "time2str",
    "str2time",
    "get_user_ip",
    # profile_utils
    "wall_timer",
    "cpu_timer",
    "gpu_timer",
    "tic",
    "toc",
]

# Each public name, and the submodule that defines it. A name loads its
# submodule on first access (PEP 562): ``import os_helper.envelope`` or a CLI
# that only logs no longer pays for requests, yaml, dotenv and validators.
_LAZY: dict[str, str] = {
    "Catalog": "gettext_utils",
    "HttpResponse": "http_utils",
    "GUI_ENDONYMS": "gettext_utils",
    "GUI_FLAGS": "gettext_utils",
    "Locales": "i18n_utils",
    "META_SECTION": "i18n_utils",
    "Prompts": "prompts_utils",
    "absolute2relative_path": "path_utils",
    "adaptive_chunk_size": "misc_utils",
    "apple_chip_name": "hardware_utils",
    "apple_silicon": "hardware_utils",
    "apple_unified_memory_gb": "hardware_utils",
    "asciistring": "string_utils",
    "available_ram_gb": "hardware_utils",
    "build_mo": "gettext_utils",
    "check": "logging_utils",
    "checkfile": "path_utils",
    "compile_catalogs": "gettext_utils",
    "command_line": "system_utils",
    "console_never_refuses_a_character": "system_utils",
    "copy_directory": "path_utils",
    "copyfile": "path_utils",
    "cpu_count_logical": "hardware_utils",
    "cpu_count_physical": "hardware_utils",
    "cpu_model": "hardware_utils",
    "cpu_percent": "hardware_utils",
    "cpu_timer": "profile_utils",
    "critical": "logging_utils",
    "debug": "logging_utils",
    "dir_exists": "path_utils",
    "disk_usage_gb": "hardware_utils",
    "download_file": "misc_utils",
    "emptystring": "string_utils",
    "error": "logging_utils",
    "extract_call_sites": "gettext_utils",
    "extract_sources": "gettext_utils",
    "file_exists": "path_utils",
    "file_lock": "process_utils",
    "folder_description": "misc_utils",
    "folder_name_ext": "path_utils",
    "format_size": "misc_utils",
    "get_config": "config_utils",
    "get_nb_workers": "system_utils",
    "get_user_ip": "misc_utils",
    "getpid": "system_utils",
    "gpu_timer": "profile_utils",
    "gpu_utilization_percent": "hardware_utils",
    "gpu_vendor": "hardware_utils",
    "gpus": "hardware_utils",
    "hardware_info": "hardware_utils",
    "hash_bytes": "hash_utils",
    "hash_string": "hash_utils",
    "hashfile": "hash_utils",
    "hashfolder": "hash_utils",
    "http_request": "http_utils",
    "info": "logging_utils",
    "init_logging": "logging_utils",
    "is_working_url": "misc_utils",
    "job_env": "scheduler_utils",
    "join": "path_utils",
    "language_candidates": "gettext_utils",
    "launchd_label": "scheduler_utils",
    "launchd_plist": "scheduler_utils",
    "linux": "system_utils",
    "lower_priority": "process_utils",
    "macos": "system_utils",
    "make_directory": "path_utils",
    "make_temporary_directory": "temp_utils",
    "notify": "notify_utils",
    "notify_command": "notify_utils",
    "now_string": "misc_utils",
    "openfile": "system_utils",
    "parse_po": "gettext_utils",
    "path_without_home": "path_utils",
    "platform_name": "hardware_utils",
    "processes_matching": "process_utils",
    "progress_bar": "misc_utils",
    "ram_gb": "hardware_utils",
    "random_name": "temp_utils",
    "recursive_glob": "path_utils",
    "relative2absolute_path": "path_utils",
    "remove_directory": "path_utils",
    "remove_files": "path_utils",
    "schedule": "scheduler_utils",
    "scheduled_job_files": "scheduler_utils",
    "sha256_file": "misc_utils",
    "start_process": "process_utils",
    "stop_process": "process_utils",
    "size_file": "path_utils",
    "split_command": "system_utils",
    "str2time": "misc_utils",
    "system": "system_utils",
    "systemd_units": "scheduler_utils",
    "temporary_file": "temp_utils",
    "temporary_filename": "temp_utils",
    "temporary_folder": "temp_utils",
    "temporary_remote_file": "temp_utils",
    "tic": "profile_utils",
    "time2str": "misc_utils",
    "toc": "profile_utils",
    "try_lock": "process_utils",
    "unix": "system_utils",
    "unschedule": "scheduler_utils",
    "untranslated": "gettext_utils",
    "unzip_folder": "misc_utils",
    "verbosity": "logging_utils",
    "wall_timer": "profile_utils",
    "warning": "logging_utils",
    "which": "process_utils",
    "windows": "system_utils",
    "windows_task_script": "scheduler_utils",
    "write_po": "gettext_utils",
    "zip_folder": "misc_utils",
}

# The submodules ``import os_helper`` used to load eagerly, still reachable as
# attributes (``osh.misc_utils``) for code written against that.
_SUBMODULES: frozenset[str] = frozenset(
    {
        "config_utils",
        "gettext_utils",
        "hardware_utils",
        "hash_utils",
        "i18n_utils",
        "logging_utils",
        "misc_utils",
        "notify_utils",
        "path_utils",
        "process_utils",
        "profile_utils",
        "prompts_utils",
        "scheduler_utils",
        "string_utils",
        "system_utils",
        "temp_utils",
    }
)


def __getattr__(name: str) -> Any:
    """Load a public name, or an eager-era submodule, on first access.

    Parameters
    ----------
    name : str
        The attribute asked for on ``os_helper``.

    Returns
    -------
    Any
        The function, class or constant, cached in the module namespace so the
        next lookup never comes back here.

    Raises
    ------
    AttributeError
        If ``os_helper`` exports no such name.

    Examples
    --------
    >>> import os_helper as osh
    >>> osh.format_size(2048)
    '2.05 KB'
    """
    if name in _SUBMODULES:
        return importlib.import_module(f".{name}", __name__)
    module = _LAZY.get(name)
    if module is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    value = getattr(importlib.import_module(f".{module}", __name__), name)
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    """List the module's names, the not-yet-loaded ones included.

    Returns
    -------
    list of str
        Sorted names, as ``dir(os_helper)`` showed them when every import was eager.

    Examples
    --------
    >>> import os_helper as osh
    >>> "download_file" in dir(osh)
    True
    """
    return sorted(set(globals()) | set(_LAZY) | _SUBMODULES)


if TYPE_CHECKING:  # type checkers and editors see the real imports
    from .config_utils import (
        get_config,
    )
    from .gettext_utils import (
        GUI_ENDONYMS,
        GUI_FLAGS,
        Catalog,
        build_mo,
        compile_catalogs,
        extract_call_sites,
        extract_sources,
        language_candidates,
        parse_po,
        untranslated,
        write_po,
    )
    from .hardware_utils import (
        apple_chip_name,
        apple_silicon,
        apple_unified_memory_gb,
        available_ram_gb,
        cpu_count_logical,
        cpu_count_physical,
        cpu_model,
        cpu_percent,
        disk_usage_gb,
        gpu_utilization_percent,
        gpu_vendor,
        gpus,
        hardware_info,
        platform_name,
        ram_gb,
    )
    from .hash_utils import (
        hash_bytes,
        hash_string,
        hashfile,
        hashfolder,
    )
    from .http_utils import HttpResponse, http_request
    from .i18n_utils import (
        META_SECTION,
        Locales,
    )
    from .logging_utils import (
        check,
        critical,
        debug,
        error,
        info,
        init_logging,
        verbosity,
        warning,
    )
    from .misc_utils import (
        adaptive_chunk_size,
        download_file,
        folder_description,
        format_size,
        get_user_ip,
        is_working_url,
        now_string,
        progress_bar,
        sha256_file,
        str2time,
        time2str,
        unzip_folder,
        zip_folder,
    )
    from .notify_utils import notify, notify_command
    from .path_utils import (
        absolute2relative_path,
        checkfile,
        copy_directory,
        copyfile,
        dir_exists,
        file_exists,
        folder_name_ext,
        join,
        make_directory,
        path_without_home,
        recursive_glob,
        relative2absolute_path,
        remove_directory,
        remove_files,
        size_file,
    )
    from .process_utils import (
        file_lock,
        lower_priority,
        processes_matching,
        start_process,
        stop_process,
        try_lock,
        which,
    )
    from .profile_utils import (
        cpu_timer,
        gpu_timer,
        tic,
        toc,
        wall_timer,
    )
    from .prompts_utils import Prompts
    from .scheduler_utils import (
        job_env,
        launchd_label,
        launchd_plist,
        schedule,
        scheduled_job_files,
        systemd_units,
        unschedule,
        windows_task_script,
    )
    from .string_utils import (
        asciistring,
        emptystring,
    )
    from .system_utils import (
        command_line,
        console_never_refuses_a_character,
        get_nb_workers,
        getpid,
        linux,
        macos,
        openfile,
        split_command,
        system,
        unix,
        windows,
    )
    from .temp_utils import (
        make_temporary_directory,
        random_name,
        temporary_file,
        temporary_filename,
        temporary_folder,
        temporary_remote_file,
    )

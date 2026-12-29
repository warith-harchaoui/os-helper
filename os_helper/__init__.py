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
>>> osh.verbosity(1)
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

__author__ = "Warith Harchaoui, Ph.D."
__email__ = "warithmetics@deraison.ai"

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
    hash_string,
    hashfile,
    hashfolder,
)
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
from .path_utils import (
    absolute2relative_path,
    checkfile,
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
from .profile_utils import (
    cpu_timer,
    gpu_timer,
    tic,
    toc,
    wall_timer,
)
from .prompts_utils import Prompts
from .string_utils import (
    asciistring,
    emptystring,
)
from .system_utils import (
    console_never_refuses_a_character,
    get_nb_workers,
    getpid,
    linux,
    macos,
    openfile,
    system,
    unix,
    windows,
)
from .temp_utils import (
    make_temporary_directory,
    temporary_filename,
    temporary_folder,
    temporary_remote_file,
)

__all__ = [
    # system_utils
    "console_never_refuses_a_character",
    "windows",
    "linux",
    "macos",
    "unix",
    "get_nb_workers",
    "system",
    "openfile",
    "getpid",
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
    "remove_directory",
    "remove_files",
    "make_directory",
    "join",
    "folder_name_ext",
    # hash_utils
    "hash_string",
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

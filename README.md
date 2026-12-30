# OS Helper

[🇫🇷](https://github.com/warith-harchaoui/os-helper/blob/main/LISEZMOI.md) · [🇬🇧](https://github.com/warith-harchaoui/os-helper/blob/main/README.md)

[![CI](https://github.com/warith-harchaoui/os-helper/actions/workflows/ci.yml/badge.svg)](https://github.com/warith-harchaoui/os-helper/actions/workflows/ci.yml) [![License: BSD-3-Clause](https://img.shields.io/badge/License-BSD%203--Clause-blue.svg)](https://github.com/warith-harchaoui/os-helper/blob/main/LICENSE) [![Python](https://img.shields.io/badge/python-3.10%2B-blue.svg)](#) [![Local-first](https://img.shields.io/badge/privacy-local--first-2f6f5e.svg)](#the-promise)

`OS Helper` belongs to a collection of libraries called `AI Helpers` developed for building Artificial Intelligence.

[🌍 AI Helpers](https://deraison.ai/ai-helpers)

[![logo](https://raw.githubusercontent.com/warith-harchaoui/os-helper/main/assets/logo.png)](https://deraison.ai/ai-helpers)

OS Helper is a Python library that provides utility functions for working with different operating systems. It offers a set of tools to simplify common system operations, file handling, and OS-specific tasks.

## The Promise

os-helper is part of a local-first, sovereignty-minded suite. Rather than
market that, here is the honest, case-by-case reality:

1. **Guaranteed local.** os-helper is a pure local filesystem / utility
   toolbox. Nothing is uploaded, there is no telemetry, and there is no
   account. The optional Tree Radar GUI reads your disk and renders the
   treemap locally in your browser (the server binds to `127.0.0.1` only);
   your paths, sizes, and content hashes never leave the machine.

2. **Not possible to be local: the caveats.** Two helpers make outbound
   HTTP *by design*, because fetching something is their whole purpose:
   `download_file()` (it downloads a URL you hand it) and the URL-liveness
   checks (`is_working_url()` / `check_url`). `get_user_ip()` also calls a
   public echo service on purpose. These are the only network calls in the
   library, and you only trigger them by explicitly calling them. The Tree
   Radar page makes none either: its charting script (D3) ships inside the
   package and is served by the local app, so the treemap draws offline.

3. **Your decision.** Nothing here forces the cloud. `temporary_remote_file()`
   can stage to S3/GCS/SFTP, but only when *you* wire it to a remote. If you
   build network behavior on top of os-helper, that is your choice, never a
   default.

## Documentation

[💻 Documentation](https://deraison.ai/ai-helpers/docs/os-helper-doc/)

[🗺️ Landscape](https://github.com/warith-harchaoui/os-helper/blob/main/LANDSCAPE.md)

[📋 Examples](https://github.com/warith-harchaoui/os-helper/blob/main/EXAMPLES.md)

[🔐 Credentials Management](https://github.com/warith-harchaoui/os-helper/blob/main/CREDENTIALS_MANAGEMENT.md)

## Features

Everything is a thin, well-typed, well-documented wrapper: no heavy system
dependency, pure-Python across macOS / Linux / Windows.

- **OS detection**: `windows()`, `linux()`, `macos()`, `unix()`, and
  `platform_name()` (`darwin` / `linux` / `windows`).
- **Hardware inspection**: `hardware_info()` (one-call snapshot), plus its
  building blocks: `cpu_count_logical()`, `cpu_count_physical()`, `cpu_model()`,
  `ram_gb()`, `gpu_vendor()` (`apple`/`nvidia`/`amd`/`intel`/`cpu`), `gpus()`
  (name + VRAM per discrete GPU), `apple_silicon()` (the architecture, at
  once), `apple_chip_name()` / `apple_unified_memory_gb()` for Apple Silicon's
  shared memory pool. Live
  figures too: `cpu_percent()`, `available_ram_gb()`, `disk_usage_gb()`,
  `gpu_utilization_percent()` (Apple via IOKit, no `sudo`/`powermetrics`
  needed; NVIDIA via `nvidia-smi`; AMD via `rocm-smi`).
- **Process and command execution**: `system()` (shell-free `subprocess`, captured
  stdout/stderr, optional exit-code and expected-output checks), `openfile()`
  (open with the OS default app), `getpid()`, `get_nb_workers()` (scikit-learn
  `n_jobs` convention, `NB_WORKERS`-overridable). `system()` takes an argv
  list, a quoted string or a template filled through `values=`
  (`system("ffmpeg -i {src} {dst}", values={...})`). Apostrophes, quotes,
  backslashes, accents and spaces reach the program as written: no shell ever
  runs, so `|`, `$VAR` or `; rm` stay plain text. `split_command()` and
  `command_line()` split and quote a command line by the platform's own rules
  (POSIX, or the Windows C runtime's), each the inverse of the other.
- **Processes and locks**: `processes_matching()` (the cross-platform `pgrep -f`),
  `lower_priority()` (nice 10, or the below-normal class on Windows),
  `file_lock()` / `try_lock()` (one copy of a job at a time, `fcntl` or `msvcrt`),
  `start_process()` / `stop_process()` (a server or an engine left running in
  the background, its output in a log file, stopped by terminate then kill),
  `which()` (the program's path on `PATH`, or `None`). `system(cwd=...)` runs a
  command in a given folder. `system(log=False)` keeps the command out of the
  log, for a probe that runs one short command many times.
  `system(encoding="utf-8")` reads the output in the encoding the program
  writes, with a stray byte replaced by `�` and the other characters intact.
- **HTTP requests**: `http_request()` sends one request (a `json=` body, raw
  `data=`, any method) with the standard library alone and returns an
  `HttpResponse` (`status`, `body`, `headers`, `.json()`, `.ok`). A 404 comes
  back as an answer; only a missing answer raises `OSError`. It never retries:
  the caller paces its own requests.
- **Desktop notifications**: `notify()` logs a line, then shows it with
  `terminal-notifier` on macOS, `notify-send` on Linux or a PowerShell toast on
  Windows, with no AppleScript. `OS_HELPER_NOTIFY=0` keeps it to the log.
- **Scheduled jobs**: `schedule()` / `unschedule()` run a command every few minutes
  and at login with the system's own scheduler: a launchd agent, a systemd user
  timer or a Task Scheduler task. `job_env()` hands the job the installing
  shell's `PATH`.
- **Paths**: `join()`, `folder_name_ext()` (splits on the last dot only, so
  `archive.tar.gz` decomposes as `archive.tar` + `gz`, never collapsed to one
  multi-part extension, while `.bashrc` stays a bare name),
  `absolute2relative_path()`, `relative2absolute_path()`,
  `path_without_home()`, `recursive_glob()` (with `exclude=` for the folders
  it never enters, `include_hidden=True` to match `.env` or `.gitignore` too,
  `sort=True` for one order whatever the file system).
- **Files and directories**: `file_exists()`, `dir_exists()` (with emptiness
  checks), `size_file()`, `checkfile()`, `copyfile()`, `copy_directory()`
  (a whole tree, `overwrite=True` to replace), `make_directory()`,
  `remove_directory()`, `remove_files()` (best-effort batch).
- **Temporary resources**: `temporary_filename()` (context-managed, optional
  target directory), `temporary_file()` (the open file itself, ready to be a
  child process's stderr), `temporary_folder()`, `random_name()` (the clock to
  the nanosecond, the process id and random bits, hashed together; `size=32`
  gives 128 bits), `make_temporary_directory()`
  (persistent, caller-owned cleanup), `temporary_remote_file()` (stage to
  S3/GCS/SFTP/anywhere with guaranteed remote cleanup).
- **Hashing**: `hash_string()`, `hash_bytes()`, `hashfile()`, `hashfolder()`
  (BLAKE2b cut to 40 hex characters, the same digest on every machine since
  5.0.0), plus `sha256_file()` for the SHA-256 a model mirror or a checksum
  file publishes. `hash_string()` and `hash_bytes()` take `algorithm="sha256"`
  (any `hashlib` name) for a digest another system stores.
- **Configuration loading**: `get_config()` with a deterministic fallback order,
  JSON/YAML file (or folder), then `.env` files, then process environment.
  `allow_ambient_env=False` drops that last step down to the named `.env`
  files only, which is what the HTTP API does so a network caller cannot read
  the server's environment.
- **Localization**: three mechanisms, one per shape of problem.
  - **`Catalog`** — `Catalog.from_package()` reads `gettext` `.po`/`.mo` catalogues keyed on the English source string, which is what the suite's GUIs use. `Catalog.problems(used=...)` reports a source the code asks for that no catalogue carries: the check that keeps a reworded sentence from silently half-reverting to English. `compile_catalogs()` writes the `.mo` itself, so GNU `msgfmt` is never a build dependency.
  - **`Locales`** — `Locales.from_path()` reads a `locales/i18n.yaml` holding every human-readable string in one place. It resolves a key for a locale with a deterministic fallback to the declared default, fills `{placeholder}` fields safely with `render()`, and reports every missing translation or mismatched placeholder at once with `problems()` — the check a CI job asserts on. Sections are named by the caller and mean nothing here, so one loader serves whatever each package keeps in its file.
  - **`Prompts`** — `Prompts.from_path()` reads one section of the same kind of YAML file as text a *model* reads. Each language of a prompt is written on its own rather than translated, so it is keyed on meaning (`axis_prompt`), never on the English wording that prompt engineering keeps rewriting. `text()` / `render()` resolve `fr-CA` to `fr` and accept `system` / `user` fields, `bundle()` returns every prompt for one language, and `problems()` reports a language that drops a `{field}` the code fills.

  The `.po` tooling behind `Catalog` is public too: `parse_po()`, `write_po()`, `untranslated()`, `build_mo()`, `extract_sources()` / `extract_call_sites()` (every English string the markup or the Python source asks for) and `language_candidates()`.
- **Strings**: `emptystring()` (None / empty / whitespace), `asciistring()`
  (accent-folding, filesystem-safe slugs).
- **Downloads and networking**: `download_file()` (streaming with flat
  memory and an adaptive block size, resumable through a `.part` sidecar and
  HTTP `Range`, retried with jittered backoff, renamed into place only once complete,
  optionally `sha256`-verified, skipped when the file is already there,
  progress bar; returns `{path, content_type, bytes, sha256, resumed}`),
  `adaptive_chunk_size()` (the read-block rule it uses),
  `progress_bar()` (shared byte-scaled `tqdm` factory, auto-quiet off-TTY),
  `is_working_url()`, `get_user_ip()`. A download retries only after a transient
  failure (a timeout, a dropped connection, a body shorter than announced, a
  408/425/429/5xx), waiting a random time no shorter than the server's
  `Retry-After`. A 404 fails at once. Each request names itself with an honest
  `User-Agent`.
- **Folder reporting and archiving**: `folder_description()` (size map,
  Bootstrap `index.html` plus `description.json`; hidden files and hidden
  directories such as `.git/` stay out unless `skip_hidden=False`), `zip_folder()` and its inverse `unzip_folder()`
  (refuses members that would escape the destination, idempotent on a
  populated folder).
- **Command lines**: `os_helper.envelope`, imported by name since it needs
  `click`, gives a brick's CLI the suite's output contract. Its `Group` wraps
  every JSON result in `{ok, data, error}` (`emit()`, `fail()`), prints an
  outside failure as one line on stderr with exit 1. A real bug keeps its
  traceback. Ctrl-C exits 130.
- **Durations and timestamps**: `now_string()`, `format_size()`, `time2str()`,
  `str2time()`.
- **Timing and profiling**: `wall_timer()`, `cpu_timer()`, `gpu_timer()` (CUDA
  events / Apple-Silicon MPS, lazy `torch`), and MATLAB-style `tic()` / `toc()`.
- **Logging surface**: `init_logging()` (colored console + file, named-logger
  and live-stream modes), `verbosity()` (integer level get/set), and
  `debug()` / `info()` / `warning()` / `error()` / `critical()` / `check()`.
- **Multiple surfaces, one codebase**: importable library, an HTTP API (`os-helper-api`, via `[api]`), MCP tools (`os-helper-mcp`, via `[mcp]`) and the Tree Radar GUI (`os-helper-gui`, via `[gui]`).

  The API and MCP surfaces expose only the safe, side-effect-free subset — hardware info, hashing, ASCII, formatting, URL check, config loading — with no filesystem mutation.

  There is deliberately **no command line**: os-helper is the suite's foundation, and every one of the sixteen other members reaches it by `import os_helper as osh`.

## How it works

![How os-helper works: the same call, whatever machine it lands on](https://raw.githubusercontent.com/warith-harchaoui/os-helper/main/assets/diagrams/how-it-works.png)

## Installation

**Prerequisites**: **Python 3.10 or later** and **git**, cross-platform (os-helper needs no heavy system dependency):

- 🍎 **macOS** ([Homebrew](https://brew.sh)): `brew install python git`
- 🐧 **Ubuntu/Debian**: `sudo apt update && sudo apt install -y python3 python3-pip git`
- 🪟 **Windows** (PowerShell): `winget install Python.Python.3.12 Git.Git`

We recommend using Python environments. Check this link if you're unfamiliar with setting one up: [🥸 Tech tips](https://deraison.ai/4ml/#install).

### From PyPI (recommended)

```bash
pip install os-helper
```

### From source (no PyPI)

```bash
git clone https://github.com/warith-harchaoui/os-helper.git
cd os-helper

pip install -e .
```

## Quick start

Below are examples demonstrating how to use various features of the `os_helper` library. Make sure to import the library as `osh` before starting.

```python
import logging

import os_helper as osh

log = logging.getLogger(__name__)
```

1. Set Verbosity and Check Operating System

```python
# Attach a console handler first: verbosity() only sets the *level*, so
# without init_logging() the info() calls below are filtered out silently.
osh.init_logging()

# INFO shows the lines below; 2 (DEBUG) applies to the root logger, so it
# also shows every library's debug output, urllib3 included
osh.verbosity(1)

# Check if the system is Unix-based (Linux or macOS)
if osh.unix():
    log.info("You are running on a Unix-based system.")
else:
    log.info("You are not running on a Unix-based system.")
```

2. Timestamp and File Existence Check
```python
# Generate a formatted timestamp for logging
timestamp = osh.now_string("log")
log.info(f"Current timestamp (log format): {timestamp}")

# Check if a file exists and is not empty
test_file = "example.txt"
with open(test_file, "w") as handle:
    handle.write("hello")
if osh.file_exists(test_file, check_empty=True):
    log.info(f"File {test_file} exists and is not empty.")
else:
    log.error(f"File {test_file} does not exist or is empty.")
```

3. Directory Creation and File Search
```python
# Create a directory
test_dir = "test_directory"
osh.make_directory(test_dir)
log.info(f"Directory {test_dir} created.")

# Perform recursive search for '.txt' files in the directory
matching_files = osh.recursive_glob(test_dir, "*.txt")
log.info(f"Matching files: {matching_files}")
```

4. Copy and Remove Files
```python
# Copy a file from source to destination (the source has to exist first)
source_file = "source.txt"
with open(source_file, "w") as handle:
    handle.write("some content worth backing up")

destination_file = "backup_source.txt"
osh.copyfile(source_file, destination_file)
log.info(f"File {source_file} copied to {destination_file}")

# Remove the copied file (each removal is logged at INFO level)
osh.remove_files([destination_file])
```

5. Decompose a Path and Temporary File Creation
```python
# Decompose a file path into folder, basename, and extension
folder, basename, ext = osh.folder_name_ext("/path/to/myfile.tar.gz")
log.info(f"Folder: {folder}, Basename: {basename}, Extension: {ext}")

# Create and write to a temporary file
with osh.temporary_filename(suffix=".log") as temp_log:
    log.info(f"Temporary file created at: {temp_log}")
    with open(temp_log, "w") as log_file:
        log_file.write("This is a temporary log entry.")
```

6. Running System Commands
```python
# Execute a system command and capture its output
cmd_output = osh.system("echo 'Hello, World!'")
log.info(f"Command output: {cmd_output['out']}")
```

7. Hashing Files and Strings
```python
# Hash the contents of a file (the one written in step 2)
file_hash = osh.hashfile(test_file)
log.info(f"Hash of {test_file}: {file_hash}")

# Hash a string with a specific length
hashed_string = osh.hash_string("MyTestString", size=8)
log.info(f"Hashed string: {hashed_string}")
```

8. ASCII String Conversion and Process ID
```python
# Convert a string into a safe ASCII format
# Lowercases, strips accents, turns each run of other characters into one
# replacement and trims it from the ends: "cafe_con_leche"
safe_string = osh.asciistring("Café-Con-Leche!", replacement_char="_")
log.info(f"Safe ASCII string: {safe_string}")

# Get the current process ID
pid = osh.getpid()
log.info(f"Current Process ID: {pid}")
```

9. Check URL Validity and Zip Folder
```python
# Check if a URL is valid and reachable
url = "https://www.example.com"
if osh.is_working_url(url):
    log.info(f"The URL {url} is valid and reachable.")
else:
    log.error(f"The URL {url} is not reachable.")

# Zip a folder (reusing the one created in step 3)
folder_to_zip = test_dir
zip_output = "test_directory_backup.zip"
osh.zip_folder(folder_to_zip, zip_output)
log.info(f"Folder {folder_to_zip} zipped into {zip_output}")
```

## Multi-surface exposure

`os-helper` is a library first. The same safe operations are also reachable
over HTTP, as MCP tools, and through the Tree Radar GUI:

```python
# Python library — the way every other suite member uses it
import os_helper as osh
```

There is **no command line**, on purpose: a shell wrapper around
`path exists` or `str ascii` duplicated the shell's own vocabulary without
adding anything, and the sixteen suite packages that `import os_helper` never
called it.

### HTTP API + MCP

The library's safe, side-effect-free operations (hardware info, hashing,
ASCII normalization, size/time formatting, URL reachability, config loading;
deliberately no filesystem-mutation endpoint) are also reachable over HTTP,
and as MCP tools for any MCP-aware agent host:

```bash
pip install "os-helper[api]"
os-helper-api                    # -> http://127.0.0.1:8010 (docs at /docs)
curl http://127.0.0.1:8010/hardware
OS_HELPER_PORT=9000 os-helper-api  # or --host / --port; os-helper-api --help lists both

pip install "os-helper[mcp]"
os-helper-mcp                    # same app + an /mcp endpoint (fastapi-mcp)
```

### Optional Tree Radar GUI

A first, real slice of the [GUI.md](https://github.com/warith-harchaoui/os-helper/blob/main/GUI.md)
plan ships as an **optional** surface: **Tree Radar**, a local disk-usage
**treemap** dashboard. Each rectangle is a file or folder (area = size),
colored by **age**, **hash-dedupe** status, or **type family**. It reads
your disk and renders it in your browser; nothing is uploaded.

The GUI's web stack lives behind the `[gui]` extra so the core
`import os_helper` stays lean (no FastAPI in the default install):

```bash
pip install "os-helper[gui]"

# Launch the local dashboard (loopback only), then open http://127.0.0.1:8017/gui
os-helper-gui --root ~/Downloads
```

The page speaks **French and English**. `?lang=fr` / `?lang=en` picks one, a
flag in the header toggles between them, and a code no catalogue carries falls
back to the default rather than failing. The English is the source, written in
the markup itself; the French lives in
[`os_helper/locales/fr/LC_MESSAGES/os_helper.po`](https://github.com/warith-harchaoui/os-helper/blob/main/os_helper/locales/fr/LC_MESSAGES/os_helper.po),
a standard `gettext` catalogue read through `os_helper.Catalog` — the same
loader the rest of the suite uses, so a translator works in the format every
translation tool already speaks:

```bash
open http://127.0.0.1:8017/gui?lang=en
```

The remaining GUI milestones (Dedupe Lens actions, Config Explorer) stay
described in [GUI.md](https://github.com/warith-harchaoui/os-helper/blob/main/GUI.md).

### Use it as an agent skill

`skills/os-helper/` packages os-helper as a **Claude Skill** *and* an **OpenCode
skill**, so an agent can reach for it on your behalf. See
[`skills/README.md`](https://github.com/warith-harchaoui/os-helper/blob/main/skills/README.md) to install it (symlink into
`~/.claude/skills/` and `~/.opencode/skills/`), and
[`TRIGGERS.md`](https://github.com/warith-harchaoui/os-helper/blob/main/TRIGGERS.md) for the exhaustive trigger catalogue —
`scripts/check_triggers.py` keeps the skill's description in sync with it, and
the test suite fails if a capability stops being named.

## Author

 - [Warith HARCHAOUI](https://linkedin.com/in/warith-harchaoui)

## Acknowledgements

Special thanks to [Mohamed Chelali](https://mchelali.github.io) and [Bachir Zerroug](https://www.linkedin.com/in/bachirzerroug) for fruitful discussions.

## License

This project is licensed under the BSD-3-Clause License; see the [LICENSE](https://github.com/warith-harchaoui/os-helper/blob/main/LICENSE) file for details.

The Tree Radar bundles [D3](https://d3js.org) v7.9.0 (`os_helper/static/d3.v7.min.js`), © 2010-2023 Mike Bostock, under the ISC license reproduced in [`os_helper/static/d3.LICENSE`](https://github.com/warith-harchaoui/os-helper/blob/main/os_helper/static/d3.LICENSE).

# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [5.2.0] - 2026-12-30

### Added

- **`recursive_glob(include_hidden=True)`** matches names that start with a dot, such as `.env` or `.gitignore`, which glob leaves out by default. **`recursive_glob(sort=True)`** returns the paths sorted, in one order whatever the file system.
- **`random_name(size=32)`** sets the length of the hashed part in hex characters. The default stays 16, which is 64 bits. A caller whose name promises 128 bits passes 32.
- **`system(encoding="utf-8")`** decodes the output in the encoding the program writes. Only the bytes that encoding cannot read become U+FFFD.

### Fixed

- **On Windows, one stray byte no longer garbles a whole output.** `system()` used to read all of a child's output in the ANSI code page as soon as one byte was not UTF-8. A listing of UTF-8 file names with one escaped byte came back garbled from start to end. Each line that is not UTF-8 now falls back on its own.
- **`join()` is typed for the list it accepts.** `join(["a", "b"])` worked, but its type hints declared `*args: str`, so mypy rejected each call that passed a list.

## [5.1.1] - 2026-12-30

### Fixed

- **`asciistring()` drops accents instead of replacing them.** Unicode decomposition splits `è` into `e` followed by a combining grave accent. The accent then became the replacement character, so `asciistring("Café crème")` returned `cafe-cre-me`. It now returns `cafe-creme`.
- **The checks still raise under `python -O`.** `system(check_exitcode=True)`, `checkfile()`, `copyfile()`, `make_directory()`, `folder_name_ext(checkpath=True)`, `folder_description()`, `zip_folder()`, `unzip_folder()` and `get_user_ip()` checked with `assert`, which `python -O` removes. Under `-O` a failed command passed. `unzip_folder()` on a missing archive created an empty folder. Each check now raises `AssertionError` explicitly, the same type as before.
- **`get_config(allow_ambient_env=False)` counts a key without a value as missing.** A bare `HOST` line in a `.env` file returned `{"host": None}`, a configuration that looked complete. The ambient path never sets such a key, so both paths now list it among the missing keys.

### Changed

- **mypy checks `os_helper` in the pre-push gate and in CI**, with Python 3.10 as its target, the floor of `requires-python`. Its first run found the bug above.

## [5.1.0] - 2026-12-30

### Added

- **`temporary_file()`** yields the temporary file already open, where `temporary_filename()` yields only a name. The file gets a random name and is created exclusively with owner-only rights. A caller hands it straight to a child process as `stdout` or `stderr`.
- **`random_name(prefix, suffix)`** hashes the clock to the nanosecond, the process id and 128 random bits. `temporary_filename()` and `temporary_folder()` now draw their names from it. Their previous names hashed the time to the second only.
- **`recursive_glob(root, pattern, exclude=...)`** never enters a folder whose name matches one of the given names or patterns (`".*"`, `"node_modules"`). One name or a list.
- **`apple_silicon()`** answers from the processor architecture and reads the kernel's Rosetta flag when Python runs translated. `apple_chip_name()` asks `system_profiler`, which takes about half a second.
- **`system(log=False)`** runs the command without writing it to the log. A probe that runs one short command many times keeps the log readable. Warnings about shell syntax still appear.

### Fixed

- **`processes_matching()` skips a process it is refused.** psutil 7.2 on macOS lets a bare `PermissionError` out of `sysctl` for some processes, instead of `AccessDenied`. The search used to stop on it; that process is now left out like any other it cannot read.
- **`make_directory()` logs only a real creation.** An existing folder is the silent success its docstring promises; it used to log "Directory created" on every call.
- **`system()` reads a Windows child's output right.** A Python child on Windows writes to a pipe in the ANSI code page, so `là` came back as `l�`; output that is not UTF-8 is now read in that code page, and `\r\n` comes back as `\n`. UTF-8 output stays UTF-8.
- **`system()` names the fix for an overlong Windows command line.** Past 32,766 characters CreateProcess fails with WinError 206, which read as "program not found"; the call now raises a `ValueError` that gives the length and says to pass the text through `stdin=` or a file.
- **`import os_helper.envelope` without click says what to install.** os-helper never installs click; a bare install now gets one line naming `pip install click` instead of a `ModuleNotFoundError` from deep inside.

## [5.0.0] - 2026-12-29

### Changed (breaking)

- **One hash engine on every machine.** `hash_string()`, `hashfile()` and `hashfolder()` used RIPEMD-160 where OpenSSL offered it and BLAKE2b elsewhere, so one text had two digests depending on the machine, against the "stable cross-platform" the README promised. They now always use BLAKE2b cut to 20 bytes, built into every CPython. A digest computed by 4.x on a machine with RIPEMD-160 changes: `hash_string("hello")` was `108f07b8…` and is now `b5531c70…`. Caches keyed on these digests are rebuilt once.

### Added

- **`hash_string(algorithm=...)` and `hash_bytes()`** give a digest by its `hashlib` name (`"sha256"`, `"sha1"`, `"md5"`…), for a fingerprint another system stores or publishes. `hash_bytes()` hashes raw bytes, `hash_string()` hashes text as UTF-8. A SHAKE function is refused: its digest has no length of its own.
- **`http_request()`** sends one HTTP request with the standard library alone and returns an `HttpResponse` (`status`, `body`, `headers`, `url`, `.ok`, `.text`, `.json()`, `.raise_for_status()`). An error status is returned as an answer; only a missing answer (refused connection, timeout, unknown host) raises `OSError`. It sends `User-Agent: os-helper/<version>` and opens only `http://` or `https://`. It makes one attempt: pacing belongs to the caller.
- **`start_process()` and `stop_process()`** run a server or an engine in the background, its stdout and stderr appended to a log file (the null device without one). They stop it with terminate, then kill after a grace period.
- **`which()`** gives a program's path on `PATH`, or `None`.
- **`copy_directory()`** copies a whole tree. An existing destination is an error unless `overwrite=True`, which replaces it; a destination inside the source is refused.
- **`system(cwd=...)`** runs the command in a given folder.

### Fixed

- `test_no_personal_paths` flagged the hostile arguments of the `system()` quoting tests (a home shortcut, a Windows profile folder) as personal paths. They are strings under test, now listed as an exception with that reason.

### Added

- **`notify()`** shows a desktop notification on macOS, Linux and Windows, with no AppleScript. It uses `terminal-notifier`, `notify-send` or a PowerShell toast, and writes the same text as one log line first. The text goes as arguments or environment variables, never pasted into a script. Without a notifier the log line stands alone. `OS_HELPER_NOTIFY=0` keeps it to the log. `notify_command()` returns the argv without running it.
- **`schedule()` and `unschedule()`** run a command every few minutes and at login with the system's own scheduler: a launchd agent on macOS, a systemd user timer on Linux, a Task Scheduler task on Windows. The renderers (`launchd_plist`, `systemd_units`, `windows_task_script`), `scheduled_job_files` and `job_env` are public, so a caller tests what each system gets without installing anything.
- **`processes_matching()`, `lower_priority()`, `file_lock()` and `try_lock()`.** The first is the `pgrep -f` of every system, through psutil. The second sets nice 10, or the below-normal class on Windows. The last two keep one copy of a job at a time, with `fcntl` on POSIX and `msvcrt` on Windows; the end of the process releases the lock, a killed one included.

### Changed

- **`system()` takes an argv list as well as a string.** A list reaches the program untouched. On Windows the string form strips one pair of quotes per token, so a `schtasks /TR` path holding a space lost the quotes it needs. The new `env=` sets the child's environment and `timeout=` kills a child that runs too long. The result also carries the exit status under `"code"`.
- **`system()` delivers each argument byte for byte.** Apostrophes, quotes, backslashes, accents, spaces, tabs and line breaks reach the program as written, whether the command is an argv list, a quoted string or a template. With `values=`, the `{name}` placeholders are filled after the split, so `system("ffmpeg -i {src} {dst}", values={...})` never breaks on `l'été.mp4`. On Windows a string follows the C runtime's own splitting rules, the inverse of `subprocess.list2cmdline`. `split_command()` and `command_line()` are public; each undoes the other on both platforms.
- **`system()` refuses what it cannot run faithfully.** An unclosed quote, a NUL byte, an empty command or a `None` argument raises an error that says what to write instead. A string holding `|`, `>`, `$VAR`, `*` or `~/` logs a warning, because no shell runs to interpret it.
- **`system(stdin=...)`** feeds text or bytes to the child. Without it the child reads an empty input, so a program waiting for a keypress no longer hangs the caller.

## [4.4.0] - 2026-12-29

### Added

- **`os_helper.envelope`** gives a click command line the suite's output contract. `Group` wraps every JSON result in `{ok, data, error}` (`emit()`, `fail()`). An outside failure (`OSError`, `ValueError`, `ImportError`, `RuntimeError`) prints one line on stderr with exit 1, a real bug keeps its traceback, Ctrl-C exits 130. Eleven bricks each held a copy that had drifted. The module needs `click` and is imported by name, so `import os_helper` stays free of it.
- **`Group.command_path(args)`** names the sub-command the arguments reach (`"browser plan"`), skipping each option with its value. `json_by_default` and `exit_codes_on_failure` key on that path, so a nested command keeps its own mode and an option value equal to a command name changes nothing.
- **`import os_helper` loads a name on first use** (PEP 562). `import os_helper.envelope` took 0.26 s for requests, yaml, dotenv and validators it never calls; it now takes 0.03 s. Every public name, `__all__` and `osh.misc_utils` stay where they were.
- **`sha256_file()`** is public. sftp-helper, video-helper and vocal-helper each kept their own streamed SHA-256.
- **`adaptive_chunk_size()`** is public, for bucket-helper's read blocks.
- **`folder_description(skip_hidden=True)`** leaves hidden directories out too: it walked into `.git/` while skipping dotfiles, against its own docstring. With `skip_hidden=False`, the walk lists hidden entries as well.

### Changed

- **`download_file` retries only what a retry can fix.** A timeout, a dropped connection, a body shorter than announced and a 408/425/429/5xx are retried. A 404 or a 403 fails at once, where it was asked four times. The wait is full jitter, `uniform(0, min(300, 5 * 2**attempt))` seconds, never below the server's `Retry-After`; it was a fixed 1, 2, 4 s.
- **`download_file` never finalizes a short body.** A connection closed early could end the transfer without an error. The truncated file was then renamed into place. The bytes are now compared with the announced size, then resumed.
- **`download_file` restarts on a 416.** A sidecar asking for bytes past the end got the same refusal at each retry. The sidecar is now dropped. The download starts from zero.
- **`download_file` sends `User-Agent: os-helper/<version>`.** Its dead-URL check raises `AssertionError` explicitly, so `python -O` no longer strips it.
- **Dependencies keep a floor only.** No requirement has an upper bound any more (`os-helper>=4.3.0` instead of `os-helper>=4.3.0,<5`). A cap published on PyPI stays frozen there, so each major of a sibling forced a release of this package before the two would install together.

### Fixed

- **`folder_name_ext(".hidden")` returns the name `.hidden` with no extension.** It gave an empty name with the extension `hidden`.

## [4.3.0] - 2026-12-26

### Added

- **`Catalog.render_page(template, js_strings, lang)`** renders one of the suite's single-page GUIs: translated `{{_("…")}}` sites, escaped for attributes, the language toggle, the script strings as JSON. Six bricks each held a copy of the same `render_gui` body; each now keeps only its own placeholders, through `extra=` or `js_invariants=`. `GUI_FLAGS` and `GUI_ENDONYMS` hold the toggle's flag and accessible name.
- **`console_never_refuses_a_character()`** prints `?` for a character a Windows code page cannot encode, instead of crashing a redirected `--help`. Fifteen bricks each held their own copy.

### Changed

- **`get_config` names what is missing.** The failure lists the missing keys, their environment-variable names and every source tried with its outcome (file not found, incomplete, `.env` read or absent), never a value. The `Missing required keys` prefix stays.
- **`os-helper-mcp` without its extra** prints one line saying what to install (exit code 1) instead of a traceback; a library import still raises `ImportError`.
- The README quick start runs as written: it creates the files it reads, logs through `logging.getLogger(__name__)` and sets verbosity 1. A test executes it in English and in French.

### Fixed

- **`temporary_filename` and `temporary_folder` no longer log "Failed to create"** when the caller's own block raises: video-helper's quick start died on a missing destination folder while the log blamed the temporary file twice.

## [4.2.3] - 2026-12-07

### Fixed

- **`is_working_url` follows redirects.** It sent a HEAD that stopped at the first 3xx, so a GitHub release asset (302 to its storage host) looked dead and `download_file` refused a download that works. Redirects are now followed, within requests' limit of 30; a loop still yields False.

## [4.2.2] - 2026-11-23

### Changed

- os-helper's own modules log through `logging.getLogger(__name__)` (`os_helper.config_utils`, `os_helper.hardware_utils`, …). They are children of `os_helper`, so a level or filter set on `os_helper` still applies. Docstring types use the modern syntax (`list[str]`, `str | None`).
- CODING.md and CONTRIBUTING.md state the logging rule (a module logger, configuration only in the entry point) and the modern typing syntax (`list[dict]`, `str | None`).

## [4.2.1] - 2026-11-15

### Changed

- **No upper bound on Python any more.** The previous release raised the cap
  from `<3.14` to `<3.16`, which would only have moved the same wall: every
  newer Python would again be refused at install time. `requires-python` is
  now `>=3.10`, with no ceiling. Badges and prerequisites say "3.10 or later";
  the classifiers list the versions actually tested.

## [4.2.0] - 2026-11-15

### Changed

- **Python 3.14 and 3.15 accepted.** `requires-python` was capped at `<3.14`
  with no recorded reason; it is now `>=3.10,<3.16`, and the full test suite
  passes on Python 3.15.0. Badges, prerequisites and classifiers follow.

## [4.1.2] - 2026-11-05

### Fixed

- **`os-helper-api --help` and `os-helper-mcp --help` started a server.** Both
  launchers read their bind from `OS_HELPER_HOST` / `OS_HELPER_PORT` and
  ignored their arguments, so asking for help served on port 8010 and never
  returned. They are now click commands: `--help` (and `-h`) prints the usage,
  `--host` / `--port` set the bind, and the environment variables and defaults
  (`127.0.0.1:8010`) work as before. click joins the `[api]` extra (and so
  `[mcp]`), never the core dependencies. A test runs every console script with
  `--help` under a timeout.
- **The trigger catalogue had two diverging copies.** `TRIGGERS.md` and
  `skills/os-helper/references/triggers.md` are now one file written twice,
  and `scripts/check_triggers.py` fails when they drift.

## [4.1.1] - 2026-11-05

### Fixed

- **The Tree Radar did not draw offline.** The page loaded `d3@7` from
  jsDelivr, against the local-first promise. D3 v7.9.0 now ships inside the
  package (`os_helper/static/d3.v7.min.js`, with its ISC license in
  `d3.LICENSE`), the app serves it at `GET /static/d3.v7.min.js`, and the page
  references nothing outside the app.
- **`gettext_utils.__all__` omitted `extract_call_sites`**, which `os_helper`
  re-exports, so `from os_helper.gettext_utils import *` did not bring it.

## [4.1.0] - 2026-11-04

### Added

- **`unzip_folder`, the missing inverse of `zip_folder`.**
  `zip_folder` had no counterpart, so every caller unpacked by hand with
  `zipfile.extractall` — vocal-helper did it for a weight bundle of nearly a
  gigabyte fetched over the network. `extractall` honours a member named
  `../elsewhere` or an absolute path, so an archive from somewhere else can
  write wherever the process can.

  `unzip_folder(zip_file_path, folder_path="", *, overwrite=False)` checks
  every member **before** the first write and raises **`ValueError`** on one
  that would land outside the destination, or on a symlink member (a second
  way out of the folder): a refused archive leaves nothing behind. The
  destination defaults to the archive path without its `.zip` suffix and is
  returned. A destination that is already populated is returned untouched,
  which makes the call idempotent for a download-once-then-reuse cache;
  `overwrite=True` extracts over it. A missing archive raises
  `AssertionError`, like the other `file_exists` guards in the package.

### Changed

- **The two dependency declarations are now compared by a test.**
  `requirements.txt` and `pyproject.toml` both list the runtime
  dependencies, and nothing checked that they agreed. A test now fails when
  one carries a requirement, specifier included, that the other does not.

## [4.0.0] - 2026-10-31

### Added

- **`hashfile` can now fingerprint the path and the content together.**
  `hashfolder` has taken three independent flags (`hash_content`, `hash_path`,
  `date`) for as long as it has existed; `hashfile` took only `hash_content`,
  with the path as its `else` branch. So "this file, at this path" was the one
  question its sibling could put and it could not — and it is not a contrived
  one: two copies of the same bytes under different names share a content
  digest, two different files at the same name share a path digest, and a
  cache keyed on a file that may legitimately appear at more than one path
  needs both halves.

  `hashfile(path, hash_content=True, hash_path=True)` now answers it, in the
  same flag order as `hashfolder`, so the two siblings finally ask the same
  questions. Asking for none of the three raises **`ValueError`** rather than
  returning the engine's empty digest, which is what `hashfolder` already did.

  **Not breaking.** `hash_path` defaults to `None`, meaning "the path is
  hashed exactly when the content is not" — the behaviour of the two older
  spellings — so every digest produced before this parameter existed is
  unchanged, including `hashfile(p, hash_content=False)`.

### Changed

- **`hashfile` no longer answers a digest for a file it did not read.**
  `hash_content=True` on a path that is not there used to fall through to
  hashing the *path string*, so `hashfile("/gone-aaa")` and
  `hashfile("/gone-bbb")` returned two different, perfectly valid-looking
  40-hex-char values. The one job you take a file's fingerprint for — noticing
  the file is missing — was therefore the one job this function could not do,
  and nothing in its docstring said so: it promised "a hash for a file's
  content" and quietly delivered a hash of its name.

  The `else` branch was conflating two situations. `hash_content=False` is a
  caller *deliberately* asking for a path digest, which is legitimate and is
  what the option is for. `hash_content=True` on a missing file is a caller
  asking for content and silently getting something else. The first keeps
  working unchanged; the second now raises **`FileNotFoundError`**. No
  `missing_ok=True` was added for it, because that would have been an exact
  synonym for the `hash_content=False` that already exists. (The `hash_path`
  flag under **Added** above is a different matter: it adds a combination that
  was unreachable, not a second spelling of one that already worked.)

  **Breaking.** Code that relied on getting *a* digest for a path that may not
  exist must ask for the path digest explicitly with `hash_content=False`, or
  catch the exception. Every digest this function ever produced for a file that
  *did* exist is byte-for-byte unchanged (`tests/test_hash_utils.py::
  test_digests_of_readable_targets_did_not_move` pins both working branches to
  their definitions), so persisted content hashes stay valid.

- **A directory handed to `hashfile` is now refused**, with
  `IsADirectoryError`. This was the same defect in disguise: `file_exists` is
  `os.path.isfile`, so a folder took the missing-file branch and came back with
  a path digest even though nothing was missing at all.

- **`hashfolder` no longer returns the digest of the empty string for a folder
  it could not walk.** The miss was worse than `hashfile`'s, because there was
  no `else` at all: with `hash_content=True` and no such directory, nothing was
  ever fed to the engine, so the function returned
  `9c1185a5c5e9fc54612808977ee8f548b2258d31` — RIPEMD-160 of nothing. That same
  constant also came back for an *empty existing* folder, for a **file** passed
  in by mistake, and for `hashfolder(p, hash_content=False, hash_path=False)`.
  Four different situations collapsing onto one plausible answer is why "have
  these two folders diverged" replied "no" when neither of them existed.

  Now: **`FileNotFoundError`** for a missing directory, **`NotADirectoryError`**
  for a file, and **`ValueError`** when `hash_content`, `hash_path` and `date`
  are all False — a request for the fingerprint of nothing. An empty folder that
  really exists keeps its constant digest: that one is a measurement.

- **`date=True` now folds in the target's own modification time, not the
  clock.** Both functions called `now_string("log")`, which is *now* to the
  second. Measured on an untouched file, two calls 1.2 s apart returned
  `42e2cdfc…` and `86e464df…`: a digest meant to change when the file changes
  changed on every call, which makes it useless as the cache key the option
  plainly exists for. It also flatly contradicted the docstring, which
  advertised "a hash for a file's content **and/or its last modification
  date**", while the parameter line underneath said "the current date" — the
  two halves of the same docstring describing different functions.

  `date=True` now hashes `os.stat(path).st_mtime_ns`, as integer nanoseconds:
  exact, with no float formatting to argue about, and it moves only when the
  file does. For `hashfolder` it is the *directory's* mtime, which tracks
  entries appearing and disappearing rather than edits made inside a file it
  holds — that is what `hash_content=True` is for, and the docstring now says
  so. A `date=True` digest also requires the target to exist, since there is no
  mtime without one.

  **Breaking** for anyone who stored a `date=True` digest, though such a digest
  never matched itself twice.

### Added

- **Eight tests over the two defect classes**, each proved by restoring the old
  behaviour and watching it go red — together, then one sabotage per guard so
  each test is pinned to the defect it names:
  - `test_hashfile_refuses_to_fingerprint_what_it_cannot_read`,
    `test_hashfolder_refuses_to_fingerprint_what_it_cannot_walk` — the missing
    target, the wrong node type, the digest of nothing, and the path-only
    escape hatch still working.
  - `test_missing_target_raises_oserror_so_tree_walkers_keep_their_guard` —
    the choice of exception *family* is load-bearing, not cosmetic. See below.
  - `test_hashfile_date_follows_the_file_mtime_not_the_clock`,
    `test_hashfolder_date_follows_the_folder_mtime_not_the_clock` — `os.utime`
    moves the mtime by nineteen years with the content untouched, so the digest
    must move and must come back when the mtime comes back. All three calls land
    inside one wall-clock second, which is exactly what makes the old
    second-granularity `now_string` fail here instead of passing by luck.
  - `test_date_digests_are_stable_across_a_real_clock_tick` — the complement:
    the `os.utime` tests pin the digest *to* the mtime, this one pins it
    *against* the clock, and its `time.sleep(1.1)` is load-bearing. Without the
    sleep both calls can land in the same second and the test would go green on
    the broken implementation.
  - `test_digests_of_readable_targets_did_not_move` — the release changed the
    error paths only.
  - `tests/test_gui.py::test_dedupe_skips_a_file_that_vanished_mid_walk` — the
    internal caller, see below.

### Notes

- **`os_helper.gui._dedupe_groups` is the only caller of `hashfile` inside this
  package**, and it needed no change: it already wraps the call in
  `except OSError`, so a file that disappears between `_scan_tree` collecting
  the path and the hash reading it is skipped with a warning rather than taking
  the whole dedupe pass down. That is why a missing target is signalled with
  `FileNotFoundError` rather than the `AssertionError` that `check` /
  `checkfile` raise elsewhere in the repo — an `AssertionError` would walk
  straight through that guard. `FileNotFoundError` is also already the repo's
  own idiom for a path that is not there (`relative2absolute_path`,
  `i18n_utils`, `temp_utils`). `hashfolder` and `hashfile` are not exposed by
  the HTTP API or the MCP server (only `hash_string` is), so no surface
  contract moved.

### Documentation
- **The two examples files called `date=True` "the current date"**, which is
  what the code did and not what it should have done. Both now name the
  folder's last modification time, and both gained the refusal of a missing
  folder as a runnable fence (executed, like every other snippet there).
- **`skills/os-helper/SKILL.md` gained the new contract.** It is the
  agent-facing document, so it is the costly one to leave stale: an agent that
  believes `hashfile` always returns a digest writes code that never notices a
  missing file. It now states the raise, points at `hash_content=False` for a
  path digest, and says `date=True` is the target's own `st_mtime_ns`.
- **The six spine documents now carry the suite's shared structure**
  (`CODING.md` 16-18). `README.md` / `LISEZMOI.md` rename `Usage` to the spine's
  `Quick start` / `Prise en main rapide`; `LANDSCAPE.md` / `PAYSAGE.md` gain the
  `Sources and as-of date` / `Sources et date de relevé` section the rule asks
  for — the one section where an unsourced claim is a claim about somebody
  else's software; `EXAMPLES.md` / `EXEMPLES.md` rename `Setup and
  Configuration` to `Setup` / `Mise en place`, number their twelve example
  sections, and gain the `Command line` / `Ligne de commande` section. That last
  one documents the truth rather than resurrecting anything: there is no
  `os-helper` command, only the three surface launchers, and the section shows
  the real `os-helper-gui --help` output and the `--port 99999` refusal.

### Fixed
- **Five documented claims that the code contradicts.** Every Python snippet in
  both examples files was executed; 37 of the 39 run standalone (the two that
  do not are a download from a deliberately fake URL and `openfile`, which
  hands a PDF to the OS viewer). The casualties:
  - `copyfile` was documented as "creating any missing destination directories
    along the way". It does not: it mirrors `cp`, and the snippet's
    `copyfile("example.txt", "backups/example.txt")` raised `FileNotFoundError`
    on a clean checkout.
  - `join("configs", "prod", "app.yaml")` was shown returning
    `'configs/prod/app.yaml'`. It absolutizes, so the output is always fully
    qualified.
  - `path_without_home("/Users/alice/...")` was shown returning `'~/...'`. Only
    *this* user's home is folded; somebody else's path comes back untouched.
  - `format_size(1_536)` was shown as `"1.50 KB"`; the units are SI, so it is
    `"1.54 KB"`.
  - `hardware_info()` was described as "the same payload the `hardware info`
    CLI/API/MCP surfaces return". That CLI went in 3.0.0; the route is
    `/hardware`.
- **Snippets that could not run as pasted.** Four used `/path/to/folder`
  placeholders that assert or hit a read-only filesystem, one read a
  `config.yaml` nobody had written, and two referred to a variable defined in
  an earlier fence. They now create what they need.
- **The quick start printed nothing.** Both READMEs opened with `verbosity(3)`
  and a run of `info()` calls. `verbosity()` sets a level, not a destination,
  so with no handler attached every one of those lines was filtered out in
  silence. `init_logging()` now comes first, and the whole walkthrough runs
  top to bottom.
- **"Nine packages import os_helper" was stale** in both READMEs, in
  `LANDSCAPE.md` / `PAYSAGE.md` and in two docstrings. It is sixteen: every
  other member of the suite imports it from its own package source.
- **`LANDSCAPE.md` / `PAYSAGE.md` still offered a click twin** under "when to
  pick what", two releases after both command lines were deleted.
- **`os_helper/gui.py`'s module docstring opened on "the CLI handles…"**, a
  surface this package no longer has — and that docstring feeds the published
  API documentation.

## [3.1.0] - 2026-10-27

### Changed
- **The `os-helper-gui` launcher parses with click, not argparse.** It was the
  last argparse in the whole AI Helpers suite — every other command line had
  moved, and this one stayed behind because it is a *launcher* rather than a
  CLI and nobody had to touch it.

  click is imported **inside** `_cli_main`, and the command is built there
  instead of with module-level `@click.command` decorators. That is not style:
  the module's lean-import contract says `import os_helper.gui` must stay
  cheap, and a decorator would pull click at import time. `tests/
  test_gui_launcher.py` proves the contract by making click unimportable and
  importing the module anyway.

  For the same reason `click` joins the **`[gui]` extra**, not the core
  dependencies. The nine packages that reach os-helper with `import os_helper
  as osh` never start this launcher and should not pay for its parser.

- **`--port 99999` is now refused.** argparse validated the *shape* of the
  port with `type=int` and nothing else, so an impossible number travelled all
  the way to the socket layer and failed there, far from the flag that caused
  it. `click.IntRange(1, 65535)` rejects it at the boundary, exit code 2.

- **`-h` still works**, which took saying so: argparse supplies the short form
  for free and click does not. A plain conversion would have quietly removed a
  flag people use. There is a test that fails without it.

### Fixed
- **Documents that still advertised the removed command line.** 3.0.0 deleted
  both CLIs; four shipped documents did not get the message, and the worst was
  the agent-facing one. `skills/os-helper/SKILL.md` opened with
  `os-helper --help` as its *verify the install* step — a command that exits
  127, so an agent following it concluded a perfectly good install was broken —
  and carried a thirteen-row table mapping each intent to an `os-helper <verb>`
  command. The table lost its CLI column; the intents and library functions
  stay. `LANDSCAPE.md` and `PAYSAGE.md` still counted "an argparse CLI, a click
  CLI" among the surfaces, and both READMEs offered `os-helper gui` beside
  `os-helper-gui`.

  The guard that should have caught this searched for the *names* of removed
  things (`os-helper-click`, `[cli]`, `os_helper.cli`), which is why a plain
  `os-helper --help` walked past it. It now also rejects any `os-helper <verb>`
  run inside a shell code fence, scoped to fences because anchoring on line
  starts flagged both READMEs for body paragraphs that open with the package
  name.

## [3.0.0] - 2026-10-25

### Removed
- **The command line, both of them.** `os-helper` (argparse) and
  `os-helper-click` are gone, with the `[cli]` extra, the `click` dependency
  and the 2 219 lines the two modules held.

  os-helper is the foundation the rest of the suite imports: nine packages do
  `import os_helper as osh` and **not one of them ever shelled out to the
  command**, which is the measurement that settled it. What the CLI offered was
  a shell wrapper around the shell's own vocabulary — `os-helper path exists`
  beside `test -f`, `os-helper str ascii` beside `iconv` — and keeping two
  implementations of forty-five subcommands in step cost more than the thing
  was worth.

  **Breaking.** A script calling `os-helper <group> <cmd>` or
  `os-helper-click …` must call the library instead; every subcommand was a
  thin shell over one public function, so the replacement is a one-line
  `python -c` or an import. `pip install "os-helper[cli]"` now fails on the
  unknown extra — install `os-helper` plain.

### Kept
- `os-helper-api`, `os-helper-mcp` and `os-helper-gui`. These launch the HTTP
  API, the MCP server and the Tree Radar dashboard; they are doors onto other
  surfaces, not a command line, and they stay behind their `[api]` / `[mcp]` /
  `[gui]` extras.

### Added
- **`tests/test_no_cli.py`** — three assertions holding the decision in place:
  no `cli*.py` in the package, no console script outside the three launchers or
  pointing at a CLI module, and no `click` declared anywhere in
  `pyproject.toml`. Each was proven by breaking its property and watching that
  test alone go red. A deletion with nothing holding it drifts back.

### Changed
- The container image is a **library** image now: it installs the core package
  and its default command reports the installed version. It used to install
  `[cli]` and print CLI help, which no longer exists.
- README, LISEZMOI, `TRIGGERS.md` and the agent skill drop the CLI surface.
  `skills/os-helper/references/cli-reference.md` is deleted and `surfaces.md`
  goes from five doors to four.

## [2.10.0] - 2026-10-24

### Added
- **`extract_call_sites(*paths)`** — every msgid a Python source asks for, read
  from the syntax tree. The companion to `extract_sources`, which scans
  template markup: members whose human-facing strings sit in `_()` calls spread
  across modules get nothing from the template scanner, and each was writing
  its own AST walk or going without.

  It matters beyond convenience. `Catalog.problems` can only report a
  **catalogue entry nothing uses** — the orphan a reworded source string leaves
  behind — when handed the *complete* set of strings the code asks for. An
  incomplete set turns that half of the check into noise: on md2star a
  literals-only collector reported sixty-nine dead entries of which none was
  dead, and the check had to be left unasserted.

  The three shapes are collected as the catalogue keys them — plain,
  `singular\x00plural`, `context\x04text` — so the two sides compare directly.
  **Aliases are read from each file's own imports** rather than a fixed list:
  md2star writes `from .i18n import ngettext as _n`, and a hard-coded marker
  set missed every plural it asked for.

### Note on this release
- 2.9.1 was published before this function existed, and the working tree then
  carried it under that same number for a few hours: md2star adopted it, its CI
  installed os-helper from PyPI, and the suite went red while passing locally
  against an editable install. The version is bumped here so the repository and
  the wheel stop disagreeing. A member wanting `extract_call_sites` should
  declare `os-helper>=2.10.0`.

## [2.9.1] - 2026-10-22

### Fixed

- **Five places logged at ERROR and then raised the same fault.** `error()` is
  explicitly non-raising, so these reported one problem twice — and reported
  it on behalf of callers that *handle* the exception, who then had no way to
  silence it.

  sftp-helper is exactly such a caller: it tolerates absent SFTP credentials
  by design, returns `{}` and answers 503 lazily. The ERROR line still reached
  its users through an MCP host's stderr, where an SFTP error appears for no
  reason the user can see. It had to silence this package's logger around the
  call to get a quiet import.

  The five removed are the ones where the log said nothing the exception did
  not: `get_config`'s missing-keys failure and `checkfile`'s missing path
  (both logged the *identical* string they raise), the sha256 mismatch in
  `download_file`, and the GUI's two missing-extra guards (whose `ImportError`
  says strictly more, including the exact `pip install` command). Whoever does
  not catch still gets a traceback carrying the same message.

### Unchanged, deliberately

Seven sites keep their `error()` beside a bare `raise`, and that is not an
oversight: each adds context the re-raised exception does not carry — which
file was being copied, which URL ran out of retries, which directory could not
be removed. A bare `OSError` says "No such file"; the log says which operation
asked for it. Losing that to remove a duplicate line would be a bad trade.

The eight sites that log *instead* of raising are untouched for the obvious
reason: there, the log is the only report there is.

## [2.9.0] - 2026-10-22

### Added

- **`os_helper.Prompts` — model-facing templates, in several languages.** The
  third localization shape the suite needs, and the one that is not
  translation. Three members were each solving it privately: standpoint with
  its own cache, its own transposition and its own `detect_language`;
  best-engine with its own `PROMPTS_SECTION` and accessor; discussion-helper
  with the prompt hardcoded inline.

  **Prompts are deliberately not gettext**, and the measurement says why: one
  standpoint prompt runs 1345 characters in English, 1532 in French and 1479
  in Spanish. Nobody translated that — somebody wrote the instruction three
  times, because what makes a model behave in French is not the French words
  of the English sentence. Key on the English text and every tweak to the
  English orphans the other languages; key on `axis_prompt` and the wording
  is free to move, which is what prompt engineering does all day.

  Over `Locales`, which already parses and validates, it adds the four things
  callers were writing by hand: the whole-language `bundle()` view (cached),
  the `key.system` / `key.user` field shape, language resolution so `fr-CA`
  finds `fr`, and **a placeholder check across languages** — the failure
  specific to this shape, where a translated prompt drops a `{field}` the
  code fills and `format()` raises in production for whoever first asks for
  that language.

- **`extract_sources()`** — the extraction step a gettext workflow normally
  gets from `pybabel`, scoped to this suite's `{{_("…")}}` marker. Eight
  members each kept a copy of the same regex so their tests could hand
  `Catalog.problems` the strings the code really asks for; now they ask
  os-helper.

- **`Catalog.pgettext()` and `msgctxt` in the `.po` parser.** The case a
  context exists for: one English word that is two French words
  (`pgettext("month name", "May")` vs `pgettext("verb", "May")`). A missing
  context falls back to the source string, never to the `context\x04message`
  key, which carries a control character.

### Fixed

- **The `.po` parser silently mangled any `msgctxt` it met.** The line matched
  no rule, so it was skipped and the entry filed as if context-free — two
  entries differing only by context collided and one was lost. It is now
  parsed; two bugs found while making it so (entries overwriting each other
  when the commit was dropped, and a context leaking onto the following
  entry) are each covered by a test.

## [2.8.0] - 2026-10-22

### Added

- **`Catalog` learns the three things md2star's private loader knew**, so that
  package can delegate instead of keeping its own — which is what finally
  leaves the suite with one gettext implementation rather than two.

  - **Region fallback.** `resolve("fr-CA")` now answers `"fr"` when only the
    base language has a catalogue. A Québécois browser was previously served
    the default, as if it had expressed no preference at all. `Catalog.gettext`
    and `translator_for` inherit this, since both resolve first.
  - **`ngettext(language, singular, plural, n)`.** Which form a count takes is
    the catalogue's rule, not an `n == 1` at the call site — that branch is
    wrong in most languages and the reason gettext stores plurals as a pair.
  - **`negotiate(header)`.** Best language from an HTTP `Accept-Language`
    header, honouring `q` weights and falling back from a region. Returns
    `None` when the best match is the source language, which a caller can tell
    apart from "nothing we have was asked for". The source language counts as
    *offered* even with no catalogue: without that, a visitor asking for
    English first and French second gets French, because the language they
    actually wanted is the one the loop cannot see.

- `language_candidates(tag)` is exported: BCP 47 (`fr-CA`), POSIX
  (`fr_CA.UTF-8@euro`) and gettext's own directory spelling (`fr_CA`)
  normalised in one place, so a header and an environment variable can both be
  passed in.

### Fixed

- **A malformed `q` value discarded the language instead of defaulting it.**
  The header pattern captured the weight as `[0-9.]+`, so `fr;q=high` failed
  to match the entry at all and the `float()` guard that exists to treat a
  broken weight as the default was unreachable. Inherited from md2star's
  loader, where it had the same effect. The weight is now captured loosely and
  the guard decides, which is what the comment beside it always claimed.

## [2.7.0] - 2026-10-21

### Changed

- **Tree Radar's own GUI now uses `Catalog`**, the mechanism 2.6.0 introduced.
  The foundation reads its own strings through the same door it offers the
  rest of the suite — all eight GUIs are now on one mechanism, which is what
  the migration was for.

  The English is the source, written in the markup as `{{_("…")}}`; the French
  lives in `os_helper/locales/fr/LC_MESSAGES/os_helper.po`. `locales/i18n.yaml`
  is gone from this package, and `Locales` itself stays — it remains the right
  loader for text keyed on meaning, and is still exported and documented.

  `OS Helper — Tree Radar` and `Tree Radar` are written in the markup
  directly: a product name reads the same in every language, so making it a
  msgid would invite a translation it should never have.

### Fixed

- **The compiled catalogue would never have shipped.** The stock Python
  `.gitignore` carries a blanket `*.mo`, where a `.mo` is a build artifact;
  here it is the file the GUI reads at run time. Left ignored it would have
  been absent from the repository, therefore from the wheel, and every string
  would have rendered as English on an installed copy while looking perfect
  locally, where the file is on disk either way. Negated for this package's own
  catalogues and held by a "tracked by git" test.

## [2.6.0] - 2026-10-21

### Added

- **`os_helper.Catalog` — gettext message catalogues, as the suite's second
  localization mechanism.** The companion to `Locales`, for packages whose
  human-facing text lives in the source rather than behind a semantic key.
  `Locales` keys on meaning (`submit_button`), which survives a rewrite of the
  copy; `Catalog` keys on the English source string, which is what gettext was
  built for and what the suite's GUIs now use.

  The trade is deliberate and documented in the module. Keying on English buys
  a readable fallback — an untranslated string degrades to English rather than
  to its own key — and costs a failure mode: reword the English and its
  translation is orphaned, gettext serves the English, and the page
  half-reverts with nothing raised. `Catalog.problems(used=...)` is what makes
  that survivable: hand it the set of source strings the code actually asks
  for and it names both halves of the fault, so a test turns the silent
  half-revert into a red build.

  Also reports a catalogue that was never compiled, one that is stale against
  its `.po`, and an entry left untranslated.

- **`compile_catalogs`, `parse_po`, `write_po`, `build_mo`, `untranslated`.**
  GNU gettext's `msgfmt` would compile the catalogues, and requiring it would
  mean a translated interface could only be built on a machine where somebody
  had installed the gettext tools. The `.mo` format is a header, two offset
  tables and a blob of strings, so `build_mo` writes it here instead — the
  thing is small, the dependency is not. `compile_catalogs(..., check=True)`
  is the CI form: it recompiles in memory and compares, so a translation
  edited without recompiling cannot reach a release looking live.

  The format is verified against **stdlib** `gettext`, not against this
  package's own reader: a hand-rolled binary writer that round-tripped only
  through its own parser would prove nothing. French punctuation is covered
  explicitly, since the length fields count bytes while Python counts
  characters.

## [2.5.0] - 2026-10-21

### Added

- **The Tree Radar GUI speaks French and English.** Every string it shows now
  comes from `os_helper/locales/i18n.yaml` through `Locales` — the loader this
  package itself provides (`CODING.md` 21.3) — instead of being written into
  the markup. `GET /gui?lang=fr|en` picks the language; anything the file does
  not carry, including a mistyped code and the empty default, falls back to the
  declared default locale, so a bad `?lang=` returns a page rather than a 500.
  A flag in the header toggles between the two.

  The foundation now eats its own cooking: os-helper offers the suite a locale
  loader and reads its own strings through the same door, which is the only
  honest way to find out what the loader is missing.

  The template is tokenised (`{{TOKEN}}` in HTML, a `T` object for the
  script), so one piece of markup serves both languages and a translator never
  opens a Python file. The script's strings are injected as JSON rather than
  substituted as text: it is the encoding an apostrophe cannot break out of,
  and French copy is full of them. Two strings carry named fields
  (`{root}`, `{count}`, `{when}`) rather than being glued together in
  JavaScript, so a translator can reorder the sentence.

  The hover tooltip's type family is translated too — the server keeps sending
  the machine name (`code`, `data`, …) and the page maps it through the locale
  file, so the tooltip reads as a word rather than as an enum. Dates in it now
  follow the page's language instead of the browser's default.

### Changed

- **The launch root is injected through a template token.** It was patched in
  by replacing the literal `window.__OSH_ROOT__ || ""` inside the page — a
  string match against markup, which breaks the day the markup is reformatted.
  It is now a `{{ROOT_JSON}}` token, still a `json.dumps` literal so a Windows
  path's backslashes cannot break the script, with a test that holds it.

### Notes

- The locale file lives **inside** the package, is declared in `package-data`,
  and is carved out of this repository's blanket `*.yaml` ignore rule. Three
  tests hold those three properties, because the suite has now shipped this
  bug twice by two different routes: best-engine-ai-helper published wheels
  with no data at all until 1.6.1 (data beside the package, patterns matching
  nothing), and youtube-helper's `.gitignore` would have kept its catalogue
  out of git — therefore out of the sdist, therefore out of the wheel. Both
  are invisible locally, where the file sits on disk either way. Verified the
  way the defect was: the built wheel and sdist were opened and the file
  found in both.

## [2.4.0] - 2026-10-20

### Added

- **`Locales`: the suite's shared loader for `locales/i18n.yaml`.** Two
  members had already adopted the file described in `CODING.md` section 21.3
  and each had answered it alone — one with a 133-line private module, one
  with ad-hoc reads — while nine others ship a GUI with its strings written
  into the source. The loader belongs here, in the package all of them
  already depend on.

  It resolves deterministically (section 21.3.4): a key missing in the asked
  locale falls back to the declared default and says so in a warning, and a
  key missing there too raises rather than handing a developer's identifier
  to a user. `render()` fills `{placeholder}` fields by formatting and never
  by evaluating (section 21.3.5), and checks the field names first, so a
  caller learns what it forgot instead of shipping a sentence with a hole in
  it. `problems()` returns every fault at once rather than raising on the
  first — a translator fixing a file wants the whole list in one pass — and
  is what a CI job asserts on (section 21.3.7).

  **Sections are named by the caller and carry no meaning here.** The loader
  parses, resolves and validates; it never knows what any one section is for.
  That is what lets a single implementation serve packages whose files hold
  very different things, and it is why this module can live in os-helper at
  all.

  `meta.unlocalized_sections` declares the sections that are deliberately
  single-language, whose sub-keys are therefore not locale codes but roles or
  variants. Without it, validating such a section reports a wall of missing
  translations that were never meant to exist — observed against a real file
  in the suite, which went from 38 findings to none once declared. `raw()`
  reaches those entries, since no locale can resolve them.

## [2.3.5] - 2026-10-19

### Fixed

- **`string_utils.asciistring(s, replacement_char="")` raised
  `re.PatternError`.** The run-collapsing step builds
  `f"{re.escape(replacement_char)}+"`; with an empty replacement that is the
  pattern `"+"`, which `re` rejects outright as "nothing to repeat".

  Asking for unwanted characters to be *dropped* rather than substituted is the
  obvious second thing to want from this function, the signature advertises a
  plain `str` with no stated constraint, and no docstring forbade it. The caller
  got a regex error, raised from inside `re`, for a call containing no regex and
  naming neither `asciistring` nor the argument responsible.

  Both the collapse and the trim are now skipped when there is no replacement
  character — with none, there are no runs to collapse and no edges to strip, so
  the joined result is already the answer. `lower` and `allow_digits` still
  apply on that path.

### Changed

- **The three `*_gb` functions in `hardware_utils` now name their unit.**
  `ram_gb` and `available_ram_gb` divide by `1024**3` (GiB); `disk_usage_gb`
  divides by `1e9` (decimal GB). All three docstrings previously said only
  "in GB", so anyone comparing free RAM against free disk — or summing them —
  was off by 7 % with nothing to warn them.

  **No number changed.** The units are each conventionally correct: RAM is sold
  and reported binary, drives are sold decimal. Moving either would be the wrong
  fix, and moving `ram_gb` would silently shift every downstream memory
  comparison, including `best-engine-ai-helper`'s model-fits-in-RAM decision.
  What was missing was only that nothing said so; each docstring now states its
  unit and points at the others.

## [2.3.4] - 2026-09-03

### Fixed

- **`path_utils.path_without_home` matched the home directory as a bare
  string prefix**, so a sibling directory that merely shared the same
  characters (e.g. home `/home/bob` against a path under `/home/bobby/`)
  was wrongly collapsed into a bogus `~by/...` path instead of being left
  unchanged. Now requires a real path-segment boundary (`home + os.sep`,
  or an exact match) before collapsing to `~`. Regression tests added.

## [2.3.3] - 2026-08-24

### Fixed

- **`hash_utils.hashfolder` was not deterministic across directory-entry
  order.** It hashed each file's bytes in whatever order `os.walk`/
  `os.scandir` happened to return — filesystem directory-entry order, not
  alphabetical order — contradicting the module's own documented promise
  ("the same input always produces the same fingerprint", "have these two
  folders diverged"). Now sorts `dirs` (steering `os.walk`'s traversal) and
  iterates `sorted(files)` per directory, so two folders with identical
  content built in a different write sequence hash the same. Regression
  test: `test_hashfolder_is_independent_of_directory_entry_order`.
- **`misc_utils.folder_description`'s `description.json` had the same
  non-determinism**: written via plain `json.dump(result, ...)` with no
  `sort_keys=True`, so re-running it on an unchanged folder could produce a
  byte-different file (key order only) — undermining using it to diff a
  folder snapshot over time. The HTML index right below it already sorted
  for the same reason; the JSON output now does too.

### Added

- **Git pre-push hook** (`.githooks/pre-push`): blocks the push outright if
  `ruff check`, `ruff format --check`, or the full `pytest -q -m ""` sweep
  fails, so a red local state never even reaches CI. Documented in
  `CONTRIBUTING.md`.

## [2.3.2] - 2026-08-17

### Added

- **Usage Example sections for seven module docstrings**
  (`config_utils`, `hash_utils`, `misc_utils`, `path_utils`, `string_utils`,
  `system_utils`, `temp_utils`) that were bare feature lists with no
  runnable example, unlike the rest of the package — `CONTRIBUTING.md`
  mandates one on every module. Each now opens with an intuition-first
  framing (why the module exists, what problem it solves) plus a verified
  example.
- **Test coverage for `cpu_count_physical()`**: public and documented, but
  had zero test coverage until now.

### Fixed

- **Two RST list-indentation bugs** in `get_config()`'s and `gui.py`'s module
  docstrings: a list started immediately after a paragraph with no blank
  line, which docutils misparses as `"Unexpected indentation"` and breaks
  the rendered Sphinx docs page.
- **README.md/LISEZMOI.md's Features list mischaracterized
  `folder_name_ext()`** as `".tar.gz-aware"`, which reads as "treats
  `.tar.gz` as one unit." The function's own docstring and behavior are the
  opposite: it splits on the last dot only, so `archive.tar.gz` decomposes
  to `archive.tar` + `gz`, deliberately not collapsed.
- **`string_utils.py`'s module docstring claimed it handles string↔time
  conversion**; that functionality (`time2str`/`str2time`) actually lives
  in `misc_utils.py`.

## [2.3.1] - 2026-08-15

### Security

- **`POST /config` no longer resolves a key from the server's ambient
  process environment.** Previously, a network caller could name any
  environment-variable key and get its live value back whenever no
  `path`/`env_files` resolved it first — a credential-exposure shape
  (mitigated only by the default loopback-only bind). `get_config()` gained
  an `allow_ambient_env` keyword (default `True`, so CLI/library behavior is
  unchanged); the API now calls it with `allow_ambient_env=False`, so a key
  can only resolve from `path` or the requested `env_files`' own contents.

### Fixed

- **`get_config()` crashed on a syntactically valid but non-mapping config
  file.** A YAML/JSON document whose top-level value is a bare scalar (e.g.
  a lone `42`) made `all(key in config for key in keys)` raise
  `TypeError: argument of type 'int' is not iterable` instead of being
  treated as an invalid config file and falling through to the next source,
  as every other malformed-input case already does.
- **Both CLI twins printed a raw Python traceback on an ordinary library
  error** (e.g. `get_config`'s documented `RuntimeError` when no source
  resolves the requested keys) instead of a clean one-line message. Both
  `os-helper` and `os-helper-click` now print `Error: ...` to stderr and
  exit 1; `os-helper-click`'s console-script entry point now points at a new
  `cli_click.main()` wrapper (was the bare `cli` group).
- **The HTTP API collapsed every library exception into a generic 500.**
  `POST /config` failing to resolve its requested keys — an ordinary
  client-input outcome, not a server bug — now returns 400 with the
  library's own message instead of an opaque 500.
- **`requirements.txt` was missing `psutil`.** `pyproject.toml`'s core
  `dependencies` gained `psutil>=5.9,<8` with the 2.2.0 hardware-inspection
  work, but `requirements.txt` (the plain `pip install -r requirements.txt`
  path) was never updated to match — `import os_helper` installed that way
  would break the moment `cpu_count_physical()` / `ram_gb()` /
  `hardware_info()` were called. Added the missing pin; the two files'
  dependency lists are now programmatically identical.

## [2.3.0] - 2026-08-09

### Added

- **Live hardware metrics** (`hardware_utils.py`): `cpu_percent()`,
  `available_ram_gb()`, `disk_usage_gb()`, `gpu_utilization_percent()`
  (Apple Silicon via IOKit's `ioreg` — no `sudo`/`powermetrics` needed;
  NVIDIA via `nvidia-smi`; AMD via `rocm-smi`). These are live figures
  sampled at call time, distinct from the static facts `hardware_info()`
  already reported; `hardware_info()` now folds them in (`cpu.percent`,
  `available_ram_gb`, `disk`, `gpu_utilization_percent`), so the CLI/API/MCP
  `hardware info` snapshot picks them up automatically.

### Fixed

- **`system()` mangled Windows paths.** `shlex.split()`'s default POSIX mode
  treats backslash as an escape character wherever it appears, including
  inside a quoted argument; on Windows every path (`sys.executable`, a temp
  file embedded in an inline `-c` script, ...) is full of backslashes, so a
  POSIX split corrupted them (`C:\Python\python.exe` -> `C:Pythonpython.exe`,
  `FileNotFoundError: [WinError 2]`, caught by CI on `windows-latest`). On
  Windows, `system()` now splits with `posix=False` (no backslash processing
  at all -- Windows command lines have no such escape convention) and strips
  the grouping quote characters itself instead.
- **`tests/test_system_utils.py::test_system_expected_output_check`** spliced
  a raw `tmp_path` straight into an inline Python `-c` string; on Windows
  that path's backslashes could form an accidental escape sequence (e.g.
  `\U` reads as the 8-hex-digit Unicode escape) and fail with a `SyntaxError`
  in the spawned interpreter regardless of the fix above. Now embeds the
  path via `repr()`, which escapes it correctly for re-parsing on any OS.

## [2.2.0] - 2026-08-06

### Added

- **Hardware inspection** (`hardware_utils.py`): `hardware_info()` one-call
  snapshot, plus `cpu_count_logical()`, `cpu_count_physical()`, `cpu_model()`,
  `ram_gb()`, `gpu_vendor()` (`apple`/`nvidia`/`amd`/`intel`/`cpu`), `gpus()`
  (name + VRAM per NVIDIA/AMD GPU), `apple_chip_name()` /
  `apple_unified_memory_gb()`, and `platform_name()`. Consumer repos (e.g.
  `best-engine-ai-helper`) that need AI-inference-specific derivations
  (memory-bandwidth tables, decode-throughput estimates) build those on top
  of these raw facts rather than duplicating the subprocess probing.
  CLI: `os-helper hardware info` (argparse) and `os-helper-click hardware
  info` (click) print the same snapshot as JSON. `psutil>=5.9,<8` is now a
  core runtime dependency (RAM + physical-core detection).
- **HTTP API** (`os_helper.api`, `[api]` extra, entry point `os-helper-api`):
  the safe, side-effect-free subset of the library over FastAPI — hardware
  info, hashing, ASCII normalization, size/time formatting, URL reachability,
  config loading. Deliberately excludes any filesystem-mutation endpoint
  (`mkdir`/`rm`/`cp`/`download` stay library/CLI-only) — see the module
  docstring for the reasoning.
- **MCP surface** (`os_helper.mcp`, `[mcp]` extra, entry point
  `os-helper-mcp`): exposes the same FastAPI app as MCP tools via
  `fastapi-mcp`, mirroring the pattern already shipped in `standpoint` /
  `vocal-helper` / `md2star`. Closes the CLI/API/MCP surface gap for
  os-helper flagged in `ai-helpers/.private/do.md` §7 (previously the only
  member with neither a generic HTTP API nor MCP).

## [2.0.1] - 2026-08-02

Documentation-only follow-up to the stable foundation. The install commands now
point at PyPI (`pip install os-helper`) instead of a pinned git tag, so the
rendered PyPI project page never drifts to an old version, and the remaining
relative links (LICENSE, GUI.md) are now absolute GitHub URLs that resolve
off-repo.

### Fixed

- README / LISEZMOI install commands no longer self-pin to a git tag; they use
  `pip install os-helper` (and `"os-helper[cli]"`), which always resolves to the
  latest published release.
- Absolutized the remaining relative Markdown links (LICENSE badge, GUI.md) so
  they resolve on the PyPI page.

### Added

- `tests/test_readme_install_pin.py` guards against the stale git self-pin ever
  returning to any Markdown file.

### Changed

- Normalized formatting on four modules (`gui`, `logging_utils`, `misc_utils`,
  `temp_utils`) so `ruff format --check` is clean; no behaviour change.

## [2.0.0] - 2026-08-02

This release marks os-helper as the stable foundation the whole AI Helpers suite
pins for three things: logging (`osh.info` / `osh.warning` / `osh.error`), file
management, and now smart downloads. The download primitive gained resume,
retries, atomic finalize and integrity checks, so every helper that fetches
bytes (model mirrors, media, templates, catalogs) can route through one place.

### Added

- `download_file` is now a full transfer primitive, keeping the existing
  streamed, adaptive-chunk behaviour and adding:
  - **Resume** (`resume=True`, default): bytes accumulate in a `<file>.part`
    sidecar and an interrupted transfer continues with an HTTP `Range` request
    instead of restarting. If the server ignores `Range` (answers `200` rather
    than `206`), the sidecar restarts from zero automatically.
  - **Retries** (`retries=3`, default): transient network errors are retried
    with exponential backoff, each retry resuming from the current sidecar size.
  - **Integrity check** (`sha256=...`): the finished file's digest is verified
    and a mismatch raises `ValueError`, discarding the bad sidecar.
  - **Idempotence** (`overwrite=False`, default): an existing complete
    destination is reused without re-downloading (its digest re-checked when
    `sha256` is given), so callers can invoke it unconditionally.
- Internal `_sha256_file` streams a file through SHA-256 with a flat memory
  footprint, reused by the download verifier.

### Changed

- **Breaking-ish behaviour**: `download_file` now writes atomically (bytes land
  in `<file>.part` and are `os.replace`-d onto the destination in one step), so
  the final path only ever exists as a *complete* download; a crash leaves a
  `.part`, never a truncated final file. By default it also **skips an existing
  complete destination** unless `overwrite=True`. The return dict gains
  `"sha256"` and `"resumed"` keys (additive over `path` / `content_type` /
  `bytes`; callers reading only the old keys are unaffected).
- CI `ruff` lint is now **blocking** (was `continue-on-error` + `|| true`), so a
  style regression fails the build.

## [1.8.0] - 2026-07-24

### Added

- **Optional "Tree Radar" treemap GUI** (`os_helper.gui`). A local-first,
  disk-usage treemap disk dashboard: each rectangle is a file/folder
  (area = size), colored by **age** (mtime), **hash-dedupe** status
  (content hash via `hashfile`), or **type family** (code/data/media/
  archive/other). Served locally by FastAPI:
  - `GET /gui` — a self-contained HTML+JS page (vanilla JS, D3 treemap via
    CDN, no build step).
  - `GET /api/tree?root=...&depth=...&dedupe=0|1` — the directory tree as
    JSON, reusing the `os.walk`-style size collection, `format_size`, and
    `hashfile` from the core library (no reinvention).
  - Launchers: an `os-helper gui` subcommand and a dedicated
    `os-helper-gui` console script; both bind to `127.0.0.1` by default.
- **New optional extra `gui`** (`pip install "os-helper[gui]"`) carrying
  `fastapi` / `uvicorn` / `httpx`. The core `import os_helper` stays
  **FastAPI-free**: all web imports are guarded and load only when the GUI
  is actually created or run, preserving the deliberate lean-toolbox design
  the rest of the suite depends on.
- **"The Promise" / "La promesse"** sections and a `local-first` badge in
  `README.md` / `LISEZMOI.md`: a brutally honest, case-by-case statement of
  what is guaranteed local, what makes outbound HTTP by design
  (`download_file`, URL checks), and what is left to the user's choice.

### Tests

- `tests/test_gui.py` covers the `GET /gui` HTML route, the `/api/tree`
  JSON endpoint (including size roll-up, dedupe cluster detection, and the
  400-on-non-directory path). It `pytest.importorskip`s FastAPI so it skips
  cleanly when the `gui` extra is absent; CI installs `.[dev]` (which now
  includes the gui stack) so the tests actually run in CI.

## [1.7.2] - 2026-07-20

### Documentation

- **Rewrite the README / LISEZMOI "Features" sections** to be exhaustive and
  accurate. The old list over-promised ("system information retrieval (CPU,
  memory, disk usage)", file "move") for capabilities the library never had, and
  omitted whole areas that do exist: configuration loading, temporary
  files/dirs (context-managed and persistent), the logging surface, timing /
  profiling (`wall_timer` / `cpu_timer` / `gpu_timer` / `tic` / `toc`), streaming
  downloads with a shared progress bar, duration parse/format, URL liveness
  checks, public-IP lookup, and the three exposure surfaces (library + argparse +
  click CLIs).
- **Backfill the changelog.** Entries for `1.6.0`, `1.7.0` and `1.7.1` were
  missing even though the features shipped; reconstruct them from the code and
  git history below. Also correct the mis-dated `1.5.3` entry.
- Refresh stale `@v1.5.2` source-install pins in README / LISEZMOI to the current
  release, and point `EXAMPLES.md` setup at `pip install os-helper` (it read
  `pip install -r requirements.txt`, the wrong entry point for a published
  package). Add short `EXAMPLES.md` recipes for `make_temporary_directory`,
  `temporary_filename(directory=...)`, the `download_file` metadata return, and
  `init_logging`.
- Fix `CONTRIBUTING.md`: it referenced a `pytest.mark.integration` marker and an
  `addopts = -m 'not integration'` setting that do not exist in this repo.

### Maintenance

- Add `.ruff_cache/` and `.deepeval/` to `.gitignore`; drop a stray empty
  `.deepeval/` directory and stale `dist/` 1.5.2 build artifacts. No code changes.

## [1.7.1] - 2026-07-20

### Fixed

- The convenience log functions (`debug` / `info` / `warning` / `error` /
  `critical` / `check`) now log through a dedicated **named** `"os_helper"`
  logger instead of the module-level `logging.info` / `logging.warning` / …
  helpers. The module-level helpers implicitly call `logging.basicConfig()` when
  the root has no handler — a library anti-pattern that attaches a stray root
  handler and double-prints records from any other named logger that propagates
  to root. The named logger avoids both; `init_logging` still catches these
  records via propagation when it configures the root.

## [1.7.0] - 2026-07-20

### Added

- **`download_file` now returns lightweight metadata** —
  `{"path", "content_type", "bytes"}` — so a caller can pick a file extension
  from the server's MIME type without a second request. Historically it returned
  `None`; callers that ignore the return value are unaffected (additive change).
- **`download_file(..., check_url=True)`** — new keyword to skip the pre-flight
  `HEAD` liveness check (some servers/CDNs reject `HEAD` with 405/403 even though
  `GET` succeeds); the `GET`'s `raise_for_status` remains the backstop.
- **`temporary_filename(..., directory=...)`** — place the temp file inside a
  chosen directory (e.g. next to sibling inputs a tool resolves relative paths
  against) instead of the system temp dir.
- **`make_temporary_directory(prefix, directory)`** — the non-context-manager
  companion to `temporary_folder`: creates a directory that **outlives** a `with`
  block and hands the caller responsibility for cleanup (the suite's `mkdtemp`).

## [1.6.0] - 2026-07-20

### Added

- **Named-logger mode for `init_logging(name=...)`** — configure a single
  logger tree (e.g. `"mytool"`) instead of the root. The reset step only removes
  handlers this function installed (so a host's / pytest's handlers survive),
  repeated calls are idempotent (no stacked duplicate console handler), and
  `propagate=True` keeps records reaching a host's / pytest's root handlers
  (`caplog`). This is the CLI-friendly configuration path.
- **`init_logging(live_stream=True)`** — the console handler re-resolves
  `sys.stdout` / `sys.stderr` on every emit instead of binding the stream once,
  so output survives pytest's `capsys` (which swaps the streams per test) and any
  post-configuration stream redirection.

## [1.5.3] - 2026-07-13

### Changed

- **`download_file` now streams with a progress bar.** It previously loaded the
  entire response into memory (`resp.content`) before writing — fine for a small
  file, fatal for a multi-hundred-MB archive. It now streams block-by-block
  (flat memory footprint) and shows a `tqdm` progress bar on an interactive
  terminal (auto-suppressed on a non-TTY, e.g. CI). New optional keyword args
  `chunk_size` and `progress`; the positional signature is unchanged, so callers
  need no edits. Adds a `(connect, read)` timeout so a stalled server can't hang
  the download forever.
- **Adaptive block size.** `chunk_size` defaults to `None` = *auto*: the block
  size is derived from the download's `Content-Length` (already read for the
  progress total, so no extra request) to target ~512 chunks, clamped to
  `[64 KiB, 4 MiB]`, with a 1 MiB fallback when the size is unknown. This keeps
  progress-bar redraws and per-iteration overhead sensible from a 2 KB config to
  a multi-GB model. Pass an explicit `chunk_size` to override.

### Added

- **`progress_bar(total, desc, disable, unit)`** — a shared, byte-scaled `tqdm`
  factory with the suite convention baked in (KiB/MiB/GiB units, ETA from a known
  total, and auto-suppression when `stderr` is not a TTY). Every helper that
  moves bytes wraps its transfer library's progress hook around one of these, so
  HTTP download, S3 up/download and SFTP put/get all show identical progress.
  `download_file` is refactored to use it.
- `tqdm>=4.66,<5` dependency (the progress bar for `download_file` / `progress_bar`).

## [1.5.2] - 2026-07-15

### Documentation

- Harmonize README/LISEZMOI to the AI Helpers common structure (single
  H1, PyPI + source install paths, refreshed pins to v1.5.2); no code
  changes.

## [1.5.1] - 2026-07-14

### Maintenance

- Apply the project coding standards across `os_helper/` and `tests/`:
  Numpy-style docstrings on every function/class (including private and
  nested helpers), full type annotations with `from __future__ import
  annotations`, and comment density raised above the floor in every
  module. The argparse CLI's bare `print(...)` calls are routed through
  thin `_emit`/`_emit_err` stdout/stderr helpers (byte-for-byte
  identical output) to keep the data channel separate from the logging
  surface. No public API or behavior changes.
- Refresh the project logo asset.

## [1.5.0] - 2026-07-13

### Removed

- **BREAKING:** drop the FastAPI HTTP surface (`os_helper.api`) and the
  MCP server (`os_helper.mcp`). os-helper is a low-level OS/path/string/
  hash utility library; service surfaces belong on the domain helpers,
  not here. Anyone importing `os_helper.api` / `os_helper.mcp`, running
  `uvicorn os_helper.api:app`, or using the `os-helper-mcp` console
  script must migrate — the library, the argparse CLI (`os-helper`) and
  the click CLI (`os-helper-click`) are unchanged.
- Drop the `[api]` and `[mcp]` optional-dependency extras and their
  `fastapi` / `uvicorn` / `python-multipart` / `fastapi-mcp` deps. The
  `dev` extra is trimmed to `pytest` + `click`.

## [1.4.2] - 2026-07-08

### Documentation

- Cross-platform Install prerequisites (macOS / Ubuntu / Windows).

## [1.4.1] - 2026-07-07

### Documentation

- Establish suite-wide Python coding-style mandate in `CONTRIBUTING.md`:
  numpy-style docstrings on every function and class, module-level
  docstring header (with usage example + author), full type annotations,
  generous explanatory comments.
- `EXAMPLES.md` cookbook present at the repo root and linked from
  README + LISEZMOI.
- `print(...)` in docs (EXAMPLES.md / README / LISEZMOI) is followed by
  a `#`-comment showing the expected output (doctest / REPL style);
  library `.py` code uses `osh.info` / `osh.warning` / `osh.error`
  instead of bare `print`.
- Every `brew install <pkg>` mention is paired with a brew.sh hint when
  not already obvious from context.
- `.gitignore` updated to drop accidental `*config.json` commits while
  keeping `*config.json.example` templates tracked.

### Changed

- Convert `pyproject.toml` from `[tool.poetry]` to PEP 621 `[project]`;
  switch build-backend to `setuptools`.
- Drop `requirements.txt`, `environment.yml`, `poetry.lock` (sole source
  of truth is `pyproject.toml`).
- Add full PyPI metadata: `license = BSD-3-Clause`, classifiers,
  keywords, project URLs, `[project.optional-dependencies] dev`.
- Add GitHub Actions CI: cross-OS matrix
  (`ubuntu-latest` × `macos-latest` × `windows-latest`) × Python 3.10–3.13.
  os-helper is the most OS-sensitive helper of the suite, so all three
  major operating systems are exercised on every push.
- Drop the stale `tests.yml` workflow (referenced the now-deleted
  `requirements.txt`).
- Ruff lint baseline applied: modernize type annotations to PEP 604
  (`X | None`, `X | Y`) and PEP 585 (`list[X]`, `dict[K, V]`), drop
  unused imports, fix percent-formatting → f-strings, clean trailing
  whitespace. No behavior change; tests pass identically.
- Add `CHANGELOG.md`, `CONTRIBUTING.md` (SemVer policy), `LISEZMOI.md`
  (French mirror of README), and CI / license / Python badges.

## [1.3.0] - 2026-06-28

### Added

- `profile_utils` module: `wall_timer`, `cpu_timer`, `gpu_timer`
  context managers (Apple Silicon MPS + NVIDIA CUDA support) plus
  the lightweight `tic` / `toc` companions.

### Changed

- `verbosity()` doubles as both getter and setter (idempotent when
  called with the same arg twice).

## [1.2.0] - 2026-06-28

### Added

- Revive `folder_description` as a working function.
- `temporary_remote_file` context manager (HTTP fetch into a temp file,
  cleanup on exit).

### Changed

- Replace `not s` / `s == ""` style checks across the codebase with
  `emptystring(s)` (consistent semantics for None / empty / whitespace).
- File and directory operations now propagate OS exceptions instead of
  silencing them via `SystemExit`.
- `split_path` correctly handles multi-part file extensions (e.g. `.tar.gz`).

## [1.1.0] - 2026-05-10

### Added

- `verbosity()` helper for runtime log-level adjustment.

### Removed

- Stale `__all__` entries (`os_path_constructor`, `folder_description`).

## [1.0.0] - 2025-02-11

First tagged release.

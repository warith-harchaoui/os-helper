"""
Tests for os_helper.config_utils.

``get_config`` has a strict fallback order (file/folder -> .env -> process
environment); each test drives one link of that chain for real, using
``tmp_path`` for on-disk fixtures rather than mocking the filesystem.

Usage Example
-------------
>>> #   pytest tests/test_config_utils.py --cov=os_helper.config_utils

Author
------
Warith Harchaoui, Ph.D. — https://linkedin.com/in/warith-harchaoui/
"""

from __future__ import annotations

import json

import pytest

from os_helper import config_utils


def test_get_config_loads_from_json_or_yaml_file(tmp_path) -> None:
    json_path = tmp_path / "config.json"
    json_path.write_text(json.dumps({"host": "localhost", "port": 5432}))
    assert config_utils.get_config(["host", "port"], "database", path=str(json_path)) == {
        "host": "localhost",
        "port": 5432,
    }

    yaml_path = tmp_path / "config.yaml"
    yaml_path.write_text("host: localhost\nport: 5432\n")
    assert config_utils.get_config(["host", "port"], "database", path=str(yaml_path)) == {
        "host": "localhost",
        "port": 5432,
    }


def test_get_config_falls_through_to_env_on_missing_key_or_unsupported_extension(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A recognized format missing a required key falls through to env.
    json_path = tmp_path / "config.json"
    json_path.write_text(json.dumps({"host": "localhost"}))  # "port" missing
    monkeypatch.setenv("HOST", "envhost")
    monkeypatch.setenv("PORT", "1234")
    config = config_utils.get_config(
        ["host", "port"], "database", path=str(json_path), env_files=[]
    )
    assert config == {"host": "envhost", "port": "1234"}

    # An unrecognized extension is a soft miss, not an error: falls through too.
    txt_path = tmp_path / "config.txt"
    txt_path.write_text("host=localhost")
    config = config_utils.get_config(["host"], "database", path=str(txt_path), env_files=[])
    assert config == {"host": "envhost"}


def test_get_config_non_mapping_file_falls_through_without_raising(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A syntactically valid YAML/JSON document that isn't a mapping at the
    # top level (a bare scalar here) used to crash `all(key in config ...)`
    # with a TypeError ("argument of type 'int' is not iterable") instead of
    # being treated as an invalid config file and falling through.
    yaml_path = tmp_path / "config.yaml"
    yaml_path.write_text("42\n")
    monkeypatch.setenv("HOST", "envhost")
    config = config_utils.get_config(["host"], "database", path=str(yaml_path), env_files=[])
    assert config == {"host": "envhost"}


def test_get_config_allow_ambient_env_false_ignores_process_env(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A key that only resolves because it happens to be set in the process's
    # own (ambient) environment must NOT resolve when allow_ambient_env is
    # False -- this is the guard behind POST /config, where a caller naming
    # an arbitrary env-var key must not get its live value back.
    monkeypatch.setenv("HOST", "ambient-secret")
    with pytest.raises(RuntimeError):
        config_utils.get_config(["host"], "database", env_files=[], allow_ambient_env=False)

    # A key defined by an actual requested .env file DOES still resolve --
    # only the ambient-inheritance path is cut off, not .env files themselves.
    env_path = tmp_path / "custom.env"
    env_path.write_text("HOST=fromfile\n")
    config = config_utils.get_config(
        ["host"], "database", env_files=[str(env_path)], allow_ambient_env=False
    )
    assert config == {"host": "fromfile"}

    # And it must never fall back to the ambient value even when both are set.
    monkeypatch.setenv("HOST", "ambient-secret")
    config = config_utils.get_config(
        ["host"], "database", env_files=[str(env_path)], allow_ambient_env=False
    )
    assert config == {"host": "fromfile"}


def test_get_config_scans_directory_for_first_valid_file(tmp_path) -> None:
    # Alphabetically first: valid JSON but missing "port" -> skipped.
    (tmp_path / "a_incomplete.json").write_text(json.dumps({"host": "localhost"}))
    # Second candidate: complete YAML -> picked.
    (tmp_path / "b_complete.yaml").write_text("host: localhost\nport: 5432\n")
    config = config_utils.get_config(["host", "port"], "database", path=str(tmp_path))
    assert config == {"host": "localhost", "port": 5432}


def test_get_config_missing_path_falls_through_without_raising(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HOST", "envhost")
    missing = tmp_path / "does-not-exist.json"
    config = config_utils.get_config(["host"], "database", path=str(missing), env_files=[])
    assert config == {"host": "envhost"}


def test_config_from_env_prefers_upper_case_then_exact_case(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("api_key", raising=False)
    monkeypatch.delenv("API_KEY", raising=False)
    monkeypatch.delenv("db_url", raising=False)
    monkeypatch.delenv("DB_URL", raising=False)
    # UPPER_CASE is tried first.
    monkeypatch.setenv("API_KEY", "upper-wins")
    # Exact-case-only variable is honored when no UPPER_CASE sibling exists.
    monkeypatch.setenv("db_url", "exact-case-fallback")
    config = config_utils._config_from_env(["api_key", "db_url"])
    assert config == {"api_key": "upper-wins", "db_url": "exact-case-fallback"}


def test_get_config_default_env_files_reads_dotenv_in_cwd(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text("TOKEN=from-default-dotenv\n")
    monkeypatch.delenv("TOKEN", raising=False)
    config = config_utils.get_config(["token"], "auth")  # env_files omitted -> defaults to [".env"]
    assert config == {"token": "from-default-dotenv"}


def test_a_key_named_without_a_value_counts_as_missing(tmp_path) -> None:
    # A bare ``HOST`` line in a .env file gives python-dotenv a None value.
    # Read restricted, it once came back as {"host": None}, a config that
    # looked complete; the ambient path never sets such a key, so both paths
    # now report it missing.
    env_path = tmp_path / "bare.env"
    env_path.write_text("HOST\n")
    with pytest.raises(RuntimeError, match="host"):
        config_utils.get_config(
            ["host"], "database", env_files=[str(env_path)], allow_ambient_env=False
        )


def test_get_config_missing_raises() -> None:
    with pytest.raises(RuntimeError, match="Missing required keys"):
        config_utils.get_config(
            keys=["never_set_anywhere_xyz_123"], config_type="bogus", path=None, env_files=[]
        )


def test_a_raised_configuration_failure_is_not_also_logged(caplog) -> None:
    """A function that raises must not also log the same fault.

    `get_config` carries its message in the `RuntimeError` it raises. Logging
    it at ERROR too reported the fault twice — and reported it for callers
    that *handle* the absence, who then had no way to silence it.

    sftp-helper is exactly such a caller: it tolerates missing credentials by
    design, returns `{}` and answers 503 lazily. The ERROR line still reached
    its users through an MCP host's stderr, where an SFTP error appears for no
    reason the user can see. Whoever does not catch still gets the traceback,
    which carries the identical message.
    """
    import logging

    with (
        caplog.at_level(logging.DEBUG, logger="os_helper"),
        pytest.raises(RuntimeError, match="Missing required keys"),
    ):
        config_utils.get_config(["definitely_absent_key"], "NoSuchConfigTypeHere")

    shouted = [r for r in caplog.records if r.levelno >= logging.ERROR]
    assert not shouted, f"the raise was also logged: {[r.message for r in shouted]}"


def test_the_failure_names_the_missing_keys_and_the_sources_tried(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The DX review of 2026-12-21 met "Missing required keys for 'S3'
    configuration..." with no key, no variable name and no file named: the
    newcomer could not tell what to write, or where."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("DX_PRESENT", "here")
    monkeypatch.delenv("DX_ABSENT", raising=False)
    with pytest.raises(RuntimeError) as info:
        config_utils.get_config(["dx_present", "dx_absent"], "DX", path="path/to/settings.yaml")
    msg = str(info.value)
    assert msg.startswith("Missing required keys for 'DX' configuration")
    assert "dx_absent" in msg and "DX_ABSENT" in msg
    assert "dx_present" not in msg and "here" not in msg  # names of what is missing, no values
    assert "path/to/settings.yaml (not found)" in msg
    assert ".env (not found)" in msg

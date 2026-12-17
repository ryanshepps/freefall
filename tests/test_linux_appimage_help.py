"""`Freefall.AppImage --help` and `-h` print client usage without starting the
brain or probing port 8765. Value-taking flags such as `--text --help` still
run normally because `--help` is the option's value, not a help flag.

Offline: fakes stand in for the Python brain and the Rust client binary."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="AppRun is a POSIX shell script")

ROOT = Path(__file__).resolve().parents[1]
APP_RUN = ROOT / "clients/linux/packaging/AppRun"

PYTHON = """#!/bin/sh
case "$*" in
  *ctypes*) [ -n "${TEST_PIPEWIRE:-}" ] ;;
  *secrets*) echo "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef" ;;
  *freefall.cli*)
    touch "$TEST_DIR/brain.started"
    sleep 10
    ;;
  *connect_ex*) [ -f "$TEST_DIR/brain.started" ] ;;
  *) exit 1 ;;
esac
"""

CLIENT = """#!/bin/sh
printf '%s\n' "$*" > "$TEST_DIR/client.args"
"""


@pytest.fixture
def appdir(tmp_path):
    (tmp_path / "AppRun").write_text(APP_RUN.read_text())
    (tmp_path / "AppRun").chmod(0o755)
    for name, text in (("python/bin/python3", PYTHON), ("usr/bin/freefall-linux", CLIENT)):
        path = tmp_path / name
        path.parent.mkdir(parents=True)
        path.write_text(text)
        path.chmod(0o755)
    marker = tmp_path / "usr/share/freefall/needs-libpipewire"
    marker.parent.mkdir(parents=True)
    marker.touch()
    return tmp_path


def run(appdir, *args, pipewire=True):
    env = {**os.environ, "TEST_DIR": str(appdir)}
    env.pop("TEST_PIPEWIRE", None)
    if pipewire:
        env["TEST_PIPEWIRE"] = "1"
    return subprocess.run([appdir / "AppRun", *args], env=env, capture_output=True, text=True, timeout=20)


@pytest.mark.parametrize("args", [("--help",), ("-h",), ("--mode", "dry-run", "--help")])
def test_help_runs_the_client_without_starting_the_brain(appdir, args):
    done = run(appdir, *args)
    assert done.returncode == 0
    assert (appdir / "client.args").read_text().strip() == " ".join(args)
    assert not (appdir / "brain.started").exists()


def test_help_as_a_flag_value_still_starts_the_brain(appdir):
    done = run(appdir, "--text", "--help")
    assert done.returncode == 0
    assert (appdir / "brain.started").exists()
    assert (appdir / "client.args").read_text().strip() == "--text --help"


def test_help_still_checks_libpipewire_before_running_the_client(appdir):
    done = run(appdir, "--help", pipewire=False)
    assert done.returncode == 1
    assert "needs PipeWire's library" in done.stderr
    assert not (appdir / "client.args").exists()
    assert not (appdir / "brain.started").exists()

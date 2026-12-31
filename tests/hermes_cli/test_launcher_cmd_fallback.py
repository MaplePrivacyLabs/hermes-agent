"""The ``.cmd`` launcher (published when no ``.exe`` can be made) under a non-ASCII user name.

cmd.exe reads a batch file in the console's code page, so the interpreter's path must not be spelled out in
one, and the arguments must reach Hermes exactly as typed, exclamation marks included.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys

import pytest

from hermes_cli import _launchers

pytestmark = pytest.mark.platforms("windows")

_ARGS = ["a!b", "!PATH!", "wow!", "100%", "^ x", "it's 5\" wide!", ""]


@pytest.fixture(params=["\u5f20\u4e09", "\u5f20\u4e09! x"])
def launcher(request, tmp_path, monkeypatch):
    """A real interpreter below ``<user>/tools`` and the launcher in ``<user>/bin``; no ``.exe`` can be made."""
    home = tmp_path / request.param
    subprocess.run([sys.executable, "-m", "venv", "--without-pip", str(home / "tools" / "python")], check=True)
    (home / "bin").mkdir()
    # As long as the real script: past what cmd.exe allows on a line that also expands variables.
    script = f"import json, sys\n#{'x' * 9000}\nprint(json.dumps(sys.argv[1:]))\nsys.exit(7)\n"
    monkeypatch.setattr(_launchers, "_load_script_maker", lambda: None)
    monkeypatch.setattr(_launchers, "_store_script_maker", lambda python: None)
    monkeypatch.setattr(_launchers, "_launcher_script", lambda *args: script)
    python = home / "tools" / "python" / "Scripts" / "python.exe"
    return _launchers.mint_launcher("hermes", home / "hermes-agent", home / "bin", python, None), python


def test_non_ascii_launcher_runs_and_passes_arguments_unchanged(launcher, tmp_path):
    cmd, _python = launcher
    arguments = subprocess.list2cmdline(_ARGS)
    env = {**os.environ, "PATH": f"{cmd.parent};{os.environ['PATH']}"}
    for spelling in (f'"{cmd}"', "hermes", '"hermes"'):
        for page in (936, 437, 65001):
            result = subprocess.run(f'cmd /d /s /c "chcp {page}>nul & {spelling} {arguments}"', cwd=tmp_path, env=env,
                                    capture_output=True, encoding="utf-8", errors="replace", timeout=60, check=False)
            assert (result.returncode, result.stdout and json.loads(result.stdout)) == (7, _ARGS), (
                spelling, page, result.stdout, result.stderr)


def test_the_interpreter_of_a_non_ascii_launcher_is_recognised(launcher):
    """An unread interpreter counts as gone, and another home's update would then replace a working launcher."""
    cmd, python = launcher
    assert cmd.read_bytes().isascii()
    assert _launchers._launcher_python(cmd) == python

"""The entry script and the Python lookup, run as subprocesses (SPEC.md, Success Criterion 10).

`bin/convert-to-markdown` follows its own symlinks and runs `lib/cli.py` through
`lib/run-python`, which takes `python3` if it is 3.11+, else `uv`, else exits 2. Each test gives
the scripts a PATH holding only what it names, so the machine's own Python and uv never count.
"""

import os
import pty
import select
import shutil
import subprocess
import sys
import termios
import time
from pathlib import Path

import pytest

from cli import ExitCode
from conftest import PROJECT

ENTRY = PROJECT / "bin" / "convert-to-markdown"
RUN_PYTHON = PROJECT / "lib" / "run-python"
INSTALL = PROJECT / "install"
UNINSTALL = PROJECT / "uninstall"
LIB = PROJECT / "lib"
# The commands the two scripts call by name; sh itself comes from the #!/bin/sh line.
TOOLS = ("dirname", "readlink")


def tools_dir(tmp_path: Path) -> Path:
    """A folder of links to TOOLS: a PATH with no python3 and no uv."""
    folder = tmp_path / "tools"
    folder.mkdir()
    for name in TOOLS:
        found = shutil.which(name)
        assert found, f"{name} is needed on PATH to run these tests"
        (folder / name).symlink_to(found)
    return folder


def write_script(folder: Path, name: str, body: str) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    script = folder / name
    script.write_text(f"#!/bin/sh\n{body}\n")
    script.chmod(0o755)
    return script


def host_python(tmp_path: Path) -> Path:
    """A `python3` with no site-packages, like the host's: the dev venv's packages don't count."""
    folder = tmp_path / "python"
    write_script(folder, "python3", f'exec "{sys.executable}" -S "$@"')
    return folder


def run(
    command: list[str], *folders: Path, home: Path, cwd: Path, **env: str
) -> subprocess.CompletedProcess[str]:
    """Run with only PATH (the folders given), HOME and `env` in the environment."""
    path = os.pathsep.join(str(folder) for folder in folders)
    return subprocess.run(
        command,
        cwd=cwd,
        env={"PATH": path, "HOME": str(home), **env},
        capture_output=True,
        text=True,
        check=False,
    )


# Through a symlink


def test_runs_through_a_symlink_on_path_from_another_folder(isolated: Path, tmp_path: Path) -> None:
    on_path = tmp_path / "local-bin"
    on_path.mkdir()
    (on_path / "convert-to-markdown").symlink_to(ENTRY)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()

    result = run(
        ["convert-to-markdown", "--help"],
        on_path,
        host_python(tmp_path),
        tools_dir(tmp_path),
        home=isolated,
        cwd=elsewhere,
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout.startswith("usage: convert-to-markdown")


def test_follows_a_chain_of_links_in_folders_with_spaces(isolated: Path, tmp_path: Path) -> None:
    # One absolute link, one relative: a folder like "~/My Projects" must not split.
    (tmp_path / "b b").mkdir()
    (tmp_path / "b b" / "second link").symlink_to(ENTRY)
    (tmp_path / "a a").mkdir()
    (tmp_path / "a a" / "first link").symlink_to(Path("..") / "b b" / "second link")

    result = run(
        [str(tmp_path / "a a" / "first link"), "--help"],
        host_python(tmp_path),
        tools_dir(tmp_path),
        home=isolated,
        cwd=tmp_path,
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout.startswith("usage: convert-to-markdown")


def _help_on_a_terminal(tmp_path: Path, home: Path) -> bytes:
    """`--help` with stdout on a pseudo-terminal, as a person at a terminal runs it.

    This side keeps the terminal end open until the child exits, so no OS drops output still
    unread (macOS may once the last writer closes) and a read never hits EOF or EIO early.
    """
    path = os.pathsep.join(str(folder) for folder in (host_python(tmp_path), tools_dir(tmp_path)))
    primary, secondary = pty.openpty()
    try:
        # No output post-processing (onlcr would turn each \n into \r\n): the bytes as written.
        attrs = termios.tcgetattr(secondary)
        attrs[1] &= ~termios.OPOST
        termios.tcsetattr(secondary, termios.TCSANOW, attrs)
        env = {"PATH": path, "HOME": str(home), "TERM": "xterm-256color", "COLUMNS": "40"}
        with subprocess.Popen([str(ENTRY), "--help"], stdout=secondary, env=env) as process:
            out = b""
            deadline = time.monotonic() + 30
            while time.monotonic() < deadline:
                if select.select([primary], [], [], 0.1)[0]:
                    out += os.read(primary, 4096)
                elif process.poll() is not None:
                    break
            assert process.wait(timeout=1) == 0
        return out
    finally:
        os.close(secondary)
        os.close(primary)


def test_help_is_the_same_bytes_on_a_terminal_and_in_a_pipe(isolated: Path, tmp_path: Path) -> None:
    piped = [
        run(
            [str(ENTRY), "--help"],
            host_python(tmp_path / str(n)),
            tools_dir(tmp_path / str(n)),
            home=isolated,
            cwd=tmp_path,
            **env,
        )
        for n, env in enumerate(
            [{}, {"COLUMNS": "40", "FORCE_COLOR": "1", "TERM": "xterm-256color"}, {"NO_COLOR": "1"}]
        )
    ]

    terminal = _help_on_a_terminal(tmp_path / "tty", isolated)

    assert [result.returncode for result in piped] == [0, 0, 0]
    assert piped[0].stdout == piped[1].stdout == piped[2].stdout
    assert terminal == piped[0].stdout.encode()
    assert b"\x1b" not in terminal


def test_runs_in_place_from_its_own_folder(isolated: Path, tmp_path: Path) -> None:
    result = run(
        ["./convert-to-markdown", "--help"],
        host_python(tmp_path),
        tools_dir(tmp_path),
        home=isolated,
        cwd=ENTRY.parent,
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout.startswith("usage: convert-to-markdown")


# The Python lookup


def test_without_python_or_uv_exits_2_naming_both(isolated: Path, tmp_path: Path) -> None:
    result = run([str(ENTRY), "--help"], tools_dir(tmp_path), home=isolated, cwd=tmp_path)

    assert result.returncode == ExitCode.USAGE
    assert result.stdout == ""
    assert result.stderr.startswith("convert-to-markdown: error: ")
    assert "python3" in result.stderr
    assert "uv" in result.stderr


def test_with_an_old_python3_and_no_uv_exits_2(isolated: Path, tmp_path: Path) -> None:
    result = run(
        [str(ENTRY), "--help"],
        old_python3(tmp_path),
        tools_dir(tmp_path),
        home=isolated,
        cwd=tmp_path,
    )

    assert result.returncode == ExitCode.USAGE
    assert result.stdout == ""
    assert "python3" in result.stderr


# What run-python asks uv, as the fake below sees it ("$*").
UV_FIND = "--no-config python find --system >=3.11"
UV_INSTALL = "--no-config python install --no-bin >=3.11"
PRINT_ARGS = ["-c", "import sys; print(sys.argv[1:])", "x y"]


def fake_uv(tmp_path: Path, *, has_python: bool, install: str) -> tuple[Path, Path]:
    """A `uv` that finds the host python3 once it has one, and logs each call.

    `install` is "works", "fails" or "finds-nothing" (exits 0 but adds no Python). Returns its
    folder and its log. Its install prints on stdout, which run-python must not pass on.
    """
    log = tmp_path / "uv-calls"
    has = tmp_path / "uv-has-python"
    if has_python:
        has.touch()
    python = host_python(tmp_path) / "python3"
    install = {
        "works": f': > "{has}"; echo "Installed Python"',
        "fails": "exit 1",
        "finds-nothing": 'echo "Installed Python"',
    }[install]
    body = f"""printf '%s\\n' "$*" >> "{log}"
case "$*" in
  "{UV_FIND}") [ -e "{has}" ] || exit 2; echo "{python}" ;;
  "{UV_INSTALL}") {install} ;;
  *) exit 99 ;;
esac"""
    return write_script(tmp_path / "uv", "uv", body).parent, log


def old_python3(tmp_path: Path) -> Path:
    """A python3 that fails the 3.11 check the way an older one does: a non-zero exit."""
    return write_script(tmp_path / "old-python", "python3", "exit 1").parent


def test_with_an_old_python3_runs_the_python_uv_finds_outside_any_venv(
    isolated: Path, tmp_path: Path
) -> None:
    uv, log = fake_uv(tmp_path, has_python=True, install="fails")

    result = run(
        [str(RUN_PYTHON), *PRINT_ARGS],
        old_python3(tmp_path),
        uv,
        tools_dir(tmp_path),
        home=isolated,
        cwd=tmp_path,
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout == "['x y']\n"
    assert log.read_text().splitlines() == [UV_FIND]


def test_with_no_python_found_uv_installs_one_then_runs_it(isolated: Path, tmp_path: Path) -> None:
    uv, log = fake_uv(tmp_path, has_python=False, install="works")

    result = run(
        [str(RUN_PYTHON), *PRINT_ARGS],
        old_python3(tmp_path),
        uv,
        tools_dir(tmp_path),
        home=isolated,
        cwd=tmp_path,
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout == "['x y']\n"
    assert "Installed Python" in result.stderr
    assert log.read_text().splitlines() == [UV_FIND, UV_INSTALL, UV_FIND]


def test_when_uv_can_neither_find_nor_install_a_python_exits_2(
    isolated: Path, tmp_path: Path
) -> None:
    uv, log = fake_uv(tmp_path, has_python=False, install="fails")

    result = run(
        [str(ENTRY), "--help"],
        old_python3(tmp_path),
        uv,
        tools_dir(tmp_path),
        home=isolated,
        cwd=tmp_path,
    )

    assert result.returncode == ExitCode.USAGE
    assert result.stdout == ""
    assert result.stderr.startswith("convert-to-markdown: error: ")
    assert log.read_text().splitlines() == [UV_FIND, UV_INSTALL]


def test_when_uv_installs_but_still_finds_no_python_exits_2(isolated: Path, tmp_path: Path) -> None:
    uv, log = fake_uv(tmp_path, has_python=False, install="finds-nothing")

    result = run(
        [str(ENTRY), "--help"],
        old_python3(tmp_path),
        uv,
        tools_dir(tmp_path),
        home=isolated,
        cwd=tmp_path,
    )

    assert result.returncode == ExitCode.USAGE
    assert result.stdout == ""
    assert "convert-to-markdown: error: " in result.stderr
    assert log.read_text().splitlines() == [UV_FIND, UV_INSTALL, UV_FIND]


@pytest.mark.skipif(shutil.which("uv") is None, reason="uv is not installed")
def test_real_uv_ignores_a_venv_and_uv_toml_in_the_current_folder(
    isolated: Path, tmp_path: Path
) -> None:
    # The command runs from folders holding other people's files: `uv run` would execute their
    # .venv/bin/python on the host to read its version, and uv reads their uv.toml.
    theirs = tmp_path / "their-folder"
    venv_ran = tmp_path / "venv-python-ran"
    write_script(theirs / ".venv" / "bin", "python", f': > "{venv_ran}"; exit 1')
    (theirs / ".venv" / "pyvenv.cfg").write_text("home = /usr/bin\n")
    config_cache = tmp_path / "cache-from-their-uv-toml"
    (theirs / "uv.toml").write_text(f'cache-dir = "{config_cache}"\n')
    uv_only = tmp_path / "uv-only"
    uv_only.mkdir()
    (uv_only / "uv").symlink_to(shutil.which("uv") or "uv")

    result = run(
        [str(ENTRY), "--help"],
        uv_only,
        tools_dir(tmp_path),
        home=isolated,
        cwd=theirs,
        UV_PYTHON_INSTALL_DIR=str(tmp_path / "uv-pythons"),
        UV_PYTHON_DOWNLOADS="never",
    )

    assert not venv_ran.exists()
    assert not config_cache.exists()
    # No python3 on PATH, none installed, downloads off: nothing to run.
    assert result.returncode == ExitCode.USAGE, result.stderr
    assert result.stdout == ""


def test_run_python_passes_its_arguments_to_python3(isolated: Path, tmp_path: Path) -> None:
    result = run(
        [str(RUN_PYTHON), "-c", "import sys; print(sys.argv[1:])", "x y", ""],
        host_python(tmp_path),
        tools_dir(tmp_path),
        home=isolated,
        cwd=tmp_path,
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout == "['x y', '']\n"


# Standard library only (backlog B3)


@pytest.mark.parametrize("module", sorted(path.stem for path in LIB.glob("*.py")))
def test_lib_module_imports_with_the_standard_library_alone(module: str) -> None:
    # -I: no PYTHON* variables, no user site, no script folder; -S: no site-packages.
    code = f"import sys; sys.path.insert(0, {str(LIB)!r}); import {module}"

    result = subprocess.run(
        [sys.executable, "-I", "-S", "-c", code], capture_output=True, text=True, check=False
    )

    assert result.returncode == 0, result.stderr


# shellcheck


@pytest.mark.skipif(shutil.which("shellcheck") is None, reason="shellcheck is not installed")
def test_scripts_pass_shellcheck() -> None:
    result = subprocess.run(
        ["shellcheck", "--norc", str(ENTRY), str(RUN_PYTHON), str(INSTALL), str(UNINSTALL)],
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stdout

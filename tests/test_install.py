"""The installer and uninstaller (SPEC.md, Install, update, uninstall; Testing Strategy, Install).

`install.main` runs in-process, so coverage counts, from a `DEST.new` unpacked from `git archive`
of the index: `install.ROOT` is pointed at it, as the shipped `install` script's own root would
be. Its `--prepare` runs the unpacked `bin/convert-to-markdown` against the fake docker. HOME is
in tmp_path, so every path the installer touches is in there too.
"""

import io
import os
import shlex
import signal
import subprocess
import tarfile
from collections.abc import Callable
from pathlib import Path

import pytest

import docker
import install
from conftest import PROJECT, FakeDocker

VERSION = docker.MARKITDOWN_VERSION
REGULAR = f"{docker.REPOSITORY}:{VERSION}"
DEV = f"{docker.DEV_REPOSITORY}:{VERSION}"
PATH_LINE = 'export PATH="$HOME/.local/bin:$PATH"'


def stage(home: Path, release_tar: bytes, monkeypatch: pytest.MonkeyPatch) -> install.Paths:
    """Unpack the release into DEST.new, as make install and the README line do, and make it the
    installer's own root."""
    paths = install.paths(home)
    paths.new.parent.mkdir(parents=True, exist_ok=True)
    paths.new.mkdir()
    with tarfile.open(fileobj=io.BytesIO(release_tar)) as archive:
        archive.extractall(paths.new, filter="data")
    monkeypatch.setattr(install, "ROOT", paths.new)
    return paths


@pytest.fixture
def staged(
    isolated: Path, fake_docker: FakeDocker, release_tar: bytes, monkeypatch: pytest.MonkeyPatch
) -> install.Paths:
    return stage(isolated, release_tar, monkeypatch)


@pytest.fixture
def reinstall(
    isolated: Path, fake_docker: FakeDocker, release_tar: bytes, monkeypatch: pytest.MonkeyPatch
) -> install.Paths:
    """v0.1.0 installed, with its image, and the next release staged in DEST.new."""
    stage(isolated, release_tar, monkeypatch)
    assert install.main(["install", "v0.1.0"]) == install.OK
    return stage(isolated, release_tar, monkeypatch)


def snapshot(home: Path, skip: Path | None = None) -> dict[str, str]:
    """Every path under `home` (but `skip` and what it holds): a link's target, a file's text, or
    `dir`."""
    found: dict[str, str] = {}
    for folder, dirs, files in os.walk(home):
        here = Path(folder)
        dirs[:] = [d for d in dirs if here / d != skip and d != "__pycache__"]
        for name in [*dirs, *files]:
            path = here / name
            if path.is_symlink():
                found[str(path)] = f"-> {os.readlink(path)}"
            elif path.is_dir():
                found[str(path)] = "dir"
            else:
                found[str(path)] = path.read_bytes().decode("utf-8", errors="replace")
    return found


def run_install(tag: str = "v0.2.0") -> int:
    return install.main(["install", tag])


# A first install


def test_a_first_install_builds_the_regular_image_swaps_and_links(
    staged: install.Paths, fake_docker: FakeDocker, capsys: pytest.CaptureFixture[str]
) -> None:
    code = run_install("v0.1.0")

    out = capsys.readouterr().out
    assert code == 0
    assert (staged.dest / "INSTALLED").read_text(encoding="utf-8") == "v0.1.0\n"
    assert not staged.new.exists()
    assert [call[-2] for call in fake_docker.calls_of("build")] == [REGULAR]
    assert fake_docker.images() == [REGULAR]
    assert os.readlink(staged.link) == str(staged.dest / "bin" / "convert-to-markdown")
    assert staged.link.resolve() == (staged.dest / "bin" / "convert-to-markdown").resolve()
    assert out.splitlines()[0] == "installed v0.1.0"
    assert PATH_LINE in out


def test_a_first_install_writes_only_the_installation_and_its_link(
    staged: install.Paths, isolated: Path
) -> None:
    assert run_install() == install.OK

    written = {path for path in snapshot(isolated) if not path.startswith(f"{staged.dest}/")}
    assert written == {
        str(isolated / ".local"),
        str(isolated / ".local" / "share"),
        str(staged.dest),
        str(isolated / ".local" / "bin"),
        str(staged.link),
    }


def test_with_the_link_folder_on_path_no_path_line_is_printed(
    staged: install.Paths, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("PATH", f"{staged.link.parent}/{os.pathsep}{os.environ['PATH']}")

    assert run_install() == install.OK

    assert PATH_LINE not in capsys.readouterr().out


def test_a_broken_link_with_our_target_works_after_the_install(staged: install.Paths) -> None:
    staged.link.parent.mkdir(parents=True)
    staged.link.symlink_to(staged.dest / "bin" / "convert-to-markdown")

    assert run_install() == install.OK

    assert staged.link.resolve() == (staged.dest / "bin" / "convert-to-markdown").resolve()


def test_a_home_with_a_space_works(
    tmp_path: Path,
    fake_docker: FakeDocker,
    release_tar: bytes,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    home = tmp_path / "my home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    paths = stage(home, release_tar, monkeypatch)

    assert run_install() == install.OK

    assert (paths.dest / "INSTALLED").read_text(encoding="utf-8") == "v0.2.0\n"
    assert fake_docker.images() == [REGULAR]


# A re-install


def test_a_reinstall_builds_nothing_and_reports_the_old_version(
    reinstall: install.Paths, fake_docker: FakeDocker, capsys: pytest.CaptureFixture[str]
) -> None:
    capsys.readouterr()

    assert run_install() == install.OK

    assert capsys.readouterr().out.splitlines()[0] == "installed v0.2.0 (was v0.1.0)"
    assert len(fake_docker.calls_of("build")) == 1
    assert (reinstall.dest / "INSTALLED").read_text(encoding="utf-8") == "v0.2.0\n"
    assert not reinstall.new.exists()
    assert not reinstall.old.exists()


def test_a_reinstall_prunes_only_older_regular_images(
    reinstall: install.Paths, fake_docker: FakeDocker
) -> None:
    fake_docker.add_image(f"{docker.REPOSITORY}:0.1.9")
    fake_docker.add_image(f"{docker.REPOSITORY}:0.1.8")
    fake_docker.add_image(f"{docker.DEV_REPOSITORY}:0.1.9")
    fake_docker.add_image(DEV)
    fake_docker.add_image(f"{docker.REPOSITORY}:unlabeled", labeled=False)
    fake_docker.add_image("other:1")

    assert run_install() == install.OK

    kept = [REGULAR, DEV, f"{docker.DEV_REPOSITORY}:0.1.9", f"{docker.REPOSITORY}:unlabeled"]
    assert fake_docker.images() == sorted([*kept, "other:1"])


def test_an_image_in_use_is_kept_with_a_warning_and_exit_0(
    reinstall: install.Paths,
    fake_docker: FakeDocker,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    old = f"{docker.REPOSITORY}:0.1.9"
    fake_docker.add_image(old)
    monkeypatch.setenv("FAKE_DOCKER_IN_USE", old)

    assert run_install() == install.OK

    assert old in fake_docker.images()
    assert f"warning: kept {old}" in capsys.readouterr().err


def test_an_old_installed_marker_that_is_no_tag_is_not_printed(
    reinstall: install.Paths, capsys: pytest.CaptureFixture[str]
) -> None:
    (reinstall.dest / "INSTALLED").write_text("v0.1.0\x1b]52;c;eA==\x07\n", encoding="utf-8")
    capsys.readouterr()

    assert run_install() == install.OK

    assert capsys.readouterr().out.splitlines()[0] == "installed v0.2.0"


def test_a_release_unpacked_elsewhere_exits_2_touching_nothing(
    staged: install.Paths,
    tmp_path: Path,
    fake_docker: FakeDocker,
    release_tar: bytes,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    stage(tmp_path / "elsewhere", release_tar, monkeypatch)
    before = snapshot(tmp_path)

    assert run_install() == install.REFUSED

    assert snapshot(tmp_path) == before
    assert fake_docker.calls() == []


def test_a_leftover_dest_old_is_removed(reinstall: install.Paths) -> None:
    reinstall.old.mkdir()
    (reinstall.old / "leftover").write_text("x")

    assert run_install() == install.OK

    assert not reinstall.old.exists()


# Refusals before the own root is proven: DEST.new stays


@pytest.mark.parametrize(
    "argv",
    [
        ["install"],
        ["install", "0.2.0"],
        ["install", "v0.2"],
        ["install", "v0.2.0-rc1"],
        ["install", "v0.2.0\n"],
        ["install", "v0.2.0", "extra"],
        ["update", "v0.2.0"],
        [],
    ],
)
def test_bad_arguments_exit_2_touching_nothing(
    staged: install.Paths,
    isolated: Path,
    fake_docker: FakeDocker,
    capsys: pytest.CaptureFixture[str],
    argv: list[str],
) -> None:
    before = snapshot(isolated)

    assert install.main(argv) == install.REFUSED

    assert snapshot(isolated) == before
    assert fake_docker.calls() == []
    assert "convert-to-markdown install: error:" in capsys.readouterr().err


@pytest.mark.parametrize("home", [None, "", "home"])
def test_no_absolute_home_exits_2_touching_nothing(
    staged: install.Paths,
    isolated: Path,
    fake_docker: FakeDocker,
    monkeypatch: pytest.MonkeyPatch,
    home: str | None,
) -> None:
    # From the folder holding `isolated`, a relative HOME "home" would find DEST.new.
    monkeypatch.chdir(isolated.parent)
    before = snapshot(isolated)
    if home is None:
        monkeypatch.delenv("HOME")
    else:
        monkeypatch.setenv("HOME", home)

    assert run_install() == install.REFUSED

    assert snapshot(isolated) == before
    assert fake_docker.calls() == []


def test_an_own_root_other_than_dest_new_exits_2_touching_nothing(
    staged: install.Paths,
    isolated: Path,
    fake_docker: FakeDocker,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(install, "ROOT", PROJECT)
    before = snapshot(isolated)

    assert run_install() == install.REFUSED

    assert snapshot(isolated) == before
    assert fake_docker.calls() == []
    assert "make install" in capsys.readouterr().err


def test_a_git_folder_in_the_own_root_exits_2_touching_nothing(
    staged: install.Paths, isolated: Path, fake_docker: FakeDocker
) -> None:
    (staged.new / ".git").mkdir()
    before = snapshot(isolated)

    assert run_install() == install.REFUSED

    assert snapshot(isolated) == before
    assert fake_docker.calls() == []


def test_a_dest_new_that_is_a_link_to_the_own_root_exits_2_following_nothing(
    isolated: Path,
    fake_docker: FakeDocker,
    release_tar: bytes,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # A clone (or anything) linked in as DEST.new: its resolved root is not DEST.new itself.
    real = stage(tmp_path / "elsewhere", release_tar, monkeypatch).new
    paths = install.paths(isolated)
    paths.new.parent.mkdir(parents=True)
    paths.new.symlink_to(real)
    before = snapshot(tmp_path)

    assert run_install() == install.REFUSED

    assert snapshot(tmp_path) == before
    assert fake_docker.calls() == []


def test_the_install_script_in_a_clone_refuses_and_moves_nothing(
    isolated: Path, fake_docker: FakeDocker
) -> None:
    before = snapshot(isolated)

    result = subprocess.run(
        [str(PROJECT / "install"), "v0.2.0"], capture_output=True, text=True, check=False
    )

    assert result.returncode == install.REFUSED
    assert "make install" in result.stderr
    assert snapshot(isolated) == before
    assert (PROJECT / "bin" / "convert-to-markdown").is_file()


# Refusals after the own root is proven: DEST.new goes, nothing else changes


def make_foreign_link(paths: install.Paths, tmp_path: Path) -> None:
    paths.link.parent.mkdir(parents=True)
    (tmp_path / "theirs").write_text("someone else's")
    paths.link.symlink_to(tmp_path / "theirs")


def make_broken_foreign_link(paths: install.Paths, tmp_path: Path) -> None:
    paths.link.parent.mkdir(parents=True)
    paths.link.symlink_to(tmp_path / "gone")


def make_file_at_link(paths: install.Paths, tmp_path: Path) -> None:
    paths.link.parent.mkdir(parents=True)
    paths.link.write_text("#!/bin/sh\n")


def make_folder_at_link(paths: install.Paths, tmp_path: Path) -> None:
    paths.link.mkdir(parents=True)


def make_foreign_dest(paths: install.Paths, tmp_path: Path) -> None:
    paths.dest.mkdir()
    (paths.dest / "notes.txt").write_text("mine")


def make_dest_link(paths: install.Paths, tmp_path: Path) -> None:
    (tmp_path / "real-dest").mkdir()
    (tmp_path / "real-dest" / "INSTALLED").write_text("v0.1.0\n")
    paths.dest.symlink_to(tmp_path / "real-dest")


def make_dest_old_link(paths: install.Paths, tmp_path: Path) -> None:
    (tmp_path / "precious").mkdir()
    (tmp_path / "precious" / "data").write_text("keep me")
    paths.old.symlink_to(tmp_path / "precious")


def make_dest_old_file(paths: install.Paths, tmp_path: Path) -> None:
    paths.old.write_text("a file")


@pytest.mark.parametrize(
    "arrange",
    [
        make_foreign_link,
        make_broken_foreign_link,
        make_file_at_link,
        make_folder_at_link,
        make_foreign_dest,
        make_dest_link,
        make_dest_old_link,
        make_dest_old_file,
    ],
)
def test_a_refusal_removes_dest_new_and_changes_nothing_else(
    staged: install.Paths,
    tmp_path: Path,
    fake_docker: FakeDocker,
    capsys: pytest.CaptureFixture[str],
    arrange: Callable[[install.Paths, Path], None],
) -> None:
    arrange(staged, tmp_path)
    before = snapshot(tmp_path, skip=staged.new)

    assert run_install() == install.REFUSED

    assert not os.path.lexists(staged.new)
    assert snapshot(tmp_path) == before
    assert fake_docker.calls() == []
    assert "convert-to-markdown install: error:" in capsys.readouterr().err


# Failures and interruptions before the swap keep the old installation


def test_a_failed_build_keeps_the_old_installation_and_its_image(
    reinstall: install.Paths,
    fake_docker: FakeDocker,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("FAKE_DOCKER_INSPECT", "missing")
    monkeypatch.setenv("FAKE_DOCKER_BUILD", "fail")
    before = snapshot(reinstall.dest.parent, skip=reinstall.new)

    assert run_install() == install.FAILED

    assert not reinstall.new.exists()
    assert snapshot(reinstall.dest.parent) == before
    assert fake_docker.images() == [REGULAR]
    assert fake_docker.calls_of("image")[-1][:2] == ["image", "inspect"]
    assert "convert-to-markdown install: error:" in capsys.readouterr().err


def test_ctrl_c_during_the_build_exits_130_keeping_the_old_installation(
    reinstall: install.Paths, fake_docker: FakeDocker, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FAKE_DOCKER_INSPECT", "missing")
    monkeypatch.setenv("FAKE_DOCKER_BUILD", f"interrupt:{os.getpid()}")
    before = snapshot(reinstall.dest.parent, skip=reinstall.new)

    assert run_install() == install.INTERRUPTED

    assert not reinstall.new.exists()
    assert snapshot(reinstall.dest.parent) == before


def test_ctrl_c_between_the_two_renames_cannot_split_the_swap(
    reinstall: install.Paths, monkeypatch: pytest.MonkeyPatch
) -> None:
    rename = os.rename

    def interrupted_rename(src: Path, dst: Path) -> None:
        rename(src, dst)
        if Path(src) == reinstall.dest:
            os.kill(os.getpid(), signal.SIGINT)

    monkeypatch.setattr(os, "rename", interrupted_rename)

    assert run_install() == install.OK

    assert (reinstall.dest / "INSTALLED").read_text(encoding="utf-8") == "v0.2.0\n"
    assert signal.getsignal(signal.SIGINT) is signal.default_int_handler


def test_a_failed_second_rename_moves_the_old_installation_back(
    reinstall: install.Paths,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    rename = os.rename

    def failing_rename(src: Path, dst: Path) -> None:
        if Path(src) == reinstall.new:
            raise OSError(5, "Input/output error", str(src))
        rename(src, dst)

    monkeypatch.setattr(os, "rename", failing_rename)

    assert run_install() == install.FAILED

    assert (reinstall.dest / "INSTALLED").read_text(encoding="utf-8") == "v0.1.0\n"
    assert not reinstall.old.exists()
    assert "convert-to-markdown install: error:" in capsys.readouterr().err


def test_when_moving_back_fails_too_the_message_gives_the_mv_command(
    reinstall: install.Paths,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    rename = os.rename

    def failing_rename(src: Path, dst: Path) -> None:
        if Path(src) != reinstall.dest:
            raise OSError(5, "Input/output error", str(src))
        rename(src, dst)

    monkeypatch.setattr(os, "rename", failing_rename)

    assert run_install() == install.FAILED

    mv = f"mv {shlex.quote(str(reinstall.old))} {shlex.quote(str(reinstall.dest))}"
    assert mv in capsys.readouterr().err


# Uninstall


@pytest.fixture
def installed(
    isolated: Path, fake_docker: FakeDocker, release_tar: bytes, monkeypatch: pytest.MonkeyPatch
) -> install.Paths:
    """v0.1.0 installed, with its image, and the installation's own uninstall about to run."""
    paths = stage(isolated, release_tar, monkeypatch)
    assert install.main(["install", "v0.1.0"]) == install.OK
    monkeypatch.setattr(install, "ROOT", paths.dest)
    return paths


def run_uninstall() -> int:
    return install.main(["uninstall"])


def test_uninstall_removes_the_link_the_installation_and_every_regular_image(
    installed: install.Paths, fake_docker: FakeDocker, capsys: pytest.CaptureFixture[str]
) -> None:
    fake_docker.add_image(f"{docker.REPOSITORY}:0.1.9")
    fake_docker.add_image(DEV)
    fake_docker.add_image(f"{docker.REPOSITORY}:unlabeled", labeled=False)
    fake_docker.add_image("other:1")
    capsys.readouterr()

    assert run_uninstall() == install.OK

    assert not os.path.lexists(installed.link)
    assert not os.path.lexists(installed.dest)
    assert fake_docker.images() == sorted([DEV, f"{docker.REPOSITORY}:unlabeled", "other:1"])
    out = capsys.readouterr().out
    assert out.splitlines()[0] == "uninstalled v0.1.0"
    assert "docker builder prune" in out


def test_uninstall_leaves_only_the_parent_folders(installed: install.Paths, isolated: Path) -> None:
    installed.new.mkdir()
    installed.old.mkdir()
    (installed.old / "leftover").write_text("x")

    assert run_uninstall() == install.OK

    assert set(snapshot(isolated)) == {
        str(isolated / ".local"),
        str(isolated / ".local" / "share"),
        str(isolated / ".local" / "bin"),
    }


def test_uninstall_removes_a_broken_link_with_our_target(installed: install.Paths) -> None:
    (installed.dest / "bin" / "convert-to-markdown").unlink()
    assert not installed.link.exists()

    assert run_uninstall() == install.OK

    assert not os.path.lexists(installed.link)


def test_uninstall_with_no_link_works(installed: install.Paths) -> None:
    installed.link.unlink()

    assert run_uninstall() == install.OK

    assert not os.path.lexists(installed.dest)


@pytest.mark.parametrize(
    "arrange", [make_foreign_link, make_broken_foreign_link, make_file_at_link, make_folder_at_link]
)
def test_uninstall_refuses_a_foreign_link_touching_nothing(
    installed: install.Paths,
    tmp_path: Path,
    fake_docker: FakeDocker,
    capsys: pytest.CaptureFixture[str],
    arrange: Callable[[install.Paths, Path], None],
) -> None:
    installed.link.unlink()
    installed.link.parent.rmdir()
    arrange(installed, tmp_path)
    calls = len(fake_docker.calls())
    before = snapshot(tmp_path)

    assert run_uninstall() == install.REFUSED

    assert snapshot(tmp_path) == before
    assert len(fake_docker.calls()) == calls
    assert fake_docker.images() == [REGULAR]
    assert "convert-to-markdown uninstall: error:" in capsys.readouterr().err


@pytest.mark.parametrize("arrange", [make_dest_old_link, make_dest_old_file])
def test_uninstall_refuses_a_dest_old_that_is_no_folder_touching_nothing(
    installed: install.Paths,
    tmp_path: Path,
    fake_docker: FakeDocker,
    arrange: Callable[[install.Paths, Path], None],
) -> None:
    arrange(installed, tmp_path)
    before = snapshot(tmp_path)

    assert run_uninstall() == install.REFUSED

    assert snapshot(tmp_path) == before
    assert fake_docker.images() == [REGULAR]


def test_uninstall_refuses_a_dest_new_that_is_a_link_touching_nothing(
    installed: install.Paths, tmp_path: Path, fake_docker: FakeDocker
) -> None:
    (tmp_path / "precious").mkdir()
    (tmp_path / "precious" / "data").write_text("keep me")
    installed.new.symlink_to(tmp_path / "precious")
    before = snapshot(tmp_path)

    assert run_uninstall() == install.REFUSED

    assert snapshot(tmp_path) == before
    assert fake_docker.images() == [REGULAR]


def test_uninstall_from_an_own_root_other_than_dest_refuses_touching_nothing(
    installed: install.Paths,
    tmp_path: Path,
    fake_docker: FakeDocker,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(install, "ROOT", PROJECT)
    before = snapshot(tmp_path)

    assert run_uninstall() == install.REFUSED

    assert snapshot(tmp_path) == before
    assert fake_docker.images() == [REGULAR]
    assert "convert-to-markdown uninstall: error:" in capsys.readouterr().err


def test_uninstall_from_an_installation_elsewhere_refuses_touching_nothing(
    installed: install.Paths,
    tmp_path: Path,
    fake_docker: FakeDocker,
    release_tar: bytes,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    elsewhere = stage(tmp_path / "elsewhere", release_tar, monkeypatch).new
    (elsewhere / "INSTALLED").write_text("v0.1.0\n")
    before = snapshot(tmp_path)

    assert run_uninstall() == install.REFUSED

    assert snapshot(tmp_path) == before
    assert fake_docker.images() == [REGULAR]


def test_uninstall_refuses_a_dest_without_installed_touching_nothing(
    installed: install.Paths, tmp_path: Path, fake_docker: FakeDocker
) -> None:
    (installed.dest / "INSTALLED").unlink()
    before = snapshot(tmp_path)

    assert run_uninstall() == install.REFUSED

    assert snapshot(tmp_path) == before
    assert fake_docker.images() == [REGULAR]


def test_uninstall_refuses_an_installed_marker_that_is_a_link(
    installed: install.Paths, tmp_path: Path, fake_docker: FakeDocker
) -> None:
    marker = installed.dest / "INSTALLED"
    (tmp_path / "marker").write_text("v0.1.0\n")
    marker.unlink()
    marker.symlink_to(tmp_path / "marker")
    before = snapshot(tmp_path)

    assert run_uninstall() == install.REFUSED

    assert snapshot(tmp_path) == before


@pytest.mark.parametrize("home", [None, "", "home"])
def test_uninstall_with_no_absolute_home_refuses_touching_nothing(
    installed: install.Paths,
    tmp_path: Path,
    isolated: Path,
    monkeypatch: pytest.MonkeyPatch,
    home: str | None,
) -> None:
    monkeypatch.chdir(isolated.parent)
    before = snapshot(tmp_path)
    if home is None:
        monkeypatch.delenv("HOME")
    else:
        monkeypatch.setenv("HOME", home)

    assert run_uninstall() == install.REFUSED

    assert snapshot(tmp_path) == before


def test_uninstall_with_an_argument_refuses_touching_nothing(
    installed: install.Paths, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    before = snapshot(tmp_path)

    assert install.main(["uninstall", "v0.1.0"]) == install.REFUSED

    assert snapshot(tmp_path) == before
    assert "convert-to-markdown uninstall: error: usage: uninstall" in capsys.readouterr().err


def test_uninstall_with_no_docker_removes_the_rest_and_exits_0(
    installed: install.Paths, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    empty = tmp_path / "empty-bin"
    empty.mkdir()
    monkeypatch.setenv("PATH", str(empty))

    assert run_uninstall() == install.OK

    assert not os.path.lexists(installed.link)
    assert not os.path.lexists(installed.dest)


def test_a_stopped_daemon_exits_1_keeping_dest_and_a_rerun_finishes(
    installed: install.Paths,
    fake_docker: FakeDocker,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("FAKE_DOCKER_DAEMON", "down")

    assert run_uninstall() == install.FAILED

    assert (installed.dest / "INSTALLED").is_file()
    assert "convert-to-markdown uninstall: error:" in capsys.readouterr().err
    monkeypatch.delenv("FAKE_DOCKER_DAEMON")

    assert run_uninstall() == install.OK

    assert not os.path.lexists(installed.dest)
    assert fake_docker.images() == []


def test_an_image_in_use_exits_1_keeping_dest_and_a_rerun_finishes(
    installed: install.Paths,
    fake_docker: FakeDocker,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("FAKE_DOCKER_IN_USE", REGULAR)

    assert run_uninstall() == install.FAILED

    assert (installed.dest / "INSTALLED").is_file()
    assert fake_docker.images() == [REGULAR]
    err = capsys.readouterr().err
    assert f"convert-to-markdown uninstall: error: kept {REGULAR}" in err
    assert shlex.quote(str(installed.dest / "uninstall")) in err
    monkeypatch.delenv("FAKE_DOCKER_IN_USE")

    assert run_uninstall() == install.OK

    assert not os.path.lexists(installed.dest)
    assert fake_docker.images() == []


def test_ctrl_c_during_uninstall_exits_130(
    installed: install.Paths, monkeypatch: pytest.MonkeyPatch
) -> None:
    def interrupted(repository: str, keep: str | None) -> list[str]:
        raise KeyboardInterrupt

    monkeypatch.setattr(docker, "remove_images", interrupted)

    assert run_uninstall() == install.INTERRUPTED

    assert (installed.dest / "INSTALLED").is_file()


def test_the_uninstall_script_in_a_clone_refuses_and_removes_nothing(
    isolated: Path, fake_docker: FakeDocker
) -> None:
    before = snapshot(isolated)

    result = subprocess.run(
        [str(PROJECT / "uninstall")], capture_output=True, text=True, check=False
    )

    assert result.returncode == install.REFUSED
    assert "convert-to-markdown uninstall: error:" in result.stderr
    assert snapshot(isolated) == before
    assert fake_docker.calls() == []
    assert (PROJECT / "bin" / "convert-to-markdown").is_file()

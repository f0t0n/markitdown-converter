"""The installer and uninstaller (SPEC.md, Install, update, uninstall; Testing Strategy, Install).

`install.main` runs in-process, so coverage counts, from a `DEST.new` unpacked from `git archive`
of the index: `install.ROOT` is pointed at it, as the shipped `install` script's own root would
be. Its `--prepare` runs the unpacked `bin/convert-to-markdown` against the fake docker. HOME is
in tmp_path, so every path the installer touches is in there too.
"""

import io
import os
import re
import shlex
import shutil
import signal
import subprocess
import tarfile
import time
from collections.abc import Callable
from pathlib import Path

import pytest

import docker
import install
from conftest import PROJECT, FakeCurl, FakeDocker, FakeGh, TempRepo
from fake_docker import load_images, save_images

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


def test_a_foreign_image_at_the_tag_fails_keeping_the_old_installation(
    reinstall: install.Paths, fake_docker: FakeDocker, capfd: pytest.CaptureFixture[str]
) -> None:
    # Someone tags another image as the regular one after the install (`docker tag`).
    images = load_images(fake_docker.state)
    for image in images:
        image["tags"] = [tag for tag in image["tags"] if tag != REGULAR]
    save_images(fake_docker.state, images)
    foreign = fake_docker.add_image(REGULAR, image_id="sha256:foreign", labeled=False)
    before = snapshot(reinstall.dest.parent, skip=reinstall.new)
    builds = fake_docker.calls_of("build")

    assert run_install() == install.FAILED

    assert not reinstall.new.exists()
    assert snapshot(reinstall.dest.parent) == before
    assert fake_docker.calls_of("build") == builds
    assert fake_docker.images() == [REGULAR]
    assert foreign in fake_docker.image_ids()
    assert f"then clear the tag with: docker image rm {REGULAR}" in capfd.readouterr().err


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


# make install, update and uninstall, as subprocesses (Success Criteria 15, 16): a clone of a
# release repo whose origin is a local bare repo, so nothing reaches the network

MAKE = shutil.which("make") or "make"
NEW_VERSION = "0.1.11"


@pytest.fixture
def released(
    temp_repo: TempRepo, fake_docker: FakeDocker, release_tar: bytes, tmp_path: Path
) -> TempRepo:
    """The clone: the release's files and the Makefile, tagged v0.1.0 and pushed to origin."""
    with tarfile.open(fileobj=io.BytesIO(release_tar)) as archive:
        archive.extractall(temp_repo.path, filter="data")
    origin = tmp_path / "origin.git"
    temp_repo.git("init", "-q", "--bare", "-b", "main", str(origin))
    temp_repo.git("remote", "add", "origin", str(origin))
    release(temp_repo, "v0.1.0")
    return temp_repo


def release(repo: TempRepo, tag: str, version: str = VERSION, push: bool = True) -> None:
    """Commit a release pinning markitdown `version` and tag it; push main and the tag."""
    source = repo.path / "lib" / "docker.py"
    pinned = f'MARKITDOWN_VERSION = "{VERSION}"'
    text = source.read_text(encoding="utf-8")
    assert pinned in text or f'MARKITDOWN_VERSION = "{NEW_VERSION}"' in text
    text = re.sub(r'MARKITDOWN_VERSION = "[^"]*"', f'MARKITDOWN_VERSION = "{version}"', text)
    source.write_text(text, encoding="utf-8")
    with (repo.path / "README.md").open("a", encoding="utf-8") as readme:
        readme.write(f"\n{tag}\n")
    repo.git("add", "-A")
    repo.git("commit", "-q", "-m", tag)
    repo.git("tag", tag)
    if push:
        repo.git("push", "-q", "origin", "main", tag)


def other_clone(repo: TempRepo, tmp_path: Path) -> TempRepo:
    """A second clone of origin, from which a newer release is pushed (as from another machine)."""
    other = TempRepo(tmp_path / "other", repo.empty_config)
    repo.git("clone", "-q", str(tmp_path / "origin.git"), str(other.path))
    other.git("config", "user.name", "Test")
    other.git("config", "user.email", "test@example.invalid")
    return other


def make_in(repo: TempRepo, target: str) -> subprocess.CompletedProcess[str]:
    """Run a target in the clone. Under `make test` the outer make's flags would reach it."""
    env = {
        k: v
        for k, v in repo.env().items()
        if k not in {"MAKEFLAGS", "MFLAGS", "MAKELEVEL", "MAKEOVERRIDES"}
    }
    return subprocess.run(
        [MAKE, "-f", "Makefile", "--no-print-directory", target],
        cwd=repo.path,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def no_pull_or_no_cache(fake_docker: FakeDocker) -> bool:
    return not any(
        flag in call for call in fake_docker.calls_of("build") for flag in ("--pull", "--no-cache")
    )


def test_make_install_installs_the_newest_pushed_tag(
    released: TempRepo, fake_docker: FakeDocker, isolated: Path
) -> None:
    release(released, "v0.2.0", NEW_VERSION)
    paths = install.paths(isolated)

    result = make_in(released, "install")

    assert result.returncode == 0, result.stderr
    assert (paths.dest / "INSTALLED").read_text(encoding="utf-8") == "v0.2.0\n"
    assert os.readlink(paths.link) == paths.link_target
    assert not os.path.lexists(paths.new)
    assert [call[-2] for call in fake_docker.calls_of("build")] == [
        f"{docker.REPOSITORY}:{NEW_VERSION}"
    ]
    assert "installed v0.2.0" in result.stdout.splitlines()


def test_make_install_orders_tags_by_number_not_text(released: TempRepo, isolated: Path) -> None:
    release(released, "v0.10.0")
    release(released, "v0.9.0")

    result = make_in(released, "install")

    assert result.returncode == 0, result.stderr
    installed = install.paths(isolated).dest / "INSTALLED"
    assert installed.read_text(encoding="utf-8") == "v0.10.0\n"


def test_make_install_ignores_a_tag_not_on_origin_main(released: TempRepo, isolated: Path) -> None:
    release(released, "v0.2.0", NEW_VERSION, push=False)

    result = make_in(released, "install")

    assert result.returncode == 0, result.stderr
    installed = install.paths(isolated).dest / "INSTALLED"
    assert installed.read_text(encoding="utf-8") == "v0.1.0\n"


def test_make_install_ignores_a_local_branch_named_origin_main(
    released: TempRepo, isolated: Path
) -> None:
    release(released, "v0.2.0", NEW_VERSION, push=False)
    released.git("branch", "origin/main")

    result = make_in(released, "install")

    assert result.returncode == 0, result.stderr
    installed = install.paths(isolated).dest / "INSTALLED"
    assert installed.read_text(encoding="utf-8") == "v0.1.0\n"


def test_make_install_ignores_a_tag_that_is_no_release(released: TempRepo, isolated: Path) -> None:
    release(released, "v0.2.0.1")

    result = make_in(released, "install")

    assert result.returncode == 0, result.stderr
    installed = install.paths(isolated).dest / "INSTALLED"
    assert installed.read_text(encoding="utf-8") == "v0.1.0\n"


def test_make_install_with_no_pushed_tag_refuses_creating_nothing(
    temp_repo: TempRepo, fake_docker: FakeDocker, release_tar: bytes, isolated: Path, tmp_path: Path
) -> None:
    origin = tmp_path / "origin.git"
    temp_repo.git("init", "-q", "--bare", "-b", "main", str(origin))
    temp_repo.git("remote", "add", "origin", str(origin))
    temp_repo.git("push", "-q", "origin", "main")
    with tarfile.open(fileobj=io.BytesIO(release_tar)) as archive:
        archive.extractall(temp_repo.path, filter="data")
    release(temp_repo, "v0.1.0", push=False)
    before = snapshot(isolated)

    result = make_in(temp_repo, "install")

    assert result.returncode != 0
    assert "no release yet" in result.stderr
    assert snapshot(isolated) == before
    assert fake_docker.calls() == []


def test_make_install_refuses_a_leftover_dest_new_with_the_rm_hint(
    released: TempRepo, fake_docker: FakeDocker, isolated: Path
) -> None:
    paths = install.paths(isolated)
    paths.new.mkdir(parents=True)
    (paths.new / "partial").write_text("from an earlier try")
    before = snapshot(isolated)

    result = make_in(released, "install")

    assert result.returncode != 0
    assert f"rm -r '{paths.new}'" in result.stderr
    assert snapshot(isolated) == before
    assert fake_docker.calls() == []


def test_make_install_refuses_a_release_without_its_install_script(
    released: TempRepo, fake_docker: FakeDocker, isolated: Path
) -> None:
    released.git("rm", "-q", "install")
    release(released, "v0.2.0")
    paths = install.paths(isolated)

    result = make_in(released, "install")

    assert result.returncode != 0
    assert "v0.2.0" in result.stderr
    assert f"rm -r '{paths.new}'" in result.stderr
    assert not os.path.lexists(paths.dest)
    assert fake_docker.calls() == []


def test_make_update_fetches_and_moves_to_the_new_version_with_one_build(
    released: TempRepo, fake_docker: FakeDocker, isolated: Path, tmp_path: Path
) -> None:
    assert make_in(released, "install").returncode == 0
    release(other_clone(released, tmp_path), "v0.2.0", NEW_VERSION)
    builds_before = len(fake_docker.calls_of("build"))

    result = make_in(released, "update")

    assert result.returncode == 0, result.stderr
    paths = install.paths(isolated)
    assert (paths.dest / "INSTALLED").read_text(encoding="utf-8") == "v0.2.0\n"
    new_builds = fake_docker.calls_of("build")[builds_before:]
    assert [call[-2] for call in new_builds] == [f"{docker.REPOSITORY}:{NEW_VERSION}"]
    assert fake_docker.images() == [f"{docker.REPOSITORY}:{NEW_VERSION}"]
    assert no_pull_or_no_cache(fake_docker)
    assert "installed v0.2.0 (was v0.1.0)" in result.stdout.splitlines()


def test_make_update_with_the_same_version_builds_nothing_and_still_prunes(
    released: TempRepo, fake_docker: FakeDocker, isolated: Path, tmp_path: Path
) -> None:
    assert make_in(released, "install").returncode == 0
    fake_docker.add_image(f"{docker.REPOSITORY}:0.1.9")
    release(other_clone(released, tmp_path), "v0.1.1")
    builds_before = len(fake_docker.calls_of("build"))

    result = make_in(released, "update")

    assert result.returncode == 0, result.stderr
    paths = install.paths(isolated)
    assert (paths.dest / "INSTALLED").read_text(encoding="utf-8") == "v0.1.1\n"
    assert fake_docker.calls_of("build")[builds_before:] == []
    assert fake_docker.images() == [REGULAR]
    assert no_pull_or_no_cache(fake_docker)


def test_make_uninstall_runs_the_installations_uninstall(
    released: TempRepo, fake_docker: FakeDocker, isolated: Path
) -> None:
    assert make_in(released, "install").returncode == 0
    fake_docker.add_image(DEV)

    result = make_in(released, "uninstall")

    assert result.returncode == 0, result.stderr
    paths = install.paths(isolated)
    assert not os.path.lexists(paths.dest)
    assert not os.path.lexists(paths.link)
    assert fake_docker.images() == [DEV]
    assert "uninstalled v0.1.0" in result.stdout.splitlines()


def test_make_uninstall_with_nothing_installed_exits_0(
    released: TempRepo, fake_docker: FakeDocker, isolated: Path
) -> None:
    before = snapshot(isolated)

    result = make_in(released, "uninstall")

    assert result.returncode == 0, result.stderr
    assert "not installed" in result.stdout
    assert snapshot(isolated) == before
    assert fake_docker.calls() == []


# README's two install lines (Success Criterion 18), each extracted from README as written and run
# with sh -c, against the fake gh or curl serving the release repo's tags as GitHub's tarballs

GH_TOKEN_LIKE = re.compile(r"\bgh[opsur]_[A-Za-z0-9]+|\bgithub_pat_[A-Za-z0-9_]+")
GH_LINE = "gh release download"
CURL_LINE = "archive/refs/tags"


def readme_one_liner(holding: str) -> str:
    """The one line of README's sh blocks that holds `holding`."""
    readme = (PROJECT / "README.md").read_text(encoding="utf-8")
    blocks = re.findall(r"^```sh\n(.*?)^```$", readme, flags=re.MULTILINE | re.DOTALL)
    lines = [line for block in blocks for line in block.splitlines() if holding in line]
    assert len(lines) == 1, lines
    return lines[0]


def run_one_liner(
    cwd: Path, extra_env: dict[str, str] | None = None, holding: str = GH_LINE
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["sh", "-c", readme_one_liner(holding)],
        cwd=cwd,
        env=os.environ | (extra_env or {}),
        capture_output=True,
        text=True,
        check=False,
    )


def test_the_readme_one_liner_installs_the_newest_release(
    released: TempRepo, fake_gh: FakeGh, fake_docker: FakeDocker, isolated: Path, tmp_path: Path
) -> None:
    fake_gh.publish(released, "v0.1.0")
    paths = install.paths(isolated)

    result = run_one_liner(tmp_path)

    assert result.returncode == 0, result.stderr
    assert (paths.dest / "INSTALLED").read_text(encoding="utf-8") == "v0.1.0\n"
    assert os.readlink(paths.link) == paths.link_target
    assert not os.path.lexists(paths.new)
    assert [call[-2] for call in fake_docker.calls_of("build")] == [REGULAR]
    assert "installed v0.1.0" in result.stdout.splitlines()
    repo = "f0t0n/markitdown-converter"
    assert fake_gh.calls() == [
        ["release", "view", "-R", repo, "--json", "tagName", "-q", ".tagName"],
        ["release", "download", "v0.1.0", "-R", repo, "--archive=tar.gz", "-O", "-"],
    ]


def test_a_second_run_of_the_one_liner_updates_with_one_build_and_prunes(
    released: TempRepo, fake_gh: FakeGh, fake_docker: FakeDocker, isolated: Path, tmp_path: Path
) -> None:
    fake_gh.publish(released, "v0.1.0")
    assert run_one_liner(tmp_path).returncode == 0
    release(released, "v0.2.0", NEW_VERSION)
    fake_gh.publish(released, "v0.2.0")
    builds_before = len(fake_docker.calls_of("build"))

    result = run_one_liner(tmp_path)

    assert result.returncode == 0, result.stderr
    paths = install.paths(isolated)
    assert (paths.dest / "INSTALLED").read_text(encoding="utf-8") == "v0.2.0\n"
    new_builds = fake_docker.calls_of("build")[builds_before:]
    assert [call[-2] for call in new_builds] == [f"{docker.REPOSITORY}:{NEW_VERSION}"]
    assert fake_docker.images() == [f"{docker.REPOSITORY}:{NEW_VERSION}"]
    assert no_pull_or_no_cache(fake_docker)
    assert "installed v0.2.0 (was v0.1.0)" in result.stdout.splitlines()


def test_a_failing_download_leaves_an_empty_dest_new_and_the_next_run_gives_the_rm_hint(
    released: TempRepo,
    fake_gh: FakeGh,
    fake_docker: FakeDocker,
    isolated: Path,
    tmp_path: Path,
) -> None:
    fake_gh.publish(released, "v0.1.0")
    paths = install.paths(isolated)

    failed = run_one_liner(tmp_path, {"FAKE_GH_DOWNLOAD": "fail"})

    assert failed.returncode != 0
    assert os.listdir(paths.new) == []
    assert not os.path.lexists(paths.dest)
    assert not os.path.lexists(paths.link)
    assert fake_docker.calls() == []
    calls_before = len(fake_gh.calls())

    rerun = run_one_liner(tmp_path)

    assert rerun.returncode != 0
    assert f"rm -r '{paths.new}'" in rerun.stderr
    assert os.listdir(paths.new) == []
    assert fake_docker.calls() == []
    assert [call[:2] for call in fake_gh.calls()[calls_before:]] == [["release", "view"]]


def test_the_one_liner_puts_no_token_on_gh_command_lines(
    released: TempRepo, fake_gh: FakeGh, fake_docker: FakeDocker, tmp_path: Path
) -> None:
    fake_gh.publish(released, "v0.1.0")
    token = "ghp_" + "a1B2c3D4e5F6g7H8i9J0" * 2

    result = run_one_liner(tmp_path, {"GH_TOKEN": token})

    assert result.returncode == 0, result.stderr
    logged = (fake_gh.state / "argv.jsonl").read_text(encoding="utf-8")
    assert token not in logged
    assert not GH_TOKEN_LIKE.search(logged)


REPO_URL = "https://github.com/f0t0n/markitdown-converter"
LATEST_CALL = [
    *("-fsSL", "--proto", "=https", "-o", "/dev/null", "-w", "%{url_effective}"),
    f"{REPO_URL}/releases/latest",
]


def run_curl_line(
    cwd: Path, extra_env: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    return run_one_liner(cwd, extra_env, holding=CURL_LINE)


def test_the_curl_line_installs_the_newest_release(
    released: TempRepo,
    fake_gh: FakeGh,
    fake_curl: FakeCurl,
    fake_docker: FakeDocker,
    isolated: Path,
) -> None:
    fake_gh.publish(released, "v0.1.0")
    paths = install.paths(isolated)

    result = run_curl_line(isolated)

    assert result.returncode == 0, result.stderr
    assert (paths.dest / "INSTALLED").read_text(encoding="utf-8") == "v0.1.0\n"
    assert os.readlink(paths.link) == paths.link_target
    assert not os.path.lexists(paths.new)
    assert [call[-2] for call in fake_docker.calls_of("build")] == [REGULAR]
    assert "installed v0.1.0" in result.stdout.splitlines()
    assert fake_curl.calls() == [
        LATEST_CALL,
        ["-fsSL", "--proto", "=https", f"{REPO_URL}/archive/refs/tags/v0.1.0.tar.gz"],
    ]
    assert fake_gh.calls() == []


def test_a_second_run_of_the_curl_line_updates_with_one_build_and_prunes(
    released: TempRepo,
    fake_gh: FakeGh,
    fake_curl: FakeCurl,
    fake_docker: FakeDocker,
    isolated: Path,
) -> None:
    fake_gh.publish(released, "v0.1.0")
    assert run_curl_line(isolated).returncode == 0
    release(released, "v0.2.0", NEW_VERSION)
    fake_gh.publish(released, "v0.2.0")
    builds_before = len(fake_docker.calls_of("build"))

    result = run_curl_line(isolated)

    assert result.returncode == 0, result.stderr
    paths = install.paths(isolated)
    assert (paths.dest / "INSTALLED").read_text(encoding="utf-8") == "v0.2.0\n"
    new_builds = fake_docker.calls_of("build")[builds_before:]
    assert [call[-2] for call in new_builds] == [f"{docker.REPOSITORY}:{NEW_VERSION}"]
    assert fake_docker.images() == [f"{docker.REPOSITORY}:{NEW_VERSION}"]
    assert "installed v0.2.0 (was v0.1.0)" in result.stdout.splitlines()


def test_a_failing_curl_download_leaves_an_empty_dest_new_and_the_next_run_gives_the_rm_hint(
    released: TempRepo,
    fake_gh: FakeGh,
    fake_curl: FakeCurl,
    fake_docker: FakeDocker,
    isolated: Path,
) -> None:
    fake_gh.publish(released, "v0.1.0")
    paths = install.paths(isolated)

    failed = run_curl_line(isolated, {"FAKE_CURL_DOWNLOAD": "fail"})

    assert failed.returncode != 0
    assert os.listdir(paths.new) == []
    assert not os.path.lexists(paths.dest)
    assert not os.path.lexists(paths.link)
    assert fake_docker.calls() == []
    calls_before = len(fake_curl.calls())

    rerun = run_curl_line(isolated)

    assert rerun.returncode != 0
    assert f"rm -r '{paths.new}'" in rerun.stderr
    assert os.listdir(paths.new) == []
    assert fake_docker.calls() == []
    assert fake_curl.calls()[calls_before:] == [LATEST_CALL]


def test_the_curl_line_refuses_before_any_write_when_there_is_no_release(
    fake_curl: FakeCurl, fake_docker: FakeDocker, isolated: Path
) -> None:
    before = snapshot(isolated)

    result = run_curl_line(isolated)

    assert result.returncode != 0
    assert f"no release found at {REPO_URL}" in result.stderr
    assert snapshot(isolated) == before
    assert fake_curl.calls() == [LATEST_CALL]
    assert fake_docker.calls() == []


def test_the_curl_line_refuses_a_prerelease_tag_before_any_write(
    released: TempRepo,
    fake_gh: FakeGh,
    fake_curl: FakeCurl,
    fake_docker: FakeDocker,
    isolated: Path,
) -> None:
    release(released, "v1.2.3-rc1")
    fake_gh.publish(released, "v1.2.3-rc1")
    before = snapshot(isolated)

    result = run_curl_line(isolated)

    assert result.returncode != 0
    assert f"no release found at {REPO_URL}" in result.stderr
    assert snapshot(isolated) == before
    assert fake_curl.calls() == [LATEST_CALL]
    assert fake_docker.calls() == []


# install.sh (SPEC-v0.3.0.md), piped into sh as README's command does. Most tests serve a release
# whose `install` is a stand-in script, since they check only what install.sh itself does.

INSTALL_SH = PROJECT / "install.sh"
INSTALL_SH_ERROR = "convert-to-markdown install: error:"
STAND_IN_CODE = 7  # a code install.sh never exits with itself


def run_install_sh(
    cwd: Path, extra_env: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["sh"],
        cwd=cwd,
        env=os.environ | (extra_env or {}),
        input=INSTALL_SH.read_text(encoding="utf-8"),
        capture_output=True,
        text=True,
        check=False,
    )


def publish_stand_in(fake_gh: FakeGh, script: str, name: str = "install") -> None:
    """Make v9.9.9 the newest release, holding `script` as `name`, then a file big enough that
    half of the tarball still holds all of `script`."""
    releases = fake_gh.state / "releases"
    releases.mkdir()
    with tarfile.open(releases / "v9.9.9.tar.gz", "w:gz") as archive:
        for path, content in ((name, script.encode()), ("lib", os.urandom(200_000))):
            member = tarfile.TarInfo(f"markitdown-converter-9.9.9/{path}")
            member.size = len(content)
            member.mode = 0o755
            archive.addfile(member, io.BytesIO(content))
    (fake_gh.state / "latest").write_text("v9.9.9\n", encoding="utf-8")


def test_install_sh_installs_the_newest_release_then_updates_it(
    released: TempRepo,
    fake_gh: FakeGh,
    fake_curl: FakeCurl,
    fake_docker: FakeDocker,
    isolated: Path,
) -> None:
    fake_gh.publish(released, "v0.1.0")
    paths = install.paths(isolated)

    first = run_install_sh(isolated)

    assert first.returncode == 0, first.stderr
    assert "installed v0.1.0" in first.stdout.splitlines()
    assert (paths.dest / "INSTALLED").read_text(encoding="utf-8") == "v0.1.0\n"
    assert os.readlink(paths.link) == paths.link_target
    assert not os.path.lexists(paths.new)
    assert fake_curl.calls() == [
        LATEST_CALL,
        ["-fsSL", "--proto", "=https", f"{REPO_URL}/archive/refs/tags/v0.1.0.tar.gz"],
    ]

    release(released, "v0.2.0", NEW_VERSION)
    fake_gh.publish(released, "v0.2.0")

    second = run_install_sh(isolated)

    assert second.returncode == 0, second.stderr
    assert "installed v0.2.0 (was v0.1.0)" in second.stdout.splitlines()
    assert [call[-2] for call in fake_docker.calls_of("build")] == [
        REGULAR,
        f"{docker.REPOSITORY}:{NEW_VERSION}",
    ]
    assert fake_docker.images() == [f"{docker.REPOSITORY}:{NEW_VERSION}"]


@pytest.mark.parametrize("newest", [None, "v1.2.3-rc1"])
def test_install_sh_refuses_before_any_write_without_a_usable_release(
    fake_gh: FakeGh, fake_curl: FakeCurl, isolated: Path, newest: str | None
) -> None:
    if newest:
        (fake_gh.state / "latest").write_text(f"{newest}\n", encoding="utf-8")

    result = run_install_sh(isolated)

    assert result.returncode == 1
    assert f"{INSTALL_SH_ERROR} no release found at {REPO_URL}" in result.stderr
    assert snapshot(isolated) == {}
    assert fake_curl.calls() == [LATEST_CALL]


def test_install_sh_says_so_when_github_cannot_be_reached_and_writes_nothing(
    fake_curl: FakeCurl, isolated: Path
) -> None:
    result = run_install_sh(isolated, {"FAKE_CURL_LATEST": "fail"})

    assert result.returncode == 1
    assert f"{INSTALL_SH_ERROR} can't reach {REPO_URL}" in result.stderr
    assert snapshot(isolated) == {}
    assert fake_curl.calls() == [LATEST_CALL]


@pytest.mark.parametrize("home", [None, "", "relative"])
def test_install_sh_refuses_a_home_that_is_no_absolute_path_before_any_call(
    fake_curl: FakeCurl, isolated: Path, monkeypatch: pytest.MonkeyPatch, home: str | None
) -> None:
    if home is None:
        monkeypatch.delenv("HOME")
    else:
        monkeypatch.setenv("HOME", home)

    result = run_install_sh(isolated)

    assert result.returncode == 1
    assert f"{INSTALL_SH_ERROR} HOME" in result.stderr
    assert snapshot(isolated) == {}
    assert fake_curl.calls() == []


def test_install_sh_refuses_a_staging_folder_it_did_not_create_and_leaves_it(
    fake_gh: FakeGh, fake_curl: FakeCurl, isolated: Path
) -> None:
    publish_stand_in(fake_gh, "#!/bin/sh\necho ran\n")
    new = install.paths(isolated).new
    new.mkdir(parents=True)
    (new / "theirs").write_text("another install", encoding="utf-8")
    before = snapshot(isolated)

    result = run_install_sh(isolated)

    assert result.returncode == 1
    assert INSTALL_SH_ERROR in result.stderr
    assert f"rm -r '{new}'" in result.stderr
    assert result.stdout == ""
    assert snapshot(isolated) == before
    assert fake_curl.calls() == [LATEST_CALL]


def test_install_sh_cut_off_anywhere_before_its_final_call_does_nothing(
    fake_curl: FakeCurl, isolated: Path
) -> None:
    script = INSTALL_SH.read_text(encoding="utf-8")
    assert script.endswith("\nmain\n")
    cuts: list[int] = []
    end = 0
    for line in script.removesuffix("\n").splitlines(keepends=True):
        # Inside a function a cut leaves it unclosed, wherever it is; a top-level line is run.
        top_level = not line.startswith((" ", "#", "\n"))
        cuts += range(end + 1, end + len(line)) if top_level else []
        end += len(line)
        cuts.append(end)
    assert cuts.pop() == len(script) - 1

    for cut in cuts:
        # Captured and dropped: a bare `set` prints the environment.
        subprocess.run(
            ["sh"], cwd=isolated, input=script[:cut].encode(), capture_output=True, check=False
        )

    assert fake_curl.calls() == []
    assert snapshot(isolated) == {}


@pytest.mark.parametrize("download", ["fail", "half"])
def test_install_sh_after_a_failed_download_the_same_command_just_works(
    fake_gh: FakeGh, fake_curl: FakeCurl, isolated: Path, download: str
) -> None:
    publish_stand_in(fake_gh, "#!/bin/sh\necho ran\n")

    failed = run_install_sh(isolated, {"FAKE_CURL_DOWNLOAD": download})

    assert failed.returncode == 1
    assert f"{INSTALL_SH_ERROR} downloading v9.9.9 failed" in failed.stderr
    assert failed.stdout == ""
    assert not os.path.lexists(install.paths(isolated).new)

    assert run_install_sh(isolated).stdout == "ran\n"


def test_install_sh_refuses_a_release_without_an_installer_and_removes_its_folder(
    fake_gh: FakeGh, fake_curl: FakeCurl, isolated: Path
) -> None:
    publish_stand_in(fake_gh, "#!/bin/sh\necho ran\n", name="other")

    result = run_install_sh(isolated)

    assert result.returncode == 1
    assert f"{INSTALL_SH_ERROR} downloading v9.9.9 failed" in result.stderr
    assert not os.path.lexists(install.paths(isolated).new)


@pytest.mark.parametrize("signum", [signal.SIGINT, signal.SIGHUP, signal.SIGTERM])
def test_install_sh_interrupted_while_downloading_removes_its_folder(
    fake_gh: FakeGh, fake_curl: FakeCurl, isolated: Path, signum: signal.Signals
) -> None:
    publish_stand_in(fake_gh, "#!/bin/sh\necho ran\n")
    with INSTALL_SH.open(encoding="utf-8") as script:
        process = subprocess.Popen(
            ["sh"],
            cwd=isolated,
            env=os.environ | {"FAKE_CURL_DOWNLOAD": "hang"},
            stdin=script,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    deadline = time.monotonic() + 10
    while fake_curl.calls()[1:] == [] and time.monotonic() < deadline:
        time.sleep(0.01)
    assert install.paths(isolated).new.is_dir()

    os.killpg(process.pid, signum)

    assert process.communicate(timeout=10)[0] == b""
    assert process.returncode == install.INTERRUPTED
    assert not os.path.lexists(install.paths(isolated).new)


def test_install_sh_signalled_while_it_creates_its_folder_leaves_nothing_behind(
    fake_gh: FakeGh,
    fake_curl: FakeCurl,
    isolated: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    publish_stand_in(fake_gh, "#!/bin/sh\necho ran\n")
    bin_dir = tmp_path / "mkdir-bin"
    bin_dir.mkdir()
    shim = bin_dir / "mkdir"
    real = shutil.which("mkdir")
    shim.write_text(f'#!/bin/sh\n"{real}" "$@"\ncase $1 in -p) ;; *) kill -TERM "$PPID" ;; esac\n')
    shim.chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")

    run_install_sh(isolated, {"FAKE_CURL_DOWNLOAD": "fail"})

    assert install.paths(isolated).new.parent.is_dir()
    assert not os.path.lexists(install.paths(isolated).new)


def test_install_sh_becomes_the_installer_and_leaves_the_folder_to_it(
    fake_gh: FakeGh, fake_curl: FakeCurl, isolated: Path
) -> None:
    # The stand-in moves DEST.new away, as the installer does, and a second install creates its own.
    publish_stand_in(
        fake_gh,
        "#!/bin/sh\n"
        'echo "$$ $1 $(cat)"\n'
        'd=$HOME/.local/share/convert-to-markdown\nmv "$d.new" "$d"\nmkdir "$d.new"\n'
        f"exit {STAND_IN_CODE}\n",
    )
    # Run from a file, as README's read-it-first steps do, stdin is the person's terminal.
    process = subprocess.Popen(
        ["sh", str(INSTALL_SH)], cwd=isolated, stdin=subprocess.PIPE, stdout=subprocess.PIPE
    )

    out = process.communicate(b"typed", timeout=10)[0].decode()

    # It read none of what was typed, and it is the same process: nothing of install.sh is left
    # that could remove the second install's folder.
    assert out == f"{process.pid} v9.9.9 \n"
    assert process.returncode == STAND_IN_CODE
    assert install.paths(isolated).new.is_dir()


def test_install_sh_leaves_ctrl_c_working_in_the_installer(
    fake_gh: FakeGh, fake_curl: FakeCurl, isolated: Path
) -> None:
    publish_stand_in(
        fake_gh,
        f"#!{shutil.which('python3')}\n"
        "import signal\n"
        "print(signal.getsignal(signal.SIGINT) is signal.default_int_handler)\n"
        "print(signal.getsignal(signal.SIGTERM) is signal.SIG_DFL)\n"
        "print(signal.getsignal(signal.SIGHUP) is signal.SIG_DFL)\n",
    )

    assert run_install_sh(isolated).stdout == "True\nTrue\nTrue\n"

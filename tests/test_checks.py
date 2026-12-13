"""The Makefile's commit and release checks and the pre-commit hook (backlog B1).

Each check blocks a deliberate violation, passes a clean control and fails when its tool is
missing (CONSTRAINTS.md, Proving each check works). Everything runs in a temp repo holding a
copy of the project's Makefile (and hook), never in the project itself.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import GIT, PROJECT, FakeDocker, FakeGh, TempRepo

MAKE = shutil.which("make") or "make"

# Every command the Makefile's recipes, the scripts they run and the hook call by name.
TOOLS = (
    "awk",
    "cat",
    "dirname",
    "echo",
    "env",
    "git",
    "gitleaks",
    "grep",
    "make",
    "readlink",
    "rm",
    "sed",
    "shellcheck",
    "sort",
    "tail",
    "uname",
    "uv",
    "xargs",
)

# A GitHub token shape gitleaks' default rules catch. Joined at run time, so neither this file
# nor its bytecode holds one (Python folds "a" + "b" when it compiles). Not a real token.
FAKE_TOKEN = "".join(("ghp_", "8x3Kq9Lm2Np7Rt5Vw1Yz4Bc6Df0Gh3Jk8Mn2"))
ALLOW_MARKER = "".join(("gitleaks", ":allow"))


def tools_path(tmp_path: Path, without: str = "") -> str:
    """A PATH holding links to every tool in TOOLS but `without`."""
    folder = tmp_path / f"bin-without-{without or 'nothing'}"
    folder.mkdir()
    for name in TOOLS:
        if name != without:
            found = shutil.which(name)
            assert found, f"{name} is needed on PATH to run these tests"
            (folder / name).symlink_to(found)
    return str(folder)


def make(repo: TempRepo, *args: str, path: str) -> subprocess.CompletedProcess[str]:
    return repo.run(MAKE, "-f", "Makefile", "--no-print-directory", *args, path=path)


def head(repo: TempRepo) -> str:
    return repo.git("rev-parse", "HEAD")


# The temp-repo helper


def test_temp_repo_ignores_an_inherited_git_index_file(
    temp_repo: TempRepo, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    foreign_index = tmp_path / "foreign" / "index"
    foreign_index.parent.mkdir()
    monkeypatch.setenv("GIT_INDEX_FILE", str(foreign_index))
    (temp_repo.path / "a.txt").write_text("a\n")

    temp_repo.git("add", "a.txt")

    assert not foreign_index.exists()
    assert temp_repo.git("ls-files").split() == ["Makefile", "a.txt"]


def test_isolated_moves_home_and_hides_tokens_and_docker(isolated: Path, tmp_path: Path) -> None:
    assert os.environ["HOME"] == str(isolated)
    assert isolated.is_relative_to(tmp_path)
    assert os.environ["GH_CONFIG_DIR"].startswith(str(isolated))
    assert "GH_TOKEN" not in os.environ
    assert "GITHUB_TOKEN" not in os.environ
    assert os.environ["DOCKER_HOST"] == "unix:///nonexistent"


# make binaries


def test_binaries_blocks_a_staged_binary(temp_repo: TempRepo, tmp_path: Path) -> None:
    (temp_repo.path / "blob.bin").write_bytes(b"\x00\x01\x02")
    temp_repo.git("add", "blob.bin")

    result = make(temp_repo, "binaries", path=tools_path(tmp_path))

    assert result.returncode != 0
    assert "blob.bin" in result.stderr
    assert "binaries: git shows these as binary" in result.stderr


def test_binaries_passes_staged_text(temp_repo: TempRepo, tmp_path: Path) -> None:
    (temp_repo.path / "notes.txt").write_text("plain text\n")
    temp_repo.git("add", "notes.txt")

    result = make(temp_repo, "binaries", path=tools_path(tmp_path))

    assert result.returncode == 0, result.stderr


def test_binaries_fails_without_git(temp_repo: TempRepo, tmp_path: Path) -> None:
    (temp_repo.path / "notes.txt").write_text("plain text\n")
    temp_repo.git("add", "notes.txt")

    result = make(temp_repo, "binaries", path=tools_path(tmp_path, without="git"))

    assert result.returncode != 0


# make secrets


def test_secrets_blocks_a_staged_token(temp_repo: TempRepo, tmp_path: Path) -> None:
    (temp_repo.path / "config.txt").write_text(f"token = {FAKE_TOKEN}\n")
    temp_repo.git("add", "config.txt")

    result = make(temp_repo, "secrets", path=tools_path(tmp_path))

    assert result.returncode != 0
    assert FAKE_TOKEN not in result.stdout + result.stderr  # --redact


def test_secrets_blocks_a_token_marked_gitleaks_allow(temp_repo: TempRepo, tmp_path: Path) -> None:
    (temp_repo.path / "config.txt").write_text(f"token = {FAKE_TOKEN}  # {ALLOW_MARKER}\n")
    temp_repo.git("add", "config.txt")

    result = make(temp_repo, "secrets", path=tools_path(tmp_path))

    assert result.returncode != 0


def test_secrets_blocks_a_gitleaksignore(temp_repo: TempRepo, tmp_path: Path) -> None:
    (temp_repo.path / ".gitleaksignore").write_text("")

    result = make(temp_repo, "secrets", path=tools_path(tmp_path))

    assert result.returncode != 0
    assert "would change or skip gitleaks' rules" in result.stderr


def test_secrets_passes_staged_text_without_secrets(temp_repo: TempRepo, tmp_path: Path) -> None:
    (temp_repo.path / "notes.txt").write_text("plain text\n")
    temp_repo.git("add", "notes.txt")

    result = make(temp_repo, "secrets", path=tools_path(tmp_path))

    assert result.returncode == 0, result.stderr


def test_secrets_fails_without_gitleaks(temp_repo: TempRepo, tmp_path: Path) -> None:
    (temp_repo.path / "notes.txt").write_text("plain text\n")
    temp_repo.git("add", "notes.txt")

    result = make(temp_repo, "secrets", path=tools_path(tmp_path, without="gitleaks"))

    assert result.returncode != 0


# make release-check

DATED_CHANGELOG = """# Changelog

## [Unreleased]

## [1.0.0] - 2026-12-12

### Added

- The first release.
"""


def commit_changelog(repo: TempRepo, text: str = DATED_CHANGELOG) -> None:
    (repo.path / "CHANGELOG.md").write_text(text)
    repo.git("add", "CHANGELOG.md")
    repo.git("commit", "-q", "-m", "changelog")


def test_release_check_passes_a_ready_release(temp_repo: TempRepo, tmp_path: Path) -> None:
    commit_changelog(temp_repo)

    result = make(temp_repo, "release-check", "V=1.0.0", path=tools_path(tmp_path))

    assert result.returncode == 0, result.stderr


def test_release_check_refuses_a_version_that_is_not_semver(
    temp_repo: TempRepo, tmp_path: Path
) -> None:
    commit_changelog(temp_repo)

    result = make(temp_repo, "release-check", "V=v1.0.0", path=tools_path(tmp_path))

    assert result.returncode != 0
    assert "a semver version without the v" in result.stderr


def test_release_check_refuses_a_branch_other_than_main(
    temp_repo: TempRepo, tmp_path: Path
) -> None:
    commit_changelog(temp_repo)
    temp_repo.git("switch", "-q", "-c", "feature")

    result = make(temp_repo, "release-check", "V=1.0.0", path=tools_path(tmp_path))

    assert result.returncode != 0
    assert "releases are tagged on main" in result.stderr


def test_release_check_refuses_a_dirty_tree(temp_repo: TempRepo, tmp_path: Path) -> None:
    commit_changelog(temp_repo)
    (temp_repo.path / "stray.txt").write_text("not committed\n")

    result = make(temp_repo, "release-check", "V=1.0.0", path=tools_path(tmp_path))

    assert result.returncode != 0
    assert "the working tree is not clean" in result.stderr


def test_release_check_refuses_an_existing_tag(temp_repo: TempRepo, tmp_path: Path) -> None:
    commit_changelog(temp_repo)
    temp_repo.git("tag", "v1.0.0")

    result = make(temp_repo, "release-check", "V=1.0.0", path=tools_path(tmp_path))

    assert result.returncode != 0
    assert "tag v1.0.0 already exists" in result.stderr


def test_release_check_refuses_a_version_older_than_the_latest(
    temp_repo: TempRepo, tmp_path: Path
) -> None:
    commit_changelog(temp_repo)
    temp_repo.git("tag", "v1.10.0")

    result = make(temp_repo, "release-check", "V=1.0.0", path=tools_path(tmp_path))

    assert result.returncode != 0
    assert "is not newer than the latest release v1.10.0" in result.stderr


def test_release_check_orders_versions_by_number_not_text(
    temp_repo: TempRepo, tmp_path: Path
) -> None:
    commit_changelog(temp_repo, DATED_CHANGELOG.replace("[1.0.0]", "[1.10.0]"))
    temp_repo.git("tag", "v1.9.0")

    result = make(temp_repo, "release-check", "V=1.10.0", path=tools_path(tmp_path))

    assert result.returncode == 0, result.stderr


def test_release_check_refuses_an_undated_changelog_section(
    temp_repo: TempRepo, tmp_path: Path
) -> None:
    commit_changelog(temp_repo, DATED_CHANGELOG.replace("## [1.0.0] - 2026-12-12", "## [1.0.0]"))

    result = make(temp_repo, "release-check", "V=1.0.0", path=tools_path(tmp_path))

    assert result.returncode != 0
    assert "has no '## [1.0.0] - YYYY-MM-DD' section" in result.stderr


def test_release_check_refuses_an_empty_changelog_section(
    temp_repo: TempRepo, tmp_path: Path
) -> None:
    commit_changelog(temp_repo, DATED_CHANGELOG.replace("- The first release.\n", ""))

    result = make(temp_repo, "release-check", "V=1.0.0", path=tools_path(tmp_path))

    assert result.returncode != 0
    assert "has no entries" in result.stderr


def test_release_check_fails_without_git(temp_repo: TempRepo, tmp_path: Path) -> None:
    commit_changelog(temp_repo)

    result = make(temp_repo, "release-check", "V=1.0.0", path=tools_path(tmp_path, without="git"))

    assert result.returncode != 0


# make tag


def test_tag_tags_and_points_at_make_release(temp_repo: TempRepo, tmp_path: Path) -> None:
    commit_changelog(temp_repo)

    result = make(temp_repo, "tag", "V=1.0.0", path=tools_path(tmp_path))

    assert result.returncode == 0, result.stderr
    assert temp_repo.git("cat-file", "-t", "refs/tags/v1.0.0").strip() == "tag"  # annotated
    assert "publish on the host: make release V=1.0.0" in result.stdout


# make release, against a local bare repo as origin and the fake gh (Success Criterion 13)

CREATE_CALL = [
    *("release", "create", "v1.0.0"),
    *("--verify-tag", "--title", "v1.0.0", "--notes-file", "-"),
]


@pytest.fixture
def releasable(temp_repo: TempRepo, tmp_path: Path) -> TempRepo:
    """A repo ready to release 1.0.0, whose main is pushed to a local bare origin."""
    commit_changelog(temp_repo)
    origin = tmp_path / "origin.git"
    temp_repo.git("init", "-q", "--bare", "-b", "main", str(origin))
    temp_repo.git("remote", "add", "origin", str(origin))
    temp_repo.git("push", "-q", "origin", "main")
    return temp_repo


def release_path(tmp_path: Path, with_gh: bool = True) -> str:
    """The TOOLS, after the fake gh unless not `with_gh`."""
    folders = [tools_path(tmp_path)]
    if with_gh:
        gh = shutil.which("gh")
        assert gh is not None
        folders.insert(0, str(Path(gh).parent))
    return os.pathsep.join(folders)


def origin_refs(repo: TempRepo) -> dict[str, str]:
    """origin's refs, name to object, as ls-remote lists them (without the peeled `^{}` lines)."""
    lines = repo.git("ls-remote", "origin").splitlines()
    pairs = (line.split("\t") for line in lines)
    return {name: obj for obj, name in pairs if not name.endswith("^{}")}


def test_release_tags_pushes_and_publishes(
    releasable: TempRepo, fake_gh: FakeGh, tmp_path: Path
) -> None:
    path = release_path(tmp_path)

    result = make(releasable, "release", "V=1.0.0", path=path)

    assert result.returncode == 0, result.stderr
    assert releasable.git("cat-file", "-t", "refs/tags/v1.0.0").strip() == "tag"
    refs = origin_refs(releasable)
    assert refs["refs/heads/main"] == head(releasable).strip()
    assert refs["refs/tags/v1.0.0"] == releasable.git("rev-parse", "refs/tags/v1.0.0").strip()
    # The fake's --verify-tag refuses a tag that isn't on origin: the push came first.
    assert fake_gh.calls() == [["auth", "status"], ["release", "view", "v1.0.0"], CREATE_CALL]
    notes = make(releasable, "-s", "release-notes", "V=1.0.0", path=path).stdout
    assert "- The first release." in notes
    assert fake_gh.notes("v1.0.0") == notes.rstrip("\n") + "\n"


@pytest.mark.parametrize("gh", ["missing", "logged out"])
def test_release_refuses_without_a_usable_gh_and_changes_nothing(
    releasable: TempRepo,
    fake_gh: FakeGh,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    gh: str,
) -> None:
    monkeypatch.setenv("FAKE_GH_AUTH", "out")
    path = release_path(tmp_path, with_gh=gh != "missing")

    result = make(releasable, "release", "V=1.0.0", path=path)

    assert result.returncode != 0
    assert "release: run on the macOS host with gh logged in" in result.stderr
    assert releasable.git("tag", "--list") == ""
    assert "refs/tags/v1.0.0" not in origin_refs(releasable)
    assert fake_gh.calls() == ([] if gh == "missing" else [["auth", "status"]])


def test_release_refuses_a_version_that_is_not_semver_before_calling_gh(
    releasable: TempRepo, fake_gh: FakeGh, tmp_path: Path
) -> None:
    result = make(releasable, "release", "V=v1.0.0", path=release_path(tmp_path))

    assert result.returncode != 0
    assert "release: set V=X.Y.Z, a semver version without the v" in result.stderr
    assert fake_gh.calls() == []


@pytest.mark.parametrize("tagged", [False, True])
def test_release_refuses_a_branch_other_than_main(
    releasable: TempRepo, fake_gh: FakeGh, tmp_path: Path, tagged: bool
) -> None:
    if tagged:
        releasable.git("tag", "-a", "v1.0.0", "-m", "v1.0.0")
    releasable.git("switch", "-q", "-c", "feature")

    result = make(releasable, "release", "V=1.0.0", path=release_path(tmp_path))

    assert result.returncode != 0
    assert "releases are tagged on main" in result.stderr
    assert "refs/tags/v1.0.0" not in origin_refs(releasable)
    assert fake_gh.calls() == [["auth", "status"]]


def test_release_with_the_tag_present_refuses_a_dirty_tree(
    releasable: TempRepo, fake_gh: FakeGh, tmp_path: Path
) -> None:
    releasable.git("tag", "-a", "v1.0.0", "-m", "v1.0.0")
    (releasable.path / "stray.txt").write_text("not committed\n")

    result = make(releasable, "release", "V=1.0.0", path=release_path(tmp_path))

    assert result.returncode != 0
    assert "release: the working tree is not clean" in result.stderr
    assert "refs/tags/v1.0.0" not in origin_refs(releasable)
    assert fake_gh.calls() == [["auth", "status"]]


def test_release_refuses_a_tag_not_at_head_and_names_the_fix(
    releasable: TempRepo, fake_gh: FakeGh, tmp_path: Path
) -> None:
    releasable.git("tag", "-a", "v1.0.0", "-m", "v1.0.0")
    (releasable.path / "later.txt").write_text("a later commit\n")
    releasable.git("add", "later.txt")
    releasable.git("commit", "-q", "-m", "later")

    result = make(releasable, "release", "V=1.0.0", path=release_path(tmp_path))

    assert result.returncode != 0
    assert "release: tag v1.0.0 is not at HEAD" in result.stderr
    assert "git tag -d v1.0.0" in result.stderr
    assert set(origin_refs(releasable)) == {"HEAD", "refs/heads/main"}
    assert fake_gh.calls() == [["auth", "status"]]


def test_release_pushes_main_and_the_tag_together_or_neither(
    releasable: TempRepo, fake_gh: FakeGh, tmp_path: Path
) -> None:
    other = TempRepo(tmp_path / "other", releasable.empty_config)
    releasable.git("clone", "-q", str(tmp_path / "origin.git"), str(other.path))
    other.git("config", "user.name", "Test")
    other.git("config", "user.email", "test@example.invalid")
    other.git("commit", "-q", "--allow-empty", "-m", "pushed from elsewhere")
    other.git("push", "-q", "origin", "main")

    result = make(releasable, "release", "V=1.0.0", path=release_path(tmp_path))

    assert result.returncode != 0
    assert origin_refs(releasable)["refs/heads/main"] == head(other).strip()
    assert "refs/tags/v1.0.0" not in origin_refs(releasable)
    assert fake_gh.calls() == [["auth", "status"]]


def test_release_rerun_after_a_failing_gh_publishes_exactly_once(
    releasable: TempRepo, fake_gh: FakeGh, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = release_path(tmp_path)
    monkeypatch.setenv("FAKE_GH_CREATE", "fail")
    failed = make(releasable, "release", "V=1.0.0", path=path)
    assert failed.returncode != 0
    assert "refs/tags/v1.0.0" in origin_refs(releasable)
    assert fake_gh.notes("v1.0.0") is None
    monkeypatch.delenv("FAKE_GH_CREATE")

    rerun = make(releasable, "release", "V=1.0.0", path=path)
    done = make(releasable, "release", "V=1.0.0", path=path)

    assert rerun.returncode == 0, rerun.stderr
    assert done.returncode == 0, done.stderr
    assert "release: v1.0.0 is already published" in done.stdout
    assert fake_gh.notes("v1.0.0") is not None
    # The failed run, the run that published, then one that found the Release and stopped.
    run = [["auth", "status"], ["release", "view", "v1.0.0"]]
    assert fake_gh.calls() == [*run, CREATE_CALL, *run, CREATE_CALL, *run]


def test_release_refuses_empty_notes(releasable: TempRepo, fake_gh: FakeGh, tmp_path: Path) -> None:
    commit_changelog(releasable, DATED_CHANGELOG.replace("- The first release.\n", ""))
    releasable.git("tag", "-a", "v1.0.0", "-m", "v1.0.0")

    result = make(releasable, "release", "V=1.0.0", path=release_path(tmp_path))

    assert result.returncode != 0
    assert "release: the CHANGELOG.md section for 1.0.0 has no entries" in result.stderr
    assert "refs/tags/v1.0.0" not in origin_refs(releasable)  # refused before the push
    assert fake_gh.calls() == [["auth", "status"]]


# The pre-commit hook


def enable_hook(repo: TempRepo, makefile: str | None = None) -> None:
    """Commit the project's hook (and a stand-in Makefile, if given), then turn the hook on."""
    hooks = repo.path / ".githooks"
    hooks.mkdir()
    shutil.copy(PROJECT / ".githooks" / "pre-commit", hooks / "pre-commit")
    if makefile is not None:
        (repo.path / "Makefile").write_text(makefile)
    repo.git("add", ".")
    repo.git("commit", "-q", "-m", "hook")
    repo.git("config", "core.hooksPath", ".githooks")


PASSING_CHECK = "check:\n\t@echo check ran\n"


def test_hook_blocks_a_staged_binary_through_the_real_check(
    temp_repo: TempRepo, tmp_path: Path
) -> None:
    enable_hook(temp_repo)
    before = head(temp_repo)
    (temp_repo.path / "blob.bin").write_bytes(b"\x00\x01\x02")
    temp_repo.git("add", "blob.bin")

    result = temp_repo.run(GIT, "commit", "-q", "-m", "binary", path=tools_path(tmp_path))

    assert result.returncode != 0
    assert "binaries: git shows these as binary" in result.stderr
    assert head(temp_repo) == before


def test_hook_blocks_an_untracked_file(temp_repo: TempRepo, tmp_path: Path) -> None:
    enable_hook(temp_repo, makefile=PASSING_CHECK)
    before = head(temp_repo)
    (temp_repo.path / "notes.txt").write_text("staged\n")
    temp_repo.git("add", "notes.txt")
    (temp_repo.path / "left-out.txt").write_text("untracked\n")

    result = temp_repo.run(GIT, "commit", "-q", "-m", "change", path=tools_path(tmp_path))

    assert result.returncode != 0
    assert "left-out.txt" in result.stderr
    assert "untracked files" in result.stderr
    assert head(temp_repo) == before


def test_hook_blocks_a_file_edited_after_staging(temp_repo: TempRepo, tmp_path: Path) -> None:
    enable_hook(temp_repo, makefile=PASSING_CHECK)
    before = head(temp_repo)
    notes = temp_repo.path / "notes.txt"
    notes.write_text("staged\n")
    temp_repo.git("add", "notes.txt")
    notes.write_text("edited\n")  # same size: only the bytes differ

    result = temp_repo.run(GIT, "commit", "-q", "-m", "change", path=tools_path(tmp_path))

    assert result.returncode != 0
    assert "differ on disk from what is staged" in result.stderr
    assert head(temp_repo) == before


def test_hook_commits_when_check_passes(temp_repo: TempRepo, tmp_path: Path) -> None:
    enable_hook(temp_repo, makefile=PASSING_CHECK)
    before = head(temp_repo)
    (temp_repo.path / "notes.txt").write_text("staged\n")
    temp_repo.git("add", "notes.txt")

    result = temp_repo.run(GIT, "commit", "-q", "-m", "change", path=tools_path(tmp_path))

    assert result.returncode == 0, result.stderr
    assert "check ran" in result.stderr  # git sends hook output to stderr
    assert head(temp_repo) != before


def test_hook_fails_without_make(temp_repo: TempRepo, tmp_path: Path) -> None:
    enable_hook(temp_repo, makefile=PASSING_CHECK)
    before = head(temp_repo)
    (temp_repo.path / "notes.txt").write_text("staged\n")
    temp_repo.git("add", "notes.txt")

    result = temp_repo.run(
        GIT, "commit", "-q", "-m", "change", path=tools_path(tmp_path, without="make")
    )

    assert result.returncode != 0
    assert "pre-commit: make not found" in result.stderr
    assert head(temp_repo) == before


# make build, rebuild and clean: the command, then lib/images.py (Success Criteria 14, 16)

# make's own exit code for any failed recipe, whatever the command's was.
MAKE_FAILED = 2
DEV_IMAGE = "markitdown-converter-dev:0.1.10"
OLD_DEV_IMAGE = "markitdown-converter-dev:0.1.9"
# A regular image, an unlabeled one in the dev repository and an unrelated one.
UNTOUCHED = ["markitdown-converter-dev:mine", "markitdown-converter:0.1.9", "other:1"]


@pytest.fixture
def clone(fake_docker: FakeDocker, tmp_path: Path) -> Path:
    """A copy of the command and the Makefile, with an older dev image and the UNTOUCHED ones."""
    folder = tmp_path / "clone"
    folder.mkdir()
    shutil.copy(PROJECT / "Makefile", folder / "Makefile")
    for name in ("bin", "lib"):
        shutil.copytree(PROJECT / name, folder / name, ignore=shutil.ignore_patterns("__pycache__"))
    fake_docker.add_image(OLD_DEV_IMAGE)
    fake_docker.add_image("markitdown-converter:0.1.9")
    fake_docker.add_image("markitdown-converter-dev:mine", labeled=False)
    fake_docker.add_image("other:1", labeled=False)
    return folder


def make_in(
    clone: Path, tmp_path: Path, target: str, with_docker: bool = True
) -> subprocess.CompletedProcess[str]:
    """Run a target in the clone, with the fake docker (unless not `with_docker`), a python3 and
    the TOOLS on PATH."""
    python = tmp_path / "python"
    python.mkdir()
    (python / "python3").symlink_to(sys.executable)
    folders = [str(python), tools_path(tmp_path)]
    if with_docker:
        docker = shutil.which("docker")
        assert docker is not None
        folders.insert(0, str(Path(docker).parent))
    path = os.pathsep.join(folders)
    # Under `make test` the outer make's flags (-s, -n, ...) would reach this one.
    inherited = {
        k: v for k, v in os.environ.items() if k not in {"MAKEFLAGS", "MFLAGS", "MAKELEVEL"}
    }
    return subprocess.run(
        [MAKE, "-f", "Makefile", "--no-print-directory", target],
        cwd=clone,
        env={**inherited, "PATH": path},
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.parametrize(
    ("target", "flags"), [("build", []), ("rebuild", ["--pull", "--no-cache"])]
)
def test_make_build_and_rebuild_keep_only_the_current_dev_image(
    clone: Path, fake_docker: FakeDocker, tmp_path: Path, target: str, flags: list[str]
) -> None:
    result = make_in(clone, tmp_path, target)

    assert result.returncode == 0, result.stderr
    (build,) = fake_docker.calls_of("build")
    assert build[1 : 1 + len(flags)] == flags
    assert build[-2] == DEV_IMAGE
    assert fake_docker.images() == sorted([DEV_IMAGE, *UNTOUCHED])


def test_make_help_first_line_points_at_the_command(clone: Path, tmp_path: Path) -> None:
    result = make_in(clone, tmp_path, "help")

    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines()[0] == (
        "To convert a document, run bin/convert-to-markdown (see bin/convert-to-markdown --help)."
    )


def test_make_build_with_the_image_present_builds_nothing(
    clone: Path, fake_docker: FakeDocker, tmp_path: Path
) -> None:
    fake_docker.add_image(DEV_IMAGE)

    result = make_in(clone, tmp_path, "build")

    assert result.returncode == 0, result.stderr
    assert fake_docker.calls_of("build") == []
    assert fake_docker.images() == sorted([DEV_IMAGE, *UNTOUCHED])


@pytest.mark.parametrize("target", ["build", "rebuild"])
def test_make_build_and_rebuild_fail_with_the_command_and_remove_nothing(
    clone: Path,
    fake_docker: FakeDocker,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    target: str,
) -> None:
    monkeypatch.setenv("FAKE_DOCKER_BUILD", "fail")

    result = make_in(clone, tmp_path, target)

    assert result.returncode == MAKE_FAILED
    assert "convert-to-markdown: error: building the image" in result.stderr
    assert [call for call in fake_docker.calls() if call[:2] == ["image", "ls"]] == []
    assert fake_docker.images() == sorted([OLD_DEV_IMAGE, *UNTOUCHED])


def test_make_clean_removes_every_dev_image_and_nothing_else(
    clone: Path, fake_docker: FakeDocker, tmp_path: Path
) -> None:
    fake_docker.add_image(DEV_IMAGE)

    result = make_in(clone, tmp_path, "clean")

    assert result.returncode == 0, result.stderr
    assert fake_docker.calls_of("build") == []
    assert fake_docker.images() == UNTOUCHED


# make e2e: the host's end-to-end run (Success Criteria 1, 11, 16), here against the fake docker

E2E_PASSED = "e2e: passed"
# The suffixes the e2e converts: every fixture, then the two inputs that must fail.
E2E_SUFFIXES = [
    *(".pdf", ".pdf", ".docx", ".xlsx", ".csv", ".html", ".json", ".xml", ".zip", ".png"),
    *(".bin", ".wav"),
]


@pytest.fixture
def e2e_clone(clone: Path) -> Path:
    """The clone, with the e2e script and its fixtures."""
    for name in ("e2e", "fixtures"):
        shutil.copytree(
            PROJECT / "tests" / name,
            clone / "tests" / name,
            ignore=shutil.ignore_patterns("__pycache__"),
        )
    return clone


def test_make_e2e_rebuilds_converts_every_fixture_and_keeps_only_the_current_dev_image(
    e2e_clone: Path, fake_docker: FakeDocker, tmp_path: Path
) -> None:
    fake_docker.add_image(DEV_IMAGE)

    result = make_in(e2e_clone, tmp_path, "e2e")

    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout.splitlines()[-1] == E2E_PASSED
    assert len(fake_docker.calls_of("build")) == 1
    runs = fake_docker.calls_of("run")
    assert [call[call.index("-x") + 1] for call in runs] == E2E_SUFFIXES
    assert all("--network" in call and "--read-only" in call for call in runs)
    assert fake_docker.images() == sorted([DEV_IMAGE, *UNTOUCHED])


@pytest.mark.parametrize("with_docker", [True, False])
def test_make_e2e_refuses_without_a_reachable_docker_and_changes_nothing(
    e2e_clone: Path,
    fake_docker: FakeDocker,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    with_docker: bool,
) -> None:
    monkeypatch.setenv("FAKE_DOCKER_DAEMON", "down")

    result = make_in(e2e_clone, tmp_path, "e2e", with_docker=with_docker)

    assert result.returncode == MAKE_FAILED
    assert "e2e: error: Docker is not reachable" in result.stderr
    assert "macOS host" in result.stderr
    assert fake_docker.calls() == ([["version"]] if with_docker else [])
    assert fake_docker.images() == sorted([OLD_DEV_IMAGE, *UNTOUCHED])


@pytest.mark.parametrize(
    ("fault", "error"),
    [
        (("FAKE_DOCKER_RUN", "traceback"), "first run: exit 1"),
        # Every run builds, so the second one does too.
        (("FAKE_DOCKER_INSPECT", "missing"), "second run: stderr"),
        # Another build tags an older dev image, or moves a regular tag, during the run.
        (("FAKE_DOCKER_BUILD_EXTRA", OLD_DEV_IMAGE), "dev images left"),
        (("FAKE_DOCKER_BUILD_EXTRA", "markitdown-converter:0.1.9"), "regular images were"),
    ],
)
def test_make_e2e_fails_when_a_check_fails(
    e2e_clone: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    fault: tuple[str, str],
    error: str,
) -> None:
    monkeypatch.setenv(*fault)

    result = make_in(e2e_clone, tmp_path, "e2e")

    assert result.returncode == MAKE_FAILED
    assert f"e2e: error: {error}" in result.stderr
    assert E2E_PASSED not in result.stdout


def test_release_pushes_only_main_and_its_tag_even_with_push_follow_tags(
    releasable: TempRepo, fake_gh: FakeGh, tmp_path: Path
) -> None:
    releasable.git("config", "push.followTags", "true")
    releasable.git("tag", "-a", "v0.9.0", "-m", "an unpushed tag on main")

    result = make(releasable, "release", "V=1.0.0", path=release_path(tmp_path))

    assert result.returncode == 0, result.stderr
    assert set(origin_refs(releasable)) == {"HEAD", "refs/heads/main", "refs/tags/v1.0.0"}
    assert fake_gh.notes("v1.0.0") is not None

"""The Makefile's commit and release checks and the pre-commit hook (backlog B1).

Each check blocks a deliberate violation, passes a clean control and fails when its tool is
missing (CONSTRAINTS.md, Proving each check works). Everything runs in a temp repo holding a
copy of the project's Makefile (and hook), never in the project itself.
"""

import os
import random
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
    "tr",
    "uname",
    "uv",
    "wc",
    "xargs",
)

# A GitHub token shape gitleaks' default rules catch. Joined at run time, so neither this file
# nor its bytecode holds one (Python folds "a" + "b" when it compiles). Not a real token.
FAKE_TOKEN = "".join(("ghp_", "8x3Kq9Lm2Np7Rt5Vw1Yz4Bc6Df0Gh3Jk8Mn2"))
ALLOW_MARKER = "".join(("gitleaks", ":allow"))


def tools_path(tmp_path: Path, without: str = "") -> str:
    """A PATH holding links to every tool in TOOLS but `without`. Git is a script that runs it from
    its own path: Apple's finds its helpers from there, and a link would hide them."""
    folder = tmp_path / f"bin-without-{without or 'nothing'}"
    folder.mkdir()
    for name in TOOLS:
        if name != without:
            found = shutil.which(name)
            assert found, f"{name} is needed on PATH to run these tests"
            if name == "git":
                (folder / name).write_text(f'#!/bin/sh\nexec "{found}" "$@"\n', encoding="utf-8")
                (folder / name).chmod(0o755)
            else:
                (folder / name).symlink_to(found)
    return str(folder)


def test_tools_path_starts_git_from_its_own_folder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Apple's git looks for git-receive-pack beside the path it was started from, so a link to it
    # in another folder can't push (backlog B10).
    own = tmp_path / "own" / "git"
    own.parent.mkdir()
    own.write_text('#!/bin/sh\nprintf "[%s]" "$0" "$@"\n', encoding="utf-8")
    own.chmod(0o755)
    monkeypatch.setenv("PATH", f"{own.parent}{os.pathsep}{os.environ['PATH']}")

    started = subprocess.run(
        [f"{tools_path(tmp_path)}/git", "a b", "c"], capture_output=True, text=True, check=True
    )

    assert started.stdout == f"[{own}][a b][c]"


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


# The NUL half reads each staged blob by object id, so no .gitattributes line changes its answer.
NUL_MESSAGE = (
    "binaries: these hold NUL bytes, so they are binary whatever .gitattributes says, and"
    " gitleaks can't read them: remove them, or the owner commits them alone (CONSTRAINTS.md,"
    " Floor)"
)
BINARY = b"%PDF-1.4\n\x00\x01\x02\xff stream\n"


def stage(repo: TempRepo, name: str, content: bytes) -> None:
    (repo.path / name).write_bytes(content)
    repo.git("add", "--", name)


def assert_refused_for_nul(result: subprocess.CompletedProcess[str], name: str) -> None:
    assert result.returncode == MAKE_FAILED, result.stderr
    assert name in result.stderr
    assert NUL_MESSAGE in result.stderr


@pytest.mark.parametrize("attribute", ["diff", "text"])
def test_binaries_blocks_a_staged_binary_that_gitattributes_shows_as_text(
    temp_repo: TempRepo, tmp_path: Path, attribute: str
) -> None:
    stage(temp_repo, ".gitattributes", f"*.pdf {attribute}\n".encode())
    stage(temp_repo, "report.pdf", BINARY)

    result = make(temp_repo, "binaries", path=tools_path(tmp_path))

    assert_refused_for_nul(result, "report.pdf")


def test_binaries_blocks_a_staged_binary_whose_path_holds_a_space(
    temp_repo: TempRepo, tmp_path: Path
) -> None:
    stage(temp_repo, ".gitattributes", b"*.pdf diff\n")
    stage(temp_repo, "annual report.pdf", BINARY)

    result = make(temp_repo, "binaries", path=tools_path(tmp_path))

    assert_refused_for_nul(result, "annual report.pdf")


def test_binaries_blocks_the_new_side_of_a_renamed_binary(
    temp_repo: TempRepo, tmp_path: Path
) -> None:
    stage(temp_repo, "old.pdf", BINARY)
    temp_repo.git("commit", "-q", "-m", "binary")
    stage(temp_repo, ".gitattributes", b"*.pdf diff\n")
    temp_repo.git("mv", "old.pdf", "moved.pdf")

    result = make(temp_repo, "binaries", path=tools_path(tmp_path))

    assert_refused_for_nul(result, "moved.pdf")


def test_binaries_blocks_a_nul_byte_past_the_first_8000_bytes(
    temp_repo: TempRepo, tmp_path: Path
) -> None:
    stage(temp_repo, "long.txt", b"plain text\n" * 1000 + b"\x00 late\n")  # NUL at byte 11,000

    result = make(temp_repo, "binaries", path=tools_path(tmp_path))

    assert_refused_for_nul(result, "long.txt")


def test_binaries_reads_the_staged_blob_not_the_working_copy(
    temp_repo: TempRepo, tmp_path: Path
) -> None:
    stage(temp_repo, ".gitattributes", b"*.pdf diff\n")
    stage(temp_repo, "report.pdf", BINARY)
    (temp_repo.path / "report.pdf").write_text("plain text now\n")  # left unstaged

    result = make(temp_repo, "binaries", path=tools_path(tmp_path))

    assert_refused_for_nul(result, "report.pdf")


# The tools the NUL half adds to the recipe: xargs -0 hands it each raw record, tr and wc count
# a blob's bytes without its NULs.
@pytest.mark.parametrize("tool", ["tr", "wc", "xargs"])
def test_binaries_fails_without_a_tool_the_nul_half_needs(
    temp_repo: TempRepo, tmp_path: Path, tool: str
) -> None:
    stage(temp_repo, "notes.txt", b"plain text\n")

    result = make(temp_repo, "binaries", path=tools_path(tmp_path, without=tool))

    assert result.returncode != 0
    assert f"binaries: {tool} not found" in result.stderr


def loose_object(repo: TempRepo, name: str) -> tuple[str, Path]:
    """The staged blob id of `name` and its loose object file, made writable."""
    blob = repo.git("rev-parse", f":{name}").strip()
    path = repo.path / ".git" / "objects" / blob[:2] / blob[2:]
    path.chmod(0o644)
    return blob, path


def cat_file(repo: TempRepo, *args: str) -> subprocess.CompletedProcess[bytes]:
    """git cat-file in the repo, as bytes: a blob's content need not decode as text."""
    return subprocess.run(
        [GIT, "cat-file", *args], cwd=repo.path, env=repo.env(), capture_output=True, check=False
    )


def assert_unreadable(result: subprocess.CompletedProcess[str], blob: str, name: str) -> None:
    assert result.returncode != 0
    assert f"binaries: cannot read the staged blob {blob} of {name}" in result.stderr
    assert NUL_MESSAGE not in result.stderr


def test_binaries_fails_on_a_staged_blob_that_is_missing(
    temp_repo: TempRepo, tmp_path: Path
) -> None:
    stage(temp_repo, "notes.txt", b"plain text\n")
    blob, path = loose_object(temp_repo, "notes.txt")
    path.unlink()

    result = make(temp_repo, "binaries", path=tools_path(tmp_path))

    assert_unreadable(result, blob, "notes.txt")


def test_binaries_fails_on_a_staged_blob_whose_content_cannot_be_read(
    temp_repo: TempRepo, tmp_path: Path
) -> None:
    # Incompressible, so cutting the object after its zlib header cuts the content, not the size.
    content = random.Random(16).randbytes(65536)
    stage(temp_repo, "noise.dat", content)
    blob, path = loose_object(temp_repo, "noise.dat")
    path.write_bytes(path.read_bytes()[:1024])
    size = cat_file(temp_repo, "-s", blob)
    read = cat_file(temp_repo, "blob", blob)
    assert size.returncode == 0, size.stderr
    assert size.stdout.strip() == str(len(content)).encode()
    assert read.returncode != 0

    result = make(temp_repo, "binaries", path=tools_path(tmp_path))

    assert_unreadable(result, blob, "noise.dat")


# BSD tr under a UTF-8 locale can stop at a byte that isn't UTF-8 and give a short count; GNU tr
# works on bytes, so only the macOS host can fail this one.
def test_binaries_passes_latin1_text_under_a_utf8_locale(
    temp_repo: TempRepo, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    stage(temp_repo, "menu.txt", b"caf\xe9 au lait\nna\xefve cr\xe8me br\xfbl\xe9e\n")
    monkeypatch.setenv("LC_ALL", "en_US.UTF-8")

    result = make(temp_repo, "binaries", path=tools_path(tmp_path))

    assert result.returncode == 0, result.stderr


def test_binaries_reads_the_staged_blob_not_a_replacement(
    temp_repo: TempRepo, tmp_path: Path
) -> None:
    stage(temp_repo, "notes.txt", b"plain text\n")
    stage(temp_repo, ".gitattributes", b"*.pdf diff\n")
    stage(temp_repo, "report.pdf", BINARY)
    blob = temp_repo.git("rev-parse", ":report.pdf").strip()
    text = temp_repo.git("rev-parse", ":notes.txt").strip()
    temp_repo.git("replace", blob, text)

    result = make(temp_repo, "binaries", path=tools_path(tmp_path))

    assert_refused_for_nul(result, "report.pdf")


def test_binaries_blocks_staged_text_that_gitattributes_hides_from_the_diff(
    temp_repo: TempRepo, tmp_path: Path
) -> None:
    stage(temp_repo, ".gitattributes", b"*.txt -diff\n")
    stage(temp_repo, "notes.txt", b"plain text\n")

    result = make(temp_repo, "binaries", path=tools_path(tmp_path))

    assert result.returncode == MAKE_FAILED
    assert "notes.txt" in result.stderr
    assert "binaries: git shows these as binary" in result.stderr


@pytest.mark.parametrize("change", [("rm", "notes.txt"), ("mv", "notes.txt", "moved.txt")])
def test_binaries_passes_a_deleted_or_renamed_text_file(
    temp_repo: TempRepo, tmp_path: Path, change: tuple[str, ...]
) -> None:
    stage(temp_repo, "notes.txt", b"plain text\n")
    temp_repo.git("commit", "-q", "-m", "notes")
    temp_repo.git(*change)

    result = make(temp_repo, "binaries", path=tools_path(tmp_path))

    assert result.returncode == 0, result.stderr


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


def assert_leak_found(result: subprocess.CompletedProcess[str]) -> None:
    assert result.returncode != 0
    assert "leaks found" in result.stderr, result.stdout + result.stderr
    assert FAKE_TOKEN not in result.stdout + result.stderr  # --redact


def test_secrets_blocks_a_token_whose_head_blob_is_replaced_by_the_staged_one(
    temp_repo: TempRepo, tmp_path: Path
) -> None:
    (temp_repo.path / "config.txt").write_text("name = demo\n")
    temp_repo.git("add", "config.txt")
    temp_repo.git("commit", "-q", "-m", "config")
    (temp_repo.path / "config.txt").write_text(f"name = demo\ntoken = {FAKE_TOKEN}\n")
    temp_repo.git("add", "config.txt")
    old = temp_repo.git("rev-parse", "HEAD:config.txt").strip()
    staged = temp_repo.git("rev-parse", ":config.txt").strip()
    temp_repo.git("replace", old, staged)
    temp_repo.git("config", "core.useReplaceRefs", "true")  # the variable must win over config
    hidden = temp_repo.run(GIT, "diff", "--cached", "--quiet")
    assert hidden.returncode == 0, "the replace ref no longer hides the staged change from git"

    result = make(temp_repo, "secrets", path=tools_path(tmp_path))

    assert_leak_found(result)


def test_secrets_blocks_a_staged_token_replaced_by_a_clean_blob_and_edited_after_staging(
    temp_repo: TempRepo, tmp_path: Path
) -> None:
    (temp_repo.path / "config.txt").write_text(f"token = {FAKE_TOKEN}\n")
    (temp_repo.path / "notes.txt").write_text("plain text\n")
    temp_repo.git("add", "config.txt", "notes.txt")
    secret = temp_repo.git("rev-parse", ":config.txt").strip()
    clean = temp_repo.git("rev-parse", ":notes.txt").strip()
    temp_repo.git("replace", secret, clean)
    (temp_repo.path / "config.txt").write_text("edited after staging\n")
    assert FAKE_TOKEN not in temp_repo.git("cat-file", "-p", ":config.txt"), (
        "the replace ref no longer hides the staged blob from git"
    )

    result = make(temp_repo, "secrets", path=tools_path(tmp_path))

    assert_leak_found(result)


# Global and system git config can rewrite the diff gitleaks reads (a textconv driver, color), so
# make secrets reads none. These tests set it where TempRepo.env points git: its empty global
# config file, a GIT_CONFIG_SYSTEM file, and the isolated HOME's attributes.

SCAN = (
    "env",
    "-u",
    "GITLEAKS_CONFIG",
    "-u",
    "GITLEAKS_CONFIG_TOML",
    "gitleaks",
    "git",
    "--pre-commit",
    "--staged",
    "--redact",
    "--no-banner",
    "--ignore-gitleaks-allow",
)
HIDING_DRIVER = f'[diff "hide"]\n\ttextconv = {shutil.which("true")}\n'
NO_GLOBAL_CONFIG = {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}


def stage_token_in_committed_config(repo: TempRepo) -> None:
    (repo.path / "config.txt").write_text("name = demo\n")
    repo.git("add", "config.txt")
    repo.git("commit", "-q", "-m", "config")
    (repo.path / "config.txt").write_text(f"name = demo\ntoken = {FAKE_TOKEN}\n")
    repo.git("add", "config.txt")


def run_with(repo: TempRepo, env: dict[str, str], *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, cwd=repo.path, env=env, capture_output=True, text=True, check=False)


def make_with(repo: TempRepo, env: dict[str, str], target: str) -> subprocess.CompletedProcess[str]:
    """Run a target under `env`. Under `make test` the outer make's flags would reach it."""
    env = {k: v for k, v in env.items() if k not in {"MAKEFLAGS", "MFLAGS", "MAKELEVEL"}}
    return run_with(repo, env, MAKE, "-f", "Makefile", "--no-print-directory", target)


def test_secrets_blocks_a_token_a_global_textconv_driver_hides(
    temp_repo: TempRepo, tmp_path: Path
) -> None:
    stage_token_in_committed_config(temp_repo)
    (temp_repo.path / ".git" / "info").mkdir(exist_ok=True)
    (temp_repo.path / ".git" / "info" / "attributes").write_text("*.txt diff=hide\n")
    temp_repo.empty_config.write_text(HIDING_DRIVER)
    assert FAKE_TOKEN not in temp_repo.git("diff", "--cached"), "the driver no longer hides it"

    result = make(temp_repo, "secrets", path=tools_path(tmp_path))

    assert_leak_found(result)


def test_secrets_blocks_a_token_global_color_hides(temp_repo: TempRepo, tmp_path: Path) -> None:
    stage_token_in_committed_config(temp_repo)
    temp_repo.empty_config.write_text("[color]\n\tui = always\n")
    path = tools_path(tmp_path)
    hidden = run_with(temp_repo, temp_repo.env(path), *SCAN)
    assert hidden.returncode == 0, "color no longer hides the token from gitleaks"

    result = make(temp_repo, "secrets", path=path)

    assert_leak_found(result)


def test_secrets_blocks_a_token_a_system_textconv_driver_hides(
    temp_repo: TempRepo, tmp_path: Path
) -> None:
    stage_token_in_committed_config(temp_repo)
    (temp_repo.path / ".git" / "info").mkdir(exist_ok=True)
    (temp_repo.path / ".git" / "info" / "attributes").write_text("*.txt diff=hide\n")
    system = tmp_path / "system.gitconfig"
    system.write_text(HIDING_DRIVER)
    env = temp_repo.env(tools_path(tmp_path))
    del env["GIT_CONFIG_NOSYSTEM"]
    env["GIT_CONFIG_SYSTEM"] = str(system)
    shown = run_with(temp_repo, env, GIT, "diff", "--cached")
    assert shown.returncode == 0, shown.stderr
    assert FAKE_TOKEN not in shown.stdout, "the system driver no longer hides it"

    result = make_with(temp_repo, env, "secrets")

    assert_leak_found(result)


def test_secrets_fails_when_git_cannot_read_the_index(temp_repo: TempRepo, tmp_path: Path) -> None:
    stage_token_in_committed_config(temp_repo)
    garbage = tmp_path / "garbage.index"
    garbage.write_bytes(b"not an index\0\1\2\3" * 8)
    env = temp_repo.env(tools_path(tmp_path)) | {"GIT_INDEX_FILE": str(garbage)}
    passed = run_with(temp_repo, env, *SCAN)
    assert passed.returncode == 0, "gitleaks no longer passes when its git call fails"

    result = make_with(temp_repo, env, "secrets")

    assert result.returncode != 0
    assert "secrets: git cannot read the staged changes" in result.stderr, result.stderr
    assert FAKE_TOKEN not in result.stdout + result.stderr


def test_secrets_refuses_a_path_only_the_scans_attribute_files_show_as_binary(
    temp_repo: TempRepo, tmp_path: Path, isolated: Path
) -> None:
    stage_token_in_committed_config(temp_repo)
    (isolated / ".config" / "git").mkdir(parents=True)
    (isolated / ".config" / "git" / "attributes").write_text("*.txt -diff\n")
    empty_attributes = tmp_path / "empty.gitattributes"
    empty_attributes.touch()
    temp_repo.empty_config.write_text(f"[core]\n\tattributesFile = {empty_attributes}\n")
    env = temp_repo.env(tools_path(tmp_path))
    env.pop("XDG_CONFIG_HOME", None)
    numstat = run_with(temp_repo, env, GIT, "diff", "--cached", "--numstat")
    assert numstat.stdout.startswith("1\t0\tconfig.txt"), numstat.stdout + numstat.stderr
    blind = run_with(temp_repo, env | NO_GLOBAL_CONFIG, *SCAN)
    assert blind.returncode == 0, "the scan's config no longer shows config.txt as binary"
    assert make_with(temp_repo, env, "binaries").returncode == 0

    result = make_with(temp_repo, env, "secrets")

    assert result.returncode != 0
    assert "secrets: without global config git shows these as binary" in result.stderr
    assert "config.txt" in result.stderr
    assert FAKE_TOKEN not in result.stdout + result.stderr


def test_secrets_fails_without_gitleaks(temp_repo: TempRepo, tmp_path: Path) -> None:
    (temp_repo.path / "notes.txt").write_text("plain text\n")
    temp_repo.git("add", "notes.txt")

    result = make(temp_repo, "secrets", path=tools_path(tmp_path, without="gitleaks"))

    assert result.returncode != 0


# make secrets-range and make secrets-history: gitleaks over commits, for CI and for the scan
# before the repository turns public (SPEC-open-source.md, New Behavior 8). Both scan with
# make secrets' isolation and refuse its .gitleaks* files.

RANGE_BINARY_MESSAGE = (
    "secrets-range: these are binary in the PR's commits, or in main merged into them, so"
    " gitleaks can't read them; rebase onto main rather than merging it in"
)


def commit_file(repo: TempRepo, name: str, content: bytes, message: str) -> str:
    """Commit `content` as `name` and return the new commit's id."""
    (repo.path / name).write_bytes(content)
    repo.git("add", name)
    repo.git("commit", "-q", "-m", message)
    return head(repo).strip()


def merge_resolving_a_conflict_with(repo: TempRepo, name: str, content: bytes) -> str:
    """Merge a side branch into main, both having changed `shared.txt`, and resolve the
    conflict by also adding `name` with `content`, so only the merge commit holds it.
    Return the merge commit's id."""
    commit_file(repo, "shared.txt", b"base\n", "base")
    repo.git("switch", "-q", "-c", "side")
    commit_file(repo, "shared.txt", b"side\n", "side")
    repo.git("switch", "-q", "main")
    commit_file(repo, "shared.txt", b"main\n", "main")
    conflict = repo.run(GIT, "merge", "-q", "side")
    assert conflict.returncode != 0, "the merge no longer conflicts"
    (repo.path / "shared.txt").write_text("resolved\n")
    (repo.path / name).write_bytes(content)
    repo.git("add", "shared.txt", name)
    repo.git("commit", "-q", "--no-edit")
    assert name not in repo.git("log", "-p", "--format=", "-1"), (
        "git log -p now shows a merge's diff by default, so the merge test proves nothing"
    )
    return head(repo).strip()


def secrets_range(
    repo: TempRepo, base: str, head_rev: str, path: str
) -> subprocess.CompletedProcess[str]:
    return make(repo, "secrets-range", f"BASE={base}", f"HEAD={head_rev}", path=path)


def gitleaks_alone(repo: TempRepo, path: str, log_opts: str) -> subprocess.CompletedProcess[str]:
    """The scan line without the target's refusals, to show what gitleaks does on its own."""
    command = (*SCAN[:7], "--redact", "--no-banner", "--ignore-gitleaks-allow")
    return run_with(repo, repo.env(path) | NO_GLOBAL_CONFIG, *command, f"--log-opts={log_opts}")


def test_secrets_range_finds_a_token_committed_in_the_range(
    temp_repo: TempRepo, tmp_path: Path
) -> None:
    base = head(temp_repo).strip()
    commit_file(temp_repo, "config.txt", f"token = {FAKE_TOKEN}\n".encode(), "token")
    tip = commit_file(temp_repo, "notes.txt", b"plain text\n", "notes")

    result = secrets_range(temp_repo, base, tip, tools_path(tmp_path))

    assert_leak_found(result)


def test_secrets_range_passes_a_clean_range(temp_repo: TempRepo, tmp_path: Path) -> None:
    base = head(temp_repo).strip()
    tip = commit_file(temp_repo, "notes.txt", b"plain text\n", "notes")

    result = secrets_range(temp_repo, base, tip, tools_path(tmp_path))

    assert result.returncode == 0, result.stderr


def test_secrets_range_finds_a_token_added_only_in_a_merge_resolution(
    temp_repo: TempRepo, tmp_path: Path
) -> None:
    base = head(temp_repo).strip()
    merge = merge_resolving_a_conflict_with(
        temp_repo, "config.txt", f"token = {FAKE_TOKEN}\n".encode()
    )

    result = secrets_range(temp_repo, base, merge, tools_path(tmp_path))

    assert_leak_found(result)


def test_secrets_range_refuses_a_base_that_is_not_a_commit_here(
    temp_repo: TempRepo, tmp_path: Path
) -> None:
    unknown = "0123456789abcdef0123456789abcdef01234567"
    tip = commit_file(temp_repo, "config.txt", f"token = {FAKE_TOKEN}\n".encode(), "token")
    path = tools_path(tmp_path)
    passed = gitleaks_alone(temp_repo, path, f"--diff-merges=first-parent {unknown}..{tip}")
    assert passed.returncode == 0, "gitleaks no longer passes when its git call fails"

    result = secrets_range(temp_repo, unknown, tip, path)

    assert result.returncode != 0
    assert f"secrets-range: {unknown} is not a commit in this clone" in result.stderr
    assert FAKE_TOKEN not in result.stdout + result.stderr


@pytest.mark.parametrize("missing", ["BASE", "HEAD"])
def test_secrets_range_refuses_without_base_or_head(
    temp_repo: TempRepo, tmp_path: Path, missing: str
) -> None:
    revs = {"BASE": head(temp_repo).strip(), "HEAD": head(temp_repo).strip()}
    del revs[missing]
    args = [f"{name}={rev}" for name, rev in revs.items()]

    result = make(temp_repo, "secrets-range", *args, path=tools_path(tmp_path))

    assert result.returncode != 0
    assert "secrets-range: set BASE=<rev> and HEAD=<rev>" in result.stderr


@pytest.mark.parametrize(
    ("files", "hidden"),
    [
        ({"image.bin": BINARY}, "image.bin"),
        (
            {".gitattributes": b"*.txt -diff\n", "config.txt": f"token = {FAKE_TOKEN}\n".encode()},
            "config.txt",
        ),
    ],
    ids=["binary", "-diff hides a token"],
)
def test_secrets_range_refuses_what_gitleaks_cannot_read_in_the_range(
    temp_repo: TempRepo, tmp_path: Path, files: dict[str, bytes], hidden: str
) -> None:
    base = head(temp_repo).strip()
    for name, content in files.items():
        commit_file(temp_repo, name, content, name)
    tip = head(temp_repo).strip()
    path = tools_path(tmp_path)
    blind = gitleaks_alone(temp_repo, path, f"--diff-merges=first-parent {base}..{tip}")
    assert blind.returncode == 0, "gitleaks now reads it, so the refusal proves nothing"

    result = secrets_range(temp_repo, base, tip, path)

    assert result.returncode != 0
    assert RANGE_BINARY_MESSAGE in result.stderr, result.stderr
    assert hidden in result.stderr
    assert FAKE_TOKEN not in result.stdout + result.stderr


def test_secrets_range_refuses_a_binary_added_only_in_a_merge_resolution(
    temp_repo: TempRepo, tmp_path: Path
) -> None:
    base = head(temp_repo).strip()
    merge = merge_resolving_a_conflict_with(temp_repo, "image.bin", BINARY)

    result = secrets_range(temp_repo, base, merge, tools_path(tmp_path))

    assert result.returncode != 0
    assert RANGE_BINARY_MESSAGE in result.stderr, result.stderr
    assert "image.bin" in result.stderr


def remove_blob(repo: TempRepo, name: str) -> None:
    """Delete the loose object of `name`'s blob at HEAD, as a broken or shallow clone lacks it."""
    blob = repo.git("rev-parse", f"HEAD:{name}").strip()
    path = repo.path / ".git" / "objects" / blob[:2] / blob[2:]
    path.unlink()


def test_secrets_range_refuses_when_git_cannot_read_the_range(
    temp_repo: TempRepo, tmp_path: Path
) -> None:
    base = head(temp_repo).strip()
    tip = commit_file(temp_repo, "config.txt", f"token = {FAKE_TOKEN}\n".encode(), "token")
    remove_blob(temp_repo, "config.txt")
    path = tools_path(tmp_path)
    passed = gitleaks_alone(temp_repo, path, f"--diff-merges=first-parent {base}..{tip}")
    assert passed.returncode == 0, "gitleaks no longer passes when its git call fails"

    result = secrets_range(temp_repo, base, tip, path)

    assert result.returncode != 0
    assert "secrets-range: git cannot read the PR's commits without global config" in result.stderr
    assert FAKE_TOKEN not in result.stdout + result.stderr


def test_secrets_range_refuses_a_committed_gitleaks_toml(
    temp_repo: TempRepo, tmp_path: Path
) -> None:
    base = head(temp_repo).strip()
    tip = commit_file(temp_repo, ".gitleaks.toml", b"[allowlist]\n", "rules")

    result = secrets_range(temp_repo, base, tip, tools_path(tmp_path))

    assert result.returncode != 0
    assert "secrets-range: .gitleaks.toml" in result.stderr, result.stderr
    assert "would change or skip gitleaks' rules" in result.stderr


def test_secrets_range_fails_without_gitleaks(temp_repo: TempRepo, tmp_path: Path) -> None:
    base = head(temp_repo).strip()
    tip = commit_file(temp_repo, "notes.txt", b"plain text\n", "notes")

    result = secrets_range(temp_repo, base, tip, tools_path(tmp_path, without="gitleaks"))

    assert result.returncode != 0


def secrets_history(repo: TempRepo, path: str) -> subprocess.CompletedProcess[str]:
    return make(repo, "secrets-history", path=path)


def test_secrets_range_refuses_a_head_that_is_not_a_commit_here(
    temp_repo: TempRepo, tmp_path: Path
) -> None:
    base = head(temp_repo).strip()
    unknown = "0123456789abcdef0123456789abcdef01234567"

    result = secrets_range(temp_repo, base, unknown, tools_path(tmp_path))

    assert result.returncode != 0
    assert f"secrets-range: {unknown} is not a commit in this clone" in result.stderr


# Both commit scans keep make secrets' isolation: gitleaks:allow markers, global git config and
# GITLEAKS_CONFIG can't switch them off. Each case runs against both targets.

COMMIT_SCANS = ["secrets-range", "secrets-history"]


def scan_commits(
    repo: TempRepo, target: str, base: str, env: dict[str, str]
) -> subprocess.CompletedProcess[str]:
    """Run `target` under `env`, over base..HEAD for secrets-range."""
    revs = [f"BASE={base}", f"HEAD={head(repo).strip()}"] if target == "secrets-range" else []
    env = {k: v for k, v in env.items() if k not in {"MAKEFLAGS", "MFLAGS", "MAKELEVEL"}}
    return run_with(repo, env, MAKE, "-f", "Makefile", "--no-print-directory", target, *revs)


@pytest.mark.parametrize("target", COMMIT_SCANS)
def test_commit_scans_refuse_a_shallow_clone(
    temp_repo: TempRepo, tmp_path: Path, target: str
) -> None:
    commit_file(temp_repo, "config.txt", f"token = {FAKE_TOKEN}\n".encode(), "token")
    commit_file(temp_repo, "config.txt", b"name = demo\n", "token removed")
    shallow = TempRepo(tmp_path / "shallow", temp_repo.empty_config)
    cloned = temp_repo.run(
        GIT, "clone", "-q", "--depth", "1", temp_repo.path.as_uri(), "../shallow"
    )
    assert cloned.returncode == 0, cloned.stderr
    tip = head(shallow).strip()

    result = scan_commits(shallow, target, tip, shallow.env(tools_path(tmp_path)))

    assert result.returncode != 0
    assert f"{target}: this clone is shallow" in result.stderr, result.stderr


@pytest.mark.parametrize("target", COMMIT_SCANS)
def test_commit_scans_find_a_token_marked_gitleaks_allow(
    temp_repo: TempRepo, tmp_path: Path, target: str
) -> None:
    base = head(temp_repo).strip()
    commit_file(temp_repo, "config.txt", f"token = {FAKE_TOKEN}  # {ALLOW_MARKER}\n".encode(), "t")

    result = scan_commits(temp_repo, target, base, temp_repo.env(tools_path(tmp_path)))

    assert_leak_found(result)


@pytest.mark.parametrize("target", COMMIT_SCANS)
def test_commit_scans_find_a_token_a_global_textconv_driver_hides(
    temp_repo: TempRepo, tmp_path: Path, target: str
) -> None:
    base = head(temp_repo).strip()
    commit_file(temp_repo, "config.txt", f"token = {FAKE_TOKEN}\n".encode(), "token")
    (temp_repo.path / ".git" / "info").mkdir(exist_ok=True)
    (temp_repo.path / ".git" / "info" / "attributes").write_text("*.txt diff=hide\n")
    temp_repo.empty_config.write_text(HIDING_DRIVER)
    assert FAKE_TOKEN not in temp_repo.git("log", "-p", "--all"), "the driver no longer hides it"

    result = scan_commits(temp_repo, target, base, temp_repo.env(tools_path(tmp_path)))

    assert_leak_found(result)


@pytest.mark.parametrize("target", COMMIT_SCANS)
def test_commit_scans_ignore_a_gitleaks_config_variable(
    temp_repo: TempRepo, tmp_path: Path, target: str
) -> None:
    base = head(temp_repo).strip()
    commit_file(temp_repo, "config.txt", f"token = {FAKE_TOKEN}\n".encode(), "token")
    allow_all = tmp_path / "allow-all.toml"
    allow_all.write_text("[extend]\nuseDefault = true\n\n[allowlist]\npaths = ['''.*''']\n")
    env = temp_repo.env(tools_path(tmp_path)) | {"GITLEAKS_CONFIG": str(allow_all)}
    scan = ("gitleaks", "git", "--redact", "--no-banner", "--log-opts=--all")
    assert run_with(temp_repo, env, *scan).returncode == 0, "the config no longer hides it"

    result = scan_commits(temp_repo, target, base, env)

    assert_leak_found(result)


def test_secrets_history_finds_a_token_on_a_branch_other_than_main(
    temp_repo: TempRepo, tmp_path: Path
) -> None:
    temp_repo.git("switch", "-q", "-c", "other")
    commit_file(temp_repo, "config.txt", f"token = {FAKE_TOKEN}\n".encode(), "token")
    temp_repo.git("switch", "-q", "main")

    result = secrets_history(temp_repo, tools_path(tmp_path))

    assert_leak_found(result)


def test_secrets_history_finds_a_token_added_only_in_a_merge_resolution_on_main(
    temp_repo: TempRepo, tmp_path: Path
) -> None:
    merge_resolving_a_conflict_with(temp_repo, "config.txt", f"token = {FAKE_TOKEN}\n".encode())
    temp_repo.git("branch", "-q", "-D", "side")

    result = secrets_history(temp_repo, tools_path(tmp_path))

    assert_leak_found(result)


def test_secrets_history_passes_a_clean_history_and_lists_its_binaries(
    temp_repo: TempRepo, tmp_path: Path
) -> None:
    commit_file(temp_repo, "notes.txt", b"plain text\n", "notes")
    commit_file(temp_repo, "image.bin", BINARY, "image")

    result = secrets_history(temp_repo, tools_path(tmp_path))

    assert result.returncode == 0, result.stderr
    assert "secrets-history: binary in history, unread by gitleaks:" in result.stdout
    assert "image.bin" in result.stdout
    assert "notes.txt" not in result.stdout


def test_secrets_history_lists_a_binary_added_only_in_a_merge_resolution(
    temp_repo: TempRepo, tmp_path: Path
) -> None:
    merge_resolving_a_conflict_with(temp_repo, "image.bin", BINARY)

    result = secrets_history(temp_repo, tools_path(tmp_path))

    assert result.returncode == 0, result.stderr
    assert "secrets-history: binary in history, unread by gitleaks:" in result.stdout
    assert "image.bin" in result.stdout


def test_secrets_history_refuses_when_git_cannot_read_the_history(
    temp_repo: TempRepo, tmp_path: Path
) -> None:
    commit_file(temp_repo, "config.txt", f"token = {FAKE_TOKEN}\n".encode(), "token")
    remove_blob(temp_repo, "config.txt")
    path = tools_path(tmp_path)
    passed = gitleaks_alone(temp_repo, path, "--all --diff-merges=first-parent")
    assert passed.returncode == 0, "gitleaks no longer passes when its git call fails"

    result = secrets_history(temp_repo, path)

    assert result.returncode != 0
    assert "secrets-history: git cannot read the history without global config" in result.stderr
    assert FAKE_TOKEN not in result.stdout + result.stderr


def test_secrets_history_refuses_a_committed_gitleaks_toml(
    temp_repo: TempRepo, tmp_path: Path
) -> None:
    commit_file(temp_repo, ".gitleaks.toml", b"[allowlist]\n", "rules")

    result = secrets_history(temp_repo, tools_path(tmp_path))

    assert result.returncode != 0
    assert "secrets-history: .gitleaks.toml" in result.stderr, result.stderr
    assert "would change or skip gitleaks' rules" in result.stderr


def test_secrets_history_fails_without_gitleaks(temp_repo: TempRepo, tmp_path: Path) -> None:
    commit_file(temp_repo, "notes.txt", b"plain text\n", "notes")

    result = secrets_history(temp_repo, tools_path(tmp_path, without="gitleaks"))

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
    assert "release: needs gh installed and logged in (gh auth login)" in result.stderr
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
    assert "Docker is not reachable: make e2e needs Docker running" in result.stderr
    assert "macOS host" not in result.stderr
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

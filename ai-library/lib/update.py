"""ai-library/update X.Y.Z: replace the library folder with release vX.Y.Z and install it (SPEC
Installer behaviour step 9).

The release is fetched with `curl`, not `urllib`: GitHub's API answers with a redirect to a
download host, and `urllib` would send the token there too unless told not to; `curl` 7.58.0 and
newer never send an `Authorization` header to another host (without `--location-trusted`, which
`update` never passes; `-q` keeps a `~/.curlrc` from adding it). So `update` needs curl 7.58.0 or
newer: 7.55 to 7.57 would send the token on to the download host (codeload.github.com, still
GitHub), and before 7.55 `-H @-` isn't read, so the request goes out without the token, which fails
while the repo is private. The token reaches `curl` on stdin (`-H @-`), so it is never in a command
line another user could read. `--proto =https` keeps every transfer, the redirect included, on
HTTPS (`-L` would otherwise follow one to `http://` or `ftp://`); `--proto-redir` can only narrow
that, so it adds nothing, but it states the intent and matches routewise's flags.

The swap keeps the old folder as `<library>.old` until the new release's own `install` has run as
a child process: any failure puts the old folder back. Ctrl-C (SIGINT) is recorded for the whole
run instead of raising, so it never cuts a move short: a press before the swap ends as "nothing
changed", an `install` that fails or is stopped rolls back, and once `install` exits 0 the
update completes. The children still get it from the terminal, with their default handler.
Standard library only.
"""

import argparse
import contextlib
import os
import re
import shlex
import shutil
import signal
import stat
import subprocess
from collections.abc import Generator
from pathlib import Path

import plan

REPO = "f0t0n/ai-library"
VERSION = re.compile(r"[0-9]+\.[0-9]+\.[0-9]+")
TOKEN = re.compile(r"[\x21-\x7e]+")  # printable, no spaces: one header line, nothing more
NO_TOKEN = "no GitHub token: set GITHUB_TOKEN, or log in with `gh auth login`"
# Dropped from the environment of curl, tar and the new install (`child_env`); gh keeps them
TOKEN_VARIABLES = frozenset({"GITHUB_TOKEN", "GH_TOKEN"})
CANNOT_RUN = 126  # the shell's code for a program it can't run
INTERRUPTED = 130  # the shell's code for Ctrl-C
STOPPING = "ai-library: Ctrl-C: stopping after the current step\n"
# Bytes a $'...' word holds as they are: printable ASCII but the `'` and `\` that a shell without
# $'...' (dash) would read as the end of a '...' string, so there the word stays one harmless
# literal word, a relative path starting with `$` that names nothing
LITERAL_BYTES = frozenset(range(0x20, 0x7F)) - {ord("'"), ord("\\")}
BASH_ONLY = "(paste it in bash or zsh)"  # what the word means in other shells: see LITERAL_BYTES
# A release's top level, as `git archive` ships it (a test keeps the two equal), each name with
# its kind: the swap deletes the whole library folder, so anything else in it would be lost.
# `.DS_Store` is macOS's own.
RELEASE_FILES = frozenset(
    {
        "install",
        "uninstall",
        "update",
        "harness.toml",
        "ai-library.defaults.toml",
        "README.md",
        "LICENSE",
    }
)
RELEASE_FOLDERS = frozenset({"lib", "skills", "agents", "templates"})
RELEASE_TOP_LEVEL = RELEASE_FILES | RELEASE_FOLDERS
IGNORED = frozenset({".DS_Store"})


class UpdateError(Exception):
    """A clear error for the user: printed on stderr, exit code 2."""


def version_arg(text: str) -> str:
    """`update`'s VERSION: X.Y.Z, digits only, so it can only name a release tag."""
    if not VERSION.fullmatch(text):
        raise argparse.ArgumentTypeError(f"{text!r} is not X.Y.Z (for example 0.2.0)")
    return text


def token() -> str:
    """$GITHUB_TOKEN, else what `gh auth token` prints, else UpdateError."""
    found = os.environ.get("GITHUB_TOKEN", "")
    if not found:
        try:
            done = subprocess.run(
                ["gh", "auth", "token", "--hostname", "github.com"],
                capture_output=True,
                text=True,
                check=False,
            )
        except OSError:  # no gh on PATH
            raise UpdateError(NO_TOKEN) from None
        found = done.stdout.strip() if done.returncode == 0 else ""
    if not found:
        raise UpdateError(NO_TOKEN)
    if not TOKEN.fullmatch(found):
        raise UpdateError("the GitHub token holds a space or a control character")
    return found


def child_env() -> dict[str, str]:
    """The environment for `curl`, `tar` and the new release's `install`: this one without the
    token variables (`GITHUB_TOKEN`, and `GH_TOKEN`, which `gh auth token` may have read). None of
    them reads a token from it: `curl` gets the token on stdin. The rest (PATH, HOME, the locale,
    a proxy `curl` needs) passes as it is."""
    return {name: value for name, value in os.environ.items() if name not in TOKEN_VARIABLES}


def fetch(url: str, target: Path, secret: str) -> bool:
    """`curl url | tar -xz --strip-components=1 -C target`; whether both succeeded."""
    curl = subprocess.Popen(
        # -q first: a user's ~/.curlrc could print the token (verbose) or forward it
        [
            "curl",
            "-q",
            "-fsSL",
            "--proto",
            "=https",
            "--proto-redir",
            "=https",
            "--connect-timeout",
            "30",
            "--max-time",
            "600",
            "-H",
            "@-",
            url,
        ],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        env=child_env(),
    )
    assert curl.stdin is not None and curl.stdout is not None  # both are pipes
    try:
        # Safe on a hostile archive only with tar's defaults (no -P, --absolute-names,
        # --keep-directory-symlink) and an empty new `target`: GNU tar and bsdtar then strip a
        # leading `/` and `..`, and never write through a link. A test pins these arguments.
        tar = subprocess.Popen(
            ["tar", "-xz", "--strip-components=1", "-C", str(target)],
            stdin=curl.stdout,
            env=child_env(),
        )
    except OSError:  # no tar: stop curl before it reads the token
        curl.kill()
        curl.wait()
        raise
    curl.stdout.close()  # tar holds its own copy; curl stops if tar does
    with contextlib.suppress(BrokenPipeError):  # curl stopped early: its exit code says so
        curl.stdin.write(f"Authorization: Bearer {secret}\n".encode())
        curl.stdin.close()
    return (tar.wait(), curl.wait()) == (0, 0)


def odd_entry(folder: Path) -> str:
    """The first path under `folder`, relative to it, that isn't a regular file or a folder (a
    symlink, a named pipe, a socket, a device), or "" if there is none. Never follows a link."""

    def stop(err: OSError) -> None:
        raise err

    for here, folders, files in os.walk(folder, onerror=stop):
        for name in sorted(folders + files):
            path = Path(here) / name
            mode = os.lstat(path).st_mode
            if not (stat.S_ISREG(mode) or stat.S_ISDIR(mode)):
                return path.relative_to(folder).as_posix()
    return ""


def discard(fresh: Path) -> None:
    """Remove a download that won't be used, as far as possible: one that resists (an
    unreadable folder) is left as `<library>.new`, which the next `update` names."""
    shutil.rmtree(fresh, ignore_errors=True)


def download(version: str, target: Path, secret: str) -> None:
    """Release `version` unpacked into `target`, a new folder, holding only regular files and
    folders; on any failure, `target` is removed and UpdateError raised."""
    url = f"https://api.github.com/repos/{REPO}/tarball/v{version}"
    target.mkdir()
    try:
        fetched = fetch(url, target, secret)
    except OSError as err:  # no curl or no tar
        discard(target)
        raise UpdateError(f"cannot run {shown(err.filename)}: {err.strerror}") from None
    if not fetched:
        discard(target)
        raise UpdateError(f"v{version} could not be downloaded ({url}); nothing changed")
    try:
        odd = odd_entry(target)
    except OSError as err:
        discard(target)
        reason = err.strerror or err
        raise UpdateError(f"cannot check v{version} ({reason}); nothing changed") from None
    if odd:  # the new install would refuse a link only in skills/ and agents/, after the swap
        discard(target)
        raise UpdateError(
            f"v{version} holds {plan.escaped(odd)}, which isn't a regular file or a folder; "
            "nothing changed"
        )
    if not (target / "install").is_file():
        discard(target)
        raise UpdateError(f"v{version} has no install script ({url}); nothing changed")


def shown(path: Path | str) -> str:
    """`path` as a message prints it: escaped (`plan.escaped`), so a folder name can't drive the
    terminal, and one that isn't UTF-8 can't make `print` raise on a UTF-8 stdout."""
    return plan.escaped(str(path))


def unshown(path: Path | str) -> bool:
    """Whether `path` holds a character a terminal can't show (one `plan.escaped` writes out)."""
    return plan.escaped(str(path)) != str(path)


def quoted(path: Path | str) -> str:
    r"""`path` as one shell word that is printable ASCII or a path a terminal shows: `shlex.quote`
    when the path is shown as it is, else bash's and zsh's `$'...'` built from its bytes, every
    byte outside printable ASCII, and every `'` and `\`, as `\xHH` (always two digits, so a hex
    letter after it stays itself). Either way the shell reads back the exact bytes."""
    if not unshown(path):
        return shlex.quote(str(path))
    word = "".join(
        chr(byte) if byte in LITERAL_BYTES else f"\\x{byte:02x}" for byte in os.fsencode(path)
    )
    return f"$'{word}'"


def pasteable(command: str, *paths: Path | str) -> str:
    """A shell command built with `quoted` from `paths`, as a message shows it: in backticks, or
    whole and marked when a backtick in it would split the backtick span; also marked "paste it
    in bash or zsh" when a path in it is a `$'...'` word."""
    shown_as = f"`{command}`"
    if "`" in command:
        shown_as = f"{command} (copy all of it: the path holds a backtick)"
    return f"{shown_as} {BASH_ONLY}" if any(map(unshown, paths)) else shown_as


def foreign_entry(library: Path) -> str:
    """The first top-level entry of `library` (sorted) that a release doesn't ship, or ships as
    another kind (a file where a folder belongs, or the other way round); "" if there is none."""
    for name in sorted(os.listdir(library)):
        mode = os.lstat(library / name).st_mode
        shipped = (name in RELEASE_FILES and stat.S_ISREG(mode)) or (
            name in RELEASE_FOLDERS and stat.S_ISDIR(mode)
        )
        if not shipped and name not in IGNORED:
            return name
    return ""


def foreign(library: Path, name: str) -> UpdateError:
    """The refusal of a library folder holding `name`, which the swap would delete."""
    return UpdateError(
        f"{shown(library)} holds {plan.escaped(name)}, which no release ships, and update "
        "replaces that folder whole: move it out first, or install the release into a folder of "
        "its own; "
        "nothing changed"
    )


@contextlib.contextmanager
def recorded_interrupts() -> Generator[list[int], None, None]:
    """While the block runs, Ctrl-C (SIGINT) is recorded in the yielded list instead of raising
    KeyboardInterrupt, and the first press says so on stderr; the previous handler comes back
    afterwards. An ignored SIGINT (a job started under `nohup`) stays ignored."""
    presses: list[int] = []

    def record(signum: int, _frame: object) -> None:
        if not presses:  # os.write: no buffered stream inside a signal handler
            os.write(2, STOPPING.encode())
        presses.append(signum)

    if signal.getsignal(signal.SIGINT) is signal.SIG_IGN:
        yield presses
        return
    previous = signal.signal(signal.SIGINT, record)
    try:
        yield presses
    finally:  # None: a handler not set from Python, which Python can't put back
        signal.signal(signal.SIGINT, signal.SIG_DFL if previous is None else previous)


def run_install(library: Path, root: Path) -> int:
    """Run the new release's `install` on `root` as a child; its exit code. A program that
    can't be started, or Ctrl-C, counts as a failure like any other exit (KeyboardInterrupt
    only where `recorded_interrupts` couldn't take SIGINT over)."""
    try:
        code = subprocess.run(
            [str(library / "install"), "--project", str(root)], check=False, env=child_env()
        ).returncode
    except OSError:
        return CANNOT_RUN
    except KeyboardInterrupt:  # the child got the Ctrl-C too, and may have stopped midway
        return INTERRUPTED
    # Python re-raises an unhandled Ctrl-C as SIGINT, so a stopped `install` ends as -2
    return INTERRUPTED if code == -signal.SIGINT else code


def put_back(library: Path, previous: Path) -> str:
    """The shell command that puts `previous` back as `library`, every path quoted. When
    `library` exists (half deleted, or written to again), it is deleted first, joined with `&&`
    so a delete that fails again stops the move: a plain `mv` would nest the old release."""
    move = f"mv {quoted(previous)} {quoted(library)}"
    return f"rm -rf {quoted(library)} && {move}" if os.path.lexists(library) else move


def roll_back(library: Path, previous: Path, version: str, code: int, root: Path) -> UpdateError:
    """Put `previous` back as `library`; the error to raise, which says what is where and
    the install command that finishes the job for `root`."""
    # Even an exit 2 may follow a write that failed partway (a full disk), so the hint is always
    # given: re-running the old release's install is safe and puts its files back. The path is
    # absolute and quoted, so it runs this library's install from any folder, and it names the
    # project when that isn't the library's parent, or it would install somewhere else.
    paths = [library / "install"]
    command = quoted(library / "install")
    if Path(os.path.realpath(library.parent)) != Path(os.path.realpath(root)):
        paths.append(root)
        command += f" --project {quoted(root)}"
    failed = f"v{version} did not install (exit {code}), and putting the previous release back"
    try:
        shutil.rmtree(library)
        previous.rename(library)
    except OSError as err:  # put_back deletes first if the delete stopped partway
        return UpdateError(
            f"{failed} failed ({err.strerror}): it is in {shown(previous)}; "
            f"put it back with {pasteable(put_back(library, previous), library, previous)}, "
            f"then run {pasteable(command, *paths)}"
        )
    return UpdateError(
        f"v{version} did not install (exit {code}), so the previous release is back in "
        f"{shown(library.name)}/; if the install stopped partway, the project may be half "
        f"updated: run {pasteable(command, *paths)}"
    )


def swap(library: Path, fresh: Path, previous: Path, version: str) -> None:
    """`library` becomes `previous` and `fresh` becomes `library`; if either move fails, the
    old folder is back where it was, `fresh` is removed and UpdateError raised."""
    name = foreign_entry(library)  # again: the download takes minutes, and a file saved meanwhile
    if name:  # would go with the old release
        discard(fresh)
        raise foreign(library, name)
    try:
        library.rename(previous)
    except OSError as err:
        discard(fresh)
        raise UpdateError(
            f"cannot move {shown(library.name)}/ aside ({err.strerror}); nothing changed"
        ) from None
    try:
        fresh.rename(library)
    except OSError as err:
        try:
            previous.rename(library)
        except OSError:
            raise UpdateError(
                f"cannot move v{version} into place ({err.strerror}), nor the previous release "
                f"back: it is in {shown(previous)}; put it back with "
                f"{pasteable(put_back(library, previous), library, previous)}"
            ) from None
        discard(fresh)
        raise UpdateError(
            f"cannot move v{version} into place ({err.strerror}); nothing changed"
        ) from None


def refuse(library: Path, root: Path) -> tuple[Path, Path]:
    """`<library>.new` and `<library>.old`, after refusing a library folder `update` mustn't
    replace (a clone, a symlink, one that holds the project or anything a release doesn't ship)
    and the leftovers of an update that stopped."""
    if (library / ".git").exists():
        raise UpdateError(f"{shown(library)} is a clone of the ai-library repo; update it with git")
    if library.is_symlink():  # the swap would move the link, not the folder it points to
        raise UpdateError(f"{shown(library)} is a symlink; replace it with a copy of the folder")
    found = os.stat(library)  # compared as files: a symlinked path or another case is the same
    if any(os.path.samestat(found, os.stat(folder)) for folder in (root, *root.parents)):
        raise UpdateError(
            f"the project {shown(root)} is {shown(library)} or inside it, and update replaces "
            "that folder whole; nothing changed"
        )
    name = foreign_entry(library)
    if name:
        raise foreign(library, name)
    fresh = library.with_name(f"{library.name}.new")
    previous = library.with_name(f"{library.name}.old")
    if os.path.lexists(fresh):
        raise UpdateError(f"{shown(fresh)} is left from an update that stopped; delete it")
    if os.path.lexists(previous):
        raise UpdateError(
            f"{shown(previous)} is left from an update that stopped: if {shown(library.name)}/ "
            f"is missing or incomplete, put this folder back with "
            f"{pasteable(put_back(library, previous), library, previous)}; "
            "otherwise delete it"
        )
    return fresh, previous


def held_download(version: str, fresh: Path, presses: list[int]) -> None:
    """The token, then release `version` into `fresh`, as `download`; a Ctrl-C recorded in
    `presses` by the end (`gh`, `curl` or `tar` may or may not have stopped for it) removes
    `fresh` and raises UpdateError saying nothing changed."""
    interrupted = f"interrupted (Ctrl-C) before v{version} was swapped in; nothing changed"
    if presses:  # pressed during the checks before it
        raise UpdateError(interrupted)
    try:
        download(version, fresh, token())
    except UpdateError:
        if presses:
            raise UpdateError(interrupted) from None
        raise
    if presses:
        discard(fresh)
        raise UpdateError(interrupted)


def update(library: Path, version: str, root: Path) -> str:
    """Replace `library` with release `version` and run its `install` on `root`; return what
    was done. On any failure the old folder comes back and UpdateError is raised. Ctrl-C is
    held throughout (`recorded_interrupts`): it ends the run only where that leaves no half
    state, and never with a traceback."""
    with recorded_interrupts() as presses:
        fresh, previous = refuse(library, root)
        held_download(version, fresh, presses)
        swap(library, fresh, previous, version)
        code = INTERRUPTED if presses else run_install(library, root)
        if code != 0:
            raise roll_back(library, previous, version, code, root)
        try:  # from here a press is ignored: the new release is installed
            shutil.rmtree(previous)
        except OSError as err:  # installed all the same: say so, and what blocks the next update
            return (
                f"updated {shown(library.name)}/ to v{version}, but cannot delete "
                f"{shown(previous)} "
                f"({err.strerror}): delete it before the next update"
            )
    return f"updated {shown(library.name)}/ to v{version}"

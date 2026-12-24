"""The command, in-process, with the fake docker first on PATH (SPEC.md, Testing Strategy, CLI)."""

import os
import subprocess
import tempfile
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path
from typing import BinaryIO

import pytest

import cli
import docker
import images
from cli import ExitCode, failure_message
from conftest import FakeDocker
from fake_docker import USAGE

DEV_IMAGE = "markitdown-converter-dev:0.1.10"
SANDBOX = [
    "--rm",
    "-i",
    "--pull",
    "never",
    "--network",
    "none",
    "--cap-drop",
    "ALL",
    "--security-opt",
    "no-new-privileges",
    "--read-only",
    "--tmpfs",
    "/tmp",
]
EXPECTED_ERROR = (
    "convert-to-markdown: error: conversion failed: "
    "markitdown._exceptions.FileConversionException: File conversion failed after 1 attempts:\n"
    " - PdfConverter threw PDFSyntaxError with message: No /Root object! - Is this really a PDF?\n"
)


@pytest.fixture
def ready(fake_docker: FakeDocker) -> FakeDocker:
    """The fake docker with the dev image already built."""
    fake_docker.add_image(DEV_IMAGE)
    return fake_docker


@pytest.fixture
def system_temp(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """An empty folder that is the system temp folder."""
    folder = tmp_path / "system-temp"
    folder.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(folder))
    return folder


@pytest.fixture
def work(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, system_temp: Path) -> Path:
    """An empty folder that is the current directory."""
    folder = tmp_path / "work"
    folder.mkdir()
    monkeypatch.chdir(folder)
    return folder


@contextmanager
def _mode(path: Path, mode: int) -> Generator[None]:
    """Give `path` a mode for the block, then restore it, so tmp_path can be cleaned."""
    old = path.stat().st_mode & 0o777
    path.chmod(mode)
    try:
        yield
    finally:
        path.chmod(old)


def _input(folder: Path, name: str = "report.pdf", data: bytes = b"%PDF-1.4 fake") -> Path:
    source = folder / name
    source.write_bytes(data)
    return source


def _files(folder: Path) -> set[str]:
    return {path.name for path in folder.iterdir()}


# A successful conversion.


def test_writes_the_markdown_beside_the_input_and_prints_its_absolute_path(
    ready: FakeDocker, work: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    _input(work)

    code = cli.main(["report.pdf"])

    out, err = capfd.readouterr()
    assert code == ExitCode.OK
    assert out == f"{work / 'report.md'}\n"
    assert err == ""
    assert (work / "report.md").read_bytes() == b"# converted\n%PDF-1.4 fake"
    assert _files(work) == {"report.pdf", "report.md"}


def test_the_run_holds_every_sandbox_flag_and_the_suffix_hint(
    ready: FakeDocker, work: Path
) -> None:
    _input(work)

    cli.main(["report.pdf"])

    (run,) = ready.calls_of("run")
    assert run == ["run", *SANDBOX, DEV_IMAGE, "-x", ".pdf"]


def test_the_run_never_has_a_tty_or_a_mount(ready: FakeDocker, work: Path) -> None:
    _input(work)

    cli.main(["--keep-data-uris", "report.pdf"])

    (run,) = ready.calls_of("run")
    assert not {"-t", "--tty", "-it", "-v", "--volume", "--mount"} & set(run)


def test_keep_data_uris_is_passed_to_markitdown_only_when_given(
    ready: FakeDocker, work: Path
) -> None:
    _input(work)

    cli.main(["-f", "--keep-data-uris", "report.pdf"])
    cli.main(["-f", "report.pdf"])

    with_flag, without = ready.calls_of("run")
    assert with_flag[-3:] == ["-x", ".pdf", "--keep-data-uris"]
    assert "--keep-data-uris" not in without


def test_an_input_without_a_suffix_gets_no_suffix_hint(ready: FakeDocker, work: Path) -> None:
    _input(work, "README")

    assert cli.main(["README"]) == ExitCode.OK

    (run,) = ready.calls_of("run")
    assert run[-1] == DEV_IMAGE
    assert (work / "README.md").exists()


def test_the_output_gets_the_mode_the_umask_allows(ready: FakeDocker, work: Path) -> None:
    _input(work)
    old = os.umask(0o027)
    try:
        cli.main(["report.pdf"])
    finally:
        os.umask(old)

    assert (work / "report.md").stat().st_mode & 0o777 == 0o666 & ~0o027


@pytest.mark.usefixtures("ready")
def test_output_to_stdout_prints_only_the_markdown(
    work: Path, system_temp: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    _input(work)

    code = cli.main(["-o", "-", "report.pdf"])

    out, err = capfd.readouterr()
    assert code == ExitCode.OK
    assert out == "# converted\n%PDF-1.4 fake"
    assert err == ""
    assert _files(work) == {"report.pdf"}
    assert _files(system_temp) == set()


@pytest.mark.usefixtures("ready")
def test_output_to_stdout_works_beside_a_read_only_input(
    work: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    _input(work)

    with _mode(work, 0o500):
        code = cli.main(["-o", "-", "report.pdf"])

    out, _ = capfd.readouterr()
    assert code == ExitCode.OK
    assert out == "# converted\n%PDF-1.4 fake"


def test_output_into_a_directory(ready: FakeDocker, work: Path) -> None:
    _input(work)
    (work / "notes").mkdir()

    assert cli.main(["-o", "notes/", "report.pdf"]) == ExitCode.OK

    assert (work / "notes" / "report.md").read_bytes().startswith(b"# converted")


def test_force_replaces_an_existing_output(ready: FakeDocker, work: Path) -> None:
    _input(work)
    (work / "report.md").write_text("old")

    assert cli.main(["-f", "report.pdf"]) == ExitCode.OK

    assert (work / "report.md").read_bytes().startswith(b"# converted")


def test_force_over_a_symlink_replaces_the_link_and_leaves_its_target(
    ready: FakeDocker, work: Path
) -> None:
    _input(work)
    target = work / "elsewhere.txt"
    target.write_bytes(b"keep me")
    (work / "out.md").symlink_to(target)

    assert cli.main(["-f", "-o", "out.md", "report.pdf"]) == ExitCode.OK

    assert not (work / "out.md").is_symlink()
    assert (work / "out.md").read_bytes().startswith(b"# converted")
    assert target.read_bytes() == b"keep me"


# The image.


def test_a_missing_image_is_built_once_with_a_notice(
    fake_docker: FakeDocker, work: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    _input(work)

    first = cli.main(["report.pdf"])
    first_out, first_err = capfd.readouterr()
    second = cli.main(["-f", "report.pdf"])
    _, second_err = capfd.readouterr()

    assert (first, second) == (ExitCode.OK, ExitCode.OK)
    (build,) = fake_docker.calls_of("build")
    assert build == [
        "build",
        "--label",
        "io.github.f0t0n.markitdown-converter=1",
        "-t",
        DEV_IMAGE,
        "https://github.com/microsoft/markitdown.git#v0.1.10",
    ]
    notices = [line for line in first_err.splitlines() if line.startswith("convert-to-markdown:")]
    assert len(notices) == 1
    assert "a few minutes" in notices[0]
    assert "1 GB" in notices[0]
    assert first_out == f"{work / 'report.md'}\n"
    assert "Step 1/9" in first_err
    assert "#1 building (fake)" in first_err
    assert second_err == ""


def test_an_installation_uses_the_regular_image(
    fake_docker: FakeDocker, work: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "installation"
    root.mkdir()
    (root / "INSTALLED").write_text("v0.1.0\n")
    monkeypatch.setattr(cli, "ROOT", root)
    fake_docker.add_image("markitdown-converter:0.1.10")
    _input(work)

    assert cli.main(["report.pdf"]) == ExitCode.OK

    (run,) = fake_docker.calls_of("run")
    assert "markitdown-converter:0.1.10" in run
    assert DEV_IMAGE not in run


def test_this_clone_uses_the_dev_image() -> None:
    assert docker.image(cli.ROOT) == DEV_IMAGE


def test_installed_must_be_a_regular_file(tmp_path: Path) -> None:
    (tmp_path / "INSTALLED").mkdir()

    assert docker.image(tmp_path) == DEV_IMAGE


# Each exit code from its documented cause; stdout empty and nothing left behind on failure.


def _assert_failed(
    code: int, expected: ExitCode, work: Path, before: set[str], capfd: pytest.CaptureFixture[str]
) -> str:
    """Assert the code, an empty stdout, an error line and no new file; return stderr."""
    out, err = capfd.readouterr()
    assert code == expected
    assert out == ""
    # argparse puts its usage line before its error line.
    assert any(line.startswith("convert-to-markdown: error:") for line in err.splitlines())
    assert _files(work) == before
    return err


def test_a_failed_build_is_exit_5(
    fake_docker: FakeDocker,
    work: Path,
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("FAKE_DOCKER_BUILD", "fail")
    _input(work)

    code = cli.main(["report.pdf"])

    out, err = capfd.readouterr()
    assert code == ExitCode.IMAGE_FAILED
    assert out == ""
    assert "convert-to-markdown: error: building the image" in err
    assert _files(work) == {"report.pdf"}
    assert fake_docker.calls_of("run") == []


def test_no_docker_on_path_is_exit_4(
    work: Path, isolated: Path, monkeypatch: pytest.MonkeyPatch, capfd: pytest.CaptureFixture[str]
) -> None:
    empty = work.parent / "empty-bin"
    empty.mkdir()
    monkeypatch.setenv("PATH", str(empty))
    _input(work)

    code = cli.main(["report.pdf"])

    err = _assert_failed(code, ExitCode.DOCKER_UNAVAILABLE, work, {"report.pdf"}, capfd)
    assert "docker not found" in err


def test_a_stopped_daemon_is_exit_4(
    fake_docker: FakeDocker,
    work: Path,
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("FAKE_DOCKER_DAEMON", "down")
    _input(work)

    code = cli.main(["report.pdf"])

    err = _assert_failed(code, ExitCode.DOCKER_UNAVAILABLE, work, {"report.pdf"}, capfd)
    assert "start Docker" in err
    assert fake_docker.calls_of("build") == []


@pytest.mark.parametrize(
    ("run", "expected"),
    [
        ("exit:125", ExitCode.DOCKER_UNAVAILABLE),
        ("exit:126", ExitCode.IMAGE_FAILED),
        ("exit:127", ExitCode.IMAGE_FAILED),
        ("exit:3", ExitCode.CONVERSION_FAILED),
    ],
)
@pytest.mark.usefixtures("ready")
def test_docker_run_exit_codes_map_to_ours(
    work: Path,
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
    run: str,
    expected: ExitCode,
) -> None:
    monkeypatch.setenv("FAKE_DOCKER_RUN", run)
    _input(work)

    code = cli.main(["report.pdf"])

    err = _assert_failed(code, expected, work, {"report.pdf"}, capfd)
    assert f"fake failure {run}" in err


def test_a_traceback_is_relayed_as_its_exception_message_only(
    ready: FakeDocker,
    work: Path,
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("FAKE_DOCKER_RUN", "partial")
    _input(work)

    code = cli.main(["report.pdf"])

    err = _assert_failed(code, ExitCode.CONVERSION_FAILED, work, {"report.pdf"}, capfd)
    assert err == EXPECTED_ERROR


def test_an_argument_error_on_stdout_is_relayed(
    ready: FakeDocker,
    work: Path,
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("FAKE_DOCKER_RUN", "usage")
    _input(work)

    code = cli.main(["-o", "-", "report.pdf"])

    err = _assert_failed(code, ExitCode.CONVERSION_FAILED, work, {"report.pdf"}, capfd)
    assert err == f"convert-to-markdown: error: conversion failed: {USAGE}\n"


def test_a_failure_leaves_an_existing_output_unchanged(
    ready: FakeDocker, work: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FAKE_DOCKER_RUN", "traceback")
    _input(work)
    (work / "report.md").write_bytes(b"old")

    assert cli.main(["-f", "report.pdf"]) == ExitCode.CONVERSION_FAILED

    assert (work / "report.md").read_bytes() == b"old"
    assert _files(work) == {"report.pdf", "report.md"}


@pytest.mark.usefixtures("ready")
def test_control_characters_in_a_relayed_message_are_escaped(
    work: Path, monkeypatch: pytest.MonkeyPatch, capfd: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("FAKE_DOCKER_RUN", "hostile")
    _input(work)

    code = cli.main(["report.pdf"])

    err = _assert_failed(code, ExitCode.CONVERSION_FAILED, work, {"report.pdf"}, capfd)
    # splitlines() has already made the \r a line break.
    assert err == (
        "convert-to-markdown: error: conversion failed: markitdown._exceptions."
        "FileConversionException: \\x1b]52;c;cm0gLXJmIH4=\\x07bad\tline\n\\x9b2J\n"
    )


@pytest.mark.usefixtures("ready")
def test_control_characters_in_a_file_name_are_escaped(
    work: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    code = cli.main(["\x1b[2Jmissing.pdf"])

    err = _assert_failed(code, ExitCode.USAGE, work, set(), capfd)
    assert "\x1b" not in err
    assert "\\x1b[2Jmissing.pdf: input path holds a control character" in err


@pytest.mark.usefixtures("ready")
def test_control_characters_in_an_argument_error_are_escaped(
    work: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    code = cli.main(["a.pdf", "\x1b]52;c;Zm9v\x07b.pdf"])

    err = _assert_failed(code, ExitCode.USAGE, work, set(), capfd)
    assert "\x1b" not in err
    assert "\x07" not in err
    assert "unrecognized arguments: \\x1b]52;c;Zm9v\\x07b.pdf\n" in err


def test_an_existing_output_without_force_is_exit_3_before_docker(
    ready: FakeDocker, work: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    _input(work)
    (work / "report.md").write_bytes(b"old")

    code = cli.main(["report.pdf"])

    err = _assert_failed(code, ExitCode.OUTPUT_EXISTS, work, {"report.pdf", "report.md"}, capfd)
    assert "-f" in err
    assert (work / "report.md").read_bytes() == b"old"
    assert ready.calls() == []


def test_an_output_that_appears_during_the_conversion_is_not_replaced(
    ready: FakeDocker, work: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _input(work)
    real_convert = docker.convert

    def convert_while_someone_writes(
        ref: str, source: Path, out: BinaryIO, keep_data_uris: bool
    ) -> None:
        (work / "report.md").write_bytes(b"theirs")
        real_convert(ref, source, out, keep_data_uris)

    monkeypatch.setattr(docker, "convert", convert_while_someone_writes)

    assert cli.main(["report.pdf"]) == ExitCode.OUTPUT_EXISTS

    assert (work / "report.md").read_bytes() == b"theirs"
    assert _files(work) == {"report.pdf", "report.md"}


def test_an_output_folder_the_tool_cannot_write_is_exit_2_before_any_build(
    fake_docker: FakeDocker, work: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    _input(work)
    (work / "ro").mkdir()

    with _mode(work / "ro", 0o500):
        code = cli.main(["-o", "ro/", "report.pdf"])

    err = _assert_failed(code, ExitCode.USAGE, work, {"report.pdf", "ro"}, capfd)
    assert "error: ro: cannot write the output there: Permission denied\n" in err
    assert _files(work / "ro") == set()
    assert fake_docker.calls() == []


@pytest.mark.usefixtures("ready")
def test_an_unreadable_input_is_exit_2(work: Path, capfd: pytest.CaptureFixture[str]) -> None:
    source = _input(work)

    with _mode(source, 0o000):
        code = cli.main(["report.pdf"])

    err = _assert_failed(code, ExitCode.USAGE, work, {"report.pdf"}, capfd)
    assert "convert-to-markdown: error: report.pdf: Permission denied\n" in err


@pytest.mark.parametrize(
    "argv",
    [["missing.pdf"], ["-"], ["https://example.com/a.pdf"], [], ["--bad", "report.pdf"]],
)
def test_usage_errors_are_exit_2_before_docker(
    ready: FakeDocker, work: Path, capfd: pytest.CaptureFixture[str], argv: list[str]
) -> None:
    _input(work)

    code = cli.main(argv)

    _assert_failed(code, ExitCode.USAGE, work, {"report.pdf"}, capfd)
    assert ready.calls() == []


def test_a_control_character_in_a_path_is_exit_2_before_docker_and_escaped_on_stderr(
    ready: FakeDocker, work: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    name = "report\x1b]52;c;aGk=\x07.pdf"
    _input(work, name)

    code = cli.main([name])

    err = _assert_failed(code, ExitCode.USAGE, work, {name}, capfd)
    assert "report\\x1b]52;c;aGk=\\x07.pdf: input path holds a control character" in err
    assert ready.calls() == []


def test_help_is_exit_0_on_stdout(capfd: pytest.CaptureFixture[str]) -> None:
    code = cli.main(["--help"])

    out, _ = capfd.readouterr()
    assert code == ExitCode.OK
    assert out.startswith("usage: convert-to-markdown")


# --help (SPEC.md, Help; Success Criterion 9). Its sections are blocks split by blank lines, each
# opened by its heading.

# The width the hand-wrapped parts of --help are written for.
HELP_WIDTH = 80
HELP_HEADINGS = [
    "usage: convert-to-markdown [-o PATH|-] [-f] [--keep-data-uris] [--rebuild] INPUT",
    "Convert one document to Markdown with markitdown 0.1.10, run in a sandboxed",
    "Formats (advice, not a closed list: the exit code is the real answer):",
    "Options:",
    "Output path rules, checked in this order before Docker runs:",
    "Examples:",
    "Output streams (the same whether a person or an agent runs it):",
    "Exit codes:",
    "Image:",
    "Uninstall:",
]


def _help(capfd: pytest.CaptureFixture[str]) -> str:
    assert cli.main(["--help"]) == ExitCode.OK
    out, err = capfd.readouterr()
    assert err == ""
    return out


def _section(text: str, heading: str) -> str:
    """The block of --help that the line `heading` opens, joined into one line of words."""
    (block,) = [block for block in text.split("\n\n") if block.startswith(heading)]
    return " ".join(block.split())


def test_a_usage_error_is_never_coloured(
    monkeypatch: pytest.MonkeyPatch, capfd: pytest.CaptureFixture[str]
) -> None:
    # Python 3.14's argparse colours usage when stderr is a terminal, or with FORCE_COLOR.
    monkeypatch.setenv("FORCE_COLOR", "1")
    monkeypatch.delenv("NO_COLOR", raising=False)
    monkeypatch.delenv("PYTHON_COLORS", raising=False)

    assert cli.main(["--bogus"]) == ExitCode.USAGE

    out, err = capfd.readouterr()
    assert out == ""
    assert err.startswith(f"{HELP_HEADINGS[0]}\n       convert-to-markdown --prepare\n")
    assert "\x1b" not in err


def test_help_holds_every_section_in_order(capfd: pytest.CaptureFixture[str]) -> None:
    text = _help(capfd)

    assert [block.splitlines()[0] for block in text.split("\n\n")] == HELP_HEADINGS
    assert text.endswith("\n")
    assert not text.endswith("\n\n")


def test_help_names_the_uninstaller(capfd: pytest.CaptureFixture[str]) -> None:
    section = _section(_help(capfd), "Uninstall:")

    assert section.startswith("Uninstall: ~/.local/share/convert-to-markdown/uninstall ")


# --uninstall is a signpost (SPEC.md, Command): it names the uninstaller and removes nothing.


@pytest.mark.parametrize(
    "others",
    [
        [],
        ["a.csv"],
        ["-f", "--keep-data-uris", "-o", "b.md", "a.csv"],
        ["--prepare"],
        ["--rebuild"],
    ],
)
def test_uninstall_names_the_uninstaller_and_removes_nothing(
    work: Path, ready: FakeDocker, capfd: pytest.CaptureFixture[str], others: list[str]
) -> None:
    (work / "a.csv").write_text("a\n", encoding="utf-8")
    before = sorted(work.rglob("*"))

    assert cli.main([*others, "--uninstall"]) == ExitCode.USAGE

    out, err = capfd.readouterr()
    assert out == ""
    assert err.startswith(HELP_HEADINGS[0])
    assert err.endswith(
        "\nconvert-to-markdown: error: --uninstall removes nothing here; to remove the installed"
        " convert-to-markdown, run:\n  ~/.local/share/convert-to-markdown/uninstall\n"
    )
    assert ready.calls() == []
    assert ready.images() == [DEV_IMAGE]
    assert sorted(work.rglob("*")) == before


def test_help_wins_over_uninstall(capfd: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["--uninstall", "--help"]) == ExitCode.OK

    assert capfd.readouterr().out.startswith("usage: ")


def test_a_file_named_like_uninstall_still_converts(
    work: Path, ready: FakeDocker, capfd: pytest.CaptureFixture[str]
) -> None:
    (work / "--uninstall").write_text("a\n", encoding="utf-8")

    assert cli.main(["-o", "out.md", "--", "--uninstall"]) == ExitCode.OK

    assert (work / "out.md").is_file()


def test_help_fits_its_width_in_ascii(capfd: pytest.CaptureFixture[str]) -> None:
    text = _help(capfd)

    assert text.isascii()
    assert max(len(line) for line in text.splitlines()) <= HELP_WIDTH


def test_help_usage_lists_every_form(capfd: pytest.CaptureFixture[str]) -> None:
    usage = _help(capfd).split("\n\n")[0]

    assert usage.splitlines() == [
        "usage: convert-to-markdown [-o PATH|-] [-f] [--keep-data-uris] [--rebuild] INPUT",
        "       convert-to-markdown --prepare",
        "       convert-to-markdown --rebuild",
        "       convert-to-markdown -h | --help",
    ]


def test_help_formats_match_formats(capfd: pytest.CaptureFixture[str]) -> None:
    block = next(b for b in _help(capfd).split("\n\n") if b.startswith("Formats"))
    rows = [line.split() for line in block.splitlines() if line.startswith("  ")]

    assert len(rows) == len(docker.FORMATS)
    for row, (family, extensions, note) in zip(rows, docker.FORMATS, strict=True):
        assert " ".join(row).startswith(f"{family} {' '.join(extensions)}")
        assert " ".join(row).endswith(f"({note})" if note else extensions[-1])
    assert "The suffix decides the converter" in _section(block, "Formats")


def test_help_options_name_every_flag(capfd: pytest.CaptureFixture[str]) -> None:
    options = _section(_help(capfd), "Options:")

    for row in (
        "INPUT one existing regular file",
        "-o, --output PATH a file",
        "-f, --force replace",
        "--prepare build the image if it is missing",
        "--rebuild rebuild the image from scratch",
        "-h, --help show this help",
    ):
        assert f" {row}" in options
    assert " --keep-data-uris (markitdown option) " in options


def test_help_path_rules_are_numbered_1_to_9(capfd: pytest.CaptureFixture[str]) -> None:
    block = next(b for b in _help(capfd).split("\n\n") if b.startswith("Output path rules"))
    numbers = [line.split(".")[0].strip() for line in block.splitlines()[1:] if line[2] != " "]

    assert numbers == [str(n) for n in range(1, 10)]
    assert "control character" in _section(block, "Output path rules")


def test_help_examples_cover_each_way_to_call_it(capfd: pytest.CaptureFixture[str]) -> None:
    examples = _section(_help(capfd), "Examples:")

    for call in (
        "convert-to-markdown report.pdf ",
        "convert-to-markdown -o notes/ report.pdf ",
        "convert-to-markdown -o out.md report.docx ",
        "convert-to-markdown -o - report.pdf ",
        "convert-to-markdown -f report.pdf ",
        "convert-to-markdown --keep-data-uris deck.pptx ",
        "convert-to-markdown --prepare ",
    ):
        assert call in examples


def test_help_states_the_stream_contract(capfd: pytest.CaptureFixture[str]) -> None:
    streams = _section(_help(capfd), "Output streams")

    assert "stdout on success, exactly one line: the absolute path written" in streams
    assert "stderr everything else" in streams
    assert "convert-to-markdown: error: conversion failed: <message>" in streams


def test_help_exit_codes_match_exit_code(capfd: pytest.CaptureFixture[str]) -> None:
    block = next(b for b in _help(capfd).split("\n\n") if b.startswith("Exit codes:"))
    codes = [int(line.split()[0]) for line in block.splitlines()[1:] if line[2] != " "]
    section = _section(block, "Exit codes:")

    assert codes == [int(code) for code in ExitCode]
    for code in ExitCode:
        assert f" {int(code)} {code.meaning}" in section
        assert code.action in section


def test_help_image_names_both_contexts_and_the_sandbox(
    capfd: pytest.CaptureFixture[str],
) -> None:
    image = _section(_help(capfd), "Image:")

    assert "markitdown-converter:0.1.10 when run from an installation" in image
    assert f"{DEV_IMAGE} when run from a clone" in image
    assert "github.com/microsoft/markitdown.git#v0.1.10" in image
    assert docker.BUILD_COST in image
    assert " ".join(SANDBOX) in image
    assert "Audio (.wav .mp3 .m4a .mp4) is not supported" in image


def test_ctrl_c_is_exit_130_and_leaves_no_temp_file(
    ready: FakeDocker, work: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _input(work)

    def interrupted(ref: str, source: Path, out: BinaryIO, keep_data_uris: bool) -> None:
        out.write(b"# half")
        raise KeyboardInterrupt

    monkeypatch.setattr(docker, "convert", interrupted)

    assert cli.main(["report.pdf"]) == ExitCode.INTERRUPTED

    assert _files(work) == {"report.pdf"}


# The message relayed from markitdown.


def test_the_last_exception_line_and_what_follows_it_are_the_message() -> None:
    stderr = (
        "Traceback (most recent call last):\n"
        "markitdown._exceptions.MissingDependencyException: first\n"
        "\nDuring handling of the above exception, another exception occurred:\n\n"
        "Traceback (most recent call last):\n"
        '  File "x", line 1\n'
        "markitdown._exceptions.UnsupportedFormatException: second\n"
        "detail line\n"
    )

    assert failure_message(stderr, "", 1) == (
        "markitdown._exceptions.UnsupportedFormatException: second\ndetail line"
    )


def test_stderr_without_an_exception_line_is_relayed_whole() -> None:
    assert failure_message("  something odd\nhappened \n", "ignored", 1) == (
        "something odd\nhappened"
    )


def test_empty_stderr_relays_the_captured_stdout() -> None:
    assert failure_message("\n", "usage: bad\n", 2) == "usage: bad"


def test_nothing_captured_names_the_exit_code() -> None:
    assert failure_message("", "", 3) == "markitdown exited with code 3 and no message"


# --prepare: build only when missing, then exit (Success Criterion 8).


def test_prepare_with_the_image_present_builds_nothing(
    ready: FakeDocker, work: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    code = cli.main(["--prepare"])

    out, err = capfd.readouterr()
    assert code == ExitCode.OK
    assert (out, err) == ("", "")
    assert ready.calls_of("build") == []
    assert ready.calls_of("run") == []


def test_prepare_with_the_image_missing_builds_it_once(
    fake_docker: FakeDocker, work: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    code = cli.main(["--prepare"])

    out, err = capfd.readouterr()
    assert code == ExitCode.OK
    assert out == ""
    assert "convert-to-markdown: building the image" in err
    (build,) = fake_docker.calls_of("build")
    assert "--no-cache" not in build
    assert fake_docker.images() == [DEV_IMAGE]
    assert _files(work) == set()


# Docker's ways to fail before a conversion: the fake's variable, its value, the exit code.
IMAGE_FAILURES = [
    ("FAKE_DOCKER_DAEMON", "down", ExitCode.DOCKER_UNAVAILABLE),
    ("FAKE_DOCKER_BUILD", "fail", ExitCode.IMAGE_FAILED),
]


@pytest.mark.parametrize("failure", IMAGE_FAILURES)
@pytest.mark.usefixtures("fake_docker")
def test_prepare_fails_as_a_conversion_would(
    work: Path,
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
    failure: tuple[str, str, ExitCode],
) -> None:
    variable, value, expected = failure
    monkeypatch.setenv(variable, value)

    code = cli.main(["--prepare"])

    _assert_failed(code, expected, work, set(), capfd)


@pytest.mark.parametrize(
    "argv", [["--prepare", "report.pdf"], ["--prepare", "--rebuild"], ["-f"], ["-o", "-"]]
)
def test_prepare_with_input_or_rebuild_and_no_input_at_all_are_exit_2(
    ready: FakeDocker, work: Path, capfd: pytest.CaptureFixture[str], argv: list[str]
) -> None:
    _input(work)

    code = cli.main(argv)

    _assert_failed(code, ExitCode.USAGE, work, {"report.pdf"}, capfd)
    assert ready.calls() == []


# An image at the tag without the tool's label is never used (SPEC-v0.1.1.md, backlog B5).

FOREIGN_ERROR = (
    f"convert-to-markdown: error: the image {DEV_IMAGE} was not built by this tool (it lacks the"
    " label io.github.f0t0n.markitdown-converter=1); to keep it, first run:"
    f" docker tag {DEV_IMAGE} <name>; then clear the tag with: docker image rm {DEV_IMAGE},"
    " and re-run\n"
)


@pytest.mark.parametrize("argv", [["report.pdf"], ["--prepare"]])
def test_a_foreign_image_at_the_tag_is_exit_5_and_never_run_or_replaced(
    fake_docker: FakeDocker, work: Path, capfd: pytest.CaptureFixture[str], argv: list[str]
) -> None:
    foreign = fake_docker.add_image(DEV_IMAGE, labeled=False)
    _input(work)

    code = cli.main(argv)

    err = _assert_failed(code, ExitCode.IMAGE_FAILED, work, {"report.pdf"}, capfd)
    assert err == FOREIGN_ERROR
    assert fake_docker.calls_of("build") == []
    assert fake_docker.calls_of("run") == []
    assert fake_docker.images() == [DEV_IMAGE]
    assert fake_docker.image_ids() == [foreign]


def test_the_tools_own_image_is_inspected_for_its_id_and_config(
    ready: FakeDocker, work: Path
) -> None:
    _input(work)

    assert cli.main(["report.pdf"]) == ExitCode.OK

    inspect = ["image", "inspect", "--format", "{{.Id}} {{json .Config}}", DEV_IMAGE]
    assert ready.calls()[0] == inspect
    assert [call[0] for call in ready.calls()] == ["image", "run"]


def test_the_fakes_missing_inspect_still_makes_prepare_build(
    ready: FakeDocker, work: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FAKE_DOCKER_INSPECT", "missing")

    assert cli.main(["--prepare"]) == ExitCode.OK

    assert len(ready.calls_of("build")) == 1


@pytest.mark.parametrize(
    ("labeled", "config"),
    [(True, '{"Labels":{"io.github.f0t0n.markitdown-converter":"1"}}'), (False, "{}")],
)
def test_the_fake_prints_an_images_config_as_docker_does(
    fake_docker: FakeDocker, labeled: bool, config: str
) -> None:
    # Docker 29.10.1 on the macOS host, 2026-12-14 (tasks/todo.md, Checkpoint F): an image built
    # without labels has no "Labels" in its config.
    image_id = fake_docker.add_image(DEV_IMAGE, labeled=labeled)

    found = subprocess.run(
        ["docker", "image", "inspect", "--format", docker.OWNERSHIP, DEV_IMAGE],
        capture_output=True,
        text=True,
        check=True,
    )

    assert found.stdout == f"{image_id} {config}\n"


LABELS = '{"Labels":{"io.github.f0t0n.markitdown-converter":"1","other":"x"}}'


@pytest.mark.parametrize(
    ("config", "ours"),
    [
        (LABELS, True),
        ('{"Labels":{"io.github.f0t0n.markitdown-converter":"1"}}', True),
        ("null", False),
        ("{}", False),
        ('{"Labels":null}', False),
        ('{"Labels":{}}', False),
        ('{"Labels":{"io.github.f0t0n.other":"1"}}', False),
        ('{"Labels":{"io.github.f0t0n.markitdown-converter":"0"}}', False),
        ('{"Labels":{"io.github.f0t0n.markitdown-converter":"true"}}', False),
        ('{"Labels":{"io.github.f0t0n.markitdown-converter":1}}', False),
        ('{"Labels":["io.github.f0t0n.markitdown-converter=1"]}', False),
        ('["io.github.f0t0n.markitdown-converter=1"]', False),
        ("", False),
        ("{not json", False),
    ],
)
def test_carries_label_only_for_the_labels_exact_key_and_value(config: str, ours: bool) -> None:
    assert docker.carries_label(config) is ours


def test_exit_5_names_a_foreign_image_and_its_remedy() -> None:
    assert "an image this tool didn't build" in ExitCode.IMAGE_FAILED.meaning
    assert "docker image rm" in ExitCode.IMAGE_FAILED.action


# --rebuild: from scratch, then the replaced image goes if nothing else holds it.

REBUILD = [
    "build",
    "--pull",
    "--no-cache",
    "--label",
    "io.github.f0t0n.markitdown-converter=1",
    "-t",
    DEV_IMAGE,
    "https://github.com/microsoft/markitdown.git#v0.1.10",
]


def test_rebuild_alone_builds_from_scratch_and_removes_the_replaced_image(
    fake_docker: FakeDocker, work: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    old = fake_docker.add_image(DEV_IMAGE)

    code = cli.main(["--rebuild"])

    out, _ = capfd.readouterr()
    assert code == ExitCode.OK
    assert out == ""
    assert fake_docker.calls_of("build") == [REBUILD]
    assert ["image", "rm", old] in fake_docker.calls()
    assert old not in fake_docker.image_ids()
    assert fake_docker.images() == [DEV_IMAGE]
    assert fake_docker.calls_of("run") == []


def test_rebuild_with_input_rebuilds_then_converts(
    fake_docker: FakeDocker, work: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    fake_docker.add_image(DEV_IMAGE)
    _input(work)

    code = cli.main(["--rebuild", "report.pdf"])

    out, _ = capfd.readouterr()
    assert code == ExitCode.OK
    assert out == f"{work / 'report.md'}\n"
    commands = [call[0] for call in fake_docker.calls() if call[0] in {"build", "run"}]
    assert commands == ["build", "run"]
    assert fake_docker.calls_of("build") == [REBUILD]


@pytest.mark.parametrize("argv", [["--rebuild"], ["--rebuild", "report.pdf"]])
def test_rebuild_refuses_a_foreign_image_at_the_tag_before_building(
    fake_docker: FakeDocker, work: Path, capfd: pytest.CaptureFixture[str], argv: list[str]
) -> None:
    foreign = fake_docker.add_image(DEV_IMAGE, labeled=False)
    _input(work)

    code = cli.main(argv)

    err = _assert_failed(code, ExitCode.IMAGE_FAILED, work, {"report.pdf"}, capfd)
    assert err == FOREIGN_ERROR
    assert fake_docker.calls_of("build") == []
    assert [call for call in fake_docker.calls() if call[:2] == ["image", "rm"]] == []
    assert fake_docker.calls_of("run") == []
    assert fake_docker.images() == [DEV_IMAGE]
    assert fake_docker.image_ids() == [foreign]


def test_rebuild_with_an_existing_output_is_exit_3_before_docker(
    ready: FakeDocker, work: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    _input(work)
    (work / "report.md").write_bytes(b"old")

    code = cli.main(["--rebuild", "report.pdf"])

    _assert_failed(code, ExitCode.OUTPUT_EXISTS, work, {"report.pdf", "report.md"}, capfd)
    assert ready.calls() == []


def test_rebuild_with_the_image_missing_builds_and_removes_nothing(
    fake_docker: FakeDocker, work: Path
) -> None:
    assert cli.main(["--rebuild"]) == ExitCode.OK

    assert fake_docker.calls_of("build") == [REBUILD]
    assert [call for call in fake_docker.calls() if call[:2] == ["image", "rm"]] == []
    assert fake_docker.images() == [DEV_IMAGE]


def test_rebuild_keeps_an_unchanged_image(
    fake_docker: FakeDocker, work: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    old = fake_docker.add_image(DEV_IMAGE)
    monkeypatch.setenv("FAKE_DOCKER_BUILD_ID", old)

    assert cli.main(["--rebuild"]) == ExitCode.OK

    assert [call for call in fake_docker.calls() if call[:2] == ["image", "rm"]] == []
    assert fake_docker.image_ids() == [old]


@pytest.mark.parametrize(
    "others", [["markitdown-converter:0.1.10"], ["markitdown-converter:0.1.10", "mine:1"]]
)
def test_rebuild_never_removes_an_id_other_tags_still_hold(
    fake_docker: FakeDocker, work: Path, others: list[str]
) -> None:
    # A dev and a regular build of one version can share an ID through the build cache.
    shared = fake_docker.add_image(DEV_IMAGE)
    for ref in others:
        fake_docker.add_image(ref, image_id=shared)

    assert cli.main(["--rebuild"]) == ExitCode.OK

    assert [call for call in fake_docker.calls() if call[:2] == ["image", "rm"]] == []
    assert fake_docker.images() == sorted([DEV_IMAGE, *others])
    assert shared in fake_docker.image_ids()


def test_rebuild_still_succeeds_when_docker_refuses_to_remove_the_old_image(
    fake_docker: FakeDocker,
    work: Path,
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
) -> None:
    old = fake_docker.add_image(DEV_IMAGE)
    monkeypatch.setenv("FAKE_DOCKER_IN_USE", old)

    code = cli.main(["--rebuild"])

    out, err = capfd.readouterr()
    assert code == ExitCode.OK
    assert out == ""
    assert f"convert-to-markdown: warning: could not remove the replaced image {old}" in err
    assert old in fake_docker.image_ids()


@pytest.mark.parametrize("failure", IMAGE_FAILURES)
def test_a_failed_rebuild_keeps_the_old_image(
    fake_docker: FakeDocker,
    work: Path,
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
    failure: tuple[str, str, ExitCode],
) -> None:
    variable, value, expected = failure
    old = fake_docker.add_image(DEV_IMAGE)
    monkeypatch.setenv(variable, value)

    code = cli.main(["--rebuild"])

    _assert_failed(code, expected, work, set(), capfd)
    assert fake_docker.image_ids() == [old]
    assert fake_docker.images() == [DEV_IMAGE]


# remove_images and lib/images.py: one repository's labeled images, never forced.


@pytest.fixture
def many(fake_docker: FakeDocker) -> FakeDocker:
    """The current and an older dev image, a regular one, an unlabeled one in the dev
    repository and an unrelated one."""
    fake_docker.add_image(DEV_IMAGE)
    fake_docker.add_image("markitdown-converter-dev:0.1.9")
    fake_docker.add_image("markitdown-converter:0.1.9")
    fake_docker.add_image("markitdown-converter-dev:mine", labeled=False)
    fake_docker.add_image("other:1", labeled=False)
    return fake_docker


UNTOUCHED = ["markitdown-converter-dev:mine", "markitdown-converter:0.1.9", "other:1"]


def _removals(fake: FakeDocker) -> list[list[str]]:
    return [call for call in fake.calls() if call[:2] == ["image", "rm"]]


def test_remove_images_keeps_the_kept_one_and_other_repositories(many: FakeDocker) -> None:
    refused = docker.remove_images(docker.DEV_REPOSITORY, keep=DEV_IMAGE)

    assert refused == []
    assert many.images() == sorted([DEV_IMAGE, *UNTOUCHED])
    assert _removals(many) == [["image", "rm", "markitdown-converter-dev:0.1.9"]]


def test_remove_images_without_keep_removes_every_labeled_one(many: FakeDocker) -> None:
    assert docker.remove_images(docker.DEV_REPOSITORY, keep=None) == []

    assert many.images() == UNTOUCHED


def test_remove_images_returns_what_docker_refused(
    many: FakeDocker, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FAKE_DOCKER_IN_USE", "markitdown-converter-dev:0.1.9")

    refused = docker.remove_images(docker.DEV_REPOSITORY, keep=None)

    assert refused == ["markitdown-converter-dev:0.1.9"]
    assert many.images() == sorted(["markitdown-converter-dev:0.1.9", *UNTOUCHED])


def test_remove_images_with_the_daemon_down_raises(
    many: FakeDocker, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FAKE_DOCKER_DAEMON", "down")

    with pytest.raises(docker.DockerUnavailableError, match="start Docker"):
        docker.remove_images(docker.DEV_REPOSITORY, keep=None)


def test_images_prune_keeps_only_the_current_dev_image(
    many: FakeDocker, capfd: pytest.CaptureFixture[str]
) -> None:
    code = images.main(["prune"])

    out, _ = capfd.readouterr()
    assert code == ExitCode.OK
    assert out == ""
    assert many.images() == sorted([DEV_IMAGE, *UNTOUCHED])


def test_images_remove_removes_every_dev_image(many: FakeDocker) -> None:
    assert images.main(["remove"]) == ExitCode.OK

    assert many.images() == UNTOUCHED


def test_images_in_an_installation_works_on_the_regular_repository(
    many: FakeDocker, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "installation"
    root.mkdir()
    (root / "INSTALLED").write_text("v0.1.0\n")
    monkeypatch.setattr(cli, "ROOT", root)

    assert images.main(["remove"]) == ExitCode.OK

    assert "markitdown-converter:0.1.9" not in many.images()
    assert "markitdown-converter-dev:0.1.9" in many.images()


def test_images_prune_warns_about_an_image_in_use_and_succeeds(
    many: FakeDocker, monkeypatch: pytest.MonkeyPatch, capfd: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("FAKE_DOCKER_IN_USE", "markitdown-converter-dev:0.1.9")

    code = images.main(["prune"])

    _, err = capfd.readouterr()
    assert code == ExitCode.OK
    assert "convert-to-markdown: warning: kept markitdown-converter-dev:0.1.9" in err


def test_images_remove_fails_when_an_image_is_in_use(
    many: FakeDocker, monkeypatch: pytest.MonkeyPatch, capfd: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("FAKE_DOCKER_IN_USE", DEV_IMAGE)

    code = images.main(["remove"])

    _, err = capfd.readouterr()
    assert code == 1
    assert f"convert-to-markdown: warning: kept {DEV_IMAGE}" in err
    assert many.images() == sorted([DEV_IMAGE, *UNTOUCHED])


def test_images_with_the_daemon_down_is_exit_4(
    many: FakeDocker, monkeypatch: pytest.MonkeyPatch, capfd: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("FAKE_DOCKER_DAEMON", "down")

    code = images.main(["prune"])

    _, err = capfd.readouterr()
    assert code == ExitCode.DOCKER_UNAVAILABLE
    assert err.startswith("convert-to-markdown: error:")


@pytest.mark.parametrize("argv", [[], ["prune", "remove"], ["--prepare"], ["clean"]])
def test_images_with_bad_arguments_is_exit_2(
    many: FakeDocker, capfd: pytest.CaptureFixture[str], argv: list[str]
) -> None:
    code = images.main(argv)

    _, err = capfd.readouterr()
    assert code == ExitCode.USAGE
    assert "usage: images.py prune|remove" in err
    assert many.calls() == []

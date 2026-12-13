"""Output path rules (SPEC.md, Output path)."""

import os
from pathlib import Path

import pytest

from paths import OutputExistsError, UsageError, default_output, resolve_output


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("docs/a.pdf", "docs/a.md"),
        ("docs/a.tar.gz", "docs/a.tar.md"),
        ("docs/README", "docs/README.md"),
    ],
)
def test_default_output_replaces_the_last_suffix_beside_the_input(
    source: str, expected: str
) -> None:
    assert default_output(Path(source)) == Path(expected)


def _input(folder: Path, name: str = "a.pdf") -> Path:
    source = folder / name
    source.write_text("input")
    return source


# Rule 1: INPUT must exist and be a regular file.


def test_rule_1_a_missing_input_is_a_usage_error(tmp_path: Path) -> None:
    with pytest.raises(UsageError, match="not found"):
        resolve_output(tmp_path / "missing.pdf", None, force=False)


def test_rule_1_a_directory_input_is_a_usage_error(tmp_path: Path) -> None:
    with pytest.raises(UsageError, match="not a regular file"):
        resolve_output(tmp_path, None, force=False)


def test_rule_1_comes_before_stdout(tmp_path: Path) -> None:
    with pytest.raises(UsageError, match="not found"):
        resolve_output(tmp_path / "missing.pdf", "-", force=False)


# Rule 1 also refuses a control character in INPUT's path: a name someone else chose could hold a
# terminal escape (OSC 52 writes the clipboard).


@pytest.mark.parametrize("name", ["a\x1b]52;c;aGk=\x07.pdf", "a\nb.pdf", "a\tb.pdf", "a\x7f.pdf"])
def test_rule_1_a_control_character_in_the_input_is_a_usage_error(
    tmp_path: Path, name: str
) -> None:
    with pytest.raises(UsageError, match="control character"):
        resolve_output(_input(tmp_path, name), "-", force=False)


def test_rule_1_a_control_character_in_the_input_folder_is_a_usage_error(tmp_path: Path) -> None:
    folder = tmp_path / "in\x1b[2J"
    folder.mkdir()

    with pytest.raises(UsageError, match="control character"):
        resolve_output(_input(folder), "-", force=False)


def test_rule_1_refuses_a_control_character_before_checking_existence(tmp_path: Path) -> None:
    with pytest.raises(UsageError, match="control character"):
        resolve_output(tmp_path / "missing\x1b.pdf", None, force=False)


# Rule 2: no -o, the output sits beside INPUT.


@pytest.mark.parametrize(
    ("name", "expected"),
    [("a.pdf", "a.md"), ("a.tar.gz", "a.tar.md"), ("README", "README.md")],
)
def test_rule_2_no_output_goes_beside_the_input(tmp_path: Path, name: str, expected: str) -> None:
    source = _input(tmp_path, name)

    assert resolve_output(source, None, force=False) == tmp_path / expected


# Rule 3: -o - is stdout, and rules 8 and 9 don't apply.


def test_rule_3_dash_is_stdout(tmp_path: Path) -> None:
    assert resolve_output(_input(tmp_path), "-", force=False) is None


def test_rule_3_stdout_skips_the_exists_check_on_the_default_output(tmp_path: Path) -> None:
    source = _input(tmp_path)
    (tmp_path / "a.md").write_text("existing")

    assert resolve_output(source, "-", force=False) is None


def test_rule_3_stdout_skips_the_same_file_check(tmp_path: Path) -> None:
    assert resolve_output(_input(tmp_path, "a.md"), "-", force=False) is None


# Rule 4: -o ending in / must be an existing directory.


def test_rule_4_trailing_slash_on_a_directory_writes_the_stem_there(tmp_path: Path) -> None:
    source = _input(tmp_path, "a.tar.gz")
    out = tmp_path / "out"
    out.mkdir()

    assert resolve_output(source, f"{out}/", force=False) == out / "a.tar.md"


def test_rule_4_trailing_slash_on_a_missing_directory_is_a_usage_error(tmp_path: Path) -> None:
    with pytest.raises(UsageError, match="no such directory"):
        resolve_output(_input(tmp_path), f"{tmp_path}/out/", force=False)


def test_rule_4_trailing_slash_on_a_file_is_a_usage_error(tmp_path: Path) -> None:
    (tmp_path / "out.md").write_text("a file")

    with pytest.raises(UsageError, match="no such directory"):
        resolve_output(_input(tmp_path), f"{tmp_path}/out.md/", force=True)


# Rule 5: -o naming an existing directory.


def test_rule_5_an_existing_directory_gets_the_stem(tmp_path: Path) -> None:
    out = tmp_path / "out"
    out.mkdir()

    assert resolve_output(_input(tmp_path), str(out), force=False) == out / "a.md"


def test_rule_5_comes_before_rule_6_for_a_directory_with_a_suffix(tmp_path: Path) -> None:
    out = tmp_path / "out.d"
    out.mkdir()

    assert resolve_output(_input(tmp_path), str(out), force=False) == out / "a.md"


# Rule 6: -o with a suffix is the output file as given; its parent must exist.


def test_rule_6_a_suffix_is_the_file_exactly_as_given(tmp_path: Path) -> None:
    target = tmp_path / "notes.txt"

    assert resolve_output(_input(tmp_path), str(target), force=False) == target


def test_rule_6_a_relative_file_is_kept_relative(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = _input(tmp_path)
    monkeypatch.chdir(tmp_path)

    assert resolve_output(source, "out.md", force=False) == Path("out.md")


def test_rule_6_a_missing_parent_is_a_usage_error_and_creates_nothing(tmp_path: Path) -> None:
    with pytest.raises(UsageError, match="no such directory"):
        resolve_output(_input(tmp_path), f"{tmp_path}/new/out.md", force=False)

    assert not (tmp_path / "new").exists()


# Rule 7: -o with no suffix that doesn't exist is ambiguous.


def test_rule_7_no_suffix_and_missing_is_ambiguous(tmp_path: Path) -> None:
    with pytest.raises(UsageError, match="ambiguous: end it with / for a directory"):
        resolve_output(_input(tmp_path), f"{tmp_path}/out", force=False)


def test_rule_7_an_empty_output_is_a_usage_error_not_the_current_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = _input(tmp_path)
    (tmp_path / "a.md").write_text("existing")
    monkeypatch.chdir(tmp_path)

    with pytest.raises(UsageError, match="-o needs a path"):
        resolve_output(source, "", force=True)


def test_rule_7_does_not_apply_to_an_existing_file_without_a_suffix(tmp_path: Path) -> None:
    target = tmp_path / "out"
    target.write_text("existing")

    assert resolve_output(_input(tmp_path), str(target), force=True) == target


# Rule 8: the output is INPUT itself, even with -f.


def test_rule_8_default_output_equal_to_the_input_is_a_usage_error(tmp_path: Path) -> None:
    with pytest.raises(UsageError, match="same file"):
        resolve_output(_input(tmp_path, "a.md"), None, force=True)


def test_rule_8_comes_before_rule_9_without_force(tmp_path: Path) -> None:
    with pytest.raises(UsageError, match="same file"):
        resolve_output(_input(tmp_path, "a.md"), None, force=False)


def test_rule_8_a_hard_link_to_the_input_is_the_same_file(tmp_path: Path) -> None:
    source = _input(tmp_path)
    link = tmp_path / "link.md"
    os.link(source, link)

    with pytest.raises(UsageError, match="same file"):
        resolve_output(source, str(link), force=True)


# Rule 8 also refuses a control character in the output's absolute path: stdout prints it raw.


def test_rule_8_a_control_character_in_the_output_is_a_usage_error(tmp_path: Path) -> None:
    with pytest.raises(UsageError, match="control character"):
        resolve_output(_input(tmp_path), str(tmp_path / "b\x1b[31m.md"), force=True)


def test_rule_8_a_control_character_in_the_current_folder_is_a_usage_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = tmp_path / "cwd\x07"
    folder.mkdir()
    _input(folder)
    monkeypatch.chdir(folder)

    with pytest.raises(UsageError, match="control character"):
        resolve_output(Path("a.pdf"), None, force=False)


def test_rule_8_a_control_character_comes_before_rule_9(tmp_path: Path) -> None:
    source = _input(tmp_path)
    (tmp_path / "b\n.md").write_text("existing")

    with pytest.raises(UsageError, match="control character"):
        resolve_output(source, str(tmp_path / "b\n.md"), force=False)


def test_rule_8_stdout_skips_the_output_control_character_check(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = tmp_path / "cwd\x07"
    folder.mkdir()
    monkeypatch.chdir(folder)

    assert resolve_output(_input(tmp_path), "-", force=False) is None


# Rule 9: an existing output.


def test_rule_9_an_existing_file_without_force_names_force(tmp_path: Path) -> None:
    source = _input(tmp_path)
    (tmp_path / "a.md").write_text("existing")

    with pytest.raises(OutputExistsError, match="-f"):
        resolve_output(source, None, force=False)


def test_rule_9_an_existing_file_with_force_is_the_output(tmp_path: Path) -> None:
    source = _input(tmp_path)
    (tmp_path / "a.md").write_text("existing")

    assert resolve_output(source, None, force=True) == tmp_path / "a.md"


def test_rule_9_a_directory_in_the_way_is_a_usage_error(tmp_path: Path) -> None:
    source = _input(tmp_path)
    out = tmp_path / "out"
    (out / "a.md").mkdir(parents=True)

    with pytest.raises(UsageError, match="not a regular file"):
        resolve_output(source, str(out), force=True)


def test_rule_9_a_fifo_in_the_way_is_a_usage_error(tmp_path: Path) -> None:
    # A FIFO, not a socket: macOS caps socket paths at 104 bytes, and its tmp_path is longer.
    source = _input(tmp_path)
    os.mkfifo(tmp_path / "a.md")

    with pytest.raises(UsageError, match="not a regular file"):
        resolve_output(source, None, force=True)


def test_rule_9_a_dangling_symlink_in_the_way_is_a_usage_error(tmp_path: Path) -> None:
    source = _input(tmp_path)
    (tmp_path / "a.md").symlink_to(tmp_path / "nowhere")

    with pytest.raises(UsageError, match="not a regular file"):
        resolve_output(source, None, force=True)

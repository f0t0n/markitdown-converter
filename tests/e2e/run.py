"""End to end against real Docker, on the macOS host at SHIP (SPEC.md, Testing Strategy).

Run by `make e2e` in a clone. It removes every dev image, so the first conversion builds one;
then it converts every fixture through bin/convert-to-markdown with the sandbox on, checks that
unsupported inputs fail cleanly, and that the regular images (an installation's) are unchanged.
Where Docker isn't reachable (the sbx VM) it refuses before touching anything.
Prints one `e2e: ok:` line per check on stdout; the first failure stops it with exit 1.
"""

import shutil
import struct
import subprocess
import sys
import tempfile
import wave
import zipfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
FIXTURES = ROOT / "tests" / "fixtures"
COMMAND = ROOT / "bin" / "convert-to-markdown"
sys.path.insert(0, str(ROOT / "lib"))

import docker  # noqa: E402 - lib/ holds scripts, not a package: its modules import from there
from cli import ExitCode  # noqa: E402 - as above

NOTICE = "convert-to-markdown: building the image "
ERROR = "convert-to-markdown: error: "
FAILED = f"{ERROR}conversion failed: "
# Each fixture after the PDF, and a text its Markdown must hold (None: an image's metadata only).
CONVERTS = {
    "document.docx": "Hello from a DOCX",
    "sheet.xlsx": "xlsx-apple",
    "table.csv": "csv-apple",
    "page.html": "Hello from",
    "data.json": "json-apple",
    "tree.xml": "xml-apple",
    "archive.zip": "zip-plum",
    "pixel.png": None,
}
# markitdown can't convert these: random bytes, and audio (the image lacks flac).
FAILS = ("random.bin", "sound.wav")

CONTENT_TYPES = (
    '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/'
    'package/2006/content-types"><Default Extension="rels" ContentType="application/'
    'vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType='
    '"application/xml"/><Override PartName="/{part}" ContentType="application/'
    'vnd.openxmlformats-officedocument.{kind}.main+xml"/>{extra}</Types>'
)
RELS = (
    '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.'
    'org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.'
    'org/officeDocument/2006/relationships/{kind}" Target="{target}"/></Relationships>'
)
DOCUMENT = (
    '<?xml version="1.0" encoding="UTF-8"?><w:document xmlns:w="http://schemas.openxmlformats.'
    'org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>Hello from a DOCX</w:t></w:r></w:p>'
    "</w:body></w:document>"
)
WORKBOOK = (
    '<?xml version="1.0" encoding="UTF-8"?><workbook xmlns="http://schemas.openxmlformats.org/'
    'spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/'
    'relationships"><sheets><sheet name="Sheet1" sheetId="1" r:id="rId1"/></sheets></workbook>'
)
SHEET = (
    '<?xml version="1.0" encoding="UTF-8"?><worksheet xmlns="http://schemas.openxmlformats.org/'
    'spreadsheetml/2006/main"><sheetData><row r="1"><c r="A1" t="inlineStr"><is><t>name</t></is>'
    '</c><c r="B1" t="inlineStr"><is><t>qty</t></is></c></row><row r="2"><c r="A2" t="inlineStr">'
    '<is><t>xlsx-apple</t></is></c><c r="B2"><v>3</v></c></row></sheetData></worksheet>'
)
WORKSHEET_TYPE = (
    '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/'
    'vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
)


class E2EError(Exception):
    """A check failed, or the run can't start: the message says which."""


def main() -> int:
    try:
        repository = preflight()
        regular = regular_images()
        # In the clone's gitignored tmp/: a Makefile target writes nothing outside the project.
        (ROOT / "tmp").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="e2e.", dir=ROOT / "tmp") as folder:
            work = Path(folder)
            write_fixtures(work)
            refused = docker.remove_images(repository, None)
            check(not refused, f"Docker refused to remove {refused}: stop what uses them")
            first_and_second_run(work, docker.image(ROOT))
            every_fixture_converts(work)
            unsupported_inputs_fail(work)
        dev = list_images(repository)
        check(dev == [docker.image(ROOT)], f"dev images left: {dev}", "only the current dev image")
        now = regular_images()
        check(
            now == regular,
            f"regular images were {regular}, now {now}",
            f"regular images unchanged ({len(now)})",
        )
    except (E2EError, docker.DockerUnavailableError) as error:
        print(f"e2e: error: {error}", file=sys.stderr)
        return 1
    print("e2e: passed")
    return 0


def check(condition: bool, failure: str, ok: str = "") -> None:
    if not condition:
        raise E2EError(failure)
    if ok:
        print(f"e2e: ok: {ok}", flush=True)


def preflight() -> str:
    """The dev repository, once Docker answers: else refuse, with nothing touched."""
    repository = docker.repository(ROOT)
    if repository != docker.DEV_REPOSITORY:
        raise E2EError(f"{ROOT} holds INSTALLED, so it is an installation: run make e2e in a clone")
    path = shutil.which("docker")
    reachable = path is not None and run(path, "version").returncode == 0
    if not reachable:
        raise E2EError(
            "Docker is not reachable: make e2e runs on the macOS host with Docker running"
            " (nothing was changed)"
        )
    return repository


def run(*argv: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        argv, stdin=subprocess.DEVNULL, capture_output=True, text=True, check=False
    )


def docker_out(*args: str) -> str:
    result = run("docker", *args)
    check(result.returncode == 0, f"docker {' '.join(args)} failed: {result.stderr.strip()}")
    return result.stdout


def list_images(repository: str) -> list[str]:
    """The tool's images in `repository`, as `remove_images` lists them."""
    return docker_out(
        "image", "ls", repository, "--filter", f"label={docker.LABEL}", "--format", docker.LS_FORMAT
    ).split()


def regular_images() -> dict[str, str]:
    """Each regular image's ref and ID."""
    return {
        ref: docker_out("image", "inspect", "--format", "{{.Id}}", ref).strip()
        for ref in list_images(docker.REPOSITORY)
    }


def command(*args: str | Path) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        [COMMAND, *args], stdin=subprocess.DEVNULL, capture_output=True, check=False
    )


def first_and_second_run(work: Path, ref: str) -> None:
    """With no dev image, the first run builds it (one notice) and converts; the second builds
    nothing, and its `-o -` Markdown is the file's."""
    pdf, markdown = work / "sample.pdf", work / "sample.md"
    first = command(pdf)
    stderr = first.stderr.decode(errors="replace")
    check(first.returncode == int(ExitCode.OK), f"first run: exit {first.returncode}: {stderr}")
    notices = [line for line in stderr.splitlines() if line.startswith(NOTICE)]
    check(
        len(notices) == 1 and notices[0].startswith(f"{NOTICE}{ref} "),
        f"first run: one build notice for {ref} expected, got {notices}",
    )
    check(first.stdout == f"{markdown}\n".encode(), f"first run: stdout {first.stdout!r}")
    check(b"Hello from a PDF" in markdown.read_bytes(), "first run: the PDF's text is missing")
    print("e2e: ok: first run built the image once and converted the PDF", flush=True)
    second = command("-o", "-", pdf)
    check(second.returncode == int(ExitCode.OK), f"second run: exit {second.returncode}")
    check(second.stderr == b"", f"second run: stderr {second.stderr!r} (a build?)")
    check(
        second.stdout == markdown.read_bytes(),
        "second run: -o - differs from the file",
        "second run built nothing; -o - equals the file",
    )


def every_fixture_converts(work: Path) -> None:
    for name, text in CONVERTS.items():
        source = work / name
        result = command(source)
        markdown = source.with_suffix(".md")
        check(
            result.returncode == int(ExitCode.OK),
            f"{name}: exit {result.returncode}: {result.stderr!r}",
        )
        check(result.stdout == f"{markdown}\n".encode(), f"{name}: stdout {result.stdout!r}")
        check(
            text is None or text.encode() in markdown.read_bytes(),
            f"{name}: {text!r} missing from {markdown.name}",
            f"{name} converted",
        )


def unsupported_inputs_fail(work: Path) -> None:
    """Exit 1, nothing on stdout, one relayed message and never the traceback, and no `.md`."""
    for name in FAILS:
        source = work / name
        result = command(source)
        stderr = result.stderr.decode(errors="replace")
        check(
            result.returncode == int(ExitCode.CONVERSION_FAILED),
            f"{name}: exit {result.returncode}, expected {ExitCode.CONVERSION_FAILED}",
        )
        check(result.stdout == b"", f"{name}: stdout {result.stdout!r}")
        check(
            stderr.startswith(FAILED) and stderr.count(ERROR) == 1,
            f"{name}: stderr {stderr!r}",
        )
        check("Traceback" not in stderr, f"{name}: the traceback reached stderr")
        check(not source.with_suffix(".md").exists(), f"{name}: a .md was left", f"{name} failed")


def write_fixtures(work: Path) -> None:
    """The text fixtures from tests/fixtures; the binary ones built here, as in the host proof."""
    for fixture in FIXTURES.iterdir():
        shutil.copyfile(fixture, work / fixture.name)
    with zipfile.ZipFile(work / "document.docx", "w") as docx:
        docx.writestr(
            "[Content_Types].xml",
            CONTENT_TYPES.format(
                part="word/document.xml", kind="wordprocessingml.document", extra=""
            ),
        )
        docx.writestr("_rels/.rels", RELS.format(kind="officeDocument", target="word/document.xml"))
        docx.writestr("word/document.xml", DOCUMENT)
    with zipfile.ZipFile(work / "sheet.xlsx", "w") as xlsx:
        xlsx.writestr(
            "[Content_Types].xml",
            CONTENT_TYPES.format(
                part="xl/workbook.xml", kind="spreadsheetml.sheet", extra=WORKSHEET_TYPE
            ),
        )
        xlsx.writestr("_rels/.rels", RELS.format(kind="officeDocument", target="xl/workbook.xml"))
        xlsx.writestr("xl/workbook.xml", WORKBOOK)
        xlsx.writestr(
            "xl/_rels/workbook.xml.rels",
            RELS.format(kind="worksheet", target="worksheets/sheet1.xml"),
        )
        xlsx.writestr("xl/worksheets/sheet1.xml", SHEET)
    with zipfile.ZipFile(work / "archive.zip", "w") as archive:
        archive.writestr("inner.csv", "fruit,qty\nzip-plum,7\n")
    (work / "pixel.png").write_bytes(png())
    with wave.open(str(work / "sound.wav"), "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(8000)
        audio.writeframes(b"\x00\x00" * 8000)
    (work / "random.bin").write_bytes(bytes(range(256)) * 4)


def png() -> bytes:
    """One red pixel."""

    def chunk(kind: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(kind + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", crc)

    header = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
    pixels = zlib.compress(b"\x00\xff\x00\x00")
    return (
        b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", pixels) + chunk(b"IEND", b"")
    )


if __name__ == "__main__":
    sys.exit(main())

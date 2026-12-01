"""Documentation consistency checks.

These tests keep the user-facing documentation aligned with the code and with
the release metadata: local links and anchors must resolve, every ADR must be
indexed, the manual CLI synopsis must list every command, and the version must
agree across pyproject, the package, CHANGELOG, AppStream and the backlog.
"""

from __future__ import annotations

import re
import tomllib
import urllib.parse
import xml.etree.ElementTree as ET
from pathlib import Path

import filterdesk

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs"

_LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
_HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)$", re.MULTILINE)
_FENCE_RE = re.compile(r"```.*?```", re.DOTALL)
_INLINE_CODE_RE = re.compile(r"`[^`\n]*`")
_HTML_SRC_RE = re.compile(r'(?:src|srcset)="([^"]+)"')


def _slug(text: str) -> str:
    """Approximate GitHub's heading anchor slug."""
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = text.replace("`", "").strip().lower()
    text = re.sub(r"[^\w\s-]", "", text, flags=re.UNICODE)
    return re.sub(r"\s+", "-", text)


def _anchors(path: Path) -> set[str]:
    text = path.read_text(encoding="utf-8")
    counts: dict[str, int] = {}
    anchors: set[str] = set()
    for match in _HEADING_RE.finditer(text):
        base = _slug(match.group(2))
        count = counts.get(base, 0)
        counts[base] = count + 1
        anchors.add(base if count == 0 else f"{base}-{count}")
    return anchors


def _clean_markdown(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    text = _FENCE_RE.sub("", text)
    return _INLINE_CODE_RE.sub("", text)


def _local_links(path: Path) -> list[str]:
    text = _clean_markdown(path)
    links = [match.group(1).strip("<>") for match in _LINK_RE.finditer(text)]
    for match in _HTML_SRC_RE.finditer(text):
        for candidate in match.group(1).split(","):
            links.append(candidate.strip().split()[0].strip("<>"))
    return links


def _markdown_files() -> list[Path]:
    return [
        ROOT / "README.md",
        ROOT / "AUTHORS.md",
        *sorted(DOCS.rglob("*.md")),
    ]


def test_local_markdown_links_and_anchors() -> None:
    failures: list[str] = []
    for path in _markdown_files():
        for raw_target in _local_links(path):
            target = urllib.parse.unquote(raw_target)
            if target.startswith(("http://", "https://", "mailto:")):
                continue
            file_part, _, anchor = target.partition("#")
            linked = path if not file_part else (path.parent / file_part)
            linked = linked.resolve()
            if not linked.exists():
                failures.append(f"{path.relative_to(ROOT)} -> missing {raw_target}")
                continue
            if anchor and linked.suffix == ".md":
                if anchor not in _anchors(linked):
                    failures.append(
                        f"{path.relative_to(ROOT)} -> bad anchor {raw_target}"
                    )
    assert not failures, "\n".join(failures)


def test_adr_index_covers_every_record() -> None:
    index = (DOCS / "adr" / "README.md").read_text(encoding="utf-8")
    records = sorted((DOCS / "adr").glob("ADR-*.md"))
    assert records

    for path in records:
        assert f"({path.name})" in index, (
            f"{path.name} is not linked from the ADR index"
        )
        heading = path.read_text(encoding="utf-8").splitlines()[0]
        match = re.match(r"# ADR-(\d{3})\b", heading)
        assert match, f"{path.name} has no ADR heading"
        assert match.group(1) == path.name[4:7], f"{path.name} heading number mismatch"

    linked = set(re.findall(r"\((ADR-[^)]+\.md)\)", index))
    missing = sorted(name for name in linked if not (DOCS / "adr" / name).is_file())
    assert not missing, f"ADR index links missing files: {missing}"


def test_manual_cli_synopsis_matches_parser() -> None:
    from filterdesk.__main__ import build_parser

    parser = build_parser()
    command_action = next(
        action for action in parser._actions if action.dest == "command"
    )
    manual = (DOCS / "user-manual.md").read_text(encoding="utf-8")
    match = re.search(r"filterdesk \{([^}]*)\}", manual)
    assert match, "CLI synopsis block not found in the user manual"
    documented = {
        name.strip()
        for name in match.group(1).replace("\n", " ").split(",")
        if name.strip()
    }
    assert documented == set(command_action.choices)


def test_version_consistent_across_metadata() -> None:
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    version = pyproject["project"]["version"]
    assert filterdesk.__version__ == version

    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    match = re.search(r"^## v([0-9]+\.[0-9]+\.[0-9]+)\b", changelog, re.MULTILINE)
    assert match and match.group(1) == version

    appstream = ET.parse(
        ROOT / "packaging" / "linux" / "io.github.fsclavo.filterdesk.appdata.xml"
    )
    releases = [
        element.attrib["version"]
        for element in appstream.iter()
        if element.tag.rsplit("}", 1)[-1] == "release"
    ]
    assert releases and releases[0] == version

    backlog = (DOCS / "BACKLOG.md").read_text(encoding="utf-8")
    match = re.search(r"\*\*App version:\*\* ([0-9]+\.[0-9]+\.[0-9]+)", backlog)
    assert match and match.group(1) == version

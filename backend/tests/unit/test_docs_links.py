"""The documentation points only at things that exist.

Every relative link in a tracked Markdown file must lead to a file or folder of the repository,
so a note cannot go on citing a design, a table or a figure that was moved or never committed.
Links to the web are not followed.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
SKIPPED = {".git", ".venv", "node_modules", "dist", "output", ".pytest_cache", ".pytest-tmp"}
LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
FENCE = re.compile(r"```.*?```", re.DOTALL)


def documents() -> list[Path]:
    return sorted(path for path in ROOT.rglob("*.md") if not SKIPPED.intersection(path.parts))


def broken(document: Path) -> list[str]:
    """Relative link targets of ``document`` that do not exist. O(links)."""
    text = FENCE.sub("", document.read_text(encoding="utf-8"))
    missing = []
    for target in LINK.findall(text):
        if re.match(r"[a-z][a-z0-9+.-]*:", target) or target.startswith("#"):
            continue  # another site, a mail address, or a heading of the same page
        path = target.split("#", 1)[0]
        if not (document.parent / path).exists():
            missing.append(target)
    return missing


def test_the_documentation_is_there_to_be_checked() -> None:
    if not (ROOT / "docs").is_dir():
        pytest.skip("the backend is being tested without the repository around it")
    names = {path.relative_to(ROOT).as_posix() for path in documents()}
    assert {"README.md", "docs/research/README.md", "docs/algorithms/memory.md"} <= names


def test_every_relative_link_leads_somewhere() -> None:
    if not (ROOT / "docs").is_dir():
        pytest.skip("the backend is being tested without the repository around it")
    found = {
        document.relative_to(ROOT).as_posix(): missing
        for document in documents()
        if (missing := broken(document))
    }
    assert found == {}


def test_a_missing_target_is_reported(tmp_path: Path) -> None:
    (tmp_path / "there.md").write_text("x", encoding="utf-8")
    page = tmp_path / "page.md"
    page.write_text(
        "[kept](there.md) [gone](nowhere.md) [part](there.md#heading) [web](https://example.org)\n"
        "[same page](#top) ![figure](figures/none.svg)\n"
        "```\n[inside code](not-a-link.md)\n```\n",
        encoding="utf-8",
    )
    assert broken(page) == ["nowhere.md", "figures/none.svg"]

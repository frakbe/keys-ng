"""Documentation stays bilingual, linked and in sync with the bundled help."""
from pathlib import Path
import re
import subprocess
import sys

from keys_ng import __version__

ROOT = Path(__file__).resolve().parents[1]
_LINK = re.compile(r"\]\(([^)#\s]+)(?:#[^)]*)?\)")


def _markdown_files():
    yield from ROOT.glob("*.md")
    yield from (ROOT / "docs").rglob("*.md")


def test_relative_links_point_to_existing_files():
    broken = []
    for doc in _markdown_files():
        if "release-notes" in doc.parts and doc.stem.startswith("M1."):
            continue  # historical notes are kept verbatim
        for target in _LINK.findall(doc.read_text(encoding="utf-8")):
            if target.startswith(("http://", "https://", "mailto:")):
                continue
            if not (doc.parent / target).resolve().exists():
                broken.append(f"{doc.relative_to(ROOT)} -> {target}")
    assert not broken, broken


def test_bundled_help_is_generated_from_docs():
    result = subprocess.run([sys.executable, str(ROOT / "tools" / "sync_help.py"), "--check"], capture_output=True, text=True)
    assert result.returncode == 0, result.stdout


def test_current_release_has_bilingual_notes_and_changelog_entries():
    notes = (ROOT / "docs" / "release-notes" / f"{__version__}.md").read_text(encoding="utf-8")
    assert "## English" in notes and "## Italiano" in notes
    for changelog in ("CHANGELOG.md", "CHANGELOG.it.md"):
        assert f"[{__version__}]" in (ROOT / changelog).read_text(encoding="utf-8")


def test_root_documents_exist_in_both_languages():
    for name in ("README", "SECURITY", "CHANGELOG", "ROADMAP"):
        assert (ROOT / f"{name}.md").exists() and (ROOT / f"{name}.it.md").exists()

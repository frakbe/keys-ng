#!/usr/bin/env python3
"""Generate the help bundled in the application from the documentation.

The in-app help (``src/keys_ng/help/<lang>/README.md`` and ``SECURITY.md``)
must not drift from the documentation, so it is generated:

* ``README.md``  = ``docs/<lang>/user-guide.md`` + ``docs/<lang>/configuration.md``
* ``SECURITY.md`` = ``SECURITY.md`` (en) / ``SECURITY.it.md`` (it)

Relative Markdown links cannot be followed inside the app, so they are turned
into plain text; web links are kept. ``LICENSE.md`` and ``TUI_SHORTCUTS.md`` are
maintained by hand. Do not edit the generated files; run with ``--check`` in tests/CI to fail on drift.
"""
from __future__ import annotations

from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
HELP = ROOT / "src" / "keys_ng" / "help"
_LINK = re.compile(r"\[([^\]]+)\]\((?!https?://)[^)]*\)")


def _plain_links(text: str) -> str:
    return _LINK.sub(lambda m: m.group(1), text)


def render(lang: str) -> dict[str, str]:
    docs = ROOT / "docs" / lang
    guide = (docs / "user-guide.md").read_text(encoding="utf-8")
    configuration = (docs / "configuration.md").read_text(encoding="utf-8")
    # The configuration page becomes the last chapter of the in-app guide.
    configuration = re.sub(r"^(#+) ", lambda m: "#" + m.group(1) + " ", configuration, flags=re.M)
    security = (ROOT / ("SECURITY.md" if lang == "en" else "SECURITY.it.md")).read_text(encoding="utf-8")
    security = re.sub(r"^\*\[[^\]]+\]\([^)]*\)\*\n\n", "", security, flags=re.M)
    return {
        "README.md": _plain_links(guide.rstrip() + "\n\n" + configuration),
        "SECURITY.md": _plain_links(security),
    }


def main(argv: list[str]) -> int:
    check = "--check" in argv
    stale: list[str] = []
    for lang in ("en", "it"):
        for name, text in render(lang).items():
            target = HELP / lang / name
            if target.exists() and target.read_text(encoding="utf-8") == text:
                continue
            if check:
                stale.append(str(target.relative_to(ROOT)))
            else:
                target.write_text(text, encoding="utf-8")
                print(f"updated {target.relative_to(ROOT)}")
    if stale:
        print("Bundled help is out of date; run python tools/sync_help.py:\n  " + "\n  ".join(stale))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

#!/usr/bin/env python3
"""Documents for the `ai_circus_reference` scenario: the module READMEs of AI Open Training.

The scenario used to index ai-circus's `reference/` notes, a learning itinerary that the course
now replaces (ai-circus keeps only a pointer and its tool landscape). This script copies each
course module's README from a local clone of https://github.com/angelmtenor/ai-open-training
into `scenarios/ai_circus_reference/sample_docs/<module>.md`, the tracked seed that
etl-vectorize chunks and embeds. Relative links (labs, figures, other modules) are rewritten
to absolute GitHub URLs, since the snapshot lives outside the course repository.

The snapshot is committed, like the architecture tutorial's: a re-run of the cluster's
pipeline keeps each tenant in step with it (`etl_vectorize.core.vectorize.sync_seed_docs`).

Run, standard library only, after a course release:
`python3 scripts/prepare_training_docs.py --source ../ai-open-training --ref v1.0.0`
Add `--check` to fail when the committed snapshot differs from the clone.
"""

from __future__ import annotations

import argparse
import posixpath
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS_DIR = ROOT / "scenarios" / "ai_circus_reference" / "sample_docs"
REPO_URL = "https://github.com/angelmtenor/ai-open-training"
SITE_URL = "https://angelmtenor.github.io/ai-open-training"

# A markdown link or image target, or an HTML src/href, that is relative: not a URL, an anchor or a
# mail address.
RELATIVE_LINK = re.compile(r"""(\]\(|(?:src|href)=")(?!https?://|#|mailto:)([^)"\s]+)(\)|")""")


def absolute_links(text: str, module: str, ref: str) -> str:
    """Point every relative link of a module README at the file it names on GitHub."""

    def rewrite(match: re.Match[str]) -> str:
        target = match.group(2)
        path, _, anchor = target.partition("#")
        url = f"{REPO_URL}/blob/{ref}/{posixpath.normpath(f'modules/{module}/{path}')}"
        return f"{match.group(1)}{url}{'#' + anchor if anchor else ''}{match.group(3)}"

    return RELATIVE_LINK.sub(rewrite, text)


def training_docs(source: Path, ref: str) -> dict[str, str]:
    """File name in sample_docs/ -> content, one per course module, in module order."""
    modules = sorted(path for path in (source / "modules").iterdir() if (path / "README.md").is_file())
    if not modules:
        raise SystemExit(f"No modules/*/README.md under {source}: is it a clone of {REPO_URL}?")
    docs: dict[str, str] = {}
    for module in modules:
        body = absolute_links((module / "README.md").read_text(encoding="utf-8"), module.name, ref)
        header = (
            f"<!-- AI Open Training, module {module.name} ({ref}). Source: {REPO_URL}/blob/{ref}/modules/"
            f"{module.name}/README.md · website: {SITE_URL}/modules/{module.name}.html -->\n\n"
        )
        docs[f"{module.name}.md"] = header + body
    return docs


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--source", type=Path, default=ROOT.parent / "ai-open-training", help="a clone of the course")
    parser.add_argument("--ref", default="main", help="the course tag or branch the clone is at, used in links")
    parser.add_argument("--check", action="store_true", help="fail if the committed snapshot is out of date")
    args = parser.parse_args()

    docs = training_docs(args.source.resolve(), args.ref)
    current = {path.name: path.read_text(encoding="utf-8") for path in DOCS_DIR.glob("*.md")}
    if args.check:
        if current != docs:
            print(f"{DOCS_DIR.relative_to(ROOT)} is out of date: run scripts/prepare_training_docs.py", file=sys.stderr)
            return 1
        print(f"✓ {len(docs)} course modules up to date")
        return 0

    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    for stale in set(current) - set(docs):
        (DOCS_DIR / stale).unlink()
    for name, text in docs.items():
        (DOCS_DIR / name).write_text(text, encoding="utf-8")
    print(f"✓ Wrote {len(docs)} course modules to {DOCS_DIR.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

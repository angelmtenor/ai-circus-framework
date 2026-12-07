#!/usr/bin/env python3
"""Documents for the `ai_circus_reference` scenario: the module READMEs of AI Open Training.

The scenario used to index ai-circus's `reference/` notes, a learning itinerary that the course
now replaces (ai-circus keeps only a pointer and its tool landscape). This script copies each
course module's README from a local clone of https://github.com/angelmtenor/ai-open-training
into `scenarios/ai_circus_reference/sample_docs/<module>--NN.md`, the tracked seed that
etl-vectorize chunks and embeds. Relative links (labs, figures, other modules) are rewritten
to absolute GitHub URLs, since the snapshot lives outside the course repository.

Each README is cut into small pieces with the architecture tutorial's `split_markdown` (at `## `
sections, then paragraphs; every piece headed by its module, section and source URL):
etl-vectorize embeds a document's chunks in one llm-gateway request, and a whole module in one
request OOM-killed llm-gateway's `local-embed`.

The snapshot is committed, like the architecture tutorial's: a re-run of the cluster's
pipeline keeps each tenant in step with it (`etl_vectorize.core.vectorize.sync_seed_docs`).

Run with libs/shared's environment, after a course release:
`libs/shared/.venv/bin/python scripts/prepare_training_docs.py --source ../ai-open-training --ref v1.0.0`
Add `--check` to fail when the committed snapshot differs from the clone.
"""

from __future__ import annotations

import argparse
import posixpath
import re
import sys
from pathlib import Path

from ai_circus_shared.architecture import split_markdown

ROOT = Path(__file__).resolve().parents[1]
DOCS_DIR = ROOT / "scenarios" / "ai_circus_reference" / "sample_docs"
REPO_URL = "https://github.com/angelmtenor/ai-open-training"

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
    """File name in sample_docs/ -> content: every course module cut into pieces, in module order."""
    modules = sorted(path for path in (source / "modules").iterdir() if (path / "README.md").is_file())
    if not modules:
        raise SystemExit(f"No modules/*/README.md under {source}: is it a clone of {REPO_URL}?")
    docs: dict[str, str] = {}
    for module in modules:
        body = absolute_links((module / "README.md").read_text(encoding="utf-8"), module.name, ref)
        label = f"modules/{module.name}/README.md"
        where = f"Source: AI Open Training, module {module.name} ({ref}): {REPO_URL}/blob/{ref}/{label}"
        for i, piece in enumerate(split_markdown(label, body), start=1):
            docs[f"{module.name}--{i:02d}.md"] = piece.replace(f"Source: {label} (this repository)", where, 1)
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
        print(f"✓ {len(docs)} pieces of the course modules up to date")
        return 0

    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    for stale in set(current) - set(docs):
        (DOCS_DIR / stale).unlink()
    for name, text in docs.items():
        (DOCS_DIR / name).write_text(text, encoding="utf-8")
    print(f"✓ Wrote {len(docs)} pieces of the course modules to {DOCS_DIR.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

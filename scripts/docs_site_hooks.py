"""MkDocs hook for the documentation site (mkdocs.yml `hooks:`).

The pages under docs/ are written to be read on GitHub, so they link freely to files elsewhere in the
repository (`../../services/...`, `../../README.md`, a scenario's YAML) and to working notes the site leaves
out (docs/plans/). On the site those targets do not exist. This hook rewrites each such relative link to the
same file on GitHub, so every link keeps working and `mkdocs build --strict` stays clean. A target that does
not exist in the repository at all is left untouched, so strict mode still reports it as a broken link.
"""

from __future__ import annotations

import posixpath
import re
from pathlib import Path

REPO_URL = "https://github.com/angelmtenor/ai-circus-framework"
BRANCH = "main"

# Markdown links/images `](target)` and HTML `href="target"` / `src="target"`.
_MD_LINK = re.compile(r"(\]\()(<?)([^)\s>]+)(>?)((?:\s+\"[^\"]*\")?\))")
_HTML_ATTR = re.compile(r"""(\b(?:href|src|poster)=)(["'])([^"']+)(\2)""")
_FENCE = re.compile(r"^(\s*)(```+|~~~+)")
_EXTERNAL = re.compile(r"^(?:[a-z][a-z0-9+.-]*:|//|#)", re.IGNORECASE)


def _served(files, path: str):
    """The site's File for a docs-relative path, or None when it is missing or excluded from the site."""
    found = files.get_file_from_path(path)
    return None if found is None or found.inclusion.is_excluded() else found


def _github_url(repo_root: Path, docs_dir: Path, page_dir: str, target: str, files) -> str | None:
    """Return the GitHub URL for a relative target that the site does not serve, or None to keep it."""
    path, sep, anchor = target.partition("#")
    if not path:
        return None
    resolved = posixpath.normpath(posixpath.join(page_dir, path))
    inside_docs = not resolved.startswith("../") and resolved != ".."
    if inside_docs:
        if _served(files, resolved) is not None:
            return None  # served by the site: MkDocs resolves (and validates) it
        if (docs_dir / resolved).is_dir() and any(
            _served(files, posixpath.join(resolved, name)) is not None for name in ("index.md", "README.md")
        ):
            return None  # a section page (README.md becomes the folder's index)
    repo_path = posixpath.normpath(posixpath.join("docs", resolved))
    if repo_path.startswith("../"):
        return None  # leaves the repository: not ours to fix
    on_disk = repo_root / repo_path
    if not on_disk.exists():
        return None  # really broken: let strict mode report it
    kind = "tree" if on_disk.is_dir() else "blob"
    return f"{REPO_URL}/{kind}/{BRANCH}/{repo_path.rstrip('/')}" + (sep + anchor if sep else "")


def _html_page_url(page, page_dir: str, target: str, files) -> str | None:
    """Raw HTML is not rewritten by MkDocs: turn a link to a served page (`x.md`) into its built URL."""
    path, sep, anchor = target.partition("#")
    if not path.endswith(".md"):
        return None
    linked = _served(files, posixpath.normpath(posixpath.join(page_dir, path)))
    if linked is None:
        return None
    return posixpath.relpath(linked.dest_uri, posixpath.dirname(page.file.dest_uri)) + (sep + anchor if sep else "")


def on_page_markdown(markdown: str, page, config, files) -> str:
    docs_dir = Path(config["docs_dir"]).resolve()
    repo_root = docs_dir.parent
    page_dir = posixpath.dirname(page.file.src_uri)

    def rewrite(target: str, html: bool = False) -> str:
        if _EXTERNAL.match(target):
            return target
        url = _github_url(repo_root, docs_dir, page_dir, target, files)
        if url is None and html:
            url = _html_page_url(page, page_dir, target, files)
        return url or target

    out: list[str] = []
    fence: str | None = None
    for line in markdown.split("\n"):
        match = _FENCE.match(line)
        if match:
            marker = match.group(2)
            if fence is None:
                fence = marker[0] * 3
            elif marker.startswith(fence):
                fence = None
            out.append(line)
            continue
        if fence is None and ("](" in line or "=" in line):
            line = _MD_LINK.sub(lambda m: m.group(1) + m.group(2) + rewrite(m.group(3)) + m.group(4) + m.group(5), line)
            line = _HTML_ATTR.sub(lambda m: m.group(1) + m.group(2) + rewrite(m.group(3), html=True) + m.group(4), line)
        out.append(line)
    return "\n".join(out)

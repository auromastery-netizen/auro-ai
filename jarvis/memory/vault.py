"""Markdown vault — Jarvis's long-term memory.

Plain Obsidian-compatible markdown. Notes carry YAML frontmatter and
``[[wikilinks]]``; no database, the filesystem is the source of truth.
Open the folder in Obsidian and you're looking directly at Jarvis's brain.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import yaml

WIKILINK_RE = re.compile(r"\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|[^\]]*)?\]\]")
FRONTMATTER_RE = re.compile(r"\A---\s*\n(.*?)\n---\s*\n?", re.DOTALL)


def slugify(title: str) -> str:
    return re.sub(r"[^\w\- ]", "", title).strip()


@dataclass
class Note:
    path: Path
    title: str
    frontmatter: dict = field(default_factory=dict)
    body: str = ""

    @property
    def links(self) -> list[str]:
        return [m.strip() for m in WIKILINK_RE.findall(self.body)]

    def excerpt(self, chars: int = 800) -> str:
        text = self.body.strip()
        return text if len(text) <= chars else text[:chars].rsplit(" ", 1)[0] + " …"


class Vault:
    def __init__(self, root: Path):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    # -- reading -----------------------------------------------------------

    def iter_notes(self):
        for path in sorted(self.root.rglob("*.md")):
            note = self.read(path)
            if note:
                yield note

    def read(self, path: Path) -> Note | None:
        try:
            raw = path.read_text(encoding="utf-8")
        except OSError:
            return None
        frontmatter: dict = {}
        body = raw
        if m := FRONTMATTER_RE.match(raw):
            try:
                frontmatter = yaml.safe_load(m.group(1)) or {}
            except yaml.YAMLError:
                frontmatter = {}
            body = raw[m.end():]
        return Note(path=path, title=path.stem, frontmatter=frontmatter, body=body)

    def find(self, title: str) -> Note | None:
        """Case-insensitive title lookup, exact match first then substring."""
        target = slugify(title).lower()
        best = None
        for path in self.root.rglob("*.md"):
            stem = path.stem.lower()
            if stem == target:
                return self.read(path)
            if best is None and target and target in stem:
                best = path
        return self.read(best) if best else None

    def search(self, query: str, limit: int = 10) -> list[Note]:
        """Naive full-text search — good enough for a personal vault."""
        terms = [t for t in query.lower().split() if len(t) > 2]
        scored: list[tuple[int, Note]] = []
        for note in self.iter_notes():
            haystack = (note.title + "\n" + note.body).lower()
            score = sum(haystack.count(t) for t in terms)
            if score:
                scored.append((score, note))
        scored.sort(key=lambda pair: -pair[0])
        return [note for _, note in scored[:limit]]

    # -- writing -----------------------------------------------------------

    def write(self, title: str, body: str, folder: str = "",
              frontmatter: dict | None = None, append: bool = False) -> Path:
        fm = {"created": datetime.now().isoformat(timespec="seconds")}
        fm.update(frontmatter or {})
        directory = self.root / folder if folder else self.root
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / f"{slugify(title)}.md"
        if append and path.exists():
            with open(path, "a", encoding="utf-8") as f:
                f.write("\n" + body.rstrip() + "\n")
        else:
            header = "---\n" + yaml.safe_dump(fm, sort_keys=False).strip() + "\n---\n\n"
            path.write_text(header + body.rstrip() + "\n", encoding="utf-8")
        return path

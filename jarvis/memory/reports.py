"""Reports — everything Jarvis produces lands back in the vault.

Briefings, skill outputs, and summaries are written as dated markdown notes
with wikilinks, so today's answer becomes tomorrow's memory.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from .vault import Vault


class ReportWriter:
    def __init__(self, vault: Vault, reports_dir: str = "Reports"):
        self.vault = vault
        self.reports_dir = reports_dir

    def write(self, title: str, body: str, source: str = "jarvis",
              links: list[str] | None = None) -> Path:
        now = datetime.now()
        stamp = now.strftime("%Y-%m-%d %H%M")
        related = "\n".join(f"- [[{link}]]" for link in (links or []))
        footer = f"\n\n---\nRelated:\n{related}" if related else ""
        return self.vault.write(
            title=f"{stamp} {title}",
            body=body + footer,
            folder=self.reports_dir,
            frontmatter={
                "type": "report",
                "source": source,
                "date": now.strftime("%Y-%m-%d"),
            },
        )

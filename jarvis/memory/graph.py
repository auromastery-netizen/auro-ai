"""Wikilink graph over the vault.

Every ``[[link]]`` is an edge. Claude traverses this graph to pull in exactly
the notes relevant to a query — progressive disclosure for memory, the same
way SKILL.md files are progressive disclosure for behavior.
"""

from __future__ import annotations

from collections import deque

from .vault import Note, Vault


class VaultGraph:
    def __init__(self, vault: Vault):
        self.vault = vault

    def adjacency(self) -> dict[str, set[str]]:
        """title -> set of linked titles (both directions)."""
        edges: dict[str, set[str]] = {}
        for note in self.vault.iter_notes():
            edges.setdefault(note.title, set())
            for link in note.links:
                edges[note.title].add(link)
                edges.setdefault(link, set()).add(note.title)
        return edges

    def neighborhood(self, title: str, depth: int = 2) -> list[Note]:
        """BFS out from a note across wikilinks, returning reachable notes."""
        start = self.vault.find(title)
        if not start:
            return []
        edges = self.adjacency()
        seen = {start.title}
        order = [start]
        queue = deque([(start.title, 0)])
        while queue:
            current, dist = queue.popleft()
            if dist >= depth:
                continue
            for neighbor in sorted(edges.get(current, ())):
                if neighbor in seen:
                    continue
                seen.add(neighbor)
                note = self.vault.find(neighbor)
                if note:
                    order.append(note)
                    queue.append((neighbor, dist + 1))
        return order

    def context_for(self, query: str, depth: int = 2, char_budget: int = 8000) -> str:
        """Assemble vault context for a query, capped to a character budget.

        Seeds with full-text search hits, then walks wikilinks outward so
        related notes ride along even when they don't share keywords.
        """
        seeds = self.vault.search(query, limit=3)
        collected: dict[str, Note] = {}
        for seed in seeds:
            for note in self.neighborhood(seed.title, depth=depth):
                collected.setdefault(note.title, note)

        chunks: list[str] = []
        used = 0
        for note in collected.values():
            excerpt = note.excerpt(min(1200, max(200, char_budget // max(len(collected), 1))))
            chunk = f"## [[{note.title}]]\n{excerpt}"
            if used + len(chunk) > char_budget:
                break
            chunks.append(chunk)
            used += len(chunk)
        return "\n\n".join(chunks)

    def as_dict(self) -> dict:
        """Nodes + edges for the dashboard graph view."""
        edges = self.adjacency()
        existing = {n.title for n in self.vault.iter_notes()}
        nodes = [{"id": t, "exists": t in existing} for t in sorted(edges)]
        links = sorted({tuple(sorted((a, b))) for a, bs in edges.items() for b in bs})
        return {"nodes": nodes, "links": [{"source": a, "target": b} for a, b in links]}

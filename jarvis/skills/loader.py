"""Skill discovery and lazy loading.

Each skill is a folder containing a ``SKILL.md``:

    skills/
      timer/
        SKILL.md      # YAML frontmatter (name, description, triggers) + docs
        handler.py    # optional: def run(args: str, ctx: SkillContext) -> str

Only the frontmatter is loaded at startup — a few lines per skill. The
markdown body and the handler module are pulled in the moment a skill fires,
so Jarvis carries just the context the current moment needs.
"""

from __future__ import annotations

import importlib.util
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

import yaml

FRONTMATTER_RE = re.compile(r"\A---\s*\n(.*?)\n---\s*\n?", re.DOTALL)


@dataclass
class SkillContext:
    """What a skill handler gets to work with."""
    config: Any = None
    vault: Any = None
    graph: Any = None
    reports: Any = None
    brain: Any = None                       # ask(prompt) -> str, may be None offline
    speak: Callable[[str], None] = lambda text: None
    bus: Any = None


@dataclass
class Skill:
    name: str
    description: str
    path: Path
    triggers: list[str] = field(default_factory=list)
    examples: list[str] = field(default_factory=list)
    _patterns: list[re.Pattern] = field(default_factory=list, repr=False)
    _handler: Callable | None = field(default=None, repr=False)
    _body: str | None = field(default=None, repr=False)

    def match(self, text: str) -> re.Match | None:
        for pattern in self._patterns:
            if m := pattern.search(text):
                return m
        return None

    @property
    def instructions(self) -> str:
        """Full SKILL.md body — loaded on first use, not at startup."""
        if self._body is None:
            raw = (self.path / "SKILL.md").read_text(encoding="utf-8")
            m = FRONTMATTER_RE.match(raw)
            self._body = raw[m.end():] if m else raw
        return self._body

    def run(self, args: str, ctx: SkillContext) -> str:
        if self._handler is None:
            handler_path = self.path / "handler.py"
            if not handler_path.exists():
                # No code — the skill is pure instructions for the brain.
                if ctx.brain is None:
                    return f"The {self.name} skill needs the brain online."
                return ctx.brain(
                    f"Follow these skill instructions.\n\n{self.instructions}\n\n"
                    f"User request: {args}"
                )
            spec = importlib.util.spec_from_file_location(
                f"jarvis_skill_{self.name}", handler_path
            )
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            self._handler = module.run
        return self._handler(args, ctx)


class SkillRegistry:
    def __init__(self, skills_dir: Path):
        self.skills_dir = Path(skills_dir)
        self.skills: dict[str, Skill] = {}
        self.reload()

    def reload(self):
        self.skills.clear()
        if not self.skills_dir.exists():
            return
        for skill_md in sorted(self.skills_dir.glob("*/SKILL.md")):
            skill = self._parse(skill_md)
            if skill:
                self.skills[skill.name] = skill

    def _parse(self, skill_md: Path) -> Skill | None:
        raw = skill_md.read_text(encoding="utf-8")
        m = FRONTMATTER_RE.match(raw)
        if not m:
            return None
        try:
            fm = yaml.safe_load(m.group(1)) or {}
        except yaml.YAMLError:
            return None
        name = fm.get("name") or skill_md.parent.name
        skill = Skill(
            name=name,
            description=fm.get("description", ""),
            path=skill_md.parent,
            triggers=fm.get("triggers", []) or [],
            examples=fm.get("examples", []) or [],
        )
        skill._patterns = []
        for trigger in skill.triggers:
            try:
                skill._patterns.append(re.compile(trigger, re.IGNORECASE))
            except re.error:
                pass
        return skill

    def get(self, name: str) -> Skill | None:
        return self.skills.get(name)

    def match(self, text: str) -> tuple[Skill, re.Match] | None:
        for skill in self.skills.values():
            if m := skill.match(text):
                return skill, m
        return None

    def catalog(self) -> str:
        """One line per skill — the only skill context routers ever see."""
        return "\n".join(
            f"- {s.name}: {s.description}" for s in self.skills.values()
        )

    def as_list(self) -> list[dict]:
        return [
            {
                "name": s.name,
                "description": s.description,
                "triggers": s.triggers,
                "examples": s.examples,
            }
            for s in self.skills.values()
        ]

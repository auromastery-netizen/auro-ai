"""Three-tier intent router.

Every transcribed line passes through a cascade, cheapest first:

  1. regex   — trigger patterns declared in each skill's SKILL.md (free, ~0ms)
  2. local   — a small local model (Ollama et al.) classifies intent (free, fast)
  3. haiku   — claude-haiku-4-5 with structured output (cheap, reliable)

Anything no tier claims falls through to the Fable 5 brain as conversation.
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass

import httpx

from ..config import RouterConfig
from ..skills.loader import SkillRegistry


@dataclass
class RouteResult:
    target: str            # "skill" or "brain"
    skill: str | None      # skill name when target == "skill"
    args: str              # text handed to the skill / brain
    tier: str              # "regex" | "local" | "haiku" | "fallthrough"
    latency_ms: float = 0.0


ROUTER_SYSTEM = """You are an intent router for a voice assistant.
Given a spoken command and a catalog of skills, decide which skill (if any)
should handle it. Route to a skill only when the command clearly matches its
purpose; everything conversational goes to the brain (skill = null)."""

ROUTER_SCHEMA = {
    "type": "object",
    "properties": {
        "skill": {"type": ["string", "null"]},
        "args": {"type": "string"},
    },
    "required": ["skill", "args"],
    "additionalProperties": False,
}


class Router:
    def __init__(self, config: RouterConfig, registry: SkillRegistry,
                 anthropic_client=None):
        self.config = config
        self.registry = registry
        self.client = anthropic_client
        self._local_ok: bool | None = None   # None = untested

    def route(self, text: str) -> RouteResult:
        text = text.strip()
        start = time.perf_counter()

        # Tier 1 — regex triggers from SKILL.md frontmatter
        if hit := self.registry.match(text):
            skill, m = hit
            args = m.groupdict().get("args") or text
            return RouteResult("skill", skill.name, args.strip(), "regex",
                               (time.perf_counter() - start) * 1000)

        # Tier 2 — local model classification
        if name := self._route_local(text):
            if self.registry.get(name):
                return RouteResult("skill", name, text, "local",
                                   (time.perf_counter() - start) * 1000)

        # Tier 3 — Haiku classification
        if name := self._route_haiku(text):
            if self.registry.get(name):
                return RouteResult("skill", name, text, "haiku",
                                   (time.perf_counter() - start) * 1000)

        return RouteResult("brain", None, text, "fallthrough",
                           (time.perf_counter() - start) * 1000)

    # -- tier 2: local model -------------------------------------------------

    def _route_local(self, text: str) -> str | None:
        if self._local_ok is False or not self.config.local_model_url:
            return None
        prompt = (
            "Pick the single best skill for this voice command, or NONE.\n"
            f"Skills:\n{self.registry.catalog()}\n\n"
            f"Command: {text}\n"
            "Answer with only the skill name or NONE."
        )
        try:
            resp = httpx.post(
                f"{self.config.local_model_url}/api/generate",
                json={"model": self.config.local_model, "prompt": prompt,
                      "stream": False, "options": {"num_predict": 16}},
                timeout=self.config.local_timeout,
            )
            resp.raise_for_status()
            self._local_ok = True
            answer = resp.json().get("response", "").strip().splitlines()[0]
            answer = answer.strip(" .:`'\"")
            return None if answer.upper() == "NONE" else answer
        except Exception:
            # Local model down — remember and stop retrying this session.
            self._local_ok = False
            return None

    # -- tier 3: haiku --------------------------------------------------------

    def _route_haiku(self, text: str) -> str | None:
        if self.client is None or not os.environ.get("ANTHROPIC_API_KEY"):
            return None
        try:
            response = self.client.messages.create(
                model=self.config.haiku_model,
                max_tokens=256,
                system=[{
                    "type": "text",
                    "text": ROUTER_SYSTEM + "\n\nSkill catalog:\n" + self.registry.catalog(),
                    "cache_control": {"type": "ephemeral"},
                }],
                messages=[{"role": "user", "content": text}],
                output_config={"format": {"type": "json_schema", "schema": ROUTER_SCHEMA}},
            )
            block = next(b for b in response.content if b.type == "text")
            decision = json.loads(block.text)
            return decision.get("skill")
        except Exception:
            return None

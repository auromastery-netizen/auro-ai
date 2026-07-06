"""The pipeline: mic → whisper → router → skill / brain → kokoro.

One Orchestrator instance backs every front end — the voice loop, the text
REPL, and the V.A.U.L.T. dashboard all call ``handle()``.
"""

from __future__ import annotations

import os
import time

from .config import Config
from .events import EventBus, Metrics
from .memory import ReportWriter, Vault, VaultGraph
from .router import Router
from .skills import SkillContext, SkillRegistry


class Orchestrator:
    def __init__(self, config: Config):
        self.config = config
        self.bus = EventBus()
        self.metrics = Metrics()

        self.vault = Vault(config.vault_path)
        self.graph = VaultGraph(self.vault)
        self.reports = ReportWriter(self.vault, config.vault.reports_dir)
        self.registry = SkillRegistry(config.skills_path)

        self.brain = None
        self._client = None
        if os.environ.get("ANTHROPIC_API_KEY"):
            import anthropic
            from .brain import Brain
            self._client = anthropic.Anthropic()
            self.brain = Brain(config.brain, self._client)

        self.router = Router(config.router, self.registry, self._client)
        self.speaker = None            # attached by the voice front end

    # -- speech output -----------------------------------------------------

    def speak(self, text: str):
        if self.speaker:
            self.speaker.say(text)
        self.bus.publish("reply.sentence", text=text)

    # -- the core turn -------------------------------------------------------

    def handle(self, text: str) -> str:
        """Route one utterance and return the full spoken reply."""
        text = text.strip()
        if not text:
            return ""
        self.bus.publish("input.text", text=text)
        self.metrics.incr("turns")
        start = time.perf_counter()

        route = self.router.route(text)
        self.bus.publish("route.decision", target=route.target, skill=route.skill,
                         tier=route.tier, latency_ms=round(route.latency_ms, 1))
        self.metrics.incr(f"route.{route.tier}")

        if route.target == "skill":
            reply = self._run_skill(route.skill, route.args)
        else:
            reply = self._run_brain(text)

        self.metrics.timing("turn_seconds", time.perf_counter() - start)
        self.bus.publish("reply.final", text=reply)
        return reply

    def _run_skill(self, name: str, args: str) -> str:
        skill = self.registry.get(name)
        ctx = SkillContext(
            config=self.config, vault=self.vault, graph=self.graph,
            reports=self.reports, speak=self.speak, bus=self.bus,
            brain=self.brain.ask if self.brain else None,
        )
        try:
            reply = skill.run(args, ctx)
        except Exception as exc:
            reply = f"The {name} skill hit an error: {exc}"
        self.metrics.incr(f"skill.{name}")
        if reply:
            self.speak(reply)
        return reply or ""

    def _run_brain(self, text: str) -> str:
        if self.brain is None:
            reply = ("My brain is offline — set ANTHROPIC_API_KEY to enable "
                     "conversation. Skills still work.")
            self.speak(reply)
            return reply
        context = self.graph.context_for(
            text,
            depth=self.config.vault.graph_depth,
            char_budget=self.config.vault.context_char_budget,
        )
        if context:
            self.bus.publish("memory.context", chars=len(context))
        return self.brain.converse(text, vault_context=context,
                                   on_sentence=self.speak)

    # -- front ends ----------------------------------------------------------

    def voice_loop(self):
        """Blocking always-on listening loop (requires the voice extras)."""
        from .voice import Microphone, Speaker, Transcriber

        self.speaker = Speaker(self.config.voice, self.bus)
        transcriber = Transcriber(self.config.voice, self.bus)
        mic = Microphone(self.config.voice, self.bus)

        self.bus.publish("system.status", state="listening")
        wake = self.config.wake_word.lower()
        for audio in mic.utterances():
            text = transcriber.transcribe(audio)
            if not text:
                continue
            if wake:
                lowered = text.lower()
                if wake not in lowered:
                    continue
                text = text[lowered.index(wake) + len(wake):].lstrip(" ,.!?") or text
            self.handle(text)
            self.speaker.wait()
            self.bus.publish("system.status", state="listening")

    def text_repl(self):
        """Keyboard REPL — same pipeline, no audio hardware needed."""
        print(f"{self.config.name} text mode. Ctrl-D to exit.")
        unsubscribe = self.bus.subscribe(
            lambda e: print(f"  [{e.kind}] {e.data}")
            if e.kind == "route.decision" else None
        )
        try:
            while True:
                try:
                    line = input("you> ")
                except EOFError:
                    break
                reply = self.handle(line)
                if reply:
                    print(f"{self.config.name.lower()}> {reply}")
        finally:
            unsubscribe()

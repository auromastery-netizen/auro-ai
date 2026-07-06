"""The brain — Claude Fable 5.

Streaming conversation with:
  - vault context injected per turn (graph traversal picks the notes)
  - prompt caching on the stable persona prefix
  - server-side refusal fallback to Opus 4.8, so a false-positive safety
    decline degrades gracefully instead of leaving Jarvis speechless
  - sentence-boundary chunking so Kokoro can start speaking before the
    full reply has finished generating

Note: Fable 5 has thinking always on — no `thinking` parameter is sent
(an explicit config would be rejected with a 400).
"""

from __future__ import annotations

import re
from typing import Callable, Iterator

import anthropic

from ..config import BrainConfig

SENTENCE_END = re.compile(r"([.!?…][\"')\]]?\s)")


class Brain:
    def __init__(self, config: BrainConfig, client: anthropic.Anthropic | None = None):
        self.config = config
        self.client = client or anthropic.Anthropic()
        self.history: list[dict] = []

    # -- public API ----------------------------------------------------------

    def converse(self, user_text: str, vault_context: str = "",
                 on_sentence: Callable[[str], None] | None = None) -> str:
        """One conversational turn. Streams; fires on_sentence per sentence."""
        content = user_text
        if vault_context:
            # Volatile context rides in the user turn, after the cached prefix.
            content = (
                f"<vault-context>\n{vault_context}\n</vault-context>\n\n{user_text}"
            )
        self.history.append({"role": "user", "content": content})
        self._trim_history()

        reply_parts: list[str] = []
        buffer = ""
        with self.client.beta.messages.stream(
            model=self.config.model,
            max_tokens=self.config.max_tokens,
            betas=["server-side-fallback-2026-06-01"],
            fallbacks=[{"model": self.config.fallback_model}],
            system=[{
                "type": "text",
                "text": self.config.persona,
                "cache_control": {"type": "ephemeral"},
            }],
            messages=self.history,
        ) as stream:
            for text in stream.text_stream:
                reply_parts.append(text)
                if on_sentence:
                    buffer += text
                    buffer = self._flush_sentences(buffer, on_sentence)
            final = stream.get_final_message()

        if final.stop_reason == "refusal":
            # Whole fallback chain declined — recover the conversation state.
            self.history.pop()
            apology = "I can't help with that one."
            if on_sentence:
                on_sentence(apology)
            return apology

        if on_sentence and buffer.strip():
            on_sentence(buffer.strip())

        reply = "".join(reply_parts).strip()
        # Echo assistant content back verbatim (thinking blocks included) so
        # the next turn replays correctly on the same model.
        self.history.append({"role": "assistant", "content": final.content})
        return reply

    def ask(self, prompt: str) -> str:
        """One-shot query outside the conversation (used by skills)."""
        response = self.client.beta.messages.create(
            model=self.config.model,
            max_tokens=self.config.max_tokens,
            betas=["server-side-fallback-2026-06-01"],
            fallbacks=[{"model": self.config.fallback_model}],
            system=[{
                "type": "text",
                "text": self.config.persona,
                "cache_control": {"type": "ephemeral"},
            }],
            messages=[{"role": "user", "content": prompt}],
        )
        if response.stop_reason == "refusal":
            return "I can't help with that one."
        return next((b.text for b in response.content if b.type == "text"), "")

    def reset(self):
        self.history.clear()

    # -- internals -------------------------------------------------------------

    def _flush_sentences(self, buffer: str, emit: Callable[[str], None]) -> str:
        """Emit complete sentences from the buffer; return the remainder."""
        while True:
            m = SENTENCE_END.search(buffer)
            if not m:
                return buffer
            sentence, buffer = buffer[:m.end()].strip(), buffer[m.end():]
            if sentence:
                emit(sentence)

    def _trim_history(self):
        max_msgs = self.config.history_turns * 2
        if len(self.history) > max_msgs:
            # Drop oldest turns in pairs so the history still starts with "user".
            self.history = self.history[-max_msgs:]
            while self.history and self.history[0]["role"] != "user":
                self.history.pop(0)


def sentences(text: str) -> Iterator[str]:
    """Split text into speakable sentences (utility for skills)."""
    last = 0
    for m in SENTENCE_END.finditer(text):
        chunk = text[last:m.end()].strip()
        if chunk:
            yield chunk
        last = m.end()
    tail = text[last:].strip()
    if tail:
        yield tail

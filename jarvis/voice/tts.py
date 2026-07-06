"""Text-to-speech via Kokoro. 100% local — no cloud latency on the reply."""

from __future__ import annotations

import queue
import threading

from ..config import VoiceConfig
from ..events import EventBus

KOKORO_SAMPLE_RATE = 24_000


class Speaker:
    """Serialized speech queue.

    ``say()`` is non-blocking: sentences are queued and played in order by a
    worker thread, so the brain can keep streaming while Kokoro talks.
    """

    def __init__(self, config: VoiceConfig, bus: EventBus | None = None):
        self.config = config
        self.bus = bus
        self._pipeline = None
        self._q: queue.Queue[str | None] = queue.Queue()
        self._worker = threading.Thread(target=self._run, daemon=True)
        self._worker.start()

    @property
    def pipeline(self):
        if self._pipeline is None:
            from kokoro import KPipeline
            self._pipeline = KPipeline(lang_code=self.config.kokoro_lang)
        return self._pipeline

    def say(self, text: str):
        text = text.strip()
        if text:
            self._q.put(text)

    def wait(self):
        self._q.join()

    def _run(self):
        while True:
            text = self._q.get()
            try:
                self._speak(text)
            except Exception as exc:
                if self.bus:
                    self.bus.publish("tts.error", error=str(exc))
            finally:
                self._q.task_done()

    def _speak(self, text: str):
        import sounddevice as sd

        if self.bus:
            self.bus.publish("tts.start", text=text)
        for result in self.pipeline(text, voice=self.config.kokoro_voice):
            # Kokoro yields Result objects (newer) or (graphemes, phonemes,
            # audio) tuples (older) — handle both.
            audio = getattr(result, "audio", None)
            if audio is None and isinstance(result, tuple):
                audio = result[-1]
            if audio is None:
                continue
            if hasattr(audio, "numpy"):        # torch tensor -> numpy
                audio = audio.numpy()
            sd.play(audio, KOKORO_SAMPLE_RATE)
            sd.wait()
        if self.bus:
            self.bus.publish("tts.done", text=text)

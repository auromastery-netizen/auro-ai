"""Speech-to-text via faster-whisper. 100% local — audio never leaves the box."""

from __future__ import annotations

import time

from ..config import VoiceConfig
from ..events import EventBus


class Transcriber:
    def __init__(self, config: VoiceConfig, bus: EventBus | None = None):
        self.config = config
        self.bus = bus
        self._model = None

    @property
    def model(self):
        if self._model is None:
            from faster_whisper import WhisperModel
            self._model = WhisperModel(
                self.config.whisper_model,
                device=self.config.whisper_device,
                compute_type=self.config.whisper_compute_type,
            )
        return self._model

    def transcribe(self, audio) -> str:
        """audio: float32 numpy array at config.sample_rate."""
        start = time.perf_counter()
        segments, _info = self.model.transcribe(audio, beam_size=1, language="en")
        text = " ".join(seg.text.strip() for seg in segments).strip()
        elapsed = time.perf_counter() - start
        if self.bus:
            self.bus.publish("stt.final", text=text, seconds=round(elapsed, 2))
        return text

"""Microphone capture with energy-based voice activity detection.

Records 16kHz mono off the default input device and yields complete
utterances: speech starts when RMS crosses the threshold, ends after a
configurable stretch of silence. Publishes live levels to the event bus so
the V.A.U.L.T. dashboard can render the waveform.
"""

from __future__ import annotations

import queue

from ..config import VoiceConfig
from ..events import EventBus


class Microphone:
    def __init__(self, config: VoiceConfig, bus: EventBus | None = None):
        self.config = config
        self.bus = bus
        self._q: queue.Queue = queue.Queue()

    def utterances(self):
        """Blocking generator of float32 numpy arrays, one per utterance."""
        import numpy as np
        import sounddevice as sd

        cfg = self.config
        block = int(cfg.sample_rate * 0.03)                    # 30ms frames
        silence_frames = int(cfg.silence_duration / 0.03)
        max_frames = int(cfg.max_utterance / 0.03)

        def callback(indata, frames, time_info, status):
            self._q.put(indata[:, 0].copy())

        with sd.InputStream(samplerate=cfg.sample_rate, channels=1,
                            dtype="float32", blocksize=block, callback=callback):
            voiced: list = []
            quiet = 0
            while True:
                frame = self._q.get()
                level = float(np.sqrt(np.mean(frame ** 2)))
                if self.bus:
                    self.bus.publish("mic.level", level=round(level, 4),
                                     active=bool(voiced))

                if level >= cfg.silence_threshold:
                    voiced.append(frame)
                    quiet = 0
                elif voiced:
                    voiced.append(frame)
                    quiet += 1
                    if quiet >= silence_frames or len(voiced) >= max_frames:
                        audio = np.concatenate(voiced)
                        voiced, quiet = [], 0
                        # Skip blips shorter than ~300ms of actual speech.
                        if len(audio) > cfg.sample_rate * 0.3:
                            yield audio

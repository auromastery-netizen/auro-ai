---
type: system
---

# Jarvis

A voice-driven AI command center. The pipeline:

1. Mic in — `faster-whisper` transcribes locally.
2. Each line routes via regex, a local model, or Haiku.
3. Skills handle commands; Claude Fable 5 handles conversation.
4. `Kokoro` speaks the reply.

Ears and mouth stay 100% local. Memory is this vault — see [[Home]].
The [[Skills]] catalog lists what can be triggered by voice. Metrics and the
live pipeline are visible in the V.A.U.L.T. dashboard.

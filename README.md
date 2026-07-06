# Jarvis — a voice-driven AI command center

Local ears, local mouth, a frontier brain, and markdown memory.

```
 mic ──► faster-whisper ──► router ──► skill handler ──► Kokoro ──► speaker
 (local)    (local STT)       │            │              (local TTS)
                              │            └── reports ──► vault/*.md
                              └── brain: Claude Fable 5
                                   ▲ vault context via wikilink graph
```

- **100% local voice.** `faster-whisper` transcribes on-device, `Kokoro`
  speaks on-device. Audio never leaves the machine; no cloud latency on
  the ears or the mouth.
- **Three-tier routing.** Every line cascades regex → local model (Ollama)
  → Claude Haiku. Commands hit skills in milliseconds for free; only
  ambiguous intent costs an API call; conversation falls through to the brain.
- **Fable 5 brain.** Streaming replies chunked at sentence boundaries so
  Kokoro starts talking before the model finishes thinking. Ships with
  server-side refusal fallback to Opus 4.8 and prompt caching on the persona.
- **Markdown memory.** The `vault/` is an Obsidian-compatible folder of notes.
  Every `[[wikilink]]` is a graph edge Jarvis traverses to pull context; every
  report Jarvis produces lands back in the vault as a note. No database.
- **Skills as folders.** `skills/<name>/SKILL.md` declares triggers and
  instructions; only frontmatter loads at startup, the rest loads the moment
  a skill fires — the system carries just the context the moment needs.
- **V.A.U.L.T.** One dashboard for metrics, live voice visualization, the
  routing breakdown, skill commands, the conversation console, and the
  memory graph.

## Quickstart

```bash
pip install -e .              # core: router, brain, memory, dashboard
pip install -e '.[voice]'     # + faster-whisper, kokoro, sounddevice

cp jarvis.example.toml jarvis.toml    # optional — defaults work out of the box
export ANTHROPIC_API_KEY=sk-ant-...   # enables Haiku routing + the Fable 5 brain

jarvis --text                 # keyboard REPL — no mic needed
jarvis                        # always-on voice loop
jarvis --dashboard            # V.A.U.L.T. at http://127.0.0.1:8321
jarvis --dashboard --voice    # command center + live mic
```

Everything degrades gracefully: no API key → skills still work locally;
no Ollama → tier 2 is skipped; no audio hardware → use `--text` or the
dashboard console, which run the identical pipeline.

## Try it

```
you> set a timer for 10 seconds
you> take a note: the client demo is Friday
you> system status
you> morning briefing
you> what do you know about the client demo?     ← brain + vault graph context
```

## Teach it a skill

```
skills/
  lights/
    SKILL.md      # frontmatter: name, description, triggers (regex) — required
    handler.py    # def run(args, ctx) -> str — optional
```

No `handler.py`? The SKILL.md body itself becomes the instructions handed to
the brain — pure-prompt skills need zero code. Handlers get `ctx.vault`,
`ctx.graph`, `ctx.reports`, `ctx.speak()`, and `ctx.brain(prompt)`.
See [skills/README.md](skills/README.md).

## Fork it, reskin it

Jarvis is 100% customizable — a client build is config, not code:

1. **`jarvis.toml`** — assistant name, wake word, Kokoro voice, whisper model,
   persona, dashboard title/tagline.
2. **`vault/`** — seed it with the client's domain notes; the wikilink graph
   makes them instantly queryable by voice.
3. **`skills/`** — drop in client-specific folders; delete what they don't need.
4. **`jarvis/dashboard/static/vault.html`** — brand tokens live in one
   `:root` block (light + dark). Swap the hex values, keep the layout.

Suggested branch workflow for client forks: keep `main` generic, one branch
per client (`client/acme`), and merge upstream improvements forward.

## Layout

```
jarvis/
  voice/        mic capture + VAD, faster-whisper STT, Kokoro TTS
  router/       regex → local model → Haiku cascade
  brain/        Claude Fable 5 conversation engine
  memory/       vault, wikilink graph, report writer
  skills/       SKILL.md discovery + lazy loading
  dashboard/    V.A.U.L.T. server + single-file UI
  orchestrator.py   the pipeline; every front end calls handle()
skills/         starter skills: system-status, note-capture, daily-briefing, timer
vault/          the memory — open it in Obsidian
```

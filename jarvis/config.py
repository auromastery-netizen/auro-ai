"""Configuration loading.

Reads ``jarvis.toml`` from the project root (or a path given via
``JARVIS_CONFIG``). Every fork gets its own personality by editing that one
file — no code changes needed to reskin Jarvis for a client.
"""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


@dataclass
class VoiceConfig:
    enabled: bool = True
    whisper_model: str = "base.en"        # faster-whisper model size
    whisper_device: str = "auto"          # "cpu", "cuda", "auto"
    whisper_compute_type: str = "int8"
    kokoro_voice: str = "af_heart"        # Kokoro voice id
    kokoro_lang: str = "a"                # "a" = American English
    sample_rate: int = 16_000
    silence_threshold: float = 0.01       # RMS level treated as silence
    silence_duration: float = 0.9         # seconds of silence that ends an utterance
    max_utterance: float = 30.0           # hard cap per utterance, seconds


@dataclass
class RouterConfig:
    # Tier 2: any OpenAI-of-Ollama-style local endpoint. Skipped if unreachable.
    local_model_url: str = "http://localhost:11434"
    local_model: str = "qwen2.5:1.5b"
    local_timeout: float = 3.0
    # Tier 3: cloud fallback classifier.
    haiku_model: str = "claude-haiku-4-5"


@dataclass
class BrainConfig:
    model: str = "claude-fable-5"
    fallback_model: str = "claude-opus-4-8"
    max_tokens: int = 2048
    persona: str = (
        "You are Jarvis, a voice-first AI command center. You speak your "
        "replies aloud, so answer in natural, conversational prose — short "
        "sentences, no markdown, no bullet lists, no code unless asked. "
        "Be direct, capable, and lightly witty."
    )
    history_turns: int = 20               # turns kept before trimming


@dataclass
class VaultConfig:
    path: str = "vault"
    reports_dir: str = "Reports"
    inbox_dir: str = "Inbox"
    graph_depth: int = 2                  # wikilink hops when gathering context
    context_char_budget: int = 8_000      # max chars of vault context per query


@dataclass
class DashboardConfig:
    host: str = "127.0.0.1"
    port: int = 8321
    title: str = "V.A.U.L.T."             # rebrand per client here
    tagline: str = "Voice-Activated Unified Logic Terminal"


@dataclass
class Config:
    name: str = "Jarvis"
    wake_word: str = ""                   # empty = always listening
    voice: VoiceConfig = field(default_factory=VoiceConfig)
    router: RouterConfig = field(default_factory=RouterConfig)
    brain: BrainConfig = field(default_factory=BrainConfig)
    vault: VaultConfig = field(default_factory=VaultConfig)
    dashboard: DashboardConfig = field(default_factory=DashboardConfig)
    skills_dir: str = "skills"

    @property
    def vault_path(self) -> Path:
        p = Path(self.vault.path)
        return p if p.is_absolute() else PROJECT_ROOT / p

    @property
    def skills_path(self) -> Path:
        p = Path(self.skills_dir)
        return p if p.is_absolute() else PROJECT_ROOT / p


def _merge(dc, data: dict):
    for key, value in data.items():
        if hasattr(dc, key):
            current = getattr(dc, key)
            if isinstance(value, dict) and hasattr(current, "__dataclass_fields__"):
                _merge(current, value)
            else:
                setattr(dc, key, value)


def load_config(path: str | Path | None = None) -> Config:
    cfg = Config()
    candidate = Path(path or os.environ.get("JARVIS_CONFIG") or PROJECT_ROOT / "jarvis.toml")
    if candidate.exists():
        with open(candidate, "rb") as f:
            _merge(cfg, tomllib.load(f))
    return cfg

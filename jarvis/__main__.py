"""CLI entry point.

    jarvis              # voice loop (needs `pip install jarvis[voice]`)
    jarvis --text       # keyboard REPL, no audio hardware
    jarvis --dashboard  # V.A.U.L.T. command center + pipeline
"""

from __future__ import annotations

import argparse
import sys
import threading

from .config import load_config
from .orchestrator import Orchestrator


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="jarvis",
                                     description="Voice-driven AI command center")
    parser.add_argument("--config", help="path to jarvis.toml")
    parser.add_argument("--text", action="store_true", help="keyboard REPL")
    parser.add_argument("--dashboard", action="store_true",
                        help="serve the V.A.U.L.T. dashboard")
    parser.add_argument("--voice", action="store_true",
                        help="with --dashboard: also run the mic loop")
    args = parser.parse_args(argv)

    config = load_config(args.config)
    orchestrator = Orchestrator(config)

    if args.dashboard:
        from .dashboard.server import serve
        if args.voice:
            threading.Thread(target=orchestrator.voice_loop, daemon=True).start()
        serve(orchestrator)
        return 0

    if args.text:
        orchestrator.text_repl()
        return 0

    try:
        orchestrator.voice_loop()
    except ImportError:
        print("Voice dependencies missing — install with: pip install -e '.[voice]'\n"
              "Or run text mode: jarvis --text", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

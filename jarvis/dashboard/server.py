"""V.A.U.L.T. — the command center server.

FastAPI app that mirrors the whole pipeline over one WebSocket (transcripts,
route decisions, mic levels, TTS state, metrics) and exposes REST endpoints
for skills, the memory graph, and text commands. The UI is a single static
HTML file — reskin it per client without touching Python.
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse

from ..orchestrator import Orchestrator

STATIC = Path(__file__).parent / "static"


def create_app(orch: Orchestrator) -> FastAPI:
    app = FastAPI(title="V.A.U.L.T.", docs_url=None, redoc_url=None)
    sockets: set[WebSocket] = set()
    loop_holder: dict = {}

    def relay(event):
        """Bus subscriber (any thread) -> broadcast to sockets (event loop)."""
        loop = loop_holder.get("loop")
        if loop is None:
            return
        payload = json.dumps(event.as_dict())
        for ws in list(sockets):
            asyncio.run_coroutine_threadsafe(_send(ws, payload), loop)

    async def _send(ws: WebSocket, payload: str):
        try:
            await ws.send_text(payload)
        except Exception:
            sockets.discard(ws)

    orch.bus.subscribe(relay)

    @app.on_event("startup")
    async def _capture_loop():
        loop_holder["loop"] = asyncio.get_running_loop()

    @app.get("/")
    async def index():
        return FileResponse(STATIC / "vault.html")

    @app.get("/api/state")
    async def state():
        dash = orch.config.dashboard
        return {
            "name": orch.config.name,
            "title": dash.title,
            "tagline": dash.tagline,
            "brain_online": orch.brain is not None,
            "skills": orch.registry.as_list(),
            "metrics": orch.metrics.snapshot(),
            "history": [e.as_dict() for e in orch.bus.history],
            "vault_notes": sum(1 for _ in orch.vault.iter_notes()),
        }

    @app.get("/api/graph")
    async def graph():
        return orch.graph.as_dict()

    @app.get("/api/metrics")
    async def metrics():
        return orch.metrics.snapshot()

    @app.post("/api/command")
    async def command(body: dict):
        text = (body.get("text") or "").strip()
        if not text:
            return JSONResponse({"error": "empty command"}, status_code=400)
        loop = asyncio.get_running_loop()
        reply = await loop.run_in_executor(None, orch.handle, text)
        return {"reply": reply}

    @app.post("/api/skills/reload")
    async def reload_skills():
        orch.registry.reload()
        orch.bus.publish("skills.reloaded", count=len(orch.registry.skills))
        return {"skills": orch.registry.as_list()}

    @app.websocket("/ws")
    async def ws_endpoint(ws: WebSocket):
        await ws.accept()
        sockets.add(ws)
        try:
            while True:
                await ws.receive_text()   # keepalive pings; commands go via REST
        except WebSocketDisconnect:
            pass
        finally:
            sockets.discard(ws)

    return app


def serve(orch: Orchestrator):
    dash = orch.config.dashboard
    app = create_app(orch)
    print(f"  {dash.title} online → http://{dash.host}:{dash.port}")
    uvicorn.run(app, host=dash.host, port=dash.port, log_level="warning")

"""Mobile app API — FastAPI server exposing PICARD to the mobile app."""
from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

logger = logging.getLogger("picard.app")

app = FastAPI(title="PICARD Home OS", version="1.0.0")

# Injected at startup by main.py
_orchestrator = None


def set_orchestrator(orchestrator: Any) -> None:
    global _orchestrator
    _orchestrator = orchestrator


class CommandRequest(BaseModel):
    command: str
    source: str = "app"


class CommandResponse(BaseModel):
    response: str
    success: bool = True


@app.post("/command", response_model=CommandResponse)
async def handle_command(req: CommandRequest) -> CommandResponse:
    if not _orchestrator:
        raise HTTPException(status_code=503, detail="Orchestrator not initialized")
    try:
        response = await _orchestrator.process_command(req.command)
        return CommandResponse(response=response)
    except Exception as exc:
        logger.error("Command error: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/status")
async def status() -> dict[str, Any]:
    return {"status": "online", "system": "PICARD"}


@app.get("/home")
async def get_home() -> dict[str, Any]:
    if not _orchestrator:
        raise HTTPException(status_code=503, detail="Orchestrator not initialized")
    return _orchestrator._home.to_dict()

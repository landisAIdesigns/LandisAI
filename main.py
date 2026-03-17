"""PICARD Home OS — main entry point.

Starts the orchestrator, registers all agents, and serves the API.
"""
from __future__ import annotations

import asyncio
import logging
import sys

import uvicorn
from fastapi import FastAPI

from agents import (
    ArcherAgent, BeverlyAgent, DataAgent, GuinanAgent, LaForgeAgent,
    NeeliXAgent, ParisAgent, ReedAgent, SevenAgent, SuluAgent, TroiAgent,
    TuvokAgent, UhuraAgent,
)
from config import settings
from core import ExecutorAgent, Orchestrator, SentinelAgent
from home.registry import build_home_from_config
from interfaces import app as app_module, sms as sms_module, voice as voice_module

logging.basicConfig(
    level=getattr(logging, settings.system.log_level, logging.INFO),
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
)
logger = logging.getLogger("picard.main")


def build_agent_registry(home) -> dict:
    return {
        "riker": ExecutorAgent(home),
        "worf": SentinelAgent(home),
        "sulu": SuluAgent(home),
        "archer": ArcherAgent(),
        "reed": ReedAgent(),
        "uhura": UhuraAgent(),
        "laforge": LaForgeAgent(),
        "troi": TroiAgent(),
        "beverly": BeverlyAgent(),
        "paris": ParisAgent(),
        "guinan": GuinanAgent(),
        "neelix": NeeliXAgent(),
        "data": DataAgent(),
        "seven": SevenAgent(),
        "tuvok": TuvokAgent(),
    }


def create_app() -> FastAPI:
    home = build_home_from_config()
    agents = build_agent_registry(home)
    orchestrator = Orchestrator(home=home, agents=agents)

    # Wire orchestrator into interfaces
    app_module.set_orchestrator(orchestrator)
    sms_module.set_orchestrator(orchestrator)
    voice_module.set_orchestrator(orchestrator)

    # Mount all routes onto the main FastAPI app
    main_app = app_module.app

    main_app.add_api_route("/sms", sms_module.handle_sms_webhook, methods=["POST"])
    main_app.add_api_route("/voice", voice_module.handle_voice_webhook, methods=["POST"])
    main_app.add_api_route("/voice/process", voice_module.handle_voice_process, methods=["POST"])

    logger.info(
        "PICARD online — node: %s, home: %s, agents: %s",
        settings.system.node_role,
        home.name,
        ", ".join(agents.keys()),
    )

    return main_app


async def interactive_mode(orchestrator: Orchestrator) -> None:
    """Simple REPL for testing PICARD from the command line."""
    print("\nPICARD Home OS — Interactive Mode")
    print("Type 'exit' to quit.\n")
    while True:
        try:
            command = input("You: ").strip()
            if command.lower() in ("exit", "quit"):
                break
            if not command:
                continue
            response = await orchestrator.process_command(command)
            print(f"PICARD: {response}\n")
        except (KeyboardInterrupt, EOFError):
            break


if __name__ == "__main__":
    if "--interactive" in sys.argv or "-i" in sys.argv:
        home = build_home_from_config()
        agents = build_agent_registry(home)
        orchestrator = Orchestrator(home=home, agents=agents)
        asyncio.run(interactive_mode(orchestrator))
    else:
        node = settings.system.node_role
        port = getattr(settings.nodes, node).port if hasattr(settings.nodes, node) else 8000
        uvicorn.run(
            "main:create_app",
            host="0.0.0.0",
            port=port,
            factory=True,
            reload=False,
            log_level=settings.system.log_level.lower(),
        )

"""Riker — task execution engine.

Handles direct device actions, routine execution, and multi-device workflows.
"""
from __future__ import annotations

import logging
from typing import Any

from core.base_agent import AgentResult, BaseAgent, Task
from home.model import DeviceType, Home
from integrations import home_assistant

logger = logging.getLogger("picard.riker")

_SYSTEM_PROMPT = """You are Riker, the execution agent for the PICARD home OS.
Your job is to translate intent into specific Home Assistant service calls.
Analyze the task and return a JSON array of actions to execute.
Each action has: {"entity_id": "...", "action": "turn_on|turn_off|set_value", "params": {}}
Only return the JSON array, no prose."""


class ExecutorAgent(BaseAgent):
    """Riker — executes device control tasks."""

    name = "riker"
    description = "Executes device actions and multi-device workflows"

    def __init__(self, home: Home) -> None:
        super().__init__()
        self._home = home

    async def handle(self, task: Task) -> AgentResult:
        logger.info("Riker task: %s", task.intent)

        # Use Claude to determine the right actions
        home_context = self._home.describe()
        prompt = f"Home state:\n{home_context}\n\nTask: {task.intent}\nContext: {task.context}"

        actions_json = self._chat(
            system=_SYSTEM_PROMPT,
            messages=[{"role": "user", "content": prompt}],
        )

        try:
            import json
            actions: list[dict[str, Any]] = json.loads(actions_json)
        except Exception:
            # Fall back to direct interpretation
            return await self._handle_direct(task)

        results = []
        for action in actions:
            entity_id = action.get("entity_id", "")
            act = action.get("action", "turn_on")
            params = action.get("params", {})

            success = False
            if act == "turn_on":
                success = await home_assistant.turn_on(entity_id, **params)
            elif act == "turn_off":
                success = await home_assistant.turn_off(entity_id, **params)
            elif act == "set_value":
                success = await home_assistant.set_value(entity_id, params.get("value"))
            elif act == "call_service":
                success = await home_assistant.call_service(
                    action.get("domain", ""), action.get("service", ""), params
                )

            results.append({"entity_id": entity_id, "action": act, "success": success})
            logger.info("Action %s on %s: %s", act, entity_id, "OK" if success else "FAIL")

        succeeded = sum(1 for r in results if r["success"])
        return AgentResult(
            success=succeeded == len(results),
            data=results,
            message=f"Executed {succeeded}/{len(results)} actions successfully.",
        )

    async def _handle_direct(self, task: Task) -> AgentResult:
        """Fallback: interpret task intent directly without LLM parsing."""
        intent = task.intent.lower()
        ctx = task.context

        if "turn on" in intent or "lights on" in intent:
            room_id = ctx.get("room_id")
            if room_id:
                room = self._home.get_room(room_id)
                if room:
                    for device in room.get_devices_by_type(DeviceType.LIGHT):
                        await home_assistant.turn_on(device.ha_entity_id)
                    return AgentResult(True, message=f"Lights on in {room.name}.")

        if "turn off" in intent or "lights off" in intent:
            room_id = ctx.get("room_id")
            if room_id:
                room = self._home.get_room(room_id)
                if room:
                    for device in room.get_devices_by_type(DeviceType.LIGHT):
                        await home_assistant.turn_off(device.ha_entity_id)
                    return AgentResult(True, message=f"Lights off in {room.name}.")

        return AgentResult(False, message="Could not determine actions for task.")

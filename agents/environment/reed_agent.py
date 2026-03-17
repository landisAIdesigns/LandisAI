"""Reed — perimeter awareness agent.

Monitors entry points, perimeter sensors, and provides situational awareness
of activity around the home's exterior.
"""
from __future__ import annotations

import logging
from datetime import datetime

from core.base_agent import AgentResult, BaseAgent, Task
from integrations import home_assistant

logger = logging.getLogger("picard.reed")


class ReedAgent(BaseAgent):
    name = "reed"
    description = "Perimeter monitoring and entry point awareness"

    async def handle(self, task: Task) -> AgentResult:
        logger.info("Reed task: %s", task.intent)
        intent = task.intent.lower()

        if "perimeter" in intent or "check" in intent or "status" in intent:
            return await self._check_perimeter()
        if "door" in intent or "gate" in intent or "entry" in intent:
            return await self._check_entries()
        if "porch light" in intent or "exterior light" in intent:
            return await self._control_exterior_lights(intent)

        response = self._chat(
            system="You are Reed, the perimeter monitoring agent for PICARD home OS. "
                   "You track exterior activity and entry points. Be vigilant and precise.",
            messages=[{"role": "user", "content": f"Task: {task.intent}\nContext: {task.context}"}],
        )
        return AgentResult(True, message=response)

    async def _check_perimeter(self) -> AgentResult:
        sensors = [
            "binary_sensor.front_door",
            "binary_sensor.back_door",
            "binary_sensor.garage_door",
            "binary_sensor.gate",
        ]
        states = {}
        for sensor in sensors:
            state = await home_assistant.get_state(sensor)
            if state:
                states[sensor] = state.get("state", "unknown")

        open_entries = [s for s, v in states.items() if v == "on"]
        summary = f"Perimeter: {len(open_entries)} open entries." if open_entries else "Perimeter: all secure."
        return AgentResult(
            True,
            data={"entry_states": states, "open_entries": open_entries},
            message=summary,
        )

    async def _check_entries(self) -> AgentResult:
        doors = [
            ("binary_sensor.front_door", "Front door"),
            ("binary_sensor.back_door", "Back door"),
            ("binary_sensor.garage_door", "Garage door"),
        ]
        report = []
        for entity_id, name in doors:
            state = await home_assistant.get_state(entity_id)
            status = state.get("state", "unknown") if state else "unknown"
            report.append(f"{name}: {'open' if status == 'on' else 'closed'}")

        return AgentResult(True, message=" | ".join(report))

    async def _control_exterior_lights(self, intent: str) -> AgentResult:
        entity_id = "light.porch_light"
        if "on" in intent or "turn on" in intent:
            success = await home_assistant.turn_on(entity_id)
            return AgentResult(success, message="Porch light on." if success else "Failed to turn on porch light.")
        if "off" in intent:
            success = await home_assistant.turn_off(entity_id)
            return AgentResult(success, message="Porch light off." if success else "Failed to turn off porch light.")
        state = await home_assistant.get_state(entity_id)
        status = state.get("state", "unknown") if state else "unknown"
        return AgentResult(True, message=f"Porch light is {status}.")

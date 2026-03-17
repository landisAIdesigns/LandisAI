"""Paris — arrival and departure coordination agent."""
from __future__ import annotations

import logging

from core.base_agent import AgentResult, BaseAgent, Task
from integrations import home_assistant

logger = logging.getLogger("picard.paris")


class ParisAgent(BaseAgent):
    name = "paris"
    description = "Arrival and departure workflow coordination"

    async def handle(self, task: Task) -> AgentResult:
        logger.info("Paris task: %s", task.intent)
        intent = task.intent.lower()

        if "leaving" in intent or "departure" in intent or "away" in intent or "i'm leaving" in intent:
            return await self._departure_workflow(task.context)
        if "arriving" in intent or "arrival" in intent or "home" in intent or "i'm home" in intent:
            return await self._arrival_workflow(task.context)
        if "guest" in intent or "visitor" in intent:
            return await self._guest_arrival(task.context)

        response = self._chat(
            system="You are Paris, the arrival/departure agent for PICARD home OS. "
                   "Coordinate home entry and exit workflows efficiently.",
            messages=[{"role": "user", "content": f"Task: {task.intent}\nContext: {task.context}"}],
        )
        return AgentResult(True, message=response)

    async def _departure_workflow(self, ctx: dict) -> AgentResult:
        actions_done = []

        # Turn off all interior lights
        await home_assistant.call_service("light", "turn_off", {"entity_id": "all"})
        actions_done.append("lights off")

        # Lock all doors
        await home_assistant.call_service("lock", "lock", {"entity_id": "all"})
        actions_done.append("doors locked")

        # Set away thermostat
        await home_assistant.call_service("climate", "set_preset_mode", {
            "entity_id": "climate.main_thermostat",
            "preset_mode": "away",
        })
        actions_done.append("thermostat → away")

        # Arm security
        await home_assistant.call_service("alarm_control_panel", "alarm_arm_away", {
            "entity_id": "alarm_control_panel.home"
        })
        actions_done.append("security armed")

        # Turn off media
        await home_assistant.call_service("media_player", "turn_off", {"entity_id": "all"})
        actions_done.append("media off")

        return AgentResult(True, message="Departure complete: " + ", ".join(actions_done) + ". Safe travels!")

    async def _arrival_workflow(self, ctx: dict) -> AgentResult:
        actions_done = []

        # Disarm security
        await home_assistant.call_service("alarm_control_panel", "alarm_disarm", {
            "entity_id": "alarm_control_panel.home"
        })
        actions_done.append("security disarmed")

        # Set home thermostat mode
        await home_assistant.call_service("climate", "set_preset_mode", {
            "entity_id": "climate.main_thermostat",
            "preset_mode": "home",
        })
        actions_done.append("thermostat → home")

        # Turn on entry lighting
        await home_assistant.turn_on("light.entry_lights", brightness_pct=80)
        actions_done.append("entry lights on")

        return AgentResult(True, message="Welcome home! " + ", ".join(actions_done) + ".")

    async def _guest_arrival(self, ctx: dict) -> AgentResult:
        # Prepare for guest
        await home_assistant.turn_on("light.entry_lights", brightness_pct=100)
        await home_assistant.turn_on("light.living_room_lights", brightness_pct=70)
        await home_assistant.call_service("climate", "set_temperature", {
            "entity_id": "climate.main_thermostat",
            "temperature": 72,
        })
        return AgentResult(True, message="Guest arrival prepared: entry and living room lights on, temperature comfortable.")

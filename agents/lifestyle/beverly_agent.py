"""Beverly — comfort and sleep environment agent."""
from __future__ import annotations

import logging

from core.base_agent import AgentResult, BaseAgent, Task
from integrations import home_assistant

logger = logging.getLogger("picard.beverly")

_SLEEP_TEMP_F = 68
_WAKE_TEMP_F = 70
_SLEEP_LIGHT_SCENE = "bedtime"
_NOISE_MACHINE_ENTITY = "switch.noise_machine"
_THERMOSTAT_ENTITY = "climate.main_thermostat"


class BeverlyAgent(BaseAgent):
    name = "beverly"
    description = "Comfort, sleep environment, and wellness"

    async def handle(self, task: Task) -> AgentResult:
        logger.info("Beverly task: %s", task.intent)
        intent = task.intent.lower()
        ctx = task.context

        if "sleep" in intent or "bedtime" in intent or "goodnight" in intent:
            return await self._prepare_sleep_environment()
        if "wake" in intent or "morning" in intent or "good morning" in intent:
            return await self._prepare_wake_environment()
        if "temperature" in intent or "thermostat" in intent or "climate" in intent:
            temp = ctx.get("temperature_f")
            if temp:
                return await self._set_temperature(float(temp))
        if "comfort" in intent:
            return await self._optimize_comfort()

        response = self._chat(
            system="You are Beverly, the comfort and wellness agent for PICARD home OS. "
                   "Focus on sleep quality, comfort, and environmental health.",
            messages=[{"role": "user", "content": f"Task: {task.intent}\nContext: {task.context}"}],
        )
        return AgentResult(True, message=response)

    async def _prepare_sleep_environment(self) -> AgentResult:
        actions = []
        # Set thermostat
        if await home_assistant.call_service("climate", "set_temperature", {
            "entity_id": _THERMOSTAT_ENTITY,
            "temperature": _SLEEP_TEMP_F,
        }):
            actions.append(f"thermostat set to {_SLEEP_TEMP_F}°F")

        # Turn on noise machine if available
        state = await home_assistant.get_state(_NOISE_MACHINE_ENTITY)
        if state:
            await home_assistant.turn_on(_NOISE_MACHINE_ENTITY)
            actions.append("noise machine on")

        # Close blinds (master bedroom)
        await home_assistant.call_service("cover", "close_cover", {
            "entity_id": "cover.master_bedroom_blinds"
        })
        actions.append("blinds closed")

        summary = "Sleep environment ready: " + ", ".join(actions) if actions else "Sleep environment prepared."
        return AgentResult(True, message=summary)

    async def _prepare_wake_environment(self) -> AgentResult:
        actions = []
        if await home_assistant.call_service("climate", "set_temperature", {
            "entity_id": _THERMOSTAT_ENTITY,
            "temperature": _WAKE_TEMP_F,
        }):
            actions.append(f"thermostat set to {_WAKE_TEMP_F}°F")

        await home_assistant.turn_off(_NOISE_MACHINE_ENTITY)
        actions.append("noise machine off")

        await home_assistant.call_service("cover", "open_cover", {
            "entity_id": "cover.master_bedroom_blinds"
        })
        actions.append("blinds opened")

        return AgentResult(True, message="Good morning! " + ", ".join(actions) + ".")

    async def _set_temperature(self, temp_f: float) -> AgentResult:
        success = await home_assistant.call_service("climate", "set_temperature", {
            "entity_id": _THERMOSTAT_ENTITY,
            "temperature": temp_f,
        })
        return AgentResult(success, message=f"Temperature set to {temp_f}°F." if success else "Failed to set temperature.")

    async def _optimize_comfort(self) -> AgentResult:
        state = await home_assistant.get_state(_THERMOSTAT_ENTITY)
        if not state:
            return AgentResult(False, message="Could not read thermostat state.")
        current_temp = state.get("attributes", {}).get("current_temperature", "unknown")
        target_temp = state.get("attributes", {}).get("temperature", "unknown")
        return AgentResult(
            True,
            message=f"Current: {current_temp}°F, target: {target_temp}°F. Comfort level nominal.",
        )

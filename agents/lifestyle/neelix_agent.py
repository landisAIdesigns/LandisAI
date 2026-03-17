"""Neelix — kitchen and food workflow agent."""
from __future__ import annotations

import logging

from core.base_agent import AgentResult, BaseAgent, Task
from integrations import home_assistant

logger = logging.getLogger("picard.neelix")


class NeeliXAgent(BaseAgent):
    name = "neelix"
    description = "Kitchen workflows, appliance control, and food management"

    async def handle(self, task: Task) -> AgentResult:
        logger.info("Neelix task: %s", task.intent)
        intent = task.intent.lower()
        ctx = task.context

        if "coffee" in intent:
            return await self._coffee(intent)
        if "timer" in intent:
            duration = ctx.get("duration_minutes", 10)
            label = ctx.get("label", "kitchen timer")
            return await self._set_timer(duration, label)
        if "preheat" in intent or "oven" in intent:
            temp = ctx.get("temperature_f", 375)
            return await self._preheat_oven(temp)
        if "dishwasher" in intent:
            return await self._control_appliance("switch.dishwasher", intent)
        if "kitchen light" in intent:
            return await self._kitchen_lights(intent)

        response = self._chat(
            system="You are Neelix, the kitchen agent for PICARD home OS. "
                   "Manage kitchen appliances, timers, and food-related workflows cheerfully.",
            messages=[{"role": "user", "content": f"Task: {task.intent}\nContext: {task.context}"}],
        )
        return AgentResult(True, message=response)

    async def _coffee(self, intent: str) -> AgentResult:
        if "off" in intent or "stop" in intent:
            await home_assistant.turn_off("switch.coffee_maker")
            return AgentResult(True, message="Coffee maker off.")
        await home_assistant.turn_on("switch.coffee_maker")
        return AgentResult(True, message="Coffee maker started. Should be ready in ~5 minutes.")

    async def _set_timer(self, duration_minutes: int, label: str) -> AgentResult:
        success = await home_assistant.call_service("timer", "start", {
            "entity_id": "timer.kitchen",
            "duration": f"00:{duration_minutes:02d}:00",
        })
        return AgentResult(success, message=f"Timer set: {duration_minutes} minutes for {label}.")

    async def _preheat_oven(self, temp_f: int) -> AgentResult:
        success = await home_assistant.turn_on("switch.oven", temperature=temp_f)
        return AgentResult(success, message=f"Oven preheating to {temp_f}°F.")

    async def _control_appliance(self, entity_id: str, intent: str) -> AgentResult:
        if "off" in intent or "stop" in intent:
            success = await home_assistant.turn_off(entity_id)
        else:
            success = await home_assistant.turn_on(entity_id)
        name = entity_id.split(".")[-1].replace("_", " ").title()
        state = "off" if "off" in intent else "on"
        return AgentResult(success, message=f"{name} turned {state}.")

    async def _kitchen_lights(self, intent: str) -> AgentResult:
        if "off" in intent:
            await home_assistant.turn_off("light.kitchen")
            return AgentResult(True, message="Kitchen lights off.")
        await home_assistant.turn_on("light.kitchen", brightness_pct=100)
        return AgentResult(True, message="Kitchen lights on.")

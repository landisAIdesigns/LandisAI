"""Guinan — guest and hosting logic agent."""
from __future__ import annotations

import logging

from core.base_agent import AgentResult, BaseAgent, Task
from integrations import home_assistant

logger = logging.getLogger("picard.guinan")


class GuinanAgent(BaseAgent):
    name = "guinan"
    description = "Guest management and hosting workflows"

    async def handle(self, task: Task) -> AgentResult:
        logger.info("Guinan task: %s", task.intent)
        intent = task.intent.lower()
        ctx = task.context

        if "guest" in intent and ("arriving" in intent or "coming" in intent or "expect" in intent):
            return await self._prepare_for_guest(ctx)
        if "guest" in intent and ("left" in intent or "gone" in intent or "departure" in intent):
            return await self._post_guest_cleanup(ctx)
        if "hosting" in intent or "party" in intent or "gathering" in intent:
            return await self._hosting_mode(ctx)
        if "guest wifi" in intent or "wifi password" in intent:
            return self._share_wifi()

        response = self._chat(
            system="You are Guinan, the hosting agent for PICARD home OS. "
                   "You ensure guests are comfortable and the home is welcoming.",
            messages=[{"role": "user", "content": f"Task: {task.intent}\nContext: {task.context}"}],
        )
        return AgentResult(True, message=response)

    async def _prepare_for_guest(self, ctx: dict) -> AgentResult:
        # Set welcoming ambiance
        await home_assistant.call_service("scene", "turn_on", {"entity_id": "scene.welcoming"})
        await home_assistant.call_service("climate", "set_temperature", {
            "entity_id": "climate.main_thermostat", "temperature": 72
        })
        # Turn on guest room lights
        await home_assistant.turn_on("light.guest_room", brightness_pct=70)
        guest_name = ctx.get("guest_name", "your guest")
        return AgentResult(True, message=f"Home prepared for {guest_name}: lighting set, temperature comfortable.")

    async def _post_guest_cleanup(self, ctx: dict) -> AgentResult:
        await home_assistant.turn_off("light.guest_room")
        await home_assistant.call_service("climate", "set_preset_mode", {
            "entity_id": "climate.main_thermostat", "preset_mode": "home"
        })
        return AgentResult(True, message="Guest departure handled: guest room reset.")

    async def _hosting_mode(self, ctx: dict) -> AgentResult:
        # Party/gathering mode
        await home_assistant.call_service("scene", "turn_on", {"entity_id": "scene.party"})
        await home_assistant.call_service("media_player", "volume_set", {
            "entity_id": "media_player.living_room",
            "volume_level": 0.4,
        })
        await home_assistant.call_service("climate", "set_temperature", {
            "entity_id": "climate.main_thermostat", "temperature": 70
        })
        return AgentResult(True, message="Hosting mode activated: party lighting, background music, comfortable temperature.")

    def _share_wifi(self) -> AgentResult:
        from config import settings
        # In production, read from secure config
        return AgentResult(True, message="Guest WiFi: Network 'Home_Guest' — check your router config for the password.")

"""Sulu — lighting and ambiance agent."""
from __future__ import annotations

import logging

from core.base_agent import AgentResult, BaseAgent, Task
from home.model import DeviceType, Home
from integrations import home_assistant

logger = logging.getLogger("picard.sulu")

_SCENES = {
    "movie": {"brightness_pct": 10, "color_temp": 6000},
    "dinner": {"brightness_pct": 60, "color_temp": 3000},
    "morning": {"brightness_pct": 90, "color_temp": 6500},
    "evening": {"brightness_pct": 40, "color_temp": 2700},
    "bedtime": {"brightness_pct": 5, "color_temp": 2200},
    "work": {"brightness_pct": 100, "color_temp": 5500},
    "party": {"brightness_pct": 80, "color_temp": 4000},
    "away": {"brightness_pct": 0},
}


class SuluAgent(BaseAgent):
    name = "sulu"
    description = "Lighting and ambiance control"

    def __init__(self, home: Home) -> None:
        super().__init__()
        self._home = home

    async def handle(self, task: Task) -> AgentResult:
        logger.info("Sulu task: %s", task.intent)
        intent = task.intent.lower()
        ctx = task.context

        if "scene" in intent or "mode" in intent:
            scene_name = ctx.get("scene", "")
            for scene in _SCENES:
                if scene in intent:
                    scene_name = scene
                    break
            if scene_name:
                return await self._apply_scene(scene_name, ctx.get("room_id"))

        if "dim" in intent or "brightness" in intent:
            return await self._set_brightness(
                ctx.get("room_id"), ctx.get("brightness_pct", 50)
            )

        if "color" in intent:
            return await self._set_color(ctx.get("room_id"), ctx.get("color", "white"))

        if "on" in intent:
            return await self._lights_on(ctx.get("room_id"))
        if "off" in intent:
            return await self._lights_off(ctx.get("room_id"))

        response = self._chat(
            system="You are Sulu, the lighting agent. Interpret the lighting request and describe what to do.",
            messages=[{"role": "user", "content": f"Task: {task.intent}\nContext: {task.context}"}],
        )
        return AgentResult(True, message=response)

    async def _apply_scene(self, scene_name: str, room_id: str | None) -> AgentResult:
        scene = _SCENES.get(scene_name)
        if not scene:
            return AgentResult(False, message=f"Unknown scene: {scene_name}")

        lights = self._get_lights(room_id)
        count = 0
        for device in lights:
            if scene.get("brightness_pct", -1) == 0:
                await home_assistant.turn_off(device.ha_entity_id)
            else:
                params = {}
                if "brightness_pct" in scene:
                    params["brightness_pct"] = scene["brightness_pct"]
                if "color_temp" in scene:
                    params["color_temp"] = scene["color_temp"]
                await home_assistant.turn_on(device.ha_entity_id, **params)
            count += 1

        location = f" in {room_id}" if room_id else ""
        return AgentResult(True, message=f"Applied '{scene_name}' scene to {count} lights{location}.")

    async def _set_brightness(self, room_id: str | None, brightness_pct: int) -> AgentResult:
        lights = self._get_lights(room_id)
        for device in lights:
            await home_assistant.turn_on(device.ha_entity_id, brightness_pct=brightness_pct)
        return AgentResult(True, message=f"Set brightness to {brightness_pct}% on {len(lights)} lights.")

    async def _set_color(self, room_id: str | None, color: str) -> AgentResult:
        lights = self._get_lights(room_id)
        for device in lights:
            await home_assistant.turn_on(device.ha_entity_id, color_name=color)
        return AgentResult(True, message=f"Set color to {color} on {len(lights)} lights.")

    async def _lights_on(self, room_id: str | None) -> AgentResult:
        lights = self._get_lights(room_id)
        for device in lights:
            await home_assistant.turn_on(device.ha_entity_id)
        return AgentResult(True, message=f"Turned on {len(lights)} lights.")

    async def _lights_off(self, room_id: str | None) -> AgentResult:
        lights = self._get_lights(room_id)
        for device in lights:
            await home_assistant.turn_off(device.ha_entity_id)
        return AgentResult(True, message=f"Turned off {len(lights)} lights.")

    def _get_lights(self, room_id: str | None):
        if room_id:
            room = self._home.get_room(room_id)
            return room.get_devices_by_type(DeviceType.LIGHT) if room else []
        return self._home.get_devices_by_type(DeviceType.LIGHT)

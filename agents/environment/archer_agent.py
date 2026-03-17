"""Archer — weather and sprinkler management agent."""
from __future__ import annotations

import logging
from datetime import datetime

from core.base_agent import AgentResult, BaseAgent, Task
from integrations import home_assistant
from integrations.weather import WeatherReading, get_current_weather

logger = logging.getLogger("picard.archer")

# Skip watering if more than this much rain in last 24h
RAIN_THRESHOLD_IN = 0.25
# Skip watering if wind exceeds this speed
WIND_THRESHOLD_MPH = 20.0


class ArcherAgent(BaseAgent):
    name = "archer"
    description = "Weather awareness and sprinkler/irrigation management"

    async def handle(self, task: Task) -> AgentResult:
        logger.info("Archer task: %s", task.intent)
        intent = task.intent.lower()

        if "weather" in intent or "conditions" in intent or "temperature" in intent:
            return await self._get_weather()
        if "sprinkler" in intent or "irrigat" in intent or "water" in intent:
            return await self._manage_sprinklers(task)

        weather = await get_current_weather()
        context_str = f"Current weather: {weather.describe()}" if weather else "Weather data unavailable."

        response = self._chat(
            system=f"""You are Archer, the weather and sprinkler agent for PICARD home OS.
{context_str}
Analyze the request and advise on weather-related decisions or sprinkler scheduling.""",
            messages=[{"role": "user", "content": f"Task: {task.intent}\nContext: {task.context}"}],
        )
        return AgentResult(True, message=response)

    async def _get_weather(self) -> AgentResult:
        weather = await get_current_weather()
        if not weather:
            return AgentResult(False, message="Weather data unavailable.")
        return AgentResult(
            True,
            data=weather.to_dict(),
            message=f"Current conditions: {weather.describe()}",
        )

    async def _manage_sprinklers(self, task: Task) -> AgentResult:
        weather = await get_current_weather()
        ctx = task.context
        action = ctx.get("action", "evaluate")

        if action == "evaluate" or "should" in task.intent.lower():
            return self._evaluate_watering(weather)

        if action == "run" or "run" in task.intent.lower() or "start" in task.intent.lower():
            if weather and self._should_skip(weather):
                return AgentResult(
                    False,
                    message=f"Skipping sprinklers: {self._skip_reason(weather)}",
                )
            zone = ctx.get("zone", "all")
            duration_mins = ctx.get("duration_minutes", 10)
            success = await home_assistant.call_service(
                "switch", "turn_on",
                {"entity_id": f"switch.sprinkler_{zone}", "duration": duration_mins * 60}
            )
            return AgentResult(success, message=f"Sprinklers {'started' if success else 'failed'}: zone {zone}, {duration_mins} min.")

        if action == "stop" or "stop" in task.intent.lower():
            success = await home_assistant.call_service(
                "switch", "turn_off", {"entity_id": "switch.sprinkler_all"}
            )
            return AgentResult(success, message="Sprinklers stopped.")

        return self._evaluate_watering(weather)

    def _evaluate_watering(self, weather: WeatherReading | None) -> AgentResult:
        if not weather:
            return AgentResult(True, message="No weather data. Recommend manual check before watering.")
        if self._should_skip(weather):
            return AgentResult(True, message=f"Skip watering today: {self._skip_reason(weather)}")
        return AgentResult(True, message=f"Conditions good for watering. {weather.describe()}")

    def _should_skip(self, weather: WeatherReading) -> bool:
        return weather.rain_in >= RAIN_THRESHOLD_IN or weather.wind_speed_mph >= WIND_THRESHOLD_MPH or weather.is_raining

    def _skip_reason(self, weather: WeatherReading) -> str:
        if weather.is_raining:
            return "currently raining"
        if weather.rain_in >= RAIN_THRESHOLD_IN:
            return f"{weather.rain_in:.2f}\" rain today (threshold: {RAIN_THRESHOLD_IN}\")"
        if weather.wind_speed_mph >= WIND_THRESHOLD_MPH:
            return f"wind {weather.wind_speed_mph:.0f} mph (too windy)"
        return "conditions not suitable"

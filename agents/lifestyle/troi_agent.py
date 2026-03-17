"""Troi — user preferences and context awareness agent."""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from core.base_agent import AgentResult, BaseAgent, Task

logger = logging.getLogger("picard.troi")

_PREFS_PATH = Path("data/user_preferences.json")


class TroiAgent(BaseAgent):
    name = "troi"
    description = "User preferences, context, and personalization"

    def __init__(self) -> None:
        super().__init__()
        self._prefs = self._load_prefs()

    def _load_prefs(self) -> dict[str, Any]:
        if _PREFS_PATH.exists():
            try:
                return json.loads(_PREFS_PATH.read_text())
            except Exception:
                pass
        return {
            "preferred_temperature": 72,
            "preferred_light_scene": "evening",
            "wake_time": "07:00",
            "sleep_time": "22:30",
            "away_mode_enabled": True,
            "golf_auto_log": True,
        }

    def _save_prefs(self) -> None:
        _PREFS_PATH.parent.mkdir(parents=True, exist_ok=True)
        _PREFS_PATH.write_text(json.dumps(self._prefs, indent=2))

    async def handle(self, task: Task) -> AgentResult:
        logger.info("Troi task: %s", task.intent)
        intent = task.intent.lower()
        ctx = task.context

        if "get" in intent or "what" in intent or "preference" in intent:
            key = ctx.get("key")
            if key:
                return AgentResult(True, data={key: self._prefs.get(key)},
                                   message=f"{key}: {self._prefs.get(key)}")
            return AgentResult(True, data=self._prefs, message="User preferences loaded.")

        if "set" in intent or "update" in intent or "change" in intent:
            key = ctx.get("key")
            value = ctx.get("value")
            if key and value is not None:
                self._prefs[key] = value
                self._save_prefs()
                return AgentResult(True, message=f"Updated {key} to {value}.")

        if "context" in intent or "current" in intent:
            return self._build_context()

        response = self._chat(
            system=f"""You are Troi, the user context agent for PICARD home OS.
Current preferences: {json.dumps(self._prefs)}
Help interpret user preferences and personalization needs.""",
            messages=[{"role": "user", "content": f"Task: {task.intent}\nContext: {task.context}"}],
        )
        return AgentResult(True, message=response)

    def _build_context(self) -> AgentResult:
        from datetime import datetime
        now = datetime.now()
        hour = now.hour
        if 5 <= hour < 12:
            time_context = "morning"
        elif 12 <= hour < 17:
            time_context = "afternoon"
        elif 17 <= hour < 21:
            time_context = "evening"
        else:
            time_context = "night"

        context = {
            "time_of_day": time_context,
            "hour": hour,
            "day_of_week": now.strftime("%A"),
            "preferred_temperature": self._prefs.get("preferred_temperature", 72),
            "preferred_scene": self._prefs.get("preferred_light_scene", "evening"),
        }
        return AgentResult(True, data=context, message=f"Current context: {time_context} on {context['day_of_week']}.")

    def get_preference(self, key: str, default: Any = None) -> Any:
        return self._prefs.get(key, default)

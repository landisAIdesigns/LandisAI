"""Base agent interface shared by all PICARD agents."""
from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from typing import Any

import anthropic

from config import settings

logger = logging.getLogger(__name__)


class Task:
    """A discrete unit of work dispatched to an agent."""

    def __init__(self, task_id: str, intent: str, context: dict[str, Any] | None = None) -> None:
        self.task_id = task_id
        self.intent = intent
        self.context: dict[str, Any] = context or {}
        self.result: Any = None
        self.error: str | None = None
        self.completed = False


class AgentResult:
    def __init__(self, success: bool, data: Any = None, message: str = "") -> None:
        self.success = success
        self.data = data
        self.message = message


class BaseAgent(ABC):
    """Abstract base for all PICARD agents."""

    name: str = "base"
    description: str = "Base agent"

    def __init__(self) -> None:
        self._client = anthropic.Anthropic(api_key=settings.anthropic.api_key)
        self._model = settings.anthropic.agent_model
        self.logger = logging.getLogger(f"picard.{self.name}")

    @abstractmethod
    async def handle(self, task: Task) -> AgentResult:
        """Process a task and return a result."""

    def _chat(self, system: str, messages: list[dict[str, Any]]) -> str:
        """Synchronous Claude API call (for simple agent logic)."""
        response = self._client.messages.create(
            model=self._model,
            max_tokens=2048,
            system=system,
            messages=messages,
        )
        return response.content[0].text

    def describe(self) -> str:
        return f"{self.name}: {self.description}"

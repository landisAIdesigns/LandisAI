"""Picard — top-level orchestrator.

Receives natural language from the user, reasons about intent,
breaks it into tasks, dispatches to agents, and synthesizes the final response.
"""
from __future__ import annotations

import json
import logging
import uuid
from typing import Any

import anthropic

from config import settings
from core.base_agent import AgentResult, BaseAgent, Task
from home.model import Home

logger = logging.getLogger("picard.orchestrator")

# Tools Picard can invoke during orchestration
_ORCHESTRATOR_TOOLS = [
    {
        "name": "dispatch_to_agent",
        "description": "Dispatch a task to a specialized agent (riker, worf, sulu, archer, etc.)",
        "input_schema": {
            "type": "object",
            "properties": {
                "agent": {
                    "type": "string",
                    "description": "Agent name (e.g. riker, worf, sulu, archer, uhura, laforge)",
                },
                "intent": {
                    "type": "string",
                    "description": "Clear description of what the agent should do",
                },
                "context": {
                    "type": "object",
                    "description": "Any relevant context or parameters",
                },
            },
            "required": ["agent", "intent"],
        },
    },
    {
        "name": "query_home_state",
        "description": "Get current state of the home (devices, rooms, conditions)",
        "input_schema": {
            "type": "object",
            "properties": {
                "scope": {
                    "type": "string",
                    "description": "What to query: 'all', a room id, or a device id",
                },
            },
            "required": ["scope"],
        },
    },
    {
        "name": "respond_to_user",
        "description": "Send the final response back to the user",
        "input_schema": {
            "type": "object",
            "properties": {
                "message": {"type": "string", "description": "The response message"},
            },
            "required": ["message"],
        },
    },
]


class Orchestrator:
    """PICARD orchestrator — the brain of the home OS."""

    def __init__(self, home: Home, agents: dict[str, BaseAgent]) -> None:
        self._home = home
        self._agents = agents
        self._client = anthropic.Anthropic(api_key=settings.anthropic.api_key)
        self._model = settings.anthropic.orchestrator_model
        self._conversation_history: list[dict[str, Any]] = []

    async def process_command(self, user_input: str) -> str:
        """Main entry point — process a natural language command and return a response."""
        logger.info("User command: %s", user_input)

        self._conversation_history.append({"role": "user", "content": user_input})

        system_prompt = self._build_system_prompt()
        messages = list(self._conversation_history)

        response_text = await self._agentic_loop(system_prompt, messages)

        self._conversation_history.append({"role": "assistant", "content": response_text})
        return response_text

    async def _agentic_loop(self, system_prompt: str, messages: list[dict[str, Any]]) -> str:
        """Run the orchestration loop until a final response is produced."""
        final_response = ""
        loop_messages = list(messages)

        for _ in range(10):  # max 10 tool-use rounds
            response = self._client.messages.create(
                model=self._model,
                max_tokens=4096,
                system=system_prompt,
                tools=_ORCHESTRATOR_TOOLS,
                messages=loop_messages,
            )

            # Collect text and tool calls
            tool_uses = []
            text_parts = []

            for block in response.content:
                if block.type == "text":
                    text_parts.append(block.text)
                elif block.type == "tool_use":
                    tool_uses.append(block)

            if text_parts:
                final_response = " ".join(text_parts)

            if response.stop_reason == "end_turn" or not tool_uses:
                break

            # Append assistant message with all content blocks
            loop_messages.append({"role": "assistant", "content": response.content})

            # Process tool calls and build tool results
            tool_results = []
            for tool_use in tool_uses:
                result = await self._handle_tool(tool_use.name, tool_use.input)
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": tool_use.id,
                    "content": json.dumps(result),
                })

                # If respond_to_user was called, capture it
                if tool_use.name == "respond_to_user":
                    final_response = tool_use.input.get("message", final_response)

            loop_messages.append({"role": "user", "content": tool_results})

        return final_response or "Done."

    async def _handle_tool(self, tool_name: str, tool_input: dict[str, Any]) -> Any:
        if tool_name == "dispatch_to_agent":
            return await self._dispatch(
                tool_input["agent"],
                tool_input["intent"],
                tool_input.get("context", {}),
            )
        if tool_name == "query_home_state":
            return self._query_home(tool_input["scope"])
        if tool_name == "respond_to_user":
            return {"status": "response_queued"}
        return {"error": f"Unknown tool: {tool_name}"}

    async def _dispatch(self, agent_name: str, intent: str, context: dict[str, Any]) -> dict[str, Any]:
        agent = self._agents.get(agent_name)
        if not agent:
            logger.warning("Unknown agent: %s", agent_name)
            return {"error": f"No agent named '{agent_name}'"}

        task = Task(task_id=str(uuid.uuid4()), intent=intent, context=context)
        try:
            result: AgentResult = await agent.handle(task)
            return {"success": result.success, "message": result.message, "data": result.data}
        except Exception as exc:
            logger.error("Agent %s error: %s", agent_name, exc)
            return {"error": str(exc)}

    def _query_home(self, scope: str) -> dict[str, Any]:
        if scope == "all":
            return self._home.to_dict()
        room = self._home.get_room(scope)
        if room:
            return room.to_dict()
        device = self._home.find_device(scope)
        if device:
            return device.to_dict()
        return {"error": f"No room or device found for scope: {scope}"}

    def _build_system_prompt(self) -> str:
        return f"""You are PICARD, an intelligent home operating system.

Home: {self._home.name}
Available agents: {', '.join(self._agents.keys())}

Home summary:
{self._home.describe()}

Your role:
- Understand the user's natural language commands
- Break complex requests into discrete tasks
- Dispatch tasks to the appropriate specialized agents
- Coordinate multi-step workflows
- Synthesize agent results into a clear, concise response
- Maintain context across the conversation

Available agents and their roles:
- riker: Execute device actions (lights, locks, media, thermostats)
- worf: Security monitoring, camera feeds, alerts, system health
- sulu: Lighting and ambiance control
- archer: Weather and sprinkler management
- uhura: Send notifications via SMS or app
- laforge: Golf simulator analytics and session management
- troi: User preferences and context awareness
- beverly: Sleep and comfort environment control
- data: Data storage, analytics, and reporting
- seven: Pattern detection and optimization
- paris: Arrival/departure workflows
- neelix: Kitchen and food workflows
- guinan: Guest and hosting logic

Always respond in a natural, concise way. When dispatching multiple tasks, run them in parallel when possible.
After completing actions, confirm what was done in plain language."""

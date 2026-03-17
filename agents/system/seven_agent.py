"""Seven of Nine — optimization and pattern detection agent."""
from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any

from core.base_agent import AgentResult, BaseAgent, Task

logger = logging.getLogger("picard.seven")


class SevenAgent(BaseAgent):
    name = "seven"
    description = "Optimization and pattern detection"

    async def handle(self, task: Task) -> AgentResult:
        logger.info("Seven task: %s", task.intent)
        intent = task.intent.lower()

        if "pattern" in intent or "detect" in intent or "analyze" in intent:
            return await self._analyze_patterns(task)
        if "optimize" in intent or "efficiency" in intent:
            return await self._suggest_optimizations(task)

        response = self._chat(
            system="""You are Seven of Nine, the optimization agent for PICARD home OS.
You analyze usage patterns and suggest efficiency improvements. Be precise and data-driven.""",
            messages=[{"role": "user", "content": f"Task: {task.intent}\nContext: {task.context}"}],
        )
        return AgentResult(True, message=response)

    async def _analyze_patterns(self, task: Task) -> AgentResult:
        from agents.system.data_agent import _get_conn
        try:
            since = (datetime.now() - timedelta(days=7)).isoformat()
            with _get_conn() as conn:
                rows = conn.execute(
                    "SELECT category, source, COUNT(*) as count FROM events "
                    "WHERE timestamp > ? GROUP BY category, source ORDER BY count DESC LIMIT 20",
                    (since,),
                ).fetchall()
            patterns = [{"category": r["category"], "source": r["source"], "count": r["count"]} for r in rows]
            return AgentResult(True, data=patterns, message=f"Found {len(patterns)} activity patterns in the last 7 days.")
        except Exception as exc:
            return AgentResult(False, message=f"Pattern analysis failed: {exc}")

    async def _suggest_optimizations(self, task: Task) -> AgentResult:
        ctx = task.context
        prompt = f"""Analyze this home usage data and suggest 3 specific optimizations for energy,
comfort, or convenience: {ctx}"""
        response = self._chat(
            system="You are an AI optimization expert for smart homes. Be specific and actionable.",
            messages=[{"role": "user", "content": prompt}],
        )
        return AgentResult(True, message=response)

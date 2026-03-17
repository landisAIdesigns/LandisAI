"""Tuvok — rules and safeguards agent.

Enforces logical constraints, prevents conflicting actions,
and ensures the system operates within defined safety bounds.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, Callable

from core.base_agent import AgentResult, BaseAgent, Task

logger = logging.getLogger("picard.tuvok")


@dataclass
class Rule:
    rule_id: str
    name: str
    description: str
    condition: Callable[[dict[str, Any]], bool]
    action: Callable[[dict[str, Any]], str]
    enabled: bool = True


class TuvokAgent(BaseAgent):
    name = "tuvok"
    description = "Rules, safeguards, and logical constraints"

    def __init__(self) -> None:
        super().__init__()
        self._rules: list[Rule] = self._default_rules()

    def _default_rules(self) -> list[Rule]:
        return [
            Rule(
                rule_id="no_heat_ac_together",
                name="No simultaneous heat and AC",
                description="Prevent heating and cooling from running at the same time",
                condition=lambda ctx: ctx.get("heat_on") and ctx.get("ac_on"),
                action=lambda ctx: "Cannot run heat and AC simultaneously. Choose one.",
            ),
            Rule(
                rule_id="no_lights_away",
                name="Energy: lights off when away",
                description="Remind to turn off lights when nobody is home",
                condition=lambda ctx: ctx.get("mode") == "away" and ctx.get("lights_on"),
                action=lambda ctx: "House is in away mode. Consider turning off lights.",
            ),
            Rule(
                rule_id="lock_on_away",
                name="Auto-lock when leaving",
                description="Ensure all doors are locked when leaving",
                condition=lambda ctx: ctx.get("departure_triggered") and not ctx.get("all_locked"),
                action=lambda ctx: "Departure detected but not all doors locked. Locking now.",
            ),
        ]

    async def handle(self, task: Task) -> AgentResult:
        logger.info("Tuvok task: %s", task.intent)
        intent = task.intent.lower()

        if "check" in intent or "validate" in intent or "evaluate" in intent:
            return self._evaluate_rules(task.context)
        if "add rule" in intent:
            return AgentResult(False, message="Rule addition requires configuration file update.")
        if "list rules" in intent:
            return self._list_rules()

        response = self._chat(
            system="""You are Tuvok, the rules and safeguards agent for PICARD home OS.
You enforce logical constraints and safety rules. Analyze the situation and provide guidance.""",
            messages=[{"role": "user", "content": f"Task: {task.intent}\nContext: {task.context}"}],
        )
        return AgentResult(True, message=response)

    def _evaluate_rules(self, context: dict[str, Any]) -> AgentResult:
        violations = []
        for rule in self._rules:
            if rule.enabled and rule.condition(context):
                msg = rule.action(context)
                violations.append({"rule": rule.name, "message": msg})
                logger.warning("Rule violation: %s — %s", rule.name, msg)

        if violations:
            return AgentResult(
                False,
                data=violations,
                message=f"{len(violations)} rule violation(s) detected.",
            )
        return AgentResult(True, message="All rules satisfied.")

    def _list_rules(self) -> AgentResult:
        rules = [{"id": r.rule_id, "name": r.name, "description": r.description, "enabled": r.enabled}
                 for r in self._rules]
        return AgentResult(True, data=rules, message=f"{len(rules)} rules configured.")

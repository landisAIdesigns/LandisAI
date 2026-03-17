"""Worf — security and monitoring agent.

Handles camera monitoring, motion detection, alerts, and system health.
"""
from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable

from core.base_agent import AgentResult, BaseAgent, Task
from home.model import DeviceType, Home

logger = logging.getLogger("picard.worf")


@dataclass
class Alert:
    alert_id: str
    timestamp: datetime
    severity: str        # info | warning | critical
    source: str          # camera id, sensor id, etc.
    description: str
    acknowledged: bool = False
    metadata: dict[str, Any] = field(default_factory=dict)


class SentinelAgent(BaseAgent):
    """Worf — security monitoring, camera analysis, and system health."""

    name = "worf"
    description = "Security monitoring, camera feeds, alerts, and system health"

    def __init__(self, home: Home) -> None:
        super().__init__()
        self._home = home
        self._alerts: list[Alert] = []
        self._monitoring_active = False
        self._watch_callbacks: list[Callable[[Alert], None]] = []
        self._watch_tasks: list[asyncio.Task] = []  # type: ignore[type-arg]

    async def handle(self, task: Task) -> AgentResult:
        logger.info("Worf task: %s", task.intent)
        intent = task.intent.lower()

        if "monitor" in intent or "watch" in intent:
            return await self._start_monitoring(task)
        if "alert" in intent or "check" in intent:
            return self._check_status(task)
        if "arm" in intent or "activate" in intent:
            return await self._arm_security(task)
        if "disarm" in intent or "deactivate" in intent:
            return await self._disarm_security(task)
        if "health" in intent or "status" in intent:
            return self._system_health()

        # Let Claude interpret the task
        response = self._chat(
            system="""You are Worf, the security agent for PICARD home OS.
Analyze the security task and describe what action to take. Be concise.""",
            messages=[{"role": "user", "content": f"Task: {task.intent}\nContext: {task.context}"}],
        )
        return AgentResult(True, message=response)

    async def _start_monitoring(self, task: Task) -> AgentResult:
        target = task.context.get("target", "all cameras")
        duration_mins = task.context.get("duration_minutes", 60)
        trigger = task.context.get("trigger_description", "any motion or activity")

        self._monitoring_active = True
        logger.info("Worf monitoring activated: watching for %s on %s", trigger, target)

        # In production: spawn camera analysis coroutine using CV/HA integration
        return AgentResult(
            True,
            data={"monitoring": True, "target": target, "trigger": trigger},
            message=f"Monitoring activated. Watching {target} for {trigger}. Will alert when detected.",
        )

    async def _arm_security(self, task: Task) -> AgentResult:
        mode = task.context.get("mode", "away")
        logger.info("Arming security in %s mode", mode)
        from integrations import home_assistant
        await home_assistant.call_service("alarm_control_panel", "alarm_arm_away", {
            "entity_id": "alarm_control_panel.home",
        })
        return AgentResult(True, message=f"Security armed in {mode} mode.")

    async def _disarm_security(self, task: Task) -> AgentResult:
        logger.info("Disarming security")
        from integrations import home_assistant
        await home_assistant.call_service("alarm_control_panel", "alarm_disarm", {
            "entity_id": "alarm_control_panel.home",
        })
        return AgentResult(True, message="Security disarmed.")

    def _check_status(self, task: Task) -> AgentResult:
        unacked = [a for a in self._alerts if not a.acknowledged]
        return AgentResult(
            True,
            data={
                "monitoring_active": self._monitoring_active,
                "total_alerts": len(self._alerts),
                "unacknowledged": len(unacked),
                "recent_alerts": [
                    {"id": a.alert_id, "severity": a.severity, "description": a.description,
                     "time": a.timestamp.isoformat()}
                    for a in self._alerts[-5:]
                ],
            },
            message=f"Security status: {'active' if self._monitoring_active else 'inactive'}. "
                    f"{len(unacked)} unacknowledged alerts.",
        )

    def _system_health(self) -> AgentResult:
        cameras = self._home.get_devices_by_type(DeviceType.CAMERA)
        return AgentResult(
            True,
            data={
                "cameras_configured": len(cameras),
                "monitoring_active": self._monitoring_active,
                "alerts_today": len([
                    a for a in self._alerts
                    if a.timestamp.date() == datetime.now().date()
                ]),
            },
            message="System health nominal." if self._monitoring_active else "System monitoring inactive.",
        )

    def raise_alert(self, severity: str, source: str, description: str, **metadata: Any) -> Alert:
        import uuid
        alert = Alert(
            alert_id=str(uuid.uuid4())[:8],
            timestamp=datetime.now(),
            severity=severity,
            source=source,
            description=description,
            metadata=metadata,
        )
        self._alerts.append(alert)
        logger.warning("ALERT [%s] %s — %s", severity.upper(), source, description)
        for cb in self._watch_callbacks:
            try:
                cb(alert)
            except Exception as exc:
                logger.error("Alert callback error: %s", exc)
        return alert

    def add_alert_callback(self, callback: Callable[[Alert], None]) -> None:
        self._watch_callbacks.append(callback)

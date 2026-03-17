"""Data agent — logs, storage, analytics, and reporting."""
from __future__ import annotations

import json
import logging
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from config import settings
from core.base_agent import AgentResult, BaseAgent, Task

logger = logging.getLogger("picard.data")

DB_PATH = Path(settings.database.url.replace("sqlite:///", ""))


def _get_conn() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with _get_conn() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                category TEXT NOT NULL,
                source TEXT NOT NULL,
                description TEXT NOT NULL,
                data TEXT
            );
            CREATE TABLE IF NOT EXISTS device_states (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                entity_id TEXT NOT NULL,
                state TEXT,
                attributes TEXT
            );
            CREATE INDEX IF NOT EXISTS idx_events_timestamp ON events(timestamp);
            CREATE INDEX IF NOT EXISTS idx_device_states_entity ON device_states(entity_id, timestamp);
        """)


class DataAgent(BaseAgent):
    name = "data"
    description = "Logs, storage, analytics, and reporting"

    def __init__(self) -> None:
        super().__init__()
        init_db()

    async def handle(self, task: Task) -> AgentResult:
        logger.info("Data task: %s", task.intent)
        intent = task.intent.lower()

        if "log" in intent or "record" in intent:
            return self._log_event(task)
        if "query" in intent or "report" in intent or "summary" in intent:
            return self._generate_report(task)
        if "store" in intent or "save" in intent:
            return self._store_device_state(task)

        # LLM-driven query
        response = self._chat(
            system="""You are the Data agent for PICARD home OS.
You manage logs, analytics, and reports. Answer data queries concisely.""",
            messages=[{"role": "user", "content": f"Task: {task.intent}\nContext: {task.context}"}],
        )
        return AgentResult(True, message=response)

    def _log_event(self, task: Task) -> AgentResult:
        ctx = task.context
        with _get_conn() as conn:
            conn.execute(
                "INSERT INTO events (timestamp, category, source, description, data) VALUES (?,?,?,?,?)",
                (
                    datetime.now().isoformat(),
                    ctx.get("category", "general"),
                    ctx.get("source", "system"),
                    ctx.get("description", task.intent),
                    json.dumps(ctx.get("data")),
                ),
            )
        return AgentResult(True, message="Event logged.")

    def _store_device_state(self, task: Task) -> AgentResult:
        ctx = task.context
        with _get_conn() as conn:
            conn.execute(
                "INSERT INTO device_states (timestamp, entity_id, state, attributes) VALUES (?,?,?,?)",
                (
                    datetime.now().isoformat(),
                    ctx.get("entity_id", ""),
                    str(ctx.get("state", "")),
                    json.dumps(ctx.get("attributes", {})),
                ),
            )
        return AgentResult(True, message="Device state stored.")

    def _generate_report(self, task: Task) -> AgentResult:
        ctx = task.context
        hours = ctx.get("hours", 24)
        since = (datetime.now() - timedelta(hours=hours)).isoformat()

        with _get_conn() as conn:
            rows = conn.execute(
                "SELECT category, COUNT(*) as count FROM events WHERE timestamp > ? GROUP BY category",
                (since,),
            ).fetchall()

        summary: dict[str, Any] = {
            "period_hours": hours,
            "event_counts": {row["category"]: row["count"] for row in rows},
        }
        return AgentResult(True, data=summary, message=f"Report for last {hours}h: {dict(summary['event_counts'])}")

    @staticmethod
    def log(category: str, source: str, description: str, data: Any = None) -> None:
        """Static helper for direct logging from other agents."""
        try:
            with _get_conn() as conn:
                conn.execute(
                    "INSERT INTO events (timestamp, category, source, description, data) VALUES (?,?,?,?,?)",
                    (datetime.now().isoformat(), category, source, description, json.dumps(data)),
                )
        except Exception as exc:
            logger.error("DataAgent.log error: %s", exc)

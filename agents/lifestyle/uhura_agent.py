"""Uhura — communication agent.

Handles outbound notifications via SMS (Twilio), voice calls, and the mobile app.
The only agent that communicates directly with the user.
"""
from __future__ import annotations

import logging
from typing import Any

from config import settings
from core.base_agent import AgentResult, BaseAgent, Task

logger = logging.getLogger("picard.uhura")


class UhuraAgent(BaseAgent):
    name = "uhura"
    description = "Communication — SMS, voice, and app notifications"

    async def handle(self, task: Task) -> AgentResult:
        logger.info("Uhura task: %s", task.intent)
        intent = task.intent.lower()
        ctx = task.context

        if "sms" in intent or "text" in intent or "message" in intent:
            return await self._send_sms(ctx.get("message", task.intent), ctx.get("to"))
        if "call" in intent or "voice" in intent:
            return await self._make_call(ctx.get("message", task.intent))
        if "notify" in intent or "alert" in intent or "send" in intent:
            message = ctx.get("message", task.intent)
            return await self._send_sms(message)

        # Let Claude craft the message
        message = self._chat(
            system="You are Uhura, the communication agent for PICARD home OS. "
                   "Craft a brief, clear notification message based on the task. No preamble.",
            messages=[{"role": "user", "content": f"Task: {task.intent}\nContext: {task.context}"}],
        )
        return await self._send_sms(message)

    async def _send_sms(self, message: str, to: str | None = None) -> AgentResult:
        to_number = to or settings.twilio.user_phone
        if not to_number:
            logger.info("SMS (no Twilio configured): %s", message)
            return AgentResult(True, message=f"[SMS mock] {message}")

        try:
            from twilio.rest import Client
            client = Client(settings.twilio.account_sid, settings.twilio.auth_token)
            client.messages.create(
                body=f"PICARD: {message}",
                from_=settings.twilio.phone_number,
                to=to_number,
            )
            logger.info("SMS sent to %s: %s", to_number, message)
            return AgentResult(True, message=f"Message sent: {message}")
        except ImportError:
            logger.info("SMS (twilio not installed): %s", message)
            return AgentResult(True, message=f"[SMS mock — twilio not installed] {message}")
        except Exception as exc:
            logger.error("SMS failed: %s", exc)
            return AgentResult(False, message=f"SMS failed: {exc}")

    async def _make_call(self, message: str) -> AgentResult:
        if not settings.twilio.user_phone:
            return AgentResult(True, message=f"[Call mock] {message}")
        try:
            from twilio.rest import Client
            client = Client(settings.twilio.account_sid, settings.twilio.auth_token)
            twiml = f"<Response><Say>{message}</Say></Response>"
            client.calls.create(
                twiml=twiml,
                from_=settings.twilio.phone_number,
                to=settings.twilio.user_phone,
            )
            return AgentResult(True, message=f"Call initiated: {message}")
        except ImportError:
            return AgentResult(True, message=f"[Call mock — twilio not installed] {message}")
        except Exception as exc:
            return AgentResult(False, message=f"Call failed: {exc}")

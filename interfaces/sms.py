"""SMS interface — receives inbound Twilio webhooks and routes to Picard."""
from __future__ import annotations

import logging
from typing import Any

from fastapi import Form, Request
from fastapi.responses import PlainTextResponse

logger = logging.getLogger("picard.sms")

_orchestrator = None


def set_orchestrator(orchestrator: Any) -> None:
    global _orchestrator
    _orchestrator = orchestrator


async def handle_sms_webhook(
    From: str = Form(...),
    Body: str = Form(...),
) -> PlainTextResponse:
    """Twilio SMS webhook handler."""
    logger.info("SMS from %s: %s", From, Body)

    if not _orchestrator:
        return PlainTextResponse("PICARD offline.", media_type="application/xml")

    try:
        response_text = await _orchestrator.process_command(Body.strip())
        twiml = f"""<?xml version="1.0" encoding="UTF-8"?>
<Response><Message>{response_text}</Message></Response>"""
        return PlainTextResponse(twiml, media_type="application/xml")
    except Exception as exc:
        logger.error("SMS handler error: %s", exc)
        return PlainTextResponse(
            '<?xml version="1.0" encoding="UTF-8"?><Response><Message>PICARD error. Please try again.</Message></Response>',
            media_type="application/xml",
        )

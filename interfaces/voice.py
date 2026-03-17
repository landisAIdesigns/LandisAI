"""Voice interface — handles inbound Twilio voice calls."""
from __future__ import annotations

import logging
from typing import Any

from fastapi import Form
from fastapi.responses import PlainTextResponse

logger = logging.getLogger("picard.voice")

_orchestrator = None


def set_orchestrator(orchestrator: Any) -> None:
    global _orchestrator
    _orchestrator = orchestrator


async def handle_voice_webhook() -> PlainTextResponse:
    """Initial call handler — prompts user to speak."""
    twiml = """<?xml version="1.0" encoding="UTF-8"?>
<Response>
  <Gather input="speech" action="/voice/process" timeout="5" language="en-US">
    <Say voice="Polly.Matthew">PICARD online. How can I help?</Say>
  </Gather>
</Response>"""
    return PlainTextResponse(twiml, media_type="application/xml")


async def handle_voice_process(SpeechResult: str = Form("")) -> PlainTextResponse:
    """Process transcribed speech from the caller."""
    logger.info("Voice command: %s", SpeechResult)

    if not SpeechResult.strip():
        twiml = """<?xml version="1.0" encoding="UTF-8"?>
<Response><Say>I didn't catch that. Please try again.</Say></Response>"""
        return PlainTextResponse(twiml, media_type="application/xml")

    if not _orchestrator:
        twiml = """<?xml version="1.0" encoding="UTF-8"?>
<Response><Say>PICARD is offline.</Say></Response>"""
        return PlainTextResponse(twiml, media_type="application/xml")

    try:
        response_text = await _orchestrator.process_command(SpeechResult.strip())
        twiml = f"""<?xml version="1.0" encoding="UTF-8"?>
<Response>
  <Say voice="Polly.Matthew">{response_text}</Say>
  <Gather input="speech" action="/voice/process" timeout="5" language="en-US">
    <Say voice="Polly.Matthew">Anything else?</Say>
  </Gather>
</Response>"""
        return PlainTextResponse(twiml, media_type="application/xml")
    except Exception as exc:
        logger.error("Voice handler error: %s", exc)
        twiml = """<?xml version="1.0" encoding="UTF-8"?>
<Response><Say>Something went wrong. Please try again.</Say></Response>"""
        return PlainTextResponse(twiml, media_type="application/xml")

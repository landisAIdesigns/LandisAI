"""Home Assistant integration — device state reads and service calls."""
from __future__ import annotations

import logging
from typing import Any

import httpx

from config import settings

logger = logging.getLogger(__name__)

_BASE = settings.home_assistant.url.rstrip("/")
_HEADERS = {
    "Authorization": f"Bearer {settings.home_assistant.token}",
    "Content-Type": "application/json",
}


async def get_state(entity_id: str) -> dict[str, Any] | None:
    """Fetch the current state of a Home Assistant entity."""
    async with httpx.AsyncClient() as client:
        resp = await client.get(f"{_BASE}/api/states/{entity_id}", headers=_HEADERS, timeout=10)
        if resp.status_code == 200:
            return resp.json()
        logger.warning("HA get_state %s → %s", entity_id, resp.status_code)
        return None


async def get_all_states() -> list[dict[str, Any]]:
    """Fetch all entity states."""
    async with httpx.AsyncClient() as client:
        resp = await client.get(f"{_BASE}/api/states", headers=_HEADERS, timeout=15)
        resp.raise_for_status()
        return resp.json()


async def call_service(domain: str, service: str, data: dict[str, Any] | None = None) -> bool:
    """Call a Home Assistant service (e.g. light.turn_on)."""
    async with httpx.AsyncClient() as client:
        resp = await client.post(
            f"{_BASE}/api/services/{domain}/{service}",
            headers=_HEADERS,
            json=data or {},
            timeout=10,
        )
        if resp.status_code in (200, 201):
            return True
        logger.error("HA service %s.%s failed: %s — %s", domain, service, resp.status_code, resp.text)
        return False


async def turn_on(entity_id: str, **kwargs: Any) -> bool:
    domain = entity_id.split(".")[0]
    return await call_service(domain, "turn_on", {"entity_id": entity_id, **kwargs})


async def turn_off(entity_id: str, **kwargs: Any) -> bool:
    domain = entity_id.split(".")[0]
    return await call_service(domain, "turn_off", {"entity_id": entity_id, **kwargs})


async def set_value(entity_id: str, value: Any) -> bool:
    domain = entity_id.split(".")[0]
    service_map = {
        "input_number": "set_value",
        "climate": "set_temperature",
        "media_player": "volume_set",
        "cover": "set_cover_position",
    }
    service = service_map.get(domain, "set_value")
    return await call_service(domain, service, {"entity_id": entity_id, "value": value})


async def fire_event(event_type: str, event_data: dict[str, Any] | None = None) -> bool:
    async with httpx.AsyncClient() as client:
        resp = await client.post(
            f"{_BASE}/api/events/{event_type}",
            headers=_HEADERS,
            json=event_data or {},
            timeout=10,
        )
        return resp.status_code == 200

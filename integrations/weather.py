"""Local weather station integration."""
from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Any

import httpx

from config import settings

logger = logging.getLogger(__name__)


@dataclass
class WeatherReading:
    timestamp: datetime
    temperature_f: float
    humidity_pct: float
    wind_speed_mph: float
    wind_direction_deg: float
    rain_in: float           # accumulated rainfall (inches)
    rain_rate_in_hr: float   # current rain rate
    pressure_inhg: float
    uv_index: float

    @property
    def is_raining(self) -> bool:
        return self.rain_rate_in_hr > 0.01

    def to_dict(self) -> dict[str, Any]:
        return {
            "timestamp": self.timestamp.isoformat(),
            "temperature_f": self.temperature_f,
            "humidity_pct": self.humidity_pct,
            "wind_speed_mph": self.wind_speed_mph,
            "wind_direction_deg": self.wind_direction_deg,
            "rain_in": self.rain_in,
            "rain_rate_in_hr": self.rain_rate_in_hr,
            "pressure_inhg": self.pressure_inhg,
            "uv_index": self.uv_index,
            "is_raining": self.is_raining,
        }

    def describe(self) -> str:
        return (
            f"{self.temperature_f:.1f}°F, humidity {self.humidity_pct:.0f}%, "
            f"wind {self.wind_speed_mph:.1f} mph, "
            f"{'raining' if self.is_raining else 'dry'}"
        )


async def get_current_weather() -> WeatherReading | None:
    """Fetch current conditions from the local weather station."""
    if not settings.weather.station_url:
        return None
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get(settings.weather.station_url, timeout=5)
            resp.raise_for_status()
            data = resp.json()
            return _parse_reading(data)
    except Exception as exc:
        logger.warning("Weather fetch failed: %s", exc)
        return None


def _parse_reading(data: dict[str, Any]) -> WeatherReading:
    return WeatherReading(
        timestamp=datetime.now(),
        temperature_f=float(data.get("tempf", data.get("temp_f", 0))),
        humidity_pct=float(data.get("humidity", 0)),
        wind_speed_mph=float(data.get("windspeedmph", 0)),
        wind_direction_deg=float(data.get("winddir", 0)),
        rain_in=float(data.get("dailyrainin", 0)),
        rain_rate_in_hr=float(data.get("rainin", 0)),
        pressure_inhg=float(data.get("baromrelin", data.get("baromin", 30.0))),
        uv_index=float(data.get("uv", 0)),
    )

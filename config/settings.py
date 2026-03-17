from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv
from pydantic import BaseModel, Field

load_dotenv()

_CONFIG_PATH = Path(os.environ.get("PICARD_CONFIG", "config/settings.yaml"))


def _load_raw() -> dict[str, Any]:
    if _CONFIG_PATH.exists():
        with open(_CONFIG_PATH) as f:
            return yaml.safe_load(f) or {}
    return {}


_RAW = _load_raw()


class NodeConfig(BaseModel):
    host: str
    port: int


class NodesConfig(BaseModel):
    picard: NodeConfig = NodeConfig(host="127.0.0.1", port=8000)
    riker: NodeConfig = NodeConfig(host="127.0.0.1", port=8001)
    worf: NodeConfig = NodeConfig(host="127.0.0.1", port=8002)


class AnthropicConfig(BaseModel):
    api_key: str = Field(default_factory=lambda: os.environ.get("ANTHROPIC_API_KEY", ""))
    model: str = "claude-opus-4-6"
    orchestrator_model: str = "claude-opus-4-6"
    agent_model: str = "claude-sonnet-4-6"


class HomeAssistantConfig(BaseModel):
    url: str = "http://homeassistant.local:8123"
    token: str = Field(default_factory=lambda: os.environ.get("HA_TOKEN", ""))


class TwilioConfig(BaseModel):
    account_sid: str = Field(default_factory=lambda: os.environ.get("TWILIO_ACCOUNT_SID", ""))
    auth_token: str = Field(default_factory=lambda: os.environ.get("TWILIO_AUTH_TOKEN", ""))
    phone_number: str = ""
    user_phone: str = ""


class GSProConfig(BaseModel):
    host: str = "127.0.0.1"
    port: int = 921
    data_dir: str = "data/gspro"


class WeatherConfig(BaseModel):
    station_url: str = ""
    api_key: str = Field(default_factory=lambda: os.environ.get("WEATHER_API_KEY", ""))


class DatabaseConfig(BaseModel):
    url: str = "sqlite:///data/picard.db"


class RedisConfig(BaseModel):
    host: str = "localhost"
    port: int = 6379


class CameraConfig(BaseModel):
    id: str
    name: str
    url: str
    zone: str


class RoomConfig(BaseModel):
    id: str
    name: str
    floor: int = 1


class HomeConfig(BaseModel):
    floor_plan: str = "config/floor_plan.json"
    rooms: list[RoomConfig] = Field(default_factory=list)


class SystemConfig(BaseModel):
    node_role: str = "picard"
    home_name: str = "My Home"
    timezone: str = "America/New_York"
    log_level: str = "INFO"


class Settings(BaseModel):
    system: SystemConfig = Field(default_factory=SystemConfig)
    nodes: NodesConfig = Field(default_factory=NodesConfig)
    anthropic: AnthropicConfig = Field(default_factory=AnthropicConfig)
    home_assistant: HomeAssistantConfig = Field(default_factory=HomeAssistantConfig)
    twilio: TwilioConfig = Field(default_factory=TwilioConfig)
    gspro: GSProConfig = Field(default_factory=GSProConfig)
    weather: WeatherConfig = Field(default_factory=WeatherConfig)
    database: DatabaseConfig = Field(default_factory=DatabaseConfig)
    redis: RedisConfig = Field(default_factory=RedisConfig)
    cameras: list[CameraConfig] = Field(default_factory=list)
    home: HomeConfig = Field(default_factory=HomeConfig)


settings = Settings.model_validate(_RAW)

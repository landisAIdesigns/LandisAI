"""Digital twin of the home — rooms, devices, and their current state."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class DeviceType(str, Enum):
    LIGHT = "light"
    SWITCH = "switch"
    PLUG = "plug"
    THERMOSTAT = "thermostat"
    LOCK = "lock"
    CAMERA = "camera"
    MEDIA_PLAYER = "media_player"
    SENSOR = "sensor"
    COVER = "cover"   # blinds, garage
    SPRINKLER = "sprinkler"
    FAN = "fan"
    ALARM = "alarm"


class DeviceZone(str, Enum):
    INTERIOR = "interior"
    EXTERIOR = "exterior"
    ENTRY = "entry"
    PERIMETER = "perimeter"


@dataclass
class Device:
    id: str
    name: str
    type: DeviceType
    room_id: str
    zone: DeviceZone = DeviceZone.INTERIOR
    ha_entity_id: str = ""          # Home Assistant entity ID
    state: Any = None               # current state (on/off, temp, etc.)
    attributes: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "type": self.type,
            "room_id": self.room_id,
            "zone": self.zone,
            "ha_entity_id": self.ha_entity_id,
            "state": self.state,
            "attributes": self.attributes,
        }


@dataclass
class Room:
    id: str
    name: str
    floor: int = 1
    devices: dict[str, Device] = field(default_factory=dict)

    def add_device(self, device: Device) -> None:
        self.devices[device.id] = device

    def get_devices_by_type(self, device_type: DeviceType) -> list[Device]:
        return [d for d in self.devices.values() if d.type == device_type]

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "floor": self.floor,
            "devices": {k: v.to_dict() for k, v in self.devices.items()},
        }


@dataclass
class Home:
    name: str
    rooms: dict[str, Room] = field(default_factory=dict)
    floor_plan_path: str = ""

    def add_room(self, room: Room) -> None:
        self.rooms[room.id] = room

    def get_room(self, room_id: str) -> Room | None:
        return self.rooms.get(room_id)

    def get_all_devices(self) -> list[Device]:
        return [d for room in self.rooms.values() for d in room.devices.values()]

    def get_devices_by_type(self, device_type: DeviceType) -> list[Device]:
        return [d for d in self.get_all_devices() if d.type == device_type]

    def find_device(self, device_id: str) -> Device | None:
        for room in self.rooms.values():
            if device_id in room.devices:
                return room.devices[device_id]
        return None

    def find_device_by_entity(self, ha_entity_id: str) -> Device | None:
        for device in self.get_all_devices():
            if device.ha_entity_id == ha_entity_id:
                return device
        return None

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "rooms": {k: v.to_dict() for k, v in self.rooms.items()},
        }

    def describe(self) -> str:
        """Return a human-readable description for use in LLM prompts."""
        lines = [f"Home: {self.name}"]
        for room in self.rooms.values():
            lines.append(f"  Room: {room.name} (floor {room.floor})")
            for device in room.devices.values():
                state_str = f" — state: {device.state}" if device.state is not None else ""
                lines.append(f"    {device.name} [{device.type.value}]{state_str}")
        return "\n".join(lines)

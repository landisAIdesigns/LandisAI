"""Device registry — builds and maintains the digital twin from config."""
from __future__ import annotations

import json
import logging
from pathlib import Path

from config import settings
from home.model import Device, DeviceType, DeviceZone, Home, Room

logger = logging.getLogger(__name__)


def build_home_from_config() -> Home:
    """Construct a Home digital twin from settings.yaml."""
    home = Home(
        name=settings.system.home_name,
        floor_plan_path=settings.home.floor_plan,
    )

    for room_cfg in settings.home.rooms:
        home.add_room(Room(id=room_cfg.id, name=room_cfg.name, floor=room_cfg.floor))

    # Load floor plan devices if the file exists
    fp_path = Path(settings.home.floor_plan)
    if fp_path.exists():
        _load_floor_plan_devices(home, fp_path)

    # Register cameras
    for cam in settings.cameras:
        room_id = cam.zone if cam.zone in home.rooms else _ensure_room(home, cam.zone)
        device = Device(
            id=cam.id,
            name=cam.name,
            type=DeviceType.CAMERA,
            room_id=room_id,
            zone=DeviceZone.EXTERIOR if cam.zone in ("exterior", "perimeter", "entry") else DeviceZone.INTERIOR,
            ha_entity_id=f"camera.{cam.id}",
        )
        room = home.get_room(room_id)
        if room:
            room.add_device(device)

    logger.info("Digital twin built: %d rooms, %d devices",
                len(home.rooms), len(home.get_all_devices()))
    return home


def _ensure_room(home: Home, room_id: str) -> str:
    if room_id not in home.rooms:
        home.add_room(Room(id=room_id, name=room_id.replace("_", " ").title()))
    return room_id


def _load_floor_plan_devices(home: Home, path: Path) -> None:
    """Load device definitions from a floor plan JSON file."""
    try:
        data = json.loads(path.read_text())
        for device_data in data.get("devices", []):
            room_id = device_data.get("room_id", "unknown")
            _ensure_room(home, room_id)
            room = home.get_room(room_id)
            if room:
                device = Device(
                    id=device_data["id"],
                    name=device_data["name"],
                    type=DeviceType(device_data.get("type", "switch")),
                    room_id=room_id,
                    zone=DeviceZone(device_data.get("zone", "interior")),
                    ha_entity_id=device_data.get("ha_entity_id", ""),
                )
                room.add_device(device)
    except Exception as exc:
        logger.warning("Could not load floor plan devices: %s", exc)

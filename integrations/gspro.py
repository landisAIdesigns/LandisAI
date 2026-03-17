"""GSPro golf simulator integration — session logging and club analytics."""
from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from config import settings

logger = logging.getLogger(__name__)


@dataclass
class ShotData:
    timestamp: datetime
    club: str
    carry_distance: float    # yards
    total_distance: float    # yards
    ball_speed: float        # mph
    launch_angle: float      # degrees
    spin_rate: float         # rpm
    side_spin: float         # rpm (+ = draw, - = fade)
    offline: float           # yards (+ = right, - = left)
    smash_factor: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "timestamp": self.timestamp.isoformat(),
            "club": self.club,
            "carry_distance": self.carry_distance,
            "total_distance": self.total_distance,
            "ball_speed": self.ball_speed,
            "launch_angle": self.launch_angle,
            "spin_rate": self.spin_rate,
            "side_spin": self.side_spin,
            "offline": self.offline,
            "smash_factor": self.smash_factor,
        }


@dataclass
class Session:
    session_id: str
    start_time: datetime
    end_time: datetime | None = None
    shots: list[ShotData] = field(default_factory=list)

    def add_shot(self, shot: ShotData) -> None:
        self.shots.append(shot)

    def club_stats(self, club: str) -> dict[str, float]:
        shots = [s for s in self.shots if s.club.lower() == club.lower()]
        if not shots:
            return {}
        carries = [s.carry_distance for s in shots]
        return {
            "count": len(shots),
            "avg_carry": sum(carries) / len(carries),
            "max_carry": max(carries),
            "min_carry": min(carries),
            "avg_ball_speed": sum(s.ball_speed for s in shots) / len(shots),
            "avg_launch_angle": sum(s.launch_angle for s in shots) / len(shots),
            "avg_offline": sum(s.offline for s in shots) / len(shots),
        }

    def all_club_stats(self) -> dict[str, dict[str, float]]:
        clubs = {s.club for s in self.shots}
        return {club: self.club_stats(club) for club in clubs}

    def to_dict(self) -> dict[str, Any]:
        return {
            "session_id": self.session_id,
            "start_time": self.start_time.isoformat(),
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "shots": [s.to_dict() for s in self.shots],
        }


class GSProClient:
    """Connects to GSPro's local API to receive shot data in real-time."""

    def __init__(self) -> None:
        self.host = settings.gspro.host
        self.port = settings.gspro.port
        self.data_dir = Path(settings.gspro.data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self._current_session: Session | None = None
        self._reader: asyncio.StreamReader | None = None
        self._writer: asyncio.StreamWriter | None = None

    async def connect(self) -> bool:
        try:
            self._reader, self._writer = await asyncio.open_connection(self.host, self.port)
            logger.info("Connected to GSPro at %s:%s", self.host, self.port)
            return True
        except OSError as exc:
            logger.error("GSPro connection failed: %s", exc)
            return False

    async def disconnect(self) -> None:
        if self._writer:
            self._writer.close()
            await self._writer.wait_closed()

    def start_session(self) -> Session:
        session_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        self._current_session = Session(session_id=session_id, start_time=datetime.now())
        logger.info("GSPro session started: %s", session_id)
        return self._current_session

    def end_session(self) -> Session | None:
        if self._current_session:
            self._current_session.end_time = datetime.now()
            self._save_session(self._current_session)
            session = self._current_session
            self._current_session = None
            return session
        return None

    def _save_session(self, session: Session) -> None:
        path = self.data_dir / f"session_{session.session_id}.json"
        path.write_text(json.dumps(session.to_dict(), indent=2))
        logger.info("Session saved: %s", path)

    def load_all_sessions(self) -> list[Session]:
        sessions = []
        for path in sorted(self.data_dir.glob("session_*.json")):
            try:
                data = json.loads(path.read_text())
                session = Session(
                    session_id=data["session_id"],
                    start_time=datetime.fromisoformat(data["start_time"]),
                    end_time=datetime.fromisoformat(data["end_time"]) if data.get("end_time") else None,
                )
                for shot_data in data.get("shots", []):
                    session.add_shot(ShotData(
                        timestamp=datetime.fromisoformat(shot_data["timestamp"]),
                        club=shot_data["club"],
                        carry_distance=shot_data["carry_distance"],
                        total_distance=shot_data["total_distance"],
                        ball_speed=shot_data["ball_speed"],
                        launch_angle=shot_data["launch_angle"],
                        spin_rate=shot_data["spin_rate"],
                        side_spin=shot_data["side_spin"],
                        offline=shot_data["offline"],
                        smash_factor=shot_data.get("smash_factor", 0.0),
                    ))
                sessions.append(session)
            except Exception as exc:
                logger.warning("Failed to load session %s: %s", path, exc)
        return sessions

    def club_career_stats(self, club: str) -> dict[str, Any]:
        """Aggregate career stats for a specific club across all sessions."""
        all_shots = []
        for session in self.load_all_sessions():
            all_shots.extend(s for s in session.shots if s.club.lower() == club.lower())
        if not all_shots:
            return {"club": club, "total_shots": 0}
        carries = [s.carry_distance for s in all_shots]
        return {
            "club": club,
            "total_shots": len(all_shots),
            "avg_carry": round(sum(carries) / len(carries), 1),
            "max_carry": max(carries),
            "min_carry": min(carries),
            "avg_ball_speed": round(sum(s.ball_speed for s in all_shots) / len(all_shots), 1),
            "avg_launch_angle": round(sum(s.launch_angle for s in all_shots) / len(all_shots), 1),
            "avg_spin_rate": round(sum(s.spin_rate for s in all_shots) / len(all_shots), 0),
        }

    async def listen_for_shots(self, callback: Any) -> None:
        """Listen for incoming shot data from GSPro and invoke callback."""
        if not self._reader:
            logger.error("Not connected to GSPro")
            return
        while True:
            try:
                line = await self._reader.readline()
                if not line:
                    break
                payload = json.loads(line.decode())
                shot = self._parse_shot(payload)
                if shot:
                    if self._current_session:
                        self._current_session.add_shot(shot)
                    await callback(shot)
            except (json.JSONDecodeError, KeyError) as exc:
                logger.warning("GSPro parse error: %s", exc)
            except asyncio.CancelledError:
                break

    def _parse_shot(self, payload: dict[str, Any]) -> ShotData | None:
        try:
            ball = payload.get("BallData", {})
            club = payload.get("ClubData", {})
            return ShotData(
                timestamp=datetime.now(),
                club=payload.get("Club", "unknown"),
                carry_distance=ball.get("CarryDistance", 0.0),
                total_distance=ball.get("TotalDistance", 0.0),
                ball_speed=ball.get("Speed", 0.0),
                launch_angle=ball.get("LaunchAngle", 0.0),
                spin_rate=ball.get("BackSpin", 0.0),
                side_spin=ball.get("SideSpin", 0.0),
                offline=ball.get("Offline", 0.0),
                smash_factor=club.get("SmashFactor", 0.0),
            )
        except Exception as exc:
            logger.warning("Shot parse error: %s", exc)
            return None

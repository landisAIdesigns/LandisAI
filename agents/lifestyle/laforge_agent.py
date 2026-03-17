"""La Forge — GSPro golf simulator analytics agent."""
from __future__ import annotations

import logging
from typing import Any

from core.base_agent import AgentResult, BaseAgent, Task
from integrations.gspro import GSProClient

logger = logging.getLogger("picard.laforge")


class LaForgeAgent(BaseAgent):
    name = "laforge"
    description = "GSPro golf simulator session management and analytics"

    def __init__(self) -> None:
        super().__init__()
        self._gspro = GSProClient()

    async def handle(self, task: Task) -> AgentResult:
        logger.info("La Forge task: %s", task.intent)
        intent = task.intent.lower()
        ctx = task.context

        if "carry" in intent or "distance" in intent or "yards" in intent:
            return self._club_distance_query(intent, ctx)
        if "session" in intent and ("start" in intent or "begin" in intent):
            return self._start_session()
        if "session" in intent and ("end" in intent or "stop" in intent or "finish" in intent):
            return self._end_session()
        if "stats" in intent or "analytics" in intent or "performance" in intent:
            return self._performance_summary(ctx)
        if "dispersion" in intent or "spread" in intent or "accuracy" in intent:
            return self._dispersion_analysis(ctx)
        if "trend" in intent or "improvement" in intent or "progress" in intent:
            return self._trends(ctx)

        # Let Claude analyze the golf query
        all_stats = self._get_all_career_stats()
        response = self._chat(
            system=f"""You are La Forge, the golf analytics agent for PICARD home OS.
You have access to the user's complete shot history from GSPro.
Career stats by club: {all_stats}
Answer golf performance questions precisely with numbers.""",
            messages=[{"role": "user", "content": f"Question: {task.intent}"}],
        )
        return AgentResult(True, message=response)

    def _club_distance_query(self, intent: str, ctx: dict[str, Any]) -> AgentResult:
        # Extract club name from intent
        club = ctx.get("club")
        if not club:
            club = self._extract_club(intent)

        if not club:
            return AgentResult(False, message="Which club? (e.g., 7-iron, driver, 9-iron)")

        stats = self._gspro.club_career_stats(club)
        if stats.get("total_shots", 0) == 0:
            return AgentResult(False, message=f"No shot data found for {club}.")

        return AgentResult(
            True,
            data=stats,
            message=(
                f"{club.title()} carry: avg {stats['avg_carry']:.0f} yds "
                f"(max {stats['max_carry']:.0f}, min {stats['min_carry']:.0f}) "
                f"over {stats['total_shots']} shots."
            ),
        )

    def _start_session(self) -> AgentResult:
        session = self._gspro.start_session()
        return AgentResult(True, message=f"Golf session started: {session.session_id}")

    def _end_session(self) -> AgentResult:
        session = self._gspro.end_session()
        if not session:
            return AgentResult(False, message="No active session to end.")
        stats = session.all_club_stats()
        total_shots = len(session.shots)
        summary = f"Session ended. {total_shots} shots recorded."
        if stats:
            top_clubs = list(stats.keys())[:3]
            summary += " Clubs: " + ", ".join(top_clubs) + "."
        return AgentResult(True, data=stats, message=summary)

    def _performance_summary(self, ctx: dict[str, Any]) -> AgentResult:
        sessions = self._gspro.load_all_sessions()
        if not sessions:
            return AgentResult(False, message="No session data available.")
        total_shots = sum(len(s.shots) for s in sessions)
        clubs_hit = {shot.club for s in sessions for shot in s.shots}
        return AgentResult(
            True,
            data={"total_sessions": len(sessions), "total_shots": total_shots, "clubs": list(clubs_hit)},
            message=f"{len(sessions)} sessions, {total_shots} total shots, {len(clubs_hit)} clubs tracked.",
        )

    def _dispersion_analysis(self, ctx: dict[str, Any]) -> AgentResult:
        club = ctx.get("club", "")
        sessions = self._gspro.load_all_sessions()
        shots = []
        for s in sessions:
            for shot in s.shots:
                if not club or shot.club.lower() == club.lower():
                    shots.append(shot)

        if not shots:
            return AgentResult(False, message=f"No data{' for ' + club if club else ''}.")

        offlines = [s.offline for s in shots]
        avg_offline = sum(offlines) / len(offlines)
        spread = max(offlines) - min(offlines)

        return AgentResult(
            True,
            data={"avg_offline_yds": round(avg_offline, 1), "dispersion_spread_yds": round(spread, 1), "shots": len(shots)},
            message=(
                f"Dispersion{' (' + club + ')' if club else ''}: "
                f"avg {avg_offline:+.1f} yds offline, "
                f"{spread:.0f} yd spread over {len(shots)} shots."
            ),
        )

    def _trends(self, ctx: dict[str, Any]) -> AgentResult:
        sessions = self._gspro.load_all_sessions()
        if len(sessions) < 2:
            return AgentResult(False, message="Need at least 2 sessions to show trends.")

        # Compare last 3 sessions vs earlier
        recent = sessions[-3:]
        earlier = sessions[:-3] if len(sessions) > 3 else sessions[:1]

        recent_avg = self._avg_carry_all(recent)
        earlier_avg = self._avg_carry_all(earlier)
        delta = recent_avg - earlier_avg if earlier_avg else 0

        trend = "improving" if delta > 2 else ("declining" if delta < -2 else "stable")
        return AgentResult(
            True,
            message=f"Performance trend: {trend}. Recent avg carry: {recent_avg:.0f} yds "
                    f"(vs {earlier_avg:.0f} yds earlier, {delta:+.0f} yds).",
        )

    def _avg_carry_all(self, sessions) -> float:
        all_carries = [s.carry_distance for sess in sessions for s in sess.shots]
        return sum(all_carries) / len(all_carries) if all_carries else 0.0

    def _get_all_career_stats(self) -> dict[str, Any]:
        sessions = self._gspro.load_all_sessions()
        clubs = {shot.club for s in sessions for shot in s.shots}
        return {club: self._gspro.club_career_stats(club) for club in clubs}

    def _extract_club(self, text: str) -> str:
        clubs = [
            "driver", "3-wood", "5-wood", "3-hybrid", "4-hybrid",
            "3-iron", "4-iron", "5-iron", "6-iron", "7-iron", "8-iron", "9-iron",
            "pitching wedge", "gap wedge", "sand wedge", "lob wedge",
            "pw", "gw", "sw", "lw",
        ]
        for club in clubs:
            if club in text.lower():
                return club
        return ""

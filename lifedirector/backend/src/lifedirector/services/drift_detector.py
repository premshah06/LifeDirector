"""
DriftDetector — detects model quality degradation over time.

Algorithm:
  After each quality score is saved, compare the current ISO week's average
  composite score against the rolling 4-week average.
  If it drops > DRIFT_THRESHOLD (10%), emit a `drift.alert` SSE event
  and log a structured warning.

This is intentionally lightweight — no external MLflow/W&B needed.
Results can be viewed via GET /mlops/drift.
"""
from __future__ import annotations

from dataclasses import dataclass

import structlog
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from lifedirector.models.narrative_quality_score import NarrativeQualityScore
from lifedirector.services.sse import sse_manager

log = structlog.get_logger()

DRIFT_THRESHOLD = 0.10  # 10% drop triggers alert


@dataclass
class DriftReport:
    model_version: str
    current_week: str
    current_avg: float | None
    rolling_avg: float | None
    drift_detected: bool
    pct_change: float | None
    weeks_analysed: list[dict]


class DriftDetector:

    async def check(self, db: AsyncSession, model_version: str) -> DriftReport:
        """
        Compute weekly composite averages for the last 5 weeks.
        If current week avg drops > 10% from rolling 4-week avg, emit alert.
        """
        rows = await self._weekly_averages(db, model_version, n_weeks=5)

        if not rows:
            return DriftReport(
                model_version=model_version,
                current_week="",
                current_avg=None,
                rolling_avg=None,
                drift_detected=False,
                pct_change=None,
                weeks_analysed=[],
            )

        weeks_analysed = [{"week": r["week"], "avg": r["avg"], "count": r["count"]} for r in rows]
        current = rows[0]  # most recent week (ordered DESC)
        baseline_weeks = rows[1:]  # previous 4 weeks

        rolling_avg: float | None = None
        pct_change: float | None = None
        drift_detected = False

        if baseline_weeks:
            rolling_avg = round(
                sum(r["avg"] for r in baseline_weeks) / len(baseline_weeks), 2
            )
            if rolling_avg > 0:
                pct_change = round((current["avg"] - rolling_avg) / rolling_avg, 4)
                drift_detected = pct_change < -DRIFT_THRESHOLD

        report = DriftReport(
            model_version=model_version,
            current_week=current["week"],
            current_avg=round(current["avg"], 2),
            rolling_avg=rolling_avg,
            drift_detected=drift_detected,
            pct_change=pct_change,
            weeks_analysed=weeks_analysed,
        )

        if drift_detected:
            log.warning(
                "model_drift_detected",
                model=model_version,
                current_week=current["week"],
                current_avg=report.current_avg,
                rolling_avg=rolling_avg,
                pct_change=pct_change,
            )
            # Broadcast to all connected clients (user_id=0 = broadcast)
            await sse_manager.emit(
                user_id=0,
                event="drift.alert",
                data={
                    "model_version": model_version,
                    "current_week": current["week"],
                    "current_avg": report.current_avg,
                    "rolling_avg": rolling_avg,
                    "pct_change": pct_change,
                    "message": (
                        f"Model quality dropped {abs(pct_change * 100):.1f}% "
                        f"this week vs rolling average"
                    ),
                },
            )

        return report

    async def get_report(self, db: AsyncSession, model_version: str) -> DriftReport:
        """On-demand report without triggering alerts — used by the API endpoint."""
        rows = await self._weekly_averages(db, model_version, n_weeks=8)
        weeks_analysed = [{"week": r["week"], "avg": r["avg"], "count": r["count"]} for r in rows]

        current = rows[0] if rows else None
        baseline_weeks = rows[1:5] if len(rows) > 1 else []

        rolling_avg = None
        pct_change = None
        drift_detected = False

        if current and baseline_weeks:
            rolling_avg = round(
                sum(r["avg"] for r in baseline_weeks) / len(baseline_weeks), 2
            )
            if rolling_avg > 0:
                pct_change = round((current["avg"] - rolling_avg) / rolling_avg, 4)
                drift_detected = pct_change < -DRIFT_THRESHOLD

        return DriftReport(
            model_version=model_version,
            current_week=current["week"] if current else "",
            current_avg=round(current["avg"], 2) if current else None,
            rolling_avg=rolling_avg,
            drift_detected=drift_detected,
            pct_change=pct_change,
            weeks_analysed=weeks_analysed,
        )

    async def _weekly_averages(
        self, db: AsyncSession, model_version: str, n_weeks: int
    ) -> list[dict]:
        """Return avg composite score per ISO week, newest first."""
        result = await db.execute(
            select(
                NarrativeQualityScore.iso_week,
                func.avg(
                    (NarrativeQualityScore.coherence
                     + NarrativeQualityScore.vividness
                     + NarrativeQualityScore.emotional_resonance) / 3.0
                ).label("avg"),
                func.count().label("count"),
            )
            .where(NarrativeQualityScore.model_version == model_version)
            .group_by(NarrativeQualityScore.iso_week)
            .order_by(NarrativeQualityScore.iso_week.desc())
            .limit(n_weeks)
        )
        return [{"week": r.iso_week, "avg": float(r.avg), "count": r.count} for r in result]

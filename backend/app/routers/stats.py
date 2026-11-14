"""统计看板接口：所有图表统一支持时间区间。"""

from __future__ import annotations

from datetime import date, timedelta

from fastapi import APIRouter, HTTPException, Query

from ..repositories import detections as detection_repo
from ..schemas import (
    BucketPoint,
    ConfidenceBin,
    DailyPoint,
    ModelStat,
    RangeStats,
    StatsSummary,
)

router = APIRouter(prefix="/api/stats", tags=["stats"])


def _resolve_range(
    days: int | None, start: str | None, end: str | None
) -> tuple[str, str]:
    """统一解析时间区间：优先自定义，其次最近 days 天（含今天）。"""
    if start:
        start_date = date.fromisoformat(start)
        end_date = date.fromisoformat(end) if end else date.today()
    else:
        end_date = date.today()
        start_date = end_date - timedelta(days=(days or 14) - 1)
    if end_date < start_date:
        raise HTTPException(status_code=400, detail="结束日期不能早于开始日期")
    if (end_date - start_date).days > 365:
        raise HTTPException(status_code=400, detail="时间跨度最大 365 天")
    return start_date.isoformat(), end_date.isoformat()


@router.get("/summary", response_model=StatsSummary)
def summary() -> StatsSummary:
    row = detection_repo.summary()
    return StatsSummary(
        total_detections=row["total"],
        total_bicycles=row["bicycles"],
        image_count=row["images"] or 0,
        video_count=row["videos"] or 0,
        avg_confidence=round(row["avg_conf"], 4),
        best_confidence=round(row["best_conf"], 4),
        avg_elapsed_ms=round(row["avg_ms"], 1),
        today_count=row["today"] or 0,
    )


@router.get("/daily", response_model=list[DailyPoint])
def daily(
    days: int = Query(14, ge=1, le=365),
    start: str | None = Query(None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
    end: str | None = Query(None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
) -> list[DailyPoint]:
    start_iso, end_iso = _resolve_range(days, start, end)
    rows = detection_repo.daily(start_iso, end_iso)
    by_day = {row["day"]: row for row in rows}

    start_date = date.fromisoformat(start_iso)
    end_date = date.fromisoformat(end_iso)
    result = []
    for offset in range((end_date - start_date).days + 1):
        day = (start_date + timedelta(days=offset)).isoformat()
        row = by_day.get(day)
        result.append(
            DailyPoint(
                date=day,
                count=row["count"] if row else 0,
                bicycles=row["bicycles"] if row else 0,
            )
        )
    return result


@router.get("/range", response_model=RangeStats)
def range_summary(
    days: int = Query(14, ge=1, le=365),
    start: str | None = Query(None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
    end: str | None = Query(None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
) -> RangeStats:
    start_iso, end_iso = _resolve_range(days, start, end)
    row = detection_repo.range_stats(start_iso, end_iso)
    return RangeStats(
        start=start_iso,
        end=end_iso,
        detections=row["total"],
        bicycles=row["bicycles"],
        images=row["images"] or 0,
        videos=row["videos"] or 0,
        avg_confidence=round(row["avg_conf"], 4),
        avg_elapsed_ms=round(row["avg_ms"], 1),
    )


@router.get("/confidence", response_model=list[ConfidenceBin])
def confidence(
    days: int = Query(14, ge=1, le=365),
    start: str | None = Query(None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
    end: str | None = Query(None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
) -> list[ConfidenceBin]:
    start_iso, end_iso = _resolve_range(days, start, end)
    bins = [0] * 10
    for box in detection_repo.all_boxes(start_iso, end_iso):
        value = float(box.get("confidence", 0))
        index = min(9, max(0, int((value - 0.25) / 0.075)))
        bins[index] += 1
    return [
        ConfidenceBin(
            range=f"{0.25 + i * 0.075:.2f}-{0.25 + (i + 1) * 0.075:.2f}", count=count
        )
        for i, count in enumerate(bins)
    ]


@router.get("/per-image", response_model=list[BucketPoint])
def per_image(
    days: int = Query(14, ge=1, le=365),
    start: str | None = Query(None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
    end: str | None = Query(None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
) -> list[BucketPoint]:
    start_iso, end_iso = _resolve_range(days, start, end)
    buckets = {"0": 0, "1": 0, "2": 0, "3-5": 0, "6+": 0}
    for n in detection_repo.image_counts(start_iso, end_iso):
        if n == 0:
            buckets["0"] += 1
        elif n == 1:
            buckets["1"] += 1
        elif n == 2:
            buckets["2"] += 1
        elif n <= 5:
            buckets["3-5"] += 1
        else:
            buckets["6+"] += 1
    return [BucketPoint(bucket=key, count=value) for key, value in buckets.items()]


@router.get("/models", response_model=list[ModelStat])
def by_model(
    days: int = Query(14, ge=1, le=365),
    start: str | None = Query(None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
    end: str | None = Query(None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
) -> list[ModelStat]:
    start_iso, end_iso = _resolve_range(days, start, end)
    return [
        ModelStat(
            model=row["model_name"],
            count=row["count"],
            avg_bicycles=round(row["avg_bicycles"], 2),
            avg_conf=round(row["avg_conf"], 4),
            avg_ms=round(row["avg_ms"], 1),
        )
        for row in detection_repo.by_model(start_iso, end_iso)
    ]

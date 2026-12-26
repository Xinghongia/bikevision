"""统计看板接口：所有图表统一支持时间区间。"""

from __future__ import annotations

from datetime import date, timedelta

from fastapi import APIRouter, HTTPException, Query

from ..core.config import DATA_DIR
from ..repositories import detections as detection_repo
from ..schemas import (
    BucketPoint,
    ConfidenceBin,
    DailyPoint,
    HeatmapCell,
    HeatmapResponse,
    ModelStat,
    RangeStats,
    StatsSummary,
)
from ..services.visualize import image_dimensions

router = APIRouter(prefix="/api/stats", tags=["stats"])

_DIMS_CACHE: dict[str, tuple[int, int] | None] = {}


def _resolve_range(
    days: int | None,
    start: str | None,
    end: str | None,
    include_all: bool = False,
) -> tuple[str, str]:
    """统一解析时间区间：优先「全部」，其次自定义，最后最近 days 天（含今天）。"""
    if include_all:
        first, _ = detection_repo.date_bounds()
        end_date = date.today()
        start_date = date.fromisoformat(first) if first else end_date
        return start_date.isoformat(), end_date.isoformat()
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
    all: bool = Query(False, description="统计全部历史记录"),
) -> list[DailyPoint]:
    start_iso, end_iso = _resolve_range(days, start, end, all)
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
    all: bool = Query(False, description="统计全部历史记录"),
) -> RangeStats:
    start_iso, end_iso = _resolve_range(days, start, end, all)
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
    all: bool = Query(False, description="统计全部历史记录"),
) -> list[ConfidenceBin]:
    start_iso, end_iso = _resolve_range(days, start, end, all)
    bins = [0] * 10
    for box in detection_repo.all_boxes(start_iso, end_iso):
        value = float(box.get("confidence", 0))
        index = min(9, max(0, int(value * 10)))
        bins[index] += 1
    return [
        ConfidenceBin(range=f"{i * 0.1:.1f}-{(i + 1) * 0.1:.1f}", count=count)
        for i, count in enumerate(bins)
    ]


@router.get("/per-image", response_model=list[BucketPoint])
def per_image(
    days: int = Query(14, ge=1, le=365),
    start: str | None = Query(None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
    end: str | None = Query(None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
    all: bool = Query(False, description="统计全部历史记录"),
) -> list[BucketPoint]:
    start_iso, end_iso = _resolve_range(days, start, end, all)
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
    all: bool = Query(False, description="统计全部历史记录"),
) -> list[ModelStat]:
    start_iso, end_iso = _resolve_range(days, start, end, all)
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


def _record_dims(record_id: str, source_path: str) -> tuple[int, int] | None:
    if record_id in _DIMS_CACHE:
        return _DIMS_CACHE[record_id]
    path = (DATA_DIR / source_path).resolve()
    dims = None
    if path.is_file() and path.is_relative_to(DATA_DIR.resolve()):
        dims = image_dimensions(path)
    _DIMS_CACHE[record_id] = dims
    return dims


@router.get("/heatmap", response_model=HeatmapResponse)
def heatmap(
    days: int = Query(14, ge=1, le=365),
    start: str | None = Query(None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
    end: str | None = Query(None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
    all: bool = Query(False, description="统计全部历史记录"),
    cols: int = Query(12, ge=4, le=24),
    rows: int = Query(8, ge=4, le=16),
) -> HeatmapResponse:
    """图片记录里检测框中心点的归一化位置分布（有修正用修正框），按网格聚合。"""
    start_iso, end_iso = _resolve_range(days, start, end, all)
    records = detection_repo.records_for_stats(
        start_iso=start_iso, end_iso=end_iso, media_type="image"
    )
    grid = [[0] * cols for _ in range(rows)]
    total_boxes = 0
    used_images = 0
    for record in records:
        if not record["boxes"]:
            continue
        dims = _record_dims(record["id"], record["source_path"])
        if not dims:
            continue
        width, height = dims
        if width <= 0 or height <= 0:
            continue
        used_images += 1
        for box in record["boxes"]:
            x1, y1, x2, y2 = box["bbox"][:4]
            cx = min(1.0, max(0.0, ((x1 + x2) / 2.0) / width))
            cy = min(1.0, max(0.0, ((y1 + y2) / 2.0) / height))
            col = min(cols - 1, int(cx * cols))
            row = min(rows - 1, int(cy * rows))
            grid[row][col] += 1
            total_boxes += 1
    cells = [
        HeatmapCell(x=col, y=row, value=grid[row][col])
        for row in range(rows)
        for col in range(cols)
    ]
    return HeatmapResponse(
        cols=cols, rows=rows, cells=cells, total_boxes=total_boxes, image_count=used_images
    )

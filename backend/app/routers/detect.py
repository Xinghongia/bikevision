"""图片 / 批量 / 视频 / 摄像头实时检测接口。"""

from __future__ import annotations

import time

from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile

from ..repositories import jobs as job_repo
from ..schemas import (
    BatchItem,
    BatchResponse,
    DetectionResponse,
    FrameResponse,
    JobResponse,
)
from ..services.detection_service import (
    detect_batch_images,
    detect_frame as run_frame_detection,
    detect_single_image,
    start_video_job,
)

router = APIRouter(prefix="/api/detect", tags=["detect"])


def _job_payload(row: dict) -> JobResponse:
    return JobResponse(
        id=row["id"],
        status=row["status"],
        progress=row["progress"],
        total_frames=row["total_frames"],
        processed_frames=row["processed_frames"] or 0,
        error=row["error"],
        result_url=row.get("result_url"),
        detection_id=row["detection_id"],
        original_name=row.get("original_name"),
        tracking=bool(row.get("tracking")),
        crossings=row.get("crossings"),
        unique_tracks=row.get("unique_tracks"),
        created_at=row["created_at"],
    )


@router.post("/image", response_model=DetectionResponse)
async def detect_image(
    file: UploadFile = File(...),
    conf: float | None = Form(None, ge=0.01, le=0.95),
    classes: str | None = Form(None, description="逗号分隔的目标类别，默认 bicycle"),
) -> DetectionResponse:
    record = await detect_single_image(file, conf=conf, classes_raw=classes)
    return DetectionResponse(**record)


@router.post("/batch", response_model=BatchResponse)
async def detect_batch(
    files: list[UploadFile] = File(...),
    conf: float | None = Form(None, ge=0.01, le=0.95),
    classes: str | None = Form(None),
) -> BatchResponse:
    started = time.perf_counter()
    records = await detect_batch_images(files, conf=conf, classes_raw=classes)
    return BatchResponse(
        total=len(records),
        total_bicycles=sum(item["detection_count"] for item in records),
        elapsed_ms=int((time.perf_counter() - started) * 1000),
        items=[BatchItem(**item) for item in records],
    )


@router.post("/video", response_model=JobResponse)
async def detect_video(
    file: UploadFile = File(...),
    conf: float | None = Form(None, ge=0.01, le=0.95),
    classes: str | None = Form(None),
    track: bool = Form(False, description="是否开启多目标跟踪与越线计数"),
    line_y: float = Form(0.5, ge=0.05, le=0.95, description="计数线纵向位置（0-1）"),
) -> JobResponse:
    job = await start_video_job(
        file, conf=conf, classes_raw=classes, track=track, line_y=line_y
    )
    return JobResponse(
        id=job["id"],
        status="queued",
        progress=0.0,
        processed_frames=0,
        tracking=track,
        created_at=job["created_at"],
    )


@router.post("/frame", response_model=FrameResponse)
async def detect_frame(
    file: UploadFile = File(...),
    conf: float | None = Form(None, ge=0.01, le=0.95),
    classes: str | None = Form(None),
) -> FrameResponse:
    """摄像头实时检测：只推理，不落盘、不写历史。"""
    result = await run_frame_detection(file, conf=conf, classes_raw=classes)
    return FrameResponse(**result)


@router.get("/jobs", response_model=list[JobResponse])
async def list_jobs(limit: int = Query(10, ge=1, le=50)) -> list[JobResponse]:
    """最近的视频任务，刷新页面后可据此恢复进度或回看结果。"""
    return [_job_payload(row) for row in job_repo.recent_detailed(limit)]


@router.get("/jobs/{job_id}", response_model=JobResponse)
async def get_job(job_id: str) -> JobResponse:
    row = job_repo.get(job_id)
    if row is None:
        raise HTTPException(status_code=404, detail="任务不存在")
    return _job_payload(row)


@router.post("/jobs/{job_id}/cancel", response_model=JobResponse)
async def cancel_job(job_id: str) -> JobResponse:
    row = job_repo.get(job_id)
    if row is None:
        raise HTTPException(status_code=404, detail="任务不存在")
    if not job_repo.cancel(job_id):
        raise HTTPException(status_code=409, detail="任务已结束，无法取消")
    return _job_payload(job_repo.get(job_id) or row)

"""图片 / 视频 / 批量检测接口。"""

from __future__ import annotations

import time

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from ..repositories import jobs as job_repo
from ..schemas import (
    BatchItem,
    BatchResponse,
    DetectionResponse,
    JobResponse,
)
from ..services.detection_service import (
    detect_batch_images,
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
        created_at=row["created_at"],
    )


@router.post("/image", response_model=DetectionResponse)
async def detect_image(
    file: UploadFile = File(...),
    conf: float | None = Form(None, ge=0.01, le=0.95),
) -> DetectionResponse:
    record = await detect_single_image(file, conf=conf)
    return DetectionResponse(**record)


@router.post("/batch", response_model=BatchResponse)
async def detect_batch(
    files: list[UploadFile] = File(...),
    conf: float | None = Form(None, ge=0.01, le=0.95),
) -> BatchResponse:
    started = time.perf_counter()
    records = await detect_batch_images(files, conf=conf)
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
) -> JobResponse:
    job = await start_video_job(file, conf=conf)
    return JobResponse(id=job["id"], status="queued", progress=0.0, processed_frames=0, created_at=job["created_at"])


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

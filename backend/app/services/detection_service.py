"""检测业务逻辑：图片、批量图片、视频任务。"""

from __future__ import annotations

import time
import uuid
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np
from fastapi import HTTPException, UploadFile

from ..core.config import RESULT_DIR, UPLOAD_DIR, settings
from ..repositories import detections as detection_repo
from ..repositories import jobs as job_repo
from .detector import Detector, get_detector
from .visualize import draw_detections, imwrite_unicode
from .video_jobs import submit_video_job

IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
VIDEO_SUFFIXES = {".mp4", ".avi", ".mov", ".mkv", ".webm"}


def summarize(detections: list[dict]) -> tuple[int, float, float]:
    confs = [float(d["confidence"]) for d in detections]
    if not confs:
        return 0, 0.0, 0.0
    return len(confs), sum(confs) / len(confs), max(confs)


async def save_upload(file: UploadFile, dest: Path, max_mb: int) -> int:
    """分块落盘，超限立即删除并返回 413。"""
    limit = max_mb * 1024 * 1024
    size = 0
    dest.parent.mkdir(parents=True, exist_ok=True)
    with open(dest, "wb") as out:
        while True:
            chunk = await file.read(1024 * 1024)
            if not chunk:
                break
            size += len(chunk)
            if size > limit:
                out.close()
                dest.unlink(missing_ok=True)
                raise HTTPException(status_code=413, detail=f"文件超过 {max_mb}MB 限制")
            out.write(chunk)
    if size == 0:
        dest.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail="上传文件为空")
    return size


def read_image(path: Path) -> np.ndarray:
    data = path.read_bytes()
    image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise HTTPException(status_code=400, detail="图片解码失败，文件可能已损坏")
    return image


def run_image_detection(
    image: np.ndarray,
    *,
    record_id: str,
    original_name: str,
    source_path: Path,
    conf: float | None = None,
) -> dict:
    detector = get_detector()
    started = time.perf_counter()
    detections = detector.detect([image], conf=conf)[0]
    elapsed_ms = int((time.perf_counter() - started) * 1000)

    result_path = RESULT_DIR / f"{record_id}.jpg"
    imwrite_unicode(result_path, draw_detections(image, detections))

    count, avg_conf, max_conf = summarize(detections)
    record = detection_repo.insert(
        record_id=record_id,
        media_type="image",
        original_name=original_name,
        source_path=f"uploads/{source_path.name}",
        result_path=f"results/{result_path.name}",
        model_name=detector.model_name,
        detection_count=count,
        avg_conf=avg_conf,
        max_conf=max_conf,
        elapsed_ms=elapsed_ms,
        boxes=detections,
    )
    record["image_url"] = record["result_url"]
    return record


async def detect_single_image(file: UploadFile, conf: float | None = None) -> dict:
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in IMAGE_SUFFIXES:
        raise HTTPException(status_code=400, detail="仅支持 jpg/png/bmp/webp 图片")

    record_id = uuid.uuid4().hex
    source_path = UPLOAD_DIR / f"{record_id}{suffix}"
    await save_upload(file, source_path, settings.max_image_mb)
    try:
        image = read_image(source_path)
    except HTTPException:
        source_path.unlink(missing_ok=True)
        raise
    return run_image_detection(
        image,
        record_id=record_id,
        original_name=file.filename or source_path.name,
        source_path=source_path,
        conf=conf,
    )


async def detect_batch_images(files: list[UploadFile], conf: float | None = None) -> list[dict]:
    if not files:
        raise HTTPException(status_code=400, detail="没有收到图片")
    if len(files) > settings.max_batch_images:
        raise HTTPException(
            status_code=400, detail=f"一次最多 {settings.max_batch_images} 张图片"
        )

    prepared: list[tuple[str, str, Path, np.ndarray]] = []
    for file in files:
        suffix = Path(file.filename or "").suffix.lower()
        if suffix not in IMAGE_SUFFIXES:
            raise HTTPException(
                status_code=400, detail=f"{file.filename} 不是支持的图片格式"
            )
        record_id = uuid.uuid4().hex
        source_path = UPLOAD_DIR / f"{record_id}{suffix}"
        await save_upload(file, source_path, settings.max_image_mb)
        image = read_image(source_path)
        prepared.append((record_id, file.filename or source_path.name, source_path, image))

    detector = get_detector()
    started = time.perf_counter()
    all_detections = detector.detect([item[3] for item in prepared], conf=conf)
    total_ms = int((time.perf_counter() - started) * 1000)

    results: list[dict] = []
    for (record_id, name, source_path, image), detections in zip(prepared, all_detections):
        result_path = RESULT_DIR / f"{record_id}.jpg"
        imwrite_unicode(result_path, draw_detections(image, detections))
        count, avg_conf, max_conf = summarize(detections)
        record = detection_repo.insert(
            record_id=record_id,
            media_type="image",
            original_name=name,
            source_path=f"uploads/{source_path.name}",
            result_path=f"results/{result_path.name}",
            model_name=detector.model_name,
            detection_count=count,
            avg_conf=avg_conf,
            max_conf=max_conf,
            elapsed_ms=max(1, total_ms // len(prepared)),
            boxes=detections,
        )
        record["image_url"] = record["result_url"]
        results.append(record)
    return results


async def start_video_job(file: UploadFile, conf: float | None = None) -> dict:
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in VIDEO_SUFFIXES:
        raise HTTPException(status_code=400, detail="仅支持 mp4/avi/mov/mkv/webm 视频")

    job_id = uuid.uuid4().hex
    input_path = UPLOAD_DIR / f"{job_id}{suffix}"
    await save_upload(file, input_path, settings.max_video_mb)

    job = job_repo.create(job_id)
    submit_video_job(
        job_id,
        input_path,
        get_detector(),
        file.filename or input_path.name,
        conf=conf,
    )
    return job

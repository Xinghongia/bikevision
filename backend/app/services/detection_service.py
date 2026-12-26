"""检测业务逻辑：图片、批量图片、视频任务。"""

from __future__ import annotations

import threading
import time
import uuid
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np
from fastapi import HTTPException, UploadFile

from ..core.config import DATA_DIR, RESULT_DIR, UPLOAD_DIR, WEIGHTS_DIR, settings
from ..repositories import detections as detection_repo
from ..repositories import jobs as job_repo
from .detector import Detector, get_detector
from .visualize import draw_detections, imwrite_unicode
from .video_jobs import submit_video_job

IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
VIDEO_SUFFIXES = {".mp4", ".avi", ".mov", ".mkv", ".webm"}

_COMPARE_CACHE: dict[str, Detector] = {}
_COMPARE_LOCK = threading.Lock()


def parse_classes(raw: str | None) -> set[str] | None:
    """把逗号分隔的类别字符串解析成小写集合；空则返回 None（用默认 bicycle）。"""
    if not raw:
        return None
    items = {part.strip().lower() for part in raw.split(",") if part.strip()}
    return items or None


def resolve_classes(raw: str | None, detector: Detector) -> set[str] | None:
    """校验请求的类别是否在当前模型里，返回小写集合。"""
    requested = parse_classes(raw)
    if not requested:
        return None
    known = {name.lower() for name in detector.class_names.values()}
    unknown = sorted(requested - known)
    if unknown:
        raise HTTPException(
            status_code=400,
            detail=f"当前模型不支持这些类别：{', '.join(unknown)}",
        )
    return requested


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
    classes: set[str] | None = None,
) -> dict:
    detector = get_detector()
    started = time.perf_counter()
    detections = detector.detect([image], conf=conf, classes=classes)[0]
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


async def detect_single_image(
    file: UploadFile,
    conf: float | None = None,
    classes_raw: str | None = None,
) -> dict:
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in IMAGE_SUFFIXES:
        raise HTTPException(status_code=400, detail="仅支持 jpg/png/bmp/webp 图片")

    classes = resolve_classes(classes_raw, get_detector())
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
        classes=classes,
    )


async def detect_batch_images(
    files: list[UploadFile],
    conf: float | None = None,
    classes_raw: str | None = None,
) -> list[dict]:
    if not files:
        raise HTTPException(status_code=400, detail="没有收到图片")
    if len(files) > settings.max_batch_images:
        raise HTTPException(
            status_code=400, detail=f"一次最多 {settings.max_batch_images} 张图片"
        )

    detector = get_detector()
    classes = resolve_classes(classes_raw, detector)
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

    started = time.perf_counter()
    all_detections = detector.detect([item[3] for item in prepared], conf=conf, classes=classes)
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


async def start_video_job(
    file: UploadFile,
    conf: float | None = None,
    classes_raw: str | None = None,
    track: bool = False,
    line_y: float = 0.5,
) -> dict:
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in VIDEO_SUFFIXES:
        raise HTTPException(status_code=400, detail="仅支持 mp4/avi/mov/mkv/webm 视频")

    detector = get_detector()
    classes = resolve_classes(classes_raw, detector)
    job_id = uuid.uuid4().hex
    input_path = UPLOAD_DIR / f"{job_id}{suffix}"
    await save_upload(file, input_path, settings.max_video_mb)

    job = job_repo.create(job_id)
    submit_video_job(
        job_id,
        input_path,
        detector,
        file.filename or input_path.name,
        conf=conf,
        classes=classes,
        track=track,
        line_y=line_y,
    )
    return job


async def detect_frame(
    file: UploadFile,
    conf: float | None = None,
    classes_raw: str | None = None,
) -> dict:
    """摄像头实时检测：直接在内存里推理，不落盘、不写历史。"""
    detector = get_detector()
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="没有收到画面数据")
    if len(data) > 12 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="单帧画面过大")
    image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise HTTPException(status_code=400, detail="画面解码失败")
    classes = resolve_classes(classes_raw, detector)
    started = time.perf_counter()
    detections = detector.detect([image], conf=conf, classes=classes)[0]
    elapsed_ms = int((time.perf_counter() - started) * 1000)
    height, width = image.shape[:2]
    return {
        "detections": detections,
        "elapsed_ms": elapsed_ms,
        "width": width,
        "height": height,
        "detection_count": len(detections),
    }


def _get_compare_detector(model_name: str) -> Detector:
    with _COMPARE_LOCK:
        cached = _COMPARE_CACHE.get(model_name)
        if cached is not None:
            return cached
    base = WEIGHTS_DIR.resolve()
    path: Path | None = None
    for suffix in (".pt", ".onnx"):
        candidate = (WEIGHTS_DIR / f"{model_name}{suffix}").resolve()
        if candidate.is_file() and candidate.is_relative_to(base):
            path = candidate
            break
    if path is None:
        raise HTTPException(status_code=404, detail="模型不存在")
    try:
        detector = Detector(str(path))
    except (RuntimeError, ValueError, FileNotFoundError) as exc:
        raise HTTPException(status_code=400, detail=f"模型加载失败：{exc}")
    with _COMPARE_LOCK:
        _COMPARE_CACHE[model_name] = detector
    return detector


def compare_record(record_id: str, model_name: str) -> dict:
    """用另一个模型对同一条图片记录的原图复跑，返回指标与对比结果图。"""
    record = detection_repo.get(record_id)
    paths = detection_repo.get_paths(record_id)
    if record is None or paths is None:
        raise HTTPException(status_code=404, detail="记录不存在")
    if record["media_type"] != "image":
        raise HTTPException(status_code=400, detail="只有图片记录支持同图多模型对比")
    source = (DATA_DIR / paths["source_path"]).resolve()
    if not source.is_file() or not source.is_relative_to(DATA_DIR.resolve()):
        raise HTTPException(status_code=404, detail="原图文件不存在")
    safe_name = Path(model_name).name
    if safe_name != model_name:
        raise HTTPException(status_code=400, detail="模型名不合法")
    image = read_image(source)
    detector = _get_compare_detector(safe_name)
    started = time.perf_counter()
    detections = detector.detect([image], conf=get_detector().conf_threshold)[0]
    elapsed_ms = int((time.perf_counter() - started) * 1000)
    out_path = RESULT_DIR / f"compare_{record_id}_{safe_name}.jpg"
    imwrite_unicode(out_path, draw_detections(image, detections))
    count, avg_conf, max_conf = summarize(detections)
    return {
        "record_id": record_id,
        "model_name": safe_name,
        "base_model": record["model_name"],
        "detection_count": count,
        "avg_conf": avg_conf,
        "max_conf": max_conf,
        "elapsed_ms": elapsed_ms,
        "image_url": f"/media/results/{out_path.name}",
        "detections": detections,
    }

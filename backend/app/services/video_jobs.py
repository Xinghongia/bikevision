"""视频检测异步任务：线程池 + 进度回写 + ffmpeg 转 H.264。"""

from __future__ import annotations

import subprocess
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import imageio_ffmpeg

from ..core.config import RESULT_DIR, settings
from ..repositories import detections as detection_repo
from ..repositories import jobs as job_repo
from .detector import Detector
from .visualize import draw_detections

_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="video-job")


def submit_video_job(
    job_id: str,
    input_path: Path,
    detector: Detector,
    original_name: str,
    conf: float | None = None,
) -> None:
    _executor.submit(_process_video, job_id, input_path, detector, original_name, conf)


def _convert_h264(src: Path, dst: Path) -> None:
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    subprocess.run(
        [
            ffmpeg, "-y", "-loglevel", "error", "-i", str(src),
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(dst),
        ],
        check=True,
        capture_output=True,
    )


def _process_video(
    job_id: str,
    input_path: Path,
    detector: Detector,
    original_name: str,
    conf: float | None = None,
) -> None:
    raw_path = RESULT_DIR / f"{job_id}_raw.mp4"
    out_path = RESULT_DIR / f"{job_id}.mp4"
    record_id = uuid.uuid4().hex
    cap = None
    writer = None
    started = time.perf_counter()

    try:
        job_repo.update(job_id, status="running", progress=0.0)
        cap = cv2.VideoCapture(str(input_path))
        if not cap.isOpened():
            raise RuntimeError("无法打开视频文件，可能格式不受支持")

        fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0) or None
        if width <= 0 or height <= 0:
            raise RuntimeError("读取视频尺寸失败")

        writer = cv2.VideoWriter(
            str(raw_path), cv2.VideoWriter_fourcc(*"mp4v"), fps, (width, height)
        )
        if not writer.isOpened():
            raise RuntimeError("创建输出视频失败")

        processed = 0
        total_boxes = 0
        conf_sum = 0.0
        conf_max = 0.0
        sample_boxes: list[dict] = []
        last_update = 0.0
        cancelled = False

        def flush_batch(batch: list) -> bool:
            nonlocal processed, total_boxes, conf_sum, conf_max, last_update
            if not batch:
                return True
            per_frame = detector.detect(batch, conf=conf)
            for frame, detections in zip(batch, per_frame):
                writer.write(draw_detections(frame, detections))
                total_boxes += len(detections)
                for det in detections:
                    conf_sum += det["confidence"]
                    conf_max = max(conf_max, det["confidence"])
                    if len(sample_boxes) < 500:
                        sample_boxes.append(det)
            processed += len(batch)
            if time.time() - last_update > 0.5:
                progress = (processed / total_frames * 100) if total_frames else None
                job_repo.update(
                    job_id,
                    progress=progress,
                    processed_frames=processed,
                    total_frames=total_frames,
                )
                last_update = time.time()
            return not job_repo.is_cancelled(job_id)

        batch: list = []
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            batch.append(frame)
            if len(batch) >= settings.video_batch_frames:
                if not flush_batch(batch):
                    cancelled = True
                    break
                batch = []
        if not cancelled:
            flush_batch(batch)

        writer.release()
        writer = None
        cap.release()
        cap = None

        if cancelled:
            raw_path.unlink(missing_ok=True)
            return

        _convert_h264(raw_path, out_path)
        raw_path.unlink(missing_ok=True)

        elapsed_ms = int((time.perf_counter() - started) * 1000)
        avg_conf = conf_sum / total_boxes if total_boxes else 0.0
        detection_repo.insert(
            record_id=record_id,
            media_type="video",
            original_name=original_name,
            source_path=f"uploads/{input_path.name}",
            result_path=f"results/{out_path.name}",
            model_name=detector.model_name,
            detection_count=total_boxes,
            avg_conf=avg_conf,
            max_conf=conf_max,
            elapsed_ms=elapsed_ms,
            boxes=sample_boxes,
            frame_count=processed,
        )
        job_repo.update(
            job_id,
            status="done",
            progress=100.0,
            processed_frames=processed,
            total_frames=total_frames,
            detection_id=record_id,
        )
    except Exception as exc:  # noqa: BLE001 - 任务失败必须回写数据库
        job_repo.update(job_id, status="failed", error=str(exc))
    finally:
        if writer is not None:
            writer.release()
        if cap is not None:
            cap.release()
        raw_path.unlink(missing_ok=True)

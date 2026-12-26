"""视频检测异步任务：线程池 + 进度回写 + ffmpeg 转 H.264；可选多目标跟踪与越线计数。"""

from __future__ import annotations

import subprocess
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import imageio_ffmpeg
import numpy as np

from ..core.config import RESULT_DIR, settings
from ..repositories import detections as detection_repo
from ..repositories import jobs as job_repo
from .detector import Detector
from .visualize import draw_detections

_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="video-job")

TRACK_COLORS = [
    (60, 200, 60),
    (0, 190, 255),
    (255, 170, 60),
    (130, 120, 255),
    (255, 90, 200),
    (90, 220, 220),
]


class IoUTracker:
    """轻量贪心 IoU 跟踪器：纯 numpy，不依赖 PyTorch/Ultralytics，ONNX 后端也能用。"""

    def __init__(
        self,
        line_y: float = 0.5,
        iou_threshold: float = 0.3,
        max_age: int = 24,
        trail_len: int = 28,
    ) -> None:
        self.line_y = line_y
        self.iou_threshold = iou_threshold
        self.max_age = max_age
        self.trail_len = trail_len
        self.next_id = 1
        self.frame_index = 0
        self.crossings = 0
        self.unique_tracks = 0
        self.tracks: dict[int, dict] = {}

    @staticmethod
    def _iou(a: list[float], b: list[float]) -> float:
        ix1, iy1 = max(a[0], b[0]), max(a[1], b[1])
        ix2, iy2 = min(a[2], b[2]), min(a[3], b[3])
        iw, ih = max(0.0, ix2 - ix1), max(0.0, iy2 - iy1)
        inter = iw * ih
        if inter <= 0:
            return 0.0
        area_a = max(0.0, a[2] - a[0]) * max(0.0, a[3] - a[1])
        area_b = max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])
        denom = area_a + area_b - inter
        return inter / denom if denom > 0 else 0.0

    @staticmethod
    def _center(bbox: list[float]) -> tuple[float, float]:
        return ((bbox[0] + bbox[2]) / 2.0, (bbox[1] + bbox[3]) / 2.0)

    def update(self, detections: list[dict], frame_height: int) -> list[dict]:
        """给当前帧每个框分配轨迹 ID，返回与 detections 一一对应的 [{track_id, trail}]。"""
        self.frame_index += 1
        active = {
            tid: track
            for tid, track in self.tracks.items()
            if self.frame_index - track["last"] <= self.max_age
        }

        pairs: list[tuple[float, int, int]] = []
        for tid, track in active.items():
            for det_index, det in enumerate(detections):
                iou = self._iou(track["bbox"], det["bbox"])
                if iou >= self.iou_threshold:
                    pairs.append((iou, tid, det_index))
        pairs.sort(key=lambda item: item[0], reverse=True)

        used_tracks: set[int] = set()
        used_dets: set[int] = set()
        assignment: dict[int, int] = {}
        for _iou, tid, det_index in pairs:
            if tid in used_tracks or det_index in used_dets:
                continue
            used_tracks.add(tid)
            used_dets.add(det_index)
            assignment[det_index] = tid

        # 兜底：小目标或镜头移动时 IoU 容易掉到阈值以下，用中心距离就近匹配，避免轨迹碎片化
        fallback: list[tuple[float, int, int]] = []
        for tid, track in active.items():
            if tid in used_tracks:
                continue
            tb = track["bbox"]
            limit = max(12.0, 0.5 * max(tb[2] - tb[0], tb[3] - tb[1]))
            for det_index, det in enumerate(detections):
                if det_index in used_dets:
                    continue
                dx = track["center"][0] - (det["bbox"][0] + det["bbox"][2]) / 2.0
                dy = track["center"][1] - (det["bbox"][1] + det["bbox"][3]) / 2.0
                dist = (dx * dx + dy * dy) ** 0.5
                if dist <= limit:
                    fallback.append((dist, tid, det_index))
        fallback.sort(key=lambda item: item[0])
        for _dist, tid, det_index in fallback:
            if tid in used_tracks or det_index in used_dets:
                continue
            used_tracks.add(tid)
            used_dets.add(det_index)
            assignment[det_index] = tid

        line_px = self.line_y * frame_height
        output: list[dict] = []
        for det_index, det in enumerate(detections):
            bbox = det["bbox"]
            cx, cy = self._center(bbox)
            if det_index in assignment:
                tid = assignment[det_index]
                track = self.tracks[tid]
                prev_cy = track["center"][1]
                if not track["counted"] and ((prev_cy < line_px <= cy) or (prev_cy > line_px >= cy)):
                    track["counted"] = True
                    self.crossings += 1
                track["bbox"] = bbox
                track["center"] = (cx, cy)
                track["last"] = self.frame_index
                track["trail"].append((cx, cy))
                track["trail"] = track["trail"][-self.trail_len :]
            else:
                tid = self.next_id
                self.next_id += 1
                self.unique_tracks += 1
                self.tracks[tid] = {
                    "bbox": bbox,
                    "center": (cx, cy),
                    "last": self.frame_index,
                    "trail": [(cx, cy)],
                    "counted": False,
                }
            output.append({"track_id": tid, "trail": list(self.tracks[tid]["trail"])})

        self.tracks = {
            tid: track
            for tid, track in self.tracks.items()
            if self.frame_index - track["last"] <= self.max_age
        }
        return output


def _draw_tracked(
    image: np.ndarray,
    detections: list[dict],
    tracks_info: list[dict],
    line_y_px: float,
) -> np.ndarray:
    """画跟踪结果：越线计数线 + 轨迹 + 带 #ID 的检测框。"""
    canvas = image.copy()
    height, width = canvas.shape[:2]
    ly = int(round(line_y_px))
    cv2.line(canvas, (0, ly), (width, ly), (60, 220, 240), 2)
    cv2.putText(
        canvas, "COUNT LINE", (10, max(18, ly - 8)),
        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (60, 220, 240), 1, cv2.LINE_AA,
    )

    # 轨迹
    for info in tracks_info:
        tid = info["track_id"]
        color = TRACK_COLORS[tid % len(TRACK_COLORS)]
        trail = info["trail"]
        for i in range(1, len(trail)):
            p1 = (int(round(trail[i - 1][0])), int(round(trail[i - 1][1])))
            p2 = (int(round(trail[i][0])), int(round(trail[i][1])))
            cv2.line(canvas, p1, p2, color, 2, cv2.LINE_AA)

    # 检测框 + ID
    for det, info in zip(detections, tracks_info):
        tid = info["track_id"]
        color = TRACK_COLORS[tid % len(TRACK_COLORS)]
        x1, y1, x2, y2 = (int(round(v)) for v in det["bbox"])
        cv2.rectangle(canvas, (x1, y1), (x2, y2), color, 2)
        label = f'#{tid} {det["class_name"]} {det["confidence"]:.2f}'
        (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
        top = max(0, y1 - th - 6)
        cv2.rectangle(canvas, (x1, top), (x1 + tw + 4, top + th + 6), color, -1)
        cv2.putText(
            canvas, label, (x1 + 2, top + th + 1),
            cv2.FONT_HERSHEY_SIMPLEX, 0.5, (20, 20, 20), 1, cv2.LINE_AA,
        )
    return canvas


def submit_video_job(
    job_id: str,
    input_path: Path,
    detector: Detector,
    original_name: str,
    conf: float | None = None,
    classes: set[str] | None = None,
    track: bool = False,
    line_y: float = 0.5,
) -> None:
    _executor.submit(
        _process_video, job_id, input_path, detector, original_name, conf, classes, track, line_y
    )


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
    classes: set[str] | None = None,
    track: bool = False,
    line_y: float = 0.5,
) -> None:
    raw_path = RESULT_DIR / f"{job_id}_raw.mp4"
    out_path = RESULT_DIR / f"{job_id}.mp4"
    record_id = uuid.uuid4().hex
    cap = None
    writer = None
    started = time.perf_counter()
    tracker = IoUTracker(line_y=line_y) if track else None

    try:
        job_repo.update(job_id, status="running", progress=0.0, tracking=1 if track else 0)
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
            per_frame = detector.detect(batch, conf=conf, classes=classes)
            for frame, detections in zip(batch, per_frame):
                if tracker is not None:
                    tracks_info = tracker.update(detections, frame.shape[0])
                    writer.write(_draw_tracked(frame, detections, tracks_info, tracker.line_y * frame.shape[0]))
                else:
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
            crossings=tracker.crossings if tracker is not None else None,
            unique_tracks=tracker.unique_tracks if tracker is not None else None,
        )
    except Exception as exc:  # noqa: BLE001 - 任务失败必须回写数据库
        job_repo.update(job_id, status="failed", error=str(exc))
    finally:
        if writer is not None:
            writer.release()
        if cap is not None:
            cap.release()
        raw_path.unlink(missing_ok=True)

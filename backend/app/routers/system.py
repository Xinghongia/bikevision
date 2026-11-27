"""系统信息接口：环境、模型、数据集指标、存储占用。"""

from __future__ import annotations

import json
import platform
import shutil
import sys

try:
    import torch
except ImportError:  # Docker 精简镜像只装 onnxruntime
    torch = None

from fastapi import APIRouter

from ..core.config import DATA_DIR, PROJECT_ROOT, RESULT_DIR, UPLOAD_DIR
from ..repositories import detections as detection_repo
from ..repositories import jobs as job_repo
from ..schemas import SystemInfo
from ..services.detector import get_detector

router = APIRouter(prefix="/api/system", tags=["system"])

APP_VERSION = "0.2.0"


def _dir_size_mb(path) -> float:
    if not path.exists():
        return 0.0
    total = sum(f.stat().st_size for f in path.rglob("*") if f.is_file())
    return round(total / 1024 / 1024, 1)


def _read_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


@router.get("", response_model=SystemInfo)
def system_info() -> SystemInfo:
    detector = get_detector()
    runs = PROJECT_ROOT / "ml" / "runs"
    datasets_dir = PROJECT_ROOT / "ml" / "datasets"
    combined_stats = _read_json(datasets_dir / "combined" / "stats.json") or {}
    cyclist_stats = _read_json(datasets_dir / "cyclist" / "stats.json") or {}
    coco_stats = _read_json(datasets_dir / "bicycle" / "stats.json") or {}

    train_images = combined_stats.get("train", {}).get("images", 0)
    train_boxes = combined_stats.get("train", {}).get("boxes", 0)
    cyclist_images = sum(item.get("images", 0) for item in cyclist_stats.values())

    # bicycle/stats.json 是两段式结构：train 键下又套 train/val，test 单独一段
    coco_nested = coco_stats.get("train", {})
    coco_images = (
        coco_nested.get("train", {}).get("images", 0)
        + coco_nested.get("val", {}).get("images", 0)
        + coco_stats.get("test", {}).get("images", 0)
    )
    total_images = train_images + sum(
        combined_stats.get(split, {}).get("images", 0) for split in ("val", "test")
    )
    total_boxes = train_boxes + sum(
        combined_stats.get(split, {}).get("boxes", 0) for split in ("val", "test")
    )

    if torch is not None:
        cuda = torch.cuda.is_available()
        device_name = torch.cuda.get_device_name(0) if cuda else platform.processor() or "CPU"
        gpu_memory = (
            int(torch.cuda.get_device_properties(0).total_memory / 1024 / 1024)
            if cuda
            else None
        )
        torch_version = torch.__version__
    else:
        cuda = False
        device_name = platform.processor() or "CPU"
        gpu_memory = None
        torch_version = "未安装（ONNX Runtime 推理）"

    return SystemInfo(
        app_version=APP_VERSION,
        python_version=sys.version.split()[0],
        torch_version=torch_version,
        cuda_available=cuda,
        device_name=device_name,
        gpu_memory_mb=gpu_memory,
        model_name=detector.model_name,
        model_device=detector.device,
        dataset_images=total_images,
        dataset_boxes=total_boxes,
        cyclist_images=cyclist_images,
        coco_images=coco_images,
        train_images=train_images,
        train_boxes=train_boxes,
        test_metrics=_read_json(runs / "eval_combined_test_metrics.json")
        or _read_json(runs / "eval_cyclist_yolo26n_test_metrics.json"),
        compare_metrics=_read_json(runs / "compare.json"),
        storage_uploads_mb=_dir_size_mb(UPLOAD_DIR),
        storage_results_mb=_dir_size_mb(RESULT_DIR),
        record_count=detection_repo.summary()["total"],
        job_counts=job_repo.counts(),
    )


@router.get("/storage")
def storage() -> dict:
    total, used, free = shutil.disk_usage(DATA_DIR)
    return {
        "uploads_mb": _dir_size_mb(UPLOAD_DIR),
        "results_mb": _dir_size_mb(RESULT_DIR),
        "disk_total_gb": round(total / 1024**3, 1),
        "disk_free_gb": round(free / 1024**3, 1),
    }

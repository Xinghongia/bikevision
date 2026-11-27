"""模型列表、切换与运行时阈值接口。"""

from __future__ import annotations

import importlib.util
from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ..core.config import ACTIVE_MODEL_FILE, WEIGHTS_DIR, settings
from ..schemas import ActiveModelInfo, ModelInfo, ModelListResponse
from ..services.detector import get_detector

router = APIRouter(prefix="/api/models", tags=["models"])


@lru_cache(maxsize=1)
def _torch_available() -> bool:
    """是否能在当前环境加载 .pt（Docker 精简镜像里没有 torch）。"""
    try:
        return (
            importlib.util.find_spec("torch") is not None
            and importlib.util.find_spec("ultralytics") is not None
        )
    except (ImportError, ValueError):
        return False


def _preferred_suffixes() -> tuple[str, ...]:
    return (".pt", ".onnx") if _torch_available() else (".onnx", ".pt")


def _weight_files() -> list[Path]:
    """列出可用权重；同名 .pt / .onnx 只展示一个（优先当前激活格式）。"""
    active_path = Path(get_detector().model_path).resolve()
    groups: dict[str, list[Path]] = {}
    for path in WEIGHTS_DIR.iterdir():
        if path.is_file() and path.suffix.lower() in {".pt", ".onnx"}:
            groups.setdefault(path.stem, []).append(path)

    picked: list[Path] = []
    for stem in sorted(groups):
        candidates = groups[stem]
        chosen = next((p for p in candidates if p.resolve() == active_path), None)
        if chosen is None:
            for suffix in _preferred_suffixes():
                chosen = next(
                    (p for p in candidates if p.suffix.lower() == suffix), None
                )
                if chosen is not None:
                    break
        picked.append(chosen or candidates[0])
    return picked


MODEL_NOTES = {
    "combined_yolo26n_best": ("推荐", "混合训练：街景骑行者 + 普通自行车照片，两个场景都能用"),
    "cyclist_yolo26n_best": ("街景专精", "只用行车记录仪视角数据训练，街景视频精度最高"),
    "cyclist_quick_best": ("测试权重", "快速验证用，精度有限，不建议演示"),
    "bicycle_mini_best": ("测试权重", "COCO 小样本训练，仅用于流程验证"),
    "yolo26n": ("官方基线", "COCO 官方 80 类模型，通用但不专注自行车"),
}

MODEL_SCENARIOS = {
    "combined_yolo26n_best": ["街景", "普通照片", "视频"],
    "cyclist_yolo26n_best": ["街景", "行车记录仪"],
    "cyclist_quick_best": ["流程验证"],
    "bicycle_mini_best": ["流程验证"],
    "yolo26n": ["通用场景"],
}

MODEL_ACCURACY = {
    "combined_yolo26n_best": 0.88,
    "cyclist_yolo26n_best": 0.93,
    "cyclist_quick_best": 0.67,
    "bicycle_mini_best": 0.43,
}


class ConfUpdate(BaseModel):
    conf: float | None = Field(None, ge=0.01, le=0.95)


@router.get("", response_model=ModelListResponse)
def list_models() -> ModelListResponse:
    detector = get_detector()
    active_path = Path(detector.model_path).resolve()
    available = []
    for path in _weight_files():
        kind, note = MODEL_NOTES.get(path.stem, ("自定义权重", "本地权重文件"))
        available.append(
            ModelInfo(
                name=path.stem,
                path=str(path),
                active=path.resolve() == active_path,
                size_mb=round(path.stat().st_size / 1024 / 1024, 1),
                kind=kind,
                note=note,
                accuracy=MODEL_ACCURACY.get(path.stem),
                scenarios=MODEL_SCENARIOS.get(path.stem, []),
            )
        )
    return ModelListResponse(
        active=ActiveModelInfo(
            name=detector.model_name,
            path=detector.model_path,
            device=detector.device,
            class_names=detector.class_names,
            conf=detector.conf_threshold,
            iou=settings.iou_threshold,
            imgsz=settings.imgsz,
        ),
        available=available,
    )


@router.post("/{name}/activate")
def activate_model(name: str) -> dict:
    base = WEIGHTS_DIR.resolve()
    candidates: list[Path] = []
    for suffix in _preferred_suffixes():
        path = (WEIGHTS_DIR / f"{name}{suffix}").resolve()
        if path.is_file() and path.is_relative_to(base):
            candidates.append(path)
    if not candidates:
        raise HTTPException(status_code=404, detail="模型不存在")

    detector = get_detector()
    errors: list[str] = []
    for path in candidates:
        try:
            detector.load(str(path))
        except (RuntimeError, ValueError) as exc:
            errors.append(str(exc))
            continue
        ACTIVE_MODEL_FILE.write_text(str(path), encoding="utf-8")
        return {"ok": True, "active": detector.model_name}
    raise HTTPException(status_code=400, detail="；".join(errors) or "模型加载失败")


@router.post("/conf")
def update_conf(payload: ConfUpdate) -> dict:
    detector = get_detector()
    value = detector.set_conf(payload.conf)
    return {"ok": True, "conf": value}

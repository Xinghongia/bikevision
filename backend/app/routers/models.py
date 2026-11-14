"""模型列表、切换与运行时阈值接口。"""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ..core.config import ACTIVE_MODEL_FILE, WEIGHTS_DIR, settings
from ..schemas import ActiveModelInfo, ModelInfo, ModelListResponse
from ..services.detector import get_detector

router = APIRouter(prefix="/api/models", tags=["models"])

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
    for path in sorted(WEIGHTS_DIR.glob("*.pt")):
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
    path = (WEIGHTS_DIR / f"{name}.pt").resolve()
    if not path.is_file() or not path.is_relative_to(WEIGHTS_DIR.resolve()):
        raise HTTPException(status_code=404, detail="模型不存在")

    detector = get_detector()
    detector.load(str(path))
    ACTIVE_MODEL_FILE.write_text(str(path), encoding="utf-8")
    return {"ok": True, "active": detector.model_name}


@router.post("/conf")
def update_conf(payload: ConfUpdate) -> dict:
    detector = get_detector()
    value = detector.set_conf(payload.conf)
    return {"ok": True, "conf": value}

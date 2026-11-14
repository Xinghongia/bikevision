"""YOLO 模型单例：加载、切换、批量推理。"""

from __future__ import annotations

import threading
from pathlib import Path

import numpy as np
import torch
from ultralytics import YOLO

from ..core.config import settings

_detector: "Detector | None" = None


class Detector:
    def __init__(self, model_path: str):
        self._lock = threading.Lock()
        self.model: YOLO | None = None
        self.model_path = ""
        self._device = "cpu"
        self._conf_override: float | None = None
        self.load(model_path)

    def load(self, model_path: str) -> None:
        path = Path(model_path)
        if not path.exists():
            raise FileNotFoundError(
                f"模型文件不存在：{path}\n"
                "请先下载 yolo26n.pt，或把训练好的 best.pt 放到 ml/weights/"
            )
        device = settings.device
        if device.startswith("cuda") and not torch.cuda.is_available():
            device = "cpu"
        with self._lock:
            model = YOLO(str(path))
            model.to(device)
            self.model = model
            self.model_path = str(path)
            self._device = device

    @property
    def model_name(self) -> str:
        return Path(self.model_path).stem

    @property
    def device(self) -> str:
        return self._device

    @property
    def class_names(self) -> dict[int, str]:
        return dict(self.model.names) if self.model else {}

    @property
    def conf_threshold(self) -> float:
        return self._conf_override if self._conf_override is not None else settings.conf_threshold

    def set_conf(self, value: float | None) -> float:
        """运行时置信度阈值；传 None 恢复配置文件默认值。"""
        if value is None:
            self._conf_override = None
        else:
            self._conf_override = min(0.95, max(0.01, float(value)))
        return self.conf_threshold

    def detect(
        self, images: list[np.ndarray], conf: float | None = None
    ) -> list[list[dict]]:
        """输入 BGR 图片列表，返回每张图的自行车检测结果。"""
        if not images or self.model is None:
            return [[] for _ in images]

        threshold = conf if conf is not None else self.conf_threshold
        with self._lock:
            results = self.model.predict(
                source=images,
                conf=threshold,
                iou=settings.iou_threshold,
                imgsz=settings.imgsz,
                device=self._device,
                verbose=False,
            )

        target = settings.bicycle_class_name.lower()
        output: list[list[dict]] = []
        for result in results:
            detections: list[dict] = []
            for box in result.boxes:
                cls_id = int(box.cls.item())
                name = str(result.names.get(cls_id, cls_id))
                if name.lower() != target:
                    continue
                x1, y1, x2, y2 = (float(v) for v in box.xyxy[0].tolist())
                detections.append(
                    {
                        "class_id": cls_id,
                        "class_name": target,
                        "confidence": round(float(box.conf.item()), 4),
                        "bbox": [round(x1, 1), round(y1, 1), round(x2, 1), round(y2, 1)],
                    }
                )
            output.append(detections)
        return output


def init_detector(model_path: str) -> Detector:
    global _detector
    _detector = Detector(model_path)
    return _detector


def get_detector() -> Detector:
    if _detector is None:
        raise RuntimeError("检测器尚未初始化")
    return _detector

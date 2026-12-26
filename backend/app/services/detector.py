"""检测器：PyTorch / ONNX Runtime 双后端，按模型后缀自动选择。

- `.pt` 走 Ultralytics + PyTorch，本地开发和训练机使用；
- `.onnx` 走 onnxruntime，Docker 小内存部署使用（不装 PyTorch）。
"""

from __future__ import annotations

import ast
import json
import threading
from pathlib import Path

import cv2
import numpy as np

from ..core.config import settings

try:
    import onnxruntime as ort
except ImportError:  # 本地 PyTorch 模式可以不装 onnxruntime
    ort = None

_detector: "Detector | None" = None


def _parse_names(raw: str | None) -> dict[int, str]:
    """Ultralytics 导出的 names 元数据可能是 JSON，也可能是 Python dict 字面量。"""
    if not raw:
        return {}
    data = None
    try:
        data = json.loads(raw)
    except (TypeError, ValueError):
        try:
            data = ast.literal_eval(raw)
        except (ValueError, SyntaxError):
            return {}
    if not isinstance(data, dict):
        return {}
    try:
        return {int(key): str(value) for key, value in data.items()}
    except (TypeError, ValueError):
        return {}


def _letterbox(image: np.ndarray, size: int) -> tuple[np.ndarray, float, int, int]:
    """等比缩放并补边到 size×size，返回画布、缩放比和左上补边。"""
    height, width = image.shape[:2]
    scale = min(size / width, size / height)
    new_w = max(1, int(round(width * scale)))
    new_h = max(1, int(round(height * scale)))
    resized = cv2.resize(image, (new_w, new_h), interpolation=cv2.INTER_LINEAR)
    pad_x = (size - new_w) // 2
    pad_y = (size - new_h) // 2
    canvas = np.full((size, size, 3), 114, np.uint8)
    canvas[pad_y : pad_y + new_h, pad_x : pad_x + new_w] = resized
    return canvas, scale, pad_x, pad_y


def _nms(boxes_xyxy: np.ndarray, scores: np.ndarray, threshold: float) -> list[int]:
    if len(boxes_xyxy) == 0:
        return []
    widths = boxes_xyxy[:, 2] - boxes_xyxy[:, 0]
    heights = boxes_xyxy[:, 3] - boxes_xyxy[:, 1]
    boxes_xywh = np.stack(
        [boxes_xyxy[:, 0], boxes_xyxy[:, 1], widths, heights], axis=1
    )
    indices = cv2.dnn.NMSBoxes(
        boxes_xywh.tolist(), scores.tolist(), 0.0, float(threshold)
    )
    return [int(i) for i in np.array(indices).reshape(-1)]


class Detector:
    def __init__(self, model_path: str):
        self._lock = threading.Lock()
        self.model = None  # Ultralytics YOLO（.pt 模式）
        self.session = None  # onnxruntime InferenceSession（.onnx 模式）
        self.input_name = ""
        self._input_size = settings.imgsz
        self._end2end = False
        self._backend = ""
        self.model_path = ""
        self._device = "cpu"
        self._names: dict[int, str] = {}
        self._conf_override: float | None = None
        self.load(model_path)

    # ---------------------------- 加载 ----------------------------

    def load(self, model_path: str) -> None:
        path = Path(model_path)
        if not path.exists():
            raise FileNotFoundError(
                f"模型文件不存在：{path}\n"
                "请先下载 yolo26n.pt，或把训练好的 best.pt / best.onnx 放到 ml/weights/"
            )
        with self._lock:
            suffix = path.suffix.lower()
            if suffix == ".onnx":
                self._load_onnx(path)
            elif suffix == ".pt":
                self._load_torch(path)
            else:
                raise ValueError(f"不支持的模型格式：{path.suffix}（仅支持 .pt / .onnx）")
            self.model_path = str(path)

    def _load_torch(self, path: Path) -> None:
        try:
            import torch
            from ultralytics import YOLO
        except ImportError as exc:
            raise RuntimeError(
                "当前环境未安装 PyTorch/Ultralytics，无法加载 .pt 模型；"
                "请改用 .onnx 模型，或安装 backend/requirements.txt。"
            ) from exc

        device = settings.device
        if device.startswith("cuda") and not torch.cuda.is_available():
            device = "cpu"
        model = YOLO(str(path))
        model.to(device)
        self.model = model
        self.session = None
        self._backend = "torch"
        self._device = device
        self._names = {int(key): str(value) for key, value in dict(model.names).items()}

    def _load_onnx(self, path: Path) -> None:
        if ort is None:
            raise RuntimeError(
                "当前环境未安装 onnxruntime，无法加载 .onnx 模型；"
                "请安装 backend/requirements-docker.txt。"
            )
        options = ort.SessionOptions()
        options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        session = ort.InferenceSession(
            str(path), sess_options=options, providers=["CPUExecutionProvider"]
        )
        meta = session.get_modelmeta().custom_metadata_map
        names = _parse_names(meta.get("names"))
        if not names:
            names = {0: settings.bicycle_class_name}

        size = settings.imgsz
        shape = session.get_inputs()[0].shape
        if (
            len(shape) == 4
            and isinstance(shape[2], int)
            and isinstance(shape[3], int)
            and shape[2] > 0
        ):
            size = int(shape[2])

        self.model = None
        self.session = session
        self.input_name = session.get_inputs()[0].name
        self._input_size = size
        self._end2end = str(meta.get("end2end", "")).strip().lower() == "true"
        self._backend = "onnx"
        self._device = "cpu"
        self._names = names

    # ---------------------------- 属性 ----------------------------

    @property
    def model_name(self) -> str:
        return Path(self.model_path).stem

    @property
    def device(self) -> str:
        return self._device

    @property
    def backend(self) -> str:
        return self._backend

    @property
    def class_names(self) -> dict[int, str]:
        return dict(self._names)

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

    # ---------------------------- 推理 ----------------------------

    def detect(
        self,
        images: list[np.ndarray],
        conf: float | None = None,
        classes: set[str] | None = None,
    ) -> list[list[dict]]:
        """输入 BGR 图片列表，返回每张图的检测结果（默认只保留 bicycle）。"""
        if not images:
            return []
        threshold = conf if conf is not None else self.conf_threshold
        targets = (
            {name.lower() for name in classes}
            if classes
            else {settings.bicycle_class_name.lower()}
        )
        if self._backend == "onnx":
            return [self._detect_onnx(image, threshold, targets) for image in images]
        return self._detect_torch(images, threshold, targets)

    def _detect_torch(
        self, images: list[np.ndarray], threshold: float, targets: set[str]
    ) -> list[list[dict]]:
        if self.model is None:
            return [[] for _ in images]

        with self._lock:
            results = self.model.predict(
                source=images,
                conf=threshold,
                iou=settings.iou_threshold,
                imgsz=settings.imgsz,
                device=self._device,
                verbose=False,
            )

        output: list[list[dict]] = []
        for result in results:
            detections: list[dict] = []
            for box in result.boxes:
                cls_id = int(box.cls.item())
                name = str(result.names.get(cls_id, cls_id)).lower()
                if name not in targets:
                    continue
                x1, y1, x2, y2 = (float(v) for v in box.xyxy[0].tolist())
                detections.append(
                    {
                        "class_id": cls_id,
                        "class_name": name,
                        "confidence": round(float(box.conf.item()), 4),
                        "bbox": [round(x1, 1), round(y1, 1), round(x2, 1), round(y2, 1)],
                    }
                )
            output.append(detections)
        return output

    def _detect_onnx(
        self, image: np.ndarray, threshold: float, targets: set[str]
    ) -> list[dict]:
        if self.session is None:
            return []

        canvas, scale, pad_x, pad_y = _letterbox(image, self._input_size)
        blob = cv2.dnn.blobFromImage(
            canvas, 1 / 255.0, (self._input_size, self._input_size),
            swapRB=True, crop=False,
        )
        with self._lock:
            outputs = self.session.run(None, {self.input_name: blob})

        prediction = np.asarray(outputs[0])
        if prediction.ndim == 3:
            prediction = prediction[0]
        if prediction.ndim != 2 or prediction.size == 0:
            return []

        names = self._names

        def class_name_of(cls_id: int) -> str:
            return str(names.get(int(cls_id), cls_id)).lower()

        # 端到端导出（已含 NMS）：每行 x1, y1, x2, y2, conf, cls
        if self._end2end and prediction.shape[1] == 6:
            boxes_xyxy = prediction[:, :4]
            scores = prediction[:, 4]
            class_ids = prediction[:, 5].astype(int)
            rows = []
            for box, score, cls_id in zip(boxes_xyxy, scores, class_ids):
                if score < threshold:
                    continue
                if class_name_of(int(cls_id)) not in targets:
                    continue
                rows.append((box, float(score), int(cls_id)))
            if not rows:
                return []
            boxes = np.array([row[0] for row in rows], dtype=np.float32)
            scores_arr = np.array([row[1] for row in rows], dtype=np.float32)
            class_ids = np.array([row[2] for row in rows], dtype=np.int32)
        else:
            # 标准导出：形状 (4 + 类别数, 8400)，转成每行一个候选框
            if prediction.shape[0] < prediction.shape[1]:
                prediction = prediction.T
            if prediction.shape[1] < 5:
                return []

            class_scores = prediction[:, 4:]
            class_ids = class_scores.argmax(axis=1)
            scores_arr = class_scores[np.arange(len(class_ids)), class_ids]
            mask = scores_arr >= threshold
            if not mask.any():
                return []

            boxes_xywh = prediction[mask, :4]
            scores_arr = scores_arr[mask]
            class_ids = class_ids[mask]

            class_mask = np.array(
                [class_name_of(int(cls_id)) in targets for cls_id in class_ids]
            )
            if not class_mask.any():
                return []
            boxes_xywh = boxes_xywh[class_mask]
            scores_arr = scores_arr[class_mask]
            class_ids = class_ids[class_mask]

            boxes = np.empty_like(boxes_xywh)
            boxes[:, 0] = boxes_xywh[:, 0] - boxes_xywh[:, 2] / 2
            boxes[:, 1] = boxes_xywh[:, 1] - boxes_xywh[:, 3] / 2
            boxes[:, 2] = boxes_xywh[:, 0] + boxes_xywh[:, 2] / 2
            boxes[:, 3] = boxes_xywh[:, 1] + boxes_xywh[:, 3] / 2

            keep = _nms(boxes, scores_arr, settings.iou_threshold)
            if not keep:
                return []
            boxes = boxes[keep]
            scores_arr = scores_arr[keep]
            class_ids = class_ids[keep]

        # 从 640 画布映射回原图坐标
        boxes[:, [0, 2]] = (boxes[:, [0, 2]] - pad_x) / scale
        boxes[:, [1, 3]] = (boxes[:, [1, 3]] - pad_y) / scale
        height, width = image.shape[:2]
        boxes[:, [0, 2]] = boxes[:, [0, 2]].clip(0, width)
        boxes[:, [1, 3]] = boxes[:, [1, 3]].clip(0, height)

        return [
            {
                "class_id": int(cls_id),
                "class_name": class_name_of(int(cls_id)),
                "confidence": round(float(score), 4),
                "bbox": [round(float(value), 1) for value in box],
            }
            for box, score, cls_id in zip(boxes, scores_arr, class_ids)
        ]


def init_detector(model_path: str) -> Detector:
    global _detector
    _detector = Detector(model_path)
    return _detector


def get_detector() -> Detector:
    if _detector is None:
        raise RuntimeError("检测器尚未初始化")
    return _detector

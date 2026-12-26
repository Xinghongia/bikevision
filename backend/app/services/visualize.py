"""画框与图片读写（兼容中文路径）。"""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

BOX_COLOR = (60, 200, 60)
TEXT_COLOR = (255, 255, 255)


def draw_detections(image: np.ndarray, detections: list[dict]) -> np.ndarray:
    """在 BGR 图片上画检测框，返回新图。"""
    canvas = image.copy()
    for det in detections:
        x1, y1, x2, y2 = (int(round(v)) for v in det["bbox"])
        cv2.rectangle(canvas, (x1, y1), (x2, y2), BOX_COLOR, 2)
        label = f'{det["class_name"]} {det["confidence"]:.2f}'
        (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
        top = max(0, y1 - th - 6)
        cv2.rectangle(canvas, (x1, top), (x1 + tw + 4, top + th + 6), BOX_COLOR, -1)
        cv2.putText(
            canvas,
            label,
            (x1 + 2, top + th + 1),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            TEXT_COLOR,
            1,
            cv2.LINE_AA,
        )
    return canvas


def image_dimensions(path: Path) -> tuple[int, int] | None:
    """读取图片宽高（W, H）；解码失败返回 None。"""
    image = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    if image is None:
        return None
    height, width = image.shape[:2]
    return int(width), int(height)


def imwrite_unicode(path: Path, image: np.ndarray, ext: str = ".jpg") -> None:
    """cv2.imwrite 不支持中文路径，统一走 imencode + tofile。"""
    ok, buf = cv2.imencode(ext, image)
    if not ok:
        raise RuntimeError(f"图片编码失败：{path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    buf.tofile(str(path))

"""应用配置与路径常量。"""

from __future__ import annotations

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]
BACKEND_DIR = PROJECT_ROOT / "backend"
DATA_DIR = BACKEND_DIR / "data"
UPLOAD_DIR = DATA_DIR / "uploads"
RESULT_DIR = DATA_DIR / "results"
WEIGHTS_DIR = PROJECT_ROOT / "ml" / "weights"
DB_PATH = DATA_DIR / "app.db"
ACTIVE_MODEL_FILE = DATA_DIR / "active_model.txt"

for _dir in (DATA_DIR, UPLOAD_DIR, RESULT_DIR, WEIGHTS_DIR):
    _dir.mkdir(parents=True, exist_ok=True)


def _default_model_path() -> str:
    """优先用仓库自带的正式权重；Docker 精简镜像里只有 .onnx。"""
    for name in (
        "combined_yolo26n_best.pt",
        "combined_yolo26n_best.onnx",
        "yolo26n.pt",
    ):
        path = WEIGHTS_DIR / name
        if path.exists():
            return str(path)
    return str(WEIGHTS_DIR / "yolo26n.pt")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="YOLO_APP_")

    model_path: str = _default_model_path()
    device: str = "cuda"
    conf_threshold: float = 0.25
    iou_threshold: float = 0.7
    imgsz: int = 640
    max_image_mb: int = 10
    max_video_mb: int = 200
    max_batch_images: int = 12
    video_batch_frames: int = 8
    bicycle_class_name: str = "bicycle"
    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]


settings = Settings()

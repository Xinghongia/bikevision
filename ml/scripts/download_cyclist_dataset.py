"""下载 Kaggle 骑行者数据集（无需账号）。

数据集：semiemptyglass/cyclist-dataset
内容：Tsinghua-Daimler Cyclist Detection Benchmark，YOLO 格式，约 2.2GB
许可：学术研究、教学等非商业用途

用法：
    python ml/scripts/download_cyclist_dataset.py

下载后目录：
    ml/datasets/cyclist_raw/images/*.jpg
    ml/datasets/cyclist_raw/labels/*.txt
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CACHE = PROJECT_ROOT / ".cache" / "kagglehub"
TARGET = PROJECT_ROOT / "ml" / "datasets" / "cyclist_raw"


def main() -> None:
    os.environ.setdefault("KAGGLEHUB_CACHE", str(CACHE))
    import kagglehub

    if TARGET.exists():
        print(f"[跳过] 已存在：{TARGET}")
        return

    print("[下载] semiemptyglass/cyclist-dataset（约 2.2GB）")
    path = Path(kagglehub.dataset_download("semiemptyglass/cyclist-dataset"))
    source = path / "data_tsinghua"
    if not source.exists():
        raise SystemExit(f"下载完成但找不到 data_tsinghua：{path}")

    TARGET.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(source), str(TARGET))
    print(f"[完成] {TARGET}")


if __name__ == "__main__":
    main()

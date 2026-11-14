"""用现有 test 集切一个 mini 训练集，用于快速验证训练脚本。

正式训练请用 COCO train2017 子集；这个 mini 集只用于跑通流程。

用法：
    python ml/scripts/make_mini_dataset.py
输出：
    ml/datasets/bicycle_mini/{images,labels}/{train,val}, data.yaml
"""

from __future__ import annotations

import random
import shutil
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SRC = PROJECT_ROOT / "ml" / "datasets" / "bicycle"
OUT = PROJECT_ROOT / "ml" / "datasets" / "bicycle_mini"


def main() -> None:
    images = sorted((SRC / "images" / "test").glob("*.jpg"))
    if len(images) < 20:
        raise SystemExit("test 集图片太少，请先准备数据集")

    random.Random(42).shuffle(images)
    val_count = max(5, int(len(images) * 0.2))
    splits = {"val": images[:val_count], "train": images[val_count:]}

    for split, files in splits.items():
        image_dir = OUT / "images" / split
        label_dir = OUT / "labels" / split
        image_dir.mkdir(parents=True, exist_ok=True)
        label_dir.mkdir(parents=True, exist_ok=True)
        for image in files:
            shutil.copy2(image, image_dir / image.name)
            label = SRC / "labels" / "test" / f"{image.stem}.txt"
            shutil.copy2(label, label_dir / label.name)
        print(f"[写入] {split}: {len(files)} 张")

    yaml_text = (
        f"path: {OUT.as_posix()}\n"
        "train: images/train\n"
        "val: images/val\n"
        "names:\n"
        "  0: bicycle\n"
    )
    (OUT / "data.yaml").write_text(yaml_text, encoding="utf-8")
    print(f"[完成] {OUT / 'data.yaml'}")


if __name__ == "__main__":
    main()

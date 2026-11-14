"""把 Kaggle 骑行者数据集整理成 YOLO 训练划分。

源数据：ml/datasets/cyclist_raw/
  images/*.jpg   13,674 张 2048x1024
  labels/*.txt   单类 0，YOLO 归一化坐标

输出：ml/datasets/cyclist/
  train.txt / val.txt / test.txt   绝对图片路径列表
  data.yaml                        类别名统一改成 bicycle
  stats.json                       划分统计

不复制图片，只生成路径列表，节省 2GB+ 磁盘。

用法：
    python ml/scripts/prepare_cyclist_dataset.py
"""

from __future__ import annotations

import json
import random
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SOURCE = PROJECT_ROOT / "ml" / "datasets" / "cyclist_raw"
OUT = PROJECT_ROOT / "ml" / "datasets" / "cyclist"


def count_boxes(label_path: Path) -> int:
    if not label_path.exists():
        return 0
    return sum(1 for line in label_path.read_text(encoding="utf-8").splitlines() if line.strip())


def main() -> None:
    images = sorted((SOURCE / "images").glob("*.jpg"))
    if not images:
        raise SystemExit(f"找不到图片：{SOURCE / 'images'}")

    random.Random(42).shuffle(images)
    total = len(images)
    test_count = int(total * 0.1)
    val_count = int(total * 0.1)
    splits = {
        "test": images[:test_count],
        "val": images[test_count : test_count + val_count],
        "train": images[test_count + val_count :],
    }

    OUT.mkdir(parents=True, exist_ok=True)
    stats = {}
    for split, files in splits.items():
        txt_path = OUT / f"{split}.txt"
        txt_path.write_text(
            "\n".join(path.as_posix() for path in files) + "\n", encoding="utf-8"
        )
        boxes = sum(
            count_boxes(SOURCE / "labels" / f"{path.stem}.txt") for path in files
        )
        empty = sum(
            1
            for path in files
            if count_boxes(SOURCE / "labels" / f"{path.stem}.txt") == 0
        )
        stats[split] = {"images": len(files), "boxes": boxes, "empty": empty}
        print(f"[写入] {split}: {len(files)} 张 / {boxes} 个框 / {empty} 张背景")

    yaml_text = (
        f"path: {SOURCE.as_posix()}\n"
        f"train: {(OUT / 'train.txt').as_posix()}\n"
        f"val: {(OUT / 'val.txt').as_posix()}\n"
        f"test: {(OUT / 'test.txt').as_posix()}\n"
        "names:\n"
        "  0: bicycle\n"
    )
    (OUT / "data.yaml").write_text(yaml_text, encoding="utf-8")
    (OUT / "stats.json").write_text(
        json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"[完成] {OUT / 'data.yaml'}")


if __name__ == "__main__":
    main()

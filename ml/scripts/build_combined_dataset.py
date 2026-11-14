"""合并 COCO 自行车子集与骑行者数据集，生成混合训练清单。

Windows 下 Ultralytics 用 os.sep 把 /images/ 替换成 /labels/，
所以 txt 里必须写反斜杠路径，否则找不到标签。

用法：python ml/scripts/build_combined_dataset.py
"""

from __future__ import annotations

import json
import random
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATASETS = PROJECT_ROOT / "ml" / "datasets"
COCO = DATASETS / "bicycle"
CYCLIST = DATASETS / "cyclist_raw"
OUT = DATASETS / "combined"


def pairs(image_dir: Path, label_dir: Path) -> list[tuple[Path, Path]]:
    return [
        (image, label_dir / f"{image.stem}.txt")
        for image in sorted(image_dir.glob("*.jpg"))
    ]


def count_boxes(items: list[tuple[Path, Path]]) -> int:
    total = 0
    for _image, label in items:
        if label.exists():
            total += sum(1 for line in label.read_text().splitlines() if line.strip())
    return total


def main() -> None:
    coco_train = pairs(COCO / "images" / "train", COCO / "labels" / "train")
    coco_val = pairs(COCO / "images" / "val", COCO / "labels" / "val")
    coco_test = pairs(COCO / "images" / "test", COCO / "labels" / "test")

    cyclist_all = pairs(CYCLIST / "images", CYCLIST / "labels")
    random.Random(42).shuffle(cyclist_all)
    n = len(cyclist_all)
    test_n = int(n * 0.1)
    val_n = int(n * 0.1)
    cyclist_test = cyclist_all[:test_n]
    cyclist_val = cyclist_all[test_n : test_n + val_n]
    cyclist_train = cyclist_all[test_n + val_n :]

    splits = {
        "train": coco_train + cyclist_train,
        "val": coco_val + cyclist_val,
        "test": coco_test + cyclist_test,
    }

    OUT.mkdir(parents=True, exist_ok=True)
    stats: dict[str, dict] = {}
    for split, items in splits.items():
        lines = []
        for image, label in items:
            if not label.exists():
                raise SystemExit(f"缺少标签：{label}")
            lines.append(str(image.resolve()))
        (OUT / f"{split}.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
        stats[split] = {
            "images": len(items),
            "boxes": count_boxes(items),
            "coco_images": sum(1 for image, _ in items if "bicycle" in image.as_posix()),
        }
        print(f"[写入] {split}: {len(items)} 张 / {stats[split]['boxes']} 框")

    yaml_text = (
        f"path: {OUT.as_posix()}\n"
        "train: train.txt\n"
        "val: val.txt\n"
        "test: test.txt\n"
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

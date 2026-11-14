"""把 COCO 2017 的自行车标注转换成 YOLO 格式数据集。

用法：
    # val2017 -> test 集（用于最终评估）
    python ml/scripts/prepare_coco_bicycle.py --source val2017

    # train2017 -> train/val（9:1）
    python ml/scripts/prepare_coco_bicycle.py --source train2017

输出结构：
    ml/datasets/bicycle/
        images/{train,val,test}/*.jpg
        labels/{train,val,test}/*.txt
        data.yaml
        stats.json

说明：
- 只保留 category_id=2（bicycle）且 iscrowd=0 的标注；
- COCO 的 bbox 是绝对像素 [x, y, w, h]，转成 YOLO 归一化 [cx, cy, w, h]；
- 图片直接从 zip 按需读取，不解压全部 18GB。
"""

from __future__ import annotations

import argparse
import json
import random
import zipfile
from collections import defaultdict
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DOWNLOADS = PROJECT_ROOT / "ml" / "datasets" / "downloads"
DEFAULT_OUT = PROJECT_ROOT / "ml" / "datasets" / "bicycle"
BICYCLE_CATEGORY_ID = 2  # COCO: 1=person, 2=bicycle, 3=car ...


def load_coco(annotation_path: Path) -> dict:
    print(f"[读取] {annotation_path}")
    with open(annotation_path, encoding="utf-8") as f:
        return json.load(f)


def group_annotations(coco: dict) -> tuple[dict[int, dict], dict[int, list[list[float]]]]:
    """返回 (image_id -> image 信息, image_id -> 自行车 bbox 列表)。"""
    images = {img["id"]: img for img in coco["images"]}
    boxes: dict[int, list[list[float]]] = defaultdict(list)
    skipped_crowd = 0
    for ann in coco["annotations"]:
        if ann["category_id"] != BICYCLE_CATEGORY_ID:
            continue
        if ann.get("iscrowd", 0):
            skipped_crowd += 1
            continue
        boxes[ann["image_id"]].append(ann["bbox"])
    if skipped_crowd:
        print(f"[跳过] iscrowd=1 的标注：{skipped_crowd} 个")
    return images, boxes


def bbox_to_yolo(bbox: list[float], width: int, height: int) -> tuple[float, float, float, float] | None:
    """COCO 绝对坐标 [x,y,w,h] -> YOLO 归一化 (cx,cy,w,h)，无效框返回 None。"""
    x, y, bw, bh = bbox
    x1 = max(0.0, float(x))
    y1 = max(0.0, float(y))
    x2 = min(float(width), float(x + bw))
    y2 = min(float(height), float(y + bh))
    if x2 - x1 < 1.0 or y2 - y1 < 1.0:
        return None
    return (
        (x1 + x2) / 2.0 / width,
        (y1 + y2) / 2.0 / height,
        (x2 - x1) / width,
        (y2 - y1) / height,
    )


def extract_image(zf: zipfile.ZipFile, file_name: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    with zf.open(file_name) as src, open(dest, "wb") as dst:
        dst.write(src.read())


def write_split(
    split: str,
    image_ids: list[int],
    images: dict[int, dict],
    boxes: dict[int, list[list[float]]],
    zf: zipfile.ZipFile,
    out_dir: Path,
    zip_prefix: str,
) -> dict:
    img_dir = out_dir / "images" / split
    lbl_dir = out_dir / "labels" / split
    img_dir.mkdir(parents=True, exist_ok=True)
    lbl_dir.mkdir(parents=True, exist_ok=True)

    written_images = 0
    written_boxes = 0
    skipped_boxes = 0

    for image_id in image_ids:
        meta = images[image_id]
        width, height = meta["width"], meta["height"]
        lines = []
        for bbox in boxes[image_id]:
            converted = bbox_to_yolo(bbox, width, height)
            if converted is None:
                skipped_boxes += 1
                continue
            cx, cy, nw, nh = converted
            lines.append(f"0 {cx:.6f} {cy:.6f} {nw:.6f} {nh:.6f}")
        if not lines:
            continue

        stem = Path(meta["file_name"]).stem
        extract_image(zf, f"{zip_prefix}{meta['file_name']}", img_dir / f"{stem}.jpg")
        (lbl_dir / f"{stem}.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
        written_images += 1
        written_boxes += len(lines)

    print(
        f"[写入] {split}: {written_images} 张图 / {written_boxes} 个框"
        f"（丢弃无效框 {skipped_boxes} 个）"
    )
    return {
        "split": split,
        "images": written_images,
        "boxes": written_boxes,
        "skipped_boxes": skipped_boxes,
    }


def write_data_yaml(out_dir: Path) -> None:
    yaml_text = (
        f"path: {out_dir.as_posix()}\n"
        "train: images/train\n"
        "val: images/val\n"
        "test: images/test\n"
        "names:\n"
        "  0: bicycle\n"
    )
    (out_dir / "data.yaml").write_text(yaml_text, encoding="utf-8")
    print(f"[写入] {out_dir / 'data.yaml'}")


def main() -> None:
    parser = argparse.ArgumentParser(description="COCO 2017 -> YOLO 自行车数据集")
    parser.add_argument("--source", choices=["val2017", "train2017"], required=True)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--val-ratio", type=float, default=0.1, help="train2017 划分验证集比例")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--limit", type=int, default=0, help="仅调试用：最多处理多少张图")
    args = parser.parse_args()

    ann_path = DOWNLOADS / "annotations" / f"instances_{args.source}.json"
    zip_path = DOWNLOADS / f"{args.source}.zip"
    if not ann_path.exists():
        raise SystemExit(f"缺少标注文件：{ann_path}\n请先运行 download_coco.py")
    if not zip_path.exists():
        raise SystemExit(f"缺少图片压缩包：{zip_path}\n请先运行 download_coco.py")

    coco = load_coco(ann_path)
    images, boxes = group_annotations(coco)
    positive_ids = sorted(boxes.keys())
    if args.limit:
        positive_ids = positive_ids[: args.limit]
    print(f"[统计] {args.source} 含自行车的图片：{len(positive_ids)} 张")

    zip_prefix = f"{args.source}/"
    stats = []
    with zipfile.ZipFile(zip_path) as zf:
        if args.source == "val2017":
            stats.append(
                write_split("test", positive_ids, images, boxes, zf, args.out, zip_prefix)
            )
        else:
            random.Random(args.seed).shuffle(positive_ids)
            val_count = max(1, int(len(positive_ids) * args.val_ratio))
            val_ids = positive_ids[:val_count]
            train_ids = positive_ids[val_count:]
            stats.append(
                write_split("train", train_ids, images, boxes, zf, args.out, zip_prefix)
            )
            stats.append(
                write_split("val", val_ids, images, boxes, zf, args.out, zip_prefix)
            )

    write_data_yaml(args.out)
    stats_path = args.out / "stats.json"
    existing = {}
    if stats_path.exists():
        existing = json.loads(stats_path.read_text(encoding="utf-8"))
    existing.update({item["split"]: item for item in stats})
    stats_path.write_text(json.dumps(existing, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[完成] 统计写入 {stats_path}")


if __name__ == "__main__":
    main()

"""从 HuggingFace 镜像的 COCO parquet 提取自行车子集，转成 YOLO 格式。

为什么不用 COCO 官方 zip：
- 官方 images.cocodataset.org 在国内实测只有约 12KB/s；
- hf-mirror.com 实测约 25MB/s，且 parquet 可以按 shard 处理，不用一次占 18GB 磁盘。

数据格式（detection-datasets/coco）：
- image.bytes：JPEG 图片二进制；
- width / height：图片尺寸；
- objects.category：0 起算的 COCO 类别（0=person, 1=bicycle, 2=car ...）；
- objects.bbox：[x1, y1, x2, y2] 绝对像素坐标（已实测无越界）。

用法：
    # val 两个 shard -> test 集
    python ml/scripts/prepare_hf_coco_bicycle.py --source val

    # train 40 个 shard -> train/val（逐 shard 下载、处理、删除，省磁盘）
    python ml/scripts/prepare_hf_coco_bicycle.py --source train --delete-shards

    # 先拿 2 个 shard 快速验证
    python ml/scripts/prepare_hf_coco_bicycle.py --source train --limit-shards 2
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import urllib.request
from collections import defaultdict
from pathlib import Path

import pyarrow.parquet as pq

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DOWNLOAD_DIR = PROJECT_ROOT / "ml" / "datasets" / "downloads" / "hf-coco"
DEFAULT_OUT = PROJECT_ROOT / "ml" / "datasets" / "bicycle"
TREE_URL = "https://hf-mirror.com/api/datasets/detection-datasets/coco/tree/main/data"
FILE_BASE = "https://hf-mirror.com/datasets/detection-datasets/coco/resolve/main/"
BICYCLE_CATEGORY = 1  # 0 起算：0=person, 1=bicycle


def list_shards(split: str) -> list[str]:
    with urllib.request.urlopen(TREE_URL, timeout=30) as resp:
        items = json.load(resp)
    shards = sorted(
        item["path"]
        for item in items
        if item["path"].startswith(f"data/{split}-") and item["path"].endswith(".parquet")
    )
    if not shards:
        raise SystemExit(f"没有找到 {split} 的 parquet 文件")
    return shards


def download_shard(path: str) -> Path:
    local = DOWNLOAD_DIR / Path(path).name
    if local.exists():
        return local
    DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
    part = local.with_name(local.name + ".part")
    cmd = ["curl", "-L", "--fail", "--retry", "3", "-C", "-", "-o", str(part), FILE_BASE + path]
    print(f"[下载] {path}")
    result = subprocess.run(cmd)
    if result.returncode != 0:
        raise SystemExit(f"下载失败：{path}")
    part.replace(local)
    return local


def convert_box(bbox: list[float], width: int, height: int) -> tuple[float, float, float, float] | None:
    x1, y1, x2, y2 = (float(v) for v in bbox)
    x1, y1 = max(0.0, x1), max(0.0, y1)
    x2, y2 = min(float(width), x2), min(float(height), y2)
    if x2 - x1 < 1.0 or y2 - y1 < 1.0:
        return None
    return (
        (x1 + x2) / 2.0 / width,
        (y1 + y2) / 2.0 / height,
        (x2 - x1) / width,
        (y2 - y1) / height,
    )


def process_shard(shard: Path, source: str, out_dir: Path, val_mod: int) -> dict:
    counters = defaultdict(lambda: {"images": 0, "boxes": 0})
    parquet = pq.ParquetFile(shard)
    rows = 0
    for batch in parquet.iter_batches(
        batch_size=64,
        columns=["image_id", "image", "width", "height", "objects"],
    ):
        for row in batch.to_pylist():
            rows += 1
            objects = row["objects"]
            boxes = [
                bbox
                for category, bbox in zip(objects["category"], objects["bbox"])
                if category == BICYCLE_CATEGORY
            ]
            if not boxes:
                continue

            width, height = int(row["width"]), int(row["height"])
            lines = []
            for bbox in boxes:
                converted = convert_box(bbox, width, height)
                if converted is None:
                    continue
                cx, cy, nw, nh = converted
                lines.append(f"0 {cx:.6f} {cy:.6f} {nw:.6f} {nh:.6f}")
            if not lines:
                continue

            if source == "val":
                split = "test"
            else:
                split = "val" if int(row["image_id"]) % val_mod == 0 else "train"

            image_id = str(row["image_id"])
            image_dir = out_dir / "images" / split
            label_dir = out_dir / "labels" / split
            image_dir.mkdir(parents=True, exist_ok=True)
            label_dir.mkdir(parents=True, exist_ok=True)
            (image_dir / f"{image_id}.jpg").write_bytes(row["image"]["bytes"])
            (label_dir / f"{image_id}.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
            counters[split]["images"] += 1
            counters[split]["boxes"] += len(lines)

        if rows % 2000 == 0:
            print(f"  ...已扫描 {rows} 行", flush=True)
    print(f"[完成] {shard.name}: 扫描 {rows} 行 -> {dict(counters)}", flush=True)
    return dict(counters)


def write_data_yaml(out_dir: Path) -> None:
    text = (
        f"path: {out_dir.as_posix()}\n"
        "train: images/train\n"
        "val: images/val\n"
        "test: images/test\n"
        "names:\n"
        "  0: bicycle\n"
    )
    (out_dir / "data.yaml").write_text(text, encoding="utf-8")
    print(f"[写入] {out_dir / 'data.yaml'}")


def main() -> None:
    parser = argparse.ArgumentParser(description="HF COCO parquet -> YOLO 自行车数据集")
    parser.add_argument("--source", choices=["val", "train"], required=True)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--val-mod", type=int, default=10, help="image_id %% val_mod == 0 进验证集")
    parser.add_argument("--limit-shards", type=int, default=0, help="只处理前 N 个 shard，调试用")
    parser.add_argument("--delete-shards", action="store_true", help="处理完删除 parquet，节省磁盘")
    args = parser.parse_args()

    shards = list_shards(args.source)
    if args.limit_shards:
        shards = shards[: args.limit_shards]
    print(f"[计划] {args.source}: {len(shards)} 个 shard")

    total = defaultdict(lambda: {"images": 0, "boxes": 0})
    for path in shards:
        local = download_shard(path)
        counts = process_shard(local, args.source, args.out, args.val_mod)
        for split, values in counts.items():
            total[split]["images"] += values["images"]
            total[split]["boxes"] += values["boxes"]
        if args.delete_shards:
            local.unlink(missing_ok=True)
            print(f"[删除] {local.name}")

    write_data_yaml(args.out)
    stats_path = args.out / "stats.json"
    existing = json.loads(stats_path.read_text(encoding="utf-8")) if stats_path.exists() else {}
    existing[args.source] = dict(total)
    stats_path.write_text(json.dumps(existing, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n[汇总] {args.source}: {dict(total)}")
    print(f"[统计] {stats_path}")


if __name__ == "__main__":
    main()

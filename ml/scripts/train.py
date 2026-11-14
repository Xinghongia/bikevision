"""YOLO26 自行车微调训练。

用法：
    python ml/scripts/train.py --epochs 100 --batch 16

显存不够时：
    python ml/scripts/train.py --batch 8 --imgsz 512
"""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path

from ultralytics import YOLO

PROJECT_ROOT = Path(__file__).resolve().parents[2]
WEIGHTS = PROJECT_ROOT / "ml" / "weights"
DATA_YAML = PROJECT_ROOT / "ml" / "datasets" / "bicycle" / "data.yaml"
RUNS_DIR = PROJECT_ROOT / "ml" / "runs"


def main() -> None:
    parser = argparse.ArgumentParser(description="YOLO26 自行车微调")
    parser.add_argument("--weights", default=str(WEIGHTS / "yolo26n.pt"))
    parser.add_argument("--data", default=str(DATA_YAML))
    parser.add_argument("--epochs", type=int, default=100)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--batch", type=int, default=16)
    parser.add_argument("--device", default="0", help="0=第一块 GPU，cpu=CPU")
    parser.add_argument("--workers", type=int, default=2, help="Windows 报错时改成 0")
    parser.add_argument(
        "--cache",
        choices=["none", "ram", "disk"],
        default="none",
        help="ram 快但占内存；大数据集用 none/disk",
    )
    parser.add_argument("--fraction", type=float, default=1.0, help="只训练一部分数据，调试用")
    parser.add_argument("--patience", type=int, default=20)
    parser.add_argument("--name", default="bicycle_yolo26n")
    args = parser.parse_args()

    if not Path(args.weights).exists():
        raise SystemExit(f"找不到预训练权重：{args.weights}")
    if not Path(args.data).exists():
        raise SystemExit(f"找不到数据配置：{args.data}\n请先运行 prepare_hf_coco_bicycle.py")

    model = YOLO(args.weights)
    model.train(
        data=args.data,
        epochs=args.epochs,
        imgsz=args.imgsz,
        batch=args.batch,
        device=args.device,
        workers=args.workers,
        amp=True,
        cache=False if args.cache == "none" else args.cache,
        fraction=args.fraction,
        optimizer="AdamW",
        lr0=0.001,
        patience=args.patience,
        mosaic=0.5,
        close_mosaic=10,
        project=str(RUNS_DIR),
        name=args.name,
        seed=0,
        exist_ok=True,
    )

    best = RUNS_DIR / args.name / "weights" / "best.pt"
    if best.exists():
        target = WEIGHTS / f"{args.name}_best.pt"
        shutil.copy2(best, target)
        print(f"\n[完成] best.pt 已复制到：{target}")
        print("后端切换模型：POST /api/models/{name}/activate")


if __name__ == "__main__":
    main()

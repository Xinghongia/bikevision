"""在 test 集上评估微调模型，并把指标保存为 JSON。

用法：
    python ml/scripts/evaluate.py --weights ml/weights/bicycle_yolo26n_best.pt
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from ultralytics import YOLO

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_YAML = PROJECT_ROOT / "ml" / "datasets" / "bicycle" / "data.yaml"
RUNS_DIR = PROJECT_ROOT / "ml" / "runs"


def main() -> None:
    parser = argparse.ArgumentParser(description="test 集评估")
    parser.add_argument("--weights", required=True)
    parser.add_argument("--data", default=str(DATA_YAML))
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--batch", type=int, default=16)
    parser.add_argument("--device", default="0")
    parser.add_argument("--split", default="test", help="test / val / train")
    parser.add_argument("--name", default="eval_test")
    args = parser.parse_args()

    model = YOLO(args.weights)
    metrics = model.val(
        data=args.data,
        split=args.split,
        imgsz=args.imgsz,
        batch=args.batch,
        device=args.device,
        project=str(RUNS_DIR),
        name=args.name,
        exist_ok=True,
    )

    results = {key: float(value) for key, value in metrics.results_dict.items()}
    results["fitness"] = float(metrics.fitness)
    out = RUNS_DIR / f"{args.name}_metrics.json"
    out.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"\n=== {args.split} 集指标 ===")
    for key, value in results.items():
        print(f"{key}: {value:.4f}")
    print(f"\n已保存：{out}")


if __name__ == "__main__":
    main()

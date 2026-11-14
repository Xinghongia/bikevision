"""把一次训练的配置、数据和指标汇总成 Markdown，避免手填数字。

用法：
    python ml/scripts/summarize_training.py --run ml/runs/cyclist_yolo26n

读取：
    <run>/args.yaml        训练参数
    <run>/results.csv      每个 epoch 的指标
    ml/datasets/cyclist/stats.json  数据划分统计
输出：
    <run>/summary.md
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def load_results(path: Path) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = []
        for row in reader:
            rows.append({key.strip(): value.strip() for key, value in row.items()})
    return rows


def fmt_seconds(seconds: float) -> str:
    total = int(float(seconds))
    hours, rest = divmod(total, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours}h {minutes}m {secs}s"


def main() -> None:
    parser = argparse.ArgumentParser(description="汇总训练结果")
    parser.add_argument("--run", default=str(PROJECT_ROOT / "ml" / "runs" / "cyclist_yolo26n"))
    parser.add_argument(
        "--data-stats", default=str(PROJECT_ROOT / "ml" / "datasets" / "cyclist" / "stats.json")
    )
    args = parser.parse_args()

    run_dir = Path(args.run)
    results_path = run_dir / "results.csv"
    args_path = run_dir / "args.yaml"
    if not results_path.exists():
        raise SystemExit(f"找不到 {results_path}，训练可能还没结束")

    rows = load_results(results_path)
    best = max(rows, key=lambda row: float(row.get("metrics/mAP50-95(B)", 0)))
    last = rows[-1]
    config = {}
    if args_path.exists():
        config = yaml.safe_load(args_path.read_text(encoding="utf-8")) or {}

    stats = {}
    stats_path = Path(args.data_stats)
    if stats_path.exists():
        stats = json.loads(stats_path.read_text(encoding="utf-8"))

    duration = "未知"
    if rows and "time" in rows[0]:
        duration = fmt_seconds(float(last["time"]))

    lines = []
    lines.append("# 训练结果汇总\n")
    lines.append(f"- 运行目录：`{run_dir.as_posix()}`")
    lines.append(f"- 训练轮数：{len(rows)} / {config.get('epochs', '?')}")
    lines.append(f"- 训练总耗时：{duration}")
    lines.append(f"- 最佳 epoch：{best.get('epoch', '?')}")
    lines.append("")

    if stats:
        lines.append("## 数据划分\n")
        lines.append("| split | 图片 | 框 | 背景图 |")
        lines.append("|---|---:|---:|---:|")
        for split in ("train", "val", "test"):
            if split in stats:
                item = stats[split]
                lines.append(
                    f"| {split} | {item['images']} | {item['boxes']} | {item['empty']} |"
                )
        lines.append("")

    keys = [
        ("epochs", "epochs"),
        ("batch", "batch"),
        ("imgsz", "imgsz"),
        ("optimizer", "optimizer"),
        ("lr0", "lr0"),
        ("device", "device"),
        ("workers", "workers"),
        ("amp", "amp"),
        ("fraction", "fraction"),
        ("patience", "patience"),
        ("mosaic", "mosaic"),
        ("close_mosaic", "close_mosaic"),
        ("model", "预训练权重"),
        ("data", "data.yaml"),
    ]
    lines.append("## 训练参数\n")
    lines.append("| 参数 | 值 |")
    lines.append("|---|---|")
    for key, label in keys:
        if key in config:
            lines.append(f"| {label} | `{config[key]}` |")
    lines.append("")

    metric_keys = [
        ("metrics/precision(B)", "Precision"),
        ("metrics/recall(B)", "Recall"),
        ("metrics/mAP50(B)", "mAP50"),
        ("metrics/mAP50-95(B)", "mAP50-95"),
    ]
    lines.append("## 最佳 epoch 指标（val）\n")
    lines.append("| 指标 | 值 |")
    lines.append("|---|---:|")
    for key, label in metric_keys:
        lines.append(f"| {label} | {float(best.get(key, 0)):.4f} |")
    lines.append("")

    lines.append("## 最后 5 个 epoch\n")
    header = "| epoch | " + " | ".join(label for _, label in metric_keys) + " |"
    lines.append(header)
    lines.append("|---:|" + "---:|" * len(metric_keys))
    for row in rows[-5:]:
        values = " | ".join(f"{float(row.get(key, 0)):.4f}" for key, _ in metric_keys)
        lines.append(f"| {row.get('epoch', '?')} | {values} |")
    lines.append("")

    lines.append("## 产物\n")
    for name in (
        "weights/best.pt",
        "weights/last.pt",
        "results.csv",
        "confusion_matrix.png",
        "BoxPR_curve.png",
        "results.png",
    ):
        path = run_dir / name
        lines.append(f"- `{path.as_posix()}` {'存在' if path.exists() else '缺失'}")
    lines.append("")

    out = run_dir / "summary.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    print(f"\n已保存：{out}")


if __name__ == "__main__":
    main()

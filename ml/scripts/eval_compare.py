"""基线（COCO 预训练）vs 微调模型，在同一 test 集上做公平对比。

为什么不能直接各跑一遍 model.val：
- 预训练模型是 80 类，bicycle 的类别编号是 1；
- 微调模型是单类，bicycle 编号是 0；
- 两边直接算指标会把其他 79 类也算进去。
本脚本只保留 bicycle，按统一 IoU=0.5 匹配，计算 P/R/F1/AP@0.5。

用法：
    python ml/scripts/eval_compare.py \
        --baseline ml/weights/yolo26n.pt \
        --finetuned ml/weights/bicycle_yolo26n_best.pt
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import cv2
from ultralytics import YOLO

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATASET = PROJECT_ROOT / "ml" / "datasets" / "bicycle"
RUNS_DIR = PROJECT_ROOT / "ml" / "runs"


def load_gt(label_path: Path, width: int, height: int) -> list[list[float]]:
    boxes = []
    if not label_path.exists():
        return boxes
    for line in label_path.read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if len(parts) != 5:
            continue
        _, cx, cy, w, h = (float(v) for v in parts)
        boxes.append(
            [
                (cx - w / 2) * width,
                (cy - h / 2) * height,
                (cx + w / 2) * width,
                (cy + h / 2) * height,
            ]
        )
    return boxes


def iou(a: list[float], b: list[float]) -> float:
    x1, y1 = max(a[0], b[0]), max(a[1], b[1])
    x2, y2 = min(a[2], b[2]), min(a[3], b[3])
    inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    area_a = max(0.0, a[2] - a[0]) * max(0.0, a[3] - a[1])
    area_b = max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])
    union = area_a + area_b - inter
    return inter / union if union > 0 else 0.0


def match_image(
    preds: list[tuple[list[float], float]], gts: list[list[float]], iou_thr: float = 0.5
) -> tuple[list[float], list[float], int]:
    """贪心匹配，返回 (TP 的置信度列表, FP 的置信度列表, FN 数量)。"""
    matched = [False] * len(gts)
    tp: list[float] = []
    fp: list[float] = []
    for box, conf in sorted(preds, key=lambda item: -item[1]):
        best_iou = 0.0
        best_index = -1
        for index, gt in enumerate(gts):
            if matched[index]:
                continue
            value = iou(box, gt)
            if value > best_iou:
                best_iou = value
                best_index = index
        if best_iou >= iou_thr:
            matched[best_index] = True
            tp.append(conf)
        else:
            fp.append(conf)
    return tp, fp, len(gts) - sum(matched)


def average_precision(tp_confs: list[float], fp_confs: list[float], n_gt: int) -> float:
    if n_gt == 0:
        return 0.0
    items = [(conf, 1) for conf in tp_confs] + [(conf, 0) for conf in fp_confs]
    items.sort(key=lambda item: -item[0])
    tp_cum = 0
    fp_cum = 0
    recalls = [0.0]
    precisions = [1.0]
    for _, is_tp in items:
        tp_cum += is_tp
        fp_cum += 1 - is_tp
        recalls.append(tp_cum / n_gt)
        precisions.append(tp_cum / (tp_cum + fp_cum))
    for i in range(len(precisions) - 2, -1, -1):
        precisions[i] = max(precisions[i], precisions[i + 1])
    return sum(
        (recalls[i + 1] - recalls[i]) * precisions[i + 1] for i in range(len(recalls) - 1)
    )


def evaluate_model(model_path: str, images: list[Path], labels_dir: Path) -> dict:
    model = YOLO(model_path)
    bike_ids = [index for index, name in model.names.items() if name.lower() == "bicycle"]
    tp_confs: list[float] = []
    fp_confs: list[float] = []
    fn_total = 0
    gt_total = 0
    tp_at_25 = 0
    fp_at_25 = 0
    elapsed = 0.0

    for image_path in images:
        image = cv2.imread(str(image_path))
        if image is None:
            continue
        height, width = image.shape[:2]
        gt_boxes = load_gt(labels_dir / f"{image_path.stem}.txt", width, height)
        gt_total += len(gt_boxes)

        started = time.perf_counter()
        result = model.predict(
            source=image, conf=0.001, iou=0.7, imgsz=640, device=0, verbose=False
        )[0]
        elapsed += time.perf_counter() - started

        preds = []
        for box in result.boxes:
            if int(box.cls.item()) not in bike_ids:
                continue
            preds.append(([float(v) for v in box.xyxy[0].tolist()], float(box.conf.item())))

        tp, fp, fn = match_image(preds, gt_boxes)
        tp_confs.extend(tp)
        fp_confs.extend(fp)
        fn_total += fn
        tp_at_25 += sum(1 for conf in tp if conf >= 0.25)
        fp_at_25 += sum(1 for conf in fp if conf >= 0.25)

    precision = tp_at_25 / (tp_at_25 + fp_at_25) if tp_at_25 + fp_at_25 else 0.0
    recall = tp_at_25 / (tp_at_25 + fn_total) if tp_at_25 + fn_total else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "model": Path(model_path).stem,
        "images": len(images),
        "gt_boxes": gt_total,
        "precision@0.25": round(precision, 4),
        "recall@0.25": round(recall, 4),
        "f1@0.25": round(f1, 4),
        "ap50": round(average_precision(tp_confs, fp_confs, gt_total), 4),
        "avg_infer_ms": round(elapsed / max(1, len(images)) * 1000, 2),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="基线与微调模型对比")
    parser.add_argument("--baseline", default=str(PROJECT_ROOT / "ml" / "weights" / "yolo26n.pt"))
    parser.add_argument(
        "--finetuned", default=str(PROJECT_ROOT / "ml" / "weights" / "cyclist_yolo26n_best.pt")
    )
    parser.add_argument("--images-dir", default=str(DATASET / "images" / "test"))
    parser.add_argument("--labels-dir", default=str(DATASET / "labels" / "test"))
    parser.add_argument("--list", default=None, help="图片路径列表，如 cyclist/test.txt")
    args = parser.parse_args()

    if args.list:
        images = [
            Path(line.strip())
            for line in Path(args.list).read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
    else:
        images = sorted(Path(args.images_dir).glob("*.jpg"))
    if not images:
        raise SystemExit("测试集为空，请先准备数据集")
    labels_dir = Path(args.labels_dir)

    print(f"[对比] test 图片：{len(images)} 张")
    baseline = evaluate_model(args.baseline, images, labels_dir)
    finetuned = evaluate_model(args.finetuned, images, labels_dir)

    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    out = RUNS_DIR / "compare.json"
    out.write_text(
        json.dumps({"baseline": baseline, "finetuned": finetuned}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    header = f"{'模型':<24}{'P@0.25':>8}{'R@0.25':>8}{'F1':>8}{'AP50':>8}{'ms/图':>8}"
    print("\n" + header)
    print("-" * len(header))
    for item in (baseline, finetuned):
        print(
            f"{item['model']:<24}{item['precision@0.25']:>8.3f}"
            f"{item['recall@0.25']:>8.3f}{item['f1@0.25']:>8.3f}"
            f"{item['ap50']:>8.3f}{item['avg_infer_ms']:>8.1f}"
        )
    print(f"\n结果已保存：{out}")


if __name__ == "__main__":
    main()

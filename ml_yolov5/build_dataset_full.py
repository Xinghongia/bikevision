"""按全量人工打标结果（labeling/labels_final.json）生成 YOLOv5 数据集。

用途：把 Kaggle samuelayman/bicycle 的 971 张原始街景 + 1825 个框，
用人工打标的 2 类结果（0=mountain_bike 山地车，1=road_city_bike 公路/城市车），
整理成 YOLOv5 能直接训练的 YOLO 格式数据集。

特点：
- 使用全部 971 张原图、1825 个框（不裁图、不丢图、不筛框）。
- 按「图片」分层划分 train/val/test = 7:2:1（固定随机种子 seed=0，可复现）：
  含山地车的图片单独分层（保证 val/test 里也有山地车），其余图片也按 7:2:1。
- 输出：ml_yolov5/dataset/{images,labels}/{train,val,test}/、data.yaml、manifest.csv、stats.json

用法（项目根目录）：
    .venv/Scripts/python.exe ml_yolov5/build_dataset_full.py
注意：每次运行都会先删掉旧的 ml_yolov5/dataset/ 再整体重建。
"""
from __future__ import annotations

import csv
import json
import random
import shutil
from collections import defaultdict
from pathlib import Path

# ---------- 路径与常量 ----------
HERE = Path(__file__).resolve().parent            # ml_yolov5/ 目录
RAW = HERE / "raw" / "samuel_bicycle" / "bicycle"  # 原始 971 张 jpg + labels/ 原始标签
LAB = HERE / "labeling"                           # 人工打标材料（boxes.json / labels_final.json）
OUT = HERE / "dataset"                            # 输出的 YOLOv5 数据集目录
NAMES = ["mountain_bike", "road_city_bike"]       # 类别 0 / 1 的名称（与 data.yaml 的 names 一致）
SPLITS = ("train", "val", "test")                 # 三个划分，顺序固定用于后续排序输出
SEED = 0                                          # 随机种子：保证每次划分结果完全一样


def split_group(files: list[str], rng: random.Random) -> dict[str, list[str]]:
    """把一组图片按约 7:2:1 的比例随机切成 train / val / test。

    入参 files 是同一层（例如「含山地车的图片」或「不含山地车的图片」）的文件名列表；
    先排序再 shuffle，保证结果只取决于 rng 的种子；每个 split 至少 1 张。
    """
    files = sorted(files)
    rng.shuffle(files)
    n = len(files)
    n_test = max(1, round(0.1 * n))                 # 10% 作 test（至少 1 张）
    n_val = max(1, round(0.2 * n))                  # 20% 作 val（至少 1 张）
    return {
        "test": files[:n_test],
        "val": files[n_test:n_test + n_val],
        "train": files[n_test + n_val:],            # 剩下的约 70% 作 train
    }


def main() -> None:
    # 1) 读打标结果：boxes.json 是 1825 个框（含 id/图片/坐标），
    #    labels_final.json 是「框 id -> 类别(0/1)」的映射
    boxes = json.loads((LAB / "boxes.json").read_text(encoding="utf-8"))
    labels = json.loads((LAB / "labels_final.json").read_text(encoding="utf-8"))

    # 2) 按图片把框分组：by_img[图片名] = [{cls, cx, cy, w, h}, ...]
    #    类别来自人工打标 labels_final；坐标已是归一化到 0~1 的 YOLO 格式
    by_img: dict[str, list[dict]] = defaultdict(list)
    for b in boxes:
        cls = int(labels[str(b["id"])])
        by_img[b["image"]].append({"cls": cls, "cx": b["cx"], "cy": b["cy"], "w": b["w"], "h": b["h"]})

    # 3) 收集原始目录里的全部图片，并校验「每张图都有框记录」
    all_imgs = sorted(p.name for p in RAW.glob("*.jpg"))
    missing = [im for im in all_imgs if im not in by_img]
    if missing:
        raise SystemExit(f"有图片没有框记录：{missing[:5]}")

    # 4) 按「图片是否包含山地车」分成两组，各自独立按 7:2:1 划分后合并成 图片->split 的分配表。
    #    这样 val/test 中也会包含山地车图片，避免稀有类在验证集里完全消失。
    has_mtn = [im for im in all_imgs if any(x["cls"] == 0 for x in by_img[im])]
    no_mtn = [im for im in all_imgs if im not in set(has_mtn)]
    rng = random.Random(SEED)
    assign: dict[str, str] = {}
    for sp, fs in split_group(has_mtn, rng).items():
        for im in fs:
            assign[im] = sp
    for sp, fs in split_group(no_mtn, rng).items():
        for im in fs:
            assign[im] = sp

    # 5) 清空旧的 output 目录并创建 images/ 与 labels/ 下的 train/val/test 子目录
    if OUT.exists():
        shutil.rmtree(OUT)
    for sp in SPLITS:
        (OUT / "images" / sp).mkdir(parents=True)
        (OUT / "labels" / sp).mkdir(parents=True)

    # 6) 逐图写出：
    #    - 原图原样 copy 到 images/<split>/<原名>.jpg（不裁切、不改尺寸）
    #    - 该图的所有框写成同名 txt，每行「类别 cx cy w h」（浮点保留 6 位）
    #    - 同时记录一行 manifest（供后面写 manifest.csv 和统计）
    rows = []
    for im in all_imgs:
        sp = assign[im]
        shutil.copy2(RAW / im, OUT / "images" / sp / im)
        stem = Path(im).stem
        lines = [f"{x['cls']} {x['cx']:.6f} {x['cy']:.6f} {x['w']:.6f} {x['h']:.6f}" for x in by_img[im]]
        (OUT / "labels" / sp / f"{stem}.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
        n_mtn = sum(1 for x in by_img[im] if x["cls"] == 0)
        rows.append({"filename": im, "split": sp, "n_boxes": len(lines),
                     "n_mountain": n_mtn, "n_road": len(lines) - n_mtn})

    # 7) 写 manifest.csv（按 split 顺序、再按文件名排序，共 971 行逐图清单）
    rows.sort(key=lambda r: (SPLITS.index(r["split"]), r["filename"]))
    with (OUT / "manifest.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["filename", "split", "n_boxes", "n_mountain", "n_road"])
        w.writeheader()
        w.writerows(rows)

    # 8) 写 data.yaml：YOLOv5 通过它找到 train/val/test 图片目录、类别数和类别名
    (OUT / "data.yaml").write_text(
        f"path: {OUT.as_posix()}\n"
        "train: images/train\n"
        "val: images/val\n"
        "test: images/test\n"
        "nc: 2\n"
        f"names: {NAMES}\n",
        encoding="utf-8",
    )

    # 9) 统计总量与每个 split 的图片数 / 框数 / 两类框数，打印并写入 stats.json
    stats = {"total_images": len(all_imgs), "total_boxes": len(boxes),
             "mountain_boxes": sum(1 for b in boxes if int(labels[str(b["id"])]) == 0),
             "road_city_boxes": sum(1 for b in boxes if int(labels[str(b["id"])]) == 1),
             "images_with_mountain": len(has_mtn), "seed": SEED, "splits": {}}
    for sp in SPLITS:
        rs = [r for r in rows if r["split"] == sp]
        s = {"images": len(rs), "boxes": sum(r["n_boxes"] for r in rs),
             "mountain_boxes": sum(r["n_mountain"] for r in rs),
             "road_city_boxes": sum(r["n_road"] for r in rs),
             "images_with_mountain": sum(1 for r in rs if r["n_mountain"] > 0)}
        stats["splits"][sp] = s
        print(f"{sp:5s}: {s['images']:3d} 张 / {s['boxes']:4d} 框 | 山地车 {s['mountain_boxes']:3d} 框 | "
              f"公路城市车 {s['road_city_boxes']:4d} 框 | 含山地车的图 {s['images_with_mountain']:3d} 张")
    (OUT / "stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"合计 : {stats['total_images']} 张 / {stats['total_boxes']} 框 | 山地车 {stats['mountain_boxes']} 框 | "
          f"公路城市车 {stats['road_city_boxes']} 框 | 含山地车的图 {stats['images_with_mountain']} 张")
    print("输出目录：", OUT)


if __name__ == "__main__":
    main()

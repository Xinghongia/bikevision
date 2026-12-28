"""给山地车过采样：复制 train 中含山地车的图片，生成平衡版训练集 dataset_balanced/。

背景：全量数据集里山地车 163 框（8.9%）: 公路城市车 1662 框（91.1%）≈ 1:10.2，
模型容易偏向多数类。本脚本只对「训练集」做过采样（同图多复制几份），
不动原始 dataset/，也不改 val / test，保证评测口径和批次 0 完全一致。

做法：
- 原 dataset/ 不动；val/test 直接复用原 dataset 的（在 data_bal.yaml 里指向原目录，不复制、不改）。
- train 里含山地车的 72 张图，各额外复制 K=5 份（命名为 m1_<原名> … m5_<原名>，图片与同名标签成对复制）；
  山地车框 114 → 684，两类比例从 1:10.2 变成约 1:1.9。
- 复制用 os.link 硬链接（同一块盘不占额外空间），跨盘失败时退回文件复制。
- 输出：dataset_balanced/images/train、dataset_balanced/labels/train、dataset_balanced/data_bal.yaml

用法（项目根目录）：
    .venv/Scripts/python.exe ml_yolov5/build_balanced_train.py
注意：每次运行会先删掉 dataset_balanced 里的旧 train 图片/标签再重建。
"""
from __future__ import annotations

import csv
import os
import shutil
from pathlib import Path

# ---------- 路径与常量 ----------
HERE = Path(__file__).resolve().parent     # ml_yolov5/
SRC = HERE / "dataset"                     # 原全量数据集（只读）
OUT = HERE / "dataset_balanced"            # 过采样后的数据集目录
K = 5  # 每张含山地车的训练图额外复制 K 份（加上原图共出现 K+1 份）


def place(src: Path, dst: Path) -> None:
    """把 src 放到 dst：优先硬链接（同盘不占额外空间），失败则复制文件内容；目标已存在就跳过。"""
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        return
    try:
        os.link(src, dst)                  # 硬链接：两个路径指向同一份数据
    except OSError:
        shutil.copy2(src, dst)             # 跨盘/文件系统不支持硬链接时的兜底


def main() -> None:
    # 1) 读 manifest.csv，只取 train 的行，并挑出「含山地车（n_mountain > 0）」的图片文件名
    #    （实际为 72 张，共 114 个山地车框）
    rows = [r for r in csv.DictReader((SRC / "manifest.csv").open(encoding="utf-8")) if r["split"] == "train"]
    mtn = [r["filename"] for r in rows if int(r["n_mountain"]) > 0]

    # 2) 每次都清空重建 dataset_balanced 下的 train 图片 / 标签（val、test 不在本目录，不受影响）
    if (OUT / "images" / "train").exists():
        shutil.rmtree(OUT / "images" / "train")
        shutil.rmtree(OUT / "labels" / "train")

    # 3) 先放入原 train 的全部 679 张图 + 标签；对含山地车的图再额外复制 K 份：
    #    图片命名为 m1_原图名 … m5_原图名，标签同步命名为 m1_原标签名.txt …（保证图片与标签同名配对）
    for r in rows:
        im = r["filename"]
        place(SRC / "images" / "train" / im, OUT / "images" / "train" / im)
        place(SRC / "labels" / "train" / f"{Path(im).stem}.txt", OUT / "labels" / "train" / f"{Path(im).stem}.txt")
        if im in set(mtn):
            for k in range(1, K + 1):
                place(SRC / "images" / "train" / im, OUT / "images" / "train" / f"m{k}_{im}")
                place(SRC / "labels" / "train" / f"{Path(im).stem}.txt",
                      OUT / "labels" / "train" / f"m{k}_{Path(im).stem}.txt")

    # 4) 写 data_bal.yaml：train 指向本目录的 images/train，
    #    val/test 仍然指向原 dataset/ 的 val/test（评测不换数据）
    (OUT / "data_bal.yaml").write_text(
        f"path: {OUT.as_posix()}\n"
        "train: images/train\n"
        f"val: {SRC.as_posix()}/images/val\n"
        f"test: {SRC.as_posix()}/images/test\n"
        "nc: 2\n"
        "names: ['mountain_bike', 'road_city_bike']\n",
        encoding="utf-8",
    )

    # 5) 统计并打印：train 图片数、两类框数、比例（第一列 0=山地车，1=公路城市车）
    n_img = len(list((OUT / "images" / "train").glob("*.jpg")))
    n_mtn = n_road = 0
    for f in (OUT / "labels" / "train").glob("*.txt"):
        for ln in f.read_text().splitlines():
            if ln.strip():
                if ln.split()[0] == "0":
                    n_mtn += 1
                else:
                    n_road += 1
    print(f"train 图片 {n_img} 张（原 679 + 过采样 {len(mtn)}×{K}={len(mtn) * K}）")
    print(f"train 框：山地车 {n_mtn} / 公路城市车 {n_road}（约 1:{n_road / n_mtn:.2f}）")
    print("输出：", OUT, "→ data_bal.yaml")


if __name__ == "__main__":
    main()

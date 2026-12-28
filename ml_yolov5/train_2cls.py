"""YOLOv5 2 类自行车检测训练入口：封装官方 yolov5/train.py，固定本项目的路径和默认参数。

用途：本项目所有训练批次（批次 0 / 批次 1 / 批次 2）都通过这个脚本（或等价的 train.py 命令）
调用官方 YOLOv5 训练代码；本脚本自身不改任何训练逻辑，只用 subprocess 拼一条 train.py 命令并执行。
默认参数即「批次 0（主结果）」的配置：yolov5s.pt 微调、imgsz 640、batch 8、epochs 60、patience 20。

用法（在项目根目录，必须用 .venv 里的 Python）：
    .venv/Scripts/python.exe ml_yolov5/train_2cls.py
    .venv/Scripts/python.exe ml_yolov5/train_2cls.py --epochs 60 --patience 20 --batch 8 --name bike_yolov5s_2cls
    # 批次 2 那样带自定义超参 / 改数据 / 改权重：
    .venv/Scripts/python.exe ml_yolov5/train_2cls.py --data ml_yolov5/dataset_balanced/data_bal.yaml \
        --weights ml_yolov5/runs/bike_yolov5s_2cls/weights/best.pt \
        --hyp ml_yolov5/hyps/hyp_2cls_bal_lowlr.yaml --epochs 15 --patience 5 --name bike_yolov5s_2cls_bal2

它实际执行等价于：
    cd ml_yolov5/yolov5
    python train.py --imgsz 640 --batch-size 8 --epochs 60 --patience 20 --data ../dataset/data.yaml \
        --weights ../weights/yolov5s.pt --project ../runs --name bike_yolov5s_2cls --device 0 --workers 0
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

# ---------- 固定路径（都相对 ml_yolov5/） ----------
HERE = Path(__file__).resolve().parent                 # ml_yolov5/
YOLOV5 = HERE / "yolov5" / "train.py"                  # 官方训练入口（不改动）
DATA = HERE / "dataset" / "data.yaml"                  # 默认数据集配置（全量数据集）
WEIGHTS = HERE / "weights" / "yolov5s.pt"              # 默认起点：COCO 预训练的 yolov5s
RUNS = HERE / "runs"                                   # 训练输出根目录；实际输出在其 bike_yolov5s_2cls*/ 子目录


def main() -> None:
    # 1) 解析命令行参数：这里列出的默认值就是批次 0 使用的配置
    p = argparse.ArgumentParser(description="YOLOv5 2 类（mountain_bike / road_city_bike）训练")
    p.add_argument("--data", default=str(DATA), help="数据集配置 YAML（默认 dataset/data.yaml）")
    p.add_argument("--weights", default=str(WEIGHTS), help="起点权重（默认 weights/yolov5s.pt）")
    p.add_argument("--hyp", default="", help="超参 YAML 路径；不传则用 yolov5 默认的 hyp.scratch-low.yaml")
    p.add_argument("--epochs", type=int, default=60, help="最大训练轮数")
    p.add_argument("--batch", type=int, default=8, help="每批图片数 batch size")
    p.add_argument("--imgsz", type=int, default=640, help="输入图片边长（YOLOv5 会缩放到 640×640）")
    p.add_argument("--device", default="0", help="0=第一块 GPU，cpu=CPU")
    p.add_argument("--workers", type=int, default=0, help="DataLoader 进程数，Windows 下先设 0")
    p.add_argument("--patience", type=int, default=20, help="早停耐心：连续多少轮 fitness 不升就停止")
    p.add_argument("--name", default="bike_yolov5s_2cls", help="run 名称（输出目录 runs/<name>/）")
    p.add_argument("--extra", nargs=argparse.REMAINDER, default=[], help="原样透传给 yolov5/train.py 的其它参数")
    a = p.parse_args()

    # 2) 拼出要执行的 train.py 完整命令：
    #    - 用 sys.executable：即当前运行本脚本的解释器（.venv 的 python），保证子进程与当前环境一致
    #    - --project runs --name <name>：输出落到 ml_yolov5/runs/<name>/
    #    - --hyp 仅当用户传了才加；a.extra 原样附加（比如训练脚本之外的自定义参数）
    cmd = [
        sys.executable, str(YOLOV5),
        "--imgsz", str(a.imgsz),
        "--batch-size", str(a.batch),
        "--epochs", str(a.epochs),
        "--patience", str(a.patience),
        "--data", a.data,
        "--weights", a.weights,
        "--project", str(RUNS),
        "--name", a.name,
        "--device", a.device,
        "--workers", str(a.workers),
        *(["--hyp", a.hyp] if a.hyp else []),
        *a.extra,
    ]
    print("运行：", " ".join(cmd))
    # 3) 以 ml_yolov5/yolov5/ 为工作目录执行官方 train.py，并把它的退出码作为本脚本退出码
    raise SystemExit(subprocess.call(cmd, cwd=str(HERE / "yolov5")))


if __name__ == "__main__":
    main()

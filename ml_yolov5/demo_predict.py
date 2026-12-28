"""演示脚本：用训练好的 2 类 YOLOv5 模型对少量 test 图推理，画黑色检测框 + 类别/置信度。

用途：演示「山地车 / 公路城市车」2 类检测效果。读取几张 test 图 → 预处理 → 模型前向 → NMS →
把框坐标换算回原图 → 用 PIL 画黑框（黑底白字标签：类别名 置信度）→ 保存单张结果并拼 3 列预览图。

默认权重：weights/bike_yolov5s_2cls_bal2_best.pt（批次 2，test mAP50 0.466，test 上表现最好，两类都能看到）
默认图片：5 张 test 图（dataset/images/test：1_1109 / 1_283 / 1_152 / 1_178 / 1_1150）
          其中 1_1109（mountain_bike 0.86，林道骑行）和 1_283（mountain_bike 0.51，河边停放）是山地车画面，
          其余 3 张是公路/城市车画面，共 5 张
默认输出：ml_yolov5/demo/<图名>_demo.jpg + demo/preview.jpg

用法（在项目根目录，必须用 .venv 的 Python，不能直接敲系统 python）：
    .venv/Scripts/python.exe ml_yolov5/demo_predict.py
    .venv/Scripts/python.exe ml_yolov5/demo_predict.py --weights ml_yolov5/weights/bike_yolov5s_2cls_best.pt
    .venv/Scripts/python.exe ml_yolov5/demo_predict.py --images 1_1109.jpg 1_152.jpg --conf 0.3
    # 或双击 ml_yolov5/run_demo.bat
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import numpy as np
import torch
from PIL import Image, ImageDraw, ImageFont

# ---------- 默认路径与默认演示图 ----------
HERE = Path(__file__).resolve().parent                                   # ml_yolov5/
YV = HERE / "yolov5"                                                     # 官方 YOLOv5 源码目录（借用其模型加载 / NMS 工具）
DEFAULT_WEIGHTS = HERE / "weights" / "bike_yolov5s_2cls_bal2_best.pt"   # 默认权重：test 上最好的一版权重
DEFAULT_SOURCE = HERE / "dataset" / "images" / "test"                   # 默认图片来源：test 集
DEFAULT_OUT = HERE / "demo"                                             # 默认输出目录
DEFAULT_IMAGES = ["1_1109.jpg", "1_283.jpg", "1_152.jpg", "1_178.jpg", "1_1150.jpg"]  # 默认 5 张演示图：2 张山地车（1_1109、1_283）+ 3 张公路城市车


def load_font(size: int) -> ImageFont.ImageFont:
    """加载字体：优先 Windows 自带 Arial 粗体/常规体，找不到就退回 PIL 默认小字体。"""
    for p in ("C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/arial.ttf"):
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def draw_boxes(im: Image.Image, dets: list[tuple[float, float, float, float, float, int]], names: dict) -> Image.Image:
    """在 RGB 图上画黑色框 + 黑底白字标签。dets: (x1, y1, x2, y2, conf, cls)，坐标是原图像素。

    样式说明：
    - 框线：纯黑 (0,0,0)，线宽按图片短边约 0.8% 自适应（最小 4px），大图小图都看得清；
    - 标签：黑底白字「类别名 置信度(两位小数)」，字号按短边约 3.5% 自适应（最小 16px）；
    - 位置：标签默认贴在框左上角外侧上方；若超出图片上边界则改画在框内左上角；
      左右方向夹紧在图片范围内，防止文字跑出画外；
    - 绘制顺序：低置信度先画、高置信度后画，保证高置信度的框与标签压在最上层
      （同一辆车若同时有一强一弱两个框，不会出现弱标签盖住强标签的情况）。
    """
    W, H = im.size
    lw = max(4, int(round(min(W, H) * 0.008)))                 # 框线宽度
    font = load_font(max(16, int(round(min(W, H) * 0.035))))   # 标签字号
    d = ImageDraw.Draw(im)
    # 低置信度先画、高置信度后画，保证置信度最高的框和标签在最上层
    for x1, y1, x2, y2, conf, cls in sorted(dets, key=lambda t: t[4]):
        d.rectangle([x1, y1, x2, y2], outline=(0, 0, 0), width=lw)   # 黑色矩形框
        text = f"{names[int(cls)]} {conf:.2f}"
        tb = d.textbbox((0, 0), text, font=font)                      # 测量文字宽高（用于画黑底）
        tw, th = tb[2] - tb[0], tb[3] - tb[1]
        tx = max(0, min(x1, W - tw - 10))                             # 标签左边缘，夹在图片内
        ty = y1 - th - 10                                              # 标签优先放在框上方
        if ty < 0:
            ty = y1 + 2                                               # 上方放不下时放到框内左上角
        d.rectangle([tx, ty, tx + tw + 10, ty + th + 8], fill=(0, 0, 0))   # 黑底
        d.text((tx + 5, ty + 2), text, fill=(255, 255, 255), font=font)    # 白字
    return im


def main() -> None:
    # 1) 命令行参数
    p = argparse.ArgumentParser(description="YOLOv5 2 类模型演示：黑色检测框 + 类别置信度")
    p.add_argument("--weights", default=str(DEFAULT_WEIGHTS), help="权重 .pt 路径（默认批次 2 best.pt）")
    p.add_argument("--source", default=str(DEFAULT_SOURCE), help="图片目录")
    p.add_argument("--images", nargs="+", default=DEFAULT_IMAGES, help="要演示的图片文件名（可多个）")
    p.add_argument("--out", default=str(DEFAULT_OUT), help="输出目录")
    p.add_argument("--conf", type=float, default=0.25, help="置信度阈值，低于它的框丢弃")
    p.add_argument("--iou", type=float, default=0.45, help="NMS 的 IoU 阈值")
    p.add_argument("--imgsz", type=int, default=640, help="模型输入边长")
    p.add_argument("--device", default="0", help="0=GPU，cpu=CPU")
    a = p.parse_args()

    # 2) 借用 YOLOv5 内部模块：先切到 yolov5/ 目录（其代码有相对路径 import），再把它加入 sys.path
    os.chdir(YV)  # YOLOv5 内部按相对路径加载模块
    sys.path.insert(0, str(YV))
    from models.common import DetectMultiBackend          # 负责加载 .pt 权重并前向
    from utils.augmentations import letterbox            # 等比缩放 + 填充灰边到 640
    from utils.general import non_max_suppression, scale_boxes  # NMS + 框坐标还原到原图

    # 3) 选设备 + 加载模型；取类别名映射（{0: 'mountain_bike', 1: 'road_city_bike'}）与下采样步长
    device = torch.device("cpu" if a.device == "cpu" or not torch.cuda.is_available() else f"cuda:{a.device}")
    model = DetectMultiBackend(a.weights, device=device, dnn=False, data=None, fp16=False)
    names = model.names
    stride = int(model.stride)
    out_dir = Path(a.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    src_dir = Path(a.source)

    # 4) 逐张图推理并绘图
    done = []   # 已画好框的图（给最后的 preview 拼图用）
    for fn in a.images:
        img_path = src_dir / fn
        if not img_path.exists():
            print(f"跳过（不存在）：{img_path}")
            continue
        im0 = Image.open(img_path).convert("RGB")          # 原图（PIL，RGB）

        # 4.1 预处理：letterbox 等比缩放到 imgsz×imgsz（空白补灰边）→ (H,W,3) 转 (3,H,W)
        #     → 转 Tensor、归一化到 0~1、加 batch 维。
        #     注意：im0 是 PIL 的 RGB 顺序，YOLOv5 模型要的也是 RGB，不能再翻转通道
        #     （官方 detect/val 里的 [::-1] 是把 cv2.imread 的 BGR 翻成 RGB；这里本来就是 RGB）
        im = letterbox(np.array(im0), a.imgsz, stride=stride, auto=True)[0].transpose((2, 0, 1))
        im = torch.from_numpy(np.ascontiguousarray(im)).float().to(device) / 255
        im = im[None]

        # 4.2 模型前向 + NMS 去重（阈值 conf/iou，每张最多 20 个框）
        pred = non_max_suppression(model(im), a.conf, a.iou, max_det=20)
        dets = []
        for x in pred:
            if len(x):
                # 4.3 把框从 640×640 的 letterbox 坐标换算回原图像素坐标（注意 scale_boxes 要 (高, 宽)）
                x[:, :4] = scale_boxes(im.shape[2:], x[:, :4], (im0.height, im0.width)).round()
                # 转成 Python 元组列表：[(x1,y1,x2,y2,conf,cls), ...]
                dets += [(*[float(v) for v in xyxy], float(cf), int(cl)) for *xyxy, cf, cl in x.tolist()]

        # 4.4 画黑框 + 标签，存成 demo/<原图名>_demo.jpg；同时打印控制台摘要
        im0 = draw_boxes(im0, dets, names)
        out_path = out_dir / f"{img_path.stem}_demo.jpg"
        im0.save(out_path, quality=95)
        done.append(im0)
        desc = ", ".join(f"{names[c]} {cf:.2f}" for *_b, cf, c in dets) or "无检出"
        print(f"{fn}: {len(dets)} 个框 -> {desc}  | {out_path}")

    # 5) 把所有演示图拼成一张 3 列预览图 demo/preview.jpg（每格 640×480，图按比例缩放后居中）
    if done:
        cols = 3
        rows = (len(done) + cols - 1) // cols
        cw, ch = 640, 480
        sheet = Image.new("RGB", (cols * cw, rows * ch), (24, 24, 24))   # 深灰底
        for i, im in enumerate(done):
            t = im.copy()
            t.thumbnail((cw, ch))                                       # 等比缩到不超过格子
            x = (i % cols) * cw + (cw - t.width) // 2                   # 格内水平居中
            y = (i // cols) * ch + (ch - t.height) // 2                 # 格内垂直居中
            sheet.paste(t, (x, y))
        prev = out_dir / "preview.jpg"
        sheet.save(prev, quality=92)
        print(f"预览图：{prev}（{len(done)} 张）")


if __name__ == "__main__":
    main()

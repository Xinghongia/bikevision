"""从原始 samuel 数据（971 张图、1825 个框）生成全量框索引 + 联系表，供逐框打标。

背景：原始 Kaggle 数据只有 1 类 bicycle，要自己做 2 类细分（山地车 / 公路城市车），
就把 1825 个框逐个裁出来拼成「联系表」（每页 40 个带 #编号 的小图），人工看图给每个 #编号 标 0 或 1。
本脚本只负责「生成索引和看图用的联系表」，不写最终标签；最终标签在 labeling/labels_final.json。

输出：
  labeling/boxes.json        全部 1825 个框：{id, image, cx, cy, w, h, short_side}（按原图文件名、原标签行顺序编号）
  labeling/sheets/sheet_XX.jpg   每页 40 个框（5 列 × 8 行），左上角标 #编号（#0~#1824，最后一页 25 个）

用法（项目根目录）：
    .venv/Scripts/python.exe ml_yolov5/labeling/make_sheets.py
注意：运行会先清空 labeling/sheets/ 里的旧 jpg 再重新生成（boxes.json 也重写）。
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

# ---------- 路径 ----------
HERE = Path(__file__).resolve().parent                    # ml_yolov5/labeling/
RAW = HERE.parent / "raw" / "samuel_bicycle" / "bicycle"  # 原始 971 张 jpg + labels/ 原标签
OUT = HERE / "boxes.json"                                 # 框索引输出
SHEETS = HERE / "sheets"                                  # 联系表输出目录
SHEETS.mkdir(exist_ok=True)
for old in SHEETS.glob("*.jpg"):                          # 每次重新生成前清掉旧联系表
    old.unlink()

# ---------- 版面参数 ----------
COLS, ROWS = 5, 8                 # 每页 5 列 × 8 行
PER = COLS * ROWS                 # 每页 40 个框
CELL_W, CELL_H = 210, 235         # 每个格子的宽、高（像素）；格子顶部 24~28px 留给 #编号 标题条
try:
    font = ImageFont.truetype("arial.ttf", 22)   # 联系表上的 #编号 字体
except Exception:
    font = ImageFont.load_default()              # 没有 arial 就用 PIL 默认字体


def main() -> None:
    # 1) 遍历原始图片（排序保证 id 顺序稳定）与同名标签，读出每个框的归一化坐标
    #    原标签每行「class cx cy w h」，原 class 全是 bicycle（忽略），只用坐标后 4 个数
    boxes = []
    for jpg in sorted(RAW.glob("*.jpg")):
        txt = RAW / "labels" / f"{jpg.stem}.txt"
        if not txt.exists():
            continue
        W, H = Image.open(jpg).size      # 原图宽高（像素），用于把归一化坐标换成像素
        for ln in txt.read_text().splitlines():
            p = ln.split()
            if len(p) < 5:
                continue
            cx, cy, bw, bh = map(float, p[1:5])   # 归一化中心点与宽高（0~1）
            boxes.append({
                "id": len(boxes),                 # 全局编号 #0 ~ #1824，打标和最终标签都用它对应
                "image": jpg.name,
                "cx": round(cx, 6), "cy": round(cy, 6),
                "w": round(bw, 6), "h": round(bh, 6),
                "short_side": round(min(bw * W, bh * H), 1),  # 框的短边像素长度，便于筛 / 分析大小
            })
    # 2) 写 boxes.json（1825 条），并打印总数与来源图片数
    OUT.write_text(json.dumps(boxes, ensure_ascii=False), encoding="utf-8")
    print("总框数", len(boxes), "来自图片", len(set(b["image"] for b in boxes)))

    # 3) 每 40 个框画一页联系表：裁出「框 + 四周 20% 上下文」的小图，缩放到格子里，顶部黑条写 #编号
    pages = math.ceil(len(boxes) / PER)
    for pg in range(pages):
        # 整页画布：浅灰底
        canvas = Image.new("RGB", (COLS * CELL_W, ROWS * CELL_H), (245, 245, 245))
        draw = ImageDraw.Draw(canvas)
        for k in range(PER):
            idx = pg * PER + k                 # 本格对应的全局框编号
            if idx >= len(boxes):
                break                          # 最后一页不足 40 个时提前结束
            b = boxes[idx]
            # 3.1 打开原图，把归一化坐标换回像素坐标
            im = Image.open(RAW / b["image"]).convert("RGB")
            W, H = im.size
            cx, cy, bw, bh = b["cx"] * W, b["cy"] * H, b["w"] * W, b["h"] * H
            # 3.2 裁剪区域 = 框外扩 pad（取框长边 20%，至少 10px），并夹在图片范围内
            pad = max(10, 0.2 * max(bw, bh))
            x1, y1 = max(0, cx - bw / 2 - pad), max(0, cy - bh / 2 - pad)
            x2, y2 = min(W, cx + bw / 2 + pad), min(H, cy + bh / 2 + pad)
            crop = im.crop((int(x1), int(y1), int(x2), int(y2)))
            # 缩放（小图放大、大图缩小）填满格子，保证小框也能看清
            # 可用区域：格子宽减 8px 边距、高减 32px（28px 标题条 + 4px 余量）
            tw, th = CELL_W - 8, CELL_H - 32
            sc = min(tw / crop.width, th / crop.height)    # 保持宽高比的缩放系数
            crop = crop.resize((max(1, int(crop.width * sc)), max(1, int(crop.height * sc))), Image.LANCZOS)
            # 3.3 计算本格在整页画布上的位置：先算格子左上角 (ox, oy)，再在小格内居中贴图
            col, row = k % COLS, k // COLS
            ox, oy = col * CELL_W, row * CELL_H
            canvas.paste(crop, (ox + (CELL_W - crop.width) // 2, oy + 28 + (th - crop.height) // 2))
            # 3.4 格子顶部黑条 + 白色 #编号（人工打标时按这个编号记录 0/1）
            draw.rectangle([ox, oy, ox + CELL_W - 1, oy + 24], fill=(30, 30, 30))
            draw.text((ox + 6, oy + 1), f"#{idx}", fill=(255, 255, 255), font=font)
        # 3.5 保存为 sheet_00.jpg … sheet_45.jpg（质量 88）
        canvas.save(SHEETS / f"sheet_{pg:02d}.jpg", quality=88)
    print("生成联系表", pages, "页 →", SHEETS)


if __name__ == "__main__":
    main()

"""用 test 集里的自行车图片拼一个演示视频，方便测试视频检测链路。

用法：
    python ml/scripts/make_demo_video.py
输出：
    demo/bicycle_demo.mp4
"""

from __future__ import annotations

import argparse
from pathlib import Path

import cv2

PROJECT_ROOT = Path(__file__).resolve().parents[2]
TEST_IMAGES = PROJECT_ROOT / "ml" / "datasets" / "bicycle" / "images" / "test"
OUT = PROJECT_ROOT / "demo" / "bicycle_demo.mp4"
SIZE = (960, 540)
FPS = 2
REPEAT = 2


def letterbox(image):
    height, width = image.shape[:2]
    scale = min(SIZE[0] / width, SIZE[1] / height)
    new_w, new_h = int(width * scale), int(height * scale)
    resized = cv2.resize(image, (new_w, new_h))
    canvas = cv2.copyMakeBorder(
        resized,
        (SIZE[1] - new_h) // 2,
        SIZE[1] - new_h - (SIZE[1] - new_h) // 2,
        (SIZE[0] - new_w) // 2,
        SIZE[0] - new_w - (SIZE[0] - new_w) // 2,
        cv2.BORDER_CONSTANT,
        value=(15, 23, 42),
    )
    return canvas


def main() -> None:
    parser = argparse.ArgumentParser(description="用图片拼演示视频")
    parser.add_argument("--source", default=str(TEST_IMAGES), help="图片目录")
    parser.add_argument("--list", default=None, help="图片路径列表（如 test.txt）")
    parser.add_argument("--out", default=str(OUT))
    parser.add_argument("--limit", type=int, default=24)
    args = parser.parse_args()

    if args.list:
        images = [
            Path(line.strip())
            for line in Path(args.list).read_text(encoding="utf-8").splitlines()
            if line.strip()
        ][: args.limit]
    else:
        images = sorted(Path(args.source).glob("*.jpg"))[: args.limit]
    if not images:
        raise SystemExit("没有可用图片，请先准备数据集")

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    writer = cv2.VideoWriter(str(out), cv2.VideoWriter_fourcc(*"mp4v"), FPS, SIZE)
    if not writer.isOpened():
        raise SystemExit("无法创建视频，请检查 OpenCV 编码器")
    for path in images:
        image = cv2.imread(str(path))
        if image is None:
            continue
        frame = letterbox(image)
        for _ in range(REPEAT):
            writer.write(frame)
    writer.release()
    print(f"[完成] {out}（{len(images)} 张图，{FPS}fps）")


if __name__ == "__main__":
    main()

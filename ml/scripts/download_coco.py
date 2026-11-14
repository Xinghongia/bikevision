"""下载 COCO 2017 数据（支持断点续传）。

用法：
    # 先下小文件：val2017 图片 + 标注
    python ml/scripts/download_coco.py --split val

    # 再下训练图片（约 18GB，可后台跑）
    python ml/scripts/download_coco.py --split train

文件保存到 ml/datasets/downloads/，图片 zip 不需要解压，
prepare_coco_bicycle.py 会直接从 zip 里按需读取自行车图片。
"""

from __future__ import annotations

import argparse
import os
import subprocess
import zipfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DOWNLOADS = PROJECT_ROOT / "ml" / "datasets" / "downloads"

URLS = {
    "val2017": "http://images.cocodataset.org/zips/val2017.zip",
    "train2017": "http://images.cocodataset.org/zips/train2017.zip",
    "annotations": "http://images.cocodataset.org/annotations/annotations_trainval2017.zip",
}


def download(url: str, dest: Path) -> None:
    """用 curl 下载到 .part，完成后改名；已存在则跳过。"""
    if dest.exists():
        print(f"[跳过] 已存在：{dest}")
        return

    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    cmd = ["curl", "-L", "--fail", "--retry", "3", "--retry-delay", "5", "-C", "-"]
    proxy = os.environ.get("COCO_PROXY")
    if proxy:
        cmd += ["-x", proxy]
    cmd += ["-o", str(part), url]
    print(f"[下载] {url}\n    -> {part}")
    result = subprocess.run(cmd)
    if result.returncode != 0:
        raise SystemExit(f"下载失败（curl 退出码 {result.returncode}）：{url}")
    part.replace(dest)
    print(f"[完成] {dest}（{dest.stat().st_size / 1024 / 1024:.1f} MB）")


def extract_annotations(zip_path: Path) -> None:
    """把 annotations_trainval2017.zip 里的 annotations/*.json 解压出来。"""
    out_dir = DOWNLOADS / "annotations"
    if (out_dir / "instances_val2017.json").exists():
        print(f"[跳过] 标注已解压：{out_dir}")
        return
    out_dir.mkdir(parents=True, exist_ok=True)
    print(f"[解压] {zip_path} -> {out_dir}")
    with zipfile.ZipFile(zip_path) as zf:
        for name in zf.namelist():
            if name.startswith("annotations/") and name.endswith(".json"):
                target = DOWNLOADS / name
                target.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(name) as src, open(target, "wb") as dst:
                    dst.write(src.read())
    print("[完成] 标注解压完成")


def main() -> None:
    parser = argparse.ArgumentParser(description="下载 COCO 2017 数据")
    parser.add_argument(
        "--split",
        choices=["val", "train", "all"],
        default="val",
        help="val=验证集图片+标注；train=训练集图片；all=全部",
    )
    args = parser.parse_args()

    download(URLS["annotations"], DOWNLOADS / "annotations_trainval2017.zip")
    extract_annotations(DOWNLOADS / "annotations_trainval2017.zip")

    if args.split in ("val", "all"):
        download(URLS["val2017"], DOWNLOADS / "val2017.zip")
    if args.split in ("train", "all"):
        download(URLS["train2017"], DOWNLOADS / "train2017.zip")

    print("\n下载完成。下一步：")
    print("  python ml/scripts/prepare_coco_bicycle.py --source val2017")


if __name__ == "__main__":
    main()

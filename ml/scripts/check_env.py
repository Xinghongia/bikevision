"""环境自检：Python / PyTorch / CUDA / Ultralytics / OpenCV。

用法：
    python ml/scripts/check_env.py
"""

from __future__ import annotations

import platform
import sys


def main() -> None:
    print(f"Python : {sys.version.split()[0]} ({sys.executable})")
    print(f"系统   : {platform.platform()}")

    try:
        import torch

        print(f"PyTorch: {torch.__version__}")
        print(f"CUDA   : {torch.version.cuda}")
        print(f"GPU 可用: {torch.cuda.is_available()}")
        if torch.cuda.is_available():
            print(f"GPU    : {torch.cuda.get_device_name(0)}")
            print(f"显存   : {torch.cuda.get_device_properties(0).total_memory / 1024**3:.1f} GB")
    except Exception as exc:  # noqa: BLE001
        print(f"PyTorch: 未安装或不可用（{exc}）")

    try:
        import ultralytics

        print(f"Ultralytics: {ultralytics.__version__}")
    except Exception as exc:  # noqa: BLE001
        print(f"Ultralytics: 未安装（{exc}）")

    try:
        import cv2

        print(f"OpenCV : {cv2.__version__}")
    except Exception as exc:  # noqa: BLE001
        print(f"OpenCV : 未安装（{exc}）")


if __name__ == "__main__":
    main()

"""拉取一帧截图到 assets/samples/。"""

from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path

from qiaoma_bot.adb.client import AdbClient


def main() -> None:
    parser = argparse.ArgumentParser(description="ADB 截屏")
    parser.add_argument("--serial", default=None)
    parser.add_argument(
        "--out",
        default=None,
        help="输出路径，默认 assets/samples/screen_时间戳.png",
    )
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[1]
    out = Path(args.out) if args.out else (
        root / "assets" / "samples" / f"screen_{datetime.now():%Y%m%d_%H%M%S}.png"
    )
    client = AdbClient(serial=args.serial)
    path = client.save_screencap(out)
    print(f"已保存: {path}")


if __name__ == "__main__":
    main()

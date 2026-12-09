"""交互式从截图裁切牌面模板。

用法：
  python -m qiaoma_bot.tools.capture_templates --image assets/samples/xxx.png

在窗口中拖拽框选一张牌，终端输入牌码（如 1m / 5z / 1f），回车保存；
按 q 退出。
"""

from __future__ import annotations

import argparse
from pathlib import Path

import cv2


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--image", required=True)
    parser.add_argument(
        "--out-dir",
        default=None,
        help="模板输出目录，默认 assets/templates",
    )
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[1]
    out_dir = Path(args.out_dir) if args.out_dir else root / "assets" / "templates"
    out_dir.mkdir(parents=True, exist_ok=True)

    img = cv2.imread(args.image)
    if img is None:
        raise SystemExit(f"无法读取图片: {args.image}")

    clone = img.copy()
    win = "select-tile"
    roi = cv2.selectROI(win, clone, showCrosshair=True, fromCenter=False)
    cv2.destroyWindow(win)
    x, y, w, h = map(int, roi)
    if w == 0 or h == 0:
        raise SystemExit("未选择区域")

    crop = img[y : y + h, x : x + w]
    cv2.imshow("crop", crop)
    cv2.waitKey(1)
    code = input("输入牌码（如 3p / 1z / 5z / 1f）: ").strip()
    cv2.destroyAllWindows()
    if not code:
        raise SystemExit("取消")
    path = out_dir / f"{code}.png"
    cv2.imwrite(str(path), crop)
    print(f"已写入 {path}")


if __name__ == "__main__":
    main()

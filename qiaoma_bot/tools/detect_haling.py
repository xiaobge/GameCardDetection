"""检测哈灵设备状态：分辨率、前台包名、推荐布局。"""

from __future__ import annotations

import argparse
from pathlib import Path

from qiaoma_bot.adb.client import AdbClient
from qiaoma_bot.vision.layout import load_haling_app, pick_haling_layout


def main() -> None:
    parser = argparse.ArgumentParser(description="哈灵麻将设备探测")
    parser.add_argument("--serial", default=None)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[1]
    app_cfg = load_haling_app(root / "config" / "haling" / "app.yaml")
    client = AdbClient(serial=args.serial)
    serial = client.ensure_device()
    w, h = client.wm_size()
    # 截图尺寸可能因旋转与 wm size 不同，优先用截图
    try:
        img = client.screencap_bgr()
        sh, sw = img.shape[:2]
    except Exception as e:
        print(f"截图失败，退回 wm size: {e}")
        sw, sh = w, h

    fg = client.foreground_package()
    layout = pick_haling_layout(app_cfg, sw, sh, root)

    print(f"device:     {serial}")
    print(f"wm size:   {w}x{h}")
    print(f"screencap: {sw}x{sh}")
    print(f"foreground:{fg or '(unknown)'}")
    print(f"expect pkg:{app_cfg.get('package')}")
    print(f"fg match:  {fg == app_cfg.get('package')}")
    print(f"layout:    {layout}")
    print()
    print("下一步：")
    print("  1) 打开哈灵 → 进入上海敲麻对局")
    print("  2) python -m qiaoma_bot.tools.capture_screen")
    print("  3) 按截图微调该 layout yaml 中的 hand_region / buttons")
    print("  4) 裁切牌面到 assets/templates/haling/")
    print("  5) python -m qiaoma_bot --dry-run")


if __name__ == "__main__":
    main()

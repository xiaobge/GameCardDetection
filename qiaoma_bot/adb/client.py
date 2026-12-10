"""通过 ADB 拉取截图并模拟点击。"""

from __future__ import annotations

import logging
import subprocess
import time
from pathlib import Path
from typing import Optional, Tuple

import numpy as np

logger = logging.getLogger(__name__)


class AdbError(RuntimeError):
    pass


class AdbClient:
    def __init__(
        self,
        serial: Optional[str] = None,
        adb_bin: str = "adb",
        post_tap_delay: float = 0.25,
    ) -> None:
        self.serial = serial
        self.adb_bin = adb_bin
        self.post_tap_delay = post_tap_delay

    def _base_cmd(self) -> list[str]:
        cmd = [self.adb_bin]
        if self.serial:
            cmd.extend(["-s", self.serial])
        return cmd

    def run(self, *args: str, check: bool = True, timeout: float = 30) -> bytes:
        cmd = self._base_cmd() + list(args)
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                timeout=timeout,
                check=False,
            )
        except FileNotFoundError as e:
            raise AdbError("未找到 adb，请安装 Android platform-tools 并加入 PATH") from e
        except subprocess.TimeoutExpired as e:
            raise AdbError(f"adb 超时: {' '.join(cmd)}") from e

        if check and proc.returncode != 0:
            err = proc.stderr.decode("utf-8", errors="replace")
            raise AdbError(f"adb 失败 ({proc.returncode}): {err.strip()}")
        return proc.stdout

    def devices(self) -> list[str]:
        out = self.run("devices", check=True).decode()
        lines = [ln.strip() for ln in out.splitlines()[1:] if ln.strip()]
        return [ln.split()[0] for ln in lines if "device" in ln and "offline" not in ln]

    def ensure_device(self) -> str:
        devs = self.devices()
        if self.serial:
            if self.serial not in devs:
                raise AdbError(f"设备 {self.serial} 未连接，当前: {devs}")
            return self.serial
        if not devs:
            raise AdbError("没有已连接的 adb 设备，请开启 USB 调试")
        if len(devs) > 1:
            logger.warning("多台设备，默认使用第一台: %s", devs[0])
        self.serial = devs[0]
        return self.serial

    def screencap_png(self) -> bytes:
        """exec-out screencap -p，返回 PNG 字节。"""
        self.ensure_device()
        data = self.run("exec-out", "screencap", "-p", timeout=20)
        if not data.startswith(b"\x89PNG"):
            # 部分旧设备会把 \\r\\n 转义坏掉；尝试修复
            fixed = data.replace(b"\r\n", b"\n")
            if fixed.startswith(b"\x89PNG"):
                return fixed
            raise AdbError("截图数据不是有效 PNG")
        return data

    def screencap_bgr(self) -> "np.ndarray":
        import cv2

        png = self.screencap_png()
        arr = np.frombuffer(png, dtype=np.uint8)
        img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if img is None:
            raise AdbError("无法解码截图")
        return img

    def save_screencap(self, path: str | Path) -> Path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(self.screencap_png())
        return path

    def tap(self, x: int, y: int, delay: Optional[float] = None) -> None:
        self.ensure_device()
        self.run("shell", "input", "tap", str(int(x)), str(int(y)))
        time.sleep(self.post_tap_delay if delay is None else delay)

    def swipe(
        self,
        x1: int,
        y1: int,
        x2: int,
        y2: int,
        duration_ms: int = 200,
    ) -> None:
        self.ensure_device()
        self.run(
            "shell",
            "input",
            "swipe",
            str(x1),
            str(y1),
            str(x2),
            str(y2),
            str(duration_ms),
        )
        time.sleep(self.post_tap_delay)

    def tap_point(self, point: Tuple[int, int], delay: Optional[float] = None) -> None:
        self.tap(point[0], point[1], delay=delay)

    def foreground_package(self) -> str:
        """当前前台 App 包名。"""
        self.ensure_device()
        # 优先 dumpsys activity activities
        out = self.run(
            "shell",
            "dumpsys",
            "activity",
            "activities",
            check=False,
            timeout=15,
        ).decode("utf-8", errors="replace")
        for marker in ("mResumedActivity", "topResumedActivity", "mFocusedActivity"):
            for line in out.splitlines():
                if marker in line and "u0" in line:
                    # 形如: ... u0 com.pkg/com.pkg.MainActivity
                    parts = line.split()
                    for p in parts:
                        if "/" in p and "." in p:
                            return p.split("/")[0]
        # 退化：dumpsys window
        out2 = self.run(
            "shell",
            "dumpsys",
            "window",
            "windows",
            check=False,
            timeout=15,
        ).decode("utf-8", errors="replace")
        for line in out2.splitlines():
            if "mCurrentFocus" in line or "mFocusedApp" in line:
                for token in line.replace("}", " ").split():
                    if "/" in token and "." in token:
                        return token.split("/")[0]
        return ""

    def wm_size(self) -> Tuple[int, int]:
        """物理/覆盖后的屏幕尺寸。"""
        self.ensure_device()
        out = self.run("shell", "wm", "size", check=True).decode()
        # Physical size: 1080x2400  /  Override size: ...
        size_line = None
        for line in out.splitlines():
            if "Override size" in line and ":" in line:
                size_line = line.split(":")[-1].strip()
            elif size_line is None and "Physical size" in line:
                size_line = line.split(":")[-1].strip()
        if not size_line or "x" not in size_line:
            raise AdbError(f"无法解析 wm size: {out}")
        w, h = size_line.lower().split("x")
        return int(w), int(h)

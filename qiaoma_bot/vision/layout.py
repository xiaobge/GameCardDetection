"""屏幕 ROI 与按钮坐标配置。

支持 absolute 像素，或 relative(0~1) 相对宽高；加载后可按实机截图分辨率缩放。
哈灵配置见 config/haling/。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

import yaml


Point = Tuple[int, int]
Rect = Tuple[int, int, int, int]  # x, y, w, h
Num = Union[int, float]


@dataclass
class ScreenLayout:
    width: int = 1920
    height: int = 1080
    coord_mode: str = "absolute"  # absolute | relative
    app: str = ""
    hand_region: Rect = (40, 840, 1500, 220)
    hand_slots: int = 14
    hand_slot_centers: List[Point] = field(default_factory=list)
    drawn_tile_center: Optional[Point] = None
    buttons: Dict[str, Point] = field(default_factory=dict)
    button_rois: Dict[str, Rect] = field(default_factory=dict)
    flower_region: Optional[Rect] = None
    meld_region: Optional[Rect] = None
    template_threshold: float = 0.72
    tile_crop_size: Tuple[int, int] = (70, 100)

    def slot_center(self, index: int) -> Point:
        if self.hand_slot_centers and index < len(self.hand_slot_centers):
            return self.hand_slot_centers[index]
        x, y, w, h = self.hand_region
        slot_w = w / max(self.hand_slots, 1)
        cx = int(x + slot_w * (index + 0.5))
        cy = int(y + h / 2)
        return cx, cy

    def slot_rect(self, index: int) -> Rect:
        tw, th = self.tile_crop_size
        cx, cy = self.slot_center(index)
        return int(cx - tw / 2), int(cy - th / 2), tw, th

    def scaled_to(self, width: int, height: int) -> "ScreenLayout":
        """按新分辨率等比缩放（绝对像素布局）。"""
        if width == self.width and height == self.height:
            return self
        sx = width / self.width
        sy = height / self.height

        def sp(p: Optional[Point]) -> Optional[Point]:
            if p is None:
                return None
            return int(p[0] * sx), int(p[1] * sy)

        def sr(r: Optional[Rect]) -> Optional[Rect]:
            if r is None:
                return None
            return int(r[0] * sx), int(r[1] * sy), int(r[2] * sx), int(r[3] * sy)

        return ScreenLayout(
            width=width,
            height=height,
            coord_mode="absolute",
            app=self.app,
            hand_region=sr(self.hand_region) or self.hand_region,
            hand_slots=self.hand_slots,
            hand_slot_centers=[sp(p) for p in self.hand_slot_centers if p],  # type: ignore
            drawn_tile_center=sp(self.drawn_tile_center),
            buttons={k: sp(v) for k, v in self.buttons.items()},  # type: ignore
            button_rois={k: sr(v) for k, v in self.button_rois.items()},  # type: ignore
            flower_region=sr(self.flower_region),
            meld_region=sr(self.meld_region),
            template_threshold=self.template_threshold,
            tile_crop_size=(
                max(1, int(self.tile_crop_size[0] * sx)),
                max(1, int(self.tile_crop_size[1] * sy)),
            ),
        )


def _is_relative_seq(values: Sequence[Num]) -> bool:
    return all(isinstance(v, float) or (isinstance(v, int) and v <= 1) for v in values) and any(
        isinstance(v, float) or v == 0 or v == 1 for v in values
    )


def _to_point(raw: Sequence[Num], w: int, h: int, relative: bool) -> Point:
    x, y = raw[0], raw[1]
    if relative:
        return int(float(x) * w), int(float(y) * h)
    return int(x), int(y)


def _to_rect(raw: Sequence[Num], w: int, h: int, relative: bool) -> Rect:
    x, y, rw, rh = raw[0], raw[1], raw[2], raw[3]
    if relative:
        return (
            int(float(x) * w),
            int(float(y) * h),
            max(1, int(float(rw) * w)),
            max(1, int(float(rh) * h)),
        )
    return int(x), int(y), int(rw), int(rh)


def _to_size(raw: Sequence[Num], w: int, h: int, relative: bool) -> Tuple[int, int]:
    a, b = raw[0], raw[1]
    if relative:
        return max(1, int(float(a) * w)), max(1, int(float(b) * h))
    return int(a), int(b)


def load_layout(path: str | Path) -> ScreenLayout:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    width = int(data.get("width", 1920))
    height = int(data.get("height", 1080))
    mode = str(data.get("coord_mode", "absolute")).lower()
    relative = mode == "relative"

    def resolve_point(raw: Any) -> Point:
        return _to_point(raw, width, height, relative)

    def resolve_rect(raw: Any) -> Rect:
        return _to_rect(raw, width, height, relative)

    buttons = {
        k: resolve_point(v) for k, v in (data.get("buttons") or {}).items()
    }
    button_rois = {
        k: resolve_rect(v) for k, v in (data.get("button_rois") or {}).items()
    }
    centers = [resolve_point(p) for p in (data.get("hand_slot_centers") or [])]
    drawn = data.get("drawn_tile_center")
    hand_raw = data.get("hand_region", (0.08, 0.78, 0.78, 0.20) if relative else (40, 840, 1500, 220))
    crop_raw = data.get("tile_crop_size", (0.045, 0.14) if relative else (70, 100))

    return ScreenLayout(
        width=width,
        height=height,
        coord_mode="absolute",  # 加载后统一成像素
        app=str(data.get("app", "")),
        hand_region=resolve_rect(hand_raw),
        hand_slots=int(data.get("hand_slots", 14)),
        hand_slot_centers=centers,
        drawn_tile_center=resolve_point(drawn) if drawn else None,
        buttons=buttons,
        button_rois=button_rois,
        flower_region=resolve_rect(data["flower_region"]) if data.get("flower_region") else None,
        meld_region=resolve_rect(data["meld_region"]) if data.get("meld_region") else None,
        template_threshold=float(data.get("template_threshold", 0.72)),
        tile_crop_size=_to_size(crop_raw, width, height, relative),
    )


def load_haling_app(path: str | Path) -> dict:
    return yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}


def pick_haling_layout(
    app_cfg: dict,
    screen_w: int,
    screen_h: int,
    root: Path,
) -> Path:
    """按截图分辨率挑选哈灵布局文件。"""
    key = f"{screen_w}x{screen_h}"
    layouts: Dict[str, str] = app_cfg.get("layouts") or {}
    if key in layouts:
        p = Path(layouts[key])
        return p if p.is_absolute() else (root / p).resolve()

    # 方向接近的兜底
    landscape = screen_w >= screen_h
    candidates = []
    for k, rel in layouts.items():
        try:
            w, h = map(int, k.split("x"))
        except ValueError:
            continue
        if (w >= h) == landscape:
            dist = abs(w - screen_w) + abs(h - screen_h)
            candidates.append((dist, rel))
    if candidates:
        candidates.sort()
        p = Path(candidates[0][1])
        return p if p.is_absolute() else (root / p).resolve()

    default = app_cfg.get("default_layout", "config/haling/layout_1920x1080.yaml")
    p = Path(default)
    return p if p.is_absolute() else (root / p).resolve()

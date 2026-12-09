"""屏幕 ROI 与按钮坐标配置。

不同麻将 App 布局不同，需用 tools/calibrate_layout.py 或手动改 YAML 标定。
坐标均为绝对像素（相对设备分辨率）。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import yaml


Point = Tuple[int, int]
Rect = Tuple[int, int, int, int]  # x, y, w, h


@dataclass
class ScreenLayout:
    width: int = 1080
    height: int = 1920
    # 手牌区域：自左向右均匀切槽，或显式列出每槽中心
    hand_region: Rect = (40, 1650, 1000, 220)
    hand_slots: int = 14
    hand_slot_centers: List[Point] = field(default_factory=list)
    # 刚摸进的那张（常与手牌略分离）
    drawn_tile_center: Optional[Point] = None
    # 操作按钮
    buttons: Dict[str, Point] = field(default_factory=dict)
    # 按钮可见性检测小窗（可选）
    button_rois: Dict[str, Rect] = field(default_factory=dict)
    # 副露、牌河、花牌等扩展区（后续识别用）
    flower_region: Optional[Rect] = None
    meld_region: Optional[Rect] = None
    # 模板匹配阈值
    template_threshold: float = 0.72
    # 手牌模板相对槽位的裁切尺寸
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


def load_layout(path: str | Path) -> ScreenLayout:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    buttons = {k: tuple(v) for k, v in (data.get("buttons") or {}).items()}
    button_rois = {k: tuple(v) for k, v in (data.get("button_rois") or {}).items()}
    centers = [tuple(p) for p in (data.get("hand_slot_centers") or [])]
    drawn = data.get("drawn_tile_center")
    return ScreenLayout(
        width=int(data.get("width", 1080)),
        height=int(data.get("height", 1920)),
        hand_region=tuple(data.get("hand_region", (40, 1650, 1000, 220))),
        hand_slots=int(data.get("hand_slots", 14)),
        hand_slot_centers=centers,
        drawn_tile_center=tuple(drawn) if drawn else None,
        buttons=buttons,
        button_rois=button_rois,
        flower_region=tuple(data["flower_region"]) if data.get("flower_region") else None,
        meld_region=tuple(data["meld_region"]) if data.get("meld_region") else None,
        template_threshold=float(data.get("template_threshold", 0.72)),
        tile_crop_size=tuple(data.get("tile_crop_size", (70, 100))),
    )

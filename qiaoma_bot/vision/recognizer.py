"""屏幕解析：按钮可见性 + 手牌模板匹配。

真实 App 需先用 tools/capture_templates.py 采集每张牌模板到 assets/templates/。
未放入模板时，可用 --mock 或配置里的调试手牌做决策联调。
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np

from ..game.tiles import Tile, ALL_TILES
from .layout import ScreenLayout, Rect

logger = logging.getLogger(__name__)


@dataclass
class VisibleButtons:
    hu: bool = False
    qiao: bool = False  # 敲
    gang: bool = False
    peng: bool = False
    chi: bool = False
    guo: bool = False  # 过
    raw: Dict[str, float] = field(default_factory=dict)


@dataclass
class ParseResult:
    hand: List[Tile]
    drawn: Optional[Tile]
    buttons: VisibleButtons
    hand_slot_tiles: List[Optional[Tile]] = field(default_factory=list)
    confidence: float = 0.0
    image_size: Tuple[int, int] = (0, 0)


class TemplateBank:
    def __init__(self, template_dir: Path) -> None:
        self.template_dir = Path(template_dir)
        self.templates: Dict[str, np.ndarray] = {}
        self.reload()

    def reload(self) -> None:
        self.templates.clear()
        if not self.template_dir.exists():
            logger.warning("模板目录不存在: %s", self.template_dir)
            return
        for path in self.template_dir.glob("*.png"):
            code = path.stem  # e.g. 1m.png
            img = cv2.imread(str(path), cv2.IMREAD_COLOR)
            if img is not None:
                self.templates[code] = img
        logger.info("已加载 %d 张牌面模板", len(self.templates))

    def match(self, crop: np.ndarray, threshold: float) -> Tuple[Optional[Tile], float]:
        if crop.size == 0 or not self.templates:
            return None, 0.0
        best_code = None
        best_score = -1.0
        h, w = crop.shape[:2]
        for code, tmpl in self.templates.items():
            th, tw = tmpl.shape[:2]
            if th > h or tw > w:
                scaled = cv2.resize(tmpl, (w, h))
            else:
                scaled = tmpl
                # 居中放置比较：把 crop resize 到模板大小更稳
                scaled = cv2.resize(tmpl, (w, h))
            res = cv2.matchTemplate(crop, scaled, cv2.TM_CCOEFF_NORMED)
            score = float(res.max())
            if score > best_score:
                best_score = score
                best_code = code
        if best_code is None or best_score < threshold:
            return None, best_score
        try:
            return Tile(best_code), best_score
        except ValueError:
            return None, best_score


def _crop(img: np.ndarray, rect: Rect) -> np.ndarray:
    x, y, w, h = rect
    H, W = img.shape[:2]
    x1, y1 = max(0, x), max(0, y)
    x2, y2 = min(W, x + w), min(H, y + h)
    return img[y1:y2, x1:x2]


def _button_score(img: np.ndarray, roi: Optional[Rect]) -> float:
    """粗略：ROI 内非背景像素占比 / 饱和度，用于判断按钮是否弹出。"""
    if roi is None:
        return 0.0
    crop = _crop(img, roi)
    if crop.size == 0:
        return 0.0
    hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
    sat = hsv[:, :, 1].mean() / 255.0
    return float(sat)


class ScreenParser:
    def __init__(self, layout: ScreenLayout, template_dir: str | Path) -> None:
        self.layout = layout
        self.bank = TemplateBank(Path(template_dir))

    def parse(self, image: np.ndarray) -> ParseResult:
        H, W = image.shape[:2]
        buttons = self._parse_buttons(image)
        slots: List[Optional[Tile]] = []
        scores: List[float] = []
        for i in range(self.layout.hand_slots):
            rect = self.layout.slot_rect(i)
            crop = _crop(image, rect)
            tile, score = self.bank.match(crop, self.layout.template_threshold)
            slots.append(tile)
            scores.append(score)

        hand = [t for t in slots if t is not None]
        drawn = None
        if self.layout.drawn_tile_center:
            cx, cy = self.layout.drawn_tile_center
            tw, th = self.layout.tile_crop_size
            rect = (int(cx - tw / 2), int(cy - th / 2), tw, th)
            tile, score = self.bank.match(_crop(image, rect), self.layout.template_threshold)
            drawn = tile
            if tile is not None:
                scores.append(score)

        conf = float(np.mean(scores)) if scores else 0.0
        return ParseResult(
            hand=hand,
            drawn=drawn,
            buttons=buttons,
            hand_slot_tiles=slots,
            confidence=conf,
            image_size=(W, H),
        )

    def _parse_buttons(self, image: np.ndarray) -> VisibleButtons:
        names = ["hu", "qiao", "gang", "peng", "chi", "guo"]
        raw: Dict[str, float] = {}
        for name in names:
            roi = self.layout.button_rois.get(name)
            # 若无 ROI，但配置了按钮坐标，则在坐标附近开小窗
            if roi is None and name in self.layout.buttons:
                bx, by = self.layout.buttons[name]
                roi = (bx - 60, by - 40, 120, 80)
            raw[name] = _button_score(image, roi)

        thr = 0.18
        return VisibleButtons(
            hu=raw.get("hu", 0) > thr,
            qiao=raw.get("qiao", 0) > thr,
            gang=raw.get("gang", 0) > thr,
            peng=raw.get("peng", 0) > thr,
            chi=raw.get("chi", 0) > thr,
            guo=raw.get("guo", 0) > thr,
            raw=raw,
        )


def list_expected_template_names() -> List[str]:
    return [t.code for t in ALL_TILES]

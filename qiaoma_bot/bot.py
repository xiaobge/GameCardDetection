"""全自动主循环：截图 → 解析 → 决策 → ADB 点击。"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

from .adb.client import AdbClient
from .agent.policy import Action, ActionType, DecisionContext, QiaoMaPolicy
from .game.hand import HandState
from .game.tiles import Tile, parse_tiles
from .vision.layout import ScreenLayout, load_layout
from .vision.recognizer import ParseResult, ScreenParser, VisibleButtons

logger = logging.getLogger(__name__)


@dataclass
class BotConfig:
    layout_path: Path
    template_dir: Path
    serial: Optional[str] = None
    loop_interval: float = 0.55
    dry_run: bool = False
    mock_hand: Optional[str] = None  # 调试用手牌编码
    save_debug_dir: Optional[Path] = None


class QiaoMaBot:
    def __init__(self, cfg: BotConfig) -> None:
        self.cfg = cfg
        self.layout: ScreenLayout = load_layout(cfg.layout_path)
        self.adb = AdbClient(serial=cfg.serial)
        self.parser = ScreenParser(self.layout, cfg.template_dir)
        self.policy = QiaoMaPolicy()
        self.hand = HandState()
        self.knocked_ui = False

    def run_forever(self) -> None:
        logger.info(
            "启动敲麻全自动循环 dry_run=%s serial=%s",
            self.cfg.dry_run,
            self.cfg.serial,
        )
        if not self.cfg.dry_run and not self.cfg.mock_hand:
            self.adb.ensure_device()
        while True:
            try:
                self.step()
            except KeyboardInterrupt:
                logger.info("用户中断")
                break
            except Exception:
                logger.exception("本轮异常，继续")
            time.sleep(self.cfg.loop_interval)

    def step(self) -> Action:
        parsed = self._capture_and_parse()
        self._sync_hand(parsed)
        ctx = DecisionContext(
            hand=self.hand,
            buttons=parsed.buttons,
            discard_from_other=None,
            from_upper=True,
        )
        action = self.policy.decide(ctx)
        logger.info(
            "手牌=%s 敲=%s 按钮=%s → %s (%s)",
            " ".join(t.code for t in self.hand.concealed),
            self.hand.knocked,
            parsed.buttons,
            action.type.value,
            action.reason,
        )
        self._execute(action, parsed)
        # 出牌后若可敲，补一次敲
        if action.type == ActionType.DISCARD and not self.cfg.dry_run:
            time.sleep(0.35)
            parsed2 = self._capture_and_parse()
            self.hand.knocked = self.hand.knocked or self.knocked_ui
            if self.policy.suggest_knock_after_discard(self.hand, parsed2.buttons):
                self._execute(
                    Action(ActionType.QIAO, reason="出牌后听牌敲"),
                    parsed2,
                )
        return action

    def _capture_and_parse(self) -> ParseResult:
        if self.cfg.mock_hand:
            tiles = parse_tiles(self.cfg.mock_hand)
            return ParseResult(
                hand=tiles,
                drawn=None,
                buttons=VisibleButtons(),
                hand_slot_tiles=list(tiles),
                confidence=1.0,
            )

        img = self.adb.screencap_bgr()
        if self.cfg.save_debug_dir:
            self.cfg.save_debug_dir.mkdir(parents=True, exist_ok=True)
            ts = int(time.time() * 1000)
            path = self.cfg.save_debug_dir / f"frame_{ts}.png"
            import cv2

            cv2.imwrite(str(path), img)

        parsed = self.parser.parse(img)
        if parsed.image_size != (0, 0):
            w, h = parsed.image_size
            if (w, h) != (self.layout.width, self.layout.height):
                logger.warning(
                    "截图分辨率 %sx%s 与布局配置 %sx%s 不一致，请重新标定",
                    w,
                    h,
                    self.layout.width,
                    self.layout.height,
                )
        return parsed

    def _sync_hand(self, parsed: ParseResult) -> None:
        if parsed.hand:
            self.hand.concealed = list(parsed.hand)
            self.hand.sort_concealed()
        if parsed.drawn is not None:
            # 若摸牌不在 hand 列表里则补上
            codes = [t.code for t in self.hand.concealed]
            if parsed.drawn.code not in codes or codes.count(parsed.drawn.code) == 0:
                self.hand.concealed.append(parsed.drawn)
                self.hand.sort_concealed()
            self.hand.last_draw = parsed.drawn
        if self.knocked_ui:
            self.hand.knocked = True

    def _execute(self, action: Action, parsed: ParseResult) -> None:
        if action.type == ActionType.WAIT:
            return
        if self.cfg.dry_run:
            logger.info("[dry-run] 跳过点击: %s", action)
            return

        if action.type == ActionType.DISCARD:
            if action.tile is None:
                return
            idx = self._find_slot_index(parsed, action.tile)
            if idx is None:
                # 退化为按手牌区域估算
                idx = min(
                    self.hand.concealed.index(action.tile)
                    if action.tile in self.hand.concealed
                    else 0,
                    self.layout.hand_slots - 1,
                )
            pt = self.layout.slot_center(idx)
            # 许多 App 需要点一次选中再点打出；这里双击同位置
            self.adb.tap_point(pt)
            self.adb.tap_point(pt)
            try:
                self.hand.remove_tile(action.tile)
            except ValueError:
                pass
            return

        btn_map = {
            ActionType.HU: "hu",
            ActionType.QIAO: "qiao",
            ActionType.GANG: "gang",
            ActionType.PENG: "peng",
            ActionType.CHI: "chi",
            ActionType.GUO: "guo",
        }
        name = btn_map.get(action.type)
        if not name:
            return
        point = self.layout.buttons.get(name)
        if not point:
            logger.error("布局未配置按钮坐标: %s", name)
            return
        self.adb.tap_point(point)
        if action.type == ActionType.QIAO:
            self.knocked_ui = True
            self.hand.knocked = True
        if action.type == ActionType.HU:
            logger.info("已点击胡牌")

    def _find_slot_index(self, parsed: ParseResult, tile: Tile) -> Optional[int]:
        # 从右往左找（刚摸的常在右侧）
        for i in range(len(parsed.hand_slot_tiles) - 1, -1, -1):
            t = parsed.hand_slot_tiles[i]
            if t is not None and t.code == tile.code:
                return i
        return None

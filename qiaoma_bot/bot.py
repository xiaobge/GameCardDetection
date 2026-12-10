"""全自动主循环：截图 → 解析 → 决策 → ADB 点击。"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from .adb.client import AdbClient
from .agent.policy import Action, ActionType, DecisionContext, QiaoMaPolicy
from .game.hand import HandState
from .game.tiles import Tile, parse_tiles
from .vision.layout import (
    ScreenLayout,
    load_haling_app,
    load_layout,
    pick_haling_layout,
)
from .vision.recognizer import ParseResult, ScreenParser, VisibleButtons

logger = logging.getLogger(__name__)


@dataclass
class BotConfig:
    layout_path: Path
    template_dir: Path
    serial: Optional[str] = None
    loop_interval: float = 0.55
    dry_run: bool = False
    mock_hand: Optional[str] = None
    save_debug_dir: Optional[Path] = None
    # 哈灵
    app_config_path: Optional[Path] = None
    require_foreground: bool = True
    package: Optional[str] = None
    auto_pick_layout: bool = True
    must_hu_after_knock: bool = True
    discard_mode: str = "double_tap"


class QiaoMaBot:
    def __init__(self, cfg: BotConfig) -> None:
        self.cfg = cfg
        self.root = Path(__file__).resolve().parent
        self.app_cfg = (
            load_haling_app(cfg.app_config_path) if cfg.app_config_path else {}
        )
        self.package = cfg.package or self.app_cfg.get("package")
        self.layout: ScreenLayout = load_layout(cfg.layout_path)
        self.adb = AdbClient(serial=cfg.serial)
        self.parser = ScreenParser(self.layout, cfg.template_dir)
        self.policy = QiaoMaPolicy(
            must_hu_after_knock=cfg.must_hu_after_knock
            or bool((self.app_cfg.get("qiaoma") or {}).get("must_hu_after_knock", True))
        )
        self.hand = HandState()
        self.knocked_ui = False
        self._layout_ready = False

    def run_forever(self) -> None:
        logger.info(
            "启动哈灵敲麻循环 dry_run=%s package=%s layout=%s",
            self.cfg.dry_run,
            self.package,
            self.cfg.layout_path.name,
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
        if (
            self.cfg.require_foreground
            and self.package
            and not self.cfg.mock_hand
            and not self.cfg.dry_run
        ):
            fg = self.adb.foreground_package()
            if fg and fg != self.package:
                logger.warning("前台不是哈灵(%s)，当前=%s，跳过", self.package, fg)
                return Action(ActionType.WAIT, reason="前台非目标 App")

        parsed = self._capture_and_parse()
        if not self.cfg.mock_hand and not parsed.hand:
            logger.info("未识别到手牌，忽略按钮并等待")
            return Action(ActionType.WAIT, reason="未识别到手牌")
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

    def _ensure_layout_for_image(self, w: int, h: int) -> None:
        if self._layout_ready and (w, h) == (self.layout.width, self.layout.height):
            return

        if self.cfg.auto_pick_layout and self.app_cfg:
            layout_path = pick_haling_layout(self.app_cfg, w, h, self.root)
            if layout_path.exists():
                self.layout = load_layout(layout_path)
                self.cfg.layout_path = layout_path
                logger.info("按分辨率选用布局: %s (%sx%s)", layout_path.name, w, h)

        if (w, h) != (self.layout.width, self.layout.height):
            logger.info(
                "将布局从 %sx%s 缩放到截图 %sx%s",
                self.layout.width,
                self.layout.height,
                w,
                h,
            )
            self.layout = self.layout.scaled_to(w, h)

        self.parser = ScreenParser(self.layout, self.cfg.template_dir)
        self._layout_ready = True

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
        h, w = img.shape[:2]
        self._ensure_layout_for_image(w, h)

        if self.cfg.save_debug_dir:
            self.cfg.save_debug_dir.mkdir(parents=True, exist_ok=True)
            ts = int(time.time() * 1000)
            path = self.cfg.save_debug_dir / f"frame_{ts}.png"
            import cv2

            cv2.imwrite(str(path), img)

        return self.parser.parse(img)

    def _sync_hand(self, parsed: ParseResult) -> None:
        if parsed.hand:
            self.hand.concealed = list(parsed.hand)
            self.hand.sort_concealed()
        if parsed.drawn is not None:
            # 第 14 张已经在手牌槽里，不要再按牌码追加，否则孤张会被算成两张。
            in_slots = any(
                t is not None and t.code == parsed.drawn.code for t in parsed.hand_slot_tiles
            )
            if not in_slots:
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
                try:
                    idx = self.hand.concealed.index(action.tile)
                except ValueError:
                    idx = 0
                idx = min(idx, self.layout.hand_slots - 1)
            pt = self.layout.slot_center(idx)
            mode = self.cfg.discard_mode or (
                (self.app_cfg.get("discard") or {}).get("mode") or "double_tap"
            )
            self.adb.tap_point(pt)
            if mode == "double_tap":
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
        for i in range(len(parsed.hand_slot_tiles) - 1, -1, -1):
            t = parsed.hand_slot_tiles[i]
            if t is not None and t.code == tile.code:
                return i
        return None

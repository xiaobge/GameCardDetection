"""上海敲麻决策：优先胡/敲/杠，弃牌按向听效率启发式。"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import List, Optional, Sequence

from ..game.hand import HandState
from ..game.rules import (
    can_an_gang,
    can_bu_gang,
    can_ming_gang,
    can_peng,
    can_win,
    chi_options,
    is_ready,
    legal_discards,
    waiting_tiles,
)
from ..game.tiles import Tile
from ..game.win_check import ukeire_after_discard, waiting_tiles_for
from ..vision.recognizer import VisibleButtons


class ActionType(str, Enum):
    HU = "hu"
    QIAO = "qiao"
    GANG = "gang"
    PENG = "peng"
    CHI = "chi"
    GUO = "guo"
    DISCARD = "discard"
    WAIT = "wait"


@dataclass
class Action:
    type: ActionType
    tile: Optional[Tile] = None
    chi_tiles: Optional[tuple[Tile, Tile, Tile]] = None
    reason: str = ""


@dataclass
class DecisionContext:
    hand: HandState
    buttons: VisibleButtons
    # 别人打出的牌（若按钮弹出且能识别）
    discard_from_other: Optional[Tile] = None
    from_upper: bool = False  # 是否上家打出（才能吃）
    prefer_early_knock: bool = True
    min_waits_to_knock: int = 1


class QiaoMaPolicy:
    """规则优先的自动打牌策略。"""

    def __init__(self, must_hu_after_knock: bool = True) -> None:
        # 哈灵敲麻：听后有和必和、有铳必抓
        self.must_hu_after_knock = must_hu_after_knock

    def decide(self, ctx: DecisionContext) -> Action:
        hand = ctx.hand
        btn = ctx.buttons

        # 1) 能胡必胡（敲麻漏胡会锁；哈灵听后必胡）
        if btn.hu:
            if hand.knocked and not hand.hu_locked:
                return Action(ActionType.HU, reason="已敲可胡（必胡）")
            if self.must_hu_after_knock:
                return Action(ActionType.HU, reason="检测到胡按钮（哈灵优先点胡）")
            return Action(ActionType.HU, reason="检测到胡按钮")

        # 2) 杠
        if btn.gang:
            an = can_an_gang(hand)
            bu = can_bu_gang(hand)
            if an or bu or (
                ctx.discard_from_other and can_ming_gang(hand, ctx.discard_from_other)
            ):
                tile = (an or bu or [ctx.discard_from_other])[0]
                return Action(ActionType.GANG, tile=tile, reason="可杠")

        # 3) 碰：敲后不碰；未敲时若碰后更快听则碰
        if btn.peng and ctx.discard_from_other and can_peng(hand, ctx.discard_from_other):
            if not hand.knocked and self._peng_helps(hand, ctx.discard_from_other):
                return Action(
                    ActionType.PENG,
                    tile=ctx.discard_from_other,
                    reason="碰后更易成型",
                )
            if not hand.knocked and btn.guo:
                return Action(ActionType.GUO, reason="碰收益不高，过")

        # 4) 吃：仅上家，且未敲；偏保守，听牌前少吃保门清
        if btn.chi and ctx.from_upper and ctx.discard_from_other and not hand.knocked:
            opts = chi_options(hand, ctx.discard_from_other)
            if opts and hand.is_menqing() is False:
                # 已破门清则更积极吃
                return Action(
                    ActionType.CHI,
                    tile=ctx.discard_from_other,
                    chi_tiles=opts[0],
                    reason="已破门清，吃进",
                )
            if opts and self._chi_reaches_ready(hand, opts[0], ctx.discard_from_other):
                return Action(
                    ActionType.CHI,
                    tile=ctx.discard_from_other,
                    chi_tiles=opts[0],
                    reason="吃后听牌",
                )
            if btn.guo:
                return Action(ActionType.GUO, reason="保门清，不吃")

        # 有操作按钮但策略选择过
        if btn.guo and (btn.peng or btn.chi or btn.gang) and not btn.hu:
            # 上面没返回动作时
            if hand.knocked:
                return Action(ActionType.GUO, reason="已敲，不吃碰")

        # 5) 出牌 / 敲。只在认全 14 张时打出。
        # 漏认几张时张数会落成 11、8 等，不能当成已经吃碰后的出牌回合。
        # 花牌还在手里时是补花，游戏会自动换牌，这时打出会打错。
        if any(t.is_flower for t in hand.concealed):
            return Action(ActionType.WAIT, reason="手里有花牌，等补花")
        n_concealed = hand.total_concealed()
        if n_concealed != 14:
            if btn.qiao and is_ready(hand) and n_concealed in (1, 4, 7, 10, 13):
                waits_now = waiting_tiles(hand)
                if len(waits_now) >= ctx.min_waits_to_knock:
                    return Action(ActionType.QIAO, reason=f"听 {len(waits_now)} 口，敲")
            return Action(
                ActionType.WAIT,
                reason=f"手牌 {n_concealed} 张，未轮到出牌",
            )

        discards = legal_discards(hand)
        if not discards:
            if btn.qiao and is_ready(hand):
                return Action(ActionType.QIAO, reason="听牌可敲")
            return Action(ActionType.WAIT, reason="无可出牌，等待")

        best_tile, waits = self._best_discard(hand, discards)
        return Action(
            ActionType.DISCARD,
            tile=best_tile,
            reason=f"弃 {best_tile}，预估听口 {len(waits)}",
        )

    def suggest_knock_after_discard(self, hand: HandState, buttons: VisibleButtons) -> bool:
        if not buttons.qiao or hand.knocked:
            return False
        return is_ready(hand)

    def _best_discard(
        self, hand: HandState, candidates: Sequence[Tile]
    ) -> tuple[Tile, List[Tile]]:
        best = candidates[0]
        best_waits: List[Tile] = []
        best_key = (-1, -999)

        for d in candidates:
            waits, n = ukeire_after_discard(
                hand.concealed, d, extra_melds=len(hand.melds)
            )
            # 优先：听口多；其次：孤立幺九/风优先打
            isolation = self._isolation_score(hand, d)
            key = (n, isolation)
            if key > best_key:
                best_key = key
                best = d
                best_waits = waits
        return best, best_waits

    def _isolation_score(self, hand: HandState, tile: Tile) -> int:
        counts = hand.concealed_counts()
        c = counts.get(tile.code, 0)
        score = 0
        if c == 1:
            score += 2
        if tile.is_wind:
            score += 3
        if tile.is_number and tile.num in (1, 9):
            score += 2
        if tile.is_number:
            for neigh in (tile.prev_in_suit(), tile.next_in_suit()):
                if neigh and counts.get(neigh.code, 0):
                    score -= 2
        return score

    def _peng_helps(self, hand: HandState, tile: Tile) -> bool:
        # 简化：手里正好一对，碰后手牌张数合适
        return hand.concealed_counts().get(tile.code, 0) == 2

    def _chi_reaches_ready(
        self,
        hand: HandState,
        chi: tuple[Tile, Tile, Tile],
        taken: Tile,
    ) -> bool:
        trial = hand.copy()
        need = [t for t in chi if t.code != taken.code]
        try:
            for t in need:
                trial.remove_tile(t)
        except ValueError:
            return False
        # 吃后需再打一张，检查是否存在打法能听
        for d in list({t.code: t for t in trial.concealed}.values()):
            waits = waiting_tiles_for(
                self._without(trial.concealed, d),
                extra_melds=len(trial.melds) + 1,
            )
            if waits:
                return True
        return False

    @staticmethod
    def _without(tiles: List[Tile], discard: Tile) -> List[Tile]:
        out = list(tiles)
        for i, t in enumerate(out):
            if t.code == discard.code:
                out.pop(i)
                break
        return out

"""上海敲麻规则：胡/听/吃碰杠合法性与计分。"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple

from .hand import HandState, Meld, MeldType
from .tiles import Tile, tiles_to_counts
from .win_check import is_standard_win, waiting_tiles_for


def can_win(
    hand: HandState,
    winning_tile: Tile,
    *,
    self_draw: bool,
    already_in_hand: bool = False,
) -> bool:
    """是否可胡。

    - 必须已敲（天胡/地胡例外由上层标志处理）
    - 敲后漏胡则锁死
    - 点炮至少 1 花；自摸不限花
    """
    if hand.hu_locked:
        return False
    if not hand.knocked:
        return False
    if not self_draw and len(hand.flowers) < 1:
        return False

    tiles = list(hand.concealed)
    if not already_in_hand:
        tiles = tiles + [winning_tile]
    return is_standard_win(tiles, extra_melds=len(hand.melds))


def waiting_tiles(hand: HandState) -> List[Tile]:
    return waiting_tiles_for(hand.concealed, extra_melds=len(hand.melds))


def is_ready(hand: HandState) -> bool:
    return bool(waiting_tiles(hand))


def legal_discards(hand: HandState) -> List[Tile]:
    """可打出的牌。敲后只能打刚摸到的；花不可打；刚吃进的相关牌受限。"""
    if hand.knocked:
        if hand.last_draw is None:
            return []
        return [hand.last_draw]

    forbidden = {t.code for t in hand.just_chi_forbidden}
    out: List[Tile] = []
    seen = set()
    for t in hand.concealed:
        if t.is_flower:
            continue
        if t.code in forbidden:
            continue
        if t.code in seen:
            continue
        seen.add(t.code)
        out.append(t)
    return out


def chi_options(hand: HandState, tile: Tile) -> List[Tuple[Tile, Tile, Tile]]:
    """吃上家打出的牌，返回可用的三张组合（含打出牌）。敲后不可吃。"""
    if hand.knocked or not tile.is_number:
        return []

    counts = hand.concealed_counts()
    opts: List[Tuple[Tile, Tile, Tile]] = []
    n, s = tile.num, tile.suit

    candidates = [
        (n - 2, n - 1, n),
        (n - 1, n, n + 1),
        (n, n + 1, n + 2),
    ]
    for a, b, c in candidates:
        if not (1 <= a <= 9 and 1 <= b <= 9 and 1 <= c <= 9):
            continue
        need = [f"{a}{s}", f"{b}{s}", f"{c}{s}"]
        need.remove(tile.code)
        if all(counts.get(x, 0) >= 1 for x in need):
            opts.append((Tile(f"{a}{s}"), Tile(f"{b}{s}"), Tile(f"{c}{s}")))
    return opts


def can_peng(hand: HandState, tile: Tile) -> bool:
    if hand.knocked or tile.is_flower:
        return False
    return hand.concealed_counts().get(tile.code, 0) >= 2


def can_ming_gang(hand: HandState, tile: Tile) -> bool:
    if hand.knocked or tile.is_flower:
        return False
    return hand.concealed_counts().get(tile.code, 0) >= 3


def can_an_gang(hand: HandState) -> List[Tile]:
    """可暗杠的牌。敲后仅当刚摸到的那张能暗杠且不改听口。"""
    counts = hand.concealed_counts()
    cands = [Tile(c) for c, n in counts.items() if n >= 4 and not Tile(c).is_flower]
    if not hand.knocked:
        return cands
    if hand.last_draw is None:
        return []
    out = []
    for t in cands:
        if t.code != hand.last_draw.code:
            continue
        # 杠后听口不变
        trial = hand.copy()
        for _ in range(4):
            trial.remove_tile(t)
        trial.melds.append(Meld(MeldType.AN_GANG, [t] * 4))
        if set(x.code for x in waiting_tiles(trial)) == set(
            x.code for x in waiting_tiles(hand)
        ):
            out.append(t)
    return out


def can_bu_gang(hand: HandState) -> List[Tile]:
    """碰后再摸到第 4 张可补杠。"""
    peng_codes = {
        m.tiles[0].code
        for m in hand.melds
        if m.meld_type == MeldType.PENG
    }
    counts = hand.concealed_counts()
    cands = [
        Tile(c)
        for c in peng_codes
        if counts.get(c, 0) >= 1 and not Tile(c).is_flower
    ]
    if not hand.knocked:
        return cands
    if hand.last_draw is None:
        return []
    return [t for t in cands if t.code == hand.last_draw.code]


def chi_forbidden_after(call: Tuple[Tile, Tile, Tile], taken: Tile) -> List[Tile]:
    """吃进后本巡不能立刻打出的牌（吃进张及另侧边缘，大吊除外由上层处理）。"""
    nums = sorted(t.num for t in call)
    suit = taken.suit
    forbidden = [taken]
    # 常见桌规：吃 2 万（用 3,4）后不能立刻打 5；吃边张时限制另一边
    if taken.num == nums[0] and nums[2] < 9:
        forbidden.append(Tile(f"{nums[2] + 1}{suit}"))
    if taken.num == nums[2] and nums[0] > 1:
        forbidden.append(Tile(f"{nums[0] - 1}{suit}"))
    return forbidden


def count_flowers(hand: HandState) -> int:
    """花数：明示花牌 + 风刻/杠加花 + 数牌杠加花。"""
    total = len(hand.flowers)

    # 手牌暗刻风牌
    counts = hand.concealed_counts()
    for code, n in counts.items():
        t = Tile(code)
        if t.is_wind and n >= 3:
            total += 1

    for m in hand.melds:
        head = m.tiles[0]
        if m.meld_type == MeldType.PENG and head.is_wind:
            total += 1
        elif m.meld_type in (MeldType.MING_GANG, MeldType.BU_GANG):
            total += 2 if head.is_wind else 1
        elif m.meld_type == MeldType.AN_GANG:
            total += 3 if head.is_wind else 2
    return total


@dataclass
class ScoreResult:
    flowers: int
    fan: int
    lezi: Optional[int]
    points_per_share: int
    tags: List[str]


def _is_all_pungs(hand: HandState, win_tiles: List[Tile]) -> bool:
    # 副露全是碰/杠
    for m in hand.melds:
        if m.meld_type == MeldType.CHI:
            return False
    # 手牌部分：标准形且无顺——简化：检查剩余能否全刻+将
    counts = tiles_to_counts(win_tiles)
    # 去掉一对后剩余是否全是刻
    for code, n in list(counts.items()):
        if n < 2:
            continue
        trial = dict(counts)
        trial[code] -= 2
        if trial[code] == 0:
            del trial[code]
        ok = True
        for c, cn in trial.items():
            if cn % 3 != 0:
                ok = False
                break
        if ok:
            return True
    return False


def _suits_used(hand: HandState, win_tiles: Sequence[Tile]) -> set[str]:
    suits = set()
    for t in win_tiles:
        if t.is_number:
            suits.add(t.suit)
        elif t.is_wind:
            suits.add("z")
    for m in hand.melds:
        for t in m.tiles:
            if t.is_number:
                suits.add(t.suit)
            elif t.is_wind:
                suits.add("z")
    return suits


def score_win(
    hand: HandState,
    winning_tile: Tile,
    *,
    self_draw: bool,
    already_in_hand: bool = False,
    menqing: Optional[bool] = None,
    gang_kai: bool = False,
    hai_di: bool = False,
    da_diao: bool = False,
    huang_fan: int = 0,
    kai_bao: bool = False,
    tian_hu: bool = False,
    di_hu: bool = False,
) -> ScoreResult:
    """计算一份分。勒子型大牌直接按勒；否则 (1+花)×2^番，封顶 20。"""
    tiles = list(hand.concealed)
    if not already_in_hand:
        tiles = tiles + [winning_tile]

    tags: List[str] = []
    flowers = count_flowers(hand)
    if menqing is None:
        menqing = hand.is_menqing()

    suits = _suits_used(hand, tiles)
    number_suits = suits - {"z"}
    all_pung = _is_all_pungs(hand, tiles)
    only_winds = number_suits == set() and "z" in suits
    qing = len(number_suits) == 1 and "z" not in suits
    hun = len(number_suits) == 1 and "z" in suits

    # 八花齐
    flower_only = [f for f in hand.flowers if f.suit == "f"]
    if len(flower_only) >= 8:
        return ScoreResult(flowers, 0, 2, 40, ["八花齐"])

    if tian_hu:
        return ScoreResult(flowers, 0, 2, 40, ["天胡"])
    if di_hu:
        return ScoreResult(flowers, 0, 2, 40, ["地胡"])

    # 勒子型
    if only_winds and all_pung:
        lezi = 4
        tags.append("风碰")
        if huang_fan or kai_bao:
            lezi *= 2
            tags.append("翻倍")
        return ScoreResult(flowers, 0, lezi, lezi * 20, tags)
    if only_winds:
        lezi = 2
        tags.append("风一色")
        if huang_fan or kai_bao:
            lezi *= 2
        return ScoreResult(flowers, 0, lezi, lezi * 20, tags)
    if qing and all_pung:
        lezi = 2
        tags.append("清碰")
        if huang_fan or kai_bao:
            lezi *= 2
        return ScoreResult(flowers, 0, lezi, lezi * 20, tags)
    if qing:
        lezi = 1
        tags.append("清一色")
        if huang_fan or kai_bao:
            lezi *= 2
        return ScoreResult(flowers, 0, lezi, lezi * 20, tags)

    fan = 0
    if menqing:
        fan += 1
        tags.append("门前清")
    if all_pung:
        fan += 1
        tags.append("碰碰胡")
    if hun:
        fan += 1
        tags.append("混一色")
    if gang_kai:
        fan += 1
        tags.append("杠开")
    if hai_di and self_draw:
        fan += 1
        tags.append("海底捞月")
    if da_diao:
        fan += 1
        tags.append("大吊车")
    fan += huang_fan
    if huang_fan:
        tags.append(f"黄翻×{huang_fan}")
    if kai_bao:
        fan += 1
        tags.append("开宝")

    points = (1 + flowers) * (2**fan)
    points = min(points, 20)
    return ScoreResult(flowers, fan, None, points, tags)

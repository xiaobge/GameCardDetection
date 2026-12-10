"""标准形（四面子 + 一对）判定。"""

from __future__ import annotations

from typing import Dict, List, Tuple

from .tiles import Tile, ALL_PLAYABLE, tiles_to_counts


def _remove(counts: Dict[str, int], code: str, n: int = 1) -> None:
    counts[code] -= n
    if counts[code] <= 0:
        del counts[code]


def _can_form_melds(counts: Dict[str, int]) -> bool:
    """剩余牌是否能全部拆成面子（顺/刻）。"""
    if not counts:
        return True

    code = min(counts)
    tile = Tile(code)
    c = counts[code]

    # 刻子
    if c >= 3:
        nxt = dict(counts)
        _remove(nxt, code, 3)
        if _can_form_melds(nxt):
            return True

    # 顺子（仅数牌）
    if tile.is_number and tile.num <= 7:
        a = code
        b = f"{tile.num + 1}{tile.suit}"
        cde = f"{tile.num + 2}{tile.suit}"
        if counts.get(b, 0) >= 1 and counts.get(cde, 0) >= 1:
            nxt = dict(counts)
            _remove(nxt, a)
            _remove(nxt, b)
            _remove(nxt, cde)
            if _can_form_melds(nxt):
                return True

    return False


def is_standard_win(tiles: List[Tile], extra_melds: int = 0) -> bool:
    """判断 concealed 手牌 + 已有副露数 是否构成标准胡。

    tiles 应包含将要胡进的那张（共 3*(4-extra_melds)+2 张）。
    """
    need_melds = 4 - extra_melds
    need_tiles = need_melds * 3 + 2
    if len(tiles) != need_tiles:
        return False

    counts = tiles_to_counts(tiles)
    # 试每一个可能的对子
    for code, n in list(counts.items()):
        if n < 2:
            continue
        trial = dict(counts)
        _remove(trial, code, 2)
        if _can_form_melds(trial):
            return True
    return False


def waiting_tiles_for(tiles: List[Tile], extra_melds: int = 0) -> List[Tile]:
    """听牌时，差一张可胡的牌列表。tiles 为当前手牌（未包含进张）。"""
    need_melds = 4 - extra_melds
    need_tiles = need_melds * 3 + 1
    if len(tiles) != need_tiles:
        return []

    waits: List[Tile] = []
    for cand in ALL_PLAYABLE:
        trial = list(tiles) + [cand]
        if is_standard_win(trial, extra_melds):
            waits.append(cand)
    return waits


def ukeire_after_discard(
    tiles: List[Tile], discard: Tile, extra_melds: int = 0
) -> Tuple[List[Tile], int]:
    """打出 discard 后的听牌列表与进张种类数。"""
    remaining = list(tiles)
    removed = False
    for i, t in enumerate(remaining):
        if t.code == discard.code:
            remaining.pop(i)
            removed = True
            break
    if not removed:
        return [], 0
    waits = waiting_tiles_for(remaining, extra_melds)
    return waits, len(waits)

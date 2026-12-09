"""手牌与副露状态。"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import List, Optional

from .tiles import Tile, tiles_to_counts


class MeldType(str, Enum):
    CHI = "chi"
    PENG = "peng"
    MING_GANG = "ming_gang"  # 明杠 / 直杠
    BU_GANG = "bu_gang"  # 碰后再杠
    AN_GANG = "an_gang"


@dataclass
class Meld:
    meld_type: MeldType
    tiles: List[Tile]
    from_player: Optional[int] = None  # 0=自己, 1=下家, 2=对家, 3=上家
    called_tile: Optional[Tile] = None


@dataclass
class HandState:
    """自己的一手牌状态。"""

    concealed: List[Tile] = field(default_factory=list)
    melds: List[Meld] = field(default_factory=list)
    flowers: List[Tile] = field(default_factory=list)
    knocked: bool = False  # 已敲（报听）
    hu_locked: bool = False  # 敲后漏胡锁死
    last_draw: Optional[Tile] = None
    last_chi_tile: Optional[Tile] = None  # 本巡刚吃进的牌，不能立刻打出
    just_chi_forbidden: List[Tile] = field(default_factory=list)

    def copy(self) -> "HandState":
        return HandState(
            concealed=list(self.concealed),
            melds=[
                Meld(m.meld_type, list(m.tiles), m.from_player, m.called_tile)
                for m in self.melds
            ],
            flowers=list(self.flowers),
            knocked=self.knocked,
            hu_locked=self.hu_locked,
            last_draw=self.last_draw,
            last_chi_tile=self.last_chi_tile,
            just_chi_forbidden=list(self.just_chi_forbidden),
        )

    def concealed_counts(self) -> dict[str, int]:
        return tiles_to_counts(self.concealed)

    def total_concealed(self) -> int:
        return len(self.concealed)

    def open_meld_count(self) -> int:
        return len(self.melds)

    def is_menqing(self) -> bool:
        """门前清：没有吃碰明杠（暗杠仍算门清）。"""
        for m in self.melds:
            if m.meld_type != MeldType.AN_GANG:
                return False
        return True

    def sort_concealed(self) -> None:
        self.concealed.sort()

    def remove_tile(self, tile: Tile) -> None:
        for i, t in enumerate(self.concealed):
            if t.code == tile.code:
                self.concealed.pop(i)
                return
        raise ValueError(f"手牌中没有 {tile}")

    def add_tile(self, tile: Tile) -> None:
        self.concealed.append(tile)
        self.last_draw = tile
        self.sort_concealed()

    def add_flower(self, tile: Tile) -> None:
        self.flowers.append(tile)

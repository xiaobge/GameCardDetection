"""麻将牌编码。

编码约定（敲麻）：
- 数牌: 1m-9m（万）, 1p-9p（筒/饼）, 1s-9s（条）
- 风牌: 1z东 2z南 3z西 4z北（可打可碰可杠）
- 花牌（敲麻里中发白也算花）:
  5z中 6z发 7z白
  1f春 2f夏 3f秋 4f冬 5f梅 6f兰 7f竹 8f菊
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, List


SUIT_NAMES = {
    "m": "万",
    "p": "筒",
    "s": "条",
    "z": "字",
    "f": "花",
}

WIND_NAMES = {1: "东", 2: "南", 3: "西", 4: "北"}
DRAGON_NAMES = {5: "中", 6: "发", 7: "白"}
FLOWER_NAMES = {
    1: "春",
    2: "夏",
    3: "秋",
    4: "冬",
    5: "梅",
    6: "兰",
    7: "竹",
    8: "菊",
}


@dataclass(frozen=True, order=True)
class Tile:
    code: str

    def __post_init__(self) -> None:
        if len(self.code) < 2:
            raise ValueError(f"非法牌码: {self.code}")
        num = int(self.code[:-1])
        suit = self.code[-1]
        if suit not in SUIT_NAMES:
            raise ValueError(f"非法花色: {self.code}")
        if suit in ("m", "p", "s") and not 1 <= num <= 9:
            raise ValueError(f"非法数牌: {self.code}")
        if suit == "z" and not 1 <= num <= 7:
            raise ValueError(f"非法字牌: {self.code}")
        if suit == "f" and not 1 <= num <= 8:
            raise ValueError(f"非法花牌: {self.code}")

    @property
    def num(self) -> int:
        return int(self.code[:-1])

    @property
    def suit(self) -> str:
        return self.code[-1]

    @property
    def is_number(self) -> bool:
        return self.suit in ("m", "p", "s")

    @property
    def is_wind(self) -> bool:
        return self.suit == "z" and 1 <= self.num <= 4

    @property
    def is_dragon(self) -> bool:
        return self.suit == "z" and 5 <= self.num <= 7

    @property
    def is_flower(self) -> bool:
        return self.suit == "f" or self.is_dragon

    @property
    def is_playable(self) -> bool:
        """可打出的牌：万筒条 + 东南西北。中发白与花牌不可打。"""
        return self.is_number or self.is_wind

    def next_in_suit(self) -> "Tile | None":
        if not self.is_number or self.num >= 9:
            return None
        return Tile(f"{self.num + 1}{self.suit}")

    def prev_in_suit(self) -> "Tile | None":
        if not self.is_number or self.num <= 1:
            return None
        return Tile(f"{self.num - 1}{self.suit}")

    def display(self) -> str:
        if self.is_number:
            return f"{self.num}{SUIT_NAMES[self.suit]}"
        if self.is_wind:
            return WIND_NAMES[self.num]
        if self.is_dragon:
            return DRAGON_NAMES[self.num]
        return FLOWER_NAMES[self.num]

    def __str__(self) -> str:
        return self.display()


def tile(code: str) -> Tile:
    return Tile(code)


def is_flower(t: Tile | str) -> bool:
    if isinstance(t, str):
        t = Tile(t)
    return t.is_flower


def parse_tiles(text: str) -> List[Tile]:
    """解析空格/逗号分隔的牌码，如 '1m 2m 3m 1z'。"""
    parts = text.replace(",", " ").split()
    return [Tile(p) for p in parts]


def tiles_to_counts(tiles: Iterable[Tile]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for t in tiles:
        counts[t.code] = counts.get(t.code, 0) + 1
    return counts


def counts_to_tiles(counts: dict[str, int]) -> List[Tile]:
    out: List[Tile] = []
    for code in sorted(counts):
        out.extend([Tile(code)] * counts[code])
    return out


ALL_PLAYABLE: List[Tile] = (
    [Tile(f"{n}m") for n in range(1, 10)]
    + [Tile(f"{n}p") for n in range(1, 10)]
    + [Tile(f"{n}s") for n in range(1, 10)]
    + [Tile(f"{n}z") for n in range(1, 5)]
)

ALL_FLOWERS: List[Tile] = (
    [Tile(f"{n}z") for n in range(5, 8)]
    + [Tile(f"{n}f") for n in range(1, 9)]
)

ALL_TILES: List[Tile] = ALL_PLAYABLE + ALL_FLOWERS

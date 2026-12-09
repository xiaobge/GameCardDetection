"""敲麻核心规则与决策单测（不依赖 ADB/设备）。"""

from qiaoma_bot.agent.policy import ActionType, DecisionContext, QiaoMaPolicy
from qiaoma_bot.game.hand import HandState, Meld, MeldType
from qiaoma_bot.game.rules import can_win, is_ready, legal_discards, score_win, waiting_tiles
from qiaoma_bot.game.tiles import Tile, parse_tiles
from qiaoma_bot.game.win_check import is_standard_win
from qiaoma_bot.vision.recognizer import VisibleButtons


def test_standard_win_simple():
    tiles = parse_tiles("1m 2m 3m 4m 5m 6m 7m 8m 9m 1p 1p 1p 2s 2s")
    assert is_standard_win(tiles, extra_melds=0)


def test_waiting_and_knock_gate():
    hand = HandState(concealed=parse_tiles("1m 2m 3m 4m 5m 6m 7m 8m 9m 1p 1p 1p 2s"))
    waits = waiting_tiles(hand)
    assert Tile("2s") in waits
    assert is_ready(hand)

    # 未敲不能胡
    assert not can_win(hand, Tile("2s"), self_draw=True)
    hand.knocked = True
    assert can_win(hand, Tile("2s"), self_draw=True)
    # 点炮无花不能胡
    assert not can_win(hand, Tile("2s"), self_draw=False)
    hand.flowers = [Tile("5z")]
    assert can_win(hand, Tile("2s"), self_draw=False)


def test_knock_only_discard_drawn():
    hand = HandState(
        concealed=parse_tiles("1m 2m 3m 4m 5m 6m 7m 8m 9m 1p 1p 2s 2s 3s"),
        knocked=True,
        last_draw=Tile("3s"),
    )
    assert legal_discards(hand) == [Tile("3s")]


def test_score_qing_peng_lezi():
    hand = HandState(
        concealed=parse_tiles("1m 1m 1m 2m 2m 2m 3m 3m 3m 4m 4m 4m 5m"),
        knocked=True,
    )
    r = score_win(hand, Tile("5m"), self_draw=True)
    assert r.lezi == 2
    assert "清碰" in r.tags


def test_score_qing_yise_with_chi_meld():
    hand = HandState(
        concealed=parse_tiles("4m 5m 6m 7m 8m 9m 1m 1m 1m 2m"),
        melds=[Meld(MeldType.CHI, parse_tiles("1m 2m 3m"), from_player=3)],
        knocked=True,
        flowers=[Tile("5z")],
    )
    r = score_win(hand, Tile("2m"), self_draw=True)
    assert r.lezi == 1
    assert "清一色" in r.tags


def test_policy_prefers_hu_button():
    hand = HandState(
        concealed=parse_tiles("1m 2m 3m 4m 5m 6m 7m 8m 9m 1p 1p 1p 2s"),
        knocked=True,
        flowers=[Tile("5z")],
    )
    policy = QiaoMaPolicy()
    action = policy.decide(
        DecisionContext(hand=hand, buttons=VisibleButtons(hu=True, guo=True))
    )
    assert action.type == ActionType.HU


def test_policy_discard_improves_ready():
    hand = HandState(
        concealed=parse_tiles("1m 2m 3m 4m 5m 6m 7m 8m 9m 1p 1p 1p 2s 4z")
    )
    policy = QiaoMaPolicy()
    action = policy.decide(
        DecisionContext(hand=hand, buttons=VisibleButtons())
    )
    assert action.type == ActionType.DISCARD
    assert action.tile is not None
    assert action.tile.code == "4z"

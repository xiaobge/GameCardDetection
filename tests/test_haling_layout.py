"""哈灵布局相对坐标与选型。"""

from pathlib import Path

from qiaoma_bot.vision.layout import load_haling_app, load_layout, pick_haling_layout


ROOT = Path(__file__).resolve().parents[1] / "qiaoma_bot"


def test_relative_layout_converts_to_pixels():
    layout = load_layout(ROOT / "config/haling/layout_1920x1080.yaml")
    assert layout.width == 1920
    assert layout.height == 1080
    x, y, w, h = layout.hand_region
    assert 100 < x < 300
    assert y > 700
    assert w > 1000
    assert "hu" in layout.buttons
    assert layout.buttons["hu"][0] > 1500


def test_scaled_to_keeps_ratios():
    layout = load_layout(ROOT / "config/haling/layout_1920x1080.yaml")
    scaled = layout.scaled_to(2400, 1080)
    assert scaled.width == 2400
    assert scaled.buttons["hu"][0] > layout.buttons["hu"][0]


def test_pick_layout_by_resolution():
    app = load_haling_app(ROOT / "config/haling/app.yaml")
    assert app["package"] == "com.boxiang.friend.shmj"
    p = pick_haling_layout(app, 1920, 1080, ROOT)
    assert p.name == "layout_1920x1080.yaml"
    p2 = pick_haling_layout(app, 1080, 2400, ROOT)
    assert p2.name == "layout_1080x2400.yaml"

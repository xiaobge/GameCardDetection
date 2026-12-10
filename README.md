# 哈灵麻将 · 上海敲麻 ADB 全自动

对准 **哈灵麻将**（安卓 `com.boxiang.friend.shmj`）的上海敲麻：ADB 截屏识别手牌/按钮，自动吃碰杠敲胡与出牌。

详细步骤见 [`docs/haling.md`](docs/haling.md)。

## 规则口径（哈灵敲麻）

- 144 张；**中发白算花**（与 8 张花牌共 20 花）
- **听后须敲才能胡**；哈灵桌规：**有和必和、有铳必抓**
- 点炮至少 1 花；计分按花/番/勒子（见 `qiaoma_bot/game/rules.py`）

## 架构

```
ADB 截图 → 哈灵布局 ROI + 模板 → 手牌/按钮
        → 敲麻规则 → 决策 → ADB 点击
```

| 模块 | 作用 |
|------|------|
| `config/haling/` | 包名、多分辨率相对坐标布局 |
| `adb/` | screencap / tap；前台包名检测 |
| `vision/` | 相对坐标、自动缩放、模板匹配 |
| `game/` | 听胡/敲/花数勒子 |
| `agent/` | 胡优先（必胡）> 杠 > 碰吃 > 弃牌 > 敲 |

## 快速开始（哈灵）

```bash
pip install -r requirements.txt
adb devices
adb shell pm path com.boxiang.friend.shmj

# 进入敲麻对局后探测
python -m qiaoma_bot.tools.detect_haling
python -m qiaoma_bot.tools.capture_screen

# 微调 config/haling/layout_*.yaml，采集模板到 assets/templates/haling/
python -m qiaoma_bot --dry-run
python -m qiaoma_bot --live
```

无设备测决策：

```bash
python -m qiaoma_bot --once --mock-hand "1m 2m 3m 4m 5m 6m 7m 8m 9m 1p 1p 1p 2s 4z"
```

## 牌码

| 类型 | 编码 |
|------|------|
| 万/筒/条 | `1m`-`9m` / `1p`-`9p` / `1s`-`9s` |
| 风 | `1z`东 `2z`南 `3z`西 `4z`北 |
| 中发白（花） | `5z` `6z` `7z` |
| 花牌 | `1f`-`8f` 春夏秋冬梅兰竹菊 |

## 测试

```bash
python3 -m pytest -q
```

## 注意

- 仅供学习与个人技术验证；请遵守哈灵用户协议
- 布局 YAML 是经验初值，**必须按你的机型截图标定**
- iOS 无系统 ADB；请用安卓真机/模拟器

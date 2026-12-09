# 上海敲麻 · ADB 全自动

通过 ADB 截取手机屏幕，识别手牌与操作按钮，按**上海敲麻**规则自动吃碰杠敲胡与出牌。

## 规则口径（默认）

- 144 张；**中发白 + 春夏秋冬梅兰竹菊共 20 花**，摸到即补，花不能打
- 东南西北当普通牌，可碰可杠
- **听牌后必须「敲」才能胡**；敲后锁牌，漏胡锁死
- 点炮至少 1 花，自摸不限花
- 计分：`(1+花)×2^番`，普通牌封顶 1 勒＝20 分；清一色等大牌按勒子

各地桌规略有出入，逻辑集中在 `qiaoma_bot/game/rules.py`，可按你的 App 再调。

## 架构

```
截图(ADB) → 屏幕解析(ROI+模板) → 手牌/按钮状态
      → 敲麻规则校验 → 决策策略 → ADB 点击
```

| 模块 | 作用 |
|------|------|
| `adb/` | screencap / tap / swipe |
| `vision/` | 布局 YAML、按钮检测、牌面模板匹配 |
| `game/` | 牌编码、听胡判定、敲麻规则与计分 |
| `agent/` | 全自动决策（胡>杠>碰/吃>出牌>敲） |
| `bot.py` | 主循环 |

## 快速开始

```bash
pip install -r requirements.txt

# 1) 连接手机，打开麻将 App 对局页
adb devices

# 2) 截一张图，标定 layout
python -m qiaoma_bot.tools.capture_screen
# 编辑 qiaoma_bot/config/layout.example.yaml
#   → 复制为 layout.yaml，并在 bot.yaml 里指向它

# 3) 从截图裁切牌面模板到 assets/templates/（文件名=牌码，如 1m.png、5z.png）
python -m qiaoma_bot.tools.capture_templates --image qiaoma_bot/assets/samples/xxx.png

# 4) 先 dry-run 看决策日志
python -m qiaoma_bot --dry-run

# 5) 实机点击
python -m qiaoma_bot --live
```

无设备时可用模拟手牌测决策：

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

## 标定要点

1. `width`/`height` 必须与 `adb exec-out screencap` 分辨率一致  
2. `hand_region` / `hand_slots` 对齐自己的手牌栏  
3. `buttons` 填胡/敲/杠/碰/吃/过的中心坐标  
4. 模板图尽量裁成单张牌、去掉背景；阈值 `template_threshold` 可调  

识别不准时：把 `save_debug_dir` 打开，对照裁切槽位是否偏移。

## 测试

```bash
pytest -q
```

## 注意

- 仅供学习与个人技术验证；请遵守目标 App 用户协议与当地法规  
- 模板匹配依赖你的具体皮肤/分辨率，换机或换皮肤需重新标定  
- 副露、牌河、他人出牌识别仍可增强；当前优先保证「自己的手牌 + 按钮」闭环

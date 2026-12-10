# 哈灵麻将接入说明

目标 App：**哈灵麻将**（安卓包名 `com.boxiang.friend.shmj`）  
玩法：**上海敲麻**（听后敲才能胡；哈灵桌规听后有和必和、有铳必抓）

## 1. 环境

```bash
pip install -r requirements.txt
adb devices
adb shell pm path com.boxiang.friend.shmj   # 确认已安装
```

## 2. 探测分辨率与前台

打开哈灵并进入**敲麻对局页**（多为横屏），然后：

```bash
python -m qiaoma_bot.tools.detect_haling
```

会打印 `screencap` 分辨率，并推荐 `config/haling/layout_*.yaml`。

已内置：

| 分辨率 | 文件 |
|--------|------|
| 1920×1080 横屏 | `layout_1920x1080.yaml` |
| 2400×1080 横屏 | `layout_2400x1080.yaml` |
| 1080×1920 竖屏 | `layout_1080x1920.yaml` |
| 1080×2400 竖屏 | `layout_1080x2400.yaml` |

坐标默认是 **0~1 相对值**，换机同比例时可少改。

## 3. 标定布局

```bash
python -m qiaoma_bot.tools.capture_screen
```

用看图软件量：

1. **手牌条** → `hand_region`
2. **胡/敲/杠/碰/吃/过** 中心 → `buttons`
3. 可选按钮色块窗 → `button_rois`

改对应 `layout_*.yaml` 后先 dry-run。

## 4. 采集牌面模板

对局中截一张手牌清晰的图：

```bash
python -m qiaoma_bot.tools.capture_templates --image qiaoma_bot/assets/samples/xxx.png \
  --out-dir qiaoma_bot/assets/templates/haling
```

文件名用牌码：`1m.png` … `9s.png`、`1z`–`4z`、花 `5z/6z/7z` 与 `1f`–`8f`。

## 5. 运行

```bash
# 只看决策，不点击
python -m qiaoma_bot --dry-run

# 实机全自动（需前台是哈灵）
python -m qiaoma_bot --live
```

## 注意

- 布局初值是经验估算，**必须按你的机型截图微调**后才能稳
- 哈灵有防作弊与自动摸打；本项目仅供个人技术学习
- iOS 包名不同且无系统 ADB，请用安卓机或安卓模拟器

#!/usr/bin/env bash
# 在「已连接手机」的电脑上运行哈灵敲麻 bot
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if ! command -v adb >/dev/null 2>&1; then
  echo "未找到 adb。请先安装 Android platform-tools 并加入 PATH。"
  exit 1
fi

echo "==> adb devices"
adb start-server
adb devices -l
if ! adb devices | awk 'NR>1 && $2=="device"{found=1} END{exit !found}'; then
  echo "没有可用设备。请：开启开发者选项/USB 调试，并允许这台电脑调试。"
  exit 1
fi

echo "==> 检查哈灵包名"
if ! adb shell pm path com.boxiang.friend.shmj >/dev/null 2>&1; then
  echo "手机上未安装哈灵麻将 (com.boxiang.friend.shmj)"
  exit 1
fi
adb shell pm path com.boxiang.friend.shmj

python3 -m pip install -q -r requirements.txt

export PYTHONPATH="$ROOT${PYTHONPATH:+:$PYTHONPATH}"

MODE="${1:-detect}"
case "$MODE" in
  detect)
    echo "==> 请先打开哈灵并进入上海敲麻对局，然后探测"
    python3 -m qiaoma_bot.tools.detect_haling
    ;;
  shot)
    python3 -m qiaoma_bot.tools.capture_screen
    ;;
  dry)
    echo "==> dry-run（不点击）"
    python3 -m qiaoma_bot --dry-run
    ;;
  live)
    echo "==> LIVE 实机点击。Ctrl+C 停止"
    python3 -m qiaoma_bot --live
    ;;
  mock)
    python3 -m qiaoma_bot --once --dry-run \
      --mock-hand "1m 2m 3m 4m 5m 6m 7m 8m 9m 1p 1p 1p 2s 4z"
    ;;
  *)
    echo "用法: $0 [detect|shot|dry|live|mock]"
    exit 1
    ;;
esac

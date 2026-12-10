"""入口：python -m qiaoma_bot"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

import yaml

from .bot import BotConfig, QiaoMaBot


def _setup_logging(verbose: bool) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="哈灵麻将 · 上海敲麻 ADB 全自动")
    parser.add_argument(
        "--config",
        default=None,
        help="bot.yaml 路径，默认 qiaoma_bot/config/bot.yaml",
    )
    parser.add_argument("--serial", default=None)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--live", action="store_true", help="关闭 dry-run，真实点击")
    parser.add_argument("--mock-hand", default=None, help='调试手牌，如 "1m 2m 3m ..."')
    parser.add_argument("--once", action="store_true", help="只跑一轮")
    parser.add_argument(
        "--no-fg-check",
        action="store_true",
        help="不检查前台是否为哈灵",
    )
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args(argv)

    _setup_logging(args.verbose)
    root = Path(__file__).resolve().parent
    cfg_path = Path(args.config) if args.config else root / "config" / "bot.yaml"
    raw = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}

    app_rel = raw.get("app_config", "config/haling/app.yaml")
    app_path = Path(app_rel)
    if not app_path.is_absolute():
        app_path = (root / app_path).resolve()

    layout = Path(raw.get("layout", "config/haling/layout_1920x1080.yaml"))
    if not layout.is_absolute():
        layout = (root / layout).resolve()
    templates = Path(raw.get("templates", "assets/templates/haling"))
    if not templates.is_absolute():
        templates = (root / templates).resolve()

    dry = bool(raw.get("dry_run", True))
    if args.dry_run:
        dry = True
    if args.live:
        dry = False

    debug_dir = raw.get("save_debug_dir")
    qiaoma = {}
    if app_path.exists():
        qiaoma = (yaml.safe_load(app_path.read_text(encoding="utf-8")) or {}).get(
            "qiaoma"
        ) or {}

    bot_cfg = BotConfig(
        layout_path=layout,
        template_dir=templates,
        serial=args.serial or raw.get("adb_serial"),
        loop_interval=float(raw.get("loop_interval", 0.45)),
        dry_run=dry,
        mock_hand=args.mock_hand or raw.get("mock_hand"),
        save_debug_dir=Path(debug_dir) if debug_dir else None,
        app_config_path=app_path if app_path.exists() else None,
        require_foreground=bool(raw.get("require_foreground", True))
        and not args.no_fg_check,
        package=raw.get("package"),
        auto_pick_layout=bool(raw.get("auto_pick_layout", True)),
        must_hu_after_knock=bool(qiaoma.get("must_hu_after_knock", True)),
        discard_mode=str(
            ((raw.get("discard") or {}).get("mode"))
            or "double_tap"
        ),
    )
    bot = QiaoMaBot(bot_cfg)
    if args.once or bot_cfg.mock_hand:
        bot.step()
        return 0
    bot.run_forever()
    return 0


if __name__ == "__main__":
    sys.exit(main())

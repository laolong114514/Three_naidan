#!/usr/bin/env python3
"""Launch the 一人成军 workbench.

Usage:
    python app.py
    python app.py --port 5050 --host 127.0.0.1
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from newmedia.config import load_config  # noqa: E402
from newmedia.web import create_app  # noqa: E402


def main() -> None:
    cfg = load_config()
    app_cfg = cfg.get("app", {})
    parser = argparse.ArgumentParser(description="一人成军 · AI 新媒体内容自动化工作台")
    parser.add_argument("--host", default=app_cfg.get("host", "127.0.0.1"), help="bind host")
    parser.add_argument("--port", type=int, default=int(app_cfg.get("port", 5050)), help="bind port")
    args = parser.parse_args()
    app = create_app(cfg)
    print("=" * 60)
    print("  一人成军 · AI 新媒体内容自动化工作台")
    print(f"  打开浏览器访问：http://{args.host}:{args.port}")
    print("  按 Ctrl+C 停止服务")
    print("=" * 60)
    app.run(host=args.host, port=args.port, debug=False, threaded=True, use_reloader=False)


if __name__ == "__main__":
    main()

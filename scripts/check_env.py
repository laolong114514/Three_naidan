#!/usr/bin/env python3
"""Pre-flight environment check for the NewMedia MVP."""
from __future__ import annotations

import importlib
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from newmedia.config import load_config  # noqa: E402
from newmedia.video.renderer import ffmpeg_exe, find_browser  # noqa: E402


def main() -> int:
    cfg = load_config()
    ok = True

    def row(label: str, passed: bool, detail: str) -> None:
        nonlocal ok
        ok = ok and passed
        print(f"[{'OK' if passed else '!!'}] {label}: {detail}")

    print("一人成军 · 环境自检")
    print("-" * 52)
    for name in ["flask", "yaml", "PIL", "dotenv", "edge_tts", "imageio_ffmpeg", "mutagen", "pptx", "jinja2"]:
        try:
            importlib.import_module(name)
            row(f"依赖 {name}", True, "可导入")
        except Exception as exc:  # noqa: BLE001
            required = name not in {"edge_tts", "pptx"}
            row(f"依赖 {name}", not required, f"未安装（{type(exc).__name__}）{'· 可选' if not required else ''}")
    try:
        browser = find_browser(cfg)
        row("浏览器（场景截图）", True, browser)
    except Exception as exc:  # noqa: BLE001
        row("浏览器（场景截图）", False, str(exc))
    try:
        row("FFmpeg", True, ffmpeg_exe())
    except Exception as exc:  # noqa: BLE001
        row("FFmpeg", False, str(exc))
    fonts = [p.name for p in Path("C:/Windows/Fonts").glob("*") if p.name.lower() in {"msyh.ttc", "msyhbd.ttc", "notosanssc-vf.ttf"}] if Path("C:/Windows/Fonts").exists() else []
    row("中文字体", bool(fonts) or sys.platform != "win32", ", ".join(fonts) or "不检查（非 Windows）")
    llm_mode = cfg.get("llm", {}).get("mode")
    key_ok = bool(cfg.get("llm", {}).get("api_key"))
    print(f"[i] LLM 模式={llm_mode}；API Key={'已配置' if key_ok else '未配置 → 自动使用内置演示引擎'}")
    print(f"[i] TTS 模式={cfg.get('tts', {}).get('mode')}；voice={cfg.get('tts', {}).get('voice')}")
    print("-" * 52)
    print("结论：" + ("环境可用，可启动。" if ok else "存在阻塞项，请按上面 [!!] 处理。"))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())

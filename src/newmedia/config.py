"""Configuration and preset loading for the NewMedia MVP."""
from __future__ import annotations

import copy
import os
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = PROJECT_ROOT / "config" / "config.yaml"
PRESET_DIR = PROJECT_ROOT / "config" / "presets"


def resolve_path(value: str | Path) -> Path:
    """Resolve a config path relative to the project root."""
    path = Path(value)
    return path if path.is_absolute() else (PROJECT_ROOT / path)


def load_config() -> dict[str, Any]:
    """Load YAML config and apply environment overrides.

    Secrets are read from the environment only; they are never written to run
    artifacts or logs.
    """
    load_dotenv(PROJECT_ROOT / ".env", override=False)
    with CONFIG_PATH.open("r", encoding="utf-8") as fh:
        cfg = yaml.safe_load(fh) or {}

    cfg = copy.deepcopy(cfg)
    cfg.setdefault("app", {})
    cfg.setdefault("llm", {})
    cfg.setdefault("tts", {})
    cfg.setdefault("video", {})
    cfg.setdefault("baseline", {})
    cfg.setdefault("validation", {})
    cfg.setdefault("brand", {})
    cfg.setdefault("paths", {})
    cfg.setdefault("demo", {})

    if os.getenv("NEWMEDIA_HOST"):
        cfg["app"]["host"] = os.getenv("NEWMEDIA_HOST")
    if os.getenv("NEWMEDIA_PORT"):
        try:
            cfg["app"]["port"] = int(os.getenv("NEWMEDIA_PORT", "5050"))
        except ValueError:
            pass
    if os.getenv("NEWMEDIA_LLM_MODE"):
        cfg["llm"]["mode"] = os.getenv("NEWMEDIA_LLM_MODE", "auto").lower()
    if os.getenv("NEWMEDIA_MODEL_PROVIDER"):
        cfg["llm"]["provider"] = os.getenv("NEWMEDIA_MODEL_PROVIDER", "auto").lower()
    elif os.getenv("NEWMEDIA_LLM_PROVIDER"):
        cfg["llm"]["provider"] = os.getenv("NEWMEDIA_LLM_PROVIDER", "auto").lower()
    if os.getenv("LLM_BASE_URL"):
        cfg["llm"]["base_url"] = os.getenv("LLM_BASE_URL")
    if os.getenv("LLM_MODEL"):
        cfg["llm"]["model"] = os.getenv("LLM_MODEL")
    cfg["llm"]["api_key"] = os.getenv("LLM_API_KEY", "").strip()

    providers = cfg["llm"].setdefault("providers", {})
    deepseek = providers.setdefault("deepseek", {})
    deepseek.setdefault("base_url", "https://api.deepseek.com/v1")
    deepseek.setdefault("model", "deepseek-chat")
    if os.getenv("DEEPSEEK_API_KEY"):
        deepseek["api_key"] = os.getenv("DEEPSEEK_API_KEY", "").strip()
    if os.getenv("DEEPSEEK_BASE_URL"):
        deepseek["base_url"] = os.getenv("DEEPSEEK_BASE_URL")
    if os.getenv("DEEPSEEK_MODEL"):
        deepseek["model"] = os.getenv("DEEPSEEK_MODEL")
    openai = providers.setdefault("openai", {})
    openai.setdefault("base_url", "https://api.openai.com/v1")
    openai.setdefault("model", "gpt-4o-mini")
    if os.getenv("LLM_API_KEY"):
        openai["api_key"] = os.getenv("LLM_API_KEY", "").strip()
    if os.getenv("LLM_BASE_URL"):
        openai["base_url"] = os.getenv("LLM_BASE_URL")
    if os.getenv("LLM_MODEL"):
        openai["model"] = os.getenv("LLM_MODEL")
    custom = providers.setdefault("custom", {})
    if os.getenv("CUSTOM_API_KEY"):
        custom["api_key"] = os.getenv("CUSTOM_API_KEY", "").strip()
    if os.getenv("CUSTOM_BASE_URL"):
        custom["base_url"] = os.getenv("CUSTOM_BASE_URL")
    if os.getenv("CUSTOM_MODEL"):
        custom["model"] = os.getenv("CUSTOM_MODEL")

    if os.getenv("NEWMEDIA_TTS_MODE"):
        cfg["tts"]["mode"] = os.getenv("NEWMEDIA_TTS_MODE", "auto").lower()
    if os.getenv("NEWMEDIA_TTS_VOICE"):
        cfg["tts"]["voice"] = os.getenv("NEWMEDIA_TTS_VOICE")
    if os.getenv("NEWMEDIA_BROWSER_PATH"):
        cfg["video"]["browser_path"] = os.getenv("NEWMEDIA_BROWSER_PATH")
    if os.getenv("NEWMEDIA_VIDEO_TEMPLATE"):
        cfg["video"]["template"] = os.getenv("NEWMEDIA_VIDEO_TEMPLATE")
    if os.getenv("NEWMEDIA_VIDEO_ANIMATION"):
        cfg["video"]["animation"] = os.getenv("NEWMEDIA_VIDEO_ANIMATION")

    return cfg


def list_presets() -> list[dict[str, Any]]:
    presets: list[dict[str, Any]] = []
    if not PRESET_DIR.exists():
        return presets
    for path in sorted(PRESET_DIR.glob("*.yaml")):
        with path.open("r", encoding="utf-8") as fh:
            data = yaml.safe_load(fh) or {}
        if data:
            data.setdefault("id", path.stem)
            presets.append(data)
    return presets


def get_preset(preset_id: str | None = None, cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    presets = list_presets()
    wanted = preset_id or (cfg or {}).get("demo", {}).get("preset_id")
    for preset in presets:
        if preset.get("id") == wanted:
            return copy.deepcopy(preset)
    if presets:
        return copy.deepcopy(presets[0])
    raise FileNotFoundError("No presets found in config/presets/")

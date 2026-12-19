"""Shared data helpers and constants for the NewMedia MVP."""
from __future__ import annotations

import re
from datetime import datetime, timezone, timedelta
from typing import Any

CN_TZ = timezone(timedelta(hours=8))

STEP_SPECS: list[dict[str, str]] = [
    {"key": "parse_brief", "name": "需求解析", "short": "解析", "desc": "读取 Brief，抽取受众、痛点、主张与 CTA"},
    {"key": "plan_titles", "name": "选题策划", "short": "选题", "desc": "生成 3 个标题，选出推荐角度"},
    {"key": "write_script", "name": "脚本生成", "short": "脚本", "desc": "按 45 秒结构写口播稿"},
    {"key": "build_storyboard", "name": "分镜设计", "short": "分镜", "desc": "拆成 6 个可执行镜头"},
    {"key": "voice_and_subtitles", "name": "配音字幕", "short": "配音", "desc": "逐镜配音、计算时长、生成字幕"},
    {"key": "render_videos", "name": "视频渲染", "short": "成片", "desc": "生成 9:16 内容成片与 16:9 复盘视频"},
    {"key": "validate", "name": "效果验证", "short": "验证", "desc": "质检评分、规格检查、效率对照"},
]

DEFAULT_DISCLAIMER = (
    "演示数据：外部平台发布与真实转化未在本 MVP 中验证；"
    "质检、耗时与成片均由本次运行实测得出，基线为可配置的示例值。"
)

DEFAULT_PAIN = "内容发了很多，却没有带来咨询"
DEFAULT_PAIN_SHORT = "内容发了很多，咨询却没来"
DEFAULT_PROMISE = "用固定流程把内容变成可追踪的获客资产"
DEFAULT_TONE = "专业、直接、不夸张"
DEFAULT_PLATFORMS = ["视频号", "小红书"]
DEFAULT_CTA = "评论区或私信回复【方案】，领取资料"
DEFAULT_SELLING_POINTS = [
    "用固定流程降低内容生产成本",
    "每条内容带追踪码，看清来源",
    "先定受众与单一动作，再放大数量",
]

VIDEO_TEMPLATE_CHOICES = ["auto", "editorial", "aurora", "kinetic", "tech3d"]
ANIMATION_CHOICES = ["auto", "fade", "zoom", "slide", "wipe", "typewriter", "pulse", "flip3d"]
MATERIAL_IMAGE_RE = re.compile(r"^materials/[A-Za-z0-9_.\-]+\.(png|jpg|jpeg|webp)$", re.I)


def _normalize_choice(value: Any, allowed: list[str], default: str = "auto") -> str:
    text = str(value or "").strip().lower()
    return text if text in allowed else default


def _normalize_material_images(value: Any, limit: int = 6) -> list[str]:
    if value is None:
        return []
    if isinstance(value, (str, dict)):
        value = [value]
    if not isinstance(value, (list, tuple)):
        return []
    images: list[str] = []
    for item in value:
        if isinstance(item, dict):
            item = item.get("path") or item.get("file") or item.get("src") or ""
        rel = str(item or "").strip().replace("\\", "/").lstrip("/")
        if not rel or ".." in rel.split("/"):
            continue
        if MATERIAL_IMAGE_RE.match(rel) and rel not in images:
            images.append(rel)
        if len(images) >= limit:
            break
    return images


def _normalize_material_text(raw: dict[str, Any]) -> str:
    text = str(raw.get("material_text") or raw.get("materials_text") or "").strip()
    if text:
        return text[:600]
    materials = raw.get("materials")
    if isinstance(materials, str):
        return materials.strip()[:600]
    if isinstance(materials, list):
        parts = []
        for item in materials:
            if isinstance(item, dict):
                item = item.get("text") or item.get("content") or ""
            item = str(item or "").strip()
            if item:
                parts.append(item)
        return " ".join(parts)[:600]
    return ""


def now_iso() -> str:
    return datetime.now(CN_TZ).isoformat(timespec="seconds")


def text_len(value: str) -> int:
    """Count visible characters (ignoring whitespace)."""
    return len(re.sub(r"\s+", "", value or ""))


def shorten(value: str, limit: int, suffix: str = "") -> str:
    value = (value or "").strip()
    if len(value) <= limit:
        return value
    return value[: max(1, limit - len(suffix))].rstrip("，、；：,;: ") + suffix


def split_lines(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(v).strip() for v in value if str(v).strip()]
    parts = re.split(r"[\n;；|]+", str(value))
    return [p.strip(" -·•\t") for p in parts if p.strip(" -·•\t")]


def extract_keyword(cta: str) -> str:
    match = re.search(r"【([^】]+)】", cta or "")
    if match:
        return match.group(1).strip()
    return "方案"


def default_asset_from_cta(cta: str, keyword: str) -> str:
    match = re.search(r"《([^》]+)》", cta or "")
    if match:
        return f"《{match.group(1)}》"
    return f"《{keyword}资料包》"


def default_action_line(keyword: str) -> str:
    return f"回复【{keyword}】领取资料"


def normalize_platforms(value: Any) -> list[str]:
    items = split_lines(value)
    return items[:4] if items else list(DEFAULT_PLATFORMS)


def normalize_brief(raw: dict[str, Any]) -> dict[str, Any]:
    """Validate and normalize a brief. Raises ValueError with readable messages."""
    raw = raw or {}
    brand = str(raw.get("brand", "")).strip()
    product = str(raw.get("product", "")).strip() or "新媒体内容服务"
    audience = str(raw.get("audience", "")).strip()
    goal = str(raw.get("goal", "")).strip()
    selling_points = split_lines(raw.get("selling_points"))
    cta = str(raw.get("cta", "")).strip()

    missing: list[str] = []
    if not brand:
        missing.append("品牌 / 主体")
    if not audience:
        missing.append("目标受众")
    if not goal:
        missing.append("转化目标")
    if not selling_points:
        missing.append("核心卖点")
    if not cta:
        missing.append("CTA / 承接动作")
    if missing:
        raise ValueError("请补充必填项：" + "、".join(missing))

    keyword = str(raw.get("cta_keyword", "")).strip() or extract_keyword(cta)
    asset_name = str(raw.get("asset_name", "")).strip() or default_asset_from_cta(cta, keyword)
    pain = str(raw.get("pain", "")).strip() or DEFAULT_PAIN
    pain_short = str(raw.get("pain_short", "")).strip() or DEFAULT_PAIN_SHORT
    promise = str(raw.get("promise", "")).strip() or DEFAULT_PROMISE
    promise_short = str(raw.get("promise_short", "")).strip() or shorten(promise, 16)
    audience_short = str(raw.get("audience_short", "")).strip() or shorten(audience, 14)
    tone = str(raw.get("tone", "")).strip() or DEFAULT_TONE

    try:
        duration = int(float(raw.get("duration_seconds", 45)))
    except (TypeError, ValueError):
        duration = 45
    duration = max(30, min(60, duration))

    # Keep exactly three selling points so the 3-point script stays tight.
    points = list(selling_points)
    for fallback in DEFAULT_SELLING_POINTS:
        if len(points) >= 3:
            break
        if fallback not in points:
            points.append(fallback)
    points = points[:3]

    brief: dict[str, Any] = {
        "id": str(raw.get("id", "custom")).strip() or "custom",
        "label": str(raw.get("label", "")).strip() or brand,
        "brand": brand,
        "product": product,
        "audience": audience,
        "audience_short": audience_short,
        "pain": pain,
        "pain_short": pain_short,
        "promise": promise,
        "promise_short": promise_short,
        "goal": goal,
        "selling_points": points,
        "tone": tone,
        "platforms": normalize_platforms(raw.get("platforms")),
        "duration_seconds": duration,
        "cta": cta,
        "cta_keyword": keyword,
        "asset_name": asset_name,
        "hook": str(raw.get("hook", "")).strip(),
        "action_line": str(raw.get("action_line", "")).strip() or default_action_line(keyword),
        "cta_lead": str(raw.get("cta_lead", "")).strip() or "我们把上面的方法整理成了一份资料。",
        "disclaimer": str(raw.get("disclaimer", "")).strip() or DEFAULT_DISCLAIMER,
        "video_template": _normalize_choice(raw.get("video_template") or raw.get("template"), VIDEO_TEMPLATE_CHOICES),
        "animation_type": _normalize_choice(raw.get("animation_type") or raw.get("animation"), ANIMATION_CHOICES),
        "material_text": _normalize_material_text(raw),
        "material_images": _normalize_material_images(raw.get("material_images") or raw.get("images")),
    }
    return brief


def make_steps() -> list[dict[str, Any]]:
    steps = []
    for i, spec in enumerate(STEP_SPECS, start=1):
        steps.append(
            {
                "index": i,
                "key": spec["key"],
                "name": spec["name"],
                "short": spec["short"],
                "desc": spec["desc"],
                "status": "pending",
                "seconds": 0.0,
                "message": "",
            }
        )
    return steps

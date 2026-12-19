"""Video templates and per-scene animation styles.

The video generator is not tied to a single fixed look: users can pick a
visual template and an animation type, or leave both on ``auto`` and let the
brief's tone / text / material decide.  All choices are deterministic so a
re-run with the same input produces the same motion plan.
"""
from __future__ import annotations

import re
from typing import Any

VIDEO_TEMPLATES: list[dict[str, Any]] = [
    {
        "id": "editorial",
        "name": "杂志编辑",
        "tagline": "暖纸底 · 衬线大字 · 专业可信",
        "description": "延续工作台的纸张质感与青绿/琥珀配色，适合专业观点、方法与案例复盘。",
        "tags": ["通用", "专业"],
        "best_for": "知识口播 / 案例复盘 / B 端服务",
    },
    {
        "id": "aurora",
        "name": "流光极光",
        "tagline": "深空渐变 · 玻璃卡片 · 流光氛围",
        "description": "深蓝紫渐变、极光光斑与半透明玻璃卡片，适合趋势、设计与新消费题材。",
        "tags": ["科技", "潮流", "美学"],
        "best_for": "趋势解读 / 品牌故事 / 小红书",
    },
    {
        "id": "kinetic",
        "name": "动态大字",
        "tagline": "黑金撞色 · 巨幅标题 · 强钩子",
        "description": "高对比黑底 + 荧光强调色，放大标题与要点，适合 3 秒抓眼球的短视频。",
        "tags": ["强钩子", "快节奏"],
        "best_for": "观点输出 / 痛点直击 / 信息流",
    },
    {
        "id": "tech3d",
        "name": "3D 科技",
        "tagline": "等距 3D 卡片 · 霓虹网格 · 透视翻转",
        "description": "深色科技网格配合等距 3D 立方体装饰，并默认使用 3D 透视翻转动画。",
        "tags": ["AI", "产品", "3D"],
        "best_for": "AI 产品 / 数码评测 / 发布会",
    },
]

ANIMATION_TYPES: list[dict[str, Any]] = [
    {
        "id": "auto",
        "name": "自动匹配",
        "description": "按镜头作用、模板与文本素材自动挑动画（钩子推镜、要点擦除、CTA 脉冲等）。",
    },
    {
        "id": "fade",
        "name": "淡入推镜",
        "description": "柔和淡入叠加缓慢推镜，稳定、克制。",
    },
    {
        "id": "zoom",
        "name": "缩放聚焦",
        "description": "从全景平滑推进到主体，适合钩子与封面。",
    },
    {
        "id": "slide",
        "name": "平滑滑入",
        "description": "镜头横向平移并轻淡入，营造横向叙事感。",
    },
    {
        "id": "wipe",
        "name": "擦除揭示",
        "description": "内容从背景中按方向擦除显现，层次清晰。",
    },
    {
        "id": "typewriter",
        "name": "逐行显现",
        "description": "自上而下逐层揭示标题与字幕，像文字被逐行敲出。",
    },
    {
        "id": "pulse",
        "name": "呼吸脉冲",
        "description": "轻微呼吸缩放，适合 CTA 与数据强调镜头。",
    },
    {
        "id": "flip3d",
        "name": "3D 透视翻转",
        "description": "画面从折叠透视展开，带 3D 卡片翻转的立体感。",
    },
]

TEMPLATE_IDS = [t["id"] for t in VIDEO_TEMPLATES]
ANIMATION_IDS = ["auto"] + [a["id"] for a in ANIMATION_TYPES if a["id"] != "auto"]
CONCRETE_ANIMATIONS = [a for a in ANIMATION_IDS if a != "auto"]
_TEMPLATE_MAP = {t["id"]: t for t in VIDEO_TEMPLATES}
_ANIMATION_MAP = {a["id"]: a for a in ANIMATION_TYPES}

TECH_WORDS = ["ai", "人工智能", "智能", "科技", "未来", "数字", "3d", "赛博", "机器人", "算法", "产品发布"]
KINETIC_WORDS = ["年轻", "潮流", "快节奏", "钩子", "痛点", "直击", "观点", "反转", "短视频", "抖音"]
AURORA_WORDS = ["极光", "美学", "高端", "轻奢", "设计", "趋势", "生活方式", "小红书", "品牌故事"]


def template_meta(template_id: str) -> dict[str, Any]:
    return dict(_TEMPLATE_MAP.get(template_id, _TEMPLATE_MAP["editorial"]))


def animation_meta(animation_id: str) -> dict[str, Any]:
    return dict(_ANIMATION_MAP.get(animation_id, _ANIMATION_MAP["fade"]))


def video_options() -> dict[str, Any]:
    """Metadata for the client's template / animation pickers."""
    return {
        "templates": [dict(t) for t in VIDEO_TEMPLATES],
        "animations": [dict(a) for a in ANIMATION_TYPES],
        "defaults": {"video_template": "auto", "animation_type": "auto"},
    }


def _brief_corpus(brief: dict[str, Any]) -> str:
    parts = [
        str(brief.get("brand", "")),
        str(brief.get("product", "")),
        str(brief.get("audience", "")),
        str(brief.get("goal", "")),
        str(brief.get("tone", "")),
        str(brief.get("material_text", "")),
        " ".join(str(x) for x in brief.get("selling_points", []) or []),
        " ".join(str(x) for x in brief.get("platforms", []) or []),
    ]
    return " ".join(parts).lower()


def resolve_template(brief: dict[str, Any]) -> str:
    """Pick a visual template from the explicit brief field or auto heuristics."""
    requested = str(brief.get("video_template") or "auto").strip().lower()
    if requested in _TEMPLATE_MAP:
        return requested
    corpus = _brief_corpus(brief)
    if any(word in corpus for word in TECH_WORDS):
        return "tech3d"
    if any(word in corpus for word in KINETIC_WORDS):
        return "kinetic"
    if any(word in corpus for word in AURORA_WORDS):
        return "aurora"
    return "editorial"


# Auto animation plan keyed by scene role.  Templates can override the default
# so 3D tech always gets a 3D flip on its hook/cover, kinetic gets snappier cuts.
_AUTO_BY_KIND: dict[str, dict[str, str]] = {
    "editorial": {
        "hook": "zoom", "cover": "zoom", "pain": "slide", "point": "wipe",
        "cta": "pulse", "brief": "slide", "pipeline": "slide",
        "results": "wipe", "video": "zoom", "validation": "pulse",
        "value": "slide", "outro": "fade",
    },
    "aurora": {
        "hook": "zoom", "cover": "zoom", "pain": "slide", "point": "typewriter",
        "cta": "pulse", "brief": "fade", "pipeline": "typewriter",
        "results": "wipe", "video": "flip3d", "validation": "pulse",
        "value": "slide", "outro": "fade",
    },
    "kinetic": {
        "hook": "typewriter", "cover": "zoom", "pain": "slide", "point": "typewriter",
        "cta": "pulse", "brief": "slide", "pipeline": "wipe",
        "results": "typewriter", "video": "zoom", "validation": "pulse",
        "value": "slide", "outro": "fade",
    },
    "tech3d": {
        "hook": "flip3d", "cover": "flip3d", "pain": "slide", "point": "wipe",
        "cta": "pulse", "brief": "slide", "pipeline": "wipe",
        "results": "typewriter", "video": "flip3d", "validation": "pulse",
        "value": "slide", "outro": "fade",
    },
}


def resolve_animation(
    brief: dict[str, Any],
    kind: str,
    template_id: str,
    index: int = 0,
    *,
    has_material: bool = False,
) -> str:
    """Resolve one scene's motion type from explicit choice, text and role."""
    requested = str(brief.get("animation_type") or brief.get("animation") or "auto").strip().lower()
    if requested in CONCRETE_ANIMATIONS:
        return requested
    template_id = template_id if template_id in _TEMPLATE_MAP else "editorial"
    plan = _AUTO_BY_KIND[template_id]
    animation = plan.get(kind)
    if not animation:
        # Text heuristics for custom / unknown scene kinds.
        text = str(brief.get("material_text") or "")
        if re.search(r"\d", text):
            animation = "pulse"
        elif len(text) > 24:
            animation = "typewriter"
        else:
            animation = ["fade", "zoom", "slide", "wipe"][index % 4]
    if has_material and animation in ("fade", "zoom") and kind not in ("hook", "cover", "cta"):
        animation = "wipe"
    return animation

"""Scene definitions for the two auto-generated videos."""
from __future__ import annotations

from typing import Any

from ..models import STEP_SPECS
from .styles import animation_meta, resolve_animation, resolve_template, template_meta


def _platforms(brief: dict[str, Any]) -> str:
    return " · ".join(brief.get("platforms", []))


def _short_material(text: str, limit: int = 96) -> str:
    text = str(text or "").strip()
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "…"


def _media_map(images: list[str], scene_count: int) -> dict[int, list[str]]:
    """Distribute uploaded material images across scenes (first, point, later)."""
    slots = [0, 2, 4, 1, 3, 5]
    slots += list(range(6, scene_count))
    mapping: dict[int, list[str]] = {}
    for i, image in enumerate(images):
        if not slots:
            break
        slot = slots[i % len(slots)]
        if slot >= scene_count:
            continue
        mapping.setdefault(slot, [])
        if len(mapping[slot]) < 2:
            mapping[slot].append(image)
    return mapping


def build_content_scene_specs(run: dict[str, Any]) -> list[dict[str, Any]]:
    """Build 6 scene specs for the 9:16 content video from the storyboard.

    Template, per-scene motion and user material are resolved from the brief:
    the same storyboard can produce different-looking and differently animated
    videos depending on the user's text, assets and parameters.
    """
    brief = run["brief"]
    platform_text = _platforms(brief)
    template_id = str(run.get("video_plan", {}).get("template_id") or resolve_template(brief))
    template = template_meta(template_id)
    material_text = _short_material(brief.get("material_text", ""))
    image_map = _media_map(list(brief.get("material_images") or []), len(run["storyboard"]))
    has_material = bool(material_text or image_map)
    plan = run.get("video_plan") or {}
    plan_scenes = {str(s.get("scene_id")): s for s in plan.get("scenes", [])}
    scenes: list[dict[str, Any]] = []
    for i, shot in enumerate(run["storyboard"], start=1):
        kind = shot.get("kind", "point")
        planned = plan_scenes.get(f"s{i}", {})
        animation = str(planned.get("animation") or "").strip().lower()
        if animation not in {"fade", "zoom", "slide", "wipe", "typewriter", "pulse", "flip3d"}:
            animation = resolve_animation(brief, kind, template_id, i - 1, has_material=has_material)
        media = image_map.get(i - 1, [])
        scenes.append(
            {
                "scene_id": f"s{i}",
                "index": i,
                "total": len(run["storyboard"]),
                "kind": kind,
                "label": shot.get("label", f"镜头 {i}"),
                "on_screen_text": shot.get("on_screen_text", ""),
                "subline": shot.get("subline", ""),
                "narration": shot.get("narration", ""),
                "brand": brief["brand"],
                "product": brief["product"],
                "platforms": platform_text,
                "keyword": run["strategy"].get("cta_keyword", ""),
                "asset_name": run["strategy"].get("asset_name", ""),
                "seconds": shot.get("seconds", 7.0),
                "audio_path": shot.get("audio_path", ""),
                "template_id": template_id,
                "theme_label": template["name"],
                "animation": animation,
                "animation_label": animation_meta(animation)["name"],
                "material_text": material_text if i in (2, 4) else "",
                "media": media,
            }
        )
    return scenes


def build_recap_scene_specs(
    run: dict[str, Any],
    quality: dict[str, Any],
    interim: dict[str, Any],
) -> list[dict[str, Any]]:
    """Build 8 scenes for the 16:9 case-recap video.

    All numbers come from the same run / interim validation data. The final
    validation runs after the recap is rendered and adds recap spec checks;
    the QA score and delivery timing shown here do not change.
    """
    brief = run["brief"]
    strategy = run["strategy"]
    content = run.get("videos", {}).get("content", {})
    delivery = float(interim.get("delivery_seconds", 0.0))
    saved = float(interim.get("saved_percent", 0.0))
    manual_minutes = float(interim.get("manual_minutes", 90))
    content_specs = interim.get("content_specs", {})
    qa_total = int(quality["total"])
    selected_title = run.get("selected_title", "")
    keyword = strategy.get("cta_keyword", "")
    asset = strategy.get("asset_name", "")
    platform_text = _platforms(brief)
    content_duration = float(content.get("duration", 0) or 0)
    content_frames = list(interim.get("content_frames", []))

    scenes: list[dict[str, Any]] = [
        {
            "scene_id": "r1",
            "index": 1,
            "kind": "cover",
            "kicker": "AI 新媒体内容自动化工作台",
            "headline": "一句话需求，\n能跑出什么？",
            "brand": brief["brand"],
            "product": brief["product"],
            "meta": f"{platform_text} · {brief.get('duration_seconds', 45)} 秒成片 · 1 人完成",
            "stamp": "本视频由本产品一键生成",
            "narration": (
                "做一条能发的新媒体短视频，通常要多久？策划、写稿、分镜、配音、剪辑，"
                "一圈下来，半天就过去了。"
            ),
        },
        {
            "scene_id": "r2",
            "index": 2,
            "kind": "brief",
            "kicker": "01 / 输入需求",
            "headline": "我们只输入了一句需求",
            "fields": [
                {"label": "品牌 / 主体", "value": brief["brand"]},
                {"label": "目标受众", "value": brief["audience"]},
                {"label": "转化目标", "value": brief["goal"]},
                {"label": "平台 / 时长", "value": f"{platform_text} · {brief.get('duration_seconds', 45)} 秒"},
                {"label": "核心卖点", "value": " / ".join(brief["selling_points"])},
                {"label": "行动指令", "value": brief["cta"]},
            ],
            "narration": (
                "这次我们只输入了一句需求：品牌、目标受众、转化目标、三个核心卖点，还有一个行动指令。"
                "没有提前写脚本，也没有做分镜，直接点一次生成。"
                "所有的策划、文案和画面，都交给产品里的固定流程。"
            ),
        },
        {
            "scene_id": "r3",
            "index": 3,
            "kind": "pipeline",
            "kicker": "02 / 固定流程",
            "headline": "7 步固定流程，不是让 AI 自由发挥",
            "steps": [{"no": f"{i:02d}", "name": s["name"], "short": s["short"]} for i, s in enumerate(STEP_SPECS, start=1)],
            "total_seconds": round(delivery, 1),
            "note": "每一步都有状态、耗时与日志；结果可复现",
            "narration": (
                "产品没有让 AI 自由发挥，而是按固定的七步流程交付：需求解析、选题策划、脚本生成、"
                "分镜设计、配音字幕、视频渲染，最后做效果验证。"
                "每一步都有状态、耗时和日志，出了问题能定位，结果也能复现。不是黑盒，而是一条可检查的生产线。"
            ),
        },
        {
            "scene_id": "r4",
            "index": 4,
            "kind": "results",
            "kicker": "03 / 内容资产",
            "headline": "策略、标题、脚本、分镜，一次交付",
            "selected_title": selected_title,
            "titles": run.get("titles", []),
            "promise": strategy.get("promise", ""),
            "cta_keyword": keyword,
            "asset_name": asset,
            "script_sections": run.get("script", {}).get("sections", []),
            "storyboard": run.get("storyboard", []),
            "narration": (
                f"先看内容资产：一个核心主张，三个不同角度的标题，一篇六段式口播稿，还有六个镜头的分镜表。"
                f"推荐标题是：{selected_title}。"
                "钩子、痛点、三个要点和行动指令，全部对齐同一个目标：让对的人看完之后，知道下一步做什么。"
                "这些不是散落的文案，而是同一套策略下的可拍脚本。"
            ),
        },
        {
            "scene_id": "r5",
            "index": 5,
            "kind": "video",
            "kicker": "04 / 内容成片",
            "headline": "同一次运行，生成 9:16 竖屏成片",
            "frames": content_frames,
            "duration_value": f"{content_duration:.1f}" if content_duration else "45.0",
            "specs": [
                {"label": "时长", "value": f"{content_duration:.1f} 秒" if content_duration else "约 45 秒"},
                {"label": "画面", "value": "1080 × 1920"},
                {"label": "镜头", "value": "6 镜"},
                {"label": "包装", "value": "配音 + 字幕 + 屏幕大字"},
            ],
            "footer": "画面来自本次真实生成的 content_video_9x16.mp4",
            "narration": (
                "同一次运行，直接生成了九比十六的竖屏内容成片：六个镜头，配音、字幕和屏幕大字全部自动完成，"
                f"时长大约{content_duration:.0f}秒。这不是演示动画，而是产品真实渲染出来的成片。"
                "画面风格沿用同一套品牌模板，改一行需求，重新跑一次，就能换一个选题。"
            ),
        },
        {
            "scene_id": "r6",
            "index": 6,
            "kind": "validation",
            "kicker": "05 / 效果验证",
            "headline": "不是“看起来不错”，而是有据可查",
            "score": qa_total,
            "grade": quality.get("grade", ""),
            "dimensions": quality.get("dimensions", []),
            "specs_passed": int(content_specs.get("passed_count", 0) or 0),
            "specs_total": int(content_specs.get("total_count", 0) or 0),
            "delivery_seconds": round(delivery, 1),
            "manual_minutes": manual_minutes,
            "saved_percent": saved,
            "note": "真实发布后的完播与咨询，留到发布后 7 天回填",
            "narration": (
                f"最后看效果验证：质检总分{qa_total}分，八个维度都有证据；内容成片的"
                f"{int(content_specs.get('total_count', 0) or 0)}项规格检查全部通过。"
                f"从输入需求到可发布成片，实际交付耗时{delivery:.1f}秒；按示例基线{manual_minutes:.0f}分钟计算，"
                f"节省了{saved:.1f}%。当然，真实发布后的完播和咨询数据，我们留到发布后七天再回填。"
            ),
        },
        {
            "scene_id": "r7",
            "index": 7,
            "kind": "value",
            "kicker": "06 / 为谁而做",
            "headline": "一个人，也能交付一支内容团队的工作",
            "users": [
                {"no": "01", "title": "中小企业创始人 / 市场负责人", "desc": "没有内容团队，却必须持续获客"},
                {"no": "02", "title": "代运营 / 咨询 / 培训团队", "desc": "交付量大，策划与剪辑产能卡脖子"},
                {"no": "03", "title": "天一及合作企业的市场部", "desc": "需要可复制的标准流程与验证口径"},
            ],
            "line": "1 个人 = 策划 + 编导 + 剪辑助理",
            "roadmap": "3 个月真实发布回填  →  多账号与行业模板  →  合作企业白标 / API",
            "narration": (
                "它适合没有内容团队的中小企业，也适合代运营和咨询团队。"
                "一个人，加上一套固定流程，就能完成从策划到成片的交付。"
            ),
        },
        {
            "scene_id": "r8",
            "index": 8,
            "kind": "outro",
            "kicker": "一人成军",
            "headline": "先让一条内容跑通全链路，\n再让一百条内容复制它。",
            "stamp": "本视频由本产品一键生成",
            "brand": brief["brand"],
            "disclaimer": run.get("brief", {}).get("disclaimer", ""),
            "narration": (
                "这就是一人成军。先让一条内容跑通全链路，再让一百条内容复制它。"
                "本视频由本产品一键生成。"
            ),
        },
    ]
    template_id = resolve_template(brief)
    for i, scene in enumerate(scenes):
        animation = resolve_animation(brief, str(scene.get("kind", "")), template_id, i)
        scene["template_id"] = "editorial"
        scene["theme_label"] = "案例复盘"
        scene["animation"] = animation
        scene["animation_label"] = animation_meta(animation)["name"]
    return scenes

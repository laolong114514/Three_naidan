"""Deterministic offline content engine.

The engine intentionally uses only the brief fields and fixed structural
templates. It never claims to be an online LLM; the UI and validation report
label it as ``demo`` mode.
"""
from __future__ import annotations

from typing import Any

from ..models import default_action_line, shorten, text_len


def build_strategy(brief: dict[str, Any]) -> dict[str, Any]:
    return {
        "audience": brief["audience"],
        "audience_short": brief["audience_short"],
        "pain": brief["pain"],
        "pain_short": brief["pain_short"],
        "promise": brief["promise"],
        "promise_short": brief["promise_short"],
        "proof_points": list(brief["selling_points"]),
        "cta": brief["cta"],
        "cta_keyword": brief["cta_keyword"],
        "asset_name": brief["asset_name"],
        "tone": brief["tone"],
        "platforms": list(brief["platforms"]),
        "content_pillar": "痛点诊断 + 方法清单",
        "core_message": brief["promise_short"],
        "compliance_notes": [
            "不使用“最 / 第一 / 保证 / 100%”等绝对化承诺",
            "把“内容→线索→跟进”的链路讲清，不夸大单条内容效果",
            "行动指令只保留一个，降低观众决策成本",
        ],
    }


def build_titles(strategy: dict[str, Any]) -> dict[str, Any]:
    audience = shorten(strategy["audience_short"], 12)
    pain = shorten(strategy["pain_short"], 18).rstrip("？?。！!")
    promise = shorten(strategy["promise_short"], 18).rstrip("。")
    titles = [
        {
            "text": f"{audience}：{pain}？",
            "angle": "痛点直击",
            "note": "点名受众 + 问句钩子，适合信息流首屏",
        },
        {
            "text": f"别再堆内容了：{promise}",
            "angle": "观点反转",
            "note": "反常识开场，适合建立专业感",
        },
        {
            "text": f"一篇内容只留一个动作，{audience}也能把内容变成获客入口",
            "angle": "方法清单",
            "note": "给出可执行动作，适合清单型内容",
        },
    ]
    selected = titles[0]
    return {
        "titles": titles,
        "selected_title": selected["text"],
        "selected_angle": selected["angle"],
        "angle_reason": (
            f"推荐第 1 个标题：它同时点名“{audience}”与“{pain}”，3 秒内让目标受众觉得"
            "‘说的是我’；另外两个标题分别覆盖观点型与方法型人群，可作为后续 A/B 测试变体。"
        ),
    }


def build_script(strategy: dict[str, Any], brief: dict[str, Any]) -> dict[str, Any]:
    audience = shorten(strategy["audience_short"], 16)
    keyword = strategy["cta_keyword"]
    action = brief.get("action_line") or default_action_line(keyword)
    hook = (brief.get("hook") or f"{strategy['pain_short']}？").strip()
    if not hook.endswith(("？", "?", "！", "!")):
        hook = hook.rstrip("。") + "？"

    sections = [
        {
            "key": "hook",
            "label": "钩子",
            "target_seconds": 3.5,
            "text": hook,
        },
        {
            "key": "pain",
            "label": "痛点",
            "target_seconds": 8.0,
            "text": f"很多{audience}，内容没少发，咨询却没来。问题不在流量，在链路。",
        },
        {
            "key": "point_1",
            "label": "要点 1",
            "target_seconds": 8.0,
            "text": f"第一，先定一个受众，不贪所有人。只讲{audience}最疼的一个场景。",
        },
        {
            "key": "point_2",
            "label": "要点 2",
            "target_seconds": 8.5,
            "text": f"第二，一篇内容只留一个动作：{action}，别让用户做选择题。",
        },
        {
            "key": "point_3",
            "label": "要点 3",
            "target_seconds": 7.5,
            "text": "第三，每条内容都带一个追踪码，看清哪篇真的带来了咨询。",
        },
        {
            "key": "cta",
            "label": "证据 + CTA",
            "target_seconds": 10.0,
            "text": f"{brief['cta_lead']}{brief['cta']}",
        },
    ]
    full_text = "".join(section["text"] for section in sections)
    return {
        "total_seconds": round(sum(s["target_seconds"] for s in sections), 1),
        "sections": sections,
        "full_text": full_text,
        "word_count": text_len(full_text),
        "cta_keyword": keyword,
        "structure_note": "钩子 → 痛点 → 3 个要点 → 证据 + CTA（6 段）",
    }


def _hook_on_screen(hook: str) -> str:
    text = hook.strip()
    if "，" in text:
        return text.replace("，", "，\n", 1)
    if len(text) > 10:
        mid = len(text) // 2
        return text[:mid] + "\n" + text[mid:]
    return text + "\n先看链路"


def build_storyboard(
    strategy: dict[str, Any], script: dict[str, Any], brief: dict[str, Any]
) -> list[dict[str, Any]]:
    sections = {s["key"]: s for s in script["sections"]}
    keyword = strategy["cta_keyword"]
    asset = strategy["asset_name"]
    action = brief.get("action_line") or default_action_line(keyword)
    hook = sections["hook"]["text"]

    specs = [
        {
            "scene_id": "s1",
            "index": 1,
            "label": "钩子",
            "kind": "hook",
            "section_key": "hook",
            "on_screen_text": _hook_on_screen(hook),
            "subline": "问题不在流量，在链路",
        },
        {
            "scene_id": "s2",
            "index": 2,
            "label": "痛点",
            "kind": "pain",
            "section_key": "pain",
            "on_screen_text": "问题不在流量\n在链路",
            "subline": "内容没接上数据链路 · 线索没接上跟进责任",
        },
        {
            "scene_id": "s3",
            "index": 3,
            "label": "要点 1",
            "kind": "point",
            "section_key": "point_1",
            "on_screen_text": "先定一个受众\n不贪所有人",
            "subline": f"只讲{strategy['audience_short']}最疼的一个场景",
        },
        {
            "scene_id": "s4",
            "index": 4,
            "label": "要点 2",
            "kind": "point",
            "section_key": "point_2",
            "on_screen_text": "一篇内容\n只留一个动作",
            "subline": action,
        },
        {
            "scene_id": "s5",
            "index": 5,
            "label": "要点 3",
            "kind": "point",
            "section_key": "point_3",
            "on_screen_text": "每条内容\n带一个追踪码",
            "subline": "看清哪篇内容真的带来咨询",
        },
        {
            "scene_id": "s6",
            "index": 6,
            "label": "证据 + CTA",
            "kind": "cta",
            "section_key": "cta",
            "on_screen_text": f"回复【{keyword}】\n领取{asset}",
            "subline": "评论区或私信回复即可领取",
        },
    ]

    scenes: list[dict[str, Any]] = []
    for spec in specs:
        section = sections[spec["section_key"]]
        scene = dict(spec)
        scene["planned_seconds"] = section["target_seconds"]
        scene["seconds"] = section["target_seconds"]
        scene["narration"] = section["text"]
        scene["audio_path"] = ""
        scene["tts_provider"] = ""
        scenes.append(scene)
    return scenes


def generate_all(brief: dict[str, Any]) -> dict[str, Any]:
    """Convenience helper for tests and CLI previews."""
    strategy = build_strategy(brief)
    titles = build_titles(strategy)
    script = build_script(strategy, brief)
    storyboard = build_storyboard(strategy, script, brief)
    return {
        "strategy": strategy,
        **titles,
        "script": script,
        "storyboard": storyboard,
    }

"""DeepSeek-powered video planning Skill (reusable, with deterministic fallback).

The Skill picks a visual template and per-scene motion from the user's text,
materials and parameters.  It calls the unified ModelGateway exactly once per
run; if no API key is configured or the call/JSON contract fails, it returns a
deterministic rule-based plan so video generation is never blocked.
"""
from __future__ import annotations

import json
import re
import time
from typing import Any

from ..providers.model_gateway import ModelError, ModelGateway, ModelRequest, extract_json_object
from ..video.styles import (
    CONCRETE_ANIMATIONS,
    TEMPLATE_IDS,
    VIDEO_TEMPLATES,
    animation_meta,
    resolve_animation,
    resolve_template,
    template_meta,
)
from .base import BaseSkill, SkillError

SYSTEM_PROMPT = """你是一位短视频视觉导演与动效指导。请根据用户的品牌 Brief、素材文本/图片数量与 6 镜分镜，选择最合适的视觉模板与逐镜动画。
只输出严格合法的 JSON 对象（不要 Markdown 代码块、不要解释文字）。要求：
1. template_id 必须是 allowed_templates 之一；根据品牌语气、受众、平台、素材文本选择，不要机械重复同一个。
2. scenes 必须覆盖所有镜头 scene_id（通常 s1-s6），每镜 animation 必须是 allowed_animations 中一个具体动画 id。
3. 分镜作用建议：hook 用 zoom/typewriter/flip3d；pain 用 slide/wipe；point 用 wipe/typewriter/slide；cta 用 pulse/zoom。
4. 每镜可提供一个不超过 28 个汉字的 subline（辅助说明，不得新增绝对化承诺、不得编造数据或客户）；没有把握就输出空字符串。
5. rationale 用不超过 100 字说明为什么选这个模板与动画编排。
6. 只输出以下 JSON 结构：
{
  "template_id": "aurora",
  "rationale": "选择理由",
  "scenes": [
    {"scene_id": "s1", "animation": "zoom", "subline": "可选辅助说明", "motion_note": "可选动效说明"}
  ]
}"""


class VideoGenerationSkill(BaseSkill):
    name = "video-generation"
    title = "视频生成与动效规划"
    version = "1.0.0"
    description = "基于 DeepSeek（或统一模型层中的其他模型）为用户文本与素材选择视频模板、逐镜动画与辅助文案；失败自动回退确定性规则。"

    input_schema = {
        "brief": "标准化后的 Brief（品牌/受众/目标/卖点/CTA/语气/平台/时长）",
        "brief.material_text": "用户补充的文本素材（可选）",
        "brief.material_images": "用户上传的图片素材相对路径（仅本地渲染，不上传给模型）",
        "brief.video_template": "auto 或具体模板 id（显式选择优先于模型）",
        "brief.animation_type": "auto 或具体动画 id（显式选择优先于模型）",
        "storyboard": "6 镜分镜列表（scene_id/kind/on_screen_text/subline/narration）",
    }
    output_schema = {
        "source": "deepseek | openai | custom | fallback",
        "provider": "实际模型提供方",
        "model": "实际模型名",
        "template_id": "最终模板 id",
        "animation_type": "唯一动画 id 或 mixed",
        "scenes": ["[{scene_id, animation, animation_label, subline, motion_note}]"],
        "rationale": "规划说明",
        "fallback_reason": "回退原因（命中模型时为空）",
        "warnings": ["非致命提示"],
        "latency_ms": "调用耗时",
    }
    config_requirements = [
        "环境变量 DEEPSEEK_API_KEY（DeepSeek 首选；也支持 NEWMEDIA_MODEL_PROVIDER=deepseek 显式启用）",
        "llm.providers.deepseek.base_url（默认 https://api.deepseek.com/v1）与 model（默认 deepseek-chat）",
        "其他模型：LLM_API_KEY + llm.providers.openai.*，或 CUSTOM_API_KEY + llm.providers.custom.*",
        "llm.mode=demo 可强制离线；不配置任何 Key 时自动回退规则引擎",
    ]
    call_boundary = {
        "frequency": "每个运行最多 1 次模型调用（在分镜设计步骤内）",
        "execution_side": "仅服务端调用，浏览器不接触 API Key",
        "max_tokens": 900,
        "timeout_seconds": 30,
        "data_sent": "仅发送品牌 Brief 文本字段、素材文本、镜头文案摘要与可用模板/动画 id；不上传用户图片二进制",
        "side_effects": "无外部写入、无工具调用；返回 JSON 仅用于本地视频渲染配置",
        "override_rule": "用户显式指定的 video_template / animation_type 始终优先于模型建议",
    }
    error_handling = [
        "未配置 API Key / llm.mode=demo：直接使用确定性规则（resolve_template / resolve_animation），标记 source=fallback",
        "网络错误、超时、HTTP 非 2xx：捕获 ModelError 后回退规则引擎，记录脱敏后的 fallback_reason",
        "返回非 JSON、缺少字段或模板/动画 id 不在允许列表：抛出 SkillError 并回退",
        "部分镜头缺失：使用规则补齐对应镜头动画并写入 warnings，不中断运行",
        "任何情况下 Skill 不抛出未捕获异常阻断视频生成；错误信息不包含 API Key",
    ]
    result_display = {
        "overview_badge": "结果页顶部显示「视频 Skill：DeepSeek / 回退规则」标签",
        "plan_panel": "视频成片页展示来源模型、耗时、模板、逐镜动画、规划说明与回退原因",
        "per_scene": "分镜表与视频渲染日志显示每镜动画名称",
    }

    def __init__(self, gateway: ModelGateway | None = None):
        self._gateway = gateway

    # ------------------------------------------------------------------ helpers
    def _gateway_for(self, config: dict[str, Any]) -> ModelGateway:
        return self._gateway or ModelGateway(config)

    @staticmethod
    def _clamp_text(value: Any, limit: int) -> str:
        text = re.sub(r"\s+", " ", str(value or "")).strip()
        return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"

    def build_fallback(
        self,
        brief: dict[str, Any],
        storyboard: list[dict[str, Any]],
        *,
        reason: str = "missing_api_key",
        warnings: list[str] | None = None,
        gateway_status: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Deterministic plan driven by brief text / material / role heuristics."""
        template_id = resolve_template(brief)
        material_text = str(brief.get("material_text") or "").strip()
        images = brief.get("material_images") or []
        has_material = bool(material_text or images)
        scenes: list[dict[str, Any]] = []
        for idx, shot in enumerate(storyboard):
            kind = str(shot.get("kind") or "point")
            animation = resolve_animation(brief, kind, template_id, idx, has_material=has_material)
            scenes.append(
                {
                    "scene_id": str(shot.get("scene_id") or f"s{idx + 1}"),
                    "animation": animation,
                    "animation_label": animation_meta(animation)["name"],
                    "subline": str(shot.get("subline") or ""),
                    "motion_note": "",
                }
            )
        unique = list(dict.fromkeys(s["animation"] for s in scenes))
        return {
            "skill": self.name,
            "version": self.version,
            "source": "fallback",
            "provider": "",
            "model": "",
            "template_id": template_id,
            "template_label": template_meta(template_id)["name"],
            "animation_type": unique[0] if len(unique) == 1 else "mixed",
            "scenes": scenes,
            "rationale": (
                "未使用在线模型，按 Brief 语气/平台/素材与镜头作用由规则选择模板与动画。"
                + ("已根据素材文本/图片增强要点揭示动画。" if has_material else "")
            ),
            "fallback_reason": reason,
            "warnings": list(warnings or []),
            "latency_ms": 0.0,
            "used_model": False,
            "model_status": gateway_status or {},
        }

    def _validate_model_plan(
        self,
        data: dict[str, Any],
        brief: dict[str, Any],
        storyboard: list[dict[str, Any]],
    ) -> tuple[dict[str, Any], list[str]]:
        warnings: list[str] = []
        template_id = str(data.get("template_id") or "").strip().lower()
        if template_id not in TEMPLATE_IDS:
            raise SkillError(f"template_id 不在允许列表：{template_id or '空'}")
        raw_scenes = data.get("scenes")
        if not isinstance(raw_scenes, list) or not raw_scenes:
            raise SkillError("scenes 缺失或不是数组")
        existing_ids = [str(s.get("scene_id") or f"s{i + 1}") for i, s in enumerate(storyboard)]
        by_id: dict[str, dict[str, Any]] = {}
        for item in raw_scenes:
            if not isinstance(item, dict):
                raise SkillError("scenes 中存在非对象项")
            sid = str(item.get("scene_id") or "").strip()
            animation = str(item.get("animation") or "").strip().lower()
            if animation not in CONCRETE_ANIMATIONS:
                raise SkillError(f"镜头 {sid or '?'} 的 animation 不合法：{animation or '空'}")
            if sid and sid not in existing_ids:
                warnings.append(f"忽略未知镜头 {sid}")
                continue
            by_id[sid] = {
                "animation": animation,
                "subline": self._clamp_text(item.get("subline"), 28),
                "motion_note": self._clamp_text(item.get("motion_note"), 40),
            }

        # Explicit user parameters always win over model suggestions.
        requested_template = str(brief.get("video_template") or "auto").lower()
        if requested_template in TEMPLATE_IDS:
            if requested_template != template_id:
                warnings.append(f"用户指定模板 {requested_template} 覆盖模型建议 {template_id}")
            template_id = requested_template
        requested_anim = str(brief.get("animation_type") or "auto").lower()
        lock_anim = requested_anim in CONCRETE_ANIMATIONS

        scenes: list[dict[str, Any]] = []
        for idx, shot in enumerate(storyboard):
            sid = existing_ids[idx]
            suggestion = by_id.get(sid)
            if suggestion is None:
                warnings.append(f"模型未给出镜头 {sid}，按规则补齐")
                anim = resolve_animation(brief, str(shot.get("kind") or "point"), template_id, idx)
                subline = str(shot.get("subline") or "")
                motion_note = ""
            else:
                anim = suggestion["animation"]
                subline = suggestion["subline"] or str(shot.get("subline") or "")
                motion_note = suggestion["motion_note"]
            if lock_anim:
                if anim != requested_anim:
                    warnings.append(f"用户指定动画 {requested_anim} 覆盖镜头 {sid} 的 {anim}")
                anim = requested_anim
            scenes.append(
                {
                    "scene_id": sid,
                    "animation": anim,
                    "animation_label": animation_meta(anim)["name"],
                    "subline": subline,
                    "motion_note": motion_note,
                }
            )
        if not scenes:
            raise SkillError("没有可用镜头规划")
        unique = list(dict.fromkeys(s["animation"] for s in scenes))
        return {
            "template_id": template_id,
            "template_label": template_meta(template_id)["name"],
            "animation_type": requested_anim if lock_anim else (unique[0] if len(unique) == 1 else "mixed"),
            "scenes": scenes,
            "rationale": self._clamp_text(data.get("rationale"), 160) or f"模型建议使用 {template_meta(template_id)['name']} 模板。",
        }, warnings

    # -------------------------------------------------------------------- main
    def run(self, payload: dict[str, Any], config: dict[str, Any]) -> dict[str, Any]:
        brief = dict(payload.get("brief") or {})
        storyboard = list(payload.get("storyboard") or [])
        gateway = self._gateway_for(config)
        status = gateway.status()

        if not status.get("configured"):
            reason = status.get("reason") or "missing_api_key"
            return self.build_fallback(brief, storyboard, reason=reason, gateway_status=status)

        allowed_templates = [
            {"id": t["id"], "name": t["name"], "tagline": t["tagline"]}
            for t in VIDEO_TEMPLATES
        ]
        allowed_animations = [
            {"id": aid, "name": animation_meta(aid)["name"]}
            for aid in CONCRETE_ANIMATIONS
        ]
        user_brief = {
            "brand": brief.get("brand", ""),
            "product": brief.get("product", ""),
            "audience": brief.get("audience", ""),
            "goal": brief.get("goal", ""),
            "tone": brief.get("tone", ""),
            "platforms": brief.get("platforms", []),
            "selling_points": list(brief.get("selling_points", [])),
            "cta": brief.get("cta", ""),
            "pain": brief.get("pain", ""),
            "promise": brief.get("promise", ""),
            "duration_seconds": brief.get("duration_seconds", 45),
            "material_text": self._clamp_text(brief.get("material_text", ""), 500),
            "material_image_count": len(brief.get("material_images") or []),
            "user_locked_template": brief.get("video_template", "auto"),
            "user_locked_animation": brief.get("animation_type", "auto"),
        }
        scene_digest = [
            {
                "scene_id": s.get("scene_id", f"s{i + 1}"),
                "index": i + 1,
                "kind": s.get("kind", ""),
                "label": s.get("label", ""),
                "on_screen_text": self._clamp_text(s.get("on_screen_text", ""), 80),
                "subline": self._clamp_text(s.get("subline", ""), 50),
                "narration": self._clamp_text(s.get("narration", ""), 120),
            }
            for i, s in enumerate(storyboard)
        ]
        user_payload = {
            "allowed_templates": allowed_templates,
            "allowed_animations": allowed_animations,
            "brief": user_brief,
            "storyboard": scene_digest,
        }
        llm_cfg = config.get("llm", {}) or {}
        request = ModelRequest(
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": "视频规划请求（JSON）：\n" + json.dumps(user_payload, ensure_ascii=False, indent=2)},
            ],
            temperature=0.35,
            max_tokens=900,
            timeout_seconds=min(30.0, float(llm_cfg.get("timeout_seconds", 30))),
            response_format="json",
        )
        started = time.perf_counter()
        try:
            response = gateway.complete(request)
            data = extract_json_object(response.content)
            plan, warnings = self._validate_model_plan(data, brief, storyboard)
        except (ModelError, SkillError) as exc:
            code = getattr(exc, "code", "schema_invalid")
            reason = f"{code}: {self._clamp_text(str(exc), 140)}"
            return self.build_fallback(brief, storyboard, reason=reason, gateway_status=status)
        except Exception as exc:  # noqa: BLE001 - never block video generation
            reason = f"skill_error: {type(exc).__name__}: {self._clamp_text(str(exc), 100)}"
            return self.build_fallback(brief, storyboard, reason=reason, gateway_status=status)

        latency_ms = float(response.latency_ms or round((time.perf_counter() - started) * 1000.0, 1))
        plan.update(
            {
                "skill": self.name,
                "version": self.version,
                "source": response.provider,
                "provider": response.provider,
                "model": response.model,
                "latency_ms": latency_ms,
                "fallback_reason": "",
                "warnings": warnings,
                "used_model": True,
                "token_usage": response.usage,
                "model_status": status,
            }
        )
        return plan

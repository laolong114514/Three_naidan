from __future__ import annotations

import base64
import io
import json
from pathlib import Path

import pytest
from PIL import Image

from newmedia.config import load_config
from newmedia.models import normalize_brief
from newmedia.providers.model_gateway import ModelError, ModelGateway, ModelRequest, ModelResponse
from newmedia.skills import VideoGenerationSkill
from newmedia.video.presets import build_content_scene_specs
from newmedia.video.styles import ANIMATION_TYPES, VIDEO_TEMPLATES, resolve_animation, resolve_template


def _brief(**extra):
    base = {
        "brand": "测试品牌",
        "product": "AI 视频工具",
        "audience": "中小企业老板",
        "goal": "预约诊断",
        "selling_points": ["自动生成脚本", "多模板动效", "一键成片"],
        "cta": "评论区回复【诊断】领取《获客自检表》",
        "tone": "专业、直接",
    }
    base.update(extra)
    return normalize_brief(base)


def _storyboard():
    kinds = ["hook", "pain", "point", "point", "point", "cta"]
    return [
        {
            "scene_id": f"s{i}",
            "index": i,
            "kind": kind,
            "label": kind,
            "on_screen_text": f"屏幕大字 {i}",
            "subline": f"辅助说明 {i}",
            "narration": f"口播旁白 {i}",
            "seconds": 7.0,
        }
        for i, kind in enumerate(kinds, start=1)
    ]


class FakeAdapter:
    keyless = False

    def __init__(self, content: str | Exception, provider: str = "deepseek", model: str = "deepseek-chat"):
        self.content = content
        self.provider = provider
        self.model = model
        self.calls: list[ModelRequest] = []

    def options(self, config):
        return {"api_key": "test-key", "model": self.model}

    def complete(self, request: ModelRequest, config) -> ModelResponse:
        self.calls.append(request)
        if isinstance(self.content, Exception):
            raise self.content
        return ModelResponse(
            content=self.content,
            provider=self.provider,
            model=self.model,
            latency_ms=12.5,
            usage={"prompt_tokens": 100, "completion_tokens": 60},
        )


def _gateway_with(adapter: FakeAdapter) -> ModelGateway:
    cfg = load_config()
    cfg["llm"]["provider"] = "deepseek"
    return ModelGateway(cfg, adapters={"deepseek": adapter})


def test_registries_and_resolution():
    assert len(VIDEO_TEMPLATES) >= 4
    assert {t["id"] for t in VIDEO_TEMPLATES} >= {"editorial", "aurora", "kinetic", "tech3d"}
    assert {a["id"] for a in ANIMATION_TYPES} >= {"auto", "fade", "zoom", "slide", "wipe", "typewriter", "pulse", "flip3d"}
    assert resolve_template(_brief(video_template="aurora")) == "aurora"
    assert resolve_template(_brief(tone="科技感 AI 未来")) == "tech3d"
    assert resolve_template(_brief(product="新媒体陪跑", tone="年轻潮流快节奏")) == "kinetic"
    assert resolve_animation(_brief(animation_type="wipe"), "hook", "editorial", 0) == "wipe"
    assert resolve_animation(_brief(), "hook", "tech3d", 0) == "flip3d"


def test_normalize_brief_material_fields_and_image_safety():
    brief = _brief(
        video_template="kinetic",
        animation_type="slide",
        material_text="客户三周跑通闭环。",
        material_images=["materials/a.jpg", "../secret.jpg", "materials/evil.exe"],
    )
    assert brief["video_template"] == "kinetic"
    assert brief["animation_type"] == "slide"
    assert brief["material_text"] == "客户三周跑通闭环。"
    assert brief["material_images"] == ["materials/a.jpg"]


def test_model_gateway_auto_prefers_deepseek_and_supports_registry():
    cfg = {
        "llm": {
            "mode": "auto",
            "provider": "auto",
            "providers": {
                "deepseek": {"api_key": "ds-key", "model": "deepseek-chat", "base_url": "https://api.deepseek.com/v1"},
                "openai": {"api_key": "oa-key", "model": "gpt-4o-mini"},
            },
        }
    }
    gateway = ModelGateway(cfg)
    status = gateway.status()
    assert status["configured"] is True
    assert status["provider"] == "deepseek"
    assert status["model"] == "deepseek-chat"

    class FutureAdapter:
        def options(self, config):
            return {"api_key": "future-key", "model": "future-1"}

        def complete(self, request, config):
            return ModelResponse(content='{"ok": true}', provider="future", model="future-1", latency_ms=1.0)

    gateway.register_adapter("future", FutureAdapter())
    cfg["llm"]["provider"] = "future"
    resp = gateway.complete(ModelRequest(messages=[{"role": "user", "content": "hi"}]))
    assert resp.provider == "future" and resp.model == "future-1"


def test_skill_uses_deepseek_plan_and_one_call():
    content = json.dumps(
        {
            "template_id": "aurora",
            "rationale": "深色科技感适合 AI 产品，逐镜用不同动效保持节奏。",
            "scenes": [
                {"scene_id": "s1", "animation": "flip3d", "subline": "三周跑通闭环", "motion_note": "立体展开"},
                {"scene_id": "s2", "animation": "slide", "subline": "", "motion_note": ""},
                {"scene_id": "s3", "animation": "typewriter", "subline": "", "motion_note": ""},
                {"scene_id": "s4", "animation": "wipe", "subline": "", "motion_note": ""},
                {"scene_id": "s5", "animation": "zoom", "subline": "", "motion_note": ""},
                {"scene_id": "s6", "animation": "pulse", "subline": "", "motion_note": ""},
            ],
        },
        ensure_ascii=False,
    )
    adapter = FakeAdapter(content)
    skill = VideoGenerationSkill(_gateway_with(adapter))
    brief = _brief(material_text="三周跑通闭环，复购提升 18%")
    plan = skill.run({"brief": brief, "storyboard": _storyboard()}, load_config())
    assert plan["used_model"] is True
    assert plan["source"] == "deepseek"
    assert plan["model"] == "deepseek-chat"
    assert plan["template_id"] == "aurora"
    assert plan["template_label"] == "流光极光"
    assert [s["animation"] for s in plan["scenes"]] == ["flip3d", "slide", "typewriter", "wipe", "zoom", "pulse"]
    assert plan["scenes"][0]["subline"] == "三周跑通闭环"
    assert plan["fallback_reason"] == ""
    assert len(adapter.calls) == 1
    # Call boundary: image binaries are never uploaded; only a count is sent.
    sent = adapter.calls[0].messages[1]["content"]
    assert "material_image_count" in sent and "base64" not in sent


def test_skill_explicit_user_choice_overrides_model_and_locks_animation():
    content = json.dumps(
        {
            "template_id": "aurora",
            "rationale": "模型选择极光",
            "scenes": [{"scene_id": f"s{i}", "animation": "zoom"} for i in range(1, 7)],
        }
    )
    adapter = FakeAdapter(content)
    skill = VideoGenerationSkill(_gateway_with(adapter))
    brief = _brief(video_template="kinetic", animation_type="fade")
    plan = skill.run({"brief": brief, "storyboard": _storyboard()}, load_config())
    assert plan["used_model"] is True
    assert plan["template_id"] == "kinetic"
    assert {s["animation"] for s in plan["scenes"]} == {"fade"}
    assert any("覆盖" in w for w in plan["warnings"])


@pytest.mark.parametrize(
    "bad_reply",
    [
        "这不是 JSON",
        json.dumps({"template_id": "not-a-template", "scenes": [{"scene_id": "s1", "animation": "zoom"}]}),
        json.dumps({"template_id": "aurora", "scenes": [{"scene_id": "s1", "animation": "unknown"}]}),
    ],
)
def test_skill_falls_back_on_bad_model_output(bad_reply):
    adapter = FakeAdapter(bad_reply)
    skill = VideoGenerationSkill(_gateway_with(adapter))
    plan = skill.run({"brief": _brief(), "storyboard": _storyboard()}, load_config())
    assert plan["used_model"] is False
    assert plan["source"] == "fallback"
    assert plan["fallback_reason"]
    assert len(plan["scenes"]) == 6
    assert all(s["animation"] for s in plan["scenes"])


def test_skill_falls_back_on_model_error_and_missing_key():
    err_adapter = FakeAdapter(ModelError("deepseek HTTP 503", provider="deepseek", code="http_error", status=503))
    skill = VideoGenerationSkill(_gateway_with(err_adapter))
    plan = skill.run({"brief": _brief(), "storyboard": _storyboard()}, load_config())
    assert plan["used_model"] is False
    assert plan["source"] == "fallback"
    assert plan["fallback_reason"].startswith("http_error")

    cfg = load_config()
    cfg["llm"]["mode"] = "demo"
    cfg["llm"]["provider"] = "auto"
    for section in cfg["llm"].get("providers", {}).values():
        section.pop("api_key", None)
    cfg["llm"]["api_key"] = ""
    plan2 = VideoGenerationSkill().run({"brief": _brief(), "storyboard": _storyboard()}, cfg)
    assert plan2["used_model"] is False
    assert plan2["fallback_reason"] in {"llm_mode_demo", "missing_api_key"}


def test_video_plan_drives_scene_template_animation_and_material():
    brief = _brief(material_text="用户素材金句：三周跑通闭环", material_images=["materials/material_1.jpg"])
    run = {
        "brief": brief,
        "storyboard": _storyboard(),
        "strategy": {"cta_keyword": "诊断", "asset_name": "《获客自检表》"},
        "video_plan": {
            "template_id": "kinetic",
            "scenes": [
                {"scene_id": "s1", "animation": "flip3d"},
                {"scene_id": "s2", "animation": "slide"},
                {"scene_id": "s3", "animation": "typewriter"},
                {"scene_id": "s4", "animation": "wipe"},
                {"scene_id": "s5", "animation": "pulse"},
                {"scene_id": "s6", "animation": "zoom"},
            ],
        },
    }
    scenes = build_content_scene_specs(run)
    assert len(scenes) == 6
    assert all(s["template_id"] == "kinetic" for s in scenes)
    assert [s["animation"] for s in scenes] == ["flip3d", "slide", "typewriter", "wipe", "pulse", "zoom"]
    assert scenes[0]["media"] == ["materials/material_1.jpg"]
    assert any(s["material_text"] for s in scenes)
    assert scenes[0]["theme_label"] == "动态大字"


def test_material_upload_persists_relative_path_only(tmp_path):
    from newmedia.web import _save_material_images

    buf = io.BytesIO()
    Image.new("RGB", (64, 48), (20, 40, 80)).save(buf, "PNG")
    data_url = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")
    saved = _save_material_images({"material_images": [data_url, "materials/..", "../etc/passwd"]}, tmp_path)
    assert saved == ["materials/material_1.jpg"]
    assert (tmp_path / "materials" / "material_1.jpg").exists()
    assert all(not Path(s).is_absolute() for s in saved)


def test_api_exposes_skill_config_boundaries_and_video_options(tmp_path, demo_config):
    from newmedia.storage.runs import RunStore
    from newmedia.web import create_app

    cfg = demo_config
    cfg["paths"]["data_dir"] = str(tmp_path / "runs")
    app = create_app(cfg, store=RunStore(cfg))
    app.config.update(TESTING=True)
    client = app.test_client()

    options = client.get("/api/video/options").get_json()
    assert len(options["templates"]) >= 4
    assert len(options["animations"]) >= 8
    assert options["skill"]["name"] == "video-generation"

    skills = client.get("/api/skills").get_json()
    skill = skills["skills"][0]
    assert skill["config_requirements"]
    assert skill["call_boundary"]["frequency"].startswith("每个运行最多 1 次")
    assert skill["error_handling"]
    assert skill["result_display"]["plan_panel"]

    health = client.get("/api/health").get_json()
    assert health["video_skill"]["name"] == "video-generation"
    assert "model" in health

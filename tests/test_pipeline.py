from __future__ import annotations

import json
from pathlib import Path

import pytest

from newmedia.models import STEP_SPECS, normalize_brief
from newmedia.providers import demo_engine
from newmedia.validation.rubric import content_spec_checks, evaluate_quality


def _fake_run(brief):
    data = demo_engine.generate_all(brief)
    return {"brief": brief, **data, "videos": {"content": {"duration": 42.4, "file": "x.mp4", "width": 1080, "height": 1920, "has_audio": True, "scenes": 6}}}


def test_normalize_brief_requires_core_fields():
    with pytest.raises(ValueError) as exc:
        normalize_brief({"brand": "测试", "audience": "", "goal": "领取", "selling_points": [], "cta": ""})
    text = str(exc.value)
    assert "目标受众" in text and "核心卖点" in text and "CTA" in text


def test_demo_engine_contract_and_score(demo_brief, demo_config):
    run = _fake_run(demo_brief)
    assert len(run["titles"]) == 3
    assert run["selected_title"] in [t["text"] for t in run["titles"]]
    script = run["script"]
    assert [s["key"] for s in script["sections"]] == ["hook", "pain", "point_1", "point_2", "point_3", "cta"]
    assert 165 <= script["word_count"] <= 230
    assert len(run["storyboard"]) == 6
    assert run["storyboard"][-1]["kind"] == "cta"
    assert "【自检】" in script["full_text"]
    quality = evaluate_quality(run, demo_config)
    assert quality["total"] >= 90
    assert quality["target_met"] is True
    assert quality["vetoed"] is False
    assert sum(d["max"] for d in quality["dimensions"]) == 100
    assert all(d["evidence"] for d in quality["dimensions"])


def test_demo_engine_is_deterministic(demo_brief):
    a = demo_engine.generate_all(demo_brief)
    b = demo_engine.generate_all(demo_brief)
    assert a == b


def test_steps_contract():
    assert [s["key"] for s in STEP_SPECS] == [
        "parse_brief", "plan_titles", "write_script", "build_storyboard",
        "voice_and_subtitles", "render_videos", "validate",
    ]


@pytest.mark.slow
def test_silent_pipeline_end_to_end(rendered_run):
    run = rendered_run["run"]
    run_dir: Path = rendered_run["run_dir"]
    assert run["status"] == "done", run.get("error")
    assert all(s["status"] == "done" for s in run["steps"])
    assert [s["key"] for s in run["steps"]] == [s["key"] for s in STEP_SPECS]
    assert run["mode"]["llm"] == "demo"
    assert run["tts"]["content_provider"] == "silent"
    assert run["videos"]["content"]["width"] == 1080 and run["videos"]["content"]["height"] == 1920
    assert run["videos"]["recap"]["width"] == 1920 and run["videos"]["recap"]["height"] == 1080
    assert 40 <= run["videos"]["content"]["duration"] <= 54
    assert 165 <= run["videos"]["recap"]["duration"] <= 175
    assert run["validation"]["total"] >= 90
    assert run["validation"]["specs"]["passed"] is True
    assert run["validation"]["specs"]["passed_count"] == 11
    assert "【自检】" in (run_dir / "subtitles_content.srt").read_text(encoding="utf-8")
    recap_srt = (run_dir / "subtitles_recap.srt").read_text(encoding="utf-8")
    assert recap_srt.count("-->") == 8
    assert "本视频由本产品一键生成" in recap_srt
    for rel in ["run.json", "content_video_9x16.mp4", "demo_video_16x9.mp4", "validation.json", "validation_report.md", "content_poster.png", "recap_poster.png"]:
        assert (run_dir / rel).exists(), rel
    # Persisted manifests must be portable: no absolute temp paths.
    raw = (run_dir / "run.json").read_text(encoding="utf-8")
    assert str(run_dir) not in raw
    assert "content_video_9x16.mp4" in raw
    checks = content_spec_checks(run, rendered_run["config"], run_dir)
    assert all(c["passed"] for c in checks)

"""Seven-step fixed pipeline orchestrator."""
from __future__ import annotations

import json
import shutil
import time
from pathlib import Path
from typing import Any, Callable

from ..config import PROJECT_ROOT
from ..models import make_steps, normalize_brief, now_iso, shorten, text_len
from ..providers import demo_engine
from ..providers.llm import LLMProvider
from ..providers.tts import build_srt, synthesize_scenes
from ..skills import VideoGenerationSkill
from ..validation.report import build_report_markdown
from ..validation.rubric import content_spec_checks, evaluate_quality, evaluate_run
from ..video.presets import build_content_scene_specs, build_recap_scene_specs
from ..video.renderer import render_scenes_video


class PipelineError(RuntimeError):
    """Raised internally; the run directory records the failed step and error."""


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def _tts_label(provider: str) -> str:
    return {
        "edge": "在线配音（Edge TTS）",
        "silent": "静音回退 + 字幕",
        "mixed": "混合（部分静音回退）",
    }.get(provider, provider or "未生成")


def _artifact_list(run: dict[str, Any], run_dir: Path) -> list[dict[str, Any]]:
    videos = run.get("videos", {})
    content = videos.get("content", {})
    recap = videos.get("recap", {})
    spec: list[tuple[str, str, str, str, str]] = [
        ("content_video", "9:16 内容成片", "content_video_9x16.mp4", "video", f"{content.get('duration', 0):.1f}s · {content.get('width')}×{content.get('height')}"),
        ("recap_video", "16:9 复盘视频", "demo_video_16x9.mp4", "video", f"{recap.get('duration', 0):.1f}s · {recap.get('width')}×{recap.get('height')}"),
        ("script", "口播脚本", "script.json", "json", "6 段结构"),
        ("storyboard", "分镜表", "storyboard.json", "json", "6 镜"),
        ("video_plan", "视频 Skill 规划", "video_plan.json", "json", f"{run.get('video_plan', {}).get('source', 'fallback')}"),
        ("validation", "验证数据", "validation.json", "json", f"质检 {run.get('validation', {}).get('total', '')} 分"),
        ("report", "验证报告", "validation_report.md", "md", "Markdown"),
        ("srt_content", "内容成片字幕", "subtitles_content.srt", "srt", "SRT"),
        ("srt_recap", "复盘视频字幕", "subtitles_recap.srt", "srt", "SRT"),
        ("poster", "内容成片封面", "content_poster.png", "image", "PNG"),
        ("run", "运行数据", "run.json", "json", "single source of truth"),
    ]
    artifacts: list[dict[str, Any]] = []
    for key, label, filename, kind, meta in spec:
        if (run_dir / filename).exists():
            artifacts.append({"key": key, "label": label, "file": filename, "kind": kind, "meta": meta})
    return artifacts


def run_pipeline(
    brief_raw: dict[str, Any],
    store: Any,
    config: dict[str, Any],
    *,
    run_id: str | None = None,
    run_dir: Path | None = None,
    options: dict[str, Any] | None = None,
    log: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    """Run the fixed 7-step pipeline and persist every state transition.

    The function returns the final ``run`` dict. Validation/stage errors are
    captured in ``run['status'] == 'failed'``; invalid briefs raise ValueError
    before a run is created.
    """
    options = options or {}
    brief = normalize_brief(brief_raw)
    # Config-level defaults apply only when the user did not pick explicitly.
    vcfg_default = config.get("video", {})
    if brief.get("video_template") == "auto" and str(vcfg_default.get("template", "auto")).lower() not in ("", "auto"):
        brief["video_template"] = str(vcfg_default.get("template")).lower()
    if brief.get("animation_type") == "auto" and str(vcfg_default.get("animation", "auto")).lower() not in ("", "auto"):
        brief["animation_type"] = str(vcfg_default.get("animation")).lower()
    run_id = run_id or store.new_run_id()
    directory = Path(run_dir) if run_dir else store.run_dir(run_id)
    directory.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    app_cfg = config.get("app", {})
    run: dict[str, Any] = {
        "run_id": run_id,
        "created_at": now_iso(),
        "app_version": app_cfg.get("version", "0.1.0"),
        "status": "running",
        "error": None,
        "brief": brief,
        "mode": {
            "llm": "demo",
            "llm_label": "演示引擎（离线）",
            "tts": "",
            "tts_label": "",
            "recap_tts": "",
            "recap_tts_label": "",
            "video_skill": "fallback",
            "video_skill_label": "",
        },
        "steps": make_steps(),
        "strategy": {},
        "titles": [],
        "selected_title": "",
        "selected_angle": "",
        "angle_reason": "",
        "content_pillar": "",
        "script": {},
        "storyboard": [],
        "video_plan": {},
        "videos": {},
        "tts": {},
        "timings": {"content_delivery_seconds": None, "total_seconds": None},
        "validation": None,
        "artifacts": [],
        "disclaimer": brief["disclaimer"],
        "generated_by": "newmedia-mvp",
    }
    by_key = {s["key"]: s for s in run["steps"]}

    def write() -> None:
        store.write_run(run, run_dir=directory)

    def run_step(key: str, fn: Callable[[], str]) -> None:
        step = by_key[key]
        step["status"] = "running"
        step["message"] = f"正在{step['name']}…"
        write()
        t = time.perf_counter()
        try:
            message = fn()
        except Exception as exc:  # noqa: BLE001 - persisted for UI / CLI
            step["status"] = "failed"
            step["seconds"] = round(time.perf_counter() - t, 2)
            step["message"] = f"{type(exc).__name__}: {exc}"
            run["status"] = "failed"
            run["error"] = f"{step['name']}失败：{exc}"
            run["timings"]["total_seconds"] = round(time.perf_counter() - t0, 2)
            write()
            if log:
                log(f"[失败] {step['name']}：{exc}")
            raise PipelineError(run["error"]) from exc
        step["status"] = "done"
        step["seconds"] = round(time.perf_counter() - t, 2)
        step["message"] = message or "完成"
        write()
        if log:
            log(f"[完成] {step['name']} {step['seconds']:.2f}s｜{step['message']}")

    ctx: dict[str, Any] = {"llm_raw": None, "llm_mode": "demo", "llm_label": "演示引擎（离线）"}

    def step1_parse() -> str:
        client = LLMProvider(config)
        if client.configured:
            try:
                ctx["llm_raw"] = client.generate(brief)
                ctx["llm_mode"] = "openai"
                ctx["llm_label"] = f"在线 LLM（{config.get('llm', {}).get('model', '')}）"
            except Exception as exc:  # noqa: BLE001 - automatic fallback
                ctx["llm_mode"] = "demo_fallback"
                ctx["llm_label"] = "演示引擎（在线模型回退）"
                if log:
                    log(f"在线 LLM 不可用，自动回退演示引擎：{type(exc).__name__}")
        demo_strategy = demo_engine.build_strategy(brief)
        if ctx["llm_raw"]:
            raw_strategy = ctx["llm_raw"].get("strategy", {})
            strategy = dict(demo_strategy)
            for key in [
                "audience", "audience_short", "pain", "pain_short", "promise", "promise_short",
                "cta", "cta_keyword", "asset_name", "tone", "content_pillar",
            ]:
                value = raw_strategy.get(key)
                if isinstance(value, str) and value.strip():
                    strategy[key] = value.strip()
            if isinstance(raw_strategy.get("proof_points"), list) and raw_strategy["proof_points"]:
                strategy["proof_points"] = [str(x).strip() for x in raw_strategy["proof_points"] if str(x).strip()][:3]
            if isinstance(raw_strategy.get("platforms"), list) and raw_strategy["platforms"]:
                strategy["platforms"] = [str(x).strip() for x in raw_strategy["platforms"] if str(x).strip()][:4]
            if isinstance(raw_strategy.get("compliance_notes"), list) and raw_strategy["compliance_notes"]:
                strategy["compliance_notes"] = [str(x).strip() for x in raw_strategy["compliance_notes"] if str(x).strip()][:4]
            strategy["core_message"] = strategy.get("promise_short") or strategy.get("promise", "")
        else:
            strategy = demo_strategy
        run["strategy"] = strategy
        run["mode"]["llm"] = ctx["llm_mode"]
        run["mode"]["llm_label"] = ctx["llm_label"]
        return f"{ctx['llm_label']}：已抽取受众、痛点、单一主张与 CTA"

    def step2_titles() -> str:
        if ctx["llm_raw"]:
            raw = ctx["llm_raw"]
            titles = raw.get("titles", [])[:3]
            selected = raw.get("selected_title") or titles[0]["text"]
            if selected not in [t.get("text") for t in titles]:
                selected = titles[0]["text"]
            run["titles"] = titles
            run["selected_title"] = selected
            run["selected_angle"] = raw.get("selected_angle") or titles[0].get("angle", "推荐")
            run["angle_reason"] = raw.get("angle_reason", "")
            run["content_pillar"] = raw.get("content_pillar") or run["strategy"].get("content_pillar", "")
        else:
            result = demo_engine.build_titles(run["strategy"])
            run["titles"] = result["titles"]
            run["selected_title"] = result["selected_title"]
            run["selected_angle"] = result["selected_angle"]
            run["angle_reason"] = result["angle_reason"]
            run["content_pillar"] = result.get("content_pillar", "痛点诊断 + 方法清单")
        run["strategy"]["content_pillar"] = run["content_pillar"]
        return f"{len(run['titles'])} 个标题；推荐：{shorten(run['selected_title'], 22)}"

    def step3_script() -> str:
        if ctx["llm_raw"]:
            script = dict(ctx["llm_raw"]["script"])
            script["cta_keyword"] = script.get("cta_keyword") or run["strategy"].get("cta_keyword", brief["cta_keyword"])
            script["total_seconds"] = round(sum(float(s.get("target_seconds", 8) or 8) for s in script["sections"]), 1)
            script["word_count"] = text_len(script.get("full_text", ""))
        else:
            script = demo_engine.build_script(run["strategy"], brief)
        run["script"] = script
        return f"{script.get('word_count', 0)} 字，{len(script.get('sections', []))} 段；CTA 关键词【{script.get('cta_keyword', '')}】"

    def step4_storyboard() -> str:
        if ctx["llm_raw"]:
            storyboard = [dict(s) for s in ctx["llm_raw"]["storyboard"][:6]]
        else:
            storyboard = demo_engine.build_storyboard(run["strategy"], run["script"], brief)
        for i, scene in enumerate(storyboard, start=1):
            scene["scene_id"] = scene.get("scene_id") or f"s{i}"
            scene["index"] = i
            scene["audio_path"] = scene.get("audio_path", "")
            scene["tts_provider"] = scene.get("tts_provider", "")
        run["storyboard"] = storyboard

        # Reusable video Skill: DeepSeek (via unified ModelGateway) plans the
        # template + per-scene motion; deterministic fallback never blocks runs.
        skill = VideoGenerationSkill()
        plan = skill.run({"brief": brief, "storyboard": storyboard}, config)
        run["video_plan"] = plan
        plan_scenes = {str(s.get("scene_id")): s for s in plan.get("scenes", [])}
        for shot in storyboard:
            refined = plan_scenes.get(str(shot.get("scene_id")), {})
            if refined.get("subline"):
                shot["subline"] = refined["subline"]
        run["mode"]["video_skill"] = str(plan.get("source") or "fallback")
        if plan.get("used_model"):
            skill_label = f"{plan.get('provider')} · {plan.get('model')}"
        else:
            skill_label = "规则回退"
        run["mode"]["video_skill_label"] = skill_label
        _write_json(directory / "video_plan.json", plan)
        template_label = plan.get("template_label") or ""
        return (
            f"{len(storyboard)} 个镜头，预计 {sum(float(s.get('seconds', 0) or 0) for s in storyboard):.1f}s；"
            f"视频 Skill：{skill_label} · 模板 {template_label}"
        )

    def step5_tts() -> str:
        content_scenes = build_content_scene_specs(run)
        result = synthesize_scenes(
            content_scenes,
            directory / "audio",
            config,
            rate=str(config.get("tts", {}).get("rate", "+8%")),
            prefix="content",
            rel_to=directory,
            log=log,
        )
        for shot, scene in zip(run["storyboard"], content_scenes):
            shot["seconds"] = scene["seconds"]
            shot["audio_path"] = scene["audio_path"]
            shot["tts_provider"] = scene["tts_provider"]
            shot["scene_id"] = scene["scene_id"]
        run["script"]["actual_seconds"] = result["total_seconds"]
        run["script"]["total_seconds"] = result["total_seconds"]
        run["content_scenes"] = content_scenes
        run["tts"]["content_provider"] = result["provider"]
        run["tts"]["content_requested_mode"] = result.get("requested_mode", "")
        run["mode"]["tts"] = result["provider"]
        run["mode"]["tts_label"] = _tts_label(result["provider"])
        build_srt(content_scenes, directory / "subtitles_content.srt")
        _write_json(directory / "content_scenes.json", content_scenes)
        _write_json(directory / "storyboard.json", run["storyboard"])
        return f"6 镜配音与字幕完成：{_tts_label(result['provider'])}，实际约 {result['total_seconds']:.1f}s"

    def step6_render() -> str:
        vcfg = config.get("video", {})
        content_scenes = run.get("content_scenes") or build_content_scene_specs(run)
        content_meta = render_scenes_video(
            content_scenes,
            "scenes/content_9x16.html",
            "content",
            "content_video_9x16.mp4",
            int(vcfg.get("content_width", 1080)),
            int(vcfg.get("content_height", 1920)),
            directory,
            config,
            log=log,
        )
        content_meta["audio_mode"] = "silent" if run["tts"].get("content_provider") == "silent" else "voice"
        run["videos"]["content"] = content_meta
        poster = directory / "scenes" / "content_s1.png"
        if poster.exists():
            shutil.copyfile(poster, directory / "content_poster.png")
        write()

        quality = evaluate_quality(run, config)
        content_checks = content_spec_checks(run, config, directory)
        content_specs = {
            "passed": all(c["passed"] for c in content_checks),
            "passed_count": sum(1 for c in content_checks if c["passed"]),
            "total_count": len(content_checks),
            "checks": content_checks,
        }
        delivery_seconds = round(time.perf_counter() - t0, 2)
        baseline = config.get("baseline", {})
        manual_minutes = float(baseline.get("manual_minutes", 90))
        saved_percent = round(max(0.0, (1.0 - delivery_seconds / (manual_minutes * 60.0)) * 100.0), 1)
        run["timings"]["content_delivery_seconds"] = delivery_seconds
        run["timings"]["by_step"] = {s["key"]: s["seconds"] for s in run["steps"] if s["status"] == "done"}
        write()

        generate_recap = options.get("generate_recap", bool(config.get("demo", {}).get("generate_demo_video", True)))
        recap_seconds = 0.0
        if generate_recap:
            frame_rel = [f"scenes/content_s{i}.png" for i in (1, 3, 6) if (directory / "scenes" / f"content_s{i}.png").exists()]
            interim = {
                "delivery_seconds": delivery_seconds,
                "saved_percent": saved_percent,
                "manual_minutes": manual_minutes,
                "content_specs": content_specs,
                "content_frames": frame_rel,
            }
            recap_scenes = build_recap_scene_specs(run, quality, interim)
            recap_tts = synthesize_scenes(
                recap_scenes,
                directory / "audio",
                config,
                rate=str(config.get("tts", {}).get("recap_rate") or config.get("tts", {}).get("rate", "+8%")),
                prefix="recap",
                rel_to=directory,
                min_seconds=5.0,
                log=log,
            )
            _write_json(directory / "recap_scenes.json", recap_scenes)
            build_srt(recap_scenes, directory / "subtitles_recap.srt")
            recap_meta = render_scenes_video(
                recap_scenes,
                "scenes/recap_16x9.html",
                "recap",
                "demo_video_16x9.mp4",
                int(vcfg.get("recap_width", 1920)),
                int(vcfg.get("recap_height", 1080)),
                directory,
                config,
                template_id="recap",
                template_label="案例复盘",
                log=log,
            )
            run["videos"]["recap"] = recap_meta
            if (directory / "scenes" / "recap_r1.png").exists():
                shutil.copyfile(directory / "scenes" / "recap_r1.png", directory / "recap_poster.png")
            run["tts"]["recap_provider"] = recap_tts["provider"]
            run["mode"]["recap_tts"] = recap_tts["provider"]
            run["mode"]["recap_tts_label"] = _tts_label(recap_tts["provider"])
            recap_seconds = recap_meta.get("duration", 0.0)
            write()
        msg = f"9:16 成片 {content_meta.get('duration', 0):.1f}s；"
        msg += f"16:9 复盘视频 {recap_seconds:.1f}s" if generate_recap else "未生成复盘视频"
        return msg

    def step7_validate() -> str:
        _write_json(directory / "strategy.json", run["strategy"])
        _write_json(directory / "script.json", run["script"])
        _write_json(directory / "storyboard.json", run["storyboard"])
        if run.get("video_plan"):
            _write_json(directory / "video_plan.json", run["video_plan"])
        # Record full elapsed time before validation so the report can show both
        # customer-delivery time and full-run time (including the optional recap).
        run["timings"]["total_seconds"] = round(time.perf_counter() - t0, 2)
        validation = evaluate_run(run, config, directory)
        run["validation"] = validation
        _write_json(directory / "validation.json", validation)
        (directory / "validation_report.md").write_text(build_report_markdown(run, validation), encoding="utf-8")
        run["artifacts"] = _artifact_list(run, directory)
        specs = validation.get("specs", {})
        return (
            f"质检 {validation.get('total')}/100（{validation.get('grade')}）；"
            f"规格 {specs.get('passed_count', 0)}/{specs.get('total_count', 0)} 通过；"
            f"交付耗时 {run['timings'].get('content_delivery_seconds', 0):.1f}s"
        )

    try:
        run_step("parse_brief", step1_parse)
        run_step("plan_titles", step2_titles)
        run_step("write_script", step3_script)
        run_step("build_storyboard", step4_storyboard)
        run_step("voice_and_subtitles", step5_tts)
        run_step("render_videos", step6_render)
        run_step("validate", step7_validate)
    except PipelineError:
        return run

    run["timings"]["total_seconds"] = round(time.perf_counter() - t0, 2)
    run["timings"]["by_step"] = {s["key"]: s["seconds"] for s in run["steps"]}
    run["artifacts"] = _artifact_list(run, directory)
    run["status"] = "done"
    write()
    if log:
        log(f"[完成] 全部流程 {run['timings']['total_seconds']:.1f}s")
    return run

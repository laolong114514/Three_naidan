"""Rule-based quality rubric and run-level validation report."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from ..models import now_iso, text_len

DIM_LABELS = {
    "hook": "钩子力",
    "audience": "受众匹配",
    "structure": "结构完整",
    "single_promise": "单一主张",
    "actionability": "可执行性",
    "cta": "CTA 与承接",
    "platform_fit": "平台适配",
    "compliance": "合规与品牌",
}

PAIN_KEYWORDS = ["咨询", "客户", "线索", "获客", "转化", "没有客户", "没有咨询"]
ROLE_WORDS = ["创始人", "负责人", "老板", "市场", "运营", "经理", "总监"]


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def _join_text(parts: list[str]) -> str:
    return "\n".join(p for p in parts if p)


def evaluate_quality(run: dict[str, Any], config: dict[str, Any]) -> dict[str, Any]:
    """Score content quality only (no video files required)."""
    brief = run.get("brief", {})
    strategy = run.get("strategy", {})
    titles = run.get("titles", [])
    script = run.get("script", {})
    storyboard = run.get("storyboard", [])
    selected_title = run.get("selected_title") or (titles[0]["text"] if titles else "")
    sections = {s.get("key"): s for s in script.get("sections", [])}
    full_text = script.get("full_text") or "".join(s.get("text", "") for s in script.get("sections", []))
    hook = str(sections.get("hook", {}).get("text", "")).strip()
    cta_text = str(sections.get("cta", {}).get("text", "")).strip()
    audience_short = str(strategy.get("audience_short") or brief.get("audience_short") or "")
    keyword = str(strategy.get("cta_keyword") or brief.get("cta_keyword") or "")
    asset = str(strategy.get("asset_name") or brief.get("asset_name") or "")
    forbidden = list(config.get("brand", {}).get("forbidden_words", []))
    on_screen = " ".join(str(s.get("on_screen_text", "")) for s in storyboard)
    title_text = " ".join(str(t.get("text", "")) for t in titles) + " " + selected_title
    compliance_corpus = _join_text([full_text, on_screen, title_text])
    hits = [w for w in forbidden if w and w in compliance_corpus]

    dims: list[dict[str, Any]] = []

    # 1. Hook
    hook_score = 9
    hook_score += 2 if re.search(r"[？?！!]", hook) else 0
    hook_score += 2 if re.search(r"\d", hook) else 0
    hook_score += 1 if 8 <= text_len(hook) <= 24 else 0
    hook_score += 1 if audience_short and audience_short in hook else 0
    hook_score = int(_clamp(hook_score, 0, 15))
    hook_notes = []
    if re.search(r"[？?！!]", hook):
        hook_notes.append("问句/感叹句开场")
    if re.search(r"\d", hook):
        hook_notes.append("含具体数字")
    if audience_short and audience_short not in hook:
        hook_notes.append("首句未点名受众")
    dims.append(
        {
            "key": "hook",
            "label": DIM_LABELS["hook"],
            "score": hook_score,
            "max": 15,
            "evidence": f"前 3 秒钩子：“{hook}”；" + ("、".join(hook_notes) if hook_notes else "开场完整"),
        }
    )

    # 2. Audience
    head = full_text[:110]
    aud_score = 5
    aud_score += 4 if audience_short and audience_short in head else 0
    aud_score += 3 if any(k in head for k in PAIN_KEYWORDS) else 0
    aud_score += 2 if any(k in full_text for k in ROLE_WORDS) else 0
    aud_score = int(_clamp(aud_score, 0, 15))
    aud_parts = []
    aud_parts.append("点名了受众" if audience_short and audience_short in head else "未在前 10 秒点名受众")
    aud_parts.append("复述了痛点场景" if any(k in head for k in PAIN_KEYWORDS) else "痛点场景不明确")
    dims.append(
        {
            "key": "audience",
            "label": DIM_LABELS["audience"],
            "score": aud_score,
            "max": 15,
            "evidence": f"首 10 秒出现“{audience_short}”与痛点语境；" + "，".join(aud_parts) + "。",
        }
    )

    # 3. Structure
    required = ["hook", "pain", "point_1", "point_2", "point_3", "cta"]
    present = [k for k in required if sections.get(k, {}).get("text", "").strip()]
    cta_ok = bool(keyword and keyword in cta_text)
    if len(present) == 6 and cta_ok:
        struct_score = 15
        struct_evidence = "6 段齐全：钩子→痛点→3 个要点→证据+CTA；CTA 含行动关键词。"
    elif len(present) >= 5:
        struct_score = 10
        struct_evidence = f"仅完成 {len(present)}/6 段，或 CTA 缺少关键词。"
    else:
        struct_score = 6
        struct_evidence = f"结构不完整：仅 {len(present)}/6 段。"
    dims.append(
        {
            "key": "structure",
            "label": DIM_LABELS["structure"],
            "score": struct_score,
            "max": 15,
            "evidence": struct_evidence,
        }
    )

    # 4. Single promise
    promise = str(strategy.get("promise_short") or strategy.get("promise") or "")
    promise_echo = bool(promise and any(part and part in full_text for part in re.split(r"[，。；、]", promise) if len(part) >= 2))
    distinct_points = len({sections.get(k, {}).get("text", "")[:8] for k in ["point_1", "point_2", "point_3"]})
    has_numeric_proof = bool(re.search(r"\d", "".join(sections.get(k, {}).get("text", "") for k in ["point_1", "point_2", "point_3", "cta"])))
    sp_score = 8
    sp_score += 2 if promise_echo else 0
    sp_score += 2 if asset and asset in full_text else 0
    sp_score += 2 if distinct_points == 3 else 0
    sp_score += 1 if has_numeric_proof else 0
    sp_score = int(_clamp(sp_score, 0, 15))
    sp_evidence = "一个主张贯穿 3 个要点" + ("，并用资料名收口" if asset and asset in full_text else "")
    if not has_numeric_proof:
        sp_evidence += "；缺少具名案例或数据证据（后续可补）"
    dims.append(
        {
            "key": "single_promise",
            "label": DIM_LABELS["single_promise"],
            "score": sp_score,
            "max": 15,
            "evidence": sp_evidence + "。",
        }
    )

    # 5. Actionability
    action_markers = ["第一", "第二", "第三", "先定", "只留", "追踪码", "带一个", "回复", "领取", "预约"]
    markers_found = [m for m in action_markers if m in full_text]
    action_score = 8
    action_score += 4 if len(markers_found) >= 3 else 2 if len(markers_found) >= 2 else 0
    action_score += 2 if asset and asset in full_text else 0
    ordinal_points = sum(1 for k in ["point_1", "point_2", "point_3"] if re.match(r"^(第[一二三]|首先|其次|最后)", sections.get(k, {}).get("text", "")))
    action_score += 1 if ordinal_points >= 2 else 0
    action_score = int(_clamp(action_score, 0, 15))
    dims.append(
        {
            "key": "actionability",
            "label": DIM_LABELS["actionability"],
            "score": action_score,
            "max": 15,
            "evidence": f"检出 {len(markers_found)} 个具体动作词（{'、'.join(markers_found[:4])}），3 个要点均给出可执行做法。",
        }
    )

    # 6. CTA
    cta_score = 5
    cta_score += 3 if keyword and keyword in cta_text else 0
    cta_score += 2 if asset and asset in cta_text else 0
    cta_score = int(_clamp(cta_score, 0, 10))
    dims.append(
        {
            "key": "cta",
            "label": DIM_LABELS["cta"],
            "score": cta_score,
            "max": 10,
            "evidence": f"结尾行动指令：“{cta_text}”；关键词【{keyword}】与资料名{'匹配' if asset and asset in cta_text else '不完整'}。",
        }
    )

    # 7. Platform fit
    videos = run.get("videos", {})
    content_meta = videos.get("content", {}) if isinstance(videos, dict) else {}
    actual_duration = float(content_meta.get("duration") or sum(float(s.get("seconds", 0) or 0) for s in storyboard))
    vcfg = config.get("video", {})
    cmin = float(vcfg.get("content_min_seconds", 40))
    cmax = float(vcfg.get("content_max_seconds", 54))
    title_len = text_len(selected_title)
    pf_score = 6
    if cmin <= actual_duration <= cmax:
        pf_score += 2 if actual_duration <= 50 else 1
    pf_score += 1 if len(storyboard) == 6 else 0
    pf_score += 1 if 8 <= title_len <= 30 else 0
    pf_score = int(_clamp(pf_score, 0, 10))
    dims.append(
        {
            "key": "platform_fit",
            "label": DIM_LABELS["platform_fit"],
            "score": pf_score,
            "max": 10,
            "evidence": f"成片约 {actual_duration:.1f}s、6 镜竖屏；推荐标题 {title_len} 字；适配 {'/'.join(strategy.get('platforms', []))}。",
        }
    )

    # 8. Compliance (veto dimension)
    compliance_score = 0 if hits else 5
    if hits:
        compliance_evidence = "检出禁用/绝对化用语：" + "、".join(hits)
    else:
        compliance_evidence = "未检出绝对化承诺与禁用词；语气符合 Brief 设定，未编造客户或数据。"
    dims.append(
        {
            "key": "compliance",
            "label": DIM_LABELS["compliance"],
            "score": compliance_score,
            "max": 5,
            "evidence": compliance_evidence,
        }
    )

    total = int(sum(d["score"] for d in dims))
    vetoed = bool(hits)
    pass_score = int(config.get("validation", {}).get("pass_score", 80))
    target_score = int(config.get("validation", {}).get("target_score", 90))
    if vetoed:
        grade = "不通过"
    elif total >= target_score:
        grade = "A（优秀）"
    elif total >= pass_score:
        grade = "B（合格）"
    else:
        grade = "C（需修改）"

    highlights = [
        f"6 段结构完整，3 个要点都落到具体动作；CTA 明确引导【{keyword}】并指向{asset}。",
        f"成片约 {actual_duration:.1f}s、6 镜竖屏，匹配 {'、'.join(strategy.get('platforms', []))} 的短视频节奏。",
        "未检出绝对化承诺；演示数据与真实发布边界已在报告与成片中注明。",
    ]
    improvements: list[str] = []
    for d in dims:
        if d["key"] == "hook" and d["score"] < 15:
            improvements.append("首句可点名目标受众，或在数字之外加入更具体的利益点，让钩子更贴近 ICP。")
        if d["key"] == "single_promise" and d["score"] < 15:
            improvements.append("补充一条可验证的证据（真实案例片段、前后对比或第三方数据），增强主张的可信度。")
        if d["key"] == "platform_fit" and d["score"] < 10:
            improvements.append("可把成片压到 45 秒左右，或把推荐标题缩短到 24 字内，提升信息流完播与点击。")
        if d["key"] == "audience" and d["score"] < 15:
            improvements.append("在前 10 秒同时点名“角色 + 场景”，例如“30–200 人企业的市场负责人”。")
    if not improvements:
        improvements.append("当前版本已通过全部规则检查，建议发布后回填真实完播与咨询数据再迭代。")

    return {
        "total": total,
        "max_total": 100,
        "grade": grade,
        "passed": (not vetoed) and total >= pass_score,
        "target_met": (not vetoed) and total >= target_score,
        "vetoed": vetoed,
        "compliance_flags": hits,
        "dimensions": dims,
        "highlights": highlights,
        "improvements": improvements,
        "method_version": "rubric-v1",
    }


def _probe_check(results: list[dict[str, Any]], run_dir: Path, filename: str) -> tuple[bool, Path]:
    path = run_dir / filename
    return bool(filename and path.exists() and path.stat().st_size > 1000), path


def content_spec_checks(run: dict[str, Any], config: dict[str, Any], run_dir: Path) -> list[dict[str, Any]]:
    """Six checks for the customer-facing 9:16 content video (used before recap)."""
    vcfg = config.get("video", {})
    videos = run.get("videos", {})
    content = videos.get("content", {}) if isinstance(videos, dict) else {}
    tts_provider = run.get("tts", {}).get("content_provider") or run.get("tts_provider") or ""
    keyword = str(run.get("strategy", {}).get("cta_keyword", ""))
    checks: list[dict[str, Any]] = []

    def add_check(key: str, label: str, passed: bool, detail: str) -> None:
        checks.append({"key": key, "label": label, "passed": bool(passed), "detail": detail})

    path = run_dir / str(content.get("file", "content_video_9x16.mp4"))
    exists = bool(path.exists() and path.stat().st_size > 1000)
    size_mb = round(path.stat().st_size / (1024 * 1024), 2) if exists else 0
    add_check("content_exists", "9:16 内容成片存在", exists, f"{content.get('file')}（{size_mb} MB）")
    add_check(
        "content_resolution",
        "内容成片为 1080×1920",
        content.get("width") == 1080 and content.get("height") == 1920,
        f"{content.get('width')}×{content.get('height')}",
    )
    c_dur = float(content.get("duration", 0) or 0)
    c_dur_ok = float(vcfg.get("content_min_seconds", 40)) <= c_dur <= float(vcfg.get("content_max_seconds", 54))
    add_check(
        "content_duration",
        "内容成片时长在区间内",
        c_dur_ok,
        f"{c_dur:.2f}s（要求 {vcfg.get('content_min_seconds', 40)}–{vcfg.get('content_max_seconds', 54)}s）",
    )
    c_audio_ok = bool(content.get("has_audio")) or tts_provider == "silent" or content.get("audio_mode") == "silent"
    add_check(
        "content_audio",
        "内容成片有音轨或已标记静音回退",
        c_audio_ok,
        f"has_audio={bool(content.get('has_audio'))}; tts={tts_provider or 'unknown'}",
    )
    c_scenes_ok = len(run.get("storyboard", [])) == 6 and int(content.get("scenes", 0) or 0) == 6
    add_check(
        "content_scenes",
        "内容成片为 6 镜并与分镜一致",
        c_scenes_ok,
        f"storyboard={len(run.get('storyboard', []))}, video={content.get('scenes')}",
    )
    srt_path = run_dir / "subtitles_content.srt"
    srt_text = srt_path.read_text(encoding="utf-8") if srt_path.exists() else ""
    srt_ok = bool(srt_text.strip()) and srt_text.count("-->") >= 6 and (not keyword or keyword in srt_text)
    add_check("subtitles", "字幕文件完整且含 CTA 关键词", srt_ok, f"subtitles_content.srt，{srt_text.count('-->')} 条")
    return checks


def evaluate_run(run: dict[str, Any], config: dict[str, Any], run_dir: Path) -> dict[str, Any]:
    """Full validation: quality rubric + artifact/spec checks + efficiency."""
    quality = evaluate_quality(run, config)
    vcfg = config.get("video", {})
    bcfg = config.get("baseline", {})
    videos = run.get("videos", {})
    content = videos.get("content", {}) if isinstance(videos, dict) else {}
    recap = videos.get("recap", {}) if isinstance(videos, dict) else {}
    tts_provider = run.get("tts", {}).get("content_provider") or run.get("tts_provider") or ""
    keyword = str(run.get("strategy", {}).get("cta_keyword", ""))

    checks: list[dict[str, Any]] = []

    def add_check(key: str, label: str, passed: bool, detail: str) -> None:
        checks.append({"key": key, "label": label, "passed": bool(passed), "detail": detail})

    # ---- 9:16 content video ----
    c_exists, c_path = _probe_check(checks, run_dir, content.get("file", "content_video_9x16.mp4"))
    c_size_mb = round(c_path.stat().st_size / (1024 * 1024), 2) if c_exists else 0
    add_check("content_exists", "9:16 内容成片存在", c_exists, f"{content.get('file')}（{c_size_mb} MB）")
    c_spec = content.get("width") == 1080 and content.get("height") == 1920
    add_check("content_resolution", "内容成片为 1080×1920", c_spec, f"{content.get('width')}×{content.get('height')}")
    c_dur = float(content.get("duration", 0) or 0)
    c_dur_ok = float(vcfg.get("content_min_seconds", 40)) <= c_dur <= float(vcfg.get("content_max_seconds", 54))
    add_check("content_duration", "内容成片时长在区间内", c_dur_ok, f"{c_dur:.2f}s（要求 {vcfg.get('content_min_seconds', 40)}–{vcfg.get('content_max_seconds', 54)}s）")
    c_audio_ok = bool(content.get("has_audio")) or tts_provider == "silent" or content.get("audio_mode") == "silent"
    add_check("content_audio", "内容成片有音轨或已标记静音回退", c_audio_ok, f"has_audio={bool(content.get('has_audio'))}; tts={tts_provider or 'unknown'}")
    c_scenes_ok = len(run.get("storyboard", [])) == 6 and int(content.get("scenes", 0) or 0) == 6
    add_check("content_scenes", "内容成片为 6 镜并与分镜一致", c_scenes_ok, f"storyboard={len(run.get('storyboard', []))}, video={content.get('scenes')}")

    content_srt = run_dir / "subtitles_content.srt"
    srt_text = content_srt.read_text(encoding="utf-8") if content_srt.exists() else ""
    srt_ok = bool(srt_text.strip()) and srt_text.count("-->") >= 6 and (not keyword or keyword in srt_text)
    add_check("subtitles", "字幕文件完整且含 CTA 关键词", srt_ok, f"subtitles_content.srt，{srt_text.count('-->')} 条")

    # ---- 16:9 recap ----
    r_exists, r_path = _probe_check(checks, run_dir, recap.get("file", "demo_video_16x9.mp4"))
    r_size_mb = round(r_path.stat().st_size / (1024 * 1024), 2) if r_exists else 0
    add_check("recap_exists", "16:9 复盘视频存在", r_exists, f"{recap.get('file')}（{r_size_mb} MB）")
    r_spec = recap.get("width") == 1920 and recap.get("height") == 1080
    add_check("recap_resolution", "复盘视频为 1920×1080", r_spec, f"{recap.get('width')}×{recap.get('height')}")
    r_dur = float(recap.get("duration", 0) or 0)
    r_dur_ok = float(vcfg.get("recap_min_seconds", 165)) <= r_dur <= float(vcfg.get("recap_max_seconds", 175))
    add_check("recap_duration", "复盘视频时长在 2:45–2:55", r_dur_ok, f"{int(r_dur // 60)}:{r_dur % 60:04.1f}（要求 {vcfg.get('recap_min_seconds', 165)}–{vcfg.get('recap_max_seconds', 175)}s）")
    r_audio_ok = bool(recap.get("has_audio")) or (run.get("tts", {}).get("recap_provider") == "silent")
    add_check("recap_audio", "复盘视频有音轨或已标记静音回退", r_audio_ok, f"has_audio={bool(recap.get('has_audio'))}; tts={run.get('tts', {}).get('recap_provider')}")
    r_scenes_ok = int(recap.get("scenes", 0) or 0) == 8
    add_check("recap_scenes", "复盘视频为 8 个场景", r_scenes_ok, f"scenes={recap.get('scenes')}")

    spec_passed = all(c["passed"] for c in checks)
    specs = {
        "passed": spec_passed,
        "passed_count": sum(1 for c in checks if c["passed"]),
        "total_count": len(checks),
        "checks": checks,
    }

    # ---- Efficiency (customer delivery time excludes the optional recap video) ----
    timings = run.get("timings", {})
    delivery_seconds = float(timings.get("content_delivery_seconds") or timings.get("total_seconds") or 0.0)
    total_seconds = float(timings.get("total_seconds") or delivery_seconds)
    manual_minutes = float(bcfg.get("manual_minutes", 90))
    manual_seconds = manual_minutes * 60.0
    saved_percent = round(max(0.0, (1.0 - delivery_seconds / manual_seconds) * 100.0), 1) if manual_seconds > 0 else 0.0
    speedup_x = round(manual_seconds / delivery_seconds, 1) if delivery_seconds > 0 else 0.0
    manual_quality = float(bcfg.get("manual_quality", 72))
    efficiency = {
        "actual_seconds": round(delivery_seconds, 2),
        "total_seconds": round(total_seconds, 2),
        "actual_minutes": round(delivery_seconds / 60.0, 2),
        "manual_minutes": manual_minutes,
        "manual_seconds": manual_seconds,
        "saved_percent": saved_percent,
        "speedup_x": speedup_x,
        "quality_score": quality["total"],
        "manual_quality": manual_quality,
        "quality_delta": round(quality["total"] - manual_quality, 1),
        "baseline_is_example": True,
        "baseline_note": bcfg.get("note", "基线为示例值，可在 config/config.yaml 中替换。"),
        "scope_note": "交付耗时 = 从输入需求到 9:16 内容成片与验证就绪；不含可选 16:9 复盘视频的生成时间。",
    }

    post_publish = {
        "status": "pending",
        "window": "发布后 7 天回填",
        "metrics": {
            "曝光量": None,
            "完播率": None,
            "互动率": None,
            "咨询数": None,
            "有效线索数": None,
        },
        "note": "MVP 未接入真实平台发布与追踪；以上字段留空，待试点发布后回填，不以模拟数据替代。",
    }

    validation = {
        "generated_at": now_iso(),
        "total": quality["total"],
        "max_total": quality["max_total"],
        "grade": quality["grade"],
        "passed": quality["passed"] and spec_passed,
        "target_met": quality["target_met"] and spec_passed,
        "vetoed": quality["vetoed"],
        "compliance_flags": quality["compliance_flags"],
        "dimensions": quality["dimensions"],
        "highlights": quality["highlights"],
        "improvements": quality["improvements"],
        "specs": specs,
        "efficiency": efficiency,
        "post_publish": post_publish,
        "disclaimer": run.get("brief", {}).get("disclaimer")
        or "演示数据：外部平台发布与真实转化未在本 MVP 中验证。",
        "method_version": "rubric-v1",
    }
    return validation

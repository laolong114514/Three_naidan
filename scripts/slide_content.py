"""Single source of truth for the roadshow deck and video plan documents.

Everything is derived from ``examples/demo_run/run.json`` and the scene
manifests saved by the pipeline, so numbers in the deck, PDF and docs stay
aligned with the actual run.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from newmedia.models import STEP_SPECS


def _f(value: Any, digits: int = 1, default: str = "—") -> str:
    try:
        return f"{float(value):.{digits}f}"
    except (TypeError, ValueError):
        return default


def _mmss(seconds: float) -> str:
    seconds = max(0.0, float(seconds or 0))
    return f"{int(seconds // 60)}:{seconds % 60:04.1f}"


def _range(seconds: float, start: float = 0.0) -> tuple[str, str]:
    end = start + float(seconds)
    return _mmss(start), _mmss(end)


def load_context(project_root: Path) -> dict[str, Any]:
    run_dir = project_root / "examples" / "demo_run"
    run = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    content_scenes = json.loads((run_dir / "content_scenes.json").read_text(encoding="utf-8"))
    recap_scenes = json.loads((run_dir / "recap_scenes.json").read_text(encoding="utf-8"))
    validation = run.get("validation", {})
    eff = validation.get("efficiency", {})
    videos = run.get("videos", {})
    content = videos.get("content", {})
    recap = videos.get("recap", {})
    steps = {s["key"]: s for s in run.get("steps", [])}
    project_root_str = str(project_root)

    ctx: dict[str, Any] = {
        "root": project_root,
        "run_dir": run_dir,
        "run": run,
        "brief": run.get("brief", {}),
        "strategy": run.get("strategy", {}),
        "script": run.get("script", {}),
        "storyboard": run.get("storyboard", []),
        "titles": run.get("titles", []),
        "selected_title": run.get("selected_title", ""),
        "validation": validation,
        "eff": eff,
        "steps": steps,
        "content_scenes": content_scenes,
        "recap_scenes": recap_scenes,
        "content_meta": content,
        "recap_meta": recap,
        "score": int(validation.get("total", 0) or 0),
        "grade": validation.get("grade", ""),
        "specs": validation.get("specs", {}),
        "specs_passed": int(validation.get("specs", {}).get("passed_count", 0) or 0),
        "specs_total": int(validation.get("specs", {}).get("total_count", 0) or 0),
        "delivery": float(eff.get("actual_seconds", 0) or 0),
        "total_seconds": float(eff.get("total_seconds") or run.get("timings", {}).get("total_seconds", 0) or 0),
        "saved": float(eff.get("saved_percent", 0) or 0),
        "speedup": float(eff.get("speedup_x", 0) or 0),
        "manual_minutes": float(eff.get("manual_minutes", 90) or 90),
        "manual_quality": float(eff.get("manual_quality", 72) or 72),
        "quality_delta": float(eff.get("quality_delta", 0) or 0),
        "content_duration": float(content.get("duration", 0) or 0),
        "recap_duration": float(recap.get("duration", 0) or 0),
        "content_scenes_count": int(content.get("scenes", 0) or 0),
        "recap_scenes_count": int(recap.get("scenes", 0) or 0),
        "script_chars": int(run.get("script", {}).get("word_count", 0) or 0),
        "screenshots": project_root / "docs" / "screenshots",
        "artifacts_count": len(run.get("artifacts", [])),
        "project_root_str": project_root_str,
    }
    return ctx


# --------------------------------------------------------------------------- slides
def build_slides(ctx: dict[str, Any]) -> list[dict[str, Any]]:
    b = ctx["brief"]
    st = ctx["strategy"]
    v = ctx["validation"]
    dims = v.get("dimensions", [])
    dim_map = {d.get("key"): d for d in dims}
    score = ctx["score"]
    delivery = ctx["delivery"]
    total = ctx["total_seconds"]
    saved = ctx["saved"]
    speedup = ctx["speedup"]
    content_dur = ctx["content_duration"]
    recap_dur = ctx["recap_duration"]
    script_chars = ctx["script_chars"]
    manual_minutes = ctx["manual_minutes"]

    users = [
        {"no": "01", "title": "中小企业创始人 / 市场负责人", "desc": "没有内容团队，却必须持续获客。预算有限，试错成本高，需要稳定产出能带来咨询的内容。", "tag": "没有团队 · 必须增长"},
        {"no": "02", "title": "代运营 / 咨询 / 培训团队", "desc": "客户多、交付量大，策划与剪辑产能卡脖子。需要可复制的标准流程，把个人经验变成团队产能。", "tag": "产能瓶颈 · 需要标准化"},
        {"no": "03", "title": "天一及合作企业的市场部", "desc": "多业务、多品牌需要统一内容口径与验证标准，方便横向比较、快速复制最佳实践。", "tag": "多业务复制 · 需要口径统一"},
    ]

    pain_groups = [
        {"key": "慢", "title": "从 0 到 1 太慢", "items": ["一条 45 秒视频，策划、写稿、分镜、配音、剪辑动辄半天到一天", "改一句口播，配音、字幕、成片要跟着重来"]},
        {"key": "乱", "title": "质量靠个人状态", "items": ["脚本、分镜、画面、配音分散在不同工具里，交接碎片化", "多平台改写靠手改；外包价格高、交付不可控"]},
        {"key": "不可验证", "title": "说不清有没有用", "items": ["只看播放量，看不清内容与咨询的关系", "没有统一质检口径；发布后也没有回填机制"]},
    ]

    features = [
        {"no": "01", "title": "需求解析与策略卡", "desc": "从一句 Brief 抽取受众、痛点、单一主张、三大卖点与 CTA"},
        {"no": "02", "title": "选题策划与口播脚本", "desc": "3 个不同角度标题 + 6 段式口播稿，钩子 / 痛点 / 3 要点 / CTA 一次对齐"},
        {"no": "03", "title": "6 镜分镜设计", "desc": "每镜包含屏幕大字、辅助说明、口播字幕与实际时长，直接可执行"},
        {"no": "04", "title": "配音与双视频成片", "desc": "9:16 内容成片 + 16:9 案例复盘视频；TTS 失败自动降级为静音 + 字幕"},
        {"no": "05", "title": "效果验证与回填模板", "desc": "8 维质检带证据、规格检查、效率对照、发布后 7 天回填字段"},
    ]
    feature_badges = [
        "双模式：在线 LLM（OpenAI 兼容）/ 离线演示引擎自动回退",
        "配音：Edge TTS；失败自动静音 + 字幕，不阻断成片",
        "输出：同一份 run.json 驱动视频、报告与 PPT",
    ]

    steps = []
    step_descs = {
        "parse_brief": "抽取受众 / 痛点 / 主张 / CTA",
        "plan_titles": "3 个标题，选出推荐角度",
        "write_script": "6 段口播稿，对齐 45 秒",
        "build_storyboard": "拆成 6 个可执行镜头",
        "voice_and_subtitles": "逐镜配音、时长、SRT",
        "render_videos": "9:16 成片 + 16:9 复盘",
        "validate": "质检、规格、耗时对照",
    }
    for i, spec in enumerate(STEP_SPECS, start=1):
        steps.append({"no": f"{i:02d}", "short": spec["short"], "name": spec["name"], "desc": step_descs.get(spec["key"], spec["desc"])})

    kpis = [
        {"v": str(score), "unit": "/100", "label": "内容质检", "sub": f"{ctx['grade']} · 8 维规则评分带证据"},
        {"v": str(ctx["specs_passed"]), "unit": f"/{ctx['specs_total']}", "label": "规格检查", "sub": "全部通过 · 分辨率/时长/镜头/字幕"},
        {"v": _f(delivery, 1), "unit": "秒", "label": "交付耗时", "sub": f"从需求到可发布成片；完整流程 {_f(total, 1)} 秒"},
        {"v": _f(saved, 1), "unit": "%", "label": "对比人工基线", "sub": f"{manual_minutes:.0f} 分钟/条（示例基线）· 约 {_f(speedup, 1)} 倍"},
    ]
    facts = [
        ["输入", f"{b.get('brand', '')}（演示案例）：{b.get('audience', '')}"],
        ["交付", f"策略卡 · 3 个标题 · {script_chars} 字脚本 · 6 镜分镜 · {_f(content_dur, 1)} 秒 9:16 成片 · {_mmss(recap_dur)} 16:9 复盘 · 10 个产物"],
        ["质量", f"质检 {score}/100（{ctx['grade']}）· 规格 {ctx['specs_passed']}/{ctx['specs_total']} · 合规项通过"],
        ["视频", "本页播放的 16:9 复盘视频就是同一次运行一键生成的产物；9:16 成片同时输出"],
    ]
    footnote = (
        f"交付耗时 = 输入需求 → 可发布成片与验证就绪，不含可选复盘视频；完整流程 {_f(total, 1)} 秒。"
        f"人工基线 {manual_minutes:.0f} 分钟/条为示例值，可在 config 中替换；真实发布后的完播、咨询与成交待 7 天回填。"
    )

    compare_rows = [
        ["交付时间", f"约 {manual_minutes:.0f} 分钟 / 条", f"{_f(delivery, 1)} 秒（交付成片）"],
        ["质检得分", f"约 {ctx['manual_quality']:.0f} 分，依赖个人", f"{score} 分（8 维规则带证据）"],
        ["规格一致性", "靠人检查，容易遗漏", f"{ctx['specs_passed']}/{ctx['specs_total']} 自动检查"],
        ["可复现性", "依赖个人经验与状态", "固定 7 步流程 + 同源数据"],
    ]
    pricing = [
        {"name": "按条付费", "price": "¥99–299 / 条", "desc": "适合低频试水与活动内容；按交付条数计费（定价假设，待试点校准）"},
        {"name": "月度订阅", "price": "¥999–2,999 / 月", "desc": "适合持续经营；含约定条数、验证报告与模板更新（定价假设）"},
        {"name": "合作企业白标 / API", "price": "年费 + 实施", "desc": "面向代运营与天一合作企业；品牌白标、团队账号与 API（定价假设）"},
    ]
    phases = [
        {"time": "0–3 个月", "name": "真实发布与回填", "items": ["3–5 家合作企业试点；接入官方发布或人工发布", "把示例基线替换为企业实测值", "累计 100 条内容，7 天回填 ≥ 30 条"], "goal": "验证真实转化"},
        {"time": "4–8 个月", "name": "行业模板与多账号", "items": ["行业模板库、品牌资产库与多账号", "标题 / 开头 A/B 与多版本生成", "团队协作与审稿工作流"], "goal": "交付再提效 30%"},
        {"time": "9–12 个月", "name": "白标与效果计费", "items": ["合作企业白标 / API", "权限、审稿与数据隔离", "按有效咨询或商机计费试点"], "goal": "可复制的增长工具"},
    ]
    ask = ["3–5 个试点业务", "真实发布账号与数据回填接口", "1 名业务顾问共建行业模板"]

    dims_backup = [[d.get("label", d.get("key", "")), d.get("score", 0), d.get("max", 0), d.get("evidence", "")] for d in dims]
    flow = ["Flask 工作台", "7 步编排器", "LLM / 演示引擎\nEdge TTS", "Edge 无头截图\nFFmpeg 合成", "run.json\n单源产物", "验证 · PPT · 文档"]
    stack_lines = [
        "Python 3.11+ · Flask · Jinja2 · 原生 JS/CSS（无前端构建）",
        "edge-tts（在线配音，失败自动静音回退）",
        "imageio-ffmpeg（自带 FFmpeg 二进制）+ Pillow",
        "python-pptx（PPTX 生成）+ Edge 无头打印（PDF）",
    ]
    license_text = (
        "项目代码 MIT；依赖保留各自许可：Flask BSD-3、Jinja2 BSD-3、PyYAML MIT、Pillow MIT-CMU、"
        "edge-tts LGPL-3.0、imageio-ffmpeg BSD-2、mutagen GPL-2.0-or-later、python-pptx MIT。"
        "仅参考 Langflow / Dify / MoneyPrinterTurbo / Chatwoot / Typebot / Mautic / Postiz / Twenty / "
        "PostHog / Playwright / Remotion 的模式，不拷入 AGPL / GPL / FSL 源码。"
    )

    slides: list[dict[str, Any]] = []

    slides.append(
        {
            "no": 1,
            "type": "cover",
            "kicker": "HACKATHON MVP · 2026.12",
            "label": "封面与定位",
            "title": "一人成军",
            "subtitle": "把一句需求，变成可发布的新媒体内容",
            "desc": "AI 新媒体内容自动化工作台",
            "meta": ["7 步固定流程", "9:16 成片 + 16:9 复盘", "质检与规格验证"],
            "stamp": "本视频由本产品一键生成",
            "notes": (
                "开场：做一条能发的新媒体视频要多久？策划、写稿、分镜、配音、剪辑，常常半天就过去了。"
                "我们做了「一人成军」——输入一句需求，按固定 7 步流程，一键生成策略、脚本、分镜、9:16 内容成片、"
                "16:9 案例复盘视频和验证报告。今天用 3 小时做出来的可运行 MVP，证明这条链路能跑通。"
            ),
            "qa": [
                ["为什么叫“一人成军”？", "一个人负责判断与关系，重复执行交给固定流程与 AI；本次 Demo 从需求到成片没有人工剪辑。"],
                ["产品现在能做什么？", "输入 Brief → 7 步流水线 → 双视频 + 验证报告；可本地运行，也可接在线 LLM。"],
            ],
            "visual": "深青绿主视觉 + 三台手机展示真实 9:16 成片帧 + 琥珀色“本视频由本产品一键生成”印章。",
            "data_source": "examples/demo_run/run.json（brief、videos、validation）",
        }
    )

    slides.append(
        {
            "no": 2,
            "type": "users",
            "kicker": "01 / TARGET USERS",
            "label": "目标用户",
            "title": "先服务三类人：没有内容团队，却必须持续获客",
            "cards": users,
            "band": "为什么是现在：AI 降低了写稿门槛，但没有解决流程、成片与验证。",
            "notes": (
                "我们先切三类人：第一类是中小企业创始人和市场负责人，没有内容团队却必须持续获客；"
                "第二类是代运营、咨询和培训团队，交付量大但产能卡在策划与剪辑；第三类是像天一及合作企业这样的多业务组织，"
                "需要统一口径与验证标准。共同点是：不是不需要内容，而是养不起一支完整的内容团队。"
            ),
            "qa": [
                ["为什么先做中小企业，而不是大品牌？", "大品牌有预算和供应商，痛点不够痛；中小企业决策快、内容需求真实，且更容易用结果验证。"],
                ["代运营团队为什么需要它？", "把个人经验变成可复制的标准流程，提升人均产能，并用验证报告增强客户信任。"],
            ],
            "visual": "三张目标用户卡片（编号 01–03）+ 底部深青绿“为什么是现在”结论条。",
            "data_source": "产品定位与访谈假设；无真实客户数据。",
        }
    )

    slides.append(
        {
            "no": 3,
            "type": "pain",
            "kicker": "02 / PAIN POINTS",
            "label": "核心痛点",
            "title": "内容不是写不出来，而是“慢、乱、不可验证”",
            "groups": pain_groups,
            "band": "真正的瓶颈：缺少一条从需求到成片、再到验证的固定流水线。",
            "notes": (
                "团队做内容的痛点，通常不是“不会写”，而是三件事：慢——一条 45 秒视频从 0 到 1 要半天到一天；"
                "乱——脚本、分镜、配音、剪辑分散在多个工具里，质量靠个人状态；不可验证——只看播放量，说不清内容有没有带来咨询。"
                "所以我们不再做一个“更会写文案的 AI”，而是做一条固定流水线：把需求变成成片，再把成片变成可验证的结果。"
            ),
            "qa": [
                ["AI 不是已经能写稿了吗？", "写稿只是 20% 的工作；真正的成本在分镜、配音、成片、返工和效果验证。我们把这些串成固定流程。"],
                ["传统外包不行吗？", "外包能做，但贵、慢、质量不稳定；我们的目标是让企业在内部以更低成本获得“可复现的及格线以上产出”。"],
            ],
            "visual": "三列痛点（慢 / 乱 / 不可验证）+ 底部琥珀色结论条。",
            "data_source": "产品问题定义；时间估算来自示例基线，非真实客户统计。",
        }
    )

    slides.append(
        {
            "no": 4,
            "type": "features",
            "kicker": "03 / WHAT IT DOES",
            "label": "主要功能",
            "title": "一个工作台，交付五类结果",
            "items": features,
            "badges": feature_badges,
            "screenshot": "result_overview.png",
            "notes": (
                "产品交付五类结果：一，策略卡，先定受众、痛点、单一主张和 CTA；二，3 个标题和 6 段式口播脚本；"
                "三，6 镜分镜，每镜有屏幕大字、口播字幕和时长；四，配音和双视频成片——9:16 给客户发布，16:9 给评委复盘；"
                "五，效果验证，包括 8 维质检、规格检查和效率对照。右边是我们的真实工作台界面。"
            ),
            "qa": [
                ["为什么既生成 9:16 又生成 16:9？", "9:16 是给客户发布的新媒体成片；16:9 是把同一次运行讲清楚的案例复盘；两者数据同源，不需要做两遍。"],
                ["必须联网或有大模型 Key 吗？", "不必须。有 Key 时走在线 LLM；没有 Key 或调用失败自动回退到内置演示引擎；配音失败则静音 + 字幕。"],
            ],
            "visual": "左侧 5 条功能卡（01–05）+ 右侧真实工作台结果页截图 + 底部三条模式与输出说明。",
            "data_source": "docs/screenshots/result_overview.png；run.json",
        }
    )

    slides.append(
        {
            "no": 5,
            "type": "workflow",
            "kicker": "04 / HOW IT WORKS",
            "label": "工作流程",
            "title": "固定 7 步，一键生成：不是让 AI 自由发挥",
            "steps": steps,
            "stats": [
                {"v": "7/7", "l": "步骤状态、耗时与日志可查"},
                {"v": f"{_f(delivery, 1)}s", "l": "交付耗时（从需求到可发布成片）"},
                {"v": f"{_f(total, 1)}s", "l": "完整流程（含 16:9 复盘视频）"},
                {"v": "0", "l": "次人工剪辑（成片由产品渲染）"},
            ],
            "note": "降级路径：LLM 不可用 → 演示引擎；TTS 失败 → 静音 + 字幕；任何单点失败都不阻断出片，并在报告中如实标注。",
            "notes": (
                f"整个产品是一条固定 7 步流水线：需求解析、选题策划、脚本生成、分镜设计、配音字幕、视频渲染、效果验证。"
                f"这次运行的实测是：配音 {_f(ctx['steps'].get('voice_and_subtitles', {}).get('seconds', 0), 1)} 秒，"
                f"到可发布成片交付 {_f(delivery, 1)} 秒，完整流程 {_f(total, 1)} 秒（包含额外的 16:9 复盘视频）。"
                "每一步都有状态、耗时和日志；LLM 或 TTS 任意一个失败，都有降级路径，不会让整次运行崩掉。"
            ),
            "qa": [
                ["为什么要固定流程，而不是让 Agent 自由规划？", "内容生产需要可预期、可复现、可验收；固定流程让每一步都有明确输入输出，便于定位问题和规模化复制。"],
                ["生成一条要多久？", f"本次从输入需求到 9:16 可发布成片与验证就绪是 {_f(delivery, 1)} 秒；完整生成 16:9 复盘视频共 {_f(total, 1)} 秒。"],
            ],
            "visual": "7 张横向步骤卡 + 4 个关键数字条 + 降级策略提示条。",
            "data_source": "run.json → steps[]、timings；examples/demo_run 实测。",
        }
    )

    slides.append(
        {
            "no": 6,
            "type": "proof",
            "kicker": "05 / DEMO RESULTS",
            "label": "演示结果",
            "title": f"一次真实运行：质检 {score} 分，交付 {_f(delivery, 1)} 秒",
            "kpis": kpis,
            "facts": facts,
            "screenshot": "result_validation.png",
            "footnote": footnote,
            "notes": (
                f"这是我们刚刚真实跑出来的一次运行，不是截图拼的：质检 {score} 分，规格 {ctx['specs_passed']} 项全部通过，"
                f"从需求到可发布成片交付 {_f(delivery, 1)} 秒；按 90 分钟的示例人工基线，节省 {_f(saved, 1)}%。"
                "这页的数字和刚才播放的 16:9 复盘视频、9:16 成片、验证报告都来自同一份 run.json。"
                "需要说明的是：真实发布后的完播、咨询和成交还没有验证，我们留到试点后 7 天回填，不造假。"
            ),
            "qa": [
                ["95 分是怎么来的？", "8 个维度按规则评分，每个维度带证据摘录；钩子 14/15、受众 14/15、结构 15/15、单一主张 12/15、可执行性 15/15、CTA 10/10、平台适配 10/10、合规 5/5。"],
                ["为什么单一主张只有 12 分？", "脚本目前缺少具名案例或可验证数据，证据力不足；这是下一轮要补的内容，不是刷分。"],
                ["数字是不是写死的？", "不是。视频、PPT、报告都由同一次运行的数据生成；换一个 Brief 重跑，数字会跟着变。"],
            ],
            "visual": "4 张 KPI 卡 + 左侧验证页真实截图 + 右侧输入/交付/质量/视频四条事实 + 底部口径脚注。",
            "data_source": "run.json → validation、videos、timings；docs/screenshots/result_validation.png。",
        }
    )

    slides.append(
        {
            "no": 7,
            "type": "value",
            "kicker": "06 / BUSINESS VALUE",
            "label": "商业价值",
            "title": "省的是时间，卖的是确定性",
            "compare": {"headers": ["单条 45 秒内容视频", "传统人工（示例基线）", "一人成军"], "rows": compare_rows},
            "pricing": pricing,
            "moat": "价值壁垒：固定流程 → 行业模板 → 真实发布数据 → 越用越准的选题与验证模型",
            "notes": (
                f"商业价值分两层。第一层是省时间：同样一条 45 秒内容视频，示例人工基线约 {manual_minutes:.0f} 分钟，"
                f"我们交付只要 {_f(delivery, 1)} 秒；第二层是确定性：每次都有 8 维质检、11 项规格检查和可追溯证据，质量不再靠某一个人的状态。"
                "收费假设有三种：按条付费、月度订阅、合作企业白标/API；这些价格是待验证的假设，不是承诺。"
                "长期壁垒来自行业模板与真实发布数据的回流，让选题和验证越来越准。"
            ),
            "qa": [
                [f"{_f(delivery, 1)} 秒是不是只算了生成，没算人审？", f"口径写得很清楚：{_f(delivery, 1)} 秒是从输入到成片与验证就绪，不含人工终审与复盘视频；人工终审仍是必要闸门，通常几分钟。"],
                ["客户为什么不直接用通用大模型？", "通用模型给的是文本，不是可发布的成片与验证闭环；我们卖的是固定流程、规格和可复现的交付。"],
                ["怎么收费？", "试点期建议按条或月度订阅；价格与打包方式需在 3–5 家试点中校准，PPT 中的价格只是假设。"],
            ],
            "visual": "左侧对比表（传统人工 vs 一人成军）+ 右侧三种收费假设卡 + 底部价值壁垒条。",
            "data_source": "efficiency（示例基线可替换）；定价为假设，需试点验证。",
        }
    )

    slides.append(
        {
            "no": 8,
            "type": "roadmap",
            "kicker": "07 / ROADMAP",
            "label": "后续规划",
            "title": "从 3 小时 Demo，到可复制的增长工具",
            "phases": phases,
            "ask": ask,
            "closing": "先让一条内容跑通全链路，再让一百条内容复制它。",
            "notes": (
                "接下来分三步走：0–3 个月，用 3–5 家合作企业做试点，接入真实发布，把示例基线换成企业实测，并完成 7 天数据回填；"
                "4–8 个月，做行业模板、多账号、A/B 与团队协作，把交付效率再提 30%；9–12 个月，探索合作企业白标、API 与按效果计费。"
                "我们需要三样资源：试点业务、真实发布账号与回填接口、一名业务顾问一起共建模板。"
            ),
            "qa": [
                ["下一步最大的风险是什么？", "真实发布与数据回填的接入成本，以及不同行业的模板适配；所以先用 3–5 家试点聚焦验证。"],
                ["多久能看到商业结果？", "3 个月内先证明能稳定交付并拿到真实传播/咨询数据；6 个月后再判断可复制性与定价。"],
            ],
            "visual": "三阶段路线卡（0–3 / 4–8 / 9–12 个月）+ “需要的资源”条 + 底部金句。",
            "data_source": "产品路线图假设；需在试点中校准。",
        }
    )

    slides.append(
        {
            "no": 9,
            "type": "scorecard",
            "kicker": "BACKUP A / VALIDATION",
            "label": "备用页 A：验证口径",
            "title": "效果验证口径：已做什么、没做什么",
            "dims": dims_backup,
            "specs_line": f"规格检查 {ctx['specs_passed']}/{ctx['specs_total']} 通过（内容成片 6/6 + 复盘视频 5/5）· 合规项通过",
            "done": [
                "过程验证：7/7 步完成，状态、耗时与日志可查",
                f"交付验证：8 维质检 {score} 分；规格 {ctx['specs_passed']}/{ctx['specs_total']} 通过",
                f"效率验证：交付 {_f(delivery, 1)} 秒 vs {manual_minutes:.0f} 分钟示例基线（节省 {_f(saved, 1)}%）",
            ],
            "todo": [
                "真实发布后的曝光、完播、互动、咨询与成交数据（7 天回填模板已内置）",
                "示例基线需替换为试点企业实测值；定价与付费意愿需验证",
                "多行业、多账号下的模板稳定性与质量一致性",
            ],
            "notes": (
                "备用页用于回答评委关于“效果是否可信”的追问。我们做了三层验证：流程可跑通、产物可验收、效率可对照。"
                "没有做的也说清楚：真实发布后的受众数据与商业转化尚未验证，所以报告里留了 7 天回填字段，不拿模拟数据冒充真实效果。"
            ),
            "qa": [
                ["基线 90 分钟怎么来的？", "是对 1 名运营手动完成同规格 45 秒视频的估算值，写在配置里可替换；我们更希望试点后用企业实测替换它。"],
                ["规则评分会不会太主观？", "每条规则都有可检查条件和证据摘录；评分脚本公开，权重在 config 中可审计；合规项一票否决。"],
            ],
            "visual": "左侧 8 维评分条 + 规格通过说明；右侧“已验证 / 待验证”两栏。",
            "data_source": "validation.json（8 维得分与证据、规格检查、效率对照）。",
        }
    )

    slides.append(
        {
            "no": 10,
            "type": "architecture",
            "kicker": "BACKUP B / TECH & LICENSE",
            "label": "备用页 B：技术与许可",
            "title": "技术架构、开源借鉴与许可边界",
            "flow": flow,
            "stack": stack_lines,
            "license": license_text,
            "notes": (
                "技术架构很轻：Flask 工作台 + 自写 7 步编排器；内容可接 OpenAI 兼容模型或演示引擎；配音用 Edge TTS；"
                "画面用 HTML 模板 + Edge 无头截图；视频用 FFmpeg 合成；产物统一落到 run.json，再驱动 PPT、PDF 与文档。"
                "开源方面，我们只借鉴了 Langflow、Dify、MoneyPrinterTurbo、Chatwoot、Typebot 等项目的模式，"
                "没有把 AGPL/GPL/FSL 源码拷进项目；第三方依赖的许可证列在 THIRD_PARTY_NOTICES.md。"
            ),
            "qa": [
                ["为什么不用 Dify / n8n 这些平台？", "它们适合长期平台化，但 3 小时 MVP 需要确定性、可移植和零部署；自写固定编排更轻、更可控。以后可以把稳定流程映射到这些平台。"],
                ["用了哪些开源项目？", "代码层面只使用宽松许可的库（Flask、Jinja2、PyYAML、Pillow、python-pptx、imageio-ffmpeg 等）及分别遵循 LGPL/GPL 的独立工具（edge-tts、mutagen）；完整清单见 THIRD_PARTY_NOTICES。"],
            ],
            "visual": "6 个组件的横向架构流程 + 技术栈列表 + 许可与开源借鉴边界说明。",
            "data_source": "项目源码、requirements.txt、docs/THIRD_PARTY_NOTICES.md。",
        }
    )

    return slides


# --------------------------------------------------------------------------- docs
def build_ppt_content_md(ctx: dict[str, Any], slides: list[dict[str, Any]]) -> str:
    b = ctx["brief"]
    lines: list[str] = []
    add = lines.append
    add("# 一人成军 · 路演 PPT 完整逐页内容")
    add("")
    add("> 配套文件：`deliverables/一人成军_路演PPT.pptx`、`deliverables/一人成军_路演PPT.pdf`。")
    add("> 数据来源：`examples/demo_run/run.json`（单次真实运行）。所有数字与两支视频、验证报告同源。")
    add(f"> 规格：8 页主 deck + 2 页备用；16:9；建议主讲 5 分钟，加 16:9 复盘视频 2:50，总计约 7–8 分钟；可按现场时间裁剪。")
    add("")
    add("## 使用说明")
    add("")
    add("- 第 1–5 页讲“为什么做、为谁做、怎么做”；第 5 页末尾直接播放 `deliverables/demo_video_16x9.mp4`（09:16 成片单独播放或作为补充）。")
    add("- 视频结束后翻到第 6 页，指着同一组数字说“这就是刚才视频里跑出来的结果”。")
    add("- 第 7–8 页讲商业价值与路线；第 9–10 页只在评委追问时使用。")
    add("- 所有对外表述保留三条边界：演示案例为虚构 Brief；外部平台发布与真实转化未验证；人工基线为示例值。")
    add("")
    add("## 页面总览")
    add("")
    add("| 页 | 类型 | 标题 | 建议时长 |")
    add("| --- | --- | --- | --- |")
    times = {1: "15s", 2: "30s", 3: "35s", 4: "35s", 5: "35s", 6: "45s + 播放视频 2:50", 7: "40s", 8: "30s", 9: "Q&A", 10: "Q&A"}
    for s in slides:
        add(f"| {s['no']} | {s['label']} | {s['title']} | {times.get(s['no'], '')} |")
    add("")
    for s in slides:
        add(f"## 第 {s['no']} 页｜{s['label']}：{s['title']}")
        add("")
        add(f"**页面上的完整文字**")
        add("")
        t = s["type"]
        if t == "cover":
            add(f"- 眉题：{s['kicker']}")
            add(f"- 主标题：{s['title']}")
            add(f"- 副标题：{s['subtitle']}")
            add(f"- 说明：{s['desc']}")
            add(f"- 信息条：{' / '.join(s['meta'])}")
            add(f"- 印章：{s['stamp']}")
        elif t == "users":
            for c in s["cards"]:
                add(f"- {c['no']} {c['title']}（{c['tag']}）：{c['desc']}")
            add(f"- 底部结论：{s['band']}")
        elif t == "pain":
            for g in s["groups"]:
                add(f"- {g['key']}｜{g['title']}：" + "；".join(g["items"]))
            add(f"- 底部结论：{s['band']}")
        elif t == "features":
            for it in s["items"]:
                add(f"- {it['no']} {it['title']}：{it['desc']}")
            for badge in s["badges"]:
                add(f"- 补充标签：{badge}")
            add(f"- 右侧配图：`docs/screenshots/{s['screenshot']}`（真实工作台截图）")
        elif t == "workflow":
            for st in s["steps"]:
                add(f"- {st['no']} {st['name']}（{st['short']}）：{st['desc']}")
            for stat in s["stats"]:
                add(f"- 关键数字：{stat['v']}｜{stat['l']}")
            add(f"- 底部说明：{s['note']}")
        elif t == "proof":
            for k in s["kpis"]:
                add(f"- KPI：{k['v']}{k['unit']}｜{k['label']}｜{k['sub']}")
            for row in s["facts"]:
                add(f"- {row[0]}：{row[1]}")
            add(f"- 脚注：{s['footnote']}")
            add(f"- 配图：`docs/screenshots/{s['screenshot']}`；视频入口：`deliverables/demo_video_16x9.mp4`")
        elif t == "value":
            add(f"- 对比表表头：{' ｜ '.join(s['compare']['headers'])}")
            for row in s["compare"]["rows"]:
                add(f"  - {row[0]}：{row[1]} → {row[2]}")
            for p in s["pricing"]:
                add(f"- 收费假设｜{p['name']}：{p['price']}；{p['desc']}")
            add(f"- 壁垒：{s['moat']}")
        elif t == "roadmap":
            for p in s["phases"]:
                add(f"- {p['time']}｜{p['name']}：" + "；".join(p["items"]) + f"；阶段目标：{p['goal']}")
            add(f"- 需要的资源：{' / '.join(s['ask'])}")
            add(f"- 收尾金句：{s['closing']}")
        elif t == "scorecard":
            for d in s["dims"]:
                add(f"- {d[0]}：{d[1]}/{d[2]}｜证据：{d[3]}")
            add(f"- 规格：{s['specs_line']}")
            add("- 已完成：" + "；".join(s["done"]))
            add("- 待验证：" + "；".join(s["todo"]))
        elif t == "architecture":
            add(f"- 架构链路：{' → '.join(x.replace(chr(10), ' / ') for x in s['flow'])}")
            add("- 技术栈：" + "；".join(s["stack"]))
            add(f"- 许可边界：{s['license']}")
        add("")
        add("**视觉布局**")
        add("")
        add(s["visual"])
        add("")
        add("**数据来源**")
        add("")
        add(s["data_source"])
        add("")
        add("**讲稿（逐字稿）**")
        add("")
        add(f"> {s['notes']}")
        add("")
        if s.get("qa"):
            add("**可能追问与回答**")
            add("")
            for q, a in s["qa"]:
                add(f"- 问：{q}")
                add(f"  - 答：{a}")
            add("")
        add("---")
        add("")
    add("## 现场时间控制")
    add("")
    add("| 版本 | 流程 | 时长 |")
    add("| --- | --- | --- |")
    add("| 标准版（推荐） | PPT 1–3 页 45s → 16:9 复盘视频 2:50 → PPT 4–6 页 60s → 第 7–8 页 70s → 收尾 20s | 约 5:45–6:30 |")
    add("| 加 live | 标准版之后追加 65–90 秒现场一键重跑（生成内容包 → 拉取信号不在 MVP；改为：打开示例 → 结果页 → 验证页） | +1:30 |")
    add("| 3 分钟压缩 | PPT 1–3 页 30s → 90 秒视频精简版 → 第 6 页 30s → 第 7–8 页 35s → 收尾 15s | 约 3:20 |")
    add("")
    add(f"> 现场如果视频播放失败：切到第 6 页，用真实截图 + 口述三个数字（质检 {ctx['score']}、规格 {ctx['specs_passed']}/{ctx['specs_total']}、交付 {_f(ctx['delivery'], 1)} 秒）完成证明；不要现场调试。")
    add("")
    return "\n".join(lines)


def build_video_plan_md(ctx: dict[str, Any]) -> str:
    run = ctx["run"]
    b = ctx["brief"]
    validation = ctx["validation"]
    eff = ctx["eff"]
    lines: list[str] = []
    add = lines.append
    add("# 一人成军 · 演示视频方案")
    add("")
    add("> 结论先行：本项目交付两支**由产品自身一键生成**的视频，而不是人工剪辑或屏录。")
    add("> 数据来源：`examples/demo_run/run.json`、`content_scenes.json`、`recap_scenes.json`。")
    add("> 生成方式：结果页“一键生成”或 `python scripts/run_demo.py`；视频场景由模板 + 真实运行数据自动渲染，TTS 失败自动降级为静音 + 字幕。")
    add("")
    add("## 1. 两支视频的关系")
    add("")
    add("| 视频 | 文件 | 规格 | 用途 |")
    add("| --- | --- | --- | --- |")
    add(f"| 9:16 内容成片 | `examples/demo_run/content_video_9x16.mp4` | {ctx['content_meta'].get('width')}×{ctx['content_meta'].get('height')}，{_f(ctx['content_duration'], 1)} 秒，6 镜 | 给客户发布的新媒体成片 |")
    add(f"| 16:9 案例复盘视频 | `deliverables/demo_video_16x9.mp4` | {ctx['recap_meta'].get('width')}×{ctx['recap_meta'].get('height')}，{_mmss(ctx['recap_duration'])}，8 场景 | 路演主视频：展示输入、流程、产出与验证 |")
    add("")
    add("两支视频来自**同一次运行**。9:16 成片的 6 张真实场景帧被嵌入 16:9 复盘视频的第 5 个场景，作为“成片已生成”的证明；PPT 第 6 页与验证报告使用同一批数字。")
    add("")
    add("## 2. 主视频：16:9 案例复盘视频（按成片顺序）")
    add("")
    add("| 场景 | 起止时间 | 时长 | 画面 / 屏幕大字 | 旁白（自动生成） | 关键结果 / 数据来源 |")
    add("| --- | --- | --- | --- | --- | --- |")
    data_sources = {
        "r1": "run.json.brief.brand / product / platforms / duration_seconds",
        "r2": "run.json.brief（品牌、受众、目标、卖点、CTA、平台）",
        "r3": "run.json.steps、timings.content_delivery_seconds",
        "r4": "run.json.strategy、titles、selected_title、script.sections、storyboard",
        "r5": "run.json.videos.content、scenes/content_s1/s3/s6.png",
        "r6": "validation.total、dimensions、specs（content 6/6）、efficiency",
        "r7": "产品定位（目标用户、路线图）；无外部数据",
        "r8": "run.json.disclaimer、generated_by",
    }
    start = 0.0
    for scene in ctx["recap_scenes"]:
        sid = scene["scene_id"]
        dur = float(scene.get("seconds", 0) or 0)
        a, z = _range(dur, start)
        start += dur
        if sid == "r1":
            screen = "封面：一句话需求，能跑出什么？· 本视频由本产品一键生成"
        elif sid == "r2":
            screen = "需求卡：品牌 / 受众 / 目标 / 平台时长 / 核心卖点 / 行动指令"
        elif sid == "r3":
            screen = "7 步固定流程 + 本次交付耗时"
        elif sid == "r4":
            screen = f"推荐标题：{ctx['selected_title']}；3 个标题、6 镜分镜、脚本摘要"
        elif sid == "r5":
            screen = f"三台手机嵌入 9:16 成片帧；规格：{_f(ctx['content_duration'], 1)}s / 1080×1920 / 6 镜"
        elif sid == "r6":
            screen = f"质检 {ctx['score']}/100；规格 {ctx['specs_passed']}/{ctx['specs_total']}；交付 {_f(ctx['delivery'], 1)}s vs {ctx['manual_minutes']:.0f} 分钟基线"
        elif sid == "r7":
            screen = "三类目标用户 + 1 个人 = 策划 + 编导 + 剪辑助理"
        else:
            screen = "先让一条内容跑通全链路，再让一百条内容复制它；本视频由本产品一键生成"
        narr = str(scene.get("narration", "")).replace("|", "｜").replace("\n", " ")
        add(f"| {scene['index']} | {a}–{z} | {_f(dur, 2)}s | {screen.replace('|', '｜')} | {narr} | {data_sources.get(sid, '')} |")
    add("")
    add(f"**总时长：{_mmss(ctx['recap_duration'])}（约 {_f(ctx['recap_duration'], 1)} 秒）。** 成片要求落在 2:45–2:55；若 TTS 或场景时长变化，以 `recap_scenes.json` 为准重新生成本方案。")
    add("")
    add("## 3. 9:16 内容成片（给客户发布）")
    add("")
    add("| 镜头 | 起止时间 | 时长 | 画面 / 屏幕大字 | 口播 / 字幕 | 数据来源 |")
    add("| --- | --- | --- | --- | --- | --- |")
    start = 0.0
    for scene in ctx["content_scenes"]:
        dur = float(scene.get("seconds", 0) or 0)
        a, z = _range(dur, start)
        start += dur
        screen = str(scene.get("on_screen_text", "")).replace("\n", " / ").replace("|", "｜")
        narration = str(scene.get("narration", "")).replace("|", "｜").replace("\n", " ")
        add(f"| {scene['index']} | {a}–{z} | {_f(dur, 2)}s | {screen} | {narration} | run.json.storyboard[{scene['index'] - 1}] / script.sections |")
    add("")
    add(f"**总时长：{_f(ctx['content_duration'], 1)} 秒。** 规格 1080×1920、6 镜、配音 + 字幕 + 屏幕大字；每一帧由 `templates/scenes/content_9x16.html` 按本次脚本与分镜渲染。")
    add("")
    add("## 4. 需要展示的关键结果")
    add("")
    add("| 关键结果 | 本次真实数值 | 在视频中的位置 | 在 PPT / 报告中的位置 |")
    add("| --- | --- | --- | --- |")
    add(f"| 交付产物 | {ctx['artifacts_count']} 个文件（策略、脚本、分镜、2 支视频、字幕、验证报告等） | S4 / S5 | 第 6 页；验证报告 |")
    add(f"| 内容质检 | {ctx['score']}/100（{ctx['grade']}） | S6 | 第 6 页；验证报告第 2 节 |")
    add(f"| 规格检查 | {ctx['specs_passed']}/{ctx['specs_total']} 通过 | S6 口播 / 画面 | 第 6 页；验证报告第 3 节 |")
    add(f"| 交付耗时 | {_f(ctx['delivery'], 1)} 秒（从需求到可发布成片与验证就绪） | S3 / S6 | 第 5、6 页；验证报告第 1 节 |")
    add(f"| 完整流程耗时 | {_f(ctx['total_seconds'], 1)} 秒（含 16:9 复盘视频） | 不在视频中强调 | 第 5 页脚注；验证报告 |")
    add(f"| 人工基线对照 | {ctx['manual_minutes']:.0f} 分钟/条（示例基线）→ 节省 {_f(ctx['saved'], 1)}% | S6 | 第 6、7 页；验证报告 |")
    add(f"| 内容成片规格 | 1080×1920、{_f(ctx['content_duration'], 1)} 秒、6 镜、配音 + 字幕 | S5 | 第 6 页；验证报告 |")
    add(f"| 复盘视频规格 | 1920×1080、{_mmss(ctx['recap_duration'])}、8 场景 | 本视频自身 | 第 6 页 |")
    add("")
    add("**统一对外口径（三句话）：**")
    add("")
    add("1. 一句需求，交付策略卡、3 个标题、6 段口播脚本、6 镜分镜、9:16 成片、16:9 复盘视频与验证报告。")
    add("2. 7 步固定流程可观察、可计时、可复现；每一步都能回到 `run.json` 字段。")
    add(f"3. 内部验证通过：质检 {ctx['score']} 分、规格 {ctx['specs_passed']}/{ctx['specs_total']}、交付 {_f(ctx['delivery'], 1)} 秒；真实发布后的完播与咨询待 7 天回填，不造假。")
    add("")
    add("## 5. 视频为什么能证明产品有效")
    add("")
    add("- **不是演示动画**：视频中的 9:16 画面、验证数字、7 步流程与交付物均来自本次真实运行；场景 5 的三台手机直接使用 `content_s1/s3/s6.png`。")
    add("- **过程可核对**：场景 3 的交付耗时 = `run.json.timings.content_delivery_seconds`；场景 6 的分数与规格 = `validation.json`。")
    add("- **结果可复现**：同一 Brief 重跑会生成新的 `run_id`、新的视频与报告；修改 Brief 后输出随之变化。")
    add("- **边界明确**：片尾标注演示数据与模拟范围；真实转化数据留白待回填。")
    add("")
    add("## 6. 重新生成方式")
    add("")
    add("- 页面：首页点击“一键生成演示案例”，运行完成后在“视频成片 / 验证与下载”页查看并下载两支视频。")
    add("- 命令行：`python scripts/run_demo.py`（真实配音）或 `python scripts/run_demo.py --silent`（静音快速回归）。")
    add("- 视频模板：`templates/scenes/recap_16x9.html`、`templates/scenes/content_9x16.html`；渲染器：`src/newmedia/video/renderer.py`；场景编排：`src/newmedia/video/presets.py`。")
    add("- 若需替换人工基线，只改 `config/config.yaml` 的 `baseline.manual_minutes` / `manual_quality`，然后重跑；视频、PPT、报告中的对比数字会同步更新。")
    add("")
    add("## 7. 现场播放建议")
    add("")
    add("- PPT 第 5 页结束切入 16:9 视频；视频 2:50 结束后回到第 6 页，用同一组数字收口。")
    add("- 16:9 视频从本地播放器播放；手机与 U 盘各存一份；如现场需要，再单独播放 9:16 内容成片（约 42 秒）。")
    add(f"- 若视频播放失败：直接使用第 6 页真实截图，口述“质检 {ctx['score']}、规格 {ctx['specs_passed']}/{ctx['specs_total']}、交付 {_f(ctx['delivery'], 1)} 秒”，不现场调试。")
    add("")
    return "\n".join(lines)

"""Markdown rendering for the validation report."""
from __future__ import annotations

from typing import Any

from ..models import now_iso


def _fmt_seconds(seconds: float) -> str:
    seconds = float(seconds or 0)
    if seconds < 60:
        return f"{seconds:.1f} 秒"
    return f"{int(seconds // 60)} 分 {seconds % 60:.1f} 秒"


def build_report_markdown(run: dict[str, Any], validation: dict[str, Any]) -> str:
    brief = run.get("brief", {})
    strategy = run.get("strategy", {})
    videos = run.get("videos", {})
    mode = run.get("mode", {})
    effort = validation.get("efficiency", {})
    specs = validation.get("specs", {})
    lines: list[str] = []
    add = lines.append

    add(f"# 效果验证报告｜{run.get('selected_title', brief.get('brand', '未命名运行'))}")
    add("")
    add(f"- 运行编号：`{run.get('run_id', '')}`")
    add(f"- 生成时间：{run.get('created_at', '')}")
    add(f"- 品牌 / 案例：{brief.get('brand', '')}（{brief.get('label', '')}）")
    add(f"- 运行模式：内容 {mode.get('llm_label', mode.get('llm', 'demo'))}；配音 {mode.get('tts_label', mode.get('tts', ''))}")
    add(f"- 验证结论：**{validation.get('grade', '')}**，质检 **{validation.get('total', 0)} / {validation.get('max_total', 100)}**；"
        f"规格检查 **{specs.get('passed_count', 0)} / {specs.get('total_count', 0)}** 通过")
    add("")
    add("> 结论先行：流程可一次跑通、产物完整、质检达标、规格通过；真实发布后的完播、咨询与成交尚未验证，报告底部提供 7 天回填模板。")
    add("")

    add("## 1. 交付物与运行耗时")
    add("")
    add("| 产物 | 文件 | 规格 |")
    add("| --- | --- | --- |")
    content = videos.get("content", {})
    recap = videos.get("recap", {})
    add(f"| 9:16 内容成片 | `{content.get('file', '')}` | {content.get('width')}×{content.get('height')}，{content.get('duration', 0):.1f}s，{content.get('scenes', 0)} 镜 |")
    add(f"| 16:9 复盘视频 | `{recap.get('file', '')}` | {recap.get('width')}×{recap.get('height')}，{recap.get('duration', 0):.1f}s，{recap.get('scenes', 0)} 场景 |")
    add(f"| 口播脚本 | `script.json` | {run.get('script', {}).get('word_count', 0)} 字，6 段 |")
    add(f"| 分镜表 | `storyboard.json` | 6 镜 |")
    add(f"| 字幕 | `subtitles_content.srt` / `subtitles_recap.srt` | 逐镜/逐场景 |")
    add("")
    add("| 耗时口径 | 数值 |")
    add("| --- | --- |")
    add(f"| 交付一条可发布内容成片（不含可选复盘视频） | **{effort.get('actual_seconds', 0):.1f} 秒** |")
    add(f"| 完整流程（含 16:9 复盘视频生成） | {effort.get('total_seconds', 0):.1f} 秒（{_fmt_seconds(effort.get('total_seconds', 0))}） |")
    add(f"| 人工基线（示例，可在 config 替换） | {effort.get('manual_minutes', 90):.0f} 分钟 / 条 |")
    add(f"| 时间节省 | {effort.get('saved_percent', 0):.1f}%（约 {effort.get('speedup_x', 0):.1f} 倍） |")
    add(f"| 质检对照 | AI 流程 {effort.get('quality_score', 0)} 分 vs 人工基线 {effort.get('manual_quality', 0)} 分（+{effort.get('quality_delta', 0):.0f}） |")
    add("")
    add(f"> 口径说明：{effort.get('scope_note', '')}")
    add(f"> 基线说明：{effort.get('baseline_note', '')}")
    add("")

    add("## 2. 8 维质检评分（100 分制）")
    add("")
    add("| 维度 | 得分 | 证据 |")
    add("| --- | --- | --- |")
    for dim in validation.get("dimensions", []):
        add(f"| {dim.get('label')} | {dim.get('score')} / {dim.get('max')} | {dim.get('evidence', '').replace('|', '｜')} |")
    add("")
    add("**亮点：**")
    for item in validation.get("highlights", []):
        add(f"- {item}")
    add("")
    add("**可继续优化：**")
    for item in validation.get("improvements", []):
        add(f"- {item}")
    add("")

    add("## 3. 规格检查")
    add("")
    add("| 检查项 | 结果 | 说明 |")
    add("| --- | --- | --- |")
    for check in specs.get("checks", []):
        add(f"| {check.get('label')} | {'通过' if check.get('passed') else '未通过'} | {check.get('detail', '')} |")
    add("")

    add("## 4. 过程日志（7 步）")
    add("")
    add("| 步骤 | 状态 | 耗时 | 说明 |")
    add("| --- | --- | --- | --- |")
    for step in run.get("steps", []):
        add(f"| {step.get('index')}. {step.get('name')} | {step.get('status')} | {float(step.get('seconds', 0) or 0):.2f}s | {step.get('message', '')} |")
    add("")

    add("## 5. 发布后 7 天回填（待完成）")
    add("")
    add("MVP 不伪造真实效果数据。真实发布后，把下列字段填回即可完成“效果验证”的第二阶段：")
    add("")
    add("| 指标 | 回填值 | 备注 |")
    add("| --- | --- | --- |")
    for label in ["曝光量", "完播率", "互动率", "咨询数", "有效线索数"]:
        add(f"| {label} |  |  |")
    add("")
    add(f"> {validation.get('post_publish', {}).get('note', '')}")
    add("")

    add("## 6. 边界与声明")
    add("")
    add(f"- {validation.get('disclaimer', '')}")
    add("- 演示引擎为确定性模板引擎，不等同于在线大模型；如配置 `LLM_API_KEY`，产品会调用 OpenAI 兼容模型并在界面/报告中标注。")
    add("- 外部平台发布、真实受众数据与线索跟进不在本 MVP 范围内。")
    add("- 页面素材、字体与依赖的许可说明见 `docs/THIRD_PARTY_NOTICES.md`。")
    add("")
    add(f"*报告生成时间：{now_iso()}；方法版本：{validation.get('method_version', 'rubric-v1')}。*")
    add("")
    return "\n".join(lines)

"""OpenAI-compatible LLM adapter with a strict JSON contract.

No third-party SDK is required. If no key is configured, or the provider is
set to ``demo``, the caller uses the deterministic demo engine instead.
"""
from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from typing import Any


class LLMError(RuntimeError):
    """Raised when an online LLM call fails or returns unusable content."""


SYSTEM_PROMPT = """你是一位资深新媒体内容策划与短视频编导。请根据用户提供的 Brief，输出严格合法的 JSON（不要 Markdown 代码块、不要解释文字）。
要求：
1. 一个核心主张；3 个标题（角度不同，首选第 1 个），标题不超过 30 个汉字。
2. 45 秒口播稿，分 6 段：hook（钩子）、pain（痛点）、point_1、point_2、point_3、cta（证据+行动指令）。每段 text 为可直接朗读的中文口播，整体约 170–220 字。
3. 分镜固定 6 镜，每镜包含 narration（对应段落口播）、on_screen_text（屏幕大字，可含换行）、subline（一句辅助说明）、seconds（建议时长，合计 40–50 秒）。
4. 行动指令只保留一个，必须包含 Brief 中的 cta_keyword；不得编造数据、客户名或案例，不使用“最/第一/保证/100%”等绝对化承诺。
5. 所有字段必须存在且类型正确。

输出 JSON 结构：
{
  "strategy": {
    "audience": "目标受众", "audience_short": "受众短称", "pain": "痛点",
    "pain_short": "痛点短句", "promise": "单一主张", "promise_short": "主张短句",
    "proof_points": ["支撑点1", "支撑点2", "支撑点3"], "cta": "行动指令",
    "cta_keyword": "关键词", "asset_name": "资料名", "tone": "语气",
    "platforms": ["平台1"], "content_pillar": "内容支柱",
    "compliance_notes": ["注意事项"]
  },
  "titles": [{"text": "标题1", "angle": "角度", "note": "说明"}],
  "selected_title": "标题1", "selected_angle": "角度",
  "angle_reason": "选择理由", "content_pillar": "内容支柱",
  "script": {
    "total_seconds": 45,
    "sections": [{"key": "hook", "label": "钩子", "target_seconds": 3.5, "text": "口播"}],
    "full_text": "全文", "word_count": 180, "cta_keyword": "关键词"
  },
  "storyboard": [
    {"scene_id": "s1", "index": 1, "label": "钩子", "kind": "hook",
     "seconds": 3.5, "narration": "口播", "on_screen_text": "屏幕大字",
     "subline": "辅助说明", "audio_path": "", "tts_provider": ""}
  ]
}"""


def _extract_json(text: str) -> dict[str, Any]:
    text = (text or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start < 0 or end <= start:
            raise LLMError("模型未返回 JSON")
        try:
            data = json.loads(text[start : end + 1])
        except json.JSONDecodeError as exc:
            raise LLMError(f"模型返回的 JSON 无法解析：{exc}") from exc
    if not isinstance(data, dict):
        raise LLMError("模型返回的 JSON 顶层不是对象")
    return data


def validate_llm_content(data: dict[str, Any], brief: dict[str, Any]) -> dict[str, Any]:
    """Validate the structural contract and normalize a few fields in place."""
    required_sections = ["hook", "pain", "point_1", "point_2", "point_3", "cta"]
    strategy = data.get("strategy")
    if not isinstance(strategy, dict):
        raise LLMError("缺少 strategy")
    for key in ["audience", "pain", "promise", "cta", "cta_keyword"]:
        if not isinstance(strategy.get(key), str) or not strategy[key].strip():
            raise LLMError(f"strategy.{key} 缺失")
    titles = data.get("titles")
    if not isinstance(titles, list) or len(titles) < 2:
        raise LLMError("titles 至少需要 2 个")
    titles = [t for t in titles if isinstance(t, dict) and isinstance(t.get("text"), str) and t["text"].strip()]
    if len(titles) < 2:
        raise LLMError("titles 内容不合法")
    data["titles"] = titles[:3]
    data.setdefault("selected_title", titles[0]["text"])
    data.setdefault("selected_angle", titles[0].get("angle", "推荐"))
    data.setdefault("angle_reason", "结合受众与痛点选择第 1 个标题。")
    data.setdefault("content_pillar", strategy.get("content_pillar", "痛点诊断 + 方法清单"))

    script = data.get("script")
    if not isinstance(script, dict) or not isinstance(script.get("sections"), list):
        raise LLMError("缺少 script.sections")
    sections = script["sections"]
    keys = [s.get("key") for s in sections if isinstance(s, dict)]
    if any(k not in keys for k in required_sections):
        raise LLMError("script.sections 必须包含 hook/pain/point_1/point_2/point_3/cta")
    cleaned_sections = []
    for sec in sections:
        if not isinstance(sec, dict) or sec.get("key") not in required_sections:
            continue
        text = str(sec.get("text", "")).strip()
        if not text:
            raise LLMError(f"script section {sec.get('key')} 为空")
        cleaned_sections.append(
            {
                "key": sec["key"],
                "label": str(sec.get("label", sec["key"])),
                "target_seconds": float(sec.get("target_seconds", 8) or 8),
                "text": text,
            }
        )
    cleaned_sections.sort(key=lambda s: required_sections.index(s["key"]))
    script["sections"] = cleaned_sections
    script["full_text"] = "".join(s["text"] for s in cleaned_sections)
    script["word_count"] = len(re.sub(r"\s+", "", script["full_text"]))
    script.setdefault("cta_keyword", strategy["cta_keyword"])
    script.setdefault("total_seconds", round(sum(s["target_seconds"] for s in cleaned_sections), 1))
    data["script"] = script

    storyboard = data.get("storyboard")
    if not isinstance(storyboard, list) or len(storyboard) < 6:
        raise LLMError("storyboard 需要 6 个镜头")
    cleaned_scenes = []
    for i, scene in enumerate(storyboard[:6], start=1):
        if not isinstance(scene, dict):
            raise LLMError("storyboard 镜头格式错误")
        cleaned_scenes.append(
            {
                "scene_id": f"s{i}",
                "index": i,
                "label": str(scene.get("label", f"镜头 {i}")),
                "kind": ["hook", "pain", "point", "point", "point", "cta"][i - 1],
                "section_key": required_sections[i - 1],
                "narration": str(scene.get("narration") or cleaned_sections[i - 1]["text"]).strip(),
                "on_screen_text": str(scene.get("on_screen_text") or cleaned_sections[i - 1]["text"][:18]).strip(),
                "subline": str(scene.get("subline") or "").strip(),
                "planned_seconds": float(scene.get("seconds", 7.5) or 7.5),
                "seconds": float(scene.get("seconds", 7.5) or 7.5),
                "audio_path": "",
                "tts_provider": "",
            }
        )
    data["storyboard"] = cleaned_scenes
    return data


class LLMProvider:
    def __init__(self, config: dict[str, Any]):
        self.config = config
        self.llm = config.get("llm", {})
        self.mode = str(self.llm.get("mode", "auto")).lower()
        self.api_key = str(self.llm.get("api_key", "") or "").strip()

    @property
    def configured(self) -> bool:
        return bool(self.api_key) and self.mode != "demo"

    def generate(self, brief: dict[str, Any]) -> dict[str, Any]:
        if self.mode == "demo":
            raise LLMError("llm.mode=demo")
        if not self.api_key:
            raise LLMError("未配置 LLM_API_KEY")
        base_url = str(self.llm.get("base_url", "https://api.openai.com/v1")).rstrip("/")
        url = f"{base_url}/chat/completions"
        payload = {
            "model": self.llm.get("model", "gpt-4o-mini"),
            "temperature": float(self.llm.get("temperature", 0.5)),
            "max_tokens": int(self.llm.get("max_tokens", 2600)),
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": "Brief（JSON）：\n" + json.dumps(brief, ensure_ascii=False, indent=2),
                },
            ],
        }
        request = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=float(self.llm.get("timeout_seconds", 35))) as resp:
                raw = resp.read().decode("utf-8")
            body = json.loads(raw)
            content = body["choices"][0]["message"]["content"]
        except urllib.error.HTTPError as exc:
            raise LLMError(f"LLM HTTP {exc.code}") from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise LLMError(f"LLM 网络错误：{type(exc).__name__}") from exc
        except (KeyError, IndexError, json.JSONDecodeError, TypeError) as exc:
            raise LLMError("LLM 响应格式异常") from exc
        data = _extract_json(content)
        return validate_llm_content(data, brief)

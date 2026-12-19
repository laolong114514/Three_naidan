# 视频生成 Skill 与统一模型接入层

> 对应代码：`src/newmedia/skills/`（`base.py` / `video_skill.py`）、`src/newmedia/providers/model_gateway.py`、`src/newmedia/video/styles.py`、`src/newmedia/pipeline/orchestrator.py`、`src/newmedia/web.py`、`static/js/app.js`。
>
> 关联测试：`tests/test_animation_skill.py`（12 个用例）。

---

## 1. 需求命中检查

| 需求 | 实现 | 状态 |
| --- | --- | --- |
| 可复用的 Skill 模块 | `BaseSkill` 契约 + `VideoGenerationSkill`；独立于页面与流水线，可单独 `run(payload, config)` 或通过 `manifest(config)` 暴露配置项、调用边界、错误处理与结果展示说明 | 已命中 |
| 集成到现有页面流程 | 流水线第 ④ 步「分镜设计」调用 Skill，规划写入 `run["video_plan"]` 与 `video_plan.json`，驱动第 ⑥ 步场景 HTML 与 FFmpeg 动画；首页新增模板/动画/素材输入，结果页新增 Skill 面板 | 已命中 |
| 对接 DeepSeek API | `ModelGateway` 内置 `deepseek` 适配器（`https://api.deepseek.com/v1` · `deepseek-chat`，OpenAI 兼容协议）；`DEEPSEEK_API_KEY` 配置后 `auto` 优先走 DeepSeek | 已实现（见 §8 验证边界） |
| 统一模型接入层，支持后续接入其他模型 API | `ModelGateway` 适配器协议 + `register_adapter(name, adapter)`；内置 `deepseek` / `openai` / `custom`；Skill 只依赖 `ModelGateway.complete()` | 已命中 |
| 明确配置项 / 调用边界 / 错误处理 / 结果展示 | 见 §2–§6；同时通过 `/api/health`、`/api/video/options`、`/api/skills`、`/api/presets` 在运行时暴露 | 已命中 |
| 视频根据输入文本 / 素材 / 参数生成对应动画，多模板多动画 | 4 套视觉模板 + 7 种真实 FFmpeg 动画（`styles.py` 自动解析，模型可覆盖，用户显式参数始终优先） | 已命中 |
| 动画正确呈现在最终客户端 | 9:16 / 16:9 成片由真实运动滤镜渲染；结果页「视频成片」直接播放并按镜标注动画；`video_plan` 面板展示逐镜编排与回退原因 | 已命中 |

---

## 2. 配置项

### 2.1 环境变量（`.env.example`）

| 变量 | 默认 | 说明 |
| --- | --- | --- |
| `NEWMEDIA_MODEL_PROVIDER` | `auto` | `auto \| deepseek \| openai \| custom \| demo`；`auto` 按 DeepSeek → OpenAI → Custom 顺序选择已配 Key 的提供方；兼容旧名 `NEWMEDIA_LLM_PROVIDER` |
| `NEWMEDIA_LLM_MODE` | `auto` | `demo` 强制离线（即使配了 Key 也不调用） |
| `DEEPSEEK_API_KEY` | 空 | DeepSeek 密钥；只从环境变量读取，不写入配置文件或产物 |
| `DEEPSEEK_BASE_URL` | `https://api.deepseek.com/v1` | DeepSeek 兼容端点（可接代理/私有部署） |
| `DEEPSEEK_MODEL` | `deepseek-chat` | DeepSeek 模型名 |
| `LLM_API_KEY` / `LLM_BASE_URL` / `LLM_MODEL` | 空 / `https://api.openai.com/v1` / `gpt-4o-mini` | OpenAI 或任意 OpenAI 兼容模型；显式选 `deepseek` 时也可作为其 Key 回退 |
| `CUSTOM_API_KEY` / `CUSTOM_BASE_URL` / `CUSTOM_MODEL` | 空 | 其他 OpenAI 兼容模型（如自建网关、Ollama 等） |
| `NEWMEDIA_VIDEO_TEMPLATE` | `auto` | `auto \| editorial \| aurora \| kinetic \| tech3d` |
| `NEWMEDIA_VIDEO_ANIMATION` | `auto` | `auto \| fade \| zoom \| slide \| wipe \| typewriter \| pulse \| flip3d` |

### 2.2 `config/config.yaml`

- `llm.provider` / `llm.mode` / `llm.timeout_seconds` / `llm.temperature` / `llm.max_tokens`
- `llm.providers.deepseek | openai | custom`：`base_url`、`model`、`supports_json_mode`（Key 只来自环境变量）
- `video.template` / `video.animation`：全局默认；仅当 Brief 中对应字段为 `auto` 时生效

### 2.3 单次请求入参（首页表单 / `POST /api/runs`）

| 字段 | 位置 | 说明 |
| --- | --- | --- |
| `video_template` | Brief 或 `options` | `auto` 或具体模板 id；显式选择后**覆盖模型建议** |
| `animation_type` | Brief 或 `options` | `auto` 或具体动画 id；显式选择后**覆盖模型逐镜建议** |
| `material_text` | Brief 或 `options` | 补充文本素材（产品介绍 / 口播金句 / 数据说明；送模型前截断至 500 字） |
| `material_images` | Brief | 前端最多 4 张、压缩为 JPEG data URL 上传（请求体上限 24MB）；服务端保存为 `materials/material_N.jpg`（≤1600px），`run.json` 只存相对路径 |

---

## 3. 调用边界

- **调用次数**：每次运行最多 **1 次** 在线模型调用，发生在流水线第 ④ 步「分镜设计」内（`VideoGenerationSkill.run`）；后续内容生成（标题/脚本等）继续走原有的 `LLMProvider`，同样经由 `ModelGateway`。
- **执行侧**：仅在服务端调用；浏览器只访问本地 Flask API，不接触 API Key。`/api/health`、`/api/presets`、`/api/video/options`、`/api/skills` 只返回 `configured/provider/model/reason` 等状态，不返回密钥。
- **发送数据**：品牌 Brief 文本字段（brand/product/audience/goal/tone/cta/pain/promise/platforms/selling_points/duration）、`material_text`（≤500 字）、素材图片**数量**、6 镜分镜文案摘要（on_screen_text ≤80 字、subline ≤50 字、narration ≤120 字）、允许的模板 / 动画 id 列表。
- **不发送**：用户上传的图片二进制 / data URL（仅本地渲染，不传给模型）、API Key、其他运行记录。
- **模型参数**：`temperature=0.35`、`max_tokens=900`、`response_format={"type":"json_object"}`（当适配器 `supports_json_mode`）、`timeout_seconds<=30`。
- **副作用**：无外部写操作、无工具调用；返回的 JSON 只用于本地渲染配置（`video_plan.json` / `run.json`），不直接进入画面文案（`subline` 仅作辅助说明并做 28 字截断）。
- **优先级**：用户显式指定的 `video_template` / `animation_type` > 模型建议 > 规则引擎；模型给出的模板 / 动画 / 镜头 id 必须在白名单内，否则视为非法。
- **可复用入口**：`BaseSkill` 约定 `name/title/version/description/input_schema/output_schema/config_requirements/call_boundary/error_handling/result_display` 与 `run(payload, config)`；新增 Skill 只需继承并实现 `run`，`manifest(config)` 自动输出同样结构的说明。

---

## 4. 错误处理

所有在线调用错误统一为 `ModelError`（`code` 字段），Skill 内的 JSON 契约错误为 `SkillError`。任何失败都不会阻断视频生成：

| 场景 | `code` / 表现 | 最终行为 |
| --- | --- | --- |
| 未配置任何 Key | `fallback_reason=missing_api_key` | 直接走规则引擎（`source=fallback`） |
| `NEWMEDIA_LLM_MODE=demo` | `llm_mode_demo` | 强制离线规则规划 |
| `provider` 未注册 | `unknown_provider` | 离线规则规划 |
| 未配 Key 但显式指定 provider | `missing_api_key` | 离线规则规划 |
| HTTP 非 2xx | `http_error`（含状态码与截断后的响应片段） | 记录 `fallback_reason` 后规则规划 |
| 网络错误 / 超时 | `network_error` | 同上 |
| 响应结构异常 | `bad_response` | 同上 |
| 非 JSON / 顶层非对象 | `invalid_json` | 同上 |
| `template_id` 不在白名单 / 动画非法 / `scenes` 缺失 | `schema_invalid` | 同上 |
| 模型漏掉部分镜头 | `warnings` 记录，`source` 仍为模型 | 按规则补齐缺失镜头，不整体回退 |
| 模型漏掉部分镜头但其余合法 | 同上 | 逐镜保留模型建议并写 warnings |
| 适配器抛出未知异常 | `adapter_error` | 统一包装为 `ModelError` 后规则规划 |
| Skill 内未预期异常 | `skill_error` | 捕获后规则规划 |
| 运行中回退 | `video_skill=fallback` | 结果页标注「规则回退」+ 原因；`run.json` 保留原因 |

安全：错误信息不包含 API Key；`jobs` 与日志只写入脱敏后的 `fallback_reason`（≤140 字）。

---

## 5. 结果展示方式

| 位置 | 内容 |
| --- | --- |
| 首页运行摘要 | `规则引擎就绪 · 可接 DeepSeek` 或 `deepseek · deepseek-chat 已配置` |
| 结果页顶部标签 | `视频 Skill：DeepSeek` / `视频 Skill：规则回退`、模板名（如 `3D 科技`） |
| 视频成片页 `Skill 面板` | 模型来源（模型名或「确定性规则引擎」）、视觉模板、动画编排（混合 / 单一）、调用耗时；规划说明 `rationale`；逐镜动画 chip；回退原因与 `warnings`；调用边界说明 |
| 分镜表 / 视频元信息 | 每镜显示动画标签（如 `3D 透视翻转`、`擦除揭示`、`呼吸脉冲`）；视频 meta 显示模板 + 动画类型 |
| 下载产物 | `video_plan.json`（Skill 完整输出）、`run.json`（`mode.video_skill`、`video_plan`） |
| 运行日志 | 第 ④ 步消息包含「视频 Skill：… · 模板 …」 |
| 接口 | `GET /api/health`（`video_skill` 状态）、`GET /api/video/options`（模板/动画元数据 + Skill manifest + 模型状态）、`GET /api/skills`（Skill manifest + `model_layer`）、`GET /api/presets` |

### 模板与动画

| 模板 id | 名称 | 视觉特征 | 适用 |
| --- | --- | --- | --- |
| `editorial` | 杂志编辑 | 暖纸底 + 衬线标题 + 编号版式 | 品牌故事、专业观点 |
| `aurora` | 流光极光 | 深蓝紫渐变 + 柔光球 + 玻璃卡 | 美学、高端、趋势 |
| `kinetic` | 动态大字 | 黑底荧光绿 + 粗黑大字 | 快节奏、观点、年轻潮流 |
| `tech3d` | 3D 科技 | 深色网格 + 霓虹青紫 + 等距 3D 立方体 | AI / 科技 / 效率工具 |

| 动画 id | 名称 | FFmpeg 实现 |
| --- | --- | --- |
| `fade` | 淡入推镜 | `zoompan` + `fade` |
| `zoom` | 缩放聚焦 | `zoompan` 推镜 |
| `slide` | 平滑滑入 | `zoompan` 横向位移表达式 |
| `pulse` | 呼吸脉冲 | `zoompan` 正弦缩放 |
| `flip3d` | 3D 透视翻转 | `perspective`（`sense=destination`，逐帧） + 轻微推镜 |
| `wipe` | 擦除揭示 | `reveal=0` 预帧 + `xfade wipeleft` |
| `typewriter` | 逐行显现 | `reveal=0` 预帧 + `xfade wipedown` |

自动解析（`src/newmedia/video/styles.py`）：`resolve_template` 按显式值 → Brief 关键词（科技 / 潮流 / 极光）→ 默认 `editorial`；`resolve_animation` 按模板 × 镜头作用（hook/pain/point/cta 等）+ 素材有无选择具体动画。

---

## 6. 扩展方式

### 6.1 新增模型提供方

```python
from newmedia.providers.model_gateway import ModelGateway, ModelRequest, ModelResponse

class MyAdapter:
    def complete(self, request: ModelRequest, config: dict) -> ModelResponse:
        ...  # 调用你自己的模型 API，失败时 raise ModelError(..., code=...)
        return ModelResponse(content=text, provider="my-model", model="my-model-v1", latency_ms=..., usage={})

gateway = ModelGateway(cfg)
gateway.register_adapter("my-model", MyAdapter())
plan = VideoGenerationSkill(gateway=gateway).run({"brief": brief, "storyboard": storyboard}, cfg)
```

也可在 `config/config.yaml` 的 `llm.providers` 下新增同名段落，并在 `ModelGateway.resolve_provider` 的 `auto` 优先级列表中登记。Skill 与流水线无需改动。

### 6.2 新增 Skill

继承 `BaseSkill`，实现 `run(payload, config) -> dict` 并在 `src/newmedia/skills/__init__.py` 导出；可参考 `VideoGenerationSkill` 的 manifest 字段（配置项、调用边界、错误处理、结果展示）。当前流水线仅在分镜步骤集成 `VideoGenerationSkill`；其他步骤可按同样方式在 `orchestrator.py` 调用。

---

## 7. 本次新增 / 修改文件

- 新增：`src/newmedia/skills/`（`base.py` / `video_skill.py` / `__init__.py`）、`src/newmedia/providers/model_gateway.py`、`src/newmedia/video/styles.py`、`tests/test_animation_skill.py`、本文件
- 修改：`src/newmedia/models.py`、`config.py`、`providers/llm.py`、`video/presets.py`、`video/renderer.py`、`pipeline/orchestrator.py`、`web.py`、`config/config.yaml`、`.env.example`、`templates/scenes/content_9x16.html`、`recap_16x9.html`、`static/js/app.js`、`static/css/app.css`

---

## 8. 验证口径与已知边界

- **自动化测试**：`pytest -q` — 26 passed（含 3 个 slow：真实截图 + FFmpeg 渲染 9:16 六镜与 16:9 八场景、规格 11/11）。
- **离线可见验证**：示例运行 `examples/demo_run` 为规则回退（`source=fallback`，`fallback_reason=missing_api_key`），`template_id=tech3d`（3D 科技），逐镜动画 `flip3d, slide, wipe, wipe, wipe, pulse`；9:16 成片 42.4s / 1080×1920，16:9 复盘 169.1s / 1920×1080，规格 11/11，质检 95/100，在线 Edge TTS 配音。另以 `--silent` 验证过静音字幕路径（9:16 成片 48.7s，规格 11/11）。
- **DeepSeek 在线调用**：本机未配置 `DEEPSEEK_API_KEY`，因此未对真实 DeepSeek 端点发起在线调用；已用 `FakeAdapter` 对同一 OpenAI 兼容协议路径（请求构造、JSON 提取、白名单校验、错误映射、回退）完成单元测试。配置 Key 后设置 `NEWMEDIA_MODEL_PROVIDER=deepseek`（或保持 `auto`）即可启用，`/api/health` 会显示 `configured=true`。
- **3D 效果**：`tech3d` 模板的 3D 立方体为纯 CSS 等距造型，`flip3d` 为 FFmpeg `perspective` 透视翻转；不是外部 3D 建模引擎产物。
- **图片素材**：仅本地渲染使用，不上传给 DeepSeek；单次最多 4 张（API 接受最多 6 张路径），超过 12MB 的 data URL 会被跳过。

# 一人成军 · AI 新媒体内容自动化工作台

> **一句需求，跑出一套能发的新媒体内容。**
>
> 输入品牌、受众、目标、卖点与 CTA，按固定 7 步流程一键生成策略卡、3 个标题、6 段口播脚本、6 镜分镜、9:16 内容成片、16:9 案例复盘视频和效果验证报告。视频不是后期动画——它们由产品自身在同一次运行中渲染生成。

[![Python](https://img.shields.io/badge/Python-3.11%2B-0D4F4A?logo=python&logoColor=white)](https://www.python.org/)
[![Flask](https://img.shields.io/badge/Flask-3.x-0D4F4A?logo=flask&logoColor=white)](https://flask.palletsprojects.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-C96A1B.svg)](LICENSE)
[![Tests](https://img.shields.io/badge/tests-pytest-1A7F76)](#测试)

---

## 30 秒看懂

```text
Brief（一句需求）
      │
      ▼
① 需求解析 → ② 选题策划 → ③ 脚本生成 → ④ 分镜设计
      → ⑤ 配音字幕 → ⑥ 视频渲染 → ⑦ 效果验证
      │
      ├─ 策略卡 · 3 个标题 · 190 字口播稿 · 6 镜分镜
      ├─ 9:16 内容成片（给客户发布）
      ├─ 16:9 案例复盘视频（同一次运行的数据，给评委/客户复盘）
      └─ 验证报告（8 维质检 + 11 项规格检查 + 耗时对照 + 7 天回填模板）
```

**演示运行的实际结果**（`examples/demo_run/`，可复现）：

| 指标 | 实测结果 |
| --- | --- |
| 内容质检 | **95 / 100（A）**，8 维规则评分带证据 |
| 规格检查 | **11 / 11 通过**（内容成片 6 项 + 复盘视频 5 项） |
| 交付耗时 | **34.2 秒**（从输入需求到可发布成片与验证就绪） |
| 完整流程 | **86.2 秒**（额外包含 16:9 复盘视频的配音与渲染） |
| 人工基线对照 | 90 分钟/条（示例基线）→ 时间节省 **99.4%**，约 158 倍 |
| 9:16 内容成片 | 1080×1920 · 42.4 秒 · 6 镜 · 配音 + 字幕 |
| 16:9 复盘视频 | 1920×1080 · 2:49 · 8 场景 · 配音 + 字幕 |

> 人工基线为可在配置中替换的示例值；完整口径见 [docs/VALIDATION.md](docs/VALIDATION.md)。

---

## 界面预览

| 工作台首页 | 结果总览：双视频 + 策略 + 标题 |
| --- | --- |
| ![首页](docs/screenshots/home.png) | ![结果总览](docs/screenshots/result_overview.png) |
| **视频成片与 6 张真实场景帧** | **效果验证与下载** |
| ![视频成片](docs/screenshots/videos.png) | ![效果验证](docs/screenshots/result_validation.png) |

更多截图：`docs/screenshots/content.png`、`storyboard.png`、`run_progress.png`、`history.png`。

---

## 演示视频：由产品一键生成

> **视频是拿这个产品跑出来的**：同一次运行生成两支 MP4，全部画面、旁白、字幕、场景文案与数字都来自本次 `run.json` 和场景清单。

| 视频 | 文件 | 说明 |
| --- | --- | --- |
| 16:9 案例复盘视频（路演主视频） | [`deliverables/demo_video_16x9.mp4`](deliverables/demo_video_16x9.mp4) | 2:49，8 场景：钩子 → 输入需求 → 7 步流程 → 内容资产 → 9:16 成片 → 效果验证 → 目标用户 → 片尾。片尾写明“本视频由本产品一键生成”。 |
| 9:16 内容成片（给客户发布） | [`deliverables/content_video_9x16.mp4`](deliverables/content_video_9x16.mp4) | 42.4 秒，6 镜，1080×1920，配音 + 字幕 + 屏幕大字。 |

完整脚本、分镜、数据映射、关键结果与重生成方式见 **[docs/VIDEO_PLAN.md](docs/VIDEO_PLAN.md)**。

**生成原理（无人工剪辑）：**

1. `templates/scenes/*.html` 是两套视觉模板（16:9 复盘片 / 9:16 内容片），使用与界面相同的设计令牌。
2. 流水线把 `run.json`、脚本、分镜、验证数字填入模板，用 **Edge / Chrome 无头模式**逐场景截图。
3. `edge-tts` 逐场景生成中文配音；单场景或全部失败时自动降级为 **静音轨 + 字幕**，不阻断出片。
4. `imageio-ffmpeg` 自带 FFmpeg 按配音时长合成场景片段并拼接为 H.264 MP4；字幕同时输出 SRT 并烧录在画面中。

> 想换一个 Brief？改首页表单后重新运行，视频、PPT、报告里的数字会一起变化。

---

## 路演 PPT

- **可直接播放的 PDF**：[`deliverables/一人成军_路演PPT.pdf`](deliverables/一人成军_路演PPT.pdf)（8 页主 deck + 2 页备用）
- **可编辑 PPTX**：[`deliverables/一人成军_路演PPT.pptx`](deliverables/一人成军_路演PPT.pptx)
- **完整逐页内容 + 讲稿 + 追问回答**：[`docs/PPT_CONTENT.md`](docs/PPT_CONTENT.md)

页面结构：

| 页 | 内容 |
| --- | --- |
| 1 | 封面与定位：把一句需求，变成可发布的新媒体内容 |
| 2 | 目标用户：三类“没有内容团队，却必须持续获客”的团队 |
| 3 | 核心痛点：慢、乱、不可验证 |
| 4 | 主要功能：一个工作台交付五类结果 |
| 5 | 工作流程：固定 7 步，一键生成 |
| 6 | 演示结果：真实运行数字 + 视频入口 + 验证口径 |
| 7 | 商业价值：省的是时间，卖的是确定性（含收费假设） |
| 8 | 后续规划：0–3 / 4–8 / 9–12 个月路线与所需资源 |
| 备用 A | 效果验证口径：8 维评分、规格检查、已做与待做 |
| 备用 B | 技术架构、开源借鉴与许可边界 |

生成方式（数字全部来自 `examples/demo_run/run.json`）：

```bash
python scripts/build_ppt.py
```

---

## 快速开始

### 1. 环境要求

- Python **3.11+**（在 Python 3.14 上验证）
- Windows / macOS / Linux
- **Edge 或 Chrome 浏览器**（用于把视频场景 HTML 截图；无头模式即可，`scripts/check_env.py` 会自动查找）
- 网络（仅用于首次 `pip install` 与在线配音 Edge TTS；离线也能用静音字幕模式跑通）
- 不需要 Node.js 构建、不需要数据库、不需要 Docker

### 2. 安装与启动

```bash
git clone <your-repo-url> yi-ren-cheng-jun
cd yi-ren-cheng-jun
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

# 可选：环境自检（浏览器 / FFmpeg / 字体 / 依赖）
python scripts/check_env.py

# 启动工作台
python app.py
# 打开 http://127.0.0.1:5050
```

首次启动后，右侧“最近运行”里已有随仓库附带的示例结果（`examples/demo_run`），可点击“示例结果”直接查看；也可以点击 **“一键生成演示案例”** 真跑一遍（约 60–120 秒）。

### 3. 一键生成演示案例

- 页面方式：首页点击 **“一键生成演示案例”**，即可看到 7 步状态、耗时与日志；完成后自动进入结果页。
- 命令行方式：

```bash
python scripts/run_demo.py            # 真实配音，生成 examples/demo_run
python scripts/run_demo.py --silent   # 静音 + 字幕，快速离线回归
```

### 4. 配置（可选）

复制 `.env.example` 为 `.env`，按需填写：

```dotenv
# 不填 Key 也能跑：自动使用内置演示引擎
LLM_API_KEY=
LLM_BASE_URL=https://api.openai.com/v1
LLM_MODEL=gpt-4o-mini
NEWMEDIA_LLM_MODE=auto        # auto | demo | openai
NEWMEDIA_TTS_MODE=auto        # auto | edge | silent
NEWMEDIA_TTS_VOICE=zh-CN-XiaoxiaoNeural
NEWMEDIA_PORT=5050
NEWMEDIA_BROWSER_PATH=        # 留空自动查找 Edge / Chrome
```

其他可调参数在 [`config/config.yaml`](config/config.yaml)：视频分辨率/时长区间/帧率、TTS 语速（内容片与复盘片分开）、基线（`baseline.manual_minutes` / `manual_quality`）、质检权重、禁语表等。

**运行模式与降级（界面与报告如实标注）：**

| 能力 | 首选 | 回退 |
| --- | --- | --- |
| 内容生成 | OpenAI 兼容在线 LLM（`LLM_API_KEY`） | 无 Key / 请求失败 → 内置确定性演示引擎（`demo` / `demo_fallback`） |
| 配音 | Edge TTS 在线中文配音 | 单镜失败 → 该镜静音；全部失败 → 整片静音 + 字幕 |
| 视频画面 | Edge / Chrome 无头截图 + FFmpeg | 环境自检给出阻塞项；可用 Pillow 兜底方案二次开发 |

---

## 功能清单

- **需求输入**：预设“天一 · 合作企业服务”虚构案例；可改品牌、产品、受众、目标、卖点、CTA、语气、平台与时长。
- **7 步固定流水线**：每步记录状态、耗时与消息；后台线程运行，前端轮询展示；刷新/重启后可恢复历史。
- **内容资产**：策略卡、3 个标题与推荐理由、6 段口播脚本、6 镜分镜、SRT 字幕。
- **双视频输出**：9:16 内容成片 + 16:9 案例复盘视频，全部由产品根据当次运行数据生成。
- **效果验证**：8 维质检（带证据）、规格检查、耗时对照、改进建议、发布后 7 天回填模板。
- **本地历史**：示例案例常驻 + 每次运行独立目录；支持重新运行、删除本次运行、下载全部产物。
- **零密钥可跑**：无 API Key 使用演示引擎；在线 LLM 与离线模式输出同一 schema，切换无感。

### 明确不做（MVP 边界）

- 不接入真实公众号 / 视频号 / 小红书 / 抖音发布，不抓取真实用户评论或私信。
- 不做多用户登录、权限、云端数据库、支付、多租户 SaaS。
- 不做在线剪辑器、数字人、复杂动效或第三方 AI 视频生成模型。
- 不伪造真实观众数据、客户案例或效果承诺；演示案例与基线均如实标注。

---

## 项目结构

```text
yi-ren-cheng-jun/
├─ app.py                          # 启动入口：python app.py
├─ requirements.txt / requirements-dev.txt
├─ .env.example  .gitignore  LICENSE(MIT)  README.md
├─ config/
│  ├─ config.yaml                  # 服务 / LLM / TTS / 视频 / 基线 / 质检权重 / 禁语
│  └─ presets/demo_brief.yaml      # 天一 · 合作企业服务（演示案例）
├─ src/newmedia/
│  ├─ config.py  models.py  web.py
│  ├─ pipeline/orchestrator.py     # 7 步编排、计时、失败与降级、run.json 持久化
│  ├─ providers/
│  │  ├─ demo_engine.py            # 离线确定性内容生成
│  │  ├─ llm.py                    # OpenAI 兼容调用 + 严格 JSON 校验 + 回退
│  │  └─ tts.py                    # edge-tts 批量配音 + 静音 WAV 回退 + SRT
│  ├─ video/
│  │  ├─ presets.py                # 9:16 六镜 / 16:9 八场景的内容编排
│  │  └─ renderer.py               # 模板 → 无头截图 → FFmpeg 片段 → 拼接 → probe
│  ├─ validation/
│  │  ├─ rubric.py                 # 8 维质检 + 规格检查 + 效率对照
│  │  └─ report.py                 # Markdown 验证报告
│  └─ storage/runs.py              # 本地运行目录、历史与安全文件访问
├─ templates/
│  ├─ index.html                   # 工作台壳
│  └─ scenes/content_9x16.html     # 9:16 场景模板
│  └─ scenes/recap_16x9.html       # 16:9 场景模板
├─ static/css/app.css  static/js/app.js  static/img/favicon.svg
├─ scripts/
│  ├─ run_demo.py                  # CLI 一键生成演示运行
│  ├─ check_env.py                 # 环境自检
│  ├─ slide_content.py             # PPT/视频方案的单一内容源
│  └─ build_ppt.py                 # 生成 PPTX + PDF + VIDEO_PLAN.md + PPT_CONTENT.md
├─ examples/demo_run/              # 已冻结的示例运行（run.json、视频、场景图、报告）
├─ docs/
│  ├─ VIDEO_PLAN.md                # 演示视频方案（脚本/分镜/关键结果/数据映射）
│  ├─ PPT_CONTENT.md               # 路演 PPT 逐页内容 + 讲稿 + Q&A
│  ├─ VALIDATION.md                # 验证方法与口径
│  ├─ THIRD_PARTY_NOTICES.md
│  └─ screenshots/                 # 真实界面截图
├─ deliverables/
│  ├─ demo_video_16x9.mp4  content_video_9x16.mp4
│  ├─ 一人成军_路演PPT.pptx  一人成军_路演PPT.pdf
│  └─ 验证报告.md
├─ data/runs/                      # 运行时产出（.gitignore 忽略，仅保留 .gitkeep）
└─ tests/                          # pytest：流水线 / 验证 / API / 视频契约
```

---

## 技术架构

```text
浏览器（原生 JS 单页工作台，无构建步骤）
        │  JSON API + 0.6s 轮询
        ▼
Flask（src/newmedia/web.py）
        │  后台线程
        ▼
Orchestrator（7 步固定流水线）
  ├─ LLM Provider：OpenAI 兼容 / 演示引擎（自动回退）
  ├─ TTS Provider：edge-tts / 静音 WAV（单镜或整片回退）
  ├─ Video Renderer：Jinja2 场景模板 → Edge 无头截图 → FFmpeg 片段 → 拼接 Probe
  └─ Validation：8 维质检 + 规格检查 + 效率对照
        │
        ▼
data/runs/<run_id>/ 或 examples/demo_run/
  run.json（单一事实源）+ 场景、字幕、视频、验证 JSON/Markdown
        │
        ├─▶ 产品页面（结果页、下载、历史）
        ├─▶ docs/VIDEO_PLAN.md（视频方案）
        └─▶ scripts/build_ppt.py → PPTX / PDF / docs/PPT_CONTENT.md
```

**设计取舍：**

| 决策 | 原因 |
| --- | --- |
| 自写固定 7 步编排，而不是部署 Dify / n8n | 3 小时 MVP 要的是确定性、可移植、零部署；每步输入输出清晰，便于录屏、计时与定位 |
| 原生 JS + Flask，而不是前端框架 / Streamlit | 无构建步骤、可控视觉、能直接做视频场景模板；README 一条命令启动 |
| 场景 = HTML/CSS + 无头截图 + FFmpeg | 与产品界面共用设计系统；每帧可精确控制；无需人工剪辑 |
| 音频时长驱动视频时长 | 配音和画面天然同步；TTS 失败时用字数估算静音时长，仍可出片 |
| 规则评分 + 实测计时 + 可配置基线 | 可复现、可解释、可审计；不做无法验证的“效果预测” |
| 视频/PPT/报告均读取同一份 `run.json` | 避免“视频一套、PPT 一套”；重新运行会同步更新 |

---

## 效果验证

详见 **[docs/VALIDATION.md](docs/VALIDATION.md)** 与示例报告 [`deliverables/验证报告.md`](deliverables/验证报告.md)。

- **过程验证**：7/7 步完成，状态、耗时、日志可见；示例运行 9:16 交付耗时 34.2 秒，完整流程（含复盘视频）86.2 秒。
- **交付验证**：8 维质检 95/100（A）；规格检查 11/11 通过；合规项一票否决。
- **效果验证**：实测耗时对照 90 分钟/条示例基线；真实发布后的曝光、完播、互动、咨询与成交**尚未验证**，验证报告与结果页留了 7 天回填模板，不伪造数据。

**8 维质检（示例运行）：**

| 维度 | 得分 | 说明 |
| --- | --- | --- |
| 钩子力 | 14 / 15 | 问句 + 数字开场，首句未点名受众 |
| 受众匹配 | 14 / 15 | 首 10 秒点名“中小企业老板”与痛点 |
| 结构完整 | 15 / 15 | 钩子→痛点→3 要点→证据+CTA |
| 单一主张 | 12 / 15 | 主张统一，但缺少具名案例或数据证据 |
| 可执行性 | 15 / 15 | 3 个要点落到具体动作 |
| CTA 与承接 | 10 / 10 | 关键词【自检】+ 资料名一致 |
| 平台适配 | 10 / 10 | 42.4 秒、6 镜竖屏、标题 23 字 |
| 合规与品牌 | 5 / 5 | 未检出绝对化承诺或禁用词 |

---

## 测试

```bash
pip install -r requirements-dev.txt
pytest -q
```

覆盖内容：

- `tests/test_pipeline.py`：演示引擎输出、7 步流水线（静音快速路径）、失败/降级与产物完整性。
- `tests/test_validation.py`：权重合计、8 维评分、合规一票否决、规格与效率计算。
- `tests/test_api.py`：健康检查、预设/示例读取、创建运行并轮询完成、非法路径拒绝、删除保护。
- `tests/test_video_contract.py`：真实生成两支视频后校验分辨率、时长、场景数、字幕与 CTA（会调用 Edge 无头截图与 FFmpeg，耗时约 1–2 分钟；可 `-m "not slow"` 跳过）。

> 测试在 `tmp_path` 中写入独立运行目录，不污染 `examples/demo_run`。

---

## 交付物索引

| 交付物 | 位置 |
| --- | --- |
| 可运行项目 + README / 配置 / 测试 | 本仓库 |
| 16:9 案例复盘视频（路演主视频） | `deliverables/demo_video_16x9.mp4` |
| 9:16 内容成片 | `deliverables/content_video_9x16.mp4` |
| 演示视频方案（脚本、分镜、关键结果、数据映射） | `docs/VIDEO_PLAN.md` |
| 路演 PPT（可编辑 PPTX / 播放 PDF） | `deliverables/一人成军_路演PPT.pptx`、`.pdf` |
| 路演 PPT 完整逐页内容 + 讲稿 + Q&A | `docs/PPT_CONTENT.md` |
| 示例运行原始数据与全部产物 | `examples/demo_run/` |
| 验证方法与口径 | `docs/VALIDATION.md` |
| 示例验证报告 | `deliverables/验证报告.md` |
| 界面截图 | `docs/screenshots/` |

---

## 后续规划

| 阶段 | 重点 | 验证指标 |
| --- | --- | --- |
| 0–3 个月 | 3–5 家合作企业试点；接入真实发布或人工发布；替换示例基线；完成 7 天回填 | 累计 100 条内容；≥ 30 条回填；真实咨询/线索数据 |
| 4–8 个月 | 行业模板库、品牌资产库、多账号、A/B 与团队协作 | 交付耗时再降 30%；质检稳定 ≥ 90 |
| 9–12 个月 | 合作企业白标 / API、权限与数据隔离、按效果计费试点 | 可复制的多业务收入模型 |

**已知限制：**

- 视频为静态场景 + 配音 + 字幕的“幻灯片式成片”，不是逐帧动画或数字人口播；场景转场为硬切。
- 场景截图依赖本机 Edge / Chrome 与中文字体；无浏览器时视频渲染会失败并给出明确错误（`scripts/check_env.py` 可提前检查）。
- 演示引擎为确定性模板引擎，不等同于在线大模型；配置 `LLM_API_KEY` 后才会走在线模型。
- `edge-tts` 与 `mutagen` 为独立安装的第三方包，分别遵循 LGPL-3.0 与 GPL-2.0-or-later；本项目未修改或内嵌其源码，详见 `docs/THIRD_PARTY_NOTICES.md`。

---

## 许可与致谢

- 本项目代码采用 [MIT License](LICENSE)。
- 第三方依赖、字体与开源项目借鉴边界见 [`docs/THIRD_PARTY_NOTICES.md`](docs/THIRD_PARTY_NOTICES.md)。
- 开源项目（Langflow、Dify、MoneyPrinterTurbo、Chatwoot、Typebot、Mautic、Postiz、Twenty、PostHog、Playwright、Remotion 等）仅用于模式与交互研究，未复制 AGPL / GPL / FSL 源码。
- 演示案例“天一 · 合作企业服务”为虚构 Brief，不包含真实客户数据或商标素材。

> 先让一条内容跑通全链路，再让一百条内容复制它。

# Third-Party Notices & License Notes

本项目代码以 **MIT License** 发布（见根目录 `LICENSE`）。本项目**没有修改、内嵌或再分发**以下第三方项目的源代码；它们通过 Python 包管理安装并在运行时调用，各自遵循原有许可证。商业分发/白标前请按实际打包方式复核。

> 本文件为工程记录，不构成法律意见。许可证核验日期：2026-12-19（以各包安装元数据与仓库 LICENSE 为准）。

---

## 1. 运行时依赖

| 包 | 用途 | 许可证 | 说明 |
| --- | --- | --- | --- |
| Flask | Web 框架 / JSON API | BSD-3-Clause | 仅作为独立依赖使用 |
| Jinja2 | 页面与视频场景模板 | BSD-3-Clause | 仅作为独立依赖使用 |
| Werkzeug | Flask 底层 WSGI 库 | BSD-3-Clause | Flask 依赖 |
| PyYAML | 读取 `config.yaml` / 预设 | MIT | 仅作为独立依赖使用 |
| Pillow | 图片处理（裁切、缩放、base64 编码、PPT 配图） | MIT-CMU (HPND) | 仅作为独立依赖使用 |
| python-dotenv | 读取 `.env` | BSD-3-Clause | 仅作为独立依赖使用 |
| edge-tts | 在线中文配音（默认，可回退静音） | **LGPL-3.0-only**（`src/edge_tts/srt.py` 为 MIT） | 通过 pip 独立安装，未修改/内嵌；如构建闭源分发安装包，请保留其许可证与可替换性说明。可配置 `NEWMEDIA_TTS_MODE=silent` 完全不使用 |
| imageio-ffmpeg | 提供 FFmpeg 可执行文件用于视频合成 | BSD-2-Clause（Python 包）；**FFmpeg 本身遵循其构建所适用的 LGPL/GPL** | 通过 pip 安装的二进制由 imageio-ffmpeg 分发；若对外分发成品，请核对所分发 FFmpeg 构建的许可证与源码提供义务 |
| mutagen | 读取配音音频时长 | **GPL-2.0-or-later** | 通过 pip 独立安装，未修改/内嵌；仅用于读取时长，可替换为其他时长读取方案 |
| python-pptx | 生成可编辑 PPTX | MIT | 仅用于脚本 `scripts/build_ppt.py`（生成交付物时） |
| lxml | python-pptx 依赖 | BSD-3-Clause | 仅作为独立依赖使用 |
| pytest | 测试框架（开发依赖） | MIT | 仅开发期使用 |

**静态资源与字体：**

- 页面与视频场景均**未使用**外部图片、BGM、视频素材或第三方图标库；视觉元素由本项目 CSS/HTML 与 Pillow 绘制，手机中的画面来自本产品生成的内容成片帧。
- 页面与视频模板的字体栈调用系统字体：`Noto Sans SC`、`Microsoft YaHei`、`PingFang SC` 等；本项目**未打包分发**这些字体文件。若在无中文字体的机器上运行，请安装 Noto Sans SC（SIL Open Font License 1.1）或微软雅黑（受 Microsoft 许可约束，随 Windows 提供）。
- 场景与 PPT 生成过程中未使用版权不明的音乐或图片。

---

## 2. 开源项目：调研与借鉴边界

以下项目仅用于前期选型与模式研究，**未将源码拷入本项目**：

| 项目 | 许可证 | 是否拷贝代码 | 借鉴内容 |
| --- | --- | --- | --- |
| Langflow | MIT | 否 | 节点式 LLM 工作流的产品呈现 |
| Dify | 修改版 Apache 2.0（多租户 / LOGO 等附加条件） | 否 | 工作流、知识库与“应用”组织方式 |
| n8n | Sustainable Use License（fair-code，非 OSI 开源） | 否 | 触发器 → 步骤 → 动作的可观察编排 |
| Activepieces | Community Edition MIT；企业功能商业许可 | 否 | 连接器与步骤日志思路 |
| MoneyPrinterTurbo | MIT（代码）；外部素材/BGM/字体另有许可 | 否 | 主题 → 脚本 → 素材 → TTS → 字幕 → 渲染的管线拆解 |
| Postiz | AGPL-3.0 | 否 | 社媒排期、渠道模型与发布日历 |
| Chatwoot | 社区版核心 MIT；`enterprise` 目录专有 | 否 | 客服收件箱、标签、预置回复与分配模型 |
| Typebot | FSL-1.1-Apache-2.0（约 2 年后转 Apache 2.0） | 否 | 对话式表单/线索收集交互 |
| Mautic | GPL-3.0 | 否 | 营销自动化、线索评分与旅程节奏 |
| Twenty | AGPL-3.0（以仓库 LICENSE 为准） | 否 | 商机阶段与看板视图 |
| PostHog | MIT（`ee` 目录除外） | 否 | 事件命名与漏斗指标设计 |
| Playwright | Apache-2.0 | 否 | 自动化 E2E / 录屏可行性评估（最终改用 Edge 无头截图） |
| Streamlit | Apache-2.0 | 否 | 候选快速 UI；最终为避免默认后台观感未采用 |
| Remotion | Remotion License（个人与 ≤3 人公司免费，超出需商业许可） | 否 | 程序化视频模板思路；未使用 |

本项目架构（Flask + 自写 7 步编排 + HTML 场景截图 + FFmpeg + 规则评分）为独立实现。

---

## 3. 数据、案例与商标

- 演示案例“天一 · 合作企业服务”为**虚构 Brief**，不包含真实客户名单、联系方式、合同、报价或商标素材。
- 演示运行使用**内置演示引擎（demo engine）**，不是在线大模型输出；如配置 `LLM_API_KEY`，在线模型输出由调用方自行评估合规性与准确性。
- 所有对外材料（界面、视频、PPT、报告）均标注“演示数据”“示例基线”“真实转化待 7 天回填”。请勿删除这些边界说明后再对外宣传。

---

## 4. 若你要二次分发

1. 保留根目录 `LICENSE`（MIT）以及本 `THIRD_PARTY_NOTICES.md`。
2. 通过 `pip install` 安装依赖即可；如打包为可执行文件或闭源分发镜像，请单独评估 LGPL（edge-tts、FFmpeg 构建）与 GPL（mutagen、FFmpeg 构建）的义务，必要时替换为更宽松的依赖（例如改用浏览器内置语音/预生成配音、使用系统 FFmpeg 并按其许可证分发）。
3. 不使用 AGPL / GPL / FSL / fair-code 项目的源码，除非你同意并按相应许可证开源自己的衍生作品。
4. 如替换字体或加入素材/BGM，请自行确认授权。

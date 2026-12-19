/* 一人成军 · Workbench frontend (vanilla JS, no build step) */
(function () {
  "use strict";

  const DEMO_RUN_ID = "demo-example";
  const TAB_KEYS = ["overview", "content", "storyboard", "videos", "validation"];
  const TAB_LABELS = { overview: "总览", content: "内容与脚本", storyboard: "分镜表", videos: "视频成片", validation: "验证与下载" };

  const state = {
    health: null,
    presets: [],
    demoPresetId: null,
    runs: [],
    exampleRunId: DEMO_RUN_ID,
    pollTimer: null,
    activeRunId: null,
    currentRun: null,
    currentTab: "overview",
    formBasePreset: null,
    videoOptions: { templates: [], animations: [] },
    skillMeta: null,
    modelStatus: null,
    materialImages: [],
    materialLoading: false,
  };

  const ICONS = {
    check: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="M20 6 9 17l-5-5"/></svg>',
    arrow: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12h14M13 6l6 6-6 6"/></svg>',
    play: '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M8 5.5v13a1 1 0 0 0 1.5.86l11-6.5a1 1 0 0 0 0-1.72l-11-6.5A1 1 0 0 0 8 5.5Z"/></svg>',
    download: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3v12m0 0 4-4m-4 4-4-4M4 19h16"/></svg>',
    refresh: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M20 11a8 8 0 0 0-14.9-3M4 4v4h4M4 13a8 8 0 0 0 14.9 3M20 20v-4h-4"/></svg>',
    spark: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m12 3 1.9 5.6L19.5 10l-5.6 1.4L12 17l-1.9-5.6L4.5 10l5.6-1.4L12 3ZM19 16l.9 2.6L22.5 19.5l-2.6.9L19 23l-.9-2.6-2.6-.9 2.6-.9L19 16Z"/></svg>',
    info: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 7.5v.5"/></svg>',
    film: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="5" width="18" height="14" rx="3"/><path d="M8 5v14M16 5v14M3 10h5M16 10h5M3 14h5M16 14h5"/></svg>',
    trash: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v6M14 11v6"/></svg>',
  };

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

  function escapeHtml(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }
  function nl2br(value) { return escapeHtml(value).replace(/\n/g, "<br>"); }
  function textLines(value) { return String(value == null ? "" : value).replace(/\r/g, "").split("\n").map((s) => s.trim()).filter(Boolean); }
  function fmtNum(value, digits = 1) { const n = Number(value); return Number.isFinite(n) ? n.toFixed(digits) : "—"; }
  function fmtSec(value) {
    const n = Number(value);
    if (!Number.isFinite(n)) return "—";
    if (n >= 60) return `${Math.floor(n / 60)} 分 ${(n % 60).toFixed(1)} 秒`;
    return `${n.toFixed(1)} 秒`;
  }
  function fmtDuration(value) {
    const n = Math.max(0, Number(value) || 0);
    const m = Math.floor(n / 60), s = Math.round(n % 60);
    return `${m}:${String(s).padStart(2, "0")}`;
  }
  function fmtDate(iso) {
    if (!iso) return "";
    return String(iso).replace("T", " ").slice(5, 16);
  }
  function runIsExample(runId) { return runId === DEMO_RUN_ID || runId === state.exampleRunId; }
  function fileUrl(runId, path, opts = {}) {
    const encoded = String(path || "").split("/").filter(Boolean).map(encodeURIComponent).join("/");
    const base = `/files/${encodeURIComponent(runId)}/${encoded}`;
    return opts.download ? `${base}?download=1` : base;
  }
  function statusText(status) {
    return { pending: "待执行", running: "执行中", done: "完成", failed: "失败" }[status] || status;
  }
  function toast(message, isError = false) {
    const el = $("#toast");
    if (!el) return;
    el.textContent = message;
    el.classList.toggle("error", Boolean(isError));
    el.classList.add("show");
    clearTimeout(el._timer);
    el._timer = setTimeout(() => el.classList.remove("show"), 3200);
  }
  async function api(path, options = {}) {
    const response = await fetch(path, { headers: { "Content-Type": "application/json" }, ...options });
    let data = null;
    try { data = await response.json(); } catch (err) { data = null; }
    if (!response.ok) throw new Error((data && data.error) || `请求失败（${response.status}）`);
    return data;
  }
  function setUrl(params) {
    const search = new URLSearchParams();
    Object.keys(params || {}).forEach((key) => { if (params[key] !== null && params[key] !== undefined && params[key] !== "") search.set(key, params[key]); });
    const query = search.toString();
    window.history.replaceState({}, "", query ? `/?${query}` : "/");
  }
  function icon(name) { return ICONS[name] || ""; }
  function getPreset() { return state.presets.find((p) => p.id === state.demoPresetId) || state.presets[0] || {}; }
  function exampleRunSummary() { return state.runs.find((r) => r.is_example) || null; }
  function templateChoicesHtml(selected) {
    const current = selected || "auto";
    const opts = ['<option value="auto">自动匹配（根据文本 / 素材 / 语气）</option>'].concat(
      (state.videoOptions.templates || []).map((t) => `<option value="${escapeHtml(t.id)}" ${t.id === current ? "selected" : ""}>${escapeHtml(t.name)} · ${escapeHtml(t.tagline || "")}</option>`)
    );
    return opts.join("");
  }
  function animationChoicesHtml(selected) {
    const current = selected || "auto";
    const opts = (state.videoOptions.animations || [{ id: "auto", name: "自动匹配" }]).map((a) =>
      `<option value="${escapeHtml(a.id)}" ${a.id === current ? "selected" : ""}>${escapeHtml(a.name)}${a.id === "auto" ? "（按镜头自动选择）" : ""}</option>`
    );
    return opts.join("");
  }
  function materialPreviewHtml() {
    if (state.materialLoading) return '<span class="material-hint">正在读取图片素材…</span>';
    if (!state.materialImages.length) return '<span class="material-hint">可选：上传 1–4 张产品图 / 截图作为视频素材，仅保存在本次运行目录。</span>';
    return state.materialImages.map((src, i) => `<span class="material-thumb"><img src="${src}" alt="素材 ${i + 1}"><button type="button" data-remove-material="${i}" aria-label="移除素材 ${i + 1}">×</button></span>`).join("")
      + `<span class="material-hint">已选 ${state.materialImages.length} 张，将自动插入内容成片镜头。</span>`;
  }
  function modelStatusText() {
    const m = state.modelStatus || (state.health && state.health.model) || {};
    if (m.configured) return `${escapeHtml(m.provider || "模型")} · ${escapeHtml(m.model || "")} 已接入（失败自动回退规则）`;
    const reason = m.reason === "llm_mode_demo" ? "已强制离线模式" : "未配置 API Key";
    return `规则回退（${reason}；设置 DEEPSEEK_API_KEY 后启用 DeepSeek）`;
  }

  /* ------------------------------------------------------------------ init */
  document.addEventListener("DOMContentLoaded", init);

  async function init() {
    bindChrome();
    try {
      const [health, presetsData, runsData] = await Promise.all([api("/api/health"), api("/api/presets"), api("/api/runs")]);
      state.health = health;
      state.presets = presetsData.presets || [];
      state.demoPresetId = presetsData.demo_preset_id || (state.presets[0] && state.presets[0].id);
      state.runs = runsData.runs || [];
      state.exampleRunId = runsData.example_run_id || DEMO_RUN_ID;
      state.videoOptions = presetsData.video_options || state.videoOptions;
      state.skillMeta = presetsData.video_skill || null;
      state.modelStatus = presetsData.model_status || health.model || null;
    } catch (err) {
      state.health = { status: "error" };
      toast(`初始化失败：${err.message}`, true);
    }
    renderModeSummary();
    handleRoute();
  }

  function bindChrome() {
    $$("[data-nav]").forEach((el) => {
      el.addEventListener("click", (event) => {
        event.preventDefault();
        navTo(el.getAttribute("data-nav"));
      });
    });
    const exampleBtn = $("#navExample");
    if (exampleBtn) exampleBtn.addEventListener("click", openExample);
  }

  function renderModeSummary() {
    const el = $("#modeSummary");
    if (!el) return;
    const h = state.health || {};
    if (h.status === "error") { el.textContent = "服务连接失败"; return; }
    const m = state.modelStatus || h.model || {};
    el.textContent = m.configured ? `${m.provider || "模型"} · ${m.model || ""} 已配置` : "规则引擎就绪 · 可接 DeepSeek";
  }

  function openExample() {
    if (state.health && state.health.example_available === false) { toast("示例结果尚未生成，请先运行一次演示案例。"); return; }
    showRun(state.exampleRunId, "overview");
  }

  function navTo(view) {
    stopPolling();
    state.activeRunId = null;
    state.currentRun = null;
    window.scrollTo({ top: 0, behavior: "smooth" });
    if (view === "history") {
      setUrl({ view: "history" });
      renderHistory();
    } else {
      setUrl({});
      renderHome();
    }
  }

  function handleRoute() {
    const params = new URLSearchParams(window.location.search);
    const runId = params.get("run");
    const tab = params.get("tab");
    if (runId) { showRun(runId, TAB_KEYS.includes(tab) ? tab : "overview"); return; }
    if (params.get("view") === "history") { renderHistory(); return; }
    renderHome();
  }

  function updateNav(view) {
    $$(".main-nav .nav-btn").forEach((btn) => {
      btn.classList.toggle("active", btn.getAttribute("data-nav") === view);
    });
  }

  /* ------------------------------------------------------------------ home */
  function renderHome() {
    updateNav("home");
    const preset = getPreset();
    state.formBasePreset = JSON.parse(JSON.stringify(preset || {}));
    const ex = exampleRunSummary();
    const posterUrl = state.health && state.health.example_available !== false ? fileUrl(state.exampleRunId, "content_poster.png") : "";
    const heroScore = ex && ex.score != null ? `${ex.score}/100` : "95/100";
    const heroDelivery = ex && ex.delivery_seconds ? `${Number(ex.delivery_seconds).toFixed(1)} 秒` : "数十秒";
    const recent = state.runs.slice(0, 3);
    const view = $("#view");
    view.innerHTML = `
      <div class="home-view">
        <section class="hero fade-up">
          <div class="hero-copy">
            <span class="eyebrow">AI 新媒体内容自动化工作台 · HACKATHON MVP</span>
            <h1 class="hero-title">一句需求，<br>跑出一套<span class="accent">能发的新媒体内容</span></h1>
            <p class="hero-lead">不是让 AI 多写几篇稿。输入品牌、受众、目标与卖点，产品按固定 7 步流程一键生成策略、脚本、分镜、9:16 内容成片、16:9 复盘视频和效果验证报告。</p>
            <div class="hero-points">
              <span class="point-chip">${icon("check")}7 步固定流程，可观察、可复现</span>
              <span class="point-chip">${icon("check")}9:16 成片 + 16:9 复盘，均由产品生成</span>
              <span class="point-chip">${icon("check")}质检 ≥ 90 分，规格与耗时都有数</span>
            </div>
            <div class="hero-actions">
              <button type="button" class="btn btn-primary" id="heroDemoBtn">${icon("spark")}一键生成演示案例</button>
              <button type="button" class="btn btn-ghost" id="heroExampleBtn">${icon("play")}查看示例结果</button>
            </div>
            <div class="hero-note"><span>1 次点击</span><span>·</span><span>约 60–120 秒</span><span>·</span><span>无 API Key 也可离线跑通</span></div>
          </div>
          <div class="hero-visual">
            <div class="hero-stage">
              <div class="hero-stage-note">AUTO GENERATED · ONE RUN</div>
              <div class="hero-stage-copy">
                <div class="mini-kicker">本视频由产品一键生成</div>
                <h3>一句需求，<br>跑出两支视频</h3>
                <p>9:16 内容成片 + 16:9 案例复盘。所有数字与 PPT、报告同源。</p>
                <div class="hero-stage-list">
                  <span>7 步固定流程</span>
                  <span>质检 ${escapeHtml(heroScore)} · 规格 11/11</span>
                  <span>交付耗时 ${escapeHtml(heroDelivery)}</span>
                </div>
              </div>
              <div class="hero-phone" id="heroPhone">
                ${posterUrl ? `<img src="${posterUrl}" alt="示例 9:16 内容成片封面">` : '<div class="hero-phone-fallback"><span>9:16<br>内容成片</span><small>运行后生成</small></div>'}
              </div>
              <span class="hero-badge">作品实跑 · 非演示动画</span>
            </div>
          </div>
        </section>

        <section class="workspace-grid">
          <div class="panel brief-panel">
            <div class="panel-head">
              <div>
                <div class="kicker">NEW RUN · 输入一句需求</div>
                <h3>把需求写清楚，剩下的交给固定流程</h3>
                <p class="sub">预设已填好「天一 · 合作企业服务」演示案例，可直接开始；也可以改任意字段再生成。</p>
              </div>
              <span class="tag tag-teal">演示数据</span>
            </div>
            <form id="briefForm" class="brief-form" novalidate>
              <div class="form-grid">
                <div class="form-field">
                  <label for="f_brand">品牌 / 主体</label>
                  <input id="f_brand" name="brand" required value="${escapeHtml(preset.brand || "")}" placeholder="例如：天一 · 合作企业服务">
                </div>
                <div class="form-field">
                  <label for="f_product">产品 / 服务</label>
                  <input id="f_product" name="product" value="${escapeHtml(preset.product || "")}" placeholder="例如：企业新媒体获客陪跑">
                </div>
                <div class="form-field">
                  <label for="f_audience">目标受众</label>
                  <input id="f_audience" name="audience" required value="${escapeHtml(preset.audience || "")}" placeholder="越具体越好：规模 + 角色">
                </div>
                <div class="form-field">
                  <label for="f_goal">转化目标 <small>这条内容要让用户做什么</small></label>
                  <input id="f_goal" name="goal" required value="${escapeHtml(preset.goal || "")}" placeholder="例如：领取资料并预约诊断">
                </div>
                <div class="form-field span-2">
                  <label for="f_points">核心卖点 <small>每行一个，建议 3 条</small></label>
                  <textarea id="f_points" name="selling_points" required placeholder="每行一个卖点">${escapeHtml(textLines(preset.selling_points).join("\n"))}</textarea>
                </div>
                <div class="form-field span-2">
                  <label for="f_cta">行动指令 CTA <small>包含关键词与资料名</small></label>
                  <input id="f_cta" name="cta" required value="${escapeHtml(preset.cta || "")}" placeholder="例如：评论区或私信回复【自检】，领取《企业新媒体获客自检表》">
                </div>
                <div class="form-row-3">
                  <div class="form-field">
                    <label for="f_keyword">CTA 关键词</label>
                    <input id="f_keyword" name="cta_keyword" value="${escapeHtml(preset.cta_keyword || "")}" placeholder="自检">
                  </div>
                  <div class="form-field">
                    <label for="f_tone">语气</label>
                    <input id="f_tone" name="tone" value="${escapeHtml(preset.tone || "")}" placeholder="专业、直接、不夸张">
                  </div>
                  <div class="form-field">
                    <label for="f_duration">时长（秒）</label>
                    <input id="f_duration" name="duration_seconds" type="number" min="30" max="60" step="1" value="${escapeHtml(preset.duration_seconds || 45)}">
                  </div>
                </div>
                <div class="form-field">
                  <label for="f_platforms">发布平台 <small>用顿号或逗号分隔</small></label>
                  <input id="f_platforms" name="platforms" value="${escapeHtml((preset.platforms || []).join("、"))}" placeholder="视频号、小红书">
                </div>
                <div class="form-field">
                  <label for="f_template">视频模板 <small>多种视觉风格</small></label>
                  <select id="f_template" name="video_template">${templateChoicesHtml(preset.video_template || "auto")}</select>
                </div>
                <div class="form-field">
                  <label for="f_animation">动画类型 <small>真实逐帧运动</small></label>
                  <select id="f_animation" name="animation_type">${animationChoicesHtml(preset.animation_type || "auto")}</select>
                </div>
                <div class="form-field span-2">
                  <label for="f_material_text">补充文本素材 <small>可选：产品介绍 / 口播金句 / 数据说明，会进入画面与模型规划</small></label>
                  <textarea id="f_material_text" name="material_text" placeholder="例如：我们的客户平均 3 周跑通内容获客闭环，复购率提升 18%（示例素材）">${escapeHtml(preset.material_text || "")}</textarea>
                </div>
                <div class="form-field span-2">
                  <label for="f_material_images">图片素材 <small>可选：最多 4 张，自动插入成片镜头；不发送给外部模型</small></label>
                  <input id="f_material_images" name="material_images" type="file" accept="image/png,image/jpeg,image/webp" multiple>
                  <div class="material-preview" id="materialPreview">${materialPreviewHtml()}</div>
                </div>
                <div class="form-field">
                  <label>固定流程</label>
                  <input value="7 步 · 视频 Skill 规划 · 9:16 成片 + 16:9 复盘" disabled>
                </div>
              </div>
              <div class="form-error" id="formError"></div>
              <div class="form-actions">
                <button type="submit" class="btn btn-dark" id="formSubmitBtn">${icon("spark")}开始一键生成</button>
                <button type="button" class="btn btn-ghost" id="resetPresetBtn">重置为示例</button>
                <span class="form-hint">视频 Skill 通过统一模型层调用 DeepSeek 规划模板与逐镜动画；未配置 Key 或调用失败时自动回退规则，不阻断出片。</span>
              </div>
            </form>
          </div>

          <aside class="side-stack">
            <div class="panel side-panel">
              <div class="kicker">WHAT YOU GET</div>
              <h3 style="margin:2px 0 12px;font-size:18px;font-weight:900;">本次运行将交付</h3>
              <div class="output-list">
                ${[["01", "策略卡", "受众、痛点、单一主张、卖点与 CTA"], ["02", "3 个标题", "痛点直击 / 观点反转 / 方法清单"], ["03", "口播脚本", "6 段结构，约 45 秒"], ["04", "6 镜分镜", "屏幕大字、口播、时长与字幕"], ["05", "9:16 动态成片", "多模板 + 真实动效 + 配音字幕"], ["06", "16:9 复盘视频", "同一次运行的真实数据"], ["07", "效果验证报告", "8 维质检 + 规格 + 耗时对照"]].map((it) => `
                  <div class="output-item"><span class="n">${it[0]}</span><div><strong>${it[1]}</strong><span>${it[2]}</span></div></div>
                `).join("")}
              </div>
            </div>
            <div class="panel side-panel">
              <div class="kicker">RUN MODES</div>
              <h3 style="margin:2px 0 12px;font-size:18px;font-weight:900;">运行方式与边界</h3>
              <div class="mode-list">
                <div class="mode-row"><span class="k">内容生成</span><span class="v ${state.health && state.health.llm_configured ? "" : "amber"}">${state.health && state.health.llm_configured ? "在线 LLM 已配置；失败自动回退" : "演示引擎（离线）；可接在线 LLM"}</span></div>
                <div class="mode-row"><span class="k">视频 Skill</span><span class="v ${state.modelStatus && state.modelStatus.configured ? "" : "amber"}">${modelStatusText()}</span></div>
                <div class="mode-row"><span class="k">视觉模板 / 动画</span><span class="v">${(state.videoOptions.templates || []).length} 种模板 · ${Math.max(0, (state.videoOptions.animations || []).length - 1)} 种动画</span></div>
                <div class="mode-row"><span class="k">配音</span><span class="v">Edge TTS；失败自动静音 + 字幕</span></div>
                <div class="mode-row"><span class="k">外部平台</span><span class="v amber">未接入；发布与互动为演示范围</span></div>
                <div class="mode-row"><span class="k">真实转化</span><span class="v">待发布后 7 天回填，不造假</span></div>
              </div>
              <div class="side-note">视频 Skill 仅服务端调用模型（每运行 1 次）；用户显式选定的模板/动画优先；图片素材只在本地渲染，不上传给模型。演示案例为虚构 Brief。</div>
            </div>
          </aside>
        </section>

        <section class="recent-section">
          <div class="section-head">
            <div>
              <h2>最近运行</h2>
              <p>示例案例常驻；每次生成都会保存在本地运行目录，可随时回来对比。</p>
            </div>
            <button type="button" class="btn btn-ghost btn-sm" id="viewAllRunsBtn">查看全部运行</button>
          </div>
          <div class="runs-grid" id="recentRuns">
            ${recent.length ? recent.map(runCardHtml).join("") : '<div class="panel empty" style="grid-column:1/-1;">还没有运行记录。点击上方“一键生成演示案例”开始。</div>'}
          </div>
        </section>
      </div>
    `;

    bindHomeEvents();
  }

  function runCardHtml(run) {
    const isExample = run.is_example;
    const poster = run.poster ? fileUrl(run.run_id, run.poster) : "";
    const title = run.title || "未命名运行";
    return `
      <button type="button" class="run-card fade-up" data-open-run="${escapeHtml(run.run_id)}">
        <span class="run-thumb">${poster ? `<img src="${poster}" alt="">` : '<span class="fallback">一</span>'}</span>
        <span class="run-card-body">
          <h3>${escapeHtml(title)}</h3>
          <span class="brandline">${escapeHtml(run.brand || "")}${run.created_at ? " · " + escapeHtml(fmtDate(run.created_at)) : ""}</span>
          <span class="run-card-tags">
            ${isExample ? '<span class="tag tag-amber">示例案例</span>' : '<span class="tag tag-muted">本次运行</span>'}
            <span class="tag tag-teal">${escapeHtml(run.llm_label || "演示引擎")}</span>
          </span>
          <span class="run-card-foot">
            <span>${run.delivery_seconds ? "交付 " + Number(run.delivery_seconds).toFixed(1) + " 秒" : "查看结果"}</span>
            <span class="score-badge">${run.score != null ? `${run.score}<small>/100</small>` : "—"}</span>
          </span>
        </span>
      </button>
    `;
  }

  function updateMaterialPreview() {
    const holder = $("#materialPreview");
    if (!holder) return;
    holder.innerHTML = materialPreviewHtml();
    $$("[data-remove-material]", holder).forEach((btn) => {
      btn.addEventListener("click", () => {
        const idx = Number(btn.getAttribute("data-remove-material"));
        state.materialImages.splice(idx, 1);
        updateMaterialPreview();
      });
    });
  }

  function readFileAsDataUrl(file) {
    return new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(String(reader.result || ""));
      reader.onerror = () => reject(new Error("读取图片失败"));
      reader.readAsDataURL(file);
    });
  }

  async function compressImageFile(file) {
    const dataUrl = await readFileAsDataUrl(file);
    return await new Promise((resolve) => {
      const img = new Image();
      img.onload = () => {
        try {
          const maxSide = 1280;
          let width = img.naturalWidth || img.width;
          let height = img.naturalHeight || img.height;
          if (width > maxSide || height > maxSide) {
            const ratio = Math.min(maxSide / width, maxSide / height);
            width = Math.max(1, Math.round(width * ratio));
            height = Math.max(1, Math.round(height * ratio));
          }
          const canvas = document.createElement("canvas");
          canvas.width = width; canvas.height = height;
          canvas.getContext("2d").drawImage(img, 0, 0, width, height);
          resolve(canvas.toDataURL("image/jpeg", 0.84));
        } catch (err) { resolve(dataUrl); }
      };
      img.onerror = () => resolve(dataUrl);
      img.src = dataUrl;
    });
  }

  async function handleMaterialFiles(files) {
    const picked = Array.from(files || []).filter((f) => /^image\//i.test(f.type || "")).slice(0, 4);
    if (!picked.length) return;
    state.materialLoading = true;
    updateMaterialPreview();
    try {
      state.materialImages = await Promise.all(picked.map(compressImageFile));
    } catch (err) {
      toast(`图片素材读取失败：${err.message}`, true);
    }
    state.materialLoading = false;
    updateMaterialPreview();
    const input = $("#f_material_images");
    if (input) input.value = "";
  }

  function bindHomeEvents() {
    const demoBtn = $("#heroDemoBtn");
    if (demoBtn) demoBtn.addEventListener("click", startDemoRun);
    const exampleBtn = $("#heroExampleBtn");
    if (exampleBtn) exampleBtn.addEventListener("click", openExample);
    const form = $("#briefForm");
    if (form) form.addEventListener("submit", handleFormSubmit);
    const resetBtn = $("#resetPresetBtn");
    if (resetBtn) resetBtn.addEventListener("click", () => {
      state.formBasePreset = JSON.parse(JSON.stringify(getPreset() || {}));
      state.materialImages = [];
      state.materialLoading = false;
      renderHome();
    });
    const materialInput = $("#f_material_images");
    if (materialInput) materialInput.addEventListener("change", (event) => handleMaterialFiles(event.target.files));
    updateMaterialPreview();
    const viewAll = $("#viewAllRunsBtn");
    if (viewAll) viewAll.addEventListener("click", () => navTo("history"));
    bindRunOpeners($("#view"));
    const heroPhone = $("#heroPhone img");
    if (heroPhone) heroPhone.addEventListener("error", () => { $("#heroPhone").innerHTML = '<div class="hero-phone-fallback"><span>9:16<br>内容成片</span><small>示例封面加载失败</small></div>'; });
  }

  function bindRunOpeners(root) {
    $$("[data-open-run]", root || document).forEach((el) => {
      el.addEventListener("click", (event) => {
        if (event.target.closest("[data-delete-run]")) return;
        showRun(el.getAttribute("data-open-run"), "overview");
      });
    });
  }

  function showFormError(message) {
    const el = $("#formError");
    if (!el) { toast(message, true); return; }
    el.textContent = message;
    el.classList.add("show");
  }

  function collectBrief() {
    const base = state.formBasePreset || {};
    const baseAudience = base.audience || "";
    const cta = ($("#f_cta").value || "").trim();
    const keywordInput = ($("#f_keyword").value || "").trim();
    const matchKeyword = cta.match(/【([^】]+)】/);
    const keyword = keywordInput || (matchKeyword ? matchKeyword[1] : base.cta_keyword || "");
    const matchAsset = cta.match(/《([^》]+)》/);
    const audience = ($("#f_audience").value || "").trim();
    const brief = {
      ...base,
      brand: ($("#f_brand").value || "").trim(),
      product: ($("#f_product").value || "").trim(),
      audience,
      goal: ($("#f_goal").value || "").trim(),
      selling_points: textLines($("#f_points").value),
      cta,
      cta_keyword: keyword,
      tone: ($("#f_tone").value || "").trim(),
      platforms: textLines(($("#f_platforms").value || "").replace(/[，,]/g, "\n")).flatMap((s) => s.split(/[、\s]+/)).filter(Boolean),
      duration_seconds: Number($("#f_duration").value) || 45,
    };
    if (audience !== baseAudience) { brief.audience_short = ""; }
    if (matchAsset) { brief.asset_name = `《${matchAsset[1]}》`; } else if (base.cta && cta !== base.cta) { brief.asset_name = ""; }
    if (cta !== base.cta) { brief.action_line = `回复【${keyword}】领取资料`; }
    brief.video_template = ($("#f_template") && $("#f_template").value) || "auto";
    brief.animation_type = ($("#f_animation") && $("#f_animation").value) || "auto";
    brief.material_text = (($("#f_material_text") && $("#f_material_text").value) || "").trim();
    brief.material_images = state.materialImages.slice(0, 4);
    return brief;
  }

  async function startDemoRun() {
    const btn = $("#heroDemoBtn");
    if (btn) { btn.disabled = true; btn.innerHTML = '<span class="spinner"></span>正在启动…'; }
    try {
      const data = await api("/api/runs", { method: "POST", body: JSON.stringify({ preset_id: state.demoPresetId, options: { generate_recap: true } }) });
      showRun(data.run_id, "overview");
    } catch (err) {
      toast(err.message, true);
      if (btn) { btn.disabled = false; btn.innerHTML = `${icon("spark")}一键生成演示案例`; }
    }
  }

  async function handleFormSubmit(event) {
    event.preventDefault();
    const errorEl = $("#formError");
    if (errorEl) errorEl.classList.remove("show");
    const brief = collectBrief();
    const btn = $("#formSubmitBtn");
    if (btn) { btn.disabled = true; btn.innerHTML = '<span class="spinner"></span>正在启动…'; }
    try {
      const data = await api("/api/runs", { method: "POST", body: JSON.stringify({ brief, options: { generate_recap: true } }) });
      showRun(data.run_id, "overview");
    } catch (err) {
      showFormError(err.message);
      if (btn) { btn.disabled = false; btn.innerHTML = `${icon("spark")}开始一键生成`; }
    }
  }

  /* ------------------------------------------------------------------ run polling */
  function stopPolling() {
    if (state.pollTimer) { clearTimeout(state.pollTimer); state.pollTimer = null; }
  }

  function showRun(runId, tab) {
    stopPolling();
    state.activeRunId = runId;
    state.currentRun = null;
    state.currentTab = TAB_KEYS.includes(tab) ? tab : "overview";
    setUrl({ run: runId, tab: state.currentTab === "overview" ? null : state.currentTab });
    updateNav("");
    window.scrollTo({ top: 0, behavior: "smooth" });
    const view = $("#view");
    view.innerHTML = `<div class="run-view"><div class="panel panel-pad" style="text-align:center;padding:56px 24px;"><span class="spinner" style="width:28px;height:28px;border-width:3px;"></span><h2 style="margin:16px 0 6px;font-size:22px;font-weight:900;color:var(--teal);">正在打开运行记录</h2><p class="muted" style="margin:0;">正在读取 ${escapeHtml(runId)}…</p></div></div>`;
    pollRun(runId, 0);
  }

  async function pollRun(runId, attempt) {
    if (state.activeRunId !== runId) return;
    try {
      const run = await api(`/api/runs/${encodeURIComponent(runId)}`);
      if (state.activeRunId !== runId) return;
      state.currentRun = run;
      if (run.status === "done") { renderResult(run, state.currentTab); return; }
      if (run.status === "failed") { renderFailed(run); return; }
      renderRunning(run);
      state.pollTimer = setTimeout(() => pollRun(runId, 0), 850);
    } catch (err) {
      if (attempt < 8) {
        state.pollTimer = setTimeout(() => pollRun(runId, attempt + 1), 650);
      } else {
        renderRunError(runId, err.message);
      }
    }
  }

  function runTopBar(run, rightHtml = "") {
    return `
      <div class="run-top">
        <button type="button" class="back-link" id="runBackBtn">← 返回新建任务</button>
        <div class="flex items-center gap-8 flex-wrap">${rightHtml}</div>
      </div>
    `;
  }

  function bindBack() {
    const btn = $("#runBackBtn");
    if (btn) btn.addEventListener("click", () => navTo("home"));
  }

  function renderRunning(run) {
    const steps = run.steps || [];
    const done = steps.filter((s) => s.status === "done").length;
    const running = steps.find((s) => s.status === "running");
    const percent = Math.min(100, Math.round(((done + (running ? 0.45 : 0)) / Math.max(1, steps.length || 7)) * 100));
    const brief = run.brief || {};
    const title = run.selected_title || `${brief.brand || "新任务"} · 正在生成`;
    const logs = steps.filter((s) => s.message && s.status !== "pending");
    const view = $("#view");
    view.innerHTML = `
      <div class="run-view">
        ${runTopBar(run, `<span class="tag tag-amber">生成中</span><span class="tag tag-muted">运行 ${escapeHtml(run.run_id || "")}</span>`)}
        <div class="panel run-head-card">
          <div style="min-width:0;flex:1 1 420px;">
            <div class="kicker">RUNNING · 固定 7 步流程</div>
            <h1>${escapeHtml(title)}</h1>
            <div class="run-id">${escapeHtml(brief.brand || "")}${brief.product ? " · " + escapeHtml(brief.product) : ""} · 运行编号 ${escapeHtml(run.run_id || "")}</div>
          </div>
          <div class="run-progress-box">
            <div class="run-progress-label"><span>${running ? escapeHtml(running.name) : "准备中"}</span><span>${percent}%</span></div>
            <div class="progress-track"><div class="progress-fill amber" style="width:${percent}%;"></div></div>
            <div class="run-progress-label" style="margin-top:7px;"><span>已完成 ${done} / ${steps.length || 7} 步</span><span>${run.mode && run.mode.llm_label ? escapeHtml(run.mode.llm_label) : ""}</span></div>
          </div>
        </div>
        <div class="run-grid">
          <div class="panel steps-panel">
            <div class="panel-head"><div><h3>7 步固定流程</h3><p class="sub">每一步都会记录状态、耗时与结果；视频渲染与配音耗时最长。</p></div><span class="tag tag-teal">可观察 · 可复现</span></div>
            <div class="steps-list">
              ${steps.map(stepRowHtml).join("")}
            </div>
          </div>
          <aside class="side-log">
            <div class="panel brief-mini">
              <div class="kicker">BRIEF · 本次输入</div>
              <dl style="margin-top:10px;">
                <div class="row"><dt>品牌</dt><dd>${escapeHtml(brief.brand || "")}</dd></div>
                <div class="row"><dt>目标受众</dt><dd>${escapeHtml(brief.audience || "")}</dd></div>
                <div class="row"><dt>转化目标</dt><dd>${escapeHtml(brief.goal || "")}</dd></div>
                <div class="row"><dt>CTA</dt><dd>${escapeHtml(brief.cta || "")}</dd></div>
              </dl>
            </div>
            <div class="panel log-panel">
              <div class="kicker">LIVE LOG</div>
              <h3 style="margin:2px 0 12px;font-size:17px;font-weight:900;">运行日志</h3>
              <div class="log-list">
                ${logs.length ? logs.map((s) => `<div class="log-item ${s.status === "running" ? "" : "muted"}">${escapeHtml(s.name)}：${escapeHtml(s.message || statusText(s.status))}</div>`).join("") : '<div class="log-item muted">等待第一步开始…</div>'}
              </div>
            </div>
          </aside>
        </div>
      </div>
    `;
    bindBack();
  }

  function stepRowHtml(step) {
    const status = step.status || "pending";
    const glyph = status === "done" ? icon("check") : status === "failed" ? "×" : status === "running" ? '<span class="spinner"></span>' : "";
    return `
      <div class="step-row ${status}">
        <span class="step-idx">${status === "done" ? "✓" : String(step.index || "").padStart(2, "0")}</span>
        <div class="step-main">
          <div class="step-name">${escapeHtml(step.name || "")} ${status === "running" ? '<span class="tag tag-amber">执行中</span>' : ""}</div>
          <div class="step-desc">${escapeHtml(step.desc || "")}</div>
          ${step.message ? `<div class="step-msg">${escapeHtml(step.message)}</div>` : ""}
        </div>
        <div class="step-time">${status === "running" ? "…" : status === "pending" ? "待执行" : `${Number(step.seconds || 0).toFixed(2)}s`}${glyph && status !== "running" ? "" : ""}</div>
      </div>
    `;
  }

  function renderFailed(run) {
    const steps = run.steps || [];
    const brief = run.brief || {};
    $("#view").innerHTML = `
      <div class="run-view">
        ${runTopBar(run, '<span class="tag tag-red">运行失败</span>')}
        <div class="panel panel-pad run-failed">
          <div class="kicker">RUN FAILED</div>
          <h3>这次运行在第 ${escapeHtml((steps.find((s) => s.status === "failed") || {}).index || "?")} 步失败了</h3>
          <p class="muted" style="margin:0;">${escapeHtml(brief.brand || "")} · ${escapeHtml(run.run_id || "")}</p>
          <div class="error-detail">${escapeHtml(run.error || "未知错误")}</div>
          <div class="flex gap-8 flex-wrap">
            <button type="button" class="btn btn-dark" id="failedRetryBtn">${icon("refresh")}重新运行这次需求</button>
            <button type="button" class="btn btn-ghost" id="failedHomeBtn">返回新建任务</button>
          </div>
        </div>
        <div class="panel steps-panel mt-20">
          <div class="panel-head"><div><h3>步骤状态</h3><p class="sub">失败步骤已保留日志，便于定位；其余步骤不会继续执行。</p></div></div>
          <div class="steps-list">${steps.map(stepRowHtml).join("")}</div>
        </div>
      </div>
    `;
    bindBack();
    const retry = $("#failedRetryBtn"); if (retry) retry.addEventListener("click", () => rerunRun(run.run_id));
    const home = $("#failedHomeBtn"); if (home) home.addEventListener("click", () => navTo("home"));
  }

  function renderRunError(runId, message) {
    $("#view").innerHTML = `
      <div class="run-view">
        ${runTopBar({ run_id: runId })}
        <div class="panel panel-pad run-failed">
          <div class="kicker">LOAD FAILED</div>
          <h3>没能读取这次运行</h3>
          <div class="error-detail">${escapeHtml(message)}</div>
          <div class="flex gap-8 flex-wrap">
            <button type="button" class="btn btn-dark" id="runReloadBtn">${icon("refresh")}重试</button>
            <button type="button" class="btn btn-ghost" id="runHomeBtn">返回新建任务</button>
          </div>
        </div>
      </div>
    `;
    bindBack();
    const reload = $("#runReloadBtn"); if (reload) reload.addEventListener("click", () => showRun(runId, "overview"));
    const home = $("#runHomeBtn"); if (home) home.addEventListener("click", () => navTo("home"));
  }

  async function rerunRun(runId) {
    try {
      toast("正在用同一份需求重新运行…");
      const data = await api(`/api/runs/${encodeURIComponent(runId)}/rerun`, { method: "POST" });
      showRun(data.run_id, "overview");
    } catch (err) {
      toast(`重新运行失败：${err.message}`, true);
    }
  }

  /* ------------------------------------------------------------------ result */
  function videoPlanOf(run) { return (run && run.video_plan) || {}; }
  function planSceneMap(run) {
    const map = {};
    (videoPlanOf(run).scenes || []).forEach((s) => { map[s.scene_id] = s; });
    return map;
  }
  function planBadgeHtml(run) {
    const plan = videoPlanOf(run);
    if (!plan || !Object.keys(plan).length) return "";
    if (plan.used_model) {
      return `<span class="tag tag-teal">视频 Skill：${escapeHtml(plan.provider || "模型")} · ${escapeHtml(plan.model || "")}</span>`;
    }
    return `<span class="tag tag-amber">视频 Skill：规则回退</span>`;
  }
  function skillPanelHtml(run) {
    const plan = videoPlanOf(run);
    if (!plan || !Object.keys(plan).length) return "";
    const scenes = plan.scenes || [];
    const used = Boolean(plan.used_model);
    const sourceText = used
      ? `${escapeHtml(plan.provider || "")} · ${escapeHtml(plan.model || "")}`
      : "确定性规则引擎（DeepSeek 未命中时自动回退）";
    const fallback = plan.fallback_reason
      ? `<div class="notice-strip amber mt-12">${icon("info")}<span><b>回退原因：</b>${escapeHtml(plan.fallback_reason)}</span></div>`
      : "";
    const warnings = (plan.warnings || []).length
      ? `<div class="notice-strip mt-12">${icon("info")}<span><b>调整提示：</b>${escapeHtml((plan.warnings || []).join("；"))}</span></div>`
      : "";
    return `
      <div class="panel panel-pad skill-panel">
        <div class="panel-head">
          <div>
            <div class="kicker">REUSABLE SKILL · VIDEO GENERATION</div>
            <h3>视频 Skill 规划：模板、逐镜动画与画面提示</h3>
            <p class="sub">由统一模型接入层在分镜阶段调用一次；用户显式选择的模板/动画优先，失败自动回退且不阻断出片。</p>
          </div>
          <span class="tag ${used ? "tag-teal" : "tag-amber"}">${used ? "模型命中" : "规则回退"}</span>
        </div>
        <div class="skill-meta-grid">
          <div class="skill-meta"><span>模型来源</span><b>${sourceText}</b></div>
          <div class="skill-meta"><span>视觉模板</span><b>${escapeHtml(plan.template_label || "杂志编辑")}</b></div>
          <div class="skill-meta"><span>动画编排</span><b>${escapeHtml(plan.animation_type === "mixed" ? "逐镜混合" : (scenes[0] && scenes[0].animation_label) || plan.animation_type || "自动")}</b></div>
          <div class="skill-meta"><span>调用耗时</span><b>${plan.used_model ? escapeHtml(fmtNum(plan.latency_ms, 0)) + " ms" : "0 ms"}</b></div>
        </div>
        ${plan.rationale ? `<div class="notice-strip teal mt-12">${icon("info")}<span><b>规划说明：</b>${escapeHtml(plan.rationale)}</span></div>` : ""}
        <div class="skill-scenes">
          ${scenes.map((s) => `<span class="skill-scene-chip"><b>${escapeHtml(s.scene_id)}</b> ${escapeHtml(s.animation_label || s.animation || "")}${s.subline ? ` · ${escapeHtml(s.subline)}` : ""}</span>`).join("")}
        </div>
        ${fallback}${warnings}
        <div class="small muted" style="margin-top:10px;">调用边界：每个运行最多 1 次服务端模型调用，浏览器不接触 Key；仅发送文本与镜头摘要，不上传图片素材二进制；结果只用于本地视频渲染配置。</div>
      </div>
    `;
  }

  function renderResult(run, tab) {
    stopPolling();
    state.activeRunId = run.run_id;
    state.currentRun = run;
    state.currentTab = TAB_KEYS.includes(tab) ? tab : "overview";
    updateNav("");
    const id = run.run_id;
    const brief = run.brief || {};
    const val = run.validation || {};
    const eff = val.efficiency || {};
    const specs = val.specs || {};
    const mode = run.mode || {};
    const isExample = runIsExample(id);
    const artifacts = run.artifacts || [];

    $("#view").innerHTML = `
      <div class="result-view">
        <div class="result-topline">
          <button type="button" class="back-link" id="resultHomeBtn">← 新建任务</button>
          <div class="flex items-center gap-8 flex-wrap">
            <span class="tag ${isExample ? "tag-amber" : "tag-teal"}">${isExample ? "示例案例" : "本次运行"}</span>
            ${planBadgeHtml(run)}
            ${(run.video_plan && run.video_plan.template_label) ? `<span class="tag tag-muted">${escapeHtml(run.video_plan.template_label)}模板</span>` : ""}
            <span class="tag tag-muted">${escapeHtml(mode.llm_label || "演示引擎")}</span>
            <span class="tag tag-muted">${escapeHtml(mode.tts_label || "未生成配音")}</span>
            <span class="tag tag-muted">演示数据</span>
          </div>
        </div>

        <div class="result-header">
          <div class="result-header-main">
            <div class="kicker">RUN RESULT · 一次真实运行</div>
            <h1 class="result-title">${escapeHtml(run.selected_title || "未命名运行")}</h1>
            <div class="result-sub">${escapeHtml(brief.brand || "")} · ${escapeHtml(brief.product || "")} · 运行于 ${escapeHtml(fmtDate(run.created_at))} · 编号 <span style="font-family:var(--serif);">${escapeHtml(id)}</span></div>
          </div>
          <div class="result-actions">
            <button type="button" class="btn btn-primary" id="rerunBtn">${icon("refresh")}用此需求再跑一次</button>
            <a class="btn btn-ghost" href="${fileUrl(id, "content_video_9x16.mp4", { download: true })}">${icon("download")}下载 9:16 成片</a>
            <a class="btn btn-ghost" href="${fileUrl(id, "demo_video_16x9.mp4", { download: true })}">${icon("download")}下载 16:9 复盘</a>
          </div>
        </div>

        <div class="kpi-grid">
          <div class="kpi-card amber">
            <div class="kpi-label">内容质检</div>
            <div class="kpi-value">${val.total != null ? escapeHtml(val.total) : "—"}<small>/ 100</small></div>
            <div class="kpi-sub">${escapeHtml(val.grade || "待评估")} · 8 维规则评分带证据</div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label">规格检查</div>
            <div class="kpi-value">${specs.passed_count != null ? escapeHtml(specs.passed_count) : "—"}<small>/ ${specs.total_count != null ? escapeHtml(specs.total_count) : "—"}</small></div>
            <div class="kpi-sub">${specs.passed ? "全部通过" : "存在未通过项"} · 分辨率 / 时长 / 镜头 / 字幕</div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label">交付耗时</div>
            <div class="kpi-value">${escapeHtml(fmtNum(eff.actual_seconds, 1))}<small style="margin-left:-3px;">秒</small></div>
            <div class="kpi-sub">从输入需求到可发布成片；含复盘全流程 ${escapeHtml(fmtNum(eff.total_seconds, 1))} 秒</div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label">对比人工基线</div>
            <div class="kpi-value">节省 ${escapeHtml(fmtNum(eff.saved_percent, 1))}<small style="margin-left:-4px;">%</small></div>
            <div class="kpi-sub">${escapeHtml(fmtNum(eff.manual_minutes, 0))} 分钟/条（示例基线）· 约 ${escapeHtml(fmtNum(eff.speedup_x, 1))} 倍</div>
          </div>
        </div>

        <div class="tabs" role="tablist" aria-label="结果视图">
          ${TAB_KEYS.map((key) => `<button type="button" class="tab-btn ${key === state.currentTab ? "active" : ""}" data-tab="${key}" role="tab" aria-selected="${key === state.currentTab}">${TAB_LABELS[key]}</button>`).join("")}
        </div>
        <div class="tab-panel" id="tabPanel">
          ${renderTab(run, state.currentTab)}
        </div>
      </div>
    `;

    bindResultEvents(run);
  }

  function bindResultEvents(run) {
    const homeBtn = $("#resultHomeBtn"); if (homeBtn) homeBtn.addEventListener("click", () => navTo("home"));
    const rerunBtn = $("#rerunBtn"); if (rerunBtn) rerunBtn.addEventListener("click", () => rerunRun(run.run_id));
    $$(".tabs .tab-btn").forEach((btn) => btn.addEventListener("click", () => switchTab(run.run_id, btn.getAttribute("data-tab"))));
    $$(".video-card video").forEach((video) => {
      video.addEventListener("error", () => {
        const holder = video.parentElement;
        if (holder && !holder.querySelector(".video-error-note")) {
          const note = document.createElement("div");
          note.className = "notice-strip mt-12 video-error-note";
          note.innerHTML = `${icon("info")}<span>视频暂时无法播放，请下载本地文件查看；若仍未生成，请重新运行。</span>`;
          holder.appendChild(note);
        }
      });
    });
  }

  function switchTab(runId, tab) {
    if (!TAB_KEYS.includes(tab)) return;
    state.currentTab = tab;
    const run = state.currentRun;
    if (!run) return;
    setUrl({ run: runId, tab: tab === "overview" ? null : tab });
    $$(".tabs .tab-btn").forEach((btn) => {
      const on = btn.getAttribute("data-tab") === tab;
      btn.classList.toggle("active", on);
      btn.setAttribute("aria-selected", on ? "true" : "false");
    });
    const panel = $("#tabPanel");
    if (panel) {
      panel.innerHTML = renderTab(run, tab);
      panel.classList.remove("fade-up");
      void panel.offsetWidth;
      panel.classList.add("fade-up");
      bindResultEvents(run);
    }
  }

  function renderTab(run, tab) {
    if (tab === "content") return tabContent(run);
    if (tab === "storyboard") return tabStoryboard(run);
    if (tab === "videos") return tabVideos(run);
    if (tab === "validation") return tabValidation(run);
    return tabOverview(run);
  }

  function strategyItemsHtml(strategy, brief) {
    const items = [
      ["目标受众", strategy.audience || brief.audience || ""],
      ["核心痛点", strategy.pain || brief.pain || ""],
      ["单一主张", strategy.promise || brief.promise || ""],
      ["行动指令", strategy.cta || brief.cta || ""],
      ["资料 / 关键词", `${strategy.asset_name || "—"} · 关键词【${strategy.cta_keyword || "—"}】`],
      ["内容支柱", strategy.content_pillar || runContentPillarFallback(strategy)],
    ];
    return items.map((it) => `<div class="strategy-item"><div class="k">${escapeHtml(it[0])}</div><div class="v">${escapeHtml(it[1])}</div></div>`).join("");
  }
  function runContentPillarFallback(strategy) { return strategy.content_pillar || "痛点诊断 + 方法清单"; }

  function tabOverview(run) {
    const id = run.run_id;
    const brief = run.brief || {};
    const strategy = run.strategy || {};
    const titles = run.titles || [];
    return `
      <div class="overview-grid">
        <div class="panel video-card">
          <div class="video-card-head">
            <div><h3>16:9 案例复盘视频</h3><p>${escapeHtml(fmtDuration((run.videos?.recap || {}).duration))} · ${escapeHtml((run.videos?.recap || {}).width || 1920)}×${escapeHtml((run.videos?.recap || {}).height || 1080)} · 同一次运行的数据与 9:16 成片画面</p></div>
            <span class="tag tag-amber">本视频由产品一键生成</span>
          </div>
          <video class="video-frame" controls preload="metadata" playsinline poster="${fileUrl(id, "recap_poster.png")}">
            <source src="${fileUrl(id, "demo_video_16x9.mp4")}" type="video/mp4">
          </video>
          <div class="video-meta-row">
            <span class="meta-pill">${escapeHtml(run.mode?.recap_tts_label || run.mode?.tts_label || "配音")}</span>
            <span class="meta-pill">8 个场景</span>
            <span class="meta-pill">自动带入真实运行数据</span>
            <a class="btn btn-ghost btn-sm" style="margin-left:auto;" href="${fileUrl(id, "demo_video_16x9.mp4", { download: true })}">${icon("download")}下载复盘视频</a>
          </div>
        </div>
        <div class="panel video-card">
          <div class="video-card-head">
            <div><h3>9:16 内容成片</h3><p>${escapeHtml(fmtNum((run.videos?.content || {}).duration, 1))} 秒 · 1080×1920 · 6 镜</p></div>
            <span class="tag tag-teal">给客户发布</span>
          </div>
          <div class="phone-shell">
            <video class="video-frame vertical" controls preload="metadata" playsinline poster="${fileUrl(id, "content_poster.png")}">
              <source src="${fileUrl(id, "content_video_9x16.mp4")}" type="video/mp4">
            </video>
          </div>
          <div class="video-meta-row">
            <span class="meta-pill">${escapeHtml(run.mode?.tts_label || "配音")}</span>
            <span class="meta-pill">${escapeHtml((run.video_plan || {}).template_label || "杂志编辑")}模板</span>
            <span class="meta-pill">${escapeHtml(((run.video_plan || {}).animation_type === "mixed") ? "逐镜混合动画" : (((run.video_plan || {}).scenes || [])[0]?.animation_label || "真实动效"))}</span>
            <span class="meta-pill">配音 + 字幕 + 屏幕大字</span>
            <a class="btn btn-ghost btn-sm" style="margin-left:auto;" href="${fileUrl(id, "content_video_9x16.mp4", { download: true })}">${icon("download")}下载成片</a>
          </div>
        </div>
      </div>

      ${skillPanelHtml(run)}

      <div class="overview-bottom">
        <div class="panel panel-pad">
          <div class="panel-head"><div><div class="kicker">STRATEGY</div><h3>策略卡：先定策略，再写内容</h3></div><span class="tag tag-teal">${escapeHtml(run.mode?.llm_label || "演示引擎")}</span></div>
          <div class="strategy-grid">${strategyItemsHtml(strategy, brief)}</div>
          <div class="notice-strip teal mt-16">${icon("info")}<span>${escapeHtml(strategy.angle_reason || "")}</span></div>
        </div>
        <div class="panel panel-pad">
          <div class="panel-head"><div><div class="kicker">TITLE OPTIONS</div><h3>3 个标题，1 个首选</h3></div><span class="tag tag-muted">${titles.length} 个</span></div>
          <div class="titles-list">
            ${titles.map((t, i) => {
              const selected = t.text === run.selected_title;
              return `<div class="title-row ${selected ? "selected" : ""}"><span class="n">0${i + 1}</span><div><div class="t">${escapeHtml(t.text)}</div><div class="a">${escapeHtml(t.angle || "")}${selected ? " · 推荐首选" : ""}</div></div></div>`;
            }).join("")}
          </div>
          <div class="notice-strip mt-16">${icon("info")}<span>外部平台发布与真实转化未在 MVP 中验证；视频、报告与 PPT 均读取同一份 <b>run.json</b>。</span></div>
        </div>
      </div>
    `;
  }

  function tabContent(run) {
    const script = run.script || {};
    const sections = script.sections || [];
    const storyboard = run.storyboard || [];
    const strategy = run.strategy || {};
    const brief = run.brief || {};
    const titles = run.titles || [];
    return `
      <div class="content-grid">
        <div class="panel full-script">
          <div class="panel-head"><div><div class="kicker">SCRIPT</div><h3>口播脚本 · 6 段结构</h3><p class="sub">${escapeHtml(script.word_count || 0)} 字 · 实际成片 ${escapeHtml(fmtNum(script.actual_seconds || script.total_seconds || 0, 1))} 秒 · CTA 关键词【${escapeHtml(script.cta_keyword || "")}】</p></div><span class="tag tag-amber">用于 9:16 成片</span></div>
          <div class="script-sections">
            ${sections.map((sec, i) => {
              const shot = storyboard[i] || {};
              const cls = sec.key === "hook" ? "hook" : sec.key === "cta" ? "cta" : "";
              return `<div class="script-item ${cls}">
                <div class="script-head"><span class="script-key">${escapeHtml(sec.label || sec.key)}</span><span class="script-sec">${shot.seconds ? fmtNum(shot.seconds, 1) + "s" : (sec.target_seconds ? fmtNum(sec.target_seconds, 1) + "s" : "")}</span></div>
                <div class="script-text">${nl2br(sec.text || "")}</div>
              </div>`;
            }).join("")}
          </div>
          <div class="notice-strip teal mt-16">${icon("info")}<span>${escapeHtml(script.structure_note || "钩子 → 痛点 → 3 个要点 → 证据 + CTA")}；每个要点都落到一个可执行动作。</span></div>
        </div>
        <div class="side-stack">
          <div class="panel panel-pad">
            <div class="panel-head"><div><div class="kicker">TITLES</div><h3>标题备选</h3></div><span class="tag tag-muted">3 个角度</span></div>
            <div class="title-card-grid">
              ${titles.map((t, i) => {
                const selected = t.text === run.selected_title;
                return `<div class="title-card-full ${selected ? "selected" : ""}">
                  <div class="tc-top"><span class="tc-angle">0${i + 1} · ${escapeHtml(t.angle || "")}</span>${selected ? '<span class="tag tag-amber">推荐首选</span>' : ""}</div>
                  <div class="tc-text">${escapeHtml(t.text)}</div>
                  ${t.note ? `<div class="tc-note">${escapeHtml(t.note)}</div>` : ""}
                </div>`;
              }).join("")}
            </div>
          </div>
          <div class="panel panel-pad">
            <div class="panel-head"><div><div class="kicker">STRATEGY</div><h3>策略要点</h3></div></div>
            <div class="strategy-grid">${strategyItemsHtml(strategy, brief)}</div>
          </div>
        </div>
      </div>
    `;
  }

  function tabStoryboard(run) {
    const id = run.run_id;
    const storyboard = run.storyboard || [];
    const planMap = planSceneMap(run);
    return `
      <div class="panel panel-pad" style="margin-bottom:16px;">
        <div class="panel-head" style="margin-bottom:4px;">
          <div><div class="kicker">STORYBOARD</div><h3>6 镜分镜表：从口播到画面与动画</h3><p class="sub">每一镜都有屏幕大字、辅助说明、口播字幕、实际时长与对应动画；画面由产品按所选模板自动渲染。</p></div>
          <span class="tag tag-teal">9:16 · 1080×1920 · ${escapeHtml((run.video_plan || {}).template_label || "杂志编辑")}</span>
        </div>
      </div>
      <div class="storyboard-grid">
        ${storyboard.map((s, i) => `
          <div class="sb-card">
            <a class="sb-thumb" href="${fileUrl(id, `scenes/content_s${i + 1}.png`)}" target="_blank" rel="noopener" title="打开原始分镜图">
              <img src="${fileUrl(id, `scenes/content_s${i + 1}.png`)}" alt="镜头 ${i + 1}" loading="lazy">
            </a>
            <div class="sb-body">
              <div class="sb-head"><span class="no">0${i + 1} · ${escapeHtml(s.label || "")}</span><span class="sec">${fmtNum(s.seconds, 1)}s</span></div>
              <div class="sb-anim"><span class="meta-pill">动画 · ${escapeHtml((planMap[s.scene_id] || {}).animation_label || "自动匹配")}</span>${(planMap[s.scene_id] || {}).motion_note ? `<span class="meta-pill">${escapeHtml(planMap[s.scene_id].motion_note)}</span>` : ""}</div>
              <div class="sb-screen">${escapeHtml(s.on_screen_text || "")}</div>
              <p class="sb-narration">${nl2br(s.narration || "")}</p>
              <div class="sb-sub">${escapeHtml(s.subline || "")}${s.tts_provider ? ` · 配音：${s.tts_provider === "edge" ? "在线 TTS" : "静音回退"}` : ""}</div>
            </div>
          </div>
        `).join("")}
      </div>
    `;
  }

  function tabVideos(run) {
    const id = run.run_id;
    const content = run.videos?.content || {};
    const recap = run.videos?.recap || {};
    const storyboard = run.storyboard || [];
    const planMap = planSceneMap(run);
    const plan = videoPlanOf(run);
    return `
      ${skillPanelHtml(run)}
      <div class="videos-grid">
        <div class="panel video-card">
          <div class="video-card-head">
            <div><h3>16:9 案例复盘视频</h3><p>由产品同一次运行自动生成；片尾声明“本视频由本产品一键生成”。</p></div>
            <span class="tag tag-amber">${escapeHtml(fmtDuration(recap.duration))}</span>
          </div>
          <video class="video-frame" controls preload="metadata" playsinline poster="${fileUrl(id, "recap_poster.png")}">
            <source src="${fileUrl(id, "demo_video_16x9.mp4")}" type="video/mp4">
          </video>
          <div class="video-meta-row">
            <span class="meta-pill">${escapeHtml(recap.width || 1920)}×${escapeHtml(recap.height || 1080)}</span>
            <span class="meta-pill">${escapeHtml(recap.scenes || 8)} 个场景</span>
            <span class="meta-pill">${escapeHtml(fmtNum(recap.size_mb, 2))} MB</span>
            <span class="meta-pill">${escapeHtml(run.mode?.recap_tts_label || run.mode?.tts_label || "")}</span>
            <a class="btn btn-ghost btn-sm" style="margin-left:auto;" href="${fileUrl(id, "demo_video_16x9.mp4", { download: true })}">${icon("download")}下载</a>
          </div>
        </div>
        <div class="panel video-card">
          <div class="video-card-head">
            <div><h3>9:16 动态内容成片</h3><p>${escapeHtml(plan.template_label || "杂志编辑")}模板 · ${escapeHtml(plan.animation_type === "mixed" ? "逐镜混合动画" : "真实动效")} · 配音 + 字幕。</p></div>
            <span class="tag tag-teal">${escapeHtml(fmtNum(content.duration, 1))}s</span>
          </div>
          <div class="phone-shell">
            <video class="video-frame vertical" controls preload="metadata" playsinline poster="${fileUrl(id, "content_poster.png")}">
              <source src="${fileUrl(id, "content_video_9x16.mp4")}" type="video/mp4">
            </video>
          </div>
          <div class="video-meta-row">
            <span class="meta-pill">${escapeHtml(content.width || 1080)}×${escapeHtml(content.height || 1920)}</span>
            <span class="meta-pill">${escapeHtml(content.template_label || plan.template_label || "杂志编辑")}模板</span>
            <span class="meta-pill">${escapeHtml(fmtNum(content.size_mb, 2))} MB</span>
            <a class="btn btn-ghost btn-sm" style="margin-left:auto;" href="${fileUrl(id, "content_video_9x16.mp4", { download: true })}">${icon("download")}下载</a>
          </div>
        </div>
      </div>
      <div class="panel panel-pad">
        <div class="panel-head"><div><div class="kicker">CONTENT SCENES</div><h3>内容成片的 6 张真实场景帧与逐镜动画</h3><p class="sub">点击任意一张可在新标签页查看原图；成片 MP4 内已烧录真实运动动画（推镜 / 滑动 / 擦除 / 3D 透视等）。</p></div><span class="tag tag-muted">真实渲染</span></div>
        <div class="scene-gallery">
          ${storyboard.map((s, i) => `
            <a class="scene-thumb" href="${fileUrl(id, `scenes/content_s${i + 1}.png`)}" target="_blank" rel="noopener">
              <img src="${fileUrl(id, `scenes/content_s${i + 1}.png`)}" alt="分镜 ${i + 1}" loading="lazy">
              <span>0${i + 1} · ${escapeHtml(s.label || "")} · ${fmtNum(s.seconds, 1)}s · ${escapeHtml((planMap[s.scene_id] || {}).animation_label || "自动")}</span>
            </a>
          `).join("")}
        </div>
        <div class="notice-strip teal mt-16">${icon("info")}<span>两支视频均为真实生成产物：TTS 失败时自动降级为静音轨 + 字幕，不会阻断出片；报告会如实标记配音方式。</span></div>
      </div>
    `;
  }

  function tagForGrade(grade) {
    if (String(grade || "").indexOf("A") === 0) return "tag-green";
    if (String(grade || "").indexOf("B") === 0) return "tag-amber";
    return "tag-red";
  }

  function tabValidation(run) {
    const id = run.run_id;
    const val = run.validation || {};
    const eff = val.efficiency || {};
    const specs = val.specs || {};
    const checks = specs.checks || [];
    const dims = val.dimensions || [];
    const artifacts = run.artifacts || [];
    const post = val.post_publish || {};
    const postMetrics = post.metrics || {};
    return `
      <div class="val-top">
        <div class="panel score-panel">
          <div class="kicker">QUALITY SCORE</div>
          <div class="score-big">${val.total != null ? escapeHtml(val.total) : "—"}<small>/ 100</small></div>
          <div class="grade-line"><span class="tag ${tagForGrade(val.grade)}">${escapeHtml(val.grade || "待评估")}</span><span class="tag ${val.target_met ? "tag-teal" : "tag-amber"}">${val.target_met ? "达到演示目标 ≥ 90" : "未达演示目标"}</span></div>
          <div class="val-score-note">8 维规则评分，每一分都有可追溯证据；合规项一票否决。</div>
          <ul class="highlight-list">${(val.highlights || []).map((h) => `<li>${escapeHtml(h)}</li>`).join("")}</ul>
        </div>
        <div class="panel dim-panel">
          <div class="panel-head"><div><div class="kicker">8 DIMENSIONS</div><h3>8 维质检明细</h3></div><span class="tag tag-muted">加权合计 ${Object.values((run.validation || {}).dimensions || []).reduce((a, d) => a + Number(d.max || 0), 0) || 100} 分</span></div>
          <div class="dim-list">
            ${dims.map((d) => {
              const pct = Math.max(0, Math.min(100, (Number(d.score || 0) / Number(d.max || 1)) * 100));
              return `<div class="dim-row">
                <div class="dim-label">${escapeHtml(d.label || d.key || "")}</div>
                <div class="dim-main"><div class="dim-track"><span class="dim-fill ${pct < 70 ? "low" : ""}" style="width:${pct.toFixed(1)}%;"></span></div><p class="dim-evidence">${escapeHtml(d.evidence || "")}</p></div>
                <div class="dim-score">${escapeHtml(d.score)}<small>/${escapeHtml(d.max)}</small></div>
              </div>`;
            }).join("")}
          </div>
        </div>
      </div>

      <div class="val-bottom">
        <div class="panel panel-pad">
          <div class="panel-head"><div><div class="kicker">SPEC CHECKS</div><h3>规格检查：${specs.passed_count != null ? specs.passed_count : "—"} / ${specs.total_count != null ? specs.total_count : "—"} 通过</h3></div><span class="tag ${specs.passed ? "tag-green" : "tag-red"}">${specs.passed ? "全部通过" : "有未通过项"}</span></div>
          <div class="check-list">
            ${checks.map((c) => `<div class="check-row"><span class="mark ${c.passed ? "ok" : "bad"}">${c.passed ? "✓" : "×"}</span><span class="ck-main"><span class="ck-label">${escapeHtml(c.label || "")}</span><span class="ck-detail">${escapeHtml(c.detail || "")}</span></span></div>`).join("")}
          </div>
        </div>
        <div class="panel panel-pad">
          <div class="panel-head"><div><div class="kicker">EFFICIENCY</div><h3>效率对照：真实耗时 vs 示例基线</h3></div><span class="tag tag-amber">基线为可配置示例值</span></div>
          <div class="eff-grid">
            <div class="eff-card amber"><div class="k">交付耗时</div><div class="v">${escapeHtml(fmtNum(eff.actual_seconds, 1))} <small>秒</small></div><div class="s">从输入需求到可发布成片；含复盘全流程 ${escapeHtml(fmtNum(eff.total_seconds, 1))} 秒</div></div>
            <div class="eff-card"><div class="k">人工基线</div><div class="v">${escapeHtml(fmtNum(eff.manual_minutes, 0))} <small>分钟 / 条</small></div><div class="s">示例基线质检 ${escapeHtml(fmtNum(eff.manual_quality, 0))} 分；可在 config.yaml 替换</div></div>
            <div class="eff-card"><div class="k">时间节省</div><div class="v">${escapeHtml(fmtNum(eff.saved_percent, 1))}<small>%</small></div><div class="s">约 ${escapeHtml(fmtNum(eff.speedup_x, 1))} 倍提速（按 90 分钟 → 实际交付耗时）</div></div>
            <div class="eff-card"><div class="k">质检提升</div><div class="v">+${escapeHtml(fmtNum(eff.quality_delta, 0))} <small>分</small></div><div class="s">AI 流程 ${escapeHtml(val.total != null ? val.total : "—")} 分 vs 基线 ${escapeHtml(fmtNum(eff.manual_quality, 0))} 分</div></div>
          </div>
          <div class="notice-strip mt-16">${icon("info")}<span>${escapeHtml(eff.scope_note || "")} ${escapeHtml(eff.baseline_note || "")}</span></div>
          <div class="kicker mt-16">NEXT ITERATION</div>
          <ul class="improve-list">${(val.improvements || []).map((x) => `<li>${escapeHtml(x)}</li>`).join("")}</ul>
        </div>
      </div>

      <div class="panel post-panel">
        <div class="panel-head"><div><div class="kicker">POST-PUBLISH · 7 DAYS</div><h3>发布后 7 天回填（待完成）</h3><p class="sub">${escapeHtml(post.note || "")}</p></div><span class="tag tag-amber">${escapeHtml(post.status === "pending" ? "待回填" : (post.status || ""))}</span></div>
        <div class="post-grid">
          ${["曝光量", "完播率", "互动率", "咨询数", "有效线索数"].map((k) => `<div class="post-field"><div class="k">${k}</div><div class="v">${postMetrics[k] == null ? "— 待回填" : escapeHtml(postMetrics[k])}</div></div>`).join("")}
        </div>
        <div class="small muted">不伪造真实效果数据：内部验证（流程 / 质检 / 规格 / 耗时）已完成，真实发布后的转化数据待回填。</div>
      </div>

      <div class="panel panel-pad">
        <div class="panel-head"><div><div class="kicker">DOWNLOADS</div><h3>下载全部产物</h3><p class="sub">所有文件均来自本次运行；视频、PPT 与报告共用同一份 <b>run.json</b>。</p></div><span class="tag tag-muted">${artifacts.length} 个文件</span></div>
        <div class="artifact-grid">
          ${artifacts.map((a) => `<a class="artifact-card" href="${fileUrl(id, a.file, { download: true })}"><span class="a-top"><span class="a-label">${escapeHtml(a.label || a.file)}</span><span class="a-dl">${icon("download")} 下载</span></span><span class="a-meta">${escapeHtml(a.file || "")}${a.meta ? " · " + escapeHtml(a.meta) : ""}</span></a>`).join("")}
        </div>
        <div class="notice-strip mt-16">${icon("info")}<span>${escapeHtml(val.disclaimer || "")}</span></div>
      </div>
    `;
  }

  /* ------------------------------------------------------------------ history */
  async function renderHistory() {
    updateNav("history");
    const view = $("#view");
    view.innerHTML = `<div class="history-view"><div class="history-head"><div><h1>历史运行</h1><p>本地产出的运行记录与示例案例；刷新或重启后仍可读取。</p></div><button type="button" class="btn btn-primary" id="historyNewBtn">${icon("spark")}新建任务</button></div><div class="history-list"><div class="panel empty">正在读取运行记录…</div></div></div>`;
    const newBtn = $("#historyNewBtn"); if (newBtn) newBtn.addEventListener("click", () => navTo("home"));
    try {
      const data = await api("/api/runs");
      state.runs = data.runs || [];
      state.exampleRunId = data.example_run_id || DEMO_RUN_ID;
    } catch (err) { toast(`读取历史失败：${err.message}`, true); }
    const list = state.runs || [];
    const html = list.length ? list.map((run) => {
      const poster = run.poster ? fileUrl(run.run_id, run.poster) : "";
      return `<div class="history-row fade-up">
        <div class="history-poster">${poster ? `<img src="${poster}" alt="" loading="lazy">` : '<span class="fallback">一</span>'}</div>
        <div class="history-main">
          <h3>${escapeHtml(run.title || "未命名运行")}</h3>
          <div class="history-meta">
            <span>${escapeHtml(run.brand || "")}</span><span>·</span><span>${escapeHtml(fmtDate(run.created_at))}</span><span>·</span><span style="font-family:var(--serif);font-size:11.5px;">${escapeHtml(run.run_id || "")}</span>
          </div>
          <div class="run-card-tags" style="margin:7px 0 0;">
            ${run.is_example ? '<span class="tag tag-amber">示例案例</span>' : '<span class="tag tag-muted">本次运行</span>'}
            <span class="tag tag-teal">${escapeHtml(run.llm_label || "演示引擎")}</span>
            <span class="tag tag-muted">${escapeHtml(run.tts_label || "")}</span>
          </div>
        </div>
        <div class="history-stats">
          <span class="score-badge">${run.score != null ? `${run.score}<small>/100</small>` : "—"}</span>
          <span class="small muted">${run.delivery_seconds ? "交付 " + Number(run.delivery_seconds).toFixed(1) + " 秒" : ""}</span>
        </div>
        <div class="history-actions">
          <button type="button" class="btn btn-dark btn-sm" data-open-run="${escapeHtml(run.run_id)}">查看结果</button>
          ${run.is_example ? "" : `<button type="button" class="btn-text" data-delete-run="${escapeHtml(run.run_id)}" title="删除这次运行" aria-label="删除">${icon("trash")}</button>`}
        </div>
      </div>`;
    }).join("") : '<div class="panel empty">还没有运行记录。回到“新建任务”，点击“一键生成演示案例”开始第一次运行。</div>';
    const holder = $(".history-list");
    if (holder) { holder.innerHTML = html; bindRunOpeners(holder); $$("[data-delete-run]", holder).forEach((btn) => btn.addEventListener("click", () => deleteRun(btn.getAttribute("data-delete-run")))); }
  }

  async function deleteRun(runId) {
    if (!window.confirm("确定删除这次运行吗？本地生成的视频与报告会一起移除，示例案例不受影响。")) return;
    try {
      await api(`/api/runs/${encodeURIComponent(runId)}`, { method: "DELETE" });
      toast("已删除本次运行");
      renderHistory();
    } catch (err) { toast(err.message, true); }
  }
})();

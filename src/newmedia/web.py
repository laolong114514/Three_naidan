"""Flask application: single-page workbench + JSON API + artifact serving."""
from __future__ import annotations

import base64
import io
import re
import shutil
import threading
import time
from pathlib import Path
from typing import Any

from flask import Flask, jsonify, render_template, request, send_file
from PIL import Image

from .config import PROJECT_ROOT, get_preset, list_presets, load_config
from .models import normalize_brief
from .pipeline.orchestrator import run_pipeline
from .providers.model_gateway import ModelGateway
from .skills import VideoGenerationSkill
from .storage.runs import EXAMPLE_RUN_ID, RunStore
from .video.styles import video_options as video_options_payload

MATERIAL_RE = re.compile(r"^materials/[A-Za-z0-9_.\-]+\.(png|jpg|jpeg|webp)$", re.I)


def _save_material_images(brief_raw: dict[str, Any], directory: Path) -> list[str]:
    """Persist uploaded data-URI material images inside the run directory.

    Only relative ``materials/<name>.jpg`` paths are kept in run.json so
    artifacts stay portable and never embed user image binaries/base64.
    """
    raw_images = brief_raw.get("material_images") or brief_raw.get("images") or []
    if isinstance(raw_images, (str, dict)):
        raw_images = [raw_images]
    if not isinstance(raw_images, list):
        return []
    out_dir = directory / "materials"
    saved: list[str] = []
    for idx, item in enumerate(raw_images[:6], start=1):
        if isinstance(item, dict):
            item = item.get("data") or item.get("data_url") or item.get("path") or ""
        text = str(item or "").strip()
        if not text:
            continue
        if text.startswith("data:image/"):
            match = re.match(r"^data:image/[A-Za-z0-9.+-]+;base64,(.+)$", text, re.S)
            if not match or len(match.group(1)) > 12 * 1024 * 1024:
                continue
            try:
                raw = base64.b64decode(match.group(1))
                with Image.open(io.BytesIO(raw)) as im:
                    im.load()
                    im = im.convert("RGB")
                    if im.width > 1600:
                        ratio = 1600 / im.width
                        im = im.resize((1600, max(1, int(im.height * ratio))), Image.LANCZOS)
                    out_dir.mkdir(parents=True, exist_ok=True)
                    target = out_dir / f"material_{idx}.jpg"
                    im.save(target, "JPEG", quality=88, optimize=True)
                saved.append(f"materials/material_{idx}.jpg")
            except Exception:  # noqa: BLE001 - skip invalid upload, keep run alive
                continue
        else:
            rel = text.replace("\\", "/").lstrip("/")
            if MATERIAL_RE.match(rel) and (directory / rel).exists():
                saved.append(rel)
    return saved


def _copy_material_images(brief: dict[str, Any], source_dir: Path, target_dir: Path) -> None:
    """Carry uploaded material images into a rerun directory (safe relative paths only)."""
    paths = brief.get("material_images") or []
    if not isinstance(paths, list):
        brief["material_images"] = []
        return
    copied: list[str] = []
    for item in paths:
        rel = str(item or "").replace("\\", "/").lstrip("/")
        if not MATERIAL_RE.match(rel):
            continue
        src = source_dir / rel
        if not src.is_file():
            continue
        dst = target_dir / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        copied.append(rel)
    brief["material_images"] = copied


def _job_worker(app: Flask, store: RunStore, config: dict[str, Any], brief_raw: dict[str, Any], run_id: str, options: dict[str, Any]) -> None:
    def log(message: str) -> None:
        app.logger.info("[%s] %s", run_id, message)

    try:
        run_pipeline(brief_raw, store, config, run_id=run_id, options=options, log=log)
    except Exception:  # noqa: BLE001 - keep thread alive and log; pipeline persists failures
        app.logger.exception("run %s crashed", run_id)
        try:
            path = store.run_dir(run_id) / "run.json"
            if not path.exists():
                store.write_run(
                    {
                        "run_id": run_id,
                        "status": "failed",
                        "error": "流水线异常退出",
                        "brief": brief_raw,
                        "steps": [],
                        "created_at": "",
                    }
                )
        except Exception:  # noqa: BLE001
            pass


def _start_run(app: Flask, store: RunStore, config: dict[str, Any], brief_raw: dict[str, Any], run_id: str, options: dict[str, Any]) -> None:
    thread = threading.Thread(
        target=_job_worker,
        args=(app, store, config, brief_raw, run_id, options),
        name=f"newmedia-{run_id}",
        daemon=True,
    )
    thread.start()


def _wait_for_run(store: RunStore, run_id: str, timeout: float = 1.5) -> None:
    deadline = time.time() + timeout
    path = store.run_dir(run_id) / "run.json"
    while time.time() < deadline:
        if path.exists():
            return
        time.sleep(0.04)


def create_app(config: dict[str, Any] | None = None, store: RunStore | None = None) -> Flask:
    cfg = config or load_config()
    app = Flask(
        __name__,
        template_folder=str(PROJECT_ROOT / "templates"),
        static_folder=str(PROJECT_ROOT / "static"),
        static_url_path="/static",
    )
    app.json.ensure_ascii = False
    app.config["MAX_CONTENT_LENGTH"] = 24 * 1024 * 1024
    store = store or RunStore(cfg)
    app.extensions["newmedia"] = {"config": cfg, "store": store}

    @app.get("/")
    def index() -> str:
        return render_template("index.html", app_name=cfg.get("app", {}).get("name", "一人成军"), version=cfg.get("app", {}).get("version", "0.1.0"))

    @app.get("/api/health")
    def health():
        llm = cfg.get("llm", {})
        tts = cfg.get("tts", {})
        model_status = ModelGateway(cfg).status()
        return jsonify(
            {
                "status": "ok",
                "version": cfg.get("app", {}).get("version", "0.1.0"),
                "llm_mode": llm.get("mode", "auto"),
                "llm_configured": bool(model_status.get("configured")),
                "llm_model": model_status.get("model", ""),
                "llm_provider": model_status.get("provider", ""),
                "model": model_status,
                "video_skill": {
                    "name": VideoGenerationSkill.name,
                    "enabled": True,
                    "configured": bool(model_status.get("configured")),
                    "mode": "model+fallback" if model_status.get("configured") else "rule-fallback",
                    "reason": model_status.get("reason", ""),
                },
                "tts_mode": tts.get("mode", "auto"),
                "tts_voice": tts.get("voice", ""),
                "example_available": (store.example_root / "run.json").exists(),
                "example_run_id": EXAMPLE_RUN_ID,
            }
        )

    @app.get("/api/presets")
    def presets():
        cfg_demo = cfg.get("demo", {})
        return jsonify(
            {
                "presets": list_presets(),
                "demo_preset_id": cfg_demo.get("preset_id", "tianyi-partner-services"),
                "defaults": {"generate_recap": bool(cfg_demo.get("generate_demo_video", True))},
                "video_options": video_options_payload(),
                "video_skill": VideoGenerationSkill().manifest(cfg),
                "model_status": ModelGateway(cfg).status(),
            }
        )

    @app.get("/api/video/options")
    def video_options_api():
        return jsonify(
            {
                **video_options_payload(),
                "skill": VideoGenerationSkill().manifest(cfg),
                "model_status": ModelGateway(cfg).status(),
            }
        )

    @app.get("/api/skills")
    def skills_api():
        skill = VideoGenerationSkill()
        gateway = ModelGateway(cfg)
        return jsonify(
            {
                "skills": [skill.manifest(cfg)],
                "model_layer": {
                    "status": gateway.status(),
                    "supported_providers": ["deepseek", "openai", "custom"],
                    "extensible": "通过 ModelGateway.register_adapter(name, adapter) 接入其他模型 API",
                },
            }
        )

    @app.get("/api/runs")
    def runs_index():
        return jsonify({"runs": store.list_runs(), "example_run_id": EXAMPLE_RUN_ID})

    @app.post("/api/runs")
    def create_run():
        payload = request.get_json(silent=True) or {}
        brief_raw = payload.get("brief")
        if not brief_raw:
            preset_id = payload.get("preset_id")
            brief_raw = get_preset(preset_id, cfg) if preset_id else get_preset(cfg=cfg)
        else:
            brief_raw = dict(brief_raw) if isinstance(brief_raw, dict) else brief_raw
        options = dict(payload.get("options") or {})
        if isinstance(brief_raw, dict):
            # Allow template / animation / material parameters via options too.
            for key in ("video_template", "animation_type", "material_text"):
                if options.get(key) and not brief_raw.get(key):
                    brief_raw[key] = options.get(key)
            if not brief_raw.get("material_images") and options.get("material_images"):
                brief_raw["material_images"] = options.get("material_images")
        try:
            normalize_brief(brief_raw)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        options["generate_recap"] = bool(options.get("generate_recap", True))
        run_id = store.new_run_id()
        if isinstance(brief_raw, dict) and (brief_raw.get("material_images") or brief_raw.get("images")):
            directory = store.run_dir(run_id)
            directory.mkdir(parents=True, exist_ok=True)
            brief_raw["material_images"] = _save_material_images(brief_raw, directory)
            brief_raw.pop("images", None)
        _start_run(app, store, cfg, brief_raw, run_id, options)
        _wait_for_run(store, run_id)
        return jsonify({"run_id": run_id, "status": "queued"}), 202

    @app.get("/api/runs/<run_id>")
    def get_run(run_id: str):
        try:
            run = store.read_run(run_id)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        except FileNotFoundError:
            return jsonify({"error": "运行不存在，可能仍在排队"}), 404
        return jsonify(run)

    @app.post("/api/runs/<run_id>/rerun")
    def rerun(run_id: str):
        try:
            old = store.read_run(run_id)
        except (ValueError, FileNotFoundError):
            return jsonify({"error": "找不到原运行记录"}), 404
        brief_raw = old.get("brief") or get_preset(cfg=cfg)
        run_id_new = store.new_run_id()
        if isinstance(brief_raw, dict) and brief_raw.get("material_images"):
            try:
                new_dir = store.run_dir(run_id_new)
                new_dir.mkdir(parents=True, exist_ok=True)
                _copy_material_images(brief_raw, store.run_dir(run_id), new_dir)
            except ValueError:
                pass
        _start_run(app, store, cfg, brief_raw, run_id_new, {"generate_recap": True})
        _wait_for_run(store, run_id_new)
        return jsonify({"run_id": run_id_new, "status": "queued"}), 202

    @app.delete("/api/runs/<run_id>")
    def delete_run(run_id: str):
        if run_id == EXAMPLE_RUN_ID:
            return jsonify({"error": "示例案例不可删除"}), 400
        try:
            target = store.run_dir(run_id)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        target_resolved = target.resolve()
        data_root = store.data_root.resolve()
        if data_root not in target_resolved.parents or not target_resolved.exists():
            return jsonify({"error": "只能删除本地产出的运行记录"}), 400
        shutil.rmtree(target_resolved)
        return jsonify({"ok": True})

    @app.get("/files/<run_id>/<path:filename>")
    def files(run_id: str, filename: str):
        try:
            target = store.resolve_artifact(run_id, filename)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        except FileNotFoundError:
            return jsonify({"error": "文件不存在"}), 404
        as_attachment = request.args.get("download") == "1"
        return send_file(target, as_attachment=as_attachment, download_name=target.name, conditional=True, max_age=0)

    @app.errorhandler(404)
    def not_found(_err):
        if request.path.startswith("/api") or request.path.startswith("/files"):
            return jsonify({"error": "not found"}), 404
        return render_template("index.html", app_name=cfg.get("app", {}).get("name", "一人成军"), version=cfg.get("app", {}).get("version", "0.1.0"))

    @app.errorhandler(500)
    def server_error(_err):
        if request.path.startswith("/api") or request.path.startswith("/files"):
            return jsonify({"error": "internal server error"}), 500
        return "Internal Server Error", 500

    return app

"""Local JSON run storage (no database required)."""
from __future__ import annotations

import json
import re
import secrets
import time
from datetime import datetime
from pathlib import Path
from typing import Any

from ..config import PROJECT_ROOT, resolve_path
from ..models import CN_TZ

RUN_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,80}$")
ARTIFACT_RE = re.compile(r"^[A-Za-z0-9_.\-]{1,120}$")
ALLOWED_ARTIFACT_SUFFIXES = {".mp4", ".srt", ".json", ".md", ".png", ".jpg", ".jpeg"}
EXAMPLE_RUN_ID = "demo-example"


class RunStore:
    def __init__(self, config: dict[str, Any], project_root: Path | None = None):
        self.config = config
        self.project_root = project_root or PROJECT_ROOT
        self.data_root = resolve_path(config.get("paths", {}).get("data_dir", "data/runs"))
        self.example_root = resolve_path(config.get("paths", {}).get("example_dir", "examples/demo_run"))
        self.data_root.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _check_run_id(run_id: str) -> str:
        run_id = str(run_id or "").strip()
        if not RUN_ID_RE.match(run_id):
            raise ValueError("非法 run_id")
        return run_id

    def new_run_id(self) -> str:
        stamp = datetime.now(CN_TZ).strftime("%Y%m%d-%H%M%S")
        return f"{stamp}-{secrets.token_hex(2)}"

    def run_dir(self, run_id: str) -> Path:
        run_id = self._check_run_id(run_id)
        if run_id == EXAMPLE_RUN_ID and (self.example_root / "run.json").exists():
            return self.example_root
        return self.data_root / run_id

    def write_run(self, run: dict[str, Any], run_dir: Path | None = None, run_id: str | None = None) -> Path:
        """Atomically persist run.json with retries for Windows file locking.

        The UI polls run.json while the pipeline writes it; on Windows an
        atomic replace can transiently fail with PermissionError while a
        reader has the target open, so retry before falling back.
        """
        directory = run_dir or self.run_dir(run_id or run["run_id"])
        directory.mkdir(parents=True, exist_ok=True)
        target = directory / "run.json"
        tmp = directory / "run.json.tmp"
        payload = json.dumps(run, ensure_ascii=False, indent=2)
        last_error: Exception | None = None
        for attempt in range(20):
            try:
                tmp.write_text(payload, encoding="utf-8")
                tmp.replace(target)
                return target
            except (PermissionError, OSError) as exc:  # Windows sharing violation
                last_error = exc
                time.sleep(0.02 + attempt * 0.01)
        # Last resort: write in place; readers tolerate a transient parse error via read retry.
        try:
            target.write_text(payload, encoding="utf-8")
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                pass
            return target
        except OSError:
            if last_error:
                raise last_error
            raise

    def read_run(self, run_id: str) -> dict[str, Any]:
        run_dir = self.run_dir(run_id)
        path = run_dir / "run.json"
        if not path.exists():
            raise FileNotFoundError(f"找不到运行记录：{run_id}")
        last_error: Exception | None = None
        for _ in range(6):
            try:
                return json.loads(path.read_text(encoding="utf-8"))
            except (PermissionError, json.JSONDecodeError) as exc:
                last_error = exc
                time.sleep(0.03)
        if isinstance(last_error, FileNotFoundError):
            raise last_error
        raise FileNotFoundError(f"运行记录暂时不可读：{run_id}") from last_error

    def resolve_artifact(self, run_id: str, filename: str) -> Path:
        """Resolve a file inside a run directory, rejecting traversal/unknown types."""
        run_dir = self.run_dir(run_id).resolve()
        rel = str(filename or "").replace("\\", "/").strip().lstrip("/")
        if not rel or ".." in rel.split("/"):
            raise ValueError("非法文件名")
        target = (run_dir / rel).resolve()
        try:
            target.relative_to(run_dir)
        except ValueError as exc:
            raise ValueError("非法路径") from exc
        if target.suffix.lower() not in ALLOWED_ARTIFACT_SUFFIXES:
            raise ValueError("不支持的文件类型")
        if not target.exists() or not target.is_file():
            raise FileNotFoundError(filename)
        return target

    def _summary(self, run: dict[str, Any], run_dir: Path, is_example: bool = False) -> dict[str, Any]:
        validation = run.get("validation", {}) or {}
        videos = run.get("videos", {}) or {}
        mode = run.get("mode", {}) or {}
        return {
            "run_id": run.get("run_id", run_dir.name),
            "title": run.get("selected_title") or (run.get("brief", {}) or {}).get("brand", "未命名运行"),
            "brand": (run.get("brief", {}) or {}).get("brand", ""),
            "status": run.get("status", "done"),
            "created_at": run.get("created_at", ""),
            "is_example": is_example,
            "score": validation.get("total"),
            "grade": validation.get("grade"),
            "llm_label": mode.get("llm_label", mode.get("llm", "demo")),
            "tts_label": mode.get("tts_label", mode.get("tts", "")),
            "duration": (videos.get("content", {}) or {}).get("duration"),
            "delivery_seconds": (run.get("timings", {}) or {}).get("content_delivery_seconds"),
            "poster": "content_poster.png" if (run_dir / "content_poster.png").exists() else "",
        }

    def list_runs(self) -> list[dict[str, Any]]:
        summaries: dict[str, dict[str, Any]] = {}
        if self.example_root.exists() and (self.example_root / "run.json").exists():
            try:
                run = json.loads((self.example_root / "run.json").read_text(encoding="utf-8"))
                run["run_id"] = EXAMPLE_RUN_ID
                summaries[EXAMPLE_RUN_ID] = self._summary(run, self.example_root, is_example=True)
            except Exception:  # noqa: BLE001 - skip corrupt example
                pass
        if self.data_root.exists():
            for run_dir in self.data_root.iterdir():
                if not run_dir.is_dir():
                    continue
                path = run_dir / "run.json"
                if not path.exists() or run_dir.name == EXAMPLE_RUN_ID:
                    continue
                try:
                    run = json.loads(path.read_text(encoding="utf-8"))
                    summaries[run.get("run_id", run_dir.name)] = self._summary(run, run_dir, is_example=False)
                except Exception:  # noqa: BLE001
                    continue
        return sorted(summaries.values(), key=lambda r: r.get("created_at", ""), reverse=True)

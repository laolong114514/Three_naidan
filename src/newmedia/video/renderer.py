"""Video rendering: HTML scene templates -> Headless Edge screenshots -> FFmpeg."""
from __future__ import annotations

import base64
import io
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Callable

from PIL import Image
from jinja2 import Environment, FileSystemLoader, select_autoescape

from ..config import PROJECT_ROOT
from ..providers.tts import write_silent_wav

TEMPLATES_DIR = PROJECT_ROOT / "templates"


class RenderError(RuntimeError):
    """Raised when a browser screenshot or FFmpeg step fails."""


def ffmpeg_exe() -> str:
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception as exc:  # noqa: BLE001
        raise RenderError("找不到可用的 FFmpeg（请安装 imageio-ffmpeg 或系统 FFmpeg）") from exc


def find_browser(config: dict[str, Any]) -> str:
    configured = str(config.get("video", {}).get("browser_path", "") or "").strip()
    candidates: list[str] = []
    if configured:
        candidates.append(configured)
    for name in ["msedge", "microsoft-edge", "chrome", "google-chrome", "chromium", "chromium-browser"]:
        found = shutil.which(name)
        if found:
            candidates.append(found)
    if os.name == "nt":
        for base in [os.environ.get("PROGRAMFILES", ""), os.environ.get("PROGRAMFILES(X86)", "")]:
            if base:
                candidates.extend(
                    [
                        os.path.join(base, "Microsoft", "Edge", "Application", "msedge.exe"),
                        os.path.join(base, "Google", "Chrome", "Application", "chrome.exe"),
                    ]
                )
        local = os.environ.get("LOCALAPPDATA", "")
        if local:
            candidates.append(os.path.join(local, "Google", "Chrome", "Application", "chrome.exe"))
    else:
        candidates.extend(
            [
                "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
            ]
        )
    for candidate in candidates:
        if candidate and Path(candidate).exists():
            return str(candidate)
    raise RenderError("找不到 Edge / Chrome 浏览器，请在 config.yaml 的 video.browser_path 指定可执行文件路径")


def _run(cmd: list[str], timeout: float = 180.0) -> subprocess.CompletedProcess[str]:
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, encoding="utf-8", errors="replace")
    except subprocess.TimeoutExpired as exc:
        raise RenderError(f"命令超时：{Path(cmd[0]).name}") from exc
    if proc.returncode != 0:
        tail = (proc.stderr or proc.stdout or "").strip().splitlines()[-5:]
        raise RenderError(f"命令失败（{Path(cmd[0]).name}）：" + " | ".join(tail))
    return proc


def _template_env() -> Environment:
    return Environment(
        loader=FileSystemLoader(str(TEMPLATES_DIR)),
        autoescape=select_autoescape(["html", "xml"]),
        trim_blocks=True,
        lstrip_blocks=True,
    )


def html_to_png(
    html_content: str,
    out_png: Path,
    width: int,
    height: int,
    browser: str,
    *,
    timeout: float = 45.0,
) -> Path:
    """Render an HTML string to a PNG of exact pixel size using headless Edge."""
    out_png = out_png.resolve()
    html_path = out_png.with_suffix(".html")
    out_png.parent.mkdir(parents=True, exist_ok=True)
    html_path.write_text(html_content, encoding="utf-8")
    if out_png.exists():
        out_png.unlink()
    cmd = [
        browser,
        "--headless=new",
        "--disable-gpu",
        "--hide-scrollbars",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-extensions",
        "--force-device-scale-factor=1",
        f"--window-size={width},{height}",
        "--virtual-time-budget=1800",
        f"--screenshot={out_png}",
        html_path.resolve().as_uri(),
    ]
    _run(cmd, timeout=timeout)
    if not out_png.exists() or out_png.stat().st_size < 1000:
        raise RenderError(f"浏览器未生成截图：{out_png.name}")
    # Normalize to exact dimensions (headless window chrome may shave a few pixels).
    with Image.open(out_png) as im:
        im = im.convert("RGB")
        if im.size != (width, height):
            im = im.resize((width, height), Image.LANCZOS)
        im.save(out_png, "PNG", optimize=True)
    return out_png


def _data_uri_from_image(path: Path, max_width: int = 900) -> str:
    with Image.open(path) as im:
        im = im.convert("RGB")
        if im.width > max_width:
            ratio = max_width / im.width
            im = im.resize((max_width, int(im.height * ratio)), Image.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=86, optimize=True)
        return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def _prepare_scene(scene: dict[str, Any], run_dir: Path | None = None) -> dict[str, Any]:
    """Copy scene data and inline local frame images as data URIs.

    Frame paths in scene manifests are stored relative to the run directory so
    that committed example runs stay portable across machines.
    """
    data = dict(scene)
    frames = data.get("frames") or []
    inlined = []
    for item in frames:
        if not isinstance(item, str):
            continue
        if item.startswith("data:"):
            inlined.append(item)
            continue
        path = Path(item)
        if not path.is_absolute() and run_dir is not None:
            path = run_dir / path
        if path.exists():
            inlined.append(_data_uri_from_image(path))
    if inlined:
        data["frames"] = inlined
    return data


def _make_segment(
    image: Path,
    audio: Path,
    duration: float,
    out_mp4: Path,
    config: dict[str, Any],
) -> None:
    vcfg = config.get("video", {})
    fps = int(vcfg.get("fps", 30))
    crf = int(vcfg.get("crf", 24))
    preset = str(vcfg.get("preset", "veryfast"))
    audio_bitrate = str(vcfg.get("audio_bitrate", "128k"))
    duration = max(1.0, float(duration))
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        ffmpeg_exe(),
        "-y",
        "-loop", "1",
        "-framerate", str(fps),
        "-i", str(image),
        "-i", str(audio),
        "-t", f"{duration:.3f}",
        "-c:v", "libx264",
        "-preset", preset,
        "-crf", str(crf),
        "-pix_fmt", "yuv420p",
        "-r", str(fps),
        "-af", "apad",
        "-c:a", "aac",
        "-b:a", audio_bitrate,
        "-ar", "44100",
        "-ac", "2",
        "-shortest",
        "-movflags", "+faststart",
        str(out_mp4),
    ]
    _run(cmd, timeout=180)


def _concat_segments(segments: list[Path], out_mp4: Path) -> None:
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    list_file = out_mp4.parent / f"{out_mp4.stem}_concat.txt"
    lines = ["file '" + str(p.resolve()).replace("\\", "/").replace("'", "'\\''") + "'" for p in segments]
    list_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
    cmd = [
        ffmpeg_exe(),
        "-y",
        "-f", "concat",
        "-safe", "0",
        "-i", str(list_file),
        "-c", "copy",
        "-movflags", "+faststart",
        str(out_mp4),
    ]
    _run(cmd, timeout=180)


def probe_video(path: Path) -> dict[str, Any]:
    """Read basic video metadata via FFmpeg's stderr banner."""
    proc = subprocess.run(
        [ffmpeg_exe(), "-hide_banner", "-i", str(path)],
        capture_output=True,
        text=True,
        timeout=30,
        encoding="utf-8",
        errors="replace",
    )
    text = (proc.stderr or "") + "\n" + (proc.stdout or "")
    duration = 0.0
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", text)
    if m:
        duration = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
    width = height = 0
    mv = re.search(r"Video:.*?(\d{3,5})x(\d{3,5})", text)
    if mv:
        width, height = int(mv.group(1)), int(mv.group(2))
    has_audio = "Audio:" in text
    return {
        "width": width,
        "height": height,
        "duration": round(duration, 2),
        "has_audio": has_audio,
    }


def render_scenes_video(
    scenes: list[dict[str, Any]],
    template_name: str,
    prefix: str,
    out_name: str,
    width: int,
    height: int,
    run_dir: Path,
    config: dict[str, Any],
    *,
    log: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    """Render a list of scenes (with audio + seconds) into one MP4."""
    if not scenes:
        raise RenderError("没有可渲染的场景")
    browser = find_browser(config)
    env = _template_env()
    template = env.get_template(template_name)
    scenes_dir = run_dir / "scenes"
    segments_dir = scenes_dir / "segments"
    scenes_dir.mkdir(parents=True, exist_ok=True)
    segments_dir.mkdir(parents=True, exist_ok=True)
    segments: list[Path] = []
    total_scenes = len(scenes)

    for i, raw_scene in enumerate(scenes, start=1):
        scene = _prepare_scene(raw_scene, run_dir)
        seconds = float(scene.get("seconds", 0) or 0)
        if seconds <= 0:
            raise RenderError(f"场景 {scene.get('scene_id')} 缺少时长")
        audio_rel = str(scene.get("audio_path", ""))
        audio_path = (run_dir / audio_rel) if audio_rel and not Path(audio_rel).is_absolute() else Path(audio_rel)
        if not audio_rel or not audio_path.exists():
            audio_path = scenes_dir / f"{prefix}_{scene['scene_id']}_silent.wav"
            write_silent_wav(audio_path, seconds)
        png_path = scenes_dir / f"{prefix}_{scene['scene_id']}.png"
        html = template.render(scene=scene, brand=config.get("brand", {}), total_scenes=total_scenes)
        html_to_png(html, png_path, width, height, browser)
        seg_path = segments_dir / f"{prefix}_{i:02d}_{scene['scene_id']}.mp4"
        _make_segment(png_path, audio_path, seconds, seg_path, config)
        segments.append(seg_path)
        if log:
            log(f"{prefix} 场景 {i}/{total_scenes} 渲染完成（{seconds:.1f}s）")

    out_mp4 = run_dir / out_name
    _concat_segments(segments, out_mp4)
    meta = probe_video(out_mp4)
    meta.update(
        {
            "file": out_name,
            "scenes": total_scenes,
            "template": template_name,
            "size_mb": round(out_mp4.stat().st_size / (1024 * 1024), 2) if out_mp4.exists() else 0,
            "audio_mode": "silent" if all(s.get("tts_provider") == "silent" for s in scenes) else "voice",
        }
    )
    return meta

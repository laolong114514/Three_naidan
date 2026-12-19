#!/usr/bin/env python3
"""Generate the roadshow deck (PPTX + PDF) and aligned markdown docs.

Inputs: examples/demo_run/run.json + scene manifests + docs/screenshots + scene frames.
Outputs:
  docs/VIDEO_PLAN.md
  docs/PPT_CONTENT.md
  deliverables/一人成军_路演PPT.pptx
  deliverables/一人成军_路演PPT.pdf
"""
from __future__ import annotations

import base64
import html
import io
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any

from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

from slide_content import build_ppt_content_md, build_slides, build_video_plan_md, load_context  # noqa: E402
from newmedia.video.renderer import find_browser, _run  # noqa: E402

from pptx import Presentation  # noqa: E402
from pptx.dml.color import RGBColor  # noqa: E402
from pptx.enum.shapes import MSO_SHAPE  # noqa: E402
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN  # noqa: E402
from pptx.oxml.ns import qn  # noqa: E402
from lxml import etree  # noqa: E402
from pptx.util import Inches, Pt  # noqa: E402

PAPER = "F4F0E6"
CARD = "FFFDF8"
CARD2 = "FBF8F1"
TEAL = "0D4F4A"
TEAL2 = "1A7F76"
TEAL3 = "DCEBE7"
AMBER = "C96A1B"
AMBER_SOFT = "FBF0DF"
AMBER_LINE = "E9CCA7"
INK = "1B2522"
MUTED = "5F6B66"
LINE = "DCD5C7"
CREAM = "FFFDF8"
FONT = "Microsoft YaHei"


# ===========================================================================
# Images
# ===========================================================================
def crop_to_aspect(src: Path, dst: Path, aspect: float, align_top: bool = True, max_width: int = 0) -> Path:
    with Image.open(src) as im:
        im = im.convert("RGB")
        w, h = im.size
        target_ratio = aspect
        cur = w / h
        if cur > target_ratio:
            new_w = int(h * target_ratio)
            left = (w - new_w) // 2
            box = (left, 0, left + new_w, h)
        else:
            new_h = int(w / target_ratio)
            top = 0 if align_top else (h - new_h) // 2
            box = (0, top, w, top + new_h)
        im = im.crop(box)
        if max_width and im.width > max_width:
            im = im.resize((max_width, int(im.height * max_width / im.width)), Image.LANCZOS)
        dst.parent.mkdir(parents=True, exist_ok=True)
        im.save(dst, "JPEG", quality=88, optimize=True)
    return dst


def data_uri(path: Path) -> str:
    mime = "image/jpeg" if path.suffix.lower() in {".jpg", ".jpeg"} else "image/png"
    return f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode("ascii")


def prepare_images(ctx: dict[str, Any], tmp: Path) -> dict[str, Any]:
    images: dict[str, Any] = {}
    shots = ctx["screenshots"]
    frames = []
    for i in (1, 3, 6):
        src = ctx["run_dir"] / "scenes" / f"content_s{i}.png"
        dst = tmp / f"frame_{i}.jpg"
        crop_to_aspect(src, dst, 9 / 16, max_width=520)
        frames.append(dst)
    images["frames"] = frames
    images["frame_uris"] = [data_uri(p) for p in frames]

    overview = tmp / "shot_overview.jpg"
    crop_to_aspect(shots / "result_overview.png", overview, 1.5, align_top=True, max_width=1200)
    images["overview"] = overview
    images["overview_uri"] = data_uri(overview)

    validation = tmp / "shot_validation.jpg"
    crop_to_aspect(shots / "result_validation.png", validation, 1.72, align_top=True, max_width=1100)
    images["validation"] = validation
    images["validation_uri"] = data_uri(validation)
    return images


# ===========================================================================
# HTML deck -> PDF
# ===========================================================================
CSS = r"""
@page { size: 13.333in 7.5in; margin: 0; }
* { box-sizing: border-box; margin: 0; padding: 0; }
html, body { margin: 0; padding: 0; background: #fff; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
body { font-family: "Noto Sans SC", "Microsoft YaHei", "PingFang SC", sans-serif; color: #1B2522; }
.slide { position: relative; width: 1280px; height: 720px; overflow: hidden; page-break-after: always; break-after: page;
  background: radial-gradient(circle at 98% -4%, rgba(201,106,27,.18), transparent 30%), radial-gradient(circle at -2% 104%, rgba(26,127,118,.15), transparent 34%), linear-gradient(160deg, #FAF6EE 0%, #F4F0E6 55%, #EEE9DB 100%); }
.slide:last-child { page-break-after: auto; break-after: auto; }
.slide::before { content: ""; position: absolute; inset: 0; background-image: radial-gradient(rgba(13,79,74,.11) 1.2px, transparent 1.2px); background-size: 28px 28px; opacity: .45; }
.slide.dark { color: #FFFDF8; background: radial-gradient(circle at 88% 4%, rgba(201,106,27,.32), transparent 36%), radial-gradient(circle at 4% 98%, rgba(26,127,118,.42), transparent 42%), linear-gradient(150deg, #0B403C 0%, #0D4F4A 54%, #123B38 100%); }
.slide.dark::before { background-image: radial-gradient(rgba(255,253,248,.16) 1.2px, transparent 1.2px); opacity: .35; }
.pad { position: absolute; inset: 0; padding: 32px 50px 42px; display: flex; flex-direction: column; }
.top { display: flex; justify-content: space-between; align-items: center; flex: 0 0 auto; }
.brand-row { display: flex; align-items: center; gap: 11px; }
.brand-mark { width: 38px; height: 38px; border-radius: 11px; background: #0D4F4A; color: #FFFDF8; display: flex; align-items: center; justify-content: center; font-weight: 900; font-size: 18px; }
.dark .brand-mark { background: #C96A1B; }
.brand-name { font-size: 17px; font-weight: 900; color: #0D4F4A; line-height: 1.2; }
.brand-sub { font-size: 10.5px; color: #5F6B66; letter-spacing: .06em; margin-top: 2px; }
.dark .brand-name { color: #FFFDF8; } .dark .brand-sub { color: rgba(255,253,248,.62); }
.top-right { display: flex; align-items: center; gap: 14px; }
.kicker-pill { padding: 6px 13px; border-radius: 999px; background: rgba(201,106,27,.14); color: #C96A1B; font-size: 10.5px; font-weight: 800; letter-spacing: .1em; white-space: nowrap; }
.dark .kicker-pill { background: rgba(255,253,248,.1); color: #F3C58A; }
.page-no { font-family: Georgia, "Times New Roman", serif; font-size: 14px; font-weight: 700; color: #0D4F4A; letter-spacing: .06em; }
.dark .page-no { color: rgba(255,253,248,.7); }
.content { flex: 1; min-height: 0; display: flex; flex-direction: column; padding-top: 14px; }
.body { flex: 1; min-height: 0; display: flex; flex-direction: column; justify-content: center; padding-bottom: 6px; }
.body .features-grid, .body .proof-grid { flex: 0 0 auto; }
.eyebrow { font-size: 10.5px; font-weight: 800; letter-spacing: .16em; color: #C96A1B; margin: 2px 0 4px; }
.title { font-size: 35px; line-height: 1.22; font-weight: 900; color: #0D4F4A; letter-spacing: .01em; margin-bottom: 16px; }
.dark .title { color: #FFFDF8; }
.title .accent { color: #C96A1B; }
.foot { position: absolute; left: 50px; right: 50px; bottom: 15px; display: flex; justify-content: space-between; gap: 20px; font-size: 9.5px; color: #5F6B66; letter-spacing: .02em; z-index: 3; }
.dark .foot { color: rgba(255,253,248,.55); }
.grow { flex: 1; min-height: 0; }

/* cover */
.cover-grid { flex: 1; display: grid; grid-template-columns: 1.05fr .95fr; gap: 36px; align-items: center; }
.cover-title { font-size: 84px; line-height: 1.05; font-weight: 900; color: #FFFDF8; letter-spacing: .03em; margin: 14px 0 16px; }
.cover-sub { font-size: 25px; line-height: 1.45; font-weight: 800; color: #FFFDF8; }
.cover-desc { margin-top: 10px; font-size: 14px; color: rgba(255,253,248,.72); letter-spacing: .04em; }
.cover-chips { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 22px; }
.cover-chip { padding: 8px 12px; border-radius: 9px; background: rgba(255,253,248,.1); border: 1px solid rgba(255,253,248,.18); font-size: 12px; font-weight: 700; color: #FFFDF8; }
.cover-stamp { display: inline-flex; align-items: center; gap: 8px; margin-top: 22px; padding: 10px 16px; border-radius: 999px; background: #C96A1B; color: #FFF9F0; font-size: 12.5px; font-weight: 800; }
.cover-phones { position: relative; height: 480px; display: flex; align-items: center; justify-content: center; gap: 14px; }
.cover-phones .ring { position: absolute; border-radius: 50%; border: 1.5px solid rgba(243,197,138,.35); width: 430px; height: 430px; right: 20px; top: 10px; }
.cover-phone { position: relative; z-index: 2; width: 140px; padding: 5px; border-radius: 20px; background: #101B18; box-shadow: 0 18px 34px rgba(0,0,0,.32); }
.cover-phone img { width: 100%; aspect-ratio: 9/16; object-fit: cover; border-radius: 15px; display: block; }
.cover-phone:nth-child(2) { transform: translateY(-16px) rotate(-2deg); }
.cover-phone:nth-child(3) { transform: translateY(10px); }
.cover-phone:nth-child(4) { transform: translateY(-4px) rotate(2deg); }
.cover-ticket { position: absolute; z-index: 3; left: 0; bottom: 2px; width: 348px; padding: 14px 16px; border-radius: 14px; background: #FFFDF8; color: #1B2522; box-shadow: 0 16px 32px rgba(0,0,0,.25); transform: rotate(1.3deg); }
.cover-ticket .tt { display: flex; justify-content: space-between; align-items: center; padding-bottom: 8px; border-bottom: 1px dashed #D7CFC0; font-size: 12.5px; font-weight: 900; color: #0D4F4A; }
.cover-ticket .tt span { padding: 3px 8px; border-radius: 99px; background: #FBF0DF; color: #C96A1B; font-size: 9.5px; }
.cover-ticket .row { display: flex; justify-content: space-between; font-size: 10.5px; color: #44524D; padding-top: 6px; }
.cover-ticket .row b { color: #0D4F4A; }

/* generic cards */
.cards3 { display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px; }
.card { background: rgba(255,253,248,.94); border: 1px solid #DCD5C7; border-top: 5px solid #1A7F76; border-radius: 15px; padding: 18px 20px 16px; display: flex; flex-direction: column; }
.card:nth-child(2) { border-top-color: #C96A1B; } .card:nth-child(3) { border-top-color: #0D4F4A; }
.card .no { font-family: Georgia, serif; font-size: 17px; font-weight: 700; color: #C96A1B; }
.card h3 { font-size: 20px; line-height: 1.3; font-weight: 900; color: #0D4F4A; margin: 7px 0 8px; }
.card p { font-size: 12.5px; line-height: 1.62; color: #44524D; }
.card .tag { display: inline-block; margin-top: auto; padding-top: 10px; font-size: 10.5px; font-weight: 800; color: #C96A1B; letter-spacing: .04em; }
.band { margin-top: 14px; padding: 13px 18px; border-radius: 12px; background: #0D4F4A; color: #FFFDF8; font-size: 14px; font-weight: 800; display: flex; align-items: center; gap: 10px; }
.band b { color: #F3C58A; }
.band.amber { background: #FBF0DF; border: 1px solid #E9CCA7; color: #5B3A20; }
.band.amber b { color: #C96A1B; }

/* pain */
.pain-card .big { font-size: 46px; font-weight: 900; color: #C96A1B; line-height: 1.1; margin: 2px 0 6px; }
.pain-card h3 { font-size: 19px; margin: 0 0 10px; }
.pain-card ul { list-style: none; display: grid; gap: 9px; }
.pain-card li { position: relative; padding-left: 13px; font-size: 12px; line-height: 1.6; color: #44524D; }
.pain-card li::before { content: ""; position: absolute; left: 0; top: 8px; width: 5px; height: 5px; border-radius: 50%; background: #C96A1B; }

/* features */
.features-grid { display: grid; grid-template-columns: 1.02fr .98fr; gap: 22px; align-items: stretch; flex: 1; min-height: 0; }
.feat-list { display: grid; gap: 9px; align-content: start; }
.feat { display: flex; gap: 12px; align-items: flex-start; padding: 10px 13px; border-radius: 12px; background: rgba(255,253,248,.92); border: 1px solid #DCD5C7; }
.feat .n { flex: 0 0 auto; width: 30px; height: 30px; border-radius: 9px; background: #DCEBE7; color: #0D4F4A; display: flex; align-items: center; justify-content: center; font-family: Georgia, serif; font-size: 11px; font-weight: 700; margin-top: 1px; }
.feat h4 { font-size: 14px; font-weight: 900; color: #0D4F4A; margin-bottom: 1px; }
.feat p { font-size: 11px; line-height: 1.5; color: #44524D; }
.feat-side { display: flex; flex-direction: column; gap: 10px; min-height: 0; }
.shot-frame { border-radius: 13px; overflow: hidden; border: 1px solid #CFC7B7; box-shadow: 0 12px 28px rgba(27,37,34,.10); background: #fff; }
.shot-frame img { width: 100%; display: block; }
.side-badges { display: grid; gap: 5px; }
.side-badges span { font-size: 10.5px; line-height: 1.5; padding: 6px 10px; border-radius: 8px; background: rgba(13,79,74,.07); color: #35504B; font-weight: 600; }

/* workflow */
.steps7 { display: grid; grid-template-columns: repeat(7, 1fr); gap: 9px; margin-top: 4px; }
.wstep { position: relative; background: rgba(255,253,248,.94); border: 1px solid #DCD5C7; border-top: 5px solid #1A7F76; border-radius: 12px; padding: 12px 11px 11px; min-height: 188px; display: flex; flex-direction: column; }
.wstep:nth-child(2n) { border-top-color: #C96A1B; } .wstep:nth-child(4n) { border-top-color: #0D4F4A; }
.wstep .no { font-family: Georgia, serif; font-size: 12px; font-weight: 700; color: #C96A1B; }
.wstep .short { font-size: 29px; font-weight: 900; color: #0D4F4A; line-height: 1.15; margin-top: 10px; letter-spacing: .03em; }
.wstep .name { font-size: 13px; font-weight: 800; color: #34423E; margin-top: 5px; }
.wstep .desc { font-size: 10px; line-height: 1.45; color: #5F6B66; margin-top: 6px; }
.stats4 { display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; margin-top: 14px; }
.stat { background: rgba(13,79,74,.06); border: 1px solid rgba(13,79,74,.1); border-radius: 11px; padding: 11px 14px; display: flex; align-items: baseline; gap: 10px; }
.stat b { font-family: Georgia, serif; font-size: 26px; color: #C96A1B; white-space: nowrap; line-height: 1; }
.stat span { font-size: 11px; font-weight: 700; color: #0D4F4A; line-height: 1.4; }
.stat.primary { background: #0D4F4A; border-color: #0D4F4A; } .stat.primary b { color: #F3C58A; } .stat.primary span { color: #FFFDF8; }
.mini-note { margin-top: 10px; font-size: 10.5px; line-height: 1.55; color: #6B4A2C; background: #FBF0DF; border: 1px solid #E9CCA7; border-radius: 9px; padding: 8px 12px; }

/* proof */
.kpis4 { display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; }
.kpi { background: rgba(255,253,248,.94); border: 1px solid #DCD5C7; border-left: 4px solid #1A7F76; border-radius: 11px; padding: 9px 13px 9px; }
.kpi.amber { border-left-color: #C96A1B; }
.kpi .lab { font-size: 9.5px; font-weight: 800; letter-spacing: .1em; color: #5F6B66; }
.kpi .val { font-family: Georgia, serif; font-size: 29px; font-weight: 700; color: #0D4F4A; line-height: 1.15; margin-top: 2px; }
.kpi.amber .val { color: #C96A1B; }
.kpi .val small { font-family: inherit; font-size: 13px; }
.kpi .sub { font-size: 9.5px; line-height: 1.4; color: #5F6B66; margin-top: 2px; }
.proof-grid { display: grid; grid-template-columns: 1.08fr .92fr; gap: 18px; margin-top: 13px; align-items: stretch; flex: 1; min-height: 0; }
.proof-shot { align-self: start; }
.facts { display: grid; gap: 7px; align-content: start; }
.fact { display: grid; grid-template-columns: 48px 1fr; gap: 9px; padding: 8px 11px; border-radius: 10px; background: rgba(255,253,248,.9); border: 1px solid #E5DED1; }
.fact .k { font-size: 10px; font-weight: 800; color: #C96A1B; letter-spacing: .08em; padding-top: 2px; }
.fact .v { font-size: 11.5px; line-height: 1.55; color: #34423E; font-weight: 600; }
.video-badge { display: flex; align-items: center; gap: 10px; margin-top: 8px; padding: 10px 13px; border-radius: 11px; background: #0D4F4A; color: #FFFDF8; }
.video-badge .play { width: 26px; height: 26px; border-radius: 50%; background: #C96A1B; color: #FFF9F0; display: flex; align-items: center; justify-content: center; font-size: 11px; flex: 0 0 auto; }
.video-badge b { display: block; font-size: 12px; } .video-badge span { display: block; font-size: 9.5px; opacity: .72; margin-top: 1px; }
.proof-foot { margin-top: 9px; font-size: 9px; line-height: 1.5; color: #5F6B66; }

/* value */
.value-grid { display: grid; grid-template-columns: 1.06fr .94fr; gap: 20px; align-items: start; }
.cmp { width: 100%; border-collapse: separate; border-spacing: 0; background: rgba(255,253,248,.94); border: 1px solid #DCD5C7; border-radius: 13px; overflow: hidden; }
.cmp th { text-align: left; padding: 10px 12px; font-size: 10.5px; font-weight: 800; color: #0D4F4A; background: #E7F0ED; border-bottom: 1px solid #CFE0DC; }
.cmp th:nth-child(3) { color: #C96A1B; }
.cmp td { padding: 10px 12px; font-size: 11.5px; line-height: 1.45; border-bottom: 1px solid #ECE6DA; color: #44524D; vertical-align: top; }
.cmp tr:last-child td { border-bottom: 0; }
.cmp td:first-child { font-weight: 800; color: #1B2522; white-space: nowrap; }
.cmp td:last-child { font-weight: 800; color: #0D4F4A; background: rgba(220,235,231,.35); }
.pricing { display: grid; gap: 9px; }
.price { background: rgba(255,253,248,.94); border: 1px solid #DCD5C7; border-radius: 12px; padding: 11px 14px; display: flex; align-items: center; gap: 14px; }
.price .name { width: 128px; flex: 0 0 auto; font-size: 13px; font-weight: 900; color: #0D4F4A; }
.price .amt { width: 138px; flex: 0 0 auto; font-family: Georgia, "Microsoft YaHei", serif; font-size: 17px; font-weight: 700; color: #C96A1B; }
.price .desc { font-size: 10px; line-height: 1.45; color: #5F6B66; }
.moat { margin-top: 13px; padding: 11px 15px; border-radius: 11px; background: #0D4F4A; color: #FFFDF8; font-size: 12px; font-weight: 700; }
.moat b { color: #F3C58A; }

/* roadmap */
.phases { display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px; }
.phase { background: rgba(255,253,248,.94); border: 1px solid #DCD5C7; border-top: 5px solid #1A7F76; border-radius: 15px; padding: 16px 18px 14px; display: flex; flex-direction: column; min-height: 300px; }
.phase:nth-child(2) { border-top-color: #C96A1B; } .phase:nth-child(3) { border-top-color: #0D4F4A; }
.phase .time { display: inline-block; align-self: flex-start; padding: 4px 9px; border-radius: 99px; background: #DCEBE7; color: #0D4F4A; font-size: 10.5px; font-weight: 800; }
.phase h3 { font-size: 19px; font-weight: 900; color: #0D4F4A; margin: 9px 0 9px; }
.phase ul { list-style: none; display: grid; gap: 7px; margin-bottom: 12px; }
.phase li { position: relative; padding-left: 12px; font-size: 11.5px; line-height: 1.55; color: #44524D; }
.phase li::before { content: ""; position: absolute; left: 0; top: 7px; width: 4px; height: 4px; border-radius: 50%; background: #C96A1B; }
.phase .goal { margin-top: auto; padding-top: 9px; border-top: 1px dashed #DCD5C7; font-size: 11px; font-weight: 800; color: #C96A1B; }
.ask { margin-top: 13px; padding: 10px 15px; border-radius: 11px; background: #FBF0DF; border: 1px solid #E9CCA7; font-size: 12px; color: #5B3A20; }
.ask b { color: #C96A1B; }
.closing { margin-top: 11px; font-size: 17px; font-weight: 900; color: #0D4F4A; text-align: center; }

/* scorecard */
.score-grid { display: grid; grid-template-columns: 1.12fr .88fr; gap: 20px; align-items: start; }
.dimbox { background: rgba(255,253,248,.94); border: 1px solid #DCD5C7; border-radius: 13px; padding: 12px 15px; display: grid; gap: 7px; }
.dimrow { display: grid; grid-template-columns: 78px 1fr 48px; gap: 9px; align-items: center; }
.dimrow .l { font-size: 11.5px; font-weight: 800; color: #34423E; }
.dimrow .track { height: 7px; border-radius: 99px; background: #E9E3D7; overflow: hidden; }
.dimrow .fill { height: 100%; border-radius: 99px; background: linear-gradient(90deg, #0D4F4A, #1A7F76); }
.dimrow .s { font-family: Georgia, serif; font-size: 12px; font-weight: 700; color: #0D4F4A; text-align: right; }
.spec-line { margin-top: 9px; padding: 8px 12px; border-radius: 9px; background: #DCEBE7; color: #0D4F4A; font-size: 11px; font-weight: 700; }
.two-notes { display: grid; gap: 11px; }
.note-card { background: rgba(255,253,248,.94); border: 1px solid #DCD5C7; border-radius: 13px; padding: 13px 15px; }
.note-card h4 { font-size: 13px; font-weight: 900; margin-bottom: 7px; color: #0D4F4A; }
.note-card.todo h4 { color: #C96A1B; }
.note-card ul { list-style: none; display: grid; gap: 6px; }
.note-card li { position: relative; padding-left: 12px; font-size: 10.8px; line-height: 1.55; color: #44524D; }
.note-card li::before { content: "✓"; position: absolute; left: 0; top: 0; font-size: 9px; color: #1A7F76; font-weight: 900; }
.note-card.todo li::before { content: "→"; color: #C96A1B; }

/* architecture */
.flow6 { display: grid; grid-template-columns: repeat(6, 1fr); gap: 10px; }
.fbox { background: rgba(255,253,248,.94); border: 1px solid #DCD5C7; border-top: 4px solid #1A7F76; border-radius: 11px; padding: 11px 10px; min-height: 78px; display: flex; flex-direction: column; justify-content: center; }
.fbox:nth-child(2n) { border-top-color: #C96A1B; }
.fbox .n { font-family: Georgia, serif; font-size: 10px; color: #C96A1B; font-weight: 700; margin-bottom: 3px; }
.fbox .t { font-size: 11.5px; font-weight: 800; color: #0D4F4A; line-height: 1.4; white-space: pre-line; }
.arch-grid { display: grid; grid-template-columns: .9fr 1.1fr; gap: 16px; margin-top: 13px; }
.arch-card { background: rgba(255,253,248,.94); border: 1px solid #DCD5C7; border-radius: 13px; padding: 13px 15px; }
.arch-card h4 { font-size: 13px; font-weight: 900; color: #0D4F4A; margin-bottom: 7px; }
.arch-card ul { list-style: none; display: grid; gap: 7px; }
.arch-card li { position: relative; padding-left: 12px; font-size: 10.8px; line-height: 1.58; color: #44524D; }
.arch-card li::before { content: ""; position: absolute; left: 0; top: 7px; width: 4px; height: 4px; border-radius: 50%; background: #C96A1B; }
.arch-card.license { background: #FBF0DF; border-color: #E9CCA7; }
.arch-card.license h4 { color: #8B4A12; }
.arch-card.license li::before { background: #C96A1B; }
"""


def _foot(default: str = "一人成军 · AI 新媒体内容自动化工作台") -> str:
    return default


def _shell(slide: dict[str, Any], content_html: str, dark: bool = False) -> str:
    return f"""
    <section class="slide {'dark' if dark else ''}">
      <div class="pad">
        <div class="top">
          <div class="brand-row"><span class="brand-mark">一</span><div><div class="brand-name">一人成军 · 路演</div><div class="brand-sub">AI 新媒体内容自动化工作台</div></div></div>
          <div class="top-right"><span class="kicker-pill">{html.escape(slide['kicker'])}</span><span class="page-no">{slide['no']:02d} / 10</span></div>
        </div>
        {content_html}
        <div class="foot"><span>演示数据 · 人工基线为示例值</span><span>真实发布后的完播与咨询待 7 天回填 · 不伪造效果</span></div>
      </div>
    </section>"""


def _title_block(slide: dict[str, Any]) -> str:
    return f'<div class="eyebrow">{html.escape(slide["kicker"])}</div><h1 class="title">{html.escape(slide["title"])}</h1><div class="body">'


def build_deck_html(ctx: dict[str, Any], slides: list[dict[str, Any]], images: dict[str, Any]) -> str:
    parts: list[str] = []
    for s in slides:
        t = s["type"]
        if t == "cover":
            phones = "".join(f'<div class="cover-phone"><img src="{uri}" alt=""></div>' for uri in images["frame_uris"])
            meta = "".join(f'<span class="cover-chip">{html.escape(x)}</span>' for x in s["meta"])
            c = f"""
            <div class="cover-grid">
              <div>
                <div class="eyebrow">{html.escape(s['kicker'])}</div>
                <div class="cover-title">{html.escape(s['title'])}</div>
                <div class="cover-sub">{html.escape(s['subtitle'])}</div>
                <div class="cover-desc">{html.escape(s['desc'])}</div>
                <div class="cover-chips">{meta}</div>
                <div class="cover-stamp">✦ {html.escape(s['stamp'])}</div>
              </div>
              <div class="cover-phones"><div class="ring"></div>{phones}
                <div class="cover-ticket"><div class="tt">本次运行 · 一次交付<span>一键生成</span></div>
                  <div class="row"><b>策略卡 + 3 标题 + 脚本 + 6 镜分镜</b><span>内容资产</span></div>
                  <div class="row"><b>9:16 成片 + 16:9 复盘视频</b><span>双视频</span></div>
                  <div class="row"><b>8 维质检 + 规格 + 效率对照</b><span>验证报告</span></div>
                </div>
              </div>
            </div>"""
            parts.append(_shell(s, c, dark=True))
        elif t == "users":
            cards = "".join(f'<div class="card"><div class="no">{html.escape(c["no"])}</div><h3>{html.escape(c["title"])}</h3><p>{html.escape(c["desc"])}</p><span class="tag">{html.escape(c["tag"])}</span></div>' for c in s["cards"])
            c = f'<div class="content">{_title_block(s)}<div class="cards3 grow" style="align-content:center;">{cards}</div><div class="band"><b>为什么是现在：</b>{html.escape(s["band"].split("：", 1)[-1])}</div></div></div>'
            parts.append(_shell(s, c))
        elif t == "pain":
            cards = ""
            for g in s["groups"]:
                lis = "".join(f"<li>{html.escape(i)}</li>" for i in g["items"])
                cards += f'<div class="card pain-card"><div class="big">{html.escape(g["key"])}</div><h3>{html.escape(g["title"])}</h3><ul>{lis}</ul></div>'
            c = f'<div class="content">{_title_block(s)}<div class="cards3 grow" style="align-content:center;">{cards}</div><div class="band amber"><b>真正的瓶颈：</b>{html.escape(s["band"].split("：", 1)[-1])}</div></div></div>'
            parts.append(_shell(s, c))
        elif t == "features":
            feats = "".join(f'<div class="feat"><div class="n">{html.escape(it["no"])}</div><div><h4>{html.escape(it["title"])}</h4><p>{html.escape(it["desc"])}</p></div></div>' for it in s["items"])
            badges = "".join(f"<span>{html.escape(b)}</span>" for b in s["badges"])
            c = f"""<div class="content">{_title_block(s)}
              <div class="features-grid">
                <div class="feat-list">{feats}</div>
                <div class="feat-side"><div class="shot-frame"><img src="{images['overview_uri']}" alt="workbench screenshot"></div><div class="side-badges">{badges}</div></div>
              </div></div></div>"""
            parts.append(_shell(s, c))
        elif t == "workflow":
            steps = "".join(f'<div class="wstep"><div class="no">{st["no"]}</div><div class="short">{html.escape(st["short"])}</div><div class="name">{html.escape(st["name"])}</div><div class="desc">{html.escape(st["desc"])}</div></div>' for st in s["steps"])
            stats = "".join(f'<div class="stat {"primary" if i == 1 else ""}"><b>{html.escape(st["v"])}</b><span>{html.escape(st["l"])}</span></div>' for i, st in enumerate(s["stats"]))
            c = f'<div class="content">{_title_block(s)}<div class="steps7">{steps}</div><div class="stats4">{stats}</div><div class="mini-note">{html.escape(s["note"])}</div></div></div>'
            parts.append(_shell(s, c))
        elif t == "proof":
            kpis = "".join(f'<div class="kpi {"amber" if i == 0 else ""}"><div class="lab">{html.escape(k["label"])}</div><div class="val">{html.escape(k["v"])}<small>{html.escape(k["unit"])}</small></div><div class="sub">{html.escape(k["sub"])}</div></div>' for i, k in enumerate(s["kpis"]))
            facts = "".join(f'<div class="fact"><div class="k">{html.escape(k)}</div><div class="v">{html.escape(v)}</div></div>' for k, v in s["facts"])
            c = f"""<div class="content">{_title_block(s)}
              <div class="kpis4">{kpis}</div>
              <div class="proof-grid">
                <div class="shot-frame proof-shot"><img src="{images['validation_uri']}" alt="validation screenshot"></div>
                <div><div class="facts">{facts}</div>
                  <div class="video-badge"><div class="play">▶</div><div><b>播放 16:9 案例复盘视频 · 2:50</b><span>视频里的数字与这页、验证报告来自同一份 run.json</span></div></div>
                </div>
              </div>
              <div class="proof-foot">{html.escape(s['footnote'])}</div></div></div>"""
            parts.append(_shell(s, c))
        elif t == "value":
            headers = "".join(f"<th>{html.escape(h)}</th>" for h in s["compare"]["headers"])
            rows = "".join("<tr>" + "".join(f"<td>{html.escape(c)}</td>" for c in row) + "</tr>" for row in s["compare"]["rows"])
            prices = "".join(f'<div class="price"><div class="name">{html.escape(p["name"])}</div><div class="amt">{html.escape(p["price"])}</div><div class="desc">{html.escape(p["desc"])}</div></div>' for p in s["pricing"])
            c = f"""<div class="content">{_title_block(s)}
              <div class="value-grid">
                <div><table class="cmp"><thead><tr>{headers}</tr></thead><tbody>{rows}</tbody></table>
                  <div class="moat"><b>壁垒：</b>{html.escape(s['moat'].split('：',1)[-1])}</div></div>
                <div class="pricing">{prices}</div>
              </div></div></div>"""
            parts.append(_shell(s, c))
        elif t == "roadmap":
            phases = ""
            for p in s["phases"]:
                lis = "".join(f"<li>{html.escape(x)}</li>" for x in p["items"])
                phases += f'<div class="phase"><span class="time">{html.escape(p["time"])}</span><h3>{html.escape(p["name"])}</h3><ul>{lis}</ul><div class="goal">阶段目标：{html.escape(p["goal"])}</div></div>'
            c = f"""<div class="content">{_title_block(s)}
              <div class="phases">{phases}</div>
              <div class="ask"><b>需要的资源：</b>{html.escape(' / '.join(s['ask']))}</div>
              <div class="closing">“{html.escape(s['closing'])}”</div></div></div>"""
            parts.append(_shell(s, c))
        elif t == "scorecard":
            dims = ""
            for d in s["dims"]:
                pct = (float(d[1]) / float(d[2] or 1)) * 100
                dims += f'<div class="dimrow"><div class="l">{html.escape(d[0])}</div><div class="track"><div class="fill" style="width:{pct:.1f}%"></div></div><div class="s">{d[1]}/{d[2]}</div></div>'
            done = "".join(f"<li>{html.escape(x)}</li>" for x in s["done"])
            todo = "".join(f"<li>{html.escape(x)}</li>" for x in s["todo"])
            c = f"""<div class="content">{_title_block(s)}
              <div class="score-grid">
                <div><div class="dimbox">{dims}</div><div class="spec-line">{html.escape(s['specs_line'])}</div></div>
                <div class="two-notes"><div class="note-card"><h4>已完成（可当场演示）</h4><ul>{done}</ul></div><div class="note-card todo"><h4>未完成 / 待验证（不造假）</h4><ul>{todo}</ul></div></div>
              </div></div></div>"""
            parts.append(_shell(s, c))
        elif t == "architecture":
            boxes = "".join(f'<div class="fbox"><div class="n">{i:02d}</div><div class="t">{html.escape(x)}</div></div>' for i, x in enumerate(s["flow"], start=1))
            stack = "".join(f"<li>{html.escape(x)}</li>" for x in s["stack"])
            c = f"""<div class="content">{_title_block(s)}
              <div class="flow6">{boxes}</div>
              <div class="arch-grid">
                <div class="arch-card"><h4>技术栈：轻量、可本地运行</h4><ul>{stack}</ul></div>
                <div class="arch-card license"><h4>许可与开源借鉴边界</h4><ul><li>{html.escape(s['license'])}</li></ul></div>
              </div></div></div>"""
            parts.append(_shell(s, c))
    html_doc = f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="UTF-8"><title>一人成军 · 路演 PPT</title><style>{CSS}</style></head><body>{''.join(parts)}</body></html>"""
    return html_doc


def build_pdf_from_html(html_doc: str, pdf_path: Path, tmp: Path, ctx: dict[str, Any]) -> None:
    html_path = tmp / "deck.html"
    html_path.write_text(html_doc, encoding="utf-8")
    browser = find_browser({"video": {"browser_path": ""}})
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        browser, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
        f"--print-to-pdf={pdf_path.resolve()}", "--no-pdf-header-footer", "--print-to-pdf-no-header",
        "--virtual-time-budget=5000", html_path.resolve().as_uri(),
    ]
    _run(cmd, timeout=120)


# ===========================================================================
# PPTX generation
# ===========================================================================
def rgb(hex_value: str) -> RGBColor:
    return RGBColor.from_string(hex_value)


def set_run_font(run, size: float, color: str, bold: bool = False, name: str = FONT, italic: bool = False) -> None:
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = rgb(color)
    run.font.name = name
    rpr = run._r.get_or_add_rPr()
    ea = rpr.find(qn("a:ea"))
    if ea is None:
        ea = etree.SubElement(rpr, qn("a:ea"))
    ea.set("typeface", name)


def add_text(slide, x: float, y: float, w: float, h: float, lines: Any, size: float = 14, color: str = INK, bold: bool = False,
             align=PP_ALIGN.LEFT, valign=MSO_ANCHOR.TOP, line_spacing: float = 1.15, space_after: float = 0, margins: float = 0.0,
             font: str = FONT, italic: bool = False):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = Inches(margins)
    tf.vertical_anchor = valign
    if isinstance(lines, str):
        lines = [lines]
    first = True
    for item in lines:
        if isinstance(item, tuple):
            text, opts = item
        else:
            text, opts = item, {}
        p = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        p.alignment = opts.get("align", align)
        p.line_spacing = opts.get("line_spacing", line_spacing)
        p.space_after = Pt(opts.get("space_after", space_after))
        p.space_before = Pt(opts.get("space_before", 0))
        if isinstance(text, list):
            for part in text:
                if isinstance(part, tuple):
                    run = p.add_run(); run.text = str(part[0])
                    set_run_font(run, part[1] if len(part) > 1 else opts.get("size", size), part[2] if len(part) > 2 else opts.get("color", color), part[3] if len(part) > 3 else opts.get("bold", bold), font, opts.get("italic", italic))
                else:
                    run = p.add_run(); run.text = str(part)
                    set_run_font(run, opts.get("size", size), opts.get("color", color), opts.get("bold", bold), font, opts.get("italic", italic))
        else:
            run = p.add_run(); run.text = str(text)
            set_run_font(run, opts.get("size", size), opts.get("color", color), opts.get("bold", bold), font, opts.get("italic", italic))
    return box


def add_rect(slide, x: float, y: float, w: float, h: float, fill: str | None, line: str | None = None, radius: bool = True, line_width: float = 0.9, shape=MSO_SHAPE.ROUNDED_RECTANGLE):
    shp = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if fill:
        shp.fill.solid(); shp.fill.fore_color.rgb = rgb(fill)
    else:
        shp.fill.background()
    if line:
        shp.line.color.rgb = rgb(line); shp.line.width = Pt(line_width)
    else:
        shp.line.fill.background()
    if radius and shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        try:
            shp.adjustments[0] = 0.08
        except Exception:
            pass
    shp.shadow.inherit = False
    shp.text_frame.text = ""
    return shp


def add_pill(slide, x: float, y: float, w: float, h: float, text: str, fill: str, color: str, size: float = 9.5, bold: bool = True):
    shp = add_rect(slide, x, y, w, h, fill, None)
    tf = shp.text_frame
    tf.margin_left = tf.margin_right = Inches(0.05); tf.margin_top = tf.margin_bottom = Inches(0.01)
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]; p.alignment = PP_ALIGN.CENTER
    run = p.add_run(); run.text = text; set_run_font(run, size, color, bold)
    return shp


def add_bg(slide, color: str, dark: bool = False):
    add_rect(slide, 0, 0, 13.333, 7.5, color, None, radius=False, shape=MSO_SHAPE.RECTANGLE)
    if dark:
        # subtle decorative rings
        ring = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(9.1), Inches(-1.2), Inches(5.2), Inches(5.2))
        ring.fill.background(); ring.line.color.rgb = rgb("2D6A63"); ring.line.width = Pt(1.2)
        ring2 = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(10.1), Inches(-0.2), Inches(3.2), Inches(3.2))
        ring2.fill.background(); ring2.line.color.rgb = rgb("8A5A2E"); ring2.line.width = Pt(1.0)


def add_header(slide, s: dict[str, Any], dark: bool = False):
    mark_fill = AMBER if dark else TEAL
    add_rect(slide, 0.5, 0.32, 0.38, 0.38, mark_fill, None)
    add_text(slide, 0.5, 0.32, 0.38, 0.38, "一", 14, CREAM, True, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
    add_text(slide, 0.98, 0.29, 3.6, 0.24, "一人成军 · 路演", 13, CREAM if dark else TEAL, True)
    add_text(slide, 0.98, 0.51, 3.8, 0.2, "AI 新媒体内容自动化工作台", 7.5, "C9D8D4" if dark else MUTED)
    # kicker pill
    pill_fill = "1C4E49" if dark else AMBER_SOFT
    pill_color = "F3C58A" if dark else AMBER
    add_pill(slide, 9.45, 0.34, 2.55, 0.32, s["kicker"], pill_fill, pill_color, 8.2)
    add_text(slide, 12.08, 0.37, 0.77, 0.26, f"{s['no']:02d} / 10", 9.5, CREAM if dark else TEAL, True, align=PP_ALIGN.RIGHT, font="Georgia")


def add_footer(slide, dark: bool = False, text: str = "演示数据 · 人工基线为示例值"):
    color = "8FB3AD" if dark else "7A8580"
    add_text(slide, 0.5, 7.18, 5.8, 0.2, text, 7.2, color)
    add_text(slide, 6.2, 7.18, 6.63, 0.2, "真实发布后的完播与咨询待 7 天回填 · 不伪造效果", 7.2, color, align=PP_ALIGN.RIGHT)


def add_title(slide, s: dict[str, Any], y: float = 0.9, dark: bool = False, size: float = 25.5, w: float = 12.2):
    add_text(slide, 0.5, y, w, 0.22, s["kicker"], 8, "F3C58A" if dark else AMBER, True)
    add_text(slide, 0.5, y + 0.22, w, 0.94, s["title"], size, CREAM if dark else TEAL, True, line_spacing=1.12)
    return y + 1.16


def add_picture_fill(slide, img: Path, x: float, y: float, w: float, h: float):
    slide.shapes.add_picture(str(img), Inches(x), Inches(y), width=Inches(w), height=Inches(h))


def build_pptx(ctx: dict[str, Any], slides: list[dict[str, Any]], images: dict[str, Any], out_path: Path) -> None:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    for s in slides:
        slide = prs.slides.add_slide(blank)
        t = s["type"]
        if t == "cover":
            add_bg(slide, TEAL, dark=True)
            add_header(slide, s, dark=True)
            add_text(slide, 0.62, 1.35, 6.4, 0.28, s["kicker"], 9.5, "F3C58A", True)
            add_text(slide, 0.58, 1.7, 6.7, 1.25, s["title"], 60, CREAM, True, line_spacing=1.0)
            add_text(slide, 0.62, 3.02, 6.5, 0.9, s["subtitle"], 21, CREAM, True, line_spacing=1.25)
            add_text(slide, 0.62, 3.92, 6.4, 0.3, s["desc"], 11.5, "B8D0CB")
            x = 0.62
            for m in s["meta"]:
                w = 0.16 * len(m) + 0.35
                add_pill(slide, x, 4.5, w, 0.42, m, "184B46", CREAM, 9.5)
                x += w + 0.12
            add_pill(slide, 0.62, 5.25, 3.35, 0.46, "✦ " + s["stamp"], AMBER, "FFF9F0", 10.5)
            # phones
            pos = [(7.75, 1.55, -2), (9.28, 1.2, 0), (10.8, 1.45, 2)]
            for i, (px, py, rot) in enumerate(pos):
                back = add_rect(slide, px - 0.04, py - 0.04, 1.82, 3.7, "101B18", None)
                pic = slide.shapes.add_picture(str(images["frames"][i]), Inches(px), Inches(py), width=Inches(1.74), height=Inches(3.1))
                pic.rotation = rot
            # ticket
            add_rect(slide, 8.05, 5.35, 4.7, 1.25, CARD, None)
            add_text(slide, 8.22, 5.45, 3.0, 0.24, "本次运行 · 一次交付", 11, TEAL, True)
            add_pill(slide, 11.65, 5.48, 0.95, 0.26, "一键生成", AMBER_SOFT, AMBER, 8)
            add_text(slide, 8.22, 5.78, 4.4, 0.68, [
                [("策略卡 · 3 标题 · 脚本 · 6 镜分镜 · 9:16 成片 · 16:9 复盘 · 验证报告", 8.8, "44524D")],
                [("所有数字来自同一次真实运行", 8.2, AMBER, True)],
            ], 8.8, "44524D", line_spacing=1.25, space_after=2)
            add_footer(slide, dark=True)

        elif t == "users":
            add_bg(slide, PAPER); add_header(slide, s); y = add_title(slide, s)
            cw = 3.86; gap = 0.26
            for i, c in enumerate(s["cards"]):
                x = 0.5 + i * (cw + gap)
                add_rect(slide, x, y + 0.05, cw, 3.05, CARD, LINE)
                add_rect(slide, x, y + 0.05, cw, 0.08, [TEAL2, AMBER, TEAL][i], None, radius=False, shape=MSO_SHAPE.RECTANGLE)
                add_text(slide, x + 0.24, y + 0.27, 1.0, 0.3, c["no"], 16, AMBER, True, font="Georgia")
                add_text(slide, x + 0.24, y + 0.68, cw - 0.48, 0.72, c["title"], 15.5, TEAL, True, line_spacing=1.18)
                add_text(slide, x + 0.24, y + 1.5, cw - 0.48, 1.05, c["desc"], 10.5, "44524D", line_spacing=1.48)
                add_text(slide, x + 0.24, y + 2.65, cw - 0.48, 0.24, c["tag"], 9, AMBER, True)
            add_rect(slide, 0.5, y + 3.33, 12.33, 0.62, TEAL, None)
            add_text(slide, 0.72, y + 3.45, 11.95, 0.36, [[("为什么是现在：", 12, "F3C58A", True), (s["band"].split("：", 1)[-1], 12, CREAM, True)]], 12, CREAM, True, valign=MSO_ANCHOR.MIDDLE)
            add_footer(slide)

        elif t == "pain":
            add_bg(slide, PAPER); add_header(slide, s); y = add_title(slide, s)
            cw = 3.86; gap = 0.26
            for i, g in enumerate(s["groups"]):
                x = 0.5 + i * (cw + gap)
                add_rect(slide, x, y + 0.05, cw, 3.25, CARD, LINE)
                add_rect(slide, x, y + 0.05, cw, 0.08, [AMBER, TEAL2, TEAL][i], None, radius=False, shape=MSO_SHAPE.RECTANGLE)
                add_text(slide, x + 0.24, y + 0.22, cw - 0.48, 0.7, g["key"], 33, AMBER, True)
                add_text(slide, x + 0.24, y + 1.0, cw - 0.48, 0.32, g["title"], 14.5, TEAL, True)
                add_text(slide, x + 0.24, y + 1.46, cw - 0.48, 1.6, ["• " + it for it in g["items"]], 10.3, "44524D", line_spacing=1.45, space_after=7)
            add_rect(slide, 0.5, y + 3.55, 12.33, 0.58, AMBER_SOFT, AMBER_LINE)
            add_text(slide, 0.72, y + 3.66, 11.95, 0.3, [[("真正的瓶颈：", 12, AMBER, True), (s["band"].split("：", 1)[-1], 12, "5B3A20", True)]], 12, "5B3A20", True, valign=MSO_ANCHOR.MIDDLE)
            add_footer(slide)

        elif t == "features":
            add_bg(slide, PAPER); add_header(slide, s); y = add_title(slide, s)
            lx, lw = 0.5, 6.25
            row_h, gap = 0.82, 0.09
            for i, it in enumerate(s["items"]):
                ry = y + 0.02 + i * (row_h + gap)
                add_rect(slide, lx, ry, lw, row_h, CARD, LINE)
                add_rect(slide, lx + 0.14, ry + 0.17, 0.42, 0.42, TEAL3, None)
                add_text(slide, lx + 0.14, ry + 0.22, 0.42, 0.26, it["no"], 9.5, TEAL, True, align=PP_ALIGN.CENTER, font="Georgia")
                add_text(slide, lx + 0.7, ry + 0.1, lw - 0.85, 0.28, it["title"], 11.8, TEAL, True)
                add_text(slide, lx + 0.7, ry + 0.39, lw - 0.85, 0.36, it["desc"], 8.8, "44524D", line_spacing=1.3)
            rx, rw = 7.02, 5.8
            add_picture_fill(slide, images["overview"], rx, y + 0.02, rw, rw / 1.5)
            badges_y = y + 0.02 + rw / 1.5 + 0.14
            for i, b in enumerate(s["badges"]):
                add_rect(slide, rx, badges_y + i * 0.4, rw, 0.34, "EAF3F0", None)
                add_text(slide, rx + 0.12, badges_y + i * 0.4 + 0.07, rw - 0.24, 0.25, b, 8.6, "35504B", True)
            add_footer(slide)

        elif t == "workflow":
            add_bg(slide, PAPER); add_header(slide, s); y = add_title(slide, s)
            n = len(s["steps"]); gap = 0.11; cw = (12.33 - gap * (n - 1)) / n
            for i, st in enumerate(s["steps"]):
                x = 0.5 + i * (cw + gap)
                add_rect(slide, x, y + 0.05, cw, 2.55, CARD, LINE)
                add_rect(slide, x, y + 0.05, cw, 0.07, [TEAL2, AMBER, TEAL][i % 3], None, radius=False, shape=MSO_SHAPE.RECTANGLE)
                add_text(slide, x + 0.11, y + 0.18, 0.5, 0.2, st["no"], 8.5, AMBER, True, font="Georgia")
                add_text(slide, x + 0.11, y + 0.48, cw - 0.2, 0.55, st["short"], 23, TEAL, True)
                add_text(slide, x + 0.11, y + 1.08, cw - 0.2, 0.28, st["name"], 10.8, "34423E", True)
                add_text(slide, x + 0.11, y + 1.42, cw - 0.2, 0.95, st["desc"], 8.2, MUTED, line_spacing=1.32)
            sy = y + 2.78
            sw = (12.33 - 3 * 0.12) / 4
            for i, stat in enumerate(s["stats"]):
                x = 0.5 + i * (sw + 0.12)
                primary = i == 1
                add_rect(slide, x, sy, sw, 0.82, TEAL if primary else "EAF3F0", None if primary else "CFE0DC")
                add_text(slide, x + 0.14, sy + 0.14, 1.2, 0.46, stat["v"], 22, "F3C58A" if primary else AMBER, True, font="Georgia")
                add_text(slide, x + 1.28, sy + 0.16, sw - 1.38, 0.54, stat["l"], 8.8, CREAM if primary else TEAL, True, line_spacing=1.25)
            add_rect(slide, 0.5, sy + 0.98, 12.33, 0.42, AMBER_SOFT, AMBER_LINE)
            add_text(slide, 0.66, sy + 1.06, 12.0, 0.28, s["note"], 8.7, "6B4A2C", True)
            add_footer(slide)

        elif t == "proof":
            add_bg(slide, PAPER); add_header(slide, s); y = add_title(slide, s, size=24.5)
            kw = (12.33 - 3 * 0.11) / 4
            for i, k in enumerate(s["kpis"]):
                x = 0.5 + i * (kw + 0.11)
                add_rect(slide, x, y + 0.02, kw, 0.94, CARD, LINE)
                add_rect(slide, x, y + 0.02, 0.05, 0.94, AMBER if i == 0 else TEAL2, None, radius=False, shape=MSO_SHAPE.RECTANGLE)
                add_text(slide, x + 0.14, y + 0.09, kw - 0.2, 0.2, k["label"], 7.8, MUTED, True)
                add_text(slide, x + 0.14, y + 0.29, kw - 0.2, 0.36, [[(k["v"], 21, AMBER if i == 0 else TEAL, True, "Georgia"), (k["unit"], 10, MUTED, True)]], 12, TEAL, True)
                add_text(slide, x + 0.14, y + 0.68, kw - 0.2, 0.24, k["sub"], 7.4, MUTED)
            gy = y + 1.12
            img_w = 6.3; img_h = img_w / 1.72
            add_picture_fill(slide, images["validation"], 0.5, gy, img_w, img_h)
            rx = 7.02; rw = 5.81
            fy = gy
            for k, v in s["facts"]:
                h = 0.55 if k not in {"交付", "视频"} else 0.7
                add_rect(slide, rx, fy, rw, h, CARD, "E5DED1")
                add_text(slide, rx + 0.12, fy + 0.1, 0.45, 0.22, k, 8.2, AMBER, True)
                add_text(slide, rx + 0.6, fy + 0.07, rw - 0.72, h - 0.1, v, 8.9, "34423E", True, line_spacing=1.35, valign=MSO_ANCHOR.MIDDLE)
                fy += h + 0.07
            add_rect(slide, rx, fy + 0.02, rw, 0.47, TEAL, None)
            add_text(slide, rx + 0.12, fy + 0.09, 0.32, 0.3, "▶", 11, "F3C58A", True, align=PP_ALIGN.CENTER)
            add_text(slide, rx + 0.5, fy + 0.07, rw - 0.6, 0.38, [[("播放 16:9 复盘视频 · 2:50", 10.2, CREAM, True)], [("与这页、验证报告来自同一份 run.json", 7.2, "B8D0CB")]], 10, CREAM, True, line_spacing=1.05)
            add_text(slide, 0.5, 6.94, 12.33, 0.28, s["footnote"], 7.1, MUTED, line_spacing=1.25)
            add_footer(slide)

        elif t == "value":
            add_bg(slide, PAPER); add_header(slide, s); y = add_title(slide, s)
            tx, tw = 0.5, 6.65
            headers = s["compare"]["headers"]; rows = s["compare"]["rows"]
            col_w = [1.42, 2.38, 2.85]
            rh = 0.6
            # header
            add_rect(slide, tx, y + 0.02, tw, 0.5, "E7F0ED", "CFE0DC")
            xx = tx
            for j, h in enumerate(headers):
                add_text(slide, xx + 0.1, y + 0.09, col_w[j] - 0.14, 0.34, h, 8.5, TEAL if j < 2 else AMBER, True, line_spacing=1.1)
                xx += col_w[j]
            for i, row in enumerate(rows):
                ry = y + 0.56 + i * rh
                add_rect(slide, tx, ry, tw, rh, CARD if i % 2 == 0 else "FBF8F1", "ECE6DA")
                add_rect(slide, tx + col_w[0] + col_w[1], ry, col_w[2], rh, "EDF5F2", None, radius=False, shape=MSO_SHAPE.RECTANGLE)
                xx = tx
                for j, c in enumerate(row):
                    add_text(slide, xx + 0.1, ry + 0.11, col_w[j] - 0.14, rh - 0.14, c, 9.2 if j == 0 else 8.8, INK if j == 0 else (TEAL if j == 2 else "44524D"), j != 1, line_spacing=1.25)
                    xx += col_w[j]
            add_rect(slide, tx, y + 3.3, tw, 0.46, TEAL, None)
            add_text(slide, tx + 0.14, y + 3.37, tw - 0.25, 0.3, [[("壁垒：", 9.5, "F3C58A", True), (s["moat"].split("：", 1)[-1], 8.7, CREAM, True)]], 9, CREAM, True)
            rx, rw = 7.3, 5.53
            for i, p in enumerate(s["pricing"]):
                ry = y + 0.02 + i * 1.08
                add_rect(slide, rx, ry, rw, 0.98, CARD, LINE)
                add_text(slide, rx + 0.14, ry + 0.09, 1.9, 0.25, p["name"], 10.0, TEAL, True)
                add_text(slide, rx + 0.14, ry + 0.38, 1.95, 0.34, p["price"], 13.5, AMBER, True)
                add_text(slide, rx + 2.14, ry + 0.13, rw - 2.28, 0.72, p["desc"], 8.2, MUTED, line_spacing=1.42)
            add_footer(slide)

        elif t == "roadmap":
            add_bg(slide, PAPER); add_header(slide, s); y = add_title(slide, s)
            cw = 3.86; gap = 0.26
            for i, p in enumerate(s["phases"]):
                x = 0.5 + i * (cw + gap)
                add_rect(slide, x, y + 0.02, cw, 3.0, CARD, LINE)
                add_rect(slide, x, y + 0.02, cw, 0.07, [TEAL2, AMBER, TEAL][i], None, radius=False, shape=MSO_SHAPE.RECTANGLE)
                add_pill(slide, x + 0.2, y + 0.19, 1.0, 0.28, p["time"], TEAL3, TEAL, 8.2)
                add_text(slide, x + 0.2, y + 0.58, cw - 0.4, 0.34, p["name"], 15.5, TEAL, True)
                add_text(slide, x + 0.2, y + 1.04, cw - 0.4, 1.35, ["• " + it for it in p["items"]], 10.0, "44524D", line_spacing=1.4, space_after=5)
                add_text(slide, x + 0.2, y + 2.62, cw - 0.4, 0.24, "阶段目标：" + p["goal"], 9.3, AMBER, True)
            add_rect(slide, 0.5, y + 3.17, 12.33, 0.47, AMBER_SOFT, AMBER_LINE)
            add_text(slide, 0.68, y + 3.25, 11.98, 0.3, [[("需要的资源：", 9.6, AMBER, True), (" / ".join(s["ask"]), 9.4, "5B3A20", True)]], 9.4, "5B3A20", True)
            add_text(slide, 0.5, y + 3.82, 12.33, 0.42, "“" + s["closing"] + "”", 16.5, TEAL, True, align=PP_ALIGN.CENTER)
            add_footer(slide)

        elif t == "scorecard":
            add_bg(slide, PAPER); add_header(slide, s); y = add_title(slide, s)
            add_rect(slide, 0.5, y + 0.02, 6.85, 3.85, CARD, LINE)
            for i, d in enumerate(s["dims"]):
                ry = y + 0.15 + i * 0.42
                pct = float(d[1]) / float(d[2] or 1)
                add_text(slide, 0.68, ry + 0.02, 1.15, 0.24, d[0], 9.8, "34423E", True)
                add_rect(slide, 1.88, ry + 0.09, 4.45, 0.095, "E9E3D7", None, radius=False, shape=MSO_SHAPE.RECTANGLE)
                add_rect(slide, 1.88, ry + 0.09, 4.45 * pct, 0.095, TEAL2 if pct >= 0.85 else AMBER, None, radius=False, shape=MSO_SHAPE.RECTANGLE)
                add_text(slide, 6.42, ry + 0.0, 0.78, 0.24, f"{d[1]}/{d[2]}", 9.6, TEAL, True, align=PP_ALIGN.RIGHT, font="Georgia")
            add_rect(slide, 0.68, y + 3.68, 6.48, 0.32, "DCEBE7", None)
            add_text(slide, 0.8, y + 3.73, 6.3, 0.24, s["specs_line"], 8.2, TEAL, True)
            rx, rw = 7.58, 5.25
            for i, (title, items, accent) in enumerate([("已完成（可当场演示）", s["done"], TEAL), ("未完成 / 待验证（不造假）", s["todo"], AMBER)]):
                ry = y + 0.02 + i * 1.98
                add_rect(slide, rx, ry, rw, 1.84, CARD, LINE)
                add_text(slide, rx + 0.16, ry + 0.12, rw - 0.3, 0.28, title, 11.5, accent, True)
                add_text(slide, rx + 0.16, ry + 0.46, rw - 0.3, 1.28, ["• " + it for it in items], 9.2, "44524D", line_spacing=1.42, space_after=4)
            add_footer(slide)

        elif t == "architecture":
            add_bg(slide, PAPER); add_header(slide, s); y = add_title(slide, s)
            n = len(s["flow"]); gap = 0.1; cw = (12.33 - gap * (n - 1)) / n
            for i, item in enumerate(s["flow"]):
                x = 0.5 + i * (cw + gap)
                add_rect(slide, x, y + 0.02, cw, 0.92, CARD, LINE)
                add_rect(slide, x, y + 0.02, cw, 0.06, [TEAL2, AMBER][i % 2], None, radius=False, shape=MSO_SHAPE.RECTANGLE)
                add_text(slide, x + 0.1, y + 0.14, 0.4, 0.18, f"{i + 1:02d}", 7.5, AMBER, True, font="Georgia")
                add_text(slide, x + 0.1, y + 0.35, cw - 0.18, 0.5, item, 8.3, TEAL, True, line_spacing=1.22, align=PP_ALIGN.LEFT)
            add_rect(slide, 0.5, y + 1.12, 5.95, 2.75, CARD, LINE)
            add_text(slide, 0.68, y + 1.24, 5.6, 0.26, "技术栈：轻量、可本地运行", 11.5, TEAL, True)
            add_text(slide, 0.68, y + 1.6, 5.6, 2.0, ["• " + x for x in s["stack"]], 9.0, "44524D", line_spacing=1.45, space_after=6)
            add_rect(slide, 6.72, y + 1.12, 6.11, 2.75, AMBER_SOFT, AMBER_LINE)
            add_text(slide, 6.9, y + 1.24, 5.75, 0.26, "许可与开源借鉴边界", 11.5, "8B4A12", True)
            add_text(slide, 6.9, y + 1.6, 5.75, 2.0, s["license"], 8.7, "5B3A20", True, line_spacing=1.46)
            add_footer(slide)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(out_path))


# ===========================================================================
# Main
# ===========================================================================
def main() -> int:
    ctx = load_context(PROJECT_ROOT)
    slides = build_slides(ctx)
    (PROJECT_ROOT / "docs").mkdir(exist_ok=True)
    (PROJECT_ROOT / "docs" / "PPT_CONTENT.md").write_text(build_ppt_content_md(ctx, slides), encoding="utf-8")
    (PROJECT_ROOT / "docs" / "VIDEO_PLAN.md").write_text(build_video_plan_md(ctx), encoding="utf-8")

    deliverables = PROJECT_ROOT / "deliverables"
    deliverables.mkdir(exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="_deck_", dir=str(deliverables)))
    try:
        images = prepare_images(ctx, tmp)
        html_doc = build_deck_html(ctx, slides, images)
        pdf_path = deliverables / "一人成军_路演PPT.pdf"
        build_pdf_from_html(html_doc, pdf_path, tmp, ctx)
        pptx_path = deliverables / "一人成军_路演PPT.pptx"
        build_pptx(ctx, slides, images, pptx_path)
        print("docs/PPT_CONTENT.md written")
        print("docs/VIDEO_PLAN.md written")
        print("PDF:", pdf_path, pdf_path.stat().st_size)
        print("PPTX:", pptx_path, pptx_path.stat().st_size)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

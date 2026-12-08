"""Cover — the name "beco", a rotating crimson ring, and nothing
a visitor would have to decode. The ring sits clear of the text in every frame.

Layers, back to front: obsidian ground with a faint glow behind the ring -> hairline -> the rendered
ring (RGBA, transparent film) -> text -> a whisper of grain.

python cover.py anim|still|mobile|mobile-anim
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import typeset as ts  # noqa: E402

PLAT, CRIM = "#EDECE8", "#C81A2C"
FRAME_MS = 40  # 25 frames a second: 160 rendered frames make one 6.4 s turn (90 ms looked jerky)
MOTION = ROOT / "design" / "source" / "3d" / "renders" / "ring"
LAYERS = ROOT / "design" / "source" / "cover-layers"
MASTERS = ROOT / "design" / "source" / "cover-masters"
OUT = ROOT / "assets" / "cover"
# a Python that has Playwright (the rasterizer); defaults to the one running this script
SYSTEM_PY = Path(os.environ.get("PLAYWRIGHT_PYTHON", sys.executable))
RASTERIZE = ROOT / "design" / "source" / "tools" / "rasterize.py"

DISPLAY = ts.WIDE.with_axes(wdth=125, wght=800)
MONO, MONO_M, MINCHO = ts.MONO, ts.MONO_MEDIUM, ts.MINCHO


def p(face, text, size, x, y, fill, tracking=0, anchor="start", opacity=1.0):
    op = f' fill-opacity="{opacity}"' if opacity < 1 else ""
    return f'<path fill="{fill}"{op} d="{ts.text_path(face, text, size, x, y, tracking=tracking, anchor=anchor)}"/>'


def svg(w, h, parts):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">{"".join(parts)}</svg>'


def desktop_layers():
    w, h, m = 1200, 520, 48
    back = [f'<line x1="{m}" y1="{m + 30}" x2="{w - m}" y2="{m + 30}" stroke="{PLAT}" stroke-opacity="0.14"/>']
    front = [p(MONO, "INFORMATION SCIENCE STUDENT", 11, m, m + 11, PLAT, 160, opacity=0.6),
             p(MINCHO, "beco", 190, m - 8, 300, PLAT),
             f'<line x1="{m}" y1="350" x2="{m + 520}" y2="350" stroke="{CRIM}" stroke-width="1.5"/>',
             p(MONO_M, "ENGINEERING / RESEARCH / MANAGEMENT", 13, m, 388, PLAT, 200),
             p(MONO, "ASPIRING IT CONSULTANT & PROJECT MANAGER", 11, m, 412, PLAT, 140, opacity=0.6),
             p(MONO_M, "akabeko-site.vercel.app  →", 12, m, h - m + 4, PLAT, 60, opacity=0.85)]
    return (w, h), back, front


def mobile_layers():
    w, h, m = 600, 800, 32
    back = [f'<line x1="{m}" y1="{m + 36}" x2="{w - m}" y2="{m + 36}" stroke="{PLAT}" stroke-opacity="0.14"/>']
    front = [p(MONO, "INFORMATION SCIENCE STUDENT", 13, m, m + 14, PLAT, 140, opacity=0.6),
             p(MINCHO, "beco", 150, m - 6, 222, PLAT),
             f'<line x1="{m}" y1="606" x2="{m + 260}" y2="606" stroke="{CRIM}" stroke-width="2"/>',
             p(MONO_M, "ENGINEERING / RESEARCH", 17, m, 646, PLAT, 140),
             p(MONO_M, "/ MANAGEMENT", 17, m, 672, PLAT, 140),
             p(MONO, "ASPIRING IT CONSULTANT & PM", 13, m, 704, PLAT, 100, opacity=0.6),
             p(MONO_M, "akabeko-site.vercel.app  →", 14, m, h - m + 2, PLAT, 40, opacity=0.85)]
    return (w, h), back, front


def rasterize(svg_text: str, name: str, scale: float) -> np.ndarray:
    LAYERS.mkdir(parents=True, exist_ok=True)
    src, png = LAYERS / f"{name}.svg", LAYERS / f"{name}@{scale:g}x.png"
    src.write_text(svg_text, encoding="utf-8")
    subprocess.run([str(SYSTEM_PY), "-I", str(RASTERIZE), str(src), str(png), "--scale", str(scale), "--wait", "200"], check=True)
    return np.asarray(Image.open(png).convert("RGBA"), dtype=np.float32) / 255


def to_lin(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def to_srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)


def over(base_lin, layer):
    a = layer[..., 3:4]
    return to_lin(layer[..., :3]) * a + base_lin * (1 - a)


def compose(render_path: Path, back: np.ndarray, front: np.ndarray, glow_centre, shift_x: int = 0, shift_y: int = 0) -> Image.Image:
    obj = np.asarray(Image.open(render_path).convert("RGBA").resize((back.shape[1], back.shape[0]), Image.LANCZOS),
                     dtype=np.float32) / 255
    if shift_x:  # nudge the object so it never hides the name
        obj = np.roll(obj, shift_x, axis=1)
        obj[:, :shift_x] = 0
    if shift_y:
        obj = np.roll(obj, shift_y, axis=0)
        obj[:shift_y] = 0
    h, w = obj.shape[:2]
    ys, xs = np.mgrid[0:h, 0:w].astype(np.float32)
    cx, cy = glow_centre
    r = np.sqrt(((xs - cx) / (0.36 * w)) ** 2 + ((ys - cy) / (0.7 * h)) ** 2)
    ground = to_lin(np.array([10, 10, 12], np.float32) / 255) + np.exp(-r ** 2)[..., None] * to_lin(
        np.array([200, 26, 44], np.float32) / 255) * 0.01
    img = over(ground, back)
    img = over(img, obj)
    img = over(img, front)
    grain = np.random.default_rng(7).normal(0, 1.4 / 255, (h, w, 1)).astype(np.float32)
    out = np.clip(to_srgb(img) + grain, 0, 1)
    return Image.fromarray((out * 255 + 0.5).astype(np.uint8), "RGB")


def build(kind: str, animated: bool, scale: float = 1):
    (w, h), back, front = desktop_layers() if kind == "desktop" else mobile_layers()
    back_img = rasterize(svg(w, h, back), f"{kind}-back", scale)
    front_img = rasterize(svg(w, h, front), f"{kind}-front", scale)
    frames = sorted((MOTION / kind).glob("f*.png"))
    if not frames:
        raise SystemExit(f"no rendered frames in {MOTION / kind}")
    glow = (0.72 * w * scale, 0.5 * h * scale) if kind == "desktop" else (0.5 * w * scale, 0.52 * h * scale)
    shift, shift_y = 0, 0
    OUT.mkdir(parents=True, exist_ok=True)
    MASTERS.mkdir(parents=True, exist_ok=True)
    if not animated:
        still = compose(frames[0], back_img, front_img, glow, shift, shift_y)
        name = "cover-still" if kind == "desktop" else "cover-mobile-still"
        still.save(MASTERS / f"{name}.png", optimize=True)
        still.save(OUT / f"{name}.webp", quality=88, method=6)
        return
    images = [compose(f, back_img, front_img, glow, shift, shift_y) for f in frames]
    name = "cover" if kind == "desktop" else "cover-mobile"
    images[0].save(OUT / f"{name}.webp", save_all=True, append_images=images[1:], duration=FRAME_MS, loop=0,
                   quality=74, method=6, minimize_size=True)


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "anim"
    {"anim": lambda: build("desktop", True), "still": lambda: build("desktop", False),
     "mobile": lambda: build("mobile", False), "mobile-anim": lambda: build("mobile", True)}[what]()
    for f in sorted(OUT.glob("*")):
        print(f.name, f.stat().st_size)

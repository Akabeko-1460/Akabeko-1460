"""Outline typesetting for SVG: shape text with HarfBuzz and emit glyph outlines as SVG paths.

GitHub serves README images with `Content-Security-Policy: default-src 'none'`, and an SVG shown
through <img> cannot load web fonts, so every display word is converted to outlines here.
"""
from __future__ import annotations

import io
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

ROOT = Path(__file__).resolve().parent.parent
# fonts/ holds the faces the daily workflow needs; design/source/fonts holds design-only faces (not published)
FONT_DIRS = (ROOT / "fonts", ROOT / "design" / "source" / "fonts")


def _font_path(name: str) -> Path:
    for folder in FONT_DIRS:
        if (folder / name).exists():
            return folder / name
    raise FileNotFoundError(f"font not found: {name}")


@dataclass(frozen=True)
class Face:
    """A font file plus fixed variation-axis values (e.g. wght=700, wdth=125)."""
    file: str
    axes: tuple[tuple[str, float], ...] = ()

    def with_axes(self, **axes: float) -> "Face":
        return Face(self.file, tuple(sorted(axes.items())))


@lru_cache(maxsize=None)
def _load(face: Face) -> tuple[TTFont, hb.Font]:
    font = TTFont(_font_path(face.file))
    if face.axes and "fvar" in font:
        font = instancer.instantiateVariableFont(font, dict(face.axes))
    buffer = io.BytesIO()
    font.save(buffer)
    data = buffer.getvalue()
    font = TTFont(io.BytesIO(data))
    hb_font = hb.Font(hb.Face(hb.Blob(data)))
    return font, hb_font


def _shape(face: Face, text: str, features: dict[str, bool] | None = None):
    _, hb_font = _load(face)
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb.shape(hb_font, buf, features or {"kern": True, "liga": True})
    return buf.glyph_infos, buf.glyph_positions


def measure(face: Face, text: str, size: float, tracking: float = 0.0) -> float:
    """Advance width in px. tracking is in thousandths of an em, as in design tools."""
    font, _ = _load(face)
    scale = size / font["head"].unitsPerEm
    _, positions = _shape(face, text)
    track = tracking / 1000 * size
    advance = sum(p.x_advance for p in positions) * scale + track * max(len(positions) - 1, 0)
    return advance


def text_path(face: Face, text: str, size: float, x: float, y: float,
              tracking: float = 0.0, anchor: str = "start", precision: int = 2) -> str:
    """SVG path data for `text` with its baseline at y. anchor: start | middle | end."""
    font, _ = _load(face)
    glyph_set = font.getGlyphSet()
    glyph_order = font.getGlyphOrder()
    scale = size / font["head"].unitsPerEm
    infos, positions = _shape(face, text)
    width = measure(face, text, size, tracking)
    pen_x = x - {"start": 0.0, "middle": width / 2, "end": width}[anchor]
    track = tracking / 1000 * size
    pieces = []
    for info, pos in zip(infos, positions):
        name = glyph_order[info.codepoint]
        svg_pen = SVGPathPen(glyph_set, ntos=lambda v: f"{v:.{precision}f}".rstrip("0").rstrip("."))
        gx = pen_x + pos.x_offset * scale
        gy = y - pos.y_offset * scale
        glyph_set[name].draw(TransformPen(svg_pen, (scale, 0, 0, -scale, gx, gy)))
        commands = svg_pen.getCommands()
        if commands:
            pieces.append(commands)
        pen_x += pos.x_advance * scale + track
    return "".join(pieces)


def vertical_path(face: Face, text: str, size: float, x: float, y: float, leading: float = 1.12) -> str:
    """Japanese set vertically (tategaki): each character upright, centred on x, stacked down from y."""
    return "".join(text_path(face, ch, size, x, y + (k + 0.88) * size * leading, anchor="middle")
                   for k, ch in enumerate(text))


def metrics(face: Face, size: float) -> dict[str, float]:
    """Cap height and x-height in px, for aligning type to a grid."""
    font, _ = _load(face)
    scale = size / font["head"].unitsPerEm
    os2 = font["OS/2"]
    return {"cap": getattr(os2, "sCapHeight", 700) * scale, "x": getattr(os2, "sxHeight", 500) * scale,
            "ascender": font["hhea"].ascent * scale, "descender": font["hhea"].descent * scale}


# Faces used by the README panels (see design/tokens.json)
MONO = Face("IBMPlexMono-Regular.ttf")
MONO_MEDIUM = Face("IBMPlexMono-Medium.ttf")
WIDE = Face("Archivo-VF.ttf")
MINCHO = Face("ShipporiMinchoB1-ExtraBold.ttf")  # cover only, design-time
